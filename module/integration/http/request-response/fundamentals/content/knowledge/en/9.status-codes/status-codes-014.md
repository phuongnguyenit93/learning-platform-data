# Chọn hành vi xử lý theo mã trạng thái, phương thức và hợp đồng cụ thể

Khi xây dựng HTTP client hoặc API server, một câu lệnh kiểu “`status < 400` thì thành công, còn lại thì thử lại” **không đủ đúng**. `202 Accepted` chỉ có nghĩa công việc đã được tiếp nhận, chưa xác nhận hoàn tất; `204 No Content` thành công nhưng không có body để parse; `304 Not Modified` yêu cầu tái sử dụng biểu diễn đã lưu; `409 Conflict`, `412 Precondition Failed` và `422 Unprocessable Content` đều có thể khiến thao tác ghi bị từ chối nhưng cách sửa khác nhau. Ngay cả cùng một status `503 Service Unavailable`, quyết định retry một `GET` và một `POST` tạo thanh toán **không thể giống nhau**.

Bài này hệ thống hóa cách đọc HTTP response trong chương **Mã trạng thái** của mô-đun **HTTP request–response fundamentals**. Mục tiêu là chọn hành vi client–server dựa trên **ba trụ cột**:

1. **HTTP status code:** Server/proxy đã phát tín hiệu kết quả gì?
2. **HTTP method và request:** Request muốn truy xuất, tạo, thay thế, xóa, cập nhật từng phần, kiểm tra metadata hay thực hiện một tác vụ?
3. **Hợp đồng API cụ thể:** Endpoint quy định body, headers, redirect, xác thực, idempotency, retry, versioning, cache và trạng thái nghiệp vụ như thế nào?

Đồng thời, mỗi quyết định cần đặt trong toàn bộ hành trình **URL → request method/headers/body → HTTP version/connection → response status/headers/body → cache/redirect/retry**. Các ví dụ dùng miền `example.test` chỉ để minh họa, không phải API thật.

> **Nguyên tắc trung tâm:** **Không suy ra hành động tiếp theo chỉ từ một con số status.** Hãy xác minh **có nhận HTTP response hay không**, đọc **method + headers + body**, sau đó áp dụng **quy tắc HTTP và hợp đồng endpoint**.

## 1. Mô hình quyết định năm câu hỏi

Một HTTP client đáng tin cậy có thể lần lượt hỏi:

| Câu hỏi | Thông tin cần quan sát | Vì sao quan trọng? |
|---|---|---|
| **1. Có HTTP response thật chưa?** | Status line hoặc `:status`, lỗi DNS/TLS/TCP/timeout | Không có status thì không được tự gán `408`/`500`/`504` |
| **2. Request được gửi để làm gì?** | Method, URL, body, tính safe/idempotent, điều kiện gửi | Quyết định retry và tác dụng phụ |
| **3. Mã trạng thái xác nhận điều gì?** | `1xx`, `2xx`, `3xx`, `4xx`, `5xx` và mã cụ thể | `202` chưa hoàn tất; `304` không phải redirect |
| **4. Headers/body quy định bước tiếp nào?** | `Location`, `ETag`, `Retry-After`, `WWW-Authenticate`, `Allow`, `Content-Range`, `Content-Type` | Tránh thiếu thông tin hoặc parse sai body |
| **5. Hợp đồng endpoint có quy định riêng gì?** | Job monitor, schema lỗi, idempotency key, version, rate limit, quyền, cache | HTTP không tự mô tả mọi trạng thái nghiệp vụ |

### Sơ đồ tổng quát

```mermaid
flowchart TD
    A["Gửi HTTP request"] --> B{"Nhận response có status hợp lệ?"}
    B -->|"Không"| C["Lỗi truyền tải/chính sách: DNS, TLS, timeout, CORS, reset"]
    C --> D{"Method và thao tác có retry an toàn không?"}
    B -->|"Có"| E{"Mã trạng thái cụ thể?"}
    E -->|"1xx"| F["Thông tin trung gian; tiếp tục giao thức"]
    E -->|"2xx"| G["Đọc ngữ nghĩa hoàn tất/tiếp nhận và body"]
    E -->|"3xx"| H["Redirect hoặc xác thực cache theo mã"]
    E -->|"4xx"| I["Sửa request, auth, điều kiện, rate limit..."]
    E -->|"5xx"| J["Xác định tầng lỗi, retry có điều kiện"]
    G --> K["Áp dụng method + API contract"]
    H --> K
    I --> K
    J --> K
    D --> K
```

Sơ đồ là **mô hình xử lý ứng dụng**, không phải thuật toán bắt buộc mà mọi thư viện HTTP phải triển khai. Một browser có thể đã theo redirect, tự xử lý `304` hoặc áp dụng CORS trước khi JavaScript nhìn thấy response.

## 2. HTTP method quyết định mức an toàn của hành động

Trước khi phản ứng với status, hãy xác định request đã gửi bằng **method nào** và có thể có **tác dụng phụ** ra sao.

| Method | Ý định chính | Safe theo HTTP? | Idempotent theo HTTP? | Điều cần nhớ |
|---|---|---|---|---|
| **`GET`** | Lấy biểu diễn/tài nguyên | Có | Có | Dùng với cache, conditional request và `Range`; không thiết kế `GET` để tạo đơn |
| **`HEAD`** | Lấy headers tương ứng mà không nhận body | Có | Có | Dù status gì, response không có content body |
| **`OPTIONS`** | Hỏi khả năng/tùy chọn giao tiếp | Có | Có | Thường thấy trong CORS preflight, không tự cấp quyền |
| **`POST`** | Gửi dữ liệu để tài nguyên đích xử lý | Không | **Không mặc định** | Có thể tạo đơn, thanh toán, job; cần bảo vệ khi retry |
| **`PUT`** | Tạo/thay thế trạng thái tài nguyên đích | Không | Có | Hiệu ứng dự định lặp lại tương đương; nên dùng `If-Match` nếu sửa phiên bản |
| **`DELETE`** | Yêu cầu xóa liên kết/tài nguyên ở đích | Không | Có | Lần đầu `204`, lần sau `404` vẫn có thể idempotent |
| **`PATCH`** | Áp dụng bộ thay đổi một phần | Không | **Không mặc định** | Tính idempotent phụ thuộc dạng patch và hợp đồng |

**Safe** nghĩa là client không yêu cầu thay đổi trạng thái do hành động của mình. **Idempotent** nghĩa là hiệu ứng dự định của nhiều request giống nhau tương đương một lần. Hai khái niệm khác nhau: `PUT` và `DELETE` idempotent nhưng không safe.

### Idempotent không đồng nghĩa response giống nhau

Ví dụ:

```http
DELETE /api/items/42 HTTP/1.1
Host: api.example.test

```

Lần đầu có thể nhận `204 No Content`. Lần hai có thể nhận `404 Not Found`. Trạng thái cuối vẫn là “mục 42 không còn tồn tại”, nên khác biệt response **không tự làm mất tính idempotent của method**.

### Method chỉ là một phần của hợp đồng

Không được kết luận rằng **mọi `POST` đều tạo tài nguyên** hoặc **mọi `PUT` đều trả `204`**. `POST /reports/search` có thể là một endpoint truy vấn phức tạp; `POST /orders` có thể trả `201 Created`; `POST /exports` có thể trả `202 Accepted` để chạy bất đồng bộ. Hành động client phụ thuộc **hợp đồng cụ thể**.

## 3. Bảng quyết định theo status × method × bước tiếp theo

Đây là bảng dùng khi đọc log, thiết kế client hoặc review API. Các lựa chọn là **hướng xử lý phổ biến**, không thay thế quy tắc/hợp đồng của từng endpoint.

