# Content-Type mô tả dữ liệu hiện có và Accept nêu dữ liệu mong muốn

## Mục tiêu bài học

Sau khi học xong, bạn có thể:

- Phân biệt **`Content-Type`: dữ liệu đang được gửi là loại gì** với **`Accept`: bên gọi muốn nhận loại dữ liệu nào**.
- Xác định ý nghĩa hai header trong **request** và **response**, kể cả khi request và response có định dạng khác nhau.
- Đọc media type, tham số `charset`, danh sách media range, wildcard và trọng số ưu tiên `q`.
- Phân tích cách server chọn biểu diễn, vì sao có thể gặp `200 OK`, `406 Not Acceptable` hoặc `415 Unsupported Media Type`.
- Kiểm tra tính nhất quán giữa `Accept`, `Content-Type`, body thực tế và `Vary` khi server có nhiều biểu diễn.
- Đọc ví dụ HTTP, chạy thử bằng `curl` và vận dụng hai header trong mã Java HTTP client.

Đây là bài học thuộc chương **Thương lượng nội dung** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Module tập trung vào toàn bộ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối. Bài này đi sâu vào một điểm rất dễ nhầm khi tích hợp client–server: **thông tin về dữ liệu *được gửi đi* khác với yêu cầu về dữ liệu *muốn nhận về*.**

## 1. Câu hỏi gốc: đang gửi gì và muốn nhận gì?

Giả sử một ứng dụng gọi API để lấy bài học:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/json
```

Client muốn server cung cấp biểu diễn JSON. Nếu server có JSON và chọn cách đáp ứng đó, response có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":42,"title":"Hành trình HTTP"}
```

Hai header trả lời **hai câu hỏi khác nhau**:

| Câu hỏi | Header | Ai nói? | Ví dụ |
| --- | --- | --- | --- |
| **Tôi muốn nhận loại dữ liệu nào?** | `Accept` | Client (bên yêu cầu response) | `Accept: application/json` |
| **Dữ liệu tôi đang gửi thuộc loại nào?** | `Content-Type` | Bên gửi biểu diễn (server hoặc client) | `Content-Type: application/json` |

Đây là quy tắc cốt lõi:

> **`Accept` nói về biểu diễn bên nhận muốn có. `Content-Type` mô tả định dạng của biểu diễn thực tế đang được gửi.**

Để hiểu chính xác, cần phân biệt **tài nguyên** với **biểu diễn**:

- **Resource**: đối tượng được nhận diện bởi URI, ví dụ bài học số 42.
- **Representation**: dữ liệu và metadata thể hiện trạng thái của resource, ví dụ bài học số 42 ở dạng JSON hoặc HTML.
- **Media type**: định dạng dữ liệu của representation, ví dụ `application/json` hoặc `text/html`.

Một resource có thể có nhiều representation, nhưng cũng có thể chỉ hỗ trợ một định dạng. HTTP không bắt buộc mọi endpoint phải cung cấp nhiều media type.

### Cùng URI, hai loại biểu diễn

Nếu `GET /lessons/42` có cả JSON và HTML, server có thể trả khác nhau tùy `Accept`:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: GET /lessons/42 + Accept: application/json
    S-->>C: 200 + Content-Type: application/json + JSON body
    C->>S: GET /lessons/42 + Accept: text/html
    S-->>C: 200 + Content-Type: text/html + HTML body
```

Ở đây **URI và method giữ nguyên**; server chọn biểu diễn khác nhau. Đây là một dạng **content negotiation** theo media type.

## 2. Đặt hai header vào đúng hướng của thông điệp

Với HTTP, request và response đều có thể mang dữ liệu biểu diễn. `Content-Type` là metadata về dữ liệu, nên có thể xuất hiện ở **cả hai hướng**. Trong ngữ cảnh phổ biến, `Accept` được client gửi trong **request** để thương lượng kiểu biểu diễn của **response**.

| Vị trí | Header | Ý nghĩa |
| --- | --- | --- |
| Request từ client | `Accept: application/json` | Client mong muốn response là JSON |
| Request có body từ client | `Content-Type: application/json` | Body mà client đang gửi là JSON |
| Response từ server | `Content-Type: text/html` | Dữ liệu response đang được gửi là HTML |
| Response từ server | `Content-Type: application/problem+json` | Body thông báo lỗi có media type `application/problem+json` |

Ví dụ đơn giản với `GET` thường **không có request body**, vì thế client chỉ cần `Accept` nếu muốn khai báo định dạng response. Trong khi đó, `POST` hoặc `PUT` thường mang dữ liệu đầu vào và có thể dùng **cả hai header**.

### Ví dụ quan trọng: gửi JSON nhưng muốn nhận HTML

Giả sử API tạo bản xem trước báo cáo. Client gửi thông số ở dạng JSON và muốn server trả HTML để hiển thị:

```http
POST /reports/preview HTTP/1.1
Host: learn.example.test
Content-Type: application/json
Accept: text/html

