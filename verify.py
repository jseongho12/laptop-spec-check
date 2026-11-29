"""노트북 사양 번역기 v2 — 390x844 모바일 E2E 검증
- 디자인(슬림 헤더/뱃지) · 기능 5종(붙여넣기, 용도 8종, 신뢰도/판정불가, A vs B, 이미지 저장)
- 가격 표기 3종, 복수 가격 후보, 연속 분석 초기화
- console error 0 / 외부 요청 0 / 가로 오버플로 0 (390·360)
"""
import json, os, re, sys
from playwright.sync_api import sync_playwright

ENV = {**os.environ, 'LD_LIBRARY_PATH': '/workspace/.libs'}
PATH = '/workspace/laptop-spec-check/index.html'
URL = 'file://' + PATH
SHOT = '/workspace/browser/'
res = {'pass': [], 'fail': []}


def check(name, cond, detail=''):
    (res['pass'] if cond else res['fail']).append({'name': name, 'detail': str(detail)})


def snap(page):
    return page.evaluate("""() => {
      const S = window.__SPEC__, P = S.state.P, R = S.state.R;
      if(!R) return {none:true};
      return {
        cpu: P.cpu && P.cpu.label, gen: P.cpu && P.cpu.gen, ambiguous: P.cpu && !!P.cpu.ambiguous,
        ram: P.ram.gb, ssd: P.storage.gb, os: P.os.kind, inch: P.display.inch, gpu: P.gpu.kind,
        prices: P.prices.map(x => x.value), price: S.state.price,
        low: R.low, high: R.high, pv: R.pv && R.pv.label, conf: R.conf.level, can: R.canJudge,
        level: R.level, head: R.head, danger: R.danger, warn: R.warn,
        fits: R.fits, sel: R.sel, traps: R.traps.map(t => t.level + ':' + t.key),
        rows: document.querySelectorAll('#resBody .pRow').length,
        specs: document.querySelectorAll('#resBody .srow').length,
        nums: document.querySelectorAll('#resBody .sc').length
      };
    }""")


def no_overflow(page, w):
    return page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")