| Status | Request tiêu biểu | Ý nghĩa cần giữ | Hành động client thường phù hợp |
|---|---|---|---|
| **`100 Continue`** | `POST`/`PUT` có `Expect: 100-continue` | Server cho phép tiếp tục gửi request body | Tiếp tục gửi body; chờ final response |
| **`101 Switching Protocols`** | Request nâng cấp kết nối HTTP/1.1 phù hợp | Server chấp nhận chuyển giao thức | Chuyển sang giao thức đã đàm phán |
| **`103 Early Hints`** | `GET` trang web | Gợi ý tài nguyên có thể tải sớm | Xử lý hints nếu client hỗ trợ; vẫn chờ final response |
| **`200 OK`** | `GET`, `POST` hoặc `PUT` | Request đã thành công; ý nghĩa body theo method/API | Đọc representation/metadata đúng contract |
| **`201 Created`** | `POST`, `PUT` | Đã tạo một hoặc nhiều tài nguyên | Xem `Location` nếu có; không tự hiểu là redirect |
| **`202 Accepted`** | `POST` tạo job | Chỉ mới được tiếp nhận; chưa xác nhận xong | Theo dõi job/status monitor theo API |
| **`204 No Content`** | `DELETE`, `PUT` | Thành công nhưng không có response content | Không gọi JSON parser trên body rỗng |
| **`206 Partial Content`** | `GET` với `Range` | Đã trả một hoặc nhiều phần của representation | Kiểm tra `Content-Range` và validator trước khi ghép |
| **`301`/`302`** | `GET`; có thể cả `POST` | Redirect lâu dài/tạm thời; `POST` có thể đổi thành `GET` | Theo `Location` với chính sách method và bảo mật |
| **`303 See Other`** | `POST` form | Xem tài nguyên kết quả bằng request truy xuất | Thường `GET` tới `Location` |
| **`307`/`308`** | `POST`/`PUT` | Redirect giữ nguyên method; tạm/lâu dài | Chỉ phát lại method/body nếu an toàn và có thể phát lại |
| **`304 Not Modified`** | Conditional `GET`/`HEAD` | Bản đã lưu tiếp tục dùng được | Dùng body cache đã có, cập nhật metadata |
| **`400 Bad Request`** | Bất kỳ | Request lỗi cú pháp/cấu trúc hoặc vấn đề client tổng quát | Sửa request theo thông tin lỗi |
| **`401 Unauthorized`** | Request cần HTTP auth | Thiếu credential hợp lệ | Đọc `WWW-Authenticate`, xác thực lại có giới hạn |
| **`403 Forbidden`** | Request đã bị từ chối theo chính sách | Không được thực hiện | Không retry mù quáng; xét quyền/chính sách |
| **`404 Not Found`** | `GET` một ID | Không tìm thấy hoặc không tiết lộ | Kiểm tra URL, quyền và trạng thái tài nguyên |
| **`405 Method Not Allowed`** | `PATCH` trên tài nguyên chỉ cho `GET` | Method không được tài nguyên hỗ trợ | Đọc `Allow`; không tự đổi sang method khác |
| **`408 Request Timeout`** | Request truyền không hoàn chỉnh kịp | Server không nhận đủ request trong thời gian chờ | Kiểm tra connection/body; retry chỉ khi an toàn |
| **`409 Conflict`** | `PUT`/`POST` xung đột trạng thái | Thao tác xung đột trạng thái hiện tại | Giải quyết xung đột theo API |
| **`410 Gone`** | `GET` tài nguyên đã rút bỏ | Không còn khả dụng, nhiều khả năng lâu dài | Ngừng dùng URL cũ, tìm thay thế nếu có |
| **`412 Precondition Failed`** | `PUT` với `If-Match` cũ | Điều kiện HTTP đã gửi không thỏa | Tải lại, so sánh/merge, tránh ghi đè |
| **`413 Content Too Large`** | Upload | Request content vượt giới hạn | Giảm kích thước/chọn upload được hỗ trợ |
| **`414 URI Too Long`** | `GET` query dài | URI vượt giới hạn | Rút ngắn URL hoặc thiết kế request khác |
| **`415 Unsupported Media Type`** | `POST` body sai format | Media type/content coding request không hỗ trợ | Sửa `Content-Type`, `Content-Encoding` và body |
| **`416 Range Not Satisfiable`** | `GET` với `Range` | Tập range không đáp ứng hoặc bị từ chối | Đọc `Content-Range`, kiểm tra offset và phiên bản |
| **`422 Unprocessable Content`** | `POST` JSON hợp lệ | Chỉ dẫn trong content không thể xử lý | Sửa dữ liệu/nghiệp vụ theo error details |
| **`428 Precondition Required`** | `PUT` thiếu `If-Match` | Server yêu cầu request có điều kiện | Lấy validator và gửi precondition |
| **`429 Too Many Requests`** | Nhiều request dồn dập | Vượt giới hạn rate/quota | Chờ `Retry-After` nếu có; backoff, giảm nhịp |
| **`500 Internal Server Error`** | Bất kỳ | Server gặp điều kiện bất ngờ | Ghi nhận/tra cứu outcome; retry rất thận trọng |
| **`501 Not Implemented`** | Method/chức năng chưa hỗ trợ | Server thiếu khả năng cần thiết | Không retry y nguyên vô hạn |
| **`502 Bad Gateway`** | Qua gateway | Upstream trả response không hợp lệ | Retry có giới hạn nếu method cho phép; kiểm tra gateway |
| **`503 Service Unavailable`** | Bất kỳ | Dịch vụ tạm chưa sẵn sàng | Xem `Retry-After`, giảm tải, backoff |
| **`504 Gateway Timeout`** | Qua gateway | Chưa nhận kịp upstream response | Kiểm tra outcome; retry có điều kiện, nhất là với `POST` |

Không cần học thuộc mọi hàng cùng lúc. Hãy **nhóm theo hành động tiếp theo**: parse thành công, theo dõi async, chuyển hướng, dùng cache, sửa request, xác thực, xử lý điều kiện, giới hạn tần suất hoặc ứng phó lỗi máy chủ.

## 4. Nhóm `1xx`: thông tin trung gian không phải kết quả cuối

Status **`1xx Informational`** cho biết request/connection đang ở một bước trung gian.

### `100 Continue`

```http
POST /api/uploads HTTP/1.1
Host: files.example.test
Expect: 100-continue
Content-Type: application/octet-stream
Content-Length: 10485760

```

Server có thể trả:

```http
HTTP/1.1 100 Continue

```

Client sau đó tiếp tục gửi body rồi chờ **final response** như `201`, `413`, `500`. `100` **không xác nhận upload thành công**. Nếu server phát response cuối trước, client có thể không cần gửi toàn bộ body.

### `101 Switching Protocols` và `103 Early Hints`

`101` trong ngữ cảnh HTTP/1.1 nâng cấp giao thức có thể chuyển connection sang giao thức đã thỏa thuận. `103 Early Hints` giúp báo trước thông tin như `Link` để client có thể chuẩn bị tài nguyên, nhưng response cuối vẫn có thể là `200`, `404` hoặc một mã khác.

**Quy tắc client:** Không dùng `1xx` như kết quả nghiệp vụ cuối; các thư viện HTTP cấp cao thường xử lý chúng bên dưới giao diện ứng dụng.

## 5. Nhóm `2xx`: “thành công” vẫn cần đọc mức hoàn tất và body

Hãy phân biệt **đã hoàn tất**, **đã tạo**, **chỉ được tiếp nhận** và **chỉ trả một phần**.

### `200 OK`: đọc kết quả theo method và media type

```http
GET /api/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-42-v7"
Cache-Control: private, max-age=60

{"id":42,"name":"Bút mực"}
```

Client có thể parse JSON **nếu response thực sự có content JSON hợp lệ**, rồi lưu metadata theo chính sách cache. Với `HEAD`, response `200` **không có body** dù headers tương tự `GET`. Với `POST`, body `200` có thể là kết quả xử lý chứ không nhất thiết là biểu diễn của tài nguyên đích.

### `201 Created`: xác nhận tài nguyên đã tạo

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"productId":42,"quantity":1}
```

```http
HTTP/1.1 201 Created
Location: /api/orders/481
Content-Type: application/json

{"id":481,"state":"created"}
```

`Location` ở `201` xác định tài nguyên chính mới được tạo khi được cung cấp; **không phải một lệnh redirect** như `303`. Client có thể lưu ID/URI và trạng thái ứng dụng. Đừng luôn gọi `fetch(response.headers.get('Location'))` nếu hợp đồng không yêu cầu lấy thêm dữ liệu.

### `202 Accepted`: chưa chắc tác vụ đã hoàn tất

```http
POST /api/exports HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"reportId":42,"format":"csv"}
```

```http
HTTP/1.1 202 Accepted
Location: /api/jobs/job-481
Content-Type: application/json
Retry-After: 3

