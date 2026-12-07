"""Rebuild the 32-second vertical film from the three supplied photographs.
Run: .venv/bin/python scripts/create_video.py
Dependencies: pillow, numpy, scipy, imageio-ffmpeg, arabic-reshaper, python-bidi.
"""
from pathlib import Path
import math, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
import arabic_reshaper
from bidi.algorithm import get_display
from scipy.signal import fftconvolve, butter, sosfilt
from scipy.io.wavfile import write as wavwrite
import imageio_ffmpeg

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'assets'
CACHE = ROOT / '.cache/video'
OUT = ROOT / 'renders'
CACHE.mkdir(parents=True, exist_ok=True)
OUT.mkdir(exist_ok=True)
W, H, FPS, DURATION = 1080, 1920, 30, 32
ENGLISH = "--english" in sys.argv
SUFFIX = "-english" if ENGLISH else ""
CYAN = (118, 239, 235)
WHITE = (235, 248, 251)
MUTED = (151, 179, 198)


def font(size, arabic=False, weight=500):
    f = ImageFont.truetype(str(ASSETS / ('Arabic.ttf' if arabic else 'Inter.ttf')), size)
    f.set_variation_by_axes([weight, 100] if arabic else [24, weight])
    return f


def ar(s):
    return get_display(arabic_reshaper.reshape(s))


def text(draw, xy, s, size=32, color=WHITE, arabic=False, weight=500, anchor='lt'):
    draw.text(xy, ar(s) if arabic else s, font=font(size, arabic, weight), fill=color, anchor=anchor)


def cover(im, size):
    r = max(size[0] / im.width, size[1] / im.height)
    im = im.resize((math.ceil(im.width*r), math.ceil(im.height*r)), Image.Resampling.LANCZOS)
    x, y = (im.width-size[0])//2, (im.height-size[1])//2
    return im.crop((x,y,x+size[0],y+size[1]))


photos = [Image.open(ASSETS / f'{i:03}.jpeg').convert('RGB') for i in range(1,4)]
scenes = [
    dict(img=0, crop=None, label='ANTI-BACTERIAL DOORS', title=['أبواب مضادّة','للبكتيريا'], size=91,
         lines=['تصميم متقن. تشغيل ذكي.','للبيئات التي تتطلب عناية خاصة.'], tag='DESIGN / FUNCTION / APPLICATION', box=(54,570,972,770)),
    dict(img=0, crop=(680,237,1227,540), label='01 / DESIGN SPECIFICATIONS', title=['التصميم يبدأ','من التفاصيل'], size=82,
         lines=['المواد والتشطيبات • الأختام والحشوات','التجهيزات ونوافذ الرؤية'], tag='PRECISION IN EVERY DETAIL', box=(54,610,972,720)),
    dict(img=1, crop=(650,133,1088,635), label='02 / HEALTHCARE', title=['في قلب','الرعاية الصحية'], size=83,
         lines=['التحكم بالتلوث • الإغلاق المحكم','سهولة الصيانة'], tag='HOSPITALS & HEALTHCARE FACILITIES', box=(148,525,784,936)),
    dict(img=1, crop=(92,125,646,632), label='03 / PHARMACEUTICAL', title=['تكامل مع بيئات','التصنيع الدوائي'], size=73,
         lines=['الغرف النظيفة • التكامل المستوي','أنظمة التعشيق بين الأبواب'], tag='GMP / GOOD MANUFACTURING PRACTICE', box=(74,560,932,868)),
    dict(img=2, crop=(87,41,396,745), label='04 / LABORATORIES', title=['للمختبرات','ومرافق الأبحاث'], size=80,
         lines=['مقاومة المواد الكيميائية','الحفاظ على سلامة الاحتواء'], tag='RESEARCH & CONTROLLED ENVIRONMENTS', box=(314,510,452,1000)),
    dict(img=2, crop=(593,151,935,482), label='05 / MEDICAL STORAGE', title=['التخزين الطبي','والمستودعات'], size=81,
         lines=['حاجز حراري وميكروبي','المتانة وإدارة حركة المرور'], tag='STORAGE / DURABILITY / FLOW', box=(86,570,908,880)),
    dict(img=2, crop=(950,151,1297,482), label='06 / OPERATION', title=['آليات تشغيل','ذكية'], size=89,
         lines=['تشغيل آلي دون لمس • إغلاق ذاتي','تكامل مع أنظمة إدارة الضغط'], tag='AUTOMATION & INTEGRATION', box=(86,570,908,880)),
    dict(img=1, crop=None, label='DESIGNED FOR CRITICAL ENVIRONMENTS', title=['تفاصيل تصنع','الفارق'], size=91,
         lines=['أبواب مضادّة للبكتيريا','تصميم وتشغيل للبيئات الحساسة'], tag='DESIGN. INTEGRATE. OPERATE.', box=(54,570,972,770)),
]

