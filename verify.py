"""노트북 사양 번역기 v3.2 — 단위 테스트 + 390x844 모바일 E2E 검증
- 파서: 램/SSD/VRAM 분리, GPU_TABLE↔정규식 동기화, 무게, CPU 연식 (Ryzen 3700U·i7-1065G7·Core 7 150U·스냅드래곤 X)
- 가격: 99,000원 붕괴 버그, 149/149만/149만9천, 1.2.3 차단, 실시간 미리보기
- 판정: macOS 게임 미지원, 주의 항목이 성능 등급을 덮어쓰지 않음, 스펙 정보 완성도
- 상태: 다시하기 완전 초기화, 12,000자 초과 안내
- 비교: 박빙에서 가성비 추천, 비교 카드(A·B) 저장
- v3.1: [주의 N ▾] 배지 클릭 펼침·접힘, 패널 내용, “해당 부품 보기” 스크롤+자동 펼침, 비교 모드 A·B 배지
- v3.2: [붙여넣기][지우기] 항상 나란히(빈 입력은 disabled), 용도 6종·3열×2줄 고정(390·360),
  샘플에서 'i7만 적힘' 제거, 배지·패널 용어 '주의 N' 하나로 통일, 패널은 🔴 추가 비용·A/S 주의 / 🟡 사양 확인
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
    # 0-b) P0 회귀 (v3.3) — 램 최대 용량 분리 · 360 제품군 오인 · ARM 윈도우 문구
    # =====================================================
    p0 = page.evaluate("""() => {
      const S = window.__SPEC__;
      const g = t => { const P = S.parseSpec(t);
        return {ram:P.ram.gb, max:P.ram.max === undefined ? null : P.ram.max, ssd:P.storage.gb,
                fam:P.family && P.family.key}; };
      const out = {
        paren32:  g('RAM 16GB (최대 32GB) / SSD 512GB / 윈도우11홈'),
        paren64:  g('램 16GB (최대 64GB) SSD 512GB'),
        onboard:  g('메모리 16GB (최대 32GB, 온보드) / SSD 1TB'),
        onboard2: g('RAM 16GB (온보드) / SSD 512GB'),
        slash64:  g('램: 16GB / 최대 64GB / SSD 512GB'),
        i7_1360p: g('LG그램 16 16Z90S 인텔 코어 i7-1360P 16GB 512GB 1360 x 768'),
        res1360:  g('16GB 512GB 1360 x 768'),
        pro360:   g('삼성 갤럭시북5 프로360 NT960QHA 16GB 1TB'),
        x360:     g('HP Envy x360 15 16GB 512GB'),
        gram360:  g('LG그램 360 16T90R 16GB 512GB'),
        hz360:    g('RTX 4060 360Hz 16GB 512GB')
      };
      const armP = S.parseSpec('스냅드래곤 X Elite 16GB 512GB 윈도우11홈');
      const arm = S.analyze(armP, {purposes:['office','aaa'], price:1500000});
      out.arm = {os: arm.osKind, head: arm.head, aaa: arm.osUnsup.aaa, soft: !!arm.osSoft,
                 adj: arm.adj.map(a => a.label)};
      const mac = S.analyze(S.parseSpec('애플 맥북 프로 14 M4 16GB 512GB'), {purposes:['office','aaa'], price:2000000});
      out.mac = {head: mac.head, aaa: mac.osUnsup.aaa, soft: !!mac.osSoft};
      const i7R = S.analyze(S.parseSpec('LG그램 16 16Z90S 인텔 코어 i7-1360P 16GB 512GB 1920x1200'), {price:1390000});
      out.i7 = {fam: i7R.family && i7R.family.key, adj: i7R.adj.map(a => a.label), low: i7R.low, high: i7R.high};
      return out;
    }""")
    check('P0 램: “RAM 16GB (최대 32GB)” → 실제 장착 16GB', p0['paren32']['ram'] == 16, p0['paren32'])
    check('P0 램: 괄호 최대 용량은 확장값(32GB)으로 분리', p0['paren32']['max'] == 32, p0['paren32'])
    check('P0 램: “(최대 64GB)” 괄호형 → 16GB · SSD 512GB',
          p0['paren64']['ram'] == 16 and p0['paren64']['ssd'] == 512, p0['paren64'])
    check('P0 램: “16GB (최대 32GB, 온보드)” → 16GB · SSD 1TB',
          p0['onboard']['ram'] == 16 and p0['onboard']['ssd'] == 1024, p0['onboard'])
    check('P0 램: “(온보드)” 괄호만 있어도 16GB', p0['onboard2']['ram'] == 16, p0['onboard2'])
    check('P0 램: 기존 “램: 16GB / 최대 64GB” 계속 16GB', p0['slash64']['ram'] == 16, p0['slash64'])
    check('P0 제품군: i7-1360P(+1360x768) → 컨버터블 아님',
          p0['i7_1360p']['fam'] != 'convertible' and p0['i7']['fam'] != 'convertible' and p0['res1360']['fam'] != 'convertible',
          (p0['i7_1360p']['fam'], p0['i7']['fam'], p0['res1360']['fam']))
    check('P0 제품군: i7-1360P에 컨버터블 +30만 가산 없음',
          not any('컨버터블' in a for a in p0['i7']['adj']), p0['i7']['adj'])
    check('P0 제품군: 프로360·x360·그램360·360Hz',
          p0['pro360']['fam'] == 'convertible' and p0['x360']['fam'] == 'convertible'
          and p0['gram360']['fam'] == 'convertible' and p0['hz360']['fam'] != 'convertible',
          (p0['pro360']['fam'], p0['x360']['fam'], p0['gram360']['fam'], p0['hz360']['fam']))
    check('P0 OS: 스냅드래곤+윈도우11 헤드라인이 ARM 윈도우 기준',
          p0['arm']['os'] == 'windows' and 'ARM' in p0['arm']['head'] and 'macOS' not in p0['arm']['head'], p0['arm']['head'])
    check('P0 OS: ARM 안내 문구에 macOS 없음',
          'macOS' not in p0['arm']['aaa'] and '제한' in p0['arm']['aaa'], p0['arm']['aaa'])
    check('P0 OS: M4 맥북은 여전히 macOS 미지원',
          'macOS' in p0['mac']['head'] and '미지원' in p0['mac']['head'] and not p0['mac']['soft'], p0['mac']['head'])

    # =====================================================
    # 1) 랜딩
    # =====================================================
    check('title', '이 노트북, 이 가격에 사도 될까?' in page.title(), page.title())
    check('CTA 비활성', page.is_disabled('#btnAnalyze'))
    chips = page.evaluate("""() => {
      const cs = [...document.querySelectorAll('#purposeIn .pChip')];
      const rows = [...new Set(cs.map(c => Math.round(c.getBoundingClientRect().top)))];
      return {n: cs.length, rows: rows.length, texts: cs.map(c => c.textContent),
              clip: cs.filter(c => c.scrollWidth > c.clientWidth + 1).map(c => c.textContent)};
    }""")
    check('용도 칩 6개', chips['n'] == 6, chips['n'])
    check('용도 칩 목록 (코딩·AI 통합)',
          chips['texts'] == ['사무·인강', '코딩·AI', '롤·게임', '배그·고사양', '영상편집', '출장·휴대'], chips['texts'])
    check('용도 칩 2줄 고정 (390)', chips['rows'] == 2, chips['rows'])
    check('용도 칩 글자 잘림 0 (390)', chips['clip'] == [], chips['clip'])
    smp = page.evaluate("() => [...document.querySelectorAll('.smpRow .smp')].map(b => b.textContent.trim())")
    check("샘플에서 'i7만 적힘' 제거", ('i7' not in ''.join(smp)) and len(smp) == 5, smp)
    check('샘플 = 실구매 대표 5개', smp == ['갤럭시북5', '사무·인강', 'M4 맥북', '게이밍', '주의 상품'], smp)
    # 선택해 굵어져도 2줄을 넘지 않는지 (390 / 360, 6개 전부 선택)
    for k in ['office', 'coding', 'lol', 'aaa', 'edit', 'travel']:
        page.click('#purposeIn [data-purpose="' + k + '"]')
    page.wait_for_timeout(140)
    chip390 = page.evaluate("""() => {
      const cs = [...document.querySelectorAll('#purposeIn .pChip')];
      return {rows: new Set(cs.map(c => Math.round(c.getBoundingClientRect().top))).size,
              clip: cs.filter(c => c.scrollWidth > c.clientWidth + 1).map(c => c.textContent),
              pressed: cs.filter(c => c.getAttribute('aria-pressed') === 'true').length};
    }""")
    check('칩 6개 전부 선택해도 2줄 고정 (390)', chip390['rows'] == 2 and chip390['pressed'] == 6, chip390)
    check('칩 6개 선택 시 글자 잘림 0 (390)', chip390['clip'] == [], chip390['clip'])
    page.set_viewport_size({'width': 360, 'height': 780}); page.wait_for_timeout(160)
    chip360 = page.evaluate("""() => {
      const cs = [...document.querySelectorAll('#purposeIn .pChip')];
      return {rows: new Set(cs.map(c => Math.round(c.getBoundingClientRect().top))).size,
              clip: cs.filter(c => c.scrollWidth > c.clientWidth + 1).map(c => c.textContent)};
    }""")
    check('칩 6개 선택해도 2줄 고정 (360)', chip360['rows'] == 2, chip360)
    check('칩 6개 선택 시 글자 잘림 0 (360)', chip360['clip'] == [], chip360['clip'])
    page.set_viewport_size({'width': 390, 'height': 844}); page.wait_for_timeout(160)
    for k in ['office', 'coding', 'lol', 'aaa', 'edit', 'travel']:
        page.click('#purposeIn [data-purpose="' + k + '"]')
    page.wait_for_timeout(120)
    bt0 = page.evaluate("""() => {
      const c = document.getElementById('btnClearA'), p = document.getElementById('btnPaste');
      const cr = c.getBoundingClientRect(), pr = p.getBoundingClientRect();
      return {vis: cr.width > 0 && cr.height > 0, dis: c.disabled,
              side: Math.abs(cr.top - pr.top) <= 1 && pr.right <= cr.left + 1,
              gap: Math.round(cr.left - pr.right), h: [Math.round(pr.height), Math.round(cr.height)]};
    }""")
    check('지우기 버튼: 빈 입력에서도 자리 고정 + 비활성', bt0['vis'] is True and bt0['dis'] is True, bt0)
    check('[붙여넣기] [지우기] 나란히 고정 (390)', bt0['side'] is True and 0 <= bt0['gap'] <= 10 and bt0['h'] == [32, 32], bt0)
    box = page.eval_on_selector('#inpText', 'el => el.getBoundingClientRect().top + window.scrollY')
    check('입력창이 첫 화면 안(엄지 위치)', box < 430, box)
    page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(220)
    page.screenshot(path=SHOT + 'laptop-v3-home.png')
    page.screenshot(path=SHOT + 'laptop-v32-home.png')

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
    check('용도 6행 · 숫자 점수 미노출', s1['rows'] == 6 and s1['nums'] == 0, (s1['rows'], s1['nums']))
    check('주의(개봉교체) 검출', 'danger:changed' in s1['traps'], s1['traps'])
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
    # 6-b) P0 회귀 E2E — LG그램 i7-1360P가 컨버터블로 오인되지 않는지(화면 기준)
    # =====================================================
    page.click('#btnRestart'); page.wait_for_timeout(250)
    page.fill('#inpText', 'LG그램 16 16Z90S-GA5VK 인텔 코어 i7-1360P 16GB 512GB SSD 16인치 1920x1200 윈도우11홈 1.19kg')
    page.fill('#inpPrice', '139만')
    page.click('#btnAnalyze'); page.wait_for_timeout(450)
    p0e = page.evaluate("""() => { const R = window.__SPEC__.result;
      return {fam: R.family && R.family.key, low: R.low, high: R.high,
              adj: R.adj.map(a => a.label), body: document.getElementById('resBody').innerText}; }""")
    check('P0 E2E: i7-1360P 그램 = 프리미엄 경량(컨버터블 아님)', p0e['fam'] == 'premium', (p0e['fam'], p0e['adj']))
    check('P0 E2E: 결과 화면에 “컨버터블” 가산 표기 없음', '컨버터블' not in p0e['body'], p0e['adj'])

    # =====================================================
    # 7) 고성능 게이밍 + 함정 2개 → 성능 등급 유지
    # =====================================================
    page.click('#btnRestart'); page.wait_for_timeout(250)
    page.fill('#inpText', 'ASUS ROG 스트릭스 G16 인텔 코어 울트라7 155H RTX 4070 8GB GDDR6 32GB DDR5 1TB NVMe SSD '
                          '16인치 WQXGA 165Hz 프리도스 SSD 1TB 개봉 교체 장착 판매가 189만원')
    page.fill('#inpPrice', '189만')
    page.click('#btnAnalyze'); page.wait_for_timeout(400)
    s7 = snap(page)
    check('프리도스+개봉교체 주의 2개 검출', s7['danger'] >= 2, s7['danger'])
    check('주의 2개여도 성능 등급은 부족으로 떨어지지 않음', s7['level'] <= 3, (s7['level'], s7['fits']))
    gbody = page.inner_text('#resBody')
    check('배지·본문 용어가 “주의 N” 하나로 통일', bool(re.search(r'주의 \d', gbody)) and '함정' not in gbody and '확인 ' not in gbody,
          gbody[:120].replace('\n', ' '))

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
    # 8-b) v3.1 — [주의 N ▾] 배지 클릭 펼침 + 상품 설명 지우기
    # =====================================================
    page.click('#btnRestart'); page.wait_for_timeout(280)
    check('지우기 버튼: A·B 각각 존재', page.eval_on_selector_all('#btnClearA, #btnClearB', 'e => e.length') == 2)
    page.click('#smpCoupang'); page.wait_for_timeout(220)
    bt1 = page.evaluate("""() => {
      const c = document.getElementById('btnClearA'), p = document.getElementById('btnPaste');
      const cr = c.getBoundingClientRect(), pr = p.getBoundingClientRect();
      return {vis: cr.width > 0, dis: c.disabled, side: Math.abs(cr.top - pr.top) <= 1 && pr.right <= cr.left + 1};
    }""")
    check('지우기 버튼: 설명이 있으면 활성', bt1['vis'] is True and bt1['dis'] is False, bt1)
    check('지우기 버튼: 내용이 생겨도 자리 안 움직임', bt1['side'] is True, bt1)
    check('주의 배지: 입력 단계에선 보이지 않음', not page.is_visible('#warnBtnA'), page.inner_text('#resBody')[:40])
    page.click('#btnAnalyze'); page.wait_for_timeout(420)

    b0 = page.evaluate(r"""() => { const b = document.getElementById('warnBtnA'), p = document.getElementById('warnPanelA');
      if(!b || !p) return {none: true};
      return {tag: b.tagName.toLowerCase(), txt: b.innerText.replace(/\s+/g, ''),
              exp: b.getAttribute('aria-expanded'), ctl: b.getAttribute('aria-controls'),
              hidden: p.hidden, items: document.querySelectorAll('#warnPanelA .wpItem').length,
              inCard: !!document.querySelector('.verdict #warnPanelA'),
              danger: window.__SPEC__.state.R.danger, warn: window.__SPEC__.state.R.warn,
              cursor: getComputedStyle(b).cursor}; }""")
    check('주의 배지 = <button> (주의 N ▾)',
          b0.get('tag') == 'button' and re.fullmatch(r'주의\d+▾', b0.get('txt', '')) is not None
          and b0.get('exp') == 'false' and b0.get('ctl') == 'warnPanelA' and b0.get('cursor') == 'pointer', b0)
    check('배지 숫자 = 전체 감지 건수(추가비용+사양)',
          b0.get('txt', '').replace('▾', '') == '주의' + str(b0.get('items', -1)), (b0.get('txt'), b0.get('items')))
    check('배지 클릭 전엔 패널 접힘', b0.get('hidden') is True, b0.get('hidden'))
    check('패널은 요약 카드 안에 있음', b0.get('inCard') is True)
    check('패널에 감지된 주의·경고 항목', b0.get('items', 0) >= 4, b0.get('items'))

    page.click('#warnBtnA'); page.wait_for_timeout(280)
    o1 = page.evaluate(r"""() => { const b = document.getElementById('warnBtnA'), p = document.getElementById('warnPanelA');
      const rc = p.getBoundingClientRect(), bt = b.getBoundingClientRect();
      return {exp: b.getAttribute('aria-expanded'), txt: b.innerText.replace(/\s+/g, ''), hidden: p.hidden,
              panel: p.innerText, above: rc.top >= bt.top, w: rc.width,
              heads: [...p.querySelectorAll('.wpGroupHead')].map(h => h.innerText.replace(/\s+/g, ' ').trim()),
              links: [...p.querySelectorAll('.wpGo')].map(x => x.getAttribute('data-goto'))} }""")
    check('배지 클릭 → 패널 펼침 (▴)',
          o1['exp'] == 'true' and o1['hidden'] is False and '▴' in o1['txt'], (o1['exp'], o1['txt'], o1['hidden']))
    check('패널에 실제 주의 이유 + 설명',
          '윈도우가 없어요' in o1['panel'] and '15~20만원' in o1['panel'] and '임의 개봉·부품 교체' in o1['panel'],
          o1['panel'][:90].replace('\n', ' '))
    check('패널 = 🔴 추가 비용·A/S 주의 / 🟡 사양 확인 두 묶음',
          len(o1['heads']) == 2 and o1['heads'][0].startswith('🔴 추가 비용·A/S 주의')
          and o1['heads'][1].startswith('🟡 사양 확인'), o1['heads'])
    check('패널 안 “함정·확인” 용어 없음', '함정' not in o1['panel'] and '확인 N' not in o1['panel'])
    check('패널이 배지·헤드라인 아래에 표시', o1['above'] is True and o1['w'] > 200, (o1['above'], o1['w']))
    check('항목마다 “해당 부품 보기 →” 링크',
          len(o1['links']) == b0['items'] and sum(1 for x in o1['links'] if str(x).isdigit()) >= 3
          and all(str(x).isdigit() or x == 'price' for x in o1['links']), o1['links'])
    page.evaluate("() => { const v = document.querySelector('.verdict'); window.scrollTo(0, v.getBoundingClientRect().top + window.scrollY - 56); }")
    page.wait_for_timeout(2900)
    page.screenshot(path=SHOT + 'laptop-v31-warn-open.png')
    page.screenshot(path=SHOT + 'laptop-v32-warn.png')

    go = page.evaluate("""() => { const b = [...document.querySelectorAll('#warnPanelA .wpGo')].find(x => x.innerText.indexOf('해당 부품 보기') === 0);
      return {txt: b.innerText, to: b.getAttribute('data-goto')}; }""")
    check('링크 문구 “해당 부품 보기 →”', go['txt'] == '해당 부품 보기 →', go)
    page.click('#warnPanelA .wpGo[data-goto="6"]'); page.wait_for_timeout(750)
    gp = page.evaluate("""() => { const rows = [...document.querySelectorAll('#resBody .specs .srow')];
      const rc = rows[5].getBoundingClientRect();
      return {open: rows[5].open, top: Math.round(rc.top), y: Math.round(window.scrollY)}; }""")
    check('“해당 부품 보기” → OS 부품 자동 펼침', gp['open'] is True, gp)
    check('“해당 부품 보기” → 그 부품으로 스크롤', gp['y'] > 200 and 0 <= gp['top'] <= 160, gp)

    # 패널 연 상태에서도 390/360 가로 오버플로 0
    page.evaluate("() => window.scrollTo(0, 0)"); page.wait_for_timeout(120)
    check('패널 펼친 채 390 오버플로 0', no_overflow(page) == 0, no_overflow(page))
    page.set_viewport_size({'width': 360, 'height': 780}); page.wait_for_timeout(200)
    check('패널 펼친 채 360 오버플로 0', no_overflow(page) == 0, no_overflow(page))
    page.set_viewport_size({'width': 390, 'height': 844}); page.wait_for_timeout(200)

    page.click('#warnBtnA'); page.wait_for_timeout(220)
    c1 = page.evaluate(r"() => ({hidden: document.getElementById('warnPanelA').hidden, txt: document.getElementById('warnBtnA').innerText.replace(/\\s+/g,'')})")
    check('배지 다시 클릭 → 접힘 (▾)', c1['hidden'] is True and '▾' in c1['txt'], c1)

    # 주의 0이면 배지·패널 자체가 없다
    page.click('#btnRestart'); page.wait_for_timeout(250)
    page.click('#smpDanawa'); page.wait_for_timeout(200)
    page.click('#btnAnalyze'); page.wait_for_timeout(420)
    nz = page.evaluate("""() => { const R = window.__SPEC__.state.R;
      return {total: R.danger + R.warn, danger: R.danger, warn: R.warn, btn: document.querySelectorAll('#warnBtnA').length,
              panel: document.querySelectorAll('#warnPanelA').length}; }""")
    check('주의 0이면 배지·패널 미노출', nz['total'] == 0 and nz['btn'] == 0 and nz['panel'] == 0, nz)

    # ---- 비교 모드: A·B 배지 각각 클릭 가능 ----
    page.click('#btnRestart'); page.wait_for_timeout(250)
    page.click('#modeCompare'); page.wait_for_timeout(220)
    btcmp = page.evaluate("""() => {
      const r = id => document.getElementById(id).getBoundingClientRect();
      const same = (p, c) => Math.abs(r(p).top - r(c).top) <= 1 && r(p).right <= r(c).left + 1;
      return {a: same('btnPaste', 'btnClearA'), b: same('btnPasteB', 'btnClearB'),
              h: [Math.round(r('btnPaste').height), Math.round(r('btnClearA').height)],
              aH: document.querySelector('#cardA h2').textContent.trim(),
              bH: document.querySelector('#cardB h2').textContent.trim(),
              aDis: document.getElementById('btnClearA').disabled,
              bDis: document.getElementById('btnClearB').disabled};
    }""")
    check('비교 모드 A·B 모두 [붙여넣기][지우기] 나란히',
          btcmp['a'] is True and btcmp['b'] is True and btcmp['h'] == [32, 32], btcmp)
    check('비교 모드 카드 헤더가 단일 모드와 동일',
          btcmp['aH'] == '상품 설명' and btcmp['bH'] == '상품 설명', (btcmp['aH'], btcmp['bH']))
    check('비교 모드 빈 칸 지우기 비활성', btcmp['aDis'] is True and btcmp['bDis'] is True, btcmp)
    page.fill('#inpText', 'LG그램 16ZD90TL-GX56K 루나레이크 U5 8G 256G 프리도스 SSD 256GB 개봉 교체 판매가 129.9만원')
    page.fill('#inpTextB', '삼성 갤럭시북5 15인치 셀러론 4GB 128GB HDD 프리도스 판매가 49만원')
    page.click('#btnAnalyze'); page.wait_for_timeout(520)
    cb = page.evaluate(r"""() => { const a = document.getElementById('warnBtnA'), b = document.getElementById('warnBtnB');
      const row = [...document.querySelectorAll('#resBody .cmpRow')].map(r => r.querySelector('.k').textContent);
      return {a: !!a, b: !!b, at: a && a.tagName.toLowerCase(), bt: b && b.tagName.toLowerCase(),
              atxt: a && a.innerText.replace(/\s+/g, ''), btxt: b && b.innerText.replace(/\s+/g, ''),
              rowK: row, ah: document.getElementById('warnPanelA').hidden, bh: document.getElementById('warnPanelB').hidden,
              acmp: document.getElementById('warnPanelA').classList.contains('cmpWarn')}; }""")
    check('비교 모드 A·B 주의 배지 모두 버튼', cb['at'] == 'button' and cb['bt'] == 'button', cb)
    check('비교 모드 배지도 “주의 N” 동일 표기',
          re.fullmatch(r'주의\d+▾', cb['atxt'] or '') is not None and re.fullmatch(r'주의\d+▾', cb['btxt'] or '') is not None,
          (cb['atxt'], cb['btxt']))
    check('비교표 행 이름 = 주의 (함정 없음)', '주의' in cb['rowK'] and '함정' not in cb['rowK'], cb['rowK'])
    page.click('#warnBtnA'); page.wait_for_timeout(240)
    check('비교 모드 A 배지 클릭 → 펼침', page.evaluate("() => !document.getElementById('warnPanelA').hidden") is True)
    page.click('#warnBtnB'); page.wait_for_timeout(240)
    cbb = page.evaluate("""() => ({a: document.getElementById('warnPanelA').hidden,
      b: document.getElementById('warnPanelB').hidden,
      btxt: document.getElementById('warnPanelB').innerText})""")
    check('비교 모드 B 배지 클릭 → B 패널 펼침 + A 접힘', cbb['b'] is False and cbb['a'] is True, (cbb['a'], cbb['b']))
    check('비교 모드 패널도 실제 이유 표시', '윈도우가 없어요' in cbb['btxt'], cbb['btxt'][:60].replace('\n', ' '))
    page.wait_for_timeout(2600)
    page.screenshot(path=SHOT + 'laptop-v31-compare-warn.png')

    # ---- 상품 설명 지우기 ----
    page.click('#btnRestart'); page.wait_for_timeout(260)
    page.click('#smpNaver'); page.wait_for_timeout(280)
    st0 = page.evaluate("""() => ({text: document.querySelector('#inpText').value.trim().length,
      price: document.querySelector('#inpPrice').value,
      cands: document.querySelectorAll('#priceCands .cand').length,
      prev: document.getElementById('pricePrev').className,
      clearVis: !document.getElementById('btnClearA').disabled})""")
    check('지우기 전: 설명·판매가·본문 금액 후보·미리보기 있음',
          st0['text'] > 10 and st0['price'] != '' and st0['cands'] >= 1 and 'on' in st0['prev'] and st0['clearVis'], st0)
    page.click('#btnClearA'); page.wait_for_timeout(280)
    st1 = page.evaluate("""() => { const S = window.__SPEC__; return {
      text: document.querySelector('#inpText').value, price: document.querySelector('#inpPrice').value,
      cands: document.querySelectorAll('#priceCands .cand').length,
      prev: document.getElementById('pricePrev').className,
      prevTxt: document.getElementById('pricePrev').textContent,
      statePrice: S.state.price, P: !!S.state.P, R: !!S.state.R,
      cta: document.getElementById('btnAnalyze').disabled,
      focus: document.activeElement.id,
      clearVis: !document.getElementById('btnClearA').disabled}; }""")
    check('지우기: 설명·판매가·후보·미리보기 모두 초기화',
          st1['text'] == '' and st1['price'] == '' and st1['cands'] == 0 and 'on' not in st1['prev']
          and st1['prevTxt'] == '' and st1['statePrice'] is None, st1)
    check('지우기: 입력칸 포커스 + 분석 버튼 비활성', st1['focus'] == 'inpText' and st1['cta'] is True, (st1['focus'], st1['cta']))
    check('지우기: 이전 판정 데이터도 비움', st1['P'] is False and st1['R'] is False, (st1['P'], st1['R']))
    check('지우기: 버튼 다시 비활성(흐리게)', st1['clearVis'] is False, st1['clearVis'])

    # 비교 모드 B 지우기 — B만 비우고 A는 유지
    page.click('#modeCompare'); page.wait_for_timeout(220)
    page.fill('#inpText', '삼성 갤럭시북5 프로 NT960QHA-K51AG 인텔 울트라5 226V 16GB 1TB 윈도우11홈 판매가 2,709,000원')
    page.fill('#inpTextB', 'LG그램 14 14Z90S-GA5VK 인텔 코어 울트라5 125H 16GB 512GB 윈도우11홈 판매가 183만원')
    page.fill('#inpPriceB', '1,834,740'); page.wait_for_timeout(200)
    check('B 지우기 버튼 활성', page.is_enabled('#btnClearB'), page.is_enabled('#btnClearB'))
    page.click('#btnClearB'); page.wait_for_timeout(280)
    st2 = page.evaluate("""() => { const S = window.__SPEC__; return {
      aText: document.querySelector('#inpText').value.trim().length,
      bText: document.querySelector('#inpTextB').value, bPrice: document.querySelector('#inpPriceB').value,
      candsB: document.querySelectorAll('#priceCandsB .cand').length,
      bState: S.state.bPrice, cta: document.getElementById('btnAnalyze').disabled,
      focus: document.activeElement.id, clearVis: !document.getElementById('btnClearB').disabled}; }""")
    check('B 지우기: B 설명·판매가·후보만 초기화',
          st2['bText'] == '' and st2['bPrice'] == '' and st2['candsB'] == 0 and st2['bState'] is None, st2)
    check('B 지우기: A 입력은 유지', st2['aText'] > 10, st2['aText'])
    check('B 지우기: B 칸 포커스 + 비교 버튼 비활성', st2['focus'] == 'inpTextB' and st2['cta'] is True, (st2['focus'], st2['cta']))
    check('B 지우기 버튼 비활성으로 돌아감', st2['clearVis'] is False, st2['clearVis'])

    page.click('#modeSingle'); page.wait_for_timeout(220)
    page.click('#btnAnalyze'); page.wait_for_timeout(420)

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
