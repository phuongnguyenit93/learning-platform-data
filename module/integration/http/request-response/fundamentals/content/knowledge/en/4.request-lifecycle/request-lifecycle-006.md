# Máy chủ đọc yêu cầu, định tuyến và gọi xử lý nghiệp vụ

Trong hành trình HTTP request–response, sau khi client gửi thông điệp qua kết nối phù hợp, **phía nhận phải hiểu request đang yêu cầu gì và chuyển nó tới đúng xử lý**. Việc máy chủ có thể đọc byte trên TCP hoặc QUIC chưa đồng nghĩa ứng dụng đã nhận được một HTTP request hợp lệ, càng chưa có nghĩa controller hoặc nghiệp vụ đã chạy.

Bài này thuộc chương **Hành trình yêu cầu** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Mục tiêu là theo dõi chặng phía server: **nhận dữ liệu → phân tích HTTP message → xác định host/method/path → đi qua middleware → định tuyến → kiểm tra điều kiện → gọi xử lý nghiệp vụ → tạo HTTP response**. Các mối liên hệ với URL, HTTP method, status code, header, body, cache, redirect, content negotiation và lỗi truyền tải sẽ được giải thích tại nơi chúng thực sự tác động.

Sau bài học, bạn có thể:

- Phân biệt **reverse proxy**, HTTP server, router, middleware, controller/handler và service nghiệp vụ.
- Giải thích server đọc và đóng khung HTTP/1.1, HTTP/2 và HTTP/3 thế nào, kể cả request body streaming.
- Xác định vì sao cùng path có thể đi vào các handler khác nhau theo **method, host, prefix, API version và chính sách định tuyến**.
- Chỉ ra nơi diễn ra xác thực, phân quyền, validation, transaction, idempotency và các phản hồi sớm.
- Đọc trace để biết request bị chặn tại proxy, HTTP parser, middleware, router hay nghiệp vụ.

## 1. Máy chủ thực sự là những thành phần nào?

Ở những hệ thống đơn giản, một tiến trình nhận TCP connection, phân tích HTTP và gọi handler. Ở hệ thống thực tế, một request có thể đi qua nhiều thành phần:

```text
Client
   │  HTTPS: h1/h2 qua TCP hoặc h3 qua QUIC/UDP
   ▼
CDN / WAF / Load balancer / Reverse proxy (có thể vắng mặt)
   │  request được chấp nhận, lọc, cache, phân tải, có thể kết thúc TLS
   ▼
HTTP server / gateway của ứng dụng
   │  đọc request, parse/framing, tạo request object/stream
   ▼
Middleware / filters / interceptors
   │  logging, trace, authentication, rate limit, policy...
   ▼
Router
   │  match method + host + path + route constraints
   ▼
Controller / endpoint handler
   │  bind input, validation, gọi service
   ▼
Business service
   │  kiểm tra quy tắc nghiệp vụ, DB, cache, message broker...
   ▼
Response (status + headers + optional body)
   │
   └──────── trở lại client qua những chặng tương ứng
```

Đây là **kiến trúc tham khảo**, không phải thứ tự thực thi cứng nhắc trong mọi framework. Ví dụ một API gateway có thể route trước middleware của backend; WAF có thể từ chối ngay trước khi chuyển tiếp; cache có thể trả response mà service không chạy.

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant P as Edge / reverse proxy
    participant H as HTTP server
    participant M as Middleware & router
    participant S as Business service
    participant D as Database
    C->>P: HTTPS request
    P->>H: Chuyển tiếp request phù hợp
    H->>H: Parse message, tạo request object/stream
    H->>M: Dispatch
    M->>M: Xác thực, kiểm tra, match route
    M->>S: Gọi nghiệp vụ
    S->>D: Query / transaction
    D-->>S: Kết quả
    S-->>M: Business result
    M-->>H: Status, headers, body
    H-->>P: HTTP response
    P-->>C: HTTPS response
```

**Phân biệt các từ dễ nhầm:**

| Thành phần | Chức năng chính | Có thể tự trả response không? |
| --- | --- | --- |
| **TLS endpoint** | Kết thúc TLS, kiểm tra phiên/cấu hình bảo mật | Có, khi handshake/connection lỗi thường chưa có HTTP response từ ứng dụng |
| **Reverse proxy / API gateway** | Nhận HTTP, route upstream, cân bằng tải, cache, policy | Có: redirect, rate limit, lỗi gateway hoặc cache hit |
| **HTTP server runtime** | Đọc bytes/frames, kiểm tra message framing, tạo request/response abstractions | Có: request malformed, header quá lớn, timeout |
| **Middleware/filter** | Cross-cutting concerns như trace, auth, CORS, rate limits | Có: `401`, `403`, `429`, preflight, v.v. |
| **Router** | Chọn handler theo method/host/path và constraints | Có: `404`, `405` hoặc response liên quan định tuyến |
| **Controller/handler** | Đọc input đã bind, validate, gọi service, quyết định response | Có |
| **Business service** | Thực thi quy tắc nghiệp vụ, truy cập dữ liệu/dịch vụ liên quan | Trả kết quả/lỗi để lớp HTTP ánh xạ ra response |

Không nên nhìn thấy một response `503` rồi kết luận “code controller đã chạy”. `503` có thể do load balancer/gateway trả khi không tìm được backend khỏe mạnh. Ngược lại, có log “connected” ở reverse proxy không bảo đảm request đã được chuyển tới ứng dụng.

## 2. Nhận byte, giải mã và tạo HTTP request

### 2.1. Kết nối và HTTP message là hai phạm vi khác nhau

Với **HTTP/1.1** qua TCP, server đọc **luồng byte**, không phải một request tương ứng một TCP packet. Nếu là HTTPS, TLS được kết thúc ở thành phần thích hợp để cung cấp dữ liệu HTTP rõ nghĩa cho HTTP parser. Server phải tách:

- Request-line như `POST /v1/orders HTTP/1.1`.
- Các header fields, chẳng hạn `Host`, `Content-Type`, `Content-Length`.
- Dòng trống kết thúc headers.
- Request body theo **framing hợp lệ** (nếu có).

Ví dụ một request trực tiếp đến origin:

```http
POST /v1/orders?source=web HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
Content-Length: 27

