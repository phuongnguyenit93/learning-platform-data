# Mô hình máy khách, máy chủ và giao tiếp giữa dịch vụ

> **Chương:** Hệ thống phân tán  
> **Trọng tâm:** Hiểu mô hình *client–server* từ hợp đồng yêu cầu–phản hồi đến thực tế giao tiếp giữa nhiều dịch vụ qua mạng. Phân biệt lời gọi cục bộ và lời gọi từ xa; kết nối giao thức, dữ liệu, độ trễ, lỗi từng phần, bảo mật, tính nhất quán và vận hành.

Khi người dùng nhấn **“Mượn sách”** trong một ứng dụng thư viện, trình duyệt có thể gửi yêu cầu tới API. API lại cần hỏi dịch vụ thành viên xem người dùng có đủ quyền, hỏi dịch vụ danh mục xem sách còn hay không, và ghi phiếu mượn vào cơ sở dữ liệu. Dưới góc nhìn người dùng, đây là một hành động. Dưới góc nhìn hệ thống, có thể có **nhiều tiến trình, nhiều máy và nhiều lần trao đổi thông điệp**.

Một câu hỏi nền tảng: **đâu là máy khách, đâu là máy chủ?** Trình duyệt là client khi gọi API, nhưng API lại trở thành client khi gọi dịch vụ thành viên. Một tiến trình có thể là **server đối với bên gọi tới nó** và **client đối với dịch vụ mà nó phụ thuộc vào**.

Chính sự thay đổi vai trò theo từng tương tác, cùng những khác biệt giữa gọi hàm trong một tiến trình và giao tiếp qua mạng, tạo nên kiến thức cốt lõi của bài học.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa **client, server, service, endpoint, request, response** và giải thích vai trò có thể thay đổi theo chiều giao tiếp.
2. Phân biệt ứng dụng **một tiến trình**, **client–server hai tầng** và **nhiều dịch vụ phân tán**.
3. Mô tả đường đi từ **tên miền → IP → transport endpoint → TLS → giao thức ứng dụng** khi một client gọi server.
4. Đọc hợp đồng HTTP API: **method, path, headers, payload, status code**, dữ liệu phản hồi và phiên bản schema.
5. Hiểu **REST/HTTP, RPC, gRPC, sự kiện/message broker, webhook** là các kiểu trao đổi khác nhau, không phải tên gọi thay thế cho nhau.
6. Phân biệt giao tiếp **đồng bộ về luồng xử lý** và **bất đồng bộ**, cùng bài toán phản hồi chậm, timeout và cancellation.
7. Giải thích **partial failure**: caller có thể còn sống khi server hoặc đường truyền thất bại; timeout không chứng minh thao tác chưa được thực hiện.
8. Phân tích retry, exponential backoff, jitter, idempotency key, deduplication và nguy cơ xử lý trùng.
9. Tách trách nhiệm **authentication**, **authorization**, mã hóa TLS, identity của dịch vụ và quyền đối với dữ liệu.
10. Thiết kế sơ đồ phụ thuộc, chọn giao tiếp request–response hoặc event-driven theo yêu cầu nhất quán/độ trễ.
11. Biết cách quan sát **tracing, logging, metrics**, correlation ID và mục tiêu SLA/SLO ở nhiều dịch vụ.
12. Giải thích load balancer, service discovery, cache, connection pool, backpressure, circuit breaker và những giới hạn khi mở rộng.
13. Áp dụng vào một luồng nghiệp vụ cụ thể, xử lý các tình huống lỗi và giải thích vì sao **dịch vụ phản hồi thành công không tự chứng minh giao dịch cuối cùng đúng**.

## 2. Client và server là hai vai trò trong một tương tác

**Client** là bên chủ động yêu cầu sử dụng một khả năng/tài nguyên của hệ thống khác. **Server** là bên cung cấp khả năng đó qua một giao diện đã thỏa thuận.

```text
Client                           Server
  |                                |
  |---- yêu cầu (request) -------->|
  |                                | kiểm tra / xử lý
  |<--- phản hồi (response) --------|
  |                                |
```

Ví dụ:

- Trình duyệt yêu cầu trang web từ web server.
- Ứng dụng điện thoại gọi API để đọc lịch sử giao dịch.
- Một service gọi database server qua giao thức truy vấn.
- Một chương trình trên máy A tải file từ file server trên máy B.

### 2.1. Một chương trình có thể đóng cả hai vai

```mermaid
flowchart LR
    B["Trình duyệt"] -->|Client gọi| A["API thư viện"]
    A -->|Client gọi| C["Dịch vụ thành viên"]
    A -->|Client gọi| D["Dịch vụ danh mục"]
    A -->|Client gọi| E["Database"]
```

Ở cạnh `B → A`, A là **server**. Ở cạnh `A → C`, A là **client**. Không nên gán nhãn “service này luôn là server, không bao giờ là client” cho mọi mối quan hệ.

### 2.2. Server không nhất thiết là một chiếc máy vật lý

Từ **server** có thể chỉ:

- Một chương trình/tiến trình cung cấp API.
- Một container/VM đang chạy chương trình ấy.
- Một cụm nhiều instance cùng phục vụ endpoint logic.
- Một thiết bị phần cứng trong ngữ cảnh quản trị.

Khi thảo luận thiết kế hệ thống phân tán, nên chỉ rõ **server process**, **service instance** hay **máy host**, thay vì coi chúng luôn trùng nhau.

### 2.3. Client và server khác quyền sở hữu dữ liệu

Client có thể giữ cache để hiển thị, nhưng không nhất thiết có quyền quyết định trạng thái có thẩm quyền của phiếu mượn. Server/API thường kiểm tra quyền và dùng nguồn dữ liệu đáng tin để xác định kết quả.

Nói “client gửi `available=10`” không có nghĩa server nên tin tồn kho là 10. Một giao thức truyền dữ liệu không tự cấp quyền thay đổi sự thật nghiệp vụ.

## 3. Từ chương trình đơn khối tới nhiều tiến trình

### 3.1. Một tiến trình có nhiều mô-đun

```text
Một process:
  UI / Handler -> Quy tắc nghiệp vụ -> Truy cập dữ liệu
```

Các thành phần có thể gọi nhau bằng lời gọi hàm trong cùng không gian thực thi. Chúng vẫn có thể tách module rõ ràng, kiểm thử riêng và sử dụng cùng một nguồn dữ liệu.

**Không phải mọi phần mềm đều cần chia thành microservices.** Với một nhóm nhỏ và nghiệp vụ gắn chặt, mô hình đơn tiến trình có thể đơn giản, dễ triển khai và đáng tin cậy hơn.

### 3.2. Client–server cổ điển

```text
Browser / Mobile App --mạng--> API server --mạng hoặc IPC--> DB
```

Client hiển thị và gửi thao tác; server kiểm tra, xử lý và lưu trạng thái. Việc truyền qua mạng tạo thêm **độ trễ, thời gian chờ, vấn đề xác thực và khả năng mất kết nối**.

### 3.3. Nhiều dịch vụ

```mermaid
flowchart TB
    USER["Web / Mobile client"] --> GW["API gateway / reverse proxy"]
    GW --> LOAN["Loan service"]
    LOAN --> MEMBER["Member service"]
    LOAN --> CATALOG["Catalog service"]
    LOAN --> DB[("Loan database")]
    CATALOG --> CDB[("Catalog database")]
```

Trong ví dụ trên, một nghiệp vụ được chia thành những **biên trách nhiệm**:

- **Loan service:** quản lý đơn/phiếu mượn.
- **Member service:** xác minh trạng thái/thông tin thành viên.
- **Catalog service:** cung cấp thông tin sách.
- **Database tương ứng:** giữ dữ liệu theo quy tắc sở hữu.

Sơ đồ chỉ minh họa **một cách chia**. Không phải mọi hệ thống phân tán phải tách các chức năng này thành server độc lập; chia quá nhỏ có thể làm tăng số lời gọi mạng và chi phí vận hành.

### 3.4. Ba câu hỏi trước khi chia dịch vụ

1. **Ranh giới nghiệp vụ** là gì? Những bất biến nào phải được cập nhật cùng nhau?
2. **Lợi ích độc lập** cần đạt là gì? Triển khai riêng, scale riêng, ownership nhóm, cô lập lỗi?
3. **Chi phí phân tán** có được chấp nhận không? Network latency, API version, distributed tracing, bảo mật, retry và consistency?

Chia một function thành HTTP endpoint không tự làm kiến trúc tốt hơn nếu nó chỉ tạo thêm một hop mà không mang lợi ích rõ.

## 4. Service, instance, endpoint và địa chỉ

Một **service** là khả năng logic được công bố qua một contract, chẳng hạn “tra cứu đầu sách”. Một service có thể có nhiều **instances** đang hoạt động.

Một **endpoint** là điểm giao tiếp cụ thể theo protocol, address và quy ước ứng dụng.

Ví dụ giả định:

```text
Service name:     catalog-service
Logical URL:      https://catalog.example.com/api/v1/books/BK-127
Scheme:           https
Host:             catalog.example.com
Port:             443 (mặc định với URL này)
Path:             /api/v1/books/BK-127
```

Các tên miền `example.com` và địa chỉ IP dùng trong bài là **dữ liệu tài liệu/minh họa**; ví dụ không ngụ ý đang có hệ thống dịch vụ thật hoạt động tại đó.

### 4.1. Tên logic khác instance thực thi

`catalog-service` có thể đang chạy trên:

```text
Instance A: 10.0.5.11:8080
Instance B: 10.0.5.12:8080
Instance C: 10.0.5.13:8080
```

Một reverse proxy/load balancer hoặc service discovery có thể giúp client liên lạc bằng tên logic mà không cần hardcode từng IP instance.

### 4.2. Tên miền, IP, port không đồng nghĩa nhau

| Giá trị | Trả lời câu hỏi |
| --- | --- |
| `catalog.example.com` | Dịch vụ được đặt tên thế nào; tra cứu host ra sao? |
| `192.0.2.20` | Địa chỉ IPv4 đích/định tuyến trong ví dụ. |
| `2001:db8::20` | Địa chỉ IPv6 đích trong ví dụ. |
| `TCP 443` | Giao thức/port đích cho một kết nối TCP cụ thể. |
| `/api/v1/books/BK-127` | Tài nguyên/hành động theo giao thức ứng dụng. |
| MAC của gateway | Địa chỉ liên kết next hop ở chặng LAN tương ứng. |

IP giúp định tuyến, port giúp phân biệt giao vận/endpoint và path giúp ứng dụng chọn tài nguyên. MAC phục vụ giao tiếp trên **liên kết cục bộ thích hợp**, không phải địa chỉ định tuyến xuyên Internet đến server xa.

### 4.3. URL là địa chỉ ứng dụng, không phải socket

URL có thể chứa scheme, host, port, path, query và fragment. Socket là tài nguyên runtime/OS phục vụ giao tiếp network theo family/protocol và endpoint.

Một client HTTP có thể mở nhiều socket, tái sử dụng connection hoặc dùng proxy, trong khi cùng giữ một URL logic.

## 5. Từ lời gọi API tới gói dữ liệu trên mạng

Giả sử Loan service gửi HTTP request tới Catalog service:

```text
GET https://catalog.example.com/api/v1/books/BK-127
```

Một đường đi khái quát:

```mermaid
flowchart TD
    A["Loan service cần dữ liệu"] --> B["Client HTTP / resolver"]
    B --> C["DNS/service discovery: host -> IP phù hợp"]
    C --> D["OS route / transport endpoint"]
    D --> E["TCP + TLS hoặc QUIC/TLS, tùy HTTP version"]
    E --> F["Gateway / proxy / server listener"]
    F --> G["HTTP router và handler"]
    G --> H["Ứng dụng tra cứu dữ liệu"]
    H --> I["HTTP response / dữ liệu kết quả"]
```

### 5.1. DNS và service discovery

Ứng dụng cần xác định một hoặc nhiều địa chỉ có thể kết nối. Trong môi trường Internet có thể hỏi DNS (A/AAAA); trong mạng nội bộ có thể có service discovery, cluster DNS hoặc thông tin endpoints từ hệ điều phối.

Không nên suy tên dịch vụ phải trỏ cố định tới một IP duy nhất. Deployment mới, failover hoặc scale-out có thể thay đổi instance.

### 5.2. TCP, UDP và TLS

- HTTP/1.1 và HTTP/2 qua HTTPS thường chạy trên **TCP với TLS**.
- HTTP/3 sử dụng **QUIC trên UDP**, với TLS tích hợp theo kiến trúc QUIC.
- Một RPC hoặc message protocol có thể dùng những transport khác.

**Một lần gọi API không tương đương một packet, một TCP segment hay một kết nối mới.** Một request có thể trải nhiều packet và nhiều request có thể dùng chung connection (có thể có multiplexing tùy giao thức).

### 5.3. Router vận chuyển packet, không thực thi nghiệp vụ

Các router/IP network giúp packet đến endpoint dựa trên route và policy. Router không biết `book_id` là “cuốn sách nào” để quyết định cho mượn. Kiểm tra nghiệp vụ phải do ứng dụng/hệ dữ liệu có thẩm quyền thực hiện.

### 5.4. “Đã gửi” không đồng nghĩa “bên kia đã nhận và xử lý”

Một lệnh gửi ở client có thể hoàn tất ở mức buffer/runtime trước khi server app nhận message. TCP có cơ chế tin cậy ở mức luồng byte nhưng **không tự cam kết handler đã thực hiện transaction**.

Để biết nghiệp vụ hoàn tất, cần một **application-level acknowledgment/result** có ngữ nghĩa rõ.

## 6. Hợp đồng giao tiếp là quan trọng hơn hình dạng mạng

Một API contract cần mô tả:

- **Mục đích** và các thao tác được hỗ trợ.
- **Đầu vào:** định dạng, kiểu, giới hạn, trường bắt buộc.
- **Đầu ra:** dữ liệu, ý nghĩa các trạng thái thành công/thất bại.
- **Authentication/authorization** và identity của caller.
- **Side effects:** tạo, sửa, xóa và những bất biến.
- **Tính idempotent** và điều kiện retry.
- **Timeout**, cancellation và trạng thái kết quả không chắc chắn.
- **Versioning**, tương thích và cách xử lý trường lạ.

### 6.1. Một contract đơn giản

```text
GET /api/v1/books/{book_id}
Success 200:
  {"book_id":"BK-127","title":"Ví dụ sách","available":3}

Not found 404:
  {"error":{"code":"BOOK_NOT_FOUND","message":"Không tìm thấy sách"}}
```

Các mã ví dụ là thiết kế minh họa, không phải một chuẩn universal cho mọi ứng dụng. Một API khác có thể dùng mã ứng dụng khác nhưng vẫn phải **định nghĩa nhất quán** cho caller.

### 6.2. Kiểu dữ liệu quan trọng

`available` là số nguyên không âm, không phải chuỗi tùy ý. `book_id` cần được kiểm tra cú pháp/độ dài và quyền sử dụng. Dữ liệu được parse thành công từ JSON **không chứng minh** đúng theo business schema.

### 6.3. Contract có thể tồn tại độc lập triển khai

Caller không cần biết server dùng Python, Java hay Go nếu hai bên tuân thủ hợp đồng protocol/schema. Nhưng **độc lập ngôn ngữ** không tự miễn phí: serialization, kiểu số, timestamp, timezone, Unicode và lỗi tương thích phải được xác định.

### 6.4. Ranh giới tin cậy

