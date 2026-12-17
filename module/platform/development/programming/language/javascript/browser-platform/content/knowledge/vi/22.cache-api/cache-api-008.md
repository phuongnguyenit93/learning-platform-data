# Quản lý phiên bản, tuổi dữ liệu và xóa cache cũ

> **Trọng tâm bài học:** Tách danh tính của một bộ tài nguyên, điều kiện còn dùng được của từng dữ liệu và quyền dọn bản cũ thành ba quyết định riêng. **Nguyên tắc cốt lõi:** Chuẩn bị bản thay thế trước khi chuyển người đọc, giữ bản đã kiểm chứng gần nhất, và chỉ dọn đúng tên đã xem trước rồi xác nhận lại ở thời điểm thực hiện.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt phiên bản ứng dụng, tên cache, schema của metadata và tuổi của một bản dữ liệu.
2. Thiết kế quy trình chuẩn bị, kiểm tra, chuyển bản đang dùng và giữ một bản quay lại mà không dựa vào thứ tự tên.
3. Tính tuổi bằng đồng hồ được tiêm vào, xử lý đúng biên hết hạn và không đồng nhất hết hạn với đã bị xóa.
4. Lập kế hoạch dọn có phạm vi tên cụ thể, có hạn dùng, có bản xem trước và có xác nhận riêng.
5. Đọc kết quả dọn theo từng tên, bảo toàn bản đang dùng, bản dự phòng, phiên bản chưa hiểu và dữ liệu ngoài phạm vi.
6. Tách bằng chứng từ mô hình RAM khỏi hành vi CacheStorage, nhiều tab, I/O, thu hồi lưu trữ và trình duyệt thật.

## 1. Một lần nâng cấp có bốn lời hứa khác nhau

Giả sử ứng dụng học tập có một bộ tài nguyên công khai gồm `outline.txt` và `lesson.txt`. Bản `v2` đang được giao diện chọn. Nhóm phát triển chuẩn bị `v3`, nhưng chỉ một tài nguyên mới sẵn sàng. Nếu ứng dụng xóa `v2` ngay khi nhìn thấy tên `v3`, người đọc có thể nhận một bộ thiếu tài nguyên. Nếu ứng dụng giữ mãi mọi bản, tên gọi ngày càng nhiều nhưng không ai biết bản nào còn phục vụ ai. Nếu ứng dụng cứ thấy tài nguyên tồn tại là gọi nó “mới”, dữ liệu đã vượt chính sách tuổi vẫn có thể được dùng.

Bốn lời hứa cần tách là:

- **Bản mới đã chuẩn bị đủ:** manifest nhỏ đã được kiểm tra, không chỉ thư mục hay cái tên đã xuất hiện.
- **Người đọc được chuyển sang bản nào:** một con trỏ lựa chọn của ứng dụng được đổi có chủ đích.
- **Dữ liệu của bản đó còn dùng được không:** tuổi và hợp đồng nội dung được xét khi đọc, không suy từ số phiên bản.
- **Bản cũ nào được phép dọn:** có danh sách cụ thể, chủ sở hữu, điều kiện giữ lại và kết quả thực hiện.

Bài này xây dựng một phòng thí nghiệm hoàn toàn trong RAM. Nó không mở CacheStorage, không đăng ký Service Worker, không gọi mạng, không đụng tài nguyên của một website khác và không xóa cache thật. Chữ “xóa” trong demo chỉ là bỏ một phần tử khỏi `Map` do chính trang bài học tạo ra. Nhãn kết quả luôn giữ phạm vi đó.

Đây là bài về **chính sách vòng đời**, không phải một bản triển khai lại cache của trình duyệt. Bạn sẽ quan sát được vì sao một bản đủ cấu trúc vẫn có thể hết tuổi, vì sao bản không còn được chọn chưa chắc được phép dọn, và vì sao một kế hoạch đúng lúc lập có thể sai lúc xác nhận.

### 1.1. Đầu ra cần quan sát

Khi khởi tạo ca `base`, thời gian logic bằng 20. Ứng dụng chọn `public-lessons-v2` làm active và giữ `public-lessons-v1` làm previous. `public-lessons-v0` là bản retired có thể được đưa vào kế hoạch dọn. Hai tên còn lại được giữ nguyên vì một tên có schema chưa hiểu và một tên không thuộc danh sách sở hữu.

Làm đúng thứ tự **Chuẩn bị v3 đủ → Chuyển sang v3 → Xem trước dọn → chọn tên → xác nhận → Dọn trong RAM**. Kết quả mong đợi là active bằng `v3`, previous bằng `v2`, và chỉ những tên retired mà bạn đã chọn mới biến mất. Không được có bước nào tự suy “tên không phải v3 thì xóa”.

## 2. Bản đồ ngắn giữa nền tảng và chính sách ứng dụng