{"jobId":"job-481","state":"queued"}
```

`202` **không bảo đảm job sẽ thành công**, và HTTP không định nghĩa một cơ chế theo dõi bắt buộc. Ví dụ dùng `Location` cho status monitor và `Retry-After` để hướng dẫn polling là **hợp đồng API minh họa**. Client phải xem tài liệu endpoint, không giả định mọi `202` có `Location`, JSON hoặc `Retry-After`.

Client có thể theo dõi:

```http
GET /api/jobs/job-481 HTTP/1.1
Host: api.example.test

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"jobId":"job-481","state":"running"}
```

Sau đó `state` có thể trở thành `succeeded`, `failed` hoặc `cancelled` tùy API. **HTTP `200` của status-monitor không có nghĩa job đã thành công**; trạng thái nghiệp vụ nằm trong body.

### `204 No Content` và `205 Reset Content`

`204` xác nhận thao tác thành công **mà không có response body**:

```http
HTTP/1.1 204 No Content
ETag: "document-v8"

```

Client không được gọi `response.json()` một cách vô điều kiện trên `204`. `205 Reset Content` cũng không có content, nhưng còn mang ý nghĩa đề nghị user agent **đặt lại chế độ xem/biểu mẫu nhập liệu** đã tạo ra request, khi phù hợp. Nó không đơn giản là tên khác của `204`.

### `206 Partial Content`

`206` dành cho kết quả một hoặc nhiều byte ranges của **`GET`** khi server đáp ứng yêu cầu `Range`:

```http
GET /files/manual.pdf HTTP/1.1
Host: static.example.test
Range: bytes=0-99

```

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 0-99/1000
Content-Type: application/pdf
Content-Length: 100

[100 byte đầu của file — chỉ là ký hiệu minh họa]
```

Client tải một phần tệp cần kiểm tra **`Content-Range`, ETag mạnh/`If-Range`, content coding và tổng độ dài**. Không kết luận tệp đầy đủ chỉ vì `response.ok` trả `true` với `206`.

## 6. Nhóm `3xx`: redirect, `304` và các bước tiếp theo

### Phân biệt redirect theo method và tính lâu dài

| Mã | URI mới lâu dài/tạm thời? | Khi tự theo từ `POST`, method/body xử lý ra sao? |
|---|---|---|
| **`301 Moved Permanently`** | Lâu dài | User agent **có thể** đổi `POST` thành `GET` |
| **`302 Found`** | Tạm thời | User agent **có thể** đổi `POST` thành `GET` |
| **`303 See Other`** | Tài nguyên khác để xem kết quả | Thường tạo request **`GET`**; với `HEAD` vẫn dùng `HEAD` |
| **`307 Temporary Redirect`** | Tạm thời | Khi tự theo, **không đổi method**; cần phát lại body phù hợp |
| **`308 Permanent Redirect`** | Lâu dài | Khi tự theo, **không đổi method**; cần phát lại body phù hợp |

Ví dụ dùng **Post/Redirect/Get**:

```http
POST /checkout HTTP/1.1
Host: shop.example.test
Content-Type: application/x-www-form-urlencoded

sku=book-42&quantity=1
```

```http
HTTP/1.1 303 See Other
Location: /orders/481/confirmation
Content-Length: 0

```

Client có thể gửi `GET /orders/481/confirmation` để xem kết quả; refresh trang xác nhận thường không gửi lại `POST`. Tuy nhiên, **mẫu PRG không tự chống mọi trường hợp tạo trùng** nếu client gửi form nhiều lần hoặc mất response.

### Tại sao không tự động theo mọi `Location`?

`Location` phải được phân giải (URI tương đối hoặc tuyệt đối), kiểm tra origin/scheme và giới hạn vòng lặp. Nếu `307`/`308` đưa một `POST` có body nhạy cảm sang host lạ, việc phát lại body có thể làm lộ dữ liệu. Client không bắt buộc phải theo redirect, và stream body có thể **không phát lại được**.

**Không coi `Location` của `201` là redirect**, cũng không coi `301`/`302` là cam kết bảo toàn `POST`. Trong browser, `fetch` thường tự theo redirect và ứng dụng chỉ thấy **status cuối**.

### `304 Not Modified`: không phải redirect

Nếu client đã lưu `ETag: "css-v7"`:

```http
GET /assets/app.css HTTP/1.1
Host: static.example.test
If-None-Match: "css-v7"

```

Server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "css-v7"
Cache-Control: public, max-age=60

```

`304` **không có response body**. Cache dùng lại **body đã lưu**, cập nhật metadata theo HTTP caching. Nếu client không có bản body phù hợp, chỉ nhận `304` là **không đủ** để hiển thị tài nguyên. Trong browser, Fetch có thể cung cấp response hiệu dụng từ cache thay vì để code ứng dụng thấy `304` trực tiếp.

## 7. Nhóm `4xx`: phân loại trước khi quyết định sửa gì

Một phản hồi `4xx` cho biết vấn đề gắn với request/khả năng đáp ứng/chính sách theo ngữ nghĩa mã; **không có nghĩa client luôn tự sửa được vấn đề**. Đừng gom tất cả thành `"bad request"`.

### Lỗi cú pháp, kích thước, URI, media type và nội dung

| Mã | Lớp lỗi | Ví dụ | Hành động |
|---|---|---|---|
| **`400`** | Cấu trúc/cú pháp request | JSON `{"x":1 "y":2}` | Sửa serialization hoặc request syntax |
| **`413`** | Request content quá lớn | Upload 25 MiB, giới hạn 10 MiB | Giảm kích thước, dùng cơ chế upload hợp đồng hỗ trợ |
| **`414`** | URI quá dài | `GET /search?q=...` cực dài | Rút gọn query hoặc dùng endpoint khác |
| **`415`** | Request body media type/coding không hỗ trợ | Gửi `text/plain` tới API chỉ nhận JSON | Đổi cả `Content-Type` và body thực tế |
| **`422`** | Content parse được nhưng chỉ dẫn không xử lý được | `{"quantity":-3}` | Sửa giá trị hoặc quy tắc nghiệp vụ |

Với `415`, **`Content-Type` nói về body request gửi lên**; với `406 Not Acceptable`, **`Accept` nói về response muốn nhận**. Với `422`, API có thể mô tả lỗi validation theo trường; nhưng HTTP không quy định mọi lỗi trường phải trả `422` thay vì `400`.

### Xác thực và phân quyền: `401` / `403` / `404`

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Content-Length: 0

```

Response `401` từ server phải có ít nhất một **`WWW-Authenticate` challenge** phù hợp. Client có thể xác thực lại hoặc thay credential theo quy trình; **không retry vô hạn với cùng token hỏng**.

`403 Forbidden` thường diễn đạt server hiểu request nhưng từ chối thực hiện vì quyền/chính sách. `404 Not Found` có thể dùng để **che giấu sự tồn tại** của tài nguyên bị cấm. Do đó:

- `401`: xem lại authentication; challenge là tín hiệu quan trọng.
- `403`: xem quyền, scope, tenant, ownership và chính sách; refresh token không tự nâng quyền.
- `404`: xem URI, sự tồn tại **hoặc chính sách che giấu**; không khẳng định tài nguyên chưa từng tồn tại.

### Tài nguyên, method và trạng thái: `404` / `405` / `409` / `410`

```http
PATCH /api/articles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json

{"title":"Bản mới"}
```

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PUT
Content-Length: 0

```

**`405` bắt buộc có `Allow`** từ origin server để liệt kê method hiện được target resource hỗ trợ. `Allow` **không cấp quyền** cho caller. `409 Conflict` nói đến xung đột trạng thái tài nguyên theo hợp đồng; `410 Gone` nói tài nguyên không còn khả dụng và tình trạng **có khả năng lâu dài**.

### Khi nào không retry nguyên request `4xx`?

Trong đa số tình huống, lặp lại chính xác body/URL/headers bị từ chối sẽ gặp cùng lỗi: `400`, `401` với token hỏng, `403`, `404`, `405`, `409`, `412`, `413`, `415`, `422`, `428` đều thường cần **thay đổi thông tin đầu vào hoặc ngữ cảnh trước**. `408`/`429` có thể có chính sách retry đặc biệt, nhưng không tạo quyền thử lại vô hạn.

## 8. HTTP preconditions: `304`, `412` và `428` không thể xử lý như nhau

Một client cập nhật tài liệu cần bảo vệ khỏi **lost update** (ghi đè thay đổi của người khác). Giả sử nó đọc:

```http
HTTP/1.1 200 OK
ETag: "document-42-v5"
Content-Type: application/json

