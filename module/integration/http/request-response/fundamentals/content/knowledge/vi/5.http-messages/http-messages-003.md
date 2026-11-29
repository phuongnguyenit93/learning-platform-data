# Dạng văn bản của thông điệp HTTP/1.1

Khi dùng trình duyệt, `curl` hoặc một HTTP client để gọi API, ta thường thấy những dòng như `GET /users HTTP/1.1`, `Host: api.example.test` và `HTTP/1.1 200 OK`. Đó là **dạng văn bản của HTTP/1.1 message**: một cách tuần tự hóa request và response thành các dòng có cấu trúc, tiếp theo là phần dữ liệu tùy chọn. Nắm chính xác cấu trúc này giúp đọc log, tìm lỗi URL/method/status, hiểu header/body, cache, redirect, content negotiation và đặc biệt là tránh đọc nhầm **ranh giới thông điệp**.

> **Mục tiêu bài học:** Đọc và viết được một thông điệp HTTP/1.1 dạng text; phân biệt request line, status line, header section và message body; hiểu các byte phân cách `CRLF`, quy tắc xác định độ dài body, `Content-Length`, `Transfer-Encoding: chunked` và các trường hợp **không có body**.

## 1. HTTP/1.1 message có cấu trúc tổng quát ra sao?

Hai dạng thông điệp đều theo bố cục:

```text
START-LINE\r\n
Header-Name: value\r\n
Another-Header: value\r\n
\r\n
[MESSAGE-BODY NẾU CÓ]
```

Trong sơ đồ trên, `\r\n` là **ký hiệu hiển thị cho hai byte**: carriage return (`CR`, giá trị `0x0D`) và line feed (`LF`, giá trị `0x0A`). Chúng **không phải** bốn ký tự được gửi lần lượt là dấu gạch chéo ngược, `r`, dấu gạch chéo ngược, `n`. Phần `[MESSAGE-BODY NẾU CÓ]` là ký hiệu mô tả, **không phải** cú pháp HTTP thật.

Ngữ pháp khái quát (rút gọn từ RFC 9112, dùng để giải thích cấu trúc):

```abnf
HTTP-message = start-line CRLF
               *( field-line CRLF )
               CRLF
               [ message-body ]

start-line   = request-line / status-line
request-line = method SP request-target SP HTTP-version
status-line  = HTTP-version SP status-code SP [ reason-phrase ]
field-line   = field-name ":" OWS field-value OWS
```

Ở đây:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Start-line** | Dòng đầu tiên, chứa thông tin điều khiển | `GET /orders HTTP/1.1` hoặc `HTTP/1.1 201 Created` |
| **Field lines** | Từng dòng trường HTTP; có thể có 0 hoặc nhiều dòng | `Content-Type: application/json` |
| **Empty line** | Một dòng `CRLF` sau dòng field cuối cùng, kết thúc **header section** | Trong luồng byte thường thấy `\r\n\r\n` sau field cuối |
| **Message body** | Dãy byte tùy chọn sau header section | JSON, HTML, ảnh, file hoặc dữ liệu khác |
| `SP` | Đúng **một dấu cách** theo cú pháp start-line | Byte `0x20` |
| `OWS` | Khoảng trắng tùy chọn ở vị trí cú pháp cho phép | Dấu cách hoặc tab ngang quanh giá trị field |

**Điều quan trọng:** Chỉ **start-line** và **header section** được biểu diễn thành các dòng text theo cú pháp HTTP/1.1. **Body là dãy byte**: nó có thể là văn bản, dữ liệu nén hoặc dữ liệu nhị phân; không nhất thiết có dòng, không nhất thiết hiển thị được thành chữ.