{"sku":"A-17","quantity":2}
```

Block được trình bày dễ đọc; HTTP/1.1 thực tế dùng **CRLF** để kết thúc dòng. Body JSON này có 27 byte UTF-8. Khi parser đã biết request kết thúc, server có thể tiếp tục đọc request khác trên **cùng kết nối persistent**, nếu giao thức và trạng thái kết nối cho phép.

Trong HTTP/1.1, độ dài body có thể được xác định bằng `Content-Length`, `Transfer-Encoding: chunked` hoặc các quy tắc framing áp dụng. **Không bao giờ tự suy byte hết một lần `recv()` tức là kết thúc body.** `Content-Length` phải khớp số byte thực và message framing phải tránh các trường mâu thuẫn; HTTP parser/gateway cần xử lý nghiêm ngặt để không diễn giải khác nhau giữa các hop (rủi ro request smuggling).

### 2.2. HTTP/2 và HTTP/3 không dùng request-line dạng text

HTTP/2 thường chạy trên TCP/TLS, dùng **binary frames**, các **streams** và nén header bằng HPACK. HTTP/3 chạy trên QUIC/UDP với TLS 1.3 tích hợp, dùng HTTP/3 frames và QPACK trên QUIC streams.

Một request tương đương được nhìn ở mức logic:

```text
:method: POST
:scheme: https
:authority: api.example.com
:path: /v1/orders?source=web
content-type: application/json
accept: application/json

DATA: {"sku":"A-17","quantity":2}
```

Đây **không phải dữ liệu text nguyên vẹn trên wire**. Server nhận HTTP/2/3 phải giải mã `HEADERS`, `DATA` và trạng thái stream đúng giao thức; không thể áp HTTP/1.1 parser cho các byte frame đó. HTTP/2 đánh dấu kết thúc phần request bằng trạng thái `END_STREAM`; HTTP/3 dùng kết thúc phía gửi của QUIC request stream (FIN).

**Multiplexing** nghĩa là nhiều request có thể đang được xử lý đồng thời trên một connection HTTP/2 hoặc HTTP/3. Framework phải gắn từng headers/body/response với **đúng stream**, không gộp dữ liệu từ request A sang request B. Với HTTP/1.1, yêu cầu cũng cần được phân ranh giới rõ để tránh đọc lẫn byte của message kế tiếp.

### 2.3. Server phải kiểm tra tính hợp lệ trước khi gọi nghiệp vụ

Một HTTP request chỉ có thể được dispatch khi runtime có thể diễn giải nó theo giao thức và chính sách. Các kiểm tra điển hình gồm:

| Vấn đề | Phản ứng có thể có | Lý do |
| --- | --- | --- |
| Request syntax/header không hợp lệ | `400 Bad Request` hoặc lỗi giao thức/stream | Không thể tin vào cách phân tích message |
| Header fields quá lớn | `431 Request Header Fields Too Large` hoặc từ chối ở tầng server/gateway | Hạn chế tài nguyên và bảo vệ parser |
| Request body vượt giới hạn | `413 Content Too Large` | Giới hạn upload, bộ nhớ, policy |
| Request timeout trước khi đọc đủ | Đóng connection/stream; đôi khi `408 Request Timeout` | HTTP message chưa hoàn tất đúng thời hạn |
| HTTP/2 hoặc HTTP/3 frame/stream vi phạm quy tắc | Stream/connection error theo giao thức | Không nhất thiết tồn tại HTTP status |
| TLS handshake hoặc certificate lỗi | Kết nối không lập được đúng cách | Chưa có HTTP request hợp lệ để route |

Các status chỉ là **ví dụ có thể xảy ra**, không phải mọi server luôn trả cùng mã; một số lỗi bị xử lý bằng đóng connection hoặc reset stream. **Không có HTTP status không đồng nghĩa server không có lỗi:** sự cố có thể xảy ra trước khi response hợp lệ hình thành.

### 2.4. Body streaming và backpressure

Sau khi parse headers, server có thể:

1. Đọc body thành byte array/string (phù hợp payload nhỏ và giới hạn chặt chẽ).
2. Stream body theo từng phần tới parser, file hoặc downstream.
3. Từ chối sớm mà **không đọc toàn bộ body** khi policy, auth hoặc kích thước không phù hợp.

Với HTTP/1.1, việc nhận body chịu TCP flow/congestion control; với HTTP/2 có thêm stream/connection flow control; với HTTP/3 là QUIC stream/connection flow control. **Backpressure** giúp phía nhận giảm tốc phía gửi khi không theo kịp. Không nên tải file lớn hoàn toàn vào RAM chỉ để xác nhận vài header đầu tiên.

Server có thể gửi response sớm như `401` hoặc `413` khi body chưa truyền hết. Với HTTP/1.1, `Expect: 100-continue` cho phép xử lý một số điều kiện trước khi client upload body lớn; `100 Continue` chỉ là **interim response**, không có nghĩa nghiệp vụ đã hoàn tất.
## 3. Từ địa chỉ mạng đến đúng HTTP virtual host

Trên một địa chỉ IP, nhiều hostname có thể cùng sử dụng reverse proxy hoặc máy chủ HTTP. Vì vậy cần phân biệt ba thông tin:

- **IP/port của kết nối:** đích mạng mà TCP hoặc QUIC hướng tới.
- **TLS SNI:** hostname client mong đợi khi thiết lập TLS, giúp TLS endpoint chọn certificate/cấu hình; SNI **không tự xác thực** request.
- **HTTP authority:** `Host` trong HTTP/1.1 hoặc `:authority` trong HTTP/2/3, cho biết HTTP origin mà request hướng đến.

Ví dụ:

```text
Client URL:      https://shop.example.com/v1/orders
IP từ DNS:       203.0.113.20
TLS SNI:         shop.example.com
HTTP authority:  shop.example.com
Method/path:     GET /v1/orders
```

Dải `203.0.113.0/24` được dùng cho tài liệu. Trong ví dụ, tên `shop.example.com` dùng cho xác thực chứng chỉ và có thể chọn virtual host; hostname khác cùng trỏ tới IP `203.0.113.20` có thể được route sang ứng dụng khác.

### 3.1. Khi TLS được kết thúc tại reverse proxy

Một kiến trúc phổ biến là:

```mermaid
flowchart LR
    C["Client"] -->|"HTTPS/TLS, SNI"| E["Edge / reverse proxy"]
    E -->|"HTTP hoặc HTTPS nội bộ"| U["App server A"]
    E -->|"HTTP hoặc HTTPS nội bộ"| V["App server B"]
    U --> DB[("Database")]
    V --> DB
