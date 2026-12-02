# Cấu trúc response với status code, header và body

## 1. Vì sao phải hiểu cấu trúc HTTP response?

Trong một API tích hợp, client gửi request để yêu cầu đọc hoặc thay đổi tài nguyên. Server (hoặc một thành phần trung gian như API gateway) gửi **HTTP response** để cho biết kết quả xử lý ở cấp giao thức, cung cấp metadata và, khi phù hợp, mang dữ liệu hoặc thông tin lỗi.

Ví dụ, ứng dụng bán hàng gọi:

```http
GET /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
Accept: application/json
Authorization: Bearer <access-token>
```

Server có thể phản hồi:

```http
HTTP/1.1 200 OK
Date: Fri, 27 Nov 2026 09:30:00 GMT
Content-Type: application/json
Cache-Control: private, max-age=30
ETag: "order-1042-v7"
X-Request-ID: req-8fa2

{
  "id": "ORD-1042",
  "status": "paid",
  "total": 125000,
  "currency": "VND"
}
```

Phân tách response minh họa:

```text
HTTP/1.1 200 OK                  <- status line (HTTP/1.1)
Content-Type: application/json  <- header
ETag: "order-1042-v7"           <- header
X-Request-ID: req-8fa2          <- header
                                  <- dòng trống kết thúc header section
{"id":"ORD-1042", ...}         <- body (nội dung)
```

Ba thành phần cốt lõi thường được dạy là **status code, headers và body**. Status code phân loại kết quả giao tiếp; header diễn đạt thông tin đi kèm response/nội dung; body chứa biểu diễn tài nguyên hoặc chi tiết lỗi **nếu loại response đó cho phép và thực sự có nội dung**.

Đây là nền tảng của `INTEGRATION_API_FUNDAMENTALS`: một API là **hợp đồng giao tiếp giữa các hệ thống**. Client không chỉ cần biết JSON nào được trả; client còn phải biết khi nào nhận `200`, `201`, `404`, `429`, cách diễn giải header và cách xử lý response không có body. Những lựa chọn này ảnh hưởng đến bảo mật, độ tin cậy, hiệu năng và khả năng tương thích.

## 2. Response trên HTTP/1.1 và HTTP/2/3 khác nhau thế nào?

### 2.1. HTTP/1.1: status line, header section, dòng trống và body

Cấu trúc thông điệp HTTP/1.1 thường được minh họa:

```text
HTTP-version SP status-code SP [reason-phrase] CRLF
field-name: field-value CRLF
field-name: field-value CRLF
...
CRLF
[message body nếu được phép]
```

Trong ví dụ `HTTP/1.1 200 OK`:

- `HTTP/1.1` là phiên bản giao thức trên kết nối.
- `200` là **status code** gồm ba chữ số.
- `OK` là **reason phrase** phục vụ người đọc; không được dùng nó làm khóa xử lý máy vì reason phrase có thể khác hoặc rỗng.
- Header section gồm các trường `Tên: giá trị`; dòng trống kết thúc header section.
- Body, khi có, nằm sau header section; cách xác định ranh giới body phụ thuộc quy tắc framing HTTP.

Tên field HTTP **không phân biệt chữ hoa/chữ thường** về mặt ngữ nghĩa (`content-type` tương đương `Content-Type`). Giá trị mỗi field có ngữ nghĩa riêng; không tự giả định giá trị cũng không phân biệt hoa/thường. Một HTTP client nên dùng parser chuẩn, không tự tách response raw bằng cách tìm chuỗi `\r\n\r\n` rồi xử lý thủ công mọi trường hợp.

### 2.2. HTTP/2 và HTTP/3: không có status line dạng text

HTTP/2 và HTTP/3 vẫn duy trì ngữ nghĩa status, headers và nội dung. Tuy nhiên, chúng truyền HTTP bằng **frame/stream và định dạng mã hóa header** thay vì status line văn bản của HTTP/1.1. Ví dụ ý nghĩa của các trường:

```text
:status: 200
content-type: application/json
etag: "order-1042-v7"

[DATA chứa representation nếu có]
```

`:status` là **pseudo-header field** mang mã trạng thái, không phải header ứng dụng thông thường. Tên field trong HTTP/2 và HTTP/3 được biểu diễn bằng chữ thường theo quy tắc giao thức. HTTP/2 thường chạy trên TLS/TCP; HTTP/3 dùng QUIC trên UDP với TLS được tích hợp trong QUIC.

**Bài học thiết kế API:** contract không nên phụ thuộc vào reason phrase `OK` hay vào việc response được truyền thành bao nhiêu frame/gói. Client cần dựa vào **status code, header fields và representation** theo các quy tắc HTTP.

## 3. Status code: phản hồi cấp giao thức nói điều gì?

Status code HTTP là số ba chữ số. Chữ số đầu xác định **nhóm trạng thái**; các mã cụ thể có ngữ nghĩa được định nghĩa trong HTTP hoặc đặc tả liên quan.

