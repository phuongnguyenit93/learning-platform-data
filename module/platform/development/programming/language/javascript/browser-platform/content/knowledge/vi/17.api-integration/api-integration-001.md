# Tách lớp truy cập API khỏi điều khiển giao diện

> **Trọng tâm bài học:** Đặt ranh giới rõ giữa cách đọc API, quyền điều phối trạng thái và cách hiển thị DOM để từng phần thay đổi, kiểm thử độc lập. **Nguyên tắc cốt lõi:** Cho dữ liệu miền đã kiểm tra đi qua adapter, cho snapshot đi tới view và giữ quyền xuất bản trong controller, thay vì chia tệp rồi vẫn để các trách nhiệm gọi chéo nhau.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Vẽ đường đi từ ý định người dùng tới dữ liệu miền rồi tới trạng thái và DOM.
- Viết một adapter không biết selector, nút tải hay câu thông báo giao diện.
- Viết controller không biết URL tài nguyên, tên trường JSON hoặc cách tạo phần tử HTML.
- Tiêm một transport có kiểm soát để thử các kết quả HTTP, định dạng và dữ liệu.
- Ngăn lượt cũ sửa trạng thái sau khi đã hủy, đổi tình huống hoặc có lượt mới.
- Chọn lớp kiểm thử thích hợp, không gọi kiểm thử giả là bằng chứng trình duyệt thật.

Một trang danh mục thường bắt đầu bằng một sự kiện: người dùng gửi biểu mẫu, chương trình lấy dữ liệu rồi tạo các dòng trong danh sách. Nếu cả ba việc nằm chung trong một hàm dài, thay đổi giao diện sẽ dễ làm hỏng xử lý phản hồi, còn kiểm thử lỗi dữ liệu lại phải dựng cả trang.

Bài này xây dựng một trang đọc danh mục khóa học với ba ranh giới rõ: **adapter dữ liệu**, **controller trạng thái** và **view DOM**. Việc chia lớp là thiết kế của ví dụ, không phải yêu cầu của Fetch hay một khuôn mẫu bắt buộc cho mọi dự án.

Toàn bộ dữ kiện được nhúng trong một tệp HTML. Transport được tiêm vào adapter và chỉ tạo phản hồi trong bộ nhớ; **không gọi mạng, không tài khoản, không cookie, không lưu trữ**. Không thay transport của bài bằng một dịch vụ thật để thử nghiệm.

## 1. Đặt ranh giới theo trách nhiệm, không theo số tệp

Bạn cần biết hàm, object, closure, Promise, `async/await`, `try/catch`, sự kiện DOM và các khái niệm Request/Response. Không cần framework hay máy chủ.

### Một hàm đang gánh quá nhiều quyết định

Hãy tưởng tượng handler gửi biểu mẫu đồng thời làm các việc sau:

1. Đọc ô tìm kiếm.
2. Ghép URL và chọn header.
3. Kiểm tra mã phản hồi.
4. Đọc JSON và tra trường `course_name`.
5. Đổi phút học thành câu tiếng Việt.
6. Tạo `li`.
7. Gán trạng thái nút và thông báo lỗi.
8. Bỏ kết quả nếu người dùng đã gửi một lượt khác.

Không phải tám dòng mã đều cần một lớp riêng. Vấn đề là các nhóm có **lý do thay đổi khác nhau**:

| Khi yêu cầu thay đổi | Nơi nên chịu trách nhiệm chính trong bài |
| --- | --- |
| Dịch vụ đổi tên `course_name` thành trường khác | Adapter và kiểm thử hợp đồng dữ liệu |
| Trang chuyển từ danh sách sang thẻ khóa học | View |
| Khi gửi lượt mới phải thay thế lượt cũ | Controller |
| Cần trình diễn HTTP 503 mà không gọi dịch vụ | Transport fixture và điểm lắp ghép |
| Thông báo cho người học cần đổi câu chữ | View |
| Kết quả JSON hợp lệ nhưng thời lượng âm | Adapter từ chối dữ liệu |

Một tệp vẫn có thể giữ được những ranh giới này bằng các hàm rõ hợp đồng. Ngược lại, năm tệp vẫn có thể phụ thuộc vòng vào nhau nếu adapter gọi `document.querySelector` và view tự phân tích body.

## 2. Ba hợp đồng và một điểm lắp ghép

### 2.1. Adapter biến giao thức thành dữ liệu miền

Giao diện công khai của adapter trong bài là:

```js
api.list(rawQuery, { signal })
// Promise<{ query: string, items: readonly Course[] }>
//
// Course = { id: string, title: string, minutes: number }
```

Adapter có quyền biết:

- Địa chỉ danh mục hư cấu cố định.
- GET, header chấp nhận JSON và lựa chọn bỏ thông tin xác thực.
- Mã HTTP mà hợp đồng danh mục chấp nhận.
- Hình dạng dữ liệu thô và cách chuyển nó thành `Course`.
- Loại lỗi ổn định để phía gọi quyết định cách phản hồi.

Adapter **không** biết:

- Người dùng bấm nút nào.
- Danh sách đang nằm trong `ul` hay trong bảng.
- Có spinner hay không.
- Chuỗi “Đã tìm thấy 2 khóa học” phải viết thế nào.
- Lượt nào hiện còn quyền sửa giao diện.