{"id":42,"title":"Bản v5"}
```

Sau đó gửi:

```http
PUT /api/documents/42 HTTP/1.1
Host: api.example.test
If-Match: "document-42-v5"
Content-Type: application/json

{"id":42,"title":"Bản sửa của người A"}
```

### Ba tình huống phân biệt

1. Server **yêu cầu `If-Match` nhưng request thiếu**: có thể trả **`428 Precondition Required`** theo chính sách API.
2. Request **có `If-Match` nhưng ETag hiện tại không khớp**: có thể trả **`412 Precondition Failed`**.
3. Request **có `If-Match` và điều kiện còn đúng**: có thể thực hiện cập nhật, trả **`200`** hoặc **`204`** theo hợp đồng.

```mermaid
sequenceDiagram
    participant A as Client A
    participant S as API Server
    participant B as Client B
    A->>S: GET /documents/42
    S-->>A: 200 + ETag "v5"
    B->>S: PUT + If-Match "v5"
    S-->>B: 204 (phiên bản thành "v6")
    A->>S: PUT + If-Match "v5"
    S-->>A: 412 Precondition Failed
    Note over A,S: A đọc lại và giải quyết xung đột
```

**`If-Match` dùng strong comparison**; strong ETag cụ thể giúp phân biệt phiên bản. `If-Match: *` chỉ kiểm tra có biểu diễn hiện tại, **không đủ để chống lost update** giữa các phiên bản của tài nguyên đang tồn tại. Server phải kiểm tra điều kiện và cập nhật một cách nhất quán/đủ nguyên tử theo cơ chế lưu trữ.

### `If-None-Match` và `304`

- Conditional `GET`/`HEAD` với `If-None-Match` khớp có thể nhận **`304 Not Modified`** và dùng lại bản lưu.
- `PUT` với `If-None-Match: *` khi tài nguyên đã tồn tại thường nhận **`412 Precondition Failed`**.
- `If-Range` không khớp khi gửi `Range` thường khiến server **bỏ qua range và trả bản đầy đủ `200`**, không tự sinh `412`.

**`428` không phải mặc định của mọi API**; RFC 6585 cho phép origin server yêu cầu conditional request. Hợp đồng phải nói rõ precondition nào được chấp nhận và cách lấy validator. Response **`428` không được lưu bởi cache**.

## 9. Byte ranges: `206` và `416` phải quản lý theo biểu diễn

Giả sử tệp dài **1.000 byte**, chỉ số từ 0 đến 999:

```http
GET /files/video.bin HTTP/1.1
Host: static.example.test
Range: bytes=500-999

```

Nếu server đáp ứng một range, response có thể là:

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 500-999/1000
Content-Type: application/octet-stream
Content-Length: 500

[500 byte nội dung — ký hiệu minh họa]
```

Client ghép dữ liệu cần đọc `Content-Range` và dùng validator để tránh nối hai phiên bản khác nhau. Nếu request là `Range: bytes=1000-` và không có range nào thỏa, server có thể trả:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

**`Content-Range: bytes */1000`** cho biết độ dài toàn bộ biểu diễn là 1.000 byte, **không nói đã truyền body 1.000 byte**. Một bộ nhiều range bất hợp lý cũng có thể bị từ chối. Đừng coi `416` tự chứng minh client đã tải đủ tệp; kiểm tra strong ETag/`If-Range`, content coding, tổng độ dài và offset.

## 10. Retry và timeout: phương thức + kết quả đã biết + idempotency

Trước khi retry, cần phân biệt **nhận được response báo lỗi** và **không biết request đã tới đâu**.

### Có HTTP response hay chỉ có lỗi kết nối?

| Quan sát | Client thực sự biết gì? | Hành động |
|---|---|---|
| Response `408` | Server phát status vì không nhận đủ request kịp | Kiểm tra đường truyền, khả năng gửi lại body, chính sách retry |
| Response `429` | Request đã vượt chính sách rate limit | Chờ `Retry-After` nếu có, giảm tốc |
| Response `500` | Server báo điều kiện lỗi trong xử lý | Không suy ra tác vụ ghi chưa thực hiện |
| Response `502` | Gateway báo upstream response không hợp lệ | Có thể retry an toàn sau backoff |
| Response `503` | Dịch vụ tạm chưa sẵn sàng | Xem `Retry-After`; tránh làm tăng tải |
| Response `504` | Gateway hết hạn chờ upstream | Upstream có thể vẫn xử lý; tra cứu outcome trước khi gửi lại thao tác |
| `TimeoutError`, TLS failure, reset trước headers | **Không có status HTTP được client quan sát** | Điều tra kết nối; outcome của thao tác ghi có thể không rõ |

`408` là **server không nhận đủ request message**, còn `504` là **gateway không nhận đủ response từ upstream kịp thời**. Đừng biến timeout của thư viện thành `408` hoặc `504` giả.

### Không có response nghĩa là chưa thực hiện thao tác?

**Không.** Ví dụ:

```text
Client POST /orders --> Gateway --> Order Service
                                   |
                                   +--> Ghi đơn hàng thành công
                                   |
                       Gateway timeout trước khi nhận response
Client thấy 504 hoặc chỉ thấy network timeout
```

Client **không thể xác định trạng thái nghiệp vụ chỉ từ timeout**. Với `POST`/`PATCH` có tác dụng phụ, cần hợp đồng hỗ trợ **idempotency key**, tra cứu ID giao dịch hoặc kiểm tra kết quả trước khi retry.

### Idempotency key là hợp đồng API, không phải “phép màu” của HTTP

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-submit-481

{"productId":42,"quantity":1}
```

Header trên là **ví dụ cơ chế ứng dụng lựa chọn**. Server phải định nghĩa key gắn với request nào, phạm vi theo user/tenant, thời hạn lưu và cách trả kết quả request trùng. Chỉ thêm header mà backend không triển khai thì **không chống tạo trùng**.

### Bảng retry định hướng

| Phản hồi | `GET` thông thường | `POST` tạo dữ liệu |
|---|---|---|
| `401` | Xác thực lại theo challenge, giới hạn lượt | Phải lấy credential mới; tránh phát lại khi outcome không chắc chắn |
| `403` | Không retry chỉ vì chờ thêm | Cần quyền/chính sách thay đổi |
| `404` | Không retry mù quáng; có thể chờ nếu API nói tài nguyên đang được tạo | Không mặc định retry |
| `409`/`412`/`422` | Đọc hướng dẫn lỗi hoặc đổi điều kiện | Giải quyết xung đột/sửa dữ liệu trước |
| `429` | Backoff, theo `Retry-After`, giới hạn quota | Chỉ retry khi hợp đồng đảm bảo an toàn và có quota |
| `500` | Cân nhắc backoff nếu lỗi tạm | Không mặc định retry, có thể đã ghi |
| `501` | Thường dừng hoặc đổi khả năng được hỗ trợ | Thường dừng |
| `502`/`503`/`504` | Có thể retry giới hạn, backoff | Chỉ khi idempotency/outcome được quản lý |

Quy tắc này **không cho phép retry vô hạn `GET`**: retry nhiều tầng có thể làm hệ thống quá tải. Cần tổng deadline, retry budget, giới hạn concurrency và jitter.

## 11. `Retry-After` và cách chờ sau `429`/`503`

`Retry-After` có thể có hai dạng hợp lệ:

```http
Retry-After: 45
```

Giá trị là **45 giây**, không phải mili-giây.

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Retry-After: Sun, 29 Nov 2026 09:02:00 GMT
```

Dạng thứ hai chỉ thời điểm HTTP-date: trong ví dụ là **09:02 GMT**, khoảng 2 phút kể từ `Date` được nêu. Client cần xét clock skew, thời gian truyền và có thể thêm độ trễ backoff để tránh tải đồng loạt.