Dù hai service cùng thuộc một công ty, request đi qua network boundary vẫn có thể bị sai, phát lặp, đến muộn hoặc do caller chưa được phép gửi. Server phải kiểm tra input và quyền theo mô hình tin cậy, không coi “đến từ mạng nội bộ” là đủ xác thực.

## 7. HTTP request–response: phần chung để nhiều hệ thống trao đổi

HTTP là một giao thức tầng ứng dụng thường dùng để truyền thông điệp giữa client và server. Với một API JSON, request có thể chứa:

```http
POST /api/v1/loans HTTP/1.1
Host: library.example.com
Content-Type: application/json
Idempotency-Key: REQ-202

{"book_id":"BK-127","borrower_id":"MB-009"}
```

Response minh họa:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/v1/loans/LN-001

{"loan_id":"LN-001","status":"OPEN"}
```

**Đây là bản minh họa đọc được**, bỏ qua những chi tiết kỹ thuật như byte kết thúc dòng, cách truyền độ dài nội dung, các header khác hoặc framing ở HTTP/2/HTTP/3. Nó không phải gói request có thể gửi nguyên văn trên socket bất kỳ.

### 7.1. Method: hành động mong muốn theo semantics giao thức

| Method | Ý nghĩa thường gặp | Lưu ý |
| --- | --- | --- |
| `GET` | Lấy biểu diễn tài nguyên. | Được thiết kế là safe; không nên thay đổi nghiệp vụ chỉ vì GET. |
| `HEAD` | Lấy metadata/header như GET nhưng không có response content. | Có ích cho kiểm tra thông tin về tài nguyên. |
| `POST` | Gửi dữ liệu để resource xử lý theo quy tắc server. | Thường dùng tạo nghiệp vụ có side effect; **không mặc định idempotent**. |
| `PUT` | Tạo/thay thế trạng thái tài nguyên đích theo semantics xác định. | Được định nghĩa là idempotent ở mức HTTP intended effect. |
| `PATCH` | Áp dụng thay đổi một phần. | Có thể hoặc không idempotent tùy kiểu patch/contract. |
| `DELETE` | Yêu cầu xóa liên kết/trạng thái tài nguyên theo semantics. | Được định nghĩa idempotent theo **tác dụng dự định**, không bắt buộc trả cùng status ở các lần gọi. |

Không nên chỉ nhìn method để suy ra chương trình ứng dụng đã thực hiện đúng: một server có thể triển khai sai semantics. Với nghiệp vụ tài chính hay phiếu mượn, hợp đồng phải nêu rõ side effect và cách xử lý request lặp.

### 7.2. HTTP status là kết quả ở ranh giới API

| Status | Ý nghĩa khái quát | Điều cần tránh suy diễn |
| --- | --- | --- |
| `200 OK` | Request đã thành công theo semantics cụ thể. | Không tự chứng minh kết quả backend bên thứ ba cũng đã hoàn tất. |
| `201 Created` | Một hoặc nhiều resource đã được tạo theo semantics response. | Không thay thế việc bảo vệ transaction. |
| `202 Accepted` | Đã chấp nhận yêu cầu xử lý, có thể chưa hoàn tất. | **Không** là lời hứa job đã chạy xong hoặc DB đã commit. |
| `204 No Content` | Thành công nhưng không có body. | Không được cố parse JSON nếu không có nội dung. |
| `400 Bad Request` | Request không thể xử lý do vấn đề ở request. | Không nên gom mọi lỗi server vào 400. |
| `401 Unauthorized` | Thiếu/không hợp lệ thông tin xác thực theo ngữ cảnh HTTP. | Không có nghĩa server không hoạt động. |
| `403 Forbidden` | Server hiểu request nhưng từ chối quyền. | Không nên tiết lộ dữ liệu nhạy cảm qua message lỗi. |
| `404 Not Found` | Resource không được tìm thấy hoặc không tiết lộ sự tồn tại theo policy. | DNS và TCP đã có thể hoạt động bình thường. |
| `409 Conflict` | Request xung đột với trạng thái hiện tại. | Có thể cần client đọc lại trạng thái. |
| `429 Too Many Requests` | Rate limiting theo policy. | Retry phải theo quy tắc/`Retry-After` khi có. |
| `500 Internal Server Error` | Server gặp lỗi không mong đợi. | Không tự chứng minh transaction chưa được ghi. |
| `502 Bad Gateway` | Proxy/gateway nhận phản hồi không phù hợp từ upstream theo ngữ cảnh. | Cần xác định upstream và đường kết nối. |
| `503 Service Unavailable` | Tạm thời không thể xử lý, có thể do quá tải/bảo trì. | Retry vô hạn có thể làm quá tải nặng hơn. |
| `504 Gateway Timeout` | Gateway/proxy không có phản hồi upstream đúng hạn. | Upstream **vẫn có thể** đã thực hiện side effect. |

### 7.3. API response có cấu trúc lỗi ổn định

```json
{
  "error": {
    "code": "BOOK_OUT_OF_STOCK",
    "message": "Không còn bản có thể mượn",
    "request_id": "REQ-202"
  }
}
```

`code` giúp client xử lý theo logic máy. `message` phục vụ diễn giải của con người và có thể được dịch, vì vậy không nên dùng cách so sánh chuỗi `message` làm giao thức chính.

### 7.4. Contract phải nói cả lỗi ứng dụng

HTTP 409 có thể báo “hết sách”, “phiên bản dữ liệu thay đổi” hoặc “khóa nghiệp vụ đã được dùng”. Mã HTTP là lớp khái quát; **application error code** chỉ rõ điều kiện cụ thể.

## 8. REST, RPC và các góc nhìn thiết kế API

**REST** là một phong cách kiến trúc có những ràng buộc như giao diện thống nhất, stateless interaction ở mức request và các nguyên tắc tương ứng. Không nên đồng nhất “gửi JSON qua HTTP” với việc chắc chắn đã triển khai đúng REST.

**RPC (Remote Procedure Call)** đưa ra abstraction gọi một thao tác ở tiến trình khác, thường mô tả theo service/method và kiểu dữ liệu của input/output.

### 8.1. Hai ví dụ biểu diễn cùng nghiệp vụ

Resource-oriented HTTP:

```text
POST /api/v1/loans
{"book_id":"BK-127","borrower_id":"MB-009"}
```

RPC-style:

```text
LoanService.CreateLoan(
    CreateLoanRequest(book_id="BK-127", borrower_id="MB-009")
)
```

Hai ví dụ có thể dùng **cùng transaction và cùng luật nghiệp vụ** ở server. Khác biệt chủ yếu ở **abstraction hợp đồng, cách mô hình hóa thao tác và công cụ giao tiếp**.

### 8.2. gRPC là một lựa chọn RPC, không phải tên chung của mọi RPC

Trong nhiều triển khai, gRPC dùng Protocol Buffers để định nghĩa thông điệp/giao diện và HTTP/2 làm transport; có khả năng unary, streaming và deadline theo API. Các tính năng và transport khác phụ thuộc phiên bản/triển khai cụ thể.

Không phải mọi RPC đều dùng gRPC, và không phải gRPC tự làm kết nối qua mạng đáng tin như lời gọi cục bộ.

### 8.3. Khi nào cân nhắc HTTP resource API?

- Cung cấp giao diện rộng cho browser/mobile và đối tác.
- Cần tận dụng hệ sinh thái HTTP proxy/cache/tools.
- Mô hình resource, status và content negotiation phù hợp.
- Team muốn contract ổn định và dễ kiểm tra qua công cụ HTTP.

### 8.4. Khi nào cân nhắc RPC?

- Các service nội bộ cần interface có kiểu rõ.
- Có nhiều lời gọi được mô tả thuận tiện dưới dạng method.
- Muốn hỗ trợ client code generation, streaming hoặc deadline theo framework.
- Đã có công cụ quản lý schema, auth, observability và versioning tương ứng.

Không có quy tắc “RPC luôn nhanh hơn” hay “REST luôn dễ hơn”. Hiệu năng còn phụ thuộc payload, transport, serialization, connection reuse, network, caching và bản chất nghiệp vụ.

### 8.5. Contract-first

Một chiến lược là mô tả hợp đồng trước khi viết handler:

- OpenAPI cho HTTP API theo phạm vi áp dụng.
- Protocol Buffers schema/IDL cho RPC theo công cụ.
- JSON Schema hoặc schema registry cho messages/events.

Tài liệu contract nên mô tả **semantics** ngoài cấu trúc dữ liệu: idempotency, quyền, deadline, trạng thái khi retry và tác dụng phụ.

## 9. Lời gọi cục bộ khác lời gọi qua mạng ở những điểm nào?

Xét:

```python
def get_book_local(book_id: str) -> dict[str, str]:
    return {"book_id": book_id, "title": "Ví dụ"}


book = get_book_local("BK-127")
```

Trong cùng process, hàm có thể dùng trực tiếp vùng nhớ và trả object theo cơ chế runtime. Với remote call, dữ liệu phải được **serialize, truyền qua transport, parse và xác thực** ở bên kia.

| Thuộc tính | Gọi hàm cục bộ | Gọi dịch vụ qua mạng |
| --- | --- | --- |
| Độ trễ | Thường rất nhỏ so với network call đơn giản. | Bao gồm network hop, queue, server processing, TLS/proxy theo mô hình. |
| Kiểu dữ liệu | Có thể trả trực tiếp object theo runtime. | Cần schema/encoding tương thích. |
| Lỗi | Exception/process failure theo ngôn ngữ. | Timeout, disconnect, DNS, TLS, network partition, server errors, application errors. |
| Kết quả khi mất phản hồi | Caller thường biết đường gọi nội bộ đã thất bại thế nào trong phạm vi process. | Caller có thể **không biết server đã commit hay chưa**. |
| Thứ tự | Theo flow và concurrency của process. | Bị ảnh hưởng bởi network, retry, server load và nhiều request. |
| Bảo mật | Cùng trust boundary nếu cùng process, nhưng vẫn cần quyền. | Cần identity/service authentication, TLS, policy mạng và authz rõ ràng. |
| Phiên bản | Các module có thể deploy cùng lúc. | Client/server có thể chạy nhiều version đồng thời. |
| Nguồn lực | Stack/heap/local call overhead. | Socket, connection pool, thread, queue, memory, bandwidth. |

### 9.1. Sai lầm “remote call là một hàm bình thường”

Mã như `catalog.get_book("BK-127")` có thể trông rất giống gọi hàm, nhưng bên dưới có thể là RPC qua hai vùng mạng và một proxy. Nếu biến nó thành một thao tác trong vòng lặp 1.000 lần, tổng độ trễ và tải backend có thể tăng lớn.

**Độ trong suốt cú pháp không đồng nghĩa độ trong suốt hành vi**: mạng có failure mode riêng.

### 9.2. Fan-out

Một request vào Loan service có thể tạo ra 5 remote calls; mỗi call lại tạo nhiều calls khác.

```text
Một request
   -> Loan API
       -> Member service
       -> Catalog service
           -> Price service
           -> Stock service
       -> Audit service
```

Nếu có 100 request/giây, một thiết kế fan-out quá lớn có thể tạo nhiều trăm hoặc hàng nghìn remote calls/giây ở downstream. Không chỉ số lượng services mà **đồ thị phụ thuộc và mức tải của từng cạnh** quyết định khả năng mở rộng.

### 9.3. N+1 remote calls

Nếu Loan service gọi catalog **mỗi cuốn một lần** để lấy tên của 100 sách, đó có thể là N+1 remote calls giống vấn đề N+1 query trong DB.

Giải pháp khả dĩ: **batch endpoint** lấy nhiều ID một lần, truyền projection dữ liệu cần thiết hoặc cache theo hợp đồng. Phải cân bằng kích thước payload, giới hạn request và độ mới dữ liệu.

## 10. Đồng bộ và bất đồng bộ: chính xác là đang nói về điều gì?

“Đồng bộ” có thể bị dùng cho hai nghĩa khác nhau:

1. **Synchronous request–response flow:** caller cần phản hồi trước khi tiếp tục bước phụ thuộc.
2. **Blocking execution:** thread bị chặn trong khi chờ.

Một API **async/nonblocking** có thể thực hiện request–response và vẫn **đợi kết quả logic**. Vì vậy cần nêu rõ ta đang bàn **flow** hay **cơ chế thực thi**.

### 10.1. Gọi nối tiếp

```text
Loan service               Member svc            Catalog svc
    |---- kiểm tra ---------->|
    |<--- kết quả ------------|
    |---- hỏi sách ------------------------------->|
    |<--- kết quả --------------------------------|
    |-- quyết định
```

Nếu hai lượt hỏi độc lập, cách nối tiếp có thể làm tổng thời gian gần tổng thời gian chờ của hai calls.

### 10.2. Fan-out concurrent rồi hợp nhất

```text
Loan service     |---- kiểm tra thành viên ------>|
                 |---- hỏi danh mục ----------------------->|
                 |<--- kết quả thành viên ------------------|
                 |<--- kết quả danh mục --------------------|
                 |-- khi đủ dữ liệu thì quyết định
```

Nếu cả hai calls độc lập và backend còn khả năng, chồng lấn thời gian chờ có thể làm latency gần **call chậm nhất + overhead**, thay vì tổng của cả hai.

Nhưng nếu quyết định thứ hai phải dùng kết quả thứ nhất (ví dụ phải có token mới), không thể bỏ qua quan hệ phụ thuộc chỉ vì muốn chạy nhanh.

### 10.3. Async I/O không tự chạy song song CPU

Một event loop có thể điều phối hàng nghìn requests đang chờ network bằng coroutines. Điều đó khác với việc có hàng nghìn lõi CPU đồng thời tính toán.

Nếu một coroutine xử lý bài toán CPU nặng mà không nhường, nó có thể **chặn loop** dù code có `async def`.

### 10.4. Tư duy deadline

Nếu API tổng thể có deadline 800 ms, service không nên cấp **800 ms cho mỗi downstream call nối tiếp** rồi vẫn mong trả đúng hạn.

Thực tế phải tính chi phí:

\[
T_{\text{total}}
=T_{\text{routing}}+T_{\text{dependencies}}+T_{\text{business}}+T_{\text{response}}
\]

trong mô hình các đoạn nối tiếp. Với calls chồng lấn, \(T_{\text{dependencies}}\) có thể gần max thay vì tổng, nhưng còn scheduling, contention và retry.

### 10.5. Cancellation khác rollback

Nếu client hủy chờ response, server vẫn có thể đang chạy và đã ghi DB. Caller phải phân biệt “không còn chờ” với “nghiệp vụ đã bị hoàn tác”.

## 11. Message broker và giao tiếp theo sự kiện

Thay vì caller đợi một response hoàn tất toàn bộ công việc, hệ thống có thể gửi **message** tới queue/topic và để consumer xử lý về sau.

```mermaid
flowchart LR
    A["Loan service"] -->|LoanCreated event| B["Message broker"]
    B --> C["Notification service"]
    B --> D["Analytics service"]
    B --> E["Audit projection"]