```

Edge có thể xác thực TLS, cân bằng tải, kiểm soát truy cập, cache, chèn tracing headers và chuyển request đến upstream. App server phía sau có thể chỉ thấy một **kết nối mới từ proxy**. Nếu hop nội bộ dùng HTTP không mã hóa, việc client đã thiết lập HTTPS với edge **không có nghĩa** toàn bộ các hop sau đều dùng TLS. Chính sách mạng nội bộ quyết định mức bảo vệ phù hợp.

Các headers như `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto` hoặc `X-Forwarded-Host` có thể giúp backend biết thông tin request trước proxy, nhưng **chỉ được tin khi đến từ proxy nằm trong cấu hình tin cậy**. Header do client tự gửi có thể bị giả mạo. Với chuỗi nhiều proxy, ứng dụng cần cấu hình rõ số hop tin cậy hoặc nguồn IP proxy trước khi dùng thông tin forwarded để xác định HTTPS, client IP, tạo redirect hay xử lý bảo mật.

**Một HTTP response có thể xuất hiện ngay tại edge:** cache hit, `301` redirect sang HTTPS, `403` từ WAF hoặc `503` khi upstream không khả dụng. Những trường hợp này không nhất thiết chạy router hay service của ứng dụng.

## 4. Router chọn handler từ host, method và path

Sau khi request được parse, **router** tìm handler tương ứng theo những quy tắc đã cấu hình. Một route không chỉ là một chuỗi path: trong nhiều framework nó còn phụ thuộc **HTTP method, hostname, path parameters, API version hoặc các điều kiện khác**.

Ví dụ bảng route của một dịch vụ quản lý đơn hàng:

| Method | Route pattern | Handler | Mục đích |
| --- | --- | --- | --- |
| `GET` | `/v1/orders` | `listOrders` | Liệt kê đơn hàng |
| `GET` | `/v1/orders/{id}` | `getOrder` | Lấy đơn theo ID |
| `POST` | `/v1/orders` | `createOrder` | Tạo đơn |
| `PATCH` | `/v1/orders/{id}` | `updateOrder` | Sửa một phần đơn |
| `DELETE` | `/v1/orders/{id}` | `deleteOrder` | Yêu cầu xóa đơn |
| `GET` | `/health` | `health` | Kiểm tra sức khỏe dịch vụ |

Ví dụ request:

```http
GET /v1/orders/42?expand=items HTTP/1.1
Host: api.example.com
Accept: application/json

```

Router điển hình sẽ match **`GET` và path `/v1/orders/42`**, lấy path parameter `id = 42`. Phần query `expand=items` **không thuộc path pattern**, thường được parser/controller đọc riêng. Server không route theo URL fragment vì client không gửi fragment trong HTTP request.

### 4.1. Trình tự ra quyết định của router

```mermaid
flowchart TD
    A["HTTP request đã được parse"] --> B["Chọn virtual host / app phù hợp"]
    B --> C{"Có path pattern phù hợp?"}
    C -- "Không" --> N["404 Not Found"]
    C -- "Có" --> D{"Method được phép?"}
    D -- "Không" --> M["405 Method Not Allowed + Allow"]
    D -- "Có" --> E["Giải path variables và các route constraints"]
    E --> F{"Route và request có hợp lệ?"}
    F -- "Không" --> G["Response phù hợp theo loại lỗi"]
    F -- "Có" --> H["Filter/middleware tiếp theo và handler"]
```

Thứ tự của middleware và routing **khác nhau giữa framework**; có framework kiểm tra auth trước khi chọn handler, có framework route trước rồi áp auth theo endpoint. Sơ đồ chỉ tập trung vào vai trò matching.

Các điểm cần phân biệt:

- **`404 Not Found`:** thường không có tài nguyên/route công khai tương ứng. Một hệ thống có thể trả 404 theo chính sách để không tiết lộ tài nguyên không được phép truy cập.
- **`405 Method Not Allowed`:** tài nguyên có phương thức đã biết nhưng không hỗ trợ method đang được gọi; HTTP yêu cầu server gửi **`Allow`** liệt kê các method hiện được hỗ trợ cho tài nguyên.
- **`400 Bad Request`:** cú pháp request hoặc input không hợp lệ theo ràng buộc; ví dụ path variable bắt buộc là số mà client gửi giá trị không thể parse, tùy framework.
- **`406 Not Acceptable`:** server không thể cung cấp response representation phù hợp với `Accept` được yêu cầu.
- **`415 Unsupported Media Type`:** server không hỗ trợ media type/content coding của request content.
- **`401 Unauthorized` / `403 Forbidden`:** authentication/authorization; có thể được xử lý **trước khi** router trả 404/405.

Không phải framework nào cũng trả các status trên với cùng trường hợp và thứ tự. Ví dụ router có thể không tiết lộ method của một route bị auth chặn, hoặc tự xử lý `HEAD`/`OPTIONS` theo cấu hình.

### 4.2. Matching path và những vấn đề dễ bỏ sót

Một số lựa chọn routing quan trọng:

1. **Route tĩnh và route tham số:** `/v1/orders/search` có thể đụng pattern `/v1/orders/{id}`; cần quy tắc ưu tiên rõ để không diễn giải `search` thành ID.
2. **Dấu gạch chéo và chữ hoa/thường:** `/orders`, `/orders/` và `/Orders` có thể được framework coi giống hoặc khác tùy cấu hình; không tự đoán.
3. **Path normalization và percent-encoding:** đường dẫn có các ký tự `%2F`, dấu chấm hoặc ký tự encoded cần được xử lý nhất quán ở proxy và backend. Khác biệt chuẩn hóa có thể làm route sai hoặc vượt qua policy.
4. **Route versioning:** `/v1/orders` và `/v2/orders` có thể gọi handler/logic khác nhau.
5. **Host-based routing:** `tenant-a.example.com` và `tenant-b.example.com` có thể về cùng IP nhưng ánh xạ application/tenant khác nhau; server cần kiểm tra authority hợp lệ và quyền tenant, không dùng trực tiếp hostname không tin cậy để truy cập dữ liệu.
6. **Query string:** query ảnh hưởng lọc/sắp xếp/pagination ở handler; bản thân tên path không đổi vì `?page=2`.

Một route match đúng **chưa đảm bảo người gọi có quyền thao tác**. Authorization phải kiểm tra quyền trên **tài nguyên cụ thể**, ví dụ người dùng A không thể đọc `/v1/orders/42` nếu đơn đó thuộc về người dùng B.

## 5. Middleware, validation và kiểm tra chính sách

Middleware (hoặc filter/interceptor) thực hiện những công việc dùng chung trước/sau handler. Tùy framework, chúng được cài theo pipeline, nested calls hoặc hook.

Một pipeline tham khảo:

```mermaid
flowchart TD
    I["HTTP request"] --> T["Request ID, tracing, logging"]
    T --> L["Rate limit / policy / CORS nếu cần"]
    L --> A["Authentication"]
    A --> Z["Authorization"]
    Z --> B["Body binding + input validation"]
    B --> R["Route handler / business service"]
    R --> O["Response middleware, metrics"]
    O --> E["HTTP response"]
    L -. "reject" .-> X["Response sớm"]
    A -. "reject" .-> X
    Z -. "reject" .-> X
    B -. "reject" .-> X