**`429` không bắt buộc phải có `Retry-After`**, cũng không phải mọi `503` đều có. Nếu thiếu, dùng retry policy của ứng dụng; không suy ra “retry ngay”. Nếu một giá trị lớn bất thường vượt tổng deadline của ứng dụng, có thể báo chưa thể thử lại thay vì chờ vô hạn.

### Exponential backoff và jitter

```text
attempt=0: baseDelay = 1 giây
attempt=1: baseDelay = 2 giây
attempt=2: baseDelay = 4 giây
attempt=3: baseDelay = 8 giây

Giới hạn delay tối đa, ví dụ 30 giây.
Thêm jitter để tránh hàng nghìn client thử cùng thời điểm.
Nếu server yêu cầu Retry-After, không dùng jitter để thử sớm hơn thời gian đó.
```

Đây là **chính sách minh họa**, không phải thuật toán bắt buộc của RFC. Với nhiều worker dùng chung token hoặc quota, ưu tiên **queue/rate limiter dùng chung** thay vì để từng request retry độc lập.

## 12. Hợp đồng API quyết định hành vi ngoài ngữ nghĩa HTTP

HTTP quy định các đặc điểm chung, nhưng nhiều câu hỏi quan trọng chỉ được trả lời bởi **tài liệu endpoint**:

| Câu hỏi cần biết | HTTP nói được gì? | Hợp đồng API phải bổ sung gì? |
|---|---|---|
| `POST /exports` trả `202` | Request được tiếp nhận, chưa bảo đảm xong | Job ID, status URL, trạng thái `queued/running/succeeded/failed`, cách polling/webhook |
| `POST /orders` trả `201` | Đã tạo tài nguyên | Body/schema, URI kết quả, cách tra cứu đơn, chính sách trùng request |
| `PUT /documents/42` trả `428` | Thiếu precondition được yêu cầu | Cần `If-Match` hay điều kiện gì; cách lấy ETag |
| `PUT` trả `412` | Điều kiện HTTP không thỏa | Quy trình reload/merge/conflict UI |
| `POST` trả `422` | Nội dung đã hiểu nhưng không xử lý được | Error code, tên trường, quy tắc nghiệp vụ |
| `GET` trả `429` | Vượt rate limit | Hạn mức theo token/IP/user, retry budget, quota reset |
| `GET` trả `404` | Không tìm thấy hoặc bị che giấu | Có eventual consistency không, TTL, khả năng tạo sau |
| `GET` trả `206` | Một phần biểu diễn đã được trả | Quy tắc resume, strong validator, content coding |
| `503` có `Retry-After` | Hướng dẫn thời gian chờ | Có endpoint khác/fallback, SLA, retry tối đa không |

**Đừng tự đặt contract từ tên status:** `202` không mặc nhiên có endpoint `/status`; `401` không mặc nhiên có refresh token; `422` không mặc nhiên trả trường `errors`; `201` không bắt buộc có body JSON. Nếu API không cung cấp đủ thông tin để quyết định an toàn, client nên **dừng hoặc hiển thị trạng thái chưa xác định**, không tự đoán.

### Ví dụ: phân biệt trạng thái HTTP và trạng thái nghiệp vụ

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"jobId":"job-481","state":"failed","reason":"Source file unavailable"}
```

`200 OK` nghĩa là request **đọc trạng thái job** thành công, **không phải job đã hoàn thành thành công**. Client phải kiểm tra `state` theo hợp đồng và xử lý `failed` khác `succeeded`.

## 13. Response body: khi nào được parse và khi nào không?

Không phải mọi response có status thành công đều mang body; cũng không phải mọi error response có JSON.

### Những trường hợp không được giả định có response body

- **`HEAD`:** Không có response content body, kể cả status cuối là `200`, `404` hoặc `500`.
- **`1xx`:** Informational response không có content body theo framing HTTP.
- **`204 No Content`** và **`205 Reset Content`:** Không có response content.
- **`304 Not Modified`:** Không có response content; chỉ dùng lại body đã cache.
- Một số response `4xx`/`5xx` có thể gửi **body rỗng** theo hợp đồng.

Với `206`, body thường chỉ là **một phần biểu diễn**; không được parse như tệp hoàn chỉnh nếu chưa ghép đúng.

### `Content-Type` và parsing

```http
HTTP/1.1 503 Service Unavailable
Content-Type: text/html; charset=utf-8

<!doctype html><html><body>Bảo trì</body></html>
```

Nếu HTTP client luôn gọi JSON parser trên mọi response lỗi, nó có thể phát sinh **lỗi parse thứ cấp** và che mất status gốc `503`. Nên kiểm tra `Content-Type`, body có rỗng không, rồi mới parse định dạng đã được hợp đồng hỗ trợ.

### Problem Details cho API

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-order",
  "title": "Unprocessable Content",
  "status": 422,
  "detail": "Số lượng phải lớn hơn 0.",
  "errors": [{"field":"quantity","code":"MUST_BE_POSITIVE"}]
}
```

RFC 9457 mô tả **`application/problem+json`** với các members phổ biến như `type`, `title`, `status`, `detail` và `instance`. `errors` ở ví dụ là **extension do API định nghĩa**, không bắt buộc. Không công bố stack trace, token, SQL hay thông tin nhạy cảm trong response lỗi.

## 14. Cache và conditional requests thay đổi điều client quan sát

Cache có thể giúp client tránh request mạng, tạo conditional request hoặc dùng representation cũ theo chính sách. Khi debug, hãy phân biệt:

1. **Cache hit fresh:** Trả body đã lưu, **không có HTTP request mới đến origin**.
2. **Revalidation:** Gửi `If-None-Match` hoặc `If-Modified-Since`, có thể nhận `304` rồi dùng body đã lưu.
3. **Cache miss/representation thay đổi:** Nhận `200` với body mới.
4. **Proxy/CDN response:** Status ứng dụng nhìn thấy có thể khác status mà origin từng trả cho cache.

### Một số quy tắc quan trọng

| Header/status | Hành vi cần chú ý |
|---|---|
| `ETag` | Validator của representation; có thể dùng trong `If-None-Match` hoặc `If-Match` |
| `Last-Modified` | Timestamp làm validator khi phù hợp |
| `Vary: Accept-Encoding` | Cache phải xét biến thể representation theo request header liên quan |
| `Cache-Control: max-age=60` | Độ mới của response theo quy tắc freshness |
| `Cache-Control: no-cache` | Có thể lưu, nhưng phải revalidate trước khi dùng lại theo quy tắc |
| `Cache-Control: no-store` | Không lưu request/response theo những quy tắc áp dụng |
| `Cache-Control: private` | Chỉ dành cho cache cá nhân theo điều kiện thích hợp; không phải `no-store` |
| `301` / `308` | Có thể cache heuristically khi điều kiện cho phép; chuyển hướng dài hạn cần thận trọng |
| `404` / `405` / `410` / `501` | Nằm trong các status có thể cache heuristically khi điều kiện phù hợp |
| `428` / `429` | RFC 6585 quy định response của các mã này **không được lưu bởi cache** |

**Không kết luận mọi `4xx`/`5xx` đều không cache**, cũng không kết luận status “vĩnh viễn” sẽ tồn tại mãi trong cache. Method, directives, freshness, auth và cache type cùng quyết định khả năng lưu và dùng lại.

### Bảo mật khi lưu response theo người dùng

Response có dữ liệu cá nhân có thể phụ thuộc session, `Authorization`, tenant hoặc cookies. Cache dùng chung phải tuân thủ những giới hạn đặc biệt đối với request có `Authorization`; `Vary` không thay thế kiểm tra quyền. Với API nhạy cảm, lựa chọn `Cache-Control: private` hoặc `no-store` phải dựa trên dữ liệu và mô hình bảo mật cụ thể.

## 15. Redirect và CORS: hành vi HTTP client có thể diễn ra trước code ứng dụng

### Redirect tự động

Trình duyệt và nhiều thư viện HTTP có thể tự theo `301`/`302`/`303`/`307`/`308`. Ứng dụng chỉ thấy status **cuối cùng**; `Response.redirected` có thể cho biết redirect đã xảy ra, nhưng khi đó request tới đích đã được phát đi.

Không dùng `Response.redirected` làm cơ chế bảo vệ dữ liệu nhạy cảm. Nếu cần ngăn redirect, browser `fetch` có chế độ `redirect: 'error'`; còn HTTP client phía server có thể tắt auto-follow, đọc `Location`, **xác thực URI đích** trước khi phát request tiếp.