```

### 11.1. Command và event

- **Command:** yêu cầu một bên thực hiện việc gì đó. Ví dụ `SendLoanReminder`.
- **Event:** thông báo rằng sự kiện nghiệp vụ đã xảy ra. Ví dụ `LoanCreated`.

Đây là **vai trò của thông điệp trong kiến trúc**, không chỉ cấu trúc JSON. Một event phải có ngữ nghĩa thời điểm xảy ra và nguồn có thẩm quyền.

### 11.2. Queue và publish–subscribe

Với một **work queue**, nhiều consumers có thể cạnh tranh để nhận các công việc theo chính sách broker.

Với **pub/sub topic**, nhiều subscription/consumer groups có thể nhận những bản sao logic của cùng sự kiện theo thiết kế.

Không được khẳng định mọi broker luôn gửi “một event cho đúng một consumer duy nhất” hay “gửi tới tất cả instances”: điều đó phụ thuộc queue/topic, subscription group, partition và delivery policy.

### 11.3. Trạng thái accepted khác processed

Một API có thể trả:

```http
HTTP/1.1 202 Accepted
Location: /api/v1/jobs/JOB-102

{"job_id":"JOB-102","status":"PENDING"}
```

Điều này chỉ có ý nghĩa nếu ứng dụng định nghĩa **nơi lưu job**, cách client tra kết quả và điều gì xảy ra khi worker/broker hỏng. Nếu job chỉ nằm trong một list RAM có thể mất sau restart, phải nói rõ độ tin cậy hạn chế ấy.

### 11.4. Các bảo đảm thường gặp của broker

| Cơ chế | Ý nghĩa thực tế cần kiểm tra |
| --- | --- |
| Ack từ broker | Broker đã nhận message ở mức nào? In-memory hay durable log/quorum? |
| Ack từ consumer | Consumer báo đã nhận hay đã hoàn tất side effect? |
| At-most-once | Có thể mất message, hạn chế xử lý lặp theo mô hình. |
| At-least-once | Retry giúp tăng cơ hội giao nhận nhưng có thể xử lý **trùng**. |
| Ordering | Theo toàn topic, một partition/key hay từng queue? |
| Retention | Message được giữ trong bao lâu và khi nào có thể replay? |

Không được suy “đã dùng Kafka/RabbitMQ/queue” tự giải quyết duplicate, thứ tự nghiệp vụ hay atomicity khi ghi DB.

### 11.5. Webhook

**Webhook** là một cách hệ thống A chủ động gửi HTTP request tới một endpoint do hệ thống B đăng ký khi có sự kiện, theo hợp đồng của bên phát.

Đây là **một kỹ thuật thông báo**, thường cần signature verification, timeout, retry/idempotency và bảo vệ endpoint nhận. Không coi webhook chắc chắn chỉ đến một lần.

## 12. Chọn request–response hay event-driven?

| Nhu cầu | Request–response thường hợp | Event/message thường hợp |
| --- | --- | --- |
| Cần câu trả lời ngay để quyết định tiếp. | Có. | Có thể cần workflow dài và kết quả bất đồng bộ. |
| Tra cứu dữ liệu theo ID. | Có. | Event có thể cập nhật một read model, nhưng không thay mọi query. |
| Gửi email sau khi phiếu đã commit. | Có thể, nhưng giữ request chờ email dễ tăng độ trễ. | Thường phù hợp để decouple và retry. |
| Nhiều bên cần biết một sự kiện. | Caller có thể fan-out nhưng tăng coupling. | Pub/sub có thể giảm phụ thuộc trực tiếp. |
| Cần transaction xuyên nhiều thành phần. | Gọi tuần tự không tự tạo distributed transaction. | Event cũng không tự tạo distributed transaction. |
| Cần xử lý tải theo lô, backpressure. | Có thể dùng queue phía server. | Broker/worker thường thuận lợi theo kiến trúc. |

### 12.1. Cách kết hợp thường hiệu quả

Một ứng dụng có thể:

1. Nhận request HTTP tạo phiếu.
2. Thực hiện **transaction** ở Loan DB.
3. Ghi thông tin cần phát event vào **transactional outbox** cùng transaction.
4. Trả response theo kết quả commit.
5. Một worker phát event từ outbox đến broker.
6. Notification service tiêu thụ event và gửi email theo cơ chế retry/idempotency.

Đây không phải chuỗi bắt buộc cho mọi ứng dụng; nó minh họa **mỗi loại giao tiếp giải quyết một trách nhiệm**.

### 12.2. Eventual consistency

Sau khi Loan DB commit, read model ở Analytics service có thể chưa cập nhật ngay. Nếu hệ thống chọn **eventual consistency**, cần giải thích:

- Người dùng đọc dữ liệu từ nguồn nào?
- Khi nào được kỳ vọng dữ liệu mới xuất hiện ở projection?
- Nếu event đến muộn/trùng/lỗi, hệ thống khắc phục thế nào?

Không có cơ sở để hứa tất cả services đều nhìn thấy cùng trạng thái ngay lập tức chỉ vì một HTTP request đã trả 201.

## 13. Partial failure: một thành phần hỏng trong khi phần còn lại vẫn sống

Trong chương trình một tiến trình, một lỗi nghiêm trọng có thể làm toàn bộ tiến trình dừng. Trong hệ phân tán, **một node, một kết nối hoặc một dịch vụ có thể lỗi trong khi caller vẫn chạy bình thường**.

Ví dụ Loan API đang xử lý request:

```text
Loan service     Member service       Catalog service       Loan DB
     |                |                    |                   |
     |--- kiểm tra -->|                    |                   |
     |<-- hợp lệ -----|                    |                   |
     |------ hỏi tồn kho ----------------->|                   |
     |               mất đường mạng       X                   |
     |<--- timeout / kết quả không rõ                           |
     |                                                         |
```

Loan service vẫn sống. Member service có thể sống. Catalog service thậm chí **có thể vẫn sống và xử lý xong**, nhưng mạng giữa hai thành phần đã gặp sự cố.

### 13.1. Có những trạng thái người gọi khó phân biệt

Khi một request timeout, các khả năng gồm:

1. Request **chưa rời caller**.
2. Request đã được gửi nhưng bị mất trên đường đi.
3. Request đã tới server nhưng **chưa bắt đầu xử lý**.
4. Server đang xử lý nhưng quá chậm.
5. Server **đã hoàn tất** nhưng response bị mất.
6. Server hoàn tất một phần side effect rồi bị crash, tùy transaction boundary.

Caller không thể suy ra chính xác một trong các trạng thái chỉ từ thông báo “timeout”.

### 13.2. TCP delivery không phải transaction commit

TCP cung cấp một luồng byte tin cậy theo ngữ nghĩa của nó khi kết nối hoạt động, nhưng một ACK ở tầng TCP không xác nhận handler ứng dụng đã cập nhật DB.

Một HTTP response `201` thường nói về **kết quả của API**, còn durability của dữ liệu phụ thuộc những bước transaction và storage của server.

### 13.3. Network partition

Một **network partition** xuất hiện khi những thành phần không thể liên lạc qua mạng theo điều kiện cần thiết, trong khi một số phần vẫn hoạt động. Chúng có thể không biết chắc đối tác đang hỏng hay đơn giản không thể tiếp cận.

Đây là một khó khăn cơ bản của phân tán: **không nhận phản hồi trong một khoảng thời gian không chứng minh máy khác đã chết**.

### 13.4. Fault model

Khi thiết kế, cần biết hệ thống muốn chịu được loại lỗi nào:

- Process restart hoặc crash.
- Mất kết nối TCP hoặc DNS không tra được.
- Một host chậm nhưng không chết.
- Service tạm thời trả 503.
- DB commit rồi response bị mất.
- Một AZ/region mất kết nối.
- Đồng hồ giữa các node lệch nhau.

Không có một retry policy giải quyết mọi loại lỗi; một số lỗi cần **fail fast**, một số cần **retry** và một số cần **truy vấn trạng thái**.

## 14. Timeout và deadline: không được chờ vô hạn

Nếu Loan service đợi Catalog service mãi mãi, một client request có thể giữ tài nguyên lâu, kéo theo queue, socket, worker và connection pool bị chiếm.

### 14.1. Timeout là giới hạn chờ một thao tác

Ví dụ caller đặt timeout 300 ms cho một lần truy vấn catalog. Nếu không có response phù hợp trước hạn, caller có thể dừng **chờ** và chuyển sang nhánh lỗi.

**Điều không được phép suy:** Catalog service chắc chắn chưa thực hiện gì.

### 14.2. Deadline là mốc thời gian cuối cùng của toàn bộ công việc

Một request có thể có deadline tuyệt đối hoặc budget tính từ lúc bắt đầu:

```text
HTTP request budget: 800 ms
   |
   +-- network / proxy: 50 ms
   +-- member call:     150 ms
   +-- catalog call:    200 ms
   +-- DB transaction:  250 ms
   +-- response:         50 ms
   +-- reserve:         100 ms
```

Các số chỉ **minh họa phân bổ dự kiến**, không phải đo đạc. Nếu member và catalog có thể chạy concurrent, tổng thời gian dependency có thể khác tổng các phần; nếu một call dùng 600 ms, các bước sau có thể không còn đủ budget.

### 14.3. Truyền deadline xuống downstream

Nếu caller chỉ còn 120 ms trước deadline, việc mở downstream request với timeout 5 giây có thể tạo công việc không còn hữu ích cho request ban đầu.

Một chiến lược là **propagate remaining deadline**, đồng thời trừ overhead dự kiến. Tuy nhiên phải xét clock, cách framework biểu diễn deadline và việc task downstream có tôn trọng cancellation hay không.

### 14.4. Không dùng một timeout cho mọi giai đoạn

Có thể phân biệt:

- DNS resolution timeout.
- Connection establishment timeout.
- TLS handshake timeout.
- Read/response timeout.
- Overall request deadline.
- Timeout lấy connection từ pool.

Từng HTTP client/library có semantics khác nhau. Chọn “timeout 500 ms” mà không biết đó là **per-read** hay **end-to-end** có thể tạo hành vi sai kỳ vọng.

### 14.5. Thời gian đo và clock

Đo duration trên một máy nên ưu tiên **monotonic clock** theo API, thay vì dựa vào giờ tường có thể bị điều chỉnh bởi NTP.

Khi log được tạo trên nhiều máy, timestamp có thể lệch nhau. Không được suy thứ tự nhân quả chỉ bằng cách sắp tất cả timestamps nếu các đồng hồ chưa được đảm bảo đồng bộ theo mức cần thiết.

## 15. Retry: giúp vượt lỗi tạm nhưng có thể nhân đôi tác dụng phụ

Giả sử GET danh mục thất bại tạm thời. Client có thể thử lại nếu hợp đồng, thời hạn và trạng thái hệ thống cho phép.

Nhưng nếu request tạo phiếu mượn đã được server commit trước khi response thất lạc, **gửi lại POST với một ý định mới có thể tạo hai phiếu**.

### 15.1. Chỉ retry khi biết tác dụng

Một quyết định retry nên dựa vào:

1. **Lỗi thuộc loại nào?** Network timeout, 503, 429, 400, 403?
2. **Operation có an toàn để lặp không?** Read-only, idempotent, hay có side effect?
3. **Đã có request key/định danh để deduplicate chưa?**
4. **Còn đủ deadline/budget không?**
5. **Backend có thể đang quá tải không?** Có `Retry-After`, rate limit?

HTTP GET được thiết kế là safe, nhưng vẫn có thể gây truy cập tính phí hoặc hệ quả vận hành do implementation. Mã client phải hiểu **hợp đồng của dịch vụ cụ thể**, không chỉ nhìn method.

### 15.2. Exponential backoff

Nếu mỗi retry diễn ra ngay lập tức, một backend mới phục hồi có thể lại bị hàng nghìn clients dồn đến. **Exponential backoff** tăng thời gian chờ sau mỗi lần thất bại:

\[
d_k=\min(d_{\max}, d_0\cdot 2^k).
\]

Trong đó \(k=0,1,2,\ldots\) là chỉ số lần chờ giữa các lượt thử, \(d_0\) là thời gian cơ sở và \(d_{\max}\) là giới hạn.

### 15.3. Jitter

Nếu nhiều clients retry đúng các mốc \(100,200,400,\ldots\) ms, chúng có thể tiếp tục tạo các đợt đồng bộ (*thundering herd*). **Jitter** đưa một phần ngẫu nhiên vào delay để làm các đợt retry bớt trùng thời điểm.

```python
import random


def full_jitter_delay(
    attempt: int,
    base_seconds: float = 0.1,
    cap_seconds: float = 2.0,
) -> float:
    if attempt < 0 or base_seconds <= 0 or cap_seconds <= 0:
        raise ValueError("tham số không hợp lệ")
    ceiling = min(cap_seconds, base_seconds * (2 ** attempt))
    return random.uniform(0.0, ceiling)
```

Đây chỉ là **hàm tính delay**, không tự quyết định lỗi nào nên retry hoặc xử lý deadline. Trong hệ thống thực, hãy giới hạn cả **số lần, tổng thời gian, budget** và đồng thời không lặp tác dụng phụ sai.

### 15.4. Retry ở nhiều tầng có thể khuếch đại tải

Nếu một client retry 3 lần, gateway retry 3 lần và downstream library cũng retry 3 lần, một ý định logic có thể tạo tới **27 lần thử ở tầng dưới** trong mô hình nhân tầng đơn giản.

```text
3 (client) × 3 (gateway) × 3 (library) = 27 attempts
```

Cần xác định **tầng sở hữu retry**, không mặc định “mỗi layer tự retry cho chắc”.

### 15.5. Retry storm

Một service quá tải nên trả lỗi, callers retry nhanh, tăng tải khiến service càng quá tải. Vòng lặp này có thể gây outage lan rộng. Giải pháp có thể gồm backoff, jitter, concurrency limits, circuit breaker và load shedding.

## 16. Idempotency: lặp một yêu cầu mà không nhân đôi tác dụng nghiệp vụ

Một thao tác **idempotent** theo hợp đồng nếu áp dụng lại cùng một yêu cầu (trong ngữ cảnh đã xác định) không làm thay đổi **tác dụng dự định cuối cùng** so với một lần.

### 16.1. Ví dụ phân biệt

```text
PUT /profiles/MB-009
{"email":"member@example.com"}
```

Nếu semantics là “đặt email thành giá trị này”, thực hiện hai lần thường có tác dụng cuối cùng như một lần theo mô hình dữ liệu và điều kiện phù hợp.

```text
POST /loans
{"book_id":"BK-127","borrower_id":"MB-009"}
```

Nếu mỗi POST tạo một phiếu mới, hai lượt gọi **có thể tạo hai phiếu**. Muốn retry an toàn khi response bị mất, cần thiết kế thêm.

### 16.2. Idempotency key

Client gửi:

```http
POST /api/v1/loans HTTP/1.1
Idempotency-Key: REQ-202
Content-Type: application/json