# English-only edition retains the same photographs, timing and original score.
if ENGLISH:
    english_copy = [
        (['ANTI-BACTERIAL', 'DOORS'], ['Refined design. Intelligent operation.', 'For environments that demand more care.']),
        (['DESIGNED IN', 'EVERY DETAIL'], ['Materials & finishes • Seals & gaskets', 'Hardware & vision panels']),
        (['AT THE HEART', 'OF HEALTHCARE'], ['Contamination control • Airtight performance', 'Easy maintenance']),
        (['PHARMACEUTICAL', 'INTEGRATION'], ['Cleanrooms • Flush integration', 'Door interlocking systems']),
        (['LABORATORIES', '& RESEARCH'], ['Chemical resistance', 'Containment integrity']),
        (['MEDICAL STORAGE', '& WAREHOUSES'], ['Thermal & microbial barrier', 'Durability & traffic management']),
        (['INTELLIGENT', 'OPERATION'], ['Touchless automation • Self-closing', 'Pressure management integration']),
        (['DETAILS MAKE', 'THE DIFFERENCE'], ['Anti-bacterial doors', 'Design & operation for critical environments']),
    ]
    for s, (title, lines) in zip(scenes, english_copy):
        s.update(title=title, lines=lines, size=82)
        while max(font(s['size'], weight=650).getlength(line) for line in title) > 952:
            s['size'] -= 1
    assert all(not any('\u0600' <= c <= '\u06ff' for c in value)
               for s in scenes for value in s['title'] + s['lines'])