```

**Thứ tự pipeline là lựa chọn kiến trúc:** không đưa ra một thứ tự duy nhất cho mọi server. Ví dụ CORS preflight có thể được xử lý trước authentication; rate limit có thể cần xác định user identity; validation body chỉ nên diễn ra sau khi giới hạn kích thước để tránh lãng phí tài nguyên.

### 5.1. Authentication khác authorization

**Authentication** trả lời “ai đang gọi?”. Server có thể kiểm tra session cookie, access token, mTLS identity hoặc một cơ chế phù hợp với ứng dụng.

**Authorization** trả lời “chủ thể này được làm gì với tài nguyên cụ thể?”. Đã có access token hợp lệ **không đồng nghĩa** được xem hay sửa tất cả đơn hàng.

| Điều kiện | Cách phản hồi thường gặp |
| --- | --- |
| Thiếu hoặc không hợp lệ credentials cho tài nguyên cần xác thực | `401 Unauthorized`; khi phù hợp giao thức, kèm `WWW-Authenticate` challenge |
| Đã xác thực nhưng không có quyền | `403 Forbidden` |
| Vượt rate limit | `429 Too Many Requests`, có thể kèm `Retry-After` |
| CORS preflight | Browser gửi `OPTIONS` với headers liên quan; server/policy có thể trả response preflight mà không gọi handler nghiệp vụ |

**CORS không phải cơ chế phân quyền thay cho server:** nó giới hạn việc browser cho phép JavaScript đọc response giữa origins; một HTTP client hoặc script khác không bị CORS ràng buộc theo cùng cách. Server vẫn phải xác thực và phân quyền mọi thao tác nhạy cảm.

### 5.2. Bind request body, kiểm tra kiểu và ngữ nghĩa

Giả sử body tạo đơn:

```json
{
  "sku": "A-17",
  "quantity": 2
}
```

Có ít nhất ba cấp kiểm tra:

| Cấp | Ví dụ | Lỗi điển hình |
| --- | --- | --- |
| **Message/framing** | Body đã nhận đủ theo Content-Length/stream FIN chưa, kích thước có vượt giới hạn không? | `400`/`413` hoặc lỗi transport |
| **Input parsing và schema** | JSON hợp lệ không? `quantity` có kiểu số nguyên không? `sku` có thiếu không? | `400 Bad Request` hoặc `422 Unprocessable Content` tùy hợp đồng |
| **Business rules** | SKU có tồn tại không, quantity có vượt tồn kho/quota của khách hàng không? | `404`, `409`, `422` hoặc phản hồi domain-specific |

**Không nên gộp “JSON parse thành công” với “nghiệp vụ hợp lệ”.** Một JSON đúng cú pháp vẫn có thể yêu cầu mua số lượng âm hoặc sản phẩm đã ngừng bán. Cũng không nên coi mọi ngoại lệ parse là HTTP `500`; lỗi do request không hợp lệ thường cần phản hồi thuộc lớp `4xx`.

Các giới hạn quan trọng trước khi parse:

- Giới hạn body size, số field, độ sâu JSON và thời gian đọc/phân tích để giảm rủi ro lạm dụng tài nguyên.
- Không tin dữ liệu `userId` trong body nếu danh tính/tenant phải lấy từ ngữ cảnh đã xác thực.
- Không tự xây câu SQL bằng nối input của request; dùng parameterized queries/repository phù hợp.
- Thống nhất chuẩn hóa đường dẫn/host giữa gateway và ứng dụng để policy không bị lệch.

### 5.3. Cross-cutting context đi vào handler thế nào?

Sau middleware, handler thường nhận một **request context** chứa các thông tin được server tin cậy: request ID, trace/span context, user identity, tenant đã kiểm tra, deadline và các thuộc tính khác. Query/body/headers từ client vẫn là **input không tin cậy** cho tới khi được validate và áp policy.

Những header như `traceparent` hoặc `X-Request-ID` có thể hỗ trợ correlation, nhưng giá trị do client gửi cần được kiểm tra về định dạng/giới hạn. Không dùng chúng như bằng chứng xác thực người dùng.

## 6. Controller/handler gọi xử lý nghiệp vụ

Sau khi route match và policy được chấp nhận, **controller** (hoặc endpoint handler) có nhiệm vụ mỏng: đọc tham số đã validate, gọi **business service**, rồi chuyển kết quả/lỗi sang HTTP response.

Ví dụ với `POST /v1/orders`:

1. Đọc body JSON, kiểm tra `sku` và `quantity`.
2. Lấy danh tính khách hàng từ context đã xác thực, thay vì tin `customerId` do client tự gửi.
3. Gọi `OrderService.createOrder(customer, sku, quantity, requestKey)`.
4. Service kiểm tra SKU, tồn kho, hạn mức, quy tắc giá và quyền nghiệp vụ.
5. Service sử dụng transaction/repository để ghi trạng thái nhất quán, có thể phối hợp các tác vụ bên ngoài.
6. Handler trả `201 Created` với `Location: /v1/orders/{id}` và response JSON khi việc tạo hoàn tất.

### 6.1. Tách trách nhiệm handler và service

| Lớp | Nên xử lý | Nên tránh |
| --- | --- | --- |
| Router | Match host/method/path và chọn endpoint | Tự thực hiện thanh toán hay truy vấn phức tạp |
| Handler/controller | HTTP input/output, validation gần giao diện, ánh xạ lỗi sang status | Chứa toàn bộ quy tắc tồn kho/thanh toán |
| Business service | Invariants, nghiệp vụ, transaction boundary, phối hợp dữ liệu | Phụ thuộc trực tiếp vào socket/HTTP frames |
| Repository/data access | Truy xuất hoặc ghi dữ liệu có kiểm soát | Tự chọn HTTP status trả client |
| External integrations | Gọi dịch vụ thanh toán/kho/message broker theo hợp đồng | Giấu timeout/retry không có idempotency |

Một handler có thể **không** gọi service: static file, health endpoint, cached response, redirect hoặc preflight có thể được phục vụ ở lớp khác.

### 6.2. Transaction, concurrency và idempotency

Tạo đơn hàng là thao tác có thể thay đổi trạng thái. Nếu hai request cùng mua sản phẩm cuối cùng, chỉ kiểm tra tồn kho bằng `SELECT` rồi trừ đi ở hai lệnh không có bảo vệ có thể gây oversell. Service phải dùng **transaction và cơ chế concurrency phù hợp** (locking, optimistic version, conditional update hoặc phương án thiết kế tương đương).

Nếu client gửi POST, bị timeout rồi thử lại, backend **có thể đã tạo đơn ở lần đầu**. Với API có hỗ trợ **idempotency key**, service thường cần lưu và kiểm tra khóa theo phạm vi phù hợp, gắn với nội dung request và kết quả để tránh thực thi trùng. Cần thiết kế kiểm tra/lưu một cách **atomic** trước các race giữa request đồng thời; chỉ thêm header `Idempotency-Key` ở client không đảm bảo service thực thi một lần.

Khi nghiệp vụ cần gọi một hệ thống ngoài, transaction database đơn lẻ **không tự làm thao tác bên ngoài atomic**. Có thể dùng outbox, message queue và quy tắc xử lý idempotent để giảm vấn đề giữa commit dữ liệu và phát event. Ví dụ sau khi nhận yêu cầu mà công việc chưa hoàn tất, API có thể trả `202 Accepted` cùng cơ chế tra trạng thái, thay vì khẳng định `201 Created` khi đơn chưa được tạo thực sự.

### 6.3. Khi downstream chậm hoặc thất bại

Service có thể gọi database, cache, payment gateway hoặc inventory service; mỗi dependency có timeout/giới hạn riêng. Client có thể timeout trước khi server xong, nhưng server chưa chắc tự dừng ngay. Cancellation hoặc đóng socket **không nhất thiết rollback transaction hay thao tác bên ngoài**.

Cần truyền deadline/cancellation hợp lý đến các lớp nếu framework hỗ trợ, không giữ thread/connection vô hạn; khi retry thao tác thay đổi trạng thái cần kiểm soát idempotency. Việc một dependency thất bại có thể được ánh xạ thành `502 Bad Gateway`, `503 Service Unavailable`, `504 Gateway Timeout` hoặc lỗi ứng dụng tương ứng tùy lớp nào đang đóng vai gateway và hợp đồng API. Không mặc định mỗi database timeout đều phải trả một status duy nhất.
## 7. Tạo HTTP response từ kết quả xử lý

Sau khi controller/service hoàn tất hoặc từ chối yêu cầu, server xây dựng HTTP response gồm **status code, headers và body nếu được phép/cần thiết**. Không phải mọi thao tác thành công đều trả `200 OK`.

| Tình huống | Status điển hình | Ghi chú |
| --- | --- | --- |
| Đọc tài nguyên thành công | `200 OK` | Thường có representation |
| Tạo tài nguyên hoàn tất | `201 Created` | Có thể kèm `Location` chỉ URI của tài nguyên |
| Đã nhận yêu cầu xử lý nền | `202 Accepted` | Công việc có thể chưa xong; cần cách tra cứu kết quả |
| Thành công và không trả nội dung | `204 No Content` | Không gửi message body |
| Conditional request được revalidate | `304 Not Modified` | Không có response body, dùng metadata/cache |
| Dữ liệu request không hợp lệ | `400 Bad Request` hoặc `422 Unprocessable Content` | Tùy loại validation và hợp đồng API |
| Không đủ quyền/xác thực | `401` hoặc `403` | Phân biệt chưa authenticated và forbidden |
| Path không có handler/tài nguyên | `404 Not Found` | Có thể do router hoặc service |
| Method không được hỗ trợ | `405 Method Not Allowed` | Gửi `Allow` đúng các method hỗ trợ |
| Trạng thái nghiệp vụ xung đột | `409 Conflict` | Ví dụ đơn hàng đã được hủy |
| ETag/điều kiện cập nhật không còn đúng | `412 Precondition Failed` | Thường với `If-Match` |
| Vượt giới hạn request | `429 Too Many Requests` | Có thể kèm `Retry-After` |
| Lỗi nội bộ không dự kiến | `500 Internal Server Error` | Không trả stack trace hoặc secrets |
| Gateway upstream không hợp lệ / quá hạn | `502` / `504` | Thường do reverse proxy/gateway |
| Dịch vụ tạm thời không sẵn sàng | `503 Service Unavailable` | Có thể kèm `Retry-After` |

**HTTP status thể hiện ý nghĩa kết quả giao tiếp.** Nếu mọi lỗi đều trả `200` rồi đặt mã lỗi tùy ý trong body, client, proxy, cache và monitoring khó áp đúng hành vi HTTP.

### 7.1. Content negotiation và định dạng body

Nếu client gửi:

```http
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip, br
```

Server có thể chọn representation JSON, nội dung tiếng Việt và content coding thích hợp. Sau khi chọn representation, nó serialize dữ liệu thành byte, đặt `Content-Type` và `Content-Encoding` phù hợp, rồi đóng khung body đúng HTTP version.

Nếu response khác nhau theo một số request headers và có thể cache, cần xét `Vary`. **Nén headers bằng HPACK/QPACK** trong HTTP/2/3 là việc khác với **nén representation bằng gzip/br**. `Accept` là content negotiation; ALPN `h2`/`h3` là thương lượng HTTP version và không thay thế `Accept`.

### 7.2. Cache, redirect và response không có body

**Cache:** GET có thể được phục vụ từ cache hoặc revalidate bằng `If-None-Match`/`If-Modified-Since`. Nếu dữ liệu chưa thay đổi và điều kiện hợp lệ, server có thể trả `304 Not Modified` thay vì gửi toàn bộ representation. Một response `304` không phải JSON rỗng.

**Redirect:** Server hoặc proxy có thể trả `301`, `302`, `303`, `307`, `308` với `Location`. Client quyết định follow redirect và có thể phải mở kết nối tới origin khác. Redirect **khác routing nội bộ**: route chọn handler cho request đang đến, còn redirect bảo client thực hiện request mới tới URL khác.

**Không có message body:** `HEAD`, `1xx`, `204` và `304` phải được xử lý theo quy tắc không gửi message body. Một số metadata `Content-Length` vẫn có thể xuất hiện với HEAD/304 trong những điều kiện cụ thể nhưng không có nghĩa phải gửi số byte body đó.

Ví dụ response tạo đơn hàng:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/42
Cache-Control: no-store

{"id":42,"status":"created"}
```