{"book_id":"BK-127","borrower_id":"MB-009"}
```

Server có thể lưu:

```text
request_key = REQ-202
payload_fingerprint = ...
result = {"loan_id":"LN-001","status":"OPEN"}
```

Khi nhận lại **cùng key và cùng nội dung theo hợp đồng**, server trả kết quả đã ghi nhận hoặc trạng thái xử lý thích hợp thay vì tạo phiếu mới.

### 16.3. Key phải được bảo vệ tại nguồn lưu chung

Một dict trong memory của API instance không bảo vệ request đi sang instance khác hoặc sau restart.

Một mô hình dữ liệu:

```sql
CREATE TABLE request_results (
    request_key TEXT PRIMARY KEY,
    request_digest TEXT NOT NULL,
    loan_id TEXT NOT NULL
);
```

Khi dùng nhiều writers, cần **transaction/unique constraint** hoặc cơ chế tương đương tại nguồn dữ liệu có thẩm quyền để xử lý race khi hai request cùng key tới đồng thời.

### 16.4. Cùng key nhưng payload khác phải có policy

Nếu `REQ-202` được dùng lần đầu với `BK-127` nhưng lần sau với `BK-999`, server không được âm thầm trả cùng kết quả như thể hai yêu cầu giống nhau nếu hợp đồng cấm tái sử dụng key cho payload khác.

Policy có thể trả conflict hoặc lỗi rõ ràng; cần quy định **phạm vi key, TTL retention và cách so sánh request**.

### 16.5. Idempotency không hứa code chỉ chạy một lần

Handler có thể chạy lặp, broker có thể phát lại message; mục tiêu là **tác dụng nghiệp vụ được điều phối để không nhân đôi sai**. Cần hiểu ranh giới của bảo đảm, đặc biệt khi side effect trải nhiều hệ thống.

## 17. Circuit breaker, bulkhead và giới hạn đồng thời

Một service đang chậm có thể làm nhiều callers đợi và chiếm hết thread, connection hoặc worker pool.

### 17.1. Circuit breaker

**Circuit breaker** theo dõi lỗi theo policy và có thể chuyển giữa các trạng thái khái quát:

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: ngưỡng lỗi đạt
    Open --> HalfOpen: sau thời gian thử phục hồi
    HalfOpen --> Closed: đủ tín hiệu thành công
    HalfOpen --> Open: thử thất bại
```

- **Closed:** cho phép calls theo policy.
- **Open:** tạm từ chối/short-circuit để tránh gửi thêm tải tới dependency đang lỗi.
- **Half-open:** cho phép một số lượt thử giới hạn để đánh giá phục hồi.

Circuit breaker có thể giúp containment, nhưng **không tự sửa backend**. Nếu chính sách ngưỡng/thời gian sai, có thể từ chối những request lẽ ra thành công.

### 17.2. Bulkhead

**Bulkhead isolation** dành nguồn lực/giới hạn riêng cho nhóm dependencies hoặc loại công việc, để một dependency chậm không chiếm hết tài nguyên của mọi request khác.

Ví dụ Loan API có pool/concurrency budget riêng cho Member service và Catalog service, thay vì để một dependency sử dụng vô hạn toàn bộ worker.

### 17.3. Backpressure và admission control

Nếu 1.000 request/giây đến nhưng downstream chỉ xử lý 200 request/giây, queue sẽ tăng nếu không giới hạn. Biện pháp gồm:

- Bounded queue.
- Semaphore/in-flight limit.
- Rate limit hoặc từ chối sớm với status phù hợp.
- Chờ có deadline rõ.
- Batch và tối ưu backend.

Tăng số coroutine chờ từ 1.000 lên 100.000 không tự làm backend xử lý nhanh hơn.

### 17.4. Fallback

Nếu Catalog service lỗi, Loan API có thể dùng **dữ liệu cache đã được phép stale** để hiển thị tên sách, nhưng **không nhất thiết được dùng cache stale để quyết định còn bao nhiêu bản và ghi nhận phiếu mượn**.

Fallback phải được định nghĩa theo **độ nhạy nghiệp vụ và quyền hạn của dữ liệu**, không chỉ để tăng tỷ lệ trả HTTP 200.

### 17.5. Retry + circuit breaker + deadline phải phối hợp

Một request đã gần hết deadline không nên tiếp tục retry đến khi circuit breaker mở rồi vẫn trả kết quả sau khi client bỏ cuộc. Mọi biện pháp reliability cần cùng biết **lợi ích của công việc còn lại và giới hạn tài nguyên**.

## 18. Trạng thái, session và mô hình server stateless

Một API server được gọi là **stateless ở mức giao tiếp request** khi mỗi request chứa đủ thông tin cần thiết để server xử lý theo contract, không phụ thuộc một phiên giao tiếp được cất trong memory của một instance cụ thể.

Điều đó **không có nghĩa toàn hệ thống không có state**: đơn mượn, tài khoản, token/revocation và kết quả transaction vẫn phải được quản lý.

### 18.1. Lỗi lưu trạng thái nghiệp vụ chỉ trong một instance

```text
Instance A: LOANS["LN-001"] = ...
Instance B: LOANS = {}
Load balancer đưa request tiếp theo sang B
=> B không tìm được phiếu
```

Nếu thông tin cần tồn tại và được chia sẻ giữa instances, cần **nguồn dữ liệu có thẩm quyền** tách khỏi vòng đời instance hoặc cơ chế state replication/affinity được thiết kế rõ.

### 18.2. Sticky sessions

Load balancer có thể cố đưa một client tới cùng instance theo chính sách (*session affinity/sticky session*). Nó có thể giúp một số ứng dụng legacy, nhưng không làm trạng thái process tự bền vững nếu instance chết hay bị thay.

### 18.3. Token không tự chứng minh mọi quyền

Client có thể gửi access token để server xác thực. Server vẫn phải:

- Xác minh token theo cơ chế và trust configuration.
- Kiểm tra audience/issuer/expiry hoặc những điều kiện tương ứng.
- Kiểm tra quyền đối với **resource cụ thể**.
- Xử lý chính sách revocation và dữ liệu account thay đổi theo mô hình hệ thống.

Token hợp lệ không có nghĩa caller được mượn bất kỳ cuốn sách nào.

### 18.4. Dữ liệu phiên và cache

Một session có thể được lưu ở DB, cache phân tán hoặc thiết kế token stateless, mỗi cách có tradeoff về revocation, độ trễ, quyền riêng tư và khả năng chịu lỗi.

Hệ thống nên phát biểu rõ “stateless **ở tầng nào**”, tránh suy rằng mọi thứ được lưu trong RAM server đều vô hại khi scale.

## 19. Service identity, TLS và quyền truy cập giữa dịch vụ

Một request đi qua mạng có thể bị quan sát, sửa hoặc giả mạo trong những mô hình đe dọa khác nhau. Chỉ biết IP nguồn hoặc tên service **không đủ** để xác minh caller được phép thực hiện giao dịch.

### 19.1. Ba trách nhiệm khác nhau

| Trách nhiệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication** | Ai đang gửi request? | Xác minh access token, client certificate, service identity. |
| **Authorization** | Bên đó được phép làm gì? | Member service chỉ được đọc trạng thái thành viên; Loan service được tạo phiếu theo policy. |
| **Confidentiality/integrity in transit** | Dữ liệu truyền có bị nghe trộm/sửa đổi không? | TLS với xác thực endpoint phù hợp. |

Ba trách nhiệm **có liên quan nhưng không thay thế nhau**. Kết nối TLS được thiết lập thành công không có nghĩa caller được quyền sửa bảng tồn kho.

### 19.2. HTTPS với xác thực server

Khi Loan service gọi `https://catalog.example.com`, HTTP client nên xác thực chứng chỉ TLS và hostname theo cơ chế tin cậy được cấu hình.

Kết nối tới một IP đúng định tuyến nhưng không kiểm tra hostname/chứng chỉ có thể khiến ứng dụng trao dữ liệu cho endpoint không mong muốn.

### 19.3. mTLS

**Mutual TLS** có thể cho phép cả client và server xác thực danh tính dựa trên chứng chỉ theo một mô hình tin cậy.

Nó phù hợp cho một số giao tiếp service-to-service, nhưng:

- Phải quản lý vòng đời chứng chỉ, trust roots và rotation.
- Danh tính được xác thực phải được ánh xạ tới **quyền nghiệp vụ**.
- Một kết nối mTLS vẫn có thể mang payload sai schema hoặc một thao tác không được phép.

### 19.4. Identity của người dùng qua nhiều service

Một người dùng gọi Loan API. Loan API sau đó gọi Catalog API. Catalog API cần biết:

- Đây là **Loan service** đang gọi, hay người dùng cuối?
- Request đang thực hiện thay mặt người dùng nào?
- Service có quyền thay người dùng thực hiện thao tác này không?
- Dữ liệu nào có thể được tiết lộ cho vai trò đó?

Không được tự tiện tin một header do caller đặt như `X-User-Id` nếu không có gateway/trust boundary được kiểm soát. Một số thiết kế dùng token exchange, delegated authorization hoặc service identity kết hợp user context theo chính sách.

### 19.5. Secret và log

Không ghi bearer tokens, private keys hoặc password vào log, query string hay error response. Request ID giúp theo dõi mà không cần sao chép dữ liệu xác thực nhạy cảm.

### 19.6. Zero trust là tập nguyên tắc, không chỉ bật TLS

Xem mọi request vượt trust boundary cần được xác thực/ủy quyền theo policy thích hợp. Không dựa duy nhất vào việc IP nằm trong subnet private hoặc service chạy cùng cluster.

## 20. Dữ liệu và phiên bản: client/server có thể được deploy vào những lúc khác nhau

Trong hệ thống nhiều service, Loan service có thể đang chạy phiên bản mới trong khi Catalog service còn phiên bản cũ. Vì vậy API contract cần **evolve có kiểm soát**.

### 20.1. Thêm trường thường dễ hơn xóa trường

Schema v1:

```json
{"book_id":"BK-127","title":"Ví dụ"}
```

Schema v2:

```json
{"book_id":"BK-127","title":"Ví dụ","category":"Computer Science"}
```

Một client được thiết kế để **bỏ qua trường chưa biết** có thể vẫn đọc được v2. Nhưng đây là đặc tính của parser/contract cụ thể, không phải bảo đảm tự động cho mọi schema/RPC.

### 20.2. Thay đổi phá tương thích

Ví dụ đổi `book_id` thành `id` và xóa trường cũ. Client version trước có thể thất bại ngay lập tức.

Cần cân nhắc:

- Versioning endpoint/schema.
- Expand–migrate–contract.
- Đọc hai định dạng trong giai đoạn chuyển đổi.
- Deprecation window và thông báo cho consumers.
- Contract tests giữa producer/consumer.

### 20.3. Kiểu số, thời gian và số tiền

Một bên gửi `price=12.5` mà không ghi đơn vị tiền tệ hoặc quy tắc làm tròn, bên kia có thể xử lý sai. Với timestamps, cần quy định timezone/offset, độ chính xác và ngữ nghĩa nghiệp vụ.

Một hợp đồng đúng phải nêu **ý nghĩa của dữ liệu**, không chỉ `number` hay `string`.

### 20.4. Nullable, optional và absent

Trường `due_date`:

- Không có trong message.
- Có nhưng giá trị `null`.
- Có giá trị chuỗi ngày hợp lệ.

Ba trạng thái có thể mang ý nghĩa khác nhau theo schema. Một PATCH API cần quy định rõ “vắng mặt” có nghĩa giữ nguyên hay xóa giá trị, không suy tùy ý.

### 20.5. Version của event

Message `LoanCreated` có thể nằm trong broker vài ngày rồi được replay bởi consumer mới. Nếu schema event đã thay đổi, consumer phải biết cách đọc các phiên bản cũ còn trong retention.

Event schema compatibility thường cần xét **cả producer mới và consumer mới**, không chỉ API online hiện tại.

### 20.6. Consumer-driven contract tests

Một consumer có thể mô tả những trường/semantics mà nó thật sự phụ thuộc. Contract test giúp phát hiện producer đổi định dạng phá consumer. Nhưng test này không thay thế integration test về network, authentication, timeout hoặc DB consistency.

## 21. Ai sở hữu dữ liệu, ai được phép ghi?

Trong microservice design, việc phân chia data ownership giúp xác định trách nhiệm và phạm vi transaction.

Ví dụ:

- Member service sở hữu trạng thái thành viên.
- Catalog service sở hữu metadata sách.
- Loan service sở hữu phiếu mượn.
- Stock service (nếu tách riêng) có thể sở hữu bản có thể cho mượn và phép giữ chỗ.

### 21.1. Không nên cho mọi service cùng sửa chung một bảng mà không có ranh giới

Nếu Loan, Catalog và Notification service đều trực tiếp sửa `book_stock` trong cùng một DB, khó xác định:

- Ai bảo vệ invariant tồn kho?
- Ai kiểm tra quyền cập nhật?
- Thay schema có ảnh hưởng những dịch vụ nào?
- Service nào chịu trách nhiệm sửa dữ liệu sai?

Chia service mà vẫn cho mọi service sửa trực tiếp DB của nhau có thể giữ nguyên coupling dữ liệu trong khi tăng thêm network coupling.

### 21.2. Gọi API không tự tạo transaction xuyên dịch vụ

```text
Loan service:
  1. Gọi Stock service: giữ một bản -> thành công
  2. Ghi Loan DB: tạo phiếu -> thất bại
```

Kết quả có thể là một bản bị giữ chỗ nhưng không có phiếu. Hai thao tác thuộc hai nguồn state; không thể suy “cả hai chạy trong một HTTP request” nghĩa là atomic.

### 21.3. Distributed transaction

Có những giao thức như **two-phase commit (2PC)** để điều phối transaction giữa các participants hỗ trợ mô hình ấy, nhưng chúng có chi phí, trạng thái chờ và điều kiện hoạt động/failure riêng.

Không nên tuyên bố mọi HTTP service tự tham gia được một transaction 2PC chỉ bằng cách gửi header hoặc mở một transaction cục bộ.

### 21.4. Saga

Một **saga** là cách tổ chức chuỗi thao tác cục bộ với các bước xử lý lỗi/hoàn tác bù trừ (*compensations*) theo workflow:

```text
1. ReserveStock      -> thành công
2. CreateLoan        -> thất bại
3. ReleaseStock      -> compensation
```

Compensation **không nhất thiết là phép đảo ngược vật lý hoàn hảo**. Ví dụ đã gửi email cho người dùng thì không thể làm người nhận “chưa từng nhìn thấy email”; có thể phải gửi thông báo sửa.

### 21.5. Orchestration và choreography

- **Orchestration:** một coordinator định hướng các bước workflow, theo dõi tiến độ/lỗi và ra lệnh cho participants.
- **Choreography:** các services phản ứng với những sự kiện được công bố, không có một coordinator trung tâm duy nhất cho mọi bước.

Cả hai có ưu/nhược về độ rõ của luồng điều khiển, coupling, khả năng quan sát và xử lý lỗi. Chọn dựa vào độ phức tạp thực tế, không phải phong trào kiến trúc.

### 21.6. Định nghĩa trạng thái trung gian

Một phiếu có thể đi qua:

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Reserved: giữ được sách
    Reserved --> Confirmed: lưu phiếu thành công
    Reserved --> Compensating: ghi phiếu thất bại
    Compensating --> Failed: nhả giữ chỗ thành công
    Pending --> Failed: không đủ sách
```

Trong hệ thật, có thể cần các trạng thái như `UNKNOWN`, `RETRYING` hoặc `NEEDS_MANUAL_REVIEW` khi compensation cũng thất bại. Không được đơn giản che đi trường hợp chưa biết kết quả.

## 22. Transactional outbox và sự kiện sau commit

Giả sử Loan DB đã commit, nhưng ứng dụng crash trước khi gửi `LoanCreated` lên broker. Notification service sẽ không biết cần gửi email nếu không có cơ chế phục hồi.

Ngược lại, nếu phát event **trước commit** rồi commit thất bại, Notification service có thể thông báo một phiếu không tồn tại.

### 22.1. Dual-write problem

```text
DB commit thành công ----X---- gửi broker thất bại

hoặc:

gửi broker thành công ----X---- DB commit thất bại
```

Hai hệ thống không tự cùng nằm trong một transaction cục bộ.

### 22.2. Mẫu transactional outbox

Trong **một transaction ở Loan DB**, ghi:

1. Phiếu mượn.
2. Một record trong bảng `outbox` đại diện event cần phát.

Sau commit, một worker lấy event chưa phát từ outbox và gửi broker:

```mermaid
flowchart LR
    A["HTTP handler"] --> T["DB transaction"]
    T --> L["loan row"]
    T --> O["outbox row"]
    O --> W["Outbox publisher"]
    W --> B["Message broker"]
    B --> N["Notification consumer"]
