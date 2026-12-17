# Lưu cặp Request và Response bằng put, add và addAll

> **Trọng tâm bài học:** Chọn ai tạo Response, ai sở hữu body và đâu là điểm xác nhận một lần ghi cache. **Nguyên tắc cốt lõi:** Nhận được phản hồi, đọc hết body và hoàn tất thay đổi cache là ba bằng chứng khác nhau; một nhóm thao tác phải có hợp đồng lỗi rõ trước khi giao diện báo sẵn sàng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn `put`, `add` hoặc `addAll` theo nguồn của Response và đơn vị hoàn tất cần có.
2. Giải thích vì sao một `Response` có status 404 có thể đi qua `put` nhưng không qua `add` theo cùng cách.
3. Phân biệt body chưa đọc, đã đọc, đang bị khóa và một nhánh clone được tạo đúng thời điểm.
4. Dự đoán nhóm cache được giữ nguyên hay thay đổi khi một phần tử trong `addAll` thất bại.
5. Viết thông điệp UI không đánh đồng kết quả nhận dữ liệu với kết quả lưu và không nhận nhầm kết quả của lượt cũ.
6. Kiểm thử hợp đồng cặp Request/Response bằng dữ liệu hữu hạn, đồng thời nêu chính xác phần chưa kiểm chứng trên Cache API thật.

## 1. Bài toán: hai tài nguyên công khai, một lời hứa trên giao diện

Một màn hình học tập muốn chuẩn bị hai đoạn văn bản công khai để đọc lại: nhãn của chủ đề A và nhãn của chủ đề B. Người học bấm nút chuẩn bị. Chỉ khi cả hai cặp khóa–phản hồi được chốt, giao diện mới được nói nhóm mới đã sẵn sàng trong phạm vi lần thao tác đó.

Nghe có vẻ chỉ cần một vòng lặp. Nhưng ta phải trả lời ít nhất bốn câu hỏi:

- Đầu vào là địa chỉ cần lấy hay đã có một Response do ứng dụng dựng?
- Nếu nhận được status không thành công, đó có phải dữ liệu muốn lưu không?
- Nếu UI cũng cần đọc body, nhánh nào được trao cho thao tác ghi?
- Nếu mục đầu tốt còn mục sau lỗi, sản phẩm chấp nhận có một phần nhóm mới không?

Bài này dùng một phòng thí nghiệm hoàn toàn trong RAM để quan sát các câu hỏi ấy. Không có lời gọi `fetch`, `caches`, `localStorage`, IndexedDB hay service worker. Các URL kết thúc bằng `.invalid` chỉ làm nhãn định danh cho dữ liệu tổng hợp. Tạo `Request` không gửi chúng lên mạng.

Ta giữ một bản cũ `A cũ` và một mục `Giữ nguyên` trong lab. Sau mỗi ca, quan sát bản chụp trước và sau. Việc bảo toàn mục không liên quan quan trọng ngang việc thêm được mục mới. Không có nút xóa cache thật hoặc thao tác trên dữ liệu của website đang dùng.

### 1.1. Ba câu thông báo không thể thay cho nhau

| Bằng chứng đã có | Câu nói phù hợp trong lab | Câu không được suy ra |
| --- | --- | --- |
| Transport giả đã tạo Response | Đã nhận phản hồi từ fixture | Đã ghi vào cache |
| Body đã đọc hết | Đã có byte để dựng ứng viên | Đã chốt nhóm thay đổi |
| Hàm ghi lab fulfill | Đã chốt trong Map của lần lab này | Đã bền vững trên đĩa, dùng được sau khởi động lại |
| Hàm ghi lab reject | Lần này chưa chốt nhóm mới | Mọi việc ở trước đều chưa từng xảy ra |

Đặc biệt, reject không hoàn tác việc body đã bị tiêu thụ. Nó cũng không biến một thao tác lấy dữ liệu bên ngoài thành chưa từng được thực hiện. Lab không có tác động ngoài, nhưng vẫn giữ dấu vết số lần transport được gọi để người học không nhập hai loại kết quả đó làm một.

## 2. Bản đồ ngắn của ba phương thức thật

