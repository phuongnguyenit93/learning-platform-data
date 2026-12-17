# Xử lý Vary, query string và biến thể tài nguyên

> **Trọng tâm bài học:** Nhìn một phản hồi như một biểu diễn có điều kiện chọn, không chỉ là một chuỗi nằm dưới tên URL. **Nguyên tắc cốt lõi:** Giữ những chiều làm thay đổi nội dung trong hợp đồng khóa; một lần không tìm thấy còn trung thực hơn việc trả nhầm biến thể.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt URL của tài nguyên, các tham số truy vấn và những request header tham gia chọn biểu diễn.
2. Giải thích vai trò của `Vary` bằng cách so request đã lưu với request đang tra, không so ngôn ngữ đang hiển thị trên màn hình.
3. Dự đoán hit/miss cho các biến thể công khai theo ngôn ngữ, dạng trình bày, trang và thứ tự sắp xếp.
4. Thiết kế một quy tắc chuẩn hóa query nhỏ, có hợp đồng, dùng nhất quán ở cả đầu ghi lẫn đầu đọc và không làm mất tham số chưa hiểu.
5. Tách đối chiếu khóa khỏi kiểm tra độ mới, lỗi đầu vào và chính sách xử lý khi thiếu bản phù hợp.
6. Viết kiểm thử cho trường thiếu, trường rỗng, nhiều chiều biến thể, cập nhật đúng biến thể và thay đổi hợp đồng `Vary`.

## 1. Một đường dẫn, nhiều câu trả lời hợp lệ

Một danh mục bài học công khai có thể có trang một và trang hai. Mỗi trang lại có bản tiếng Việt và tiếng Anh, cách sắp xếp theo tiêu đề hoặc thời lượng, cách trình bày đầy đủ hoặc gọn. Những bản này không phải dữ liệu cá nhân. Tuy nhiên, đổi chúng cho nhau vẫn là lỗi sản phẩm: người học bấm trang hai mà thấy trang một, hoặc chọn tiếng Anh nhưng đọc được bản tiếng Việt.

Hãy đặt ba câu hỏi riêng:

- **Đang hỏi phần dữ liệu nào?** Trong bài, `page` và `order` nằm ở query string.
- **Cần biểu diễn nào của phần đó?** Ngôn ngữ và dạng trình bày được mô tả bằng request header tổng hợp.
- **Bản đã có còn được dùng không?** Đây là câu hỏi độ mới và chính sách sản phẩm, không được giải quyết chỉ bằng so khóa.

Bài này tập trung hai câu hỏi đầu. Tất cả bản ghi, URL, header và nội dung đều là dữ kiện tổng hợp, có giới hạn, nằm trong RAM. Không có tài khoản, cookie, token, dữ liệu người dùng, request mạng hoặc thao tác lên CacheStorage của trình duyệt.

### 1.1. Từ vựng dùng nhất quán

| Tên | Ý nghĩa trong bài | Không được suy ra |
| --- | --- | --- |
| Resource URL | Địa chỉ được mô hình dùng để chia nhóm tra cứu | Mọi request đến cùng path nhận cùng nội dung |
| Query | Phần sau dấu `?`, như `page=1&order=title` | Chỉ là trang trí, bỏ đi cũng không sao |
| Representation | Một biểu diễn cụ thể, như nội dung Việt của trang một | Toàn bộ mọi biến thể của tài nguyên |
| Stored request | Request đi kèm phản hồi khi ghi | Request bất kỳ có cùng URL |
| `Vary` | Metadata trên phản hồi, chỉ ra request header liên quan | Giá trị ngôn ngữ hoặc một lệnh đổi giao diện |
| Hit | Tìm thấy bản phù hợp theo hợp đồng so khớp | Bản mới nhất hoặc bảo đảm được lưu bền vững |
| Miss | Không có bản phù hợp trong phạm vi tra | Mạng lỗi, nguồn không tồn tại hoặc người dùng sai |
| Lỗi hợp đồng | Đầu vào nằm ngoài phần mô hình hiểu | Một miss có thể được chữa bằng nới quy tắc |

Một hợp đồng tốt cho phép trả lời vì sao chọn một bản. Nếu chẩn đoán duy nhất là “có gì đó trong cache”, ứng dụng chưa có cơ sở để hứa nội dung đúng.

## 2. Nối mô hình với nền tảng thật

### 2.1. `Vary` được gửi trên response, nhưng nói về request

Khi một phản hồi khai báo `Vary: Accept-Language`, thông tin cần đối chiếu là giá trị header đó ở **request đã lưu cùng phản hồi** và **request đang tra**. Không lấy `Content-Language` của response rồi so trực tiếp với ngôn ngữ UI. `Vary` có thể nêu nhiều field; khi đó không được chỉ kiểm field đầu tiên. Tên field không phân biệt hoa thường; không vì vậy mà được tự viết thường, đổi thứ tự hoặc diễn giải mọi giá trị header như một ngôn ngữ thương lượng. [RFC 9110, mục Vary](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.5)

Ví dụ dữ kiện của bài:

| Bản đã ghi | URL | Header của request đã ghi | Metadata của response | Body giả |
| --- | --- | --- | --- | --- |
| A | `/catalog?page=1&order=title` | `Accept-Language: vi` | `Vary: Accept-Language` | `vi/p1/title` |
| B | cùng URL với A | `Accept-Language: en` | cùng khai báo | `en/p1/title` |
| C | `/catalog?page=2&order=title` | `Accept-Language: vi` | cùng khai báo | `vi/p2/title` |

Request tiếng Việt ở trang một phù hợp A; không phù hợp B hoặc C. Ba bản đều hợp lệ, nhưng không thể thay thế nhau cho cùng câu hỏi.

### 2.2. Không trộn thuật toán HTTP cache với Cache API