```

### 22.3. Outbox không bảo đảm gửi đúng một lần vật lý

Nếu publisher gửi broker thành công nhưng crash trước khi đánh dấu event đã gửi, nó có thể phát lại. Vì vậy **consumer vẫn cần idempotency/deduplication**, còn outbox worker phải có chiến lược retry/claim/checkpoint phù hợp.

Outbox giúp **không bỏ quên ý định phát sự kiện đã commit**, trong phạm vi transaction và cơ chế vận hành đúng, chứ không tự tạo giao hàng exactly-once ở mọi tầng.

### 22.4. Event ID và ordering

Một event có thể chứa:

```json
{
  "event_id": "EV-101",
  "event_type": "LoanCreated",
  "loan_id": "LN-001",
  "aggregate_version": 4,
  "occurred_at": "2026-11-29T09:00:00Z"
}
```

`event_id` hỗ trợ deduplication; `aggregate_version` giúp phát hiện trùng/out-of-order cho một entity theo quy tắc nghiệp vụ; `occurred_at` phục vụ quan sát nhưng không tự đảm bảo thứ tự tuyệt đối trên mọi máy.

## 23. Service discovery và load balancing

Trong môi trường có nhiều instances, client cần tìm **điểm có thể phục vụ** mà không cứng hóa địa chỉ từng process.

### 23.1. Discovery qua tên

Một client có thể dùng:

- DNS record cho service domain.
- Internal cluster DNS.
- Registry/service discovery API.
- Sidecar/proxy/service mesh được cấu hình.

Mỗi cơ chế có chính sách TTL, health, cập nhật endpoints và handling của client khác nhau.

### 23.2. Client-side và server-side load balancing

| Kiểu | Ai chọn instance? | Điểm cần hiểu |
| --- | --- | --- |
| **Client-side** | Thư viện client/sidecar chọn từ danh sách endpoints. | Client cần cập nhật discovery/health và policy chọn. |
| **Server-side** | Client gọi một proxy/load balancer; proxy chọn backend. | Proxy trở thành một thành phần cần quan sát/scale/HA. |

Không phải lúc nào “một hostname → một IP → một backend” cũng đúng. Một IP có thể đại diện load balancer, và một hostname có thể trả nhiều IP.

### 23.3. Các chiến lược phân tải

- Round-robin hoặc weighted selection.
- Least-connections/least-loaded theo metric sẵn có.
- Consistent hashing/affinity khi cần chia dữ liệu theo key.
- Health-aware routing và zone-aware routing.

Không có chiến lược bảo đảm mọi request có thời gian xử lý bằng nhau. Một request xử lý báo cáo dài có thể chiếm worker lâu hơn request đọc tên sách.

### 23.4. Health check

**Liveness** hỏi process còn có thể hoạt động không theo kiểm tra phù hợp. **Readiness** hỏi instance có sẵn sàng nhận traffic mới không. Một service có thể sống nhưng chưa ready vì đang migrate hoặc chưa kết nối dependency.

Một health endpoint trả 200 cũng **không chứng minh mọi thao tác nghiệp vụ đều thành công**. Health check phải đủ hữu ích nhưng không làm quá tải downstream.

### 23.5. Connection pooling

Thiết lập TCP/TLS mới cho từng remote call có thể tốn overhead. HTTP client thường dùng **connection pool/keep-alive** để tái sử dụng connection theo protocol.

Cần chú ý:

- Số connection tối đa và timeout lấy connection.
- Idle connection có thể bị đóng ở phía server/proxy.
- DNS đổi IP nhưng connection cũ vẫn trỏ endpoint cũ.
- HTTP/2 có thể multiplex nhiều streams trên cùng connection, với giới hạn tương ứng.

Không được đánh đồng “100 requests đang chờ” với “chắc chắn 100 TCP connections”.

### 23.6. Load balancing không tự sửa trạng thái cục bộ

Nếu phiếu mượn chỉ nằm trong memory instance A, request tiếp theo sang instance B có thể không thấy dữ liệu. Load balancer chỉ chọn nơi gửi request; **nguồn sự thật và replication/session strategy** mới giải quyết state sharing.

## 24. Caching giữa dịch vụ: giảm lời gọi nhưng có nguy cơ dữ liệu cũ

Một Loan service thường xuyên tra cứu tên sách `BK-127` có thể cache tên sách trong một khoảng thời gian.

### 24.1. Những dữ liệu dễ cache hơn

- Metadata ít thay đổi (tên sách, thể loại).
- Kết quả tra cứu có contract freshness rõ.
- Dữ liệu công khai không phụ thuộc quyền người dùng.

### 24.2. Những dữ liệu cần thận trọng

- Số bản sách còn có thể mượn.
- Hạn mức mượn của thành viên.
- Trạng thái thanh toán.
- Quyền vừa bị thu hồi.

Nếu cache trả **available=1** trong khi DB đã là 0, caller vẫn phải để nguồn có thẩm quyền quyết định việc mượn thông qua transaction/conditional update.

### 24.3. Cache key và tenant isolation

Nếu dữ liệu trả về phụ thuộc user hoặc tenant, cache chỉ theo `book_id` có thể đưa dữ liệu của người này cho người khác. Cache key và policy phải bao gồm **ngữ cảnh quyền** cần thiết và không lưu nhầm dữ liệu bí mật trong cache công khai.

### 24.4. TTL và invalidation

TTL giới hạn tuổi cache theo policy; nó không chứng minh record đang đúng tại mọi thời điểm trước khi hết hạn. Event-based invalidation có thể cải thiện freshness nhưng event có thể đến trễ hoặc mất theo failure model.

### 24.5. Cache stampede

Khi một key phổ biến hết hạn, hàng nghìn requests cùng gọi downstream để tái tạo. Có thể dùng single-flight, bounded concurrency, jittered TTL hoặc stale-while-revalidate theo hợp đồng.

Nếu service đang quá tải, cache miss storm có thể khuếch đại lỗi, tương tự retry storm.

## 25. Mở rộng hệ thống: scale-out không chỉ là tăng instance count

Nếu Loan service có ba instances thay vì một, tổng năng lực xử lý request **có thể tăng**, nhưng chỉ khi những bottlenecks khác không giới hạn.

### 25.1. Scale up và scale out

- **Scale up:** tăng tài nguyên cho một máy/instance.
- **Scale out:** tăng số instances/nodes phân phối công việc.

Scale-out thường đòi thiết kế session/state sharing, load balancer, DB capacity và monitoring đa instance.

### 25.2. Đồ thị phụ thuộc tạo giới hạn

```text
100 Loan instances ---> 1 DB primary có write capacity hữu hạn
```

Tăng số Loan instances có thể khiến DB bị tranh chấp, queue sâu và latency cao hơn thay vì tăng số phiếu được commit.

### 25.3. Amdahl áp dụng như một phép nhắc

Một phần công việc không chia được hoặc một điểm tranh chấp chung sẽ giới hạn speedup. Không nên kỳ vọng “n máy = nhanh n lần” nếu cần đồng bộ tại một DB row nóng, cùng giới hạn CPU hoặc network.

### 25.4. Availability không tự tăng bằng số instances

Nếu cả ba instances dùng chung một database không có kế hoạch failover, DB outage vẫn có thể làm toàn dịch vụ mất khả năng phục vụ.

Cần xét **failure domains**: host, zone, network, registry, secrets, identity provider, storage. Chỉ nhân bản application tier không giải quyết mọi điểm lỗi chung.

### 25.5. Queueing và định luật Little

Trong hệ ổn định với định nghĩa đo phù hợp:

\[
L=\lambda W
\]

trong đó \(L\) là số công việc trung bình trong hệ, \(\lambda\) là throughput trung bình và \(W\) là thời gian công việc nằm trong hệ.

Ví dụ service hoàn tất 200 requests/giây, latency trung bình 0,1 giây thì trung bình khoảng 20 requests đang ở trong hệ. **Tăng số in-flight** khi backend đã bão hòa có thể chỉ làm \(W\) tăng chứ không làm \(\lambda\) tăng.

### 25.6. Capacity planning

Để chọn số instances:

1. Đo workload đại diện và bottleneck.
2. Định nghĩa latency SLO, throughput cần đạt và tỉ lệ lỗi chấp nhận.
3. Đo connection pool, DB queue, CPU, RAM, network, cache hit.
4. Thử scale từ ít đến nhiều, quan sát điểm bão hòa.
5. Giữ headroom cho traffic burst, rolling deploy và failure of an instance.

Không dùng số người dùng đăng ký như chỉ số duy nhất để tính số worker. Cần biết **mức yêu cầu đồng thời và mức tiêu thụ nguồn lực**.

## 26. Ví dụ Python: client gọi một HTTP server cục bộ

Mục tiêu ví dụ là nhìn rõ hai **tiến trình có thể trao đổi qua HTTP**, không cần môi trường cloud. Đây là **mã minh họa cho việc học**, không được chạy tự động trong tài liệu và không phải web server production.

### 26.1. Server đơn giản

```python
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


BOOKS = {
    "BK-127": {"book_id": "BK-127", "title": "Ví dụ sách", "available": 3},
}


class BookHandler(BaseHTTPRequestHandler):
    def send_json(self, status: int, value: object) -> None:
        payload = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self) -> None:
        prefix = "/api/v1/books/"
        if not self.path.startswith(prefix):
            self.send_json(404, {"error": {"code": "NOT_FOUND"}})
            return

        book_id = self.path[len(prefix):]
        if "/" in book_id or "?" in book_id or not book_id:
            self.send_json(400, {"error": {"code": "BAD_BOOK_ID"}})
            return

        book = BOOKS.get(book_id)
        if book is None:
            self.send_json(404, {"error": {"code": "BOOK_NOT_FOUND"}})
            return

        self.send_json(200, book)


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 8081), BookHandler)
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
```

Giải thích:

- `127.0.0.1` chỉ chấp nhận kết nối qua **loopback IPv4** trên máy chạy server theo bind đã chọn.
- `8081` là cổng TCP trong ví dụ, không phải port 443 của HTTPS.
- `BaseHTTPRequestHandler` cung cấp API đọc HTTP request cơ bản.
- `send_json` tạo body UTF-8, điền `Content-Length` là **số byte**, không lấy số ký tự Unicode.
- `ThreadingHTTPServer` có thể xử lý nhiều connections bằng threads theo khả năng thư viện, nhưng không tự làm dữ liệu toàn cục an toàn cho cập nhật concurrent.

**Giới hạn quan trọng:** handler chỉ GET với dữ liệu tĩnh, không TLS, không authentication, không rate limit, không resource quotas phù hợp production. Mã chỉ nên dùng trên localhost trong môi trường thực hành được phép. Không sử dụng nguyên mẫu này làm dịch vụ công khai.

### 26.2. Client đơn giản

```python
import json
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


def fetch_book(book_id: str) -> dict:
    if not book_id or "/" in book_id or "?" in book_id:
        raise ValueError("book_id không hợp lệ theo ví dụ")

    url = f"http://127.0.0.1:8081/api/v1/books/{book_id}"
    try:
        with urlopen(url, timeout=2.0) as response:
            if response.status != 200:
                raise RuntimeError("response status không mong đợi")
            payload = response.read(64 * 1024 + 1)
            if len(payload) > 64 * 1024:
                raise ValueError("response quá lớn")
            value = json.loads(payload.decode("utf-8"))
            if not isinstance(value, dict) or value.get("book_id") != book_id:
                raise ValueError("response sai schema tối thiểu")
            return value
    except HTTPError as exc:
        raise RuntimeError(f"HTTP error status={exc.code}") from exc
    except URLError as exc:
        raise RuntimeError("Không kết nối được tới dịch vụ") from exc


# Chỉ gọi khi server localhost ví dụ đã được khởi chạy:
# print(fetch_book("BK-127"))
```

Đây là **mô hình tối giản**, chưa hỗ trợ query encoding tổng quát, redirect policy, authentication, TLS, connection pooling hay retry/idempotency. Nó chỉ minh họa caller cần:

1. Xây endpoint.
2. Đặt timeout.
3. Gửi HTTP request.
4. Xử lý HTTP/network errors.
5. Giải mã và **kiểm tra schema** của response.

Nếu mở server bằng mã trên trong một tiến trình rồi gọi client ở tiến trình khác trên cùng máy, chúng trao đổi bằng **socket/network stack** thay vì truyền trực tiếp dict giữa hai process.

### 26.3. Biên tin cậy của response

Một response có status 200 nhưng body `{"book_id":"BK-999"}` không hợp lệ đối với yêu cầu `BK-127` theo contract của ví dụ. Client cần kiểm tra **nội dung**, không chỉ status.

Trong ứng dụng thực, cần schema validation đầy đủ, giới hạn kích thước và xử lý những loại lỗi client library có thể phát sinh như decode/protocol errors, timeouts và cancellations.

### 26.4. Khi chuyển sang HTTPS

Một client dùng `https://...` cần xác thực TLS certificate/hostname theo thư viện và policy. Không nên vô hiệu hóa kiểm tra certificate chỉ để “cho hết lỗi” trong production; điều đó thay đổi security boundary.

## 27. Quan sát giao tiếp: logs, metrics và distributed tracing

Khi một request đi qua nhiều services, biết riêng HTTP 500 ở gateway không đủ xác định tầng gây lỗi.

### 27.1. Correlation ID

Một request logic có thể gắn ID:

```text
request_id = REQ-202
```

Các services ghi metadata phù hợp:

```text
Gateway: request_id=REQ-202 start
Loan:    request_id=REQ-202 member lookup start
Member:  request_id=REQ-202 returned 200
Loan:    request_id=REQ-202 stock reservation start
Stock:   request_id=REQ-202 returned timeout
Gateway: request_id=REQ-202 returned 504
```

ID giúp liên hệ events, nhưng phải **không dùng nó làm token xác thực**. Nếu caller được tự đưa ID, hệ thống cần kiểm tra định dạng/độ dài và tránh để header không tin cậy gây log injection hoặc xung đột.

### 27.2. Trace ID và spans

**Distributed tracing** theo dõi một thao tác logic qua những ranh giới network:

```text
Trace T-100
  Span Gateway request (0 ms -> 410 ms)
    Span Loan handler (15 ms -> 390 ms)
      Span Member RPC (25 ms -> 100 ms)
      Span Catalog RPC (25 ms -> 280 ms)
      Span DB transaction (290 ms -> 370 ms)
```

Các spans có quan hệ **cha–con** theo ngữ cảnh trace. Trường hợp calls chồng lấn, cộng tất cả span duration sẽ **đếm trùng thời gian**, không bằng latency end-to-end.

### 27.3. Metrics theo dependency

| Metric | Giá trị đối với gỡ lỗi |
| --- | --- |
| Request rate | Tải hiện tại và thay đổi sau deploy. |
| Error rate | Tỷ lệ thất bại theo service, endpoint, loại lỗi. |
| Latency p50/p95/p99 | Phân bố độ trễ, đặc biệt tail latency. |
| In-flight requests | Số việc đang xử lý/chờ. |
| Connection pool waiting | Áp lực lên pool. |
| Queue depth/age | Backpressure và tình trạng tồn đọng. |
| Retry count | Khả năng khuếch đại tải. |
| Circuit breaker state | Dependency đang bị hạn chế theo policy? |
| DB transaction latency | Thời gian ghi/đợi lock/commit. |
| Broker consumer lag | Consumer có theo kịp message rate không? |