{"title":"Báo cáo tuần","includeCharts":true}
```

Server hỗ trợ hợp đồng đó có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<!doctype html>
<html lang="vi">
  <body><h1>Báo cáo tuần</h1></body>
</html>
```

**Không hề mâu thuẫn** khi request có `Content-Type: application/json` còn response có `Content-Type: text/html`.

Lý do:

- `Content-Type` trong **request** mô tả JSON client **gửi lên**.
- `Accept` trong **request** nêu HTML mà client **muốn nhận về**.
- `Content-Type` trong **response** xác nhận HTML mà server **đã gửi về**.

Các thông điệp HTTP/1.1 trong tài liệu là ví dụ rút gọn nhằm tập trung vào media type; chúng bỏ qua một số chi tiết framing như `Content-Length` hoặc cách kết thúc body trên kết nối thực tế.

## 3. Đọc `Content-Type`: định dạng của biểu diễn thực tế

Cấu trúc thường gặp:

```text
Content-Type: type/subtype; parameter=value
```

Trong đó:

- `type/subtype` định danh **media type**.
- Phần `; parameter=value` (nếu có) bổ sung thông tin do media type đó định nghĩa.
- Media type không đồng nghĩa với tên tệp, phần mở rộng URL hay ngôn ngữ tự nhiên.

Ví dụ:

| `Content-Type` | Cách hiểu |
| --- | --- |
| `application/json` | Dữ liệu biểu diễn ở định dạng JSON |
| `text/html; charset=utf-8` | Nội dung HTML có tham số mã hóa ký tự UTF-8 |
| `text/plain; charset=utf-8` | Văn bản thuần; không phải HTML |
| `application/xml` | Dữ liệu XML |
| `application/pdf` | Dữ liệu PDF |
| `image/png` | Dữ liệu ảnh PNG |
| `application/octet-stream` | Dãy byte nhị phân chung, không khai báo định dạng đặc thù hơn |
| `multipart/form-data; boundary=...` | Dữ liệu biểu mẫu nhiều phần; `boundary` xác định ranh giới từng phần |
| `application/problem+json` | Dữ liệu mô tả vấn đề/lỗi theo định dạng Problem Details |

### Media type và dữ liệu phải khớp

Nếu server khai báo:

```http
Content-Type: application/json

{"success":true}
```

thì body là JSON hợp lệ. Nhưng nếu server gửi HTML mà vẫn ghi `Content-Type: application/json`:

```http
Content-Type: application/json

<html><body>Server error</body></html>
```

client cố parse JSON sẽ gặp lỗi. **Chỉ ghi đúng header chưa đủ; byte body thực tế cũng phải đúng định dạng.**

Với request, tình huống tương tự: nếu client khai báo `Content-Type: application/json` nhưng gửi một chuỗi không phải JSON hợp lệ, server có thể báo lỗi cú pháp payload (thường `400 Bad Request` theo hợp đồng API). Lỗi này **khác** với việc endpoint không hỗ trợ media type đã khai báo.

### `Content-Type` không phải danh sách lựa chọn

`Content-Type` mô tả **một media type** của biểu diễn đang gửi. Đừng viết:

```http
Content-Type: application/json, text/html
```

để nói rằng server hỗ trợ cả JSON và HTML. Cú pháp đó không phải cách khai báo các biến thể được hỗ trợ. Nếu muốn client nói “tôi chấp nhận JSON hoặc HTML”, cần dùng `Accept` trong request. Server sau đó chọn **một biểu diễn** và khai báo `Content-Type` tương ứng trong response.

### Khi nào không có `Content-Type`?

HTTP không yêu cầu mọi thông điệp đều có body. Chẳng hạn:

