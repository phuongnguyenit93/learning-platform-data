# Phân biệt lỗi mạng, lỗi HTTP và lỗi phân tích dữ liệu

> **Trọng tâm bài học:** Phân biệt chưa có phản hồi, HTTP thất bại, lỗi đọc body, lỗi cú pháp JSON và dữ liệu sai hợp đồng bằng ranh giới nơi chúng xuất hiện. **Nguyên tắc cốt lõi:** Giữ dữ kiện đã quan sát được như phase và status, không gán nguyên nhân mạng chỉ từ một ngoại lệ và không để lỗi phụ che mất lỗi chính.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Đặt riêng ranh giới gọi vận chuyển, kiểm tra HTTP, đọc body, phân tích JSON và kiểm tra dữ liệu.
- Giải thích vì sao `catch` không đồng nghĩa với mất mạng và vì sao `200` không bảo đảm có dữ liệu dùng được.
- Giữ thông tin HTTP gốc khi một phản hồi lỗi đồng thời có phần thân sai định dạng.
- Xây thông báo cho người học mà không khẳng định nguyên nhân chưa có bằng chứng.
- Kiểm thử các nhánh bằng dữ kiện xác định, đồng thời ghi rõ những gì bộ giả lập chưa kiểm tra.

Bạn cần biết `async`/`await`, Promise, `try`/`catch`, thao tác DOM cơ bản và hình dạng của một `Response`.

Một danh mục không hiển thị có thể do chưa lấy được phản hồi, do máy chủ trả lỗi, do phần thân không đọc được, hoặc do dữ liệu không đúng hợp đồng. Các trường hợp ấy có thể cùng đi vào một `catch`, nhưng không có nghĩa chúng cùng một nguyên nhân hay cần cùng một cách xử lý.

Bài này xây một bộ phân loại theo **ranh giới quan sát được**. Toàn bộ tình huống thực hành dùng dữ liệu nhúng và `Response` tạo tại chỗ, không gửi yêu cầu ra mạng. Mục đích là học cách tổ chức mã và thông báo lỗi, không giả lập thành công đường truyền, chính sách trình duyệt hay một máy chủ thật.

## 1. Bốn câu hỏi trước khi gọi tên một lỗi

Hãy hình dung giao diện cần hai mục học: “DOM căn bản” và “Sự kiện”. Thay vì hỏi ngay “server hay mạng hỏng?”, hỏi theo thứ tự:

1. Lời gọi vận chuyển đã trả về một phản hồi cho mã ứng dụng chưa?
2. Phản hồi có cho phép ứng dụng quan sát thông tin cần thiết và có trạng thái phù hợp không?
3. Phần thân đã đọc và phân tích thành dữ liệu chưa?
4. Dữ liệu ấy có đáp ứng hợp đồng riêng của danh mục không?

Câu trả lời ở bước trước quyết định có nên đi tiếp hay không. Một lỗi HTTP đã rõ không cần bị thay bằng lỗi JSON chỉ vì trang báo lỗi không phải JSON. Ngược lại, phản hồi `200` chưa đủ để giao diện dùng `data.items.map(...)` ngay.

| Ranh giới | Dữ kiện đã có | Nhãn phù hợp trong ứng dụng mẫu | Điều chưa thể kết luận |
| --- | --- | --- | --- |
| Vận chuyển từ chối | Không nhận được `Response` ở ranh giới gọi | `transport` | Chưa phân biệt được mất kết nối, cấu hình yêu cầu, chính sách hay lỗi adapter chỉ bằng tên ngoại lệ |
| Phản hồi bị giới hạn | Có đối tượng nhưng không quan sát được trạng thái/body cần dùng | `unavailable` | Không có “HTTP 0” để xử lý như một mã phản hồi máy chủ |
| HTTP không thành công | Có status đọc được, ngoài khoảng thành công | `http` | Chưa biết toàn bộ nguyên nhân phía máy chủ |
| Đọc body thất bại | Có status, nhưng chưa có toàn bộ chuỗi nội dung | `body_read` | Không được khẳng định JSON sai cú pháp |
| JSON sai cú pháp | Đã đọc được chuỗi, `JSON.parse` thất bại | `parse` | Chưa chắc hợp đồng dữ liệu là đúng nếu chỉ sửa cú pháp |
| JSON đúng, dữ liệu sai | Có giá trị JavaScript nhưng không đạt bộ kiểm tra | `schema` | HTTP và cú pháp không phải bảo chứng nghiệp vụ |

Các nhãn trong bảng là **thiết kế của bài**, không phải các lớp lỗi chuẩn do Fetch tự cấp. Chúng tách trách nhiệm trong một ứng dụng học tập có hợp đồng cố định.

Sơ đồ sau thể hiện thứ tự của bộ phân loại **sau khi mã tình huống đã hợp lệ**. Nhánh đầu gộp lỗi adapter sai kiểu với lời gọi bị từ chối để giữ hình gọn; mã bên dưới vẫn tách `client`, `transport` và `cancelled` theo nơi xuất hiện, không suy ra hạ tầng hỏng.

```mermaid
flowchart TD
    A["Gọi fixture nội bộ"] --> B{"Nhận Response đúng kiểu?"}
    B -->|Không| C["client, transport hoặc cancelled theo ranh giới"]
    B -->|Có| D{"Phản hồi quan sát được?"}
    D -->|Không| E["unavailable, không suy ra mã HTTP"]
    D -->|Có| F{"HTTP ok?"}
    F -->|Không| G["http, giữ status, không parse body lỗi"]
    F -->|Có| H{"Có biểu diễn và media đúng hợp đồng?"}
    H -->|Không| I["empty hoặc media theo điều kiện"]
    H -->|Có| J{"Đọc body hoàn tất?"}
    J -->|Không| K["body_read hoặc cancelled ở phase body"]
    J -->|Có| L{"JSON đúng cú pháp?"}
    L -->|Không| M["parse, giữ status"]
    L -->|Có| N{"Dữ liệu đúng schema?"}
    N -->|Không| O["schema, không tự ép kiểu"]
    N -->|Có| P["Trả danh mục đã kiểm tra"]
```

Một `catch` cuối chuỗi vẫn có thể gom các lỗi để trình bày. Điều quan trọng là không đánh mất thông tin từ từng ranh giới trước đó.

### 1.1. Điều Fetch bảo đảm và điều ứng dụng tự quyết