| Nhóm | Ý nghĩa khái quát | Mã ví dụ | Cách client nên suy nghĩ |
| --- | --- | --- | --- |
| **1xx – Informational** | Thông tin trung gian; còn có thể có final response. | `100 Continue`, `103 Early Hints` | Đừng coi là kết quả cuối của request. |
| **2xx – Successful** | Request được nhận, hiểu và xử lý thành công theo ngữ nghĩa của mã. | `200`, `201`, `202`, `204`, `206` | Đọc mã cụ thể: có trả nội dung, có tạo tài nguyên, hay chỉ chấp nhận xử lý? |
| **3xx – Redirection** | Cần xem hành động bổ sung hoặc dùng bản lưu phù hợp. | `301`, `302`, `303`, `304`, `307`, `308` | Không phải mọi 3xx đều là đi tới URL khác; `304` liên quan cache. |
| **4xx – Client Error** | Request không thể được thực hiện theo điều kiện hiện tại, thường liên quan phía gọi. | `400`, `401`, `403`, `404`, `409`, `422`, `429` | Phân biệt input, xác thực, quyền, xung đột và giới hạn tốc độ. |
| **5xx – Server Error** | Thành phần HTTP không thể hoàn tất yêu cầu theo điều kiện máy chủ/upstream. | `500`, `502`, `503`, `504` | Xem khả năng phục hồi, retry và việc request đã gây side effect chưa. |

Không được kết luận tất cả `2xx` có cùng hành vi hoặc mọi `4xx` đều có thể sửa bằng việc thay body. Ví dụ `429` có thể cần giảm tốc độ, còn `403` thường cần điều chỉnh quyền. Một HTTP status có thể do **gateway, proxy, cache hoặc ứng dụng** tạo ra; luôn phân biệt nơi phát response khi chẩn đoán.

### 3.1. Các mã thành công thường gặp

| Status | Ngữ nghĩa quan trọng | Ví dụ hợp đồng API |
| --- | --- | --- |
| `200 OK` | Request thành công; với GET thường chứa representation tài nguyên. | `GET /orders/ORD-1042` trả JSON đơn hàng. |
| `201 Created` | Request thành công và tạo một hoặc nhiều tài nguyên mới. | `POST /orders` tạo đơn; `Location` có thể chỉ URI tài nguyên chính được tạo. |
| `202 Accepted` | Request đã được nhận để xử lý nhưng **chưa hoàn tất** và có thể sau cùng không được thực hiện. | `POST /report-jobs` trả ID để kiểm tra tiến độ. |
| `204 No Content` | Request thành công và **không có content** trong response. | `DELETE /orders/ORD-1042` thành công, không trả JSON. |
| `206 Partial Content` | Chuyển một phần representation theo range request hợp lệ. | Download tệp với `Range` và `Content-Range`. |

Lựa chọn giữa `200`, `201`, `202` và `204` phải bám vào **kết quả thực** của thao tác. Ví dụ `202` không nên được client hiểu là “đã xuất báo cáo xong”; `204` không có body để parse.

### 3.2. Mã chuyển hướng và liên hệ với cache

| Status | Điều cần biết |
| --- | --- |
| `301 Moved Permanently` | Đích đã đổi lâu dài; cần cân nhắc cache và khả năng client đổi method theo lịch sử triển khai. |
| `302 Found` | Chuyển hướng tạm thời; hành vi đổi method của một số client khi redirect lịch sử có thể khác kỳ vọng. |
| `303 See Other` | Hướng client dùng một request lấy tài nguyên khác, thường là GET, để xem kết quả. |
| `307 Temporary Redirect` | Chuyển hướng tạm nhưng **giữ nguyên method** khi tự động thực hiện redirect. |
| `308 Permanent Redirect` | Chuyển hướng lâu dài và **giữ nguyên method**. |
| `304 Not Modified` | Xác nhận có thể dùng representation đã cache cho conditional request; **không có response body**. |

Với API có `Authorization` hoặc `POST` chứa dữ liệu nhạy cảm, không tự động theo mọi redirect tới host lạ: cần chính sách kiểm tra scheme, authority, chuyển tiếp header xác thực và ngữ nghĩa method của HTTP client.

### 3.3. Các mã lỗi thường dùng trong tích hợp

| Status | Ý nghĩa và gợi ý xử lý |
| --- | --- |
| `400 Bad Request` | Request có vấn đề về cú pháp hoặc điều kiện mà server không xử lý; công bố thông tin đủ để client sửa. |
| `401 Unauthorized` | Request thiếu thông tin xác thực hợp lệ; server thường đưa ra `WWW-Authenticate` challenge theo HTTP. |
| `403 Forbidden` | Server hiểu request nhưng từ chối thực hiện; không mặc định gọi lại cùng credential sẽ thành công. |
| `404 Not Found` | Không tìm thấy hoặc không muốn tiết lộ sự tồn tại tài nguyên. |
| `405 Method Not Allowed` | Method không được phép cho tài nguyên; response **phải có** `Allow` liệt kê method được hỗ trợ theo quy tắc HTTP. |
| `409 Conflict` | Xung đột với trạng thái hiện tại của tài nguyên hoặc quy trình. |
| `412 Precondition Failed` | Điều kiện HTTP như `If-Match` không thỏa; hữu ích trong cập nhật có kiểm soát version. |
| `415 Unsupported Media Type` | Định dạng nội dung request không được hỗ trợ. |
| `422 Unprocessable Content` | Cú pháp và kiểu nội dung hiểu được nhưng không thể xử lý chỉ dẫn bên trong theo ngữ nghĩa. |
| `429 Too Many Requests` | Vượt giới hạn theo chính sách; có thể có `Retry-After` hoặc thông tin quota. |
| `500 Internal Server Error` | Lỗi máy chủ không thể biểu diễn bằng phản hồi thành công. |
| `502 Bad Gateway` | Gateway/proxy nhận phản hồi không hợp lệ từ upstream. |
| `503 Service Unavailable` | Tạm thời không thể phục vụ, ví dụ quá tải/bảo trì. |
| `504 Gateway Timeout` | Gateway/proxy không nhận upstream response trong thời gian cần thiết. |