- Response `204 No Content` không có response content để phân tích.
- Response cho method `HEAD` không chứa response body, dù có thể có metadata giống response `GET` tương ứng.
- Response `304 Not Modified` không mang response content; các header metadata có thể được sử dụng để cập nhật response đã lưu trong cache.

Vì thế, **đừng kết luận rằng không có `Content-Type` là lỗi ở mọi response**. Tuy nhiên, khi thực sự gửi nội dung có định dạng biết trước, server nên công bố media type chính xác để client xử lý an toàn.

## 4. Đọc `Accept`: danh sách media type mà client muốn nhận

`Accept` có thể chứa **một media range**:

```http
Accept: application/json
```

hoặc một **danh sách lựa chọn**:

```http
Accept: application/json, text/html;q=0.6, */*;q=0.1
```

Trong ví dụ thứ hai:

1. JSON được chấp nhận với trọng số mặc định `q=1`.
2. HTML được chấp nhận với trọng số `q=0.6`.
3. Media type khác có thể được chấp nhận nhờ `*/*` với `q=0.1`.

Một vài dạng thường gặp:

| Media range trong `Accept` | Phạm vi |
| --- | --- |
| `application/json` | Chỉ media type JSON tương ứng |
| `text/html` | Media type HTML |
| `text/*` | Các subtype thuộc nhóm `text` |
| `application/*` | Các subtype thuộc nhóm `application` |
| `*/*` | Mọi media type |

Một media type cụ thể vẫn có thể chứa **media parameter**, ví dụ:

```http
Accept: text/html;level=1, text/html;q=0.6
```

Ở đây `level=1` là tham số của media type trong ví dụ, còn `q=0.6` là **trọng số thương lượng**. Việc ứng dụng có hỗ trợ tham số `level` hay không phụ thuộc vào media type và hợp đồng thực tế.

### Trọng số `q`

`q` là một **quality value** thuộc khoảng `0` đến `1`. Nếu mục không ghi `q` thì mặc định là `1`. Theo cú pháp HTTP, phần thập phân có tối đa **ba chữ số**.

| Giá trị | Ý nghĩa |
| --- | --- |
| `application/json` | JSON có `q=1` theo mặc định |
| `application/json;q=1` | JSON được chấp nhận với trọng số cao nhất |
| `text/html;q=0.5` | HTML được chấp nhận với trọng số thấp hơn |
| `application/xml;q=0` | XML **không được chấp nhận** |
| `*/*;q=0.1` | Các media type khớp wildcard có mức ưu tiên thấp |
| `q=1.2` hoặc `q=0.1234` | Không hợp lệ theo cú pháp chuẩn |

Trọng số là **sở thích tương đối**, không phải xác suất. `q=0.8` không có nghĩa 80% request sẽ nhận được kiểu dữ liệu đó. Server chỉ có thể chọn từ những biểu diễn mà nó **thực sự cung cấp** hoặc tạo được.

### Độ cụ thể quan trọng hơn việc đọc mỗi `q` riêng lẻ

Giả sử:

```http
Accept: application/json;q=0, application/*;q=0.8, */*;q=0.2
```

Server có các biểu diễn:

| Biểu diễn server có | Mục khớp cụ thể nhất | Trọng số áp dụng |
| --- | --- | --- |
| `application/json` | `application/json;q=0` | `0`: JSON bị loại |
| `application/xml` | `application/*;q=0.8` | `0.8` |
| `text/html` | `*/*;q=0.2` | `0.2` |

**Đừng chọn JSON với `q=0.8` chỉ vì JSON cũng khớp `application/*`.** Media range cụ thể hơn quyết định độ ưu tiên hiệu lực khi so sánh một biểu diễn tương ứng. Quy tắc này ngăn wildcard ghi đè việc loại trừ rõ ràng bằng `q=0`.

Nếu server chỉ có JSON, không có lựa chọn nào khớp và chấp nhận được trong ví dụ này. Khi đó có thể xét `406 Not Acceptable` tùy chính sách.

### Không gửi `Accept` thì sao?