`put(request, response)` nhận sẵn một Response; nó không tự lấy tài nguyên. `add(request)` gộp việc lấy một tài nguyên và lưu. `addAll(requests)` làm điều tương tự cho một nhóm. Cả ba trả Promise fulfill bằng `undefined`, không trả bản Response để UI đọc. Các ghi cùng khóa có thể thay mục đã có. [MDN: put](https://developer.mozilla.org/en-US/docs/Web/API/Cache/put), [MDN: add](https://developer.mozilla.org/en-US/docs/Web/API/Cache/add), [MDN: addAll](https://developer.mozilla.org/en-US/docs/Web/API/Cache/addAll).

### 2.1. Chọn từ câu hỏi “Response đến từ đâu?”

| Tình huống | Điểm bắt đầu để cân nhắc | Phần ứng dụng còn phải quyết định |
| --- | --- | --- |
| Đã có Response tổng hợp hợp lệ | `put` | Có được phép lưu nội dung này, status này không? |
| Cần lấy đúng một tài nguyên công khai | `add` | Một mục có phải đơn vị sẵn sàng của tính năng không? |
| Cần một nhóm tài nguyên cùng được thêm | `addAll` | Nhóm có bắt buộc đầy đủ không; khi lỗi dùng bản cũ hay báo chưa sẵn sàng? |
| Cần phân loại hoặc biến đổi phản hồi trước lưu | Tự tổ chức luồng rồi dùng `put` | Ai kiểm chính sách, ai đọc nhánh nào, lỗi được báo ở đâu? |

Bảng chỉ là cây lựa chọn. Nó không cấp quyền lưu dữ liệu cá nhân và không chứng minh tính mới. Trong ví dụ này mọi nội dung đều tổng hợp, công khai, ngắn và không gắn tài khoản. Khi dữ liệu không thật sự cần lưu, lựa chọn tốt nhất có thể là không ghi gì.

### 2.2. Không rút gọn điều kiện thành “mọi Response đều ghi được”

Ở hợp đồng chuẩn đã đối chiếu, khóa ghi cần là GET dùng HTTP(S); `put` từ chối status 206, `Vary: *`, body đã disturbed hoặc locked. Nhánh `addAll` còn yêu cầu kết quả lấy là thành công phù hợp; nhóm ghi được xử lý bằng batch. Một lỗi trong batch không phải giấy phép giữ một phần nhóm mới. Đây là tóm lược, không phải bản sao đầy đủ thuật toán hay bảo đảm hỗ trợ từng phiên bản trình duyệt. [Service Workers: addAll](https://w3c.github.io/ServiceWorker/#cache-addAll), [put](https://w3c.github.io/ServiceWorker/#cache-put), [batch](https://w3c.github.io/ServiceWorker/#batch-cache-operations).

Vì vậy, `response.ok` là dữ kiện hữu ích nhưng chưa đủ. Nó biểu diễn khoảng status 200–299. Ca 206 vẫn có `ok === true` mà không phù hợp cho thao tác ghi này. Ngược lại, việc `put` không bắt buộc mọi status phải là 2xx không đồng nghĩa tính năng nên lưu 404 như một tài liệu tốt. [MDN: Response.ok](https://developer.mozilla.org/en-US/docs/Web/API/Response/ok).

Bài không dựng opaque response, không thử CORS và không đưa ra cách lách chính sách truy cập. Lab chỉ nhận Response tổng hợp có thể kiểm tra nội dung. Nếu ứng dụng có yêu cầu khác, phải kiểm riêng hợp đồng chuẩn, chính sách sản phẩm và môi trường triển khai, không mở rộng kết luận từ lab.

### 2.3. Một nhóm không có nghĩa là một giao dịch của cả ứng dụng

Giả sử ứng dụng vừa đổi nhãn RAM, vừa gọi một dịch vụ, rồi gọi `addAll`. Nếu nhóm cache thất bại, hai hành động trước không tự quay ngược. Ngay cả với hai lần `put` riêng, một Promise gộp của JavaScript cũng không biến chúng thành một batch duy nhất.

Trong thiết kế bài này, “nguyên khối” chỉ nói về việc hoán đổi Map từ bản đã chốt sang Map ứng viên ở một hàm lab. Không có cơ sở dữ liệu, I/O, HTTP hay độ bền sau crash để kết luận thêm. Khi đọc code, hãy chỉ vào phép gán làm điểm chốt, thay vì dựa vào tên hàm nghe giống transaction.

## 3. Body là tài nguyên có vòng đời

Một Response không chỉ gồm `status` và `headers`; nó có thể mang body dạng stream. `text()`, `json()` hay `arrayBuffer()` là các phép tiêu thụ, không phải các getter thuần túy có thể gọi lặp tùy ý. Fetch phân biệt body bị disturbed với body đang locked; hai trạng thái đều có thể khiến thao tác cần đọc body không thực hiện được. `bodyUsed` không phải phép kiểm duy nhất cho mọi tình huống. [Fetch: Body mixin](https://fetch.spec.whatwg.org/#body-mixin).

### 3.1. Bài toán hai người đọc

Ta muốn lưu một phản hồi và đồng thời hiện bản xem trước. Kế hoạch đúng phải được lập trước khi giao body cho một phía:

1. Tạo Response tổng hợp mới.
2. Tạo đúng một nhánh clone khi body còn dùng được.
3. Trao bản ban đầu cho hàm ghi và nhánh clone cho việc xem trước.
4. Quan sát kết quả của cả hai, không dùng việc xem được nội dung để kết luận đã lưu.

`clone()` giúp có hai nhánh nhưng không biến stream thành nguồn vô hạn miễn phí. Chênh lệch tốc độ tiêu thụ có thể làm tích lũy dữ liệu ở nhánh chậm. Do đó các ví dụ chỉ dùng vài byte tự sinh; bài không đề nghị clone tài nguyên lớn để thử hiệu năng. [MDN: Response.clone](https://developer.mozilla.org/en-US/docs/Web/API/Response/clone).

### 3.2. Ba ảnh chụp của cùng một ý định

| Ảnh chụp | Điều cần hỏi | Cách tạo ca nhỏ |
| --- | --- | --- |
| Chưa tiêu thụ | Còn đọc được không? | `new Response("A mới")` |
| Đã đọc | Có đang tái sử dụng sai body không? | Đọc `text()` rồi mới gọi `put` lab |
| Đang khóa nhưng chưa đọc | `bodyUsed` có đang che một giới hạn khác? | Lấy reader, quan sát cờ rồi release trong bài tập |

Không được kiểm `bodyUsed` một lần rồi coi đó là quyền dành riêng body mãi mãi. Trong hợp đồng lab, một lời gọi ghi đang chạy được giữ độc quyền ở tầng store. Nó không phải khóa browser, không ngăn bên ngoài đọc Response họ đang giữ. Lỗi đọc body vẫn phải đi qua nhánh thất bại.

### 3.3. Khi đọc thất bại, điều gì còn nguyên?

Lab dựng một Response có stream lỗi ngay từ đầu. Khi `arrayBuffer()` reject, chưa có ứng viên hoàn chỉnh và Map chưa đổi. Bản cũ vẫn đọc được qua API lab. Đây là bất biến dữ liệu của mô hình.

Nhưng body đầu vào đã ở tình trạng lỗi, không thể “thử lại cùng object” như một Response mới. Lần thử lại trong bài phải lấy một fixture mới. Kết quả giữ Map cũ không hứa phục hồi stream cũ, cũng không hứa hủy được công việc ngoài trang, vì không có công việc đó trong demo.

## 4. Hợp đồng của phòng thí nghiệm

### 4.1. Dữ liệu và giới hạn cố định

Phòng thí nghiệm có origin nhãn `https://cache.example.invalid`, không có tài nguyên thật. Chỉ tám pathname được nhận. Hai nhãn `a.txt` và `b.txt` có thêm biến thể query `?edition=2` để phân biệt query với fragment; mọi query khác bị từ chối theo chính sách riêng của lab.

- Tối đa ba input trong một batch.
- Mỗi body cố định nhỏ, không quá 128 byte sau khi đọc.
- Tối đa tám entry trong Map.
- `keep.txt` là mục tổng hợp chỉ đọc trong lab; mọi đường ghi vào khóa này bị chặn để dữ liệu không liên quan được giữ nguyên.
- Không hỗ trợ matching theo Vary, không có các tùy chọn ignore, không có redirect hoặc opaque.
- Một writer lab mỗi lần; lần ghi chồng bị từ chối rõ, không xếp hàng ngầm.

Giới hạn byte sau khi đọc **không phải** cơ chế bảo vệ bộ nhớ cho stream tùy ý. Demo chỉ nhận Response do những fixture hữu hạn của bài dựng. Không nhận tệp, dữ liệu người dùng hoặc Response từ mạng. Không biến lab thành adapter native hoặc cho nhập nội dung tùy ý để “thử giới hạn”.

### 4.2. Các chính sách chủ động hẹp hơn nền tảng

Một mô hình học tập cần ít trạng thái đủ để giải thích, không cần giả làm trình duyệt thu nhỏ:

| Quy tắc trong lab | Lý do trong bài | Không được suy ra |
| --- | --- | --- |
| URL nằm trong danh sách cố định | Không có nguồn bên ngoài hoặc input vô hạn | Cache API chỉ nhận các pathname này |
| Mọi Vary khác rỗng bị chặn | Không triển khai matching theo header | Nền tảng cấm mọi Vary |
| Duplicate bị bắt trước transport | Quan sát lỗi nhóm mà không thêm trạng thái | Native bắt duplicate ở đúng thời điểm này |
| Một writer | Dễ xác định điểm chốt của lần đang xem | Cache thật tự trả mã BUSY_LAB |
| Transport tuần tự và đọc arrayBuffer | Quan sát ứng viên từng mục dễ tái lập | Native có cùng lịch lấy, thời điểm bodyUsed/locked hoặc cách giữ byte |
| `match` lab đồng bộ, `snapshot` là chẩn đoán | Đọc Map riêng để làm bài tập | Chữ ký đồng bộ này cũng áp dụng cho Cache.match thật |
| Body chuyển thành mảng byte RAM | Có snapshot độc lập và kết quả tái lập | Engine cache dùng đúng cấu trúc này |
| Mã WRITE_LAB được phát theo cờ | Kiểm nhánh không chốt, không tạo tải | Đã đo hoặc làm đầy quota thật |

Đây là những phần người học phải đọc trước code. Việc dùng tên `put`, `add`, `addAll` trong một port mô phỏng không biến các method ấy thành phép thử conformance cho native Cache.

### 4.3. Sơ đồ vòng đời của một lần ghi

```mermaid
flowchart TD
  A[Chọn một ca cố định] --> B[Tạo world RAM mới]
  B --> C{Đã có Response?}
  C -- Có --> D[put: không gọi transport]
  C -- Chưa --> E[add hoặc addAll]
  E --> F[Chụp Request hợp lệ]
  F --> G[Transport giả tạo Response]
  G --> H[Kiểm status và chính sách]
  D --> I[Kiểm body và điều kiện ghi]
  H --> I
  I --> J[Đọc byte thành ứng viên]
  J --> K{Mọi mục hợp lệ và ghi được?}
  K -- Có --> L[Đổi Map và tăng revision]
  K -- Không --> M[Giữ nguyên Map cũ]
  L --> N[Report thành công trong RAM]
  M --> O[Report lỗi có mã]
  N --> P{Còn đúng lượt UI?}
  O --> P
  P -- Có --> Q[Render snapshot]
  P -- Không --> R[Bỏ cập nhật view cũ]
```

## 5. Ví dụ hoàn chỉnh: cửa sổ quan sát một nhóm ghi

Lưu toàn bộ HTML dưới đây thành một tài liệu học tập riêng nếu muốn tự chạy UI. Không dán vào DevTools của trang đang chứa dữ liệu thật. Trang không tham chiếu thư viện, font hay tài nguyên ngoài. URL trong Request chỉ là nhãn; transport không có primitive mạng.

Chọn **Batch thành công**, bấm **Chạy ca**: `a.txt` đổi từ `A cũ` thành `A mới`, có thêm `b.txt`, còn `keep.txt` giữ nguyên. Sau đó chọn **Batch có 404**: cả snapshot của world mới phải bằng bản trước, dù transport đã được gọi hai lần. Mỗi ca bắt đầu độc lập, không thừa hưởng ca trước.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Cặp Request và Response: lab trong RAM</title>
<style>
  body { font: 1rem/1.55 system-ui; max-width: 74rem; margin: 2rem auto; padding: 0 1rem; }
  label, button, select { font: inherit; }
  button, select { padding: .45rem; margin: .25rem; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #eef3f7; padding: 1rem; }
  .notice { padding: 1rem; border: 2px solid #245572; }
  .columns { display: grid; grid-template-columns: repeat(auto-fit,minmax(18rem,1fr)); gap: 1rem; }
  :focus-visible { outline: 3px solid #8b3a00; outline-offset: 3px; }
</style>
<h1>Cặp Request và Response</h1>
<p class="notice">Mô phỏng trong RAM. Không Cache API native, không mạng, không dữ liệu cá nhân.</p>
<label for="scenario">Ca độc lập</label>
<select id="scenario"></select>
<button id="run" type="button">Chạy ca</button>
<button id="reset" type="button">Bỏ view hiện tại</button>
<button id="test" type="button">Chạy test công bố</button>
<p id="status" role="status" aria-live="polite">Chưa chạy.</p>
<div class="columns">
  <section><h2>Trước</h2><pre id="before">Chưa có report</pre></section>
  <section><h2>Sau</h2><pre id="after">Chưa có report</pre></section>
</div>
<h2>Bằng chứng của lần chạy</h2>
<pre id="evidence">Chưa có report</pre>
<script>
(() => {
  "use strict";
  const missing = ["URL", "Request", "Response", "ReadableStream", "TextEncoder", "TextDecoder"]
    .filter(name => typeof globalThis[name] !== "function");
  if (missing.length) {
    globalThis.cachePairsLesson = Object.freeze({ supported: false, missing });
    return;
  }
  const BASE = "https://cache.example.invalid";
  const PATHS = Object.freeze([
    "/a.txt", "/b.txt", "/keep.txt", "/missing.txt",
    "/partial.txt", "/vary.txt", "/broken.txt", "/empty.txt"
  ]);
  const CASES = Object.freeze([
    ["put404", "put nhận Response 404"],
    ["add404", "add gặp 404"],
    ["batchOK", "Batch thành công"],
    ["batchBad", "Batch có 404"],
    ["duplicate", "Hai input cùng khóa"],
    ["partial", "206 dù ok là true"],
    ["vary", "Vary có dấu sao"],
    ["used", "Body đã đọc"],
    ["cloned", "Chia nhánh trước khi ghi"],
    ["bodyError", "Body lỗi khi đọc"],
    ["writeError", "Ghi giả định thất bại"],
    ["empty", "Batch rỗng"]
  ].map(pair => Object.freeze(pair)));
  const encoder = new TextEncoder();
  const decoder = new TextDecoder();
  const error = (code, Type = Error) => Object.assign(new Type(code), { code });
  const label = input => new URL(input, BASE).pathname;

  function keyOf(input) {
    const request = input instanceof Request
      ? new Request(input)
      : new Request(new URL(input, BASE), { credentials: "omit" });
    const url = new URL(request.url);
    if (request.method !== "GET") throw error("METHOD", TypeError);
    if (!/^https?:$/.test(url.protocol)) throw error("SCHEME", TypeError);
    if (url.origin !== BASE || !PATHS.includes(url.pathname)) {
      throw error("OUTSIDE_LAB", TypeError);
    }
    if (url.search && !(url.search === "?edition=2" && ["/a.txt", "/b.txt"].includes(url.pathname))) {
      throw error("QUERY_LAB", TypeError);
    }
    url.hash = "";
    return Object.freeze({ request, key: url.href });
  }

  function responseFor(path) {
    if (path === "/broken.txt") {
      return new Response(new ReadableStream({
        start(controller) { controller.error(error("BODY_LAB")); }
      }));
    }
    if (path === "/empty.txt") return new Response(null, { status: 204 });
    if (path === "/missing.txt") return new Response("Không có", { status: 404 });
    if (path === "/partial.txt") return new Response("Một phần", { status: 206 });
    if (path === "/vary.txt") return new Response("Không lưu", { headers: { Vary: "*" } });
    return new Response(path === "/a.txt" ? "A mới" : "B mới", {
      headers: { "Content-Type": "text/plain;charset=utf-8" }
    });
  }

  function createWorld(options = {}) {
    if (typeof options !== "object" || options === null) throw error("OPTIONS_LAB");
    const calls = [];
    const events = [];
    const failWrite = options.failWrite === true;
    const seed = (path, text) => Object.freeze({
      key: BASE + path, status: 200, statusText: "", bodyNull: false,
      headers: Object.freeze([["content-type", "text/plain;charset=utf-8"]].map(Object.freeze)),
      bytes: Object.freeze(Array.from(encoder.encode(text)))
    });
    let rows = new Map([
      [BASE + "/a.txt", seed("/a.txt", "A cũ")],
      [BASE + "/keep.txt", seed("/keep.txt", "Giữ nguyên")]
    ]);
    let revision = 0;
    let busy = false;
    const take = async request => {
      const { key } = keyOf(request);
      calls.push(key);
      events.push("take:" + label(key));
      return responseFor(new URL(key).pathname);
    };
    const transport = options.transport === undefined ? take : options.transport;
    if (typeof transport !== "function") throw error("TRANSPORT_LAB");

    async function stage(requestInfo, response, requireOK) {
      if (new URL(requestInfo.key).pathname === "/keep.txt") throw error("UNOWNED_LAB");
      if (!(response instanceof Response)) throw error("RESPONSE", TypeError);
      if (response.status === 206) throw error("PARTIAL", TypeError);
      if (requireOK && !response.ok) throw error("NON_OK", TypeError);
      const vary = response.headers.get("vary");
      if (vary && vary.split(",").some(value => value.trim() === "*")) {
        throw error("VARY_STAR", TypeError);
      }
      if (vary) throw error("VARY_UNSUPPORTED_LAB", TypeError);
      if (response.type !== "default") throw error("RESPONSE_TYPE_LAB", TypeError);
      if (response.bodyUsed || (response.body !== null && response.body.locked)) {
        throw error("BODY_UNAVAILABLE", TypeError);
      }
      const bodyNull = response.body === null;
      const buffer = await response.arrayBuffer();
      const bytes = new Uint8Array(buffer);
      if (bytes.length > 128) throw error("BODY_SIZE_LAB", RangeError);
      events.push("staged:" + label(requestInfo.key));
      return Object.freeze({
        key: requestInfo.key, status: response.status, statusText: response.statusText, bodyNull,
        headers: Object.freeze(Array.from(response.headers, pair => Object.freeze(pair))),
        bytes: Object.freeze(Array.from(bytes))
      });
    }

    async function write(build) {
      if (busy) throw error("BUSY_LAB");
      busy = true;
      try {
        const staged = await build();
        if (staged.length === 0) {
          events.push("empty");
          return undefined;
        }
        const next = new Map(rows);
        for (const row of staged) next.set(row.key, row);
        if (next.size > 8) throw error("ENTRY_LIMIT_LAB", RangeError);
        if (failWrite) throw error("WRITE_LAB");
        rows = next;
        revision += 1;
        events.push("committed:" + revision);
        return undefined;
      } finally {
        busy = false;
      }
    }

    const store = Object.freeze({
      put(input, response) {
        return write(async () => {
          const info = keyOf(input);
          return [await stage(info, response, false)];
        });
      },
      add(input) { return store.addAll([input]); },
      addAll(inputs) {
        return write(async () => {
          if (!Array.isArray(inputs) || inputs.length > 3) throw error("BATCH_LAB", RangeError);
          const requests = inputs.map(keyOf);
          if (new Set(requests.map(info => info.key)).size !== requests.length) {
            throw error("DUPLICATE_LAB");
          }
          const staged = [];
          for (const info of requests) {
            const response = await transport(info.request);
            staged.push(await stage(info, response, true));
          }
          return staged;
        });
      },
      match(input) {
        const row = rows.get(keyOf(input).key);
        if (!row) return undefined;
        const body = row.bodyNull ? null : new Uint8Array(row.bytes);
        return new Response(body, { status: row.status, statusText: row.statusText, headers: row.headers });
      },
      snapshot() {
        return {
          revision, busy,
          rows: Array.from(rows.values(), row => ({
            key: row.key, status: row.status, bodyNull: row.bodyNull,
            text: decoder.decode(new Uint8Array(row.bytes)), bytes: row.bytes.length
          }))
        };
      }
    });
    return Object.freeze({ store, calls, events });
  }

  async function runScenario(id) {
    if (!CASES.some(pair => pair[0] === id)) throw error("SCENARIO_LAB");
    const world = createWorld({ failWrite: id === "writeError" });
    const before = world.store.snapshot();
    let source;
    let preview = null;
    let returnValue = "not-returned";
    let outcome = { ok: false, code: "NOT_RUN" };
    try {
      if (id === "put404") {
        source = new Response("Không có", { status: 404 });
        returnValue = await world.store.put("/missing.txt", source);
      } else if (id === "add404") {
        returnValue = await world.store.add("/missing.txt");
      } else if (id === "batchOK") {
        returnValue = await world.store.addAll(["/a.txt", "/b.txt"]);
      } else if (id === "batchBad") {
        returnValue = await world.store.addAll(["/a.txt", "/missing.txt"]);
      } else if (id === "duplicate") {
        returnValue = await world.store.addAll(["/a.txt", "/a.txt#phan-2"]);
      } else if (id === "partial") {
        returnValue = await world.store.add("/partial.txt");
      } else if (id === "vary") {
        source = responseFor("/vary.txt");
        returnValue = await world.store.put("/a.txt", source);
      } else if (id === "used") {
        source = new Response("Đã xem");
        preview = await source.text();
        returnValue = await world.store.put("/a.txt", source);
      } else if (id === "cloned") {
        source = new Response("Hai nhánh nhỏ");
        const forView = source.clone();
        const results = await Promise.allSettled([
          world.store.put("/a.txt", source), forView.text()
        ]);
        preview = results[1].status === "fulfilled" ? results[1].value : "Xem lỗi";
        if (results[0].status === "rejected") throw results[0].reason;
        returnValue = results[0].value;
      } else if (id === "bodyError") {
        source = responseFor("/broken.txt");
        returnValue = await world.store.put("/a.txt", source);
      } else if (id === "writeError") {
        source = new Response("Ứng viên chưa chốt");
        returnValue = await world.store.put("/a.txt", source);
      } else {
        returnValue = await world.store.addAll([]);
      }
      outcome = { ok: true, code: id === "empty" ? "EMPTY_LAB" : "COMMITTED_LAB" };
    } catch (cause) {
      outcome = { ok: false, code: cause.code || cause.name || "UNKNOWN_LAB" };
    }
    return {
      id, outcome, before, after: world.store.snapshot(),
      calls: [...world.calls], events: [...world.events], preview,
      bodyUsed: source ? source.bodyUsed : null,
      returnKind: returnValue === undefined ? "undefined" : returnValue
    };
  }

  async function verifyPublished() {
    let assertions = 0;
    const check = (condition, message) => {
      assertions += 1;
      if (!condition) throw error("ASSERT:" + message);
    };
    const equal = (left, right) => JSON.stringify(left) === JSON.stringify(right);
    const row = (report, path) => report.after.rows.find(item => item.key === BASE + path);
    for (const [id] of CASES) {
      const report = await runScenario(id);
      check(report.after.busy === false, id + ":writer released");
      check(row(report, "/keep.txt").text === "Giữ nguyên", id + ":unrelated preserved");
      if (!["put404", "batchOK", "cloned"].includes(id)) {
        check(equal(report.before, report.after), id + ":old snapshot preserved");
      } else {
        check(report.after.revision === 1, id + ":one commit");
      }
      const success = ["put404", "batchOK", "cloned", "empty"].includes(id);
      check(report.outcome.ok === success, id + ":outcome");
      if (success) check(report.returnKind === "undefined", id + ":return type");
      if (id === "put404") {
        check(row(report, "/missing.txt").status === 404, "put keeps chosen status");
        check(report.calls.length === 0 && report.bodyUsed, "put uses supplied body");
      }
      if (id === "add404") check(report.outcome.code === "NON_OK", "add rejects404");
      if (id === "batchOK") {
        check(row(report, "/a.txt").text === "A mới", "replace existing");
        check(row(report, "/b.txt").text === "B mới", "insert new");
        check(report.calls.length === 2, "two fixture takes");
      }
      if (id === "batchBad") {
        check(report.outcome.code === "NON_OK", "batch failure code");
        check(report.calls.length === 2, "failed batch still took responses");
      }
      if (id === "duplicate") check(report.calls.length === 0, "lab early duplicate guard");
      if (id === "partial") check(report.outcome.code === "PARTIAL", "206 special case");
      if (id === "vary") check(report.outcome.code === "VARY_STAR", "vary rejection");
      if (id === "used") check(report.bodyUsed && report.outcome.code === "BODY_UNAVAILABLE", "used body");
      if (id === "cloned") {
        check(report.preview === "Hai nhánh nhỏ", "view branch");
        check(row(report, "/a.txt").text === report.preview, "stored branch");
      }
      if (id === "bodyError") check(report.outcome.code === "BODY_LAB", "body read error");
      if (id === "writeError") check(report.bodyUsed && report.outcome.code === "WRITE_LAB", "consume not commit");
      if (id === "empty") check(report.calls.length === 0, "empty no transport");
    }
    return { assertions, scenarios: CASES.length, nativeCacheCalls: 0, networkCalls: 0 };
  }

  function mount(document) {
    const names = ["scenario", "run", "reset", "test", "status", "before", "after", "evidence"];
    const nodes = Object.fromEntries(names.map(name => [name, document.getElementById(name)]));
    if (Object.values(nodes).some(node => !node)) throw error("VIEW_LAB");
    for (const [id, text] of CASES) {
      const option = document.createElement("option");
      option.value = id;
      option.textContent = text;
      nodes.scenario.append(option);
    }
    nodes.scenario.value = CASES[0][0];
    let generation = 0;
    let disposed = false;
    const handlers = [];
    const listen = (node, type, callback) => {
      node.addEventListener(type, callback);
      handlers.push(() => node.removeEventListener(type, callback));
    };
    const clear = () => {
      generation += 1;
      nodes.run.disabled = false;
      nodes.test.disabled = false;
      nodes.status.textContent = "Đã bỏ view. Không có cache thật để xóa.";
      for (const name of ["before", "after", "evidence"]) nodes[name].textContent = "Chưa có report";
    };
    const begin = () => {
      const token = ++generation;
      nodes.run.disabled = true;
      nodes.test.disabled = true;
      nodes.status.textContent = "Đang chạy trong RAM, chưa xác nhận kết quả.";
      return token;
    };
    const current = token => !disposed && token === generation;
    const finish = token => {
      if (current(token)) { nodes.run.disabled = false; nodes.test.disabled = false; }
    };
    listen(nodes.run, "click", async () => {
      const id = nodes.scenario.value;
      const token = begin();
      try {
        const report = await runScenario(id);
        if (!current(token)) return;
        nodes.before.textContent = JSON.stringify(report.before, null, 2);
        nodes.after.textContent = JSON.stringify(report.after, null, 2);
        nodes.evidence.textContent = JSON.stringify({
          outcome: report.outcome, calls: report.calls, events: report.events,
          preview: report.preview, bodyUsed: report.bodyUsed, returnKind: report.returnKind
        }, null, 2);
        nodes.status.textContent = report.outcome.ok
          ? report.outcome.code + ": chỉ xác nhận hợp đồng RAM của ca này."
          : report.outcome.code + ": không công bố nhóm mới đã chốt.";
      } catch (cause) {
        if (current(token)) nodes.status.textContent = "Lỗi chạy lab: " + (cause.code || cause.name);
      } finally { finish(token); }
    });
    listen(nodes.reset, "click", clear);
    listen(nodes.test, "click", async () => {
      const token = begin();
      try {
        const result = await verifyPublished();
        if (current(token)) {
          nodes.evidence.textContent = JSON.stringify(result, null, 2);
          nodes.status.textContent = "Test mô hình PASS; không phải test Cache API native.";
        }
      } catch (cause) {
        if (current(token)) nodes.status.textContent = "Test FAIL: " + (cause.code || cause.name);
      } finally { finish(token); }
    });
    return Object.freeze({
      dispose() {
        if (disposed) return;
        disposed = true;
        generation += 1;
        for (const remove of handlers) remove();
      }
    });
  }
  globalThis.cachePairsLesson = Object.freeze({
    supported: true, BASE, CASES, createWorld, runScenario, verifyPublished, mount
  });
})();
</script>
<script>
(() => {
  "use strict";
  const lesson = globalThis.cachePairsLesson;
  if (!lesson || !lesson.supported) {
    document.getElementById("status").textContent = "Thiếu API cho fixture; không chạy lab.";
    for (const id of ["run", "reset", "test"]) document.getElementById(id).disabled = true;
    return;
  }
  lesson.mount(document);
})();
</script>
</html>
```

### 5.1. Cách đọc hai phần script

Script đầu chứa core, fixture, phép kiểm công bố và hàm gắn view. Nó không đọc DOM lúc nạp. Nhờ vậy có thể lấy nguyên phần này chạy trong Node có Request/Response mà không phải giả rằng Node có CacheStorage.

Script thứ hai chỉ kiểm khả năng rồi gắn view. Nếu thiếu API cần cho fixture, nút bị vô hiệu hóa với thông báo rõ. Nó không tìm một cách thay thế bằng mạng hoặc native storage. Việc kiểm khả năng trong bài là để từ chối chạy an toàn, không phải một bảng tương thích cho sản phẩm thực tế.

Cả hai script đều có phạm vi riêng. Bề mặt duy nhất để bài tập dùng là `cachePairsLesson`. Biến `rows` không lộ ra; `snapshot()` dựng dữ liệu mới để sửa một report không vô tình sửa store. Nếu người học thêm property vào một phần tử của report, đó chỉ là sửa bản sao quan sát.

### 5.2. Đầu ra cần quan sát, không chỉ màu của nút

| Ca | Thành công? | Lần transport giả | Revision sau | Bằng chứng chính |
| --- | --- | --- | --- | --- |
| `put404` | Có trong lab | 0 | 1 | Có entry status 404 theo lựa chọn caller |
| `add404` | Không | 1 | 0 | NON_OK; snapshot cũ nguyên |
| `batchOK` | Có | 2 | 1 | A mới, B mới và keep nguyên |
| `batchBad` | Không | 2 | 0 | Có staged A nhưng không có committed |
| `duplicate` | Không | 0 | 0 | Guard duplicate riêng của lab |
| `partial` | Không | 1 | 0 | PARTIAL dù status thuộc 2xx |
| `vary` | Không | 0 | 0 | VARY_STAR trước đọc body |
| `used` | Không | 0 | 0 | Xem trước thành công không bảo đảm ghi |
| `cloned` | Có | 0 | 1 | Hai nhánh cùng byte nhưng hai kết quả được quan sát |
| `bodyError` | Không | 0 | 0 | Lỗi đọc body; không chốt |
| `writeError` | Không | 0 | 0 | Body đã dùng nhưng Map cũ còn |
| `empty` | Có, không đổi | 0 | 0 | Fulfill undefined, không tạo thay đổi |

Chú ý “thành công” của `put404` chỉ là hoàn thành một yêu cầu ghi do caller chủ động chọn. Nếu UI có yêu cầu “chỉ chuẩn bị tài liệu 2xx đầy đủ”, caller phải thêm chính sách trước `put`. Lab để ca này tồn tại nhằm cho thấy method không thay thế quyết định sản phẩm.

### 5.3. Ba quyết định thiết kế cần bảo vệ

1. **Tách transport và store.** `take()` chỉ chọn một phản hồi từ bảng RAM; store không gọi global `fetch`. Vì vậy có thể chứng minh số lần lấy mà không phụ thuộc mạng, quyền truy cập hoặc máy chủ.
2. **Dựng ứng viên trước, đổi Map một lần.** Validation, tiêu thụ body và kiểm lỗi ghi diễn ra trước phép gán `rows = next`. Các ca thất bại so sánh cả snapshot, không chỉ độ dài danh sách.
3. **UI nhận report theo lượt.** Mỗi ca có world mới; biến generation làm kết quả cũ không đè view mới. Một kết quả bị bỏ ở UI không có nghĩa thao tác ghi trong world cũ đã được hoàn tác.

Các quyết định này giải thích sản phẩm đầu ra: một bảng trước/sau, code kết quả có phạm vi, số lần transport giả và bản xem trước nếu có. Mục tiêu không phải làm nút xanh bằng mọi giá, mà là giúp người học nhìn thấy nơi ý định thất bại.

## 6. Đọc sâu ba điểm dễ viết sai

### 6.1. `put`: nhận cặp đã có, không âm thầm lấy lại

Trong ca `put404`, biến `source` được tạo tại caller. Store kiểm điều kiện của cặp, đọc byte rồi dựng ứng viên. Không có cạnh gọi transport. Đây là lý do test kiểm `calls.length === 0` chứ không chỉ kiểm status trong snapshot.

Nếu thay `put` bằng một hàm tự lấy lại dữ liệu, hai điều sẽ đổi: caller mất quyền chọn Response vừa kiểm tra, và bản ghi có thể không còn là nội dung caller định lưu. Để thấy bất biến, chỉ cần kiểm trong RAM rằng text đã đưa vào giống text đọc lại, không cần thêm nguồn bên ngoài.

Với một chính sách hẹp hơn, có thể viết một wrapper chỉ nhận Response thành công. Wrapper sau dùng **port lab**, không tự truy cập Cache API native:

```js
async function putSuccessfulPair(storePort, input, response) {
  if (!(response instanceof Response)) throw new TypeError("Cần Response tổng hợp");
  if (!response.ok || response.status === 206) {
    return { ok: false, code: "NOT_A_COMPLETE_SUCCESS" };
  }
  try {
    await storePort.put(input, response);
    return { ok: true, code: "COMMITTED_IN_PORT" };
  } catch (cause) {
    return { ok: false, code: cause.code || cause.name };
  }
}
```

Wrapper không tuyên bố 2xx là đủ cho mọi nội dung. Nó chỉ thêm một lớp yêu cầu status; store vẫn kiểm body, Vary và các giới hạn lab. Tên `COMMITTED_IN_PORT` cố tình không nói lưu bền vững hoặc server đã chấp nhận nghiệp vụ.

Với ca 404, wrapper không đọc body và cũng không gọi port. Đó là khác biệt quan sát được giữa “bị chính sách ứng dụng từ chối” với “đã giao cho port rồi ghi thất bại”. Khi thêm log, nên giữ hai loại này riêng để người bảo trì không chẩn đoán lỗi quota cho một quyết định không lưu.

### 6.2. `add`: đừng viết UI đợi một Response không tồn tại

Trong port, `add(input)` chuyển thành `addAll([input])`. Người gọi chờ Promise để biết lần thao tác kết thúc. Nếu cần đọc lại kết quả trong bài tập, phải gọi `match` trên port và xử lý trường hợp không có mục; không được viết `const response = await add(...)` rồi gọi `response.text()`.

Phép đối chiếu nhỏ, hoàn toàn RAM:

```js
async function addThenReadFixture() {
  const world = cachePairsLesson.createWorld();
  const result = await world.store.add("/b.txt");
  const stored = world.store.match("/b.txt");
  if (result !== undefined || !stored) throw new Error("Sai hợp đồng port");
  return { returnType: typeof result, text: await stored.text(), calls: world.calls.length };
}
```

**Khác biệt cố ý:** `store.match()` ở lab trả Response hoặc undefined đồng bộ để quan sát Map. `Cache.match()` thật trả Promise, cần chờ trước khi đọc body; không chép trực tiếp cú pháp đọc lab thành mã native. [MDN: Cache.match](https://developer.mozilla.org/en-US/docs/Web/API/Cache/match).

Kết quả của hàm là `{ returnType: "undefined", text: "B mới", calls: 1 }`. Trong lab không có writer khác và mỗi world riêng, nên việc đọc lại rất dễ giải thích. Nó không chứng minh một readback sau ghi ở trình duyệt thật sẽ độc quyền trước mọi tab hay worker khác.

Không thêm lời hứa “fetch luôn ném khi HTTP không tốt”. Chính sách từ chối status trong đường add là một bước xử lý phản hồi. Phân biệt lỗi lấy và phản hồi có status không được chấp nhận giúp thông điệp lỗi đúng mức: “phản hồi không đạt điều kiện” khác “không nhận được phản hồi”.

### 6.3. `addAll`: chờ nhóm byte chưa phải tự động chốt từng phần

Trong `batchBad`, mục A được lấy và stage thành công. Mục missing trả 404, `stage` từ chối trước khi `write` nhận được một danh sách staged hoàn chỉnh. Vì `rows = next` chưa chạy, snapshot của store vẫn như trước. Event `staged:/a.txt` giúp nhìn thấy công việc đã làm mà không nhầm nó với commit.

Đổi sang hai lần `add` tuần tự sẽ tạo hai đơn vị chốt. Nếu lần đầu xong rồi lần sau lỗi, Map đã có A mới. Đây không phải lỗi của Promise mà là một hợp đồng khác. Không nên sửa bằng cách gọi xóa A khi lỗi sau: hành động đó có thể xóa bản đã có trước hoặc dữ liệu một bên khác vừa thay. Lab dùng một Map ứng viên cho đúng đơn vị sản phẩm thay vì “đoán rollback”.

Cũng không nên mở rộng một nhóm để gồm mọi thứ chỉ vì muốn một nhãn sẵn sàng. Bài giới hạn ba input; các tài nguyên bắt buộc và tùy chọn có thể cần kết quả riêng. Thiết kế hợp lý bắt đầu từ điều kiện sản phẩm cần cùng đúng, không từ việc Promise.all trông ngắn hơn vòng lặp.

## 7. Kiểm thử từ chính mã đã lưu

### 7.1. Chạy bộ kiểm công bố

Trong tài liệu HTML riêng đã nạp script, có thể bấm nút test hoặc chạy đúng hàm sau ở môi trường học tập do bạn kiểm soát:

```js
async function runPublishedPairsTest() {
  if (!cachePairsLesson.supported) throw new Error("Thiếu API của fixture");
  const result = await cachePairsLesson.verifyPublished();
  console.log(result);
  return result;
}
```

Test đi qua cả 12 ca. Nó kiểm writer đã nhả, mục keep nguyên, snapshot được giữ trên nhánh lỗi, loại kết quả trả về và các dấu vết riêng của từng ca. Một assertion thất bại làm phép kiểm reject thay vì chỉ in một dòng console rồi tiếp tục báo PASS.

Số assertions do hàm trả về là số phép kiểm thật đã chạy, không phải số API native đã thử. Thêm một ca làm thay số đếm; không cần cố giữ một số đẹp nếu điều kiện quan trọng chưa được kiểm. Bằng chứng ưu tiên là ca nào được bao phủ và expected outcome của ca đó.

### 7.2. Các nhóm kiểm độc lập nên có

| Nhóm | Điều phải đối chiếu | Điều không được dùng thay bằng chứng |
| --- | --- | --- |
| Pair validation | Method, URL ngoài lab, 206, Vary và Response đúng loại | Chỉ nhìn rằng constructor không ném |
| Body | Used, locked chưa đọc, đọc lỗi, nhánh clone | Một lần `bodyUsed === false` |
| Group | Thành công đầy đủ, lỗi ở mục sau, duplicate, batch rỗng | Số call transport bằng số entry mới |
| Writer ownership | Ghi chồng bị từ chối, cờ được nhả sau lỗi | Nút disabled trên UI |
| Snapshot | Bản cũ và mục không liên quan còn nguyên | Chỉ so độ dài Map |
| UI | Lượt cũ bị bỏ, dispose gỡ listener, reset không báo xóa native | Test core hoặc ảnh chụp giao diện |

Để kiểm writer chồng mà không timer, dùng một transport Promise do test giữ. Bắt đầu `add`, thực hiện một `put` thứ hai rồi mới giải phóng transport của lượt đầu. Thử nghiệm này chỉ kiểm cơ chế BUSY_LAB của port; không phải kết luận Cache API native có cùng cơ chế.

### 7.3. Bằng chứng và giới hạn

Bản mã đã lưu được kiểm trong **Node v24.24.0**: bộ công bố **69 assertions qua 12 ca PASS**; thêm **92 assertions core/biên/lời giải** và **45 assertions DOM-event shim/feature guard PASS**. Cả năm lời giải thực thi; tám khối JavaScript và hai script HTML compile PASS. Kiểm bổ sung gồm body null ở status 200/204/205/304, used/locked, cận byte tổng hợp 128/129, writer chồng, lỗi transport, cấu hình chụp trước await, array input đổi muộn, snapshot độc lập và gỡ listener. Không tăng tải hay chạm kho thật.


**Kiểm duyệt độc lập Phase 2:** Node v24.24.0 chạy lại **69 assertions/12 ca công bố PASS**, thêm **179 assertions core/biên** và **53 assertions DOM/event-shim/feature guard PASS**. Cả năm lời giải thực thi; tám khối JavaScript và hai script HTML compile PASS. Kiểm riêng status 200/201/299/301/404/500, body null, 128/129 byte, Vary, body used/locked/lỗi, clone, snapshot input trước chờ, writer chồng, lỗi transport sau ứng viên đầu, batch rỗng và kết quả UI đến muộn. Harness chặn các cổng native/mạng, ghi nhận **0** lần truy cập.

Đối chiếu độc lập [W3C addAll/put và batch](https://w3c.github.io/ServiceWorker/#cache-interface) cùng [WHATWG Body](https://fetch.spec.whatwg.org/#body-mixin) xác nhận các điểm nền tảng về điều kiện phản hồi, body và đơn vị ghi. Việc đối chiếu đặc tả không phải chạy Cache API trong browser; lịch tuần tự, matching đồng bộ và guard hẹp vẫn chỉ là chính sách lab. Toàn bộ giới hạn NOT_TESTED ở dưới được giữ nguyên.

Các trường zero về native/mạng trong report công bố mô tả thiết kế fixture, không tự động đo mọi primitive. Harness bổ sung đặt bẫy truy cập fetch, caches, IndexedDB, Web Storage và navigator; tổng số truy cập bị bắt là **0**. Đây là bằng chứng của lần chạy kiểm soát đó, không phải một phép thử bảo mật toàn diện.

Mã trong bài được thiết kế để kiểm bằng Node có Request/Response và một DOM shim điều khiển được. Test logic của port có thể chứng minh các bất biến RAM và một phần hành vi của Response trong runtime đã dùng. Kiểm cú pháp không chứng minh DOM hiển thị đúng. Kiểm DOM shim không chứng minh dùng bàn phím, trình đọc màn hình hoặc CSS engine.

Những việc **không được coi là đã kiểm thử** từ demo này gồm: CacheStorage native, matching theo Vary, HTTP cache, CORS, opaque/redirect thực, service worker install/activate, quota thật, persistence, eviction, I/O, nhiều context cùng ghi, hiệu năng bộ nhớ, browser rendering, keyboard và công nghệ hỗ trợ.

Không dùng một test “không gọi mạng” để tuyên bố giao thức HTTP hoạt động đúng. Ngược lại, việc không cần mạng là lợi thế để tái lập lỗi trong hợp đồng nội bộ. Khi chuyển sang triển khai thật, cần một kế hoạch kiểm khác trong origin thử riêng, với dữ liệu công khai được phép và phạm vi rõ ràng. Bài này không thực hiện bước đó.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân và hệ quả | Cách sửa có thể kiểm trong bài |
| --- | --- | --- |
| `put` tự lấy lại URL | Trộn trách nhiệm chọn Response với ghi cặp | Spy transport: `put404` có zero calls |
| Dùng kết quả `await add()` như Response | Nhầm biên nhận hoàn tất với dữ liệu trả về | Kiểm undefined; đọc qua `match` riêng |
| Chỉ kiểm `ok` rồi chấp nhận 206 | Gộp status thành công với điều kiện ghi đầy đủ | Ca partial phải trả PARTIAL |
| Đọc `text()` rồi đưa cùng Response cho store | Hai consumer tranh một body đã dùng | Ca used thất bại; tạo clone trước khi đọc |
| Thấy `bodyUsed` false là chắc chắn đọc được | Bỏ qua khóa stream và lỗi đọc sau đó | Thử reader đang giữ; release đúng chủ sở hữu |
| Batch lỗi nhưng A mới vẫn xuất hiện | Ghi từng phần trước khi đủ nhóm | Stage xong cả nhóm rồi mới đổi Map |
| Dùng hai `add` và Promise.all để hứa batch | Nhiều lần chốt độc lập bị trình bày như một | Xác định đúng đơn vị sản phẩm, không chỉ cách đợi |
| Duplicate được coi là hai bản sao dự phòng | Hai input có cùng khóa sau chuẩn hóa fragment | Kiểm tập khóa và giải thích guard riêng của lab |
| Dọn mục không liên quan để làm lần sau thành công | Che lỗi bằng tác động ngoài phạm vi | Không có đường clear; test keep luôn nguyên |
| Nút Bỏ view báo đã hủy lưu | UI bỏ kết quả bị nhầm với hủy thao tác | Chỉ đổi generation; câu nhãn không nói rollback |
| Làm đầy quota để thử WRITE_LAB | Tạo tải không cần cho bất biến | Phát lỗi cố định bằng cờ, không chạm kho thật |
| Test Node được quảng cáo là Cache API PASS | Gán bằng chứng sai tầng | Ghi rõ Node Response + port RAM, native NOT_TESTED |

Một bản sửa tốt không chỉ làm ca hiện tại xanh. Nó phải giữ rõ người sở hữu body, nơi kết quả được chốt và phạm vi dữ liệu được phép thay. Nếu sửa bằng cách nuốt lỗi rồi trả `{ok:true}`, các assertion bảo toàn có thể vẫn qua nhưng UI đã nói sai; vì thế test còn kiểm outcome và returnKind.

## Bài thực hành

Mỗi bài dùng world mới, đúng các chuỗi tổng hợp sẵn. Không thay transport bằng `fetch`, không nối `store` với Cache API native và không tăng kích thước body hay số lượng input. Làm đề trước, mở lời giải sau. Mục tiêu là dự đoán và giải thích đầu ra, không tìm dữ liệu thực để thử.

### Bài 1. Cùng một status, hai quyết định

Viết `compare404()` trả về code và revision của `put404`, `add404`. Đồng thời kiểm cả hai report giữ `keep.txt` và rằng chỉ đường add gọi transport. Giải thích vì sao kết quả này không cho phép UI nói một tài liệu hợp lệ đã được chuẩn bị.

<details>
<summary>Mở lời giải Bài 1</summary>

```js
async function compare404() {
  const first = await cachePairsLesson.runScenario("put404");
  const second = await cachePairsLesson.runScenario("add404");
  const keep = report => report.after.rows.find(row => row.key.endsWith("/keep.txt")).text;
  if (!first.outcome.ok || second.outcome.ok) throw new Error("Sai phân loại");
  if (first.after.revision !== 1 || second.after.revision !== 0) throw new Error("Sai điểm chốt");
  if (first.calls.length !== 0 || second.calls.length !== 1) throw new Error("Sai nguồn Response");
  if (keep(first) !== "Giữ nguyên" || keep(second) !== "Giữ nguyên") throw new Error("Dọn nhầm");
  return [first, second].map(report => ({ code: report.outcome.code, revision: report.after.revision }));
}
```

`put` thực hiện ý định ghi Response do caller đưa, còn đường add có yêu cầu status phù hợp của nó. “Ghi được” khác với “nội dung đáp ứng nhu cầu đọc”. Wrapper ứng dụng có thể từ chối 404 trước store; không cần sửa bản ghi cũ để che việc không có tài liệu mới.

</details>

### Bài 2. Khóa chưa đọc cũng là một giới hạn

Tạo Response `"Khóa nhỏ"`, lấy reader nhưng chưa gọi read. Gọi `put` của world mới và ghi lại `bodyUsed`, `body.locked`, code. Trả reader trong finally. Sau khi release, tạo một Response mới để ghi và xác nhận store không bị giữ busy từ lần lỗi.

<details>
<summary>Mở lời giải Bài 2</summary>

```js
async function lockedNotUsed() {
  const world = cachePairsLesson.createWorld();
  const response = new Response("Khóa nhỏ");
  const reader = response.body.getReader();
  let observed;
  try {
    let code = "UNEXPECTED_SUCCESS";
    try { await world.store.put("/a.txt", response); }
    catch (cause) { code = cause.code || cause.name; }
    observed = { used: response.bodyUsed, locked: response.body.locked, code };
    if (observed.used || !observed.locked || code !== "BODY_UNAVAILABLE") {
      throw new Error("Không phân biệt khóa và đã dùng");
    }
  } finally {
    reader.releaseLock();
  }
  await world.store.put("/a.txt", new Response("Thử lại bằng fixture mới"));
  if (world.store.snapshot().busy || world.store.snapshot().revision !== 1) {
    throw new Error("Writer chưa nhả sau lỗi");
  }
  return observed;
}
```

Test chỉ quan sát khóa của Response trong runtime chạy bài và guard của port. Nó không lấy reader từ cache native. Việc dùng Response mới ở lần sau làm ý định sở hữu dễ kiểm hơn việc tận dụng một object đã đi qua nhánh lỗi. Với reader đã đọc hoặc stream lỗi, release không khôi phục byte đã mất.

</details>

### Bài 3. Lỗi mục sau có để lại mục đầu không?

Viết một hàm so sánh `batchOK` và `batchBad`: số call đều là hai nhưng chỉ ca tốt có revision mới. Với ca lỗi, kiểm cả JSON snapshot bằng bản trước và có dấu vết stage A mà không có event commit. Không chỉ so số lượng rows.

<details>
<summary>Mở lời giải Bài 3</summary>

```js
async function compareGroupBoundaries() {
  const good = await cachePairsLesson.runScenario("batchOK");
  const bad = await cachePairsLesson.runScenario("batchBad");
  if (good.calls.length !== 2 || bad.calls.length !== 2) throw new Error("Sai số lần lấy fixture");
  if (good.after.revision !== 1 || bad.after.revision !== 0) throw new Error("Sai revision");
  if (JSON.stringify(bad.before) !== JSON.stringify(bad.after)) throw new Error("Có ghi dở");
  if (!bad.events.includes("staged:/a.txt")) throw new Error("Chưa tạo ứng viên đầu");
  if (bad.events.some(event => event.startsWith("committed:"))) throw new Error("Chốt sai");
  return { good: good.outcome.code, bad: bad.outcome.code, badEvents: bad.events };
}
```

Bằng chứng “đã gọi transport” không tương đương “đã ghi”. Ở lab, staging chỉ dựng object byte; nó không đổi Map. Khi mô tả cho người dùng, có thể nói nhóm chưa sẵn sàng và tiếp tục hiển thị bản trước, không nói mọi bước đều chưa chạy.

</details>

### Bài 4. Fragment và query không kể cùng câu chuyện

Tạo hai world. World thứ nhất `addAll(["/a.txt", "/a.txt#x"])` phải bị duplicate theo policy lab trước transport. World thứ hai thêm `/a.txt` và `/a.txt?edition=2`; phải có hai khóa riêng. Viết hàm trả key của hai mục để giải thích kết quả.

<details>
<summary>Mở lời giải Bài 4</summary>

```js
async function inspectKeyChoices() {
  const first = cachePairsLesson.createWorld();
  let code = null;
  try { await first.store.addAll(["/a.txt", "/a.txt#x"]); }
  catch (cause) { code = cause.code; }
  if (code !== "DUPLICATE_LAB" || first.calls.length !== 0) throw new Error("Sai guard fragment");
  const second = cachePairsLesson.createWorld();
  await second.store.addAll(["/a.txt", "/a.txt?edition=2"]);
  const keys = second.store.snapshot().rows.map(row => row.key).filter(key => key.includes("/a.txt"));
  if (keys.length !== 2 || new Set(keys).size !== 2) throw new Error("Mất khóa query");
  return keys;
}
```

Đây là chính sách khóa hẹp và thời điểm guard do lab chọn. Không dùng kết quả để tuyên bố đã kiểm toàn bộ matching native, Vary hoặc mọi URL hợp lệ. Query trong bài chỉ có một giá trị được cho phép, không phải lối cho người học thử địa chỉ tùy ý.

</details>

### Bài 5. Hai lần add không phải một lần addAll

World A chạy nhóm `[a, missing]`. World B chạy `add(a)` thành công rồi `add(missing)` thất bại. Kiểm A cũ ở world A và A mới ở world B, keep nguyên cả hai. Viết câu thông báo khác nhau cho hai hợp đồng.

<details>
<summary>Mở lời giải Bài 5</summary>

```js
async function separateWritesAreSeparate() {
  const grouped = cachePairsLesson.createWorld();
  try { await grouped.store.addAll(["/a.txt", "/missing.txt"]); }
  catch (cause) { if (cause.code !== "NON_OK") throw cause; }
  const separate = cachePairsLesson.createWorld();
  await separate.store.add("/a.txt");
  try { await separate.store.add("/missing.txt"); }
  catch (cause) { if (cause.code !== "NON_OK") throw cause; }
  const a = await grouped.store.match("/a.txt").text();
  const b = await separate.store.match("/a.txt").text();
  const keepA = await grouped.store.match("/keep.txt").text();
  const keepB = await separate.store.match("/keep.txt").text();
  if (a !== "A cũ" || b !== "A mới") throw new Error("Nhầm đơn vị chốt");
  if (keepA !== "Giữ nguyên" || keepB !== "Giữ nguyên") throw new Error("Dữ liệu khác bị đổi");
  return { grouped: "Nhóm mới chưa chốt", separate: "Mục A đã chốt riêng; mục sau không đạt" };
}
```

Không cố “sửa” world B bằng cách xóa A. Thao tác đầu đã được chọn như một đơn vị độc lập và thành công. Nếu sản phẩm cần cả hai hoặc không đổi gì, hãy chọn hợp đồng nhóm ngay từ đầu. Một Promise bao ngoài hai lần gọi không sửa lại lịch sử commit của chúng.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao `put` fulfill mà UI vẫn chưa được nói nội dung phù hợp nghiệp vụ?
2. Vì sao một Response có `ok === true` vẫn có thể không phù hợp cho đường ghi của bài?
3. `bodyUsed` false có loại trừ trường hợp body đang bị khóa không?
4. `addAll` lỗi ở mục sau có chứng minh transport mục đầu chưa từng được gọi không?
5. Clone giúp gì và không giúp gì khi UI cũng muốn đọc body?
6. Nút Bỏ view có hoàn tác Map của world cũ hay xóa cache browser không?

<details>
<summary>Mở đáp án và giải thích</summary>

1. Fulfill xác nhận hoàn tất yêu cầu của port/API ở phạm vi đó, không thực hiện thay chính sách của tính năng. Ca put404 là ví dụ: status vẫn 404. Caller phải định nghĩa nội dung được phép lưu và nhãn thành công phù hợp.
2. Status 206 thuộc khoảng 2xx nên ok true, nhưng được chặn riêng. Ngay cả status chấp nhận được cũng chưa chứng minh body đọc xong hoặc ghi thành công.
3. Không. Reader có thể giữ khóa trước khi đọc byte nào. Bài 2 quan sát hai cờ riêng và trả khóa trong finally; release không đảo ngược việc đã đọc trước đó.
4. Không. Trong ca batchBad có hai call, A đã stage, nhưng không commit. Bất biến cache không đồng nghĩa không có công việc chuẩn bị hoặc tác động ngoài cache.
5. Clone tạo hai nhánh khi body còn dùng được, giúp phân quyền đọc. Nó không hồi sinh body đã dùng, không chốt cache, không miễn phí bộ nhớ và không khiến lỗi một nhánh tự hoàn tác nhánh kia.
6. Không. Nó thay generation để kết quả cũ không cập nhật view mới. Mỗi world là RAM riêng, không có native cache nào được mở hoặc xóa. Thông báo UI cố tình chỉ nói bỏ view.

</details>

## Checklist trước khi xuất bản

- [ ] Chọn method theo nguồn Response và đơn vị sản phẩm, không chỉ theo số dòng code.
- [ ] Có chính sách rõ với status và loại nội dung, không coi put là validator nghiệp vụ.
- [ ] Tách phản hồi đã nhận, body đã đọc và kết quả ghi hoàn tất trong tên biến và UI.
- [ ] Tạo clone trước khi có consumer, chỉ cho nhánh có mục đích rõ ràng.
- [ ] Xét body đã used, locked và lỗi đọc, không chỉ một cờ tại đầu luồng.
- [ ] Không mong add/addAll trả về Response; kiểm kết quả undefined đúng ý nghĩa.
- [ ] Có test lỗi ở mục sau, kiểm snapshot cũ và mục không liên quan còn nguyên.
- [ ] Biết duplicate guard, thứ tự transport và giới hạn Vary của lab khác native ở đâu.
- [ ] Không dùng Promise.all để hứa atomicity giữa các lần ghi độc lập.
- [ ] UI không nhận kết quả muộn của lượt cũ và không gọi bỏ view là rollback.
- [ ] Không chạm dữ liệu thật, không tạo tải quota, không mở mạng để chạy các bài tập.
- [ ] Báo kết quả kiểm thử theo đúng tầng; native Cache, browser, keyboard và AT cần bằng chứng riêng.

## 8. Tổng kết

Ba tên method giống nhau ở việc cuối cùng có một cặp Request/Response trong cache, nhưng chúng chia trách nhiệm khác nhau. Với `put`, caller đã có Response và phải biết mình đang giao body nào. Với `add`, nguồn dữ liệu được lấy trong đường thực hiện. Với `addAll`, nhóm là một đơn vị quan trọng để thiết kế điều kiện hoàn tất và bảo toàn bản trước khi lỗi.

Lab cho thấy một thực tế dễ bỏ sót: kết quả chuẩn bị có thể tồn tại mà kết quả chốt chưa có. Một ứng viên đã đọc hết body có thể bị từ chối ghi; một nhóm đã lấy mục đầu có thể không đổi cache; một nhánh xem trước có thể chạy được dù lần lưu thất bại. Đặt tên và kiểm thử đúng ranh giới giúp UI không hứa quá bằng chứng.

Đừng mang cấu trúc Map này sang browser rồi gọi nó là polyfill. Điều nên giữ là cách tách trách nhiệm, dùng dữ liệu tối thiểu, xác định điểm chốt, bảo vệ dữ liệu không liên quan và trình bày giới hạn kiểm chứng trung thực.

## Tài liệu tham khảo

Các nguồn sau được đối chiếu ngày **17/12/2026**. Living Standard và Editor’s Draft có thể thay đổi. Fixture, mã lỗi hậu tố LAB, giới hạn dữ liệu, thứ tự xử lý, port RAM và bài tập là thiết kế minh họa riêng, không sao chép thuật toán triển khai browser.

1. [W3C Service Workers: Cache và các phương thức ghi](https://w3c.github.io/ServiceWorker/#cache-interface): nguồn chuẩn cho add, addAll, put và batch; phân biệt yêu cầu đặc tả với lựa chọn hẹp của lab.
2. [WHATWG Fetch: Body mixin](https://fetch.spec.whatwg.org/#body-mixin): đối chiếu disturbed, locked, bodyUsed và tiêu thụ body.
3. [MDN: Cache.put](https://developer.mozilla.org/en-US/docs/Web/API/Cache/put): tài liệu API cho cặp có sẵn, kết quả Promise và quyền sử dụng body.
4. [MDN: Cache.add](https://developer.mozilla.org/en-US/docs/Web/API/Cache/add): tài liệu API cho đường lấy một tài nguyên rồi lưu.
5. [MDN: Cache.addAll](https://developer.mozilla.org/en-US/docs/Web/API/Cache/addAll): tài liệu API cho nhóm đầu vào và các điều kiện thất bại.
6. [MDN: Response.clone](https://developer.mozilla.org/en-US/docs/Web/API/Response/clone): hai nhánh body và giới hạn khi tiêu thụ với tốc độ khác nhau.
7. [MDN: Response.ok](https://developer.mozilla.org/en-US/docs/Web/API/Response/ok): ý nghĩa hẹp của cờ ok, không đồng nhất với hoàn tất lưu.
8. [MDN: Cache.match](https://developer.mozilla.org/en-US/docs/Web/API/Cache/match): đối chiếu chữ ký Promise của native, không nhầm với helper quan sát đồng bộ của lab.