**Lỗi network timeout ở thư viện client không nhất thiết có HTTP status.** Client không kết nối được DNS/TCP/TLS, hoặc kết nối đứt trước khi nhận response, thường chỉ có exception. Phân biệt với `504`: đây là một **HTTP response thật** từ gateway.

## 4. Header: metadata của response và cách diễn giải body

HTTP response headers là tập các **field name–value** định nghĩa thông tin đi kèm response. Có field mô tả nội dung, có field điều khiển cache/conditional requests, xác thực, chuyển hướng hoặc hành vi của client.

| Header | Ví dụ | Vai trò trong hợp đồng |
| --- | --- | --- |
| `Content-Type` | `application/json` | Media type của representation; client biết cách giải mã nội dung. |
| `Content-Length` | `178` | Kích thước nội dung được truyền, tính bằng byte (khi header hợp lệ và được dùng). |
| `Content-Encoding` | `gzip` | Representation đã được mã hóa/nén ở lớp nội dung; client phải giải mã phù hợp. |
| `Content-Language` | `vi` | Ngôn ngữ đối tượng của representation khi có ý nghĩa. |
| `Cache-Control` | `private, max-age=30` | Chính sách cache cho response. |
| `ETag` | `"order-1042-v7"` | Validator đại diện cho một phiên bản representation. |
| `Last-Modified` | `Fri, 27 Nov 2026 09:30:00 GMT` | Thông tin thời điểm thay đổi representation, dùng được cho conditional requests khi thích hợp. |
| `Vary` | `Accept-Language` | Cho cache biết những request fields nào ảnh hưởng lựa chọn representation. |
| `Location` | `/v1/orders/ORD-1042` | URI liên quan đến tạo tài nguyên/chuyển hướng tùy status. |
| `Retry-After` | `15` | Gợi ý thời gian chờ trước khi thử lại theo ngữ cảnh status. |
| `WWW-Authenticate` | `Bearer realm="orders"` | Thử thách xác thực, thường đi cùng `401`. |
| `Allow` | `GET, HEAD, OPTIONS` | Các method được chấp nhận cho tài nguyên, cần thiết với `405`. |
| `Date` | `Fri, 27 Nov 2026 09:30:00 GMT` | Thời điểm tạo thông điệp theo HTTP, hữu ích khi tính cache age. |
| `X-Request-ID` | `req-8fa2` | Correlation/tracing theo quy ước của ứng dụng; **không phải HTTP standard field bắt buộc**. |

Các header bổ sung có thể liên quan đến bảo mật, CORS, content negotiation và cookie. Không nên gom mọi header thành “thông tin về JSON”: một số header điều khiển **hành vi protocol**, và một số header chỉ có ý nghĩa khi status phù hợp.

### 4.1. Content-Type và nội dung thực tế phải khớp

Ví dụ trả JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"ORD-1042","total":125000}
```

Ví dụ trả tài liệu PDF:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice-1042.pdf"

[các byte của tệp PDF]
```

Body có thể là JSON, văn bản, HTML, PDF, hình ảnh, dữ liệu nhị phân hoặc một representation khác. **Đừng giả định mọi HTTP response đều là JSON.** Một client tích hợp nên kiểm tra `Content-Type` phù hợp trước khi parse và xử lý content encoding đúng.

`Accept: application/json` trong **request** là mong muốn của client; `Content-Type: application/json` trong **response** là lời khai của server về loại nội dung đang trả. Nếu không có representation được chọn thỏa yêu cầu `Accept`, server có thể trả `406 Not Acceptable`, tùy chính sách phục vụ. `Content-Type` của request gửi dữ liệu lên là một chức năng khác: nó cho server biết media type của **request body**.

### 4.2. Content-Encoding khác Transfer-Encoding

Giả sử API gửi nội dung JSON được nén:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

[bytes JSON đã nén bằng gzip]
```

`Content-Encoding: gzip` là coding áp dụng cho representation; client phải giải nén trước khi đọc JSON. `Transfer-Encoding: chunked` trong HTTP/1.1 là cách **đóng khung quá trình truyền message**, không phải định dạng JSON hay phép nén. HTTP/2/HTTP/3 dùng frame/stream, không dùng `Transfer-Encoding: chunked` như HTTP/1.1.

Không tự đặt đồng thời `Content-Length` và `Transfer-Encoding` thiếu kiểm soát ở HTTP/1.1; cách triển khai framing không nhất quán giữa proxy và backend có thể dẫn tới lỗi giao thức, kể cả các vấn đề về request smuggling. Hãy để HTTP stack chuẩn xác định việc đóng khung message.

### 4.3. Header có thể thiếu, có thể lặp theo quy tắc riêng

Không phải response nào cũng có `Content-Type`, `Content-Length`, `ETag` hoặc `Date`; có quy tắc theo status, transport và nguồn sinh response. Một số field có thể được ghép danh sách, nhưng **không được ghép mọi header tùy tiện**. Ví dụ `Set-Cookie` có quy tắc đặc biệt; sử dụng API truy cập header được thư viện cung cấp thay vì tự nối chuỗi.

Client cần xử lý header names không phân biệt hoa/thường và tuân thủ định dạng từng field. Header `Location` có thể là URI tương đối; muốn dùng phải resolve đúng theo URI cơ sở của request.

## 5. Body: dữ liệu, lỗi và sự khác biệt giữa không có body với body rỗng

Body của response, khi có, có thể chứa representation cho tài nguyên, thông tin trạng thái hoặc tài liệu lỗi. **Ý nghĩa body do hợp đồng API và media type xác định**.

### 5.1. Response thành công có JSON

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ORD-1042",
  "status": "paid",
  "items": [
    {"sku": "SKU-01", "quantity": 2}
  ],
  "total": 125000,
  "currency": "VND"
}
```

