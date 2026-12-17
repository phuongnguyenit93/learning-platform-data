# Kiểm tra `response.ok`, `status` và `content-type`

> **Trọng tâm bài học:** Tách kết quả HTTP, kiểu biểu diễn và dữ liệu dùng được thành những quyết định riêng trước khi cập nhật danh mục. **Nguyên tắc cốt lõi:** Đọc metadata trước, chọn đúng nhánh không có nội dung hoặc chỉ metadata, rồi chỉ tiêu thụ body một lần theo hợp đồng đã nêu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích `ok` bằng khoảng mã trạng thái, không suy ra chất lượng JSON từ giá trị này.
- Dùng `status` để chọn nhánh theo hợp đồng của một thao tác cụ thể.
- Đọc `Content-Type` qua `Headers`, tách phần loại/subtype và đối chiếu danh sách kiểu được phép.
- Bỏ qua việc phân tích body cho `HEAD` và phản hồi không có nội dung.
- Phân biệt sai kiểu biểu diễn, sai cú pháp JSON và sai cấu trúc danh mục.
- Giữ lỗi HTTP làm thông tin chính ngay cả khi không đọc được nội dung giải thích lỗi.

## Bối cảnh và kiến thức cần có

Một danh mục có thể nhận HTTP `200` nhưng vẫn không có dữ liệu để hiển thị: nội dung là HTML, JSON bị lỗi cú pháp, hoặc JSON có cấu trúc khác hợp đồng. Chiều ngược lại, HTTP `404` vẫn có thể mang một đối tượng JSON đọc được. Vì vậy, không dùng một câu hỏi “có lỗi không?” cho mọi lớp xử lý.

Bài này xây dựng một bộ đọc danh mục chỉ đọc, hoàn toàn ngoại tuyến. Dữ liệu, phản hồi và lỗi đều được tạo trong bộ nhớ. Bạn quan sát riêng trạng thái HTTP, kiểu biểu diễn và cấu trúc dữ liệu trước khi cập nhật DOM. Không có URL dịch vụ thật, yêu cầu mạng, tài khoản, thay đổi dữ liệu từ xa hay cơ chế tự thử lại.

Bạn cần biết `async`/`await`, `try`/`catch`, object, array và cách tạo phần tử DOM bằng JavaScript. Trong bài, **hợp đồng** là những gì phía gọi và phía cung cấp đã thống nhất cho một thao tác: mã nào được chấp nhận, nội dung nào có thể vắng mặt, kiểu biểu diễn và hình dạng dữ liệu nào hợp lệ.

## 1. Ba câu hỏi độc lập trước khi dùng dữ liệu

| Lớp | Câu hỏi | Công cụ chính | Chưa thể kết luận |
| --- | --- | --- | --- |
| Khả năng quan sát | Có một `Response` với thông tin được phép đọc không? | Kết quả của transport, `response.type`, `status` | Chưa biết dữ liệu có dùng được |
| Kết quả HTTP | Mã thuộc nhóm thành công và đúng nhánh hợp đồng không? | `response.ok`, `response.status` | Chưa biết body có phải JSON |
| Biểu diễn và dữ liệu | Đúng media type, phân tích được, đúng cấu trúc không? | `headers.get()`, đọc body, `JSON.parse`, bộ kiểm tra dữ liệu | Chưa chứng minh mọi quy tắc nghiệp vụ ngoài hợp đồng |

Thứ tự xử lý quan trọng. Nếu `404` trả HTML, hãy giữ kết luận chính là **lỗi HTTP 404**; việc không có JSON giải thích là thông tin phụ. Nếu `200` trả HTML, đây lại là **vi phạm hợp đồng biểu diễn** của thao tác đọc danh mục, không phải “HTTP 200 thất bại theo định nghĩa”.

Đừng viết một khối `catch` rộng rồi đổi mọi trường hợp thành “mất mạng”. Một lỗi trong hàm render cũng có thể đi tới `catch` đó. Trong thiết kế bên dưới, lỗi tạo/lấy phản hồi, lỗi đọc body, lỗi cú pháp và lỗi cấu trúc có nhãn riêng.

### Sơ đồ quyết định của bộ đọc

Sơ đồ này mô tả **chính sách của demo**, không thay thế thuật toán Fetch. Nhánh lỗi HTTP giữ mã chính; chỉ thử đọc thông tin lỗi phụ khi hợp đồng cho phép.

```mermaid
flowchart TD
    A["Nhận Response và metadata"] --> B{"Đủ thông tin đọc được?"}
    B -->|Không| C["unreadable; không đoán mã ẩn"]
    B -->|Có| D{"ok là true?"}
    D -->|Không| E{"status là 304?"}
    E -->|Có| F["unexpected-status; không nhận danh mục mới"]
    E -->|Không| G["http-error; thông tin problem chỉ là phụ"]
    D -->|Có| H{"status là 204?"}
    H -->|Có| I["no-content; không đọc body"]
    H -->|Không| J{"status là 200?"}
    J -->|Không| F
    J -->|Có| K{"Thao tác HEAD?"}
    K -->|Có| L["metadata; không đọc body"]
    K -->|Không| M{"Media type nằm trong allowlist?"}
    M -->|Không| N["representation-error: media-type"]
    M -->|Có| O["Đọc text một lần rồi phân tích JSON"]
    O --> P{"Đọc và parse thành công?"}
    P -->|Không| Q["representation-error: body-read hoặc json-syntax"]
    P -->|Có| R{"Danh mục đúng cấu trúc?"}
    R -->|Không| S["representation-error: schema"]
    R -->|Có| T["data; thay danh mục bằng dữ liệu chuẩn hóa"]
```

## 2. `ok` là phép phân loại mã, không phải kết quả nghiệp vụ

