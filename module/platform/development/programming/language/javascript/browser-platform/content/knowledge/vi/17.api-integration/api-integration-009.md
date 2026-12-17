# Hủy tìm kiếm cũ và ngăn phản hồi sai thứ tự

> **Trọng tâm bài học:** Điều phối tìm kiếm theo ý định hiện tại, không theo Promise hoàn tất sau cùng. **Nguyên tắc cốt lõi:** Chụp dữ kiện của từng lượt, thu hồi quyền công bố ngay khi ý định đổi và kiểm tra cùng một cổng cho cả kết quả lẫn lỗi, kể cả khi công việc cũ chưa dừng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt yêu cầu hủy, quyền công bố và trì hoãn khởi động bằng debounce.
- Thiết kế job riêng và snapshot đầu vào cho từng lần gửi, kể cả hai lượt có cùng từ khóa.
- Kiểm chứng rằng sửa đầu vào, Hủy và dispose ngăn cả thành công lẫn lỗi cũ sửa vùng kết quả.
- Tách cleanup timer/listener của lượt cũ khỏi quyền đổi loading và thông báo dùng chung.
- Viết test điều khiển resolve/reject và scheduler thay vì dựa vào độ trễ mạng hoặc sleep.
- Ghi đúng giới hạn của bằng chứng controller, DOM shim, native Fetch và công nghệ hỗ trợ.

Một ô tìm kiếm không chỉ cần trả kết quả đúng. Kết quả còn phải thuộc về **ý định hiện tại** của người đang gõ. Bài này thiết kế một bộ điều phối tìm kiếm cho danh mục khóa học: có thể gửi yêu cầu hủy, nhưng không giao tính đúng đắn của giao diện cho tốc độ hoàn tất của thao tác bất đồng bộ.

Ví dụ chính chạy hoàn toàn ngoại tuyến. Người học chủ động giao kết quả theo thứ tự cũ trước hoặc mới trước, thay vì hy vọng mạng đủ chậm để tái hiện lỗi. Đây là mô hình kiểm thử logic ứng dụng, không phải bằng chứng về hành vi hủy HTTP của trình duyệt.

## 1. Vấn đề là quyền công bố, không chỉ là thứ tự gửi

Giả sử người dùng gửi hai tìm kiếm:

| Lượt | Từ khóa đã chụp | Thứ tự gửi | Thứ tự hoàn tất |
| --- | --- | --- | --- |
| A | `dom` | 1 | 2 |
| B | `fetch` | 2 | 1 |

Nếu mỗi Promise được phép cập nhật danh sách khi hoàn tất, B hiển thị đúng rồi A ghi đè bằng kết quả cũ. Cả hai kết quả có thể đúng với đầu vào riêng; giao diện cuối vẫn sai với ý định hiện tại.

Trong thiết kế của bài:

- Lượt mới thay quyền sở hữu trước khi yêu cầu hủy lượt cũ.
- Sửa nội dung ô nhập cũng thu hồi quyền của lượt trước, dù chưa gửi lượt tiếp theo.
- Thành công và lỗi đều phải đi qua cùng một cổng công bố.
- Hủy thủ công có trạng thái riêng, không giả làm lỗi dịch vụ.
- Sau khi hủy thành phần, không kết quả nào được phép gọi view nữa.

Đây là chính sách **ý định mới nhất thắng**, không phải “Promise hoàn tất cuối cùng thắng”. Nó phù hợp với tìm kiếm chỉ đọc. Không tự áp dụng chính sách này cho ghi dữ liệu, đặt chỗ hoặc tác vụ cần xác nhận kết quả độc lập.

### 1.1. Kiến thức cần có

Cần biết hàm `async`, `await`, Promise, sự kiện form, DOM cơ bản và `AbortController`. Các mục tiêu đầu bài được kiểm chứng bằng lịch hoàn tất chủ động, không cần nguồn dữ liệu bên ngoài.

Mô hình của bài có một controller cho một vùng kết quả. Hai ô tìm kiếm độc lập cần hai controller, không dùng một biến đếm toàn cục để chúng vô hiệu hóa lẫn nhau.

## 2. Ba cơ chế khác nhau

### 2.1. Yêu cầu dừng công việc

`AbortController` phát tín hiệu cho công việc có hỗ trợ nó. `AbortSignal` đã hủy không được dùng làm một lượt mới; controller của từng lượt là đối tượng mới. Tín hiệu không tự thêm cơ chế hủy vào một Promise tùy ý. API hoặc mã được gọi phải quan sát nó. [WHATWG DOM: aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities)

Trong bài, reader có hai chế độ:

- **Có hợp tác:** hủy loại lượt đang chờ khỏi hàng fixture.
- **Bỏ qua tín hiệu trong fixture:** lượt cũ vẫn có thể được giao kết quả hoặc lỗi.

Chế độ thứ hai cố tình làm yếu khả năng dừng công việc để thử cổng công bố. Nó không mô tả native `fetch` đang cố ý bỏ qua tín hiệu.

### 2.2. Quyền công bố kết quả

Một đối tượng `job` giữ danh tính lượt. Controller chỉ nhận kết quả nếu `active === job`, số phiên vẫn khớp và thành phần chưa bị hủy. Chính ứng dụng định nghĩa quy tắc này.

Cổng công bố không dừng tính toán nền. Nó chỉ ngăn một kết quả không còn quyền làm đổi vùng giao diện. Vì vậy dùng đồng thời yêu cầu hủy và cổng công bố, thay vì coi chúng là hai cách thay thế nhau.

### 2.3. Giảm số lần khởi động

Debounce trì hoãn việc bắt đầu một lượt. Nó không thu hồi một lượt đã chạy. Bài chính dùng nút Tìm để thấy rõ các bước; phần cuối chỉ ra vị trí ghép debounce.

Timer không phải đồng hồ chính xác để chứng minh thứ tự. Callback có thể chạy muộn hơn dự kiến. Vì vậy bài dùng hàng giao kết quả thủ công cho kiểm thử race. [WHATWG HTML: timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers)

### 2.4. Ranh giới Fetch không biến mất