Phần JSON chỉ là **một cách biểu diễn**, không phải trạng thái HTTP. Giá trị `status: "paid"` là **trạng thái nghiệp vụ của đơn hàng**; nó không đồng nghĩa HTTP status `200`. Có thể GET một job đang chạy thành công và nhận `HTTP 200` cùng body `{"status":"processing"}`.

### 5.2. Response lỗi có nội dung có cấu trúc

Một API có thể áp dụng [Problem Details for HTTP APIs (RFC 9457)](https://www.rfc-editor.org/rfc/rfc9457) để chuẩn hóa hình thức mô tả lỗi:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.shop.example/problems/order-state-conflict",
  "title": "Trạng thái đơn hàng không cho phép thao tác",
  "status": 409,
  "detail": "Đơn đã thanh toán và không thể hủy bằng thao tác này.",
  "instance": "/v1/order-operations/OP-239",
  "code": "ORDER_STATE_CONFLICT"
}
```

Trong ví dụ này, `type` là URI định danh loại lỗi, `title` là mô tả ngắn, `status` là mã HTTP mang tính tư liệu trong body, `detail` giúp người dùng hiểu lỗi, `instance` định danh trường hợp cụ thể, và `code` là **trường mở rộng do API tự quy định**. `instance` không bắt buộc phải là endpoint truy cập được, và URI ví dụ chỉ để minh họa.

Trong lúc xử lý, hãy ưu tiên **HTTP status thực tế** của response. Không dựa duy nhất vào field `status` trong JSON nếu nó mâu thuẫn với HTTP status do proxy/cache/gateway có thể thay đổi response; sự không khớp là lỗi hợp đồng cần điều tra.

Không trả stack trace, câu SQL, access token hoặc thông tin nội bộ nhạy cảm trong `detail`. Dùng mã lỗi ổn định (`code` hoặc `type`) cho logic ứng dụng; `detail` có thể thay đổi ngôn ngữ nên không nên parse chuỗi văn bản để quyết định retry.

### 5.3. Những trường hợp không có response body

Một số response **không được chứa message content** theo ngữ nghĩa HTTP; client không nên thử parse JSON cho các trường hợp này:

| Tình huống | Điều client cần làm |
| --- | --- |
| **Mọi response `1xx`** | Là response thông tin trung gian; không có content, tiếp tục đợi final response theo giao thức. |
| **`204 No Content`** | Thành công, không có content; dùng status và các header phù hợp. |
| **`304 Not Modified`** | Không có content; dùng representation đã cache theo quy tắc HTTP. |
| **Response cho request `HEAD`** | Không có message content, dù header có thể mô tả content của `GET` tương đương. |
| **`205 Reset Content`** | Không được tạo content; server đề nghị user agent đặt lại giao diện nhập, nếu phù hợp. |

Phân biệt **không có body** với body chứa JSON `null`, `{}` hoặc `[]`. Đây là các trường hợp có nội dung hợp lệ khác nhau:

```text
HTTP 204 + không body         -> không có representation được gửi
HTTP 200 + []                -> có JSON array rỗng
HTTP 200 + {}                -> có JSON object rỗng
HTTP 200 + null              -> có JSON literal null
```

Một endpoint trả danh sách rỗng thường nên nhất quán với contract collection (`200` + `[]` nếu API quy định) hơn là thay sang `204` khiến client phải viết thêm nhánh parsing. Tuy vậy không có một quy tắc bắt buộc duy nhất cho mọi API; chính sự **nhất quán và tài liệu hóa** mới quan trọng.

## 6. Chọn mã, header và body cho các thao tác phổ biến

### 6.1. Đọc tài nguyên: 200 OK

```http
GET /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-1042-v7"

{"id":"ORD-1042","status":"paid"}
```

Client nhận được representation và có thể lưu `ETag` cho conditional GET hoặc kiểm soát cập nhật, nếu API và cache policy cho phép.

### 6.2. Tạo tài nguyên: 201 Created và Location

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json

{"externalOrderId":"EXT-1042","items":[{"sku":"SKU-01","quantity":2}]}
```

```http
HTTP/1.1 201 Created
Location: /v1/orders/ORD-1042
Content-Type: application/json

{"id":"ORD-1042","status":"created"}
```

`Location` giúp consumer xác định URI tài nguyên mới. Giá trị có thể tương đối và sẽ được giải quyết theo URI thích hợp; không mặc định là một link đã được phép truy cập vô điều kiện. Một `201` có thể có body mô tả tài nguyên mới, hoặc không; cần công bố rõ hợp đồng.

### 6.3. Chấp nhận xử lý lâu: 202 Accepted

```http
POST /v1/report-jobs HTTP/1.1
Host: reports.example.org
Content-Type: application/json

{"period":"2026-10"}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/report-jobs/JOB-817
Content-Type: application/json
Retry-After: 5

{"jobId":"JOB-817","status":"queued"}
```

Đối với thiết kế này, `Location` trỏ đến tài nguyên theo dõi trạng thái và `Retry-After` là một gợi ý theo quy ước của dịch vụ để không polling quá nhanh. `202` **không bảo đảm job sẽ thành công**. Client cần gọi `GET /v1/report-jobs/JOB-817` và đọc trạng thái nghiệp vụ được định nghĩa trong body.

### 6.4. Hoàn tất nhưng không trả nội dung: 204 No Content

```http
DELETE /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
```

```http
HTTP/1.1 204 No Content
Date: Fri, 27 Nov 2026 09:30:00 GMT
```

