# Yêu cầu và phản hồi HTTP khác nhau ở những thành phần nào?

Trong một lần giao tiếp HTTP, **client gửi request (yêu cầu)** để đề nghị thực hiện một thao tác trên tài nguyên; **server gửi response (phản hồi)** để cho biết kết quả xử lý. Hai loại thông điệp đều có thể chứa **thông tin điều khiển**, **các trường HTTP (header fields)**, **nội dung (content/body)** và đôi khi **trailer fields**. Điểm khác nhau nằm ở **thông tin điều khiển bắt buộc**, các trường thường được dùng và ý nghĩa của nội dung.

Hiểu sự khác nhau này giúp đọc đúng hành trình request–response: xác định URL và method, phân tích status code, xem header để hiểu content negotiation, cache, redirect và khoanh vùng lỗi truyền tải. Đây là ngữ nghĩa chung của HTTP, dù HTTP/1.1, HTTP/2 và HTTP/3 biểu diễn các thành phần trên đường truyền theo những cách khác nhau.

## 1. So sánh nhanh request và response

| Góc nhìn | Request — client → server | Response — server → client |
| --- | --- | --- |
| Mục tiêu | Nêu **thao tác muốn thực hiện** và **tài nguyên đích** | Báo **kết quả của yêu cầu** |
| Thông tin điều khiển | **Method** và **request target** (gắn với URI đích) | **Status code** |
| Dòng đầu trong HTTP/1.1 | `GET /items/7 HTTP/1.1` | `HTTP/1.1 200 OK` |
| Trường thường gặp | `Host`, `Accept`, `Authorization`, `If-None-Match`, `Content-Type` | `Content-Type`, `Location`, `ETag`, `Cache-Control`, `WWW-Authenticate` |
| Nội dung nếu có | Dữ liệu client gửi để server xử lý, ví dụ JSON tạo đơn | Dữ liệu server trả cho client, ví dụ JSON kết quả |
| Có bắt buộc phải có content? | **Không**; `GET` thường không gửi content, `POST` có thể gửi | **Không**; tùy method request và status response |
| Vai trò của trailer | Trường bổ sung xuất hiện sau content, nếu được sử dụng | Tương tự request, nếu được sử dụng |
| Ai tạo thông điệp? | Client (hoặc thành phần đóng vai client ở chặng tiếp theo) | Server đáp ứng request (có thể là proxy/cache ở chặng tương ứng) |

> **Quy tắc nhận diện:** Request hỏi “**làm gì với tài nguyên nào?**”; response trả lời “**kết quả ra sao?**”. Dòng đầu của response thông thường **không chứa method hay URL**; client liên hệ response với request đã gửi qua ngữ cảnh kết nối/stream.

### Sơ đồ một vòng giao tiếp

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Request: method + target + headers + content (nếu có)
    Note over S: Phân tích method, đích, trường và dữ liệu
    S-->>C: Response: status + headers + content (nếu có)
    Note over C: Đọc status, metadata và kết quả
```

Một request thường nhận **một response cuối cùng (final response)**, nhưng có thể xuất hiện một hoặc nhiều **response tạm thời 1xx** trước đó, ví dụ `100 Continue`. Vì vậy, khi đọc bản ghi HTTP, không được kết luận cứ thấy hai response liên tiếp là máy chủ phản hồi trùng lặp.

## 2. Điểm khác nhau quan trọng nhất: phần điều khiển ở đầu thông điệp

### 2.1. HTTP/1.1 request: method + request target + protocol version

```http
GET /products/7?view=full HTTP/1.1
Host: shop.example.test
Accept: application/json

```

Dòng đầu là **request line**:

- `GET` là **method**: yêu cầu lấy biểu diễn của tài nguyên.
- `/products/7?view=full` là **request target** ở dạng *origin-form*: đường dẫn và query của đích.
- `HTTP/1.1` là **phiên bản giao thức** trong dòng request.
- `Host: shop.example.test` là **header field**, không thuộc request line; ở HTTP/1.1 nó góp phần xác định authority của URI đích. Scheme (`http`/`https`) và authority cùng target giúp xác định URI hiệu lực.

Không phải mọi request target đều luôn có dạng đường dẫn: HTTP/1.1 còn các dạng khác cho những trường hợp như gửi qua proxy, `CONNECT` hoặc `OPTIONS *`. Dù dùng dạng nào, request vẫn mang ý định thao tác và đích theo ngữ nghĩa HTTP.

### 2.2. HTTP/1.1 response: protocol version + status code + reason phrase

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: max-age=60

{"id":7,"name":"Book"}
```