### 27.4. RED và USE như cách đặt câu hỏi

- **RED:** Rate, Errors, Duration cho dịch vụ được gọi.
- **USE:** Utilization, Saturation, Errors cho những tài nguyên như CPU, disk, pool.

Đây là hai góc nhìn bổ sung, không phải toàn bộ SRE methodology. Tỷ lệ HTTP 200 cao vẫn có thể che một lỗi **dữ liệu nghiệp vụ sai** nếu các invariant không được đo.

### 27.5. Cardinality

Gắn `user_id` hoặc `request_id` làm nhãn của mọi time-series metric có thể tạo lượng series cực lớn, làm hệ thống metrics tốn kém. Những ID có độ phân biệt cao thường phù hợp hơn ở **logs/traces** với chính sách bảo vệ dữ liệu.

### 27.6. Log phải được bảo vệ

Không đưa access token, password, cookie, dữ liệu người dùng nhạy cảm hoặc thông tin thanh toán vào log chỉ để gỡ lỗi. Trace context cũng cần được xác thực/lọc theo trust boundary để tránh rủi ro spoofing và lộ dữ liệu.

## 28. Độ trễ end-to-end, fan-out và tail latency

Giả sử một request Loan API gọi **hai dịch vụ độc lập**: Member mất 100 ms, Catalog mất 220 ms; xử lý khác mất 80 ms.

### 28.1. Gọi tuần tự

Trong mô hình không có overlap và bỏ qua overhead khác:

\[
T_{\mathrm{seq}}\approx100+220+80=400\text{ ms}.
\]

### 28.2. Gọi concurrent

Nếu khởi động hai calls cùng thời điểm, không có contention:

\[
T_{\mathrm{conc}}\approx\max(100,220)+80=300\text{ ms}.
\]

Lợi ích là **chồng lấn thời gian chờ**, không có nghĩa hai requests cùng dùng hai lõi CPU trong suốt 220 ms.

### 28.3. Fan-out làm tăng rủi ro tail latency

Nếu một request phải chờ **tất cả** 10 dependencies, thì chỉ cần một dependency chậm để toàn request chậm. Nếu các events độc lập trong mô hình giản lược và mỗi dependency đáp ứng deadline với xác suất \(p\), xác suất cả 10 cùng đáp ứng là \(p^{10}\), không phải \(p\).

Ví dụ \(p=0{,}99\):

\[
0{,}99^{10}\approx0{,}904.
\]

Đây là **ví dụ giả định độc lập**, không phải định luật đo mọi hệ thống thực. Các dependencies có thể cùng chịu lỗi mạng/DB chung; trong thực tế thường có **correlated failures** và phân bố không đơn giản.

### 28.4. Hedged requests cần thận trọng

Một số hệ thống gửi thêm yêu cầu đọc thứ hai khi yêu cầu đầu đang quá chậm để giảm tail latency. Nhưng điều đó tăng tải, có thể làm backend tệ hơn và **không phù hợp cho side effects không idempotent** nếu thiếu giao thức an toàn.

Không coi speculative/hedged retry là giải pháp mặc định cho mọi API.

### 28.5. Đo latency thực tế

Nên tách:

- DNS/service discovery.
- TCP connection/TLS handshake.
- Proxy queue.
- Downstream handler/DB processing.
- Response transfer.
- Client parsing.

Nhiều đoạn có thể chồng lấn hoặc được cache; phân rã chỉ đúng khi có trace/metric theo mốc đo rõ. **Không thể cộng tất cả span durations** để suy latency nếu spans có overlap.

## 29. Kiểm thử giao tiếp phân tán

Ngoài unit test logic nghiệp vụ, hệ thống cần thử những điều kiện chỉ xuất hiện khi có nhiều tiến trình và network.

### 29.1. Contract test

Kiểm tra request/response theo schema và semantics:

- Status 200/201/4xx/5xx.
- Trường bắt buộc, trường tùy chọn, định dạng ngày/số.
- Quy tắc lỗi, permission và retry.
- Phiên bản producer/consumer trong giai đoạn rolling deploy.

### 29.2. Integration test

Dựng các services thật hoặc môi trường tương đương trong phạm vi kiểm soát để xác minh:

- Client có thể resolve endpoint và kết nối đúng.
- TLS/mTLS/auth diễn ra theo policy.
- DB transaction và event producer/consumer phối hợp đúng.
- Không phụ thuộc ngầm vào địa chỉ localhost khi chạy nhiều container.

### 29.3. Fault injection

Trong môi trường test được phép, có thể mô phỏng:

- Server trả 503.
- Connection bị reset.
- Response bị trì hoãn quá deadline.
- Broker gửi trùng message.
- Replica trả stale read.
- Một instance bị ngừng giữa workflow.
- DB commit thành công nhưng response bị mất.

Test phải xác minh **trạng thái cuối và số side effects**, không chỉ “client có thấy lỗi không”.

### 29.4. Retry test với request ID

Một test có kiểm soát:

1. Gửi `REQ-202` với payload mượn `BK-127`.
2. Cho DB commit thành công.
3. Cố tình làm mất response phía client test.
4. Gửi lại cùng request key.
5. Kiểm tra chỉ có **một phiếu nghiệp vụ**, cùng kết quả theo contract.

Nếu hai instance web xử lý hai lần gọi song song, test phải kiểm tra ràng buộc duy nhất/key tại DB, không chỉ một dict cục bộ.

### 29.5. Kiểm thử tải và độ trễ đuôi

Khi tăng concurrency, đo throughput, p95/p99, tỉ lệ timeout, queue depth và pool waiting. Nếu backend đã bão hòa, tăng thêm worker có thể làm latency tăng dù số request accepted nhiều hơn.

### 29.6. Security tests

Thử request thiếu/quá hạn token, service identity sai, quyền không đủ, payload quá lớn, schema không đúng và header giả mạo trong môi trường test có quyền.

Không nên kiểm thử bằng cách quét hoặc tạo tải trái phép đối với dịch vụ bên ngoài.

### 29.7. Concurrency correctness

Hai callers cùng muốn mượn bản cuối. Test cần chứng minh **tối đa một giao dịch hợp lệ** thành công theo invariant, kể cả khi chạy qua hai API instances và hai connections khác nhau.

**HTTP 201 ở cả hai request là dấu hiệu lỗi nghiệp vụ** trong ví dụ chỉ còn một bản, ngay cả khi network stack hoạt động hoàn hảo.

## 30. Tình huống tổng hợp: mượn sách qua nhiều dịch vụ

Thiết kế một chức năng:

> Người dùng chọn sách, hệ thống xác minh quyền mượn, kiểm tra khả năng cung cấp, tạo phiếu và gửi thông báo. Yêu cầu có thể đến nhiều lần do retry; không được tạo hai phiếu cho một ý định mượn và không được cho mượn vượt số bản.

### 30.1. Tách các trách nhiệm

| Thành phần | Trách nhiệm chính | Điều không nên mặc định |
| --- | --- | --- |
| Browser/mobile client | Hiển thị, lấy input, gửi request và trình bày trạng thái. | Không tự quyết định tồn kho có thẩm quyền. |
| API gateway | Định tuyến, áp policy phù hợp, cấp thông tin request. | Không tự biết transaction DB có commit không. |
| Loan service | Quy tắc và trạng thái phiếu mượn, idempotency. | Không thể coi gọi Stock API là một phần tự động của transaction Loan DB. |
| Member service | Thông tin/trạng thái thành viên theo ownership. | Không nên cho mọi service sửa record member trực tiếp. |
| Catalog service | Metadata sách và interface tra cứu. | Metadata cache không tự chứng minh số bản còn thực. |
| Stock owner/DB | Nguồn sự thật về số bản khả dụng/giữ chỗ. | Không nhận tồn kho từ client là dữ liệu đáng tin. |
| Broker/notification | Phát và xử lý sự kiện/email sau nghiệp vụ. | Có thể giao trùng/đến muộn và cần idempotency. |

### 30.2. Sơ đồ tổng quan

```mermaid
flowchart TD
    C["Client"] --> G["Gateway"]
    G --> L["Loan service"]
    L --> M["Member service"]
    L --> D["Catalog service"]
    L --> TX["Transaction owner: loan + stock hoặc reservation workflow"]
    TX --> O["Outbox / event publisher"]
    O --> Q["Broker"]
    Q --> N["Notification service"]
    Q --> A["Analytics projection"]
```

Chỗ **transaction owner** được ghi rõ vì có hai thiết kế hợp lệ khác nhau về phạm vi transaction.

### 30.3. Phương án A — Tồn kho và phiếu trong cùng một DB transactional

Nếu Loan service sở hữu cả bảng tồn kho khả dụng và phiếu mượn, có thể thực hiện **kiểm tra–cập nhật tồn kho và tạo phiếu trong một transaction**:

```text
BEGIN
  kiểm tra idempotency_key chưa xử lý
  UPDATE book_stock SET available = available - 1
    WHERE book_id = ... AND available >= 1
  nếu không cập nhật được: từ chối
  INSERT loan row
  INSERT idempotency result/outbox event
COMMIT
```

Ưu điểm: ranh giới atomicity của nghiệp vụ rõ nếu DB hỗ trợ thao tác/constraint tương ứng.

Đánh đổi: một service/DB sở hữu nhiều phần state liên quan; không tách hoàn toàn việc cập nhật stock sang service độc lập.

### 30.4. Phương án B — Stock service sở hữu riêng tồn kho

Nếu Stock service có DB riêng, Loan service phải phối hợp **reservation** và transaction Loan DB qua mạng:

```text
Request -> Loan service
  1. Member check
  2. Reserve stock (reservation_id và request_key)
  3. Create loan locally
  4. Confirm reservation
  5. Publish event after appropriate commit
```

Nếu bước 3 thất bại, cần xử lý việc nhả reservation. Nếu bước 4 timeout, phải biết reservation đã confirm chưa. Có thể cần saga/coordinator, TTL cho reservation, trạng thái PENDING/CONFIRMED và đối soát.

**Phương án B không trở thành một transaction nguyên tử toàn hệ thống chỉ vì có các HTTP calls nối tiếp.**

### 30.5. Hợp đồng HTTP tạo phiếu

```http
POST /api/v1/loans HTTP/1.1
Authorization: Bearer <token-hợp-lệ-theo-policy>
Idempotency-Key: REQ-202
Content-Type: application/json

{"book_id":"BK-127"}
```

Chuỗi `<token-hợp-lệ-theo-policy>` chỉ là placeholder để diễn giải trường header; không phải secret thật. Server xác định borrower từ identity/permission phù hợp, thay vì mặc định tin một ID user bất kỳ do client tự gửi.

Response khi thành công theo contract giả định:

```json
{"loan_id":"LN-001","status":"CONFIRMED"}
```

Response khi hệ thống chưa xác nhận kết quả cuối:

```json
{"request_id":"REQ-202","status":"PENDING"}
```

Cần định nghĩa mã HTTP và endpoint tra cứu job/status tương ứng. Không dùng `CONFIRMED` nếu những bước mà contract xem là bắt buộc **chưa thực sự hoàn tất**.

### 30.6. Hai request cùng mượn bản cuối

Hai client gửi yêu cầu đồng thời khi `available=1`. Mỗi API instance đều có thể nhìn thấy số “1” ở một cache cũ.

Quy tắc:

- Cache có thể hiển thị thông tin gần đúng nếu giao diện cho phép.
- Bước quyết định tạo phiếu phải dùng **nguồn tồn kho có thẩm quyền**.
- Chỉ một reservation hoặc conditional update hợp lệ được phép lấy bản cuối.
- Request còn lại phải nhận kết quả nghiệp vụ rõ, không tạo phiếu thành công giả.

### 30.7. Sau commit, gửi email có cần chặn response?

Thông thường thông báo email là tác vụ hậu xử lý. Nếu không bắt buộc để xác định phiếu có hiệu lực, có thể phát event sau commit bằng outbox và xử lý notification bất đồng bộ.

Nhưng nếu hợp đồng nghiệp vụ quy định **email là bằng chứng pháp lý bắt buộc trước khi xác nhận** thì kiến trúc phải xem lại điểm thành công và khả năng lỗi. Không được tự quyết định email luôn “không quan trọng” chỉ vì muốn hệ thống nhanh.

### 30.8. Kế hoạch timeout

Ví dụ deadline end-to-end 1.000 ms:

```text
0–80 ms      gateway, parse, auth context
80–280 ms    member/catalog checks (có thể concurrent)
280–730 ms   reservation/DB transaction
730–900 ms   response assembly
900–1000 ms  reserve
```

Đây là **budget phỏng đoán cho bài học**, không phải SLO thực của một hệ thống. Phải đo và đặt timeout từng dependency theo độ trễ thực, retry budget và failure model.

### 30.9. Nếu Member service không phản hồi?

Nếu việc kiểm tra quyền là **điều kiện bắt buộc để cho mượn**, Loan service không được coi “timeout → cho phép” nếu không có policy có thẩm quyền cho phép dùng thông tin đã được xác minh theo cách khác.

Có thể trả lỗi tạm thời hoặc để request ở trạng thái chờ theo hợp đồng. **Fail open** chỉ phù hợp ở những nơi đã được đánh giá rủi ro và định nghĩa chính sách cụ thể.

### 30.10. Nếu Catalog service không phản hồi?

Nếu chỉ cần tên sách để hiển thị, có thể dùng cache stale có kiểm soát. Nhưng nếu quyết định một cuốn sách có thể được mượn phụ thuộc thuộc tính do Catalog service sở hữu (ví dụ loại tài liệu bị hạn chế), phải xác định rõ **độ mới và nguồn có thẩm quyền** trước khi quyết định.

### 30.11. Nếu DB commit xong nhưng response bị mất?

Client nhận network timeout rồi thử lại với **cùng `Idempotency-Key`**. Server tra trạng thái/key đã ghi nhận; nếu transaction đầu đã hoàn tất, trả lại kết quả `LN-001` theo contract thay vì tạo `LN-002`.

Đây là bài toán **mất thông tin phản hồi**, không thể giải quyết chỉ bằng cách tăng TCP timeout.

### 30.12. Nếu event đến hai lần?

Notification service cần xác định `event_id` đã được xử lý theo policy. Nếu gửi email là side effect ngoài DB, chỉ cập nhật bảng dedup trước/sau gửi có thể tạo các cửa sổ lỗi khác nhau; cần chọn trạng thái và workflow đủ tin cậy cho mức bảo đảm yêu cầu.

**Không khẳng định email chắc chắn đúng một lần** nếu nhà cung cấp email không hỗ trợ idempotency hay giao thức xác nhận/đối soát phù hợp.

### 30.13. Nếu API được scale thêm instance?

Mọi instance cần dùng chung nguồn state/transaction ownership và idempotency store thích hợp. Không giữ record chủ yếu trong dict riêng của từng instance rồi kỳ vọng load balancer tự đồng bộ.

### 30.14. Những phép đo quan trọng

- Số phiếu commit thành công/phút.
- Số request trùng key được deduplicate.
- Tỷ lệ hết sách, từ chối quyền, timeout downstream.
- p95/p99 latency end-to-end và dependency spans.
- DB lock/connection pool contention.
- Outbox lag và thời gian event đến consumer.
- Queue age, retry count và số compensation còn treo.

Một hệ thống có p99 thấp nhưng tạo hai phiếu khi chỉ còn một bản vẫn là **hệ thống không đúng**.