Các quy tắc nền như `Response.ok` phân loại mã 200–299, việc đọc body bất đồng bộ và Promise của Fetch thuộc nền tảng. Chúng không tự kiểm tra schema danh mục. [WHATWG Fetch: Response và Body](https://fetch.spec.whatwg.org/#response-class).

Trong ví dụ, adapter chỉ chấp nhận **HTTP 200** cho thao tác lấy danh sách. Đây là hợp đồng cố ý hẹp của bài, không phải phát biểu rằng mọi API danh sách đều phải chọn cùng chính sách.

### 2.2. Controller điều phối ý định và quyền sở hữu

Controller nhận một `api` và một hàm `render`. Nó công khai:

```js
controller.load(rawQuery) // Promise kết quả điều phối
controller.cancel()       // Hủy lượt đang sở hữu
controller.dispose()      // Không cho controller này xuất bản nữa
controller.getState()     // Snapshot chỉ đọc
```

Controller lựa chọn các trạng thái `idle`, `loading`, `ready`, `empty`, `error` và `cancelled`. Nó không phân tích `Response`.

“Lượt mới nhất được xuất bản” là chính sách của controller. `AbortController` là tín hiệu yêu cầu ngừng hoạt động; không nên dùng nó thay cho kiểm tra quyền sở hữu. DOM cũng cho phép API quan sát tín hiệu theo hợp đồng của API đó. [WHATWG DOM: hủy hoạt động](https://dom.spec.whatwg.org/#aborting-ongoing-activities).

### 2.3. View chỉ chiếu snapshot thành DOM

View nhận trạng thái đã được chuẩn hóa:

```js
const snapshotExample = {
  phase: "ready",
  query: "DOM",
  items: [{ id: "c1", title: "DOM căn bản", minutes: 35 }],
  error: null
};
```

Nó tạo dòng hiển thị, bật/tắt nút hủy và cập nhật thông báo. Nó không tự gọi `api.list`. Khi state là `error`, view không đoán nguyên nhân từ body, vì body không đi qua ranh giới này.

### 2.4. Điểm lắp ghép nối các phần

Điểm lắp ghép, còn gọi là *composition root*, là chỗ tạo các đối tượng rồi nối chúng lại:

```text
transport fixture
       ↓
adapter danh mục
       ↓
controller ── snapshot ──→ view DOM

biểu mẫu ── ý định load ──→ controller
```

Mũi tên mô tả sự phụ thuộc và luồng dữ liệu của thiết kế này, không biểu diễn luồng mạng.

Trong tệp mẫu, đổi tình huống sẽ hủy và bỏ controller cũ rồi lắp controller mới với transport fixture khác. Hàm adapter không cần có đối số `scenario`; đây là cấu hình của phòng thực hành, không phải dữ liệu nghiệp vụ của thao tác tìm kiếm.

### Sơ đồ một lượt đọc và quyền xuất bản

Sơ đồ dưới mô tả chính sách của ví dụ; transport chỉ tạo dữ kiện trong bộ nhớ. Nhánh mất quyền áp dụng cho cả kết quả thành công lẫn lỗi đến muộn.

```mermaid
flowchart TD
    A["Biểu mẫu phát ý định đọc"] --> B["Controller tạo job và xuất bản loading"]
    B --> C["Adapter chuẩn hóa từ khóa và dựng Request"]
    C --> D{"Đầu vào hợp lệ?"}
    D -->|Không| E["Lỗi input theo hợp đồng"]
    D -->|Có| F["Transport fixture trả Response hoặc từ chối"]
    F --> G["Adapter kiểm HTTP, media type, body, JSON và schema"]
    G --> H{"Hợp đồng dữ liệu đạt?"}
    H -->|Có| I["Tạo snapshot Course mới"]
    H -->|Không| J["Giữ loại lỗi và status có chủ đích"]
    E --> K{"Job còn sở hữu và chưa dispose?"}
    I --> K
    J --> K
    K -->|Không| L["Bỏ kết quả, không gọi render"]
    K -->|Có| M{"Có lỗi dữ liệu?"}
    M -->|Có| N["Xuất bản error"]
    M -->|Không| O{"Danh sách rỗng?"}
    O -->|Có| P["Xuất bản empty"]
    O -->|Không| Q["Xuất bản ready"]
    N --> R["View chiếu snapshot thành DOM"]
    P --> R
    Q --> R
    R --> S["Lỗi render đi tới ranh giới UI riêng"]
```

Nhánh cuối không nói rằng render luôn thất bại; nó nhắc rằng nếu có lỗi render thì không đưa ngược lỗi đó vào phân loại HTTP. Hủy tài nguyên và kiểm tra chủ sở hữu là hai trách nhiệm bổ sung nhau.

## 3. Hợp đồng dữ liệu của danh mục ngoại tuyến

Dữ liệu thô của ca thành công có dạng:

```json
{
  "data": [
    {
      "course_id": "c1",
      "course_name": "DOM căn bản",
      "duration_minutes": 35
    }
  ]
}
```

Adapter không trả nguyên object này ra UI. Nó tạo các object mới:

```json
{
  "query": "DOM",
  "items": [
    {
      "id": "c1",
      "title": "DOM căn bản",
      "minutes": 35
    }
  ]
}
```

Hợp đồng dùng trong bài:

| Thành phần | Quy tắc cụ thể |
| --- | --- |
| Từ khóa | Chuỗi; bỏ khoảng trắng hai đầu; tối đa 40 code unit JavaScript |
| Tìm kiếm | So khớp chữ thường tiếng Việt; không hứa tìm kiếm bỏ dấu |
| Số phần tử | Từ 0 đến 10 |
| ID | `c` rồi một chữ số 1–9 và tối đa hai chữ số nữa; không trùng |
| Tên | Chuỗi sau trim dài 1–80 code unit |
| Phút | Số nguyên từ 5 đến 240 |
| HTTP | Chỉ 200 |
| Media type | Essence chính xác `application/json`, không tự nhận mọi hậu tố `+json` |
| Body | Fixture nhỏ; sau khi đọc text, tối đa 4096 code unit |
| Kết quả | Snapshot mới; mảng và từng object được đóng băng |

Giới hạn text sau khi đọc **không phải** giới hạn byte trong lúc truyền hay cách đọc streaming có giới hạn. Bài chỉ dùng phản hồi nhỏ đã nhúng. Một adapter sản xuất cần xác định ngân sách byte, timeout, cơ chế hủy và chính sách bảo vệ tài nguyên phù hợp với nguồn dữ liệu của nó.

`Object.freeze` trong ví dụ giúp phát hiện hoặc ngăn việc đổi snapshot ở lớp ngoài. Đây không phải cơ chế phân quyền hay cách bảo vệ bí mật. Object trả về được tạo mới và chỉ chứa các giá trị nguyên thủy nên mức đóng băng đó đủ cho hình dạng hiện tại.

## 4. Lỗi cũng là một hợp đồng

Adapter phát ra `CatalogError` với trường `kind` ổn định:

| `kind` | Điều đã quan sát trong bài | Không được kết luận thêm |
| --- | --- | --- |
| `input` | Từ khóa sai kiểu hoặc quá dài | Dịch vụ đã nhận một yêu cầu |
| `transport` | Transport bị từ chối trước khi trả Response | Chắc chắn mất mạng hay do CORS |
| `contract` | Transport không trả Response cùng realm của trang | Có mã HTTP nào đó |
| `unavailable` | Response có type error, opaque hoặc opaqueredirect | Status 0 là mã HTTP của dịch vụ |
| `http` | Đã nhận Response nhưng status không phải 200 | Nội dung body chắc chắn dùng được |
| `format` | Media type không được chấp nhận hoặc text quá dài | Nội dung chỉ cần đổi tên header là đúng |
| `body` | Không đọc xong text | Mọi lần thử lại đều an toàn |
| `parse` | Text không phân tích thành JSON được | JSON hợp lệ về schema |
| `schema` | JSON sai hình dạng hay giá trị của danh mục | Có thể dựng UI bằng vài trường còn lại |

Hủy có chủ ý đi theo `signal.reason` thay vì bị đổi thành `transport`. Controller đặt `current = null` trước khi phát hủy để Promise cũ không giành lại quyền xuất bản.

Một lỗi bất ngờ ngoài `CatalogError` sẽ được controller chuyển thành lỗi `unexpected` ở ranh giới trình bày. Không hiển thị nguyên stack, body hay thông báo từ đối tượng lạ cho người dùng. Khi phát triển sản phẩm thật, lỗi lập trình vẫn cần kênh quan sát riêng; đừng âm thầm biến tất cả thành “không có kết quả”.

## 5. Ví dụ hoàn chỉnh: một trang, ba ranh giới

**Kịch bản đầu-cuối để đối chiếu:** chọn Thành công, nhập `  DOM  ` rồi gửi; danh sách phải chỉ có “DOM căn bản — 35 phút”, controller ở `ready` với query `DOM`, còn adapter không tạo node nào. Chuyển sang HTTP 503 và gửi: danh sách cũ biến mất, phase là `error`, status 503 chỉ được hiện theo bảng thông điệp. Đổi tiếp sang Danh sách rỗng: đó là `empty` sau phản hồi hợp lệ, không phải lỗi.

**Ba quyết định thiết kế cần quan sát:** adapter ánh xạ tên trường thô sang `Course` một lần; controller sở hữu việc chọn snapshot được xuất bản; view chỉ đọc snapshot và node được cấp. Điểm lắp ghép chọn fixture và gắn sự kiện, nên đổi tình huống không buộc API nhận thêm một tham số giao diện. Các lý do, giới hạn và nhánh hủy/kết quả muộn được phân tích cụ thể ở mục 6.

Lưu toàn bộ khối dưới thành `catalog-layers.html` và mở tệp bằng trình duyệt có `Request`, `Response` và `AbortController`. Không cần cài package hay khởi động server.

Dữ kiện gốc gồm ba khóa học:

- c1: DOM căn bản, 35 phút.
- c2: Sự kiện trong trình duyệt, 45 phút.
- c3: Fetch nhập môn, 50 phút.

Ô tình huống có chín lựa chọn cố định. Không có ô nhập endpoint, nút gửi dữ liệu, thao tác nghiệp vụ ghi hoặc nội dung cần hoàn tác.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta http-equiv="Content-Security-Policy"
        content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; form-action 'none'; base-uri 'none'">
  <title>Danh mục ngoại tuyến: ba ranh giới</title>
  <style>
    body { font: 1rem/1.55 system-ui, sans-serif; max-width: 52rem;
           margin: 2rem auto; padding: 0 1rem; color: #17212b; }
    label { display: block; margin-top: 1rem; }
    input, select, button { font: inherit; padding: .45rem; }
    input { width: min(24rem, 90%); }
    button { margin: .75rem .4rem .5rem 0; }
    :focus-visible { outline: 3px solid #075fcc; outline-offset: 3px; }
    #region { border: 1px solid #8c9bab; border-radius: .4rem; padding: 1rem; }
    #status { min-height: 2rem; }
    #checks { white-space: pre-wrap; }
  </style>
</head>
<body>
  <h1>Danh mục khóa học ngoại tuyến</h1>
  <p>Chỉ tạo phản hồi trong bộ nhớ. Không kết nối mạng hoặc lưu dữ liệu.</p>

  <label for="scenario">Tình huống transport</label>
  <select id="scenario">
    <option value="ok">Thành công</option>
    <option value="slow">Thành công chậm</option>
    <option value="empty">Danh sách rỗng</option>
    <option value="http503">HTTP 503</option>
    <option value="wrong-type">Sai media type</option>
    <option value="bad-json">JSON sai cú pháp</option>
    <option value="bad-shape">Dữ liệu sai hợp đồng</option>
    <option value="transport-fail">Transport bị từ chối</option>
    <option value="bad-transport">Transport trả sai kiểu</option>
  </select>

  <form id="search">
    <label for="query">Tên khóa học, tối đa 40 code unit sau trim</label>
    <input id="query" name="query" type="search" maxlength="80"
           autocomplete="off" aria-describedby="query-help">
    <p id="query-help">Thử DOM, Fetch, hoặc để trống. Không tìm kiếm bỏ dấu.</p>
    <button type="submit">Đọc danh mục</button>
    <button id="cancel" type="button" disabled>Hủy lượt hiện tại</button>
  </form>

  <section id="region" aria-labelledby="results-title" aria-busy="false">
    <h2 id="results-title">Kết quả</h2>
    <p id="status" role="status" aria-live="polite"></p>
    <ul id="courses"></ul>
  </section>

  <button id="check" type="button">Chạy tự kiểm adapter ngoại tuyến</button>
  <pre id="checks" aria-live="polite">Chưa chạy tự kiểm.</pre>

<script>
"use strict";

// A. Hợp đồng dữ liệu: không có DOM.
class CatalogError extends Error {
  constructor(kind, status = null) {
    super("Catalog operation failed: " + kind);
    this.name = "CatalogError";
    this.kind = kind;
    this.status = status;
  }
}

function normalizeQuery(value) {
  if (typeof value !== "string") throw new CatalogError("input");
  const query = value.trim();
  if (query.length > 40) throw new CatalogError("input");
  return query;
}

function decodeCatalog(value) {
  if (!value || typeof value !== "object" || Array.isArray(value) ||
      !Array.isArray(value.data) || value.data.length > 10) {
    throw new CatalogError("schema");
  }
  const seen = new Set();
  const items = value.data.map(row => {
    if (!row || typeof row !== "object" || Array.isArray(row) ||
        typeof row.course_id !== "string" ||
        !/^c[1-9]\d{0,2}$/.test(row.course_id) ||
        seen.has(row.course_id) ||
        typeof row.course_name !== "string" ||
        row.course_name.trim().length < 1 ||
        row.course_name.trim().length > 80 ||
        !Number.isInteger(row.duration_minutes) ||
        row.duration_minutes < 5 || row.duration_minutes > 240) {
      throw new CatalogError("schema");
    }
    seen.add(row.course_id);
    return Object.freeze({
      id: row.course_id,
      title: row.course_name.trim(),
      minutes: row.duration_minutes
    });
  });
  return Object.freeze(items);
}

async function discardAndFail(response, error) {
  try {
    if (response.body) await response.body.cancel();
  } catch {
    // Không để lỗi dọn body che lỗi hợp đồng đã xác định.
  }
  throw error;
}

function createCatalogApi({ transport }) {
  if (typeof transport !== "function") throw new TypeError("transport required");
  return Object.freeze({
    async list(rawQuery, { signal } = {}) {
      const query = normalizeQuery(rawQuery);
      signal?.throwIfAborted();

      const url = new URL("https://catalog.example.test/courses");
      url.searchParams.set("q", query);
      const request = new Request(url, {
        method: "GET",
        headers: { Accept: "application/json" },
        credentials: "omit",
        signal
      });

      let response;
      try {
        response = await transport(request);
      } catch {
        if (signal?.aborted) throw signal.reason;
        throw new CatalogError("transport");
      }
      signal?.throwIfAborted();
      if (!(response instanceof Response)) throw new CatalogError("contract");
      if (["error", "opaque", "opaqueredirect"].includes(response.type)) {
        return discardAndFail(response, new CatalogError("unavailable"));
      }

      if (!response.ok || response.status !== 200) {
        return discardAndFail(response, new CatalogError("http", response.status));
      }
      const essence = (response.headers.get("content-type") || "")
        .split(";")[0].trim().toLowerCase();
      if (essence !== "application/json") {
        return discardAndFail(response, new CatalogError("format"));
      }

      let text;
      try {
        text = await response.text();
      } catch {
        if (signal?.aborted) throw signal.reason;
        throw new CatalogError("body");
      }
      signal?.throwIfAborted();
      if (text.length > 4096) throw new CatalogError("format");

      let payload;
      try {
        payload = JSON.parse(text);
      } catch {
        throw new CatalogError("parse");
      }
      const items = decodeCatalog(payload);
      signal?.throwIfAborted();
      return Object.freeze({ query, items });
    }
  });
}

// B. Transport fixture: chỉ dữ liệu nhỏ và timer, không gọi fetch.
const RAW_COURSES = Object.freeze([
  Object.freeze({
    course_id: "c1", course_name: "DOM căn bản", duration_minutes: 35
  }),
  Object.freeze({
    course_id: "c2", course_name: "Sự kiện trong trình duyệt", duration_minutes: 45
  }),
  Object.freeze({
    course_id: "c3", course_name: "Fetch nhập môn", duration_minutes: 50
  })
]);
const SCENARIOS = new Set([
  "ok", "slow", "empty", "http503", "wrong-type",
  "bad-json", "bad-shape", "transport-fail", "bad-transport"
]);

function delay(ms, signal) {
  return new Promise((resolve, reject) => {
    if (signal.aborted) {
      reject(signal.reason);
      return;
    }
    const timer = setTimeout(finish, ms);
    function cleanup() {
      signal.removeEventListener("abort", onAbort);
    }
    function finish() {
      cleanup();
      resolve();
    }
    function onAbort() {
      clearTimeout(timer);
      cleanup();
      reject(signal.reason);
    }
    signal.addEventListener("abort", onAbort, { once: true });
  });
}

function createFixtureTransport(scenario, { pause = delay } = {}) {
  if (!SCENARIOS.has(scenario)) throw new TypeError("Unknown fixture");
  return async function fixtureTransport(request) {
    if (!(request instanceof Request)) throw new TypeError("Request required");
    const url = new URL(request.url);
    const keys = Array.from(url.searchParams.keys());
    if (url.origin !== "https://catalog.example.test" ||
        url.pathname !== "/courses" || url.hash !== "" ||
        request.method !== "GET" || request.body !== null ||
        request.credentials !== "omit" ||
        request.headers.get("accept") !== "application/json" ||
        keys.length !== 1 || keys[0] !== "q") {
      throw new TypeError("Outside fixture contract");
    }
    request.signal.throwIfAborted();
    await pause(scenario === "slow" ? 600 : 90, request.signal);
    request.signal.throwIfAborted();

    if (scenario === "transport-fail") {
      throw new TypeError("Synthetic transport rejection");
    }
    if (scenario === "bad-transport") return { data: [] };
    if (scenario === "http503") {
      return new Response("Unavailable in fixture", {
        status: 503, headers: { "Content-Type": "text/plain" }
      });
    }
    if (scenario === "wrong-type") {
      return new Response("not a catalog", {
        status: 200, headers: { "Content-Type": "text/plain" }
      });
    }
    if (scenario === "bad-json") {
      return new Response('{"data":', {
        status: 200, headers: { "Content-Type": "application/json" }
      });
    }
    if (scenario === "bad-shape") {
      return new Response(JSON.stringify({
        data: [{ course_id: "c1", course_name: "Sai phút", duration_minutes: -1 }]
      }), { status: 200, headers: { "Content-Type": "application/json" } });
    }

    const query = url.searchParams.get("q").toLocaleLowerCase("vi");
    const data = scenario === "empty" ? [] : RAW_COURSES.filter(row =>
      row.course_name.toLocaleLowerCase("vi").includes(query)
    );
    return new Response(JSON.stringify({ data }), {
      status: 200, headers: { "Content-Type": "application/json; charset=utf-8" }
    });
  };
}

// C. Controller: không biết URL, Response, tên trường JSON hay selector.
const NO_ITEMS = Object.freeze([]);

function presentError(error) {
  if (error instanceof CatalogError) {
    return Object.freeze({ kind: error.kind, status: error.status });
  }
  return Object.freeze({ kind: "unexpected", status: null });
}

function createCatalogController({ api, render }) {
  let current = null;
  let disposed = false;
  let state;

  function publish(next) {
    state = Object.freeze(next);
    render(state);
  }
  publish({ phase: "idle", query: "", items: NO_ITEMS, error: null });

  return Object.freeze({
    getState() { return state; },

    async load(rawQuery) {
      if (disposed) return { outcome: "ignored" };
      const previous = current;
      const job = { controller: new AbortController() };
      current = job;
      previous?.controller.abort(new DOMException("Replaced", "AbortError"));

      publish({
        phase: "loading",
        query: typeof rawQuery === "string" ? rawQuery : "",
        items: NO_ITEMS,
        error: null
      });

      let result;
      let failure;
      let failed = false;
      try {
        result = await api.list(rawQuery, { signal: job.controller.signal });
      } catch (error) {
        failed = true;
        failure = error;
      }

      // Quyền xuất bản không phụ thuộc việc API có hợp tác hủy hay không.
      if (disposed || current !== job) return { outcome: "ignored" };
      current = null;

      // render nằm ngoài try/catch dữ liệu.
      if (failed) {
        publish({
          phase: "error", query: state.query, items: NO_ITEMS,
          error: presentError(failure)
        });
        return { outcome: "error" };
      }
      publish({
        phase: result.items.length === 0 ? "empty" : "ready",
        query: result.query, items: result.items, error: null
      });
      return { outcome: "committed" };
    },

    cancel() {
      if (disposed || !current) return;
      const previous = current;
      current = null;
      previous.controller.abort(new DOMException("User cancelled", "AbortError"));
      publish({
        phase: "cancelled", query: state.query, items: NO_ITEMS, error: null
      });
    },

    dispose() {
      if (disposed) return;
      disposed = true;
      const previous = current;
      current = null;
      previous?.controller.abort(new DOMException("Disposed", "AbortError"));
    }
  });
}

// D. View: chỉ biết snapshot và những node đã được cấp.
function createCatalogView({ list, status, region, cancel }) {
  const errorText = {
    input: "Từ khóa phải là chuỗi tối đa 40 code unit sau trim.",
    transport: "Fixture bị từ chối trước khi có phản hồi.",
    contract: "Transport không trả đúng hợp đồng Response.",
    unavailable: "Không có phản hồi đọc được theo hợp đồng danh mục.",
    http: "HTTP không đáp ứng hợp đồng danh mục.",
    format: "Định dạng phản hồi không được chấp nhận.",
    body: "Không đọc xong nội dung phản hồi.",
    parse: "Nội dung không phải JSON hợp lệ.",
    schema: "Dữ liệu không đúng hợp đồng danh mục.",
    unexpected: "Có lỗi ngoài hợp đồng dữ liệu đã biết."
  };
  return function render(state) {
    region.setAttribute("aria-busy", String(state.phase === "loading"));
    cancel.disabled = state.phase !== "loading";
    list.replaceChildren();

    const messages = {
      idle: "Sẵn sàng. Nhập từ khóa rồi đọc danh mục.",
      loading: "Đang đọc danh mục ngoại tuyến…",
      empty: "Không có khóa học phù hợp.",
      cancelled: "Đã hủy lượt hiện tại.",
      ready: "Tìm thấy " + state.items.length + " khóa học."
    };
    if (state.phase === "error") {
      status.textContent = errorText[state.error.kind] || errorText.unexpected;
      if (state.error.kind === "http" && Number.isInteger(state.error.status)) {
        status.textContent += " Mã " + state.error.status + ".";
      }
    } else {
      status.textContent = messages[state.phase];
    }
    if (state.phase === "ready") {
      const fragment = document.createDocumentFragment();
      for (const course of state.items) {
        const item = document.createElement("li");
        item.textContent = course.title + " — " + course.minutes + " phút";
        fragment.append(item);
      }
      list.append(fragment);
    }
  };
}

// E. Tự kiểm adapter; không dùng DOM, không dùng transport mạng.
async function runAdapterChecks() {
  let passed = 0;
  function check(condition) {
    if (!condition) throw new Error("Adapter check failed");
    passed++;
  }
  function apiFor(scenario) {
    return createCatalogApi({
      transport: createFixtureTransport(scenario, { pause: async () => {} })
    });
  }
  async function expectKind(scenario, kind, status = null) {
    try {
      await apiFor(scenario).list("");
    } catch (error) {
      check(error instanceof CatalogError);
      check(error.kind === kind && error.status === status);
      return;
    }
    throw new Error("Expected rejection");
  }

  const result = await apiFor("ok").list("  DOM  ");
  check(result.query === "DOM");
  check(result.items.length === 1 && result.items[0].title === "DOM căn bản");
  check(result.items[0].minutes === 35);
  check(!("course_name" in result.items[0]));
  check(Object.isFrozen(result) && Object.isFrozen(result.items));
  check(Object.isFrozen(result.items[0]));
  check((await apiFor("ok").list("không có")).items.length === 0);
  check((await apiFor("empty").list("")).items.length === 0);

  await expectKind("http503", "http", 503);
  await expectKind("wrong-type", "format");
  await expectKind("bad-json", "parse");
  await expectKind("bad-shape", "schema");
  await expectKind("transport-fail", "transport");
  await expectKind("bad-transport", "contract");

  let calls = 0;
  const guarded = createCatalogApi({
    transport: async () => { calls++; throw new Error("Must not call"); }
  });
  try {
    await guarded.list("x".repeat(41));
    throw new Error("Expected input error");
  } catch (error) {
    check(error instanceof CatalogError && error.kind === "input");
  }
  check(calls === 0);

  const controller = new AbortController();
  const reason = new DOMException("Already stopped", "AbortError");
  controller.abort(reason);
  try {
    await guarded.list("", { signal: controller.signal });
    throw new Error("Expected cancellation");
  } catch (error) {
    check(error === reason);
  }
  check(calls === 0);
  return { passed };
}

// F. Điểm lắp ghép duy nhất của trang.
const form = document.querySelector("#search");
const queryInput = document.querySelector("#query");
const scenarioInput = document.querySelector("#scenario");
const statusNode = document.querySelector("#status");
const cancelButton = document.querySelector("#cancel");
const checkButton = document.querySelector("#check");
const checksNode = document.querySelector("#checks");

const render = createCatalogView({
  list: document.querySelector("#courses"),
  status: statusNode,
  region: document.querySelector("#region"),
  cancel: cancelButton
});
let controller = null;

function mount(scenario) {
  controller?.dispose();
  const api = createCatalogApi({ transport: createFixtureTransport(scenario) });
  controller = createCatalogController({ api, render });
}
function reportUiFault() {
  controller?.dispose();
  cancelButton.disabled = true;
  document.querySelector("#region").setAttribute("aria-busy", "false");
  statusNode.textContent = "Lỗi lập trình khi cập nhật trang; mở lại bản HTML gốc.";
}
form.addEventListener("submit", event => {
  event.preventDefault();
  void controller.load(queryInput.value).catch(reportUiFault);
});
cancelButton.addEventListener("click", () => controller.cancel());
scenarioInput.addEventListener("change", () => mount(scenarioInput.value));
checkButton.addEventListener("click", () => {
  checkButton.disabled = true;
  checksNode.textContent = "Đang kiểm tra adapter bằng fixture riêng…";
  void runAdapterChecks().then(result => {
    checksNode.textContent = result.passed + " điều kiện adapter đạt.";
  }).catch(() => {
    checksNode.textContent = "Có điều kiện không đạt; đối chiếu bản HTML gốc.";
  }).finally(() => {
    checkButton.disabled = false;
  });
});
mount(scenarioInput.value);
</script>
</body>
</html>
```

## 6. Đọc ví dụ theo các đường đi có thể đối chiếu

### 6.1. Thành công không làm JSON thô rò qua view

Chọn Thành công, nhập `  DOM  ` và gửi biểu mẫu.

1. Điểm lắp ghép chuyển chuỗi từ input sang `load`.
2. Controller xuất bản `loading`, danh sách cũ được xóa.
3. Adapter trim từ khóa, dựng Request và gọi transport đã được tiêm.
4. Fixture trả Response có dữ liệu thô của c1.
5. Adapter kiểm tra và đổi `course_name` thành `title`.
6. Controller xuất bản `ready`.
7. View hiện “DOM căn bản — 35 phút”.

Tên trường thô không xuất hiện trong view. `duration_minutes` vẫn là số khi vượt qua adapter, không bị nối sẵn với chữ “phút”. Vì vậy một view khác có thể hiển thị thời lượng dạng cột hoặc dùng số để sắp xếp mà không phải tách một chuỗi đã trình bày.

Đây là quyết định thiết kế của bài: chuẩn hóa một lần tại ranh giới dữ liệu và trình bày ở ranh giới DOM. Không suy từ ví dụ rằng mọi ứng dụng phải tạo bản sao cho mọi object ở mọi cấp.

### 6.2. HTTP thất bại khác danh sách rỗng

Chọn HTTP 503 và gửi. Adapter không cố phân tích text thành JSON; lỗi HTTP giữ status 503. View hiện thông báo HTTP và không có dòng khóa học nào.

Đổi sang Danh sách rỗng rồi gửi. Adapter trả `items: []`, controller chọn `empty`. Đây là thành công nghiệp vụ với không phần tử, không phải `catch`.

Một tầng truy cập dữ liệu trả `[]` cho mọi lỗi sẽ làm UI mất khả năng phân biệt hai tình huống này. Khi đó người dùng có thể tưởng danh mục thật sự không có khóa học.

### 6.3. JSON sai cú pháp khác dữ liệu sai hợp đồng

Ca JSON sai cú pháp dừng ở `JSON.parse` và mang `kind: "parse"`.

Ca Dữ liệu sai hợp đồng có JSON đọc được nhưng thời lượng là −1, nên dừng tại `decodeCatalog` với `kind: "schema"`. Không render phần tên hợp lệ rồi bỏ qua giá trị sai. Trong hợp đồng bài này, danh sách chỉ được sử dụng khi toàn bộ snapshot hợp lệ.

Nếu sản phẩm muốn chấp nhận từng dòng độc lập, phải thiết kế kết quả cho phép nêu rõ dòng nào bị bỏ và vì sao. Đừng thay chính sách toàn bộ/thành phần chỉ bằng một `filter(Boolean)` không báo cáo.

### 6.4. Lượt cũ không sở hữu giao diện sau khi bị thay

Chọn Thành công chậm, nhập DOM và gửi. Trước khi hoàn tất, đổi từ khóa thành Fetch rồi gửi lần nữa.

Controller tạo job mới, đặt nó vào `current` và phát hủy job cũ. Chỉ job trùng `current` mới được xuất bản kết quả. Với fixture đang hợp tác hủy, timer cũ cũng được dọn.

Không dùng một con số thời gian tuyệt đối để đánh giá trên mọi máy. Cần đối chiếu **thứ tự và quyền sở hữu**: DOM không được kết thúc bằng kết quả DOM của lượt đầu sau khi lượt Fetch đã thay thế nó.

Muốn kiểm chứng nhánh transport không hợp tác hủy, dùng API giả trì hoãn ở mục kiểm thử controller dưới đây. Không cần gây chậm một dịch vụ thật.

### 6.5. Đổi cấu hình không phải gửi thêm tham số nghiệp vụ

Khi đổi ô tình huống, `mount` gọi `dispose` trên controller cũ. Nó tạo adapter/controller mới với transport mới và xuất bản `idle`.

Từ khóa trên input chưa bị xóa, nhưng danh sách trở về rỗng và cần gửi lại. Không có một kết quả cũ được gắn nhãn như kết quả của tình huống mới. Adapter vẫn chỉ nhận từ khóa và signal, không mang khái niệm chọn kịch bản giao diện.

### 6.6. Những thiết kế có chủ đích và giới hạn của chúng

**Không gán status 0 thành HTTP thất bại.** Adapter từ chối các type không đọc được bằng `unavailable` trước khi xét status. Fixture không mô phỏng thực thi CORS hay cố truy cập phần dữ liệu bị lọc; nhánh này chỉ giữ ranh giới không kết luận vượt bề mặt quan sát. [WHATWG Fetch: filtered response](https://fetch.spec.whatwg.org/#concept-filtered-response).

**Hợp đồng API được tin cậy ở phía controller.** Controller giả định `api.list` trả đúng `{ query, items }`. Nó không làm lại validation JSON. Để giữ ranh giới này, hãy kiểm thử adapter và cấp cho controller một test double tuân thủ cùng hợp đồng.

**Lỗi render không bị gọi nhầm là lỗi HTTP.** `try/catch` trong `load` chỉ bao việc chờ API. `publish` sau đó nằm ngoài khối bắt lỗi dữ liệu. Nếu view hỏng, Promise của `load` bị từ chối ở ranh giới giao diện và handler cuối của trang xử lý nó như sự cố lập trình, không như một danh mục rỗng.

**View không gọi ngược controller.** Trong bài, `render` là hàm đồng bộ không tái nhập `load`/`cancel`. Các bài kiểm thử controller cũng phải giữ hợp đồng này. Khi tích hợp vào hệ thống có scheduler hoặc subscription phức tạp hơn, cần xác định lại thứ tự xuất bản thay vì ngầm giả định không có tái nhập.

**Hủy không thay thế timeout.** Fixture hoàn tất sau thời gian hữu hạn. Adapter này không có timeout cho transport không hợp tác. Controller ngăn kết quả cũ xuất bản, nhưng Promise cũ có thể còn chờ cho tới khi phụ thuộc hoàn tất. Không hứa rằng việc bỏ quyền xuất bản đã ngừng mọi công việc nền.

**Kiểm tra media type là chính sách hẹp.** Phép tách tại dấu chấm phẩy chỉ dùng để so essence của header kiểm soát trong fixture. Bài không triển khai bộ phân tích MIME tổng quát hay đoán nội dung từ hậu tố URL.

**DOM dùng dữ liệu như text.** `textContent` tạo nội dung văn bản chứ không phân tích chuỗi tên khóa học thành HTML. [WHATWG DOM: textContent](https://dom.spec.whatwg.org/#dom-node-textcontent). Không vì thế mà suy ra mọi khía cạnh an toàn hoặc khả năng tiếp cận của trang đã được chứng minh.

## 7. Kiểm thử đúng ranh giới

### 7.1. Kiểm thử adapter không cần dựng trang

Nút tự kiểm chạy `runAdapterChecks` với transport riêng, bỏ thời gian chờ của fixture. Nó không đổi tình huống hiện tại và không tự gửi biểu mẫu.

Các điều kiện kiểm tra tập trung vào:

- Chuẩn hóa từ khóa.
- Chuyển tên trường dữ liệu.
- Danh sách rỗng và đóng băng snapshot.
- HTTP, media type, parse, schema.
- Transport sai kiểu và transport bị từ chối.
- Đầu vào bị chặn trước khi gọi transport.
- Signal đã hủy không bị chuyển thành lỗi dữ liệu.

Kết quả dự kiến là **24 điều kiện adapter đạt**. Một lần chạy đạt chỉ chứng minh các điều kiện đã viết trên bộ fixture đó. Nó không chứng minh endpoint, quyền đọc tài nguyên, mạng, cookie, cache hay HTTP thật.

### 7.2. Kiểm thử controller bằng Promise do mình điều khiển

Đặt đoạn sau trong cùng script của một bản sao HTML, sau khai báo controller, hoặc chạy cùng các hàm lõi trong harness. Đoạn này không cần DOM hay timer:

```js
async function runControllerOwnershipCheck() {
  function deferred() {
    let resolve;
    let reject;
    const promise = new Promise((yes, no) => {
      resolve = yes;
      reject = no;
    });
    return { promise, resolve, reject };
  }
  const jobs = [];
  const states = [];
  const api = {
    list(query, { signal }) {
      const task = deferred();
      jobs.push({ query, signal, task });
      return task.promise; // Cố ý không hợp tác abort để thử quyền xuất bản.
    }
  };
  const subject = createCatalogController({
    api,
    render(state) { states.push(state); }
  });
  const first = subject.load("DOM");
  const second = subject.load("Fetch");
  if (!jobs[0].signal.aborted) throw new Error("Old signal not aborted");

  const fetchItem = Object.freeze({
    id: "c3", title: "Fetch nhập môn", minutes: 50
  });
  jobs[1].task.resolve(Object.freeze({
    query: "Fetch", items: Object.freeze([fetchItem])
  }));
  const newer = await second;
  const before = states.length;

  jobs[0].task.resolve(Object.freeze({
    query: "DOM", items: Object.freeze([
      Object.freeze({ id: "c1", title: "DOM căn bản", minutes: 35 })
    ])
  }));
  const older = await first;
  if (newer.outcome !== "committed" || older.outcome !== "ignored" ||
      states.length !== before || subject.getState().query !== "Fetch") {
    throw new Error("Ownership check failed");
  }

  subject.dispose();
  const afterDispose = await subject.load("DOM");
  if (afterDispose.outcome !== "ignored" || jobs.length !== 2) {
    throw new Error("Disposed controller started work");
  }
  return { passed: true, finalPhase: subject.getState().phase };
}
```

Ca này tách hai câu hỏi:

1. Controller có phát yêu cầu hủy job trước không?
2. Nếu phụ thuộc không hợp tác, controller có vẫn bỏ kết quả cũ không?

Chỉ kiểm tra câu đầu là chưa đủ. Chính sách “mới nhất được xuất bản” cần điều kiện `current !== job` độc lập với cơ chế dọn tài nguyên.

Có thể viết thêm ca cũ bị từ chối sau khi ca mới thành công. Controller vẫn phải trả `ignored` cho ca cũ mà không xuất bản `error`. Đừng dùng nút nhấn thật hoặc một giấc ngủ ngẫu nhiên làm bằng chứng duy nhất cho thứ tự Promise.

### 7.3. Kiểm thử view không cần transport

Cấp một snapshot `ready` với một khóa học cố định cho view; kiểm tra có đúng một `li` và text mong muốn. Tiếp theo cấp `error` với status 503; kiểm tra danh sách cũ bị xóa và thông báo phù hợp.

Nếu dùng DOM giả trong Node, kết quả chỉ bao phủ những phương thức mà giả lập thực sự triển khai. `role="status"` hiện diện trong markup hay thuộc tính `aria-busy` được gán đúng không chứng minh trình đọc màn hình đã thông báo đúng thời điểm.

### 7.4. Kiểm tra tích hợp và kiểm tra bằng người dùng không thay thế nhau

| Lớp kiểm tra | Có thể xác nhận | Không thay thế |
| --- | --- | --- |
| Hàm chuẩn hóa/schema | Biên độ dài, kiểu, ID trùng, bản đồ trường | Giao diện nhập liệu |
| Adapter + fixture | Chính sách HTTP/format/parse/schema trong bài | Dịch vụ và trình duyệt thật |
| Controller + API giả | Thứ tự trạng thái, hủy, bỏ lượt cũ, dispose | Trải nghiệm focus/đọc màn hình |
| View + DOM kiểm soát | Số node, text, thuộc tính và disabled | Layout, keyboard, công nghệ hỗ trợ |
| Toàn bộ HTML trên trình duyệt | Các hành trình người dùng đã thực sự làm | Mọi tổ hợp môi trường chưa thử |

Các kiểm thử được nêu trong bài là hướng dẫn có thể chạy. Không đánh dấu “đã thử native browser” chỉ vì JavaScript đã parse hoặc các constructor Response chạy trong Node.

## 8. Khi chuyển từ tệp mẫu sang mã ứng dụng

Tách tệp sau khi ranh giới đã rõ, không phải trước đó. Một bố cục có thể là:

```text
catalog-contract.js    CatalogError, normalizeQuery, decodeCatalog
catalog-api.js         createCatalogApi
catalog-controller.js createCatalogController
catalog-view.js       createCatalogView
catalog-fixture.js    createFixtureTransport
catalog-page.js       điểm lắp ghép và event binding
```

Đây là sơ đồ tổ chức để đọc, không phải yêu cầu tạo thêm các tệp khi thử bài. Nếu tách thành ES module thật, cần cấu hình cách phục vụ và import phù hợp, rồi kiểm thử lại trang. Không hứa mọi trình duyệt sẽ tải module từ tệp cục bộ giống hệt script inline.

Trước một tích hợp dịch vụ được phê duyệt riêng, cần định nghĩa thêm hợp đồng endpoint, xác thực, quyền chia sẻ phản hồi, timeout, đọc body có giới hạn, cache, retry, quan sát lỗi và cách xử lý thay đổi schema. Việc có chỗ tiêm transport **không** làm các quyết định đó tự xuất hiện.

Không mặc định tiêm `globalThis.fetch` vào demo rồi cho rằng đã có adapter sản xuất. Transport fixture của bài có phạm vi URL cố định, chỉ GET và không dùng dữ liệu cá nhân. Mỗi thay đổi từ mô hình sang hệ thống thật cần đánh giá và kiểm thử tương ứng.

### Một abstraction tốt cần ngăn được điều gì?

Hãy thử thay view dạng danh sách bằng bảng. Nếu phải sửa `decodeCatalog`, ranh giới có thể đang rò cách trình bày vào dữ liệu.

Hãy thử đổi trường thô `course_name`. Nếu controller phải sửa, nó có thể đang biết schema đường truyền nhiều hơn cần thiết.

Hãy thử chạy controller với API giả. Nếu vẫn cần `document`, có thể event binding hoặc render đang bị giấu trong controller.

Ngược lại, đừng tạo interface chung cho mười dịch vụ chưa tồn tại. Đối với trang nhỏ, một factory nhận transport và ba hàm có trách nhiệm rõ thường đủ để bắt đầu.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Adapter tự tắt nút và hiện thông báo | Nó biết selector/trang cụ thể; trang dùng lại phải có cùng DOM | Chuyển lựa chọn loading/error sang controller và câu chữ sang view; adapter chỉ trả dữ liệu/lỗi |
| Controller nhận nguyên Response | Nó phải biết status, media type, body và schema; đổi API kéo theo state machine | Adapter đọc body đúng một lần rồi trả giá trị miền đã kiểm tra |
| Đổi tên hàm thành CatalogService nhưng vẫn tạo li trong đó | Tên lớp che sự phụ thuộc chéo chứ không tạo ranh giới | Liệt kê những thứ hàm đọc/sửa; tách việc tạo node khỏi transport và parser |
| Fixture luôn trả thẳng mảng | Kiểm thử không đi qua Response, HTTP hay parser | Trả Response mới mỗi lượt và giữ ca bad-transport để thử đúng hợp đồng |
| Catch mọi lỗi rồi trả [] | Lỗi HTTP giống danh mục không có phần tử; UI đưa kết luận sai | Giữ loại lỗi tới controller; chỉ kết quả thành công với items rỗng mới là empty |
| Chỉ abort mà không kiểm tra job hiện tại | Phụ thuộc có thể không hợp tác hủy; kết quả cũ vẫn có thể về sau | Giữ token current, so trước publish; đồng thời truyền signal để hỗ trợ dọn tài nguyên |
| Bọc render trong catch dữ liệu | Lỗi node/DOM bị gán nhãn lỗi mạng hoặc HTTP | Giới hạn try/catch quanh api.list; đặt ranh giới xử lý UI riêng ngoài đó |
| Hiện nguyên lỗi nội bộ | Message/stack/body không phải nội dung đã chọn cho người dùng | View dùng bảng theo kind; chỉ hiện status có chủ đích, không chuyển nguyên lỗi qua UI |

## Bài thực hành

Mỗi bài bắt đầu từ một bản sao HTML gốc, không cộng dồn thay đổi và không thêm kết nối mạng.

### Bài 1. Đổi từ danh sách sang thẻ thông tin

Giữ nguyên API và controller. Chỉ sửa view để mỗi khóa học có tiêu đề và một dòng “Thời lượng: N phút”. Với từ khóa Fetch, kết quả phải có tên Fetch nhập môn và 50 phút.

Viết ra hai hàm không được sửa. Giải thích vì sao adapter không nên nối sẵn chữ “Thời lượng”.

### Bài 2. Thêm một trường thô không dùng đến

Trong bản sao của fixture thành công, thêm `internal_tag: "demo-only"` vào từng dòng thô. Không thêm trường này vào hợp đồng `Course`.

Kiểm tra adapter vẫn thành công và object trả ra không có `internal_tag`. Lớp nào đang quyết định dữ liệu được phép vượt qua ranh giới?

### Bài 3. Cấm ID trùng

Thay danh sách thành công của bản sao bằng hai dòng có `course_id: "c1"`, tên khác nhau nhưng thời lượng hợp lệ. Giữ media type JSON và status 200.

Dự đoán `kind`, phase cuối và số node khóa học. Viết một kiểm tra gọi adapter trực tiếp, không dựa vào ảnh chụp UI.

### Bài 4. Hủy trong khi API giả chưa hoàn tất

Dùng mẫu deferred ở mục 7.2. Gọi `load`, gọi `cancel`, rồi mới resolve Promise cũ bằng một kết quả hợp lệ.

Đối chiếu ba điều kiện: signal cũ đã aborted; phase vẫn là cancelled; không có snapshot ready nào được xuất bản sau cancel.

### Bài 5. Lỗi view không được hóa thành HTTP

Tạo controller với API giả thành công. Hàm render chỉ ném lỗi khi nhận phase ready, còn idle/loading hoạt động bình thường.

Gọi `load` trong `try/catch` của kiểm thử. Nó phải reject lỗi render đó, không xuất bản state error với kind http hoặc transport. Bài này kiểm tra phạm vi bắt lỗi, không kiểm thử giao diện người dùng thật.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở lời giải cho 5 bài thực hành</summary>

### Bài 1. Giữ hợp đồng, chỉ đổi cách tạo node

Giữ nguyên `createCatalogApi` và `createCatalogController`. Trong `createCatalogView`, thay riêng khối `if (state.phase === "ready")` bằng đoạn dưới; phần xóa danh sách và thông báo phía trước giữ nguyên. Đây là một `ul`, nên thẻ thông tin vẫn đặt trong `li`, không đổi con trực tiếp thành `div`.

```js
if (state.phase === "ready") {
  const fragment = document.createDocumentFragment();
  for (const course of state.items) {
    const item = document.createElement("li");
    const title = document.createElement("h3");
    const duration = document.createElement("p");
    title.textContent = course.title;
    duration.textContent = "Thời lượng: " + course.minutes + " phút";
    item.append(title, duration);
    fragment.append(item);
  }
  list.append(fragment);
}
```

Với Fetch phải có một `li`, `h3` là “Fetch nhập môn” và `p` là “Thời lượng: 50 phút”. Dữ liệu miền giữ `minutes: 50` dạng số; tiền tố tiếng Việt là quyết định trình bày, không phải hợp đồng API.

### Bài 2. Chứng minh phép chiếu dữ liệu

Đoạn kiểm tra sau đặt sau các khai báo lõi trong cùng script của bản sao; gọi `checkExtraField()` và chờ kết quả. Dùng transport riêng để bài không phụ thuộc lựa chọn tình huống trên UI. Không gán thêm thuộc tính vào `RAW_COURSES` vốn đã đóng băng.

```js
async function checkExtraField() {
  const api = createCatalogApi({
    transport: async () => new Response(JSON.stringify({
      data: RAW_COURSES.map(row => ({
        ...row, internal_tag: "demo-only"
      }))
    }), { status: 200, headers: { "Content-Type": "application/json" } })
  });
  const result = await api.list("");
  if (result.items.length !== 3 ||
      result.items.some(item => "internal_tag" in item) ||
      result.items[0].title !== "DOM căn bản") {
    throw new Error("Extra-field projection failed");
  }
  return { passed: true, count: result.items.length };
}
```

`decodeCatalog` quyết định trường nào vượt qua ranh giới bằng cách tạo object mới chỉ với `id`, `title`, `minutes`. Trường thừa được bỏ theo hợp đồng của bài, không làm lỗi và không tự lan vào view.

### Bài 3. ID trùng là lỗi schema, không phải empty

Đặt kiểm tra này trong cùng scope với các hàm lõi. Không sửa HTTP hoặc parser: dữ kiện hợp lệ ở hai lớp đó nhưng vi phạm tính duy nhất của ID.

```js
async function checkDuplicateId() {
  const api = createCatalogApi({
    transport: async () => new Response(JSON.stringify({
      data: [
        { course_id: "c1", course_name: "DOM căn bản", duration_minutes: 35 },
        { course_id: "c1", course_name: "Fetch nhập môn", duration_minutes: 50 }
      ]
    }), { status: 200, headers: { "Content-Type": "application/json" } })
  });
  let error = null;
  try { await api.list(""); } catch (caught) { error = caught; }
  if (!(error instanceof CatalogError) || error.kind !== "schema") {
    throw new Error("Duplicate IDs were not rejected");
  }
  const states = [];
  const subject = createCatalogController({
    api, render(state) { states.push(state); }
  });
  const outcome = await subject.load("");
  const state = subject.getState();
  if (outcome.outcome !== "error" || state.phase !== "error" ||
      state.error.kind !== "schema" || state.items.length !== 0) {
    throw new Error("Controller did not preserve schema failure");
  }
  subject.dispose();
  return { passed: true, phases: states.map(state => state.phase) };
}
```

Chuỗi phase là `idle`, `loading`, `error`; view gốc xóa danh sách trước khi hiển thị lỗi nên có 0 node khóa học. Hàm trên xác nhận adapter/controller, chưa xác nhận DOM; muốn xác nhận node, cấp snapshot cuối cho view và kiểm tra riêng.

### Bài 4. Hủy quyền trước khi kết quả cũ về

Promise dưới được giải quyết thủ công và cố ý bỏ qua signal. Không cần timer hoặc dịch vụ chậm. Chạy `checkCancelOwnership()` trong cùng scope.

```js
async function checkCancelOwnership() {
  let resolveOld;
  let oldSignal;
  const pending = new Promise(resolve => { resolveOld = resolve; });
  const states = [];
  const subject = createCatalogController({
    api: {
      list(query, { signal }) {
        oldSignal = signal;
        return pending;
      }
    },
    render(state) { states.push(state); }
  });
  const task = subject.load("DOM");
  subject.cancel();
  const before = states.length;
  if (!oldSignal.aborted || subject.getState().phase !== "cancelled") {
    throw new Error("Cancel did not release ownership");
  }
  resolveOld(Object.freeze({
    query: "DOM",
    items: Object.freeze([
      Object.freeze({ id: "c1", title: "DOM căn bản", minutes: 35 })
    ])
  }));
  const result = await task;
  if (result.outcome !== "ignored" || states.length !== before ||
      subject.getState().phase !== "cancelled" ||
      states.some(state => state.phase === "ready")) {
    throw new Error("Old result changed cancelled state");
  }
  subject.dispose();
  return { passed: true };
}
```

`cancel` đặt `current = null` trước khi abort và publish `cancelled`; vì thế kết quả cũ không còn quyền gọi view. Kiểm tra này chứng minh chính sách xuất bản, không chứng minh tác vụ nền đã bị dừng.

### Bài 5. Giữ nguyên lỗi render ở ranh giới UI

API giả trả đúng hợp đồng. Hàm render chỉ ném ở `ready` để constructor `idle` và lần `loading` vẫn chạy. Chạy `checkRenderBoundary()` trong cùng scope.

```js
async function checkRenderBoundary() {
  const renderFault = new Error("Controlled view fault");
  const states = [];
  const subject = createCatalogController({
    api: {
      async list(query) {
        return Object.freeze({
          query,
          items: Object.freeze([
            Object.freeze({ id: "c3", title: "Fetch nhập môn", minutes: 50 })
          ])
        });
      }
    },
    render(state) {
      states.push(state);
      if (state.phase === "ready") throw renderFault;
    }
  });
  let caught = null;
  try { await subject.load("Fetch"); } catch (error) { caught = error; }
  if (caught !== renderFault || states.some(state => state.phase === "error")) {
    throw new Error("View fault was hidden as data failure");
  }
  subject.dispose();
  return { passed: true, phases: states.map(state => state.phase) };
}
```

Vì `publish` thành công nằm ngoài catch API, `load` reject đúng object lỗi render, không tạo `CatalogError`. State nội bộ có thể đã là `ready` trước khi render ném; không coi DOM đã cập nhật thành công chỉ vì `getState()` có giá trị đó. Ranh giới UI cuối của trang mới chịu trách nhiệm báo sự cố và ngừng controller.

</details>

## Câu hỏi tự kiểm tra

1. Một tệp chứa cả adapter, controller và view có nhất thiết vi phạm tách lớp không? Dùng dấu hiệu nào để đánh giá?
2. Vì sao `Response.ok === true` chưa cho controller biết đã có một danh mục hợp lệ?
3. Controller được phép tin gì ở `api.list`, và tại sao không kiểm tra lại tên trường JSON trong controller?
4. Một lỗi lạ không thuộc `CatalogError` được trình bày thế nào? Vì sao không đưa nguyên message/stack tới người dùng?
5. Lượt cũ đã mất quyền xuất bản có đồng nghĩa mọi công việc của nó đã dừng không? Điều gì trong bài chưa được cung cấp?
6. Gán đúng `role="status"` và `aria-busy` trong DOM shim đã chứng minh trải nghiệm công nghệ hỗ trợ chưa? Còn cần lớp kiểm tra nào?

<details>
<summary>Mở đáp án 6 câu tự kiểm tra</summary>

1. Không. Đánh giá giá trị đi qua ranh giới và những phụ thuộc mỗi phần đọc/sửa: adapter không biết DOM, controller không biết schema/Response, view không gọi transport. Số tệp không tự chứng minh điều đó.
2. `ok` chỉ phân loại mã 200–299; hợp đồng bài còn chọn riêng status 200, media type, text, JSON và schema. Adapter phải hoàn tất các bước đó rồi mới trả `Course[]`.
3. Nó tin Promise trả `{ query, items }` đã chuẩn hóa hoặc reject theo hợp đồng. Kiểm tra lại `course_name` trong controller làm lộ giao thức; thay vào đó kiểm thử adapter và test double đúng hợp đồng.
4. `presentError` tạo nhãn `unexpected` với status null; view chọn câu thông báo đã kiểm soát. Message/stack/body là dữ liệu chẩn đoán có phạm vi riêng, không mặc nhiên là nội dung UI.
5. Không. Token chỉ quyết định quyền commit; signal giúp phụ thuộc hợp tác dọn việc. Lab có fixture hữu hạn nhưng chưa có timeout hoặc cơ chế buộc một Promise tùy ý chấm dứt.
6. Chưa. Shim chỉ xác nhận phương thức/thuộc tính nó triển khai; cần hành trình thật trên trình duyệt mục tiêu, bàn phím và công nghệ hỗ trợ, ghi rõ môi trường và kết quả đã quan sát.

</details>

## Checklist trước khi xuất bản

- [ ] Adapter không truy cập `document`, selector, nút hoặc câu thông báo hiển thị.
- [ ] Controller nhận giá trị miền, không nhận Response và không tra tên trường JSON thô.
- [ ] View nhận snapshot và node, không tự gọi API hoặc đọc body.
- [ ] Điểm lắp ghép duy nhất chọn transport, tạo các phần và gắn sự kiện submit/cancel/change.
- [ ] Giữ đúng chín fixture cố định, chỉ đọc, credentials omit, không có transport mạng.
- [ ] Đầu vào quá 40 code unit sau trim bị chặn trước transport; HTTP/format/parse/schema được phân loại riêng.
- [ ] Body chỉ có một chủ đọc; giới hạn 4096 code unit sau đọc không bị quảng cáo thành giới hạn byte streaming.
- [ ] Dữ liệu miền được tạo mới, chỉ chứa trường đã chọn; snapshot dùng trong bài không bị view sửa ngược.
- [ ] Ca empty hợp lệ khác error; mọi lần loading/error xóa kết quả cũ theo chính sách đã nêu.
- [ ] Thay lượt, cancel và dispose bỏ quyền xuất bản cũ; test double không hợp tác hủy vẫn không ghi đè.
- [ ] Lỗi render không bị đổi thành HTTP/transport; không hiện nguyên stack/body/lỗi lạ.
- [ ] Báo cáo tách rõ syntax, Node-native, DOM shim và native browser/keyboard/AT; lớp chưa thử ghi NOT_TESTED.

## Kết luận

Tách lớp truy cập API khỏi điều khiển giao diện không có nghĩa là tạo nhiều tầng trước khi hiểu trang. Hãy bắt đầu bằng các giá trị đi qua ranh giới:

- Adapter nhận ý định đọc, kiểm tra hợp đồng đường truyền và trả dữ liệu miền.
- Controller nhận ý định tương tác, giữ quyền sở hữu và xuất bản snapshot.
- View biến snapshot thành DOM.
- Điểm lắp ghép lựa chọn phụ thuộc và nối sự kiện.

Khi từng phần có thể được kiểm tra mà không phải dựng lại mọi phần khác, việc tách lớp đã mang lại một lợi ích cụ thể. Ranh giới chỉ có ích khi các giới hạn và điều kiện tin cậy của nó được nói rõ.

## Tài liệu tham khảo

- [WHATWG Fetch: Fetch methods](https://fetch.spec.whatwg.org/#fetch-method): ranh giới Request, Promise và phản hồi; không quy định kiến trúc adapter/controller của bài.
- [WHATWG Fetch: Body mixin](https://fetch.spec.whatwg.org/#body-mixin): cơ chế đọc body; bài dùng text rồi JSON.parse để đặt ranh giới lỗi rõ.
- [WHATWG DOM: AbortController và AbortSignal](https://dom.spec.whatwg.org/#aborting-ongoing-activities): tín hiệu hủy và lý do hủy.
- [WHATWG DOM: textContent](https://dom.spec.whatwg.org/#dom-node-textcontent): cập nhật nội dung dưới dạng văn bản.
- [WHATWG HTML: form submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission): nền tảng của biểu mẫu; bài lắng nghe submit thay vì chỉ một nút click.

- [W3C WAI: Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): phân biệt trạng thái có thể được công nghệ hỗ trợ nhận biết với việc đã kiểm thử trải nghiệm thông báo; tài liệu diễn giải không chứng nhận demo đạt tiêu chí.
