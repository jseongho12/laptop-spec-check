"""노트북 사양 번역기 v3 — 단위 테스트 + 390x844 모바일 E2E 검증
- 파서: 램/SSD/VRAM 분리, GPU_TABLE↔정규식 동기화, 무게, CPU 연식 (Ryzen 3700U·i7-1065G7·Core 7 150U·스냅드래곤 X)
- 가격: 99,000원 붕괴 버그, 149/149만/149만9천, 1.2.3 차단, 실시간 미리보기
- 판정: macOS 게임 미지원, 함정 2개가 성능 등급을 덮어쓰지 않음, 스펙 정보 완성도
- 상태: 다시하기 완전 초기화, 12,000자 초과 안내
- 비교: 박빙에서 가성비 추천, 비교 카드(A·B) 저장
"""
import json, os, re
from playwright.sync_api import sync_playwright

ENV = {**os.environ, 'LD_LIBRARY_PATH': '/workspace/.libs'}
PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'index.html')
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
        cpu: P.cpu && P.cpu.label, year: P.cpu && P.cpu.year, ambiguous: P.cpu && !!P.cpu.ambiguous,
        ram: P.ram.gb, ssd: P.storage.gb, vram: P.vram, os: P.os.kind, inch: P.display.inch, gpu: P.gpu.kind,
        weight: P.weight, family: P.family && P.family.key,
        prices: P.prices.map(x => x.value), price: S.state.price,
        low: R.low, high: R.high, pv: R.pv && R.pv.label, conf: R.conf.level, can: R.canJudge,
        level: R.level, head: R.head, danger: R.danger, warn: R.warn,
        fits: R.fits, sel: R.sel, traps: R.traps.map(t => t.level + ':' + t.key),
        rows: document.querySelectorAll('#resBody .pRow').length,
        nums: document.querySelectorAll('#resBody .sc').length
      };
    }""")


def no_overflow(page):
    return page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")


def set_purposes(page, keys):
    """용도 칩을 원하는 조합으로 맞춘다 (이미 눌린 칩을 다시 누르면 해제되므로 상태를 보고 토글)."""
    cur = page.evaluate("() => window.__SPEC__.state.purposes.slice()")
    for k in cur:
        if k not in keys:
            page.click('#purposeIn [data-purpose="' + k + '"]')
    for k in keys:
        if k not in cur:
            page.click('#purposeIn [data-purpose="' + k + '"]')
    page.wait_for_timeout(80)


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

    # =====================================================
    # 0) 단위 테스트 — 파서
    # =====================================================
    unit = page.evaluate("""() => {
      const S = window.__SPEC__, out = {};
      const spec = t => { const P = S.parseSpec(t); return {ram:P.ram.gb, ssd:P.storage.gb, vram:P.vram,
        gpu:P.gpu.kind + '/' + (P.gpu.name||''), cpu:P.cpu&&P.cpu.label, year:P.cpu&&P.cpu.year,
        weight:P.weight, res:P.display.resLabel, os:P.os.kind, fam:P.family&&P.family.key}; };
      out.ram32 = spec('램 32GB / SSD 1TB / 윈도우11홈');
      out.ram32b = spec('32GB / 512GB SSD / 14인치 1.2kg');
      out.ram128 = spec('RAM 128GB / SSD 1TB');
      out.ddr = spec('DDR5 16GB x 2 / SSD 512GB');
      out.rtx4060 = spec('RTX 4060 8GB GDDR6 / SSD 512GB');
      out.rtx5050 = spec('RTX 5050 8GB / 16GB / 512GB');
      out.max = spec('램: 16GB / 최대 64GB / SSD 512GB');
      out.gram = spec('LG그램 14 14Z90S 인텔 코어 울트라5 125H 16GB 512GB SSD\\n14인치 / 0.99kg');
      out.ryzen = spec('AMD 라이젠 7 3700U 16GB 512GB');
      out.i7g7 = spec('인텔 코어 i7-1065G7 16GB 512GB');
      out.core7 = spec('Intel Core 7 150U 16GB 512GB');
      out.snap = spec('Snapdragon X Elite 16GB 512GB');
      out.uhd = spec('Intel UHD Graphics / 1920x1200 / 16.0인치 / 16GB / 512GB SSD');
      out.uhdres = out.uhd.res;
      // GPU_TABLE ↔ 정규식 동기화
      const keys = Object.keys(S.GPU_TABLE);
      out.gpuAll = keys.map(k => {
        const nm = S.GPU_TABLE[k].name;
        const P = S.parseSpec(nm + ' 16GB 512GB');
        return P.gpu.kind === 'dgpu' && P.gpu.name.indexOf(String(k)) >= 0;
      });
      out.gpuKeys = keys.length;
      // 판매가
      out.won = ['99000','149','149만','149만9000','149만 9천원','1,490,000','2,709,000원','100,000','1.2.3','1억2,000만']
        .map(t => [t, S.parseWon(t)]);
      // 라이젠 세대 문구
      const Rr = S.analyze(S.parseSpec('AMD 라이젠 7 3700U 16GB 512GB 윈도우11홈 판매가 59만원'), {price:590000});
      out.ryzenAdj = Rr.adj.filter(a => /세대|재고|년형/.test(a.label)).map(a => a.label);
      return out;
    }""")
    check('램 32GB / SSD 1TB → 램32·SSD1024', unit['ram32']['ram'] == 32 and unit['ram32']['ssd'] == 1024, unit['ram32'])
    check('32GB / 512GB SSD → 램32·SSD512', unit['ram32b']['ram'] == 32 and unit['ram32b']['ssd'] == 512, unit['ram32b'])
    check('RAM 128GB / SSD 1TB → 둘 다 분리', unit['ram128']['ram'] == 128 and unit['ram128']['ssd'] == 1024, unit['ram128'])
    check('DDR5 16GB x 2 → 램 32GB', unit['ddr']['ram'] == 32 and unit['ddr']['ssd'] == 512, unit['ddr'])
    check('RTX 4060 8GB GDDR6 → VRAM 8, SSD 512, 램 오인 없음',
          unit['rtx4060']['vram'] == 8 and unit['rtx4060']['ssd'] == 512 and unit['rtx4060']['ram'] is None, unit['rtx4060'])
    check('RTX 5050 인식', unit['rtx5050']['gpu'] == 'dgpu/RTX 5050', unit['rtx5050']['gpu'])
    check('GPU_TABLE 전 모델 인식(정규식 100% 동기화)', all(unit['gpuAll']) and unit['gpuKeys'] >= 20, unit['gpuAll'])
    check('램 최대 확장 64GB를 현재 램으로 오인하지 않음', unit['max']['ram'] == 16 and unit['max']['ssd'] == 512, unit['max'])
    check('0.99kg 초경량 무게 보존', unit['gram']['weight'] == 0.99, unit['gram']['weight'])
    check('라이젠 3700U → 2019년형', unit['ryzen']['year'] == 2019, unit['ryzen']['year'])
    check('라이젠 3700U에 “최신 세대” 가산 없음',
          not any('최신' in a for a in unit['ryzenAdj']) and any('구형' in a for a in unit['ryzenAdj']), unit['ryzenAdj'])
    check('i7-1065G7 인식', bool(unit['i7g7']['cpu']) and '1065G7' in unit['i7g7']['cpu'], unit['i7g7']['cpu'])
    check('Core 7 150U 인식', bool(unit['core7']['cpu']), unit['core7']['cpu'])
    check('스냅드래곤 X Elite 인식', bool(unit['snap']['cpu']), unit['snap']['cpu'])
    check('Intel UHD Graphics를 해상도 UHD로 오인하지 않음', unit['uhdres'] in (None, 'WUXGA (FHD+)'), unit['uhdres'])
    won = dict(unit['won'])
    check('99000 → 99,000원 (9억 뻥튀기 해결)', won['99000'] == 99000, won['99000'])
    check('149 → 149만원 · 149만 → 149만원', won['149'] == 1490000 and won['149만'] == 1490000, (won['149'], won['149만']))
    check('149만9000 → 1,499,000원', won['149만9000'] == 1499000, won['149만9000'])
    check('1.2.3 버전 표기는 금액 아님', won['1.2.3'] is None, won['1.2.3'])
    check('1,490,000 · 2,709,000원 · 100,000 원 단위', won['1,490,000'] == 1490000 and won['2,709,000원'] == 2709000 and won['100,000'] == 100000, won)

    # =====================================================
    # 1) 랜딩
    # =====================================================
    check('title', '이 노트북, 이 가격에 사도 될까?' in page.title(), page.title())
    check('CTA 비활성', page.is_disabled('#btnAnalyze'))
    check('용도 칩 8개', page.eval_on_selector_all('#purposeIn .pChip', 'e => e.length') == 8)
    box = page.eval_on_selector('#inpText', 'el => el.getBoundingClientRect().top + window.scrollY')
    check('입력창이 첫 화면 안(엄지 위치)', box < 430, box)
    page.screenshot(path=SHOT + 'laptop-v3-home.png')

    # =====================================================
    # 2) 판매가 실시간 미리보기
    # =====================================================
    page.fill('#inpPrice', '99000'); page.wait_for_timeout(150)
    prev = page.inner_text('#pricePrev')
    check('판매가 미리보기 “= 99,000원”', '99,000' in prev, prev)
    page.fill('#inpPrice', '149만'); page.wait_for_timeout(100)
    check('판매가 미리보기 “= 1,490,000원”', '1,490,000' in page.inner_text('#pricePrev'), page.inner_text('#pricePrev'))
    page.fill('#inpPrice', '1.2.3'); page.wait_for_timeout(100)
    check('1.2.3 입력 시 안내', '알아보지 못했' in page.inner_text('#pricePrev'), page.inner_text('#pricePrev'))
    page.fill('#inpPrice', '')

    # =====================================================
    # 3) 붙여넣기 + 12,000자 안내
    # =====================================================
    page.fill('#inpText', '')
    page.click('#btnPaste'); page.wait_for_timeout(250)
    check('붙여넣기 버튼 동작', len(page.input_value('#inpText')) > 40, len(page.input_value('#inpText')))
    page.evaluate("() => { window.__clip = 'A'.repeat(13000); }")
    page.fill('#inpText', '')
    page.click('#btnPaste'); page.wait_for_timeout(250)
    check('12,000자 초과 붙여넣기 안내', '12,000' in page.inner_text('#toast'), page.inner_text('#toast'))
    check('12,000자로 잘라 넣음', len(page.input_value('#inpText')) == 12000, len(page.input_value('#inpText')))
    page.evaluate("""() => { window.__clip = '삼성 갤럭시북5 프로 NT960QHA-K51AG 16인치 인텔 울트라5 16GB 1TB 윈도우11홈 판매가 2,709,000원'; }""")
    page.evaluate("() => { window.__clipDenied = true; }")
    page.fill('#inpText', '')
    page.click('#btnPaste'); page.wait_for_timeout(200)
    check('권한 거부 시 안내 + 포커스', '권한' in page.inner_text('#toast')
          and page.evaluate("() => document.activeElement.id") == 'inpText', page.inner_text('#toast'))
    page.evaluate("() => { window.__clipDenied = false; }")

    # =====================================================
    # 4) 네이버 샘플 — 제품군 가산 · 판정
    # =====================================================
    page.click('#smpNaver'); page.wait_for_timeout(200)
    check('샘플 판매가 자동 입력', page.input_value('#inpPrice') == '2,709,000', page.input_value('#inpPrice'))
    for k in ['office', 'coding', 'aaa']:
        page.click('#purposeIn [data-purpose="' + k + '"]')
    page.click('#btnAnalyze'); page.wait_for_timeout(400)
    s1 = snap(page)
    check('네이버 CPU/연식', s1['cpu'] == '코어 울트라5 226V' and s1['year'] == 2025, (s1['cpu'], s1['year']))
    check('네이버 램/SSD', s1['ram'] == 16 and s1['ssd'] == 1024, (s1['ram'], s1['ssd']))
    check('제품군 컨버터블 감지', s1['family'] == 'convertible', s1['family'])
    check('270.9만 → “비싼 편” 아님', s1['pv'] in ('적정 (상단)', '적정', '가성비 좋음'), (s1['pv'], s1['low'], s1['high']))
    check('스펙 정보 완성도 표기', '스펙 정보 완성도' in page.inner_text('#resBody'))
    check('“신뢰도” 명칭 제거', '신뢰도' not in page.inner_text('#resBody'))
    check('제품군 시세 분리 안내', '제품군' in page.inner_text('#priceCard, .priceCard'))
    check('용도 8행 · 숫자 점수 미노출', s1['rows'] == 8 and s1['nums'] == 0, (s1['rows'], s1['nums']))
    check('함정(개봉교체) 검출', 'danger:changed' in s1['traps'], s1['traps'])
    page.wait_for_timeout(2700)
    page.screenshot(path=SHOT + 'laptop-v3-result.png', full_page=False)

    # =====================================================
    # 5) 다시하기 완전 초기화 (이전 가격 잔존 버그)
    # =====================================================
    page.click('#btnRestart'); page.wait_for_timeout(300)
    st = page.evaluate("() => ({price: window.__SPEC__.state.price, priceB: window.__SPEC__.state.bPrice, mode: window.__SPEC__.state.mode, R: !!window.__SPEC__.state.R})")
    check('다시하기: 입력·가격·결과 초기화',
          page.input_value('#inpPrice') == '' and page.input_value('#inpText') == '' and st['price'] is None and st['R'] is False, st)
    check('다시하기: 후보 pill 제거', page.eval_on_selector_all('#priceCands .cand', 'e => e.length') == 0)
    check('다시하기: 단일 모드로 복귀', st['mode'] == 'single', st['mode'])
    page.screenshot(path=SHOT + 'laptop-v3-restart.png')

    # 이전 가격이 다음 분석에 남지 않는지: 텍스트만 새로 넣고 분석
    page.fill('#inpText', 'LG그램 14 14Z90S-GA5VK 인텔 코어 울트라5 125H 16GB 512GB SSD 14인치 WUXGA 1.19kg 윈도우11홈')
    page.click('#btnAnalyze'); page.wait_for_timeout(350)
    check('다음 분석에 이전 270.9만이 남지 않음', page.evaluate("() => window.__SPEC__.state.price") is None,
          page.evaluate("() => window.__SPEC__.state.price"))

    # =====================================================
    # 6) M4 맥북 — macOS 게임 미지원
    # =====================================================
    page.click('#btnRestart'); page.wait_for_timeout(250)
    page.click('#smpMac'); page.wait_for_timeout(150)
    set_purposes(page, ['office', 'coding', 'aaa'])
    page.click('#btnAnalyze'); page.wait_for_timeout(400)
    s4 = snap(page)
    check('M4 맥북 인식', s4['cpu'] == '애플 M4' and s4['ram'] == 16 and s4['ssd'] == 256, (s4['cpu'], s4['ram'], s4['ssd']))
    check('M4 배그 판정 부족(73점 충분 아님)', s4['fits']['aaa'] < 44, s4['fits']['aaa'])
    check('M4 헤드라인에 macOS 미지원', 'macOS' in s4['head'] and '미지원' in s4['head'], s4['head'])
    m4body = page.inner_text('#resBody')
    check('M4 용도표에 “미지원” 배지', '미지원' in m4body)
    check('M4 롤·발로란트 안내', '발로란트' in m4body)
    page.wait_for_timeout(2700)
    page.screenshot(path=SHOT + 'laptop-v3-m4.png')

    # =====================================================
    # 7) 고성능 게이밍 + 함정 2개 → 성능 등급 유지
    # =====================================================
    page.click('#btnRestart'); page.wait_for_timeout(250)
    page.fill('#inpText', 'ASUS ROG 스트릭스 G16 인텔 코어 울트라7 155H RTX 4070 8GB GDDR6 32GB DDR5 1TB NVMe SSD '
                          '16인치 WQXGA 165Hz 프리도스 SSD 1TB 개봉 교체 장착 판매가 189만원')
    page.fill('#inpPrice', '189만')
    page.click('#btnAnalyze'); page.wait_for_timeout(400)
    s7 = snap(page)
    check('프리도스+개봉교체 함정 2개 검출', s7['danger'] >= 2, s7['danger'])
    check('함정 2개여도 성능 등급은 부족으로 떨어지지 않음', s7['level'] <= 3, (s7['level'], s7['fits']))
    gbody = page.inner_text('#resBody')
    check('함정 pill만 유지', '함정' in gbody)

    # =====================================================
    # 8) A vs B 박빙 — 가성비 추천
    # =====================================================
    page.click('#btnRestart'); page.wait_for_timeout(250)
    page.click('#modeCompare'); page.wait_for_timeout(200)
    tight = page.evaluate("""() => {
      const S = window.__SPEC__;
      const base = '인텔 코어 울트라5 125H 16GB LPDDR5 512GB NVMe SSD 14인치 WUXGA 350nit IPS 윈도우11홈 1.2kg';
      const A = S.analyze(S.parseSpec('삼성 갤럭시북5 프로 ' + base), {purposes:['office'], price:1500000});
      const B = S.analyze(S.parseSpec('LG그램 ' + base), {purposes:['office'], price:900000});
      const d = S.compareDecision(A, B, ['office']);
      return {a:A.fits.office, b:B.fits.office, gap:d.gap, kind:d.kind, winner:d.winner};
    }""")
    check('3점 이내 + 가격 차 60만 → 가성비(B) 추천', tight['kind'] == 'value' and tight['winner'] == 'B', tight)

    page.click('#smpNaver'); page.wait_for_timeout(150)
    page.fill('#inpTextB', 'LG그램 14 14Z90S-GA5VK 인텔 코어 울트라5 125H 16GB LPDDR5X 512GB NVMe SSD\n'
                           '35.5cm(14인치) WUXGA 350nit IPS\n윈도우11홈 / 1.19kg / 72Wh\n판매가 1,834,740원')
    page.fill('#inpPriceB', '1,834,740')
    set_purposes(page, ['office', 'coding', 'travel'])
    check('비교 모드 CTA 활성', not page.is_disabled('#btnAnalyze'))
    page.click('#btnAnalyze'); page.wait_for_timeout(500)
    cmp_rows = page.eval_on_selector_all('#resBody .cmpRow', 'e => e.length')
    rec = page.inner_text('#resBody .rec')
    check('비교표 렌더', cmp_rows >= 13, cmp_rows)
    check('A/B 추천 문구', ('A 추천' in rec or 'B 추천' in rec or '성능은' in rec), rec[:70])
    page.wait_for_timeout(2700)
    page.screenshot(path=SHOT + 'laptop-v3-compare.png')

    # 비교 모드 카드 저장
    try:
        page.evaluate("""() => { const S = window.__SPEC__; S.drawCompareCard(S.result, S.resultB); }""")
        dims = page.evaluate("() => { const c = document.getElementById('cardCv'); return [c.width, c.height]; }")
        check('비교 카드 1080x1350', dims == [1080, 1350], dims)
        with page.expect_download(timeout=5000) as dl:
            page.click('#btnImg')
        d = dl.value
        d.save_as(SHOT + 'laptop-v3-compare-card.png')
        check('비교 모드에서 A·B 카드 저장', d.suggested_filename.startswith('노트북-비교-'), d.suggested_filename)
    except Exception as e:
        check('비교 모드에서 A·B 카드 저장', False, str(e)[:140])

    # 단일 카드 저장
    page.click('#btnRestart'); page.wait_for_timeout(250)
    page.click('#smpNaver'); page.wait_for_timeout(150)
    page.click('#btnAnalyze'); page.wait_for_timeout(350)
    try:
        with page.expect_download(timeout=5000) as dl:
            page.click('#btnImg')
        d = dl.value
        d.save_as(SHOT + 'laptop-v3-card.png')
        check('단일 결과 카드 저장', d.suggested_filename.startswith('노트북-판정-'), d.suggested_filename)
    except Exception as e:
        check('단일 결과 카드 저장', False, str(e)[:140])

    # =====================================================
    # 9) 판정 불가 · 오버플로 · 콘솔 · 개인정보
    # =====================================================
    page.click('#btnRestart'); page.wait_for_timeout(250)
    page.fill('#inpText', '삼성 15인치 노트북 팝니다. 상태 좋아요. 거의 안 썼어요. 62만원에 드려요')
    page.click('#btnAnalyze'); page.wait_for_timeout(350)
    s5 = snap(page)
    check('정보 부족 시 판정 보류', s5['can'] is False and s5['pv'] is None, (s5['can'], s5['pv']))
    check('“정보 부족으로 가격 판단 어려움” 표기', '정보 부족으로 가격 판단 어려움' in page.inner_text('#resBody'))

    check('390 가로 오버플로 0 (결과)', no_overflow(page) == 0, no_overflow(page))
    page.click('#btnRestart'); page.wait_for_timeout(200)
    check('390 가로 오버플로 0 (입력)', no_overflow(page) == 0, no_overflow(page))
    page.set_viewport_size({'width': 360, 'height': 780})
    page.wait_for_timeout(200)
    check('360 가로 오버플로 0 (입력)', no_overflow(page) == 0, no_overflow(page))
    page.click('#smpNaver'); page.wait_for_timeout(150)
    page.click('#btnAnalyze'); page.wait_for_timeout(400)
    check('360 가로 오버플로 0 (결과)', no_overflow(page) == 0, no_overflow(page))
    page.screenshot(path=SHOT + 'laptop-v3-360.png')
    page.set_viewport_size({'width': 390, 'height': 844})

    ext = [u for u in requests if u.startswith('http')]
    check('외부 네트워크 요청 0', len(ext) == 0, ext[:3])
    errs = [c for c in console if c[0] == 'error']
    check('console error 0', len(errs) == 0 and len(errors) == 0, (errs + errors)[:3])
    check('요청 실패 0', len(failed) == 0, failed[:3])

    html = open(PATH, encoding='utf-8').read()
    leaks = [w for w in ['원광대', '전성호', '9479', 'jeonseongho', 'jseongho'] if w in html]
    check('개인정보·직장명 0건', len(leaks) == 0, leaks)

    page.click('#btnRestart'); page.wait_for_timeout(200)
    page.screenshot(path=SHOT + 'laptop-v3-home.png')
    br.close()

print(json.dumps({'pass': len(res['pass']), 'fail': len(res['fail'])}, ensure_ascii=False))
for f in res['fail']:
    print('FAIL:', f['name'], '|', f['detail'][:200])
if not res['fail']:
    print('ALL PASS')
for x in res['pass']:
    print('  ok -', x['name'], ('| ' + x['detail'][:70]) if x['detail'] else '')