### 30.15. Khi nào không cần nhiều microservices?

Nếu một nhóm nhỏ vận hành ứng dụng thư viện với traffic thấp, các bước giao dịch gắn chặt và ít nhu cầu scale độc lập, **một ứng dụng modular monolith với DB transactional** có thể đơn giản, ít failure boundaries hơn.

Các service riêng nên được giới thiệu khi **lợi ích cụ thể** (ownership, scaling, isolation, deployment) đáng với chi phí network, data consistency, versioning và observability.

## 31. Những ngộ nhận phổ biến

| Ngộ nhận | Điều cần hiểu chính xác |
| --- | --- |
| “Client luôn là trình duyệt, server luôn là backend cuối.” | Một service là server với bên gọi vào và client khi gọi dependency. |
| “Mỗi service là một máy vật lý riêng.” | Service logic có thể có nhiều instances trên VM/container/host khác nhau. |
| “Một API request là một network packet.” | Có thể nhiều packet, một connection có thể chở nhiều requests. |
| “Dùng JSON qua HTTP nghĩa là đã đúng REST.” | REST có ràng buộc kiến trúc; JSON/HTTP chỉ là công nghệ truyền dữ liệu. |
| “RPC qua mạng giống gọi hàm cục bộ.” | Network có latency, timeout, partial failure, serialization và version skew. |
| “TCP ACK nghĩa là transaction DB đã commit.” | Transport acknowledgment và application commit thuộc tầng khác nhau. |
| “Timeout nghĩa là server chưa làm gì.” | Request có thể đã được xử lý, commit rồi mất response. |
| “Retry luôn giúp hệ thống tin cậy hơn.” | Retry sai có thể nhân đôi side effects hoặc gây retry storm. |
| “POST thì không bao giờ được retry.” | Có thể retry an toàn nếu API thiết kế idempotency/protocol phù hợp. |
| “PUT/DELETE luôn trả cùng status mỗi lần.” | Idempotency xét tác dụng dự định, không bắt buộc cùng response code. |
| “Thêm `async` tự dùng nhiều CPU cores.” | Async hỗ trợ concurrency/I/O; CPU parallelism là vấn đề khác. |
| “Mọi event broker giao đúng một lần.” | Cần xem delivery semantics, ack, duplicate, replay, retention. |
| “`202 Accepted` là công việc đã xong.” | Request có thể mới được nhận để xử lý sau. |
| “Dùng message queue thì transaction qua nhiều DB trở nên atomic.” | Queue không tự tạo distributed transaction. |
| “Tắt TLS check là cách sửa lỗi certificate.” | Nó làm mất xác thực endpoint và giảm an toàn. |
| “mTLS đủ thay mọi kiểm tra quyền nghiệp vụ.” | Service identity không tự cấp mọi authorization. |
| “Network nội bộ nên bỏ kiểm tra input.” | Internal requests vẫn có thể sai, giả mạo hoặc vượt quyền. |
| “Một IP là một service instance.” | Load balancer, proxy, NAT, DNS và nhiều endpoints phá giả định này. |
| “DNS đổi IP thì connection đang mở tự đổi IP.” | Connection đã thiết lập vẫn có endpoint theo trạng thái, DNS mới ảnh hưởng kết nối tiếp theo. |
| “Health endpoint 200 chứng minh mọi nghiệp vụ đúng.” | Health chỉ kiểm tra những điều nó thực sự đo. |
| “Tăng số instances luôn tăng throughput tuyến tính.” | DB, queue, lock, bandwidth và dependency chung có thể bão hòa. |
| “Scale-out sửa được state chỉ lưu trong RAM một instance.” | Cần state ownership/shared storage/session strategy. |
| “Hai service dùng chung một DB thì độc lập hoàn toàn.” | Chúng vẫn coupling qua schema và quyền thay đổi state. |
| “Gọi hai DB theo thứ tự là một transaction.” | Atomicity qua hai hệ thống cần protocol/workflow riêng. |
| “Saga compensation đảo ngược mọi thứ như chưa xảy ra.” | Tác dụng bên ngoài có thể không thể đảo ngược hoàn hảo. |
| “Outbox không bao giờ phát event trùng.” | Publisher crash có thể dẫn đến gửi lại; consumer cần dedup. |
| “Có cache là dữ liệu luôn mới.” | TTL/event invalidation có giới hạn; phải xem yêu cầu freshness. |
| “Traces cộng lại sẽ bằng latency request.” | Spans có thể chồng lấn, cộng duration dễ đếm trùng. |
| “HTTP 200 nghĩa là business invariant được bảo vệ.” | Phải kiểm tra dữ liệu/transaction, không chỉ giao thức. |
| “Dịch vụ nào cũng cần tách thành microservice.” | Nhiều ứng dụng đơn khối có module rõ ràng phù hợp hơn. |

## 32. Bài tập thực hành có lời giải

Những bài tập dưới đây dựa trên các dịch vụ **giả định**. Không cần gửi traffic ra Internet hay chạy lệnh thực sự tới những hệ thống không thuộc quyền kiểm tra.

### Bài 1 — Ai là client, ai là server?

Trình duyệt gọi Loan API. Loan API gọi Member API. Xác định vai trò của Loan API trên từng cạnh.

**Đáp án:** trên cạnh Browser → Loan, Loan là **server**; trên cạnh Loan → Member, Loan là **client**. Vai trò được xác định theo mối quan hệ cụ thể.

### Bài 2 — Một service có ba instances

`catalog-service` chạy ở ba process trên hai máy. Có phải là ba dịch vụ logic khác nhau không?

**Đáp án:** không nhất thiết. Có thể là **một service logic** với ba instances phục vụ cùng contract; số instance và ranh giới service là hai khái niệm khác nhau.

### Bài 3 — Client gọi qua tên miền

Client gọi `https://catalog.example.com/books/BK-127`. Hãy phân loại `catalog.example.com`, `443` và `/books/BK-127`.

**Đáp án:** hostname, port mặc định HTTPS trong mô hình kết nối thông thường và application path. Hostname có thể được giải quyết thành IP rồi dùng route/transport để kết nối.

### Bài 4 — MAC của server ở xa?

Loan API đặt trong mạng A cần gọi Member API ở mạng B qua router. Có cần biết MAC card mạng vật lý của Member server không?

**Đáp án:** thông thường không. Nó cần endpoint IP/giao vận và địa chỉ liên kết của **next hop trên liên kết hiện tại**; router tạo header liên kết phù hợp ở mỗi chặng.

### Bài 5 — TCP packet hay HTTP request?

Một HTTP request body dài 1 MB. Có bắt buộc được truyền trong đúng một TCP packet không?

**Đáp án:** không. TCP vận chuyển luồng byte; request có thể được chia thành nhiều segment/packet, và một connection cũng có thể được tái sử dụng cho nhiều requests.

### Bài 6 — HTTP GET và status 404

`GET /books/unknown` trả HTTP 404 từ ứng dụng. Có thể kết luận DNS hoặc kết nối TCP đã thất bại không?

**Đáp án:** không. HTTP 404 là phản hồi tầng ứng dụng; đường request–response có thể đã thành công về mạng nhưng resource không tồn tại hoặc không được tiết lộ.

### Bài 7 — POST và 201

`POST /loans` trả `201 Created`. Điều gì còn cần xác minh về mặt nghiệp vụ?

**Hướng giải:** schema response, record đã được ghi theo hợp đồng durability, tồn kho không âm, request key không trùng và caller được phép tạo phiếu. Status HTTP không thay thế kiểm tra invariant.

### Bài 8 — 202 Accepted

Job gửi email trả `202 Accepted` với `job_id`. Có được coi email đã được gửi thành công?

**Đáp án:** không. 202 có thể nghĩa là job mới được chấp nhận. Cần endpoint/event trạng thái và cách phân biệt `PENDING`, `DONE`, `FAILED` theo contract.

### Bài 9 — REST và JSON

Một endpoint HTTP nhận JSON và thực hiện mọi chức năng qua `POST /execute`. Chỉ từ đó có được chứng minh nó tuân thủ ràng buộc REST không?

**Đáp án:** không. REST có ràng buộc kiến trúc riêng; JSON qua HTTP không tự chứng minh RESTful design.

### Bài 10 — RPC có loại bỏ lỗi mạng?

Loan service gọi method `StockService.Reserve(book_id)` như gọi hàm. Khi connection timeout, có được nói method chắc chắn không chạy không?

**Đáp án:** không. RPC là abstraction của lời gọi từ xa; server có thể đã xử lý trong khi response bị mất.

### Bài 11 — Hai remote calls tuần tự

Member call mất 100 ms, Catalog call mất 220 ms, bước khác 80 ms, các đoạn không chồng lấn. Ước lượng latency?

**Đáp án:** \(100+220+80=400\) ms theo mô hình đơn giản chưa tính overhead.

### Bài 12 — Hai calls có thể chồng lấn

Vẫn dữ liệu ở bài 11, Member và Catalog độc lập và khởi động cùng lúc. Không có contention, latency xấp xỉ?

**Đáp án:** \(\max(100,220)+80=300\) ms. Cần xác nhận hai lời gọi **thật sự độc lập** và đã được điều phối concurrent.

### Bài 13 — Hai `await` nối tiếp

```python
async def fetch_all():
    a = await get_member()
    b = await get_catalog()
    return a, b
```

Đoạn này có tự khởi động hai calls cùng lúc?

**Đáp án:** không. Lời gọi `get_catalog` được bắt đầu sau khi `get_member` hoàn tất. `async def` không tự tạo concurrency giữa hai dòng chờ nối tiếp.

### Bài 14 — 1.000 remote calls

Một handler lặp qua 1.000 ISBN và gọi Catalog API riêng cho từng sách. Vấn đề hiệu năng có thể xuất hiện?

**Hướng giải:** nhiều network round trips, overhead serialization/connection, fan-out và tăng tải downstream. Cân nhắc batch endpoint hoặc thay mô hình lấy dữ liệu, với giới hạn payload và freshness thích hợp.

### Bài 15 — Timeout không biết kết quả

Caller gửi `CreateLoan`, server commit thành công nhưng response bị mất. Caller thấy timeout. Có được tạo loan mới ngay với một request key khác không?

**Đáp án:** không nếu yêu cầu là cùng một ý định nghiệp vụ. Dùng cùng idempotency key/tra trạng thái để tránh phiếu trùng.

### Bài 16 — Lỗi từng phần

Member service vẫn chạy, Catalog service không thể tiếp cận qua mạng, Loan API vẫn nhận request. Đây là loại lỗi gì?

**Đáp án:** **partial failure/network partition** theo ngữ cảnh. Một phần hệ thống hoạt động không chứng minh mọi dependency khả dụng.

### Bài 17 — Retry GET

GET một resource được thiết kế read-only thất bại tạm thời với 503. Có thể cân nhắc retry không?

**Đáp án:** có, nếu contract cho phép, còn deadline, policy rate limit và backend có khả năng phục hồi. Cần backoff/jitter; không retry vô hạn.

### Bài 18 — Retry POST tạo phiếu

Một POST tạo phiếu không có cơ chế idempotency nhận timeout. Tại sao retry mù nguy hiểm?

**Đáp án:** server có thể đã tạo phiếu nhưng response bị mất. Gửi lại có thể tạo phiếu thứ hai, vi phạm bất biến nghiệp vụ.

### Bài 19 — Exponential backoff

Với \(d_0=100\) ms, không cap trước 800 ms và không jitter, các delay cho \(k=0,1,2,3\) là gì?

**Đáp án:** 100 ms, 200 ms, 400 ms, 800 ms. Trong thực tế thường thêm jitter/cap và tổng retry budget.

### Bài 20 — Retry amplification

Ba tầng độc lập, mỗi tầng tối đa ba lượt thử cho một thao tác downstream. Số attempts tối đa ở tầng thấp nhất theo mô hình nhân đơn giản?

**Đáp án:** \(3\times3\times3=27\). Cần tránh nhiều tầng không phối hợp cùng retry.

### Bài 21 — Cùng idempotency key, payload khác

`REQ-202` đã tạo phiếu mượn `BK-127`. Client gửi lại `REQ-202` nhưng payload chuyển thành `BK-999`. Server nên làm gì?

**Hướng giải:** xác định và thực thi policy đối với **một key được tái sử dụng cho payload khác**, ví dụ conflict/error; không âm thầm tạo phiếu mới hoặc trả kết quả của sách cũ như thể cùng request.

### Bài 22 — Request key trong RAM

Loan API chạy hai instances. Mỗi instance có dict dedup riêng. Hai requests cùng `REQ-202` đến hai instances khác nhau. Dict riêng có ngăn duplicate toàn hệ thống không?

**Đáp án:** không. Cần idempotency state/ràng buộc chung ở nguồn có thẩm quyền hoặc giao thức khác có tính cạnh tranh phù hợp.

### Bài 23 — Circuit breaker

Catalog service trả timeout liên tục, caller tạo thêm hàng nghìn requests tới nó. Circuit breaker có thể giúp gì?

**Đáp án:** tạm ngừng một số calls mới khi đạt ngưỡng lỗi để giảm tải và bảo vệ caller/downstream; có giai đoạn kiểm tra phục hồi. Nó không tự sửa Catalog service.

### Bài 24 — Bulkhead

Member service chậm chiếm hết thread pool dùng chung, khiến API đọc danh mục vốn độc lập cũng bị chặn. Biện pháp nào phù hợp?

**Hướng giải:** tách nguồn lực/giới hạn theo dependency hoặc nhóm công việc (bulkhead), kết hợp timeout, queue limit và load shedding.

### Bài 25 — Cache tồn kho

Cache nói còn một bản sách, DB có thẩm quyền nói hết sách. Loan API nên tin nguồn nào để quyết định transaction?

**Đáp án:** nguồn có thẩm quyền và transaction/conditional update phù hợp. Cache stale có thể phục vụ hiển thị nếu được phép, nhưng không tự bảo vệ invariant tồn kho.

### Bài 26 — State trong một instance

Load balancer đưa request tạo phiếu tới instance A, request đọc phiếu tới B. A chỉ giữ phiếu trong dict RAM; B trả 404. Điều gì sai ở mô hình state?

**Đáp án:** trạng thái cần được chia sẻ/tồn tại qua instances nhưng chỉ nằm trong memory A. Cần DB có thẩm quyền hoặc cơ chế state/session phù hợp; sticky session không bảo đảm khi A chết.

### Bài 27 — mTLS và authorization

Loan service có chứng chỉ mTLS hợp lệ nhưng gửi request `DELETE /members/MB-009`. Member service có phải cho phép chỉ vì mTLS thành công không?

**Đáp án:** không. mTLS hỗ trợ service authentication/bảo vệ kênh; quyền xóa thành viên phải được kiểm tra riêng theo policy.

### Bài 28 — HTTP Host header

Một service tự tin header `X-User-Id: admin` do caller gửi và coi người gọi là admin. Nguy cơ?

**Đáp án:** nếu header không được bảo vệ bởi trust boundary/gateway với xác minh danh tính, client có thể giả mạo. Cần token/identity và policy xác thực–ủy quyền phù hợp.

### Bài 29 — Backward compatibility

Catalog API v1 trả `{"book_id":"BK-127"}`; v2 đổi duy nhất thành `{"id":"BK-127"}`. Client v1 luôn đọc `book_id`. Thay đổi có thể gây gì?

**Đáp án:** phá tương thích nếu không có migration, hỗ trợ trường cũ hoặc client update phù hợp. Phiên bản service có thể được deploy lệch thời gian.