Request:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
```

Không khai báo `Accept` nghĩa là **client không đặt giới hạn media type qua header này**. Server thường chọn biểu diễn mặc định dựa trên hợp đồng endpoint hoặc chính sách của ứng dụng.

Đừng tự diễn giải “không có `Accept`” thành “chỉ chấp nhận JSON” hoặc “chỉ chấp nhận HTML”.

## 5. Hành trình lựa chọn biểu diễn từ request đến response

Một server hỗ trợ nhiều media type có thể thực hiện quá trình sau:

1. **Tìm tài nguyên** theo URI và method, ví dụ `GET /lessons/42`.
2. **Xác định các biểu diễn có thể cung cấp**, chẳng hạn JSON và HTML.
3. **Đọc `Accept`** nếu client đã gửi, gồm media range, `q`, wildcard và độ cụ thể.
4. **Loại các biểu diễn không được chấp nhận** theo thông tin thương lượng.
5. **Chọn biểu diễn** từ những biến thể còn phù hợp theo chính sách server.
6. **Tạo body** và đặt `Content-Type` chính xác với biểu diễn đã chọn.
7. **Đặt `Vary: Accept`** khi lựa chọn response thực sự phụ thuộc `Accept` và response có thể được cache.
8. **Gửi status, header và body** để client kiểm chứng.

```mermaid
flowchart TD
    A[Client gửi request và Accept] --> B[Server xác định resource]
    B --> C[Liệt kê biểu diễn có sẵn]
    C --> D{Có biểu diễn phù hợp?}
    D -- Có --> E[Chọn một biểu diễn]
    E --> F[Đặt Content-Type đúng với body]
    F --> G[Trả response]
    D -- Không --> H[Áp dụng chính sách fallback hoặc 406]
    H --> G
```

Đây là quy trình **minh họa**. HTTP không áp một thuật toán duy nhất buộc mọi server phải chọn chính xác biến thể có `q` cao nhất trong mọi tình huống. Hợp đồng API, khả năng tạo dữ liệu và chính sách ứng dụng cũng quan trọng.

### Ví dụ A: client ưu tiên JSON

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/json;q=1, text/html;q=0.3
```

Server có cả hai định dạng và chọn JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept

{"id":42,"title":"HTTP Fundamentals"}
```

### Ví dụ B: client ưu tiên HTML

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: text/html;q=1, application/json;q=0.3
```

Server chọn HTML:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Vary: Accept

<!doctype html>
<html lang="en">
  <body><h1>HTTP Fundamentals</h1></body>
</html>
```

Hai response có thể khác về body và `Content-Type`, dù cùng URI và `GET`. Client nên đọc **status và response header thực tế** để quyết định parse JSON hay render HTML.

### Có `Accept` không bảo đảm server trả đúng định dạng đó

Giả sử server chỉ có HTML mà client gửi:

```http
Accept: application/json
```

Tùy ngữ nghĩa và hợp đồng API, server có thể:

- Trả `406 Not Acceptable` vì không có biểu diễn phù hợp.
- Bỏ qua sở thích này và trả HTML mặc định, nếu thiết kế server cho phép và hành vi đã được tính đến trong client.

Không được mặc định rằng `Accept` là yêu cầu có hiệu lực bắt buộc ở mọi endpoint. Nếu ứng dụng **chỉ xử lý JSON**, nó phải kiểm tra response `Content-Type` để tránh parse nhầm HTML thành JSON.

## 6. Hai loại lỗi rất dễ lẫn: `406` và `415`

**`406 Not Acceptable`** thường liên quan đến việc server **không có biểu diễn response** phù hợp với những định dạng client muốn nhận.

Ví dụ server chỉ có JSON, client yêu cầu XML:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/xml
```

Server có thể phản hồi:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: text/plain; charset=utf-8

No acceptable response representation is available.
```

**`415 Unsupported Media Type`** thường liên quan đến **dữ liệu client đang gửi lên** có media type hoặc content coding mà endpoint không hỗ trợ.

Ví dụ endpoint tạo bài học chỉ nhận request body JSON, nhưng client gửi XML:

```http
POST /lessons HTTP/1.1
Host: learn.example.test
Content-Type: application/xml
Accept: application/json

<lesson><title>HTTP</title></lesson>
```

Server có thể trả:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/json

{"error":"This endpoint accepts application/json request bodies."}
```

Bảng so sánh:

| Tình huống | Header liên quan trực tiếp | Kết quả thường gặp | Bản chất |
| --- | --- | --- | --- |
| Client muốn JSON nhưng server chỉ có XML/HTML | `Accept` trong request | Có thể `406` | Không có **response representation** phù hợp |
| Client gửi XML nhưng endpoint chỉ nhận JSON | `Content-Type` trong request | `415` | Không hỗ trợ định dạng **request body** |
| Client khai báo JSON nhưng body là JSON sai cú pháp | `Content-Type` và body trong request | Thường `400` | Định dạng được hỗ trợ nhưng nội dung cú pháp sai |
| Client gửi JSON hợp lệ về cú pháp nhưng sai dữ liệu theo hợp đồng | Body và quy tắc API | Có thể `400` hoặc `422` | Dữ liệu vi phạm ràng buộc ứng dụng |
| URI không tồn tại | URI | `404` | Không tìm thấy tài nguyên |

**Không có một thứ tự xử lý lỗi bắt buộc cho mọi server** nếu request đồng thời có `Content-Type` không được hỗ trợ và `Accept` không thể đáp ứng: endpoint có thể kiểm tra đầu vào trước hoặc chọn cách trả lỗi khác theo thiết kế. Khi gỡ lỗi, đọc status thực tế và hợp đồng API.

### Response lỗi có thể dùng media type khác response thành công

Một API trả JSON khi thành công có thể dùng `application/problem+json` để mô tả lỗi:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{"type":"about:blank","title":"Bad Request","status":400}
```

`application/problem+json` là **media type riêng**, không tự động được coi là `application/json` chỉ vì hậu tố `+json`. Client nên có logic xử lý response lỗi và media type thực tế, thay vì parse mọi response theo giả định của trường hợp thành công.

## 7. `Content-Type` có thể xuất hiện ở request lẫn response

Một mẫu kiểm tra hữu ích cho mọi method có body:

| Hướng truyền | `Content-Type` mô tả | `Accept` mô tả |
| --- | --- | --- |
| Client → Server | Dữ liệu client đã gửi trong request body | Kiểu dữ liệu client muốn **nhận trong response** |
| Server → Client | Dữ liệu server đã gửi trong response body | Thông thường không cần server dùng `Accept` để mô tả response đã gửi |

Ví dụ API nhận JSON và trả JSON:

```http
POST /lessons HTTP/1.1
Host: learn.example.test
Content-Type: application/json
Accept: application/json

{"title":"HTTP cơ bản"}
```

```http
HTTP/1.1 201 Created
Location: /lessons/43
Content-Type: application/json

{"id":43,"title":"HTTP cơ bản"}
```

Ở đây request body và response body **đều là JSON** nhưng đó là **hai biểu diễn khác nhau**, phục vụ hai mục đích khác nhau. Vì vậy cả hai hướng có thể có `Content-Type: application/json` mà không phải là một header được "nhắc lại" máy móc.

Cũng có thể xảy ra:

- **Client gửi JSON, muốn nhận HTML**: `Content-Type: application/json` + `Accept: text/html`.
- **Client tải tệp lên, muốn nhận JSON kết quả**: `Content-Type: image/png` + `Accept: application/json`.
- **Client gửi biểu mẫu nhiều phần, muốn nhận JSON**: `Content-Type: multipart/form-data; boundary=...` + `Accept: application/json`.

Server phải hỗ trợ đúng kết hợp đó theo hợp đồng endpoint; việc client khai báo `Accept` không làm thay đổi loại dữ liệu nó đang gửi.

## 8. Phân biệt định dạng, ngôn ngữ, charset và content coding

Các header HTTP có thể đứng cạnh nhau nhưng mô tả các khía cạnh khác nhau:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept, Accept-Language, Accept-Encoding

[body là các byte HTML tiếng Việt được nén gzip]
```

| Trường | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| `Accept` | Client nhận **media type** nào? | `text/html` |
| `Content-Type` | Biểu diễn được gửi có **media type** gì? | `text/html` |
| `charset` thuộc `Content-Type` | Văn bản dùng **mã hóa ký tự** gì? | `utf-8` |
| `Accept-Language` | Client ưu tiên **ngôn ngữ** nào? | `vi, en;q=0.7` |
| `Content-Language` | Biểu diễn hướng tới người đọc **ngôn ngữ** nào? | `vi` |
| `Accept-Encoding` | Client nhận được **content coding** nào? | `gzip, br;q=0.8` |
| `Content-Encoding` | Biểu diễn đã được **mã hóa/nén** ra sao? | `gzip` |

Để xử lý response trong ví dụ:

1. Client nhận byte body.
2. Giải mã gzip theo `Content-Encoding` (nhiều HTTP client làm tự động).
3. Diễn giải dữ liệu sau giải nén theo `Content-Type: text/html; charset=utf-8`.
4. Hiển thị nội dung, có thể dùng thông tin ngôn ngữ từ `Content-Language` và thuộc tính `lang` trong HTML.

**JSON/HTML là media type; gzip là content coding; UTF-8 là mã hóa ký tự; `vi` là ngôn ngữ nội dung.** Bốn lớp không thay thế cho nhau.

Trong HTTP/1.1 còn có `Transfer-Encoding` như `chunked` phục vụ framing thông điệp. Nó không cho biết JSON hay HTML và không thay cho `Content-Encoding`. HTTP/2 và HTTP/3 có framing khác, nhưng ý nghĩa của `Accept` và `Content-Type` về media type vẫn giữ nguyên.

## 9. `Vary: Accept` và việc cache đúng biểu diễn

Giả sử cùng URI `/lessons/42` được chọn JSON hay HTML dựa trên `Accept`:

1. Client A gửi `Accept: application/json`, nhận JSON.
2. Cache lưu response JSON.
3. Client B gửi `Accept: text/html` tới cùng URI.

Nếu cache chỉ xét URI mà không biết định dạng được chọn theo `Accept`, client B có thể nhận **nhầm JSON**. Server cần khai báo:

```http
Vary: Accept
```

cho các response mà lựa chọn biểu diễn **thực sự phụ thuộc** vào `Accept`. Cache phải kiểm tra giá trị của request header được nêu trong `Vary` trước khi tái sử dụng response đã lưu.

Một response JSON có thể như sau:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=300
Vary: Accept

{"id":42,"title":"Hành trình HTTP"}
```

Nếu cùng URI còn chọn ngôn ngữ hoặc cách nén dựa trên header tương ứng, server có thể cần:

```http
Vary: Accept, Accept-Language, Accept-Encoding
```

Chỉ liệt kê các trường **thực sự ảnh hưởng đến lựa chọn biểu diễn**; thêm trường không cần thiết sẽ làm giảm khả năng cache tái sử dụng response.

Hai lưu ý quan trọng:

- `Content-Type` là metadata **biểu diễn đã được gửi**, không thay thế nhiệm vụ của `Vary` trong điều kiện cache chọn biến thể.
- `Vary` không tự cho phép cache lưu response; còn cần xét `Cache-Control`, status code, method và những quy tắc caching khác.

Nếu một endpoint **luôn chỉ trả JSON**, không sử dụng `Accept` để chọn biểu diễn, thì không nên đặt `Vary: Accept` chỉ để trang trí.

## 10. Dùng hai header đúng trong Java HTTP client

Ví dụ Java `HttpClient` gọi server thử nghiệm. Mã chỉ minh họa cách **gửi sở thích** và **đọc media type thực tế**; giả sử endpoint có tồn tại và hỗ trợ JSON:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class ReadLesson {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://localhost:8080/lessons/42"))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        int status = response.statusCode();
        String contentType = response.headers()
            .firstValue("Content-Type")
            .orElse("(không có)");

        System.out.println("Status: " + status);
        System.out.println("Content-Type: " + contentType);
        System.out.println("Body: " + response.body());
    }
}
```

Điểm mấu chốt: khai báo `Accept: application/json` **không biến response thành object Java**. Trong ví dụ, `BodyHandlers.ofString()` lấy body làm chuỗi. Muốn parse JSON thành object cần dùng thư viện JSON và chỉ parse khi status/body/media type phù hợp. Trong ứng dụng thực tế, nên phân tích media type cùng tham số bằng parser/library thay vì so sánh chuỗi tuyệt đối một cách cứng nhắc.

Với request `POST` gửi JSON:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class CreateLesson {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        String json = "{\"title\":\"HTTP cơ bản\"}";

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://localhost:8080/lessons"))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8
            ))
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        System.out.println(response.statusCode());
        System.out.println(response.headers().firstValue("Content-Type"));
        System.out.println(response.body());
    }
}
```

Trong request này, `Content-Type` mô tả chuỗi JSON **đang gửi**, còn `Accept` công bố mong muốn **nhận JSON**. Server vẫn quyết định status, body và `Content-Type` của response.

## 11. Thực hành với `curl`

Các lệnh sau áp dụng cho **API thử nghiệm do bạn triển khai** tại `http://localhost:8080`. Chúng không khẳng định API này có sẵn. `-i` hiển thị response header cùng body để bạn kiểm tra.