### CORS không phải một HTTP status riêng

Với browser gọi cross-origin:

- Preflight `OPTIONS` có thể thất bại trước khi request chính được gửi.
- Response `401`, `403`, `429`, `503` có thể thực sự được gửi ở tầng mạng, nhưng JavaScript **không được phép đọc** nếu thiếu CORS headers phù hợp.
- Client có thể thấy `fetch()` reject thay vì một `Response` để đọc `status`.

**CORS không cấp authentication hay authorization.** Các header `Access-Control-Allow-Methods` và `Access-Control-Allow-Headers` điều khiển chính sách browser; chúng không thay thế `Allow` ở `405` và không cấp quyền sửa dữ liệu.

Khi cần đọc một header không được browser tự cho truy cập, server có thể dùng `Access-Control-Expose-Headers` phù hợp, ví dụ cho `ETag` hoặc `Retry-After`. Thêm CORS headers phải đi cùng chính sách origin/credentials an toàn.

## 16. JavaScript Fetch: bộ phân loại response theo method và contract

Trong Fetch API, **HTTP `4xx`/`5xx` không khiến Promise tự reject**; hãy kiểm tra `response.status` hoặc `response.ok`. Promise có thể reject vì lỗi mạng, CORS hoặc hủy request. Ví dụ sau minh họa một hàm **phân loại kết quả**; nó không tự retry để tránh tạo side effects ngoài ý muốn.

```js
async function parseBodyWhenApplicable(response, requestMethod) {
  const status = response.status;

  // Những trường hợp không có content body.
  if (requestMethod.toUpperCase() === 'HEAD' ||
      (status >= 100 && status < 200) ||
      status === 204 || status === 205 || status === 304) {
    return null;
  }

  const type = response.headers.get('Content-Type') || '';
  const raw = await response.text();
  if (!raw) return null;

  if (type.includes('application/json') || type.includes('+json')) {
    try {
      return JSON.parse(raw);
    } catch {
      return { parsingError: true };
    }
  }
  return raw;
}

async function requestWithExplicitOutcome(url, init = {}) {
  const method = (init.method || 'GET').toUpperCase();
  let response;
  try {
    response = await fetch(url, {
      ...init,
      redirect: init.redirect || 'follow'
    });
  } catch (error) {
    return {
      kind: 'transport_or_policy_error',
      method,
      httpStatusKnown: false,
      reason: String(error)
    };
  }

  const status = response.status;
  const headers = {
    location: response.headers.get('Location'),
    etag: response.headers.get('ETag'),
    retryAfter: response.headers.get('Retry-After'),
    challenge: response.headers.get('WWW-Authenticate'),
    allow: response.headers.get('Allow'),
    contentRange: response.headers.get('Content-Range')
  };

  const body = await parseBodyWhenApplicable(response, method);

  if (status === 202) return { kind: 'accepted_pending', status, headers, body };
  if (status === 204) return { kind: 'completed_no_body', status, headers };
  if (status === 206) return { kind: 'partial_content', status, headers, body };
  if (status === 304) return { kind: 'use_cached_representation', status, headers };
  if (status >= 200 && status < 300) {
    return { kind: 'completed', status, headers, body };
  }
  if (status === 401) return { kind: 'authentication_required', status, headers, body };
  if (status === 403) return { kind: 'access_denied', status, headers, body };
  if (status === 404) return { kind: 'not_found_or_hidden', status, body };
  if (status === 409 || status === 412 || status === 428) {
    return { kind: 'review_state_or_precondition', status, body };
  }
  if (status === 422) return { kind: 'validation_error', status, body };
  if (status === 429) return { kind: 'rate_limited', status, headers, body };
  if (status >= 500) return { kind: 'server_or_gateway_error', status, headers, body };
  return { kind: 'other_http_result', status, headers, body };
}
```

**Giới hạn cố ý của ví dụ:**

- Browser có thể **tự theo redirect**, nên không nhất thiết thấy `301`/`307`.
- Browser có thể **tự xử lý `304` qua HTTP cache**; code không luôn nhìn thấy `304` trực tiếp.
- Với `206`, `response.text()` chỉ là cách dạy phân nhánh, **không phù hợp để lưu byte nhị phân**; ứng dụng tải tệp phải dùng `arrayBuffer()`/stream và kiểm tra ranges.
- Header `WWW-Authenticate` hoặc `Retry-After` trong response cross-origin có thể không đọc được nếu server chưa expose qua CORS.
- Không nên parse mọi response thành công như JSON nếu hợp đồng cho phép `application/pdf`, `text/html` hay body rỗng.
- Không có retry trong hàm; caller phải quyết định dựa trên **method, status và contract**.

### Ví dụ đọc kết quả đúng

```js
const result = await requestWithExplicitOutcome('/api/orders/481');

switch (result.kind) {
  case 'completed':
    console.log('Đã nhận response thành công:', result.body);
    break;
  case 'accepted_pending':
    console.log('Chưa xác nhận hoàn tất:', result.body);
    break;
  case 'authentication_required':
    console.log('Cần luồng xác thực phù hợp');
    break;
  case 'rate_limited':
    console.log('Nên giảm nhịp gửi, xem Retry-After');
    break;
  case 'transport_or_policy_error':
    console.log('Chưa có status HTTP đọc được');
    break;
  default:
    console.log('Xử lý theo API contract:', result.kind);
}
```

Lưu ý: `result.kind === 'completed'` có nghĩa **HTTP request này** đã thành công theo phân loại; với API status monitor, client còn cần kiểm tra `body.state` để biết **công việc bất đồng bộ** đã hoàn tất hay chưa.

## 17. Một retry policy cho `GET` và giới hạn của nó

Chỉ với **`GET` safe** và endpoint được phép retry, có thể áp dụng chính sách minh họa:

```js
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));

function retryAfterMilliseconds(value, serverDate) {
  if (!value) return null;
  const text = value.trim();
  if (/^\d+$/.test(text)) {
    const seconds = Number(text);
    return Number.isFinite(seconds) ? seconds * 1000 : null;
  }
  const target = Date.parse(text);
  const baseline = serverDate ? Date.parse(serverDate) : Date.now();
  if (!Number.isFinite(target) || !Number.isFinite(baseline)) {
    return null;
  }
  return Math.max(0, target - baseline);
}

async function getWithBoundedRetry(url, maxAttempts = 4) {
  for (let attempt = 0; attempt < maxAttempts; attempt++) {
    const response = await fetch(url, { method: 'GET' });
    if (response.ok) return response;

    const retryable = [408, 429, 502, 503, 504].includes(response.status);
    if (!retryable || attempt === maxAttempts - 1) {
      throw new Error('HTTP ' + response.status);
    }

    const instructedDelay = [429, 503].includes(response.status)
      ? retryAfterMilliseconds(
          response.headers.get('Retry-After'),
          response.headers.get('Date'))
      : null;

    const base = Math.min(30000, 1000 * (2 ** attempt));
    const jitter = Math.floor(Math.random() * base);
    const delay = instructedDelay === null
      ? jitter
      : Math.max(instructedDelay, jitter);

    if (delay > 120000) {
      throw new Error('Thời gian retry vượt deadline ứng dụng');
    }
    await sleep(delay);
  }
}
```

Đây là **mẫu học thuật**, chưa có tổng deadline, xử lý network exceptions trong vòng retry, AbortController, kiểm soát cạnh tranh, sự điều chỉnh do `Age`/clock skew trong `Retry-After` dạng ngày và queue dùng chung. Một production client phải thêm những chính sách đó. **Không chuyển máy móc thuật toán này sang `POST`/`PATCH`**.

## 18. Java `HttpClient`: đọc status và những headers quyết định

Trong Java 11+, `java.net.http.HttpClient` cho phép ứng dụng kiểm tra status và response headers, đồng thời phân biệt HTTP response với lỗi timeout của chính client.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;