Dòng đầu là **status line**:

- `HTTP/1.1` cho biết phiên bản trong thông điệp phản hồi.
- `200` là **status code**: máy chủ xử lý yêu cầu thành công theo ngữ nghĩa mã trạng thái.
- `OK` là **reason phrase** phục vụ khả năng đọc của con người trong HTTP/1.1; **status code**, không phải văn bản reason phrase, quyết định ngữ nghĩa.
- `Content-Type` và `Cache-Control` là **response header fields**.
- JSON sau dòng trống là **response content**.

Response ở ví dụ này không nhắc lại `GET` hoặc `/products/7?view=full` trong status line. Khi muốn biết `200` tương ứng request nào, phải đối chiếu theo luồng giao tiếp, request ID/correlation ID của ứng dụng (nếu có) hoặc stream mà client dùng. Không suy ra URL đã gọi chỉ từ response status.

### 2.3. Cùng ngữ nghĩa ở HTTP/2 và HTTP/3

HTTP/2 và HTTP/3 **không truyền request line/status line dưới dạng văn bản**. Chúng sử dụng *pseudo-header fields* trong header block để biểu diễn thông tin điều khiển:

```text
Request (biểu diễn logic HTTP/2 hoặc HTTP/3)
:method: GET
:scheme: https
:authority: shop.example.test
:path: /products/7?view=full
accept: application/json

Response tương ứng
:status: 200
content-type: application/json
```

Pseudo-header `:method`, `:scheme`, `:authority` và `:path` thường có trong request thông thường; `:status` có trong response. Có ngoại lệ về bộ pseudo-header cho một số method, như `CONNECT`. Đây là cú pháp riêng của HTTP/2/3, **không phải** các dòng header tự tạo cho HTTP/1.1. Ngữ nghĩa method, target và status vẫn giống nhau; khác biệt là framing và cách mã hóa.

| Phiên bản | Request được biểu diễn bằng | Response được biểu diễn bằng | Cách ghép request với response |
| --- | --- | --- | --- |
| HTTP/1.1 | Request line, header section, message body nếu có | Status line, header section, message body nếu có | Thứ tự trên kết nối; phản hồi tạm thời và quy tắc framing cần được xét đúng |
| HTTP/2 | Pseudo-headers trong HEADERS; DATA frames khi có content | `:status` trong HEADERS; DATA frames khi có content | Cùng một **stream** của HTTP/2 |
| HTTP/3 | Pseudo-headers trong HEADERS; DATA frames khi có content | `:status` trong HEADERS; DATA frames khi có content | Cùng một **request stream** trên QUIC |

## 3. Header fields: không phải field nào cũng có vai trò giống nhau

Header fields đều có dạng khái niệm là **tên và giá trị**, nhưng một số dành cho việc client nêu điều kiện/mong muốn, một số để server giải thích kết quả. Một số khác xuất hiện ở **cả request lẫn response**. Vì vậy không có quy tắc “cứ là header thì cả hai phía đều dùng y hệt”.

### 3.1. Các field thường xuất hiện trong request

| Field | Client dùng để làm gì? | Ví dụ / chú ý |
| --- | --- | --- |
| `Host` | Nêu host/port đích với HTTP/1.1 | `Host: api.example.test`; HTTP/2/3 thường dùng `:authority` |
| `Accept` | Cho biết media type mong muốn ở response | `Accept: application/json` |
| `Accept-Language` | Nêu ưu tiên ngôn ngữ của representation | `Accept-Language: vi, en;q=0.8` |
| `Accept-Encoding` | Nêu content coding client có thể xử lý trong response | `Accept-Encoding: gzip` |
| `Authorization` | Gửi thông tin xác thực theo cơ chế ứng dụng/giao thức | Không đưa giá trị bí mật vào log công khai |
| `If-None-Match` | Đặt điều kiện theo entity tag, thường để kiểm tra cache | `If-None-Match: "catalog-v4"` |
| `Range` | Yêu cầu một khoảng byte của representation khi được hỗ trợ | `Range: bytes=0-999` |
| `Content-Type` | Mô tả media type của dữ liệu request gửi đi, nếu có | `Content-Type: application/json` |

**Hai ngộ nhận phổ biến:**