Client nên dựa vào status, **không gọi `response.json()` một cách mặc định** với response `204`. Xóa tài nguyên có thực sự được phép, xóa mềm hay xóa cứng và một yêu cầu lặp lại trả `204` hay `404` là các chi tiết của hợp đồng cần quyết định.

## 7. Cache-Control, ETag, 304 và conditional requests

HTTP hỗ trợ cache để giảm độ trễ và tải lên hệ thống. Status, header và body cùng ảnh hưởng cách cache hoạt động. Đặc biệt, cùng một API có thể trả `200` đầy đủ hoặc `304` không có body tùy điều kiện của client.

### 7.1. Chính sách Cache-Control cơ bản

| Directive | Ý nghĩa cần nhớ |
| --- | --- |
| `no-store` | Cache không được lưu bất kỳ phần nào của request/response theo chỉ thị này. |
| `no-cache` | Có thể lưu, nhưng **phải xác thực lại** với origin trước khi tái sử dụng trong ngữ cảnh liên quan; không đồng nghĩa “không lưu”. |
| `private` | Chỉ dành cho private cache; shared cache không được lưu theo quy tắc của directive. |
| `public` | Cho phép một số kiểu shared cache lưu theo quy tắc HTTP, không có nghĩa mọi response luôn được cache vô hạn. |
| `max-age=60` | Response có thể được xem là fresh trong tối đa 60 giây theo thuật toán HTTP cache. |
| `must-revalidate` | Sau khi stale, không được tái sử dụng khi chưa xác thực thành công theo quy tắc. |

**Không dùng cache bừa bãi với dữ liệu nhạy cảm hoặc dữ liệu phụ thuộc quyền người dùng.** `Cache-Control: private` có thể phù hợp với một số response theo người dùng, nhưng chỉ là một phần của chính sách bảo vệ dữ liệu; `no-store` cần dùng khi không được lưu nội dung ở cache. Header `Vary` ảnh hưởng cách chọn representation đã lưu theo request fields và cần thiết khi cache lưu nhiều biến thể.

### 7.2. ETag và 304 Not Modified

Đầu tiên, client lấy tài nguyên:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-1042-v7"
Cache-Control: private, max-age=0

{"id":"ORD-1042","status":"paid"}
```

Sau đó client muốn kiểm tra có thay đổi không:

```http
GET /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
If-None-Match: "order-1042-v7"
```

Nếu validator còn khớp với representation được chọn và điều kiện của GET thỏa để trả `304`, server có thể phản hồi:

```http
HTTP/1.1 304 Not Modified
ETag: "order-1042-v7"
Cache-Control: private, max-age=30
```

`304` **không gửi JSON mới**. Client/cache có thể sử dụng representation đã lưu sau khi cập nhật metadata theo quy tắc HTTP. Nếu nội dung đã thay đổi, response thường là `200 OK` với representation mới và validator mới.

`ETag` là **opaque validator**: client không nên suy ra nghiệp vụ từ cấu trúc chuỗi ETag. Có **strong** ETag (`"v7"`) và **weak** ETag (`W/"v7"`); phạm vi so sánh của chúng khác nhau. Ví dụ cập nhật với `If-Match` thường dựa trên so sánh mạnh để tránh ghi đè thay đổi.

### 7.3. If-Match và tránh lost update

Hai người cùng sửa trạng thái đơn hàng. Nếu người thứ hai gửi dữ liệu cũ sau người thứ nhất, cập nhật có thể ghi đè ngoài ý muốn. API có thể hỗ trợ optimistic concurrency:

```http
PATCH /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
If-Match: "order-1042-v7"
Content-Type: application/merge-patch+json

{"note":"Giao hàng ưu tiên"}
```

Nếu representation hiện tại đã đổi sang version khác, server có thể trả:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.shop.example/problems/version-conflict",
  "title": "Tài nguyên đã thay đổi",
  "status": 412,
  "code": "STALE_RESOURCE_VERSION"
}
```

`If-Match` giúp phát hiện version không còn phù hợp, **không thay thế** quy tắc phân quyền hay kiểm tra trạng thái nghiệp vụ. `409 Conflict` cũng có thể xuất hiện trong các xung đột nghiệp vụ khác; không nên đồng nhất `409` và `412`.

## 8. Xác thực, phân quyền, rate limit và các header đặc thù

### 8.1. Lỗi xác thực phải phân biệt với từ chối quyền

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json

{
  "type": "https://api.shop.example/problems/unauthorized",
  "title": "Cần xác thực hợp lệ",
  "status": 401
}
```

Nếu client đã được xác thực nhưng không đủ quyền, response có thể là `403 Forbidden`:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{"title":"Không đủ quyền truy cập đơn hàng","status":403}
```

`401` theo HTTP thường phải có `WWW-Authenticate` challenge thích hợp. Việc server lựa chọn che giấu sự tồn tại tài nguyên bằng `404` trong một số tình huống có thể hợp lệ, nhưng contract phải được thiết kế nhất quán và không làm lộ dữ liệu qua sự khác biệt trong body/metadata.

### 8.2. 429, 503 và Retry-After

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json