Khi dùng native `fetch` trong một adapter khác, nhận `Response` và đọc xong body là hai mốc. Hủy sau khi Promise lấy phản hồi đã fulfilled không đổi ngược Promise ấy; đường đọc body vẫn có thể bị ảnh hưởng. [WHATWG Fetch: fetch methods](https://fetch.spec.whatwg.org/#fetch-method)

Controller tìm kiếm nên chờ **dữ liệu đã được kiểm tra** từ reader, không công bố ngay khi có metadata. Demo tạo `Response` nhỏ tại chỗ để thực hành parse và schema; không thực hiện thuật toán truyền tải HTTP.

## 3. Chụp ý định và thu hồi theo phiên

Một snapshot tìm kiếm gồm:

- `query` đã chuẩn hóa.
- Mã fixture cố định của lượt.
- Lựa chọn reader có hợp tác hủy hay không.
- Controller riêng của lượt.

Các giá trị phải được lấy tại lúc gửi. Không đọc lại `input.value` trong callback để đặt nhãn cho dữ liệu cũ. Nếu A đọc `dom` nhưng callback dùng ô nhập hiện đang là `fetch`, giao diện còn có thể gắn nhãn sai cho chính dữ liệu.

### 3.1. Thu hồi trước khi phát hủy

Thứ tự của `revoke()` trong ví dụ:

1. Tăng phiên.
2. Bỏ `active`.
3. Phát tín hiệu hủy cho job cũ.

Đặt quyền về không trước, rồi mới gọi ra mã bên ngoài. Một listener hủy có thể chạy đồng bộ; trong lúc listener ấy chạy, job cũ phải không còn là chủ vùng kết quả.

### 3.2. Cùng chuỗi vẫn là hai lượt

Người dùng có thể tìm `dom`, thử lại `dom` hoặc đổi bộ lọc mà giữ nguyên chữ. Nếu chỉ so `result.query === input.value`, A và B cùng chuỗi sẽ không phân biệt được. Dữ liệu hoặc điều kiện của hai lượt có thể khác nhau.

Ví dụ cấp đối tượng job mới cho mọi lần gửi. So sánh danh tính không phụ thuộc vào sự khác nhau của chuỗi tìm kiếm.

### 3.3. Chính sách sửa đầu vào

Bài chọn thu hồi ngay ở sự kiện `input`:

- Ô trống đưa về `idle`.
- Ô có chữ đưa về `editing`, chưa phải một kết quả tìm kiếm.
- Xóa danh sách cũ, tránh ngầm nói rằng đó là kết quả của chữ vừa sửa.

Một sản phẩm có thể giữ kết quả cũ khi người dùng đang gõ. Khi đó phải gắn nhãn rõ kết quả thuộc từ khóa đã gửi trước. Chính sách giữ dữ liệu không được làm mất cổng công bố.

### 3.4. Sơ đồ quyền công bố của một lượt

Sơ đồ mô tả chính sách controller trong bài, không thay thuật toán Fetch. Edit, Hủy và dispose đều có thể thu hồi job trong lúc reader đang chờ; vì vậy nhánh kiểm tra sau await là bắt buộc.

```mermaid
flowchart TD
    A["Nhận ý định input hoặc submit"] --> B{"Đã dispose?"}
    B -->|Có| C["Không khởi động và không publish"]
    B -->|Không| D["Tăng version và bỏ active cũ"]
    D --> E["Phát hủy cho controller cũ"]
    E --> F{"Là edit hay submit?"}
    F -->|Edit| G["Công bố editing hoặc idle, xóa hàng cũ"]
    F -->|Submit| H{"Đầu vào và tùy chọn hợp lệ?"}
    H -->|Không| I["Công bố invalid, không gọi reader"]
    H -->|Có| J["Chụp snapshot và tạo job, signal mới"]
    J --> K["Đặt active và công bố loading"]
    K --> L{"Job vẫn sở hữu sau publish?"}
    L -->|Không| C
    L -->|Có| M["Chờ reader trả dữ liệu đã kiểm tra"]
    M --> N{"Reader resolve hay reject?"}
    N -->|Resolve| O["Tạo outcome success hoặc empty"]
    N -->|Reject| P["Tạo outcome error với mã an toàn"]
    O --> Q{"Chưa dispose, active và version khớp, signal chưa hủy?"}
    P --> Q
    Q -->|Không| R["Không sửa state, search trả false"]
    Q -->|Có| S["Bỏ active, công bố outcome, trả true"]
    T["Hủy hoặc dispose trong lúc chờ"] --> U["Thu hồi trước, phát hủy sau"]
    U -->|Khi reader kết thúc| Q
```

## 4. Hợp đồng của phòng thử ngoại tuyến

Danh mục cố định gồm:

| ID | Tiêu đề |
| --- | --- |
| `dom-01` | DOM căn bản |
| `events-02` | Sự kiện trình duyệt |
| `fetch-03` | Fetch API thực hành |
| `shadow-04` | Shadow DOM nhập môn |

Chuẩn hóa từ khóa bằng `trim()` và gộp khoảng trắng. Miền hợp lệ là 2–40 UTF-16 code unit sau chuẩn hóa. So khớp bằng chữ thường; không bỏ dấu. Đây là lựa chọn cục bộ của bài, không phải chuẩn tìm kiếm tiếng Việt tổng quát.

Có năm fixture:

| Mã | Đầu ra khi được giao |
| --- | --- |
| `ok` | HTTP 200 tổng hợp, danh mục lọc theo chữ |
| `empty` | HTTP 200 tổng hợp, mảng rỗng hợp lệ |
| `http` | HTTP 503 tổng hợp |
| `shape` | HTTP 200 nhưng `items` sai cấu trúc |
| `reject` | Promise fixture bị từ chối trước khi có Response |

`http` không phải lỗi máy chủ thật, `reject` không chứng minh mất mạng. Hàng chờ tối đa bốn lượt. Nếu reader bỏ qua hủy, hãy giao hết lượt cũ trước khi tạo thêm. `QUEUE_FULL` là giới hạn fixture, không phải chiến lược hàng đợi sản xuất.

Mỗi lượt chỉ đọc dữ liệu. Không có tài khoản, cookie, header bí mật, URL nhập tùy ý, lưu trữ bền vững hay kết nối mạng.

## 5. Ví dụ hoàn chỉnh: giao kết quả theo thứ tự mình chọn

**Dữ kiện đầu-cuối:** reader không hợp tác, hai snapshot `dom/ok/false` và `fetch/ok/false`, hàng ban đầu rỗng. Giao B trước phải có đúng một hàng “Fetch API thực hành”, nhãn `fetch`, `aria-busy="false"` và nút Hủy bị khóa; giao A sau không đổi các quan sát ấy. Nếu A dùng `reject`, lỗi muộn cũng không được xóa kết quả B. Đây là tiêu chí cho bản sao trang, không phải tuyên bố đã thử trình duyệt thật.

Các mục 5.1–5.5 giải thích năm lựa chọn thiết kế: reader nhận trách nhiệm parse/schema; một cổng nhận cả success/error; state sở hữu loading; snapshot giữ ý nghĩa lượt; hàng hữu hạn và listener có chủ. Nhánh `QUEUE_FULL` và đầu vào một ký tự dừng có chủ đích thay vì tạo thêm công việc không giới hạn.

Lưu toàn bộ khối dưới thành một tệp HTML rồi mở. Không cài thư viện, không cần máy chủ. Hai nút giao kết quả chỉ giải phóng Promise đang chờ; chúng không gửi yêu cầu ra ngoài.

Muốn thấy kết quả sai thứ tự bị chặn, bỏ chọn Hợp tác hủy, tìm `dom` rồi tìm `fetch`, giao mới nhất trước, sau đó giao cũ nhất. Kết quả cuối phải vẫn thuộc `fetch`.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy"
        content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; form-action 'none'; base-uri 'none'">
  <title>Quyền công bố kết quả tìm kiếm</title>
  <style>
    body { font: 1rem/1.55 system-ui, sans-serif; max-width: 58rem; margin: 2rem auto; padding: 0 1rem; }
    form, section { border: 1px solid #8793a3; border-radius: .5rem; padding: 1rem; margin: 1rem 0; }
    label { display: block; margin-top: .6rem; }
    input[type="search"] { width: min(90%, 30rem); }
    input, select, button { font: inherit; padding: .4rem; }
    button { margin: .5rem .4rem .2rem 0; }
    :focus-visible { outline: 3px solid #0058b3; outline-offset: 3px; }
    #status { font-weight: 650; }
    #results[aria-busy="true"] { opacity: .7; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #eef2f6; padding: .8rem; }
    small { display: block; }
  </style>
</head>
<body>
  <h1>Tìm kiếm: ý định mới nhất thắng</h1>
  <p>Dữ liệu nhúng, không mạng. Kết quả chỉ xuất hiện khi bạn giao một lượt fixture.</p>
  <form id="search-form" novalidate>
    <label for="query">Từ khóa, 2–40 code unit sau chuẩn hóa</label>
    <input id="query" name="query" type="search" maxlength="80" autocomplete="off">
    <label for="fixture">Tình huống của lượt tiếp theo</label>
    <select id="fixture">
      <option value="ok">Danh mục hợp lệ</option>
      <option value="empty">Rỗng hợp lệ</option>
      <option value="http">HTTP 503 mô phỏng</option>
      <option value="shape">Sai schema</option>
      <option value="reject">Reader từ chối</option>
    </select>
    <label>
      <input id="cooperate" type="checkbox" checked>
      Fixture hợp tác với tín hiệu hủy
    </label>
    <button type="submit">Tìm</button>
    <button id="cancel" type="button" disabled>Hủy lượt hiện tại</button>
    <small>Sửa chữ hoặc đổi tình huống sẽ thu hồi lượt cũ, chưa tự gửi lượt mới.</small>
  </form>

  <p id="status" role="status" aria-atomic="true">Chưa gửi tìm kiếm.</p>
  <section id="results" aria-labelledby="result-heading" aria-busy="false">
    <h2 id="result-heading">Kết quả</h2>
    <ul id="rows"></ul>
  </section>

  <section aria-labelledby="queue-heading">
    <h2 id="queue-heading">Hàng fixture, tối đa bốn lượt</h2>
    <p>Lượt bị thu hồi nhưng không hợp tác có thể còn ở đây; nó không còn quyền đổi kết quả.</p>
    <ul id="pending"></ul>
    <button id="deliver-oldest" type="button" disabled>Giao cũ nhất</button>
    <button id="deliver-newest" type="button" disabled>Giao mới nhất</button>
    <button id="self-test" type="button">Chạy tự kiểm ownership</button>
    <pre id="test-report">Chưa chạy tự kiểm.</pre>
  </section>

<script>
"use strict";

const FIXTURES = Object.freeze(["ok", "empty", "http", "shape", "reject"]);
const CATALOG = Object.freeze([
  Object.freeze({ id: "dom-01", title: "DOM căn bản" }),
  Object.freeze({ id: "events-02", title: "Sự kiện trình duyệt" }),
  Object.freeze({ id: "fetch-03", title: "Fetch API thực hành" }),
  Object.freeze({ id: "shadow-04", title: "Shadow DOM nhập môn" })
]);

class CatalogError extends Error {
  constructor(code) {
    super(code);
    this.name = "CatalogError";
    this.code = code;
  }
}

function normalizeQuery(raw) {
  if (typeof raw !== "string") throw new CatalogError("QUERY");
  const query = raw.trim().replace(/\s+/gu, " ");
  if (query.length < 2 || query.length > 40) throw new CatalogError("QUERY");
  return query;
}

function validateRows(value) {
  if (!value || typeof value !== "object" || Array.isArray(value) ||
      !Array.isArray(value.items) || value.items.length > 4) {
    throw new CatalogError("SCHEMA");
  }
  const ids = new Set();
  return Object.freeze(value.items.map((row) => {
    if (!row || typeof row !== "object" || Array.isArray(row) ||
        typeof row.id !== "string" || !/^[a-z]+-\d{2}$/u.test(row.id) ||
        ids.has(row.id) || typeof row.title !== "string" ||
        row.title.trim().length < 1 || row.title.length > 80) {
      throw new CatalogError("SCHEMA");
    }
    ids.add(row.id);
    return Object.freeze({ id: row.id, title: row.title.trim() });
  }));
}

function safeCode(error) {
  return error instanceof CatalogError &&
    ["QUERY", "HTTP", "SCHEMA", "READER", "QUEUE_FULL", "FIXTURE"].includes(error.code)
    ? error.code : "READ";
}

function createFixtureReader() {
  const pending = new Map();
  let sequence = 0;

  async function materialize(entry) {
    const check = () => {
      if (entry.cooperate) entry.signal.throwIfAborted();
    };
    check();
    if (entry.fixture === "reject") throw new CatalogError("READER");
    const matches = CATALOG.filter((row) =>
      row.title.toLowerCase().includes(entry.query.toLowerCase()));
    let body = { items: matches };
    let status = 200;
    if (entry.fixture === "empty") body = { items: [] };
    if (entry.fixture === "shape") body = { items: "không phải mảng" };
    if (entry.fixture === "http") status = 503;
    const response = new Response(JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" }
    });
    if (!response.ok) throw new CatalogError("HTTP");
    const data = await response.json();
    check();
    return validateRows(data);
  }

  function read(query, { signal, fixture, cooperate }) {
    if (!FIXTURES.includes(fixture) || typeof cooperate !== "boolean") {
      return Promise.reject(new CatalogError("FIXTURE"));
    }
    if (cooperate && signal.aborted) return Promise.reject(signal.reason);
    if (pending.size >= 4) return Promise.reject(new CatalogError("QUEUE_FULL"));
    return new Promise((resolve, reject) => {
      const id = ++sequence;
      const onAbort = () => {
        if (!pending.delete(id)) return;
        cleanup();
        reject(signal.reason);
      };
      const cleanup = () => {
        if (cooperate) signal.removeEventListener("abort", onAbort);
      };
      const entry = { id, query, fixture, cooperate, signal, resolve, reject, cleanup };
      pending.set(id, entry);
      if (cooperate) signal.addEventListener("abort", onAbort, { once: true });
    });
  }

  function deliver(which) {
    const ids = [...pending.keys()];
    const id = which === "newest" ? ids.at(-1) : ids[0];
    if (id === undefined) return false;
    const entry = pending.get(id);
    pending.delete(id);
    entry.cleanup();
    entry.resolve(materialize(entry));
    return true;
  }

  function list() {
    return [...pending.values()].map((entry) => Object.freeze({
      id: entry.id,
      query: entry.query,
      fixture: entry.fixture,
      cooperate: entry.cooperate
    }));
  }

  return Object.freeze({ read, deliver, list });
}

function createSearchController(read, publish) {
  let version = 0;
  let active = null;
  let disposed = false;
  let state = Object.freeze({ tag: "idle", query: "", rows: Object.freeze([]) });

  function emit(next) {
    state = Object.freeze({ ...next, rows: next.rows || Object.freeze([]) });
    publish(state);
  }

  function revoke(message) {
    version += 1;
    const old = active;
    active = null;
    if (old) old.controller.abort(new DOMException(message, "AbortError"));
  }

  function owns(job) {
    return !disposed && active === job && version === job.version &&
      !job.controller.signal.aborted;
  }

  function edit(raw) {
    if (disposed) return;
    revoke("Ý định đã đổi");
    const query = typeof raw === "string" ? raw.trim().replace(/\s+/gu, " ") : "";
    emit({ tag: query ? "editing" : "idle", query, rows: Object.freeze([]) });
  }

  async function search(raw, options) {
    if (disposed) return false;
    revoke("Có lượt mới");
    let query;
    let snapshot;
    try {
      query = normalizeQuery(raw);
      if (!options || !FIXTURES.includes(options.fixture) ||
          typeof options.cooperate !== "boolean") {
        throw new CatalogError("FIXTURE");
      }
      snapshot = Object.freeze({
        fixture: options.fixture,
        cooperate: options.cooperate
      });
    } catch (error) {
      emit({ tag: "invalid", query: "", code: safeCode(error) });
      return false;
    }

    const job = Object.freeze({
      version,
      query,
      controller: new AbortController()
    });
    active = job;
    emit({ tag: "loading", query });
    if (!owns(job)) return false;

    let outcome;
    try {
      const rows = await read(query, { ...snapshot, signal: job.controller.signal });
      outcome = { tag: rows.length ? "success" : "empty", query, rows };
    } catch (error) {
      outcome = { tag: "error", query, code: safeCode(error) };
    }

    if (!owns(job)) return false;
    active = null;
    emit(outcome);
    return true;
  }

  function cancel() {
    if (disposed || !active) return false;
    const query = active.query;
    revoke("Người dùng hủy");
    emit({ tag: "cancelled", query });
    return true;
  }

  function dispose() {
    if (disposed) return;
    disposed = true;
    revoke("Thành phần kết thúc");
  }

  return Object.freeze({ edit, search, cancel, dispose, getState: () => state });
}

async function runOwnershipChecks() {
  let passed = 0;
  const check = (condition, label) => {
    if (!condition) throw new Error("FAIL: " + label);
    passed += 1;
  };
  const rows = (id, title) => Object.freeze([Object.freeze({ id, title })]);
  function setup() {
    const calls = [];
    const seen = [];
    const read = (query, options) => new Promise((resolve, reject) => {
      calls.push({ query, ...options, resolve, reject });
    });
    const controller = createSearchController(read, (state) => seen.push(state));
    return { calls, seen, controller };
  }
  const options = Object.freeze({ fixture: "ok", cooperate: false });

  {
    const { calls, controller } = setup();
    const a = controller.search("dom", options);
    const b = controller.search("fetch", options);
    check(calls[0].signal.aborted, "lượt mới gửi hủy lượt cũ");
    check(!calls[1].signal.aborted, "lượt mới có signal riêng");
    calls[1].resolve(rows("fetch-03", "Fetch API thực hành"));
    check(await b, "B được công bố");
    calls[0].resolve(rows("dom-01", "DOM căn bản"));
    check(!(await a), "A thành công muộn bị chặn");
    check(controller.getState().query === "fetch", "giữ đúng nhãn B");
    check(controller.getState().rows[0].id === "fetch-03", "giữ đúng dữ liệu B");
  }
  {
    const { calls, controller } = setup();
    const a = controller.search("dom", options);
    const b = controller.search("fetch", options);
    calls[0].reject(new CatalogError("READER"));
    check(!(await a), "lỗi cũ bị chặn");
    check(controller.getState().tag === "loading", "lỗi cũ không tắt loading B");
    calls[1].resolve(Object.freeze([]));
    check(await b, "B rỗng được công bố");
    check(controller.getState().tag === "empty", "rỗng khác lỗi");
  }
  {
    const { calls, controller } = setup();
    const a = controller.search("dom", options);
    controller.edit("");
    check(calls[0].signal.aborted, "xóa ô thu hồi ngay");
    calls[0].resolve(rows("dom-01", "DOM căn bản"));
    check(!(await a), "kết quả sau xóa bị chặn");
    check(controller.getState().tag === "idle", "không hồi sinh danh mục");
  }
  {
    const { calls, controller } = setup();
    const a = controller.search("dom", options);
    check(controller.cancel(), "hủy lượt hiện tại");
    check(calls[0].signal.aborted, "hủy phát tín hiệu");
    calls[0].reject(new Error("muộn"));
    check(!(await a), "lỗi sau hủy không công bố");
    check(controller.getState().tag === "cancelled", "giữ trạng thái hủy");
    check(!controller.cancel(), "hủy lần hai không làm gì");
  }
  {
    const { calls, controller } = setup();
    const a = controller.search("dom", options);
    const b = controller.search("dom", options);
    calls[1].resolve(rows("shadow-04", "Shadow DOM nhập môn"));
    await b;
    calls[0].resolve(rows("dom-01", "DOM căn bản"));
    check(!(await a), "cùng chữ vẫn phân biệt lượt");
    check(controller.getState().rows[0].id === "shadow-04", "không so chuỗi thay identity");
  }
  {
    const { calls, seen, controller } = setup();
    const a = controller.search("dom", options);
    controller.dispose();
    const length = seen.length;
    calls[0].resolve(rows("dom-01", "DOM căn bản"));
    check(!(await a), "dispose chặn kết quả");
    check(seen.length === length, "dispose không publish nữa");
    check(!(await controller.search("fetch", options)), "dispose chặn lượt mới");
  }
  {
    const { calls, controller } = setup();
    check(!(await controller.search(" d ", options)), "từ khóa ngắn bị chặn");
    check(calls.length === 0, "đầu vào sai không gọi reader");
    check(controller.getState().tag === "invalid", "báo đầu vào sai");
    const a = controller.search("  Shadow   DOM  ", options);
    check(calls[0].query === "Shadow DOM", "snapshot đã chuẩn hóa");
    calls[0].resolve(Object.freeze([]));
    await a;
  }
  return Object.freeze({ passed });
}

const form = document.querySelector("#search-form");
const queryInput = document.querySelector("#query");
const fixtureInput = document.querySelector("#fixture");
const cooperateInput = document.querySelector("#cooperate");
const cancelButton = document.querySelector("#cancel");
const statusNode = document.querySelector("#status");
const resultRegion = document.querySelector("#results");
const listNode = document.querySelector("#rows");
const pendingNode = document.querySelector("#pending");
const oldestButton = document.querySelector("#deliver-oldest");
const newestButton = document.querySelector("#deliver-newest");
const testButton = document.querySelector("#self-test");
const testReport = document.querySelector("#test-report");
const fixtureReader = createFixtureReader();

function refreshPending() {
  const entries = fixtureReader.list();
  pendingNode.replaceChildren();
  for (const entry of entries) {
    const li = document.createElement("li");
    li.textContent = "#" + entry.id + " — " + entry.query + " — " +
      entry.fixture + " — " + (entry.cooperate ? "hợp tác hủy" : "bỏ qua hủy trong fixture");
    pendingNode.append(li);
  }
  oldestButton.disabled = entries.length === 0;
  newestButton.disabled = entries.length === 0;
}

function render(state) {
  listNode.replaceChildren();
  for (const row of state.rows) {
    const li = document.createElement("li");
    li.textContent = row.title;
    listNode.append(li);
  }
  const q = state.query ? "“" + state.query + "”" : "";
  const messages = {
    idle: "Chưa gửi tìm kiếm.",
    editing: "Đầu vào đã đổi thành " + q + "; hãy bấm Tìm.",
    invalid: "Không thể gửi: kiểm tra từ khóa và lựa chọn fixture.",
    loading: "Đang chờ lượt " + q + "; hãy giao kết quả fixture.",
    success: "Có " + state.rows.length + " kết quả cho " + q + ".",
    empty: "Không có kết quả cho " + q + ".",
    error: "Không nhận được danh mục cho " + q + " (" + (state.code || "READ") + ").",
    cancelled: "Đã hủy lượt " + q + "."
  };
  statusNode.textContent = messages[state.tag];
  resultRegion.setAttribute("aria-busy", String(state.tag === "loading"));
  cancelButton.disabled = state.tag !== "loading";
  refreshPending();
}

const controller = createSearchController(fixtureReader.read, render);
render(controller.getState());

function reportUnexpectedUI() {
  testReport.textContent = "Lỗi ngoài hợp đồng của trang mẫu. Không kết luận là lỗi mạng.";
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  void controller.search(queryInput.value, {
    fixture: fixtureInput.value,
    cooperate: cooperateInput.checked
  }).catch(reportUnexpectedUI);
  refreshPending();
});

queryInput.addEventListener("input", () => controller.edit(queryInput.value));
fixtureInput.addEventListener("change", () => controller.edit(queryInput.value));
cooperateInput.addEventListener("change", () => controller.edit(queryInput.value));
cancelButton.addEventListener("click", () => controller.cancel());
oldestButton.addEventListener("click", () => {
  fixtureReader.deliver("oldest");
  refreshPending();
});
newestButton.addEventListener("click", () => {
  fixtureReader.deliver("newest");
  refreshPending();
});
testButton.addEventListener("click", async () => {
  testButton.disabled = true;
  try {
    const result = await runOwnershipChecks();
    testReport.textContent = "PASS: " + result.passed +
      " điều kiện logic ownership. Không phải kiểm thử mạng/trình duyệt/AT.";
  } catch {
    testReport.textContent = "FAIL: kiểm tra lại bản chép và Console của môi trường thử.";
  } finally {
    testButton.disabled = false;
  }
});
</script>
</body>
</html>
```

### 5.1. Vì sao reader trả dữ liệu thay vì để view đọc Response?

`materialize()` tạo phản hồi nhỏ, đọc JSON và kiểm tra schema trước khi resolve. View chỉ nhận danh sách đã chuẩn hóa. Controller quyết định dữ liệu ấy còn được phép xuất hiện hay không; reader không biết ô nhập hay selector.

Fixture trả Promise được giao kết quả chủ động. Đây không phải một triển khai `fetch`. Nó không kiểm tra HTTP cache, CORS, socket hoặc lịch truyền tải. Việc dùng native `Response` chỉ bổ sung phép thử parse/body trên dữ liệu tổng hợp.

### 5.2. Một cổng chung cho thành công và lỗi

Trong `search()`, `try/catch` chỉ biến kết quả reader thành `outcome`. Sau đó cả hai đường đi đều phải qua `owns(job)` rồi mới `emit(outcome)`.

Vì vậy không có nhánh lỗi cũ được phép bỏ qua cổng và xóa kết quả mới. Kết quả của `search()` là boolean: `true` nghĩa lượt đó được công bố; `false` nghĩa không công bố, gồm đầu vào sai, đã dispose hoặc đã mất quyền. Đây là hợp đồng của controller mẫu, không phải giá trị trả về của Fetch.

Không đặt `render()` vào `try` của reader. Nếu view ném lỗi, handler ngoài cùng ghi thông báo lỗi giao diện, không gán nó cho dịch vụ. Một sản phẩm thật cần kênh báo lỗi phù hợp; không đưa nguyên message/stack của mọi ngoại lệ vào vùng trạng thái.

### 5.3. Tại sao không có finally tắt spinner?

Trạng thái `loading` là nguồn duy nhất cho `aria-busy` và nút Hủy. Chỉ chủ hiện tại mới được thay state. Không có một cờ spinner riêng cần mọi lượt dọn bằng `finally`.

Lỗi thường gặp là:

```js
// Phản ví dụ: một lượt cũ có thể tắt trạng thái chờ của lượt mới.
async function badSearch(read, setBusy) {
  setBusy(true);
  try {
    await read();
  } finally {
    setBusy(false);
  }
}
```

Nếu thiết kế khác thực sự có cleanup giao diện theo job, cleanup đó cũng phải kiểm tra quyền. Ngược lại, cleanup **tài nguyên riêng** của lượt cũ như gỡ listener của chính nó vẫn phải làm, không chờ nó còn là chủ giao diện.

Không dùng một cổng chung để vô tình bỏ cả hai loại cleanup. Phân biệt “dọn tài nguyên của tôi” với “đổi trạng thái chung”.

### 5.4. Chụp tùy chọn, không giữ object có thể bị sửa

Controller tạo `snapshot` từ hai primitive. Reader được truyền một object mới chứa signal riêng. Đổi select hoặc checkbox sau lúc gửi không làm thay đổi ý nghĩa của lượt đang chờ; sự kiện đổi còn thu hồi lượt ấy ngay.

`Object.freeze` không đóng băng trạng thái nội bộ của `AbortController`. Job đóng băng nhằm giữ các liên kết không bị thay thế; chính controller vẫn được quyền phát hủy. Không suy “job frozen” thành “signal không thể đổi”.

### 5.5. Hàng fixture và cleanup có giới hạn

Lượt hợp tác đăng ký listener hủy một lần, rồi gỡ listener khi bị hủy hoặc được giao. Lượt không hợp tác không đăng ký listener; nó giữ chỗ cho tới khi người học giao kết quả.

Khi nhấn giao, entry bị loại khỏi Map trước khi Promise parse hoàn tất. Mã kiểm tra signal trước và sau `response.json()` ở chế độ hợp tác. Vì body nhỏ được tạo từ chuỗi, đây chỉ thử checkpoint của fixture; không chứng minh đã hủy một luồng HTTP thật ở giữa chừng.

Giới hạn bốn entry làm bài có tài nguyên hữu hạn. Tại UI, kết quả cũ không còn quyền nhưng vẫn có thể có entry chờ. Hai trạng thái đó không mâu thuẫn.

## 6. Hành trình thao tác và kết quả đối chiếu

Mỗi hành trình bắt đầu bằng tải lại trang để có hàng trống, trừ khi ghi khác. Tự kiểm ownership tạo controller riêng, không thao tác controller của form.

### 6.1. Mới hoàn tất trước, cũ thành công sau

1. Bỏ chọn Hợp tác hủy.
2. Nhập `dom`, bấm Tìm.
3. Sửa thành `fetch`, bấm Tìm.
4. Hàng có hai entry; trạng thái chờ thuộc `fetch`.
5. Bấm Giao mới nhất. Phải hiện Fetch API thực hành.
6. Bấm Giao cũ nhất. Danh sách và nhãn vẫn thuộc `fetch`.

Bước 3 có cả edit và submit. Số phiên có thể tăng nhiều hơn số lượt gửi; điều đó bình thường. Phiên là token vô hiệu hóa, không phải bộ đếm nghiệp vụ cần liên tục theo yêu cầu mạng.

### 6.2. Lỗi cũ không xóa thành công mới

1. Bỏ chọn hợp tác; chọn Reader từ chối, tìm `dom`.
2. Chọn Danh mục hợp lệ rồi tìm `fetch`.
3. Giao mới nhất để nhận kết quả `fetch`.
4. Giao cũ nhất để tạo rejection của lượt `dom`.
5. Trạng thái thành công và danh sách mới không được đổi thành error.

Đây là lý do kiểm thử chỉ “A trả danh sách chậm hơn B” chưa đủ. Phải thử cả lỗi cũ và lúc B vẫn đang loading.

### 6.3. Sửa chữ nhưng chưa gửi

1. Bỏ chọn hợp tác, tìm `dom`.
2. Sửa ô thành `events` nhưng không bấm Tìm.
3. Giao cũ nhất.
4. Phải giữ trạng thái editing và danh sách trống, không hiện kết quả `dom`.

Nếu sản phẩm lựa chọn giữ kết quả cũ trong lúc gõ, điều kiện nhận đúng sẽ khác. Điều không đổi là nhãn cần chỉ ra dữ liệu thuộc snapshot nào.

### 6.4. Hủy hợp tác và không hợp tác

- Chọn hợp tác, tìm `dom` rồi bấm Hủy: entry biến mất ngay, trạng thái cancelled.
- Bỏ chọn hợp tác, tìm `dom` rồi Hủy: entry còn; giao nó sau đó vẫn không được hiện danh sách.
- Hủy lần hai không tạo phiên tìm kiếm mới và không biến cancelled thành error.

Hủy là ý định người dùng; không dùng thông báo “mất mạng” cho nó. Chế độ không hợp tác chỉ là tình huống đóng của phòng thử, không phải gợi ý bỏ tín hiệu trong adapter thật.

### 6.5. Cùng chữ, khác lượt

Không sửa ô, bấm Tìm hai lần khi bỏ chọn hợp tác. Hai entry có cùng query nhưng ID khác nhau. Giao mới nhất, rồi cũ nhất. Tự kiểm dùng hai bộ dữ liệu khác nhau để chứng minh bản cũ bị chặn; UI fixture cố định có thể lọc ra cùng danh sách, nên chỉ nhìn hai ảnh giống nhau không chứng minh được ownership.

### 6.6. Rỗng, lỗi và đầu vào sai

- `zz` + `ok`: empty hợp lệ.
- `dom` + `empty`: empty theo fixture, dù danh mục gốc có chữ khớp.
- `dom` + `shape`: error với mã SCHEMA.
- `dom` + `http`: error với mã HTTP.
- Chỉ một ký tự: invalid và không thêm entry.

Đừng dùng `rows.length === 0` để suy ra “không có kết quả” trước khi reader thành công. Danh sách trống cũng xuất hiện ở idle, editing, loading và error, nhưng các trạng thái đó có ý nghĩa khác nhau.

## 7. Kiểm thử race bằng quyền điều khiển hoàn tất

Tự kiểm trong HTML dùng reader không quan sát tín hiệu. Nó giữ `resolve/reject` của mỗi lượt để test quyết định kết quả nào đến trước. Native `AbortController` vẫn ghi nhận hủy, nhưng reader probe cố tình không làm gì với tín hiệu.

Một kiểm thử ownership tốt cần quan sát tối thiểu:

| Trường hợp | Điều kiện phải giữ |
| --- | --- |
| B thành công trước A | Kết quả B còn sau khi A hoàn tất |
| A lỗi trong lúc B chờ | B vẫn loading |
| A lỗi sau B thành công | Không thay B bằng error |
| Edit chưa submit | A không công bố |
| Hủy thủ công | Không hồi sinh kết quả |
| Cùng query hai lần | B vẫn có danh tính riêng |
| Dispose lúc chờ | Không publish sau dispose |
| Input sai | Reader không bị gọi |
| Reader hợp tác | Entry cũ và listener được dọn |
| Reader không hợp tác | Entry cũ hữu hạn, kết quả vẫn bị chặn |

`await Promise.resolve()` một lần không phải công cụ đáng tin để đoán mọi chuỗi async đã chạy hết. Trong test, giữ Promise do `search()` trả về và await chính Promise ấy sau khi resolve/reject probe. Như vậy test biết rõ lượt nào đã đi qua cổng công bố.

### 7.1. Vì sao không dùng sleep 100 ms để chứng minh?

Một test chờ thời gian thực có thể chậm, phụ thuộc tải máy và thỉnh thoảng pass dù không đi đúng nhánh. Probe cho ta yêu cầu trực tiếp: hoàn tất B, chờ B xử lý, rồi hoàn tất A.

Test lịch hẹn của debounce là bài khác: dùng scheduler kiểm soát được. Test layout, focus và thông báo của công nghệ hỗ trợ lại cần trình duyệt/công cụ thật. Không gom mọi lớp thành một nhãn “test end-to-end”.

### 7.2. Ranh giới hợp đồng của controller

Controller giả định reader trả mảng domain đã kiểm tra và view nhận snapshot đồng bộ. Nếu inject một reader tùy ý trả `null`, lỗi phát sinh ở `rows.length` sẽ vào nhánh error của ví dụ. Tuy nhiên đó là vi phạm hợp đồng reader, không phải schema mạng đã được chẩn đoán.

Nếu mở rộng reader cho nhiều nguồn, hãy kiểm tra ranh giới ở adapter và đặt mã lỗi ổn định. Không để view phải nhận diện native Response, JSON thô và mảng domain cùng lúc.

### 7.3. Disposal là vòng đời của thành phần

`dispose()` trong mẫu ngăn publish và phát hủy job hiện tại. Nó không tự gỡ listener DOM được lắp bên ngoài. Khi nhúng vào một hệ thống mount/unmount, hàm teardown phải gỡ các listener nó đã đăng ký hoặc dùng một cơ chế quản lý vòng đời tương ứng.

Trang HTML dùng một controller sống cùng trang, không gắn `dispose()` vào `pagehide`. Không làm vậy tránh suy rằng có thể dispose vĩnh viễn rồi quay lại từ bfcache mà không mount lại. Phần vòng đời trang cần chính sách riêng, không dùng một event như lời giải tổng quát.

## 8. Ghép debounce mà không mở lại lỗi cũ

Nếu đổi sang tìm khi gõ, thao tác trong input handler cần có thứ tự:

1. Thu hồi job hiện tại ngay.
2. Hủy timer chưa chạy của chữ trước.
3. Chuẩn hóa hoặc nhận diện đầu vào chưa hợp lệ.
4. Chụp snapshot cho timer mới.
5. Khi timer chạy, chỉ bắt đầu nếu token input vẫn hiện hành.

Đoạn sau là **bộ lắp ghép thay thế**, không chép thêm cạnh listener input cũ của demo. `schedule` và `unschedule` được inject để có thể kiểm thử. `readOptions` phải trả snapshot từ các lựa chọn hiện tại; không tự gắn transport mạng.

```js
function createDebouncedInput(controller, readOptions, schedule, unschedule) {
  let timer = null;
  let revision = 0;
  let stopped = false;

  function clear() {
    if (timer !== null) unschedule(timer);
    timer = null;
  }

  function onInput(raw) {
    if (stopped) return;
    revision += 1;
    const mine = revision;
    controller.edit(raw);
    clear();

    let query;
    try {
      query = normalizeQuery(raw);
    } catch {
      return;
    }
    const options = Object.freeze({ ...readOptions() });
    timer = schedule(() => {
      if (stopped || mine !== revision) return;
      timer = null;
      void controller.search(query, options);
    }, 250);
  }

  function dispose() {
    if (stopped) return;
    stopped = true;
    revision += 1;
    clear();
    controller.dispose();
  }

  return Object.freeze({ onInput, dispose });
}
```

Trong sản phẩm, cần nối kênh xử lý lỗi ngoài hợp đồng của Promise `search` thay cho `void` đơn độc nếu view có thể ném. Đoạn trên chỉ minh họa quyết định lịch hẹn. Các nút Submit, đổi filter, Hủy và teardown cũng phải vô hiệu hóa timer chưa chạy của input cũ; không chỉ vô hiệu hóa request đã chạy.

Không thêm debounce vào mọi tương tác chỉ vì có sẵn hàm. Một form tìm bằng Enter có thể cần gửi ngay; lúc đó hủy timer đang chờ rồi gửi snapshot hiện tại. Một giá trị 250 ms là lựa chọn của ví dụ, không phải ngưỡng chuẩn hay bảo đảm timer chạy đúng hạn.

## Lỗi thường gặp và cách sửa

### Chỉ abort, không kiểm tra quyền

**Biểu hiện:** biến thể không hợp tác hoặc xử lý tiếp sau reader vẫn làm kết quả cũ xuất hiện.

**Nguyên nhân:** ứng dụng giao toàn bộ tính đúng đắn cho khả năng dừng công việc.

**Hướng sửa:** mỗi lượt có danh tính; kiểm tra quyền ngay trước khi công bố outcome. Tiếp tục truyền tín hiệu cho những lớp có hỗ trợ để tiết kiệm công việc, không bỏ hẳn hủy.

### Chỉ kiểm tra trước await

**Biểu hiện:** job còn đúng lúc gọi reader nhưng đã lỗi thời khi reader resolve.

**Nguyên nhân:** coi một phép kiểm tra đầu lượt là còn hiệu lực sau mọi khoảng chờ.

**Hướng sửa:** chặn tại ranh giới công bố sau await. Nếu còn nhiều bước async độc lập sau đó, mỗi bước công bố cần quyền tương ứng.

### Chỉ chặn success

**Biểu hiện:** B đã hiện thành công, lỗi muộn từ A thay nó bằng error.

**Nguyên nhân:** callback catch dùng chung vùng trạng thái nhưng không kiểm tra chủ sở hữu.

**Hướng sửa:** đưa cả thành công và lỗi vào một outcome rồi qua chung cổng như demo, hoặc guard riêng mọi nhánh.

### finally cũ tắt loading mới

**Biểu hiện:** B đang chờ nhưng nút Hủy bị khóa và aria-busy chuyển false sau khi A kết thúc.

**Nguyên nhân:** cleanup tài nguyên riêng bị trộn với ghi trạng thái giao diện chung.

**Hướng sửa:** state loading chỉ do chủ hiện tại đổi. Dọn timer/listener riêng của A vẫn phải diễn ra, nhưng A không được sửa busy của B.

### So query thay vì danh tính

**Biểu hiện:** thử lại cùng chữ không phân biệt được hai kết quả khác phiên.

**Nguyên nhân:** lấy một phần dữ liệu nghiệp vụ làm token vòng đời.

**Hướng sửa:** job mới cho mỗi lượt, kể cả cùng query và cùng fixture. Từ khóa là nhãn của snapshot, không phải quyền ghi.

### Debounce nhưng không thu hồi ngay

**Biểu hiện:** người dùng đã gõ chữ mới, trong 250 ms chờ timer kết quả chữ cũ lại hiện.

**Nguyên nhân:** chỉ abort khi timer của lượt mới bắt đầu.

**Hướng sửa:** thu hồi ở input handler; timer chỉ quyết định khi nào khởi động công việc mới.

### Hủy được coi là lỗi mạng

**Biểu hiện:** bấm Hủy thấy “mất kết nối”, có thể kích hoạt retry không mong muốn.

**Nguyên nhân:** catch chung gán một tên nguyên nhân cho mọi rejection.

**Hướng sửa:** hủy do người dùng là hành động của controller; trạng thái cancelled đã được đặt lúc thu hồi. Không để lỗi muộn ghi lại nó.

### Dùng một controller cho hai widget

**Biểu hiện:** tìm trong danh mục chính làm mất kết quả tìm ở hộp thoại độc lập.

**Nguyên nhân:** ownership có phạm vi rộng hơn vùng giao diện thực sự cần điều phối.

**Hướng sửa:** một controller cho một vùng kết quả có cùng chính sách. Chia sẻ reader không đồng nghĩa phải chia sẻ active job.

## Bài thực hành

Mỗi bài bắt đầu từ bản HTML gốc; không cộng dồn thay đổi và không thêm kết nối mạng. Ghi kết quả quan sát tách khỏi kết luận về trình duyệt thật.

### Bài 1. Vẽ ba lịch hoàn tất

Với chế độ không hợp tác, A tìm `dom` và B tìm `fetch`. Viết trạng thái cuối và giá trị boolean của hai Promise search cho ba lịch:

1. A thành công trước khi B được gửi.
2. B được gửi trước, A thành công trong lúc B chờ, rồi B thành công.
3. B thành công, sau đó A từ chối.

Chỉ ra lịch nào thực sự chứng minh chặn stale success và lịch nào chứng minh chặn stale error.

### Bài 2. Không sửa chữ, vẫn cần phiên mới

Thực hiện trong ca cùng query của `runOwnershipChecks()`, nơi `setup`, `options` và `check` đã có sẵn. Gửi hai lượt cùng `dom`. Cho lượt đầu trả một hàng, lượt sau trả mảng rỗng. Giao lượt sau trước rồi lượt đầu.

Viết test kiểm tra kết quả cuối là empty, không chỉ kiểm tra query. Giải thích vì sao một test chỉ so query sẽ bỏ lọt lỗi.

### Bài 3. Thu hồi trước khi gửi lần tiếp theo

Tạo test: tìm `dom`, gọi `edit("fetch")` nhưng chưa gọi search lần hai, sau đó cho lượt cũ thành công.

Kiểm tra ba điều: signal cũ aborted, trạng thái editing và không có dữ liệu cũ. Làm lại với `edit("")` và đối chiếu trạng thái idle.

### Bài 4. Kiểm tra cleanup fixture

Dùng `createFixtureReader()` riêng, không dùng form:

1. Tạo signal và gọi read với cooperate true.
2. Xác nhận một entry chờ, abort, await rejection và xác nhận hàng rỗng.
3. Tạo read cooperate false, abort, xác nhận entry vẫn còn.
4. Giao entry, await dữ liệu thành công; giải thích vì sao reader có thể thành công nhưng controller vẫn không được công bố nếu đã thu hồi.

Không suy bước 4 thành native Fetch bỏ qua hủy; đó là hợp đồng fixture cố tình khác.

### Bài 5. Debounce với scheduler có thể điều khiển

Tạo scheduler giả lưu callback thay vì đợi thời gian thực. Gọi bộ lắp ghép input với `dom` rồi `fetch`. Chạy callback cũ dù đã được yêu cầu unschedule để thử token revision; nó không được khởi động reader. Chạy callback mới, kiểm tra chỉ `fetch` được gửi. Dispose rồi chạy callback còn giữ lại; không được gửi lượt nữa.

Bài này kiểm tra quyền của lịch hẹn, không kiểm tra độ chính xác thời gian 250 ms.

## Đáp án gợi ý bài thực hành

<details>
<summary>Xem lời giải và mã đối chiếu cho năm bài thực hành</summary>

### Bài 1

Ở lịch 1, A có quyền lúc hoàn tất nên search A trả true. Sau đó B tạo lượt mới và cuối cùng trả true. Đây không phải stale A bị chặn: A đã hoàn tất trước ý định B.

Lịch 2: search A trả false sau khi mất quyền; giao diện B vẫn loading cho tới lúc B thành công, rồi B trả true. Lịch 3: B trả true, lỗi muộn A cho false, trạng thái success của B giữ nguyên.

Phân biệt thời điểm hoàn tất với thời điểm gửi. Không gọi mọi dữ liệu A là “cũ phải bỏ” nếu lúc công bố chưa có ý định mới.

### Bài 2

Có thể thay phần giữa ca cùng query trong hàm tự kiểm:

```js
// Trong cùng scope với setup(), options và check() của test.
const { calls, controller } = setup();
const first = controller.search("dom", options);
const second = controller.search("dom", options);
calls[1].resolve(Object.freeze([]));
check(await second, "lượt hai được công bố");
calls[0].resolve(Object.freeze([
  Object.freeze({ id: "dom-01", title: "DOM căn bản" })
]));
check(!(await first), "lượt một đã mất quyền");
check(controller.getState().tag === "empty", "giữ empty của lượt hai");
check(controller.getState().rows.length === 0, "không hồi sinh hàng cũ");
```

Hai query bằng nhau nên phép kiểm tra chữ luôn đúng ở cả bản tốt và một bản triển khai sai dùng query làm token. Dữ liệu cuối mới phân biệt được chúng.

### Bài 3

Sau `edit("fetch")`, job cũ đã bị thu hồi nhưng chưa có job mới. Vì vậy dùng “chỉ abort khi search tiếp theo bắt đầu” là không đủ với chính sách của bài. `editing` có query fetch và rows rỗng. Sau `edit("")`, trạng thái là idle; A hoàn tất không được đổi nó.

Test nên await Promise A sau khi giao kết quả. Kiểm tra ngay sau resolve mà không chờ A chạy tiếp có thể tạo một phép thử giả pass.

Có thể đặt hàm độc lập sau trong cùng script với `createSearchController` và gọi `await checkEditingRevocation()`. Mỗi vòng dùng controller riêng, không dùng hàng của form.

```js
async function checkEditingRevocation() {
  let passed = 0;
  const check = (ok, label) => {
    if (!ok) throw new Error(label);
    passed += 1;
  };
  for (const raw of ["fetch", ""]) {
    let call;
    const controller = createSearchController((query, options) =>
      new Promise((resolve) => { call = { query, ...options, resolve }; }),
      () => {});
    const a = controller.search("dom", { fixture: "ok", cooperate: false });
    controller.edit(raw);
    const tag = raw ? "editing" : "idle";
    check(call.signal.aborted, "signal cũ được hủy");
    check(controller.getState().tag === tag, "đặt trạng thái ngay khi edit");
    call.resolve(Object.freeze([
      Object.freeze({ id: "dom-01", title: "DOM căn bản" })
    ]));
    check(!(await a), "lượt cũ không được công bố");
    check(controller.getState().tag === tag, "không đổi trạng thái sau resolve");
    check(controller.getState().rows.length === 0, "không hồi sinh dữ liệu");
    controller.dispose();
  }
  return Object.freeze({ passed });
}
```

Kết quả mong đợi là `{ passed: 10 }`. Await chính A giúp phép kiểm cuối diễn ra sau khi A đã thử đi qua cổng, thay vì pass sớm chỉ vì callback chưa chạy.

### Bài 4

Đoạn sau chạy trong cùng script với các hàm của HTML, nhưng độc lập với fixtureReader của form:

```js
async function checkFixtureCleanup() {
  const fixture = createFixtureReader();
  const one = new AbortController();
  const a = fixture.read("dom", {
    signal: one.signal, fixture: "ok", cooperate: true
  });
  const handledA = a.then(
    () => ({ resolved: true }),
    (reason) => ({ resolved: false, reason })
  );
  if (fixture.list().length !== 1) throw new Error("thiếu entry A");
  one.abort(new DOMException("dừng A", "AbortError"));
  const resultA = await handledA;
  if (resultA.resolved || resultA.reason !== one.signal.reason) {
    throw new Error("sai lý do hủy A");
  }
  if (fixture.list().length !== 0) throw new Error("A chưa được dọn");

  const two = new AbortController();
  const b = fixture.read("dom", {
    signal: two.signal, fixture: "ok", cooperate: false
  });
  two.abort();
  if (fixture.list().length !== 1) throw new Error("fixture B phải còn chờ");
  fixture.deliver("oldest");
  const resultB = await b;
  if (resultB.length !== 2) throw new Error("B phải có hai hàng DOM");
  if (fixture.list().length !== 0) throw new Error("B chưa được giao hết");
  return "PASS: cleanup hợp tác và fixture bỏ qua hủy";
}
```

Gắn rejection handler của A trước khi abort tránh để một Promise bị từ chối mà chưa có nơi nhận. Đó không phải bằng chứng về thời điểm browser hiển thị sự kiện unhandled rejection.

### Bài 5

Scheduler giả cần giữ cả callback đã unschedule để thử lớp phòng vệ thứ hai. Một bản tối thiểu:

```js
function createManualScheduler() {
  let id = 0;
  const tasks = new Map();
  const cancelled = new Set();
  return {
    schedule(fn) { const key = ++id; tasks.set(key, fn); return key; },
    unschedule(key) { cancelled.add(key); },
    runEvenIfCancelled(key) {
      const fn = tasks.get(key);
      if (!fn) throw new Error("không có callback");
      fn();
    },
    ids() { return [...tasks.keys()]; },
    wasCancelled(key) { return cancelled.has(key); }
  };
}
```

`runEvenIfCancelled` cố tình không giống một timer đã hủy đúng chuẩn. Nó dùng để chứng minh token revision vẫn bảo vệ nếu một callback cũ đã được giữ bởi lớp khác. Khi mô tả kết quả, ghi “kiểm thử callback cũ của bộ lắp ghép”, không gọi đây là kiểm thử thuật toán timer HTML.

Để hoàn thành yêu cầu bài 5, đặt thêm hàm sau cùng scope với `createManualScheduler`, `createDebouncedInput` và controller gốc. Wrapper giữ Promise do search trả về để kết thúc test một cách xác định.

```js
async function checkDebouncedScheduling() {
  let passed = 0;
  const check = (ok, label) => {
    if (!ok) throw new Error(label);
    passed += 1;
  };
  const scheduler = createManualScheduler();
  const calls = [];
  const searches = [];
  const base = createSearchController((query, options) =>
    new Promise((resolve) => calls.push({ query, ...options, resolve })),
    () => {});
  const controller = {
    edit: base.edit,
    dispose: base.dispose,
    search(query, options) {
      const promise = base.search(query, options);
      searches.push(promise);
      return promise;
    }
  };
  const input = createDebouncedInput(controller,
    () => ({ fixture: "ok", cooperate: false }),
    scheduler.schedule, scheduler.unschedule);
  input.onInput("dom");
  input.onInput("fetch");
  const [oldId, newId] = scheduler.ids();
  check(scheduler.wasCancelled(oldId), "đã yêu cầu hủy lịch cũ");
  scheduler.runEvenIfCancelled(oldId);
  check(calls.length === 0, "revision chặn callback cũ");
  scheduler.runEvenIfCancelled(newId);
  check(calls.length === 1 && calls[0].query === "fetch", "chỉ gửi snapshot mới");
  input.dispose();
  check(calls[0].signal.aborted, "dispose hủy job đang chạy");
  scheduler.runEvenIfCancelled(newId);
  check(calls.length === 1, "callback giữ lại không gửi sau dispose");
  calls[0].resolve(Object.freeze([]));
  check(!(await searches[0]), "kết quả sau dispose không được công bố");
  return Object.freeze({ passed });
}
```

Kết quả mong đợi là `{ passed: 6 }`. Test này không dựa vào timer thật. Việc cố chạy lại callback đã lưu là đầu vào chủ động của harness, không phải khẳng định rằng `clearTimeout` theo chuẩn sẽ chạy callback đã hủy.

</details>

## Câu hỏi tự kiểm tra

1. Signal đã abort có trở lại trạng thái chưa hủy khi gọi dispose hoặc gửi cùng từ khóa không? Lượt mới cần đối tượng nào?
2. Vì sao đóng băng object job không ngăn `job.controller.abort()` đổi signal?
3. Promise lấy Response đã fulfilled; hủy sau đó có làm Promise ấy rejected lại không, và đường đọc body có còn liên quan không?
4. Job A mất quyền công bố có được bỏ qua việc gỡ listener riêng của A không? Điều đó khác tắt loading của B thế nào?
5. Vì sao version có thể tăng nhiều hơn số lượt reader được gọi mà thiết kế vẫn đúng?
6. Có `role="status"`, một test DOM shim pass và một scheduler giả pass có đủ để ghi “đã kiểm thử trình duyệt và AT” không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Không. Hủy signal là trạng thái một chiều của đối tượng ấy; cùng query không làm nó mới trở lại. Mỗi job mới cần `AbortController` mới và signal riêng, còn dispose làm controller tìm kiếm này kết thúc vĩnh viễn.
2. Freeze ngăn thay liên kết `job.controller` và các property của job, không đóng băng trạng thái nội bộ của đối tượng controller đang được tham chiếu. Phương thức abort vẫn có thể phát hủy.
3. Không đảo một Promise đã fulfilled về rejected. Theo Fetch, hủy vẫn có thể làm đường đọc body đang readable thất bại; vì vậy phải phân biệt lấy metadata, đọc dữ liệu và quyền công bố.
4. Không được bỏ cleanup tài nguyên riêng. A vẫn phải dọn phần A sở hữu; nhưng loading của B là trạng thái chung mà A không còn quyền sửa. Hai nghĩa của “cleanup” có điều kiện khác nhau.
5. Edit, đổi lựa chọn hoặc submit đầu vào không hợp lệ đều có thể thu hồi quyền mà không gọi reader. Version là token vô hiệu hóa, không phải số yêu cầu nghiệp vụ.
6. Chưa đủ. Markup là lựa chọn thiết kế, DOM shim kiểm tra lời gọi/thuộc tính và scheduler kiểm tra chính sách callback; không lớp nào chứng minh layout, phím, hủy HTTP hay cách screen reader thực sự thông báo.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi submit hợp lệ tạo job và AbortController mới, kể cả query không đổi.
- [ ] Query, fixture và cooperate được chụp trước khi chờ, không đọc lại ô nhập để đặt nhãn kết quả.
- [ ] Thu hồi active và version trước khi phát hủy tới công việc cũ.
- [ ] Edit, đổi lựa chọn, Hủy và dispose đều được thử riêng, không chỉ thử submit B sau A.
- [ ] Success và error đều đi qua cổng ownership sau await; lỗi A không xóa thành công B.
- [ ] A kết thúc trong lúc B chờ không tắt loading hoặc khóa nút Hủy của B.
- [ ] Reader trả mảng domain đã kiểm tra; view không parse Response hay JSON thô.
- [ ] Listener fixture hợp tác được gỡ khi giao hoặc hủy; hàng không hợp tác giữ giới hạn bốn entry.
- [ ] Debounce thu hồi ngay, chụp snapshot và vô hiệu hóa callback cũ; tích hợp Submit/Hủy/filter/teardown cũng quản lý timer.
- [ ] Test cùng query dùng dữ liệu khác nhau và await Promise search cụ thể để không pass sớm.
- [ ] DOM chỉ dùng text để hiện dữ liệu; thông báo an toàn không suy rejection thành một nguyên nhân mạng.
- [ ] Báo cáo tách controller/fixture/DOM shim/scheduler khỏi các mục browser, HTTP, keyboard và AT chưa thử.

## Giới hạn và chốt lại

Hai điểm phải giữ riêng:

- **Tính đúng của kết quả hiện hành:** cổng ownership bảo vệ vùng công bố.
- **Chi phí công việc cũ:** hủy hợp tác và cleanup giúp không làm việc thừa.

Demo hữu hạn, không request thật, không retry tự động, không cache, không phân trang và không tìm không dấu. Reader không hợp tác vẫn cần người học giao các entry còn chờ. Controller dispose không tự quản lý listener của toàn ứng dụng.

Vùng `role="status"` được dùng để thông báo thay đổi mà không chuyển focus, theo định hướng về status messages. Việc có markup này không chứng minh trải nghiệm đọc màn hình đã đạt yêu cầu; phải thử bàn phím và công nghệ hỗ trợ thật. [W3C WAI: Understanding status messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)

Khi báo kiểm chứng bài:

| Lớp | Có thể chứng minh bằng gì? | Không được suy ra |
| --- | --- | --- |
| Ownership/controller | Probe resolve/reject theo thứ tự xác định | Hủy HTTP thật |
| Parse/schema fixture | Response tổng hợp và dữ liệu nhỏ cố định | Dịch vụ ngoài hoạt động |
| Hủy fixture | Entry/listener và reason trong test | Tất cả API đều hợp tác |
| View | Test DOM shim và thuộc tính được gán | Layout, focus, thông báo AT thật |
| Timer debounce | Scheduler giả với callback chủ động | Callback browser chạy đúng 250 ms |
| Trình duyệt thật | Chạy hành trình trên engine mục tiêu | Các lớp chưa thực sự thử |

Nguyên tắc mang sang dự án: **snapshot cho biết một lượt đang làm gì; signal cho biết nó được yêu cầu dừng; ownership cho biết nó còn được phép công bố hay không.** Không dùng một trong ba để ngầm thay cho hai phần còn lại.

## Tài liệu tham khảo

Các nguồn chuẩn dưới mô tả cơ chế nền. Quy tắc latest-intent, giới hạn bốn lượt và danh mục nhỏ là thiết kế của bài, không phải yêu cầu do tiêu chuẩn áp đặt:

- [WHATWG DOM: Aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities): tra controller, signal, reason và cách một API hợp tác hủy.
- [WHATWG Fetch: Fetch methods](https://fetch.spec.whatwg.org/#fetch-method): đối chiếu Promise phản hồi, hủy Fetch và body sau khi đã có Response.
- [WHATWG HTML: Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers): tra lập/hủy timer và giới hạn về thời điểm callback.
- [MDN: AbortController.abort](https://developer.mozilla.org/en-US/docs/Web/API/AbortController/abort): tra tham số reason và ảnh hưởng của lời gọi abort.
- [MDN: AbortSignal](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal): tra thuộc tính, trạng thái đã hủy và yêu cầu xử lý tín hiệu trong API.
- [W3C WAI: Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): diễn giải thông báo trạng thái không lấy focus; không thay kiểm thử bằng công nghệ hỗ trợ.
