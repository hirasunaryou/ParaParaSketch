"""Offline browser tests. Set CHROMIUM_PATH to override Playwright's Chromium."""
import os, tempfile, json, shutil
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright

APP = Path(__file__).resolve().parent.parent / 'App' / 'ParaParaSketch.html'

def test_editor():
    with tempfile.TemporaryDirectory() as td, sync_playwright() as p:
        tmp = Path(td)
        app = tmp / '日本語 と 空白' / APP.name
        app.parent.mkdir()
        shutil.copyfile(APP, app)
        browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
        a = browser.new_page(viewport={'width':1366, 'height':768})
        errors = []
        a.on('pageerror', lambda e: errors.append(str(e)))
        a.set_default_timeout(4500)
        a.goto(app.as_uri())
        a.wait_for_selector('.frame.on')
        js = a.evaluate
        def wait(expr):
            for _ in range(90):
                if js(expr):return
                a.wait_for_timeout(50)
            raise AssertionError((expr,errors))
        def click(selector):
            a.locator(selector).click()
        def tool(key):
            click(f'[data-tool="{key}"]')
        def drag(x,y,u,v):
            b = a.locator('#screen').bounding_box()
            def pos(i,j):
                return b['x']+i*b['width']/960,b['y']+j*b['height']/600
            a.mouse.move(*pos(x,y));a.mouse.down()
            a.mouse.move(*pos(u,v),steps=10);a.mouse.up()
        def pixel(x,y,ctx='cur().getContext("2d")'):
            return js(f'Array.from({ctx}.getImageData({x},{y},1,1).data)')
        def download(btn,ext):
            with a.expect_download() as d:
                click('#'+btn)
            assert d.value.suggested_filename.endswith(ext)
            out = tmp / d.value.suggested_filename
            d.value.save_as(out)
            return out
        assert js('frames.length')==10
        click('#play');wait('at>0');click('#play')
        assert not js('playing')
        gif=download('gif','.gif')
        with Image.open(gif) as im:
            assert im.n_frames==10 and im.size==(960,600) and im.info['loop']==0
            duration=0
            for i in range(im.n_frames):
                im.seek(i);im.load();duration+=im.info['duration']
            assert duration==1250
        print('GIF OK',gif.stat().st_size)
        if os.getenv('SAVE_DEMO'):shutil.copyfile(gif,os.environ['SAVE_DEMO'])
        click('#new')
        assert js('frames.length')==1
        drag(90,100,300,100)
        assert pixel(140,100)[3]==255
        tool('eraser');drag(180,90,180,110)
        assert pixel(180,100)[3]==0
        click('#undo');assert pixel(180,100)[3]==255
        click('#redo');assert pixel(180,100)[3]==0
        click('#blank')
        assert pixel(140,100)[3]==0 and 180<pixel(140,100,'ctx')[0]<220
        click('.switch')
        assert pixel(140,100,'ctx')==[255]*4
        click('.switch')
        tool('rect');drag(300,200,500,400)
        click('[data-color="#f44950"]')
        tool('fill');drag(345,250,345,250)
        assert pixel(345,250)==[244,73,80,255] and pixel(700,250)[3]==0
        click('#copy');drag(350,250,450,250)
        assert pixel(345,250)[3]==0 and pixel(445,250)[0]==244
        tool('select');drag(380,180,630,430);drag(450,250,550,250)
        assert pixel(445,250)[3]==0 and pixel(545,250)[0]==244
        a.keyboard.press('Shift+ArrowRight')
        assert pixel(504,250)[3]==0 and pixel(520,250)[0]==244
        click('#back');assert js('at')==1
        click('#forward');assert js('at')==2
        click('#remove');assert js('frames.length')==2
        click('#undo');assert js('frames.length')==3
        click('#in');assert js('zoom')==1.5
        click('#fit');assert js('zoom')==1
        a.fill('#name','テスト作品')
        out=download('save','.para')
        assert len(json.loads(out.read_text(encoding='utf-8'))['frames'])==3
        click('#new')
        a.set_input_files('#file',out)
        wait('frames.length===3')
        assert pixel(545,250)[0]==244
        wait('document.querySelector("#status").innerText==="自動保存済み"')
        a.reload();wait('frames.length===3')
        assert pixel(545,250)[0]==244
        with Image.open(download('gif','.gif')) as im:
            assert im.n_frames==3
            im.seek(1);assert im.convert('RGB').getpixel((140,100))==(255,255,255)
            im.seek(2);assert im.convert('RGB').getpixel((345,250))==(255,255,255)
        click('#new');click('#replace [value="cancel"]')
        assert js('frames.length')==3
        click('#clear');click('#undo');assert pixel(545,250)[0]==244
        tool('oval');drag(100,100,200,200)
        assert pixel(150,100)[3]>0
        tool('line');drag(700,100,800,100)
        assert pixel(750,100)[3]>0
        # A circular stroke must form one solid disk after a same-colour fill.
        click('#clear'); tool('oval'); drag(160,120,460,420)
        tool('fill'); drag(310,270,310,270)
        assert js("""()=>{
          const c=cur().getContext('2d'),data=c.getImageData(0,0,960,600).data;
          for(let y=116;y<425;y++)for(let x=156;x<465;x++){
            const radius=Math.hypot(x+.5-310,y+.5-270),alpha=data[(y*960+x)*4+3];
            if(radius<151&&alpha!==255)return false;
            if(radius>158&&alpha!==0)return false;
          }
          return true;
        }""")
        click('#undo'); assert pixel(310,270)[3]==0
        click('#redo'); assert pixel(310,270)[3]==255
        click('#moreShapes'); click('#solid'); click('[data-form="star"]')
        drag(500,150,700,350)
        assert pixel(600,250)[3]==255
        picked=pixel(600,250)[:3]
        click('[data-color="#ffcf38"]')
        click('#pick');drag(600,250,600,250)
        assert js('color')=='#'+bytes(picked).hex()
        tool('pen')
        r=a.locator('#screen').bounding_box()
        def move(x,y):
            a.mouse.move(r['x']+x*r['width']/960,r['y']+y*r['height']/600)
        move(150,500);a.mouse.down();move(260,525);move(400,500)
        wait("active && active.snapped && active.snapped.kind==='line'")
        move(600,500);a.mouse.up()
        assert pixel(260,500)[3]==255 and pixel(260,525)[3]==0
        for w,h in [(1366,768),(1280,620),(1024,720),(1536,900)]:
            a.set_viewport_size({'width':w,'height':h});a.wait_for_timeout(150)
            assert js("['aside','header','.controls','.bar','#viewport'].every(s=>{const el=document.querySelector(s);return el.scrollWidth<=el.clientWidth+1&&el.scrollHeight<=el.clientHeight+1})")
        click('#historyBtn')
        assert a.locator('.logCard').count()==5
        click('#dismiss')
        click('#stampBtn')
        assert a.locator('#stampShelf button').count()==12
        click('[data-stamp="7"]')
        drag(480,300,580,300)
        assert pixel(480,300)[3]==255
        click('#undo')
        click('#blocksBtn');click('#example')
        a.select_option('#tempo','60')
        click('#restAdd');click('#applyProgram')
        assert js('sequence(plan,frames.length).length')==13
        with Image.open(download('gif','.gif')) as im:
            assert im.n_frames==13 and 'loop' not in im.info
            assert im.info['duration']==20
            im.seek(12)
            assert im.info['duration']==500
        data=download('save','.para')
        stored=json.loads(data.read_text(encoding='utf-8'))
        assert stored['appVersion']=='1.4.0' and stored['fps']==60 and len(stored['frames'])==3
        click('#new')
        assert js('!plan.on')
        a.set_input_files('#file',data)
        wait("frames.length===3 && plan.on && getRate()===60")
        assert js('plan.rows[0].times===3 && plan.rows[2].kind==="wait"')
        click('#play');wait('!playing')
        assert js('at===2')
        before=js('JSON.stringify(pack())')
        click('#gameBtn')
        click('#gLook');click('#gFrames')
        assert a.locator('[data-command="costume"]').count()==1
        velocity=a.locator('[data-command="control"] input')
        for value in ('15','10'):
            velocity.fill(value);velocity.blur()
            click('#gStep');a.keyboard.press('ArrowRight');click('#gStep')
            assert a.inner_text('#gXY').split('　')[0]=='x '+value
            click('#gReset')
        click('#gStep');a.keyboard.press('ArrowRight');click('#gStep')
        assert 'x 10　' in a.inner_text('#gXY')
        click('#gBooks')
        with a.expect_download() as d:
            click('#gExport')
        project=d.value.path()
        assert len(json.loads(project.read_text(encoding='utf-8'))['game']['actors'][0]['pics'])==3
        click('[data-sample="2"]')
        click('#gStep')
        assert a.locator('.gRow.run').count()>=4
        click('#gBooks');a.set_input_files('#gImport',project)
        a.locator('#gCover').wait_for(state='hidden')
        assert a.locator('[data-command="costume"]').count()==1
        click('#gBack')
        assert js('JSON.stringify(pack())')==before
        click('#physicsBtn')
        click('#bJelly')
        assert js("document.getElementById('bSoft').value")=='100'
        click('#bFlip')
        wait("!document.getElementById('bPeak').disabled && +document.getElementById('bSeek').max >= 16")
        click('#bPeak')
        click('#bPrev')
        assert js("document.getElementById('bLive').textContent")=='巻き戻し'
        click('#bNext')
        click('#bAdd')
        assert js("pack().frames.length")==len(json.loads(before)['frames'])+8
        click('#undo')
        assert js('JSON.stringify(pack())')==before
        print('Drawing, movement, history, save, restore, clean GIF, layout OK')
        assert not errors,errors
        browser.close()

if __name__=='__main__':
    test_editor()