```mermaid
flowchart TD
    A["Bắt đầu HTTP/1.1 message"] --> B["Đọc start-line tới CRLF"]
    B --> C["Đọc từng field line tới CRLF"]
    C --> D{"Gặp dòng rỗng CRLF?"}
    D -->|Chưa| C
    D -->|Rồi| E["Xác định có body không và cách phân định"]
    E --> F["Đọc đúng số byte/chunks hoặc theo quy tắc đóng kết nối"]
    F --> G["Hoàn tất thông điệp"]
```

## 2. Request line: dòng đầu của yêu cầu

Một request line trong HTTP/1.1 có dạng:

```text
METHOD SP REQUEST-TARGET SP HTTP-VERSION CRLF
```

Ví dụ:

```http
GET /products/7?lang=vi HTTP/1.1
Host: shop.example.test
Accept: application/json

```

Phân tích dòng `GET /products/7?lang=vi HTTP/1.1`:

1. **`GET` (method)**: yêu cầu lấy biểu diễn của tài nguyên. Method có phân biệt chữ hoa/chữ thường ở cấp cú pháp; dùng đúng token được chuẩn định nghĩa như `GET`, `POST`, `HEAD`.
2. **`/products/7?lang=vi` (request target)**: tài nguyên đích mà request nhắm tới. `/products/7` là path; `lang=vi` sau dấu `?` là query.
3. **`HTTP/1.1` (HTTP version)**: phiên bản được ghi rõ trên request line, không phải header field.

HTTP/1.1 dùng bốn dạng request target chính:

| Dạng | Ví dụ request line | Khi thường dùng |
| --- | --- | --- |
| **origin-form** | `GET /docs?page=2 HTTP/1.1` | Request thông thường tới origin server |
| **absolute-form** | `GET http://www.example.test/docs HTTP/1.1` | Request qua forward proxy |
| **authority-form** | `CONNECT example.test:443 HTTP/1.1` | Thiết lập tunnel bằng `CONNECT` |
| **asterisk-form** | `OPTIONS * HTTP/1.1` | Hỏi tùy chọn áp dụng cho server nói chung |

Không phải lúc nào request line cũng chứa **toàn bộ URL**. Với origin-form, để xác định URI đích còn phải xét scheme và authority, thường được cung cấp qua ngữ cảnh kết nối cùng trường `Host`.

### Vì sao `Host` rất quan trọng?

```http
GET /health HTTP/1.1
Host: api.example.test

```

Trong một máy chủ phục vụ nhiều tên miền, cùng đường dẫn `/health` có thể trỏ đến các ứng dụng khác nhau tùy hostname. Theo HTTP/1.1, client **phải gửi trường `Host` trong mỗi request** và trường này phải đáp ứng quy tắc cú pháp/nhất quán. Server phải từ chối request HTTP/1.1 thiếu `Host`, có nhiều `Host` hoặc `Host` không hợp lệ bằng `400 Bad Request`.

> **Dễ nhầm:** `Host` là header field; `GET` và request target là phần **control data** trong request line. Việc tự thêm `Method: POST` vào header không làm một request `GET` trở thành `POST`.

## 3. Status line: dòng đầu của phản hồi

HTTP/1.1 response mở đầu bằng:

```text
HTTP-VERSION SP STATUS-CODE SP [REASON-PHRASE] CRLF
```

Ví dụ:

```http
HTTP/1.1 201 Created
Location: /orders/42
Content-Type: application/json
Content-Length: 19

{"id":42,"ok":true}
```

- **`HTTP/1.1`**: phiên bản trong status line.
- **`201`**: status code ba chữ số, cho biết kết quả xử lý theo ngữ nghĩa chuẩn.
- **`Created`**: reason phrase giúp người đọc; client phải dựa vào **status code**, không dùng chuỗi reason phrase để quyết định thành công/thất bại.
- **`Location`**, `Content-Type` và `Content-Length` là response fields, nằm **sau** status line.
- **`{"id":42,"ok":true}`** là 19 byte ASCII của response content trong ví dụ.