with sync_playwright() as p:
    br = p.chromium.launch(env=ENV)
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=3,
                         is_mobile=True, has_touch=True, locale='ko-KR', timezone_id='Asia/Seoul',
                         accept_downloads=True)
    page = ctx.new_page()
    console, errors, requests, failed = [], [], [], []
    page.on('console', lambda m: console.append((m.type, m.text)))
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('request', lambda r: requests.append(r.url))
    page.on('requestfailed', lambda r: failed.append(r.url))
    page.add_init_script("""
      window.__clip = '삼성 갤럭시북5 프로 NT960QHA-K51AG 16인치 인텔 울트라5 16GB 1TB 윈도우11홈 판매가 2,709,000원';
      Object.defineProperty(navigator, 'clipboard', {
        value: {
          writeText: function(t){ window.__copied = t; return Promise.resolve(); },
          readText: function(){
            if(window.__clipDenied) return Promise.reject(new Error('denied'));
            return Promise.resolve(window.__clip);
          }
        },
        configurable: true
      });
    """)
    page.goto(URL, wait_until='load')
    page.wait_for_timeout(300)

    # ---------- 1) 랜딩 ----------
    check('title', '이 노트북, 이 가격에 사도 될까?' in page.title(), page.title())
    check('h1', page.inner_text('.hero h1').startswith('이 노트북'), page.inner_text('.hero h1'))
    check('무거운 부품 칩 제거', page.eval_on_selector_all('.hParts', 'e => e.length') == 0)
    check('CTA 비활성', page.is_disabled('#btnAnalyze'))
    box = page.eval_on_selector('#inpText', 'el => el.getBoundingClientRect().top + window.scrollY')
    check('입력창이 첫 화면 안(엄지 위치)', box < 430, box)
    check('용도 칩 8개', page.eval_on_selector_all('#purposeIn .pChip', 'e => e.length') == 8)
    page.screenshot(path=SHOT + 'laptop-v2-home.png')

    # ---------- 2) 복사한 내용 붙여넣기 ----------
    page.click('#smpCoupang'); page.wait_for_timeout(120)
    page.fill('#inpText', '')
    page.click('#btnPaste'); page.wait_for_timeout(250)
    check('붙여넣기 버튼이 클립보드 내용을 넣음', len(page.input_value('#inpText')) > 40, len(page.input_value('#inpText')))

    page.evaluate("() => { window.__clipDenied = true; window.__clip = ''; }")
    page.fill('#inpText', '')
    page.click('#btnPaste'); page.wait_for_timeout(250)
    toast = page.inner_text('#toast')
    focused = page.evaluate("() => document.activeElement && document.activeElement.id")
    check('권한 거부 시 안내 토스트 + 입력창 포커스', ('권한' in toast or '클립보드' in toast) and focused == 'inpText', toast + ' / ' + focused)
    page.evaluate("() => { window.__clipDenied = false; }")

    # ---------- 3) 샘플 ① 네이버 고시 ----------
    page.click('#smpNaver'); page.wait_for_timeout(200)
    check('네이버 샘플 판매가 자동', page.input_value('#inpPrice') == '2,709,000', page.input_value('#inpPrice'))
    # 용도 3개 선택
    for k in ['office', 'coding', 'aaa']:
        page.click('#purposeIn [data-purpose="' + k + '"]')
    page.click('#btnAnalyze'); page.wait_for_timeout(500)
    s1 = snap(page)
    check('네이버 CPU', s1['cpu'] == '코어 울트라5 226V', s1['cpu'])
    check('네이버 램/SSD', s1['ram'] == 16 and s1['ssd'] == 1024, f"{s1['ram']}/{s1['ssd']}")
    check('네이버 OS/화면', s1['os'] == 'windows' and s1['inch'] == 16, f"{s1['os']}/{s1['inch']}")
    check('용도 8행 판정', s1['rows'] == 8, s1['rows'])
    check('숫자 점수 미노출', s1['nums'] == 0, s1['nums'])
    check('종합 추천 문구', '추천' in s1['head'] and '부족' in s1['head'], s1['head'])
    check('가격 판정 존재', bool(s1['pv']), s1['pv'])
    check('신뢰도 높음', s1['conf'] == 'high', s1['conf'])
    check('함정(개봉교체) 검출', 'danger:changed' in s1['traps'], s1['traps'])
    page.wait_for_timeout(2800)
    page.screenshot(path=SHOT + 'laptop-v2-result.png')

    # ---------- 4) 가격 표기 3종 ----------
    price_cases = [('149', 1490000), ('149만', 1490000), ('1,490,000', 1490000)]
    ok_price = True
    detail = []
    for txt, want in price_cases:
        page.click('#btnBack'); page.wait_for_timeout(120)
        page.fill('#inpPrice', txt)
        page.click('#btnAnalyze'); page.wait_for_timeout(250)
        got = page.evaluate("() => window.__SPEC__.state.price")
        detail.append(f'{txt}->{got}')
        if got != want:
            ok_price = False
    check('가격 149 / 149만 / 1,490,000 인식', ok_price, ', '.join(detail))

    # ---------- 5) 복수 가격 후보 분리 ----------
    page.click('#btnBack'); page.wait_for_timeout(120)
    page.click('#smpCoupang'); page.wait_for_timeout(150)
    check('쿠팡 샘플 판매가 비움', page.input_value('#inpPrice') == '', page.input_value('#inpPrice'))
    page.click('#btnAnalyze'); page.wait_for_timeout(350)
    s2 = snap(page)
    check('복수 가격 후보 2개 분리', s2['prices'] == [1590000, 1299000] and s2['price'] is None, s2['prices'])
    check('가격 미선택 시 판정 보류', s2['pv'] is None, s2['pv'])
    check('프리도스 함정 danger', 'danger:os' in s2['traps'], s2['traps'])
    check('개봉·교체 함정 danger', 'danger:changed' in s2['traps'], s2['traps'])
    cands = page.eval_on_selector_all('#resBody .cand', 'e => e.length')
    check('결과에서 금액 후보 선택 가능', cands >= 2, cands)
    page.click('#resBody .cand'); page.wait_for_timeout(350)
    s2b = snap(page)
    check('후보 선택 후 즉시 판정', s2b['price'] == 1590000 and s2b['pv'] is not None, f"{s2b['price']}/{s2b['pv']}")

    # ---------- 6) 세대 미표기 i7 ----------
    page.click('#btnBack'); page.wait_for_timeout(120)
    page.click('#smpI7'); page.wait_for_timeout(150)
    page.click('#btnAnalyze'); page.wait_for_timeout(350)
    s3 = snap(page)
    check('i7만 적힌 경우 CPU 인식', s3['cpu'] and s3['cpu'].startswith('코어 i7'), s3['cpu'])
    check('i7 세대 미표기 경고', 'warn:cpuAmb' in s3['traps'], s3['traps'])
    check('i7 신뢰도 낮음', s3['conf'] == 'low', s3['conf'])
    check('i7 기준 범위 넓게', (s3['high'] - s3['low']) >= 100, f"{s3['low']}~{s3['high']}")

    # ---------- 7) M4 맥북 ----------
    page.click('#btnBack'); page.wait_for_timeout(120)
    page.click('#smpMac'); page.wait_for_timeout(150)
    page.click('#btnAnalyze'); page.wait_for_timeout(350)
    s4 = snap(page)
    check('M4 맥북 CPU', s4['cpu'] == '애플 M4', s4['cpu'])
    check('M4 램/SSD', s4['ram'] == 16 and s4['ssd'] == 256, f"{s4['ram']}/{s4['ssd']}")
    check('M4 macOS', s4['os'] == 'macos', s4['os'])
    check('M4 가격 판정', bool(s4['pv']), s4['pv'])

    # ---------- 8) 판정 불가 ----------
    page.click('#btnBack'); page.wait_for_timeout(120)
    page.fill('#inpText', '삼성 15인치 노트북 팝니다. 상태 좋아요. 거의 안 썼어요. 62만원에 드려요')
    page.fill('#inpPrice', '')
    page.click('#btnAnalyze'); page.wait_for_timeout(350)
    s5 = snap(page)
    check('정보 부족 시 가격 판정 보류', s5['can'] is False and s5['pv'] is None, f"can={s5['can']} pv={s5['pv']}")
    body = page.inner_text('#resBody')
    check('“정보 부족으로 가격 판단 어려움” 표기', '정보 부족으로 가격 판단 어려움' in body)
    check('가격 기준일 표기', '2026년 11월' in body)

    # ---------- 9) 연속 분석 초기화 ----------
    page.click('#btnBack'); page.wait_for_timeout(120)
    page.click('#smpNaver'); page.wait_for_timeout(120)
    page.click('#btnAnalyze'); page.wait_for_timeout(300)
    miss_rows = page.eval_on_selector_all('#resBody [data-k]', 'e => e.length')
    if miss_rows:
        page.click('#resBody [data-k="nit"][data-v="250"]'); page.wait_for_timeout(300)
    over_before = page.evaluate("() => Object.keys(window.__SPEC__.state.overrides).length")
    page.click('#btnBack'); page.wait_for_timeout(120)
    page.click('#smpDanawa'); page.wait_for_timeout(120)
    page.click('#btnAnalyze'); page.wait_for_timeout(300)
    over_after = page.evaluate("() => Object.keys(window.__SPEC__.state.overrides).length")
    s6 = snap(page)
    check('연속 분석 시 이전 보정 초기화', over_before >= 1 and over_after == 0, f"{over_before}->{over_after}")
    check('두 번째 분석은 새 상품', s6['ram'] == 16 and s6['inch'] == 14, f"{s6['ram']}/{s6['inch']}")

    # ---------- 10) A vs B ----------
    page.click('#btnBack'); page.wait_for_timeout(120)
    page.click('#modeCompare'); page.wait_for_timeout(200)
    check('비교 모드에서 B 입력창 열림', page.is_visible('#inpTextB'))
    page.click('#smpNaver'); page.wait_for_timeout(150)
    page.fill('#inpTextB', 'LG그램 14 14Z90S-GA5VK 인텔 코어 울트라5 125H 16GB LPDDR5X 512GB NVMe SSD\n35.5cm(14인치) WUXGA 350nit IPS\n윈도우11홈 / 1.19kg / 72Wh\n판매가 1,834,740원')
    page.fill('#inpPriceB', '1,834,740')
    for k in ['office', 'coding', 'travel']:
        page.click('#purposeIn [data-purpose="' + k + '"]')
    check('비교 모드 CTA 활성', not page.is_disabled('#btnAnalyze'))
    page.click('#btnAnalyze'); page.wait_for_timeout(500)
    cmp_rows = page.eval_on_selector_all('#resBody .cmpRow', 'e => e.length')
    rec = page.inner_text('#resBody .rec')
    check('비교표 렌더', cmp_rows >= 12, cmp_rows)
    check('A/B 추천 문구', ('A 추천' in rec or 'B 추천' in rec), rec[:60])
    page.wait_for_timeout(2800)
    page.screenshot(path=SHOT + 'laptop-v2-compare.png')

    # ---------- 11) 결과 카드 이미지 ----------
    page.click('#btnBack'); page.wait_for_timeout(120)
    page.click('#modeSingle'); page.wait_for_timeout(150)
    page.click('#smpNaver'); page.wait_for_timeout(120)
    page.click('#btnAnalyze'); page.wait_for_timeout(400)
    durl = page.evaluate("""() => { const S = window.__SPEC__; S.drawCard(S.result);
        return document.getElementById('cardCv').toDataURL('image/png'); }""")
    check('결과 카드 1080x1350 생성', durl.startswith('data:image/png') and len(durl) > 20000, len(durl))
    dims = page.evaluate("() => { const c = document.getElementById('cardCv'); return [c.width, c.height]; }")
    check('카드 크기 1080x1350', dims == [1080, 1350], dims)
    # 카드 PNG를 파일로 저장해 눈으로 확인
    page.evaluate("""() => { const S = window.__SPEC__; S.drawCard(S.result);
        const a = document.createElement('a'); a.id = 'dlCard';
        a.href = document.getElementById('cardCv').toDataURL('image/png');
        a.download = 'card.png'; document.body.appendChild(a); }""")
    try:
        with page.expect_download(timeout=4000) as dl:
            page.click('#btnImg')
        download = dl.value
        download.save_as(SHOT + 'laptop-v2-card.png')
        check('이미지 저장 버튼이 다운로드 실행', True, download.suggested_filename)
    except Exception as e:
        check('이미지 저장 버튼이 다운로드 실행', False, str(e)[:120])

    # ---------- 12) 오버플로 / 콘솔 / 요청 ----------
    check('390 가로 오버플로 0 (결과)', no_overflow(page, 390) == 0, no_overflow(page, 390))
    page.click('#btnBack'); page.wait_for_timeout(120)
    check('390 가로 오버플로 0 (입력)', no_overflow(page, 390) == 0, no_overflow(page, 390))
    page.set_viewport_size({'width': 360, 'height': 780})
    page.wait_for_timeout(200)
    check('360 가로 오버플로 0 (입력)', no_overflow(page, 360) == 0, no_overflow(page, 360))
    page.click('#btnAnalyze'); page.wait_for_timeout(400)
    check('360 가로 오버플로 0 (결과)', no_overflow(page, 360) == 0, no_overflow(page, 360))
    page.screenshot(path=SHOT + 'laptop-v2-360.png')
    page.set_viewport_size({'width': 390, 'height': 844})

    ext = [u for u in requests if u.startswith('http')]
    check('외부 네트워크 요청 0', len(ext) == 0, ext[:3])
    errs = [c for c in console if c[0] == 'error']
    check('console error 0', len(errs) == 0 and len(errors) == 0, (errs + errors)[:3])
    check('요청 실패 0', len(failed) == 0, failed[:3])

    # ---------- 13) 개인정보·직장명 ----------
    html = open(PATH, encoding='utf-8').read()
    leaks = [w for w in ['원광대', '전성호', '9479', 'jeonseongho', 'jseongho'] if w in html]
    check('개인정보·직장명 0건', len(leaks) == 0, leaks)

    # ---------- 14) 미리보기 화면 (입력 390) ----------
    page.click('#btnBack'); page.wait_for_timeout(150)
    page.screenshot(path=SHOT + 'laptop-v2-home.png')
    br.close()

print(json.dumps({'pass': len(res['pass']), 'fail': len(res['fail'])}, ensure_ascii=False))
for f in res['fail']:
    print('FAIL:', f['name'], '|', f['detail'][:160])
if not res['fail']:
    print('ALL PASS')
for x in res['pass']:
    print('  ok -', x['name'], ('| ' + x['detail'][:60]) if x['detail'] else '')
