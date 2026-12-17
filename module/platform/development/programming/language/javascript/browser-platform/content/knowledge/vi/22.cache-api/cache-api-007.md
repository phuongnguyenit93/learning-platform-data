# Giới hạn cache phản hồi lỗi, opaque response và tài nguyên riêng tư

> **Trọng tâm bài học:** Quyết định dữ liệu nào được phép trở thành bản sao dùng lại, thay vì xem một lời gọi ghi thành công là bằng chứng dữ liệu phù hợp để giữ. **Nguyên tắc cốt lõi:** Chỉ nhận tài nguyên công khai có hợp đồng đã biết; từ chối trường hợp không đủ khả năng quan sát, không đủ quyền lưu hoặc không còn phù hợp ở thời điểm sử dụng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt HTTP status lỗi, phản hồi kiểu `error`, phản hồi `opaque` và lỗi của thao tác ghi cache.
2. Tách quy tắc chấp nhận của Cache API khỏi chính sách công khai hẹp hơn do ứng dụng lựa chọn.
3. Giải thích vì sao `ok`, cùng origin, không gửi credentials hoặc một nhãn `public` đơn lẻ chưa đủ để kết luận được lưu dữ liệu.
4. Viết cổng quyết định có mã từ chối rõ ràng, không đọc body khi metadata đã không đạt hợp đồng.
5. Bảo toàn bản công khai cũ khi ứng viên bị từ chối, đồng thời kiểm lại quyền và thời hạn trước khi công bố bản đang có.
6. Kiểm thử bằng fixture hữu hạn và báo đúng giới hạn: mô hình RAM không chứng minh hành vi của CacheStorage, HTTP, CORS hay cơ chế lưu trữ thật.

## 1. Một mục tiêu offline nhỏ cần một ranh giới rõ

Giả sử ứng dụng học tập muốn giữ **một bản đề cương công khai** để người học có thể đọc lại. Không phải mọi thứ xuất hiện trên màn hình đều thuộc đề cương đó. Một phản hồi báo tạm thời không sẵn sàng không nên thay thế đề cương đang dùng. Một dữ kiện chưa phân loại không nên được giữ chỉ vì có dung lượng nhỏ. Một phản hồi không cho JavaScript quan sát nội dung không thể được đánh giá bằng cách đoán rằng nó giống lần trước.

Bài này chọn chính sách có chủ ý: chỉ một loại tài nguyên công khai, một kiểu nội dung văn bản nhỏ, status chính xác `200`, và thời hạn do ứng dụng tự đặt. Đây **không** phải lời khẳng định mọi ứng dụng chỉ được cache status `200`. Mục tiêu là làm một hợp đồng hẹp đến mức mỗi quyết định có thể giải thích và kiểm chứng được.

Ta sẽ xây một phòng thí nghiệm trong RAM. Mọi chuỗi đều do bài tự sinh. Từ “private” trong fixture chỉ là một giá trị enum để kiểm nhánh từ chối, không kèm nội dung riêng tư. `opaque` cũng chỉ là metadata mô phỏng; bài không tạo yêu cầu mạng để thu một phản hồi như vậy và không tìm cách đọc phần bị che.

Sản phẩm cuối bài là một trang HTML có thể chạy độc lập, gồm:

- Bộ chọn các tình huống cố định, không có ô nhập URL hoặc dữ liệu tùy ý.
- Cổng kiểm metadata trước khi gọi hàm đọc chuỗi tổng hợp.
- Một slot RAM chứa bản công khai đã chốt, tách khỏi ứng viên đang xét.
- Cổng ghi cần người học bấm cho hoàn tất để quan sát một khoảng chờ xác định.
- Lệnh thu hồi quyền của lab và đồng hồ logic để kiểm tình huống thay đổi trong khi chờ.
- Kết quả ghi không mang body, không chứa object lỗi nguyên bản và không tự chọn bản dự phòng.

Không có `fetch`, `caches`, `localStorage`, IndexedDB, cookie, service worker, tệp thật hoặc thông tin tài khoản trong đường chạy demo. Tải lại trang làm mất toàn bộ trạng thái lab.

## 2. Bốn điều không nên gọi chung là “response lỗi”

### 2.1. HTTP status không thuộc nhóm thành công

Một phản hồi có status `404` hoặc `503` vẫn là một phản hồi HTTP có cấu trúc. Nó không tự trở thành `Response.error()`. Khi làm việc với Fetch API, ứng dụng cần tách việc nhận phản hồi khỏi việc chấp nhận kết quả theo nghiệp vụ.

`response.ok` diễn đạt status thuộc khoảng thành công của HTTP, không diễn đạt rằng nội dung là đề cương công khai, schema đúng, còn hạn hay đã lưu được. Bài mẫu dùng status chính xác `200` vì hợp đồng sản phẩm đã chọn như vậy. Một phản hồi `204` cũng sẽ không đạt hợp đồng đó, dù `ok` có thể đúng.

Thí nghiệm dưới đây chỉ tạo các `Response` trong bộ nhớ. Không có yêu cầu HTTP:

```js
const missing = new Response("Public notice", { status: 404 });
const emptySuccess = new Response(null, { status: 204 });
const syntheticError = Response.error();
console.assert(missing.status === 404);
console.assert(missing.ok === false);
console.assert(missing.type === "default");
console.assert(emptySuccess.ok === true);
console.assert(syntheticError.type === "error");
console.assert(syntheticError.status === 0);
```