Status line **không chứa method hoặc request target** của request trước đó. Ở tầng giao thức, response được liên hệ với request tương ứng theo quy tắc kết nối/luồng; công cụ quan sát có thể trình bày thêm request URL để giúp debug, nhưng URL đó không phải thành phần của status line.

| Họ status | Cách đọc | Ví dụ |
| --- | --- | --- |
| `1xx` | Thông tin tạm thời; còn chờ response cuối cùng | `100 Continue`, `103 Early Hints` |
| `2xx` | Thành công | `200 OK`, `201 Created`, `204 No Content` |
| `3xx` | Điều hướng/điều kiện cache | `301 Moved Permanently`, `304 Not Modified` |
| `4xx` | Vấn đề liên quan yêu cầu từ client | `400 Bad Request`, `404 Not Found` |
| `5xx` | Server hoặc thành phần server không hoàn thành yêu cầu | `500 Internal Server Error`, `502 Bad Gateway` |

Có thể có **response 1xx trước final response**, nên khi đọc một stream trao đổi HTTP/1.1 cần phân biệt response tạm thời với response cuối cùng.

## 4. Header section: từng trường dưới dạng dòng văn bản

Sau start-line là **0 hoặc nhiều field line**, mỗi dòng có dạng:

```text
Field-Name: field value\r\n
```

Ví dụ header section:

```http
Host: api.example.test
Accept: application/json
Accept-Language: vi, en;q=0.8
Content-Type: application/json; charset=utf-8
Cache-Control: no-cache
```

Một vài quy tắc cú pháp quan trọng:

- **Tên field** là token hợp lệ, đứng **ngay trước dấu hai chấm** `:`; không chèn dấu cách giữa tên field và dấu hai chấm.
- Tên field **không phân biệt chữ hoa/chữ thường** theo ngữ nghĩa HTTP: `content-type` và `Content-Type` cùng một tên field.
- Giá trị field chịu quy tắc của **từng field**. `Accept` có thể chứa danh sách media type; `Content-Length` đòi giá trị độ dài hợp lệ; `ETag` có cú pháp riêng. Không tự coi mọi dấu phẩy là cách ngăn cùng loại giá trị.
- Dấu cách và tab quanh giá trị được xử lý theo quy tắc **OWS**. Không tùy ý đặt khoảng trắng trong phần tên hoặc trước dấu `:`.
- **Không được tạo field bằng cách xuống dòng rồi thụt đầu dòng** (*obs-fold*). Cách gấp dòng header kiểu cũ đã lỗi thời; parser hiện đại cần xử lý an toàn và không coi đó là cách gửi chuẩn.
- Các field trùng tên không thể luôn gộp đơn giản; riêng các trường kiểu `Set-Cookie` có ngoại lệ về khả năng kết hợp nhiều dòng.

### Header field mô tả gì?

| Field | Thường ở request/response | Ý nghĩa |
| --- | --- | --- |
| `Host` | Request | Authority mà HTTP/1.1 client nhắm đến |
| `Accept` | Request | Media type client muốn nhận trong response |
| `Accept-Encoding` | Request | Content coding mà client chấp nhận, chẳng hạn `gzip` |
| `Content-Type` | Cả hai | Media type của representation data tương ứng |
| `Content-Encoding` | Cả hai | Cách mã hóa representation data, khác với chunked framing |
| `Content-Length` | Cả hai, tùy trường hợp | Độ dài theo byte khi được phép và áp dụng đúng ngữ nghĩa/framing |
| `Transfer-Encoding` | HTTP/1.1, tùy trường hợp | Transfer coding dùng để xác định cách biểu diễn/framing message body |
| `Cache-Control` | Cả hai | Chỉ dẫn cache áp dụng theo ngữ nghĩa từng thông điệp |
| `If-None-Match` | Request | Điều kiện dựa trên ETag, thường dùng cho cache validation |
| `ETag` | Response | Entity tag của biểu diễn được chọn |
| `Location` | Response | URI đích, ví dụ tài nguyên mới tạo hoặc redirect tùy status |
| `Connection` | HTTP/1.1, cả hai | Thông tin điều khiển kết nối ở **chặng truyền hiện tại** |