1. `Accept: application/json` **không có nghĩa** request body là JSON. Nó mô tả kiểu response client muốn nhận.
2. `Authorization` **không thay thế** method/target. Request cần đầy đủ thông tin điều khiển; credentials chỉ tham gia kiểm tra quyền truy cập.

### 3.2. Các field thường xuất hiện trong response

| Field | Server dùng để làm gì? | Ví dụ / chú ý |
| --- | --- | --- |
| `Content-Type` | Mô tả media type của representation được trả, nếu có | `Content-Type: application/json` |
| `Content-Encoding` | Mô tả content coding của representation data | `Content-Encoding: gzip` |
| `Location` | Chỉ URI cho tài nguyên tạo mới hoặc đích chuyển hướng tùy status | Hay gặp với `201`, `3xx` |
| `ETag` | Cung cấp entity tag để kiểm tra biến thể/điều kiện sau này | `ETag: "catalog-v4"` |
| `Vary` | Cho cache biết các field của request ảnh hưởng lựa chọn response | `Vary: Accept-Language` |
| `Cache-Control` | Đặt chính sách cache của response | `Cache-Control: max-age=60` |
| `WWW-Authenticate` | Đưa ra thử thách xác thực theo cơ chế HTTP | Thường đi kèm `401 Unauthorized` |
| `Allow` | Cho biết các method tài nguyên hỗ trợ | Bắt buộc trong response `405 Method Not Allowed` theo HTTP semantics |
| `Set-Cookie` | Đề nghị user agent lưu/cập nhật cookie theo quy tắc cookie | Không đồng nghĩa `Cookie` client gửi ở request |

Nhiều field trong bảng chỉ có ý nghĩa khi xét chung **status** và bối cảnh request. Chẳng hạn `Location` trong response `201 Created` có thể xác định tài nguyên vừa được tạo, còn trong response `302 Found` có thể xác định địa chỉ chuyển hướng. Không nên thấy `Location` là tự động kết luận phải redirect.

### 3.3. Các field có thể có mặt ở cả hai phía

| Field | Trong request | Trong response |
| --- | --- | --- |
| `Content-Type` | Media type của dữ liệu request gửi lên | Media type của dữ liệu response trả về |
| `Content-Encoding` | Content coding của dữ liệu request, khi được dùng | Content coding của dữ liệu response, khi được dùng |
| `Content-Length` | Độ dài byte được xác định theo quy tắc của thông điệp | Độ dài byte hoặc giá trị có ý nghĩa đặc biệt với các response không có content như `HEAD` |
| `Cache-Control` | Client có thể đặt yêu cầu về cache | Server đặt các chỉ dẫn cache cho response |
| `Connection` *(HTTP/1.1)* | Quản lý một số tùy chọn của kết nối ở chặng hiện tại | Tương tự; không dùng như connection-specific field trong HTTP/2/3 |

Tên field HTTP **không phân biệt chữ hoa/chữ thường**, nhưng ngữ nghĩa giá trị phụ thuộc định nghĩa của từng field. HTTP/2/3 yêu cầu tên field trong mã hóa phải viết chữ thường. Không tự tiện nối mọi giá trị header bằng dấu phẩy: có field như `Set-Cookie` cần xử lý riêng.

## 4. Content/body: chiều gửi và ý nghĩa dữ liệu khác nhau

### 4.1. Request content: đầu vào cho thao tác

Request có thể mang JSON, form data, file tải lên hoặc các byte khác. Content có ý nghĩa gì là do method, tài nguyên đích và hợp đồng API quyết định.

```http
POST /orders HTTP/1.1
Host: api.example.test
Accept: application/json
Content-Type: application/json
Content-Length: 20

{"sku":"B7","qty":2}
```

Phân tích:

1. **Control data:** `POST /orders HTTP/1.1` yêu cầu server xử lý dữ liệu gửi tới `/orders`.
2. **Request fields:** `Host` xác định host, `Accept` nói client chấp nhận response JSON, `Content-Type` mô tả request content là JSON.
3. **Request content:** `{"sku":"B7","qty":2}` mang mã hàng và số lượng.
4. `Content-Length: 20` biểu thị **20 byte ASCII** của JSON mẫu; dòng xuống hàng do cách trình bày Markdown không được tính vào body.

HTTP không tự quyết định `qty` phải dương hay `sku` có tồn tại. Đó là kiểm tra nghiệp vụ của API. Content không hợp lệ có thể dẫn đến response `400 Bad Request`, `415 Unsupported Media Type` hay mã khác tùy nguyên nhân và thiết kế API.