{"title":"Vượt giới hạn gửi yêu cầu","status":429}
```

`Retry-After` có thể là **số giây** (`30`) hoặc **HTTP-date**; đó là chỉ dẫn/gợi ý khi nào client có thể thử lại, không phải bảo đảm request tiếp theo chắc chắn thành công. Một response `503` cũng có thể kèm `Retry-After` khi dịch vụ tạm không sẵn sàng.

Client cần dùng **retry có giới hạn, backoff, jitter và overall deadline**. Đặc biệt, với `POST` có side effect, không được suy “429 hoặc 503 thì gọi lại bao nhiêu lần cũng an toàn”: cần xem hợp đồng idempotency và khả năng request trước đã được xử lý hay chưa.

### 8.3. CORS và browser

API gọi từ trình duyệt có thể có header CORS, ví dụ:

```http
Access-Control-Allow-Origin: https://app.shop.example
Vary: Origin
```

CORS là cơ chế mà **trình duyệt** thực thi để kiểm soát việc JavaScript truy cập cross-origin response; nó không thay thế xác thực hoặc phân quyền server. Backend-to-backend HTTP client thường không bị giới hạn bởi CORS của trình duyệt. Với response chứa dữ liệu riêng tư hoặc credential, cần cấu hình origin, credentials và cache một cách đúng quy tắc; không dùng `*` tùy tiện.

## 9. Response xuyên gateway, proxy và cache

Một response không nhất thiết do ứng dụng nghiệp vụ trực tiếp tạo:

```mermaid
sequenceDiagram
    participant C as API Client
    participant G as API Gateway / Cache
    participant S as Order Service
    C->>G: GET /v1/orders/ORD-1042
    alt Cache có representation hợp lệ
        G-->>C: 200 từ cache + headers/body
    else Cache miss hoặc cần revalidation
        G->>S: Forward GET / conditional GET
        S-->>G: 200 / 304 / 4xx / 5xx
        G-->>C: Response tương ứng theo chính sách
    end
```

Gateway có thể chặn request vì thiếu xác thực, vượt rate limit hoặc upstream không sẵn sàng. Vì vậy:

- `401` hoặc `429` có thể được gateway tạo **trước khi** request đến service.
- `502`/`504` có thể phản ánh lỗi upstream mà gateway quan sát, không phải JSON lỗi do controller của service sinh.
- Cache có thể trả representation đã lưu; `Age`, `Cache-Control`, `Vary`, `ETag` và các validator giúp giải thích nguồn và tuổi dữ liệu.
- Header có thể được thêm, gỡ hoặc chuẩn hóa bởi proxy; cần thống nhất chính sách ở mọi tầng.

API không nên yêu cầu client chỉ phân tích trường `message` tự tạo trong JSON để nhận biết lỗi, vì gateway có thể trả response khác. Client cần xử lý **status + Content-Type + body nếu có**, và có fallback an toàn khi body lỗi không đúng schema mong đợi.

### 9.1. Tại sao cần correlation ID?

Một header theo quy ước như `X-Request-ID: req-8fa2` hoặc thông tin trace giúp đội vận hành đối chiếu request của client với gateway và backend. Tên `X-Request-ID` **không phải chuẩn bắt buộc** của HTTP; hệ thống cần công bố cách sử dụng và kiểm tra đầu vào khi client có thể tự đặt ID.

Giữ thông tin ID phục vụ điều tra, nhưng **không trả stack trace, access token, connection string, tên bảng nội bộ** trong response. Người dùng chỉ nên nhận thông tin cần để hiểu và xử lý lỗi.

## 10. Thiết kế API: status, header và body phải thống nhất thành hợp đồng

Một tài liệu API tốt mô tả **mỗi tình huống trả lời**, không chỉ một JSON happy path.

Ví dụ endpoint:

```text
GET /v1/orders/{orderId}
Accept: application/json
Authorization: Bearer <access-token>
```

| Tình huống | Status | Headers đáng chú ý | Body theo hợp đồng |
| --- | --- | --- | --- |
| Có quyền đọc, tìm thấy đơn | `200` | `Content-Type: application/json`, `ETag` nếu hỗ trợ | Order JSON theo schema. |
| Phiên bản cache chưa đổi | `304` | `ETag`, cache metadata phù hợp | **Không có body**. |
| Thiếu thông tin xác thực | `401` | `WWW-Authenticate` | Problem Details nếu API công bố. |
| Không có quyền | `403` | Header bảo mật/cache thích hợp | Lỗi quyền, tránh lộ dữ liệu. |
| Không tìm thấy | `404` | `Content-Type: application/problem+json` nếu có body | Mã lỗi ổn định. |
| Quá nhiều yêu cầu | `429` | `Retry-After` khi có | Thông tin giới hạn và cách thử lại. |
| Service tạm không thể phục vụ | `503` | `Retry-After` khi thích hợp | Lỗi hạ tầng không lộ chi tiết nội bộ. |

Ngoài bảng trên, cần công bố path/query parameters, bảo mật, cấu trúc dữ liệu, cách phân trang, giới hạn kích thước, timeout và quy tắc tương thích giữa các phiên bản.

### 10.1. OpenAPI mô tả response như thế nào?

Đoạn OpenAPI 3.1 rút gọn, mang tính minh họa:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
servers:
  - url: https://api.shop.example/v1
paths:
  /orders/{orderId}:
    get:
      summary: Đọc chi tiết đơn hàng
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Đơn hàng tồn tại và caller có quyền
          headers:
            ETag:
              description: Validator của representation
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                required: [id, status]
                properties:
                  id:
                    type: string
                  status:
                    type: string
        "304":
          description: Representation chưa thay đổi, không có response body
        "401":
          description: Cần xác thực hợp lệ
        "404":
          description: Không tìm thấy đơn hàng
          content:
            application/problem+json:
              schema:
                type: object
                required: [title]
                properties:
                  title:
                    type: string
                  status:
                    type: integer
```

Đây là bản mô tả tối giản; một API production cần khai báo **security scheme**, ví dụ lỗi, các trường hợp khác và những điều kiện nghiệp vụ quan trọng. Điểm cần chú ý là OpenAPI phân biệt `responses["200"].content` với **header schema** và phân biệt `304` không content.