**Nhớ phân biệt:** `Accept: application/json` thể hiện **mong muốn đối với response**, trong khi `Content-Type: application/json` mô tả kiểu dữ liệu liên quan đến **message hiện tại** (request hoặc response). Không thể suy ra body JSON đúng cú pháp chỉ từ `Content-Type`.

## 5. Dòng trống kết thúc header section, nhưng chưa chắc kết thúc message

Đây là phần thường gây lỗi khi tự viết HTTP parser:

```text
GET /hello HTTP/1.1\r\n
Host: example.test\r\n
Accept: text/plain\r\n
\r\n
```

Ở request trên:

- Mỗi dòng kết thúc bằng `CRLF`.
- Sau `Accept: text/plain` là `CRLF` kết thúc dòng field, rồi một `CRLF` nữa là **dòng rỗng** kết thúc header section.
- Vì đây là request HTTP/1.1 không có field framing và không có body, thông điệp kết thúc ở dòng rỗng.

Ngược lại:

```text
POST /notes HTTP/1.1\r\n
Host: api.example.test\r\n
Content-Type: text/plain\r\n
Content-Length: 12\r\n
\r\n
hello\r\nworld
```

Ở ví dụ thứ hai, body thực tế gồm `hello` (5 byte ASCII), `\r\n` (2 byte) và `world` (5 byte) — tổng cộng **12 byte**, nên `Content-Length: 12` là đúng. Ví dụ này minh họa chính điểm cần kiểm: **phải tính theo byte**, kể cả ký tự xuống dòng thực sự nằm trong body.

> **Nguyên tắc phân định:** Dòng trống đầu tiên sau start-line/header chỉ cho biết **body bắt đầu ở đâu**. Không được tìm một dòng trống thứ hai để kết luận **body kết thúc ở đâu**. Body có thể chứa bất kỳ byte nào, kể cả chuỗi `\r\n\r\n`.

## 6. Message body kết thúc ở đâu? Quy tắc framing của HTTP/1.1

Người đọc có thể tưởng thông điệp chỉ cần chia thành “header rồi body”, nhưng HTTP/1.1 còn phải xác định **đúng ranh giới byte**. Điều này quan trọng khi dùng kết nối duy trì để truyền nhiều request/response liên tiếp.

### 6.1. Thứ tự nhận diện cần nhớ

| Trường hợp | Cách biết body kết thúc |
| --- | --- |
| Response cho `HEAD`; response có status `1xx`, `204`, `304` | **Không có message body**; message kết thúc tại dòng rỗng sau header |
| Response `2xx` cho `CONNECT` thành công | Hết phần header là chuyển thành **tunnel**; byte sau đó không còn là HTTP response body thông thường |
| Có `Transfer-Encoding` với transfer coding cuối là `chunked` | Đọc các chunk cho đến chunk có size `0`, rồi trailer section và dòng rỗng kết thúc |
| Không có `Transfer-Encoding`, có `Content-Length` hợp lệ và được phép | Đọc **đúng số byte** đã khai báo |
| Request không có `Transfer-Encoding` và không có `Content-Length` | **Độ dài body bằng 0** |
| Response có thể có body nhưng không có `Transfer-Encoding` hay `Content-Length` | Body **kéo dài tới khi kết nối đóng**; khó phân biệt đóng bình thường với bị ngắt sớm |

Ngoài bảng tóm tắt còn có các tình huống thông điệp sai hoặc mâu thuẫn, như giá trị `Content-Length` không hợp lệ hoặc `Transfer-Encoding` không kết thúc bằng `chunked`. Phải áp dụng chính xác RFC 9112, không tự đặt quy tắc tùy tiện. Đặc biệt, request không thể dựa vào đóng kết nối để kết thúc body theo cách một số response có thể làm.