### 4.2. Response content: kết quả hoặc biểu diễn trả về

```http
HTTP/1.1 201 Created
Location: /orders/93
Content-Type: application/json
Content-Length: 14

{"orderId":93}
```

Trong response này:

- **Control data:** `201` cho biết server đã tạo tài nguyên theo ngữ nghĩa status code.
- **Response fields:** `Location` xác định URI của tài nguyên mới; `Content-Type` mô tả JSON.
- **Response content:** `{"orderId":93}` cung cấp dữ liệu ứng dụng bổ sung cho client; mẫu này có **14 byte ASCII**.

Một response thành công có thể mang biểu diễn tài nguyên, kết quả xử lý hoặc thông tin khác theo method/status. Client nên kiểm tra **status code trước**, rồi mới quyết định có cần đọc/parse content và parse theo media type nào. Không dùng một field JSON riêng như `"success": true` thay cho status HTTP.

### 4.3. Không phải mọi request hay response đều có content

| Ví dụ | Request content | Response content | Lý do |
| --- | --- | --- | --- |
| `GET /items/7` → `200 OK` | Thông thường không có | Thường có | Request xin biểu diễn, response gửi dữ liệu |
| `POST /orders` → `201 Created` | Thường có | Có thể có hoặc không | Server xử lý đầu vào; có thể trả kết quả và `Location` |
| `DELETE /items/7` → `204 No Content` | Thường không có | **Không có** | `204` được định nghĩa không có response content |
| `HEAD /items/7` → `200 OK` | Thông thường không có | **Không có** | `HEAD` lấy metadata của response tương ứng `GET` |
| `GET` có điều kiện → `304 Not Modified` | Thông thường không có | **Không có** | Client có thể tái sử dụng bản phù hợp đã lưu trong cache |
| Một request bất kỳ → `1xx` | Tùy request | **Không có** trong response tạm thời | `1xx` chưa phải response cuối cùng |

Ngoài ra, sau response `2xx` thành công cho `CONNECT`, kết nối trở thành **tunnel**; byte tiếp theo thuộc đường hầm, không phải response content HTTP thông thường.

Các quy tắc cần nhớ:

- `Content-Type` **không đảm bảo** có body, body hợp lệ hay đúng schema.
- Với `HEAD`, `Content-Length` trong response (khi xuất hiện và hợp lệ) có thể cho biết kích thước content của `GET` tương ứng; không có nghĩa `HEAD` đang chuyển các byte đó.
- `200 OK` với content dài **0 byte** và `204 No Content` **không đồng nghĩa**.
- Content trong request `GET` không có ngữ nghĩa chung được tiêu chuẩn hóa; không mặc định rằng mọi server hoặc proxy sẽ hiểu request body của `GET`.
- Sau khi nhận đủ byte dữ liệu và xử lý `Content-Encoding` (nếu có), ứng dụng mới diễn giải JSON/HTML/hình ảnh theo `Content-Type`.

### 4.4. Header section, body và trailer có ở cả hai loại thông điệp

Trong HTTP/1.1, dòng trống `CRLF CRLF` phân tách **header section** khỏi message body, nhưng **không đồng nghĩa** đọc đến khi gặp dòng trống tiếp theo là hết body. Ranh giới body phải theo quy tắc framing (ví dụ độ dài byte, transfer coding hoặc các ngoại lệ của status/method).

`Content-Length` biểu thị số **byte**, không phải số ký tự Unicode hay số phần tử JSON. `Transfer-Encoding: chunked` là cách phân định message body trong HTTP/1.1; các dòng kích thước chunk **không phải nội dung ứng dụng**. HTTP/2/3 dùng framing riêng, không dùng `Transfer-Encoding: chunked`. Một số message có **trailer fields** xuất hiện sau content; đây vẫn là trường HTTP, không phải nội dung phụ mới.

Nếu một parser nhầm request/response body boundary, nó có thể đọc thiếu, chờ mãi hoặc vô tình ghép byte của thông điệp khác. Đây là lỗi lớp truyền tải/framing, cần phân biệt với lỗi API trả sai JSON.

## 5. Đối chiếu request–response trong ba tình huống thực tế

### Tình huống A — Content negotiation: đề nghị và kết quả

**Request:**

```http
GET /guide HTTP/1.1
Host: docs.example.test
Accept: application/json
Accept-Language: vi

```

**Response có thể xảy ra:**

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept-Language