Đặc tả mô tả Cache API tách với HTTP cache và yêu cầu tác giả quản lý cập nhật, vòng đời của các bản đã lưu. Đổi script Service Worker không tự đổi những cache có tên trước đó. Việc ứng dụng ngừng dùng một bản cũng không tự làm nó hết tồn tại. [Service Workers: Understanding Cache Lifetimes](https://w3c.github.io/ServiceWorker/#cache-lifetimes).

Ở cấp API, `CacheStorage.keys()` cho danh sách tên; nó không cấp quyền sở hữu cho ứng dụng đối với mọi tên nhìn thấy. `CacheStorage.delete(name)` nhắm vào cache có tên đó, khác với `Cache.delete(request)` nhắm vào entry trong một cache. Các thao tác native trả Promise; mã lab bên dưới dùng lời gọi đồng bộ có tên riêng vì mọi dữ liệu chỉ là object RAM. [CacheStorage.keys](https://developer.mozilla.org/en-US/docs/Web/API/CacheStorage/keys), [CacheStorage.delete](https://developer.mozilla.org/en-US/docs/Web/API/CacheStorage/delete).

| Khái niệm | Câu hỏi nó trả lời | Không được suy thêm |
| --- | --- | --- |
| Build `v3` | Bộ tài nguyên này thuộc lần phát hành nào của ví dụ? | Mọi entry đều mới hơn entry ở `v2` |
| Tên `public-lessons-v3` | Ứng dụng sẽ tham chiếu bộ nào? | Tên này đã có đủ nội dung hoặc đã được kiểm chứng |
| Metadata `schema: 1` | Code hiện tại có hiểu hình dạng bản ghi không? | Có thể xóa mọi schema khác để “làm sạch” |
| `storedAt` và `ttl` | Chính sách của lab còn cho dùng entry không? | Trình duyệt sẽ tự xóa entry đúng thời điểm này |
| `active` | Lượt đọc của lab đang chọn bản nào? | Một tab cũ ngoài đời đã ngừng dùng bản trước |
| `previous` | Bản có cấu trúc đã kiểm chứng được giữ để cân nhắc quay lại | Có backup độc lập hoặc dữ liệu chắc chắn còn tươi |
| `revision` | Snapshot của bản ghi RAM có còn cùng lần sửa không? | Có khóa giao dịch hay compare-and-swap native |
| `removed` | Tên đã vắng trong registry RAM sau lệnh | Dữ liệu đã bị xóa vật lý khỏi đĩa hay mọi handle cũ vô dụng |

### 2.1. Thời hạn của ứng dụng không phải HTTP freshness

Đối với HTTP cache, freshness có những quy tắc riêng về thời gian, tuổi phản hồi và chỉ dẫn HTTP. Con số `ttl: 12` của demo là chính sách minh họa do bài đặt, không phải thuật toán tính HTTP age và cũng không phải cách diễn giải đầy đủ `Cache-Control`. [RFC 9111, mục 4.2](https://www.rfc-editor.org/rfc/rfc9111.html#section-4.2).

Cache API không tự áp dụng toàn bộ cơ chế hết hạn HTTP cho bạn. Cần nói rõ ứng dụng kiểm tra metadata nào trước khi dùng lại dữ liệu. Ở bài này:

- `0 <= age < 12`: dữ liệu được xem là fresh.
- `12 <= age < 17`: chỉ dùng nếu người gọi cho phép stale theo hợp đồng lab.
- `age >= 17`: không được trả nội dung, kể cả khi bản ghi vẫn nằm trong RAM.
- Đồng hồ lỗi, đi lùi hoặc ngoài miền: không tự coi tuổi là zero.

Đó là các giới hạn rất nhỏ để kiểm thử bằng số nguyên. Chúng không phải khuyến nghị TTL cho sản phẩm thật. [Cache: vòng đời và chính sách cập nhật do ứng dụng quản lý](https://developer.mozilla.org/en-US/docs/Web/API/Cache).

### 2.2. Hết hạn, dọn theo chủ đích và thu hồi là ba việc

Hết hạn nói rằng một quyết định dùng lại không còn được hợp đồng chấp nhận. Dọn theo chủ đích là lệnh của ứng dụng đối với phạm vi đã nhận trách nhiệm. Thu hồi lưu trữ là khả năng môi trường làm dữ liệu không còn. Registry RAM cho phép mô phỏng thiếu active bằng một nút riêng; nó không đo hay kích hoạt eviction của trình duyệt.

Không dựa vào cache cục bộ làm bản sao duy nhất của dữ liệu quan trọng. Quyền tồn tại có thể chịu chính sách lưu trữ và hành động của người dùng; cơ chế giữ previous của bài chỉ là một quyết định của ứng dụng, không phải bảo đảm lưu trữ bền vững. [WHATWG Storage: model và management](https://storage.spec.whatwg.org/#model).

## 3. Hợp đồng của phòng thí nghiệm

### 3.1. Danh sách nhỏ và cố định

Lab chỉ nhận sở hữu bốn tên chính xác:

- `public-lessons-v0`
- `public-lessons-v1`
- `public-lessons-v2`
- `public-lessons-v3`

Tên `public-lessons-v9` cố ý đứng cạnh chúng nhưng không nằm trong allowlist, đồng thời mang schema chưa hỗ trợ. Tên `other-public-demo` thuộc một ví dụ khác. Chúng xuất hiện trong bảng quan sát để chứng minh code không dọn theo tiền tố hoặc theo phép phủ định active. Không tên nào chứa tài khoản, mã định danh cá nhân hay bí mật.

Mỗi bản hợp lệ của ứng dụng có đúng hai entry text tổng hợp, mỗi body tối đa 40 code unit; candidate thiếu và bản chưa hiểu là các ngoại lệ cố ý của fixture. Không nhận URL tùy ý, không nhận tệp, không nhận một danh sách tên do người học dán vào. Số lượng slot tối đa trong fixture sau khi thêm `v3` là sáu. Người học kiểm thử quyết định, không tạo tải.

### 3.2. Thứ tự chuyển bản

1. Chuẩn bị `v3` trong một bản ghi candidate riêng.
2. Kiểm manifest, schema, owner, build và dữ liệu nhỏ của candidate.
3. Chỉ khi candidate đủ mới nhận lệnh chuyển.
4. Active cũ trở thành previous; previous cũ trở thành retired.
5. Kế hoạch dọn lập trước đó không còn dùng được vì epoch đổi.
6. Lượt đọc mới chọn active mới; bản cũ không bị dọn như một tác dụng phụ của việc chuyển.

`readyRecord` kiểm tra tính phù hợp cấu trúc, không kiểm độ tươi. Vì vậy previous là **bản cấu trúc đã tốt**, chưa phải **bản luôn dùng được về tuổi**. Một thiết kế rollback thật còn phải quyết định tương thích UI và dữ liệu trước khi quay lại. Demo không có nút tự rollback để tránh biến việc giữ một bản thành lời hứa khôi phục hoàn chỉnh.

### 3.3. Kế hoạch dọn là một ảnh chụp có hạn

Kế hoạch giữ `epoch`, thời điểm tạo, các tên chính xác và revision tương ứng. Hạn dùng của kế hoạch là 5 nhịp logic: tuổi kế hoạch 4 còn hợp lệ, tuổi 5 hết hạn. Trước khi bỏ bất kỳ phần tử nào, model kiểm lại toàn bộ tập đã chọn. Một tên thay revision hoặc thành vai trò được bảo vệ sẽ làm cả yêu cầu bị từ chối ở cổng kiểm tra.

Sau cổng đó, kết quả vẫn được ghi theo từng tên. Ca `delete-failure` giả lập một lần bỏ tên thất bại. Nó chứng minh dọn nhiều cache không nên được UI gọi là giao dịch nguyên tử. Lab tiêu thụ kế hoạch sau một lần thực hiện; muốn thử lại phải có bản xem trước mới.

```mermaid
flowchart TD
  A[Registry RAM và clock] --> B[Chuẩn bị candidate riêng]
  B --> C{Đủ manifest và hợp đồng?}
  C -->|Không| D[Giữ active và previous]
  C -->|Có| E[Nhận lệnh chuyển bản]
  E --> F[Active cũ thành previous]
  F --> G[Tăng epoch]
  G --> H[Xem trước retired đủ điều kiện]
  H --> I[Chọn tên chính xác]
  I --> J{Xác nhận rõ ràng?}
  J -->|Không| K[Không thay registry]
  J -->|Có| L[Kiểm hạn kế hoạch và epoch]
  L --> M[Kiểm lại revision và vai trò]
  M --> N{Tất cả tên còn đúng?}
  N -->|Không| O[Hủy kế hoạch cũ]
  N -->|Có| P[Bỏ từng tên trong RAM]
  P --> Q[Trả removed và failed riêng]
  Q --> R[Đọc lại snapshot để đối chiếu]
```

## 4. Ví dụ hoàn chỉnh: danh mục phiên bản chỉ dùng RAM

Lưu nguyên khối HTML sau thành trang học tập riêng rồi mở nếu bạn muốn quan sát UI. Không dán vào DevTools của một trang đang chứa dữ liệu thật. Trang không có tài nguyên ngoài, không gọi `caches`, `fetch`, Service Worker hay storage native. Nút **Đặt lại** tạo model RAM mới, không xóa dữ liệu trình duyệt.

### 4.1. Các thao tác để thử trước

- Ca `base`: đọc active, xem trước dọn, chọn `v0`, xác nhận rồi dọn. `v1`, `v2`, `v9` và tên khác còn nguyên.
- Chuẩn bị `v3` thiếu rồi bấm chuyển. Active vẫn là `v2`; việc có một tên candidate không đủ.
- Đặt lại, chuẩn bị đủ rồi chuyển. Active bằng `v3`, previous bằng `v2`; `v1` không tự biến mất.
- Xem trước rồi tăng clock 5 nhịp. Xác nhận kế hoạch cũ trả `PLAN_EXPIRED` và không bỏ tên nào.
- Ca `delete-failure`: chuẩn bị đủ, chuyển, lập kế hoạch rồi chọn cả `v0` và `v1`. Kết quả dọn một phần được mô tả theo từng tên.
- Bấm mô phỏng active mất. Đọc trả `ACTIVE_MISSING`; không tự phục hồi previous rồi báo như chưa có gì xảy ra.

```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Version và tuổi cache — lab RAM</title>
<style>
body{font:16px/1.55 system-ui,sans-serif;max-width:70rem;margin:2rem auto;padding:0 1rem;color:#182536;background:#f7f9fc}
section{background:white;border:1px solid #b9c6d5;border-radius:.5rem;padding:1rem;margin:1rem 0}
button,select{font:inherit;padding:.4rem;margin:.2rem}button:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid #3157b7;outline-offset:2px}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#eef2f8;padding:1rem}label{display:inline-block;margin:.35rem}.warning{border-left:5px solid #8f5b00;padding:.6rem;background:#fff1cd}
</style>
</head>
<body>
<h1>Phiên bản, tuổi dữ liệu và dọn theo kế hoạch</h1>
<p class="warning">Chỉ có object và Map trong RAM. Không mở, đo hoặc xóa cache thật. Mọi tên và nội dung là fixture tổng hợp.</p>
<section aria-labelledby="setup-title">
<h2 id="setup-title">1. Một world mới</h2>
<label>Ca khởi tạo <select id="preset">
<option>base</option><option>delete-failure</option><option>unknown-schema</option>
</select></label>
<button id="reset" type="button">Đặt lại RAM</button>
<button id="fresh" type="button">Đọc active, chỉ fresh</button>
<button id="stale" type="button">Đọc active, cho stale hữu hạn</button>
<button id="tick" type="button">Tăng 5 nhịp</button>
</section>
<section aria-labelledby="switch-title">
<h2 id="switch-title">2. Chuẩn bị trước, chuyển sau</h2>
<button id="stage-full" type="button">Chuẩn bị v3 đủ</button>
<button id="stage-short" type="button">Chuẩn bị v3 thiếu</button>
<button id="stage-fail" type="button">Giả lập lỗi chuẩn bị</button>
<button id="activate" type="button">Chuyển sang v3</button>
<button id="change" type="button">Sửa revision v0 trong RAM</button>
<button id="evict" type="button">Mô phỏng active mất</button>
</section>
<section aria-labelledby="plan-title">
<h2 id="plan-title">3. Xem trước và xác nhận</h2>
<button id="prepare" type="button">Xem trước dọn</button>
<p id="plan-info">Chưa có kế hoạch.</p>
<div id="choices"></div>
<label><input id="approve" type="checkbox">Tôi chọn bỏ đúng các tên đã đánh dấu trong registry RAM này.</label>
<button id="apply" type="button">Dọn trong RAM</button>
</section>
<p id="status" role="status" aria-live="polite"></p>
<section aria-labelledby="snapshot-title">
<h2 id="snapshot-title">Snapshot quan sát</h2>
<pre id="snapshot"></pre>
<h3>Kết quả gần nhất</h3><pre id="result"></pre>
</section>
<script>
"use strict";
(() => {
  const NAMES = Object.freeze([0,1,2,3].map(v => `public-lessons-v${v}`));
  const REQUIRED = Object.freeze(["outline.txt", "lesson.txt"]);
  const OWNER = "public-lessons";
  const MAX_TIME = 100;
  const PLAN_TTL = 5;
  const RETAIN_AGE = 6;
  const STALE_GRACE = 5;
  const copy = value => JSON.parse(JSON.stringify(value));
  const own = name => NAMES.includes(name);
  const outcome = (code, extra = {}) => ({ code, ...extra });

  function createClock(start = 20) {
    if (!Number.isSafeInteger(start) || start < 0 || start > MAX_TIME) {
      throw new TypeError("Clock fixture nằm ngoài miền 0..100");
    }
    let t = start;
    return Object.freeze({
      now: () => t,
      advance(n) {
        if (!Number.isSafeInteger(n) || n < 0 || n > 20 || t + n > MAX_TIME) {
          return false;
        }
        t += n;
        return true;
      }
    });
  }

  function entry(key, v, storedAt) {
    return { key, body: `${key}: public v${v}`, storedAt, ttl: 12 };
  }
  function record(v, storedAt, role) {
    return {
      name: NAMES[v], owner: OWNER, schema: 1, build: v,
      revision: v + 1, role, completedAt: storedAt,
      entries: REQUIRED.map(key => entry(key, v, storedAt))
    };
  }
  function readyRecord(r) {
    return Boolean(r && own(r.name) && r.owner === OWNER && r.schema === 1 &&
      Number.isSafeInteger(r.build) && NAMES[r.build] === r.name &&
      Number.isSafeInteger(r.revision) && r.revision > 0 &&
      Number.isSafeInteger(r.completedAt) && r.completedAt >= 0 &&
      r.completedAt <= MAX_TIME && Array.isArray(r.entries) &&
      r.entries.length === REQUIRED.length &&
      REQUIRED.every(key => r.entries.filter(e => e.key === key).length === 1) &&
      r.entries.every(e => REQUIRED.includes(e.key) &&
        typeof e.body === "string" && e.body.length <= 40 &&
        Number.isSafeInteger(e.storedAt) && e.storedAt >= 0 &&
        e.storedAt <= MAX_TIME && e.ttl === 12));
  }

  function createLab(preset = "base", injectedClock = createClock()) {
    if (!["base","delete-failure","unknown-schema"].includes(preset)) {
      throw new TypeError("Preset không có trong fixture");
    }
    const registry = new Map([
      [NAMES[0], record(0, 0, "retired")],
      [NAMES[1], record(1, 10, "previous")],
      [NAMES[2], record(2, 18, "active")],
      ["public-lessons-v9", {
        name:"public-lessons-v9", owner:OWNER, schema:9, build:9,
        revision:9, role:"unknown", completedAt:0, entries:[]
      }],
      ["other-public-demo", {
        name:"other-public-demo", owner:"other", schema:1, build:0,
        revision:10, role:"unowned", completedAt:0, entries:[]
      }]
    ]);
    if (preset === "unknown-schema") registry.get(NAMES[0]).schema = 9;
    let active = NAMES[2];
    let previous = NAMES[1];
    let epoch = 1;
    let revision = 10;
    let serial = 0;
    let plan = null;
    let lastTime = -1;
    const removals = [];
    function time() {
      try {
        const t = injectedClock.now();
        if (!Number.isSafeInteger(t) || t < 0 || t > MAX_TIME || t < lastTime) {
          return null;
        }
        lastTime = t;
        return t;
      } catch {
        return null;
      }
    }
    function touch(r) { r.revision = ++revision; }
    function activeHealthy() {
      const r = registry.get(active);
      return readyRecord(r) && r.role === "active";
    }
    function decision(r, t) {
      if (!own(r.name)) return "UNOWNED_NAME";
      if (!readyRecord(r)) return "UNKNOWN_OR_INVALID";
      if (r.name === active) return "KEEP_ACTIVE";
      if (r.name === previous) return "KEEP_PREVIOUS";
      if (r.role !== "retired") return "KEEP_NOT_RETIRED";
      const age = t - r.completedAt;
      if (age < 0) return "FUTURE_METADATA";
      if (age < RETAIN_AGE) return "KEEP_YOUNG";
      return "ELIGIBLE";
    }
    function inspect() {
      const t = time();
      return {
        code: t === null ? "CLOCK_ERROR" : "SNAPSHOT",
        now:t, active, previous, epoch,
        rows: Array.from(registry.values(), r => ({
          name:r.name, schema:r.schema, build:r.build,
          role:r.role, revision:r.revision,
          complete:readyRecord(r), entryCount:r.entries.length,
          age:t === null ? null : t - r.completedAt,
          cleanup:t === null ? "CLOCK_ERROR" : decision(r, t)
        })),
        plan:plan ? copy(plan) : null,
        removals:removals.slice()
      };
    }
    function read(allowStale = false) {
      if (typeof allowStale !== "boolean") return outcome("INVALID_POLICY");
      const t = time();
      if (t === null) return outcome("CLOCK_ERROR");
      const r = registry.get(active);
      if (!r) return outcome("ACTIVE_MISSING");
      if (!activeHealthy()) return outcome("ACTIVE_INVALID");
      const ages = r.entries.map(e => t - e.storedAt);
      if (ages.some(age => age < 0)) return outcome("FUTURE_METADATA");
      const fresh = r.entries.every((e, i) => ages[i] < e.ttl);
      const withinGrace = r.entries.every((e, i) => ages[i] < e.ttl + STALE_GRACE);
      if (!fresh && !(allowStale && withinGrace)) return outcome("EXPIRED");
      return outcome(fresh ? "FRESH" : "STALE_ALLOWED", {
        name:active, ages:ages.slice(),
        bodies:r.entries.map(e => e.body)
      });
    }
    function stage(kind = "complete") {
      if (!["complete","incomplete","fail"].includes(kind)) return outcome("INVALID_STAGE");
      const t = time();
      if (t === null) return outcome("CLOCK_ERROR");
      if (registry.has(NAMES[3])) return outcome("CANDIDATE_EXISTS");
      const r = record(3, t, "candidate");
      touch(r);
      if (kind !== "complete") r.entries = r.entries.slice(0, 1);
      registry.set(r.name, r);
      if (kind === "fail") return outcome("STAGE_FAILED", { activeUnchanged:true });
      return outcome(readyRecord(r) ? "STAGED_READY" : "STAGED_INCOMPLETE");
    }
    function activate() {
      const t = time();
      if (t === null) return outcome("CLOCK_ERROR");
      if (!activeHealthy()) return outcome("NO_GOOD_ACTIVE");
      const next = registry.get(NAMES[3]);
      if (!next || next.role !== "candidate" || !readyRecord(next)) {
        return outcome("CANDIDATE_NOT_READY");
      }
      if (next.entries.some(e => t < e.storedAt || t - e.storedAt >= e.ttl)) {
        return outcome("CANDIDATE_TOO_OLD");
      }
      const oldPrevious = registry.get(previous);
      const oldActive = registry.get(active);
      if (oldPrevious && oldPrevious.name !== oldActive.name) {
        oldPrevious.role = "retired";
        touch(oldPrevious);
      }
      oldActive.role = "previous";
      touch(oldActive);
      next.role = "active";
      touch(next);
      previous = oldActive.name;
      active = next.name;
      epoch += 1;
      return outcome("ACTIVATED_IN_RAM", { active, previous });
    }
    function prepare() {
      const t = time();
      if (t === null) return outcome("CLOCK_ERROR");
      if (!activeHealthy()) return outcome("NO_GOOD_ACTIVE");
      const items = NAMES.flatMap(name => {
        const r = registry.get(name);
        return r && decision(r, t) === "ELIGIBLE"
          ? [{ name, revision:r.revision }] : [];
      });
      plan = { id:++serial, epoch, createdAt:t, items };
      return outcome("PLAN", { plan:copy(plan), planTTL:PLAN_TTL });
    }
    function consume(code, extra = {}) {
      plan = null;
      return outcome(code, { consumed:true, ...extra });
    }
    function confirm(id, names, approved) {
      if (approved !== true) return outcome("NOT_CONFIRMED", { consumed:false });
      if (!plan || id !== plan.id) return outcome("UNKNOWN_PLAN", { consumed:false });
      if (!Array.isArray(names) || names.length > NAMES.length ||
          names.some(n => typeof n !== "string") || new Set(names).size !== names.length) {
        return outcome("INVALID_SELECTION", { consumed:false });
      }
      if (names.length === 0) return outcome("NO_SELECTION", { consumed:false });
      if (names.some(name => !plan.items.some(item => item.name === name))) {
        return outcome("OUTSIDE_PLAN", { consumed:false });
      }
      const t = time();
      if (t === null) return consume("CLOCK_ERROR");
      if (t - plan.createdAt >= PLAN_TTL) return consume("PLAN_EXPIRED");
      if (epoch !== plan.epoch) return consume("EPOCH_CHANGED");
      if (!activeHealthy()) return consume("NO_GOOD_ACTIVE");
      for (const name of names) {
        const r = registry.get(name);
        const item = plan.items.find(item => item.name === name);
        if (!r || r.revision !== item.revision || decision(r, t) !== "ELIGIBLE") {
          return consume("RECHECK_FAILED");
        }
      }
      // Tiêu thụ quyền xác nhận trước khi thay registry.
      plan = null;
      const removed = [];
      const failed = [];
      for (const name of names) {
        if (preset === "delete-failure" && name === NAMES[1]) {
          failed.push({ name, code:"MOCK_REMOVE_FAILED" });
          continue;
        }
        if (registry.delete(name) && !registry.has(name)) {
          removed.push(name);
          removals.push(name);
        } else {
          failed.push({ name, code:"MOCK_NOT_CONFIRMED" });
        }
      }
      return outcome(failed.length ? "PARTIAL_IN_RAM" : "CLEANED_IN_RAM", {
        consumed:true, removed, failed
      });
    }
    function tick(n = 5) {
      try {
        if (injectedClock.advance(n) !== true) return outcome("CLOCK_LIMIT");
      } catch {
        return outcome("CLOCK_ERROR");
      }
      return time() === null ? outcome("CLOCK_ERROR") : outcome("TICKED");
    }
    function reviseRetired() {
      const r = registry.get(NAMES[0]);
      if (!r) return outcome("MISSING");
      touch(r);
      return outcome("REVISED_IN_RAM");
    }
    function loseActive() {
      const existed = registry.delete(active);
      return outcome("LOSS_SIMULATED", { existed });
    }
    return Object.freeze({ inspect, read, stage, activate, prepare, confirm,
      tick, reviseRetired, loseActive });
  }
  globalThis.cacheAgeLab = Object.freeze({ createLab, createClock, NAMES, REQUIRED });
})();
</script>
<script>
"use strict";
(() => {
  const $ = id => document.getElementById(id);
  const ids = ["preset","reset","fresh","stale","tick","stage-full","stage-short",
    "stage-fail","activate","change","evict","prepare","plan-info","choices",
    "approve","apply","status","snapshot","result"];
  const ui = Object.fromEntries(ids.map(id => [id, $(id)]));
  if (Object.values(ui).some(node => !node) || !globalThis.cacheAgeLab) return;
  let lab = cacheAgeLab.createLab();
  let preview = null;
  let boxes = [];
  function drawPlan() {
    ui.choices.replaceChildren();
    boxes = [];
    ui.approve.checked = false;
    ui["plan-info"].textContent = preview
      ? `Kế hoạch ${preview.id}; epoch ${preview.epoch}; tạo tại ${preview.createdAt}. Chỉ RAM; hợp lệ dưới 5 nhịp.`
      : "Chưa có kế hoạch.";
    if (!preview) return;
    for (const item of preview.items) {
      const label = document.createElement("label");
      const box = document.createElement("input");
      box.type = "checkbox";
      label.append(box, document.createTextNode(` ${item.name}, revision ${item.revision}`));
      ui.choices.append(label);
      boxes.push({ name:item.name, box });
    }
    if (boxes.length === 0) ui.choices.textContent = "Không có tên đủ điều kiện trong bản xem trước.";
  }
  function render(result) {
    ui.snapshot.textContent = JSON.stringify(lab.inspect(), null, 2);
    ui.result.textContent = JSON.stringify(result, null, 2);
    ui.status.textContent = `Kết quả mô phỏng: ${result.code}. Không thao tác kho thật.`;
  }
  ui.reset.addEventListener("click", () => {
    lab = cacheAgeLab.createLab(ui.preset.value);
    preview = null;
    drawPlan();
    render({ code:"RESET_RAM" });
  });
  ui.fresh.addEventListener("click", () => render(lab.read(false)));
  ui.stale.addEventListener("click", () => render(lab.read(true)));
  ui.tick.addEventListener("click", () => render(lab.tick(5)));
  for (const [id, kind] of [["stage-full","complete"],["stage-short","incomplete"],["stage-fail","fail"]]) {
    ui[id].addEventListener("click", () => render(lab.stage(kind)));
  }
  ui.activate.addEventListener("click", () => render(lab.activate()));
  ui.change.addEventListener("click", () => render(lab.reviseRetired()));
  ui.evict.addEventListener("click", () => render(lab.loseActive()));
  ui.prepare.addEventListener("click", () => {
    const result = lab.prepare();
    preview = result.code === "PLAN" ? result.plan : null;
    drawPlan();
    render(result);
  });
  ui.apply.addEventListener("click", () => {
    const selected = boxes.filter(item => item.box.checked).map(item => item.name);
    const result = lab.confirm(preview ? preview.id : null, selected, ui.approve.checked);
    if (result.consumed) { preview = null; drawPlan(); }
    render(result);
  });
  drawPlan();
  render({ code:"READY_RAM" });
})();
</script>
</body>
</html>
```

### 4.2. Ba quyết định thiết kế cần giữ khi đọc ví dụ

**Chuẩn bị khác chuyển bản.** `stage()` chỉ tạo candidate. Các ca thiếu hoặc lỗi vẫn giữ pointer cũ. `activate()` kiểm candidate ở thời điểm chuyển, bao gồm tuổi của entry, rồi mới đổi hai pointer và epoch. Không có đường “xóa cũ để có chỗ, sau đó mới biết bản mới có dùng được không”. Đổi lại, lab không mô phỏng thiếu dung lượng thực tế; `STAGE_FAILED` là lỗi fixture cố định, không phải kết quả gây áp lực quota.

**Danh tính khác tuổi.** Tên `v3` chỉ liên kết một bộ nội dung với build. Thời điểm entry được lưu nằm trong chính entry. Ở world mới, `v2` có age 2 dù `v1` có age 10. Nếu tăng thời gian đủ nhiều, `v2` hết tuổi mà pointer vẫn chọn nó. `read()` khi đó trả kết quả không có body thay vì âm thầm chọn một bản khác có hợp đồng khác.

**Xác nhận là quyền có phạm vi và có hạn.** Người học nhận danh sách exact-name cùng revision, tự chọn tập con và đánh dấu đồng ý. `confirm()` không tin bản `plan` mà UI đang hiển thị; nó đối chiếu với bản trong closure, kiểm epoch, clock và từng record trước khi thay registry. Điều này làm hiện được xung đột trong một model; nó không tạo giao dịch nhiều cache cho nền tảng thật.

### 4.3. Đọc bảng mà không suy quá bằng chứng

`complete: true` nghĩa là `readyRecord` chấp nhận hình dạng, owner, build, revision và đủ hai entry. Nó không khẳng định byte đến từ HTTP, không kiểm tính toàn vẹn mật mã và không xác nhận dữ liệu trên đĩa. `age` trong snapshot là tuổi theo `completedAt` của bộ; `read()` dùng tuổi từng entry. Hai con số đang bằng nhau vì fixture tạo hai entry cùng lúc, không phải vì đời thực luôn như vậy.

Cột `cleanup` là giải thích quyết định ngay lúc gọi `inspect()`. Nó không phải một lease cho lệnh dọn sau đó. Nếu UI thấy `ELIGIBLE`, tăng 5 nhịp rồi dùng kế hoạch cũ, cổng kế hoạch vẫn từ chối. Một nhãn hợp lệ tại thời điểm quan sát không kéo dài quyền vô hạn.

Các thao tác của lab đều đồng bộ, trừ việc UI nhận sự kiện người dùng ở lượt khác. Không có `await` trong core, nên cổng kiểm tra và các lệnh `Map.delete()` không bị task khác chen giữa trên cùng lượt JavaScript. Khi viết adapter native có Promise, những điểm chờ sẽ tạo thêm ranh giới cần kiểm chứng. Không được dùng tính liên tục của core này làm bằng chứng nguyên tử cho I/O thật.

## 5. Đọc chậm các ranh giới quyết định

### 5.1. Tại sao không xếp tên rồi giữ tên cuối?

Một tên chỉ là chuỗi. `v9` có thể đứng sau `v3` trong cách sắp xếp bạn chọn, nhưng code hiện tại chưa biết schema của nó và không nhận sở hữu tên đó. Nếu lấy mọi tên rồi giữ “lớn nhất”, ứng dụng trộn ba quyết định: nhận biết phiên bản, chọn nội dung và nhận quyền dọn. Các quyết định này không có cùng nguồn bằng chứng.

Trong model, thứ tự phát hành được biểu diễn bằng manifest đã biết và pointer. `NAMES` không được suy bằng `startsWith`. `active` không được lấy từ phần tử cuối của registry. Bản `v9` được nhìn thấy nhưng không được nhận làm đích hoặc mục tiêu dọn. Đây là lựa chọn bảo thủ có thể kiểm tra bằng assertion, không phải một thuật toán phân tích semantic version tổng quát.

Nếu sản phẩm dùng build hash hoặc release id, hãy đưa hợp đồng đó vào manifest của sản phẩm. Không đặt thông tin riêng tư vào tên cache để sau này dựa vào tên ấy tìm cách dọn. Cũng không lấy thứ tự `keys()` làm lịch phát hành. Danh mục tên giải quyết việc nhận diện một thời điểm, không giải quyết tương thích giữa hai phiên bản UI.

### 5.2. Tại sao candidate hết tuổi không được chuyển?

`stage()` tạo entry với timestamp tại lúc chuẩn bị. Nếu giữ candidate quá lâu rồi chuyển mới kiểm cấu trúc, giao diện có thể nhận một bản đúng shape nhưng đã vượt chính sách tuổi. Vì thế `activate()` kiểm `t - storedAt < ttl` ngay tại cổng chuyển.

Thử `stage("complete")`, `tick(12)`, `activate()`. Hai entry vẫn còn, `readyRecord` vẫn chấp nhận, nhưng kết quả là `CANDIDATE_TOO_OLD`. Active không đổi. Hành vi này biểu diễn một lựa chọn của lab: không quảng bá một bộ mới mà chính ứng dụng đã coi quá tuổi. Nó không yêu cầu mọi nội dung của một phần mềm phải có TTL 12 hoặc mỗi lần nâng ứng dụng phải lấy lại toàn bộ tài nguyên.

Có tài nguyên gắn phiên bản nội dung có thể được coi là bất biến, cũng có dữ liệu thay đổi độc lập với build. Khi tổ chức sản phẩm thật, hãy ghi rõ nhóm nào theo release, nhóm nào theo tuổi. Gộp mọi thứ vào một ngày hết hạn duy nhất dễ làm nhầm “bản mã mới” với “bản dữ liệu mới”. Ở đây ta cố ý dùng hai entry cùng schema để tập trung vào ranh giới, không khẳng định đây là cấu trúc cache tối ưu.

Candidate thiếu hoặc lỗi được giữ lại để quan sát, và `stage()` không ghi đè tên đã có. Trong cùng world, muốn thử một ca chuẩn bị khác hãy bấm Đặt lại RAM để bắt đầu fixture độc lập; demo không chứa cơ chế sửa candidate tại chỗ. Ở sản phẩm thật, xử lý một bản chuẩn bị dở là một quy trình có phạm vi riêng, không phải lý do xóa active.

### 5.3. Tại sao previous chưa đủ để nói “có thể rollback”?

Việc giữ previous ngăn thuật toán dọn bỏ bản đã chọn trước đó. Nó chưa chứng minh UI mới đọc được DTO của bản cũ, tài nguyên cũ còn phù hợp hay phiên bản cũ không phụ thuộc một metadata đã được thay. Với ứng dụng thật còn nhiều tab, cần biết người đọc nào đang giữ release nào trước khi quyết định ngừng phục vụ release cũ.

Model chỉ giữ một previous trong cùng closure. Không có tab khác, không có worker giữ handle và không có cơ chế đồng bộ phân tán. Ta không gọi `loseActive()` rồi tự động lấy previous, vì làm vậy sẽ che việc active thiếu và bỏ qua câu hỏi tuổi. `read()` trả `ACTIVE_MISSING`; UI giữ nguyên thông tin và nói đúng sự cố. Một sản phẩm có thể có quy trình phục hồi riêng, nhưng quy trình đó cần xác nhận tương thích chứ không chỉ đổi chuỗi tên.

Đối với bài này, “last good” được hiểu rất hẹp: bản active cũ đã qua kiểm tra cấu trúc tại lúc chuyển. Các test không gọi nó là một bản sao lưu. Mất world RAM khi tải lại trang sẽ làm mất cả active, previous và mọi lịch sử mô phỏng. Điều đó là chủ ý của môi trường học tập.

### 5.4. Clock lỗi không đồng nghĩa dữ liệu vừa mới lưu

Nhiều code mẫu dùng `Math.max(0, now - storedAt)`. Cách đó có thể hữu ích nếu chính sách đã cân nhắc clock skew, nhưng nó cũng có thể biến một timestamp tương lai không hiểu được thành dữ liệu mới. Bài này chọn trả `FUTURE_METADATA` cho tuổi âm ở entry và `CLOCK_ERROR` khi nguồn clock đi lùi so với lần đã quan sát.

Đồng hồ mặc định chỉ nhận số nguyên 0..100. Mỗi lần `advance` nhận tối đa 20. Đây là miền fixture để dự đoán được đầu ra, không phải một lớp bảo vệ đồng hồ hệ thống thực. Đồng hồ tiêm vào cho phép kiểm thử đi lùi và ném lỗi mà không đổi giờ máy. Không có `Date.now()` hay sleep để canh sát một biên khó lặp lại.

Khi lưu timestamp qua lần khởi động, cần lựa chọn thước đo phù hợp với ý nghĩa thời gian. Một clock monotonic trong một lượt chạy không tự trở thành timestamp có thể so xuyên restart. Ngược lại wall clock có thể thay đổi. Bài không đặt một công thức chung để bù mọi sai lệch; nó yêu cầu chỉ rõ hành vi khi không đủ tin cậy. Các kết quả CLOCK_ERROR/FUTURE_METADATA không có body để view vô tình hiển thị như fresh.

Ngưỡng `RETAIN_AGE` là tuổi tối thiểu tính từ `completedAt` của một bộ trong lab, không phải thời gian kể từ khi bộ đó vừa chuyển sang retired. Vì vậy v1 có thể đủ điều kiện ngay sau khi v3 được chọn, trong khi v2 vẫn được bảo vệ bởi vai trò previous. Bài không dùng ngưỡng này thay cho việc xác nhận người đọc cũ ngoài đời đã rời đi.

### 5.5. Kiểm tra lại toàn bộ tập trước khi thay một phần tử

Trong `confirm()`, vòng `for` đầu chỉ đọc và xác thực các tên đã chọn. Nếu phần tử thứ hai đổi revision, phần tử thứ nhất cũng chưa bị bỏ. Điều này giải quyết một lớp lỗi **đầu vào kế hoạch đã cũ trước khi bắt đầu thực hiện**.

Vòng sau mới thực hiện từng thay đổi. Nó có thể tạo kết quả `PARTIAL_IN_RAM` vì giả lập lỗi của một tên. Đó là lớp lỗi khác. Không hứa rollback cả lượt dọn khi một tên đã được bỏ. Người học cần phân biệt:

| Giai đoạn | Ví dụ lỗi | Có thể đã có thay đổi do lượt này? | Cách đọc kết quả |
| --- | --- | --- | --- |
| Chưa có xác nhận | `NOT_CONFIRMED` | Không | Người dùng chưa cho phép |
| Chọn ngoài kế hoạch | `OUTSIDE_PLAN` | Không | Đầu vào không thuộc bản xem trước |
| Hạn/epoch/revision sai | `PLAN_EXPIRED`, `EPOCH_CHANGED`, `RECHECK_FAILED` | Không | Cần lập kế hoạch mới |
| Đã qua cổng và thực hiện | `PARTIAL_IN_RAM` | Có | Xem `removed` và `failed`, không nói “chưa làm gì” |
| Từng tên được xác nhận vắng | `CLEANED_IN_RAM` | Có trong model | Chỉ kết luận phạm vi registry RAM |

Trong native CacheStorage, nhiều lệnh delete là nhiều thao tác có kết quả riêng. Chỉ ghép chúng vào `Promise.all()` không tạo giao dịch hoặc cơ chế khôi phục. Bài không đưa adapter dọn native để người đọc vô tình chạy trên danh mục thật. Trước một công cụ dọn thực tế, quyền thao tác, phạm vi, quyền sở hữu và cách báo kết quả phải được thiết kế riêng.

### 5.6. Revision của lab không phải khóa nhiều tab

`revision` tăng bởi `touch()` trong một closure. Khi `reviseRetired()` đổi `v0`, kế hoạch trước đó thấy revision cũ sẽ bị từ chối. Kiểm thử chứng minh đúng đường này trong model; nó không chứng minh nguyên tử khi một context khác thay đổi cache sau lần recheck cuối.

Một sản phẩm nhiều người ghi cần giao thức sở hữu phù hợp với nền tảng của nó, thậm chí có thể cần lựa chọn không dọn khi chưa xác nhận các người đọc cũ đã rời đi. Không được chuyển nguyên cặp “đọc revision rồi delete” thành bảo đảm không có race ở môi trường async. Giới hạn này phải nằm trong mô tả thiết kế, không chỉ trong một comment cuối file.

Bản xem trước UI cũng là bản copy. Người gọi có thể sửa `result.plan.items`, nhưng không thay được `plan` nội bộ. Điều đó ngăn lỗi copy nông trong hợp đồng JavaScript; nó không phải cơ chế chống một script không đáng tin trong cùng origin. Mô hình quyền nội bộ của ứng dụng không được trình bày như ranh giới an ninh giữa các tác nhân tùy ý.

## 6. Kiểm thử công bố từ chính core đã lưu

Chạy đoạn sau sau khi trang demo được tải, hoặc trong một môi trường JavaScript riêng đã đánh giá script core của HTML. Không cần mạng, cache native hoặc package. Bộ test dùng world mới cho từng nhóm. Nó không chạy `caches.delete()`; mọi tên được bỏ chỉ thuộc Map của fixture.

Assertions kiểm mã kết quả, pointer, tên còn lại và thời điểm thay đổi. Một snapshot in đẹp chưa đủ thay thế expected output. Số assertion được bộ kiểm tự đếm, để nếu bổ sung một kiểm tra thì người học không phải sửa thủ công con số ở cuối.

```javascript
function runPublishedChecks() {
  const { createLab, createClock, NAMES:N } = cacheAgeLab;
  let checks = 0;
  function equal(actual, expected, label) {
    checks += 1;
    if (JSON.stringify(actual) !== JSON.stringify(expected)) {
      throw new Error(`${label}: ${JSON.stringify(actual)} != ${JSON.stringify(expected)}`);
    }
  }
  const names = lab => lab.inspect().rows.map(r => r.name);
  const has = (lab, name) => names(lab).includes(name);

  // 1. Điểm bắt đầu, snapshot không cấp quyền sửa lõi.
  {
    const l = createLab(); const s = l.inspect();
    equal(s.now,20,"clock đầu"); equal(s.active,N[2],"active");
    equal(s.previous,N[1],"previous"); equal(s.rows.length,5,"năm slot");
    equal(l.read().code,"FRESH","đọc fresh");
    s.rows[0].name = N[2];
    equal(l.inspect().rows[0].name,N[0],"snapshot tách biệt");
  }
  // 2. Biên tuổi được xét khi đọc, không tự xóa.
  {
    const l = createLab();
    equal(l.tick(10).code,"TICKED","tới age12");
    equal(l.read().code,"EXPIRED","fresh từ chối age12");
    equal(l.read(true).code,"STALE_ALLOWED","grace age12");
    equal(l.tick(5).code,"TICKED","tới age17");
    equal(l.read(true).code,"EXPIRED","grace từ chối age17");
    equal(has(l,N[2]),true,"hết tuổi vẫn tồn tại");
    equal(l.read("yes").code,"INVALID_POLICY","policy không ép kiểu");
  }
  // 3. Clock tiêm vào đi lùi hoặc ném lỗi không cho body.
  {
    let t = 20;
    const l = createLab("base", { now:()=>t, advance:()=>false });
    equal(l.read().code,"FRESH","clock ban đầu");
    t = 19; equal(l.read().code,"CLOCK_ERROR","clock lùi");
    t = 21; equal(l.read().code,"FRESH","clock hợp lệ trở lại");
    const x = createLab("base", { now(){ throw new Error("fixture"); } });
    equal(x.prepare().code,"CLOCK_ERROR","clock throw");
    equal(x.read().bodies,undefined,"không body sau lỗi clock");
  }
  // 4. Có tên candidate chưa đủ.
  {
    const l = createLab();
    equal(l.activate().code,"CANDIDATE_NOT_READY","chưa chuẩn bị");
    equal(l.stage("incomplete").code,"STAGED_INCOMPLETE","thiếu entry");
    equal(l.activate().code,"CANDIDATE_NOT_READY","không promote thiếu");
    equal(l.inspect().active,N[2],"giữ active");
    equal(l.inspect().previous,N[1],"giữ previous");
    equal(l.stage().code,"CANDIDATE_EXISTS","không ghi đè candidate");
    const f = createLab();
    equal(f.stage("fail").code,"STAGE_FAILED","lỗi dựng");
    equal(f.inspect().active,N[2],"lỗi không mất active");
  }
  // 5. Chuyển có điểm xác nhận và kiểm tuổi candidate.
  {
    const l = createLab();
    equal(l.stage().code,"STAGED_READY","chuẩn bị đủ");
    equal(l.inspect().active,N[2],"stage chưa chuyển");
    equal(l.activate().code,"ACTIVATED_IN_RAM","chuyển");
    equal(l.inspect().active,N[3],"active mới");
    equal(l.inspect().previous,N[2],"last good cấu trúc");
    equal(l.inspect().epoch,2,"epoch mới");
    equal(has(l,N[1]),true,"previous cũ chưa tự xóa");
    const old = createLab(); old.stage(); old.tick(12);
    equal(old.activate().code,"CANDIDATE_TOO_OLD","candidate đủ nhưng cũ");
    equal(old.inspect().active,N[2],"từ chối giữ pointer");
  }
  // 6. Xác nhận đúng scope; snapshot plan không sửa bản trong lõi.
  {
    const l = createLab(); const p = l.prepare().plan;
    equal(p.items.map(x=>x.name),[N[0]],"chỉ retired đủ tuổi");
    equal(l.confirm(p.id,[N[0]],false).code,"NOT_CONFIRMED","chưa đồng ý");
    equal(l.confirm(p.id,[],true).code,"NO_SELECTION","chưa chọn");
    equal(l.confirm(p.id,[N[0],N[0]],true).code,"INVALID_SELECTION","không trùng");
    p.items.push({name:N[2],revision:3});
    equal(l.confirm(p.id,[N[2]],true).code,"OUTSIDE_PLAN","copy không mở rộng quyền");
    const out = l.confirm(p.id,[N[0]],true);
    equal(out.code,"CLEANED_IN_RAM","dọn exact");
    equal(out.removed,[N[0]],"đúng tên");
    equal(has(l,N[0]),false,"vắng trong RAM");
    equal(has(l,N[1]),true,"giữ previous");
    equal(has(l,N[2]),true,"giữ active");
    equal(has(l,"public-lessons-v9"),true,"giữ tên lạ");
    equal(has(l,"other-public-demo"),true,"giữ của khác");
    equal(l.confirm(p.id,[N[0]],true).code,"UNKNOWN_PLAN","dùng một lần");
  }
  // 7. Hạn kế hoạch đúng biên và không thay đổi.
  {
    const l = createLab(); const p = l.prepare().plan;
    l.tick(5);
    equal(l.confirm(p.id,[N[0]],true).code,"PLAN_EXPIRED","biên5");
    equal(has(l,N[0]),true,"hết kế hoạch không xóa");
    const k = createLab(); const q = k.prepare().plan; k.tick(4);
    equal(k.confirm(q.id,[N[0]],true).code,"CLEANED_IN_RAM","age4 còn hợp lệ");
  }
  // 8. Đổi active làm kế hoạch cũ sai epoch.
  {
    const l = createLab(); const p = l.prepare().plan;
    l.stage(); l.activate();
    equal(l.confirm(p.id,[N[0]],true).code,"EPOCH_CHANGED","epoch khác");
    equal(has(l,N[0]),true,"không xóa theo epoch cũ");
    equal(l.prepare().plan.items.map(x=>x.name),[N[0],N[1]],"xem trước mới");
  }
  // 9. Revision sai chặn trước thay đổi.
  {
    const l = createLab(); const p = l.prepare().plan;
    l.reviseRetired();
    equal(l.confirm(p.id,[N[0]],true).code,"RECHECK_FAILED","revision đổi");
    equal(has(l,N[0]),true,"bảo toàn mục đổi");
    equal(l.inspect().removals,[],"không mutation dọn");
  }
  // 10. Lỗi trong lúc thực hiện có receipt riêng, không giả atomic.
  {
    const l = createLab("delete-failure"); l.stage(); l.activate();
    const p = l.prepare().plan;
    const out = l.confirm(p.id,[N[0],N[1]],true);
    equal(out.code,"PARTIAL_IN_RAM","dọn một phần");
    equal(out.removed,[N[0]],"mục đã bỏ");
    equal(out.failed.map(x=>x.name),[N[1]],"mục lỗi riêng");
    equal(has(l,N[0]),false,"v0 vắng"); equal(has(l,N[1]),true,"v1 còn");
    equal(has(l,N[2]),true,"previous còn"); equal(has(l,N[3]),true,"active còn");
    equal(l.confirm(p.id,[N[1]],true).code,"UNKNOWN_PLAN","lập lại nếu thử lại");
  }
  // 11. Thiếu active không dẫn tới phục hồi hoặc dọn ngầm.
  {
    const l = createLab(); const p = l.prepare().plan;
    l.loseActive();
    equal(l.read().code,"ACTIVE_MISSING","active mất");
    equal(l.prepare().code,"NO_GOOD_ACTIVE","không cấp kế hoạch mới");
    equal(l.confirm(p.id,[N[0]],true).code,"NO_GOOD_ACTIVE","plan cũ cũng dừng");
    equal(has(l,N[0]),true,"v0 được bảo toàn");
    equal(has(l,N[1]),true,"previous không tự tiêu thụ");
  }
  // 12. Không hiểu schema thì không tự sửa hoặc xóa.
  {
    const l = createLab("unknown-schema"); const p = l.prepare().plan;
    equal(p.items,[],"schema lạ không ứng viên");
    equal(l.confirm(p.id,[N[0]],true).code,"OUTSIDE_PLAN","không gài tên lạ");
    equal(has(l,N[0]),true,"schema lạ được giữ");
    equal(l.tick(-1).code,"CLOCK_LIMIT","không lùi bằng tick");
    equal(l.tick(21).code,"CLOCK_LIMIT","miền advance hữu hạn");
  }
  return { checks, scenarios:12, result:"PASS" };
}
runPublishedChecks();
```

**Kiểm chứng khi soạn:** mã trích từ bản Markdown đã lưu được chạy trên Node v24.24.0: bộ công bố trả **75 assertions / 12 nhóm PASS**. Thêm **97 kiểm tra logic/biên** độc lập và **34 kiểm tra DOM/event-shim cùng guard** PASS; cả năm lời giải thực thi và sáu khối JavaScript/hai script HTML đều compile. Bẫy truy cập native cache/storage/network trong phiên DOM-shim được gọi **0 lần**. Các con số này là bằng chứng của code fixture và shim, không phải kết quả chạy trình duyệt thật.

**Kiểm duyệt độc lập Phase 2:** mã lấy lại từ Markdown được chạy trên Node v24.24.0: bộ công bố **75 assertions / 12 nhóm PASS**, thêm **274 assertions logic/biên** và **64 assertions DOM/event-shim/guard PASS**. Cả năm lời giải thực thi đúng; tổng cộng tám đơn vị JavaScript/script compile. Các kiểm tra độc lập phủ biên tuổi 11/12 và 16/17, candidate tuổi 11/12, hạn kế hoạch 4/5, epoch/revision đổi, bản copy kế hoạch, bảo toàn toàn tập trước cổng và receipt dọn một phần. Tám fenced blocks gốc được giữ nguyên byte; không phát hiện lỗi cần sửa core.

Đối chiếu riêng với đặc tả W3C xác nhận trách nhiệm quản lý vòng đời, ý nghĩa thao tác theo tên và việc object Cache đang được giữ không tự mất chức năng chỉ vì tên bị bỏ. WHATWG Storage và RFC 9111 được dùng để tách thu hồi khỏi TTL riêng của ứng dụng. Đây là rà soát tài liệu và kiểm thử fixture, **không phải** chạy CacheStorage/HTTP cache, eviction, nhiều tab hoặc I/O native. Bẫy truy cập cache/storage/network trong môi trường kiểm thử ghi nhận **0 lần**.

### 6.1. Những gì bộ kiểm thử này chứng minh

Các assertion đầu mô tả baseline và biên tuổi. Nhóm kế tiếp chứng minh stage không tự chuyển, candidate thiếu không được quảng bá và candidate đủ nhưng quá tuổi cũng bị từ chối. Những nhóm về plan kiểm đường cấp quyền lẫn đường sử dụng: không đồng ý, chọn rỗng, trùng tên, tên nằm ngoài kế hoạch và kế hoạch đã bị tiêu thụ.

Ca `delete-failure` là một tình huống nghiệp vụ bình thường của mô hình: một tên đã được bỏ, một tên còn vì thất bại. Nó không sửa code nền tảng hay gây lỗi thật. Người học phải đọc `removed`, `failed`, snapshot còn lại và không thay bằng một Boolean duy nhất.

Bộ test không có test gọi network hay đo quota. Việc model không tự gọi chúng là một thuộc tính của code fixture, còn kết quả chạy Node chỉ là bằng chứng logic JavaScript. Không từ số assertion suy ra HTTP cache của trình duyệt đã được kiểm thử.

### 6.2. Ma trận quan sát tay đi cùng assertion

| Chuỗi thao tác độc lập | Expected chính | Expected bảo toàn |
| --- | --- | --- |
| base → đọc | `FRESH`, active v2 | v1/v0/v9/other vẫn có |
| base → tăng10 → chỉ fresh | `EXPIRED` | v2 vẫn có, không body trả về |
| base → tăng10 → cho stale | `STALE_ALLOWED` | nhãn stale, không gọi fresh |
| base → tăng15 → cho stale | `EXPIRED` | không tự đổi pointer |
| stage thiếu → activate | `CANDIDATE_NOT_READY` | active v2/previous v1 |
| stage đủ → tăng12 → activate | `CANDIDATE_TOO_OLD` | active v2 |
| plan → không đồng ý | `NOT_CONFIRMED` | removals rỗng |
| plan → tăng5 → chọnv0/đồng ý | `PLAN_EXPIRED` | v0 vẫn có |
| plan → revise v0 → confirm | `RECHECK_FAILED` | v0 vẫn có |
| plan → stage/activate → confirm | `EPOCH_CHANGED` | v0 vẫn có |
| delete-failure → stage/activate → plan → chọnv0/v1 | `PARTIAL_IN_RAM` | v1/v2/v3/v9/other còn |
| plan → mấtactive → confirm | `NO_GOOD_ACTIVE` | không dọn thêm |

Mỗi hàng phải bắt đầu ở world mới như đề ghi. Không cộng tiếp 15 nhịp của một hàng vào hàng sau rồi kết luận expected sai. Với UI, nút tăng theo bước 5 nên một số biên như age11 hoặc tuổi kế hoạch4 được test qua core. Khác biệt điều khiển này không làm hai bộ bằng chứng thay thế cho nhau.

## 7. Từ mô hình sang quyết định sản phẩm

### 7.1. Có thể tách thành các lớp nhỏ

Core hiện gộp registry, chính sách và fixture để trang chạy được như một khối tự chứa. Khi đọc để áp dụng ý tưởng, hãy tách trách nhiệm chứ đừng sao chép tên hàm sang API thật:

- **Manifest phát hành:** biết tên chính xác, tài nguyên bắt buộc và sự tương thích của một release.
- **Chính sách đọc:** chọn bản và kiểm tuổi/nội dung ở thời điểm trả dữ liệu.
- **Chính sách giữ lại:** xác định ai còn cần bản cũ, bản nào giữ để phục hồi và điều kiện nhường nó.
- **Lập kế hoạch:** tạo danh sách giới hạn để người dùng hoặc người vận hành xem trước.
- **Thực thi và biên nhận:** thao tác đúng phạm vi, chờ kết quả từng tên và báo riêng phần chưa xác nhận.
- **Giao diện:** không biến sự tồn tại, Promise hay một log thành nhãn “đã sẵn sàng”.

Không có một vai trò nào trong danh sách này được tạo tự động chỉ vì gọi `open(name)`. Một cái tên có thể tồn tại trước nội dung, một phần nội dung có thể còn sau khi ứng dụng đổi release và một trang cũ có thể tiếp tục giữ giả định của nó.

### 7.2. Cần biết ai đang đọc bản cũ

Trong lab chỉ một active nên việc giữ previous đủ để giải thích policy. Trong ứng dụng nhiều context, câu hỏi quan trọng không phải chỉ là “tôi đang chọn gì?” mà còn “ai vẫn được phép dùng gì?”. Nếu chưa biết người đọc cũ đã rời đi, lựa chọn bảo thủ có thể là giữ bản cũ thay vì dọn ngay.

Không tự đóng trang khác, ép chúng nhảy release hay tuyên bố tất cả context đã đồng thuận chỉ vì một controller hiện tại đổi trạng thái. Các cơ chế vòng đời Service Worker và quyền điều khiển trang là chủ đề liên quan nhưng khác với manifest của cache. Bài này không gọi hay mô phỏng toàn bộ chúng. Một cache name không được dùng làm thay thế cho việc hiểu vòng đời người đọc.

### 7.3. Khi metadata và payload ở hai nơi

Trong core, record chứa cả metadata lẫn entries và một lần sửa RAM có thể cập nhật chúng ngay. Nếu thiết kế thật giữ timestamp ở một kho khác với cặp Request/Response, cần định nghĩa hành vi khi chỉ một phía cập nhật thành công. “Đã đánh dấu v3 ready” mà body còn thiếu là một lỗi hợp đồng, không phải vấn đề đổi tên.

Một cách suy nghĩ là chỉ công bố pointer sau khi một bước kiểm đọc lại đã xác nhận bộ dữ liệu chấp nhận được, và ghi rõ cách xử lý khi kiểm đọc lại thất bại sau một tác dụng đã xảy ra. Cách đó vẫn không tự tạo transaction xuyên các API. Test tích hợp phải quan sát các điểm chốt thật của adapter, không dựa vào một phép gán object trong lab.

Mã mẫu chủ ý không xuất một hàm cleanup nhận adapter native. Phạm vi học là thiết kế điều kiện trước và nhãn kết quả bằng dữ liệu tổng hợp. Khi làm công cụ vận hành thật, không cắm `caches` vào `registry` rồi chạy các assertion có lệnh bỏ tên. Điều đó vừa vượt bằng chứng vừa tác động dữ liệu mà bộ bài tập không có quyền quản lý.

### 7.4. Khi cần báo trạng thái cho người dùng

Các nhãn tốt mô tả điều đã quan sát:

- “Bản v3 đã đủ điều kiện trong mô phỏng, chưa được chọn.”
- “Đã chuyển lượt đọc của lab sang v3; giữ v2 làm bản trước.”
- “Kế hoạch xem trước đã cũ; hãy xem lại trước khi dọn.”
- “Đã bỏ v0 khỏi registry RAM; v1 chưa bỏ vì lỗi fixture.”
- “Active không còn; chưa chọn một bản thay thế.”

Các nhãn cần tránh là “đã giải phóng dung lượng”, “mọi tab đã dùng bản mới”, “đã xóa an toàn trên đĩa”, hoặc “có backup” khi model chưa hề kiểm những điều đó. Một thông báo ngắn vẫn có thể chính xác nếu nó nói đúng cấp bằng chứng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc lựa chọn sai | Nguyên nhân cần tìm | Cách sửa kiểm chứng được trong bài |
| --- | --- | --- |
| Có v3 là xóa v2 ngay | Trộn tồn tại với sẵn sàng và chuyển bản | Stage thiếu; assert active/previous giữ nguyên |
| Chọn cache bằng tên “lớn nhất” | Lấy thứ tự chuỗi làm hợp đồng release | Dùng manifest biết trước và pointer; v9 phải được giữ nhưng không chọn |
| Cache có tên cũ bị xem là dữ liệu cũ | Trộn build với storedAt | Kiểm tuổi từng entry khi read, không suy từ hậu tố |
| Hết TTL thì tưởng entry đã biến mất | Trộn điều kiện sử dụng với tồn tại | Assert EXPIRED cùng has(v2) đúng |
| Bù mọi tuổi âm thành zero | Che metadata tương lai hoặc clock lỗi | Trả FUTURE_METADATA/CLOCK_ERROR; không có body |
| Xem trước rồi dùng mãi | Không có hạn kế hoạch | Kiểm tuổi4/tuổi5 riêng, hết hạn phải lập lại |
| Tên nào khác active cũng bị dọn | Không nhận diện previous và ownership | Allowlist exact name, role retired, giữ previous và tên khác |
| Sửa result.plan có thể thêm quyền | Trả reference nội bộ | Copy snapshot, confirm đối chiếu kế hoạch trong closure |
| Revision đổi mà vẫn dọn | Không recheck snapshot ở điểm thực hiện | reviseRetired rồi confirm phải RECHECK_FAILED, removals rỗng |
| Một tên lỗi thì báo chưa làm gì | Gộp nhiều hiệu ứng thành một Boolean | Báo removed/failed riêng; ca partial giữ đúng những tên còn lại |
| Mất active thì đọc previous ngầm | Muốn che lỗi trước khi kiểm tương thích | Trả ACTIVE_MISSING; phục hồi là quy trình riêng |
| Model PASS bị gọi là test browser | Trộn lịch RAM với nhiều context và I/O | Liệt kê NOT_TESTED; không suy nguyên tử/durability/native eviction |

Mỗi cách sửa gắn với một quan sát hoặc assertion cụ thể. Không chữa lỗi dọn bằng một vòng xóa rộng hơn, không chữa lỗi clock bằng đổi giờ máy và không làm đầy kho để “thử thật” giới hạn của demo.

## Bài thực hành

Mỗi bài bắt đầu từ một world RAM mới. Không dùng CacheStorage thật, không thay tên bằng tên của một website đang mở, không tăng số lượng bản ghi và không đưa dữ liệu cá nhân vào fixture. Làm phần đề trước rồi mở đáp án tương ứng.

### Bài 1. Một bảng biên tuổi có thể chạy lại

Viết `ageMatrix()` trả ba cột cho các tuổi `[2, 11, 12, 16, 17]`: age, mã khi chỉ fresh, mã khi cho stale. Tạo clock mới từ 20 cho mỗi dòng, không cộng dồn thời gian. Tiêu chí: age11 còn fresh, age12 chỉ được stale khi cho phép, age17 bị từ chối trong cả hai chế độ. Xác minh snapshot vẫn có active sau kết quả EXPIRED.

<details>
<summary>Mở lời giải Bài 1 và cách tự kiểm tra</summary>

```javascript
function ageMatrix() {
  return [2,11,12,16,17].map(age => {
    const l = cacheAgeLab.createLab();
    l.tick(age - 2);
    const a = l.read(false).code;
    const b = l.read(true).code;
    if (!l.inspect().rows.some(r=>r.name === l.inspect().active)) {
      throw new Error("Đọc hết hạn không được tự bỏ active");
    }
    return [age,a,b];
  });
}
console.assert(JSON.stringify(ageMatrix()) === JSON.stringify([
  [2,"FRESH","FRESH"], [11,"FRESH","FRESH"],
  [12,"EXPIRED","STALE_ALLOWED"], [16,"EXPIRED","STALE_ALLOWED"],
  [17,"EXPIRED","EXPIRED"]
]));
```

Mỗi dòng dùng model mới nên `age - 2` đưa đúng tuổi mong muốn từ baseline. Kiểm này chứng minh chính sách TTL của lab, không mô phỏng HTTP Age hoặc lịch eviction.

</details>

### Bài 2. Chuẩn bị đủ nhưng chưa được quảng bá

Viết `promotionReport()` chạy hai world độc lập. World A chuẩn bị thiếu rồi chuyển. World B chuẩn bị đủ, tăng12 nhịp rồi chuyển. Trả mã của mỗi lần chuyển và active sau đó. Tiêu chí: cả hai giữ v2, nhưng lý do từ chối khác nhau. Không sửa core để cưỡng ép candidate thành đủ hay đặt timestamp mới.

<details>
<summary>Mở lời giải Bài 2 và cách tự kiểm tra</summary>

```javascript
function promotionReport() {
  const a = cacheAgeLab.createLab();
  a.stage("incomplete");
  const codeA = a.activate().code;
  const b = cacheAgeLab.createLab();
  b.stage("complete"); b.tick(12);
  const codeB = b.activate().code;
  return [
    {code:codeA,active:a.inspect().active},
    {code:codeB,active:b.inspect().active}
  ];
}
console.assert(JSON.stringify(promotionReport()) === JSON.stringify([
  {code:"CANDIDATE_NOT_READY",active:"public-lessons-v2"},
  {code:"CANDIDATE_TOO_OLD",active:"public-lessons-v2"}
]));
```

World A chưa chứng minh manifest; world B chứng minh cấu trúc nhưng không còn đạt chính sách tuổi ở cổng chuyển. Việc giữ cùng pointer không làm hai lý do trở thành một lỗi chung.

</details>

### Bài 3. Quyền xác nhận không sống qua một lần chuyển bản

Viết `oldPlanReport()` lập kế hoạch trước khi chuẩn bị v3, sau đó chuẩn bị đủ và chuyển sang v3 rồi xác nhận dọn v0 bằng kế hoạch cũ. Trả mã, epoch mới, và việc v0 còn tồn tại. Sau đó lập kế hoạch mới và chỉ trả tên ứng viên, không thực hiện dọn. Tiêu chí: mã EPOCH_CHANGED, v0 còn, plan mới gồm v0/v1 nhưng không gồm v2/v3.

<details>
<summary>Mở lời giải Bài 3 và cách tự kiểm tra</summary>

```javascript
function oldPlanReport() {
  const l = cacheAgeLab.createLab();
  const old = l.prepare().plan;
  l.stage(); l.activate();
  const out = l.confirm(old.id,["public-lessons-v0"],true);
  const s = l.inspect();
  const fresh = l.prepare().plan;
  return {
    code:out.code, epoch:s.epoch,
    v0Exists:s.rows.some(r=>r.name === "public-lessons-v0"),
    candidates:fresh.items.map(r=>r.name)
  };
}
console.assert(JSON.stringify(oldPlanReport()) === JSON.stringify({
  code:"EPOCH_CHANGED",epoch:2,v0Exists:true,
  candidates:["public-lessons-v0","public-lessons-v1"]
}));
```

Không tái sử dụng sự đồng ý từ bản xem trước cũ cho một danh sách mới. Việc v1 mới trở thành ứng viên là lý do cần người dùng thấy lại phạm vi.

</details>

### Bài 4. Báo đúng một lần dọn không trọn vẹn

Viết `partialReport()` chạy ca delete-failure, chuẩn bị đủ/chuyển, lập kế hoạch và chọn v0/v1. Trả mã, removed, failedNames và hai tên bảo vệ còn tồn tại hay không. Kiểm thêm lần xác nhận thứ hai cùng id bị từ chối; không tự thử lại vòng lặp. Tiêu chí: v0 bị bỏ trong RAM, v1 còn, previous v2 và active v3 đều còn.

<details>
<summary>Mở lời giải Bài 4 và cách tự kiểm tra</summary>

```javascript
function partialReport() {
  const l = cacheAgeLab.createLab("delete-failure");
  l.stage(); l.activate();
  const p = l.prepare().plan;
  const out = l.confirm(p.id,["public-lessons-v0","public-lessons-v1"],true);
  const remaining = l.inspect().rows.map(r=>r.name);
  return {
    code:out.code, removed:out.removed,
    failedNames:out.failed.map(x=>x.name),
    protectedRemain:["public-lessons-v2","public-lessons-v3"].every(n=>remaining.includes(n)),
    repeat:l.confirm(p.id,["public-lessons-v1"],true).code
  };
}
console.assert(JSON.stringify(partialReport()) === JSON.stringify({
  code:"PARTIAL_IN_RAM",removed:["public-lessons-v0"],
  failedNames:["public-lessons-v1"],protectedRemain:true,repeat:"UNKNOWN_PLAN"
}));
```

Kết quả một phần không phải lệnh rollback và cũng không phải phê duyệt thử lại. Một lần dọn mới cần một ảnh chụp mới. Điều được xác nhận là registry RAM, không phải dung lượng thiết bị đã giảm.

</details>

### Bài 5. Phân biệt bản sao kế hoạch với quyền sửa model

Viết `copyBoundaryReport()` lập kế hoạch rồi sửa object trả về: đổi epoch và thêm active vào items. Thử xác nhận active bằng id đó, rồi xác nhận v0 đúng phạm vi. Trả hai mã và việc active/previous/v9/other còn. Tiêu chí: việc sửa object công khai không mở rộng quyền; lần chọn v0 hợp lệ vẫn dùng được sau lần bị từ chối ngoài scope.

<details>
<summary>Mở lời giải Bài 5 và cách tự kiểm tra</summary>

```javascript
function copyBoundaryReport() {
  const l = cacheAgeLab.createLab();
  const p = l.prepare().plan;
  p.epoch = 999;
  p.items.push({name:"public-lessons-v2",revision:3});
  const outside = l.confirm(p.id,["public-lessons-v2"],true);
  const inside = l.confirm(p.id,["public-lessons-v0"],true);
  const kept = l.inspect().rows.map(r=>r.name);
  return {
    outside:outside.code,inside:inside.code,
    kept:["public-lessons-v1","public-lessons-v2","public-lessons-v9","other-public-demo"]
      .every(name=>kept.includes(name))
  };
}
console.assert(JSON.stringify(copyBoundaryReport()) === JSON.stringify({
  outside:"OUTSIDE_PLAN",inside:"CLEANED_IN_RAM",kept:true
}));
```

Bản copy không phải bản quyền sửa trạng thái nội bộ. Tuy nhiên đừng diễn giải closure như một cơ chế phân quyền cho mọi script trong cùng môi trường. Đây là hợp đồng API của model với caller hợp tác.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một cache mang tên v3 có thể chưa được phép trở thành active, dù v2 mang số nhỏ hơn?
2. Khi `read()` trả EXPIRED, điều gì đã xảy ra với phần tử trong registry, và điều gì chưa xảy ra?
3. `previous` của demo đã chứng minh những gì, và vì sao nó chưa đủ để nói có backup hoặc rollback hoàn chỉnh?
4. Vì sao phải kiểm epoch lẫn revision, thay vì chỉ một trong hai?
5. Ca nào bị từ chối trước mọi thay đổi, ca nào có thể đã bỏ một tên dù kết quả không trọn vẹn?
6. Tại sao bộ test model PASS chưa chứng minh có thể dọn native cache trong nhiều tab mà không có race?

<details>
<summary>Mở đáp án tự kiểm tra và giải thích</summary>

1. Tên là danh tính theo manifest, không phải biên nhận chuẩn bị. Candidate có thể thiếu entry, sai hợp đồng hoặc quá tuổi ở thời điểm chuyển. Kiểm từng điều kiện rồi mới đổi pointer.
2. Chính sách sử dụng đã từ chối trả body. Bản ghi vẫn có thể nằm trong Map; không có TTL native hoặc lệnh dọn tự động nào được kích hoạt bởi `read()`.
3. Bản active cũ được giữ và không bị cleanup policy chọn. Nó có cấu trúc từng được chấp nhận, nhưng có thể đã hết tuổi, không tương thích UI mới hoặc mất cùng origin/world; không phải bản sao độc lập.
4. Epoch nhận diện thay đổi lựa chọn cấp bộ; revision nhận diện thay đổi record nằm trong kế hoạch. Một retired sửa nội dung không nhất thiết đổi pointer, còn chuyển active làm ngữ cảnh giữ lại khác ngay cả khi một record không bị sửa.
5. PLAN_EXPIRED/EPOCH_CHANGED/RECHECK_FAILED dừng ở cổng trước vòng bỏ tên. PARTIAL_IN_RAM có `removed` cùng `failed`; phải đọc từng phần và không báo chưa làm gì.
6. Core đồng bộ trong một closure, không có I/O, worker hay context khác chen giữa các điểm chờ. Native Promise, handle và vòng đời người đọc cần bằng chứng riêng; revision ở RAM không tạo transaction nhiều cache.

</details>

## Checklist trước khi xuất bản

- [ ] Gọi tên riêng build, schema, tên cache và tuổi entry trong thiết kế.
- [ ] Có manifest về tên chính xác và tài nguyên bắt buộc, không suy quyền từ tiền tố.
- [ ] Chuẩn bị candidate không làm mất active đang dùng.
- [ ] Chuyển bản kiểm cả hợp đồng lẫn tuổi ở điểm lựa chọn.
- [ ] Giữ previous theo chính sách rõ, không gọi nó là backup nếu chưa có bản sao độc lập.
- [ ] Đọc fresh/stale/expired có nhãn khác nhau và xử lý clock không tin cậy.
- [ ] Lập kế hoạch dọn với tên/revision/epoch và hạn dùng có thể kiểm thử biên.
- [ ] Có chọn tập con và xác nhận rõ trước khi thực hiện trong phạm vi model.
- [ ] Recheck toàn tập trước khi bắt đầu, bảo toàn schema chưa hiểu và dữ liệu ngoài sở hữu.
- [ ] Đọc removed/failed riêng, không hứa giao dịch hoặc xóa vật lý.
- [ ] World mới tách khỏi world cũ; test không đụng cache native hay dữ liệu người dùng.
- [ ] Ghi rõ giới hạn nhiều tab, I/O, eviction, persistence, rendering, keyboard và AT chưa được kiểm chứng.

## 8. Tổng kết và phạm vi bằng chứng

Một chính sách cache tốt bắt đầu bằng câu hỏi “tôi đang hứa điều gì?” chứ không bắt đầu bằng vòng xóa tên. Bài đã tạo một chuỗi nhỏ có thể quan sát: candidate được chuẩn bị riêng, pointer chỉ chuyển sau kiểm tra, previous được giữ, tuổi được tính lúc dùng, kế hoạch dọn có thời hạn và quyền xác nhận chỉ áp dụng cho đúng tập tên còn hợp lệ.

Kết quả thành công trong model không bỏ qua đường thất bại. Candidate thiếu hoặc quá tuổi, clock lùi, active mất, epoch đổi, revision đổi, kế hoạch hết hạn và một tên không bỏ được đều có đầu ra riêng. Dữ liệu chưa hiểu được giữ lại thay vì bị dọn cho giao diện “đẹp” hơn. Lượt đọc không tự phục hồi một release khác khi chưa có quy trình phù hợp.

**Ranh giới bằng chứng:** mã HTML không mở cache hoặc storage native và không dùng mạng. Các kiểm thử JavaScript dưới bài chỉ chứng minh hành vi của fixture hữu hạn cùng những bất biến đã nêu. Chưa kiểm native CacheStorage/Cache, HTTP cache, Service Worker, nhiều tab, task/I/O thực tế, quota, persistence, eviction, crash/restart, dung lượng đĩa, rendering/CSS, thao tác bàn phím hay trình đọc màn hình. Việc có nhãn ngữ nghĩa và `aria-live` trong markup không thay thế một lần kiểm assistive technology.

## Tài liệu tham khảo

Các nguồn chuẩn và tài liệu API chính thức sau được đối chiếu khi soạn ngày **17/12/2026**. Living Standard và Editor’s Draft có thể thay đổi; fixture, manifest, revision, epoch, ngưỡng thời gian và protocol xác nhận trong bài là thiết kế học tập riêng, không phải thuật toán chuẩn hay polyfill.

1. [W3C Service Workers: Understanding Cache Lifetimes](https://w3c.github.io/ServiceWorker/#cache-lifetimes): ranh giới quản lý vòng đời cache của tác giả, tách với script update và HTTP cache.
2. [W3C Service Workers: CacheStorage.delete](https://w3c.github.io/ServiceWorker/#cache-storage-delete): đối chiếu thao tác theo tên và kết quả bất đồng bộ của nền tảng.
3. [MDN CacheStorage.keys](https://developer.mozilla.org/en-US/docs/Web/API/CacheStorage/keys): danh mục tên và ý nghĩa thứ tự, không dùng như quyết định release.
4. [MDN CacheStorage.delete](https://developer.mozilla.org/en-US/docs/Web/API/CacheStorage/delete): phân biệt bỏ cache có tên với bỏ entry trong một cache.
5. [MDN Cache](https://developer.mozilla.org/en-US/docs/Web/API/Cache): hợp đồng API và trách nhiệm quản lý cập nhật/hết hạn của ứng dụng.
6. [RFC 9111: Freshness](https://www.rfc-editor.org/rfc/rfc9111.html#section-4.2): nguồn đối chiếu để không đánh đồng TTL đơn giản trong lab với thuật toán HTTP freshness.
7. [WHATWG Storage](https://storage.spec.whatwg.org/#model): mô hình lưu trữ và giới hạn của giả định dữ liệu luôn tồn tại; không dùng cache cục bộ thay một chiến lược khôi phục độc lập.