HTTP caching có quy tắc tái sử dụng, độ mới và xác thực lại. Trong HTTP caching, `Vary` tham gia lựa chọn phản hồi theo các field của request gốc; field vắng chỉ khớp một field cũng vắng sau các chuẩn hóa hợp lệ của giao thức. Các quy tắc của HTTP không biến một phép tra Cache API thành toàn bộ máy quyết định HTTP cache. [RFC 9111, mục 4.1](https://www.rfc-editor.org/rfc/rfc9111.html#section-4.1)

Đối với Cache API, bộ tùy chọn tra cứu mặc định không bỏ query và không bỏ `Vary`. Phép so URL không tính fragment; không có bước tự sắp xếp các tham số query theo ý nghĩa nghiệp vụ. Kết quả tra đơn là phản hồi phù hợp đầu tiên hoặc `undefined`, không phải một quá trình tự thương lượng ngôn ngữ. `Vary: *` không dùng để ghi bằng `Cache.put`. [Service Workers, Query Cache và Cache](https://w3c.github.io/ServiceWorker/#query-cache)

Đó là phần nối với đặc tả. Các mã như `VARY_CONTRACT_CHANGE`, giới hạn tám entry, danh sách field được hỗ trợ và cách chẩn đoán từng ứng viên bên dưới **do bài thiết kế**, không phải mã lỗi hay giao diện native.

### 2.3. “Cùng nghĩa” không đồng nghĩa “cùng chuỗi khóa”

Endpoint mẫu quy định `page=1&order=title` và `order=title&page=1` có cùng ý nghĩa. Đây là quyết định của endpoint, không phải kiến thức mà cache tự có.

Nếu dùng quy tắc exact của lab, hai query trên vẫn tạo hai URL khác nhau. Nếu sản phẩm chọn canonical của lab, cả hai được dựng lại theo thứ tự `page`, rồi `order`. Hai phía ghi và đọc phải dùng cùng quyết định đó.

`URLSearchParams` biểu diễn một danh sách cặp tên–giá trị; một tên có thể xuất hiện nhiều lần. Những phép sửa và serialize có thể đổi cách biểu diễn query. Vì thế, trước khi chuẩn hóa, cần biết tham số nào được phép, có được lặp không và thứ tự có ý nghĩa không. [WHATWG URL, URLSearchParams](https://url.spec.whatwg.org/#interface-urlsearchparams)

Trong bài, lặp tên hoặc có tên lạ ở chế độ canonical sẽ bị từ chối. Không có bước lặng lẽ bỏ tham số chưa hiểu rồi coi như đã bảo toàn ý nghĩa.

## 3. Hợp đồng nhỏ để quan sát được từng quyết định

### 3.1. Những thứ cố ý giữ nhỏ

- Origin tổng hợp duy nhất: `https://lesson.example.test`.
- Path duy nhất: `/catalog`.
- URL đầu vào dài tối đa 180 code unit; không nhận userinfo.
- Header đầu vào là mảng tối đa bốn cặp; chỉ hai tên `accept-language` và `x-lesson-format`.
- Mỗi giá trị header dài tối đa 64 ký tự ASCII in được hoặc tab; không có dữ liệu bí mật.
- Body là chuỗi tối đa 160 code unit, dùng làm nhãn quan sát, không phải tài liệu tải về.
- `Vary` dài tối đa 100 code unit; mô hình chỉ hiểu hai tên trên.
- Tối đa tám entry trong một instance; không có vòng lặp tăng dữ liệu để dò dung lượng.
- DTO request của lab ngầm là GET, không có method/body; không dùng nó để kết luận về request của method khác.
- Mọi API lõi của lab là đồng bộ; điều này không mô tả thời gian hoàn tất của Cache API native.

Code unit là đơn vị `String.length` của JavaScript. Bài không lấy nó làm kích thước đĩa hoặc quota. Một nhãn tiếng Việt có thể dùng số byte UTF-8 khác số code unit; ở đây giới hạn chỉ phục vụ fixture hữu hạn.

### 3.2. Hai chế độ, không có tùy chọn “cứ trả một bản”

| Chế độ | Cách tạo URL khóa | Dùng khi |
| --- | --- | --- |
| `exact` | Parse URL, bỏ fragment, giữ query như serializer của URL trả về | Chưa có hợp đồng đồng nhất query hoặc cần quan sát khác biệt |
| `canonical` | Sau bước trên, chỉ nhận đúng một `page` và một `order`; dựng lại theo thứ tự cố định | Endpoint mẫu đã cam kết hai chiều đó độc lập với thứ tự xuất hiện |

Ở canonical, `page` chỉ là `1` hoặc `2`; `order` chỉ là `title` hoặc `time`. Thiếu tên, lặp tên, tên lạ hoặc giá trị ngoài enum đều là lỗi hợp đồng. Không có fallback từ canonical lỗi sang exact rồi âm thầm báo thành công.

Mô hình không cung cấp `ignoreVary` hoặc `ignoreSearch`. Mục đích là luyện giữ đúng biến thể, không thử làm tỷ lệ hit tăng bằng cách nới câu hỏi. Một miss không sửa cấu hình, không sửa entry và không gọi nguồn ngoài.

### 3.3. Một gia đình URL có cùng danh sách chiều `Vary`

Trong lab, các entry có cùng URL khóa phải khai báo cùng tập field `Vary`. Khác thứ tự tên không tạo một hợp đồng khác. Thay từ một chiều sang hai chiều bị từ chối với `VARY_CONTRACT_CHANGE`, và state cũ được giữ.

Đây là **chính sách hẹp của lab**, không phải toàn bộ thuật toán thay thế của `Cache.put`. Chính sách này giúp người học quan sát cập nhật đúng một biến thể mà chưa phải giải bài toán đổi hợp đồng response trong một kho đã có lịch sử.

Parser `Vary` của lab cũng cố ý hẹp: từ chối một thành viên rỗng, kể cả dấu phẩy cuối. Mã `VARY_INVALID` chỉ mô tả cổng input này, không phải kết luận của một validator HTTP đầy đủ về mọi dạng danh sách được giao thức cho phép.

Nếu ứng dụng thật đổi cách nguồn chọn nội dung, hãy lập kế hoạch riêng: phiên bản cache, cách tạo lại dữ liệu công khai và tiêu chí chấp nhận. Đừng dùng tính tương thích của demo làm bằng chứng rằng các bản đã ghi theo hợp đồng cũ vẫn dùng được.

```mermaid
flowchart TD
  A[Request tổng hợp] --> B{Đúng giới hạn và phạm vi?}
  B -->|Không| C[Lỗi hợp đồng, không sửa kho]
  B -->|Có| D{Chế độ khóa}
  D -->|Exact| E[Giữ query đã serialize]
  D -->|Canonical| F{Đúng hai tên và enum?}
  F -->|Không| C
  F -->|Có| G[Dựng page rồi order]
  E --> H[Bỏ fragment và chụp header]
  G --> H
  H --> I[Chọn entry cùng URL khóa]
  I --> J{Còn ứng viên?}
  J -->|Không| K[MISS]
  J -->|Có| L[Đọc danh sách Vary của entry]
  L --> M{Các giá trị header đều khớp?}
  M -->|Không| N[Thử ứng viên tiếp theo]
  N --> J
  M -->|Có| O[HIT và trả snapshot]
  O --> P[UI báo đúng phạm vi mô phỏng]
  K --> P
```

## 4. Ví dụ hoàn chỉnh: phòng thí nghiệm biến thể trong RAM

### 4.1. Cách chạy và kết quả cần thấy

Lưu toàn bộ khối HTML sau thành một trang thử riêng. Không dán vào DevTools của trang có dữ liệu thật. Trang không dùng thư viện, ảnh, font hay tài nguyên ngoài. URL `.test` chỉ là dữ kiện để parser phân tích, không được truy cập.

1. Chọn **Việt**, bấm **Chạy ca**: body là `vi/p1/title`, size bằng 2.
2. Chọn **Anh**, bấm lại: body là `en/p1/title`, vẫn hai entry.
3. Chọn **Đổi thứ tự query / exact**: kết quả `MISS`, không phải body mặc định.
4. Chọn **Đổi thứ tự query / canonical**: kết quả `HIT`, vì cả đầu ghi và đầu đọc dùng cùng quy tắc dựng URL.
5. Chọn **Hai chiều Vary**: request đầy đủ tiếng Việt chọn body `vi/full`, không lấy bản gọn.
6. Bấm **Chạy kiểm thử**: xem số assertion thực tế được hàm kiểm thử trả về.

Mỗi lần chạy ca tạo một world mới. Không cộng state của ca trước sang ca sau. Nút **Đặt lại** chỉ xóa output trên trang và không tác động cả kho mô phỏng của ca cũ, vì controller không giữ nó nữa; hoàn toàn không dọn dữ liệu trình duyệt.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Vary và query: mô hình RAM</title>
<style>
  body { max-width: 68rem; margin: 2rem auto; padding: 0 1rem;
    font: 1rem/1.6 system-ui, sans-serif; color: #17324d; }
  .notice { padding: .75rem; border: 2px solid #47658a; }
  select, button { font: inherit; margin: .3rem; padding: .4rem; }
  button:focus-visible, select:focus-visible { outline: 3px solid #9b4300; }
  pre { background: #edf3fa; padding: 1rem; overflow: auto;
    white-space: pre-wrap; overflow-wrap: anywhere; }
</style>
<h1>Vary, query và biến thể</h1>
<p class="notice">Mô hình học tập chỉ dùng RAM. Không đọc cache thật,
  không có HTTP, Service Worker hoặc dữ liệu cá nhân.</p>
<label for="preset">Ca độc lập</label>
<select id="preset">
  <option value="vi">Việt</option>
  <option value="en">Anh</option>
  <option value="missing">Không có header ngôn ngữ</option>
  <option value="empty">Thiếu khác rỗng</option>
  <option value="page">Trang hai chưa có</option>
  <option value="order-exact">Đổi thứ tự query / exact</option>
  <option value="order-canonical">Đổi thứ tự query / canonical</option>
  <option value="two-fields">Hai chiều Vary</option>
  <option value="fragment">Fragment không tạo bản mới</option>
  <option value="replace">Cập nhật bản Việt, giữ bản Anh</option>
  <option value="contract">Từ chối đổi hợp đồng Vary</option>
  <option value="star">Từ chối Vary sao</option>
</select>
<div>
  <button id="run" type="button">Chạy ca</button>
  <button id="tests" type="button">Chạy kiểm thử</button>
  <button id="reset" type="button">Đặt lại output</button>
</div>
<p id="status" role="status" aria-live="polite">Chưa chạy.</p>
<pre id="output" tabindex="0" aria-label="Kết quả mô phỏng"></pre>
<script>
(() => {
  "use strict";
  if (typeof URL !== "function" || typeof Headers !== "function") {
    globalThis.variantLesson = Object.freeze({ supported: false });
    return;
  }
  const BASE = "https://lesson.example.test";
  const PATH = "/catalog";
  const ALLOWED = Object.freeze(["accept-language", "x-lesson-format"]);
  const CASES = Object.freeze([
    "vi", "en", "missing", "empty", "page", "order-exact",
    "order-canonical", "two-fields", "fragment", "replace",
    "contract", "star"
  ]);
  function fault(code) {
    const error = new Error(code);
    error.code = code;
    throw error;
  }
  function request(query = "page=1&order=title", language = "vi", format) {
    const headers = [];
    if (language !== undefined) headers.push(["Accept-Language", language]);
    if (format !== undefined) headers.push(["X-Lesson-Format", format]);
    return { url: BASE + PATH + "?" + query, headers };
  }
  function captureRequest(input) {
    if (!input || typeof input.url !== "string" || input.url.length > 180 ||
        !Array.isArray(input.headers) || input.headers.length > 4) {
      fault("REQUEST_SHAPE");
    }
    let url;
    try { url = new URL(input.url); } catch { fault("REQUEST_URL"); }
    if (url.origin !== BASE || url.pathname !== PATH ||
        url.username !== "" || url.password !== "") fault("REQUEST_SCOPE");
    const headers = new Headers();
    for (const pair of input.headers) {
      if (!Array.isArray(pair) || pair.length !== 2 ||
          typeof pair[0] !== "string" || typeof pair[1] !== "string") {
        fault("HEADER_SHAPE");
      }
      const name = pair[0].toLowerCase();
      if (!ALLOWED.includes(name)) fault("HEADER_NAME");
      if (pair[1].length > 64 || !/^[\t\x20-\x7e]*$/.test(pair[1])) {
        fault("HEADER_VALUE");
      }
      headers.append(name, pair[1]);
    }
    const values = {};
    for (const name of ALLOWED) {
      values[name] = headers.get(name);
      if (values[name] !== null && values[name].length > 64) {
        fault("HEADER_VALUE");
      }
    }
    url.hash = "";
    return Object.freeze({ url: url.href, headers: Object.freeze(values) });
  }
  function canonicalURL(href) {
    const url = new URL(href);
    const params = url.searchParams;
    const keys = [...params.keys()];
    if (keys.length !== 2 || params.getAll("page").length !== 1 ||
        params.getAll("order").length !== 1 ||
        keys.some(key => key !== "page" && key !== "order")) {
      fault("QUERY_SHAPE");
    }
    const page = params.get("page");
    const order = params.get("order");
    if (!["1", "2"].includes(page) || !["title", "time"].includes(order)) {
      fault("QUERY_VALUE");
    }
    url.search = "";
    url.searchParams.set("page", page);
    url.searchParams.set("order", order);
    return url.href;
  }
  function captureResponse(input) {
    if (!input || typeof input.body !== "string" || input.body.length > 160 ||
        typeof input.vary !== "string" || input.vary.length > 100) {
      fault("RESPONSE_SHAPE");
    }
    const text = input.vary.trim();
    let fields = [];
    if (text !== "") {
      fields = text.split(",").map(name => name.trim().toLowerCase());
      if (fields.some(name => name === "*")) fault("VARY_STAR");
      if (fields.some(name => name === "" ||
          !/^[!#$%&'*+.^_`|~0-9a-z-]+$/.test(name))) fault("VARY_INVALID");
      if (fields.some(name => !ALLOWED.includes(name))) fault("VARY_UNSUPPORTED");
      fields = [...new Set(fields)].sort();
    }
    return Object.freeze({ body: input.body, fields: Object.freeze(fields) });
  }
  function sameFields(a, b) {
    return a.length === b.length && a.every((name, i) => name === b[i]);
  }
  function variantEqual(stored, query, fields) {
    return fields.every(name => stored.headers[name] === query.headers[name]);
  }
  function errorResult(error) {
    return { ok: false, code: error.code || "MODEL_ERROR" };
  }
  function makeCache(mode = "exact") {
    if (mode !== "exact" && mode !== "canonical") fault("MODE");
    let entries = [];
    let revision = 0;
    function keyFor(input) {
      const captured = captureRequest(input);
      return Object.freeze({
        url: mode === "canonical" ? canonicalURL(captured.url) : captured.url,
        headers: captured.headers
      });
    }
    function put(input, responseInput) {
      try {
        const query = keyFor(input);
        const response = captureResponse(responseInput);
        const family = entries.filter(entry => entry.request.url === query.url);
        if (family.some(entry => !sameFields(entry.response.fields, response.fields))) {
          return { ok: false, code: "VARY_CONTRACT_CHANGE" };
        }
        const at = entries.findIndex(entry => entry.request.url === query.url &&
          variantEqual(entry.request, query, response.fields));
        if (at < 0 && entries.length >= 8) return { ok: false, code: "CAPACITY" };
        const nextRevision = revision + 1;
        const entry = Object.freeze({ id: "entry-" + nextRevision,
          request: query, response });
        const next = entries.slice();
        if (at < 0) next.push(entry); else next[at] = entry;
        entries = next;
        revision = nextRevision;
        return { ok: true, code: "STORED", replaced: at >= 0,
          revision, size: entries.length };
      } catch (error) { return errorResult(error); }
    }
    function match(input) {
      try {
        const query = keyFor(input);
        const trace = [];
        for (const entry of entries) {
          if (entry.request.url !== query.url) {
            trace.push({ id: entry.id, code: "URL_DIFF" });
            continue;
          }
          const different = entry.response.fields.filter(name =>
            entry.request.headers[name] !== query.headers[name]);
          if (different.length !== 0) {
            trace.push({ id: entry.id, code: "HEADER_DIFF", fields: different });
            continue;
          }
          trace.push({ id: entry.id, code: "MATCH" });
          return { ok: true, code: "HIT", body: entry.response.body,
            id: entry.id, url: query.url, trace };
        }
        return { ok: true, code: "MISS", body: null, id: null,
          url: query.url, trace };
      } catch (error) { return errorResult(error); }
    }
    function snapshot() {
      return { mode, revision, entries: entries.map(entry => ({
        id: entry.id,
        request: { url: entry.request.url, headers: { ...entry.request.headers } },
        response: { body: entry.response.body, fields: [...entry.response.fields] }
      })) };
    }
    return Object.freeze({ put, match, snapshot });
  }
  function makeCase(name) {
    if (!CASES.includes(name)) fault("CASE");
    const mode = name === "order-canonical" ? "canonical" : "exact";
    const cache = makeCache(mode);
    const setup = [];
    const add = (query, body, vary = "Accept-Language") =>
      setup.push(cache.put(query, { body, vary }));
    let query = request();
    let expected = { code: "HIT", body: "vi/p1/title", size: 2 };
    if (name === "empty") {
      const absent = request(); absent.headers = [];
      add(absent, "absent");
      add(request("page=1&order=title", ""), "empty");
      query = request("page=1&order=title", "");
      expected = { code: "HIT", body: "empty", size: 2 };
    } else if (name === "two-fields") {
      const vary = "Accept-Language, X-Lesson-Format";
      add(request("page=1&order=title", "vi", "compact"), "vi/compact", vary);
      add(request("page=1&order=title", "vi", "full"), "vi/full", vary);
      add(request("page=1&order=title", "en", "compact"), "en/compact", vary);
      query = request("page=1&order=title", "vi", "full");
      expected = { code: "HIT", body: "vi/full", size: 3 };
    } else if (name === "star") {
      add(request(), "not-stored", "*");
      expected = { code: "MISS", body: null, size: 0 };
    } else {
      add(request(), "vi/p1/title");
      add(request("page=1&order=title", "en"), "en/p1/title");
      if (name === "en") {
        query = request("page=1&order=title", "en");
        expected.body = "en/p1/title";
      } else if (name === "missing") {
        query.headers = [];
        expected = { code: "MISS", body: null, size: 2 };
      } else if (name === "page") {
        query = request("page=2&order=title");
        expected = { code: "MISS", body: null, size: 2 };
      } else if (name === "order-exact") {
        query = request("order=title&page=1");
        expected = { code: "MISS", body: null, size: 2 };
      } else if (name === "order-canonical") {
        query = request("order=title&page=1");
      } else if (name === "fragment") {
        query.url += "#part-2";
      } else if (name === "replace") {
        add(request(), "vi/new");
        query = request("page=1&order=title", "en");
        expected.body = "en/p1/title";
      } else if (name === "contract") {
        add(request(), "new-contract", "Accept-Language, X-Lesson-Format");
      }
    }
    return { cache, query, setup, expected };
  }
  function runTests() {
    let count = 0;
    function check(condition, label) {
      count += 1;
      if (!condition) throw new Error("Assertion " + count + ": " + label);
    }
    const json = value => JSON.stringify(value);
    for (const name of CASES) {
      const world = makeCase(name);
      const before = json(world.cache.snapshot());
      const result = world.cache.match(world.query);
      check(result.ok && result.code === world.expected.code, name + " code");
      check(result.body === world.expected.body, name + " body");
      check(world.cache.snapshot().entries.length === world.expected.size, name + " size");
      check(before === json(world.cache.snapshot()), name + " read-only match");
    }
    const basic = makeCase("vi");
    check(basic.cache.match(request("page=1&order=title", "vi-VN")).code === "MISS",
      "not a language negotiation engine");
    const before = json(basic.cache.snapshot());
    for (const [vary, code] of [["*", "VARY_STAR"], ["Accept-Language,", "VARY_INVALID"],
        ["X-Other", "VARY_UNSUPPORTED"]]) {
      check(basic.cache.put(request(), { body: "x", vary }).code === code, code);
      check(before === json(basic.cache.snapshot()), code + " preserves state");
    }
    check(makeCase("contract").setup[2].code === "VARY_CONTRACT_CHANGE", "contract gate");
    check(makeCase("replace").cache.match(request()).body === "vi/new", "replaced vi");
    const noVary = makeCache();
    noVary.put(request(), { body: "public-neutral", vary: "" });
    check(noVary.match(request("page=1&order=title", "en")).body === "public-neutral",
      "neutral representation contract");
    const caseNames = makeCache();
    const mixed = request(); mixed.headers = [["aCcEpT-lAnGuAgE", "vi"]];
    check(caseNames.put(mixed, { body: "ok", vary: " ACCEPT-LANGUAGE " }).ok,
      "case-insensitive name");
    check(caseNames.match(request()).body === "ok", "normalized field name");
    const multi = makeCase("two-fields");
    check(multi.cache.match(request("page=1&order=title", "vi")).code === "MISS",
      "missing second field");
    check(multi.cache.put(request("page=1&order=title", "vi", "full"),
      { body: "vi/full/new", vary: "x-lesson-format, ACCEPT-LANGUAGE" }).replaced,
      "field-list order is not a new contract");
    const absent = makeCache();
    const bare = request(); bare.headers = [];
    absent.put(bare, { body: "absent", vary: "Accept-Language" });
    check(absent.match(bare).code === "HIT", "absent equals absent");
    check(absent.match(request("page=1&order=title", "")).code === "MISS",
      "empty differs from absent");
    const canonical = makeCache("canonical");
    canonical.put(request(), { body: "key", vary: "Accept-Language" });
    const raw = request("order=title&page=1");
    const original = json(raw);
    check(canonical.match(raw).code === "HIT", "canonical both boundaries");
    check(json(raw) === original, "no caller mutation");
    for (const query of ["page=1&page=2&order=title", "page=1&order=title&extra=x",
        "page=1", "Page=1&order=title"]) {
      check(canonical.match(request(query)).code === "QUERY_SHAPE", "canonical shape");
    }
    for (const query of ["page=3&order=title", "page=1&order=other"]) {
      check(canonical.match(request(query)).code === "QUERY_VALUE", "canonical value");
    }
    const mutable = request();
    const response = { body: "snapshot", vary: "Accept-Language" };
    const copied = makeCache(); copied.put(mutable, response);
    mutable.headers[0][1] = "en"; response.body = "changed";
    check(copied.match(request()).body === "snapshot", "capture input snapshots");
    const view = copied.snapshot();
    view.entries[0].response.body = "edited";
    view.entries[0].request.headers["accept-language"] = "fr";
    view.entries[0].response.fields.length = 0;
    check(copied.match(request()).body === "snapshot", "snapshot cannot edit store");
    const invalid = request(); invalid.url = BASE + "/other";
    check(copied.match(invalid).code === "REQUEST_SCOPE", "path gate");
    const invalidHeader = request(); invalidHeader.headers = [["X-Other", "x"]];
    check(copied.match(invalidHeader).code === "HEADER_NAME", "header gate");
    check(copied.put(request(), { body: "x".repeat(161), vary: "" }).code ===
      "RESPONSE_SHAPE", "body bound");
    check(copied.match(request()).body === "snapshot", "failed write preserved");
    const capacity = makeCache();
    for (let i = 1; i <= 8; i += 1) {
      check(capacity.put(request("page=" + i + "&order=title"),
        { body: "p" + i, vary: "Accept-Language" }).ok, "bounded seed");
    }
    const full = json(capacity.snapshot());
    check(capacity.put(request("page=9&order=title"),
      { body: "p9", vary: "Accept-Language" }).code === "CAPACITY", "capacity gate");
    check(full === json(capacity.snapshot()), "capacity preserves state");
    return { ok: true, assertions: count, scenarios: CASES.length };
  }
  function mount(root) {
    const names = ["preset", "run", "tests", "reset", "status", "output"];
    const nodes = Object.fromEntries(names.map(name => [name, root.getElementById(name)]));
    if (Object.values(nodes).some(node => !node)) throw new Error("MISSING_UI");
    let disposed = false;
    function show(label, value) {
      if (disposed) return;
      nodes.status.textContent = label;
      nodes.output.textContent = JSON.stringify(value, null, 2);
    }
    function onRun() {
      if (disposed) return;
      try {
        const world = makeCase(nodes.preset.value);
        const result = world.cache.match(world.query);
        show(result.code + " trong mô hình RAM", { query: world.query,
          setup: world.setup, result, snapshot: world.cache.snapshot() });
      } catch { show("Không chạy được ca mô phỏng", { code: "CASE_ERROR" }); }
    }
    function onTests() {
      if (disposed) return;
      try { show("Kiểm thử mô hình hoàn tất", runTests()); }
      catch (error) { show("Kiểm thử thất bại", { error: error.message }); }
    }
    function onReset() {
      if (disposed) return;
      nodes.status.textContent = "Chưa chạy.";
      nodes.output.textContent = "";
    }
    nodes.run.addEventListener("click", onRun);
    nodes.tests.addEventListener("click", onTests);
    nodes.reset.addEventListener("click", onReset);
    return Object.freeze({ dispose() {
      if (disposed) return;
      disposed = true;
      nodes.run.removeEventListener("click", onRun);
      nodes.tests.removeEventListener("click", onTests);
      nodes.reset.removeEventListener("click", onReset);
    } });
  }
  globalThis.variantLesson = Object.freeze({ supported: true, BASE,
    request, makeCache, makeCase, cases: CASES, runTests, mount });
})();
</script>
<script>
if (globalThis.variantLesson.supported) {
  globalThis.variantUI = globalThis.variantLesson.mount(document);
} else {
  document.getElementById("status").textContent = "Thiếu URL hoặc Headers.";
  for (const id of ["run", "tests", "reset"]) {
    document.getElementById(id).disabled = true;
  }
}
</script>
</html>
```

### 4.2. Ba quyết định thiết kế trong sản phẩm mẫu

**Thứ nhất, khóa và response được chụp thành dữ liệu của lượt ghi.** `captureRequest` tạo URL và giá trị header riêng; `captureResponse` tạo body và tập field riêng. Sửa mảng header đầu vào sau `put` không đổi ý nghĩa bản đã ghi. Trả snapshot cho UI cũng không cho UI quyền sửa array nội bộ. Đây là ranh giới sở hữu do lab đặt ra, không phải một phép xác nhận đã kiểm thử clone body native.

**Thứ hai, thay đổi hợp đồng phải dừng ở cổng trước mutation.** Mỗi lần ghi kiểm tra shape, phạm vi, `Vary`, sự thống nhất của gia đình URL và sức chứa trước khi tạo array entry mới. Ở ca `contract`, bản đầu vẫn đọc được sau thao tác bị từ chối. Nếu chỉ nhìn log lỗi mà không kiểm state, người học bỏ lỡ điều cần bảo vệ nhất: thất bại không được biến thành một bản cập nhật nửa chừng.

**Thứ ba, quyết định canonical thuộc endpoint và có hai đầu.** `makeCache("canonical")` áp quy tắc ở `put` lẫn `match`. Không viết một hàm chỉ “sửa URL lúc không tìm thấy”. Sự thống nhất có giá trị hơn mẹo tăng hit, vì người đọc có thể giải thích tại sao `page=1` không trở thành `page=2`, và tại sao tham số lạ không biến mất.

Ba quyết định đó dẫn đến đầu ra quan sát được: trang có 12 preset, một output cho từng lượt, trace chỉ ra `URL_DIFF`, `HEADER_DIFF` hoặc `MATCH`, và kiểm thử xác nhận cả body lẫn state không đổi sau đọc. Không có bước “đi lấy một bản bất kỳ” khi mất kết quả phù hợp.

## 5. Đọc code theo bất biến

### 5.1. Giá trị thiếu không phải chuỗi rỗng

`Headers.get` trả `null` khi tên không có trong danh sách. Một field tồn tại nhưng có giá trị rỗng lại cho chuỗi rỗng. Mô hình giữ cả hai trạng thái trong snapshot. Cách lấy, chuẩn hóa tên và kết hợp header thuộc API Headers; việc chỉ nhận hai tên và chặn chiều dài là chính sách của bài. [Fetch Standard, Headers](https://fetch.spec.whatwg.org/#headers-class)

Trong preset `empty`:

- Entry một được ghi với request không có header ngôn ngữ.
- Entry hai được ghi với header ngôn ngữ rỗng.
- Cả hai response cùng nêu `Accept-Language` ở `Vary`.
- Request rỗng phải chọn body `empty`, không chọn `absent`.

Không thay `null` bằng `""` trước khi so. Một phép tiện lợi ở tầng hiển thị như `value ?? ""` có thể phù hợp để điền textbox, nhưng không được âm thầm trở thành quy tắc định danh.

Đồng thời, không dùng ca này để suy ra một server sẽ phản ứng thế nào với field rỗng. Lab không có server và không thực hiện content negotiation. Nó chỉ bảo vệ hai giá trị phân biệt trong hợp đồng input đã chọn.

### 5.2. Giá trị khác không tự được thương lượng thành cùng ngôn ngữ

Fixture dùng `vi` và `en` vì chúng ngắn và dễ kiểm. `vi-VN` không tự khớp `vi` trong bộ so của lab. Một danh sách có trọng số cũng không được parser biến thành locale được chọn.

Thiết kế này có ích vì làm lộ trách nhiệm: nếu sản phẩm muốn chọn một locale được hỗ trợ, phải có bước thương lượng hoặc hợp đồng server riêng. Sau đó vẫn cần dùng request và response nhất quán. Không nên gộp công việc thương lượng vào một phép tìm entry mà người đọc tưởng là so khớp đơn giản.

Trong ứng dụng, ngôn ngữ UI, ngôn ngữ mà request biểu đạt và ngôn ngữ của body có thể là ba thời điểm khác nhau. Chuyển menu UI sang tiếng Anh không viết lại request đã lưu cho một response Việt. Vì thế, chẩn đoán biến thể nên ghi rõ dữ kiện dùng để chọn, thay vì dựa vào trạng thái giao diện hiện tại.

### 5.3. Query là một phần của hợp đồng nội dung

Ca `page` có cùng origin, path và ngôn ngữ với bản đã ghi nhưng hỏi trang hai. Kết quả `MISS` là đúng. Không có lý do nào trong hợp đồng cho phép lấy trang một thay trang hai.

Ca `order-exact` khác: hai URL được endpoint mẫu xem như cùng câu hỏi nhưng mô hình exact chưa nhận trách nhiệm chuẩn hóa. Miss ở đây là chi phí của chính sách bảo thủ, không phải sai dữ liệu. Người học có thể chấp nhận chi phí đó hoặc chuyển sang canonical sau khi công bố hợp đồng.

Cần phân biệt hai kiểu “không tối ưu”:

1. **Hai khóa cho cùng một nội dung đã được chứng minh tương đương:** có thể giảm trùng bằng một quy tắc canonical có kiểm thử.
2. **Hai nội dung khác nhau bị gom thành một khóa:** không thể xem là tối ưu vì đầu ra đã mất một chiều thông tin.

Canonical của bài chỉ giải kiểu thứ nhất trong phạm vi hai enum. Nó không nhận các URL khác, không hỗ trợ tham số lặp, không tự đổi chữ hoa của tên và không bỏ phần chưa hiểu.

### 5.4. Fragment được xử lý ở tầng URL khóa, không ở body

`captureRequest` làm việc trên một `URL` mới rồi bỏ `hash`. Request đầu vào không bị đổi. Ca `fragment` vẫn chọn bản cùng trang/query/header.

Điều này không có nghĩa vị trí cuộn hoặc trạng thái đọc của giao diện phải bị quên. Chúng có thể thuộc state UI khác. Bài chỉ không coi fragment là một chiều chọn response trong mô hình cache. Việc chia trách nhiệm giúp code tránh dùng một khóa lớn vừa làm định danh phản hồi, vừa làm toàn bộ state của trang.

### 5.5. Đọc là không sửa state

`match` trả kết quả mới và trace mới. Nó không đổi `revision`, không đánh dấu vừa dùng và không sắp xếp lại entry. Bộ test so snapshot trước và sau từng preset để chứng minh bất biến đó.

Đây cũng là lý do không triển khai LRU, timestamp truy cập hoặc cleanup ở trong `match`. Những chính sách ấy có thể có trong ứng dụng khác, nhưng sẽ khiến một bài về lựa chọn biến thể đồng thời phải chứng minh nhiều điều không cần thiết. Trước hết hãy viết một phép đọc đủ rõ; thêm chính sách vòng đời ở một ranh giới khác.

### 5.6. Hit không chứng minh freshness

Ca `replace` ghi lại bản Việt nhưng vẫn đọc đúng bản Anh. Nó chứng minh phạm vi thay thế của mô hình, không chứng minh tuổi dữ liệu. Không có `Date`, đồng hồ hay xác thực lại ở core.

Nếu sản phẩm cần giới hạn tuổi, hãy mô tả thêm dữ liệu thời gian và tiêu chí hết hạn. Chỉ sau khi thỏa cả **đúng biến thể** và **được phép dùng theo chính sách hiện tại**, UI mới có cơ sở công bố một bản như nội dung nên hiển thị. Một kiểm tra không thay thế kiểm tra còn lại.

## 6. Vary nhiều chiều và thay đổi hợp đồng

### 6.1. Hai field nghĩa là cùng thỏa hai điều kiện

Trong `two-fields`, ba entry là:

| Request ngôn ngữ | Dạng | Body |
| --- | --- | --- |
| vi | compact | vi/compact |
| vi | full | vi/full |
| en | compact | en/compact |

Request `vi/full` không chọn `vi/compact` dù field ngôn ngữ khớp. Trong trace, entry gọn bị loại với danh sách field khác. Entry đầy đủ được chọn. Request chỉ có `vi` mà không có dạng trình bày cũng không tự nhận mặc định `compact` tại tầng so khớp.

Nếu muốn mặc định, hãy tạo request với mặc định đó ở tầng dựng input trước khi ghi và đọc. Nhờ vậy, mọi call site đều nhìn thấy cùng một lựa chọn. Mặc định không nên là một ngoại lệ bí mật trong bộ so của cache.

### 6.2. Tập field khác với chuỗi trình bày danh sách

`Accept-Language, X-Lesson-Format` và danh sách đảo thứ tự tên có cùng tập chiều trong chính sách lab. `captureResponse` chuẩn hóa tên, loại trùng và sắp xếp tập đó. Nó **không** sắp xếp giá trị của `Accept-Language` hoặc đổi thứ tự query.

Ba danh sách dễ bị nhập nhầm:

- Danh sách tên field trong `Vary`: nói kiểm những chiều nào.
- Danh sách giá trị của một header: có ngữ pháp riêng.
- Danh sách cặp tên–giá trị của query: có hợp đồng endpoint riêng.

Một phép `.sort()` chỉ có ý nghĩa sau khi biết đang sắp thứ gì. Code của bài dùng sort cho tập tên field đã được kiểm tra, không dùng nó như lời giải chung cho mọi dữ liệu dạng danh sách.

### 6.3. Không có Vary là một hợp đồng trung tính, không phải sửa response cũ

Bộ test có một instance riêng lưu body `public-neutral` với danh sách `Vary` rỗng. Trong mô hình, body đó được dùng cho request có các ngôn ngữ khác nhau cùng URL. Điều này có chủ đích: dữ liệu neutral không đổi theo header.

Không suy ngược rằng response tiếng Việt có thể được coi neutral chỉ vì muốn dùng lại. Nội dung, metadata và cách nguồn chọn biểu diễn phải thống nhất. Khi không hiểu metadata của một nguồn mới, dừng hoặc coi đó là dữ liệu chưa hỗ trợ; không sửa metadata để làm đầu vào lọt qua cổng.

Ca neutral chỉ sử dụng nhãn công khai do bài tự tạo. Không có nội dung tài khoản, quyền truy cập hoặc chia sẻ dữ liệu giữa người dùng trong bất kỳ fixture nào.

### 6.4. Vì sao lab chặn đổi tập Vary trong cùng gia đình?

Giả sử gia đình đang có hai biến thể theo ngôn ngữ, rồi một lần ghi mới yêu cầu thêm chiều format. Lúc này cần trả lời:

- Các entry cũ thiếu chiều mới còn được dùng trong trường hợp nào?
- Có một bản mặc định thật sự độc lập format hay chỉ là một bản cũ chưa có metadata?
- Khi cùng một query có nhiều ứng viên, thứ tự lưu còn mang ý nghĩa gì?
- Người gọi có đang ghi và tra cùng phiên bản hợp đồng không?

Thay vì đoán, lab từ chối. Nó không xóa hai entry cũ, không ghi một nửa gia đình mới và không tuyên bố đã migration. Đây là một lựa chọn kiến trúc có thể kiểm chứng ngay bằng snapshot.

Ứng dụng thật có thể chọn chiến lược khác, nhưng phải chịu trách nhiệm trả lời các câu hỏi trên. Đừng dùng tên method giống native để che việc đã thay chính sách của sản phẩm.

## 7. Một lớp dựng query thuần dữ liệu

Có lúc UI không cần nhận URL tùy ý. Nó chỉ có hai select: trang và cách sắp xếp. Khi ấy nên dựng URL từ DTO đã kiểm tra thay vì nhận chuỗi rồi đoán ý nghĩa.

Khối sau chỉ dựng request tổng hợp của lab. Nó không đọc vị trí hiện tại của trình duyệt, không mở tab và không gọi mạng. Chạy sau khối HTML ở môi trường thử riêng hoặc từ các hàm đã trích vào Node.

```js
function requestFromControls(input) {
  if (!input || Object.keys(input).length !== 3 ||
      Object.keys(input).some(key => !["page", "order", "language"].includes(key)) ||
      !["1", "2"].includes(input.page) ||
      !["title", "time"].includes(input.order) ||
      !["vi", "en"].includes(input.language)) {
    return { ok: false, code: "INVALID_CONTROLS" };
  }
  const params = new URLSearchParams();
  params.set("page", input.page);
  params.set("order", input.order);
  return { ok: true, request: variantLesson.request(params.toString(), input.language) };
}
const built = requestFromControls({ page: "2", order: "time", language: "en" });
console.assert(built.ok && built.request.url.endsWith("?page=2&order=time"));
console.assert(requestFromControls({ page: "3", order: "time", language: "en" }).ok === false);
console.assert(requestFromControls({ page: "1", order: "title", language: "vi", extra: "x" }).ok === false);
```

Đây là canonical **theo cấu trúc đầu vào**, không phải hàm sửa mọi URL của ứng dụng. Khi thêm một chiều mới, DTO và test phải được cập nhật. Nếu quên cập nhật, một lỗi rõ ràng tốt hơn việc chiều mới biến mất khỏi khóa.

Không lấy `Object.entries(input)` rồi gửi tất cả field vào query. DTO của UI có thể chứa nhãn hiển thị, trạng thái mở panel hoặc giá trị chỉ có ích trong một lượt tương tác. Hợp đồng nhỏ giúp tách dữ liệu chọn nội dung khỏi state trình bày.

### 7.1. Một ma trận thiết kế trước khi cài đặt

| Chiều | Giá trị fixture | Ảnh hưởng body? | Vị trí trong hợp đồng bài |
| --- | --- | --- | --- |
| page | 1, 2 | Có | Query |
| order | title, time | Có | Query |
| language | vi, en | Có | Request header và Vary |
| format | compact, full | Chỉ ở ca hai chiều | Request header và Vary |
| fragment | part-2 | Không chọn body | Bỏ ở URL khóa |
| text của nút | Chạy ca | Không | DOM, không lưu trong entry |
| vị trí focus | Một control | Không | Hành vi UI, không phải khóa |
| nội dung test report | Số assertion | Không | Output của lần chạy |

Ma trận là một bản cam kết cho endpoint mẫu, không phải quy tắc chung áp dụng cho mọi website. Với endpoint khác, một tham số nhìn vô hại vẫn có thể có ý nghĩa. Khi chưa có cam kết tương đương, giữ nguyên hoặc từ chối thay vì lược bỏ.

## 8. Ma trận quan sát và kiểm chứng

### 8.1. Kết quả của 12 ca độc lập

| Ca | Kỳ vọng | Điều được bảo vệ |
| --- | --- | --- |
| vi | HIT, `vi/p1/title`, size2 | Chọn đúng field ngôn ngữ |
| en | HIT, `en/p1/title`, size2 | Không lấy ứng viên đầu chỉ vì cùng URL |
| missing | MISS, body null, size2 | Không tự điền ngôn ngữ vào request tra |
| empty | HIT, `empty`, size2 | Rỗng khác thiếu |
| page | MISS, size2 | Giữ query chọn dữ liệu |
| order-exact | MISS, size2 | Không tự chuẩn hóa khi chưa nhận hợp đồng |
| order-canonical | HIT, size2 | Hai đầu dùng cùng canonical |
| two-fields | HIT, `vi/full`, size3 | Mọi chiều đã khai báo đều được xét |
| fragment | HIT, size2 | Fragment không tạo biến thể response trong lab |
| replace | HIT bản Anh, size2 | Cập nhật bản Việt không đổi bản Anh |
| contract | Bước ghi bị chặn, bản Việt cũ còn | Không đoán migration metadata |
| star | Ghi bị chặn, MISS, size0 | Đầu vào không được hỗ trợ không lọt vào kho |

Trong mọi ca, snapshot trước và sau `match` phải như nhau. Một kết quả đúng body nhưng làm đổi revision trong phép đọc vẫn vi phạm thiết kế của bài.

### 8.2. Chạy bộ test từ code đã lưu

Core đã chứa `runTests`. Không cần tạo tải hoặc thay URL. Sau khi trang thử chạy, có thể gọi qua nút. Khi kiểm tra logic bằng Node, trích đúng script lõi từ bản Markdown đã lưu vào một context có `URL` và `Headers`, rồi gọi chính hàm đó; không chép lại một phiên bản core khác.

Bộ test công bố kiểm:

- Mỗi preset có đúng code, body và số entry; đọc không mutation.
- Tên field khác kiểu chữ vẫn đúng, giá trị ngôn ngữ không tự thương lượng.
- `Vary` bị parser hẹp của lab từ chối, có field chưa hỗ trợ hoặc có sao không làm hỏng state.
- Thay phiên bản một biến thể không thay biến thể còn lại.
- Trường thiếu, trường rỗng và field thứ hai không bị nhập làm một.
- Canonical không sửa input và không bỏ dữ kiện lạ.
- Snapshot đầu vào và đầu ra không cho caller sửa kho nội bộ.
- Giới hạn tám entry là chính sách hữu hạn, không phải quota native.

Một assertion nên kiểm điều kiện có tên. Nếu chỉ `console.log` một body, người chạy vẫn phải tự nhớ kết quả mong đợi. Hàm của bài ném lỗi ở assertion đầu không đạt và trả số assertion thực sự đã qua khi hoàn tất.

### 8.3. Phân biệt bằng chứng và điều chưa thử

Bản mã lưu cùng bài đã được kiểm tra trên **Node v24.24.0**: bộ test công bố chạy qua **88 assertions / 12 preset**; thêm **175 assertions logic/biên** và **82 assertions DOM/event-shim/feature-guard** đều qua. Tám đơn vị JavaScript/script compile; toàn bộ năm lời giải và snippet dựng query thực thi được. Các bẫy theo dõi cổng mạng và kho native ghi nhận **0 lần truy cập**. Đây là bằng chứng cho đúng mã và fixture đã lưu, không phải chứng nhận Cache API native.

**Kiểm duyệt độc lập Phase 2:** Trích lại đúng mã đã lưu, bộ test công bố tiếp tục qua **88 assertions / 12 preset**. Bộ kiểm riêng qua **196 assertions logic/biên**, **44 assertions DOM/event-shim/feature-guard** và **10 assertions trong các snippet**, gồm cả năm lời giải; tám đơn vị JavaScript/script compile sạch trên Node v24.24.0. Các ca bổ sung kiểm ma trận hai chiều, header thiếu/rỗng và chuẩn hóa tên, query có encoding và tên lặp, giới hạn đầu vào, thay thế khi đủ tám entry, snapshot, dispose và thiếu API. Bẫy theo dõi cache/storage/mạng native ghi nhận **0 lần truy cập**.

Đối chiếu độc lập [thuật toán Request Matches Cached Item](https://w3c.github.io/ServiceWorker/#query-cache), RFC 9110/9111, Fetch và URL xác nhận phần diễn giải về lựa chọn biến thể; không biến chính sách gia đình `Vary` hay parser hẹp của lab thành quy tắc native. Việc đọc đặc tả và kiểm thử Node/shim là hai loại bằng chứng khác nhau; CacheStorage, HTTP cache và tương tác trình duyệt thật vẫn **NOT_TESTED**.

| Loại kiểm tra | Có thể chứng minh trong bài | Không chứng minh |
| --- | --- | --- |
| URL/Headers trong Node | Kết quả parser, header access ở runtime đó cho input nhỏ | Trình duyệt đã truy cập hoặc lưu tài nguyên |
| Test lõi RAM | Hợp đồng compare/update/gate của lab | Thuật toán Cache native, persistence hoặc quota |
| DOM/event shim | Callback gọi đúng core, text output và remove listener | Rendering, thứ tự tab, keyboard thật hoặc AT |
| Đọc đặc tả | Cách giải thích có nguồn đối chiếu | Mọi engine hiện có cùng hành vi ở mọi chi tiết |
| Parse script | Không có lỗi cú pháp trong đơn vị đã kiểm | UI hoàn chỉnh đã được chạy trong browser |

Không chạy native CacheStorage, Service Worker, HTTP cache, CORS, request mạng, eviction, restart, rendering, keyboard hoặc công nghệ hỗ trợ để viết bài. Vì thế, chúng phải được ghi **NOT_TESTED**, không chuyển thành PASS nhờ mô hình có cùng vài tên khái niệm.

Nếu sau này triển khai native, kiểm tra riêng trong môi trường thử do bạn kiểm soát, với dữ liệu công khai được phép. Giữ nguyên ranh giới bằng chứng: đọc đúng một fixture bằng mock không phải một phép đo khả năng tương tác của nhiều trình duyệt.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc lựa chọn sai | Nguyên nhân và hệ quả | Cách sửa kiểm chứng được |
| --- | --- | --- |
| Chọn tiếng Anh vẫn nhận body Việt | Chỉ so URL, bỏ chiều Vary | Chạy ca en và kiểm body, không chỉ kiểm HIT |
| Trang hai hiện nội dung trang một | Query chọn dữ liệu bị loại khỏi khóa | Giữ page; test page phải MISS trước khi có bản đó |
| Rỗng và thiếu luôn bị gộp | Dùng fallback chuỗi rỗng trước khi compare | Giữ null ở snapshot; test ca empty và absent riêng |
| Tên header khác kiểu chữ tạo hợp đồng khác | Dùng tên thô không qua chuẩn hóa field | Chuẩn hóa tên; test tên mixed-case vẫn đọc được |
| Tự xem vi-VN như vi | Trộn lựa chọn ngôn ngữ với phép so biến thể | Đặt thương lượng ở lớp riêng; lab trả MISS |
| Chỉ field đầu trong Vary được kiểm | Parser hoặc comparator bỏ các chiều còn lại | Dùng every trên tập field; test thiếu format phải MISS |
| Đảo query được sửa chỉ sau miss | Hai đầu ghi/đọc khác canonical | Chọn chế độ từ đầu và kiểm cả put lẫn match |
| Tham số lạ bị xóa rồi báo thành công | Chuẩn hóa bị dùng như phép đoán ý nghĩa | Canonical trả QUERY_SHAPE, không mutation |
| Lặp page được lấy giá trị đầu và bỏ phần còn lại | Xem query như object một giá trị | Dùng getAll/count; từ chối lặp trong hợp đồng này |
| Lỗi ghi làm mất bản cũ | Mutation xảy ra trước hết các cổng kiểm | Chuẩn bị dữ liệu trước, chỉ gán entries ở điểm chốt |
| Đổi tập Vary làm kho ở trạng thái mơ hồ | Không có kế hoạch thay hợp đồng gia đình | Lab chặn VARY_CONTRACT_CHANGE và giữ snapshot cũ |
| HIT được ghi thành “mới nhất, đã lưu offline” | Gộp matching, freshness và persistence | Chỉ báo HIT trong mô hình; kiểm các thuộc tính khác riêng |

## Bài thực hành

Mỗi bài dùng một world mới và chỉ dữ liệu tổng hợp nhỏ. Không thay mock bằng cache thật, không thêm mạng, không dùng thông tin cá nhân và không tăng kích thước để dò giới hạn. Hãy viết dự đoán trước, sau đó mới mở đáp án.

### Bài 1. Thiếu, rỗng và hai giá trị khác nhau

Tạo một cache exact mới. Ghi bốn biến thể cùng URL, cùng `Vary: Accept-Language`:

- Request thiếu header: body `none`.
- Request có giá trị rỗng: body `empty`.
- Request `vi`: body `vi`.
- Request `en`: body `en`.

Viết `fourValues()` trả mảng bốn body theo đúng thứ tự trên. Kiểm rằng size bằng 4 và revision bằng 4. Không dùng giá trị UI mặc định để bù cho request thiếu.

<details>
<summary>Mở lời giải Bài 1</summary>

```js
function fourValues() {
  const cache = variantLesson.makeCache();
  const missing = variantLesson.request(); missing.headers = [];
  const inputs = [missing,
    variantLesson.request("page=1&order=title", ""),
    variantLesson.request("page=1&order=title", "vi"),
    variantLesson.request("page=1&order=title", "en")];
  const bodies = ["none", "empty", "vi", "en"];
  inputs.forEach((req, i) => {
    const result = cache.put(req, { body: bodies[i], vary: "Accept-Language" });
    if (!result.ok) throw new Error(result.code);
  });
  const answer = inputs.map(req => cache.match(req).body);
  const state = cache.snapshot();
  if (JSON.stringify(answer) !== JSON.stringify(bodies) ||
      state.entries.length !== 4 || state.revision !== 4) {
    throw new Error("FOUR_VALUES");
  }
  return answer;
}
console.assert(JSON.stringify(fourValues()) === '["none","empty","vi","en"]');
```

Điểm quyết định là request đầu thực sự có mảng header rỗng. Truyền `undefined` cho tham số có mặc định `language = "vi"` trong helper không tạo header thiếu; vì vậy lời giải thay `headers` có chủ đích. Đây cũng là lý do phải đọc hợp đồng helper, không đoán từ tên biến.

</details>

### Bài 2. Canonical có quyền từ chối

Dùng cache canonical. Ghi bản chuẩn `page=1&order=title`, ngôn ngữ `vi`. Viết `queryMatrix()` kiểm bốn lần đọc độc lập trong cùng instance:

1. `order=title&page=1` nhận HIT.
2. `page=1&page=2&order=title` nhận QUERY_SHAPE.
3. `page=1&order=title&extra=x` nhận QUERY_SHAPE.
4. `page=3&order=title` nhận QUERY_VALUE.

Snapshot cuối phải bằng snapshot ngay sau ghi. Không “sửa” các input lỗi để chúng thành hit.

<details>
<summary>Mở lời giải Bài 2</summary>

```js
function queryMatrix() {
  const cache = variantLesson.makeCache("canonical");
  cache.put(variantLesson.request(), { body: "ready", vary: "Accept-Language" });
  const before = JSON.stringify(cache.snapshot());
  const codes = ["order=title&page=1", "page=1&page=2&order=title",
    "page=1&order=title&extra=x", "page=3&order=title"]
    .map(query => cache.match(variantLesson.request(query)).code);
  const expected = ["HIT", "QUERY_SHAPE", "QUERY_SHAPE", "QUERY_VALUE"];
  if (JSON.stringify(codes) !== JSON.stringify(expected) ||
      before !== JSON.stringify(cache.snapshot())) throw new Error("QUERY_MATRIX");
  return codes;
}
console.assert(queryMatrix()[0] === "HIT");
console.assert(queryMatrix()[3] === "QUERY_VALUE");
```

Input lặp và input có tên lạ thất bại ở cấu trúc; trang ba thất bại ở enum. Việc phân biệt mã giúp UI không giải thích mọi trường hợp như dữ liệu chưa được tải. Cả ba lỗi đều không cần một lần sửa kho để được xử lý đúng.

</details>

### Bài 3. Thêm một biến thể nhưng không tạo giá trị mặc định bí mật

Bắt đầu từ ca `two-fields`. Thêm bản `en/full` có body `en/full`. Trả body cho request đó, đồng thời kiểm request `en` thiếu format vẫn MISS. Size cuối bằng 4. Danh sách `Vary` có thể dùng thứ tự tên đảo lại nhưng không được bỏ một chiều.

<details>
<summary>Mở lời giải Bài 3</summary>

```js
function fourthVariant() {
  const world = variantLesson.makeCase("two-fields");
  const req = variantLesson.request("page=1&order=title", "en", "full");
  const write = world.cache.put(req,
    { body: "en/full", vary: "X-Lesson-Format, Accept-Language" });
  const hit = world.cache.match(req);
  const absentFormat = world.cache.match(
    variantLesson.request("page=1&order=title", "en"));
  if (!write.ok || write.replaced || hit.body !== "en/full" ||
      absentFormat.code !== "MISS" || world.cache.snapshot().entries.length !== 4) {
    throw new Error("FOURTH_VARIANT");
  }
  return hit.body;
}
console.assert(fourthVariant() === "en/full");
```

Một field thiếu không có quyền chọn compact hoặc full trong lab. Nếu UI có mặc định full, hãy dựng request với full trước khi gọi lớp truy cập. Nhờ vậy, test của lớp truy cập và điều người dùng nhìn thấy vẫn kể cùng câu chuyện.

</details>

### Bài 4. Bảo toàn khi một lần ghi bị từ chối

Tạo ca vi, lấy snapshot. Thử ghi cùng URL với `Vary: *`, sau đó thử đổi tập field thành hai chiều. Viết `preservation()` trả hai mã lỗi, đồng thời kiểm snapshot không đổi và hai body ban đầu còn đọc được.

Không tạo cơ chế thử lại, xóa kho hoặc thay metadata để hai lệnh được chấp nhận. Đề bài yêu cầu bảo toàn, không yêu cầu làm mọi input trở thành hợp lệ.

<details>
<summary>Mở lời giải Bài 4</summary>

```js
function preservation() {
  const world = variantLesson.makeCase("vi");
  const before = JSON.stringify(world.cache.snapshot());
  const one = world.cache.put(variantLesson.request(), { body: "x", vary: "*" });
  const two = world.cache.put(variantLesson.request(),
    { body: "y", vary: "Accept-Language, X-Lesson-Format" });
  const vi = world.cache.match(variantLesson.request());
  const en = world.cache.match(variantLesson.request("page=1&order=title", "en"));
  if (one.code !== "VARY_STAR" || two.code !== "VARY_CONTRACT_CHANGE" ||
      before !== JSON.stringify(world.cache.snapshot()) ||
      vi.body !== "vi/p1/title" || en.body !== "en/p1/title") {
    throw new Error("PRESERVATION");
  }
  return [one.code, two.code];
}
console.assert(preservation().join(",") === "VARY_STAR,VARY_CONTRACT_CHANGE");
```

Hai mã có nguyên nhân khác nhau. Dấu sao không thuộc đầu vào được chấp nhận cho lần ghi; đổi tập field đòi hỏi một kế hoạch hợp đồng khác trong lab. Điều chung là state đã chốt không bị sửa. Không lấy số revision làm biên nhận cho một lệnh đã thất bại.

</details>

### Bài 5. Chẩn đoán mà không làm lộ quyền sửa

Viết `diagnoseMissingFormat()` dùng ca `two-fields`, tra request `vi` thiếu format. Hàm trả:

- code MISS;
- số ứng viên bị loại vì khác header;
- revision trước và sau bằng nhau.

Sau đó sửa array trace của kết quả đã nhận. Một lần đọc mới vẫn phải MISS với trace đầy đủ. Không được trả thẳng array entries nội bộ cho UI.

<details>
<summary>Mở lời giải Bài 5</summary>

```js
function diagnoseMissingFormat() {
  const world = variantLesson.makeCase("two-fields");
  const req = variantLesson.request();
  const before = world.cache.snapshot().revision;
  const result = world.cache.match(req);
  const rejected = result.trace.filter(item => item.code === "HEADER_DIFF").length;
  result.trace.length = 0;
  const again = world.cache.match(req);
  const after = world.cache.snapshot().revision;
  if (again.code !== "MISS" || again.trace.length !== 3 ||
      rejected !== 3 || before !== after) throw new Error("DIAGNOSTIC_SNAPSHOT");
  return { code: again.code, rejected, before, after };
}
console.assert(diagnoseMissingFormat().rejected === 3);
console.assert(diagnoseMissingFormat().before === diagnoseMissingFormat().after);
```

Mỗi lần gọi hàm tạo world mới, nên hai lời gọi ở assertion cuối không cộng state. Trong một sản phẩm thật, nên so hai mốc của cùng một instance khi điều muốn chứng minh là một chuỗi thao tác. Bên trong lời giải đã thực hiện điều đó; assertion ngoài chỉ tự kiểm đầu ra của fixture xác định.

Trace có ích vì cho thấy một phần quyết định, nhưng nó không phải một khả năng ghi. Controller dùng `textContent` để vẽ JSON; không dựng HTML từ body. Mô hình không nhận dữ liệu từ nguồn ngoài, và cơ chế hiển thị cũng không cần biến nội dung thành markup để hoàn thành bài toán.

</details>

## Câu hỏi tự kiểm tra

1. `Vary` nằm trên response nhưng cần so hai tập dữ kiện nào khi tra?
2. Vì sao cùng path/ngôn ngữ mà `page=2` vẫn không được nhận body của trang một?
3. Vì sao `order-exact` MISS còn `order-canonical` HIT mà cả hai có thể đúng theo hợp đồng riêng?
4. Tại sao field thiếu không nên bị đổi thành chuỗi rỗng trước khi so biến thể?
5. Body đúng ngôn ngữ có đủ để khẳng định entry còn mới và còn sau restart không?
6. Trong bài, một lệnh đổi tập Vary bị chặn có phải bằng chứng native Cache.put luôn phát sinh cùng mã lỗi không?

<details>
<summary>Mở đáp án tự kiểm tra</summary>

1. So các giá trị request header được response nêu, giữa request đã ghi cùng entry và request đang tra. Không so trực tiếp locale UI với body hoặc Content-Language.
2. Page chọn phần dữ liệu. Query vẫn là một phần khóa; nhận trang một cho trang hai là trả sai câu hỏi, dù ngôn ngữ đúng.
3. Exact chưa đồng nhất hai chuỗi query; canonical có hợp đồng endpoint nhỏ và dựng lại cả ở ghi lẫn đọc. Không chế độ nào được tự bỏ page hoặc order.
4. Null cho biết không có field; chuỗi rỗng cho biết một field có giá trị rỗng trong snapshot. Gộp chúng làm mất dữ kiện mà hợp đồng đang dùng.
5. Không. Đúng biến thể là một điều kiện riêng. Core không có clock, không chạy persistence và không có restart; không có bằng chứng cho hai kết luận đó.
6. Không. `VARY_CONTRACT_CHANGE` là chính sách hẹp của lab. Cần đối chiếu API native và kế hoạch đổi hợp đồng riêng; tên phương thức trong mô hình không biến nó thành triển khai trình duyệt.

</details>

## Checklist trước khi xuất bản

- [ ] Nêu được phần dữ liệu do query chọn và phần biểu diễn do header chọn.
- [ ] Mỗi response được xét cùng request đã ghi, không chỉ một URL và body rời rạc.
- [ ] Có test tiếng Việt, tiếng Anh và một giá trị không tự được thương lượng.
- [ ] Giữ phân biệt field thiếu và field rỗng.
- [ ] Khi có hai field Vary, thiếu bất kỳ field cần thiết nào không nhận nhầm biến thể.
- [ ] Không dùng tỷ lệ hit như thước đo duy nhất của tính đúng.
- [ ] Canonical có hợp đồng endpoint và được áp ở hai đầu.
- [ ] Query lặp, tên lạ và giá trị ngoài enum có kết quả rõ, không bị lược bỏ ngầm.
- [ ] Ghi bị chặn bảo toàn snapshot/revision và các biến thể cũ.
- [ ] Một lần đọc không cấp quyền sửa array entries hoặc header nội bộ.
- [ ] Thông báo phân biệt HIT, MISS, lỗi hợp đồng và điều chưa kiểm về freshness/persistence.
- [ ] Ghi rõ bằng chứng Node/DOM shim không phải kiểm thử Cache native, HTTP, rendering, keyboard hoặc AT.

## Tổng kết

Một cache hữu ích không phải nơi luôn tìm ra một body. Nó là nơi có thể giải thích vì sao body đó trả lời đúng request. Trong bài, query giữ câu hỏi về trang và thứ tự; `Vary` giữ những chiều chọn biểu diễn; canonical chỉ được thêm khi endpoint đã có một cam kết nhỏ, rõ và kiểm thử được.

Điểm dừng cũng là một phần thiết kế. Thiếu biến thể trả MISS; metadata chưa được hỗ trợ trả lỗi; thay hợp đồng gia đình bị chặn mà không xóa bản cũ. Nhờ vậy, UI có thể trung thực về điều đã biết thay vì che sự thiếu dữ kiện bằng một bản trông có vẻ hợp lý.

## Tài liệu tham khảo

Các nguồn chuẩn được đối chiếu ngày **17-12-2026**. Living Standard và Editor’s Draft có thể thay đổi. Thuật toán RAM, mã lỗi, giới hạn, fixture và bài tập là thiết kế giảng dạy riêng; không phải một polyfill hay bản sao đầy đủ của Cache API.

1. [Service Workers, Query Cache và Request Matches Cached Item](https://w3c.github.io/ServiceWorker/#query-cache): điểm đối chiếu URL và các field Vary trong phép tra.
2. [Service Workers, Cache.put](https://w3c.github.io/ServiceWorker/#cache-put): giới hạn của phép ghi native, đặc biệt metadata Vary sao và body.
3. [RFC 9110, Vary](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.5): ngữ nghĩa response field chỉ ra những request field tham gia chọn biểu diễn.
4. [RFC 9111, Calculating Cache Keys with the Vary Header Field](https://www.rfc-editor.org/rfc/rfc9111.html#section-4.1): quy tắc riêng của HTTP caching; không đồng nhất với toàn bộ Cache API.
5. [WHATWG Fetch, Headers class](https://fetch.spec.whatwg.org/#headers-class): tên, giá trị và giao diện header dùng ở ranh giới snapshot.
6. [WHATWG URL, URLSearchParams](https://url.spec.whatwg.org/#interface-urlsearchparams): danh sách cặp query và các phép sửa/serialize.
7. [WHATWG DOM, EventTarget](https://dom.spec.whatwg.org/#interface-eventtarget): tham chiếu cho việc gắn/gỡ listener của controller, không phải bằng chứng đã kiểm keyboard/AT.