{"title":"Huong dan"}
```

`Accept` và `Accept-Language` trong request biểu thị **ưu tiên của client**; `Content-Type` và `Content-Language` trong response cho biết **biểu diễn thực tế** được chọn. `Vary` hướng dẫn cache rằng response có thể thay đổi theo header của request. Nếu server không có representation đáp ứng và không chọn cách khác phù hợp, nó có thể trả `406 Not Acceptable`. Không giả định server bắt buộc phải chọn đúng ưu tiên cao nhất của client trong mọi tình huống.

### Tình huống B — Conditional request và cache: gửi điều kiện, nhận `304`

**Request:**

```http
GET /catalog HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v4"

```

**Response:**

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v4"
Cache-Control: max-age=120

```

`If-None-Match` là **request field** đưa điều kiện; `304` là **response status**; `ETag` và `Cache-Control` bổ sung metadata cho cache. **Response `304` không có content**: client/cache có thể sử dụng biểu diễn đã lưu phù hợp sau khi áp dụng các quy tắc cache. Đừng cố parse `304` thành JSON rỗng rồi coi là lỗi.

### Tình huống C — Redirect: response chỉ dẫn request tiếp theo

**Request:**

```http
GET /old-path HTTP/1.1
Host: app.example.test

```

**Response:**

```http
HTTP/1.1 301 Moved Permanently
Location: /new-path
Content-Length: 0

```

`301` là status của **response hiện tại**; `Location` cung cấp địa chỉ cho một **request tiếp theo** nếu client chọn làm theo redirect. `Location` **không phải request target của response**: response không có method/target độc lập. Khi theo redirect, client tạo một request mới.

Các status redirect không đồng nhất về xử lý method: `303 See Other` thường hướng client tới thao tác truy xuất (như `GET`); `307 Temporary Redirect` và `308 Permanent Redirect` yêu cầu giữ nguyên method ở request tự động tiếp theo. Điều này đặc biệt quan trọng với request có content như `POST`.

## 6. Quy trình đọc log để phân biệt hai loại thông điệp

Giả sử công cụ phát triển trình duyệt hiển thị:

```text
Request Method: POST
Request URL: https://api.example.test/orders
Request Headers:
  Accept: application/json
  Content-Type: application/json
Request Payload:
  {"sku":"B7","qty":2}

Response Status: 201
Response Headers:
  Location: /orders/93
  Content-Type: application/json
Response Body:
  {"orderId":93}
```

Đây là **bản trình bày lại** của công cụ, không nhất thiết là các byte thô truyền qua mạng. Khi điều tra một giao dịch:

1. **Chọn đúng request**: xác định method, URL, phiên bản giao thức, đích và các request header quan trọng.
2. **Kiểm tra request content**: nó có được gửi không, có đủ byte, có khớp `Content-Type` và hợp đồng API không?
3. **Đọc response status trước**: `2xx`, `3xx`, `4xx` và `5xx` báo nhóm kết quả khác nhau. `100 Continue` không phải câu trả lời cuối cùng.
4. **Đọc response fields**: `Location` cho redirect/tài nguyên tạo mới; `Content-Type` cho định dạng; `ETag`/`Cache-Control` cho cache; `WWW-Authenticate` cho thử thách xác thực.
5. **Xác định có response content hợp lệ hay không**: chú ý `HEAD`, `1xx`, `204`, `304` và `CONNECT`. Nếu có, giải mã đúng trước khi parse nội dung ứng dụng.
6. **Nếu thông điệp bị cắt hoặc treo**: kiểm tra độ dài byte, framing, stream, kết nối và lỗi transport; không quy mọi lỗi về JSON hoặc status code.

| Dấu hiệu khi debug | Thành phần cần soi | Vì sao |
| --- | --- | --- |
| API vô tình gọi sai thao tác | **Request method**, request target | Method/đích xác định ý định ban đầu |
| Server trả `405 Method Not Allowed` | Request method và response `Allow` | Response bác bỏ method đối với tài nguyên đó |
| Server trả `415 Unsupported Media Type` | Request `Content-Type` và payload | Server không hỗ trợ định dạng dữ liệu gửi lên |
| Client parse JSON nhưng nhận HTML | Request `Accept`, response `Content-Type`, response content | Kiểu mong đợi và kiểu thực tế khác nhau |
| Client luôn tải lại tài nguyên | Request `If-None-Match`, response `ETag`/`Cache-Control`/`Vary` | Cache validator, chính sách hoặc biến thể chưa khớp |
| Client bị chuyển hướng sai | Response status `3xx` và `Location`, request tiếp theo | Redirect diễn ra qua nhiều cặp request–response |
| Treo khi đọc body | Framing HTTP/1.1, stream HTTP/2/3, byte count | Phải xác định đúng điểm kết thúc thông điệp |

