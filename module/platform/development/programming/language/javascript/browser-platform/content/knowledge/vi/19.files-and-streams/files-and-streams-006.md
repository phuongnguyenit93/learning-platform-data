# Tải tệp bằng FormData và giới hạn theo dõi tiến độ với fetch

> **Trọng tâm bài học:** ghép tệp tổng hợp vào FormData và thiết kế giao diện phản ánh đúng từng giai đoạn xử lý. **Nguyên tắc cốt lõi:** chỉ hiển thị điều có bằng chứng, không đồng nhất byte đọc nguồn, byte truyền và xác nhận nghiệp vụ. Callback tự tạo trong adapter không mở thêm API tiến độ cho fetch.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Ghép trường văn bản và tệp tự sinh vào `FormData`, giải thích trường lặp.
2. Chuẩn bị `Request` multipart mà không tự đặt sai `Content-Type`.
3. Phân biệt kích thước tệp, kích thước multipart, tiến độ đọc và tiến độ truyền.
4. Chọn nhãn trạng thái trung thực khi không có số liệu byte tải lên.
5. Tách lỗi đầu vào, lỗi adapter, HTTP và kết quả nghiệp vụ.
6. Hủy một lượt, chạy lượt mới và không cho kết quả cũ ghi đè giao diện.

## 1. Bối cảnh và phạm vi

Một giao diện hiện “100%” chưa chắc đã có tệp được lưu thành công. Con số có thể chỉ là số byte đã đọc trong bộ nhớ, số bước mô phỏng, hoặc số byte của một chiều truyền khác. Bài này xây dựng luồng chuẩn bị tệp và xử lý kết quả mà không đánh tráo các tín hiệu ấy.

**Phạm vi thực hành:** chỉ tạo tệp văn bản vô hại, rất nhỏ ngay trong mã. Toàn bộ bài chạy với adapter mô phỏng ngoại tuyến; không chọn tệp cá nhân, không có ô nhập địa chỉ, không gửi dữ liệu. Đối tượng `Request` chỉ là mô tả yêu cầu trong bộ nhớ. Demo không gọi `fetch`, `XMLHttpRequest.send` hay API truyền dữ liệu nào.

Bạn cần biết Promise, `async/await`, DOM cơ bản, `AbortController` và ý nghĩa HTTP status. Không cần máy chủ, tài khoản, thư viện ngoài hay cấu hình mạng.

**Bản đồ bài:** dữ liệu → hợp đồng → FormData/Request → adapter được tiêm vào → bộ điều khiển trạng thái → giao diện → kiểm thử.

## 2. Năm thứ không nên gọi chung là “tiến độ upload”

| Thứ được quan sát | Ví dụ | Điều chưa thể kết luận |
| --- | --- | --- |
| Chuẩn bị dữ liệu | Đã tạo tệp tổng hợp 20 byte | Chưa có byte nào được gửi |
| Đọc nguồn | Đã đọc hết một Blob hoặc stream | Đầu bên kia chưa chắc đã nhận |
| Truyền request body | Một cơ chế truyền báo số byte của request | Chưa biết nghiệp vụ chấp nhận hay không |
| Nhận phản hồi HTTP | Đã có status và headers | Body phản hồi có thể chưa đọc/kiểm tra xong |
| Kết quả nghiệp vụ | Hợp đồng xác nhận bản ghi hoặc hàng đợi | Chỉ biết điều hợp đồng đó cam kết |

Demo chuẩn bị dữ liệu, đọc multipart trong bộ nhớ và mô phỏng phản hồi/kết quả. Nó không mô hình hóa việc truyền byte trên mạng, vì vậy không có “phần trăm upload thật”.

### 2.1. Giới hạn của API JavaScript fetch