# Prepare static artwork once; only the camera and transitions are animated.
for idx, s in enumerate(scenes):
    src = photos[s['img']]
    bg = cover(src, (W,H)).filter(ImageFilter.GaussianBlur(24))
    bg = ImageEnhance.Brightness(bg).enhance(.24)
    bg = Image.blend(bg, Image.new('RGB',(W,H),(3,12,24)), .32)
    a = np.array(bg).astype(np.float32)
    yy,xx = np.mgrid[:H,:W]
    bloom = np.exp(-(((xx-850)/850)**2+((yy-900)/900)**2)*2)
    a += bloom[:,:,None]*np.array([1,12,19])
    bg = Image.fromarray(np.uint8(np.clip(a,0,255)))
    s['bg'] = bg
    panel = src.crop(s['crop']) if s['crop'] else src.copy()
    x,y,w,h=s['box']
    # A blurred photographic backing preserves the entire original panel.
    backing = ImageEnhance.Brightness(cover(panel,(w+80,h+80)).filter(ImageFilter.GaussianBlur(20))).enhance(.5)
    scale = min(w/panel.width,h/panel.height)
    fitted = panel.resize((round(panel.width*scale),round(panel.height*scale)),Image.Resampling.LANCZOS)
    backing.paste(fitted,((backing.width-fitted.width)//2,(backing.height-fitted.height)//2))
    s['panel'] = backing
    overlay=Image.new('RGBA',(W,H),(0,0,0,0));d=ImageDraw.Draw(overlay)
    d.line((62,126,1018,126),fill=(95,152,171,100),width=1)
    d.rectangle((62,91,74,103),fill=CYAN)
    text(d,(90,84),'CRITICAL ENVIRONMENTS',22,MUTED,weight=600)
    text(d,(1018,84),'FILM / 01',21,MUTED,anchor='rt')
    text(d,(64,190),s['label'],24,CYAN,weight=600)
    for k,line in enumerate(s['title']):
        text(d,(64 if ENGLISH else 1016,254+k*119),line,s['size'],WHITE,arabic=not ENGLISH,weight=650,anchor='lt' if ENGLISH else 'rt')
    # Fine chamfer-like corner accents frame the supplied image, not a replacement.
    for cx,cy,dx,dy in [(x,y,1,1),(x+w,y,-1,1),(x,y+h,1,-1),(x+w,y+h,-1,-1)]:
        d.line((cx+dx*27,cy,cx,cy,cx,cy+dy*27),fill=(118,239,235,180),width=2)
    d.line((64,1551,126,1551) if ENGLISH else (1012,1551,950,1551),fill=CYAN,width=3)
    for j,line in enumerate(s['lines']):
        size = 39
        if ENGLISH:
            while font(size).getlength(line) > 952:
                size -= 1
        text(d,(64 if ENGLISH else 1015,1582+66*j),line,size,WHITE if j==0 else MUTED,arabic=not ENGLISH,weight=500,anchor='lt' if ENGLISH else 'rt')
    text(d,(64,1745),s['tag'],21,CYAN,weight=500)
    for n in range(8):
        x0=64+n*121
        d.line((x0,1814,x0+103,1814), fill=(*CYAN,220) if n<idx else (82,112,133,110),width=3)
    text(d,(1016,1840),f'{idx+1:02d} / 08',20,MUTED,anchor='rt')
    text(d,(64,1840),'ANTI-BACTERIAL DOORS',20,MUTED)
    s['overlay']=overlay


def frame_scene(idx, local):
    s=scenes[idx];p=max(0,min(1,local/4));ease=p*p*(3-2*p)
    im=s['bg'].copy()
    x,y,w,h=s['box']
    src=s['panel']
    # A restrained dolly-in (3%) keeps all source text inside the frame.
    cw=round(w/(1+.03*ease));ch=round(h/(1+.03*ease))
    ox=(src.width-cw)//2+round(6*math.sin(p*math.pi))
    oy=(src.height-ch)//2+round(5*(p-.5))
    photo=src.crop((ox,oy,ox+cw,oy+ch)).resize((w,h),Image.Resampling.BICUBIC)
    im.paste(photo,(x,y))
    im=im.convert('RGBA')
    im.alpha_composite(s['overlay'])
    d=ImageDraw.Draw(im)
    d.line((64+idx*121,1814,64+idx*121+103*p,1814),fill=CYAN,width=3)
    # Quiet light motes, restricted to the margins.
    for n in range(10):
        px=28+(n%2)*1018
        py=240+((n*179-local*16)%1410)
        d.ellipse((px,py,px+2,py+2),fill=(120,220,231,70))
    return im.convert('RGB')


def frame(t):
    idx=min(7,int(t/4));local=t-idx*4
    current=frame_scene(idx,local)
    if idx>0 and local<.55:
        q=local/.55;q=q*q*(3-2*q)
        current=Image.blend(frame_scene(idx-1,4),current,q)
    if t<.6: current=Image.blend(Image.new('RGB',(W,H),(2,8,17)),current,t/.6)
    if t>31.15: current=Image.blend(current,Image.new('RGB',(W,H),(2,8,17)),min(1,(t-31.15)/.85))
    return current


def music():
    """Original instrumental cue: felt-style piano, strings and quiet low pulse.
    All sound is procedurally synthesized; no third-party recordings are used.
    """
    sr=44100;duration=32;n=int(sr*duration)
    piano=np.zeros((n,2),np.float64);strings=np.zeros((n,2),np.float64)
    rng=np.random.default_rng(19)
    beat=60/90;bar=4*beat
    chords=[[50,57,62,65],[46,53,58,62],[41,53,57,60],[48,55,60,64]]*3
    def add_piano(midi,start,length,vel=.2,pan=0):
        count=min(int((length+2)*sr),n-int(start*sr))
        if count<=0:return
        t=np.arange(count)/sr;freq=440*2**((midi-69)/12)
        signal=np.zeros(count)
        for h in range(1,9):
            amp=(1/h**1.65)*np.exp(-t*(.72+h*.31)/(1.05 if midi<60 else .85))
            signal+=amp*np.sin(2*np.pi*freq*h*(1+.000035*h*h)*t)
        hammer=sosfilt(butter(2,5500,fs=sr,output='sos'),rng.standard_normal(count))*.018*np.exp(-t*50)
        env=(1-np.exp(-t*350))
        signal=(signal+hammer)*env*vel
        # Release key softly after its scored duration.
        signal*=np.exp(-np.maximum(t-length,0)*3.1)
        start=int(start*sr)
        piano[start:start+count,0]+=signal*np.sqrt((1-pan)/2)
        piano[start:start+count,1]+=signal*np.sqrt((1+pan)/2)
    for b,ch in enumerate(chords):
        start=b*bar
        add_piano(ch[0]-12,start,2.2,.23,-.24)
        order=[1,2,3,2,1,2,3,2]
        for k,i in enumerate(order):
            add_piano(ch[i]+12,start+k*beat/2,1.05,.13+(.026 if k%2==0 else 0),.15)
        # Slow, warm string voicings; independently detuned stereo players.
        for midi in ch[1:]:
            length=min(bar+.9,duration-start)
            count=int(length*sr);t=np.arange(count)/sr
            env=np.sin(np.pi*np.minimum(t/.8,1)/2)**2
            env*=np.minimum(np.maximum((length-t)/.8,0),1)
            for channel,detune in enumerate([-.0015,.0018]):
                freq=440*2**((midi-69)/12)*(1+detune)
                sig=np.zeros(count)
                for harm in range(1,6):
                    sig+=np.sin(2*np.pi*freq*harm*t+.035*np.sin(2*np.pi*4.6*t))/(harm**2.2)
                strings[int(start*sr):int(start*sr)+count,channel]+=sig*env*.035
    melody=[(0,74),(1.5,77),(3,76),(4,74),(6,70),(7.5,74),(9,72),(10.5,69),
            (12,72),(13.5,77),(15,76),(16,74),(18,70),(19.5,72),(21,76),(22.5,79),
            (24,77),(25.5,76),(27,74),(28.5,72),(30,74)]
    for beatpos,note in melody:
        add_piano(note,beatpos*beat,1.65,.21,.05)
    # Resolving upper phrase and final D minor chord.
    for beatpos,note in [(33,77),(35,76),(37,72),(39,76),(41,74),(43,69),(44,74)]:
        add_piano(note,beatpos*beat,1.6,.18,.08)
    for note in [38,50,57,62,65,74]:add_piano(note,29.4,2.0,.12,0)
    # Algorithmic room response, with diffuse tails and early reflections.
    length=int(sr*2.6);tt=np.arange(length)/sr
    result=piano+strings
    for ch in range(2):
        impulse=rng.standard_normal(length)*np.exp(-tt*2.3)*.00065
        for delay,gain in [(.067,.16),(.113,.12),(.181,.08),(.293,.05)]:
            impulse[int((delay+ch*.006)*sr)]+=gain
        result[:,ch]+=fftconvolve(piano[:,ch]+strings[:,ch]*.45,impulse)[:n]*.58
    # Subtle transition swells, kept under the melody.
    for cut in range(4,29,4):
        length=int(.7*sr);start=int((cut-.35)*sr)
        noise=rng.standard_normal(length)
        noise=sosfilt(butter(2,[900,4800],fs=sr,btype='band',output='sos'),noise)
        noise*=np.sin(np.linspace(0,np.pi,length))**3*.012
        result[start:start+length,0]+=noise;result[start:start+length,1]+=noise*.8
    result*=np.minimum(np.arange(n)/sr/1.1,1)[:,None]
    result*=np.clip((duration-np.arange(n)/sr)/2.1,0,1)[:,None]
    peak=np.max(np.abs(result));result*=.87/peak
    wavwrite(CACHE/'score.wav',sr,np.int16(np.clip(result,-1,1)*32767))


def main():
    if '--stills' in sys.argv:
        for i in range(8):frame(i*4+2).save(CACHE/f'scene-{i+1}{SUFFIX}.jpg',quality=90)
        return
    print('Composing original instrumental score…',flush=True);music()
    ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
    cmd=[ffmpeg,'-hide_banner','-loglevel','warning','-y','-f','rawvideo','-vcodec','rawvideo','-pix_fmt','rgb24',
         '-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i',str(CACHE/'score.wav'),
         '-map','0:v:0','-map','1:a:0','-c:v','libx264','-preset','fast','-crf','19','-pix_fmt','yuv420p',
         '-c:a','aac','-b:a','256k','-ar','44100','-t',str(DURATION),'-movflags','+faststart',
         '-metadata','title=Anti-Bacterial Doors | Vertical Film',
         '-metadata','comment=Supplied imagery; original procedurally composed instrumental score.',str(OUT/f'antibacterial-doors-vertical{SUFFIX}.mp4')]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    try:
        for i in range(FPS*DURATION):
            proc.stdin.write(frame(i/FPS).tobytes())
            if i%(FPS*4)==0:print(f'Rendered {i//FPS}/{DURATION} seconds',flush=True)
        proc.stdin.close()
        if proc.wait()!=0:raise RuntimeError('Video encoding failed')
    finally:
        if proc.poll() is None:proc.kill()
    frame(2).save(OUT/f'cover{SUFFIX}.jpg',quality=94)
    print('Finished:',OUT/f'antibacterial-doors-vertical{SUFFIX}.mp4',flush=True)

if __name__=='__main__':main()