### Yêu cầu JSON

```bash
curl -i \
  -H 'Accept: application/json' \
  http://localhost:8080/lessons/42
```

Kiểm tra: server trả status gì, `Content-Type` có phải JSON không, body có parse được theo JSON không?

### Yêu cầu HTML tại cùng URI

```bash
curl -i \
  -H 'Accept: text/html' \
  http://localhost:8080/lessons/42
```

Nếu server có hai biểu diễn và thương lượng theo `Accept`, so sánh `Content-Type` và body với ví dụ trước. Nếu server chỉ có JSON, xác định chính sách fallback hoặc `406`.

### Gửi JSON và yêu cầu nhận HTML

```bash
curl -i \
  -X POST \
  -H 'Content-Type: application/json' \
  -H 'Accept: text/html' \
  --data '{"title":"Báo cáo tuần","includeCharts":true}' \
  http://localhost:8080/reports/preview
```

Với `curl --data`, hãy **đặt rõ `Content-Type`** cho payload JSON; nếu không, curl có thể dùng mặc định `application/x-www-form-urlencoded` cho chế độ gửi form data. Đây là một nguồn lỗi `415` phổ biến.

### Cố ý gửi media type không được hỗ trợ

```bash
curl -i \
  -X POST \
  -H 'Content-Type: application/xml' \
  -H 'Accept: application/json' \
  --data '<lesson><title>HTTP</title></lesson>' \
  http://localhost:8080/lessons
```

Nếu endpoint chỉ nhận JSON, quan sát hành vi lỗi `415`; đừng hiểu `Accept: application/json` là bằng chứng request body đã ở dạng JSON.

### Cố ý yêu cầu response XML

```bash
curl -i \
  -H 'Accept: application/xml' \
  http://localhost:8080/lessons/42
```

Nếu server chỉ có JSON/HTML, kiểm tra hợp đồng endpoint xem trả `406` hay chọn biểu diễn mặc định. So sánh cả status, `Content-Type` lẫn body thực tế.

### Bảng ghi nhận khi kiểm thử

| Thay đổi trong request | Điều cần kiểm tra ở server và response |
| --- | --- |
| Đổi `Accept` JSON → HTML | Có chọn đúng biểu diễn, đặt `Content-Type` chính xác không? |
| Đổi `Content-Type` của request JSON → XML | Endpoint có hỗ trợ input XML không; nếu không, xử lý `415` thế nào? |
| Gửi JSON không hợp lệ dù khai báo JSON | Có kiểm tra cú pháp, phản hồi lỗi phù hợp không? |
| Gửi `Accept: application/json;q=0, text/html;q=1` | Có tôn trọng việc từ chối JSON theo chính sách không? |
| Bỏ `Accept` | Server dùng biểu diễn mặc định nào? |
| Gọi qua cache với `Accept` khác nhau | `Vary` có tránh trả nhầm biến thể không? |

## 12. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “`Content-Type` cho biết client muốn nhận định dạng nào.” | `Content-Type` mô tả dữ liệu **đang được gửi**; `Accept` nêu dữ liệu client muốn nhận. |
| “`Accept` chỉ dùng khi gửi request body.” | `GET` không có body vẫn có thể dùng `Accept` để thương lượng response. |
| “`Accept: application/json` thì server bắt buộc trả JSON.” | Server còn tùy biểu diễn có sẵn và chính sách; có thể trả `406` hoặc fallback. |
| “`Content-Type` trong request và response phải giống nhau.” | Input và output là hai biểu diễn độc lập, có thể JSON → HTML. |
| “`Content-Type: application/json` bảo đảm body JSON hợp lệ.” | Header chỉ khai báo định dạng; body vẫn cần kiểm tra/parse. |
| “`q=0` nghĩa là ít ưu tiên nhưng vẫn chấp nhận.” | `q=0` nghĩa là không chấp nhận media range khớp. |
| “Wildcard `*/*` luôn ghi đè media type cụ thể.” | Với `Accept`, độ cụ thể khi khớp có ý nghĩa; ngoại lệ cụ thể `q=0` không được bỏ qua. |
| “`Content-Type` chứa `charset=utf-8` tức là nội dung tiếng Việt.” | Charset nói về mã hóa ký tự; ngôn ngữ có metadata riêng như `Content-Language`. |
| “`Content-Encoding: gzip` đổi media type thành gzip.” | Gzip là content coding; media type vẫn là JSON/HTML sau khi giải mã. |
| “`Content-Type` đủ để cache biết chọn biến thể.” | Nếu server chọn theo `Accept`, cache cần `Vary: Accept` và chính sách cache thích hợp. |
| “Hai media type có đuôi `+json` đều tương đương `application/json`.” | Chúng là các media type khác nhau; không tự đồng nhất khi khớp `Accept`. |