Tại thời điểm đối chiếu chuẩn tháng 12/2026, `RequestInit` không định nghĩa `onUploadProgress`. Các hook `processRequestBodyChunkLength` trong thuật toán Fetch dành cho bên tích hợp chuẩn, không phải callback tùy chọn của `window.fetch`. Đừng suy ra một thuộc tính JavaScript từ tên hook nội bộ. Xem [Fetch Standard: RequestInit](https://fetch.spec.whatwg.org/#requestinit) và [thuật toán fetching](https://fetch.spec.whatwg.org/#fetching).

Hệ quả thiết kế của bài: trạng thái chờ dùng dòng chữ, không dựng phần trăm giả. Tự đếm các lần `ReadableStream.pull` chỉ chứng minh điều mà bộ đếm thực sự đo. Nhãn “đã gửi” sẽ vượt quá bằng chứng nếu bạn chỉ đo việc cung cấp dữ liệu cho stream.

### 2.2. Nếu sản phẩm thật cần tiến độ byte

`XMLHttpRequest.upload` có cơ chế sự kiện tiến độ. Khi dùng một nguồn số liệu như vậy, cần kiểm tra `lengthComputable` trước khi tính `loaded / total`; trường hợp không biết tổng phải có cách hiển thị riêng. Sự kiện phía upload không phải xác nhận lưu trữ nghiệp vụ. Bài này không thực hiện XHR hoặc gửi thử. Xem [XMLHttpRequest: upload](https://xhr.spec.whatwg.org/#the-upload-attribute) và [ProgressEvent](https://xhr.spec.whatwg.org/#interface-progressevent).

Tách quyết định sản phẩm khỏi lựa chọn thư viện:

- Chỉ cần biết đang chờ hay đã có kết quả: một luồng trạng thái đủ dùng.
- Cần số byte truyền thực: phải chọn cơ chế cung cấp chính số liệu đó, rồi kiểm chứng trên môi trường được phép.
- Cần biết xử lý phía máy chủ hoàn tất: cần hợp đồng nghiệp vụ riêng, không lấy thanh tiến độ truyền để thay thế.

Không có phép đổi chung từ “đã đọc X byte” sang “máy chủ đã lưu X byte”.

## 3. FormData là danh sách trường, không phải JSON

Trong bài, một bản nháp tổng hợp có hợp đồng đầu vào:

| Tên trường | Số lượng | Giá trị mẫu |
| --- | --- | --- |
| `title` | Đúng một | `Ghi chú tổng hợp` |
| `scope` | Đúng một | `lesson-only` |
| `tag` | Đúng hai, giữ thứ tự | `demo` rồi `offline` |
| `attachment` | Đúng một tệp | `sample.txt`, kiểu `text/plain`, 1–128 byte |

Tất cả dữ liệu này được cố định trong mã. Tên tệp không được dùng làm đường dẫn. Kiểu MIME và tên chỉ là metadata, không phải chứng nhận nội dung an toàn.

### 3.1. Tệp tự sinh có byte thật nhưng không phải tệp riêng tư

`new File` cho phép tạo một đối tượng tệp từ dữ liệu cung cấp trong chương trình; `size` là kích thước byte của Blob/File. Bài dùng `lastModified: 0` để các fixture không phụ thuộc đồng hồ. Xem [File API: File constructor](https://w3c.github.io/FileAPI/#file-constructor).

```js
const generated = new File(["ghi chu\n"], "sample.txt", {
  type: "text/plain",
  lastModified: 0
});
console.log(generated.size); // 8 byte UTF-8 trong mẫu ASCII này
```

Không lấy `text.length` làm số byte UTF-8. Một chuỗi tiếng Việt có thể có số byte lớn hơn số đơn vị mã mà `length` đếm. Trong bài, giới hạn 128 byte áp dụng cho `file.size`. Đây là chính sách fixture để kiểm thử ranh giới, không phải khuyến nghị giới hạn tệp cho mọi sản phẩm.

### 3.2. append khác set khi trường được lặp

`append` thêm mục mới; `set` thay giá trị theo tên, loại bỏ các mục trùng còn lại. `getAll` phù hợp để kiểm tra trường nhiều giá trị. Xem [FormData trong XMLHttpRequest Standard](https://xhr.spec.whatwg.org/#interface-formdata).

```js
const fields = new FormData();
fields.append("tag", "demo");
fields.append("tag", "offline");
console.log(fields.getAll("tag")); // ["demo", "offline"]

fields.set("tag", "one");
console.log(fields.getAll("tag")); // ["one"]
```

Nếu dùng `Object.fromEntries(fields)` rồi gửi JSON, bạn đã đổi hợp đồng dữ liệu: trường lặp có thể mất đi, đối tượng tệp không còn được biểu diễn như multipart. Demo kiểm tra entry list và tệp, không dùng JSON để thay thế multipart.

Nếu lấy dữ liệu từ một biểu mẫu HTML trong ứng dụng khác, cần kiểm tra riêng những control nào thực sự đi vào entry list. Demo cố ý không có file picker hay form submit: người học không cần cấp quyền truy cập dữ liệu thật.

### 3.3. Để bộ mã hóa tạo boundary

Boundary phải khớp với body. Với `body: formData` trong ví dụ, không gán thủ công header `Content-Type`. Khi tạo `Request` mới, môi trường tự mã hóa multipart cùng boundary. Kích thước body không chỉ gồm `file.size`: còn tên trường, metadata, dấu phân cách và trường văn bản. Cơ chế trích xuất body FormData được mô tả ở [Fetch Standard: BodyInit extraction](https://fetch.spec.whatwg.org/#concept-bodyinit-extract).

Bài không cần biết boundary cụ thể, không hard-code nó và không tự tính `Content-Length`. Mỗi lượt tạo FormData/Request mới. Việc adapter đọc `request.formData()` là bước đọc body trong bộ nhớ của mô phỏng, không phải một yêu cầu đến máy chủ.

## 4. Hợp đồng phản hồi riêng của phòng thực hành

Các fixture sau là **do bài học định nghĩa**, không phải quy tắc chung “status này luôn có body này”.

| Fixture | Đối tượng Response mô phỏng | Kết quả UI |
| --- | --- | --- |
| `stored` | `201` + `{"state":"stored","receiptId":"draft-001"}` | Xác nhận bản nháp trong mô phỏng |
| `queued` | `202` + `{"state":"queued","jobId":"job-001"}` | Chờ xử lý, không báo hoàn tất |
| `rejected` | `200` + `{"state":"rejected","code":"DEMO_POLICY"}` | Từ chối theo hợp đồng mẫu |
| `http503` | `503` | Lỗi HTTP, không dùng body làm thông báo |
| `badJson` | `201` nhưng JSON sai | Kết quả không hợp lệ |
| `badSchema` | `201` nhưng thiếu receiptId đúng dạng | Kết quả không hợp lệ |
| `wrongType` | `201` nhưng media type không phải JSON | Kết quả không hợp lệ |
| `transportError` | Promise của adapter bị reject | Chưa có phản hồi, không suy đoán đã lưu hay chưa |

HTTP `202 Accepted` biểu thị đã nhận để xử lý nhưng việc xử lý chưa hoàn tất; không phải lời bảo đảm kết quả cuối cùng. Xem [RFC 9110, 15.3.3](https://www.rfc-editor.org/rfc/rfc9110.html#name-202-accepted).

Trong bài, `201 + stored` là điều kiện đủ **của hợp đồng fixture** để hiển thị xác nhận mẫu. Nó không tạo tệp hoặc tài nguyên thật. Nếu backend thật còn bước kiểm tra khác, hợp đồng và câu chữ phải phản ánh bước đó.

```mermaid
flowchart TD
  A[Bấm bắt đầu] --> B[Tạo File tổng hợp nhỏ]
  B --> C{1 đến 128 byte?}
  C -- Không --> D[Lỗi đầu vào]
  C -- Có --> E[FormData mới]
  E --> F[Request mới trong bộ nhớ]
  F --> G[Adapter offline đọc multipart]
  G --> H[Chờ người học bấm bước mô phỏng]
  H --> I{Adapter hoàn tất ra sao?}
  I -- Reject --> J[Lỗi adapter, chưa có Response]
  I -- Resolve --> K[Đã có status mô phỏng]
  K --> L{HTTP ok?}
  L -- Không --> M[Lỗi HTTP]
  L -- Có --> N[Đọc và kiểm tra body]
  N --> O{Khớp hợp đồng?}
  O -- Không --> P[Kết quả không hợp lệ]
  O -- Có --> Q[Stored, queued hoặc rejected]
  H --> R[Hủy lượt hiện tại]
  R --> S[Thu hồi quyền cập nhật UI]
  S --> T[Kết quả muộn bị bỏ qua]
```

Mũi tên không biểu thị số byte. Không gán các nút trong sơ đồ thành các mốc 20%, 40%, 80%.

## 5. Ví dụ hoàn chỉnh: phòng thực hành FormData ngoại tuyến

Kịch bản: một trang học tập tạo bản nháp từ `sample.txt` trong bộ nhớ. Đầu vào mặc định là chuỗi ASCII `ghi chu\n` dài 8 byte, hai tag theo đúng thứ tự và fixture `stored`; đầu ra là một trang HTML hoàn chỉnh với nhãn trạng thái, tóm tắt metadata, nhật ký giới hạn 16 mục và nút tự kiểm tra. Không có tệp hay tài nguyên được lưu ở dịch vụ bên ngoài.

Bảng nghiệm thu phân biệt đầu ra mong muốn với điều không được suy ra:

| Dữ kiện hoặc thao tác | Đầu ra theo hợp đồng mẫu | Điều không được báo |
| --- | --- | --- |
| Tệp ASCII hợp lệ, chưa bấm bước adapter | `waiting`, thanh chờ không có value | Đã truyền 8 byte |
| Cho fixture `stored` trả kết quả | `response` rồi `stored`, hiện mã draft-001 | Đã lưu tệp thật |
| Fixture `queued` | Chờ xử lý với mã job-001 | Đã hoàn tất nghiệp vụ |
| Mẫu rỗng hoặc 129 byte | `input-error`, không có lượt adapter | Lỗi HTTP hoặc lỗi mạng |
| JSON sai / schema sai | `invalid-result` | Thành công chỉ vì HTTP ok |
| Hủy A, chạy B, A trả kết quả muộn | UI giữ quyền của B | A được cập nhật UI sau khi mất token |

### 5.1. Cách chạy và đọc kết quả

Lưu khối HTML sau thành một tệp cục bộ rồi mở bằng trình duyệt hiện đại có `File`, `FormData`, `Request` và `Response`.

1. Giữ mẫu tệp “ASCII nhỏ”, chọn fixture `stored`.
2. Bấm **Bắt đầu mô phỏng**. Chờ dòng “Chờ phản hồi mô phỏng”.
3. Bấm **Cho adapter trả kết quả**. UI đi qua trạng thái nhận phản hồi và kết quả mẫu.
4. Chạy lại với `queued`, `http503`, JSON sai và lỗi adapter.
5. Bấm **Hủy lượt** lúc đang chờ, sau đó bắt đầu lượt mới.
6. Bấm **Chạy kiểm tra logic** để chạy các kiểm tra độc lập với lượt UI đang mở.

Nút “Cho adapter trả kết quả” điều khiển một Promise chờ trong bộ nhớ. Đây không phải nút gửi. Mỗi adapter giữ tối đa một lượt chờ. Các fixture nhỏ cố định; không có vòng lặp tăng byte hay bộ đếm thời gian tự đẩy thanh tiến độ.

Trang khai báo `connect-src 'none'` như một lớp phòng vệ bổ sung. Mã không gọi API truyền dữ liệu ngay cả khi bỏ khai báo đó. Địa chỉ hư cấu cố định chỉ được đặt trong Request để bài học kiểm tra cấu trúc; không có ô nhập đích đến.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta http-equiv="Content-Security-Policy"
        content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; form-action 'none'; base-uri 'none'">
  <title>FormData: các giai đoạn, không phải upload thật</title>
  <style>
    body { max-width: 54rem; margin: 2rem auto; padding: 0 1rem;
           font: 1rem/1.6 system-ui, sans-serif; color: #182b3a; }
    label { display: block; margin-top: 1rem; font-weight: 600; }
    select, button { font: inherit; padding: .55rem; margin: .25rem; }
    button:focus-visible, select:focus-visible { outline: 3px solid #075ea8; }
    #status { border-left: .3rem solid #076b70; padding: .7rem; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
          background: #f2f5f8; padding: 1rem; }
    progress { width: 100%; }
    .note { background: #fff6d9; padding: 1rem; }
  </style>
</head>
<body>
  <h1>FormData trong mô phỏng ngoại tuyến</h1>
  <p class="note">Không tệp cá nhân. Không gửi mạng. Không đo byte upload.
    Mọi kết quả bên dưới thuộc fixture của bài học.</p>

  <label for="fileKind">Tệp tổng hợp tự tạo</label>
  <select id="fileKind">
    <option value="ascii">ASCII nhỏ</option>
    <option value="unicode">Văn bản tiếng Việt nhỏ</option>
    <option value="empty">Rỗng: phải bị chặn</option>
    <option value="oversize">129 byte: phải bị chặn</option>
  </select>

  <label for="scenario">Phản hồi do adapter mô phỏng</label>
  <select id="scenario">
    <option value="stored">201: stored</option>
    <option value="queued">202: queued</option>
    <option value="rejected">200: rejected theo hợp đồng mẫu</option>
    <option value="http503">503: lỗi HTTP</option>
    <option value="badJson">201: JSON sai</option>
    <option value="badSchema">201: schema sai</option>
    <option value="wrongType">201: media type sai</option>
    <option value="transportError">Reject trước phản hồi</option>
  </select>

  <p>
    <button id="start" type="button">Bắt đầu mô phỏng</button>
    <button id="step" type="button" disabled>Cho adapter trả kết quả</button>
    <button id="cancel" type="button" disabled>Hủy lượt</button>
    <button id="checks" type="button">Chạy kiểm tra logic</button>
  </p>
  <p id="status" role="status" aria-live="polite" aria-atomic="true">
    Chưa bắt đầu.
  </p>
  <label for="waiting">Hoạt động đang chờ, không có phần trăm byte</label>
  <progress id="waiting" hidden>Đang chờ</progress>
  <h2>Tóm tắt dữ liệu tổng hợp</h2>
  <pre id="summary">Chưa có.</pre>
  <h2>Nhật ký giai đoạn, tối đa 16 mục</h2>
  <ol id="log"></ol>
  <h2>Kết quả kiểm tra logic</h2>
  <pre id="testOutput">Chưa chạy.</pre>

<script type="module">
"use strict";

const LIMIT = 128;
const FIXED_URL = "https://lesson-upload.invalid/drafts";
const SCENARIOS = new Set([
  "stored", "queued", "rejected", "http503", "badJson",
  "badSchema", "wrongType", "transportError"
]);

function syntheticFile(kind) {
  const texts = {
    ascii: "ghi chu\n",
    unicode: "Ghi chú thử.\n",
    empty: "",
    oversize: "x".repeat(LIMIT + 1)
  };
  if (!Object.hasOwn(texts, kind)) throw new Error("Mẫu tệp không tồn tại.");
  return new File([texts[kind]], "sample.txt", {
    type: "text/plain",
    lastModified: 0
  });
}

function prepare(kind) {
  const file = syntheticFile(kind);
  if (file.size < 1 || file.size > LIMIT) {
    throw new Error("Tệp tổng hợp phải có từ 1 đến 128 byte.");
  }
  const form = new FormData();
  form.append("title", "Ghi chú tổng hợp");
  form.append("scope", "lesson-only");
  form.append("tag", "demo");
  form.append("tag", "offline");
  form.append("attachment", file, "sample.txt");
  return {
    form,
    summary: { name: file.name, size: file.size, type: file.type }
  };
}

function makeRequest(form, signal) {
  return new Request(FIXED_URL, {
    method: "POST",
    credentials: "omit",
    redirect: "error",
    body: form,
    signal
    // Không gán Content-Type; không có thao tác truyền dữ liệu.
  });
}

async function inspectOffline(request) {
  if (request.url !== FIXED_URL || request.method !== "POST") {
    throw new Error("Request nằm ngoài hợp đồng fixture.");
  }
  if (request.credentials !== "omit") {
    throw new Error("Fixture không cho phép credentials.");
  }
  const contentType = request.headers.get("content-type") || "";
  if (!/^multipart\/form-data;\s*boundary=.+$/i.test(contentType)) {
    throw new Error("Thiếu multipart boundary.");
  }
  // Tiêu thụ body trong bộ nhớ. Không phải đọc request từ một máy chủ.
  const data = await request.formData();
  const entries = Array.from(data);
  const tags = data.getAll("tag");
  const files = data.getAll("attachment");
  if (entries.length !== 5 ||
      data.getAll("title").length !== 1 ||
      data.get("title") !== "Ghi chú tổng hợp" ||
      data.getAll("scope").length !== 1 ||
      data.get("scope") !== "lesson-only" ||
      tags.length !== 2 || tags[0] !== "demo" || tags[1] !== "offline" ||
      files.length !== 1) {
    throw new Error("Entry list không khớp hợp đồng fixture.");
  }
  const file = files[0];
  if (typeof file === "string" || file.name !== "sample.txt" ||
      file.type !== "text/plain" || file.size < 1 || file.size > LIMIT) {
    throw new Error("Tệp tổng hợp không khớp fixture.");
  }
  return { entries: entries.length, size: file.size, tags: tags.slice() };
}

function fixtureResponse(scenario) {
  const json = (status, data) => new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" }
  });
  switch (scenario) {
    case "stored":
      return json(201, { state: "stored", receiptId: "draft-001" });
    case "queued":
      return json(202, { state: "queued", jobId: "job-001" });
    case "rejected":
      return json(200, { state: "rejected", code: "DEMO_POLICY" });
    case "http503":
      return new Response("fixture service unavailable", { status: 503 });
    case "badJson":
      return new Response("{", {
        status: 201, headers: { "Content-Type": "application/json" }
      });
    case "badSchema":
      return json(201, { state: "stored", receiptId: 42 });
    case "wrongType":
      return new Response('{"state":"stored","receiptId":"draft-001"}', {
        status: 201, headers: { "Content-Type": "text/plain" }
      });
    default:
      throw new Error("Fixture này không tạo Response.");
  }
}

function abortError() {
  return new DOMException("Lượt mô phỏng đã bị hủy.", "AbortError");
}

function createManualTransport() {
  let ticket = null;

  function run(request, scenario, { signal, onStage }) {
    if (!SCENARIOS.has(scenario)) {
      return Promise.reject(new Error("Fixture không tồn tại."));
    }
    if (ticket) return Promise.reject(new Error("Adapter đang bận."));
    if (signal.aborted) return Promise.reject(abortError());

    return new Promise((resolve, reject) => {
      let settled = false;
      const current = { ready: false, advance: null };
      function finish(error, response) {
        if (settled) return;
        settled = true;
        signal.removeEventListener("abort", onAbort);
        if (ticket === current) ticket = null;
        if (error) reject(error);
        else resolve(response);
      }
      function onAbort() { finish(abortError()); }
      current.advance = () => {
        if (settled || !current.ready) return false;
        if (scenario === "transportError") {
          finish(new TypeError("Lỗi adapter được dựng sẵn, không phải lỗi mạng đo được."));
        } else {
          finish(null, fixtureResponse(scenario));
        }
        return true;
      };
      ticket = current;
      signal.addEventListener("abort", onAbort, { once: true });
      inspectOffline(request).then(summary => {
        if (settled) return;
        current.ready = true;
        onStage("waiting", summary);
      }).catch(error => finish(error));
    });
  }

  return {
    run,
    step() { return ticket ? ticket.advance() : false; },
    ready() { return Boolean(ticket && ticket.ready); }
  };
}

async function classify(response) {
  if (!response.ok) {
    return { phase: "http-error", message: "HTTP mô phỏng " + response.status + "." };
  }
  const type = (response.headers.get("content-type") || "")
    .split(";")[0].trim().toLowerCase();
  if (type !== "application/json") {
    return { phase: "invalid-result", message: "Phản hồi mẫu không phải JSON đã thỏa thuận." };
  }
  let data;
  try {
    data = await response.json();
  } catch {
    return { phase: "invalid-result", message: "Không đọc được JSON của fixture." };
  }
  if (!data || typeof data !== "object" || Array.isArray(data)) {
    return { phase: "invalid-result", message: "JSON không có cấu trúc đối tượng." };
  }
  if (response.status === 201 && data.state === "stored" &&
      typeof data.receiptId === "string" && /^draft-\d{3}$/.test(data.receiptId)) {
    return {
      phase: "stored",
      message: "Mô phỏng xác nhận bản nháp " + data.receiptId + "; không có lưu trữ thật."
    };
  }
  if (response.status === 202 && data.state === "queued" &&
      typeof data.jobId === "string" && /^job-\d{3}$/.test(data.jobId)) {
    return {
      phase: "queued",
      message: "Mô phỏng đang chờ xử lý " + data.jobId + "; chưa hoàn tất."
    };
  }
  if (response.status === 200 && data.state === "rejected" &&
      data.code === "DEMO_POLICY") {
    return { phase: "rejected", message: "Bị từ chối theo chính sách fixture." };
  }
  return { phase: "invalid-result", message: "Status và dữ liệu không khớp hợp đồng mẫu." };
}

function createController(transport, render) {
  let current = null;
  let snapshot = Object.freeze({
    phase: "idle", busy: false, message: "Chưa bắt đầu.", summary: null
  });
  function publish(next) {
    snapshot = Object.freeze(next);
    render(snapshot);
  }
  function finish(token, result) {
    if (current !== token) return;
    current = null;
    publish({ ...result, busy: false, summary: token.summary });
  }

  async function start(kind, scenario) {
    if (current) return false;
    const token = { abort: new AbortController(), summary: null };
    current = token;
    publish({
      phase: "preparing", busy: true,
      message: "Đang chuẩn bị dữ liệu tổng hợp.", summary: null
    });
    let request;
    try {
      const prepared = prepare(kind);
      token.summary = prepared.summary;
      request = makeRequest(prepared.form, token.abort.signal);
    } catch (error) {
      finish(token, { phase: "input-error", message: error.message });
      return false;
    }

    const owns = () => current === token && !token.abort.signal.aborted;
    try {
      const response = await transport.run(request, scenario, {
        signal: token.abort.signal,
        onStage(phase, inspected) {
          if (!owns()) return;
          publish({
            phase, busy: true, summary: token.summary,
            message: "Chờ phản hồi mô phỏng; " + inspected.entries +
              " mục multipart đã được đọc ngoại tuyến. Không có byte upload."
          });
        }
      });
      if (!owns()) return false;
      publish({
        phase: "response", busy: true, summary: token.summary,
        message: "Đã có HTTP mô phỏng " + response.status + "; chưa kết luận nghiệp vụ."
      });
      const result = await classify(response);
      if (!owns()) return false;
      finish(token, result);
      return true;
    } catch (error) {
      if (!owns()) return false;
      const cancelled = error && error.name === "AbortError";
      finish(token, {
        phase: cancelled ? "cancelled" : "transport-error",
        message: cancelled ? "Lượt mô phỏng đã hủy." :
          "Adapter không cung cấp được phản hồi. Không suy đoán trạng thái lưu."
      });
      return false;
    }
  }

  function cancel() {
    if (!current) return false;
    const old = current;
    current = null; // Thu hồi quyền UI trước khi phát abort.
    old.abort.abort();
    publish({
      phase: "cancelled", busy: false, summary: old.summary,
      message: "Đã hủy lượt chờ tại UI. Đây không phải lệnh hoàn tác ở máy chủ."
    });
    return true;
  }

  return { start, cancel, state: () => snapshot };
}

async function waitFor(predicate) {
  // Ngân sách hữu hạn cho kiểm tra logic, không phải vòng đợi của UI.
  for (let i = 0; i < 100; i += 1) {
    if (predicate()) return;
    await new Promise(resolve => setTimeout(resolve, 0));
  }
  throw new Error("Kiểm tra không đạt điều kiện trong ngân sách.");
}

async function runChecks() {
  let passed = 0;
  function check(condition, label) {
    if (!condition) throw new Error("FAIL: " + label);
    passed += 1;
  }

  const file = syntheticFile("ascii");
  check(file.size === 8, "byte ASCII");
  check(syntheticFile("unicode").size > "Ghi chú thử.\n".length, "byte UTF-8");
  for (const kind of ["empty", "oversize"]) {
    let blocked = false;
    try { prepare(kind); } catch { blocked = true; }
    check(blocked, "chặn " + kind);
  }

  const form = prepare("ascii").form;
  check(form.getAll("tag").join(",") === "demo,offline", "trường lặp");
  form.set("tag", "one");
  check(form.getAll("tag").length === 1, "set thay nhóm trùng");

  const request = makeRequest(prepare("ascii").form, new AbortController().signal);
  check(request.method === "POST", "method");
  check(request.credentials === "omit", "không credentials");
  check(!request.bodyUsed, "body chưa đọc");
  check(request.headers.get("content-type").includes("boundary="), "boundary tự tạo");
  const inspected = await inspectOffline(request);
  check(inspected.entries === 5 && inspected.size === 8, "multipart round-trip");
  check(request.bodyUsed, "body đã tiêu thụ ngoại tuyến");

  for (const [scenario, expected] of [
    ["stored", "stored"], ["queued", "queued"], ["rejected", "rejected"],
    ["http503", "http-error"], ["badJson", "invalid-result"],
    ["badSchema", "invalid-result"], ["wrongType", "invalid-result"],
    ["transportError", "transport-error"]
  ]) {
    const transport = createManualTransport();
    const phases = [];
    const app = createController(transport, state => phases.push(state.phase));
    const done = app.start("ascii", scenario);
    await waitFor(() => transport.ready());
    check(app.state().phase === "waiting", scenario + ": chờ");
    check(transport.step(), scenario + ": bước adapter");
    await done;
    check(app.state().phase === expected, scenario + ": kết quả");
    check(!app.state().busy && !transport.ready(), scenario + ": giải phóng");
    if (scenario !== "transportError") {
      check(phases.includes("response"), scenario + ": có Response");
    } else {
      check(!phases.includes("response"), "reject không có Response");
    }
  }

  const manual = createManualTransport();
  const cancelled = createController(manual, () => {});
  const oldDone = cancelled.start("ascii", "stored");
  await waitFor(() => manual.ready());
  check(cancelled.cancel(), "hủy một lượt");
  await oldDone;
  check(cancelled.state().phase === "cancelled", "giữ nhãn hủy");
  check(!manual.step(), "adapter hủy không còn bước");
  const freshDone = cancelled.start("unicode", "queued");
  await waitFor(() => manual.ready());
  manual.step();
  await freshDone;
  check(cancelled.state().phase === "queued", "chạy lại sau hủy");

  // Adapter cố ý không hợp tác với signal để kiểm tra quyền sở hữu UI.
  const jobs = [];
  const stubborn = { run: () => new Promise(resolve => jobs.push(resolve)) };
  const app = createController(stubborn, () => {});
  const first = app.start("ascii", "stored");
  check(jobs.length === 1, "lượt A đã tạo");
  check(await app.start("ascii", "stored") === false, "chặn bắt đầu kép");
  app.cancel();
  const second = app.start("unicode", "queued");
  jobs[1](fixtureResponse("queued"));
  await second;
  check(app.state().phase === "queued", "B thắng");
  jobs[0](fixtureResponse("stored"));
  await first;
  check(app.state().phase === "queued", "A muộn không ghi đè B");

  return passed + " assertion PASS; chỉ logic và Web API trong bộ nhớ; 0 thao tác mạng.";
}

function boot() {
  const $ = id => document.getElementById(id);
  const transport = createManualTransport();
  let history = [];
  function render(state) {
    $("status").textContent = state.message;
    $("waiting").hidden = !state.busy;
    $("waiting").removeAttribute("value"); // Không có số liệu byte.
    $("start").disabled = state.busy;
    $("step").disabled = state.phase !== "waiting";
    $("cancel").disabled = !state.busy;
    $("fileKind").disabled = state.busy;
    $("scenario").disabled = state.busy;
    $("summary").textContent = state.summary ?
      JSON.stringify(state.summary, null, 2) : "Chưa có.";
    history = history.concat(state.phase + ": " + state.message).slice(-16);
    $("log").replaceChildren(...history.map(text => {
      const item = document.createElement("li");
      item.textContent = text;
      return item;
    }));
  }
  const app = createController(transport, render);
  render(app.state());
  $("start").addEventListener("click", () => {
    void app.start($("fileKind").value, $("scenario").value);
  });
  $("step").addEventListener("click", () => { transport.step(); });
  $("cancel").addEventListener("click", () => { app.cancel(); });
  $("checks").addEventListener("click", async () => {
    $("checks").disabled = true;
    $("testOutput").textContent = "Đang chạy kiểm tra ngoại tuyến...";
    try {
      $("testOutput").textContent = await runChecks();
    } catch (error) {
      $("testOutput").textContent = error.message;
    } finally {
      $("checks").disabled = false;
    }
  });
}

if (typeof document !== "undefined") boot();
</script>
</body>
</html>
```

### 5.2. Phân tích thiết kế và vòng đời dữ liệu

**Quyết định 1 — Dữ liệu theo từng lượt:** `prepare` tạo dữ liệu mới cho mỗi lượt. Nó chưa có tác dụng bên ngoài. `makeRequest` gói dữ liệu vào một đối tượng mô tả, vẫn chưa truyền dữ liệu.

**Quyết định 2 — Một lần tiêu thụ body:** `inspectOffline` đọc lại multipart từ chính Request vừa tạo và kiểm tra danh sách trường. Sau lệnh đọc, `bodyUsed` đổi trạng thái. Vì vậy, kiểm thử không đưa chính Request đã đọc sang một lượt khác. Điều này cũng giúp nhận ra lỗi thường gặp: đọc body để debug rồi quên rằng body đã bị tiêu thụ.

**Quyết định 3 — Tách cơ chế khỏi điều phối:** `createManualTransport` được tiêm vào controller qua tham số. Controller không cần biết một adapter có socket hay không. Trong bài, adapter **chỉ** có một ticket chờ và một phương thức `step` hoàn tất Promise. Callback `onStage` thuộc hợp đồng do chúng ta tạo, không phải option chuẩn của fetch.

**Quyết định 4 — Xác nhận theo hợp đồng:** `classify` đọc body JSON tối đa một lần, kiểm tra kiểu dữ liệu và chỉ ánh xạ các tổ hợp status/schema đã thỏa thuận. Không hiển thị toàn bộ body lỗi, không đưa tên tệp thật vào log, không suy đoán kết quả lưu.

**Quyết định 5 — Quyền sở hữu tường minh:** `createController` nắm quyền cập nhật UI bằng danh tính `token`. Một lượt đã hủy không còn là `current`. Dù adapter không hợp tác với signal và trả kết quả muộn, nó không thể ghi đè lượt mới.

### 5.3. Vì sao không dùng một phần trăm “ước lượng cho đẹp”?

Đếm “đã xong 3/5 bước” có thể là thông tin hợp lệ nếu ghi rõ đó là checklist quy trình. Nó không trở thành 60% số byte đã truyền.

Trong UI này, `progress` không có thuộc tính `value` khi đang chờ, phù hợp trạng thái không xác định lượng công việc đã hoàn tất; xem [HTML Standard: progress](https://html.spec.whatwg.org/multipage/form-elements.html#the-progress-element). Khi kết thúc, thanh bị ẩn, còn kết quả được viết rõ bằng chữ.

Hai điểm cần giữ:

- Không gán `waiting.value = waiting.value`. Việc đó có thể biến thanh chưa xác định thành thanh xác định có giá trị 0.
- Thanh chờ chỉ nói hoạt động đang diễn ra trong mô hình UI, không làm bằng chứng có byte trên mạng.

Nội dung trong `role="status"` giúp cung cấp thay đổi trạng thái bằng văn bản. Tuy nhiên, có thuộc tính ARIA không đồng nghĩa đã kiểm chứng trải nghiệm với bàn phím hay trình đọc màn hình. Cần kiểm tra trực tiếp trước khi dùng giao diện thật.

## 6. Hủy và quyền sở hữu: hai lớp khác nhau

### 6.1. Signal là lời yêu cầu dừng, token là quyền ghi UI

Adapter thủ công của bài lắng nghe signal để giải phóng ticket. Bộ điều khiển vẫn kiểm tra token sau mỗi `await` quan trọng. Hai lớp giải quyết hai vấn đề:

| Lớp | Mục đích trong demo | Không thay thế được |
| --- | --- | --- |
| `AbortController` | Kết thúc chờ của adapter hợp tác | Quyền sở hữu cập nhật UI |
| Danh tính `token` | Chặn kết quả của lượt cũ | Khả năng dừng tài nguyên của adapter |
| Hợp đồng phản hồi | Quyết định ý nghĩa stored/queued/rejected | Dữ liệu tiến độ truyền |

Trong ứng dụng có mạng thật, hủy ở phía client không chứng minh yêu cầu chưa tới máy chủ hoặc máy chủ đã hoàn tác. Vì vậy câu “Đã hủy tại UI” chính xác hơn “Tệp chắc chắn chưa được lưu”. Luồng demo không có máy chủ nên không thể kiểm chứng hủy từ xa.

### 6.2. Không tự động retry một thao tác có tác dụng ghi

Lỗi adapter trước Response không đủ để kết luận một thao tác ghi ở hệ thống khác đã thất bại hoàn toàn. Demo không tự retry, không polling và không chạy tiếp hàng đợi nền.

Nếu thiết kế sản phẩm thật, quyết định retry cần gắn với hợp đồng tránh tạo bản ghi trùng và cách tra cứu trạng thái được phê duyệt. Đó là phần tích hợp riêng, không phải thay một dòng `catch` bằng vòng lặp. Trong phạm vi bài này, người học chỉ chạy lại fixture, nơi không có tác dụng ghi thật.

### 6.3. Nút hủy không xóa dữ liệu nguồn

`cancel` không xóa hoặc sửa một tệp ngoài máy tính. Thứ bị giải phóng là quyền cập nhật UI và ticket adapter. Mỗi lần chạy, nguồn vẫn là một File tự sinh mới. Không có file handle, quyền đọc thư mục hoặc cache tệp riêng tư.

Đây cũng là lý do không cần “dọn tệp upload” khi đóng demo: bài không ghi tệp đính kèm ra đĩa. Tệp HTML do bạn lưu để mở bài học là một vật khác với File trong bộ nhớ.

## 7. Đọc kết quả kiểm thử đúng phạm vi

Nút kiểm tra chạy các nhóm sau:

1. Byte ASCII, byte UTF-8 và hai ranh giới kích thước.
2. Trường lặp, `set`, metadata và boundary của Request.
3. Round-trip multipart trong bộ nhớ và trạng thái body đã đọc.
4. Tám fixture kết quả, mỗi fixture kiểm tra lúc chờ, bước hoàn tất, kết quả và giải phóng.
5. Hủy rồi chạy lại.
6. Bắt đầu kép và adapter trả lượt cũ muộn sau lượt mới.

**Kết quả dự kiến:** `60 assertion PASS; chỉ logic và Web API trong bộ nhớ; 0 thao tác mạng.` Nếu môi trường thiếu một Web API cần thiết, hãy đọc lỗi thay vì coi đó là lỗi HTTP. Không bỏ kiểm tra để ép thành PASS.

Bài không dùng Node thay cho trình duyệt để chứng minh hành vi upload. Có thể chạy phần logic trong một runtime có Web API tương ứng để kiểm tra thuật toán, nhưng đó chỉ là bằng chứng của runtime ấy.

| Bằng chứng | Có thể xác nhận | Không xác nhận |
| --- | --- | --- |
| Kiểm tra logic | Nhánh kết quả, token, giới hạn fixture | Socket, máy chủ, upload thật |
| Request/FormData trong runtime | Mã hóa/đọc multipart của runtime đó | Hành vi mọi browser hoặc HTTP proxy |
| Xem HTML | Cấu trúc nút, nhãn, status được viết ra | Khả năng dùng bàn phím/AT thực tế |
| Kiểm tra chuẩn | Ý nghĩa API và thuật ngữ | Mức hỗ trợ của phiên bản thiết bị cụ thể |

**Chưa kiểm thử bằng demo này:** truyền tải native trong trình duyệt, upload progress native, CORS, xác thực, máy chủ, lưu trữ, quét nội dung, băng thông, hiệu năng/bộ nhớ với tệp lớn, bàn phím và công nghệ hỗ trợ. Không ghi các mục này thành PASS chỉ vì bộ kiểm tra offline thành công.

Giới hạn 100 vòng của `waitFor` chỉ thuộc bộ kiểm tra, giúp phát hiện kiểm tra bị mắc chờ. UI không dùng polling này. `setTimeout(..., 0)` ở đó là cách nhường lượt thực thi, không phải mô phỏng tốc độ mạng.

## 8. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| UI hiện 100% ngay sau tạo FormData | Gộp chuẩn bị với truyền nên UI khẳng định việc chưa xảy ra | Chỉ ghi “đã chuẩn bị”, không có % |
| Multipart không đọc được | Tự đặt Content-Type thiếu boundary nên bên đọc không tách đúng các phần | Bỏ header tự đặt; tạo Request mới |
| Mất một tag | Dùng set hoặc object đơn trị nên mất một giá trị và sai hợp đồng | Dùng append và getAll đúng hợp đồng |
| Kích thước tiếng Việt lệch dự đoán | Lấy string.length thay byte nên kiểm tra hạn mức sai với UTF-8 | Dùng file.size; kiểm tra fixture Unicode |
| 202 bị báo hoàn tất | Chỉ dựa response.ok nên đánh đồng tiếp nhận với xử lý hoàn tất | Giữ queued là trạng thái chưa xong |
| JSON parse xong nhưng UI sai | Không kiểm schema/status kết hợp nên dữ liệu sai vẫn được coi là hợp lệ | Kiểm tra giá trị và dạng ID đã thỏa thuận |
| Kết quả cũ thay mất lượt mới | Chỉ abort, không kiểm quyền sở hữu nên adapter không hợp tác vẫn ghi đè UI | Thu hồi token rồi kiểm sau await |
| Hủy xong không chạy lại được | Adapter không giải phóng ticket nên lượt sau bị coi là đang bận | Dọn listener và ticket đúng một lần |

Một mẹo gỡ lỗi hữu ích: xem tên phase và kết quả kiểm tra, không sửa bằng cách thêm timer “cho chậm lại”. Race condition cần quy tắc sở hữu, không cần một khoảng đợi may rủi.

## 9. Bài thực hành

Mỗi bài chỉ sửa bản HTML cục bộ của bạn. Giữ nguyên phạm vi: dữ liệu tổng hợp nhỏ, adapter offline, không thêm API truyền mạng, không chọn tệp thật hoặc nhận địa chỉ tùy ý.

### Bài 1. Giữ một trường nhiều giá trị

Thêm tag thứ ba `practice`. Sửa hợp đồng và kiểm tra entry list sao cho thiếu tag, tag sai thứ tự hoặc tag thừa đều bị chặn. Không thay FormData bằng JSON.

<details>
<summary>Gợi ý và đáp án</summary>

Cần đổi đồng bộ cả nơi tạo và nơi kiểm tra. Có sáu entry vì thêm một trường.

```js
// Trong prepare, sau hai tag cũ:
form.append("tag", "practice");

// Trong inspectOffline:
// entries.length phải bằng 6.
// Điều kiện tags phải thành:
const validTags = tags.length === 3 &&
  tags[0] === "demo" &&
  tags[1] === "offline" &&
  tags[2] === "practice";
```

Dùng `!validTags` trong nhánh lỗi và sửa kiểm tra expected. Thêm một kiểm tra âm: tạo FormData mới rồi `set("tag", "one")`, đưa vào Request mới và xác nhận `inspectOffline` reject.

Không chỉ sửa `entries.length`. Một entry thừa tên khác vẫn có thể làm tổng số đúng nhưng hợp đồng tag sai. Các điều kiện theo từng tên phải còn nguyên.

</details>

### Bài 2. Kiểm tra đúng ranh giới 128 byte

Thêm mẫu tổng hợp đúng 128 byte. Nó phải qua chuẩn bị; 129 byte vẫn bị chặn. Sau đó kiểm tra mẫu tiếng Việt mà không đo bằng `length`.

<details>
<summary>Gợi ý và đáp án</summary>

Thêm `boundary: "x".repeat(LIMIT)` vào `texts` và option tương ứng nếu muốn dùng từ UI.

```js
const atBoundary = syntheticFile("boundary");
if (atBoundary.size !== LIMIT) throw new Error("Sai fixture ranh giới.");
const prepared = prepare("boundary"); // Không throw.
if (prepared.summary.size !== 128) throw new Error("Sai giới hạn.");
```

Với Unicode, đối chiếu `new TextEncoder().encode(text).byteLength` với `file.size` của cùng chuỗi. Hai kết quả phải bằng nhau trong fixture này. Đừng đổi tên tệp thành đường dẫn hay dùng nguồn dữ liệu ngoài.

</details>

### Bài 3. Thêm trường hợp HTTP ok nhưng hợp đồng sai

Tạo fixture `statusMismatch`: status `200` nhưng body giống `stored`. Dự đoán phase trước khi chạy. Có nên tự sửa thành stored không?

<details>
<summary>Gợi ý và đáp án</summary>

Kết quả phải là `invalid-result` vì hợp đồng bài yêu cầu cặp `201 + state stored + receiptId hợp lệ`.

```js
// Thêm tên vào SCENARIOS và option nếu dùng UI.
// Thêm case trong fixtureResponse:
case "statusMismatch":
  return json(200, { state: "stored", receiptId: "draft-001" });
```

Không sửa `classify` để fixture sai “chạy được”. Thêm vào danh sách bảng kiểm thử `["statusMismatch", "invalid-result"]`. Đây là kiểm tra hợp đồng ứng dụng mẫu, không phải khẳng định mọi API đều cấm status 200 cho trạng thái có tên stored.

</details>

### Bài 4. Kết quả cũ đến sau khi hủy

Viết hai adapter ticket A và B không hợp tác với abort. Chạy A, hủy A, chạy B. Cho B trả queued rồi A trả stored. UI cuối cùng phải là gì? Kiểm tra thêm tình huống A reject thay vì resolve.

<details>
<summary>Gợi ý và đáp án</summary>

UI cuối cùng vẫn là queued của B. Bộ kiểm tra công bố đã có nhánh A resolve muộn. Để kiểm tra reject muộn, lưu cả hai hàm của Promise:

```js
const jobs = [];
const transport = {
  run: () => new Promise((resolve, reject) => {
    jobs.push({ resolve, reject });
  })
};
const states = [];
const app = createController(transport, state => states.push(state.phase));
const a = app.start("ascii", "stored");
app.cancel();
const b = app.start("unicode", "queued");
jobs[1].resolve(fixtureResponse("queued"));
await b;
jobs[0].reject(new TypeError("Lỗi fixture đến muộn"));
await a;
if (app.state().phase !== "queued") throw new Error("Lượt A ghi đè B.");
```

Đoạn đáp án chạy trong cùng module với demo hoặc trong một hàm async của nó. Lỗi đến muộn được `catch` của lượt A tiếp nhận nhưng không còn quyền publish. Không bỏ catch chỉ vì đã abort.

</details>

### Bài 5. Sửa một thông báo gây hiểu nhầm

Một đồng đội đổi nhãn chờ thành “Đã gửi 8/8 byte, đang lưu máy chủ”. Hãy viết lại câu đúng với bằng chứng hiện tại, đồng thời liệt kê hai kiểm chứng còn thiếu nếu đây là sản phẩm có mạng.

<details>
<summary>Gợi ý và đáp án</summary>

Câu phù hợp: “Đã chuẩn bị tệp tổng hợp 8 byte; đang chờ kết quả của adapter mô phỏng. Không có dữ liệu truyền mạng.”

Hai kiểm chứng còn thiếu, có thể chọn:

- Bằng chứng từ cơ chế truyền thực về số byte request body, không lấy số byte đọc nguồn làm thay thế.
- Phản hồi nghiệp vụ được xác thực theo hợp đồng cho biết bản ghi đã được tiếp nhận/lưu ở mức nào.

Một bản chụp UI hoặc callback tùy biến trong adapter không chứng minh cả hai điều đó. Không cần và không được thêm upload thật để hoàn thành bài tập này.

</details>

## 10. Câu hỏi tự kiểm tra

1. Vì sao tạo Request với FormData không đồng nghĩa đã gửi tệp?
2. Tệp 8 byte có làm toàn bộ multipart body dài đúng 8 byte không?
3. Vì sao `onStage` trong demo không chứng minh fetch có upload callback?
4. Hai Response cùng `ok === true` có thể tạo hai kết quả UI khác nhau không?
5. Hủy tại UI bảo đảm được điều gì trong mô hình token, và không bảo đảm điều gì với máy chủ?
6. Bộ kiểm tra offline PASS có chứng minh trải nghiệm với trình đọc màn hình tốt không?

<details>
<summary>Đáp án ngắn</summary>

1. Request là đối tượng mô tả; demo chưa gọi một cơ chế truyền nào. Tạo body và header trong bộ nhớ không khởi động upload.
2. Không. Multipart còn metadata, trường văn bản và các dấu phân cách.
3. Đó là callback do chương trình tự định nghĩa trong hợp đồng adapter. Nó báo giai đoạn của mô phỏng, không phải thành viên RequestInit và không có bằng chứng byte truyền.
4. Có. Chẳng hạn stored, queued và rejected đều có thể thuộc nhánh HTTP ok của hợp đồng mẫu. Vì vậy phải kiểm tra cặp status và dữ liệu thay vì chỉ nhìn ok.
5. Bảo đảm kết quả lượt cũ không ghi đè UI mới khi kiểm token đúng; không chứng minh hoàn tác hoặc chưa ghi ở máy chủ.
6. Không. Cần kiểm tra native với người dùng/công nghệ hỗ trợ và môi trường đích phù hợp.

</details>

## 11. Checklist nghiệm thu

- [ ] Đối chiếu từng nhãn UI với đúng giai đoạn: chuẩn bị, truyền, phản hồi hoặc nghiệp vụ.
- [ ] Mọi con số tiến độ, nếu có, nêu rõ nguồn đo, đơn vị và điều kiện biết tổng.
- [ ] Không biến byte đọc nguồn thành byte upload.
- [ ] Không tự đặt multipart boundary không khớp body.
- [ ] Giữ đúng ngữ nghĩa trường lặp và tệp.
- [ ] Trong bài, chặn 0 và 129 byte; xác nhận 1 và 128 byte thuộc khoảng hợp lệ 1–128.
- [ ] Kiểm tra HTTP và schema theo hợp đồng, không chỉ parse JSON.
- [ ] Fixture 202 + queued không hiện thông báo hoàn tất hay tự đổi sang stored.
- [ ] Hủy tài nguyên và thu hồi quyền UI là hai bước riêng.
- [ ] Chặn kết quả muộn sau khi người dùng đổi lượt.
- [ ] Không có retry tự động; chạy lại fixture vẫn chỉ tạo dữ liệu tổng hợp trong bộ nhớ.
- [ ] Ghi riêng kết quả logic/runtime và các mục native, upload, CORS, bàn phím, AT chưa kiểm thử.

Checklist này là công cụ rà thiết kế, không phải chứng nhận bảo mật, khả năng truy cập hay khả năng tương thích.

**Điểm chốt:** chuẩn bị đúng FormData là một việc; quan sát truyền tải là việc khác; xác nhận nghiệp vụ lại là việc thứ ba. Giao diện tốt nói rõ đang biết điều nào, thay vì làm một thanh phần trăm đẹp nhưng không có bằng chứng.

## 12. Tài liệu tham khảo

Các nguồn chuẩn đã được đối chiếu cho ý nghĩa API và trạng thái; mã fixture, hợp đồng receipt/job và bộ kiểm tra trong bài là thiết kế riêng của phòng thực hành.

- [WHATWG Fetch: RequestInit](https://fetch.spec.whatwg.org/#requestinit), phân biệt bề mặt JavaScript với thuật toán nội bộ.
- [WHATWG Fetch: BodyInit extraction](https://fetch.spec.whatwg.org/#concept-bodyinit-extract), body FormData và media type.
- [WHATWG XMLHttpRequest: FormData](https://xhr.spec.whatwg.org/#interface-formdata), danh sách trường và các phương thức.
- [WHATWG XMLHttpRequest: ProgressEvent](https://xhr.spec.whatwg.org/#interface-progressevent), kiểu số liệu tiến độ.
- [W3C File API: File](https://w3c.github.io/FileAPI/#file-section), dữ liệu và metadata tệp.
- [WHATWG HTML: progress](https://html.spec.whatwg.org/multipage/form-elements.html#the-progress-element), trạng thái xác định/chưa xác định.
- [RFC 9110: 202 Accepted](https://www.rfc-editor.org/rfc/rfc9110.html#name-202-accepted), tiếp nhận chưa đồng nghĩa hoàn tất.