`response.ok` là `true` khi `status` nằm trong khoảng **200–299**, kể cả hai đầu. Đây là thuộc tính chỉ đọc, không phải một thao tác gửi thêm yêu cầu. Nó không kiểm tra header, không phân tích JSON và không biết danh mục của bạn cần trường `items`. [MDN: Response.ok](https://developer.mozilla.org/en-US/docs/Web/API/Response/ok)

Các tình huống sau đều có thể có `ok === true`:

| Phản hồi | Ý nghĩa đối với bộ đọc trong bài |
| --- | --- |
| `200` + `application/json` + danh mục đúng cấu trúc | Có thể nhận dữ liệu sau các bước kiểm tra còn lại |
| `200` + `text/html` | HTTP thành công, nhưng không phải biểu diễn đã thỏa thuận |
| `200` + JSON sai cú pháp | Header phù hợp không làm chuỗi tự trở thành JSON hợp lệ |
| `204` + không có body | Không gọi bộ phân tích JSON; không tự suy ra danh mục rỗng |
| `202` + thông tin công việc đang chờ | Không được coi là danh mục hoàn chỉnh |
| `206` + một phần nội dung | Không được coi là danh mục đầy đủ nếu thao tác không hỗ trợ phản hồi từng phần |

`202 Accepted` chỉ cho biết yêu cầu đã được chấp nhận để xử lý, chưa chứng minh xử lý đã hoàn tất hoặc cuối cùng sẽ thành công. Một giao diện tác vụ bất đồng bộ cần hợp đồng khác; bộ đọc danh mục ở đây chủ động từ chối nhánh đó. [MDN: 202 Accepted](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/202)

Một API có thể trả JSON hợp lệ như `{"items":[]}`. Đó là danh mục rỗng theo hợp đồng. Nó khác `204`, vốn không cung cấp biểu diễn danh mục. Bài này giữ nguyên danh mục hợp lệ gần nhất khi gặp `204`, đồng thời nói rõ không vừa nhận được danh mục mới. Đây là **quyết định giao diện của bài**, không phải quy tắc bắt buộc cho mọi ứng dụng.

## 3. `status` giúp chọn đúng nhánh hợp đồng

### 3.1. Mã cụ thể phải đi cùng thao tác

Một kiểm tra như `status === 200` không phải lúc nào cũng sai. Nó quá hẹp nếu hàm cần hỗ trợ nhiều kiểu thành công; nó lại phù hợp nếu hợp đồng của một thao tác chỉ cho phép `200` có dữ liệu và `204` không có nội dung. Quan trọng là không lén biến quy tắc cục bộ thành quy tắc của toàn bộ HTTP.

Hợp đồng **giả định riêng cho bài**:

| Thao tác | Mã | Cách xử lý |
| --- | --- | --- |
| Đọc danh mục bằng `GET` | `200` | Cần media type được chấp nhận, JSON hợp lệ và cấu trúc danh mục hợp lệ |
| Đọc danh mục bằng `GET` | `204` | Thành công HTTP nhưng không có biểu diễn; không phân tích và không thay danh mục đang có |
| Kiểm tra metadata bằng `HEAD` | `200` | Chỉ trả metadata, không gọi hàm đọc body |
| Kiểm tra metadata bằng `HEAD` | `204` | Nhánh không có nội dung, không đọc body |
| Cả hai | Các mã `2xx` còn lại | Báo “mã thành công ngoài hợp đồng”, không giả làm dữ liệu danh mục |
| Cả hai | Mã không thành công khác `304` | Lỗi HTTP; đọc thông tin lỗi phụ nếu đúng kiểu và không phải `HEAD` |
| Cả hai | `304` | Không có chiến lược cache do ứng dụng sở hữu trong bài; không phân tích JSON, không giả làm danh mục mới |

Các mã thông dụng như `201`, `202`, `205`, `206` có ý nghĩa trong những hợp đồng khác. Thêm chúng vào danh sách mã được chấp nhận đòi hỏi định nghĩa rõ đầu ra tương ứng, không chỉ sửa một điều kiện để hết thông báo lỗi.

### 3.2. Không đọc JSON ở nơi không có nội dung

Theo ngữ nghĩa HTTP, phản hồi cho `HEAD`, `204` và `304` không có nội dung phản hồi; `205` cũng không được mang nội dung. Header của `HEAD` có thể mô tả biểu diễn mà `GET` tương ứng sẽ trả, không phải bảo đảm có một body cần đọc. [RFC 9110: nội dung phản hồi và HEAD](https://www.rfc-editor.org/rfc/rfc9110.html#section-6.4.1), [RFC 9110: 205](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.6)

`304` thuộc cơ chế xác thực lại cache, không phải một `200` có chuỗi JSON rỗng. Trình duyệt có thể xử lý xác thực lại bên trong rồi cung cấp biểu diễn từ cache cho mã gọi; mã hiển thị trong công cụ mạng không nhất thiết là mã mà ứng dụng trực tiếp thấy. Fixture `304` trong bài chỉ kiểm tra nhánh khi bộ đọc được trao một đối tượng có mã đó, không mô phỏng cache trình duyệt. [MDN: 304 Not Modified](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/304)

### 3.3. `status === 0` không phải mã HTTP 0 của máy chủ

Các phản hồi bị lọc `opaque` và `opaqueredirect` có `status` bằng `0`, không cung cấp header và body cho mã gọi như một phản hồi đọc được thông thường. Không dùng số `0` để đoán mã HTTP bên trong. `Response.error()` cũng có trạng thái `0`, nhưng là đối tượng lỗi tổng hợp; khi một lời gọi `fetch()` thực gặp lỗi mạng, Promise bị từ chối thay vì đưa đối tượng này tới nhánh thành công. [WHATWG Fetch: responses](https://fetch.spec.whatwg.org/#concept-response), [MDN: Response.status](https://developer.mozilla.org/en-US/docs/Web/API/Response/status)

Bài này không tạo phản hồi opaque bằng mạng, không thay chính sách truy cập để lấy dữ liệu bị ẩn. Nó chỉ từ chối đầu vào không đủ khả năng quan sát. Fixture `Response.error()` được ghi nhãn rõ là **tổng hợp**, không phải bằng chứng đã thử mạng hoặc tạo được opaque thật.

## 4. Đọc và đối chiếu `Content-Type`

### 4.1. Tên header không phân biệt hoa thường

Dùng `response.headers.get("content-type")` hoặc `get("Content-Type")`. Tên header được so khớp không phân biệt hoa thường; giá trị trả về là chuỗi hoặc `null` nếu không có giá trị đọc được. Đừng truy cập `response.headers["content-type"]`, vì `Headers` không phải object thuần với mỗi header là một thuộc tính. [MDN: Headers.get()](https://developer.mozilla.org/en-US/docs/Web/API/Headers/get)

`Content-Type` mô tả kiểu biểu diễn gửi về. `Accept` của yêu cầu nói phía gọi muốn nhận kiểu nào; nó không bảo đảm phản hồi sẽ có kiểu ấy. Phải kiểm tra kết quả thực tế, không lấy header đã gửi để tự xác nhận header nhận được. [RFC 9110: Content-Type và Accept](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.3)

### 4.2. So khớp phần loại/subtype, không tìm chuỗi con

Giá trị `Application/JSON; charset=utf-8` không bằng nguyên chuỗi `application/json`, nhưng phần loại/subtype của nó vẫn là `application/json`. Ngược lại, kiểm tra `.includes("application/json")` có thể nhận nhầm một chuỗi không phải loại cần chấp nhận.

Trong bài, `mediaEssence()` chỉ lấy và kiểm tra cú pháp phần `type/subtype`, chuẩn hóa chữ ASCII hoa thành thường; nó **không** triển khai bộ phân tích MIME hoàn chỉnh và **không** xác thực mọi tham số. Những tham số như `profile` hoặc `version`, nếu hợp đồng thực sự phụ thuộc vào chúng, cần bộ phân tích và quy tắc riêng. Cách xác định phần loại/subtype dựa trên mô hình MIME của WHATWG, còn danh sách cho phép là thiết kế của bài. [WHATWG MIME Sniffing: MIME type và parsing](https://mimesniff.spec.whatwg.org/#parsing-a-mime-type)

Hai danh sách cho phép khác nhau:

- **Dữ liệu thành công:** `application/json` hoặc `application/vnd.lesson-catalog+json`.
- **Thông tin lỗi phụ:** chỉ `application/problem+json`, với cấu trúc đơn giản được fixture định nghĩa.

Một loại có hậu tố `+json` không có nghĩa nó là **danh mục của ứng dụng này**. Vì vậy, không chấp nhận mọi hậu tố `+json` cho nhánh dữ liệu; đặc biệt không đưa một đối tượng problem vào danh sách hàng hóa. Danh sách kiểu biểu diễn và bộ kiểm tra cấu trúc là hai hàng rào khác nhau.

Nếu thiếu `Content-Type`, bài báo vi phạm hợp đồng thay vì tự nhìn ký tự đầu tiên của body để đoán. Đây là chính sách nghiêm của bộ đọc danh mục này, không phải khẳng định HTTP cấm mọi phản hồi thiếu header đó.

### 4.3. Header đúng vẫn cần phân tích và kiểm tra cấu trúc

Các hàm đọc body như `json()` hoặc `text()` là bất đồng bộ. `json()` phân tích nội dung thành giá trị JavaScript, không xác thực rằng giá trị đó có đúng hình dạng ứng dụng cần; quá trình đọc hoặc phân tích cũng có thể bị từ chối. [MDN: Response.json()](https://developer.mozilla.org/en-US/docs/Web/API/Response/json)

Ví dụ hoàn chỉnh dùng **`text()` đúng một lần rồi `JSON.parse()`**, để tách rõ lỗi đọc body với lỗi cú pháp JSON. Không đọc `text()` để ghi nhật ký rồi tiếp tục `json()` trên cùng body. Không in nội dung HTML của lỗi vào `innerHTML`. Phần hiển thị bên dưới chỉ dùng `textContent` và chỉ nhận những trường đã chọn.

## 5. Ví dụ hoàn chỉnh: bàn kiểm tra phản hồi danh mục ngoại tuyến

### 5.1. Dữ kiện và kết quả mong đợi

Tạo một tệp HTML cục bộ và chép toàn bộ mã ở mục kế tiếp. Mở bằng trình duyệt có `Response`, `Headers`, `TextEncoder` và `async`/`await`. Trang không có thư viện ngoài, không gọi `fetch`, không ghi storage và không gửi dữ liệu.

Danh mục hợp lệ có dạng:

```json
{
  "items": [
    { "id": "p1", "name": "Bút bi" },
    { "id": "p2", "name": "Vở ô ly" }
  ]
}
```

Quy tắc cấu trúc của fixture:

- Giá trị gốc là object, không phải `null` hoặc array.
- `items` là array, tối đa 20 mục; array rỗng hợp lệ.
- Mỗi mục là object; `id` bắt đầu bằng chữ thường, tiếp theo là chữ thường, số hoặc dấu gạch nối, tổng độ dài 1–16 ký tự.
- Không có `id` trùng; `name` là chuỗi, sau khi bỏ khoảng trắng hai đầu phải dài 1–60 đơn vị mã UTF-16.
- Trường ngoài phạm vi được bỏ qua; dữ liệu hiển thị được tạo lại chỉ gồm `id`, `name` đã chuẩn hóa.

Giới hạn 20 mục là một phần của **bài tập**, không phải khả năng tối đa của Fetch. Fixture có body nhỏ và hữu hạn. Đọc toàn bộ bằng `text()` ở đây không phải giải pháp hạn chế bộ nhớ cho nguồn dữ liệu lớn; kiểm tra độ dài sau khi đọc cũng không thay thế giới hạn khi truyền.

**Kịch bản đầu-cuối để nghiệm thu bản sao:** đặt `GET`, chọn `good` rồi bấm kiểm tra: kết luận phải là `data`, metadata có `status: 200` và danh sách gồm `p1: Bút bi`, `p2: Vở ô ly`. Chuyển sang `wrong-type`: kết luận đổi thành `representation-error` ở `media-type`, nhưng hai mục vẫn được ghi rõ là dữ liệu hợp lệ gần nhất. Chọn `empty-list`: chỉ lúc này danh mục được thay bằng danh sách rỗng hợp lệ. Nhánh ngoại lệ không được xóa hoặc ngụy trang dữ liệu cũ thành dữ liệu mới.

### 5.2. Mã HTML đầy đủ

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Kiểm tra phản hồi danh mục — ngoại tuyến</title>
  <style>
    body { max-width: 58rem; margin: 2rem auto; padding: 0 1rem;
      font-family: system-ui, sans-serif; line-height: 1.6; }
    form { display: grid; gap: .6rem; }
    select, button { font: inherit; padding: .45rem; max-width: 100%; }
    .actions { display: flex; flex-wrap: wrap; gap: .6rem; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
      background: #f1f3f5; padding: 1rem; }
    :focus-visible { outline: 3px solid #154cba; outline-offset: 3px; }
  </style>
</head>
<body>
  <h1>Bàn kiểm tra phản hồi danh mục</h1>
  <p>Mọi ca đều ở trong bộ nhớ. Không có yêu cầu mạng hoặc thay đổi từ xa.</p>
  <form id="inspect-form">
    <label for="case">Ca phản hồi giả lập</label>
    <select id="case">
      <option value="good">200 — JSON và danh mục hợp lệ</option>
      <option value="vendor">200 — media type riêng đã cho phép</option>
      <option value="empty-list">200 — danh mục rỗng hợp lệ</option>
      <option value="no-content">204 — không có nội dung</option>
      <option value="not-found">404 — có problem JSON hợp lệ</option>
      <option value="server-html">500 — nội dung HTML, không đọc thành JSON</option>
      <option value="wrong-type">200 — JSON nhưng khai báo text/plain</option>
      <option value="bad-json">200 — sai cú pháp JSON</option>
      <option value="bad-shape">200 — JSON đúng nhưng sai cấu trúc</option>
      <option value="missing-type">200 — thiếu Content-Type</option>
      <option value="empty-body">200 — body rỗng dù hợp đồng đòi JSON</option>
      <option value="accepted">202 — ngoài hợp đồng đọc danh mục</option>
      <option value="not-modified">304 — không có chiến lược cache ứng dụng</option>
      <option value="transport">Transport từ chối — lỗi được ném giả lập</option>
      <option value="aborted">Hủy — AbortError được ném giả lập</option>
      <option value="synthetic-error">Response.error() — đối tượng tổng hợp</option>
    </select>
    <label for="method">Thao tác của bộ đọc</label>
    <select id="method">
      <option value="GET">GET — lấy danh mục</option>
      <option value="HEAD">HEAD — chỉ metadata, fixture bỏ body</option>
    </select>
    <div class="actions">
      <button id="inspect" type="submit">Kiểm tra ca đã chọn</button>
      <button id="checks" type="button">Chạy kiểm tra logic ngoại tuyến</button>
    </div>
  </form>
  <p id="summary" role="status" aria-live="polite">Chưa chạy ca nào.</p>
  <h2>Metadata quan sát được</h2>
  <pre id="metadata">Chưa có phản hồi.</pre>
  <h2>Kết luận của bộ đọc</h2>
  <pre id="outcome">Chưa có kết quả.</pre>
  <h2>Danh mục từ lần đọc dữ liệu hợp lệ gần nhất</h2>
  <p id="catalog-note">Chưa nhận danh mục hợp lệ; danh sách bên dưới chưa có dữ liệu.</p>
  <ul id="catalog"></ul>
  <h2>Kết quả kiểm tra logic</h2>
  <pre id="check-output">Chưa chạy kiểm tra.</pre>
  <script>
    "use strict";

    const DATA_TYPES = new Set([
      "application/json",
      "application/vnd.lesson-catalog+json"
    ]);

    // Chỉ phân tích phần type/subtype; không phải MIME parser đầy đủ.
    function mediaEssence(raw) {
      if (raw === null || typeof raw !== "string") return null;
      const first = raw.split(";", 1)[0]
        .replace(/^[\t\n\r ]+|[\t\n\r ]+$/g, "");
      const token = "[!#$%&'*+.^_`|~0-9A-Za-z-]+";
      const match = new RegExp("^(" + token + ")/(" + token + ")$")
        .exec(first);
      return match ? (match[1] + "/" + match[2]).toLowerCase() : null;
    }

    function metadataOf(response) {
      const contentType = response.headers.get("content-type");
      return {
        type: response.type,
        status: response.status,
        ok: response.ok,
        contentType,
        mediaType: mediaEssence(contentType)
      };
    }

    function errorName(error) {
      return error && typeof error.name === "string"
        ? error.name : "UnknownError";
    }

    function validateCatalog(value) {
      if (value === null || typeof value !== "object" || Array.isArray(value)) {
        return { valid: false, reason: "Gốc phải là object." };
      }
      if (!Array.isArray(value.items) || value.items.length > 20) {
        return { valid: false, reason: "items phải là array có tối đa 20 mục." };
      }
      const seen = new Set();
      const items = [];
      for (const row of value.items) {
        if (row === null || typeof row !== "object" || Array.isArray(row)) {
          return { valid: false, reason: "Mỗi mục phải là object." };
        }
        if (typeof row.id !== "string" || !/^[a-z][a-z0-9-]{0,15}$/.test(row.id)) {
          return { valid: false, reason: "id không đúng định dạng." };
        }
        if (seen.has(row.id)) {
          return { valid: false, reason: "id bị trùng." };
        }
        if (typeof row.name !== "string" || row.name.trim().length === 0 ||
            row.name.trim().length > 60) {
          return { valid: false, reason: "name phải là chuỗi dài 1–60 sau trim." };
        }
        seen.add(row.id);
        items.push({ id: row.id, name: row.name.trim() });
      }
      return { valid: true, items };
    }

    // Body nhỏ, hữu hạn của fixture: tách lỗi đọc và lỗi phân tích.
    async function readJSONOnce(response) {
      let text;
      try {
        text = await response.text();
      } catch (error) {
        return { ok: false, stage: "body-read", errorName: errorName(error) };
      }
      try {
        return { ok: true, value: JSON.parse(text) };
      } catch (error) {
        return { ok: false, stage: "json-syntax", errorName: errorName(error) };
      }
    }

    async function readProblemIfAllowed(response, method, meta) {
      if (method === "HEAD") {
        return { kind: "not-read", reason: "HEAD không có nội dung để đọc." };
      }
      if (meta.mediaType !== "application/problem+json") {
        return { kind: "not-read", reason: "Không đúng kiểu thông tin lỗi đã thỏa thuận." };
      }
      const parsed = await readJSONOnce(response);
      if (!parsed.ok) return { kind: "unavailable", stage: parsed.stage };
      const problem = parsed.value;
      if (problem === null || typeof problem !== "object" || Array.isArray(problem) ||
          typeof problem.title !== "string" || problem.title.trim().length === 0 ||
          problem.title.length > 120 ||
          (problem.status !== undefined && problem.status !== meta.status) ||
          (problem.detail !== undefined &&
            (typeof problem.detail !== "string" || problem.detail.length > 240))) {
        return { kind: "invalid-shape" };
      }
      return {
        kind: "problem",
        title: problem.title.trim(),
        detail: problem.detail === undefined ? "" : problem.detail
      };
    }

    async function readCatalogResponse(response, method = "GET") {
      if (method !== "GET" && method !== "HEAD") {
        throw new TypeError("Bộ đọc này chỉ nhận GET hoặc HEAD.");
      }
      const meta = metadataOf(response);
      if (meta.type === "opaque" || meta.type === "opaqueredirect" ||
          meta.type === "error" || meta.status === 0) {
        return {
          kind: "unreadable", meta,
          message: "Không đủ thông tin đọc được; không đoán mã HTTP bên trong."
        };
      }
      if (!meta.ok) {
        if (meta.status === 304) {
          return {
            kind: "unexpected-status", meta,
            message: "304 cần chiến lược cache riêng; bài không sở hữu cache đó."
          };
        }
        return {
          kind: "http-error", meta,
          message: "Lỗi HTTP " + meta.status + "; không thay danh mục.",
          secondary: await readProblemIfAllowed(response, method, meta)
        };
      }
      if (meta.status === 204) {
        return {
          kind: "no-content", meta,
          message: "HTTP thành công nhưng không có biểu diễn danh mục mới."
        };
      }
      if (meta.status !== 200) {
        return {
          kind: "unexpected-status", meta,
          message: "Mã 2xx ngoài hợp đồng đọc danh mục; không đọc body."
        };
      }
      if (method === "HEAD") {
        return { kind: "metadata", meta, message: "HEAD: chỉ metadata, không đọc body." };
      }
      if (!DATA_TYPES.has(meta.mediaType)) {
        return {
          kind: "representation-error", meta, stage: "media-type",
          message: "Thiếu hoặc không đúng Content-Type được chấp nhận."
        };
      }
      const parsed = await readJSONOnce(response);
      if (!parsed.ok) {
        return {
          kind: "representation-error", meta, stage: parsed.stage,
          errorName: parsed.errorName,
          message: "Chưa nhận được dữ liệu JSON dùng được."
        };
      }
      const validated = validateCatalog(parsed.value);
      if (!validated.valid) {
        return {
          kind: "representation-error", meta, stage: "schema",
          message: validated.reason
        };
      }
      return { kind: "data", meta, items: validated.items };
    }

    // Chỉ có dữ liệu cố định trong bộ nhớ, không nhận URL và không gửi request.
    async function fixture(caseName, method = "GET") {
      const catalog = {
        items: [{ id: "p1", name: "Bút bi" }, { id: "p2", name: "Vở ô ly" }]
      };
      function respond(body, status = 200, contentType = "application/json") {
        const headers = new Headers();
        if (contentType !== null) headers.set("Content-Type", contentType);
        return new Response(method === "HEAD" ? null : body, { status, headers });
      }
      switch (caseName) {
        case "good":
          return respond(JSON.stringify(catalog), 200, "Application/JSON; charset=utf-8");
        case "vendor":
          return respond(JSON.stringify(catalog), 200, "application/vnd.lesson-catalog+json");
        case "empty-list":
          return respond('{"items":[]}');
        case "no-content":
          return respond(null, 204, null);
        case "not-found":
          return respond(JSON.stringify({
            title: "Không tìm thấy danh mục", status: 404,
            detail: "Đây là dữ kiện cố định của ca ngoại tuyến."
          }), 404, "application/problem+json");
        case "server-html":
          return respond("<p>Thông báo bảo trì giả lập</p>", 500, "text/html");
        case "wrong-type":
          return respond(JSON.stringify(catalog), 200, "text/plain");
        case "bad-json":
          return respond('{"items":[}');
        case "bad-shape":
          return respond('{"items":[{"id":"p1","name":42}]}');
        case "missing-type":
          return respond(new TextEncoder().encode(JSON.stringify(catalog)), 200, null);
        case "empty-body":
          return respond("");
        case "accepted":
          return respond('{"state":"queued"}', 202);
        case "not-modified":
          return respond(null, 304, null);
        case "transport":
          throw new TypeError("Transport giả lập từ chối.");
        case "aborted":
          throw new DOMException("Hủy giả lập.", "AbortError");
        case "synthetic-error":
          return Response.error();
        default:
          throw new RangeError("Tên fixture không tồn tại.");
      }
    }

    async function inspectFixture(caseName, method = "GET") {
      let response;
      try {
        response = await fixture(caseName, method);
      } catch (error) {
        // RangeError là lỗi lập trình/chọn fixture, không gắn nhãn mất mạng.
        if (error instanceof RangeError) throw error;
        return {
          kind: errorName(error) === "AbortError" ? "cancelled" : "transport-error",
          errorName: errorName(error),
          message: "Lỗi được ném bởi fixture; chưa kiểm thử transport mạng thật."
        };
      }
      return readCatalogResponse(response, method);
    }

    async function runChecks() {
      let passed = 0;
      function assert(condition, name) {
        if (!condition) throw new Error("Không đạt: " + name);
        passed += 1;
      }
      const expected = [
        ["good", "data", null], ["vendor", "data", null],
        ["empty-list", "data", null], ["no-content", "no-content", null],
        ["not-found", "http-error", null], ["server-html", "http-error", null],
        ["wrong-type", "representation-error", "media-type"],
        ["bad-json", "representation-error", "json-syntax"],
        ["bad-shape", "representation-error", "schema"],
        ["missing-type", "representation-error", "media-type"],
        ["empty-body", "representation-error", "json-syntax"],
        ["accepted", "unexpected-status", null],
        ["not-modified", "unexpected-status", null],
        ["transport", "transport-error", null], ["aborted", "cancelled", null],
        ["synthetic-error", "unreadable", null]
      ];
      for (const [name, kind, stage] of expected) {
        const result = await inspectFixture(name);
        assert(result.kind === kind && (!stage || result.stage === stage), name);
      }
      const headerCases = [
        [null, null], ["", null], ["Application/JSON; charset=utf-8", "application/json"],
        [" application/json \t; profile=demo", "application/json"],
        ["application/jsonp", "application/jsonp"],
        ["text/plain", "text/plain"], ["application /json", null],
        ["application/json, text/html", null], ["application/", null],
        ["application/problem+json", "application/problem+json"]
      ];
      for (const [input, output] of headerCases) {
        assert(mediaEssence(input) === output, "essence " + String(input));
      }
      const response204 = await fixture("no-content");
      const noContent = await readCatalogResponse(response204);
      assert(noContent.kind === "no-content" && !response204.bodyUsed, "204 không đọc");
      const head = await fixture("good", "HEAD");
      assert((await readCatalogResponse(head, "HEAD")).kind === "metadata" &&
        !head.bodyUsed && head.body === null, "HEAD chỉ metadata");
      const notFound = await inspectFixture("not-found");
      assert(notFound.meta.status === 404 && notFound.secondary.kind === "problem",
        "404 giữ mã và đọc thông tin lỗi phụ");
      const serverHTML = await fixture("server-html");
      const serverResult = await readCatalogResponse(serverHTML);
      assert(serverResult.kind === "http-error" && !serverHTML.bodyUsed,
        "500 HTML không đọc JSON");
      assert((await inspectFixture("empty-list")).items.length === 0, "array rỗng hợp lệ");
      assert(!validateCatalog(null).valid, "không nhận null");
      assert(!validateCatalog({ items: [{ id: "p1", name: "A" },
        { id: "p1", name: "B" }] }).valid, "id không trùng");
      assert(!validateCatalog({ items: [{ id: "p1", name: "   " }] }).valid,
        "tên không chỉ có khoảng trắng");
      assert(validateCatalog({ items: [{ id: "p1", name: "  Bút  ", ignored: 1 }] })
        .items[0].name === "Bút", "chuẩn hóa tên và bỏ trường thừa");
      const problemAsData = new Response('{"title":"Không phải danh mục"}', {
        status: 200, headers: { "Content-Type": "application/problem+json" }
      });
      assert((await readCatalogResponse(problemAsData)).stage === "media-type",
        "problem không trở thành dữ liệu thành công");
      const wrongProblem = new Response("{", {
        status: 404, headers: { "Content-Type": "application/problem+json" }
      });
      const malformed = await readCatalogResponse(wrongProblem);
      assert(malformed.kind === "http-error" && malformed.meta.status === 404 &&
        malformed.secondary.stage === "json-syntax", "lỗi phụ không che HTTP 404");
      return { passed, scope: "Logic fixture và Response bản địa; không có mạng thật." };
    }

    const form = document.getElementById("inspect-form");
    const caseSelect = document.getElementById("case");
    const methodSelect = document.getElementById("method");
    const inspectButton = document.getElementById("inspect");
    const checksButton = document.getElementById("checks");
    const summary = document.getElementById("summary");
    const metadata = document.getElementById("metadata");
    const outcome = document.getElementById("outcome");
    const list = document.getElementById("catalog");
    const catalogNote = document.getElementById("catalog-note");
    const checkOutput = document.getElementById("check-output");

    function setBusy(value) {
      for (const control of [caseSelect, methodSelect, inspectButton, checksButton]) {
        control.disabled = value;
      }
    }

    function renderResult(result) {
      metadata.textContent = JSON.stringify(result.meta || {}, null, 2);
      const { meta, items, ...conclusion } = result;
      outcome.textContent = JSON.stringify(conclusion, null, 2);
      summary.textContent = "Kết quả ca giả lập: " + result.kind + ".";
      if (result.kind === "data") {
        const nodes = result.items.map(item => {
          const li = document.createElement("li");
          li.textContent = item.id + ": " + item.name;
          return li;
        });
        list.replaceChildren(...nodes);
        catalogNote.textContent = "Đã nhận " + result.items.length +
          " mục hợp lệ từ ca ngoại tuyến. Đây là dữ liệu hợp lệ gần nhất, không phải dữ liệu mới của mọi ca.";
      }
    }

    form.addEventListener("submit", async event => {
      event.preventDefault();
      setBusy(true);
      try {
        renderResult(await inspectFixture(caseSelect.value, methodSelect.value));
      } catch (error) {
        summary.textContent = "Lỗi nội bộ của demo; không gắn nhãn lỗi mạng.";
        outcome.textContent = errorName(error);
      } finally {
        setBusy(false);
      }
    });

    checksButton.addEventListener("click", async () => {
      setBusy(true);
      try {
        checkOutput.textContent = JSON.stringify(await runChecks(), null, 2);
        summary.textContent = "Đã chạy xong kiểm tra logic ngoại tuyến.";
      } catch (error) {
        checkOutput.textContent = errorName(error) + ": " + String(error.message);
        summary.textContent = "Có kiểm tra logic chưa đạt; xem phần kết quả.";
      } finally {
        setBusy(false);
      }
    });
  </script>
</body>
</html>
```

### 5.3. Vì sao các điểm thiết kế này có chủ ý?

**Kiểm tra metadata trước khi đọc body.** Nhánh `wrong-type` có JSON đúng cú pháp, nhưng bộ đọc vẫn dừng ở `media-type`. Việc cố phân tích “xem có được không” sẽ làm chính sách kiểu biểu diễn trở nên không nhất quán.

**Phân biệt `204` với `items: []`.** Chọn `good` rồi chọn `no-content`: danh sách hai mục vẫn còn, nhưng kết luận hiện `no-content`. Chọn `empty-list` mới thay danh sách bằng array rỗng. Người dùng không bị báo “không có hàng” chỉ vì phản hồi không có biểu diễn.

**Thông tin lỗi là phụ, không thay mã chính.** Với `not-found`, kết quả là `http-error`, `meta.status` vẫn `404`, còn `secondary` chứa tiêu đề lỗi đã chọn. Một problem JSON bị hỏng không được đổi kết quả chính thành “lỗi JSON 200”. Bộ đọc không dùng trường `status` trong body để thay thế mã HTTP quan sát được.

**Không suy đoán nguyên nhân transport.** Ca `transport` chỉ ném một `TypeError` do chính fixture định nghĩa. Nó không chứng minh DNS, kết nối, chính sách trình duyệt hoặc dịch vụ đã hỏng. Ca `aborted` cũng chỉ kiểm tra phân nhánh theo lỗi hủy giả lập, không phải kiểm chứng hoạt động của `AbortController` trên mạng.

**Không vô tình tạo header cho ca “thiếu header”.** `new Response()` có thể tự bổ sung kiểu mặc định tùy dạng body. Fixture dùng `Uint8Array` từ `TextEncoder`, không truyền `Content-Type`, để ca thiếu header thực sự kiểm tra giá trị `null`. Đây là chi tiết của việc tạo dữ liệu kiểm thử, không phải yêu cầu dữ liệu ứng dụng phải luôn truyền bằng byte array. Quy tắc dựng `Response` và suy ra kiểu body nằm trong [WHATWG Fetch: Response constructor](https://fetch.spec.whatwg.org/#dom-response).

**Bộ đọc sở hữu body.** Mỗi lần gọi fixture tạo một `Response` mới. Sau khi một body đã được tiêu thụ, không đưa cùng đối tượng vào bộ đọc lần nữa rồi coi lỗi đọc là lỗi của máy chủ. Nhánh không cần body không tiêu thụ nó; kiểm tra dùng `bodyUsed` để đối chiếu riêng trong các ca tổng hợp, không dùng thuộc tính ấy làm bằng chứng HTTP.

## 6. Hành trình thao tác và kết quả đối chiếu

Giữ phương thức `GET`, rồi thử lần lượt:

| Thứ tự | Ca | Kết luận chính | Danh mục đang hiển thị |
| --- | --- | --- | --- |
| 1 | `good` | `data`, `status: 200`, `ok: true` | Hai mục `p1`, `p2` |
| 2 | `wrong-type` | `representation-error`, `stage: media-type` | Vẫn hai mục từ lần 1 |
| 3 | `bad-json` | `representation-error`, `stage: json-syntax` | Không bị thay |
| 4 | `bad-shape` | `representation-error`, `stage: schema` | Không bị thay |
| 5 | `not-found` | `http-error`, `status: 404`, `ok: false` | Không bị thay |
| 6 | `server-html` | `http-error`, `secondary.kind: not-read` | Không bị thay |
| 7 | `no-content` | `no-content`, `status: 204`, `ok: true` | Không bị coi là array rỗng |
| 8 | `empty-list` | `data`, số mục bằng 0 | Danh sách rỗng hợp lệ |

Tiếp theo, chọn `HEAD` và ca `good`. Kết quả phải là `metadata`, không phải `data`; `Content-Type` vẫn có thể là JSON, nhưng không phân tích một body không tồn tại. Ca `not-found` với `HEAD` vẫn là `http-error 404`, còn thông tin lỗi phụ được đánh dấu không đọc.

Cuối cùng bấm **Chạy kiểm tra logic ngoại tuyến**. Với mã không đổi, `passed` phải bằng **37**. Con số này đếm các điều kiện logic trong `runChecks()`, không đếm số trình duyệt, số lần gọi mạng hay số tiêu chí khả năng tiếp cận đã đạt.

Nếu kết quả không khớp, hãy đối chiếu `kind`, `stage`, metadata và dữ liệu cuối đã nhận, không chỉ nhìn `ok`. Chép toàn bộ HTML trước khi thay từng chi tiết; không chạy mẩu mã phụ thuộc những hàm chưa có trong cùng trang.

## 7. Đọc lỗi mà không che mất bằng chứng

Một báo cáo đủ dùng cho fixture có thể là:

```text
Thao tác: GET danh mục ngoại tuyến
Ca: not-found
Quan sát được: status=404, ok=false, mediaType=application/problem+json
Nhánh chính: http-error
Thông tin phụ: title đã đọc được, không dùng body.status để ghi đè mã HTTP
Dữ liệu giao diện: giữ danh mục hợp lệ gần nhất
Chưa kết luận: nguyên nhân của một dịch vụ thật, vì không có yêu cầu mạng
```

Đối với hệ thống thực, tách thông báo ngắn cho người dùng khỏi thông tin chẩn đoán được phép lưu. Không ghi toàn bộ body, header xác thực hoặc dữ liệu riêng vào nhật ký chỉ để “debug cho chắc”. Một status và giai đoạn xử lý thường giúp xác định nhóm lỗi mà chưa cần lưu nội dung nhạy cảm.

Không dùng `statusText` làm khóa nghiệp vụ hoặc câu dịch cho giao diện. Trong bài, thông báo là câu do ứng dụng định nghĩa từ nhánh đã biết. Không đưa nguyên thông báo HTML của hệ thống khác vào DOM, cũng không yêu cầu người học thay fixture bằng một dịch vụ thật để tạo lỗi.

Khi chuyển thiết kế này sang ứng dụng riêng, điều phải làm trước là xác định hợp đồng và môi trường kiểm thử được phép, rồi kiểm tra transport, giới hạn kích thước, hành vi hủy và khả năng tiếp cận. Đổi tên `fixture` thành `fetch` không tự làm các giới hạn của ví dụ biến mất.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc suy luận sai | Nguyên nhân / hệ quả | Cách xác định và sửa |
| --- | --- | --- |
| `200` nhưng giao diện báo “không có dữ liệu” không rõ lý do | Gộp ba lớp khiến không biết cần sửa khai báo, JSON hay dữ liệu | Ghi nhánh `media-type`, `json-syntax` hoặc `schema`; không đổi định nghĩa của `ok` |
| Chỉ dùng `catch` để phát hiện `404` | Chờ rejection cho mọi mã HTTP khiến 404 bị lọt qua nhánh nhận dữ liệu | Kiểm tra `ok/status` sau khi có phản hồi đọc được; dùng fixture `not-found` |
| JSON có `{"title":"..."}` bị render thành danh mục | Chấp nhận mọi JSON hoặc hậu tố `+json` khiến problem bị nhầm thành hàng hóa | Đối chiếu kiểu biểu diễn theo nhánh, sau đó kiểm tra cấu trúc `items` |
| `204` gây lỗi phân tích JSON | Đọc trước khi xét nhánh không nội dung làm 204 bị gán nhầm lỗi JSON | Xử lý mã không nội dung trước; kiểm tra `bodyUsed` trong ca tổng hợp |
| `HEAD` được coi là danh mục rỗng | Bỏ qua phương thức khiến việc không có body bị hiểu thành không có mặt hàng | Truyền `method` vào bộ đọc; trả metadata, không suy ra array rỗng |
| `Application/JSON; charset=utf-8` bị loại nhầm | So sánh nguyên chuỗi phân biệt hoa thường loại nhầm phản hồi hợp lệ có tham số | Chuẩn hóa phần loại/subtype; đừng bỏ qua tham số nếu hợp đồng thực sự cần tham số |
| Ca thiếu `Content-Type` lại hiện `text/plain` | Constructor tự gắn kiểu cho body chuỗi, khiến ca thiếu header không còn kiểm tra điều định thử | Tạo byte body không truyền kiểu như ca `missing-type`; đọc lại metadata thật |
| Lỗi JSON phụ che mất `404` | Lỗi parse phụ thay thế lỗi HTTP, làm mất bằng chứng status đã quan sát | Giữ `http-error` làm nhánh chính, đưa lỗi đọc/parse vào `secondary` |
| Danh mục cũ bị hiểu là kết quả mới của ca lỗi | Không ghi độ mới khiến người dùng hiểu dữ liệu cũ là kết quả vừa tải | Ghi rõ “lần đọc hợp lệ gần nhất”; hiển thị kết luận của ca hiện tại riêng |
| `202` được báo “đã có danh mục” | Đồng nhất 2xx khiến công việc mới được nhận bị báo là danh mục đã hoàn tất | Nêu nhánh ngoài hợp đồng hoặc xây dựng hợp đồng tác vụ riêng |
| `status: 0` bị ghi “máy chủ trả HTTP 0” | Bỏ qua loại phản hồi dẫn tới bịa mã HTTP hoặc nguyên nhân không quan sát được | Báo không đủ thông tin; không đoán mã ẩn hoặc cố vượt chính sách đọc |
| Lỗi trong hàm render bị gọi là mất mạng | Một catch cho transport lẫn DOM làm lỗi lập trình bị báo sai là mất mạng | Phân ranh giới bắt lỗi; lỗi nội bộ có nhãn riêng |

## Bài thực hành

Mỗi bài bắt đầu từ một bản sao mới của HTML gốc, không cộng dồn thay đổi giữa các bài. Không gọi mạng và không sửa fixture thành URL thật.

### Bài 1: Viết bảng dự đoán trước khi bấm

Với phương thức `GET`, dự đoán `ok`, `kind`, `stage` nếu có, và việc danh mục có được thay hay không cho năm ca: `vendor`, `missing-type`, `empty-body`, `not-found`, `accepted`. Giả sử trước mỗi ca, giao diện đã có hai mục từ `good`. Sau đó chạy và ghi lại khác biệt giữa dự đoán với quan sát.

### Bài 2: Không nhận kiểu JSON ngoài hợp đồng

Thêm ca ngoại tuyến có `status: 200`, body `{"items":[]}`, kiểu `application/another+json`. Giữ nguyên danh sách cho phép. Yêu cầu: kết quả dừng ở `media-type`; body không bị đọc. Sau đó đổi **riêng** kiểu sang `application/vnd.lesson-catalog+json` và xác nhận array rỗng hợp lệ được nhận.

### Bài 3: Thông tin lỗi cũng có thể sai

Không thay nhánh đọc dữ liệu. Tạo lần lượt hai `Response` lỗi `404`, cùng kiểu `application/problem+json`: body thứ nhất là `{`, body thứ hai là `{"title":"Thiếu mục","status":500}`. Bộ đọc phải giữ nhánh chính `http-error`, `meta.status: 404`; thông tin phụ lần lượt là lỗi cú pháp và sai cấu trúc theo hợp đồng cục bộ.

### Bài 4: Mở rộng cấu trúc một cách đo được

Thêm quy tắc `name` sau trim không được trùng giữa các mục, không phân biệt hoa/thường theo phép `.toLowerCase()` của JavaScript. Quy tắc này là chính sách mới của bài tập, không phải quy tắc Fetch. Kiểm tra ba dữ kiện: `Bút`/`bút` bị từ chối, ` Bút `/`Bút` bị từ chối, `Bút`/`Vở` được nhận. Nêu rõ cách này chưa xử lý mọi vấn đề so khớp tên theo ngôn ngữ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án bài 1

| Ca | `ok` nếu có Response | `kind` | `stage` | Thay danh mục? |
| --- | --- | --- | --- | --- |
| `vendor` | `true` | `data` | Không có | Có, hai mục được đọc lại |
| `missing-type` | `true` | `representation-error` | `media-type` | Không |
| `empty-body` | `true` | `representation-error` | `json-syntax` | Không |
| `not-found` | `false` | `http-error` | Không phải stage chính | Không |
| `accepted` | `true` | `unexpected-status` | Không có | Không |

`vendor` qua allowlist và validator nên được thay dữ liệu; `missing-type` dừng trước khi đọc body. `empty-body` có HTTP thành công nhưng chuỗi rỗng không parse thành JSON; `not-found` giữ lỗi HTTP, còn `accepted` bị chính hợp đồng GET của bài từ chối dù ok là true. Vì vậy bốn ca sau không có danh mục mới đủ điều kiện để ghi đè danh mục đang hiện.

### Đáp án bài 2

Kiểu `application/another+json` không nằm trong DATA_TYPES nên first phải dừng tại media-type, giữ other.bodyUsed bằng false. Với kiểu vendor được cho phép, second nhận items rỗng hợp lệ. Quyết định dựa trên allowlist cụ thể chứ không phải phép kiểm tra hậu tố.

Hàm kiểm chứng dưới đây tạo bốn Response mới độc lập: hai đối tượng đầu đối chiếu bài 2, hai đối tượng sau đối chiếu bài 3. Mỗi bài vẫn bắt đầu từ HTML gốc và không phụ thuộc trạng thái giao diện của bài kia. Có thể chạy trong Console của chính trang HTML, nơi đã có các hàm demo; không có yêu cầu mạng:

```javascript
async function exerciseResponses() {
  const other = new Response('{"items":[]}', {
    status: 200, headers: { "Content-Type": "application/another+json" }
  });
  const first = await readCatalogResponse(other);
  const vendor = new Response('{"items":[]}', {
    status: 200, headers: { "Content-Type": "application/vnd.lesson-catalog+json" }
  });
  const second = await readCatalogResponse(vendor);
  const malformed = new Response("{", {
    status: 404, headers: { "Content-Type": "application/problem+json" }
  });
  const third = await readCatalogResponse(malformed);
  const mismatch = new Response('{"title":"Thiếu mục","status":500}', {
    status: 404, headers: { "Content-Type": "application/problem+json" }
  });
  const fourth = await readCatalogResponse(mismatch);
  return {
    otherType: first.stage,
    otherBodyUnread: !other.bodyUsed,
    vendorEmpty: second.kind === "data" && second.items.length === 0,
    httpKeptOnSyntax: third.kind === "http-error" && third.meta.status === 404 &&
      third.secondary.stage === "json-syntax",
    httpKeptOnMismatch: fourth.kind === "http-error" && fourth.meta.status === 404 &&
      fourth.secondary.kind === "invalid-shape"
  };
}
exerciseResponses().then(console.log);
```

Kết quả mong đợi: `otherType` bằng `media-type`; bốn trường còn lại đều `true`. Không đưa lại `other` hoặc `vendor` đã đọc vào một lượt kiểm tra khác; hãy tạo đối tượng mới.

### Đáp án bài 3

Với body `{`, third giữ `http-error`, mã 404 và đánh dấu lỗi phụ ở `json-syntax`. Với body có title nhưng status 500, fourth vẫn giữ HTTP 404, còn `secondary.kind` là `invalid-shape`: schema problem cục bộ yêu cầu trường status nếu có phải khớp metadata. Hai trường httpKeptOnSyntax và httpKeptOnMismatch của hàm kiểm chứng đều true. Lỗi giải thích không có quyền ghi đè kết quả HTTP chính.

### Đáp án bài 4

Trong `validateCatalog`, tạo thêm một `Set` cho tên đã chuẩn hóa trước vòng lặp. Sau khi đã kiểm tra `name` là chuỗi không rỗng và đủ ngắn, tính khóa tên, từ chối nếu trùng, rồi thêm khóa trước khi đưa mục vào đầu ra. Không gọi `.trim()` lên giá trị chưa được xác nhận là chuỗi.

Nếu muốn giữ nguyên hàm gốc để so sánh, một hàm bọc hoàn chỉnh là:

```javascript
function validateCatalogUniqueNames(value) {
  const base = validateCatalog(value);
  if (!base.valid) return base;
  const names = new Set();
  for (const item of base.items) {
    const key = item.name.toLowerCase();
    if (names.has(key)) {
      return { valid: false, reason: "Tên sau chuẩn hóa bị trùng." };
    }
    names.add(key);
  }
  return base;
}

const nameCases = [
  ["Bút", "bút", false],
  [" Bút ", "Bút", false],
  ["Bút", "Vở", true]
];
for (const [a, b, expected] of nameCases) {
  const actual = validateCatalogUniqueNames({
    items: [{ id: "p1", name: a }, { id: "p2", name: b }]
  }).valid;
  console.assert(actual === expected, "Sai ca tên:", a, b);
}
```

Để áp quy tắc mới vào bộ đọc trong bản sao bài 4, thay lời gọi `validateCatalog(parsed.value)` bằng `validateCatalogUniqueNames(parsed.value)`; giữ hàm gốc để hàm bọc sử dụng. Các bài khác không thực hiện thay đổi này.

Cách này đủ cho ba dữ kiện đã cho. Không tuyên bố nó là bộ so khớp tên quốc tế đầy đủ hoặc cơ chế xác định hai sản phẩm ngoài đời có cùng danh tính.

</details>

## Ranh giới kiểm chứng

- Fixture dùng đối tượng `Response` bản địa để đọc metadata và body nhỏ, nhưng không có một phản hồi HTTP đi qua mạng.
- Nút kiểm tra chạy các nhánh logic và dữ kiện cố định. Nó không kiểm thử DNS, TLS, cache trình duyệt, redirect, CORS, Service Worker hoặc body đang truyền bị ngắt.
- Nhánh từ chối opaque được giải thích theo đặc tả; trang không tạo opaque bản địa để thử. `Response.error()` chỉ là đối tượng tổng hợp và được phân biệt với Promise mạng bị từ chối.
- Những nhãn, vùng trạng thái và nút HTML tạo nền tảng để kiểm tra tương tác. Không coi việc có `aria-live` là chứng nhận đã thử bàn phím hoặc công nghệ hỗ trợ.
- Việc chạy logic bằng Node hoặc một DOM giả lập, nếu dùng khi tự kiểm tra mã, không thay thế thử trang trong các trình duyệt mục tiêu.
- Mọi kết quả phải được báo theo phạm vi đã chạy. Không viết “đã kiểm thử mạng” khi chỉ gọi `fixture()` hoặc “đã đạt khả năng tiếp cận” khi chưa thử tương tác thực tế.

## Câu hỏi tự kiểm tra

1. `ok` là thuộc tính phân loại mã hay bằng chứng đã phân tích JSON? Nó có thể đúng với phản hồi `206` trong khi bộ đọc của bài vẫn không nhận dữ liệu không?
2. Vì sao `headers.get("Content-Type")` đúng cách nhưng `headers["Content-Type"]` không phải cách đọc một header từ `Headers`?
3. Nếu `HEAD 200` có `Content-Type: application/json`, tại sao bộ đọc vẫn không gọi `text()` hoặc `json()`?
4. `mediaEssence()` nhận phần loại/subtype phù hợp có chứng minh mọi tham số MIME hợp lệ hay mọi JSON mang kiểu đó đều đúng cấu trúc không?
5. Vì sao `Response.error()` tổng hợp và một Promise transport bị từ chối không được báo là cùng một quan sát? Có thể suy ra HTTP bên trong từ `status: 0` không?
6. Khi một body đã bị tiêu thụ rồi được đưa vào bộ đọc lần nữa, lỗi đọc có chứng minh dịch vụ gửi JSON hỏng không? Nên tổ chức quyền sở hữu body thế nào?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. `ok` chỉ phân loại `status` trong khoảng 200–299. Vì vậy `206` vẫn có `ok: true`, nhưng demo chỉ nhận `200` có dữ liệu hoặc `204` không nội dung; `206` là `unexpected-status`, không phải lỗi định nghĩa của `ok`.
2. `Headers` có giao diện phương thức, không ánh xạ mỗi tên header thành một thuộc tính object. `get()` tìm tên không phân biệt hoa thường và trả chuỗi hoặc `null`; cú pháp truy cập thuộc tính không thực hiện phép tìm header đó.
3. Ngữ nghĩa phương thức cho biết không có nội dung phản hồi để đọc. Header có thể mô tả biểu diễn của `GET` tương ứng, nên demo chọn `metadata` trước kiểm tra media type/body và không biến việc thiếu body thành JSON sai cú pháp.
4. Không. Hàm cố ý chỉ kiểm tra phần loại/subtype và không phải MIME parser đầy đủ; tham số cần quy tắc riêng nếu hợp đồng phụ thuộc vào chúng. Sau khi được allowlist chấp nhận, body vẫn phải đọc được, JSON phải parse được và dữ liệu phải qua validator.
5. Trường hợp đầu là một đối tượng `Response` được tạo trong bộ nhớ và được bộ đọc trả `unreadable`; trường hợp sau chưa trao một phản hồi đọc được cho caller. `status: 0` không tiết lộ một mã HTTP ẩn và không đủ để xác định nguyên nhân transport.
6. Không: cùng body đã bị dùng có thể khiến lần đọc sau bị từ chối do cách tổ chức mã phía gọi. Hãy giao một nơi đọc body rồi chia sẻ giá trị đã đọc; trong các ca độc lập của bài, tạo `Response` mới thay vì tái sử dụng đối tượng đã tiêu thụ.

</details>

## Checklist nghiệm thu

- [ ] Giải thích `ok` bằng khoảng 200–299, không suy ra cú pháp hoặc schema từ nó.
- [ ] Ghi rõ hợp đồng cục bộ: GET 200 nhận danh mục, 204 không thay danh mục; 2xx khác không giả làm dữ liệu.
- [ ] Với HEAD, chỉ dùng metadata và không gọi bộ đọc body, kể cả có Content-Type JSON.
- [ ] Với 304 tổng hợp, giữ nhánh ngoài hợp đồng; không nhận là đã kiểm thử cache trình duyệt.
- [ ] Dùng Headers.get với tên header; xử lý null và chuẩn hóa phần loại/subtype theo giới hạn đã nêu.
- [ ] Giữ allowlist dữ liệu riêng với application/problem+json; không nhận mọi hậu tố +json.
- [ ] Đối chiếu ba ca media-type, json-syntax và schema để xác định đúng lớp thất bại.
- [ ] Chỉ đọc body một lần; mỗi ca thử dùng Response mới, không che lỗi bằng một lần đọc thứ hai.
- [ ] Giữ HTTP 404 làm kết luận chính khi problem JSON bị hỏng hoặc khai báo status không khớp.
- [ ] Kiểm tra chuỗi good → wrong-type → empty-list: nhãn dữ liệu gần nhất rõ ràng, chỉ dữ liệu hợp lệ mới thay danh sách.
- [ ] Chỉ dùng fixture cố định và textContent; không thêm mạng, thông tin xác thực, storage hoặc in body lỗi tùy ý.
- [ ] Ghi đúng phạm vi kiểm thử: 37 điều kiện của nút logic không chứng minh native browser, HTTP/CORS/cache, bàn phím hay AT đã đạt.

## Kết luận

`ok` trả lời một câu hỏi hẹp về nhóm mã trạng thái. `status` giúp chọn nhánh đúng với thao tác. `Content-Type` giúp xác định bộ đọc thích hợp, nhưng header không chứng minh cú pháp và cấu trúc dữ liệu. Một bộ đọc rõ hợp đồng giữ riêng từng lớp kết luận, xử lý nhánh không có nội dung trước khi phân tích và chỉ cập nhật giao diện khi dữ liệu thực sự đủ điều kiện.

## Tài liệu tham khảo

- [WHATWG Fetch — Response class](https://fetch.spec.whatwg.org/#response-class): tra getter `ok`, `status`, `headers`, constructor và loại phản hồi; phân biệt đối tượng tổng hợp với vận chuyển.
- [WHATWG Fetch — Body mixin](https://fetch.spec.whatwg.org/#body-mixin): tra việc tiêu thụ body và các phương thức đọc; đối chiếu giới hạn một đường đọc của demo.
- [WHATWG MIME Sniffing — Parsing a MIME type](https://mimesniff.spec.whatwg.org/#parsing-a-mime-type): tra type, subtype, essence và tham số; so với hàm rút gọn `mediaEssence()` chứ không coi hai thuật toán tương đương.
- [RFC 9110 — Content-Type](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.3): tra vai trò metadata của kiểu biểu diễn và cú pháp liên quan; không thay bộ kiểm tra cấu trúc ứng dụng.
- [RFC 9110 — Content Semantics](https://www.rfc-editor.org/rfc/rfc9110.html#section-6.4.1): tra nội dung của phản hồi, đặc biệt HEAD, 204 và 304; kết hợp các mục mã trạng thái trong cùng RFC để hiểu hợp đồng ngoài demo.