## 13. Bài tập tự kiểm tra

**Câu 1.** Client gửi:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: text/html
```

Server trả `Content-Type: application/json`. Hãy nêu header nào thể hiện **mong muốn của client** và header nào thể hiện **kết quả thực tế**.

**Câu 2.** Một request `POST` có:

```http
Content-Type: application/json
Accept: text/html
```

Điều đó có nghĩa request phải chứa HTML, JSON hay cả hai? Server có thể trả HTML không?

**Câu 3.** Nếu `Accept: application/json;q=0, */*;q=1`, JSON có bị từ chối không? Vì sao?

**Câu 4.** Server chỉ hỗ trợ JSON response; client chỉ chấp nhận XML. Mã `406` liên quan đến hướng dữ liệu nào?

**Câu 5.** Endpoint chỉ hỗ trợ JSON input; client gửi body XML cùng `Content-Type: application/xml` và `Accept: application/json`. Vì sao có thể gặp `415` dù client muốn nhận JSON?

**Câu 6.** Cùng URI có HTML và JSON; response thay đổi theo `Accept`. Vì sao chỉ đặt `Content-Type` đúng chưa giải quyết xong vấn đề cache?

**Câu 7.** Trong response `Content-Type: text/html; charset=utf-8` và `Content-Encoding: gzip`, client cần làm gì để nhận nội dung HTML đọc được?

**Câu 8.** Một response `204 No Content` không có `Content-Type`. Đó có nhất thiết là lỗi không?

### Gợi ý trả lời

1. `Accept: text/html` là mong muốn; `Content-Type: application/json` mô tả dữ liệu server đã gửi. Client cần xử lý sự khác biệt theo hợp đồng.
2. Request body là JSON; client mong muốn response HTML; server có thể trả HTML nếu endpoint hỗ trợ.
3. Có. Mục `application/json;q=0` cụ thể hơn wildcard nên JSON bị loại.
4. Hướng **response**, vì server không có biểu diễn đầu ra phù hợp.
5. `415` liên quan đến **request body XML không được endpoint hỗ trợ**; `Accept` chỉ mô tả mong muốn về response.
6. Cache phải xét giá trị `Accept` của request khi tái sử dụng response; server nên khai báo `Vary: Accept` tương ứng.
7. Giải mã gzip trước, sau đó xử lý dữ liệu theo media type HTML và tham số charset.
8. Không. `204` không có response content; không phải mọi response đều phải có body hoặc `Content-Type`.

## Ghi nhớ

- **`Accept` = “Tôi muốn nhận loại biểu diễn nào?”** Đây là sở thích từ client, có thể chứa nhiều media range, wildcard và trọng số `q`.
- **`Content-Type` = “Biểu diễn tôi đang gửi thuộc định dạng nào?”** Header này dùng được trong request có body và trong response; phải phù hợp với dữ liệu thực tế.
- **Input và output không nhất thiết cùng media type.** Một request `POST` có thể gửi JSON nhưng yêu cầu và nhận HTML.
- **`406` gắn với biểu diễn response khó đáp ứng; `415` gắn với media type hoặc content coding của request không được hỗ trợ.** Khi body đúng loại nhưng sai cú pháp, cần xét lỗi cú pháp riêng.
- **Khi thương lượng theo `Accept`, kiểm tra `Content-Type` và `Vary: Accept`** để client parse đúng và cache không trả nhầm biến thể.

Khi đọc hoặc debug HTTP, hãy lần theo **URI + method → `Content-Type` của request body (nếu có) → `Accept` của client → status + `Content-Type` của response → body thực tế → điều kiện cache**. Cách đọc này giữ đúng ngữ nghĩa giao tiếp client–server ở cả HTTP/1.1, HTTP/2 và HTTP/3.