Ví dụ chỉ để minh họa status, headers, body; HTTP/1.1 trên wire cần **message framing hợp lệ**, như `Content-Length` hoặc chunked encoding, hoặc đóng connection trong trường hợp quy tắc cho phép.

### 7.3. Response lỗi có cấu trúc

Một API có thể dùng media type `application/problem+json` để giúp client hiểu lỗi:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Conflict","status":409,
 "detail":"Đơn hàng không thể hủy ở trạng thái hiện tại"}
```

Không trả stack trace, SQL query, token, hostname nội bộ hoặc thông tin nhạy cảm ra client. Trong log server, sử dụng request ID/trace ID để có thể lần ngược lỗi mà không cần lộ nội dung riêng tư.

## 8. Concurrency, backpressure và timeout phía server

Một HTTP connection có thể mang nhiều request theo thời gian. HTTP/2 và HTTP/3 còn cho phép **nhiều stream đồng thời**, nhưng **mỗi stream không nhất thiết dùng một OS thread**.

| Tài nguyên | Điều cần kiểm soát |
| --- | --- |
| Listener/socket | Connection limits, idle timeout, backlog, graceful shutdown |
| Worker threads/event loop | Không chạy tác vụ blocking lâu trên event loop |
| Request buffers | Header/body size limits, streaming, backpressure |
| HTTP/2/3 streams | Concurrency, flow control, reset và cancellation |
| Database pool | Giới hạn connections, thời gian chờ lấy connection |
| Downstream clients | Timeouts, retry budgets, circuit breaker khi phù hợp |
| Response writer | Streaming, chậm phía client, đóng tài nguyên đúng cách |

Một request chậm có thể vì **chờ DB connection hoặc thread**, không chỉ vì network. Nếu service giữ database transaction/lock trong khi chờ payment gateway quá lâu, request khác có thể bị ảnh hưởng.

**Một số timeout cần phân biệt:**

- Header/body read timeout khi client gửi request quá chậm.
- Handler deadline khi nghiệp vụ không hoàn tất đúng thời hạn.
- Downstream connect/read timeout khi một dependency chậm hoặc ngắt kết nối.
- Idle connection timeout khi socket lâu không có hoạt động.

Một số timeout dẫn tới HTTP `408`, `503` hoặc `504` nếu còn khả năng tạo response; số khác đóng/reset stream mà **không trả HTTP status**. Không có quy luật “mọi timeout đều là `504`”.

Nếu client ngắt kết nối, server **không chắc lập tức dừng** đang ghi database hoặc gọi downstream. Cancellation phụ thuộc runtime, thư viện và cách service truyền tín hiệu dừng. Với POST thay đổi trạng thái, request timeout không có nghĩa transaction đã rollback.

## 9. Chẩn đoán request dừng ở lớp nào

Ví dụ hệ thống trả `503` nhưng app không thấy request:

```text
Client            POST /v1/orders → HTTP 503
Edge / proxy      route=orders, upstream healthy=0, returned 503
HTTP app server   không có trace request tương ứng
OrderService      không được gọi
```

Đây là dấu hiệu **proxy đã tạo HTTP response**, không đủ cơ sở nói controller mắc lỗi.

Ví dụ timeline **giả định** cho request thành công:

```text
request_id=req-7a1
edge.received         +0 ms
edge.forwarded        +4 ms
app.parsed             +8 ms
auth.completed       +11 ms
route.matched        +12 ms   POST /v1/orders
inventory.checked    +29 ms
database.committed   +44 ms
response.completed   +50 ms   201 Created
```

Nếu client đứt mạng sau `database.committed`, server vẫn có thể tạo đơn thành công dù client không nhận response. Lần gọi sau phải kiểm tra idempotency hoặc trạng thái nghiệp vụ trước khi retry.

| Dấu hiệu | Nơi điều tra trước | Không nên suy đoán |
| --- | --- | --- |
| TLS alert, không có HTTP response | TLS endpoint | Controller đã chạy |
| `400` từ malformed headers | Parser/gateway | Business service đã nhận dữ liệu |
| `401` từ policy | Auth middleware/edge | Handler đã chạy |
| `404` | Router, auth policy hoặc nghiệp vụ | Database chắc chắn không có record |
| `405` + `Allow` | Method matching | URL host đã sai |
| `409` từ tạo đơn | Business rules/trạng thái | Lỗi thuộc TCP |
| `429` | Rate limiter ở edge/gateway/app | Database chậm |
| `502`/`504` do proxy trả | Upstream connectivity/timeout | Backend gửi cùng status |
| `201` nhưng client không đọc đủ body | Response có thể đã bắt đầu | Transaction server chưa commit |

Một trace hữu ích ghi: request ID, trace/span ID khi có distributed tracing, method, route template (như `/v1/orders/{id}`), status, thời gian xử lý, HTTP version, upstream và loại lỗi. Tránh ghi nguyên `Authorization`, `Cookie`, dữ liệu cá nhân trong query hoặc body. Nếu nhận `traceparent`/`X-Request-ID` từ client, cần kiểm tra định dạng/kích thước trước khi tin hoặc hiển thị.
## 10. Case study: POST tạo đơn được xử lý qua những lớp nào?

Giả sử client gọi API tạo đơn hàng với thông điệp:

```http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
Authorization: Bearer <redacted>
Idempotency-Key: order-req-123
Content-Length: 27