## 7. Những nhầm lẫn cần tránh

**Nhầm lẫn 1 — “Response cũng phải có URL/method như request.”** Sai: response có status; nó gắn với request trước đó theo ngữ cảnh giao tiếp. `Location` không phải method/target của response.

**Nhầm lẫn 2 — “`Accept` và `Content-Type` giống nhau.”** Sai: `Accept` nêu điều client chấp nhận từ response; `Content-Type` nêu kiểu dữ liệu gắn với thông điệp chứa field đó (request hoặc response).

**Nhầm lẫn 3 — “Mọi response thành công đều có body.”** Sai: response `204` không mang content; response cho `HEAD` không mang content kể cả khi metadata mô tả dữ liệu của `GET`.

**Nhầm lẫn 4 — “`404` nằm trong response body.”** Sai: `404` là status code thuộc thông tin điều khiển của response; body lỗi, nếu có, chỉ bổ sung mô tả.

**Nhầm lẫn 5 — “`Content-Length` là số ký tự JSON.”** Sai: nó tính theo byte và tuân thủ quy tắc framing/semantics; Unicode có thể cần nhiều byte cho một ký tự.

**Nhầm lẫn 6 — “Dòng đầu HTTP/1.1 tồn tại nguyên dạng trong HTTP/2/3.”** Sai: HTTP/2/3 dùng pseudo-header và frame/stream, nhưng vẫn có ngữ nghĩa request method/target và response status tương ứng.

## 8. Tự kiểm tra

**Câu 1.** Cho hai dòng sau, hãy xác định dòng nào là request, dòng nào là response:

```http
PATCH /profile HTTP/1.1
HTTP/1.1 204 No Content
```

**Đáp án:** Dòng đầu là **request line** có method `PATCH` và target `/profile`; dòng sau là **status line** của response với status `204`. Khi là thông điệp thực, chúng thuộc hai message khác nhau và phải đi kèm các phần còn lại/phân định phù hợp.

**Câu 2.** Request chứa `Accept: application/json` và `Content-Type: text/plain`. Có tự mâu thuẫn không?

**Đáp án:** Không. Client đang gửi dữ liệu `text/plain` và đề nghị server trả `application/json`; server có thể chấp nhận hay từ chối định dạng request.

**Câu 3.** Response cho `HEAD /report` có `Content-Length: 10000`. Client có đọc 10.000 byte response content không?

**Đáp án:** Không. Response `HEAD` **không có content**. Metadata độ dài có thể mô tả response `GET` tương ứng.

**Câu 4.** Response `304 Not Modified` không có JSON body. Đây có phải lỗi truyền tải không?

**Đáp án:** Không. `304` theo chuẩn **không chứa content**. Cần kiểm tra cache/validator để hiểu cách sử dụng biểu diễn đã lưu.

**Câu 5.** Trong HTTP/2, đâu là dấu hiệu rõ nhất phân biệt thông điệp request và response ở phần điều khiển?

**Đáp án:** Request thông thường mang `:method` cùng pseudo-header xác định đích; response mang `:status`. Cả hai được trao đổi trong cùng stream ứng với request đó.

## Ghi nhớ cuối bài

- **Request = method + tài nguyên đích + request fields + content tùy chọn.**
- **Response = status code + response fields + content tùy điều kiện.**
- Cả hai có thể dùng các trường chung như `Content-Type` hoặc `Content-Length`; **vai trò được xác định theo loại thông điệp, method và status**.
- Không được nhầm header điều kiện/ưu tiên của request với metadata/kết quả của response. Cache, redirect, content negotiation và lỗi framing đều dễ hiểu hơn khi phân tách đúng.
- HTTP/1.1 biểu diễn phần điều khiển bằng các dòng đầu dạng text; HTTP/2/3 dùng pseudo-header và framing khác, nhưng **ngữ nghĩa request–response không thay đổi**.

### Tham khảo chuẩn

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP messages, request/response control data, fields, content, method, status và redirect.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request line, status line, message framing và transfer coding.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-header fields, stream, HEADERS/DATA frames.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): biểu diễn HTTP message trên QUIC.