`fetch()` có thể hoàn thành với `Response` cho phản hồi `404` hoặc `503`; ứng dụng phải kiểm tra trạng thái. `response.ok` đúng khi status nằm trong `200–299`. Trường hợp Fetch xử lý như network error làm Promise bị từ chối; lỗi dựng yêu cầu cũng có thể làm Promise bị từ chối. Vì vậy, không suy ngược từ một `TypeError` rằng thiết bị chắc chắn mất mạng. [WHATWG Fetch: fetch methods](https://fetch.spec.whatwg.org/#fetch-method), [WHATWG Fetch: Response](https://fetch.spec.whatwg.org/#response-class).

Từ những cơ chế đó, bài chọn nguyên tắc: **ghi nhận giai đoạn đã thất bại trước, điều tra nguyên nhân sau**. Thông báo “Chưa tải được danh mục” trung thực hơn “Bạn bị mất Wi-Fi” khi chưa xác minh được kết nối.

## 2. Lỗi HTTP: có phản hồi không có nghĩa nghiệp vụ thành công

Mã HTTP là thông tin có giá trị, không phải một ngoại lệ mà JavaScript tự ném hộ ứng dụng. `404` diễn đạt tài nguyên không tìm thấy; `503` diễn đạt dịch vụ tạm không sẵn sàng. `204` thuộc nhóm thành công nhưng không có nội dung phản hồi. Cách một endpoint dùng các mã ấy phải được đối chiếu với hợp đồng của endpoint. [RFC 9110: status codes](https://www.rfc-editor.org/rfc/rfc9110.html#section-15).

Giả sử danh mục có hợp đồng riêng: “phản hồi thành công phải chứa đối tượng JSON có mảng `items`”. Khi đó:

- `404` là nhánh HTTP, dù body là một trang HTML hay JSON lỗi.
- `503` vẫn là nhánh HTTP, kể cả body có trường `message` dễ đọc.
- `204` là thành công ở lớp HTTP nhưng không cung cấp biểu diễn mà danh mục yêu cầu. Bài dùng nhãn `empty`, không gọi nó là HTTP thất bại.
- `200` với `items: []` có thể là danh mục rỗng hợp lệ. Không nhầm **mảng rỗng** với **không có body**.

### 2.1. Vì sao kiểm tra status trước khi phân tích body?

Đoạn mã sau có hai việc trộn lẫn:

```js
// Minh họa thứ tự không phù hợp khi cần ưu tiên thông tin HTTP.
async function parseBeforeStatus(response) {
  const data = await response.json();
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }
  return data;
}
```

Với `404` có body `<!doctype html>...`, lời gọi đọc JSON có thể thất bại trước khi chương trình đến `if`. Bản ghi cuối cùng chỉ còn lỗi phân tích, trong khi thông tin HTTP đã có sẵn.

Trong ứng dụng mẫu, thứ tự được đảo lại. Gặp HTTP thất bại thì giữ `kind: "http"` và `status`. Nội dung lỗi phụ chỉ được bổ sung nếu thực sự cần, không được thay thế trạng thái chính. Đó là chính sách phân loại có chủ đích, không phải tuyên bố rằng một phản hồi chỉ có thể sai ở đúng một lớp.

## 3. Body, JSON và hình dạng dữ liệu là ba việc khác nhau

### 3.1. `response.json()` làm nhiều hơn tên gọi ngắn gọn của nó

Đọc body và phân tích JSON đều nằm trong công việc của `json()`. Phương thức có thể thất bại vì body đã bị dùng/khóa, vì lỗi khi đọc hoặc giải mã, vì bị hủy, hoặc vì nội dung không phân tích được. Vì thế, một `catch` bao quanh `json()` không đủ để gọi mọi lỗi trong đó là “JSON sai”. [MDN: Response.json()](https://developer.mozilla.org/en-US/docs/Web/API/Response/json).

Để dạy ranh giới rõ hơn, bài dùng hai bước:

```js
// Chỉ minh họa hai giai đoạn; khối try/catch đầy đủ nằm trong demo.
async function readThenParse(response) {
  const raw = await response.text(); // Có thể lỗi trước khi có raw đầy đủ.
  const data = JSON.parse(raw);      // Lúc này mới xét cú pháp JSON.
  return data;
}
```

Cách tách này phục vụ khả năng chẩn đoán và kiểm thử của ví dụ. Nó không phải một bộ đọc stream dung lượng lớn hay một bộ giải mã byte nghiêm ngặt. Demo chỉ chứa những chuỗi nhúng nhỏ; không suy ra rằng có thể đọc mọi phản hồi sản xuất vào bộ nhớ mà không có giới hạn.

### 3.2. JSON hợp lệ có thể không phải đối tượng mong muốn

`JSON.parse` nhận văn bản JSON và tạo một giá trị JavaScript; cú pháp JSON cho phép cả số, chuỗi, `null`, mảng và đối tượng. Sai cú pháp gây `SyntaxError`, nhưng tên trường nghiệp vụ không thuộc kiểm tra cú pháp. [ECMAScript: JSON.parse](https://tc39.es/ecma262/multipage/structured-data.html#sec-json.parse).

Với danh mục của bài, cả ba chuỗi này đều có cú pháp JSON hợp lệ:

```json
{"items":[{"id":1,"title":"DOM căn bản"}]}
```

```json
{"items":[{"id":1,"title":17}]}
```

```json
null
```

Chỉ chuỗi thứ nhất đáp ứng hợp đồng mẫu. Chuỗi thứ hai có tên bài là số; chuỗi thứ ba không có cấu trúc danh mục. Bộ kiểm tra dữ liệu phải quyết định các trường hợp ấy, không ép kiểu cho qua rồi mong DOM tự sửa.

### 3.3. Content-Type là một điều kiện hợp đồng, không phải phép kiểm tra cú pháp

Ứng dụng mẫu chỉ chấp nhận media type `application/json`, không phân biệt hoa thường và cho phép phần tham số sau dấu `;`. Đây là chính sách hẹp của danh mục giả định. Nó không khẳng định rằng mọi API JSON đều phải loại các media type có hậu tố `+json`.

Header phù hợp chưa chứng minh body đúng; header không phù hợp được báo bằng `media` trước khi parse theo chính sách đã công bố. Cách này giúp ca “trang HTML với status 200” không bị gán nhầm thành thành công. Nếu hợp đồng thật chấp nhận nhiều kiểu, hãy liệt kê rõ chúng, thay vì dùng `includes("json")` như một bộ phân tích media type tổng quát.

## 4. Hủy tác vụ và phản hồi không quan sát được

### 4.1. Hủy là một kết quả riêng, không nhất thiết là sự cố cần báo đỏ

Trong demo, người học có thể bấm Hủy. Bộ hẹn giờ nội bộ từ chối bằng chính `signal.reason`, rồi bộ phân loại đối chiếu lý do đó với signal mà thao tác sở hữu. Không dựa riêng vào một chuỗi tên như `"AbortError"`.

AbortController hỗ trợ truyền lý do hủy. Nếu Fetch bị hủy sau khi đã trả phản hồi, việc đọc body vẫn có thể thất bại; hủy không chỉ thuộc giai đoạn chờ header. [DOM Standard: aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities), [WHATWG Fetch: abort fetch](https://fetch.spec.whatwg.org/#abort-fetch).

Demo có signal cùng ngữ cảnh và fixture được kiểm soát. Kiểm tra đồng nhất lý do ở đây là chính sách của fixture, không phải bộ nhận diện mọi lỗi hủy qua adapter bên thứ ba hay giữa các realm. Khi chuyển sang hệ thống khác, phải kiểm tra lại cách thư viện truyền nguyên nhân hủy.

### 4.2. Không có “HTTP 0” như một mã máy chủ

`opaque` và `opaqueredirect` không cho script thấy status/body theo cách một phản hồi đọc được cho phép. Chỉ nhìn `status === 0` không đủ để kết luận máy chủ trả lỗi gì. `Response.error()` tạo đối tượng kiểu `error`, nhưng lỗi mạng thật trong `fetch()` thường được biểu lộ bằng Promise bị từ chối, không phải bằng một lần resolve trả đối tượng ấy. [MDN: Response.type](https://developer.mozilla.org/en-US/docs/Web/API/Response/type).

Bài dùng `Response.error()` **chỉ để kiểm tra nhánh phòng vệ** `unavailable`. Nó không mô phỏng toàn bộ CORS, chuyển hướng hay đường truyền. Không đổi chính sách truy cập để “né” nhánh lỗi; cần sửa đúng cấu hình và hợp đồng trong môi trường được phép, ngoài phạm vi demo ngoại tuyến này.

## 5. Hợp đồng thực hành: bộ danh mục ngoại tuyến

Lưu đoạn HTML đầy đủ ở mục sau vào một tệp cục bộ rồi mở bằng trình duyệt hỗ trợ `Response`, `ReadableStream` và `AbortController`. Trang không có thư viện, phông chữ ngoài, tài nguyên từ xa, lưu trữ bền vững hay mã gửi dữ liệu. Nút “Tải tình huống” chỉ gọi hàm fixture nội bộ.

Dữ kiện cố định:

- Danh mục hợp lệ có hai bài với ID nguyên dương và tên là chuỗi không trắng.
- Tối đa 20 bài, tên dài tối đa 80 đơn vị mã UTF-16 sau khi trim; ID không trùng.
- Cho phép mảng `items` rỗng; các trường ngoài hợp đồng được bỏ qua chứ không dùng để dựng HTML.
- Mỗi lượt có độ trễ mô phỏng 500 ms để bấm Hủy; đây không phải số đo mạng.
- Chỉ một lượt chạy tại một thời điểm. Nút và ô chọn bị khóa trong lúc chạy, trừ nút Hủy.
- Không tự thử lại. Người học chủ động chọn một tình huống khác hoặc chạy lại tình huống cũ.

| Mã tình huống | Dữ kiện nhúng | Kết quả mong đợi |
| --- | --- | --- |
| `ok` | 200, JSON đúng, hai mục hợp lệ | Hai tên bài; không có lỗi |
| `empty-list` | 200, JSON có `items: []` | Danh mục hợp lệ, 0 mục |
| `http404` | 404, body cố ý không phải JSON | `http`, phase `status`, status 404 |
| `http503` | 503, body JSON có thông tin phụ | `http`, phase `status`, status 503 |
| `no-response` | Fixture từ chối bằng TypeError | `transport`, phase `request`, status null |
| `bad-json` | 200, media đúng, dấu JSON thiếu | `parse`, phase `parse`, status 200 |
| `wrong-shape` | 200, JSON đúng nhưng title là số | `schema`, phase `validate`, status 200 |
| `wrong-media` | 200, media text/html | `media`, phase `headers`, status 200 |
| `no-content` | 204, body null | `empty`, phase `representation`, status 204 |
| `body-error` | 200, stream phát lỗi trước khi đọc xong | `body_read`, phase `body`, status 200 |
| `body-used` | 200, body đã được fixture đọc | `body_read`, phase `body`, status 200 |
| `unavailable` | Đối tượng `Response.error()` do fixture tạo | `unavailable`, phase `response`, status null |

Lỗi HTTP được ưu tiên hơn lỗi body trong hợp đồng phân loại này. Vì vậy `http404` là một ca đặc biệt quan trọng: nếu kết quả thành `parse`, thứ tự kiểm tra đã bị thay đổi sai với thiết kế.

## 6. Ví dụ hoàn chỉnh: phân loại theo từng ranh giới

**Kịch bản đầu-cuối cần đạt:** Mở tệp gốc, chạy `ok` để thấy đúng “1. DOM căn bản” và “2. Sự kiện”; chuyển sang `bad-json` để thấy danh mục cũ được xóa và bản ghi `parse`/`parse`/200; chạy lại `ok` để thấy hai mục và điều khiển tiếp tục dùng được. Ca `http404` phải giữ 404 ngay cả khi body không phải JSON. Bảng 12 tình huống ở trên là bộ đầu vào, còn tên bài, trạng thái nút và chẩn đoán có giới hạn là đầu ra đối chiếu.

Mã dưới đây tự chứa. Các phần “Lõi” và “Giao diện” có ranh giới rõ để có thể kiểm thử lõi độc lập. Không thay `fixtureTransport` bằng mạng thật chỉ để thử lỗi; các ca cần thiết đã có sẵn.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phân loại lỗi danh mục ngoại tuyến</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; margin: 2rem auto;
      max-width: 52rem; padding: 0 1rem; }
    button, select { font: inherit; margin: .3rem; max-width: 100%; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; padding: 1rem;
      background: #f1f3f5; color: #15202b; }
    #state { min-height: 3.2em; }
    .note { border-left: .3rem solid #3859a6; padding-left: 1rem; }
  </style>
</head>
<body>
  <h1>Danh mục ngoại tuyến</h1>
  <p class="note">Mọi dữ liệu ở trong tệp. Không có yêu cầu mạng thật.</p>
  <label for="scenario">Tình huống</label>
  <select id="scenario">
    <option value="ok">200: hai bài hợp lệ</option>
    <option value="empty-list">200: mảng rỗng hợp lệ</option>
    <option value="http404">404: body không phải JSON</option>
    <option value="http503">503: body JSON</option>
    <option value="no-response">Từ chối trước khi có phản hồi</option>
    <option value="bad-json">200: JSON sai cú pháp</option>
    <option value="wrong-shape">200: JSON sai hình dạng</option>
    <option value="wrong-media">200: media type không phù hợp</option>
    <option value="no-content">204: không có biểu diễn danh mục</option>
    <option value="body-error">200: lỗi đọc stream</option>
    <option value="body-used">200: body đã dùng</option>
    <option value="unavailable">Phản hồi không dùng được</option>
  </select>
  <button id="load" type="button">Tải tình huống</button>
  <button id="cancel" type="button" disabled>Hủy</button>
  <p id="state" role="status" aria-live="polite">Chưa chạy tình huống.</p>
  <ul id="catalog" aria-label="Danh mục bài học"></ul>
  <h2>Thông tin chẩn đoán có giới hạn</h2>
  <pre id="diagnostic">Chưa có kết quả.</pre>

  <script>
  "use strict";

  // --- Lõi: không phụ thuộc DOM, không gọi fetch ---
  const CASE_KEYS = Object.freeze([
    "ok", "empty-list", "http404", "http503", "no-response", "bad-json",
    "wrong-shape", "wrong-media", "no-content", "body-error", "body-used",
    "unavailable"
  ]);
  const GOOD = Object.freeze({ items: [
    { id: 1, title: "DOM căn bản" },
    { id: 2, title: "Sự kiện" }
  ] });

  class CatalogIssue extends Error {
    constructor(kind, phase, message, { status = null, cause } = {}) {
      super(message);
      this.name = "CatalogIssue";
      this.kind = kind;
      this.phase = phase;
      this.status = status;
      this.cause = cause;
    }
  }

  function wasOwnCancellation(error, signal) {
    return Boolean(signal && signal.aborted && error === signal.reason);
  }

  function delay(ms, signal) {
    return new Promise((resolve, reject) => {
      if (signal && signal.aborted) {
        reject(signal.reason);
        return;
      }
      const finish = () => {
        if (signal) signal.removeEventListener("abort", stop);
        resolve();
      };
      const timer = setTimeout(finish, ms);
      const stop = () => {
        clearTimeout(timer);
        if (signal) signal.removeEventListener("abort", stop);
        reject(signal.reason);
      };
      if (signal) signal.addEventListener("abort", stop, { once: true });
    });
  }

  function jsonResponse(data, status = 200) {
    return new Response(JSON.stringify(data), {
      status,
      headers: { "Content-Type": "application/json; charset=utf-8" }
    });
  }

  async function fixtureTransport(key, { signal, latency = 500 } = {}) {
    await delay(latency, signal);
    switch (key) {
      case "ok": return jsonResponse(GOOD);
      case "empty-list": return jsonResponse({ items: [] });
      case "http404": return new Response("Trang không tìm thấy", {
        status: 404, headers: { "Content-Type": "text/html" }
      });
      case "http503": return jsonResponse({ note: "Bảo trì giả lập" }, 503);
      case "no-response": throw new TypeError("Fixture từ chối vận chuyển");
      case "bad-json": return new Response('{"items":[', {
        status: 200, headers: { "Content-Type": "application/json" }
      });
      case "wrong-shape": return jsonResponse({ items: [{ id: 1, title: 17 }] });
      case "wrong-media": return new Response("Trang thông báo nội bộ", {
        status: 200, headers: { "Content-Type": "text/html" }
      });
      case "no-content": return new Response(null, { status: 204 });
      case "body-error": return new Response(new ReadableStream({
        start(controller) {
          controller.error(new TypeError("Fixture stream bị lỗi"));
        }
      }), { status: 200, headers: { "Content-Type": "application/json" } });
      case "body-used": {
        const response = jsonResponse(GOOD);
        await response.text();
        return response;
      }
      case "unavailable": return Response.error();
      default: throw new RangeError("Mã fixture không tồn tại");
    }
  }

  function validCatalog(data) {
    if (data === null || typeof data !== "object" || Array.isArray(data)) {
      return false;
    }
    if (!Array.isArray(data.items) || data.items.length > 20) return false;
    const ids = new Set();
    for (const item of data.items) {
      if (item === null || typeof item !== "object" || Array.isArray(item)) {
        return false;
      }
      if (!Number.isSafeInteger(item.id) || item.id <= 0 || ids.has(item.id)) {
        return false;
      }
      if (typeof item.title !== "string") return false;
      const title = item.title.trim();
      if (title.length === 0 || title.length > 80) return false;
      ids.add(item.id);
    }
    return true;
  }

  async function loadCatalog(key, {
    signal,
    transport = fixtureTransport,
    latency = 500
  } = {}) {
    if (!CASE_KEYS.includes(key)) {
      throw new CatalogIssue("client", "prepare", "Mã tình huống không hợp lệ.");
    }

    let response;
    try {
      response = await transport(key, { signal, latency });
    } catch (cause) {
      if (wasOwnCancellation(cause, signal)) {
        throw new CatalogIssue("cancelled", "request", "Đã hủy lượt tải.", { cause });
      }
      throw new CatalogIssue("transport", "request",
        "Chưa nhận được phản hồi cho danh mục.", { cause });
    }

    // Fixture cùng realm phải trả Response. Không phải bộ kiểm tra cross-realm.
    if (!(response instanceof Response)) {
      throw new CatalogIssue("client", "response", "Adapter không trả Response.");
    }
    if (["opaque", "opaqueredirect", "error"].includes(response.type)) {
      throw new CatalogIssue("unavailable", "response",
        "Không quan sát được phản hồi mà danh mục cần.");
    }
    if (!response.ok) {
      // Không đọc body lỗi trong demo nhỏ này; giữ status làm lỗi chính.
      throw new CatalogIssue("http", "status", "Danh mục trả trạng thái HTTP lỗi.", {
        status: response.status
      });
    }
    if (response.status === 204 || response.status === 205) {
      throw new CatalogIssue("empty", "representation",
        "HTTP thành công nhưng thiếu biểu diễn danh mục.", { status: response.status });
    }
    const media = (response.headers.get("Content-Type") || "")
      .split(";", 1)[0].trim().toLowerCase();
    if (media !== "application/json") {
      throw new CatalogIssue("media", "headers",
        "Kiểu nội dung không đúng hợp đồng danh mục.", { status: response.status });
    }

    let raw;
    try {
      raw = await response.text();
    } catch (cause) {
      if (wasOwnCancellation(cause, signal)) {
        throw new CatalogIssue("cancelled", "body", "Đã hủy đọc danh mục.", {
          status: response.status, cause
        });
      }
      throw new CatalogIssue("body_read", "body", "Không đọc xong phần thân phản hồi.", {
        status: response.status, cause
      });
    }

    let data;
    try {
      data = JSON.parse(raw);
    } catch (cause) {
      throw new CatalogIssue("parse", "parse", "Nội dung không có cú pháp JSON hợp lệ.", {
        status: response.status, cause
      });
    }
    if (!validCatalog(data)) {
      throw new CatalogIssue("schema", "validate", "Dữ liệu không đúng hình dạng danh mục.", {
        status: response.status
      });
    }
    return data;
  }

  // --- Giao diện ---
  const scenario = document.querySelector("#scenario");
  const loadButton = document.querySelector("#load");
  const cancelButton = document.querySelector("#cancel");
  const state = document.querySelector("#state");
  const catalog = document.querySelector("#catalog");
  const diagnostic = document.querySelector("#diagnostic");
  let activeController = null;

  function setBusy(busy) {
    scenario.disabled = busy;
    loadButton.disabled = busy;
    cancelButton.disabled = !busy;
  }

  function showCatalog(data) {
    const fragment = document.createDocumentFragment();
    for (const item of data.items) {
      const li = document.createElement("li");
      li.textContent = `${item.id}. ${item.title.trim()}`;
      fragment.append(li);
    }
    catalog.replaceChildren(fragment);
  }

  async function runSelected() {
    if (activeController !== null) return;
    const controller = new AbortController();
    activeController = controller;
    setBusy(true);
    catalog.replaceChildren();
    diagnostic.textContent = "Chờ kết quả…";
    state.textContent = "Đang chạy tình huống ngoại tuyến…";
    try {
      const data = await loadCatalog(scenario.value, { signal: controller.signal });
      showCatalog(data);
      state.textContent = `Danh mục hợp lệ: ${data.items.length} mục.`;
      diagnostic.textContent = JSON.stringify({ result: "success", count: data.items.length }, null, 2);
    } catch (error) {
      const issue = error instanceof CatalogIssue ? error : new CatalogIssue(
        "unexpected", "application", "Giao diện gặp lỗi ngoài bộ phân loại.", { cause: error }
      );
      state.textContent = issue.kind === "cancelled" ? issue.message
        : `Chưa hiển thị được danh mục. ${issue.message}`;
      diagnostic.textContent = JSON.stringify({
        kind: issue.kind,
        phase: issue.phase,
        status: issue.status,
        causeName: issue.cause && typeof issue.cause.name === "string"
          ? issue.cause.name : null
      }, null, 2);
    } finally {
      activeController = null;
      setBusy(false);
    }
  }

  loadButton.addEventListener("click", runSelected);
  cancelButton.addEventListener("click", () => {
    if (activeController !== null) {
      activeController.abort(new DOMException("Người học đã hủy.", "AbortError"));
    }
  });
  </script>
</body>
</html>
```

### 6.1. Các quyết định cố ý trong mã

**Không suy đoán mạng.** `no-response` ném TypeError do fixture tự tạo. Kết quả chỉ chứng minh nhánh “chưa nhận Response” hoạt động; nó không chứng minh DNS, Wi-Fi, TLS hay chính sách truy cập nào đã hỏng.

**Không phân tích body lỗi HTTP.** Demo ưu tiên status và dùng dữ liệu rất nhỏ, tại chỗ. Đây không phải khuyến nghị bỏ mặc body trong một máy khách mạng thật. Khi tích hợp thật, cần quy định việc đọc có giới hạn hoặc hủy body và kiểm tra cách quản lý tài nguyên của môi trường. Không thêm việc đọc phụ chỉ để trang trí thông báo nếu nó làm hỏng lỗi chính.

**Không cố sửa dữ liệu sai.** `title: 17` không được đổi thành `"17"` tự động; ID trùng không bị âm thầm gộp. Sửa nguồn dữ liệu hoặc thay hợp đồng công khai là quyết định riêng.

**Không đưa body thô vào giao diện.** Danh mục chỉ hiển thị các trường đã kiểm tra qua `textContent`. Khối chẩn đoán chỉ chứa nhãn, phase, status và tên nguyên nhân; không in stack, cookie, token, URL truy vấn hay toàn bộ phản hồi.

**Không tự thử lại.** Mỗi lần bấm là một lần chạy có chủ ý. Chỉ nhìn “lỗi” không đủ để quyết định có nên lặp một thao tác thật, nhất là thao tác làm thay đổi dữ liệu.

**Không nhận là mã sản xuất.** Bộ đọc không giới hạn byte, không kiểm tra timeout, không xử lý streaming lớn, không quản lý cache, không có theo dõi yêu cầu thật. Các phần đó cần hợp đồng và kiểm thử riêng.

### 6.2. Vì sao không có dữ liệu cũ còn lại sau lỗi?

`catalog.replaceChildren()` chạy ngay khi bắt đầu lượt mới. Thiết kế bài chọn xóa danh mục cũ và hiển thị rõ trạng thái. Một sản phẩm khác có thể giữ dữ liệu cũ để tránh màn hình trống, nhưng khi đó phải ghi “dữ liệu từ lần tải trước”, không để người dùng hiểu là kết quả mới.

Cả hai cách đều có thể hợp lý. Điều cần tránh là lỗi mới hiển thị cạnh danh mục cũ mà không có nhãn, khiến người dùng tưởng dữ liệu vừa được xác nhận.

## 7. Chạy thử theo hành trình có kết quả đối chiếu

### 7.1. Ca thành công rồi lỗi

1. Chọn “200: hai bài hợp lệ”, bấm Tải tình huống.
2. Sau độ trễ mô phỏng, danh sách có đúng hai tên đã công bố. Chẩn đoán có `result: "success"`, `count: 2`.
3. Chuyển sang “404: body không phải JSON”, bấm Tải tình huống.
4. Danh sách cũ biến mất. Kết quả là `kind: "http"`, `phase: "status"`, `status: 404`, không phải `parse`.
5. Chọn lại ca hợp lệ để xác nhận `finally` đã mở khóa điều khiển sau lỗi.

Hành trình này kiểm tra cả việc phân loại lẫn việc giao diện phục hồi từ lỗi. Một lần chạy trực tiếp hàm lõi chưa kiểm tra được phần khóa/mở nút.

### 7.2. Hai lỗi cùng status 200

Chạy lần lượt `bad-json` và `wrong-shape`:

- `bad-json` phải có `kind: "parse"`, `phase: "parse"`, `causeName: "SyntaxError"`.
- `wrong-shape` phải có `kind: "schema"`, `phase: "validate"`, `causeName: null`.

Cùng status không có nghĩa cùng giai đoạn hỏng. Đề xuất “sửa parser” cho ca `wrong-shape` sẽ đi sai hướng vì JSON đã được phân tích thành công.

### 7.3. Hủy trong lúc chờ

Chọn `ok`, bấm Tải tình huống rồi bấm Hủy trong khoảng 500 ms. Kết quả là `cancelled` ở phase `request`; danh sách không có mục và điều khiển mở lại.

Nếu bấm sau khi lượt đã xong thì nút Hủy đã bị vô hiệu hóa. Không lấy trường hợp bấm muộn để kết luận cơ chế hủy thất bại. Độ trễ là cửa sổ thử thao tác, không phải cam kết thời gian phản hồi chính xác.

Hành trình này chỉ thử hủy **timer fixture trước phản hồi**. Nó không thử hủy một kết nối hoặc stream mạng thật, dù lõi có nhánh xử lý hủy trong khi đọc body.

### 7.4. Bộ kiểm tra lõi ngay trong Console

Sau khi mở trang, có thể chạy hàm dưới đây trong Console cùng trang. Nó không gọi mạng; mỗi ca yêu cầu `latency: 0`. Các trường kiểm tra là hợp đồng của bài, không phải thông báo lỗi tự nhiên của mọi trình duyệt.

```js
async function verifyCatalogCases() {
  const assert = (condition, message) => {
    if (!condition) throw new Error(message);
  };
  const good = await loadCatalog("ok", { latency: 0 });
  assert(good.items.length === 2, "ok: cần hai bài");
  const empty = await loadCatalog("empty-list", { latency: 0 });
  assert(empty.items.length === 0, "empty-list: mảng rỗng hợp lệ");

  const cases = [
    ["http404", "http", "status", 404],
    ["http503", "http", "status", 503],
    ["no-response", "transport", "request", null],
    ["bad-json", "parse", "parse", 200],
    ["wrong-shape", "schema", "validate", 200],
    ["wrong-media", "media", "headers", 200],
    ["no-content", "empty", "representation", 204],
    ["body-error", "body_read", "body", 200],
    ["body-used", "body_read", "body", 200],
    ["unavailable", "unavailable", "response", null]
  ];
  for (const [key, kind, phase, status] of cases) {
    let issue;
    try {
      await loadCatalog(key, { latency: 0 });
    } catch (error) {
      issue = error;
    }
    assert(issue instanceof CatalogIssue, `${key}: phải thất bại có phân loại`);
    assert(issue.kind === kind, `${key}: sai kind`);
    assert(issue.phase === phase, `${key}: sai phase`);
    assert(issue.status === status, `${key}: sai status`);
  }

  const controller = new AbortController();
  const reason = new DOMException("Hủy ca kiểm tra", "AbortError");
  controller.abort(reason);
  let cancelled;
  try {
    await loadCatalog("ok", { signal: controller.signal, latency: 0 });
  } catch (error) {
    cancelled = error;
  }
  assert(cancelled instanceof CatalogIssue, "Hủy phải có CatalogIssue");
  assert(cancelled.kind === "cancelled", "Hủy không phải lỗi mạng");
  assert(cancelled.cause === reason, "Giữ đúng lý do hủy fixture");
  return "PASS: hai ca thành công, mười ca lỗi và ca hủy trước lượt.";
}

verifyCatalogCases().then(console.log).catch(console.error);
```

Không chạy `response.text()` trong Console trên đúng body đang định đưa cho logic ứng dụng rồi mong lần đọc tiếp vẫn còn nguyên. Khi cần quan sát, xác định trước ai sở hữu body. `bodyUsed` cũng không thay thế mọi kiểm tra về tình trạng stream. [WHATWG Fetch: Body mixin](https://fetch.spec.whatwg.org/#body-mixin).

## 8. Chẩn đoán ngoài demo: ghi điều thấy được, không ghi phỏng đoán

Một bản ghi hữu ích cần vừa đủ để nối với thao tác, nhưng không lấy thêm dữ liệu nhạy cảm không cần thiết. Với ứng dụng thật, có thể thiết kế bản ghi dạng:

```json
{
  "operation": "catalog.read",
  "phase": "parse",
  "kind": "parse",
  "status": 200,
  "attempt": 1,
  "bodyRecorded": false
}
```

Đây là **mẫu dữ liệu đề xuất**, không phải log đã thu thập hay bằng chứng cho một sự cố thật. Nếu tổ chức có quy định riêng về nhật ký và dữ liệu cá nhân, tuân theo quy định đó.

### 8.1. Phân biệt điều tra với xử lý giao diện

Người dùng thường chỉ cần biết thao tác chưa hoàn tất, dữ liệu có được giữ hay không, và có thể làm gì tiếp. Người phát triển cần thêm phase, status và dấu vết nội bộ phù hợp quyền truy cập. Không ép cùng một thông báo phục vụ cả hai nhóm.

Ví dụ cho ba ca trong bài:

| Nhãn | Thông báo cho người học | Gợi ý điều tra của người phát triển |
| --- | --- | --- |
| `transport` | “Chưa tải được danh mục. Bạn có thể thử lại.” | Xem lỗi tại ranh giới request; chưa gán nguyên nhân mạng cụ thể |
| `http`, 404 | “Chưa tìm thấy danh mục ở thao tác này.” | Đối chiếu định danh tài nguyên và hợp đồng phản hồi |
| `parse`, 200 | “Dữ liệu trả về chưa đọc được theo định dạng mong đợi.” | Đối chiếu media type, nội dung mẫu đã được phép và phiên bản hợp đồng |

Không yêu cầu người dùng tắt bảo vệ trình duyệt, nới chính sách truy cập hoặc công khai phản hồi riêng tư để xử lý một lỗi danh mục. Việc xác minh chính sách cần thực hiện đúng quyền hạn và môi trường, không thay thế bằng một thủ thuật phía client.

### 8.2. Những tín hiệu không đủ để phán quyết

- `navigator.onLine` không thay thế kết quả của thao tác cụ thể; bài không dùng nó để đổi nhãn lỗi.
- Một status đọc được không chứng minh toàn bộ body đã nhận đủ.
- Một `SyntaxError` bắt ở nơi quá rộng có thể đến từ mã khác, không nhất thiết từ JSON phản hồi.
- Có chữ `json` trong header không chứng minh cấu trúc `items` đúng.
- Một lần thử lại thành công không xác định ngược nguyên nhân của lần trước.
- Không có bản ghi máy chủ không đủ để chứng minh yêu cầu chưa rời thiết bị; cần đối chiếu đúng hệ thống ghi nhận.

Đây là các nguyên tắc suy luận thận trọng trong thiết kế chẩn đoán, không phải một danh sách kết luận về hạ tầng cụ thể.

## Lỗi thường gặp và cách sửa

### Một `catch` đặt tên tất cả là lỗi mạng

**Biểu hiện:** `bad-json`, `wrong-shape` và cả lỗi DOM đều hiện “Mất kết nối”.

**Nguyên nhân:** `try` ôm toàn bộ tải, parse, kiểm tra và dựng giao diện; `catch` không biết giai đoạn nào hỏng.

**Cách sửa:** Bắt ở ranh giới hẹp, gắn phase tại nơi có thông tin. Giữ một nhánh `unexpected` ngoài cùng cho lỗi ứng dụng chưa phân loại, thay vì ép nó thành network.

### Chỉ kiểm tra `response.ok`

**Biểu hiện:** `wrong-shape` đi tiếp tới dựng danh sách rồi phát sinh lỗi khó hiểu.

**Nguyên nhân:** Đồng nhất thành công HTTP với dữ liệu hợp lệ.

**Cách sửa:** Kiểm tra riêng media, đọc, parse và hợp đồng. Với endpoint cho phép body rỗng, quy định giá trị trả về rõ ràng; không tự suy ra `null` phù hợp mọi nơi.

### Đọc cùng body hai lần

**Biểu hiện:** Log thử body xong thì mã thật báo `body_read` hoặc `TypeError`.

**Nguyên nhân:** Lần quan sát đã tiêu thụ stream. Một `Response` không phải chuỗi bất biến đọc tùy ý.

**Cách sửa:** Thiết kế một nơi đọc body rồi truyền kết quả đi. Nếu cần clone, phải làm đúng lúc và hiểu chi phí, không coi clone là cách quan sát vô hạn không tốn bộ nhớ.

### Ghi đè lỗi HTTP bằng lỗi thông tin phụ

**Biểu hiện:** Máy chủ trả 503 nhưng log cuối chỉ còn lỗi JSON ở bộ đọc trang bảo trì.

**Nguyên nhân:** Bước diễn giải body lỗi được coi quan trọng hơn dữ kiện status đã có.

**Cách sửa:** Tạo lỗi HTTP chính trước; nếu thật sự cần phân tích thông tin phụ, bắt lỗi phụ riêng và giữ nhãn/status gốc. Bộ phân loại của bài không đọc body lỗi, nên tránh được sự thay thế này.

### Thử lại không giới hạn

**Biểu hiện:** Lỗi dữ liệu cố định khiến giao diện lặp vô tận và người dùng không kiểm soát được.

**Nguyên nhân:** Mọi lỗi đều đi chung một hàm retry, không xét khả năng thay đổi kết quả hoặc hậu quả của thao tác.

**Cách sửa:** Mặc định bài không tự retry. Nếu sản phẩm cần, thiết kế ngân sách lượt, khoảng chờ, điều kiện dừng và tính an toàn của thao tác trong một chính sách riêng, không suy ra từ nhãn lỗi đơn lẻ.

### Nhầm fixture với trình duyệt và mạng thật

**Biểu hiện:** Báo “đã kiểm chứng CORS, hủy kết nối, bàn phím và screen reader” chỉ sau khi chạy kiểm tra hàm.

**Nguyên nhân:** Không tách bằng chứng của thuật toán khỏi bằng chứng tích hợp và trải nghiệm thực.

**Cách sửa:** Ghi rõ lớp nào được chạy, lớp nào chưa được chạy. Tên hàm `fixtureTransport` phải tiếp tục thể hiện đúng vai trò mô phỏng.

## Bài thực hành

Mỗi bài bắt đầu từ bản HTML gốc, không cộng dồn thay đổi từ bài trước. Các dữ kiện hoàn toàn nhúng tại chỗ. Không cần dịch vụ, tài khoản hay endpoint bên ngoài.

### Bài 1: Chứng minh ưu tiên HTTP

Đổi duy nhất body của `http404` thành chuỗi JSON sai cú pháp `{"items":`. Giữ status 404 và media type như cũ. Dự đoán `kind`, `phase`, `status`, sau đó chạy ca. Chỉ ra dòng kiểm tra khiến parser không được gọi.

### Bài 2: Hai ID trùng nhau

Thay dữ liệu ca `wrong-shape` bằng hai phần tử có title hợp lệ nhưng cùng `id: 3`. Giữ status 200 và media JSON. Chứng minh `JSON.parse` vẫn thành công, nhưng danh mục bị từ chối ở giai đoạn nào. Không được “sửa” bằng cách tự xóa một phần tử.

### Bài 3: Danh mục rỗng không phải phản hồi rỗng

So sánh `empty-list` và `no-content`. Viết hai dòng mô tả kết quả theo bảng đầu bài. Sau đó giải thích nếu endpoint khác cho phép 204 biểu thị danh mục rỗng, cần thay đổi hợp đồng và nhánh nào, thay vì sửa `response.ok`.

### Bài 4: Lỗi do adapter

Truyền một hàm adapter nội bộ luôn trả `{ items: [] }` thay vì `Response` vào tùy chọn `transport` của `loadCatalog("ok")`. Dự đoán kết quả. Viết tiếp adapter từ chối bằng `new Error("Lỗi mô phỏng")` và so sánh phase với trường hợp trả sai kiểu. Không dùng adapter gọi mạng.

### Bài 5: Tách thông báo khỏi bản ghi

Dùng riêng bốn ca `no-response`, `http404`, `bad-json`, `wrong-shape` trong HTML gốc, `latency: 0`. Viết hàm `summarizeIssue(issue)` trả về hai trường:

- `message`: câu ngắn cho người học, phân biệt chưa nhận phản hồi / HTTP chưa thành công / dữ liệu chưa đọc đúng / dữ liệu sai hợp đồng; không khẳng định “mất Wi-Fi”.
- `record`: chỉ có `operation: "catalog.read"`, `kind`, `phase`, `status`, `attempt: 1`, `bodyRecorded: false`.

Chạy bốn ca, đối chiếu kết quả với bảng tình huống. Không sao chép `issue` bằng spread, không ghi `cause`, body, stack hay URL; không nối một hệ thống gửi log. Đây chỉ là một bản ghi trả về trong bộ nhớ.

<details>
<summary>Đáp án gợi ý cho năm bài thực hành</summary>

Hãy thử trước khi đọc phần này. Các đáp án dưới đây gắn với đúng hợp đồng và đúng phiên bản mã trong bài.

### Đối chiếu bài 1

Kết quả vẫn là `http`, `status`, 404. Nhánh `if (!response.ok)` ném `CatalogIssue` trước kiểm tra media và trước `response.text()`. JSON không được parse trong ca này. Nếu kết quả thành `parse`, kiểm tra xem có chuyển việc đọc body lên trước status hay không.

### Đối chiếu bài 2

Một dữ kiện cụ thể:

```js
const duplicateIds = { items: [
  { id: 3, title: "DOM căn bản" },
  { id: 3, title: "Sự kiện" }
] };
console.assert(JSON.parse(JSON.stringify(duplicateIds)).items.length === 2);
console.assert(validCatalog(duplicateIds) === false);
```

Cú pháp JSON đúng; `ids.has(item.id)` phát hiện lần gặp ID 3 thứ hai. Nếu dùng dữ kiện này trong fixture `wrong-shape`, kết quả là `schema`, `validate`, 200. Không đẩy lỗi này về lớp HTTP hay parser.

### Đối chiếu bài 3

`empty-list` thành công với 0 mục; `no-content` là `empty`, `representation`, 204 theo hợp đồng danh mục hiện tại. Nếu một hợp đồng mới cho phép 204 là danh mục rỗng, có thể trả `{ items: [] }` tại nhánh status đó. Cần cập nhật tài liệu, bảng ca, kiểm tra tự động và thông báo. Không thể chỉ bỏ nhánh 204 rồi để `JSON.parse("")` quyết định ngầm.

### Đối chiếu bài 4

```js
async function compareAdapters() {
  const wrongReturn = async () => ({ items: [] });
  const rejected = async () => { throw new Error("Lỗi mô phỏng"); };
  for (const [label, transport] of [
    ["Sai kiểu trả về", wrongReturn],
    ["Từ chối lời gọi", rejected]
  ]) {
    try {
      await loadCatalog("ok", { transport, latency: 0 });
    } catch (issue) {
      console.log(label, issue.kind, issue.phase, issue.status);
    }
  }
}
compareAdapters().catch(console.error);
```

Dòng thứ nhất là `client`, `response`, null. Dòng thứ hai là `transport`, `request`, null. Nhãn thứ hai chỉ ghi nhận adapter đã từ chối trước khi giao phản hồi; biết fixture cố ý ném lỗi không cho phép gọi nó là sự cố đường truyền thật. Khác biệt này là lý do phải giữ `phase`, không chỉ lưu `error.name`.

### Đối chiếu bài 5

Đặt các hàm sau sau phần lõi trong cùng script hoặc chạy trong Console của bản demo. Bốn đầu vào được tạo bởi chính bộ phân loại, không nhận đối tượng lỗi tùy ý từ nguồn khác.

```js
function summarizeIssue(issue) {
  const messages = {
    transport: "Chưa nhận được phản hồi cho danh mục.",
    http: "Danh mục chưa tải được do trạng thái HTTP.",
    parse: "Chưa đọc được dữ liệu theo định dạng mong đợi.",
    schema: "Dữ liệu chưa đúng hợp đồng danh mục."
  };
  return {
    message: messages[issue.kind] || "Thao tác danh mục chưa hoàn tất.",
    record: {
      operation: "catalog.read",
      kind: issue.kind,
      phase: issue.phase,
      status: issue.status,
      attempt: 1,
      bodyRecorded: false
    }
  };
}

async function collectIssueSummaries() {
  const summaries = [];
  for (const key of ["no-response", "http404", "bad-json", "wrong-shape"]) {
    try {
      await loadCatalog(key, { latency: 0 });
      throw new Error("Ca lỗi cố định không được thành công.");
    } catch (issue) {
      if (!(issue instanceof CatalogIssue)) throw issue;
      summaries.push({ key, summary: summarizeIssue(issue) });
    }
  }
  return summaries;
}

collectIssueSummaries().then(console.log).catch(console.error);
```

Bốn bản ghi lần lượt là `transport/request/null`, `http/status/404`, `parse/parse/200`, `schema/validate/200`. Thông báo không suy đoán nguyên nhân; record được dựng bằng danh sách trường cho phép nên không mang theo `cause` hoặc nội dung phản hồi. `attempt: 1` đúng vì mỗi ca chạy đúng một lần, không phải bộ đếm retry toàn cục.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `fetch()` fulfilled chưa đủ để giao diện kết luận danh mục dùng được?
2. `Response.error()` ở fixture có chứng minh trình duyệt đã gặp lỗi mạng thật hoặc đã chạy CORS không?
3. Nếu thấy `bodyUsed === false`, có bảo đảm body đọc được ngay không? Nêu một trạng thái stream còn phải xét.
4. Vì sao chỉ bắt `SyntaxError` ở một `catch` rất rộng có thể dẫn tới chẩn đoán sai nguồn lỗi?
5. Với fixture cùng ngữ cảnh của bài, điều kiện nào giúp phân biệt hủy do thao tác sở hữu với lỗi khác? Điều gì không được suy rộng sang adapter khác?
6. Giao diện có `role="status"` và kiểm tra hàm lõi đều qua thì đã chứng minh sử dụng bàn phím, screen reader và mạng thật chưa? Cần ghi kết quả thế nào?

<details>
<summary>Đáp án gợi ý cho sáu câu tự kiểm tra</summary>

1. Fulfilled có thể chỉ cung cấp phản hồi HTTP như 404; ngay cả status 200 còn cần media, đọc body, cú pháp và schema phù hợp. Mỗi lớp bảo đảm một việc khác nhau.
2. Không. Đối tượng được tạo tại chỗ chỉ đi qua nhánh phòng vệ `unavailable`; không có vận chuyển hay thực thi chính sách CORS gốc. Lỗi mạng của native `fetch` biểu lộ bằng Promise bị từ chối thay vì resolve `Response.error()`.
3. Không. Stream có thể đang bị khóa dù chưa bị disturbed; phép đọc Body sẽ từ chối nếu body không dùng được. Không thay quyền sở hữu stream bằng một cờ duy nhất. [WHATWG Fetch: Body mixin](https://fetch.spec.whatwg.org/#body-mixin).
4. `SyntaxError` có thể xuất hiện trong mã khác nằm cùng `try`. Chỉ gắn nhãn `parse` quanh đúng `JSON.parse(raw)` thì mới biết ranh giới; không suy ngược từ tên lớp ngoại lệ.
5. Signal phải bị hủy và lỗi phải đúng bằng `signal.reason` trong chính sách fixture. Adapter hay realm khác có thể truyền/chuyển lỗi theo cách khác, nên phải đối chiếu hợp đồng chứ không coi phép so sánh đồng nhất là bộ nhận diện phổ quát.
6. Chưa. Ghi riêng lớp hàm lõi hoặc UI shim đã chạy; bàn phím, công nghệ hỗ trợ, vận chuyển và chính sách trình duyệt chưa chạy phải để chưa kiểm thử. Thuộc tính ARIA và mock đúng không thay cho trải nghiệm thật.

</details>

## Giới hạn kiểm chứng

Bộ tình huống cho phép đối chiếu logic nhánh, ưu tiên status, kiểm tra hình dạng, cơ chế điều khiển một lượt và khả năng mở lại giao diện sau khi có kết quả. `Response` và stream tại chỗ giúp kiểm tra cách chương trình tiêu thụ body. Chúng không tạo thành một máy chủ HTTP hay mạng giả lập đầy đủ.

Cần phân biệt ba mức bằng chứng:

1. **Kiểm tra hàm lõi:** Các ca nhúng, ngoại lệ, giá trị trả về và bộ kiểm tra dữ liệu. Đây là nơi bộ Console hoạt động.
2. **Kiểm tra giao diện trong trình duyệt:** Thực sự mở trang, chọn ca, dùng chuột/bàn phím, kiểm tra trạng thái nút và nội dung. Việc mã có `role="status"` chưa chứng minh công nghệ hỗ trợ đọc đúng.
3. **Kiểm tra tích hợp được phép:** Khi có một ứng dụng thật, kiểm tra riêng đường truyền, cấu hình HTTP, policy, hủy giữa body, cache và quan sát log phù hợp. Không có kết quả nào ở mức này được khẳng định bởi demo.

Nguồn đọc là để đối chiếu cơ chế; các ID tình huống, lớp `CatalogIssue`, dữ liệu hai bài, giới hạn 20 mục và thứ tự chính sách của bộ phân loại là thiết kế học tập của bài này.

## Checklist trước khi xuất bản

- [ ] Giữ `fixtureTransport` ngoại tuyến, không có lời gọi mạng hay cấu hình endpoint thật trong bài thực hành.
- [ ] Cả 12 mã tình huống có dữ kiện và kết quả đối chiếu; mã lạ bị chặn trước khi gọi adapter.
- [ ] `http404` và `http503` giữ nhãn HTTP/status trước khi parser có cơ hội làm mất dữ kiện.
- [ ] `empty-list` thành công với 0 mục; 204 được tách thành thiếu biểu diễn theo hợp đồng, không bị gọi là HTTP thất bại.
- [ ] Media không phù hợp, đọc body lỗi, JSON sai và schema sai đi qua bốn ranh giới riêng.
- [ ] Chỉ một nơi tiêu thụ body; mọi thao tác quan sát không làm mất body trước lớp ứng dụng.
- [ ] ID trùng, title không phải chuỗi, quá số mục và title trắng bị từ chối mà không âm thầm sửa dữ liệu.
- [ ] Hủy fixture giữ lý do/phase đúng và không được báo thành một nguyên nhân đường truyền chưa xác minh.
- [ ] Lượt thành công → lỗi → thành công không giữ danh mục cũ không nhãn, không khóa vĩnh viễn nút và không tự retry.
- [ ] Chẩn đoán không có body, cookie, token, stack hay URL; không ghép nội dung chưa kiểm tra thành HTML.
- [ ] Cả năm thực hành và sáu câu tự kiểm có đáp án khớp số, được ẩn bằng khối details.
- [ ] Kết quả kiểm tra ghi đúng lớp bằng chứng; native browser, mạng, bàn phím, AT và sơ đồ chưa render không được báo đã đạt.

## Ghi nhớ

Kết luận ngắn: **chưa có phản hồi, HTTP thất bại, đọc body thất bại, JSON sai và dữ liệu sai là những ranh giới khác nhau**. Đặt tên theo điều đã quan sát, bảo toàn dữ kiện gốc và chỉ đưa ra cách xử lý tương ứng với bằng chứng đang có.

## Tài liệu tham khảo

- [WHATWG Fetch — Fetch methods](https://fetch.spec.whatwg.org/#fetch-method): Đối chiếu ranh giới Promise trả phản hồi hoặc từ chối.
- [WHATWG Fetch — Body mixin](https://fetch.spec.whatwg.org/#body-mixin): Đối chiếu quyền sở hữu body và thao tác đọc.
- [RFC 9110 — Status codes](https://www.rfc-editor.org/rfc/rfc9110.html#section-15): Đối chiếu ý nghĩa HTTP, tách khỏi thành công nghiệp vụ.
- [ECMAScript — JSON.parse](https://tc39.es/ecma262/multipage/structured-data.html#sec-json.parse): Đối chiếu bước biến văn bản JSON thành giá trị.
- [DOM Standard — Aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities): Đối chiếu signal và lý do hủy.
- [MDN — Response.json()](https://developer.mozilla.org/en-US/docs/Web/API/Response/json): Tra cứu thực hành các nhóm lỗi khi đọc JSON.
- [MDN — Response.type](https://developer.mozilla.org/en-US/docs/Web/API/Response/type): Phân biệt phản hồi đọc được với phản hồi bị giới hạn.