Các assertion trên chỉ đối chiếu thuộc tính của object tổng hợp trong runtime có hỗ trợ `Response`. Chúng không kiểm cache, HTTP hoặc hành vi phản hồi từ máy chủ. Ý nghĩa type/status/ok được đối chiếu ở [Fetch Standard: responses](https://fetch.spec.whatwg.org/#responses).

### 2.2. Kiểu `error` và Promise bị từ chối

`Response.error()` là cách tạo một object biểu diễn network error trong mô hình Fetch. Ngược lại, một thao tác bất đồng bộ bị từ chối là một nhánh điều khiển của Promise. Đừng yêu cầu mọi nhánh thất bại đều phải có một `Response` để đọc status.

Trong lab có cả hai tình huống riêng:

- `error`: một bản metadata có `type: "error"`, `status: 0`.
- `source`: cổng nguồn RAM ném một lỗi tổng hợp trước khi đưa metadata.

Cả hai đều không ghi, nhưng mã kết quả khác nhau. Sự phân biệt giúp người đọc xác định lỗi ở đầu vào hay ở cơ chế lấy đầu vào mà không ghi body hoặc thông tin nhạy cảm vào log.

### 2.3. `opaque` không phải một HTTP status bí mật để ta đoán

Một opaque filtered response cung cấp một cái nhìn giới hạn: status quan sát được là `0`, header list quan sát được rỗng và body được phơi ra là `null`. Không được suy từ đó rằng tài nguyên nội bộ rỗng, thành công, có status `200` hoặc phù hợp để lưu. `opaqueredirect` cũng là một kiểu riêng cần nhận diện. Phần lọc nằm trong hợp đồng nền tảng, không phải lời mời thử cách đọc khác. Xem [Fetch Standard: filtered responses](https://fetch.spec.whatwg.org/#concept-filtered-response-opaque).

Chính sách của bài từ chối cả `opaque`, `opaqueredirect`, `error` và type chưa biết **trước** bước đọc payload. Lab không chứa payload ẩn và không mô phỏng cơ chế che giấu của engine. Nó chỉ kiểm được bất biến: khi type không được nhận, hàm `readText` do fixture cung cấp không được gọi.

### 2.4. Lỗi ghi không thay đổi bản chất của ứng viên

Ứng viên có thể đạt mọi điều kiện của ứng dụng mà bước ghi vẫn thất bại. Khi đó cần kết quả `WRITE_FAILED`, không phải `HTTP_DENIED`, cũng không phải thông báo đã có bản offline mới.

Trong demo, bản công khai cũ còn nguyên sau lỗi ghi. Bảo toàn đó là đặc tính đã thiết kế và kiểm thử của slot RAM. Nó không tự chứng minh mức độ bền vững của trình duyệt, ổ đĩa hoặc sự sống còn sau khi đóng ứng dụng.

## 3. Cache API cho phép không đồng nghĩa ứng dụng nên lưu

### 3.1. Ba tầng câu hỏi

| Tầng | Câu hỏi cần trả lời | Ví dụ bằng chứng | Điều không được suy ra |
| --- | --- | --- | --- |
| Cơ chế nền tảng | Phương thức có nhận cặp request/response này không? | Thuật toán `put`, `add`, `addAll` | Nội dung được phép giữ theo mục đích sản phẩm |
| Chính sách ứng dụng | Loại tài nguyên và ngữ cảnh này có được lưu không? | Danh mục tài nguyên, hợp đồng dữ liệu, lựa chọn người dùng | Ghi chắc chắn thành công |
| Kết quả thao tác | Lần ghi này đã kết thúc ra sao? | Promise fulfill/reject theo adapter đã kiểm chứng | Dữ liệu sẽ tồn tại mãi hoặc phù hợp mãi |

Theo đặc tả, `Cache.put` không dùng cùng phép nhận status với `add`/`addAll`; chẳng hạn việc một status không thuộc nhóm thành công không tự là cùng một ràng buộc giữa các phương thức. `put` vẫn có các điều kiện của riêng nó, như request phù hợp, không nhận status `206`, không nhận `Vary: *`, và không nhận body không còn dùng được. Không nên thay việc đọc hợp đồng phương thức bằng một câu “put nhận mọi thứ”. [Service Workers: Cache methods](https://w3c.github.io/ServiceWorker/#cache-interface).

Cache API cũng có khả năng giữ một số opaque response theo hợp đồng nền tảng; chính sách công khai trong bài cố tình không dùng khả năng đó. Việc nền tảng có thể giữ một phản hồi không tự cung cấp bằng chứng ứng dụng cần để nhận nó.

Bài không chạy các phương thức đó. `slot.enqueue` trong code phía dưới là API học tập của ta, không phải polyfill Cache API. Nó cố tình chỉ nhận record đã qua chính sách hẹp, không tìm cách tái hiện tất cả trường hợp nền tảng cho phép.

### 3.2. `private`, `no-store` và nhãn phân loại của lab

`Cache-Control` trong HTTP có ngữ nghĩa cần được hiểu đúng: `private` không phải một lệnh cấm tuyệt đối cho mọi private HTTP cache; `no-store` cũng khác `no-cache`. Đó là các quy tắc của HTTP caching. Cache API do script quản lý không nên được xem như một bộ máy tự diễn dịch toàn bộ chính sách HTTP thay cho ứng dụng. [RFC 9111: response directives](https://httpwg.org/specs/rfc9111.html#response.cache-control).

Vì mục đích của lab chỉ là tài nguyên công khai dùng lại, ta chọn từ chối cả `private`, `no-store` và trường hợp chưa rõ. Đây là quyết định **chặt hơn** để giữ phạm vi nhỏ, không phải cách diễn giải thay thế RFC.

Các field `privacy`, `cacheRule`, `vary` trong fixture là enum do bài đặt. Chúng không phải thuộc tính có sẵn trên `Response`, không phải parser header và không phải lời chứng nhận có thể tin chỉ vì nó đến trong một JSON bất kỳ. Ứng dụng thật cần một hợp đồng tài nguyên đã xác định và phải giải quyết ngữ cảnh người dùng, biến thể, phản hồi và đường phục vụ ở các tầng phù hợp. Bài này không cung cấp adapter native cho công việc đó.

### 3.3. Bốn phép suy luận phải tránh

1. **Cùng origin nên công khai.** Origin mô tả một ranh giới nền tảng; nó không tự phân loại nội dung.
2. **Không gửi credentials nên không có dữ liệu riêng.** Đây không phải một phép chứng minh phân loại nội dung.
3. **Status `200` nên đã lưu được.** Nó chưa nói gì về quyền lưu, schema, thời hạn hoặc kết quả ghi.
4. **Không thấy dấu hiệu riêng tư nên được giữ.** Thiếu bằng chứng không thay cho bằng chứng được phép giữ.

Trong lab, `resource === "outline"` phải khớp danh mục cố định, metadata phải đạt mọi điều kiện, payload phải đúng hợp đồng nhỏ và quyền lab phải còn hiệu lực. Không có nhánh mặc định “cứ lưu rồi xử lý sau”. Tối thiểu hóa dữ liệu là một quyết định từ đầu đường đi, không chỉ một lệnh dọn cuối đường đi. [W3C Privacy Principles: data minimization](https://www.w3.org/TR/privacy-principles/#data-minimization).

## 4. Hợp đồng cụ thể của phòng thí nghiệm

### 4.1. Đầu vào và đầu ra

Danh mục chỉ có tài nguyên `outline`. Request mô phỏng phải có đúng ba field `resource`, `method`, `credentials`, với giá trị `outline`, `GET`, `omit`. Các giá trị này chỉ phục vụ hợp đồng lab, không thực hiện yêu cầu mạng.

Metadata mô phỏng phải có đúng bảy field. Chỉ tổ hợp sau được xét tiếp:

| Field | Giá trị nhận trong lab | Lý do chọn phạm vi này |
| --- | --- | --- |
| `type` | `basic`, `cors` hoặc `default` | Bài cần một loại có thể đối chiếu hợp đồng, không nhận loại bị che hoặc chưa biết |
| `status` | `200` | Đúng loại tài liệu mà sản phẩm mẫu cam kết |
| `privacy` | `public` | Danh mục học tập không có nhánh lưu nội dung riêng |
| `cacheRule` | `public` | Không đoán khi dữ kiện enum nói cấm hoặc chưa rõ |
| `vary` | `none` | Không triển khai chọn biến thể trong một slot |
| `bodyState` | `fresh` | Đây là trạng thái mô phỏng do nguồn kiểm soát |
| `mime` | `text/plain` | Giữ payload và bộ kiểm thử đủ nhỏ |

Một payload đạt hợp đồng phải là chuỗi ASCII in được, dài từ 1 đến 96 ký tự. Do giới hạn ASCII, số ký tự trong hợp đồng này cũng là số byte UTF-8 của chuỗi. Không dùng suy luận đó cho văn bản tiếng Việt hoặc Unicode bất kỳ. Nội dung trả về từ fixture là nhãn công khai như `Public outline v2`, không phải nội dung người học nhập.

Record đã ghi có version `1`, resource, epoch quyền lab, thời điểm nhận ứng viên, hạn sử dụng và text. TTL của lab là **20 nhịp logic**, không phải 20 giây. `now < expiresAt` còn hạn; đúng biên `now === expiresAt` là hết hạn. Đây là quy tắc sản phẩm tự đặt, không phải thuật toán tuổi HTTP của RFC 9111.

### 4.2. Các mã kết quả có ý nghĩa hẹp

- `STORED_RAM`: slot RAM đã thay record trong lần chạy này.
- `REQUEST_DENIED`, `META_DENIED`, `TYPE_DENIED`, `HTTP_DENIED`, `PRIVACY_DENIED`, `RULE_DENIED`, `BODY_DENIED`: từ chối ở cổng tương ứng; không tự thay bằng thành công giả.
- `SOURCE_FAILED`: cổng nguồn giả chưa cung cấp được dữ kiện.
- `WRITE_FAILED`: slot RAM mô phỏng lỗi ở bước ghi.
- `REVOKED`, `EXPIRED`: ứng viên không còn quyền hoặc không còn hạn tại cổng chốt của lab.
- `STORED_NOT_PUBLISHABLE`: đã chốt nhưng khi callback nhận kết quả, điều kiện công bố không còn; không được diễn giải thành “chắc chắn chưa ghi”.
- `HIT_RAM`, `MISS`, `RECORD_DENIED`: kết quả riêng của đường đọc; không phải kết quả ghi.

Bản ghi cũ trong fixture là một đề cương công khai khác, được seed sẵn ở nhịp 0. Một ứng viên bị từ chối không xóa hoặc thay nó. Ngược lại, nếu quyền lab bị thu hồi hoặc bản cũ hết hạn, đường đọc sẽ không trả text chỉ vì slot còn tồn tại. Ta tách **còn byte trong mock**, **được dùng** và **đã xóa** thành ba chuyện khác nhau.

```mermaid
flowchart TD
  A[Ý định lưu một tài nguyên] --> B{Request thuộc danh mục?}
  B -- Không --> C[Từ chối trước khi đọc body]
  B -- Có --> D{Metadata đúng hợp đồng?}
  D -- Không --> C
  D -- Có --> E{Type và status được nhận?}
  E -- Không --> C
  E -- Có --> F{Công khai và chính sách đã biết?}
  F -- Không --> C
  F -- Có --> G[Đọc chuỗi tổng hợp có giới hạn]
  G --> H{Payload hợp lệ?}
  H -- Không --> I[Giữ bản công khai cũ]
  H -- Có --> J[Chụp record cùng epoch và deadline]
  J --> K[Chờ cổng ghi RAM]
  K --> L{Quyền và deadline còn đúng?}
  L -- Không --> I
  L -- Có --> M[Chốt đúng một slot]
  M --> N[Trả kết quả không chứa body]
  O[Đọc bản đang có] --> P{Quyền, schema và hạn hợp lệ?}
  P -- Không --> Q[Không trả text, không tự xóa]
  P -- Có --> R[Trả bản công khai còn được dùng]
```

## 5. Ví dụ hoàn chỉnh: chỉ nhận bản công khai trong RAM

### 5.1. Cách quan sát

Lưu toàn bộ khối HTML sau thành một tài liệu thử nghiệm riêng rồi mở bằng trình duyệt. Không dán mã vào console của một website đang có dữ liệu thật. Trang không có tài nguyên bên ngoài và không gọi API lưu trữ native. Các style chỉ giúp phân biệt phần điều khiển; kết luận của bài nằm ở state và assertion, không nằm ở màu sắc.

Với ca **Công khai**, bấm **Xét và chờ ghi**. Bảng trạng thái phải cho thấy `pending: true`, `writeAttempts: 1`, `writes: 0`. Bấm **Cho cổng ghi kết thúc**, rồi kết quả mới là `STORED_RAM`. Đọc bản hiện có để thấy `Public outline v2`.

Với ca **Opaque**, bấm xét rồi đối chiếu `TYPE_DENIED`, `bodyReads: 0`, `writeAttempts: 0`. Không cần và không có thao tác thử đọc phần bị che. Với ca **Hết hạn khi chờ**, xét trước, tăng 20 nhịp, sau đó mới cho kết thúc; ứng viên không được ghi. Đường đọc bản cũ cũng trả `EXPIRED`, không hiển thị text cũ.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Cổng nhận cache công khai, mô phỏng RAM</title>
  <style>
    body { font: 16px/1.55 system-ui, sans-serif; max-width: 960px; margin: 2rem auto; padding: 0 1rem; }
    fieldset { margin: 1rem 0; border: 1px solid #777; }
    button, select { font: inherit; margin: .25rem; padding: .45rem; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f2f4f7; color: #18212b; padding: 1rem; }
    .notice { border-inline-start: 5px solid #315b9b; padding: .7rem; }
  </style>
</head>
<body>
  <h1>Chỉ nhận bản công khai đã biết</h1>
  <p class="notice">Mô phỏng thuần RAM. Không cache thật, không cookie, không mạng,
    không có nội dung riêng tư. Nhịp logic không phải thời gian thực.</p>
  <fieldset>
    <legend>Mỗi lựa chọn tạo một thế giới mới</legend>
    <label for="case">Tình huống</label>
    <select id="case"></select>
    <p id="hint"></p>
    <button id="start" type="button">Xét và chờ ghi</button>
    <button id="settle" type="button">Cho cổng ghi kết thúc</button>
    <button id="revoke" type="button">Thu hồi quyền lab</button>
    <button id="tick" type="button">Tăng 20 nhịp</button>
    <button id="read" type="button">Đọc bản hiện có</button>
  </fieldset>
  <p id="message" role="status" aria-live="polite"></p>
  <pre id="state" aria-label="Trạng thái mô hình"></pre>
  <pre id="reading" aria-label="Kết quả đọc đã kiểm điều kiện"></pre>
  <script>
  "use strict";
  (() => {
    const POLICY = Object.freeze({ resource: "outline", ttl: 20, maxChars: 96 });
    const REQUEST = Object.freeze({ resource: "outline", method: "GET", credentials: "omit" });
    const META_KEYS = ["type", "status", "privacy", "cacheRule", "vary", "bodyState", "mime"];
    const RECORD_KEYS = ["v", "resource", "epoch", "savedAt", "expiresAt", "text"];
    const BASE_META = Object.freeze({
      type: "basic", status: 200, privacy: "public", cacheRule: "public",
      vary: "none", bodyState: "fresh", mime: "text/plain"
    });
    const CASES = Object.freeze({
      public: { label: "Công khai", hint: "Xét, quan sát pending, rồi cho ghi kết thúc." },
      http: { label: "HTTP 503", patch: { status: 503 }, hint: "Phản hồi HTTP không đạt hợp đồng." },
      error: { label: "Kiểu error", patch: { type: "error", status: 0 }, hint: "Không đọc payload." },
      opaque: { label: "Opaque", patch: { type: "opaque", status: 0 }, hint: "Chỉ enum mô phỏng; không có body ẩn." },
      redirect: { label: "Opaque redirect", patch: { type: "opaqueredirect", status: 0 }, hint: "Type không nằm trong allowlist." },
      private: { label: "Nhãn private", patch: { privacy: "private" }, hint: "Chỉ nhãn; mọi chuỗi fixture đều công khai." },
      unknown: { label: "Chưa phân loại", patch: { privacy: "unknown" }, hint: "Thiếu bằng chứng không được mặc định cho phép." },
      noStore: { label: "Nhãn no-store", patch: { cacheRule: "no-store" }, hint: "Chính sách hẹp từ chối trước body." },
      vary: { label: "Vary chưa nhận", patch: { vary: "star" }, hint: "Lab không hỗ trợ biến thể." },
      body: { label: "Chuỗi sai hợp đồng", text: "", hint: "Đọc một lần nhưng không ghi." },
      source: { label: "Nguồn giả thất bại", sourceFail: true, hint: "Không có metadata để xét." },
      write: { label: "Ghi giả thất bại", writeFail: true, hint: "Cổng nhận đạt nhưng slot không chốt." },
      revoke: { label: "Thu hồi khi chờ", hint: "Xét, thu hồi quyền, rồi cho ghi kết thúc." },
      expire: { label: "Hết hạn khi chờ", hint: "Xét, tăng 20 nhịp, rồi cho ghi kết thúc." }
    });
    function fail(code, stage) { return Object.freeze({ ok: false, code, stage }); }
    function pass(code, extra = {}) { return Object.freeze({ ok: true, code, ...extra }); }
    function dataRecord(value, keys) {
      if (value === null || typeof value !== "object") return null;
      const proto = Object.getPrototypeOf(value);
      if (proto !== Object.prototype && proto !== null) return null;
      const own = Reflect.ownKeys(value);
      if (own.length !== keys.length || own.some(k => typeof k !== "string" || !keys.includes(k))) return null;
      const descriptors = Object.getOwnPropertyDescriptors(value);
      if (keys.some(k => !Object.hasOwn(descriptors[k], "value"))) return null;
      return Object.fromEntries(keys.map(k => [k, descriptors[k].value]));
    }
    function validText(text) {
      return typeof text === "string" && text.length > 0 && text.length <= POLICY.maxChars && /^[\x20-\x7e]+$/.test(text);
    }
    function assess(request, metadata) {
      const r = dataRecord(request, ["resource", "method", "credentials"]);
      if (!r || r.resource !== POLICY.resource || r.method !== "GET" || r.credentials !== "omit") {
        return fail("REQUEST_DENIED", "request");
      }
      const m = dataRecord(metadata, META_KEYS);
      if (!m || !Number.isInteger(m.status) || m.status < 0 || m.status > 599 ||
          META_KEYS.filter(k => k !== "status").some(k => typeof m[k] !== "string")) {
        return fail("META_DENIED", "metadata");
      }
      if (!["basic", "cors", "default"].includes(m.type)) return fail("TYPE_DENIED", "type");
      if (m.status !== 200) return fail("HTTP_DENIED", "status");
      if (m.privacy !== "public") return fail("PRIVACY_DENIED", "privacy");
      if (m.cacheRule !== "public" || m.vary !== "none") return fail("RULE_DENIED", "policy");
      if (m.bodyState !== "fresh" || m.mime !== "text/plain") return fail("BODY_DENIED", "body-metadata");
      return pass("ADMITTED_METADATA");
    }
    function decodeStored(value, env) {
      if (!env.allowed) return fail("REVOKED", "read-policy");
      if (value === null) return fail("MISS", "read");
      const r = dataRecord(value, RECORD_KEYS);
      if (!r || r.v !== 1 || r.resource !== POLICY.resource ||
          !Number.isSafeInteger(r.epoch) || r.epoch !== env.epoch ||
          !Number.isSafeInteger(r.savedAt) || !Number.isSafeInteger(r.expiresAt) ||
          r.savedAt < 0 || r.savedAt > env.now || r.expiresAt - r.savedAt !== POLICY.ttl ||
          !validText(r.text)) return fail("RECORD_DENIED", "read-contract");
      if (env.now >= r.expiresAt) return fail("EXPIRED", "read-time");
      return pass("HIT_RAM", { text: r.text });
    }
    function makeSlot() {
      let record = { v: 1, resource: "outline", epoch: 0, savedAt: 0, expiresAt: 20, text: "Public outline v1" };
      let pending = null;
      const queueWaiters = [];
      const stats = { attempts: 0, writes: 0, reads: 0, revision: 1 };
      return Object.freeze({
        enqueue(candidate, guard) {
          if (pending) throw new Error("SlotBusyLab");
          const snapshot = { ...candidate };
          stats.attempts += 1;
          return new Promise(resolve => {
            pending = { snapshot, guard, resolve };
            for (const notify of queueWaiters.splice(0)) notify();
          });
        },
        whenQueued() {
          if (pending) return Promise.resolve();
          return new Promise(resolve => queueWaiters.push(resolve));
        },
        settle(writeFail) {
          if (!pending) return false;
          const job = pending;
          pending = null;
          const denied = job.guard();
          if (denied) job.resolve(fail(denied, "commit-guard"));
          else if (writeFail) job.resolve(fail("WRITE_FAILED", "write"));
          else {
            record = { ...job.snapshot };
            stats.writes += 1;
            stats.revision += 1;
            job.resolve(pass("STORED_RAM"));
          }
          return true;
        },
        read() { stats.reads += 1; return record === null ? null : { ...record }; },
        inspect() {
          return Object.freeze({ pending: pending !== null, writeAttempts: stats.attempts,
            writes: stats.writes, reads: stats.reads, hasRecord: record !== null, recordRevision: stats.revision });
        }
      });
    }
    function makeWorld(name) {
      if (!Object.hasOwn(CASES, name)) throw new RangeError("UnknownCaseLab");
      const config = CASES[name];
      const env = { now: 0, allowed: true, epoch: 0 };
      const slot = makeSlot();
      let bodyReads = 0;
      let sourceOpens = 0;
      let busy = false;
      let last = null;
      function deniedAtCommit(epoch, deadline) {
        if (!env.allowed || env.epoch !== epoch) return "REVOKED";
        if (env.now >= deadline) return "EXPIRED";
        return null;
      }
      function openSource() {
        sourceOpens += 1;
        if (config.sourceFail) throw new Error("SourceUnavailableLab");
        const meta = Object.freeze({ ...BASE_META, ...config.patch });
        let used = false;
        return Object.freeze({
          meta,
          async readText() {
            if (used) throw new Error("BodyAlreadyReadLab");
            used = true;
            bodyReads += 1;
            return config.text === undefined ? "Public outline v2" : config.text;
          }
        });
      }
      async function run(onQueued) {
        if (!env.allowed) return fail("REVOKED", "start");
        const epoch = env.epoch;
        const savedAt = env.now;
        const deadline = savedAt + POLICY.ttl;
        let source;
        try { source = openSource(); }
        catch { return fail("SOURCE_FAILED", "source"); }
        const decision = assess(REQUEST, source.meta);
        if (!decision.ok) return decision;
        let text;
        try { text = await source.readText(); }
        catch { return fail("SOURCE_FAILED", "body-read"); }
        if (!validText(text)) return fail("BODY_DENIED", "body-value");
        const denied = deniedAtCommit(epoch, deadline);
        if (denied) return fail(denied, "before-queue");
        const candidate = Object.freeze({ v: 1, resource: POLICY.resource, epoch,
          savedAt, expiresAt: deadline, text });
        let outcome;
        let queuedPromise;
        try { queuedPromise = slot.enqueue(candidate, () => deniedAtCommit(epoch, deadline)); }
        catch { return fail("WRITE_FAILED", "write-call"); }
        try { onQueued(); } catch { /* Observer does not own the write. */ }
        try { outcome = await queuedPromise; }
        catch { return fail("WRITE_FAILED", "write-settlement"); }
        if (outcome.ok && deniedAtCommit(epoch, deadline)) {
          return fail("STORED_NOT_PUBLISHABLE", "after-commit");
        }
        return outcome;
      }
      return Object.freeze({
        async execute(onQueued) {
          if (busy) return fail("BUSY", "start");
          busy = true;
          last = null;
          try {
            const notify = typeof onQueued === "function" ? onQueued : () => {};
            const result = await run(notify);
            last = result;
            return result;
          } finally { busy = false; }
        },
        whenQueued: slot.whenQueued,
        settle() { return slot.settle(Boolean(config.writeFail)); },
        revoke() {
          if (env.allowed) { env.allowed = false; env.epoch += 1; }
          last = null;
        },
        tick(delta = 20) {
          if (![1, 20].includes(delta) || env.now + delta > 40) return false;
          env.now += delta;
          return true;
        },
        read() {
          if (!env.allowed) return fail("REVOKED", "read-policy");
          return decodeStored(slot.read(), env);
        },
        inspect() {
          return Object.freeze({ case: name, now: env.now, allowed: env.allowed,
            epoch: env.epoch, busy, sourceOpens, bodyReads, ...slot.inspect(), last });
        }
      });
    }
    function fixtures() {
      return Object.freeze(Object.entries(CASES).map(([id, c]) => Object.freeze({ id, label: c.label, hint: c.hint })));
    }
    globalThis.admissionLesson = Object.freeze({ assess, decodeStored, validText, makeWorld, fixtures });
  })();
  </script>
  <script>
  "use strict";
  (() => {
    const api = globalThis.admissionLesson;
    const ids = ["case", "hint", "start", "settle", "revoke", "tick", "read", "message", "state", "reading"];
    const el = Object.fromEntries(ids.map(id => [id, document.getElementById(id)]));
    let world = null;
    let generation = 0;
    let reading = null;
    let active = true;
    const listeners = [];
    function on(target, type, fn) {
      target.addEventListener(type, fn);
      listeners.push(() => target.removeEventListener(type, fn));
    }
    function paint() {
      const s = world.inspect();
      el.state.textContent = JSON.stringify(s, null, 2);
      el.reading.textContent = reading === null ? "Chưa đọc bản hiện có." : JSON.stringify(reading, null, 2);
      el.start.disabled = s.busy || !s.allowed;
      el.settle.disabled = !s.pending;
      el.revoke.disabled = !s.allowed;
      el.tick.disabled = s.now >= 40;
      el.read.disabled = s.busy;
    }
    function choose() {
      if (world) { world.revoke(); world.settle(); }
      generation += 1;
      reading = null;
      world = api.makeWorld(el.case.value);
      const item = api.fixtures().find(x => x.id === el.case.value);
      el.hint.textContent = item.hint;
      el.message.textContent = "Thế giới RAM mới, bản công khai v1 được seed sẵn.";
      paint();
    }
    for (const item of api.fixtures()) {
      const option = document.createElement("option");
      option.value = item.id;
      option.textContent = item.label;
      el.case.append(option);
    }
    el.case.value = "public";
    on(el.case, "change", choose);
    on(el.start, "click", () => {
      if (world.inspect().busy || !world.inspect().allowed) return;
      const own = world;
      const token = generation;
      reading = null;
      el.message.textContent = "Đang xét; nếu được nhận, cổng ghi sẽ chờ nút kết thúc.";
      const promise = own.execute(() => {
        if (active && token === generation && own === world) paint();
      });
      paint();
      promise.then(result => {
        if (!active || token !== generation || own !== world) return;
        el.message.textContent = "Kết quả: " + result.code + ". Xem stage trong trạng thái.";
        paint();
      }, () => {
        if (!active || token !== generation || own !== world) return;
        el.message.textContent = "Lỗi ngoài hợp đồng lab; không xác nhận đã ghi.";
        paint();
      });
    });
    on(el.settle, "click", () => { world.settle(); paint(); });
    on(el.revoke, "click", () => {
      world.revoke();
      reading = null;
      el.message.textContent = "Đã thu hồi quyền dùng của lab; chưa tuyên bố xóa bản ghi.";
      paint();
    });
    on(el.tick, "click", () => {
      world.tick(20);
      reading = null;
      el.message.textContent = "Đã đổi đồng hồ logic; cần kiểm lại trước khi dùng dữ liệu.";
      paint();
    });
    on(el.read, "click", () => { reading = world.read(); paint(); });
    globalThis.admissionUnmount = () => {
      if (!active) return;
      active = false;
      generation += 1;
      world.revoke();
      world.settle();
      for (const off of listeners.splice(0)) off();
      reading = null;
      el.reading.textContent = "View đã tháo; không công bố kết quả muộn.";
    };
    choose();
  })();
  </script>
</body>
</html>
```

### 5.2. Ba quyết định thiết kế trong case

**Quyết định 1: Chặn trước bước đọc body.** Metadata đủ để loại type không nhận, HTTP không đúng và nhãn không công khai. Do đó counter `bodyReads` có thể chứng minh một nhánh từ chối không đi sâu thêm. Đây là ranh giới xử lý của fixture, không phải một phép thử truy cập nội dung bị che của trình duyệt. Đánh đổi là ứng dụng cần danh mục và chính sách rõ; bài không đưa một bộ đoán tự động thay cho chúng.

**Quyết định 2: Giữ một ứng viên và một bản đã chốt riêng.** Bản cũ được seed sẵn. Trước khi cổng ghi kết thúc, `writes` vẫn bằng 0 dù `writeAttempts` đã bằng 1. Ứng viên không được phép sửa record chỉ vì metadata đã được nhận hoặc vì `readText()` đã trả về. Bảng trạng thái cũng không mang payload để kết quả từ chối vô tình trở thành đường công bố nội dung.

**Quyết định 3: Đặt cổng quyền và thời hạn ở hai phía của khoảng chờ.** Quyền có thể bị thu hồi, deadline có thể hết trong khi chờ. Slot RAM có thể gọi guard ngay trước khi thay record vì ta sở hữu toàn bộ mô hình. Sau chốt còn có kiểm tra trước khi trả nhãn thành công cho caller. Cái giá là kết quả có thể là `STORED_NOT_PUBLISHABLE`: đã có thay đổi nhưng không còn được công bố theo ý định cũ. Không được đổi nhãn đó thành “chưa từng ghi”.

Cổng guard của slot là điểm mô phỏng quan trọng: Cache API native không nhận một callback `guard` tương tự. Không thể thay `slot.enqueue` bằng `cache.put` rồi tuyên bố đã giữ nguyên khả năng ngăn chốt của mô hình. Với adapter thật, việc đã bắt đầu ghi, đã chốt và đã dọn lại cần được kiểm chứng như các bước riêng; bỏ view hoặc bỏ chờ không tự hoàn tác một thao tác đã gọi.

## 6. Đọc code qua các bất biến

### 6.1. `assess` trả lý do, không cố sửa đầu vào

Một object thiếu field không được điền mặc định thành `public`. Một type lạ không được đổi thành `basic`. Một status dạng chuỗi `"200"` không được ép số. Hàm trả một mã từ chối ngay ở cổng đầu tiên không đạt, để bài kiểm thử có thể chỉ rõ lý do.

`dataRecord` chỉ nhận object dữ liệu thường hoặc prototype null với đúng tập field. Nó không gọi getter để lấy giá trị field. Mục đích là giữ hợp đồng fixture dễ kiểm chứng, không phải tạo một sandbox có thể an toàn xử lý mọi Proxy hoặc object JavaScript do bên ngoài đưa vào. Code không nhận object từ mạng và không phân tích chương trình không tin cậy.

Ta cố tình không quét body để tìm dấu hiệu riêng tư. Việc quét đó vừa đòi đọc nội dung trước khi có quyền vừa không biến một bộ lọc từ khóa thành chứng nhận công khai. Trong case, phân loại thuộc danh mục và metadata đã biết; payload chỉ được kiểm kiểu/độ dài/miền ký tự sau khi qua cổng nhận.

### 6.2. Deadline tính từ ý định nhận, không từ lúc ghi xong

`deadline = savedAt + ttl` được chụp trước lần `await` đầu tiên. Khi cổng chờ kết thúc, nó không được tính lại thành `env.now + ttl`. Nếu làm vậy, ứng viên giữ lâu trong hàng chờ sẽ được kéo dài tuổi mà không có một nguồn dữ liệu mới.

Đồng hồ lab chỉ nhận bước 1 hoặc 20 và không vượt nhịp 40. Giới hạn này giúp mỗi bài tập có không gian kiểm thử nhỏ. Nó không mô phỏng đồng hồ hệ thống đổi giờ, thời gian nhiều tab, khởi động lại hoặc thuật toán `Age` của HTTP. Khi triển khai thật, đơn vị và nguồn thời gian phải nằm trong hợp đồng riêng.

### 6.3. Thu hồi quyền không giả làm xóa vật lý

`revoke()` đổi quyền trong RAM và epoch. Nó cũng bỏ kết quả cuối để view không tiếp tục hiển thị một quyết định đã cũ. Nó không gán `record = null`, không gọi `delete` hoặc `clear` và không hứa rằng mọi bản sao ở nơi khác biến mất.

Điều có thể kiểm trong lab là: sau thu hồi, đường đọc không trả text; một ứng viên chưa chốt bị cổng cuối từ chối. Đó là hai bất biến khác với “đã xóa dữ liệu trên thiết bị”. Việc tạo thế giới fixture mới cũng chỉ bỏ reference của lab cũ, không phải bằng chứng xóa khỏi bộ nhớ vật lý.

### 6.4. Từ chối ứng viên không tự kích hoạt fallback

Trong ca `private`, cổng nhận trả `PRIVACY_DENIED`, không đọc chuỗi ứng viên và không ghi. Bản cũ là tài liệu công khai tổng hợp nên một lệnh đọc riêng có thể vẫn trả nó nếu còn quyền và hạn. Tuy nhiên, hàm `execute()` không tự gộp điều đó vào kết quả “đã nhận ứng viên”.

Một giao diện sản phẩm có thể thiết kế fallback, nhưng cần hiển thị rõ đang dùng bản trước và phải kiểm điều kiện của chính bản đó. Không được lấy nhãn công khai của ứng viên cũ để bảo lãnh ứng viên mới, hoặc lấy một lần `match` có kết quả để bỏ qua policy hiện tại.

### 6.5. Đọc lại cũng là một cổng

`decodeStored` không xem slot tồn tại là đủ. Nó kiểm version, resource, epoch, kiểu timestamp, khoảng hạn đúng TTL và text. Version chưa hiểu trả `RECORD_DENIED`; hàm không sửa record thành version hiện tại và không xóa nó. `MISS` cũng khác `RECORD_DENIED` và khác `EXPIRED`.

Ở đây `HIT_RAM` là bằng chứng hẹp: một record trong fixture thỏa hợp đồng tại nhịp đọc. Nó không chứng minh có thể truy cập lại sau reload, không chứng minh nội dung do máy chủ hiện tại phát hành và không thay xác nhận về chính sách dữ liệu thật.

### 6.6. View không được nhận lại quyền chỉ vì Promise hoàn tất

Một view có `generation`, còn mỗi thế giới có identity riêng. Khi đổi lựa chọn, thế giới cũ bị thu hồi quyền rồi cổng chờ được cho kết thúc. Callback cũ vẫn có thể chạy, nhưng guard view ngăn nó ghi nhãn vào thế giới mới.

Cơ chế này bảo vệ tính nhất quán của demo, không mô phỏng hủy I/O. `admissionUnmount()` còn tháo listener và bỏ quyền công bố. Bộ test DOM shim có thể kiểm listener/state/text, nhưng không thay thế kiểm bàn phím, trình đọc màn hình hoặc layout thật.

## 7. Bộ kiểm thử công bố từ chính core đã lưu

Chạy khối dưới sau script core của demo. Có thể dùng console của chính trang thử nghiệm do bạn tạo, không dùng website có dữ liệu thật. Bộ kiểm chỉ tạo các world RAM mới và không cần script UI. Nó dùng Promise gate có điều kiện rõ, không dùng sleep để đoán thứ tự.

`whenQueued()` chỉ được đợi ở các ca đã biết sẽ tới cổng ghi. Nó không phải thông báo kết thúc tổng quát cho ca bị từ chối sớm. UI dùng observer tùy chọn của `execute` để vẽ khi có job, không tạo waiter cho mọi lần từ chối. Observer chỉ nhận tín hiệu, không nhận body; giá trị trả về của nó không phải lệnh chấp nhận ghi. Lỗi observer được tách khỏi kết quả của slot.

```js
async function runAdmissionChecks(api = globalThis.admissionLesson) {
  let checks = 0;
  function check(value, message) {
    checks += 1;
    if (!value) throw new Error("CheckFailed: " + message);
  }
  const expected = {
    public: "STORED_RAM", http: "HTTP_DENIED", error: "TYPE_DENIED",
    opaque: "TYPE_DENIED", redirect: "TYPE_DENIED", private: "PRIVACY_DENIED",
    unknown: "PRIVACY_DENIED", noStore: "RULE_DENIED", vary: "RULE_DENIED",
    body: "BODY_DENIED", source: "SOURCE_FAILED", write: "WRITE_FAILED",
    revoke: "REVOKED", expire: "EXPIRED"
  };
  const queued = new Set(["public", "write", "revoke", "expire"]);
  const readBody = new Set([...queued, "body"]);
  for (const [name, code] of Object.entries(expected)) {
    const w = api.makeWorld(name);
    const p = w.execute();
    if (queued.has(name)) {
      await w.whenQueued();
      check(w.inspect().pending === true, name + ": pending");
      check(w.inspect().writes === 0, name + ": not committed yet");
      if (name === "revoke") w.revoke();
      if (name === "expire") w.tick(20);
      check(w.settle() === true, name + ": settle one job");
    }
    const result = await p;
    check(result.code === code, name + ": result code");
    check(!Object.hasOwn(result, "text"), name + ": result has no body");
    check(w.inspect().writes === (name === "public" ? 1 : 0), name + ": writes");
    check(w.inspect().bodyReads === (readBody.has(name) ? 1 : 0), name + ": body gate");
    check(w.inspect().hasRecord === true, name + ": slot preserved");
    const reading = w.read();
    const readCode = name === "revoke" ? "REVOKED" : name === "expire" ? "EXPIRED" : "HIT_RAM";
    check(reading.code === readCode, name + ": read policy");
    if (readCode === "HIT_RAM") {
      check(reading.text === (name === "public" ? "Public outline v2" : "Public outline v1"), name + ": old/new");
    } else check(!Object.hasOwn(reading, "text"), name + ": denied read has no text");
  }
  const same = api.makeWorld("public");
  const first = same.execute();
  await same.whenQueued();
  check((await same.execute()).code === "BUSY", "single flight");
  check(same.inspect().writeAttempts === 1, "no duplicate enqueue");
  same.settle();
  await first;
  check(same.settle() === false, "settle is not replay");
  const early = api.makeWorld("public");
  const earlyPromise = early.execute();
  early.revoke();
  check((await earlyPromise).code === "REVOKED", "revoke during body await");
  check(early.inspect().writeAttempts === 0, "revoked before queue");
  const late = api.makeWorld("public");
  const latePromise = late.execute();
  await late.whenQueued();
  late.settle();
  late.revoke();
  check((await latePromise).code === "STORED_NOT_PUBLISHABLE", "commit precedes revoke");
  check(late.inspect().writes === 1, "do not claim rollback");
  check(late.read().code === "REVOKED", "late result not reusable");
  const at19 = api.makeWorld("public");
  const at19Promise = at19.execute();
  await at19.whenQueued();
  for (let i = 0; i < 19; i += 1) at19.tick(1);
  at19.settle();
  check((await at19Promise).code === "STORED_RAM", "before deadline");
  at19.tick(1);
  check(at19.read().code === "EXPIRED", "exact read boundary");
  const request = { resource: "outline", method: "GET", credentials: "omit" };
  const metadata = { type: "basic", status: 200, privacy: "public", cacheRule: "public",
    vary: "none", bodyState: "fresh", mime: "text/plain" };
  check(api.assess(request, metadata).ok, "metadata accepted");
  check(api.assess({ ...request, resource: "other" }, metadata).code === "REQUEST_DENIED", "catalog gate");
  check(api.assess(request, { ...metadata, status: "200" }).code === "META_DENIED", "no coercion");
  check(api.assess(request, { ...metadata, status: 204 }).code === "HTTP_DENIED", "ok is not policy");
  check(api.assess(request, { ...metadata, type: "future" }).code === "TYPE_DENIED", "unknown type");
  check(api.assess(request, { ...metadata, extra: true }).code === "META_DENIED", "exact shape");
  let getterCalls = 0;
  const accessorMeta = { ...metadata };
  Object.defineProperty(accessorMeta, "privacy", { enumerable: true, get() { getterCalls += 1; return "public"; } });
  check(api.assess(request, accessorMeta).code === "META_DENIED", "data properties only");
  check(getterCalls === 0, "do not evaluate getter");
  const record = { v: 1, resource: "outline", epoch: 0, savedAt: 0, expiresAt: 20, text: "Public record" };
  const env = { now: 0, epoch: 0, allowed: true };
  check(api.decodeStored(null, env).code === "MISS", "missing separate");
  check(api.decodeStored({ ...record, v: 2 }, env).code === "RECORD_DENIED", "unknown version");
  check(api.decodeStored(record, { ...env, now: 20 }).code === "EXPIRED", "record expiry");
  check(api.validText("x".repeat(96)) && !api.validText("x".repeat(97)), "payload boundary");
  return { checks, scenarios: Object.keys(expected).length, result: "PASS" };
}
runAdmissionChecks().then(console.log, console.error);
```

Các counter giúp phát hiện thay đổi sai mà một ảnh chụp giao diện khó chỉ ra. Chẳng hạn, nếu chuyển `source.readText()` lên trước `assess`, các ca type không nhận sẽ không còn có `bodyReads === 0`. Nếu đổi điều kiện hết hạn thành `>`, ca đọc đúng nhịp 20 sẽ sai. Nếu bỏ kiểm tra sau chốt, ca `late` sẽ báo nhãn thành công quá mức dù quyền đã đổi.

Không cố làm một bài kiểm thử bắt được mọi sai sót. Bộ trên tập trung vào đường từ ý định → từ chối/đọc → chờ → chốt → dùng lại. Các tổ hợp HTTP thật, CORS, filter, quota và lifecycle worker nằm ngoài mô hình và phải có chiến lược kiểm thử riêng nếu một dự án triển khai adapter thật.

## 8. Ma trận quan sát trước khi mở đáp án

Mỗi dòng bắt đầu bằng world mới. Bản seed không được tính là một lần ghi do thao tác của người học.

| Ca | Trước body | `bodyReads` cuối | `writeAttempts` cuối | `writes` cuối | Kết quả chính |
| --- | --- | ---: | ---: | ---: | --- |
| Công khai | Metadata đạt | 1 | 1 | 1 | `STORED_RAM` sau settle |
| HTTP 503 | Loại ở status | 0 | 0 | 0 | `HTTP_DENIED` |
| Kiểu error | Loại ở type | 0 | 0 | 0 | `TYPE_DENIED` |
| Opaque | Loại ở type | 0 | 0 | 0 | `TYPE_DENIED` |
| Opaque redirect | Loại ở type | 0 | 0 | 0 | `TYPE_DENIED` |
| Nhãn private | Loại ở privacy | 0 | 0 | 0 | `PRIVACY_DENIED` |
| Chưa phân loại | Loại ở privacy | 0 | 0 | 0 | `PRIVACY_DENIED` |
| Nhãn no-store | Loại ở policy | 0 | 0 | 0 | `RULE_DENIED` |
| Vary chưa nhận | Loại ở policy | 0 | 0 | 0 | `RULE_DENIED` |
| Chuỗi sai hợp đồng | Metadata đạt | 1 | 0 | 0 | `BODY_DENIED` |
| Nguồn giả thất bại | Chưa có metadata | 0 | 0 | 0 | `SOURCE_FAILED` |
| Ghi giả thất bại | Metadata đạt | 1 | 1 | 0 | `WRITE_FAILED` sau settle |
| Thu hồi khi chờ | Ban đầu đạt | 1 | 1 | 0 | `REVOKED` tại guard |
| Hết hạn khi chờ | Ban đầu đạt | 1 | 1 | 0 | `EXPIRED` tại guard |

Ca cuối không tự thay đồng hồ chỉ vì tên nó có chữ hết hạn. Người học phải tạo khoảng chờ, tăng nhịp rồi settle. Cũng vậy, ca thu hồi cần thao tác thu hồi. Cách thiết kế đó làm thứ tự thành dữ kiện nhìn thấy, không phải hiệu ứng ẩn sau một tên preset.

Đường đọc cũng cần ma trận riêng. Sau từ chối metadata, lệnh đọc có thể thấy **bản công khai cũ** còn hạn. Sau thu hồi, nó không được trả text. Sau hết hạn, nó không được kéo dài hạn chỉ vì có một người bấm đọc. Sau một thao tác ghi đã chốt rồi mới thu hồi, `writes` vẫn là 1 trong khi lệnh đọc bị từ chối. Những kết quả đó không mâu thuẫn: chúng trả lời các câu hỏi khác nhau.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần tìm | Cách sửa trong hợp đồng bài |
| --- | --- | --- |
| Cache mới chứa thông báo 503 thay đề cương | Đồng nhất có phản hồi với được nhận | Xét status ở cổng policy; kiểm không gọi body/ghi ở ca `http` |
| `ok` đúng được gọi là công khai | Dùng một thuộc tính HTTP để trả lời phân loại dữ liệu | Giữ danh mục và privacy decision riêng; không bỏ cổng chỉ vì 2xx |
| Opaque được đánh dấu “chắc là 200” | Tự suy luận về phần nền tảng không phơi ra | Từ chối type trong phạm vi bài; không đọc hoặc đoán body |
| Không có nhãn privacy vẫn được lưu | Dùng mặc định thuận tiện cho trường chưa biết | Chọn deny-by-default; fixture `unknown` phải không ghi |
| Private bị hiểu là “nền tảng cấm mọi cache” | Trộn policy công khai của app với quy tắc HTTP | Giải thích phạm vi RFC và chính sách hẹp riêng; không sửa nghĩa thuật ngữ |
| Ghi xong vẫn hiện là pending mãi | View không repaint sau Promise hoặc đang quan sát world cũ | Gắn callback trước khi chờ, kiểm generation/identity rồi repaint |
| Dữ liệu chờ lâu được thêm 20 nhịp mới | Tính deadline lúc chốt thay vì lúc nhận ứng viên | Chụp deadline một lần; test 19/20 ở cổng ghi |
| Thu hồi rồi callback cũ vẫn báo thành công | Không kiểm quyền trước công bố hoặc view không có ownership | Tách commit khỏi publication; giữ mã `STORED_NOT_PUBLISHABLE` |
| Một lần từ chối làm mất bản công khai cũ | Dùng xóa để “dọn lỗi” thay cho không ghi | Đường từ chối chỉ trả mã; kiểm revision cũ không đổi |
| Tìm thấy slot thì render ngay | Bỏ schema/epoch/thời hạn ở đường đọc | Đi qua `decodeStored`, không dùng `hasRecord` làm quyền hiển thị |
| Log chứa object response hoặc body của đầu vào bị loại | Chẩn đoán giữ quá nhiều dữ liệu | Trả mã stage nhỏ; result ghi và inspect không có text |
| Cho rằng guard RAM cũng chặn được `cache.put` native | Bê một khả năng của mock thành API nền tảng | Ghi rõ ranh giới adapter, không hứa rollback/cancel khi chưa kiểm chứng |

Các cách sửa trên không đòi chuyển sang dữ liệu thật hoặc tăng tải. Mỗi sai lệch đều có thể được kiểm bằng một world mới, một vài bước đồng hồ và các mã kết quả đã công bố.

## Bài thực hành

Các bài độc lập, chỉ dùng API `admissionLesson` và dữ liệu tổng hợp nhỏ đã có. Không thay nguồn bằng mạng, không nối slot tới CacheStorage và không đưa dữ liệu tài khoản vào bài tập. Viết dự đoán trước, rồi mở phần đối chiếu.

### Bài 1. Từ chối trước body có bằng chứng nào?

Viết hàm chạy ba ca `opaque`, `private`, `unknown`. Với mỗi ca, trả object gồm `code`, `bodyReads`, `writeAttempts`, `writes`, `recordRevision`. Dự đoán revision có đổi so với seed không. Hàm không được gọi `settle` như một cách sửa nhánh từ chối.

<details>
<summary>Mở lời giải Bài 1</summary>

```js
async function refusalMatrix(api = globalThis.admissionLesson) {
  const rows = [];
  for (const name of ["opaque", "private", "unknown"]) {
    const w = api.makeWorld(name);
    const out = await w.execute();
    const s = w.inspect();
    rows.push({ code: out.code, bodyReads: s.bodyReads,
      writeAttempts: s.writeAttempts, writes: s.writes, recordRevision: s.recordRevision });
  }
  console.assert(rows[0].code === "TYPE_DENIED");
  console.assert(rows.slice(1).every(r => r.code === "PRIVACY_DENIED"));
  console.assert(rows.every(r => r.bodyReads === 0 && r.writeAttempts === 0 && r.writes === 0));
  console.assert(rows.every(r => r.recordRevision === 1));
  return rows;
}
refusalMatrix().then(console.log);
```

Revision giữ 1 vì không có thay đổi slot. Counter `bodyReads` chứng minh cổng bị loại trước lời gọi đọc của fixture, không chứng minh ta đã kiểm nội dung của một opaque response thật. Hai ca nhãn privacy cũng không chứa dữ liệu riêng; chúng chỉ kiểm logic phân loại.

</details>

### Bài 2. Hai thời điểm thu hồi có cùng lịch sử không?

Tạo hai world công khai. Với world A, xét, đợi queued, thu hồi rồi settle. Với world B, xét, đợi queued, settle rồi thu hồi ngay trước khi chờ Promise kết thúc. Ghi lại `code` của lần ghi, counter `writes` và kết quả đọc. Giải thích vì sao không thể gom cả hai thành “không có thay đổi”.

<details>
<summary>Mở lời giải Bài 2</summary>

```js
async function compareRevocation(api = globalThis.admissionLesson) {
  const a = api.makeWorld("public");
  const pa = a.execute();
  await a.whenQueued();
  a.revoke();
  a.settle();
  const ra = await pa;
  const b = api.makeWorld("public");
  const pb = b.execute();
  await b.whenQueued();
  b.settle();
  b.revoke();
  const rb = await pb;
  console.assert(ra.code === "REVOKED" && a.inspect().writes === 0);
  console.assert(rb.code === "STORED_NOT_PUBLISHABLE" && b.inspect().writes === 1);
  console.assert(a.read().code === "REVOKED" && b.read().code === "REVOKED");
  return { beforeCommit: ra.code, afterCommit: rb.code };
}
compareRevocation().then(console.log);
```

A bị guard từ chối trước khi thay slot. B đã thay slot; phần tiếp tục của hàm async chỉ còn quyền quyết định công bố kết quả. Đọc ở cả hai world bị từ chối vì quyền hiện tại, nhưng counter cho biết lịch sử khác nhau. Không có thao tác xóa vật lý nào trong lời giải.

</details>

### Bài 3. Đúng biên thời hạn, không dựa vào sleep

Viết hàm thử hai ứng viên mới: một ứng viên chốt ở nhịp 19, một ứng viên chốt ở nhịp 20. Cả hai bắt đầu ở nhịp 0. Xác nhận ứng viên thứ nhất không được nhận thêm hạn mới sau khi chốt. Chỉ dùng `tick(1)`, không đổi TTL.

<details>
<summary>Mở lời giải Bài 3</summary>

```js
async function deadlineMatrix(api = globalThis.admissionLesson) {
  const outcomes = [];
  for (const age of [19, 20]) {
    const w = api.makeWorld("public");
    const p = w.execute();
    await w.whenQueued();
    for (let i = 0; i < age; i += 1) w.tick(1);
    w.settle();
    const out = await p;
    if (age === 19) {
      console.assert(out.code === "STORED_RAM");
      console.assert(w.read().code === "HIT_RAM");
      w.tick(1);
      console.assert(w.read().code === "EXPIRED");
    } else {
      console.assert(out.code === "EXPIRED");
      console.assert(w.inspect().writes === 0);
    }
    outcomes.push(out.code);
  }
  return outcomes;
}
deadlineMatrix().then(console.log);
```

Nhịp 19 còn nhỏ hơn deadline 20. Chốt không tính lại deadline thành 39, nên thêm một nhịp là hết hạn. Nhịp 20 bị loại ngay tại cổng chốt. Các kết luận này thuộc đồng hồ logic của lab, không phải một phép đo thời gian trình duyệt.

</details>

### Bài 4. Slot có nhưng không được dùng

Dùng riêng `decodeStored` để lập bốn kết quả: thiếu record, version chưa hỗ trợ, record hợp lệ còn hạn và record hết hạn. Tất cả dùng cùng một chuỗi công khai nhỏ. Hàm của bạn không được sửa object đầu vào để biến lỗi thành thành công.

<details>
<summary>Mở lời giải Bài 4</summary>

```js
function readContractMatrix(api = globalThis.admissionLesson) {
  const record = Object.freeze({ v: 1, resource: "outline", epoch: 0,
    savedAt: 0, expiresAt: 20, text: "Public outline" });
  const env = { allowed: true, epoch: 0, now: 0 };
  const values = [
    api.decodeStored(null, env),
    api.decodeStored({ ...record, v: 2 }, env),
    api.decodeStored(record, { ...env, now: 19 }),
    api.decodeStored(record, { ...env, now: 20 })
  ];
  console.assert(values.map(v => v.code).join(",") === "MISS,RECORD_DENIED,HIT_RAM,EXPIRED");
  console.assert(values.filter(v => !v.ok).every(v => !Object.hasOwn(v, "text")));
  console.assert(record.v === 1 && record.expiresAt === 20);
  return values.map(v => v.code);
}
readContractMatrix();
```

`MISS` không nói có lỗi parse. `RECORD_DENIED` không nói bản ghi chắc chắn vô dụng cho một phiên bản ứng dụng khác; nó chỉ nói code hiện tại không nhận hợp đồng này. `EXPIRED` không đồng nghĩa object đã bị xóa. Không nhánh nào cần sửa hoặc xóa record để trả kết quả trung thực.

</details>

### Bài 5. Trình bày đúng ý nghĩa của một ứng viên bị loại

Một nhóm UI muốn thay mọi mã từ chối thành “Không có dữ liệu”. Viết hàm ánh xạ thuần `explain(code)` cho `TYPE_DENIED`, `PRIVACY_DENIED`, `WRITE_FAILED`, `REVOKED`, `STORED_RAM` và một mã lạ. Kết quả chỉ gồm `title`, `canClaimSaved`, không mang body hoặc lỗi nguyên bản. Giữ thông điệp ngắn nhưng không đổi ý nghĩa của từng nhánh.

<details>
<summary>Mở lời giải Bài 5</summary>

```js
function explainAdmission(code) {
  const table = {
    TYPE_DENIED: "Không nhận loại phản hồi này trong chính sách công khai.",
    PRIVACY_DENIED: "Chưa có phân loại công khai phù hợp để lưu.",
    WRITE_FAILED: "Lần ghi chưa được xác nhận thành công.",
    REVOKED: "Quyền dùng của lượt lab đã bị thu hồi.",
    STORED_RAM: "Đã chốt bản mới trong slot RAM của lab."
  };
  const known = typeof code === "string" && Object.hasOwn(table, code);
  return Object.freeze({ title: known ? table[code] : "Kết quả chưa được UI này nhận diện.",
    canClaimSaved: code === "STORED_RAM" });
}
console.assert(explainAdmission("TYPE_DENIED").canClaimSaved === false);
console.assert(explainAdmission("WRITE_FAILED").title.includes("chưa"));
console.assert(explainAdmission("STORED_RAM").canClaimSaved === true);
console.assert(explainAdmission("future-code").canClaimSaved === false);
console.assert(Object.keys(explainAdmission("REVOKED")).join(",") === "title,canClaimSaved");
```

Thông điệp không khẳng định nguồn không có dữ liệu khi sự thật chỉ là policy không nhận. `canClaimSaved` cũng có hậu tố ngữ cảnh trong tiêu đề: nó chỉ cho phép nói đã chốt RAM, không cho phép nói đã bền vững trên thiết bị. Với view đổi thế hệ, vẫn phải kiểm ownership trước khi dùng kết quả ánh xạ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `new Response("Public notice", {status: 404})` không giống `Response.error()`?
2. Nếu một opaque response có status quan sát được 0, có thể kết luận tài nguyên phía trong là rỗng hoặc lỗi HTTP không?
3. Tại sao policy từ chối `private` trong bài không được giải thích thành quy tắc cấm mọi private HTTP cache của RFC?
4. `writeAttempts === 1`, `writes === 0`, `pending === true` cho phép UI nói gì và chưa cho phép nói gì?
5. Một Promise trả `STORED_NOT_PUBLISHABLE` có thể được đổi thành “đã hủy nên chưa từng ghi” không?
6. Vì sao `hasRecord === true` và một lần ghi trước thành công vẫn chưa đủ để trả text ở lần đọc sau?

<details>
<summary>Mở đáp án và giải thích</summary>

1. Object 404 có HTTP status được chỉ định, type của phản hồi tổng hợp là `default` và `ok` sai; `Response.error()` có type `error`, status 0. Cả hai object ở thí nghiệm đều được tạo trong RAM. Không kết luận có một giao dịch mạng nào đã xảy ra.
2. Không. Ta đang quan sát filtered response theo hợp đồng nền tảng, không được suy ra những chi tiết không phơi ra. Policy của lab từ chối type đó mà không đi sâu đọc payload.
3. RFC phân biệt shared và private HTTP cache. Bài chỉ chọn phạm vi một tài nguyên công khai nên từ chối enum `private` như một chính sách sản phẩm hẹp, không viết lại nghĩa thuật ngữ HTTP.
4. Đã có một ứng viên tới cổng ghi và đang chờ. Chưa có lần thay slot do thao tác đó. Không được nói bản mới đã chốt, càng không được nói có bản offline bền vững.
5. Không. Ca test chốt trước rồi thu hồi cho thấy `writes === 1`. Kết quả không còn quyền công bố theo ý định cũ, nhưng không chứng minh rollback. Thao tác dọn sau đó, nếu có trong thiết kế khác, là công việc riêng.
6. Quyền, epoch, version và deadline có thể không còn phù hợp. Cổng đọc phải xác nhận hợp đồng hiện tại; từ chối đọc cũng không tự chứng minh đã xóa mọi byte hay mọi bản sao.

</details>

## Checklist trước khi xuất bản

- [ ] Gọi đúng tên HTTP status, type `error`, type `opaque` và lỗi thao tác ghi.
- [ ] Tách câu hỏi nền tảng nhận hay không khỏi câu hỏi ứng dụng có nên lưu không.
- [ ] Có danh mục tài nguyên được giữ và mục đích cụ thể, không chỉ một phép kiểm `ok`.
- [ ] Trường phân loại chưa biết đi về nhánh từ chối, không mặc định `public`.
- [ ] Fixture không chứa dữ liệu riêng; type bị loại không làm tăng `bodyReads`.
- [ ] Payload có giới hạn nhỏ và đơn vị rõ; không dùng độ dài chuỗi tùy ý như số byte Unicode.
- [ ] Đường từ chối giữ bản công khai cũ, không dùng lệnh xóa rộng để che lỗi.
- [ ] Chờ kết quả thao tác trước khi chốt thông báo; ghi rõ phạm vi RAM của bằng chứng.
- [ ] Kiểm quyền và deadline ở đúng điểm, không tự gia hạn ứng viên sau khoảng chờ.
- [ ] Đường đọc kiểm schema/quyền/thời hạn lại, không lấy slot tồn tại làm quyền sử dụng.
- [ ] View có ownership và cleanup; callback muộn không vẽ vào world mới.
- [ ] Không bê guard RAM thành lời hứa cancel/rollback của Cache API native; ghi riêng những gì chưa thử.

## Tổng kết

Bài chọn một mô hình đủ nhỏ để nhìn thấy việc **không lưu** cũng là một kết quả có chủ đích. Thành công của cổng metadata chưa phải thành công của body, thành công của body chưa phải kết quả ghi, và một record đã ghi chưa phải quyền sử dụng không thời hạn. Các ranh giới đó làm thông báo UI chính xác hơn và giảm lượng dữ liệu được giữ theo thói quen.

Bộ kiểm thử công bố cùng các lời giải là mã học tập tự thiết kế, không sao chép một engine hay thuật toán Cache API. Thí nghiệm `Response` chỉ tạo object trong RAM. Kiểm mô hình, DOM shim hoặc parser không chứng minh có một phiên trình duyệt thật đã chạy, không đo quota, không kiểm lưu bền vững và không xác nhận accessibility. Khi soạn, mã đã lưu được chạy trên **Node v24.24.0**: bộ công bố **132 assertions trên 14 ca**, thêm **107 assertions logic/biên** và **78 assertions DOM/event-shim** đều PASS. Chín đơn vị JavaScript/script compile PASS; cả năm lời giải đã thực thi, các assertion của thí nghiệm Response tổng hợp cũng PASS. Bẫy truy cập native cache/storage/network không bị gọi. Đây là kiểm thử Node và shim có kiểm soát, không phải chạy trình duyệt native. **CacheStorage/HTTP/CORS/opaque filtering/quota/persistence/service-worker lifecycle/rendering/keyboard/AT đều NOT_TESTED.**

**Kiểm duyệt độc lập Phase 2:** Đã đối chiếu lại nguồn sơ cấp về filtered response, điều kiện Cache API, chỉ thị HTTP và tối thiểu hóa dữ liệu; việc đối chiếu không phải kiểm thử trình duyệt. Trên Node v24.24.0, bộ công bố chạy lại đạt **132 assertions/14 ca**; **187 assertions logic/biên** độc lập kiểm cổng từ chối, accessor không được gọi, biên thời hạn, lỗi observer, single-flight và thứ tự thu hồi trước/sau chốt. **203 assertions DOM/event-shim** kiểm các preset, đổi world khi đang chờ, kết quả muộn và tháo listener; cả năm lời giải cùng **41 snippet assertions** chạy PASS, **chín đơn vị JavaScript/script** compile PASS. Không phát hiện lỗi cần đổi core; cả chín fenced blocks gốc giữ nguyên từng byte. Bẫy truy cập cache/storage/network native có số lần gọi bằng 0; các giới hạn NOT_TESTED ở trên vẫn giữ nguyên.

Đừng mở rộng lab bằng dữ liệu tài khoản, URL thật, nội dung riêng tư, thao tác mạng, thao tác cache native hoặc tăng kích thước để thử sức chịu tải. Một bài tập về phân loại và quyền công bố không cần những việc đó. Khi chuyển ý tưởng sang dự án, hãy thiết kế adapter và cách nghiệm thu riêng, chỉ trong phạm vi dữ liệu và môi trường đã được cho phép.

## Tài liệu tham khảo

Các nguồn sơ cấp sau được đối chiếu ngày **17-12-2026**. Living Standard và Editor’s Draft có thể thay đổi; chúng không phải bảng xác nhận tất cả trình duyệt đã có cùng hành vi. Các enum, slot RAM, TTL 20 nhịp, giới hạn 96 ký tự và lựa chọn status 200 là chính sách minh họa riêng của bài.

1. [WHATWG Fetch: response và filtered response](https://fetch.spec.whatwg.org/#concept-filtered-response-opaque): phân biệt type quan sát được, đặc biệt opaque và opaque-redirect; không suy nội dung bị che.
2. [WHATWG Fetch: Response class](https://fetch.spec.whatwg.org/#response-class): đối chiếu `Response.error()`, `status`, `ok` và phản hồi tổng hợp của thí nghiệm nhỏ.
3. [W3C Service Workers: Cache interface](https://w3c.github.io/ServiceWorker/#cache-interface): đối chiếu ràng buộc `put`, `add`, `addAll`; không đồng nhất chúng với chính sách của slot.
4. [RFC 9111: HTTP caching và response directives](https://httpwg.org/specs/rfc9111.html#response.cache-control): ngữ cảnh của `private`, `no-store`, `no-cache`; tách khỏi quyết định lưu do ứng dụng quản lý.
5. [W3C Privacy Principles: data minimization](https://www.w3.org/TR/privacy-principles/#data-minimization): cơ sở để giữ đúng dữ liệu cần cho mục đích đã nêu, không thu thập thêm chỉ vì có thể.
6. [ECMAScript: Object.getOwnPropertyDescriptors](https://tc39.es/ecma262/multipage/fundamental-objects.html#sec-object.getownpropertydescriptors): đối chiếu cách lấy descriptor trong validator dữ liệu thường, không diễn giải nó thành sandbox cho mọi object.
