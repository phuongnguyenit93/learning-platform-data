# Đăng ký Service Worker và lựa chọn scope

> **Trọng tâm bài học:** Chọn đúng script và phạm vi của ứng dụng trước khi đăng ký, rồi mô tả kết quả theo đúng bằng chứng đang có. **Nguyên tắc cốt lõi:** Một registration được trả về không đồng nghĩa worker mới đã active, trang hiện tại đã được control hoặc nội dung đã sẵn sàng ngoại tuyến.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt script URL, scope URL, registration, worker và controller của một trang.
2. Tính URL tuyệt đối của một cấu hình đã biết, giải thích sự khác nhau giữa scope mặc định và scope tường minh.
3. Chọn phạm vi hẹp thuộc ứng dụng, không mở rộng chỉ để làm mất một thông báo lỗi.
4. Đọc kết quả đăng ký theo ba ô installing, waiting, active và tránh báo thành công quá sớm.
5. Thiết kế giao diện có trạng thái pending, thất bại, chưa được control và kết quả đến muộn.
6. Kiểm thử hợp đồng điều phối bằng fixture nhỏ, đồng thời ghi rõ điều chưa kiểm chứng trên trình duyệt thật.

## 1. Bài toán: một nút thành công nhưng ba câu hỏi chưa được trả lời

Giả sử một nền tảng học có phần bài giảng nằm dưới `/learn/`. Nhóm sở hữu mã và cấu hình triển khai của phần này. Phần giới thiệu ở `/catalog/` là trải nghiệm khác. Trong phần học còn có trình biên tập ở `/learn/editor/`, nhưng việc tách worker cho nó phải là một quyết định kiến trúc có lý do, không phải hệ quả vô tình của cách ghép đường dẫn.

Một thông báo như “đã bật chế độ ngoại tuyến” ngay sau bước đăng ký tạo ra quá nhiều lời hứa. Người đọc thông báo không biết nó đang xác nhận điều gì:

- Cấu hình đã qua kiểm tra của ứng dụng?
- Yêu cầu đăng ký đã được nhận và trả về registration?
- Một worker đã hoàn tất vòng đời để sử dụng?
- Tài liệu đang mở thực sự có controller?
- Những tài nguyên nào đã được lưu và đã được thử khi thiếu kết nối?

Bài này giải quyết hai câu đầu và cách **quan sát đúng** các câu tiếp theo. Nó không cài bộ xử lý request, không xây chiến lược cache và không chứng nhận khả năng ngoại tuyến. Toàn bộ code chạy được bên dưới chỉ dùng object, Map và Promise trong RAM. Không có lệnh đăng ký Service Worker native, không đọc danh sách đăng ký của trình duyệt, không tải script từ mạng.

### 1.1. Dữ kiện cố định của tình huống

| Thành phần | Giá trị tổng hợp dùng trong bài |
| --- | --- |
| Origin giả định | `https://learning.example` |
| Trang học giả định | `https://learning.example/learn/lesson/intro` |
| Trang giới thiệu giả định | `https://learning.example/catalog/` |
| Script chính thuộc nhóm học | `/learn/sw.js` |
| Script trình biên tập thuộc nhóm học | `/learn/editor/sw.js` |
| Ba scope ứng dụng chấp thuận | `/learn/`, `/learn/focus/`, `/learn/editor/` |
| Số registration tối đa trong fixture | 3 |
| Số công việc chờ mỗi port | 1 |

Tên miền `.example` và các URL trong bảng là dữ kiện để phân tích, không phải đích cần truy cập. Tên script không có nghĩa file đó đang tồn tại hoặc được phép triển khai trên máy đang đọc bài. Bạn không cần tạo `sw.js` để chạy lab.

### 1.2. Đầu ra cần quan sát

Kịch bản chuẩn có bốn checkpoint riêng:

1. **Trước khi bấm:** chưa gửi yêu cầu vào port.
2. **Đang chờ:** cấu hình đã được chụp; giao diện không nhận thêm một lượt cùng lúc.
3. **Sau khi port trả kết quả:** registration hợp lệ được hiển thị, nhưng active và controller vẫn có thể vắng.
4. **Sau các bước mô phỏng riêng:** có thể quan sát worker active trong registry RAM và controller của client RAM mà không gộp hai trạng thái đó.

Nếu bỏ màn hình trong lúc chờ, lab còn cho thấy một điều quan trọng: **bỏ quyền cập nhật view không phải là hoàn tác tác dụng của thao tác đã gửi**. Không dùng việc xóa registration như một cơ chế “dọn callback cũ”.

## 2. Bản đồ API thật: đủ để không đọc sai kết quả