### 6.2. Body có `Content-Length`

Request:

```http
POST /orders HTTP/1.1
Host: api.example.test
Accept: application/json
Content-Type: application/json
Content-Length: 20

{"sku":"K1","qty":2}
```

Response:

```http
HTTP/1.1 201 Created
Location: /orders/42
Content-Type: application/json
Content-Length: 19

{"id":42,"ok":true}
```

Trong hai ví dụ, JSON request có **20 byte ASCII** và JSON response có **19 byte ASCII**. Dòng xuống hàng do trình hiển thị Markdown chèn sau JSON **không tính là dữ liệu body**. Nếu thực sự gửi thêm ký tự xuống dòng trong body, phải tính cả byte của nó.

Với văn bản Unicode, **số byte có thể khác số ký tự**. Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 9

Xin chào
```

Chuỗi `Xin chào` gồm **8 ký tự** hiển thị nhưng có **9 byte UTF-8** vì `à` được mã hóa thành hai byte. `Content-Length` không phải số ký tự nhìn thấy trên màn hình.

### 6.3. Body dùng `Transfer-Encoding: chunked`

Trong HTTP/1.1, server có thể gửi body theo các chunk mà không cần biết tổng độ dài từ đầu:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

4
Wiki
5
pedia
0

```

Cấu trúc chunked thực tế dùng `CRLF` ở các điểm phân cách:

```text
4\r\n
Wiki\r\n
5\r\n
pedia\r\n
0\r\n
\r\n
```

- `4` và `5` là **kích thước chunk theo hệ thập lục phân** (trong ví dụ cũng trùng với số thập phân).
- Mỗi chunk có dòng kích thước, sau đó đúng số byte dữ liệu, rồi `CRLF`.
- Chunk kích thước `0` đánh dấu hết dãy chunk, theo sau có thể là **trailer section**, rồi dòng rỗng kết thúc.
- Sau khi giải chunk framing, **content ứng dụng** là `Wikipedia` (9 byte ASCII). Các dòng kích thước chunk **không thuộc content**.

Ví dụ có một trường trailer minh họa (`X-Checksum` là tên ví dụ, **không phải chuẩn kiểm tra checksum**):

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked
Trailer: X-Checksum

4
Wiki
0
X-Checksum: demo

```

Ở đây, `Trailer: X-Checksum` là **header field thông báo dự kiến có trailer**; `X-Checksum: demo` xuất hiện **sau chunk 0**, trong trailer section. Vì header/trailer còn có các quy tắc giới hạn riêng, không nên đặt thông tin cần xử lý trước khi nhận body (ví dụ quyết định định tuyến hoặc xác thực) trong trailer.

**Không gửi `Content-Length` cùng `Transfer-Encoding` trong một HTTP/1.1 message.** Các bên trung gian hiểu khác nhau về ranh giới message có thể gây lỗi parser và request smuggling. Bên nhận phải tuân thủ chính xác các quy tắc framing và xử lý an toàn thông điệp mâu thuẫn hoặc không hợp lệ.

### 6.4. Response phân định bằng đóng kết nối

Nếu một response có quyền mang body nhưng không có `Content-Length` hay `Transfer-Encoding`, kết thúc kết nối có thể xác định điểm kết thúc body:

```http
HTTP/1.1 200 OK
Connection: close
Content-Type: text/plain

done
```

Ở đây server gửi các byte của `done` rồi **đóng kết nối**, nên client biết body đã hết. Đây là cách phân định dễ gây mơ hồ khi kết nối bị cắt vì lỗi mạng, do khó phân biệt response hoàn chỉnh với response dở dang. Vì thế khi có thể, ứng dụng thường ưu tiên framing rõ ràng bằng `Content-Length` hoặc chunked.

### 6.5. Những response tuyệt đối không được đọc body

Ví dụ response cho `HEAD`:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 4096

```