### Bài 30 — Trường mới có phá client?

Catalog API thêm trường `category` trong JSON. Có chắc mọi client cũ đều chịu được không?

**Đáp án:** không thể bảo đảm từ tên thay đổi. Những clients bỏ qua trường lạ có thể vẫn chạy; strict decoders hoặc schema validation có thể từ chối. Phải kiểm thử contract cụ thể.

### Bài 31 — Hai DB không có transaction chung

Stock service reserve thành công nhưng Loan DB không ghi được phiếu. Gọi hai bước qua HTTP có bảo đảm cả hai cùng rollback không?

**Đáp án:** không. Cần workflow/compensation như release reservation, retry/idempotency hoặc distributed transaction nếu participants và thiết kế hỗ trợ.

### Bài 32 — Compensation không đảo ngược hoàn hảo

Service gửi email “mượn thành công” rồi saga thất bại và nhả sách. Có thể “unsend” email mà người dùng đã đọc không?

**Đáp án:** không. Có thể cần gửi thông báo đính chính; compensation phải được thiết kế theo **tác dụng thực tế**, không giả định mọi side effect đảo ngược được.

### Bài 33 — Outbox

Loan DB commit phiếu thành công rồi process crash trước khi gửi broker. Outbox giúp trong điều kiện nào?

**Đáp án:** nếu ý định phát event đã được ghi **cùng transaction** với phiếu và publisher có thể đọc lại/retry, event chưa phát không bị quên chỉ vì process crash. Cần consumer xử lý duplicate và vận hành publisher đúng.

### Bài 34 — Outbox có phát trùng không?

Publisher gửi `EV-101` thành công rồi crash trước khi đánh dấu đã gửi. Worker mới có thể làm gì?

**Đáp án:** có thể gửi lại `EV-101`. Consumer cần dedup/idempotency dựa trên event ID và ranh giới tác dụng phụ, không kỳ vọng outbox không bao giờ gửi trùng.

### Bài 35 — At-least-once delivery

Broker retry một message cho tới khi consumer ack. Consumer cập nhật DB thành công nhưng chết trước ack. Rủi ro?

**Đáp án:** message bị phát lại, có thể dẫn tới cập nhật trùng. Cần cơ chế idempotent/transaction dedup của consumer theo policy.

### Bài 36 — Event đến không đúng thứ tự

Consumer nhận `LoanReturned` trước `LoanCreated` vì các luồng truyền khác nhau. Có được mặc định áp mọi event theo thứ tự nhận không?

**Đáp án:** không nếu nghiệp vụ cần thứ tự. Phải xét ordering guarantee của broker, entity version/sequence, buffering hoặc giao thức reconciliation. Không tự suy tất cả topics/partitions có total order.

### Bài 37 — DNS đổi instance

Cluster đổi IP của `catalog-service`. Một client giữ TCP connection cũ. DNS TTL mới hết hạn có tự ép connection đang mở chuyển sang IP mới không?

**Đáp án:** không. Connection vẫn có endpoint hiện tại cho đến khi đóng/đứt/thiết lập lại; client cần policy reconnect và cập nhật discovery phù hợp.

### Bài 38 — Readiness khác liveness

Một service process đang chạy nhưng đang migrate schema và chưa thể nhận traffic. Probe nào nên biểu diễn trạng thái chưa sẵn sàng?

**Đáp án:** **readiness** theo thiết kế health checks. Process có thể vẫn **live**. Cần định nghĩa probe sao cho không tự gây tải hoặc phụ thuộc vòng luẩn quẩn.

### Bài 39 — Connection pool

Client có pool tối đa 20 connections và 200 requests chờ. Có nhất thiết có 200 TCP connections ở cùng thời điểm không?

**Đáp án:** không. Số request logic khác số TCP connections; có pool waiting/queue và HTTP/2 multiplexing tùy giao thức.

### Bài 40 — Scale-out và DB bottleneck

Loan service được tăng từ 5 lên 50 instances nhưng tất cả cùng đợi một DB lock nóng. Throughput có chắc tăng gấp 10 không?

**Đáp án:** không. Tài nguyên bị tranh chấp chung có thể giới hạn và làm latency/queue tăng. Cần đo và xử lý bottleneck thật.

### Bài 41 — Availability khi có chung dependency

Ba Loan instances hoạt động trên ba host nhưng dùng một DB primary không có failover. DB primary hỏng. Hệ có tự đảm bảo availability cao không?

**Đáp án:** không. DB là dependency chung; nhiều instances frontend không loại bỏ điểm lỗi này.

### Bài 42 — Trace span overlap

Span A mất 100 ms, span B mất 120 ms và chúng chạy đồng thời trong một request. Có được cộng để nói request chờ hai calls 220 ms không?

**Đáp án:** không. Với overlap hoàn toàn theo mô hình lý tưởng, thời gian phụ thuộc có thể gần 120 ms. Cần xem quan hệ spans và critical path.

### Bài 43 — Fan-out reliability

Một request phải chờ kết quả từ 10 services độc lập; xác suất mỗi service đáp ứng đúng hạn là 0,99 theo giả định độc lập. Xác suất cả 10 đáp ứng đúng hạn xấp xỉ?

**Đáp án:** \(0{,}99^{10}\approx0{,}904\), khoảng 90,4%. Con số chỉ đúng dưới **giả định độc lập**; trong hệ thống thật có lỗi cùng nguồn và correlation.

### Bài 44 — Deadline và retry

Request chỉ còn 100 ms budget nhưng downstream retry policy cho phép đợi 500 ms. Điều gì không hợp lý?

**Đáp án:** retry có thể tiếp tục giữ tài nguyên sau khi công việc không còn cơ hội hoàn tất trong deadline. Cần phân bổ retry/timeout trong budget còn lại và biết tác vụ có thể hủy an toàn hay không.

### Bài 45 — Monotonic clock

Để đo một remote call kéo dài bao nhiêu mili-giây trên một process, nên dựa vào wall-clock timestamp có thể bị NTP điều chỉnh hay monotonic clock?

**Đáp án:** thường dùng **monotonic clock** để đo duration; wall clock phục vụ log thời điểm nhưng có thể nhảy/chỉnh. Cần API đo đúng đơn vị.

### Bài 46 — 429 và retry storm

Server trả 429 với `Retry-After`, nhưng mọi client bỏ qua rồi retry ngay mỗi mili-giây. Nguy cơ?

**Đáp án:** tăng tải và làm rate limit khó phục hồi; client cần thực thi policy được công bố, đặt cap, jitter và tổng deadline/budget hợp lý.

### Bài 47 — Chọn hướng giao tiếp

Gán loại phù hợp cho hai nhu cầu:

- Kiểm tra một thành viên có quyền mượn **trước khi** xác nhận transaction.
- Gửi email thông báo **sau khi** phiếu đã được xác nhận, cho phép xử lý trễ.

**Hướng giải:** bước đầu thường cần request–response hoặc dữ liệu/quyền có thẩm quyền và đủ mới; bước sau thường phù hợp event-driven/outbox + consumer idempotent để không kéo dài request chính. Tùy hợp đồng nghiệp vụ có thể thiết kế khác.

### Bài 48 — 503 khác “chắc chắn DB chưa commit”

Gateway trả 503/504 khi Loan API đang chậm. Client có thể kết luận không có phiếu nào được tạo không?

**Đáp án:** không. Kết quả upstream có thể không chắc chắn; client phải dùng idempotency key/tra trạng thái để tránh retry gây duplicate.

### Bài 49 — Contract không chỉ là cấu trúc JSON

Hai endpoints cùng nhận `{"book_id":"BK-127"}` nhưng một endpoint “đọc thông tin”, endpoint kia “mượn sách và trừ tồn kho”. Có thể gọi chúng là tương đương vì body giống nhau không?

**Đáp án:** không. Contract gồm **semantics, side effects, auth, error, retry/idempotency và durability**, không chỉ tên trường dữ liệu.

### Bài 50 — Phân loại bốn mục tiêu

Ghép từng giải pháp với mục tiêu chính:

1. Thêm instance sau load balancer.
2. Dùng idempotency key cho create-loan.
3. Dùng TLS/mTLS giữa services.
4. Ghi outbox trong cùng transaction với phiếu.

**Đáp án:** (1) phân phối tải/khả năng mở rộng và có thể tăng availability khi dependencies được thiết kế phù hợp; (2) tránh nhân đôi tác dụng nghiệp vụ khi retry; (3) bảo vệ kênh/xác thực endpoint và service identity theo cấu hình, không tự cấp quyền; (4) liên kết việc commit dữ liệu với **ý định phát event** để có thể retry phát sau crash, còn consumer cần idempotency.

## 33. Bảng kiểm khi thiết kế hoặc gỡ lỗi giao tiếp dịch vụ

| Câu hỏi | Điều cần xác định |
| --- | --- |
| Ai là client/server trên cạnh này? | Định nghĩa theo chiều request, không theo tên máy. |
| Contract có đúng ranh giới nghiệp vụ không? | Service ownership, operation và các invariant rõ ràng. |
| Endpoint được tìm bằng gì? | DNS, internal discovery, proxy hay registry. |
| IP và port nào đang được dùng? | Giao vận TCP/UDP/QUIC, route/firewall và kết nối thực tế. |
| TLS có xác thực hostname/service đúng không? | Không tắt certificate verification để “sửa nhanh”. |
| Caller được phép làm gì? | Authentication và authorization tách biệt. |
| Request/response schema đã rõ chưa? | Kiểu dữ liệu, giới hạn, fields bắt buộc/tùy chọn. |
| API version có tương thích không? | Rolling deploy và schema evolution. |
| Thao tác có side effect không? | Có tạo, xóa, ghi dữ liệu hay gửi message? |
| Operation có idempotent không? | Quy tắc retry, request key và duplicate handling. |
| Timeout là loại nào? | Connect/read/overall, deadline và budget remaining. |
| Hủy request có hủy side effect không? | Không suy cancellation = rollback. |
| Retry do tầng nào sở hữu? | Tránh nhân tải qua nhiều tầng retry. |
| Có backoff, jitter và giới hạn không? | Tránh retry storm và out-of-budget work. |
| Có circuit breaker hoặc bulkhead phù hợp không? | Cô lập dependency lỗi, không tràn pool. |
| Có queue/in-flight limit không? | Backpressure và admission control theo capacity. |
| Có nhiều downstream calls không? | Fan-out, batch, N+1, critical path và tail latency. |
| Có cache stale không? | Chỉ dùng cache cho quyết định được phép stale. |
| Dữ liệu có nguồn sự thật rõ không? | Không cho nhiều service sửa chung ngoài ranh giới. |
| Transaction có trải nhiều nguồn không? | Xác định saga/2PC/outbox hoặc workflow phục hồi. |
| Event có thể trùng/đến muộn không? | Dedup, ordering, version và reconciliation. |
| Broker ack có nghĩa gì? | Đã nhận message ở mức nào, durable đến đâu? |
| Có idempotency ở consumer không? | Không giả định event được gửi đúng một lần vật lý. |
| Load balancer/health có phù hợp không? | Readiness, liveness và tính sẵn sàng của dependency chung. |
| Client pool có giới hạn không? | Connection reuse, idle timeout và DNS refresh. |
| Có trace xuyên services không? | Trace/span IDs, propagation và bảo vệ dữ liệu. |
| Có metrics p95/p99 và error rate không? | Đo cả latency, throughput và queue saturation. |
| Có test response bị mất sau commit không? | Kiểm chứng retry không tạo side effect trùng. |
| Có test concurrent writes không? | Bảo vệ invariant nghiệp vụ ở nguồn state. |
| Có thể đơn giản hơn bằng modular monolith không? | Chỉ tách network boundary khi có lợi ích rõ. |

## 34. Tổng kết

**Client–server** là mô hình phân vai trong giao tiếp: client yêu cầu, server cung cấp capability qua một **contract**. Một service có thể là server đối với caller nhưng lại là client đối với dependency. Khi hệ thống có nhiều service, những tương tác ấy tạo thành một **đồ thị phụ thuộc qua mạng**.

Những kết luận quan trọng:

1. **Tên dịch vụ, địa chỉ IP, transport port và endpoint ứng dụng khác nhau.** DNS/service discovery giúp tìm nơi kết nối; socket/transport truyền dữ liệu; HTTP/RPC/message protocol quy định ý nghĩa trao đổi.
2. **Một remote call không phải local function call.** Nó có serialization, network latency, timeout, partial failure và version skew. Cú pháp giống gọi hàm không loại bỏ sự không chắc chắn.
3. **Request–response và event-driven giải quyết các nhu cầu khác nhau.** Tra cứu/phê duyệt trước khi quyết định thường cần phản hồi đủ mới; thông báo hậu xử lý có thể dùng message broker và xử lý bất đồng bộ.
4. **Timeout không chứng minh server chưa thực hiện side effect.** Nếu response mất sau commit, client cần idempotency key, khả năng tra trạng thái và hợp đồng retry rõ ràng.
5. **Retry không miễn phí.** Backoff, jitter, retry budget, deadline, circuit breaker, bulkhead và backpressure phải được phối hợp để tránh khuếch đại tải và kéo dài lỗi.
6. **Bảo mật có nhiều lớp.** TLS/mTLS giúp bảo vệ kênh và xác thực endpoint theo cấu hình; authentication của user/service và authorization trên tài nguyên vẫn là trách nhiệm riêng.
7. **Dữ liệu phải có chủ sở hữu và transaction boundary.** Gọi các services theo thứ tự không tự tạo atomicity xuyên DB. Với nhiều nguồn dữ liệu có thể cần saga, compensation hoặc giao thức transaction phù hợp.
8. **Outbox giúp ghi nhận ý định phát event cùng transaction**, nhưng không tự ngăn publisher gửi lại; consumer cần dedup/idempotency và hiểu ordering.
9. **Scale-out không tự tăng throughput tuyến tính hoặc availability toàn hệ thống.** DB, cache, registry và dependencies chung vẫn có thể là bottleneck/điểm lỗi.
10. **Gỡ lỗi cần quan sát xuyên dịch vụ.** Logs, metrics và distributed traces giúp phân biệt lỗi DNS, connect, TLS, timeout, proxy, DB hoặc logic nghiệp vụ. Không thể chỉ nhìn HTTP 200/500 để kết luận toàn hệ thống đúng.

Một chuỗi tư duy khi thiết kế:

```text
Ý định nghiệp vụ
    |
    v
Ai sở hữu dữ liệu và bất biến?
    |
    v
Client/server contract (input, output, quyền, side effect)
    |
    v
Chọn request-response / RPC / event / workflow
    |
    v
Endpoint, TLS, deadline, retry và giới hạn tải
    |
    v
Transaction, idempotency, trạng thái khi lỗi
    |
    v
Test, tracing, metrics, versioning và vận hành
```

Trước mỗi lời gọi từ xa, hãy hỏi: **“Tôi đang yêu cầu service nào làm điều gì? Nếu service chậm, mất mạng hoặc response biến mất sau khi đã xử lý, tôi biết và khôi phục trạng thái ra sao? Nếu request bị gửi lặp hoặc hai callers thực hiện đồng thời, bất biến nào vẫn phải đúng? Và bằng cách nào tôi chứng minh được kết quả đúng qua quan sát và kiểm thử?”**

Trả lời được những câu hỏi ấy giúp bạn xem giao tiếp giữa dịch vụ như **một hợp đồng về dữ liệu, thời gian, lỗi và trách nhiệm**, thay vì chỉ là việc đặt vài hàm lên những máy khác nhau.