Phần này đối chiếu nền tảng, không phải chỉ dẫn chạy đăng ký trên một trang đang dùng. Theo [W3C Service Workers](https://www.w3.org/TR/service-workers/#navigator-service-worker-register), `register(scriptURL, options)` tạo hoặc cập nhật registration cho một scope và trả Promise. Script cùng scope phải thỏa các điều kiện của nền tảng, trong đó có ranh giới origin và ngữ cảnh phù hợp. Scope là đầu vào để chọn registration cho client, không phải danh sách tài nguyên đã cache.

[MDN register](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerContainer/register) mô tả scope mặc định là thư mục của script. Khi truyền scope tương đối, cơ sở phân giải là API base URL của môi trường gọi, không được tự thay bằng thư mục script. Script cũng cần được phục vụ như JavaScript hợp lệ; một URL nhìn đúng không chứng minh nội dung hoặc chính sách phản hồi đúng.

### 2.1. Năm danh từ không thay thế cho nhau

| Tên | Câu hỏi nó trả lời | Điều không được suy ra |
| --- | --- | --- |
| Script URL | Mã worker được xác định bằng URL nào? | Mọi trang cùng thư mục đang được control |
| Scope URL | Registration áp dụng cho vùng URL nào khi đối chiếu client? | Mọi request có URL nằm trong vùng đó đã được cache |
| Registration | Bản đăng ký nào đang gắn scope với các worker của nó? | Phiên bản vừa dự kiến đã active |
| Worker | Đối tượng có vòng đời và script riêng nào đang được quan sát? | Nó là một tiến trình chạy liên tục |
| Controller của client | Worker nào đang control client này, nếu có? | Mọi trang khác cùng origin có cùng controller |

Ba ô `installing`, `waiting`, `active` thuộc registration có ý nghĩa khác nhau; chúng có thể là `null`. Trên nền tảng, active worker có thể đang ở trạng thái activating hoặc activated; lab chỉ dùng activated cho slot active của fixture. Một trang có thể thấy worker cũ active trong khi bản mới đang chờ. Đây là lý do giao diện bài mẫu giữ riêng snapshot registration và snapshot điều khiển client. Xem [tài liệu ServiceWorkerRegistration của Mozilla](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerRegistration) để đối chiếu từng thuộc tính.

### 2.2. Ba loại lời hứa của giao diện

Một nút chỉ nên thông báo điều mà kết quả đã xác nhận:

- `REGISTERED_IN_LAB`: port giả trả về một snapshot đúng hợp đồng.
- `MATCHING_ACTIVE_IN_LAB`: registry giả có registration phù hợp và worker active ở lần lấy mẫu.
- `clientControl !== null`: snapshot client giả đã được gán một worker trong mô hình.

Hai mã kết quả và điều kiện trên thuộc **hợp đồng ứng dụng của lab**, không phải tên trạng thái hay sự kiện native. Đặc biệt, chúng không chứa từ “offline ready”.

Thuộc tính `ready` thật có Promise chờ một registration phù hợp với active worker; Promise này không reject và có thể chờ lâu. Nó không phải phép thay thế chung cho xử lý lỗi của lần gọi `register`. [MDN ready](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerContainer/ready) cũng phân biệt việc chờ activation với việc đăng ký. Lab dùng phép **lấy mẫu** `readySample()` trả object ngay, tuyệt đối không giả nhận nó là Promise `ready` thật.

### 2.3. Điều kiện an toàn không phải công tắc thử đi thử lại

Tính năng có mặt, trang ở secure context và chính sách cho phép là các câu hỏi khác nhau. Một ứng dụng nên có đường tiếp tục sử dụng khi không thể đăng ký, không tự lặp liên tục để buộc kết quả thành công. Bài mẫu nhận hai boolean từ fixture thay vì đọc môi trường của người học.

[Secure Contexts](https://w3c.github.io/webappsec-secure-contexts/#is-origin-trustworthy) xác định mức tin cậy của môi trường; HTTPS là cấu hình triển khai thông thường cần xem xét, nhưng không nên viết bộ kiểm tra hỗ trợ chỉ bằng so sánh chuỗi scheme. Trong ứng dụng thật, kiểm tra môi trường và xử lý lỗi vẫn phải đi cùng nhau. Bài không dùng thủ thuật bỏ hạn chế hoặc thay đổi phạm vi máy chủ.

## 3. Tính scope như một phần của hợp đồng triển khai

### 3.1. Phân giải trước, quyết định sau

Đoạn thuần dữ liệu sau chỉ dùng URL parser, không chạm Service Worker:

```js
const base = "https://learning.example/learn/lesson/intro";
const script = new URL("/learn/sw.js", base);
const defaultScope = new URL("./", script);
const explicitScope = new URL("/learn/focus/", base);
console.assert(script.href === "https://learning.example/learn/sw.js");
console.assert(defaultScope.href === "https://learning.example/learn/");
console.assert(explicitScope.href === "https://learning.example/learn/focus/");
```

`new URL` là phép phân giải có quy tắc, không phải phép nối chuỗi. [WHATWG URL](https://url.spec.whatwg.org/#api) là nguồn để kiểm các kết quả này. Một dấu `/` đầu chuỗi làm đường dẫn không phụ thuộc thư mục hiện tại trong origin; còn `./` phải được đọc cùng base cụ thể.

Ví dụ thuần phân giải này giúp nhận diện lỗi trước khi gửi thao tác:

| Base dùng để phân giải | Giá trị script tương đối | Script sau phân giải | Scope mặc định tương ứng |
| --- | --- | --- | --- |
| `https://learning.example/learn/lesson/intro` | `./sw.js` | `/learn/lesson/sw.js` | `/learn/lesson/` |
| `https://learning.example/learn/start` | `./sw.js` | `/learn/sw.js` | `/learn/` |
| Một trong hai base trên | `/learn/sw.js` | `/learn/sw.js` | `/learn/` |

Hai dòng đầu không nói đường nào tồn tại. Chúng chỉ chứng minh cấu hình tương đối có thể đổi ý nghĩa khi vị trí gọi đổi. Trong lab, nhóm chọn cấu hình root-relative đã biết để tránh vô tình đổi đích giữa hai view. Điều đó không cấp quyền cho bất kỳ phần mềm nào sử dụng đường dẫn của nhóm khác.

### 3.2. Scope có dấu kết thúc rõ

Trong thuật toán chọn registration của [W3C](https://www.w3.org/TR/service-workers/#scope-match-algorithm), so khớp dựa trên prefix URL đã tuần tự hóa và chọn scope phù hợp dài nhất trong vùng lưu trữ đang xét. Nó không tự biến một chuỗi bất kỳ thành một ranh giới thư mục như người đọc thường hình dung.

Chính sách bài này chỉ nhận ba scope kết thúc bằng `/`, cùng origin và thuộc allowlist. Vì vậy:

- `/learn/lesson/intro` nằm trong phạm vi `/learn/` của mô hình.
- `/learn-editor/start` không nằm trong phạm vi `/learn/` của mô hình.
- `/catalog/` không nằm trong ba phạm vi mà nhóm này chấp thuận.

Đây là **chính sách hẹp của sản phẩm mẫu**, không phải validator đầy đủ cho mọi cấu hình native. Không thêm giao diện nhận script URL tùy ý. Cũng không mở scope rộng hơn chỉ vì một trang ngoài phần học muốn hiện cùng thông báo.

### 3.3. Scope không phải quyền truy cập nội dung

Một nhãn owner trong RAM giúp chương trình mẫu chọn đúng cấu hình, nhưng không phải cơ chế xác thực hay sandbox. Một prefix đường dẫn cũng không thay cho quyền truy cập tài nguyên, chính sách máy chủ hoặc quản lý dữ liệu cá nhân. Bài chỉ dạy quản lý cấu hình đã được chủ ứng dụng xác định trước.

Trước khi triển khai thật, nhóm phải có người chịu trách nhiệm cho vùng URL đó, cho script được phục vụ ở đó và cho trải nghiệm của trang ngoài vùng. Nếu cần thay kiến trúc triển khai, đó là thay đổi riêng cần được xem xét, không phải nhánh tự chữa lỗi của một nút Đăng ký.

## 4. Hợp đồng của lab: thao tác giả, bằng chứng thật về logic

### 4.1. Ba lớp được tách riêng

1. **Catalog kế hoạch:** chỉ có ba cấu hình đã biết; `planFor()` phân giải chúng thành snapshot bất biến.
2. **Port RAM:** mô phỏng một yêu cầu chờ, trả kết quả hoặc lỗi khi người học bấm Bước kế; chỉ Map riêng của fixture được thay đổi.
3. **View model:** chống gửi trùng khi pending, phân loại kết quả, giữ generation để bỏ kết quả đến muộn.

Trong code, từ `view` chỉ bộ điều phối giao diện của ứng dụng. Từ `clientControl` chỉ dữ liệu mô phỏng cho controller của client. Không dùng cùng một biến `controller` cho cả hai khái niệm.

### 4.2. Mười hai preset hữu hạn

| Preset | Câu hỏi chính | Kết quả sau gửi và một Bước kế |
| --- | --- | --- |
| `fresh` | Đăng ký lần đầu có phải đã control? | Registration có installing, chưa active/control |
| `narrow` | Scope tường minh hẹp hơn có được giữ nguyên? | Scope `/learn/focus/` |
| `editor` | Một cấu hình khác có bị ghép nhầm script? | Script và scope riêng của editor |
| `existing` | Cùng scope có tạo thêm registration? | Vẫn một registration trong Map |
| `waiting` | Bản cũ active, bản mới chờ được đọc thế nào? | Active v1 và waiting v2 cùng được giữ |
| `outside` | Trang ngoài phạm vi có tự được control? | Registration tồn tại, client vẫn ngoài phạm vi |
| `denied` | Port từ chối theo chính sách thì làm gì? | FAILED, không tự thử lại |
| `load-error` | Lỗi xử lý script có biến thành thành công? | FAILED, không có registration mới |
| `bad-result` | Port đã đổi registry nhưng DTO trả sai thì sao? | FAILED ở view, không tự hoàn tác registry |
| `sync-error` | Port ném trước khi trả Promise thì sao? | FAILED được bắt ở cùng ranh giới |
| `unsupported` | Không có khả năng thì có gọi port? | BLOCKED, số calls bằng 0 |
| `insecure` | Không thỏa điều kiện fixture thì có gọi port? | BLOCKED, số calls bằng 0 |

Trong preset `bad-result`, giá trị trả về sai là một lỗi hợp đồng được tạo sẵn để kiểm bộ điều phối, không phải mô phỏng chi tiết triển khai browser. Bài cố ý để registry đã thay đổi trước lỗi đó. Câu kết luận đúng là “view chưa nhận được kết quả có thể dùng”, không phải “chắc chắn chưa có tác dụng”.

### 4.3. Sơ đồ trách nhiệm

```mermaid
flowchart TD
  A[Chọn một preset cố định] --> B[Đọc kế hoạch đã cho phép]
  B --> C{Khả năng và ngữ cảnh hợp lệ?}
  C -->|Không| D[BLOCKED, không gọi port]
  C -->|Có| E{Đang chờ một lượt?}
  E -->|Có| F[BUSY, không gửi thêm]
  E -->|Không| G[Chụp plan và generation]
  G --> H[Gửi vào port RAM]
  H --> I{Kết quả hoặc lỗi}
  I -->|Lỗi| J[FAILED có nguyên nhân]
  I -->|Snapshot| K{View còn nhận kết quả?}
  K -->|Không| L[OUTDATED, không sửa view]
  K -->|Có| M{Đúng hợp đồng plan?}
  M -->|Không| J
  M -->|Có| N[REGISTERED_IN_LAB]
  N --> O[Lấy mẫu registry riêng]
  O --> P[Lấy mẫu clientControl riêng]
  L --> O
```

Không có cạnh từ OUTDATED sang xóa registry, cũng không có cạnh từ REGISTERED sang “offline sẵn sàng”. Hai sự vắng mặt này là một phần của thiết kế, không phải chức năng chưa kịp thêm.

## 5. Ví dụ hoàn chỉnh: trang đăng ký giả không tạo Service Worker

### 5.1. Cách chạy và đầu ra chuẩn

Sao chép toàn bộ HTML dưới đây vào một tài liệu học tập mới do bạn quản lý. Không cần tạo file worker hay máy chủ. Mở trang đó chỉ chạy UI và mô hình RAM; các URL bên trong không được tải. Không dán code vào trang tài khoản hoặc công cụ quản trị có dữ liệu thật.

Ở ca `fresh`, bấm **Gửi đăng ký giả**, rồi **Bước kế của port**. Bạn cần thấy:

- `phase` của view là `registered`.
- Registration có `installing` v1.
- `readySample.kind` vẫn `PENDING_IN_LAB`.
- `clientControl` vẫn `null`.

Bấm **Hoàn tất vòng đời giả**: active v1 xuất hiện và mẫu ready thay đổi, nhưng clientControl vẫn chưa đổi. Bấm **Điều hướng giả** mới gán dữ liệu control cho client mô phỏng. Không nút nào điều hướng trang thực.

```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Đăng ký và scope: mô hình RAM</title>
<style>
  body { max-width: 64rem; margin: 2rem auto; padding: 0 1rem;
    font: 1rem/1.6 system-ui, sans-serif; color: #172437; background: #f5f7fb; }
  main { background: white; padding: 1.2rem; border: 1px solid #bdcadb; }
  label { display: block; font-weight: 650; }
  select, button { font: inherit; padding: .55rem; margin: .3rem .3rem .3rem 0; }
  button:focus-visible, select:focus-visible { outline: 3px solid #085fd0; }
  button:disabled { opacity: .6; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; padding: .8rem;
    background: #edf2fa; border: 1px solid #c8d3e3; }
  .notice { border-left: .35rem solid #8a4c00; padding: .6rem;
    background: #fff3dc; }
</style>
</head>
<body>
<main>
<h1>Đăng ký giả, đọc đúng bằng chứng</h1>
<p class="notice">Chỉ RAM. Không đăng ký worker, không tải script,
không đọc browser registration, không kiểm chứng ngoại tuyến.</p>
<label for="case-select">Preset tổng hợp</label>
<select id="case-select">
  <option>fresh</option><option>narrow</option><option>editor</option>
  <option>existing</option><option>waiting</option><option>outside</option>
  <option>denied</option><option>load-error</option><option>bad-result</option>
  <option>sync-error</option><option>unsupported</option><option>insecure</option>
</select>
<div>
  <button id="start" type="button">Gửi đăng ký giả</button>
  <button id="step" type="button">Bước kế của port</button>
  <button id="life" type="button">Hoàn tất vòng đời giả</button>
  <button id="navigate" type="button">Điều hướng giả</button>
  <button id="detach" type="button">Bỏ nhận kết quả của view</button>
  <button id="reset" type="button">Tạo fixture RAM mới</button>
</div>
<p id="notice" role="status" aria-live="polite"></p>
<h2>Snapshot có thể đối chiếu</h2>
<pre id="output"></pre>
</main>
<script id="lesson-core">
(() => {
  "use strict";
  if (typeof URL !== "function" || typeof Map !== "function" ||
      typeof Set !== "function" || typeof Promise !== "function") {
    globalThis.registrationLesson = Object.freeze({ available: false });
    return;
  }
  const ORIGIN = "https://learning.example";
  const BASE = ORIGIN + "/learn/lesson/intro";
  const copy = value => JSON.parse(JSON.stringify(value));
  const has = (object, key) => Object.prototype.hasOwnProperty.call(object, key);
  const PLANS = Object.freeze({
    learn: Object.freeze({ script: "/learn/sw.js" }),
    focus: Object.freeze({ script: "/learn/sw.js", scope: "/learn/focus/" }),
    editor: Object.freeze({ script: "/learn/editor/sw.js", scope: "/learn/editor/" })
  });
  const CASES = Object.freeze({
    fresh: { plan: "learn" },
    narrow: { plan: "focus" },
    editor: { plan: "editor" },
    existing: { plan: "learn", seed: true },
    waiting: { plan: "learn", seed: true, update: true },
    outside: { plan: "learn", page: ORIGIN + "/catalog/" },
    denied: { plan: "learn", fault: "denied" },
    "load-error": { plan: "learn", fault: "load-error" },
    "bad-result": { plan: "learn", fault: "bad-result" },
    "sync-error": { plan: "learn", fault: "sync-error" },
    unsupported: { plan: "learn", supported: false },
    insecure: { plan: "learn", secure: false }
  });
  function fail(code) {
    const error = new Error(code);
    error.code = code;
    return error;
  }
  function planFor(id, base = BASE) {
    if (typeof id !== "string" || !has(PLANS, id)) throw fail("PLAN_NOT_ALLOWED");
    const baseURL = new URL(base);
    if (baseURL.origin !== ORIGIN) throw fail("BASE_NOT_ALLOWED");
    const config = PLANS[id];
    const script = new URL(config.script, baseURL);
    const scope = has(config, "scope") ? new URL(config.scope, baseURL)
      : new URL("./", script);
    return Object.freeze({ id, scriptURL: script.href, scopeURL: scope.href,
      source: has(config, "scope") ? "explicit" : "default", type: "classic" });
  }
  function assertPlan(candidate) {
    if (!candidate || typeof candidate !== "object") throw fail("BAD_PLAN");
    const expected = planFor(candidate.id);
    for (const field of ["id", "scriptURL", "scopeURL", "source", "type"]) {
      if (candidate[field] !== expected[field]) throw fail("BAD_PLAN");
    }
    return expected;
  }
  function worker(plan, id, state) {
    return { id, scriptURL: plan.scriptURL, state };
  }
  function initialRecord(plan) {
    return { scope: plan.scopeURL, installing: null, waiting: null, active: null };
  }
  function validateReply(reply, plan) {
    if (!reply || typeof reply !== "object" || reply.scope !== plan.scopeURL) {
      throw fail("BAD_REPLY");
    }
    const states = { installing: "installing", waiting: "installed", active: "activated" };
    for (const slot of Object.keys(states)) {
      if (!has(reply, slot)) throw fail("BAD_REPLY");
      const item = reply[slot];
      if (item === null) continue;
      if (!item || typeof item !== "object" ||
          !["v1", "v2"].includes(item.id) || item.scriptURL !== plan.scriptURL ||
          item.state !== states[slot]) throw fail("BAD_REPLY");
    }
    if (!reply.installing && !reply.waiting && !reply.active) throw fail("BAD_REPLY");
    return copy(reply);
  }
  function chooseRegistration(records, clientURL) {
    const client = new URL(clientURL);
    if (client.origin !== ORIGIN) return null;
    const found = records.filter(record => {
      const scope = new URL(record.scope);
      return scope.origin === client.origin && client.href.startsWith(scope.href);
    }).sort((a, b) => b.scope.length - a.scope.length);
    return found.length ? copy(found[0]) : null;
  }
  function createPort(config) {
    const records = new Map();
    let pending = null;
    let calls = 0;
    let commits = 0;
    if (config.seed) {
      const plan = planFor(config.plan);
      const record = initialRecord(plan);
      record.active = worker(plan, "v1", "activated");
      records.set(record.scope, record);
    }
    function inspect() {
      return { calls, commits, pending: pending !== null,
        registrations: [...records.values()].map(copy) };
    }
    function register(candidate) {
      const plan = assertPlan(candidate);
      calls += 1;
      if (config.fault === "sync-error") throw fail("PORT_THROW");
      if (pending) return Promise.reject(fail("PORT_BUSY"));
      return new Promise((resolve, reject) => {
        pending = () => {
          if (config.fault === "denied") return reject(fail("POLICY_REJECTED"));
          if (config.fault === "load-error") return reject(fail("SCRIPT_REJECTED"));
          let record = records.get(plan.scopeURL);
          if (!record) {
            if (records.size >= 3) return reject(fail("LAB_CAP"));
            record = initialRecord(plan);
            record.installing = worker(plan, "v1", "installing");
            records.set(plan.scopeURL, record);
            commits += 1;
          } else if (config.update) {
            record.waiting = worker(plan, "v2", "installed");
            commits += 1;
          }
          const result = copy(record);
          if (config.fault === "bad-result") result.scope = ORIGIN + "/learn/invalid/";
          resolve(result);
        };
      });
    }
    function step() {
      if (!pending) return false;
      const job = pending;
      pending = null;
      job();
      return true;
    }
    function advanceLifecycle() {
      let changed = 0;
      for (const record of records.values()) {
        if (record.installing && !record.active && !record.waiting) {
          record.active = { ...record.installing, state: "activated" };
          record.installing = null;
          changed += 1;
        }
      }
      return changed;
    }
    return Object.freeze({ register, step, advanceLifecycle, inspect });
  }
  function createView(port, options) {
    let closed = false;
    let generation = 0;
    let state = { phase: "idle", busy: false, planId: null, scope: null,
      registration: null, error: null, listenerErrors: 0 };
    const listeners = new Set();
    const inspect = () => copy(state);
    function publish(patch) {
      state = { ...state, ...patch };
      for (const listener of [...listeners]) {
        try { listener(inspect()); }
        catch { state.listenerErrors += 1; }
      }
    }
    function subscribe(listener) {
      if (closed) return () => {};
      if (typeof listener !== "function") throw fail("BAD_LISTENER");
      listeners.add(listener);
      try { listener(inspect()); } catch { state.listenerErrors += 1; }
      return () => listeners.delete(listener);
    }
    async function start(id) {
      if (closed) return { kind: "CLOSED" };
      if (state.busy) return { kind: "BUSY" };
      const token = ++generation;
      if (!options.supported || !options.secure) {
        const code = !options.supported ? "UNSUPPORTED_IN_FIXTURE" : "INSECURE_IN_FIXTURE";
        publish({ phase: "blocked", busy: false, error: code });
        return { kind: "BLOCKED", code };
      }
      let plan;
      try { plan = planFor(id); }
      catch (error) {
        publish({ phase: "failed", busy: false, error: error.code });
        return { kind: "FAILED", code: error.code };
      }
      publish({ phase: "pending", busy: true, planId: plan.id, scope: plan.scopeURL,
        registration: null, error: null });
      try {
        const raw = await port.register(plan);
        if (closed || token !== generation) return { kind: "OUTDATED" };
        const registration = validateReply(raw, plan);
        publish({ phase: "registered", busy: false, registration, error: null });
        return { kind: "REGISTERED_IN_LAB", scope: registration.scope };
      } catch (error) {
        if (closed || token !== generation) return { kind: "OUTDATED" };
        const code = typeof error?.code === "string" ? error.code : "PORT_FAILURE";
        publish({ phase: "failed", busy: false, error: code });
        return { kind: "FAILED", code };
      }
    }
    function detach() {
      if (closed) return false;
      closed = true;
      generation += 1;
      publish({ phase: "detached", busy: false });
      listeners.clear();
      return true;
    }
    return Object.freeze({ start, detach, subscribe, inspect,
      listenerCount: () => listeners.size });
  }
  function worldFor(id = "fresh") {
    if (typeof id !== "string" || !has(CASES, id)) throw fail("CASE_NOT_ALLOWED");
    const config = { supported: true, secure: true, ...CASES[id] };
    const pageURL = config.page || BASE;
    const port = createPort(config);
    const view = createView(port, config);
    let clientControl = null;
    if (config.seed) {
      const registration = chooseRegistration(port.inspect().registrations, pageURL);
      if (registration?.active) clientControl = {
        scope: registration.scope, workerId: registration.active.id
      };
    }
    function readySample() {
      const registration = chooseRegistration(port.inspect().registrations, pageURL);
      return registration?.active
        ? { kind: "MATCHING_ACTIVE_IN_LAB", scope: registration.scope }
        : { kind: "PENDING_IN_LAB" };
    }
    function navigate() {
      const registration = chooseRegistration(port.inspect().registrations, pageURL);
      clientControl = registration?.active
        ? { scope: registration.scope, workerId: registration.active.id } : null;
      return copy(clientControl);
    }
    function inspect() {
      return { preset: id, pageURL, plan: planFor(config.plan), view: view.inspect(),
        port: port.inspect(), readySample: readySample(), clientControl: copy(clientControl) };
    }
    return Object.freeze({ view, port, readySample, navigate, inspect,
      start: () => view.start(config.plan) });
  }
  globalThis.registrationLesson = Object.freeze({ available: true, planFor,
    validateReply, chooseRegistration, worldFor,
    cases: Object.freeze(Object.keys(CASES)) });
})();
</script>
<script id="lesson-ui">
(() => {
  "use strict";
  const api = globalThis.registrationLesson;
  if (typeof document === "undefined") return;
  const node = id => document.getElementById(id);
  const notice = node("notice");
  if (!api?.available) {
    notice.textContent = "Thiếu primitive cần cho lab; chưa thực hiện thao tác nào.";
    for (const id of ["start", "step", "life", "navigate", "detach", "reset"]) {
      node(id).disabled = true;
    }
    return;
  }
  let world;
  let unsubscribe = () => {};
  let lastAction = "Fixture mới, chưa gửi yêu cầu.";
  function draw() {
    if (!world) return;
    const snapshot = world.inspect();
    node("output").textContent = JSON.stringify(snapshot, null, 2);
    notice.textContent = lastAction + " Phase view: " + snapshot.view.phase + ". Chỉ RAM.";
    node("start").disabled = snapshot.view.busy || snapshot.view.phase === "detached";
    node("step").disabled = !snapshot.port.pending;
    node("detach").disabled = snapshot.view.phase === "detached";
  }
  function reset() {
    unsubscribe();
    if (world) world.view.detach();
    world = api.worldFor(node("case-select").value);
    lastAction = "Fixture mới, chưa gửi yêu cầu.";
    unsubscribe = world.view.subscribe(draw);
    draw();
  }
  node("start").addEventListener("click", () => {
    const owner = world;
    lastAction = "Đã yêu cầu gửi vào port giả.";
    const work = owner.start();
    draw();
    work.then(outcome => {
      if (world !== owner) return;
      lastAction = "Kết quả lời gọi: " + outcome.kind;
      draw();
    });
  });
  node("step").addEventListener("click", async () => {
    const owner = world;
    const ran = owner.port.step();
    await Promise.resolve();
    if (world !== owner) return;
    lastAction = ran ? "Đã chạy một job RAM." : "Không có job đang chờ.";
    draw();
  });
  node("life").addEventListener("click", () => {
    const count = world.port.advanceLifecycle();
    lastAction = "Số installing được đổi sang active trong RAM: " + count;
    draw();
  });
  node("navigate").addEventListener("click", () => {
    world.navigate();
    lastAction = "Đã lấy mẫu control cho một điều hướng giả, không đổi trang thật.";
    draw();
  });
  node("detach").addEventListener("click", () => {
    world.view.detach();
    lastAction = "View bỏ nhận kết quả; job ở port không bị hoàn tác.";
    draw();
  });
  node("reset").addEventListener("click", reset);
  node("case-select").addEventListener("change", reset);
  reset();
})();
</script>
</body>
</html>
```

### 5.2. Ba quyết định thiết kế cần giữ khi áp dụng ý tưởng

**Quyết định thứ nhất: catalog thay cho ô nhập URL.** Lab cần dạy mối quan hệ giữa cấu hình và kết quả, không cần nhận cấu hình từ bên ngoài. Tên preset chọn dữ kiện hữu hạn; kế hoạch được dựng lại từ allowlist ở ranh giới port. Đổi DOM select không thể âm thầm biến đường dẫn thành một đích khác trong hợp đồng này.

**Quyết định thứ hai: registry, view và client là ba snapshot riêng.** Một lỗi kết quả không xóa dấu vết tác dụng. View đã detach không khiến registration biến mất. Bước activate của mô hình không trực tiếp sửa clientControl. Việc phân tách làm các kết luận sai xuất hiện thành chênh lệch có thể kiểm bằng assertion.

**Quyết định thứ ba: sự chậm được điều khiển bằng cổng, không bằng thời gian chờ.** Port chỉ giữ một job; người học tạo đúng khoảng pending cần kiểm rồi bấm một lần. Không cần mạng, timer hoặc chạy thử nhiều lần để hy vọng bắt được callback cũ. Single-flight của view là chính sách UI, không phải nhận định về thuật toán hàng đợi native.

### 5.3. Những gì trong code cố ý không giống nền tảng

- Port trả **DTO snapshot** sao chép, không trả đối tượng `ServiceWorkerRegistration` sống. Không kiểm identity DTO để suy identity registration native.
- `advanceLifecycle()` là nút đổi dữ kiện RAM; nó không phải API activation và không cưỡng bức worker waiting thành active.
- `readySample()` trả object ngay; nó không chờ hay reject và không phải polyfill `ready`.
- `navigate()` chỉ thay một biến trong world, không tải lại trang và không chứng minh quy trình navigation thật.
- Hai boolean `supported`, `secure` là điều kiện fixture. Code không phát hiện engine, mode duyệt hoặc chính sách máy thật.
- Port không mô hình hóa storage key, tải/parse script, CSP, Trusted Types, HTTP, partition, eviction hay toàn bộ hàng đợi công việc.

Những giới hạn này không làm bài kiểm logic vô ích. Chúng chỉ xác định điều mà test được phép kết luận: bộ điều phối có phân biệt trạng thái và giữ ranh giới của chính nó hay không.

## 6. Đọc sâu các ranh giới trong bộ điều phối

### 6.1. Pending là quyền sở hữu một lượt, không phải tất cả hệ thống đang dừng

Ngay sau `start()`, state được chuyển sang pending trước khi gọi port. Do đó hai thao tác liên tiếp trong cùng lượt JavaScript vẫn gặp guard BUSY. Không phải chờ renderer cập nhật nút disabled mới chặn lần thứ hai.

Nút disabled giúp người dùng hiểu trạng thái, nhưng guard trong model mới là ranh giới quyết định. Khi test trực tiếp gọi `world.start()` hai lần, lần thứ hai phải trả BUSY và `port.calls` vẫn bằng một. Nếu chỉ kiểm UI bằng ảnh, bạn chưa kiểm trường hợp gọi qua một đường khác.

Khi thất bại terminal, busy được trả về false và người học có thể quyết định thử lại. Lab không tự gọi lại trong catch. Một thông báo lỗi cũng không tự mở scope khác để tìm một cấu hình “chạy được”.

### 6.2. Chụp kế hoạch trước khi await

Plan gồm toàn string và được dựng từ catalog cố định. View không giữ object config mà UI có thể sửa giữa chừng. `assertPlan()` ở port đối chiếu lại toàn bộ field quan trọng với catalog; những object có id đúng nhưng script hoặc scope bị đổi sẽ không qua.

Việc validate ở cả hai đầu không phải kỹ thuật chứng minh nền tảng sẽ chấp nhận cấu hình. Đầu thứ nhất bảo vệ quyết định UI; đầu thứ hai bảo vệ hợp đồng port. Trong kiến trúc thật, một adapter vẫn phải chuyển lỗi môi trường về kết quả có thể giải thích.

Dữ liệu trả về cũng được kiểm trước khi trở thành view state. Mã BAD_REPLY khác POLICY_REJECTED: một cái nói về hình dạng snapshot mà app nhận, cái kia là kết quả từ chối cố định của fixture.

### 6.3. View cũ không được tự xóa hệ quả của lời gọi

Thử ca fresh theo thứ tự: start → detach → step. Job RAM vẫn chạy và có thể tạo registration. Promise phía view trả OUTDATED; snapshot view vẫn detached và không nhận registration mới.

Đây không phải rò rỉ bị bỏ quên. Quyền đang bị thu hồi là quyền **công bố vào một view đã rời đi**. Port không cung cấp thao tác cancel; cũng không có bằng chứng cho phép ứng dụng hoàn tác công việc ở cấp registration. Tự động xóa vì một callback cũ đã về có thể tác động các client khác trong một ứng dụng thật.

Trong lab, mọi thứ chỉ ở RAM của trang học. Kết luận vẫn hữu ích: luôn ghi tên tài nguyên đang dọn. Gỡ subscription của view khác với hủy yêu cầu, xóa registration hay xóa cache. Không dùng một từ cleanup cho cả bốn việc.

### 6.4. Lấy mẫu lifecycle không làm mới DTO cũ

Sau khi fresh đã registered, `view.registration.installing` là snapshot lúc lời gọi trả về. Bấm nút lifecycle sẽ làm registry active nhưng không âm thầm sửa snapshot đó. Nhãn này có thể trông “cũ”, và đó chính là thông tin cần học: snapshot có thời điểm.

Ứng dụng thật cần thiết kế quan sát các thay đổi liên quan nếu muốn hiển thị trạng thái sống. Trong phạm vi bài, panel registry riêng là cách minh bạch hơn việc dùng DTO cũ rồi coi nó tự cập nhật. Bài không cài listener vòng đời native.

Nếu một màn hình cần nhãn active hiện tại, hãy định nghĩa riêng nguồn dữ liệu và lúc lấy mẫu. Không đổi nghĩa field `registration` từ “kết quả lời gọi” sang “sự thật mới nhất” mà không đổi hợp đồng.

### 6.5. Registration phù hợp chưa có active không nhường sang scope khác trong mô hình

`chooseRegistration()` chọn scope dài nhất trước, rồi `readySample()` mới xét active. Đừng lọc trước danh sách để chỉ giữ scope có active, vì làm vậy có thể biến “registration cụ thể chưa active” thành “lấy worker của một scope rộng hơn” mà người học không nhận ra.

Bạn có thể kiểm bằng hai record tổng hợp, một scope chính đã active và một scope editor chưa active. Chọn cho trang editor phải ra record editor. Đây là phép kiểm pure function, không chạy môi trường browser hoặc tạo một worker mới.

Tình huống phạm vi chồng nhau này dùng để đọc quy tắc, không khuyến khích tạo nhiều registration chồng lấn. Với sản phẩm nhỏ, một cấu hình có chủ sở hữu rõ thường dễ vận hành và giải thích hơn.

### 6.6. Observer lỗi không đổi kết quả thao tác

Listener của view có thể ném lỗi. `publish()` đếm lỗi đó trong `listenerErrors` nhưng vẫn giữ state đã nhận và tiếp tục các listener còn lại. Nếu một logger lỗi mà bị biến thành “đăng ký thất bại”, người vận hành có thể thử lại một thao tác vốn đã xong.

Sự tách biệt này không nhằm che lỗi render. Một ứng dụng cần ghi nhận và sửa lỗi view, nhưng dùng tên đúng: “không trình bày được kết quả” khác “port từ chối thao tác”. Trong lab, counter là bằng chứng chẩn đoán hữu hạn, không gửi telemetry đi đâu.

## 7. Ma trận chạy tay và bộ kiểm thử công bố

### 7.1. Dự đoán trước khi bấm

| Ca và thứ tự | Snapshot phải giữ | Kết luận không được viết |
| --- | --- | --- |
| fresh → start | pending, calls1, registrations0 | Worker đã active |
| fresh → start → step | registered, installing v1 | Trang hiện tại đã được control |
| thêm lifecycle | readySample có active, clientControl null | Ready nghĩa là current client đã control |
| thêm navigate | clientControl workerId v1 | Các tài nguyên ngoại tuyến đã đủ |
| waiting → start → step → lifecycle | active v1, waiting v2 không bị ép đổi | Bản mới đã chiếm quyền |
| outside → start → step → lifecycle → navigate | registration tồn tại, clientControl null | Đăng ký lỗi vì trang này ngoài scope |
| fresh → start hai lần | một calls, kết quả lần hai BUSY | Browser chỉ cho một job toàn origin |
| fresh → start → detach → step | view detached, registry có tác dụng | Detach hoàn tác đăng ký |
| bad-result → start → step | failed BAD_REPLY, commits1 | Failed luôn chứng minh chưa đổi gì |
| unsupported → start | blocked, calls0 | Chắc chắn engine không hỗ trợ trên mọi thiết bị |

Một lượt không đủ để kiểm mọi đường. Mỗi dòng dùng fixture mới; không cộng dồn record hoặc trạng thái của ca trước. Những mô tả native cần test độc lập trong môi trường có chủ sở hữu, không dùng bảng RAM này làm chứng cứ thay thế.

### 7.2. Test chạy trên core đã lưu

Sau khi HTML đã chạy, gọi hàm dưới đây trong môi trường học tập. Nó dùng cùng core; không gọi Service Worker thật. Test dùng `step()` làm cổng xác định, không dùng sleep. Trong Node có thể trích nội dung script `lesson-core` vào một VM cô lập rồi chạy đoạn test với URL/Promise/Map/Set chuẩn; không cần DOM để kiểm phần này.

```js
async function runRegistrationTests(api = globalThis.registrationLesson) {
  if (!api?.available) throw new Error("Core lab chưa sẵn sàng");
  let passed = 0;
  const check = (value, label) => {
    if (!value) throw new Error(label);
    passed += 1;
  };
  const finish = async world => {
    const promise = world.start();
    check(world.port.step(), "có một job để bước");
    return promise;
  };
  const main = api.planFor("learn");
  check(main.scopeURL === "https://learning.example/learn/", "default scope");
  check(main.source === "default", "nguồn scope");
  check(api.planFor("focus").source === "explicit", "explicit scope");
  check(api.planFor("editor").scriptURL.endsWith("/learn/editor/sw.js"), "editor script");
  check(api.planFor("learn", "https://learning.example/other/page").scopeURL === main.scopeURL,
    "root-relative không đổi theo vị trí view");
  for (const id of ["toString", "unknown", "__proto__"]) {
    let rejected = false;
    try { api.planFor(id); } catch { rejected = true; }
    check(rejected, "catalog không nhận " + id);
  }
  for (const id of [null, { toString: () => "fresh" }]) {
    let rejected = false;
    try { api.worldFor(id); } catch { rejected = true; }
    check(rejected, "preset phải là tên string đã biết");
  }
  {
    const w = api.worldFor("fresh");
    check(w.inspect().port.calls === 0, "fresh chưa gửi");
    const pending = w.start();
    check(w.view.inspect().phase === "pending", "pending đồng bộ");
    check(w.view.inspect().busy, "có owner lượt");
    check((await w.start()).kind === "BUSY", "single-flight");
    check(w.port.inspect().calls === 1, "không gửi trùng");
    check(w.port.step(), "settle fresh");
    check((await pending).kind === "REGISTERED_IN_LAB", "registered");
    check(w.view.inspect().registration.installing.id === "v1", "installing snapshot");
    check(w.readySample().kind === "PENDING_IN_LAB", "chưa ready");
    check(w.inspect().clientControl === null, "chưa control");
    check(w.port.advanceLifecycle() === 1, "lifecycle một record");
    check(w.readySample().kind === "MATCHING_ACTIVE_IN_LAB", "active sample");
    check(w.inspect().clientControl === null, "active khác control");
    check(w.view.inspect().registration.active === null, "DTO cũ không tự đổi");
    check(w.navigate().workerId === "v1", "điều hướng giả");
    check(!w.port.step(), "không bịa job sau settle");
  }
  for (const name of ["narrow", "editor"]) {
    const w = api.worldFor(name);
    const result = await finish(w);
    check(result.kind === "REGISTERED_IN_LAB", name + " đăng ký");
    check(w.view.inspect().registration.scope === w.inspect().plan.scopeURL, name + " scope");
  }
  {
    const w = api.worldFor("existing");
    await finish(w);
    check(w.port.inspect().registrations.length === 1, "không nhân registration");
    check(w.port.inspect().commits === 0, "same fixture không đổi record");
    check(w.view.inspect().registration.active.id === "v1", "giữ active cũ");
  }
  {
    const w = api.worldFor("waiting");
    await finish(w);
    const record = w.port.inspect().registrations[0];
    check(record.active.id === "v1", "active cũ");
    check(record.waiting.id === "v2", "waiting mới");
    check(w.port.advanceLifecycle() === 0, "không ép waiting");
    check(w.navigate().workerId === "v1", "vẫn control bằng active cũ trong lab");
  }
  {
    const w = api.worldFor("outside");
    await finish(w);
    w.port.advanceLifecycle();
    check(w.readySample().kind === "PENDING_IN_LAB", "ngoài scope chưa ready");
    check(w.navigate() === null, "ngoài scope không control");
    check(w.port.inspect().registrations.length === 1, "registration vẫn tồn tại");
  }
  for (const name of ["denied", "load-error", "sync-error"]) {
    const w = api.worldFor(name);
    const pending = w.start();
    w.port.step();
    check((await pending).kind === "FAILED", name + " failed");
    check(w.port.inspect().registrations.length === 0, name + " không tạo record");
    check(!w.view.inspect().busy, name + " bỏ busy");
  }
  {
    const w = api.worldFor("bad-result");
    const result = await finish(w);
    check(result.code === "BAD_REPLY", "kiểm DTO trả về");
    check(w.port.inspect().commits === 1, "failed view không chứng minh không tác dụng");
    check(w.view.inspect().registration === null, "không công bố DTO sai");
  }
  for (const name of ["unsupported", "insecure"]) {
    const w = api.worldFor(name);
    check((await w.start()).kind === "BLOCKED", name + " blocked");
    check(w.port.inspect().calls === 0, name + " không gọi port");
    check(!w.port.inspect().pending, name + " không có job");
  }
  {
    const w = api.worldFor("fresh");
    const pending = w.start();
    check(w.view.detach(), "detach lần đầu");
    check(!w.view.detach(), "detach idempotent");
    check(w.view.listenerCount() === 0, "đã bỏ subscribers");
    w.port.step();
    check((await pending).kind === "OUTDATED", "kết quả đến muộn");
    check(w.view.inspect().phase === "detached", "không hồi sinh view");
    check(w.port.inspect().commits === 1, "port vẫn có tác dụng");
    check((await w.start()).kind === "CLOSED", "view cũ không gửi mới");
  }
  {
    const w = api.worldFor("fresh");
    const remove = w.view.subscribe(() => { throw new Error("observer fixture"); });
    await finish(w);
    check(w.view.inspect().phase === "registered", "observer không đổi kết quả");
    check(w.view.inspect().listenerErrors >= 3, "ghi nhận observer lỗi");
    remove();
    check(w.view.listenerCount() === 0, "unsubscribe");
  }
  return { passed, nativeRegistrationCalls: 0, networkCalls: 0 };
}
runRegistrationTests().then(result => console.log(result));
```

### 7.3. Test đúng mà kết luận vẫn có thể sai

Nếu tất cả assertions qua, bạn có thể kết luận logic lab giữ single-flight, phân loại dữ kiện và bỏ cập nhật view muộn theo hợp đồng đã viết. Bạn chưa kiểm nội dung script, khả năng cài đặt, lịch activation, lựa chọn controller, sự kiện native, lưu trữ lâu dài hay hỗ trợ của một phiên bản trình duyệt.

Bằng chứng kiểm tra Phase 1 trên **Node v24.24.0**: bộ công bố **75 assertions PASS**, **165 assertions logic/biên bổ sung PASS**, **112 assertions DOM/event-shim và thiếu primitive PASS**. Chín đơn vị JavaScript/script compile; cả năm lời giải và 22 snippet assertions chạy qua. Hai mutation chỉ trong RAM bị test công bố bắt đúng. Bẫy đọc các primitive native ghi nhận 0 lần truy cập. Đây không phải kiểm thử Service Worker native, browser navigation, policies, lifecycle, network, persistence, rendering, bàn phím hoặc công nghệ hỗ trợ; các phần đó **NOT_TESTED**.

Lượt rà soát độc lập **Phase 2** trên cùng Node v24.24.0 đọc lại toàn văn và chạy đúng code lấy từ Markdown: **75 assertions công bố PASS**, **240 assertions bổ sung PASS**, **98 assertions DOM/event-shim và thiếu primitive PASS**, **22 snippet assertions PASS**. Cả chín đơn vị JavaScript/script compile; năm lời giải chạy qua. Hai mutation chỉ trong bản sao RAM đều bị bộ công bố phát hiện. Các bẫy đọc navigator, cache/storage, mạng và worker native ghi nhận **0 lần truy cập**. Test UI còn đối chiếu reset trong lúc pending: job cũ có thể hoàn thành ở port riêng nhưng không ghi đè fixture mới. Đây là kiểm logic với shim điều khiển được, không phải kiểm UI hoặc Service Worker trong browser.

Việc console in `nativeRegistrationCalls: 0` ở test là mô tả thiết kế của đoạn test, không phải thiết bị đo tự phát hiện mọi primitive có thể chạy ở nơi khác. Khi kiểm độc lập, cần dùng cổng giả và bẫy truy cập native để củng cố ranh giới, cùng với đọc mã đã lưu. Không dùng số lượng assertions như một chứng chỉ browser compatibility.

Một mutation hữu ích trong RAM là bỏ kiểm generation sau await. Khi đó test detach sẽ thấy view hồi sinh. Mutation thứ hai là đổi `readySample` để xem registration tồn tại như ready; checkpoint trước active sẽ bắt sai. Chỉ thay code trong một bản sao test do bạn sở hữu, không sửa trang thật hoặc môi trường trình duyệt đang có đăng ký.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần tìm | Cách sửa có thể kiểm chứng trong bài |
| --- | --- | --- |
| Báo “ngoại tuyến sẵn sàng” sau Promise đăng ký | Trộn kết quả registration với sản phẩm offline | Chỉ báo REGISTERED; fresh vẫn chưa active/control |
| Script URL thay đổi khi chuyển view | Đọc đường tương đối mà không giữ API base | Chạy bảng URL; dùng catalog root-relative đã xác định |
| Scope mặc định được tính từ trang gọi | Nhầm base của scope tường minh với thư mục script mặc định | Kiểm riêng `new URL("./", script)` trong plan default |
| Trang catalog không có controller bị coi là lỗi đăng ký | Nhầm phạm vi client với kết quả thao tác | Kiểm registry tồn tại và clientControl null ở outside |
| Bấm hai lần tạo hai công việc | Chỉ khóa nút bằng render sau đó | Guard busy trong model trước khi gọi port; calls phải bằng1 |
| Active v1/waiting v2 bị trình bày như đang chạy v2 | Đọc “mới nhất” thay cho slot active | Hiển thị riêng các slot, không ép waiting |
| View đã rời đi vẫn hiện kết quả | Callback không kiểm generation/quyền nhận | start→detach→step phải trả OUTDATED và giữ detached |
| View cũ tự xóa registration khi kết quả đến muộn | Nhầm thu hồi view với hoàn tác hệ quả | Không có lệnh xóa trong cleanup view; chỉ gỡ subscribers |
| Failed luôn được viết là “chưa thay đổi gì” | Lỗi DTO/observer bị gộp với lỗi trước tác dụng | Ca bad-result phải giữ commits1 nhưng không dùng DTO sai |
| Snapshot installing không đổi sau bước lifecycle bị xem là bug | Tưởng DTO là đối tượng sống | Giữ nhãn snapshot; đọc registry ở một panel riêng |
| Lọc active trước rồi mới chọn scope dài nhất | Trộn chọn registration với khả năng dùng worker | Chọn scope trước, xét slot sau bằng pure-function test |
| Thấy lỗi môi trường thì lặp hoặc mở rộng phạm vi | Dùng thay đổi triển khai làm retry tự động | Giữ chức năng nền dùng được, dừng và chẩn đoán có phạm vi |

Bảng trên là tiêu chí tìm lỗi trong thiết kế, không phải danh sách mẹo để vượt qua hạn chế của nền tảng. Đường sửa có thể là không dùng tính năng ở môi trường hiện tại và giữ trải nghiệm cơ bản hoạt động.

## Bài thực hành

Mỗi bài dùng fixture mới hoặc object thuần tổng hợp. Không thay port bằng API native, không chạy URL mạng và không tạo thêm registration trong trình duyệt. Viết dự đoán trước khi mở lời giải. Cả năm bài độc lập; không cộng dồn state.

### Bài 1. Hai cách phân giải không được tráo

Viết `resolutionTable()` dùng `URL` để trả ba object cho ba dòng ở bảng phần 3.1. Mỗi object chỉ có `script` và `scope`. Assertion phải bắt được việc scope mặc định lấy từ thư mục script, không lấy từ một biến base chưa đọc kỹ.

<details>
<summary>Mở lời giải Bài 1 và giải thích</summary>

```js
function resolutionTable() {
  const rows = [
    ["https://learning.example/learn/lesson/intro", "./sw.js"],
    ["https://learning.example/learn/start", "./sw.js"],
    ["https://learning.example/learn/start", "/learn/sw.js"]
  ];
  const result = rows.map(([base, raw]) => {
    const script = new URL(raw, base);
    return { script: script.href, scope: new URL("./", script).href };
  });
  console.assert(result[0].scope === "https://learning.example/learn/lesson/");
  console.assert(result[1].scope === "https://learning.example/learn/");
  console.assert(result[2].script === result[1].script);
  return result;
}
resolutionTable();
```

Đây là phép thử phân giải URL, không kiểm file script có tồn tại. Giá trị đầu vào đều cố định nên không có đường chuyển dữ liệu bên ngoài thành đích đăng ký.

</details>

### Bài 2. Viết biên nhận không nói quá

Viết `freshCheckpoints(api)` trả bốn snapshot: trước gửi, sau port, sau lifecycle và sau điều hướng giả. Trong snapshot sau port, registration đã có nhưng ready/control chưa được khẳng định. Giữ kết quả lời gọi để khẳng định riêng kind.

<details>
<summary>Mở lời giải Bài 2 và giải thích</summary>

```js
async function freshCheckpoints(api = globalThis.registrationLesson) {
  const w = api.worldFor("fresh");
  const before = w.inspect();
  const pending = w.start();
  w.port.step();
  const receipt = await pending;
  const afterPort = w.inspect();
  w.port.advanceLifecycle();
  const afterLife = w.inspect();
  w.navigate();
  const afterNavigate = w.inspect();
  console.assert(receipt.kind === "REGISTERED_IN_LAB");
  console.assert(afterPort.readySample.kind === "PENDING_IN_LAB");
  console.assert(afterLife.clientControl === null);
  console.assert(afterNavigate.clientControl.workerId === "v1");
  return { before, afterPort, afterLife, afterNavigate };
}
freshCheckpoints();
```

Tên biên nhận không chứa từ offline. Bằng chứng afterLife chỉ ở registry RAM, còn control thuộc snapshot client ở bước sau. Nếu bài làm chỉ trả `true`, những điều kiện đổi nghĩa này bị mất.

</details>

### Bài 3. Chọn scope trước khi hỏi active

Dựng hai record thuần: `/learn/` active v1 và `/learn/editor/` chưa active nhưng installing v2. Dùng `chooseRegistration()` cho trang editor và trang catalog. Không được lọc bỏ record editor trước khi chọn.

<details>
<summary>Mở lời giải Bài 3 và giải thích</summary>

```js
function scopeBeforeActive(api = globalThis.registrationLesson) {
  const base = "https://learning.example";
  const records = [
    { scope: base + "/learn/", installing: null, waiting: null,
      active: { id: "v1", scriptURL: base + "/learn/sw.js", state: "activated" } },
    { scope: base + "/learn/editor/", active: null, waiting: null,
      installing: { id: "v2", scriptURL: base + "/learn/editor/sw.js", state: "installing" } }
  ];
  const editor = api.chooseRegistration(records, base + "/learn/editor/start");
  const catalog = api.chooseRegistration(records, base + "/catalog/");
  console.assert(editor.scope === base + "/learn/editor/");
  console.assert(editor.active === null);
  console.assert(catalog === null);
  console.assert(api.chooseRegistration(records, base + "/learn-editor/start") === null);
  return { editor, catalog };
}
scopeBeforeActive();
```

Kết quả chọn registration và kết quả active là hai giá trị riêng. Hàm chỉ đối chiếu fixture cùng origin trong RAM; không gọi getRegistration và không kiểm storage key native.

</details>

### Bài 4. Bỏ màn hình nhưng không bịa rollback

Viết `lateReceipt(api)` cho ca fresh: gửi, detach, step rồi await. Trả `viewPhase`, `receiptKind`, `commits` và `registrations`. Assertion phải đồng thời chứng minh view không hồi sinh và registry vẫn có tác dụng.

<details>
<summary>Mở lời giải Bài 4 và giải thích</summary>

```js
async function lateReceipt(api = globalThis.registrationLesson) {
  const w = api.worldFor("fresh");
  const pending = w.start();
  w.view.detach();
  w.port.step();
  const receipt = await pending;
  const result = {
    viewPhase: w.view.inspect().phase,
    receiptKind: receipt.kind,
    commits: w.port.inspect().commits,
    registrations: w.port.inspect().registrations.length
  };
  console.assert(result.viewPhase === "detached");
  console.assert(result.receiptKind === "OUTDATED");
  console.assert(result.commits === 1 && result.registrations === 1);
  console.assert(w.view.listenerCount() === 0);
  return result;
}
lateReceipt();
```

Hủy quyền công bố vào view không trở thành bằng chứng thao tác nền bị hủy. Nếu bài làm trả registrations0 bằng cách tự xóa, nó đã đổi hợp đồng và tác động tài nguyên không thuộc cleanup của view.

</details>

### Bài 5. Ba lỗi, ba lời giải thích

Viết `failureSummary(api)` chạy độc lập `unsupported`, `denied`, `bad-result`. Với mỗi ca, trả mã kết quả, lỗi, calls và commits. Phân biệt không gửi, gửi bị từ chối, gửi có tác dụng nhưng reply không dùng được. Không retry tự động.

<details>
<summary>Mở lời giải Bài 5 và giải thích</summary>

```js
async function failureSummary(api = globalThis.registrationLesson) {
  const result = [];
  for (const name of ["unsupported", "denied", "bad-result"]) {
    const w = api.worldFor(name);
    const pending = w.start();
    w.port.step();
    const receipt = await pending;
    result.push({ name, kind: receipt.kind, error: w.view.inspect().error,
      calls: w.port.inspect().calls, commits: w.port.inspect().commits });
  }
  console.assert(result[0].kind === "BLOCKED" && result[0].calls === 0);
  console.assert(result[1].kind === "FAILED" && result[1].commits === 0);
  console.assert(result[2].error === "BAD_REPLY" && result[2].commits === 1);
  console.assert(result.every(item => item.calls <= 1));
  return result;
}
failureSummary();
```

Cả ba ca đều chưa đủ điều kiện báo chức năng hoàn tất. Tuy nhiên hệ quả đã biết khác nhau. Một thông báo trung thực phải giữ điều kiện đó, thay vì dùng cùng câu “chưa có gì xảy ra”.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao scope mặc định phải tính cùng script URL, còn scope tường minh tương đối cần được đọc cùng API base?
2. Snapshot registration có active v1 và waiting v2 cho phép viết thông báo nào về phiên bản đang dùng?
3. Tại sao fresh sau lifecycle có readySample active nhưng clientControl vẫn null trong lab?
4. Vì sao same-origin hoặc tên owner trong catalog không đủ để coi mọi vùng URL đều thuộc tính năng này?
5. Nếu callback đến sau detach, cần dọn gì và không được tự suy ra quyền làm gì?
6. Khi test Node và DOM shim đều qua, còn những điều gì phải để NOT_TESTED?

<details>
<summary>Mở đáp án Câu 1–6 và giải thích</summary>

1. Hai quy tắc có cơ sở phân giải khác nhau. Bỏ scope dùng thư mục script; truyền scope tương đối là một URL reference của môi trường gọi. Cần tính URL tuyệt đối trước khi duyệt cấu hình để không tráo hai quy tắc.
2. Có thể nói registration đang ghi nhận active v1 và waiting v2 ở snapshot đó. Không đủ để nói v2 đã control client, hoặc v1/v2 có cache ngoại tuyến đầy đủ. Với client cụ thể còn cần đọc nguồn control thích hợp.
3. Mô hình cố ý tách trạng thái registry khỏi một client đã được tạo trước đó. Nút lifecycle chỉ đổi registry; nút điều hướng giả mới cập nhật clientControl. Đây là cách kiểm ranh giới, không là mô phỏng mọi đường chuyển controller native.
4. Cùng origin chỉ là một điều kiện nền tảng; catalog biểu diễn chính sách nhỏ đã được nhóm xác định. Owner RAM không thay cho xác thực, quyền triển khai hay xét tác động lên tính năng khác. Một tên gần giống cũng không cấp quyền mở rộng scope.
5. Cần chặn cập nhật view cũ, gỡ subscriber và xử lý kết quả Promise để không có lỗi bỏ rơi. Không tự xóa registration hoặc cache, không tuyên bố đã hủy thao tác nếu cổng không cung cấp bằng chứng đó.
6. Chưa kiểm tải/parse script, policies, đăng ký thật, storage key, lịch lifecycle, event/controller, navigation, persistence, quota, network/CORS, rendering, thao tác bàn phím hay công nghệ hỗ trợ. Số assertions kiểm hợp đồng fixture, không thay các phép kiểm native này.

</details>

## Checklist trước khi xuất bản

- [ ] Có người chịu trách nhiệm cho script và từng vùng URL, không suy quyền từ cùng origin.
- [ ] Script/scope đến từ cấu hình đã xác định, không từ chuỗi không kiểm soát.
- [ ] Tính được script URL, scope URL tuyệt đối và lý do dùng scope mặc định hay tường minh.
- [ ] Scope hẹp, có dấu kết thúc rõ trong chính sách bài và không vô tình bao phần ngoài tính năng.
- [ ] Tách lỗi capability/context khỏi lỗi yêu cầu đã gửi; calls0 ở hai ca blocked.
- [ ] Guard single-flight nằm trong model trước await, không chỉ ở thuộc tính disabled của nút.
- [ ] Hiển thị riêng registration result, lifecycle sample và client control sample.
- [ ] Không báo offline-ready từ kết quả đăng ký hoặc từ một active worker.
- [ ] Giữ worker active cũ/waiting mới riêng, không tự ép thay phiên bản.
- [ ] Bỏ view thu hồi quyền công bố và subscriptions, không tự dọn registration ở cấp khác.
- [ ] Có ca BAD_REPLY sau tác dụng, observer lỗi và late result để tránh kết luận “failed là chưa đổi gì”.
- [ ] Báo rõ Node/mock/shim đã kiểm gì, mọi hành vi native còn thiếu bằng chứng được ghi NOT_TESTED.

## 8. Tổng kết

Một luồng đăng ký dễ vận hành bắt đầu bằng cấu hình có chủ, không bắt đầu bằng thử một scope thật rộng. URL phải được phân giải trước, đầu vào phải có hợp đồng, còn thông báo UI phải gắn với đúng loại kết quả.

Trong lab, registration có thể xuất hiện trước active; active có thể xuất hiện trước clientControl; view có thể bị bỏ trong khi port vẫn hoàn thành tác dụng. Những chênh lệch đó là đầu ra cần nhìn thấy. Không có một cờ thành công duy nhất thay cho cả ba tầng.

Phần có thể mang sang ứng dụng là cách đặt ranh giới và câu hỏi kiểm chứng: ai sở hữu cấu hình, thao tác đã gửi chưa, bằng chứng nào vừa xuất hiện, view nào còn được dùng kết quả. Mã RAM không được đổi tên thành một adapter native mà kế thừa nguyên kết luận test.

## Tài liệu tham khảo

Các nguồn chính thức sau được đối chiếu ngày **17-12-2026**. Bản thảo và tài liệu API có thể thay đổi; bài không đóng đinh khả năng hỗ trợ cho mọi phiên bản browser. Catalog ba plan, preset, lịch RAM, mã lỗi và biên nhận là thiết kế giảng dạy riêng.

1. [W3C Service Workers: register và các thuật toán liên quan](https://www.w3.org/TR/service-workers/#navigator-service-worker-register): hợp đồng đăng ký, Start Register và scope matching; dùng để đọc quy tắc, không làm bằng chứng đã chạy native.
2. [Mozilla MDN: register](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerContainer/register): tham số, phân giải scope mặc định/tường minh và các điều kiện API cần xem xét.
3. [Mozilla MDN: ServiceWorkerRegistration](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerRegistration): phân biệt installing, waiting, active và scope của registration.
4. [Mozilla MDN: ready](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerContainer/ready): ý nghĩa Promise chờ registration phù hợp có active worker, không thay cho kết quả một lần register.
5. [WHATWG URL: API](https://url.spec.whatwg.org/#api): URL parser và kết quả phân giải reference dùng trong các ví dụ thuần dữ liệu.
6. [WHATWG HTML: environment settings và API base URL](https://html.spec.whatwg.org/multipage/webappapis.html#api-base-url): ngữ cảnh cần đọc khi giải thích tham chiếu URL của API.
7. [W3C Secure Contexts: potentially trustworthy origin](https://w3c.github.io/webappsec-secure-contexts/#is-origin-trustworthy): điều kiện môi trường, không phải thủ thuật bỏ qua chính sách browser.