{"sku":"A-17","quantity":2}
```

Hành trình tiêu biểu:

1. **Edge:** Nhận HTTPS, hoàn tất TLS và parse HTTP request; có thể kiểm tra WAF, hạn mức và chọn upstream.
2. **HTTP runtime:** Nhận và giải framing request, cho handler quyền đọc body. Nếu HTTP/2/3, gắn từng thông điệp với stream tương ứng.
3. **Middleware:** Tạo request ID, xác thực token, kiểm tra quyền gọi API, chính sách tốc độ và các ràng buộc chung.
4. **Router:** Match `POST` với `/v1/orders`, chọn `createOrder`. `GET` cùng path có thể được route tới handler khác.
5. **Binding/validation:** Parse JSON; kiểm tra `sku`, kiểu và giá trị `quantity`. JSON không hợp lệ có thể là `400`; dữ liệu hợp cú pháp nhưng sai ràng buộc có thể là `422` theo API.
6. **Service:** Kiểm tra quyền đối với dữ liệu, tồn kho, idempotency key, transaction và tạo đơn.
7. **Handler:** Trả `201 Created`, `Location: /v1/orders/42` cùng JSON của đơn vừa tạo.
8. **Response pipeline:** Serialize, gửi đúng framing/giao thức, ghi metrics và trace.

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Edge
    participant M as Middleware + router
    participant O as OrderService
    participant D as Database
    C->>E: POST /v1/orders, JSON
    E->>M: Forward request
    M->>M: Auth, validation, route
    M->>O: createOrder(sku, quantity, key)
    O->>D: Transaction với kiểm tra nghiệp vụ
    D-->>O: Order #42 đã được tạo
    O-->>M: OrderCreated(42)
    M-->>E: 201 Created, Location, JSON
    E-->>C: Response
```