Với request `HEAD`, response **không có body**. Giá trị `Content-Length: 4096` có thể mô tả số byte body của response `GET` tương ứng, khi server biết và giá trị hợp lệ. Client không được cố đọc 4.096 byte tiếp theo như content của `HEAD`.

Ví dụ `204`:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

Response `204` **không chứa body**; server không được gửi `Content-Length` trong response `204`. Response `304 Not Modified` cũng không có body, dù có thể mang metadata như `ETag` và `Cache-Control` phục vụ cache.

## 7. Đọc một giao dịch HTTP/1.1 từ byte tới ý nghĩa

Giả sử ứng dụng gửi request đăng ký đơn hàng. **Hai khối sau là hai thông điệp riêng biệt**, không phải một khối request nối thẳng thành response trong cùng một chiều truyền.

**Client → Server:**

```http
POST /orders HTTP/1.1
Host: api.example.test
Accept: application/json
Content-Type: application/json
Content-Length: 20

{"sku":"K1","qty":2}
```

**Server → Client:**

```http
HTTP/1.1 201 Created
Location: /orders/42
Content-Type: application/json
Content-Length: 19

{"id":42,"ok":true}
```

| Giai đoạn đọc | Request | Response |
| --- | --- | --- |
| Dòng đầu | `POST` đến `/orders`, HTTP/1.1 | `201 Created`: tạo tài nguyên thành công |
| Các field | `Host` xác định authority; `Accept` muốn nhận JSON; `Content-Type` mô tả JSON gửi lên | `Location` chỉ tài nguyên mới; `Content-Type` mô tả JSON trả về |
| Dòng trống | Phân tách header với dữ liệu `POST` | Phân tách header với kết quả |
| Body | JSON đầu vào cho xử lý nghiệp vụ | JSON mô tả kết quả |
| Ranh giới | Đọc đúng **20 byte** | Đọc đúng **19 byte** |

Khi server trả `415 Unsupported Media Type`, cần kiểm tra `Content-Type` và body của **request**. Khi client báo không parse được JSON, cần kiểm tra `Content-Type`, byte thực tế và framing của **response**. Khi endpoint không đúng, hãy xem `POST /orders HTTP/1.1` và `Host` thay vì chỉ tìm trong response body.

### 7.1. Cache: `304` không có response body

Request có điều kiện:

```http
GET /catalog HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v2"

```

Response:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v2"
Cache-Control: max-age=120

```

Status `304` nằm trong status line. `ETag` và `Cache-Control` là metadata giúp cache xác thực lại bản đã lưu; server **không truyền representation body** trong response này. Trình đọc HTTP không nên chờ JSON sau dòng trống.

### 7.2. Redirect: status và `Location` có vai trò khác nhau

```http
HTTP/1.1 302 Found
Location: /login
Content-Length: 0

```

`302` là status điều hướng; `Location` cung cấp đích để client **có thể gửi request mới**. `Location` không phải request line mới. Ở HTTP, các status `303`, `307` và `308` có quy tắc khác nhau về method cần dùng ở request tiếp theo; không áp dụng một cách thay method cho mọi loại redirect.

### 7.3. Content negotiation: yêu cầu mong muốn, response cho biết thực tế

```http
GET /manual HTTP/1.1
Host: docs.example.test
Accept: application/json
Accept-Language: vi

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept-Language
Content-Length: 17