public class HttpDecisionExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/api/documents/42"))
            .timeout(Duration.ofSeconds(8))
            .header("Accept", "application/json")
            .GET()
            .build();

        try {
            HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());
            int status = response.statusCode();

            if (status == 200) {
                System.out.println("GET thành công; kiểm tra Content-Type");
            } else if (status == 304) {
                System.out.println("Tái sử dụng body đã cache nếu có");
            } else if (status == 401) {
                String challenge = response.headers()
                    .firstValue("WWW-Authenticate").orElse("");
                System.out.println("Cần xác thực: " + challenge);
            } else if (status == 405) {
                String allow = response.headers()
                    .firstValue("Allow").orElse("");
                System.out.println("Method không hỗ trợ; Allow=" + allow);
            } else if (status == 429 || status == 503) {
                String retryAfter = response.headers()
                    .firstValue("Retry-After").orElse("(không có)");
                System.out.println("Giảm tải/chờ: " + retryAfter);
            } else if (status >= 300 && status < 400) {
                String location = response.headers()
                    .firstValue("Location").orElse("");
                System.out.println("3xx; xem semantics và Location=" + location);
            } else {
                System.out.println("HTTP status: " + status);
            }
        } catch (HttpTimeoutException ex) {
            System.out.println("Java client timeout, không tự đồng nghĩa HTTP 408/504");
        }
    }
}
```

**`Redirect.NEVER`** được chọn để thấy các status `3xx` trước khi thư viện tự theo. Nếu ứng dụng thật muốn follow redirect, phải xử lý URI đích, method/body, thông tin xác thực và vòng lặp theo chính sách. Ví dụ không tự triển khai cache, chỉ minh họa tình huống `304`; với Java `HttpClient` không nên tự giả định đã có HTTP cache quản lý body hoàn chỉnh.

## 19. Quan sát và kiểm thử với `curl`, Network và logs

Các URL dưới đây đều mang tính minh họa. Chỉ thử các request ghi/đổi dữ liệu trên môi trường bạn được phép thao tác.

```bash
# GET: quan sát status, headers và body.
curl -i https://api.example.test/api/products/42

# Theo dõi redirect; lưu ý đây là chuỗi nhiều HTTP requests.
curl -v -L --max-redirs 5 https://docs.example.test/old-guide

# Kiểm tra conditional GET khi đã biết ETag.
curl -i -H 'If-None-Match: "product-42-v7"' \
  https://api.example.test/api/products/42

# Kiểm tra range (server có thể trả 206, 200 hoặc 416).
curl -i -H 'Range: bytes=0-99' \
  https://static.example.test/files/manual.pdf

# Kiểm tra status/authentication challenge.
curl -i https://api.example.test/api/profile/me

# Ví dụ PUT có điều kiện; chỉ dùng môi trường test được phép sửa.
curl -i -X PUT \
  -H 'Content-Type: application/json' \
  -H 'If-Match: "document-42-v5"' \
  --data '{"title":"Bản cập nhật"}' \
  https://api.example.test/api/documents/42

# Phân biệt HTTP status với thời gian kết nối/tổng.
curl -sS -o /dev/null \
  -w 'status=%{http_code} connect=%{time_connect}s total=%{time_total}s\n' \
  https://api.example.test/api/products/42