## 11. Cách viết HTTP client đọc response một cách an toàn

Ví dụ JavaScript `fetch` minh họa client gọi API. Đoạn code phân biệt lỗi kết nối, mã không có body và body theo Content-Type:

```javascript
async function fetchOrder(orderId, token) {
  const base = new URL("https://api.shop.example/v1/");
  const url = new URL(`orders/${encodeURIComponent(orderId)}`, base);

  let response;
  try {
    response = await fetch(url, {
      method: "GET",
      headers: {
        Accept: "application/json",
        Authorization: `Bearer ${token}`
      },
      signal: AbortSignal.timeout(8000)
    });
  } catch (error) {
    // DNS, TCP, TLS, timeout hoặc lỗi mạng khác:
    // thường không có HTTP response/status để đọc.
    throw new Error("Không nhận được HTTP response", { cause: error });
  }

  const requestId = response.headers.get("X-Request-ID");
  const type = response.headers.get("Content-Type") ?? "";
  const noBody = response.status === 204 ||
    response.status === 205 ||
    response.status === 304;

  let data = null;
  if (!noBody) {
    if (type.toLowerCase().includes("application/json") ||
        type.toLowerCase().includes("application/problem+json")) {
      data = await response.json();
    } else {
      // Fallback có giới hạn: tránh ghi log cả nội dung nhạy cảm.
      data = await response.text();
    }
  }

  if (!response.ok) {
    // fetch không tự throw cho HTTP 4xx/5xx.
    const problemCode = typeof data === "object" && data !== null
      ? data.code ?? data.type
      : undefined;
    throw new Error(
      `HTTP ${response.status} - ${problemCode ?? "request failed"} - ${requestId ?? "no-request-id"}`
    );
  }

  return data;
}
```

Đây là **đoạn minh họa** để học cách phân nhánh response. Trong sản phẩm thực, cần bổ sung xác minh schema, kiểm soát kích thước body, bảo vệ token, xử lý dữ liệu rỗng hoặc JSON lỗi, phân biệt `application/*+json` khi API dùng, retry theo ngữ nghĩa và hỗ trợ môi trường JavaScript phù hợp. Đối với `HEAD`, phải **không parse body** dù status có thể là `200`; trong ví dụ này method cố định là GET.

Một điểm đáng nhớ: `fetch()` trả `Response` bình thường khi HTTP server trả `404` hoặc `500`; `response.ok` cho biết status thuộc nhóm `2xx`, **không xác nhận điều kiện nghiệp vụ nằm trong JSON**. Ngược lại, lỗi mạng hoặc abort khiến promise bị reject, có thể không có status.

### 11.1. Body không tự bảo đảm khớp schema

Nếu API trả `Content-Type: application/json`, client parse thành JSON thành công, **không có nghĩa** object đó thỏa hợp đồng. `total: "125000"` (chuỗi) có thể vi phạm schema yêu cầu số nguyên, `currency` có thể thiếu hoặc `status` chứa giá trị chưa được hỗ trợ.

Ứng dụng tích hợp nên kiểm tra các ràng buộc thiết yếu ở biên dữ liệu, có chiến lược tương thích khi provider bổ sung field hoặc enum và không làm vỡ luồng chỉ vì thay đổi nội dung mô tả lỗi.

## 12. Hiệu năng, độ tin cậy và bảo mật của response

| Vấn đề | Quyết định thiết kế hữu ích | Rủi ro cần quản lý |
| --- | --- | --- |
| Response quá lớn | Phân trang, lọc field, nén theo media type và kích thước thích hợp. | Bandwidth, memory, timeout, tải mobile. |
| Dữ liệu ít thay đổi | `Cache-Control`, `ETag`, conditional GET. | Lộ dữ liệu giữa người dùng/tenant hoặc dữ liệu stale. |
| Dữ liệu theo người dùng | Phân quyền chặt, cache private/no-store tùy mức độ nhạy cảm. | Shared cache phục vụ sai representation. |
| Tác vụ lâu | `202` + job status và cơ chế hoàn thành rõ ràng. | Client hiểu lầm “accepted” là “completed”. |
| Lỗi tạm thời | `429`/`503`, `Retry-After`, backoff và deadline. | Retry storm, thao tác trùng nếu thiếu idempotency. |
| Cập nhật đồng thời | `ETag` + `If-Match` / precondition. | Lost update và xung đột trạng thái nghiệp vụ. |
| Đổi schema | Versioning, contract tests, thông báo thay đổi. | Consumer strict parse thất bại hoặc tính sai dữ liệu. |
| Quan sát lỗi | Correlation ID và mã lỗi ổn định. | Log lộ dữ liệu nhạy cảm nếu ghi body/header quá chi tiết. |

Response còn có các header bảo mật thích hợp theo ngữ cảnh, ví dụ `Strict-Transport-Security` khi áp dụng với HTTPS, `X-Content-Type-Options: nosniff` để hỗ trợ ngăn trình duyệt suy đoán media type, hoặc `Content-Security-Policy` đối với nội dung HTML. Không đặt header theo danh sách máy móc: cần hiểu môi trường client, mục tiêu bảo vệ và khả năng ảnh hưởng tương thích.

**Không dùng header để che sai logic nghiệp vụ.** Ví dụ `Cache-Control: no-store` không làm dữ liệu nguồn trở thành “real-time”; `Retry-After` không bảo đảm server xử lý được ngay sau đúng số giây; `ETag` không thay thế kiểm tra phân quyền; `200` không giải thích vì sao đơn được đánh dấu `paid`.

## 13. Bài thực hành: phân tích ba response

### Tình huống A: yêu cầu xóa thành công