{"title":"Guide"}
```

Request `Accept`/`Accept-Language` nêu ưu tiên của client; response `Content-Type`/`Content-Language` nêu biểu diễn được gửi và `Vary` cho cache biết tiêu chí chọn biến thể. JSON `{"title":"Guide"}` gồm **17 byte ASCII**. Đây là ví dụ cho thấy các field có thể ảnh hưởng ý nghĩa giao tiếp, nhưng vẫn phải tôn trọng cấu trúc dòng và framing.

## 8. Kết nối và phiên bản: vì sao nhìn thấy text chưa phải toàn bộ câu chuyện?

HTTP/1.1 mặc định hỗ trợ **kết nối duy trì (persistent connection)**, cho phép nhiều giao dịch tuần tự trên một kết nối nếu cả hai phía không có chỉ thị/nguyên nhân đóng kết nối. Vì vậy, parser phải biết chính xác body của message hiện tại kết thúc ở đâu để không “nuốt” byte thuộc message tiếp theo.

- **HTTP/1.1 qua TCP:** các byte HTTP/1.1 đi qua luồng TCP. TCP không bảo toàn ranh giới theo từng lệnh `send`; một HTTP message có thể đi qua nhiều lần đọc, hoặc một lần đọc có thể chứa byte của nhiều message. **Không** coi mỗi lần nhận dữ liệu từ socket là một HTTP message.
- **HTTPS:** cùng cú pháp HTTP/1.1 có thể được bảo vệ bằng TLS. Khi bắt gói mạng mà không có giải mã phù hợp, ta thấy dữ liệu TLS mã hóa, không nhìn thấy trực tiếp các dòng `GET` hay `HTTP/1.1 200 OK`.
- **HTTP/2 và HTTP/3:** vẫn dùng ngữ nghĩa method, target, status, header và content, nhưng **không truyền start-line/field-line dưới dạng text HTTP/1.1**. HTTP/2 dùng frame và HPACK; HTTP/3 chạy trên QUIC, dùng frame và QPACK. Công cụ DevTools thường dựng lại giao diện text dễ đọc, không phải bản sao byte nguyên thủy của các phiên bản ấy.
- **Proxy và gateway:** một proxy có thể nhận và chuyển tiếp yêu cầu, thay đổi các trường dành riêng cho từng chặng kết nối, hoặc chuyển đổi phiên bản HTTP. Log ở hai chặng có thể khác nhau về chi tiết serialization dù request có cùng mục đích.

Trong HTTP/1.1 pipelining (nếu sử dụng), client có thể phát nhiều request mà chưa nhận response trước đó; các final response phải được gửi theo **thứ tự request tương ứng**. Vì thế phân định sai độ dài response sẽ làm client ghép nhầm response với request kế tiếp.

## 9. Thực hành quan sát thông điệp HTTP/1.1

Với `curl`, có thể yêu cầu dùng HTTP/1.1 và xem các dòng request/response ở mức công cụ:

```bash
curl --http1.1 -v -i https://example.org/
```

Trên PowerShell, dùng `curl.exe` để tránh nhầm với alias `curl` của một số phiên bản PowerShell:

```powershell
curl.exe --http1.1 -v -i https://example.org/
```

- `--http1.1`: yêu cầu sử dụng HTTP/1.1.
- `-v`: hiển thị thông tin trao đổi request/response và kết nối ở dạng log dễ đọc; có thể lẫn thông tin TLS/proxy.
- `-i`: kèm response headers trong đầu ra.
- Với HTTPS, những dòng hiện ra là **phần đã được công cụ giải mã/diễn giải**; không phải byte HTTP chưa mã hóa mà người quan sát độc lập có thể đọc trên đường truyền.

Khi cần xem giao thức raw, trước hết phải xác định đang xem **HTTP/1.1 text thực** hay bản trình bày do DevTools/proxy tạo ra. Không dán công khai log chứa `Authorization`, cookie hoặc dữ liệu cá nhân.

### Checklist khi tự đọc một HTTP/1.1 message

1. **Tìm start-line:** nếu mở đầu bằng method và target, đó là request; nếu mở đầu bằng `HTTP/1.1` cùng status code, đó là response.
2. **Kiểm tra phân cách:** mỗi dòng dùng `CRLF`; có dòng trống kết thúc header section.
3. **Đọc các field:** có `Host` hợp lệ ở request không? Field nào mô tả content, cache, redirect hoặc framing?
4. **Xác định body có được phép tồn tại không:** xét method của request và status của response, nhất là `HEAD`, `1xx`, `204`, `304`, `CONNECT`.
5. **Xác định ranh giới body đúng chuẩn:** `Transfer-Encoding`/chunked, `Content-Length` hoặc quy tắc close-delimited; không đếm ký tự thay byte.
6. **Giải các lớp mã hóa trước khi parse ứng dụng:** bỏ chunk framing, giải `Content-Encoding` nếu có, rồi dùng `Content-Type` để phân tích JSON/text/file.
7. **Đối chiếu request với response:** method/target từ request, status/metadata từ response; tìm lỗi cache, redirect, negotiation và transport ở đúng tầng.

## 10. Tự kiểm tra kiến thức

**Câu 1.** Trong đoạn sau, đâu là start-line, đâu là header và khi nào body bắt đầu?

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 2

OK
```