```

**Lưu ý khi dùng `curl`:** `curl -I` gửi **`HEAD`**, không phải `GET`; `curl --max-time` gây timeout phía công cụ nếu quá hạn, **không phải bằng chứng server trả `408`**. Một số mã `4xx`/`5xx` vẫn khiến `curl` trả exit code thành công nếu giao tiếp HTTP hoàn tất; hãy tách exit code của công cụ khỏi HTTP status.

### Checklist ở Network tab

| Vị trí | Câu hỏi cần giải đáp |
|---|---|
| **Request URL/Method** | URL cuối, method, redirect chain và origin là gì? |
| **Request Headers** | `Accept`, `Content-Type`, `Authorization`, `If-Match`, `If-None-Match`, `Range` có phù hợp? |
| **Request Payload** | Body có gửi đúng định dạng, đủ byte và có thể phát lại? |
| **Response Status** | Status cuối hay status của request trung gian? |
| **Response Headers** | Có `Location`, `Retry-After`, `WWW-Authenticate`, `Allow`, `Content-Range`, `ETag` không? |
| **Response Body** | Có content không? Media type gì? Là dữ liệu nghiệp vụ hay Problem Details? |
| **Cache/Transfer Size** | Body từ mạng, memory/disk cache, CDN hay service worker? |
| **Timing/Connection** | Chậm ở DNS/TLS, gửi body, chờ upstream hay tải xuống? |
| **Initiator** | App có tự polling/retry gây nhiều request không? |
| **CORS/Preflight** | Request chính có được gửi và response có cho JS đọc không? |

### Khi có microservices

Một `504` ở gateway có thể không xuất hiện trong application logs của upstream nếu gateway tự tạo response. Ngược lại, upstream có thể trả `500` hợp lệ và gateway chuyển tiếp nguyên mã. Nên lưu **correlation/request ID**, method/route đã chuẩn hóa, status theo từng hop và các mốc latency; **không đưa token, cookie hoặc PII vào logs**.

## 20. Những nhầm lẫn cần tránh

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “`response.ok === true` thì mọi việc đã hoàn tất.” | `202` có thể chưa hoàn tất công việc; `206` mới là một phần nội dung. |
| “Mọi `2xx` có JSON body.” | `204`/`205` không có content; `HEAD` cũng không có body. |
| “`201 Location` nghĩa là browser phải redirect.” | `201` chỉ tài nguyên mới tạo; khác `3xx`. |
| “`302` và `307` giữ method giống nhau.” | `302` cho phép đổi `POST` sang `GET`; `307` không được đổi method khi tự theo. |
| “`304` là một redirect khác.” | `304` xác nhận cache, không hướng tới URL mới. |
| “`404` chứng minh tài nguyên chưa từng tồn tại.” | Có thể không tìm thấy hoặc bị che giấu. |
| “`405` có nghĩa người gọi không có quyền.” | `405` là method không được tài nguyên hỗ trợ; `Allow` bắt buộc. |
| “`401` và `403` đều chỉ cần refresh token.” | `401` về credential; `403` thường do quyền/chính sách. |
| “`406` và `415` giống nhau.” | `406` liên quan response mong muốn; `415` liên quan request content. |
| “`409`, `412`, `428` đều là cùng một conflict.” | `409` xung đột trạng thái, `412` điều kiện đã gửi sai, `428` thiếu điều kiện yêu cầu. |
| “`If-Match: *` chống mọi lost update.” | Kiểm tra tồn tại, không kiểm tra đúng phiên bản đã đọc. |
| “`416` nghĩa là đã tải đủ file.” | Phải xem `Content-Range`, validator và các bytes đã nhận. |
| “`429` thì phải retry ngay.” | Cần chờ/giảm tải, `Retry-After` và rate limiter. |
| “`500` nghĩa là `POST` chưa gây tác dụng phụ.” | Server có thể đã ghi dữ liệu trước khi tạo response lỗi. |
| “`502` và `504` đều có nghĩa server chết.” | `502` là upstream response không hợp lệ; `504` là gateway timeout. |
| “Timeout phía client chính là `504`.” | Có thể không tồn tại HTTP response nào. |
| “Idempotent nghĩa là response của các lần retry giống nhau.” | Chỉ yêu cầu **hiệu ứng dự định** tương đương. |
| “Mọi `5xx` đều retry được, mọi `4xx` đều không.” | Phải xét mã cụ thể, method, body, outcome và API contract. |
| “Mọi HTTP status lỗi chắc chắn có Problem Details.” | Body có thể rỗng, HTML, text hoặc JSON theo hợp đồng. |
| “`Vary` đủ để bảo vệ dữ liệu riêng tư.” | Phân quyền và quy tắc cache/auth là cơ chế riêng. |
| “CORS cho phép thì không cần auth.” | CORS không thay thế authentication/authorization. |

## 21. Tình huống tổng hợp có đáp án

**Tình huống 1 — Tạo đơn hàng:** `POST /orders` trả `201` với `Location: /orders/481`. Client có bắt buộc tự redirect đến `Location` không?

**Đáp án:** Không. `201` xác nhận đã tạo; `Location` chỉ tài nguyên mới được tạo. Có tải thêm bằng `GET` hay không tùy hợp đồng.

**Tình huống 2 — Xuất báo cáo:** `POST /exports` trả `202`, body `{"jobId":"j1","state":"queued"}`. Có thể hiển thị “Xuất báo cáo thành công” ngay không?

**Đáp án:** Không nên. Chỉ biết request đã được tiếp nhận. Theo dõi trạng thái job theo API và phân biệt `succeeded` với `failed`.

**Tình huống 3 — Xóa tài nguyên:** `DELETE /items/42` nhận `204`. Code gọi `response.json()` bị lỗi. Vì sao?

**Đáp án:** `204` không có body. Client nên xử lý thành công và không parse JSON.

**Tình huống 4 — Redirect POST:** `POST /checkout` nhận `303` trỏ đến trang xác nhận. Client nên làm gì?

**Đáp án:** Theo semantics `303`, thường gửi `GET` đến URI trong `Location` để xem kết quả; không phát lại `POST` tạo đơn vào URI xác nhận.

**Tình huống 5 — Redirect API:** `POST /api/uploads` nhận `307` tới host khác. Có tự động gửi lại body chứa dữ liệu bí mật không?

**Đáp án:** Không trước khi kiểm tra chính sách URI/origin và khả năng phát lại. `307` giữ method khi theo, nhưng không bắt client phải theo mọi đích.

**Tình huống 6 — Cache:** `GET` có `If-None-Match: "v5"` nhận `304`. Client có body ở đâu?

**Đáp án:** Từ representation **đã lưu trước đó**; `304` không gửi body mới.

**Tình huống 7 — Auth:** `GET /me` nhận `401` với `WWW-Authenticate: Bearer`. Phản ứng phù hợp?

**Đáp án:** Thực hiện luồng lấy credential hợp lệ/đăng nhập nếu được hỗ trợ; không retry mãi với cùng token hỏng.

**Tình huống 8 — Thiếu quyền:** User hợp lệ nhận `403` khi `DELETE /reports/42`. Refresh token cùng scope có tự cấp quyền xóa không?

**Đáp án:** Không. Cần quyền/scope hoặc chính sách thay đổi hợp lệ.

**Tình huống 9 — Sai method:** `PATCH /articles/42` nhận `405` với `Allow: GET, HEAD, PUT`. Client có nên đổi sang `PUT` tự động không?

**Đáp án:** Không. `PUT` mang ngữ nghĩa thay thế khác `PATCH`; phải hiểu hợp đồng, body và quyền trước khi thay.

**Tình huống 10 — Precondition:** `PUT` có `If-Match: "v3"` nhưng server đang ở v4, nhận `412`. Nên tự thay `If-Match` thành v4 và retry body cũ?

**Đáp án:** Không. Cần tải lại, so sánh/merge để tránh ghi đè thay đổi của người khác.

**Tình huống 11 — Thiếu điều kiện:** `PUT` không gửi `If-Match`, server trả `428`. Client nên làm gì?

**Đáp án:** Xem hợp đồng điều kiện cần thiết, `GET` để nhận validator phù hợp rồi gửi request có điều kiện, tránh lost update.

**Tình huống 12 — Byte range:** Tệp 1.000 byte, `Range: bytes=1000-` nhận `416` cùng `Content-Range: bytes */1000`. Điều này chứng minh client có đủ 1.000 byte của cùng phiên bản không?

**Đáp án:** Không. Nó cho biết độ dài biểu diễn hiện tại; cần kiểm tra bytes đã lưu và validator.

**Tình huống 13 — Rate limit:** Client nhận `429` và `Retry-After: 30`. Nên gửi lại sau 30 mili-giây?

**Đáp án:** Không. `Retry-After: 30` là **30 giây**. Vẫn cần giới hạn attempts và giảm tốc tổng thể.

**Tình huống 14 — Upstream timeout:** Gateway trả `504` sau `POST /payments`. Client không có transaction ID. Có được suy ra thanh toán chưa thực hiện?

**Đáp án:** Không. Backend có thể đã xử lý; cần cơ chế idempotency/đối chiếu kết quả theo hợp đồng.

**Tình huống 15 — JavaScript timeout:** `fetch` bị `AbortController` hủy trước khi nhận headers. Có thể ghi HTTP status `408`?

**Đáp án:** Không. Client chưa quan sát status HTTP; đó là client-side abort/timeout.

**Tình huống 16 — Content negotiation:** `GET` gửi `Accept: application/xml` nhưng API chỉ có JSON và không trả biểu diễn mặc định. Mã phù hợp?

**Đáp án:** `406 Not Acceptable`. Không nhầm với `415` dành cho media type/coding của request body.

**Tình huống 17 — Job monitor:** `GET /jobs/j1` trả `200` với `{"state":"failed"}`. Có nên coi công việc thành công vì HTTP `200`?

**Đáp án:** Không. HTTP request đọc trạng thái thành công; job nghiệp vụ thất bại.

**Tình huống 18 — Cache lỗi:** `GET /docs/old` từng nhận `410` và được cache, nhưng nay server cập nhật nội dung. Vì sao client có thể vẫn thấy lỗi?

**Đáp án:** `410` có thể được cache heuristically khi điều kiện cho phép; cần kiểm tra freshness, invalidation và chính sách cache.

## 22. Checklist cuối: quyết định theo status, method và hợp đồng

Trước khi hoàn tất code xử lý response, rà soát:

1. **Có HTTP response đọc được chưa?** Đừng gọi lỗi mạng là `500` hay `504` nếu thiếu status.
2. **Method là gì?** Xác định safe, idempotent và tác dụng phụ của request cụ thể.
3. **Status code thuộc trường hợp nào?** Đã hoàn tất, chỉ tiếp nhận, redirect, cache, client error hay server/gateway error?
4. **Body có tồn tại không?** Đặc biệt với `HEAD`, `1xx`, `204`, `205`, `304`.
5. **Cần header nào để xử lý tiếp?** `Location`, `WWW-Authenticate`, `Allow`, `Content-Range`, `ETag`, `Retry-After`.
6. **Hợp đồng API quy định gì?** Media type, schema lỗi, job monitor, idempotency, version, quota, ownership và retry.
7. **Nếu là redirect, URL đích có an toàn không?** Kiểm tra scheme/origin, vòng lặp, method và khả năng phát lại body.
8. **Nếu là cache, có biểu diễn phù hợp không?** Xét `Vary`, freshness, validator, quyền và cache type.
9. **Nếu thất bại, retry có tạo trùng không?** Chỉ thử lại với số lần/deadline/backoff phù hợp và outcome được kiểm soát.
10. **Có cần quan sát tầng trung gian không?** Đối chiếu browser, CDN, gateway, application, upstream và logs/traces.
11. **Có dấu hiệu CORS/preflight không?** Đừng nhầm browser không cho đọc response với status do server phát.
12. **Kết quả nghiệp vụ đã xác nhận chưa?** `202` và `200` của job monitor chưa tự đảm bảo toàn bộ công việc thành công.

**Kết luận:** Một HTTP client đáng tin cậy không chỉ kiểm tra “`2xx` hay không”. Nó kết hợp **status code + HTTP method + URL/headers/body + hợp đồng API + trạng thái cache/kết nối**, rồi mới quyết định parse, chuyển hướng, theo dõi tác vụ, xác thực lại, giải quyết xung đột, giảm tải, retry hoặc dừng. Đó là cách giao tiếp client–server đúng ngữ nghĩa và hạn chế lỗi dữ liệu trùng, ghi đè, rò rỉ hay retry quá mức.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): methods, status codes, headers, conditional requests, ranges và content negotiation.
- [RFC 9110 — Safe Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1) và [Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2): cơ sở chọn retry theo method.
- [RFC 9110 — Status Codes](https://www.rfc-editor.org/rfc/rfc9110.html#section-15): phân biệt các mã `1xx`–`5xx`.
- [RFC 9110 — Conditional Requests](https://www.rfc-editor.org/rfc/rfc9110.html#section-13), [Range Requests](https://www.rfc-editor.org/rfc/rfc9110.html#section-14), [Content Negotiation](https://www.rfc-editor.org/rfc/rfc9110.html#section-12): cách xử lý preconditions, byte ranges và biểu diễn.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): cache freshness, validator, `Vary` và tái sử dụng response.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html): `428 Precondition Required` và `429 Too Many Requests`.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): `invalid_token`, `insufficient_scope` và HTTP Bearer challenge.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): biểu diễn thông tin lỗi có cấu trúc.