```http
HTTP/1.1 204 No Content
X-Request-ID: req-del-1042
```

Hỏi: Client có nên gọi JSON parser trên body không? Nếu muốn ghi log để tra cứu, có thể lưu thông tin nào?

### Tình huống B: cache validation

```http
HTTP/1.1 304 Not Modified
ETag: "product-v12"
Cache-Control: public, max-age=60
```

Hỏi: Server có gửi bản JSON mới của sản phẩm không? Điều kiện nào khiến client có thể dùng lại representation cũ?

### Tình huống C: thao tác tạo đơn nhận lỗi từ gateway

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json

{
  "title": "Upstream quá thời hạn phản hồi",
  "status": 504,
  "code": "UPSTREAM_TIMEOUT"
}
```

Hỏi: Có thể kết luận backend chưa tạo đơn không? Nếu client tự gửi lại POST, rủi ro gì xảy ra?

### Tình huống D: thay đổi tài nguyên có version

Client đã đọc `ETag: "order-v5"`. Trong lúc đó một bên khác cập nhật thành `"order-v6"`. Client gửi `PATCH` với `If-Match: "order-v5"`.

Hỏi: Server nên sử dụng nhóm response nào để phản ánh precondition không thỏa? Có nên tự ghi đè dữ liệu không?

### Tình huống E: kiểm tra nhận định

Chọn đúng/sai và giải thích:

1. “`Content-Type: application/json` bảo đảm body tuân thủ mọi schema nghiệp vụ.”
2. “Một HTTP response có thể không có body; trường hợp `304` là một ví dụ.”
3. “`no-cache` luôn đồng nghĩa với không lưu response.”
4. “`fetch` sẽ throw khi HTTP server trả status `404`.”
5. “`Location` có thể được dùng trong `201` và `3xx` nhưng ngữ nghĩa phụ thuộc status.”
6. “`503` và network timeout đều chứng minh request chưa gây side effect.”

<details>
<summary>Gợi ý đáp án</summary>

- **A:** Không nên gọi JSON parser, vì `204` không có content. Có thể ghi status, thời điểm, endpoint, method và request ID (theo chính sách log, tránh secret).
- **B:** Không, `304` không có body; client/cache dùng lại representation đã lưu khi validator và quy tắc cache cho phép, đồng thời cập nhật metadata phù hợp.
- **C:** Không. Gateway không nhận upstream response kịp thời nhưng backend có thể đã thực hiện thao tác. Retry POST thiếu `Idempotency-Key` được server hỗ trợ có thể tạo trùng đơn; cần tra cứu operation ID/đối soát.
- **D:** `412 Precondition Failed` phù hợp cho điều kiện `If-Match` không thỏa. Server không được tự ý ghi đè dữ liệu dựa trên phiên bản cũ; client nên lấy representation mới và xử lý xung đột.
- **E1:** Sai; Content-Type mô tả media type, validation schema là bước khác. **E2:** Đúng. **E3:** Sai; `no-cache` cho phép lưu nhưng yêu cầu revalidation trước khi tái sử dụng trong trường hợp áp dụng. **E4:** Sai; `fetch` trả `Response` với status `404`, trừ khi có lỗi mạng khác. **E5:** Đúng. **E6:** Sai; `503` là HTTP response còn timeout có thể không có response, và cả hai không đủ để kết luận tác động nghiệp vụ không xảy ra.

</details>

## 14. Checklist khi công bố một HTTP response contract

Trước khi hoàn thiện tài liệu API, xác nhận:

1. **Status code** phản ánh đúng kết quả: thành công đọc/tạo/không content/chấp nhận xử lý; phân biệt lỗi client, quyền và lỗi server.
2. **Headers** cần thiết được công bố theo từng status (`Content-Type`, `Location`, `ETag`, `Retry-After`, `WWW-Authenticate`, `Allow`...).
3. **Body** được mô tả theo media type và schema, bao gồm response lỗi; không giả định `204`/`304`/`HEAD` có JSON.
4. **Tính nhất quán** giữa HTTP status và nội dung body; trường `status` của domain object không bị nhầm với HTTP status.
5. **Bảo mật** trong response, cache, log và error details; không lộ bí mật hoặc dữ liệu không thuộc quyền caller.
6. **Khả năng phục hồi**: khi nào retry, idempotency, timeout, `Retry-After` và cách kiểm tra thao tác đã hoàn tất chưa.
7. **Hiệu năng**: kích thước body, phân trang, nén, caching, conditional GET và giới hạn tải.
8. **Tương thích**: thêm/xóa field, thay kiểu, thay status, thay header ảnh hưởng client hay không; có contract tests để phát hiện breaking changes.

Chính sự phối hợp **status + headers + body + ngữ nghĩa tài nguyên** mới tạo nên response có thể sử dụng an toàn trong tích hợp nhiều hệ thống.

## 15. Tài liệu chuẩn để tra cứu

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): ý nghĩa status codes, field semantics, content, validators và conditional requests.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): `Cache-Control`, freshness, cache validation và shared/private caches.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): cú pháp status line, header section, framing và message body HTTP/1.1.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): biểu diễn response bằng pseudo-header, frame và stream.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): định dạng lỗi `application/problem+json`.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): mô tả responses, headers và content schemas trong hợp đồng API.

**Câu hỏi ghi nhớ:** Khi nhận một HTTP response, hãy kiểm tra **mã trạng thái đang nói điều gì**, **header yêu cầu client xử lý ra sao**, và **body có được phép xuất hiện, mang định dạng và ý nghĩa gì**. Ba câu hỏi này giúp thiết kế API ổn định và chẩn đoán đúng các lỗi tích hợp.