**Đáp án:** `HTTP/1.1 200 OK` là **status line**; hai dòng `Content-Type` và `Content-Length` là **header fields**; body bắt đầu sau dòng rỗng và gồm đúng hai byte `OK`.

**Câu 2.** Một request `POST` có `Content-Length: 5` nhưng body thực tế gửi byte `hello` rồi thêm `!`. Byte `!` thuộc body của request đó không?

**Đáp án:** Không, theo framing `Content-Length: 5` chỉ xác định **5 byte** `hello` là body. Byte `!` thừa có thể khiến luồng kế tiếp bị phân tích sai hoặc thông điệp bị từ chối. Không được tự tăng độ dài theo số byte nhận thêm.

**Câu 3.** Có thể tìm `\r\n\r\n` lần thứ hai để biết body JSON kết thúc không?

**Đáp án:** Không. `\r\n\r\n` xác định điểm kết thúc **header section**; body là chuỗi byte và có thể chứa chính chuỗi phân cách ấy. Độ dài body phải được xác định theo quy tắc framing.

**Câu 4.** `HEAD /report HTTP/1.1` nhận `HTTP/1.1 200 OK` và `Content-Length: 400`. Client phải đọc bao nhiêu byte response body?

**Đáp án:** **0 byte** vì response cho request `HEAD` không có body. Field độ dài có thể mô tả nội dung của `GET` tương ứng.

**Câu 5.** Vì sao không dùng `Transfer-Encoding: chunked` cùng `Content-Length`?

**Đáp án:** Chúng tạo hai tín hiệu framing có thể mâu thuẫn. Nếu proxy/server diễn giải khác nhau, chúng có thể phân định sai message boundary và dẫn đến lỗi nghiêm trọng như request smuggling.

**Câu 6.** Trong HTTP/2, tìm dòng text `GET /products HTTP/1.1` trong frame có đúng cách không?

**Đáp án:** Không. HTTP/2 mã hóa method và target bằng pseudo-header fields như `:method` và `:path` trong HEADERS frame; cú pháp request line là đặc thù HTTP/1.1.

## Ghi nhớ

**Dạng văn bản HTTP/1.1 = start-line + các dòng header + dòng rỗng + message body nếu có.** Request line mang method, target và phiên bản; status line mang phiên bản, status code và reason phrase. `CRLF` là ký hiệu phân tách ở cấp byte, còn ranh giới body phải dựa vào quy tắc HTTP/1.1, **không dựa vào việc nhìn thấy dòng trống hay nội dung có vẻ “đã hết”**. Nắm chắc các quy tắc này là cơ sở để đọc đúng request–response, cache, redirect, content negotiation và chẩn đoán lỗi truyền tải.

### Tài liệu chuẩn để tra cứu

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): ý nghĩa method, status, field và content.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): cú pháp message, request/status line, CRLF, framing, `Content-Length`, chunked và trailer.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): cách biểu diễn HTTP messages qua frames/pseudo-header.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP messages trên QUIC.