Nếu client bị read timeout sau khi đã gửi POST, nó **chưa biết chắc** request dừng ở đâu. Cần request ID, trace và idempotency/tra cứu trạng thái theo hợp đồng API trước khi retry.

## 11. Ví dụ Java: route → controller → service

Ví dụ này dùng **Java 17+ với Spring Web**, minh họa cách một framework route request và gọi service. Nó là code giáo dục để đưa vào ứng dụng Spring Boot có dependency Spring Web; dữ liệu lưu trong bộ nhớ, **chưa có persistence, transaction, authentication hay idempotency production**.

```java
import java.net.URI;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.AtomicLong;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

record CreateOrder(String sku, Integer quantity) {}
record OrderView(long id, String sku, int quantity) {}

@RestController
@RequestMapping("/v1/orders")
class OrdersController {
    private final OrdersService orders;

    OrdersController(OrdersService orders) {
        this.orders = orders;
    }

    @GetMapping(path = "/{id}", produces = "application/json")
    ResponseEntity<OrderView> get(@PathVariable long id) {
        return orders.find(id)
                .map(ResponseEntity::ok)
                .orElseGet(() -> ResponseEntity.notFound().build());
    }

    @PostMapping(consumes = "application/json",
                 produces = "application/json")
    ResponseEntity<OrderView> create(@RequestBody CreateOrder body) {
        if (body.sku() == null
                || !body.sku().matches("[A-Z0-9-]{1,20}")
                || body.quantity() == null
                || body.quantity() < 1) {
            throw new ResponseStatusException(
                    HttpStatus.UNPROCESSABLE_ENTITY,
                    "SKU hoặc quantity không hợp lệ");
        }

        OrderView created = orders.create(body);
        return ResponseEntity
                .created(URI.create("/v1/orders/" + created.id()))
                .body(created);
    }
}

@Service
class OrdersService {
    private final AtomicLong nextId = new AtomicLong(41);
    private final ConcurrentMap<Long, OrderView> store =
            new ConcurrentHashMap<>();

    OrderView create(CreateOrder input) {
        long id = nextId.incrementAndGet();
        OrderView item = new OrderView(
                id, input.sku(), input.quantity());
        store.put(id, item);
        return item;
    }

    Optional<OrderView> find(long id) {
        return Optional.ofNullable(store.get(id));
    }
}
```

Trong ví dụ:

- `@GetMapping("/{id}")` và `@PostMapping` là những route khác nhau theo **method + path**.
- Framework bind JSON thành `CreateOrder`; một body sai cú pháp/kiểu có thể bị từ chối trước khi gọi service.
- Controller validate dữ liệu rồi gọi `OrdersService.create`; `ResponseEntity.created(...)` tạo `201 Created` và `Location`.
- `GET /v1/orders/42` trả `200` khi tồn tại, `404` khi không tìm được.
- Spring Web xử lý HTTP parsing/serialization/framing; code controller **không tự gửi TCP packet hoặc HTTP/2 frames**.
- `ConcurrentHashMap`/`AtomicLong` chỉ minh họa: process restart sẽ mất dữ liệu; nhiều instance không chia sẻ state. Production cần database, transaction, authorization, concurrency và idempotency phù hợp.
## 12. Thực hành kiểm tra routing bằng curl

Các lệnh sau giả định ứng dụng Spring Web có controller ở phần trước đã chạy tại `http://localhost:8080`. Nếu chưa có server lắng nghe, bạn sẽ gặp **lỗi kết nối**, không phải HTTP `404` hay `405`.

**Linux/macOS:**

```bash
# Tạo đơn JSON, ID ví dụ bắt đầu từ 42
curl -i http://localhost:8080/v1/orders \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"sku":"A-17","quantity":2}'

# Đọc đơn vừa tạo
curl -i http://localhost:8080/v1/orders/42

# Path có tồn tại nhưng không khai báo DELETE
curl -i -X DELETE http://localhost:8080/v1/orders

# Media type không phù hợp với route POST
curl -i http://localhost:8080/v1/orders \
  -H 'Content-Type: text/plain' \
  --data-binary 'A-17'

# JSON hợp cú pháp nhưng quantity không hợp lệ
curl -i http://localhost:8080/v1/orders \
  -H 'Content-Type: application/json' \
  --data-binary '{"sku":"A-17","quantity":-1}'
```

**Windows PowerShell** (mỗi lệnh một dòng):

```powershell
curl.exe -i "http://localhost:8080/v1/orders" -H "Content-Type: application/json" --data-binary '{"sku":"A-17","quantity":2}'
curl.exe -i "http://localhost:8080/v1/orders/42"
curl.exe -i -X DELETE "http://localhost:8080/v1/orders"
```

Trên Windows PowerShell 5.1, dấu nháy kép trong chuỗi JSON có thể được chuyển tới native executable khác với kỳ vọng. Khi cần, ghi JSON UTF-8 vào file rồi dùng `--data-binary @order.json`. Dùng `curl.exe` để tránh alias `curl` ở một số phiên bản PowerShell.

| Request | Kết quả dự kiến với demo | Lớp xử lý |
| --- | --- | --- |
| POST JSON hợp lệ | `201`, `Location`, JSON | Controller → service |
| GET ID 42 sau POST đầu tiên | `200` | Route GET → tra in-memory store |
| GET ID không tồn tại | `404` | Controller không tìm thấy tài nguyên |
| DELETE `/v1/orders` | Thường `405` kèm `Allow` | Router/framework |
| POST `text/plain` | Thường `415` | Media type / route constraint |
| POST `quantity: -1` | `422` | Validation trong controller |
| GET một path chưa khai báo | Thường `404` | Router |

Kết quả cụ thể còn phụ thuộc Spring version, security filter, reverse proxy và exception handler; không dùng bảng này làm hợp đồng cho một server chưa triển khai.

### 12.1. Checklist debug theo từng hop

1. **Request thực gửi:** method, authority, path/query, Content-Type, Accept, kích thước body và HTTP version.
2. **Đích kết nối:** client vào proxy hay app trực tiếp, TLS kết thúc ở đâu và có nhận được HTTP response không?
3. **Edge:** cache, WAF, load balancing, rate limiting có tạo response sớm không?
4. **HTTP runtime:** message framing, headers, body, stream và timeout có hợp lệ không?
5. **Middleware:** authentication, authorization, CORS, trace và policy cho request qua chưa?
6. **Router:** method/path/host đã match đúng handler chưa?
7. **Service:** database commit, downstream call, business rule và idempotency có dấu vết gì?
8. **Response:** status, headers, body đã hoàn chỉnh và được gửi về client qua đúng hop chưa?

Dùng `curl -v` hoặc network trace để quan sát thêm, nhưng **ẩn token, cookie, thông tin cá nhân và dữ liệu thanh toán** trước khi chia sẻ log.

## 13. Câu hỏi tự kiểm tra

### Câu 1. Máy chủ trả `405` dù path trong URL tồn tại. Điều này có bình thường?

**Có.** Path có thể trỏ đúng tài nguyên nhưng method không được hỗ trợ. `405 Method Not Allowed` khác `404 Not Found` và phải có header `Allow` phù hợp.

### Câu 2. Proxy thấy request và trả `503`, app không có log. Có chắc controller bị lỗi?

**Không.** Proxy có thể không tìm được upstream khỏe mạnh và tự tạo response. Cần đọc upstream routing log, request ID và trace.

### Câu 3. JSON parse thành công có bảo đảm nghiệp vụ hợp lệ?

**Không.** Dữ liệu có thể sai schema, quyền người dùng, điều kiện tồn kho hoặc trạng thái tài nguyên. HTTP parser, input validation và business validation là các bước khác nhau.

### Câu 4. Một HTTP/2 connection có 5 stream nghĩa là có 5 TCP connections?

**Không.** Nhiều HTTP/2 streams có thể chạy trên cùng TCP connection. HTTP/3 tương tự về multiplex nhưng dùng QUIC/UDP.

### Câu 5. Client timeout sau POST, service log đã commit. Có nên gửi lại request ngay?

**Không retry mù quáng.** Transaction có thể đã thành công dù client chưa nhận response; cần idempotency được server hỗ trợ hoặc tra trạng thái giao dịch.

### Câu 6. Conditional GET nhận `304` và không có body. Có phải server quên serialize JSON?

**Không.** `304 Not Modified` thuộc cache validation và không có message body. Client/cache dùng representation đã lưu.

### Câu 7. Backend thấy `X-Forwarded-Proto: https`. Có thể tin vô điều kiện không?

**Không.** Chỉ dùng forwarded headers khi chúng đến qua các proxy đã được cấu hình tin cậy; client có thể tự tạo header giả.

### Câu 8. Server đã trả `201`, client không nhận đủ body. Có chắc đơn hàng chưa được tạo?

**Không.** Server có thể đã commit trước khi network gián đoạn. Cần tra idempotency key, request ID hoặc trạng thái tài nguyên.

## 14. Những điểm cần nhớ

1. **Đọc request** cần HTTP parser/framing hợp lệ; một TCP packet hoặc QUIC datagram không phải HTTP message hoàn chỉnh.
2. **Router chọn handler** theo host/method/path và constraints; `404`, `405`, `415`, `406` là những tình huống khác nhau.
3. **Middleware** xử lý tracing, auth, rate limits và policy; có thể trả response trước handler.
4. **Handler/controller điều phối HTTP; service thực hiện business rules** với transaction, concurrency và idempotency phù hợp.
5. **Edge, parser, middleware, router và service đều có thể sinh response/lỗi**, nên một status không đủ xác định lớp nào đã xử lý.
6. **Response đúng** cần status, headers, body và framing phù hợp; `201`, `202`, `204`, `304` không thể sử dụng thay thế tùy tiện.
7. **Timeout/client disconnect không bảo đảm rollback**; một POST có thể thành công dù client không thấy response.
8. **HTTP/1.1, HTTP/2 và HTTP/3 truyền khác nhau** nhưng giữ cùng ngữ nghĩa method, status code, content negotiation, cache và redirect.

Theo dõi được toàn bộ hành trình **nhận byte/frames → parse request → middleware → route → business service → tạo response → gửi về client** sẽ giúp bạn xác định đúng nguyên nhân lỗi API và xây dựng giao tiếp client–server đáng tin cậy.
