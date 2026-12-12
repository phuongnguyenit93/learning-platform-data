# Phân biệt lỗi nghiệp vụ, lỗi transport và dependency quá tải

> **Chương:** Lỗi và khả năng phục hồi  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Phạm vi:** Học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **business rejection** (quy tắc nghiệp vụ từ chối), **transport failure** (không thiết lập/truyền/nhận được thông điệp đáng tin cậy) và **dependency saturation/overload** (phụ thuộc đang giới hạn năng lực xử lý); hiểu vì sao ba loại có **retry policy và HTTP error contract** khác nhau.
2. Phân tích một lỗi từ **góc nhìn của caller**, không chỉ nhìn status: timeout có thể mang **unknown outcome**, HTTP 429 có thể là quota cụ thể hoặc throttling của hạ tầng, HTTP 503 không tự nói rõ tài nguyên nào quá tải.
3. Thiết kế **stable error code, Problem Details, Retry-After, correlation ID, idempotency key, timeout budget** và lựa chọn 400/404/409/422/429/502/503/504 có căn cứ.
4. Viết Spring Boot application có **RestClient HTTP thật**, **PostgreSQL transaction thật** và exception translation có chủ đích: không biến mọi downstream 4xx thành client 4xx, hoặc mọi lỗi mạng thành lỗi nghiệp vụ.
5. Xây **JUnit + Spring TestContext + PostgreSQL Testcontainers + mock HTTP server chạy socket thật** để kiểm tra business error, connection reset, read timeout, downstream 429/503, malformed response, retry-safe path và việc **không sinh side effects** khi dependency chưa xử lý.
6. Áp dụng retry có giới hạn, exponential backoff/jitter, circuit breaker, bulkhead, concurrency limit và rate limiting theo **failure mode**, tránh retry storms và vô tình nhân đôi hành động không idempotent.
7. Lập ma trận fault injection/CI, quan sát metrics và xác định chính xác **bằng chứng integration test có được và những gì chưa chứng minh**.

## 1. Cùng một request thất bại, nhưng ý nghĩa hoàn toàn khác

Giả sử hệ thống Inventory API nhận yêu cầu:

~~~http
POST /v1/reservations
Authorization: Bearer <access-token>
Idempotency-Key: 5a9c3de8-3e46-4999-9b15-94063e7f3a62
Content-Type: application/json

{
  "sku": "SKU-42",
  "quantity": 2
}
~~~

API cần:

- Kiểm tra danh tính, tenant và quyền đặt giữ hàng.
- Gọi **Shipping Quote Service** qua HTTP GET để lấy phí vận chuyển (một lời gọi read-only theo contract).
- Dùng PostgreSQL trừ tồn kho có điều kiện và ghi reservation.
- Trả receipt với mã nghiệp vụ ổn định.

Cùng một HTTP request có thể thất bại ở nhiều điểm:

| Tình huống | Nhóm nguyên nhân | Caller biết chắc điều gì? | Hướng xử lý mặc định |
|---|---|---|---|
| Quantity bằng 0 | Validation/business input | Request không hợp lệ | Sửa đầu vào, không retry nguyên trạng |
| SKU còn 1, đặt 2 | Business rejection | Database đã xác định không đủ hàng | Không retry vô hạn; thay số lượng hoặc chờ nghiệp vụ thay đổi |
| Idempotency-Key đã dùng với payload khác | Business conflict | Một operation khác đã dùng key | Chọn key/payload phù hợp, không tự động ghi đè |
| DNS không phân giải quote service | **Transport failure** | Không có response HTTP hữu ích | Retry/backoff có điều kiện; kiểm tra dependency network |
| TCP connect refused | **Transport failure** | Kết nối chưa thiết lập | Retry có giới hạn; có thể dependency chưa sẵn sàng |
| Đọc response HTTP bị timeout | **Transport failure / unknown outcome** | Không biết downstream đã xử lý đến đâu | Chỉ retry an toàn khi operation idempotent |
| Quote service trả HTTP 429 | **Throttling/overload/quota** ở downstream | Đã có response nói bị giới hạn | Tôn trọng Retry-After/rate budget; không fan-out thêm |
| Quote service trả HTTP 503 | **Dependency unavailable/overloaded** hoặc bảo trì | Downstream chưa phục vụ bình thường | Backoff, circuit breaker, shed load theo policy |
| PostgreSQL connection pool cạn | **Local dependency/pool saturation** | Chưa chắc có transaction mới | Giới hạn concurrency, timeout, alert; không đổ lỗi cho client thiếu hàng |
| Kafka send ACK không đến | **Transport / unknown publish outcome** | Broker có thể đã ghi record | Retry theo cùng eventId, consumer idempotent |

Điều cốt lõi: **HTTP status là quan sát ở một ranh giới; nguyên nhân có thể nằm ở ranh giới khác**. Ví dụ downstream trả 401 vì service-to-service token hết hạn **không có nghĩa người dùng cuối cần đăng nhập lại**. Nếu API biến 401 đó thành 401 với client, client có thể logout hàng loạt dù lỗi thật là credential giữa hai services.

### 1.1. Sơ đồ xử lý yêu cầu

~~~mermaid
flowchart TD
    A[POST reservation] --> B{Authentication & validation}
    B -->|Sai| C[4xx: sửa quyền hoặc payload]
    B -->|Hợp lệ| D{Idempotency key đã READY?}
    D -->|Có, cùng request| E[Trả receipt trước đó]
    D -->|Khác payload| F[409 IDEMPOTENCY_CONFLICT]
    D -->|Mới| G[HTTP GET Shipping Quote]
    G -->|Kết quả hợp lệ| H[PostgreSQL transaction]
    G -->|Network error| I[Transport classification]
    G -->|429/503| J[Dependency busy classification]
    H -->|Không đủ hàng| K[409 STOCK_NOT_AVAILABLE]
    H -->|Commit thành công| L[201 RESERVED]
    H -->|DB outage| M[5xx dependency/infrastructure]
~~~

Trong ví dụ này, gọi quote trước transaction SQL giúp **không giữ database connection/row locks trong lúc đợi network**. Shipping Quote GET được giả định read-only; nếu phụ thuộc là **Payment charge** có side effects, retry và transaction design phải thay đổi đáng kể (mục 13).

## 2. Ba nhóm lỗi và nơi quyết định phân loại

### 2.1. Lỗi nghiệp vụ: hệ thống đã hiểu yêu cầu nhưng quy tắc từ chối

Business error xuất hiện khi service có đủ thông tin đáng tin cậy để kết luận **request không được chấp nhận theo nghiệp vụ**. Ví dụ:

- Số lượng không hợp lệ.
- Stock không đủ cho SKU của tenant.
- Reservation đã bị hủy, không được sửa lại.
- Idempotency key đã gắn với một payload khác.
- Hạn mức nghiệp vụ của tài khoản vượt quá ngưỡng.
- Mặt hàng không thể vận chuyển tới một vùng (nếu có **contract đáng tin** cho kết luận đó).

Business rejection **không đồng nghĩa lỗi server** và thường không nên thử lại ngay với cùng input. Tuy nhiên, một business condition **có thể thay đổi theo thời gian**: stock hiện không đủ nhưng ngày mai có thêm hàng. Chính sách retry do nghiệp vụ quyết định; không được biến 409 thành một vòng tự retry liên tục.

### 2.2. Lỗi transport: đường truyền hoặc giao thức không cho response đáng tin cậy

Transport failure xảy ra khi request/response chưa hoàn tất một cách quan sát được:

~~~text
Client → DNS → TCP → TLS → HTTP request bytes → Server
Client ← HTTP response headers/body ← Server
~~~

Các điểm lỗi khác nhau:

- **DNS:** lookup lỗi hoặc timeout.
- **TCP connect:** refused, no route, connect timeout.
- **TLS:** certificate/handshake error.
- **HTTP write:** connection reset giữa lúc gửi body.
- **HTTP read:** read timeout, connection closed, truncated response.
- **Protocol decode:** headers/body không hợp lệ hoặc không đúng schema (phân loại lỗi giao thức/phụ thuộc, không tự xem là business error).

**Timeout không tự chứng minh downstream chưa xử lý**. Với request có side effect, server có thể đã commit rồi mất response. Với Quote GET read-only của ví dụ, retry tương đối an toàn hơn nhưng vẫn gây tải; cần deadline và backoff.

### 2.3. Dependency quá tải: có thể còn sống nhưng không nhận thêm việc

Overload có thể xuất hiện tại:

- Downstream API **429 Too Many Requests** do quota/rate limit.
- Downstream API **503 Service Unavailable** khi bảo trì, shed load hoặc quá công suất.
- API gateway/load balancer trả 429/503 trước khi request đến service.
- Hàng đợi worker đầy; servlet request threads hoặc WebClient connection pool cạn.
- PostgreSQL pool cạn, transaction waits quá dài, connection limit exceeded.
- Kafka broker throttling, queue/buffer producer đầy.
- Circuit breaker đang **OPEN**, bulkhead permit không có, rate limiter từ chối request.

Overload không nhất thiết có một response từ dependency; ví dụ pool queue cạn có thể biểu hiện dưới dạng timeout. Phân biệt đúng cần **request metrics, queue depth, pool occupancy và cancellation context**, không dựa vào mỗi exception class.

### 2.4. Hai trục phân loại thay vì một nhãn duy nhất

Nên nhìn lỗi theo **nguồn phát sinh** và **mức độ chắc chắn về kết quả**:

| Nguồn | Trạng thái kết quả | Ví dụ | Hành động |
|---|---|---|---|
| Business rule đã đánh giá | Rejected rõ ràng | Insufficient stock | Phản hồi business error, không ghi DB |
| HTTP downstream có status | Rejected/throttled rõ ràng theo HTTP | 429 + Retry-After | Không retry sát nhau; budget và deadline |
| Transport trước khi gửi | Có thể chưa thực thi | Connect refused | Retry idempotent theo budget |
| Transport khi gửi/đợi reply | **Unknown outcome** | Read timeout sau POST charge | Tra cứu trạng thái/idempotency trước retry |
| Server nội bộ | Có thể đã commit một phần | DB commit thành công nhưng response mất | Idempotency/status endpoint |
| Local pool/circuit | Bị từ chối trước downstream | Bulkhead full / breaker open | Fast-fail hoặc queue có giới hạn; đo saturation |

Đây là mô hình **quyết định của ứng dụng** chứ không phải một bảng mapping exceptions dùng chung cho mọi framework.

## 3. Phân biệt bằng dữ kiện thay vì đoán từ HTTP status

### 3.1. Business 409 khác dependency 503

**409 Conflict** có thể hợp lý khi một command vi phạm trạng thái hiện có của tài nguyên hoặc idempotency conflict. **503 Service Unavailable** phù hợp khi server/dependency tạm thời không thể xử lý; không được map PostgreSQL timeout thành "STOCK_NOT_AVAILABLE".

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Conflict",
  "status": 409,
  "detail": "Requested quantity is unavailable",
  "code": "STOCK_NOT_AVAILABLE"
}
~~~

So với:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "A required service is temporarily unavailable",
  "code": "DEPENDENCY_UNAVAILABLE"
}
~~~

Không đưa SQL exception, JDBC URL, downstream host, Bearer token hoặc internal topology vào public **detail**.

### 3.2. HTTP 429 có hai ngữ cảnh

**429 từ chính API do user vượt quota** có thể trả 429 cho user, kèm Retry-After/rate-limit headers theo chính sách.

**429 từ một shared Shipping Quote Service**, trong khi user chưa hề vượt quota của Inventory API, thường không nên được phản chiếu nguyên status/code/quota headers mà chưa phân tích. Có thể map thành **503 DEPENDENCY_BUSY** để client thấy chức năng tạm không phục vụ được, còn Inventory có nhiệm vụ bảo vệ downstream bằng backoff/circuit/bulkhead. Nếu API contract muốn bộc lộ 429, phải định nghĩa rõ quota là **quota của caller** hay chỉ là tải nội bộ.

### 3.3. 502, 503, 504 không hoán đổi vô điều kiện

| Public status | Thường biểu thị | Ví dụ hợp lý | Tránh hiểu sai |
|---|---|---|---|
| **502 Bad Gateway** | Server hoạt động như gateway nhận response upstream không hợp lệ/lỗi xử lý upstream | Downstream trả schema bất khả dụng cho contract | Không đồng nghĩa mọi exception Java |
| **503 Service Unavailable** | Dịch vụ tạm không phục vụ, bảo trì/quá tải/dependency không sẵn sàng | Quote service 503, circuit OPEN, local bulkhead exhausted | Không tự xác nhận một SLA phục hồi |
| **504 Gateway Timeout** | Server/gateway không có response upstream kịp thời | Timeout HTTP quote theo contract gateway | Chỉ dùng khi đúng vai trò/semantics |
| **500 Internal Server Error** | Lỗi không dự đoán/lỗi lập trình nội bộ | NullPointerException, bug SQL mapping | Không dùng để giấu mọi business rejection |

Các mapping công khai còn tùy kiến trúc; việc lựa chọn **503** thay cho **504** cho một dependency timeout có thể hợp lệ nếu hợp đồng API không biểu diễn vai trò gateway. Quan trọng là **nhất quán, phân loại nội bộ đúng và không làm sai chiến lược retry**.

### 3.4. Downstream 401/403 không đồng nghĩa client 401/403

~~~text
Client đã xác thực với Inventory API
Inventory gọi Shipping Quote bằng service credential
Shipping Quote trả 401 vì service token hết hạn
~~~

Ứng dụng cần alert về **service-to-service auth failure** và trả public lỗi dependency/internal 5xx theo contract. Nếu trả client 401, giao diện có thể yêu cầu user đăng nhập lại mà không giải quyết lỗi thật.

### 3.5. Downstream 404/422 chỉ là business nếu có contract đáng tin

Nếu Quote Service trả 422 với code **DESTINATION_UNSERVICEABLE** mà contract định nghĩa rõ "không thể ship", Inventory có thể dịch thành business rejection của chính API. Nhưng nếu 422 do request serializer sai field, đó là **integration defect**, không phải người dùng nhập sai.

Quy tắc: chỉ map downstream error thành **business outcome** khi đã xác thực **status + machine-readable code + schema + phạm vi domain**. Không map toàn bộ 4xx về 400 và đổ lỗi cho client.

## 4. Error contract ổn định cho client và an toàn cho hệ thống

### 4.1. Dùng mã lỗi nghiệp vụ tách khỏi thông điệp

Một API nên có **machine-readable code** ổn định để client quyết định hành động, trong khi **detail** có thể bản địa hóa và thay đổi cách diễn đạt:

~~~json
{
  "type": "about:blank",
  "title": "Conflict",
  "status": 409,
  "detail": "Requested quantity is unavailable",
  "code": "STOCK_NOT_AVAILABLE",
  "traceId": "a1b2c3d4"
}
~~~

**application/problem+json** theo **RFC 9457 Problem Details** có các field chuẩn **type, title, status, detail, instance** khi phù hợp; **code** và **traceId** là extensions do API tự định nghĩa. Không nhất thiết mọi field đều xuất hiện. Không biến response thành bản sao stack trace hoặc tất cả fields của exception.

**Không trả full exception message** nếu nó chứa SQL query, raw downstream response, nội dung request người dùng, JWT hoặc internal host. **traceId** nên là định danh không chứa bí mật, giúp logs nội bộ kết nối nguyên nhân.

### 4.2. Bảng public error contract cho Reservation API

| Tình huống từ góc nhìn API | Public HTTP | code | Retry nguyên request? |
|---|---:|---|---|
| Quantity không hợp lệ | 400 | INVALID_QUANTITY | Không, cần sửa payload |
| Không xác thực | 401 | AUTHENTICATION_REQUIRED | Sau khi có credential hợp lệ |
| Không có quyền tenant/role | 403 hoặc 404 theo policy | ACCESS_DENIED / RESOURCE_NOT_FOUND | Không, cần quyền |
| Cùng idempotency key nhưng payload khác | 409 | IDEMPOTENCY_CONFLICT | Không, dùng đúng payload hoặc key khác |
| Không đủ hàng | 409 | STOCK_NOT_AVAILABLE | Chỉ khi business state thay đổi |
| Downstream HTTP 429/503 do quá tải | 503 | DEPENDENCY_BUSY | Có điều kiện, backoff và deadline |
| Connect refused/DNS/transport error | 503 | DEPENDENCY_UNREACHABLE | Có điều kiện theo operation semantics |
| Downstream read timeout | 504 theo contract ví dụ | DEPENDENCY_TIMEOUT | Chỉ khi an toàn/idempotent |
| Downstream schema không hợp lệ | 502 | BAD_DEPENDENCY_RESPONSE | Không retry dồn dập; cần điều tra |
| DB unavailable/pool cạn | 503 theo phân loại | DATABASE_UNAVAILABLE | Sau backoff/status lookup theo outcome |
| Lỗi code nội bộ không lường trước | 500 | INTERNAL_ERROR | Không mặc định retry |

**Lưu ý:** Mapping 400/409 là lựa chọn của API minh họa; ví dụ quota nghiệp vụ có thể dùng 422 hoặc 429 khi chính sách quy định. Không có một quy tắc HTTP tự động rằng mọi thiếu tồn kho phải 409. Cần contract và kiểm thử thống nhất.

### 4.3. Retry-After: lời khuyên, không phải lời hứa chắc chắn

Header **Retry-After** có thể chứa số giây hoặc HTTP-date:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 3
Content-Type: application/problem+json
~~~

Nó giúp client chọn thời điểm thử lại, nhưng không bảo đảm dependency sẽ phục hồi ở giây thứ ba. Trong hệ thống nhiều tầng:

- Không phản chiếu giá trị Retry-After downstream một cách mù quáng nếu header quá lớn, âm, sai định dạng hoặc chứa dữ liệu không hợp lệ.
- Chỉ đặt header khi service có chính sách retry/backoff có ý nghĩa.
- Client áp dụng **jitter** để tránh mọi instance cùng gửi lại sau đúng ba giây.
- Kết hợp Retry-After với **tổng deadline** của request/workflow; đừng giữ HTTP handler chờ nhiều phút.
- Retry-After không làm một POST có side effect trở nên idempotent.

### 4.4. Tránh lộ dependency topology

Public response nên nói:

~~~json
{
  "status": 503,
  "detail": "A required service is temporarily unavailable",
  "code": "DEPENDENCY_BUSY"
}
~~~

Không nói:

~~~json
{
  "error": "shipping-prod-us-east-1 at 10.0.8.4:8080",
  "stack": "org.apache.http.conn.ConnectTimeoutException...",
  "jdbcUrl": "jdbc:postgresql://internal-db:5432/inventory",
  "authorization": "Bearer eyJ..."
}
~~~

Những diagnostics nhạy cảm thuộc về telemetry nội bộ đã redacted, không phải nội dung lỗi công khai.

### 4.5. Idempotency key là một phần của error handling

Với những lệnh có side effect:

~~~http
Idempotency-Key: 5a9c3de8-3e46-4999-9b15-94063e7f3a62
~~~

Hệ thống nên lưu kết quả/operation status trong **durable store** gắn với identity/tenant và payload fingerprint. Khi client không nhận response dù server đã commit, nó có thể retry **cùng key**, nhận lại kết quả thay vì tạo tác động mới.

Không nhận một idempotency key tùy ý dài vô hạn; giới hạn size, format, TTL và phạm vi tenant. Không dùng key từ tenant khác như một lối tra cứu tài nguyên.

### 4.6. Cùng một lỗi có thể có hai ngữ cảnh không đồng nhất

Ví dụ **timeout khi đọc quote GET**:

~~~text
Đã gửi GET /internal/quotes?sku=SKU-42
Chưa nhận được response đủ
Chưa có business transaction
→ có thể retry GET với deadline thích hợp.
~~~

Trong khi đó **timeout khi gửi POST /payments/charge**:

~~~text
Đã gửi POST charge với paymentId
Không nhận được response
Payment provider có thể đã thu tiền
→ phải query operation/payment status hoặc retry cùng idempotency key.
~~~

Một **SocketTimeoutException** giống nhau **không** kéo theo cùng cách xử lý.

## 5. Failure taxonomy theo layer để chẩn đoán chính xác

### 5.1. Đường đi thực tế từ request đến dependency

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant A as Reservation API
    participant Q as Shipping Quote
    participant D as PostgreSQL
    C->>G: POST reservation
    G->>A: Forward request
    A->>Q: HTTP GET quote
    alt Quote được trả hợp lệ
        Q-->>A: 200 shippingCents
        A->>D: BEGIN / conditional UPDATE / INSERT
        D-->>A: COMMIT
        A-->>G: 201 receipt
    else Quote 429/503
        Q-->>A: HTTP 429/503
        A-->>G: 503 DEPENDENCY_BUSY
    else Không có response
        Q-xA: Timeout/reset/DNS
        A-->>G: 503/504 transport code
    end
    G-->>C: Public response
~~~

Gateway có thể tự trả 502/503/504 mà **không hề đưa request đến application**. Do đó khi client báo 504, cần đối chiếu gateway access logs, request ID và application logs trước khi kết luận code Java đã throw timeout.

### 5.2. Network/transport failures và khả năng retry

| Điểm lỗi | Dấu hiệu thường gặp | Có chắc downstream chưa làm gì? | Lưu ý |
|---|---|---|---|
| DNS NXDOMAIN | UnknownHostException hoặc resolver error | Có thể không có endpoint được chọn | Có thể do config sai vĩnh viễn, không retry vô hạn |
| Connect refused | ConnectException | Kết nối đó chưa thiết lập | Có thể có instance khác trong pool đang xử lý requests khác |
| TCP connect timeout | SocketTimeoutException ở connect | Request chưa được gửi qua kết nối đó | Retry GET có giới hạn; tránh storm |
| TLS handshake failure | SSLException | HTTP request có thể chưa được trao đổi | Cert lỗi thường không phục hồi sau 100 ms |
| Write timeout/reset | SocketException/IOException | **Không luôn chắc** | Server có thể đã nhận đủ request bytes |
| Read timeout | SocketTimeoutException ở read | **Không** | Server có thể đã xử lý/commit, ACK thất lạc |
| Truncated HTTP body | Decoder/protocol error | Không | HTTP status 200 + JSON thiếu vẫn là dependency protocol failure |
| Remote HTTP 429/503 | Có response headers/status | Có tín hiệu throttle/unavailable | Retry-After, quota, capacity |
| Local HTTP pool acquire timeout | Pool exhaustion | Request có thể chưa gửi | Lỗi capacity tại caller, không phải chắc chắn mạng down |

Không viết một **catch IOException** rồi tự đổi tất cả thành **503 DEPENDENCY_OVERLOADED**. Mạng đứt, chứng chỉ sai và connection pool cạn cần diagnostics, alert và recovery khác nhau.

### 5.3. PostgreSQL: lỗi nghiệp vụ, hạ tầng và concurrency

**Lỗi do constraint** không luôn có cùng ý nghĩa:

- Unique constraint theo **tenant + requestId** có thể là **idempotency replay** nếu payload giống; hoặc 409 nếu khác.
- Check constraint **quantity > 0** phản ánh validation bị bỏ sót trong application; public response không cần lộ tên constraint.
- Foreign key violation có thể là request state invalid hoặc bug dữ liệu; tùy tình huống.
- Connection refused, pool acquisition timeout, server unavailable: **dependency/infrastructure**.
- Lock timeout/deadlock/serialization failure: **concurrency/transaction failure**; có thể retry transaction với backoff khi idempotent, nhưng không chắc mọi thao tác ngoài DB rollback.

**Không catch mọi DataAccessException rồi trả 409 STOCK_NOT_AVAILABLE.** Chỉ biến câu conditional **UPDATE ... WHERE available >= qty** trả 0 thành business rejection khi truy vấn đã thành công và đúng business semantics.

### 5.4. Kafka, cache và dịch vụ khác

Với Kafka:

- Producer future timeout có thể là **unknown publish outcome**.
- Broker quotas/partition unavailable là dependency/backpressure, không phải business rejection.
- Retry gửi lại event nên giữ **eventId**, consumer phải idempotent.
- Transactional outbox giúp giữ intent cùng DB commit, nhưng không tự có exactly-once delivery toàn tuyến.

Với Redis/cache:

- Redis timeout không đồng nghĩa “key không tồn tại”.
- Cache miss chỉ là data-state khi client thực sự đọc thành công key và được nil theo cache contract.
- Nếu Redis dùng làm cache tăng tốc, có thể fallback sang DB theo capacity policy; nếu Redis là source của rate limit/lock, fallback fail-open có thể nguy hiểm.

Với một dịch vụ HTTP bên ngoài, status 404 có thể là **resource không tìm thấy ở provider**, không phải resource của API mình không tồn tại. Chuyển 404 trực tiếp lên client thường làm sai hợp đồng.

## 6. Phân loại trong code: taxonomy và retryability là hai quyết định riêng

### 6.1. Một taxonomy nội bộ có thể mở rộng

~~~java
enum FailureKind {
    BUSINESS_REJECTION,
    CLIENT_AUTHENTICATION,
    CLIENT_AUTHORIZATION,
    TRANSPORT_CONNECT,
    TRANSPORT_TIMEOUT,
    TRANSPORT_PROTOCOL,
    DEPENDENCY_THROTTLED,
    DEPENDENCY_UNAVAILABLE,
    LOCAL_CAPACITY_EXHAUSTED,
    DATABASE_UNAVAILABLE,
    INTERNAL_BUG
}
~~~

Loại này giúp metrics/observability và chọn public mapping, nhưng không nên gắn một enum **retryable=true** cố định cho toàn hệ thống. **Retryability phụ thuộc vào operation** (GET read-only hay POST side effect), idempotency key, remaining deadline, trạng thái dependency, attempts và retry budget.

### 6.2. Lỗi có thể được nhìn từ hai phía

Nếu local API gọi downstream và nhận 429, phân loại:

- **Ở Shipping Quote:** tự biết rate limit/quota nào đang áp dụng.
- **Ở Reservation API:** thấy **dependency throttled**.
- **Ở end-user:** có thể thấy **503 DEPENDENCY_BUSY** vì request không thể hoàn thành; không có bằng chứng user vượt quota của Inventory.

Không gắn user blame chỉ vì một status downstream.

### 6.3. Nên lưu thông tin nào trong diagnostic event?

Một structured log phù hợp có thể là:

~~~text
traceId=4eac02
operation=reserve
dependency=shipping-quote
failureKind=DEPENDENCY_THROTTLED
upstreamStatus=429
attempt=1
elapsedMs=327
retryAfterSeconds=2
tenantBucket=redacted-or-low-cardinality
outcome=REJECTED_BEFORE_DB_WRITE
~~~

Tránh log full URL với query chứa PII, Authorization/Cookie headers, raw request/response payload hoặc access keys. Các nhãn metrics nên là **low-cardinality**; không đưa raw userId/requestId/traceId làm label Prometheus.

## 7. Ví dụ xuyên suốt: reservation, PostgreSQL và Shipping Quote HTTP

### 7.1. Kiến trúc đủ nhỏ để test trọn đường đi

~~~text
ReservationController
  → ReservationWorkflow
       ├─ ReservationStore.findExisting (read-only check)
       ├─ ShippingQuoteClient.quote (RestClient GET qua HTTP thật)
       └─ ReservationStore.commitReservation (@Transactional JDBC)
            ├─ INSERT reservations với idempotency key
            └─ UPDATE inventory_stock có điều kiện

Quote mock HTTP server: một process/socket thật trong integration test
PostgreSQL: PostgreSQL Testcontainers, schema/migrations thật
~~~

Mục tiêu **không** phải xây một hệ e-commerce hoàn chỉnh. Mục tiêu là tạo điểm đo rõ:

1. Nếu input sai: từ chối trước dependency.
2. Nếu Shipping Quote bận hoặc lỗi mạng: **không trừ tồn kho, không ghi reservation**.
3. Nếu quote hợp lệ nhưng tồn kho không đủ: **business rejection và rollback**.
4. Nếu mọi bước thành công: PostgreSQL commit đúng một reservation và trừ hàng đúng một lần.
5. Nếu HTTP response bị mất sau commit: client retry **cùng idempotency key**, nhận lại reservation cũ.

Trong ví dụ, **shipping quote GET** là read-only theo contract. Nếu provider vẫn ghi audit/counter/log, những side effects nội bộ đó không được xem là tạo shipment/charge cho khách hàng. Không suy rộng giải pháp retry này cho lệnh thanh toán có tác động thực.

### 7.2. PostgreSQL schema và idempotency constraint

Migration SQL:

~~~sql
CREATE TABLE inventory_stock (
    tenant_id VARCHAR(80) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    available INTEGER NOT NULL CHECK (available >= 0),
    version BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, sku)
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    request_id UUID NOT NULL,
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    shipping_cents BIGINT NOT NULL CHECK (shipping_cents >= 0),
    status VARCHAR(30) NOT NULL DEFAULT 'RESERVED',
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    CONSTRAINT uq_reservation_request UNIQUE (tenant_id, request_id),
    CONSTRAINT fk_reservation_stock FOREIGN KEY (tenant_id, sku)
        REFERENCES inventory_stock (tenant_id, sku)
);
~~~

Vì unique key gồm **tenant_id + request_id**, hai tenants có thể dùng cùng UUID mà không truy cập reservation của nhau. Database vẫn giữ invariant nếu hai threads/pods cùng xử lý một idempotency key.

### 7.3. DTO và exception types dùng chung trong ví dụ

~~~java
import java.util.UUID;

record ReserveRequest(String sku, int quantity) {}

record ReservationReceipt(
    UUID reservationId,
    UUID requestId,
    String sku,
    int quantity,
    long shippingCents,
    String status
) {}

record QuoteResponse(long shippingCents) {}

class InvalidQuantityException extends RuntimeException {}
class StockUnavailableException extends RuntimeException {}
class IdempotencyConflictException extends RuntimeException {}

class DependencyBusyException extends RuntimeException {
    DependencyBusyException(Throwable cause) {
        super("Downstream throttled or unavailable", cause);
    }
}

class DependencyUnreachableException extends RuntimeException {
    DependencyUnreachableException(Throwable cause) {
        super("Downstream transport failed", cause);
    }
}

class DependencyTimeoutException extends RuntimeException {
    DependencyTimeoutException(Throwable cause) {
        super("Downstream did not respond before deadline", cause);
    }
}

class BadDependencyResponseException extends RuntimeException {
    BadDependencyResponseException(Throwable cause) {
        super("Downstream response violated contract", cause);
    }
}
~~~

Các exception chứa **cause** để server-side telemetry điều tra; public API **không in nguyên message/cause**. Trong production, có thể kết hợp error code enum và typed exceptions, nhưng đừng để controller phải suy business vs transport bằng cách tìm substring trong exception message.

### 7.4. Dòng thời gian đối với từng outcome

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as ReservationWorkflow
    participant Q as Shipping Quote
    participant D as PostgreSQL
    C->>A: POST ReserveRequest + Idempotency-Key
    A->>D: SELECT existing reservation
    D-->>A: Not found
    A->>Q: GET quote
    alt Transport hoặc overload
      Q-->>A: Timeout hoặc 429/503
      A-->>C: 503/504, không DB mutation
    else Valid quote
      Q-->>A: 200 shippingCents
      A->>D: BEGIN, INSERT reservation
      A->>D: UPDATE stock WHERE available >= quantity
      alt Stock không đủ
        D-->>A: UPDATE count=0, ROLLBACK
        A-->>C: 409 STOCK_NOT_AVAILABLE
      else Stock đủ
        D-->>A: COMMIT
        A-->>C: 201 receipt
      end
    end
~~~

**Không đặt @Transactional lên toàn ReservationWorkflow nếu method đó đang chờ network HTTP**. Transaction cần bao quanh **những SQL writes ngắn**, không bao quanh phần quote GET có thể timeout.

## 8. RestClient adapter: status có nghĩa khác exception transport

### 8.1. Cấu hình timeout hữu hạn

~~~java
import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
class ShippingHttpConfig {

    @Bean
    RestClient shippingRestClient(
            @Value("#{environment.getRequiredProperty('app.shipping.base-url')}")
            String baseUrl) {
        SimpleClientHttpRequestFactory factory =
            new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(Duration.ofMillis(300));
        factory.setReadTimeout(Duration.ofMillis(500));

        return RestClient.builder()
            .baseUrl(baseUrl)
            .requestFactory(factory)
            .build();
    }
}
~~~

**RestClient** là Spring Framework 6.1+ API, phù hợp các project Spring Boot 3.2+ tương thích. Timeout numbers là **ví dụ cho test**, không phải mặc định production. Khi triển khai thực tế, cần chọn connect/read/total deadlines theo latency budget, đồng thời tránh dùng synchronous RestClient trên Netty event loop trong WebFlux.

**Read timeout** của request factory thường là timeout I/O tại tầng client/transport; nó **không nhất thiết là deadline end-to-end** cho DNS, queue acquisition, toàn bộ lần retry và work sau khi nhận response. Cần thiết kế deadline tổng ở tầng workflow/gateway.

### 8.2. Adapter không nhầm downstream 429 với lỗi nghiệp vụ

~~~java
import java.net.SocketTimeoutException;

import org.springframework.http.HttpStatusCode;
import org.springframework.stereotype.Component;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

@Component
class ShippingQuoteClient {
    private final RestClient http;

    ShippingQuoteClient(RestClient shippingRestClient) {
        this.http = shippingRestClient;
    }

    public long quoteCents(String sku, int quantity) {
        try {
            QuoteResponse body = http.get()
                .uri(builder -> builder
                    .path("/internal/quotes")
                    .queryParam("sku", sku)
                    .queryParam("quantity", quantity)
                    .build())
                .retrieve()
                .body(QuoteResponse.class);

            // Bắt cả null và JSON thiếu field: record long
            // có thể mặc định 0 khi deserialize tùy mapper.
            if (body == null || body.shippingCents() <= 0) {
                throw new BadDependencyResponseException(null);
            }
            return body.shippingCents();

        } catch (RestClientResponseException response) {
            int status = response.getStatusCode().value();
            if (status == 429 || status == 503) {
                throw new DependencyBusyException(response);
            }
            if (status == 504) {
                throw new DependencyTimeoutException(response);
            }
            // 401, 403, 404, 422, 500, 502... không
            // mặc định biến thành lỗi của end-user.
            throw new BadDependencyResponseException(response);

        } catch (ResourceAccessException transport) {
            if (containsCause(
                    transport, SocketTimeoutException.class)) {
                throw new DependencyTimeoutException(transport);
            }
            throw new DependencyUnreachableException(transport);

        } catch (RestClientException protocol) {
            // Ví dụ HTTP 200 nhưng JSON không parse được.
            throw new BadDependencyResponseException(protocol);
        }
    }

    private boolean containsCause(
            Throwable failure,
            Class<? extends Throwable> target) {
        for (Throwable cause = failure;
                cause != null; cause = cause.getCause()) {
            if (target.isInstance(cause)) return true;
        }
        return false;
    }
}
~~~

**Ưu điểm của adapter:** Business service chỉ nhận **shippingCents** hoặc một typed failure theo ranh giới, không phụ thuộc status raw của Shipping Quote để quyết định business stock. Không trộn lỗi mạng với **0 đồng** hoặc **no quote** giả, vì điều đó có thể làm request hợp lệ bị commit sai giá.

**Giới hạn của code minh họa:**

- Việc phát hiện timeout bằng SocketTimeoutException có thể khác giữa các HTTP client implementations; hệ thống thực nên phân loại theo exception chain của client library đã chọn.
- TLS certificate failure, DNS misconfiguration và local connection pool exhaustion hiện được gom vào DependencyUnreachable; production telemetry có thể tách sâu hơn và chọn retry policy khác.
- Client không tự retry trong adapter này, để integration tests quan sát rõ **một HTTP attempt** và tránh retry khi downstream quá tải.
- Khi cần map downstream 422 thành business rejection, phải đọc/validate **contract error code** đáng tin; đoạn code không làm việc đó một cách mù quáng.
- Không phản chiếu raw downstream response body hoặc headers cho người dùng.

### 8.3. Khi RestClient nhận HTTP status, đó không phải mất kết nối

Nếu server trả HTTP 503 kèm body hợp lệ, **RestClientResponseException** có response status và headers. Nếu server đóng socket không gửi status, caller thường gặp **ResourceAccessException** hoặc exception tương đương. Kết quả này cần được kiểm tra bằng **server HTTP chạy socket thật**, không chỉ dùng Mockito ném exception do test tự chọn.

### 8.4. Đừng gom mọi 5xx downstream thành một kết luận overload

Một HTTP 500 do bug JSON serializer hoặc null pointer downstream có thể không phục hồi khi retry liên tục. Adapter ở trên map 500/502 thành **BAD_DEPENDENCY_RESPONSE** theo contract minh họa; production có thể chọn mã khác sau khi đánh giá loại lỗi. Hãy tránh phản xạ **HTTP 5xx → retry 5 lần** không có phân loại, vì retry có thể làm tình trạng tồi hơn.

## 9. PostgreSQL transaction: business rejection là kết quả của truy vấn thành công

### 9.1. Read-existing và transaction commit nằm ở bean riêng

~~~java
import java.util.Optional;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

@Repository
class ReservationStore {
    private final JdbcTemplate jdbc;

    ReservationStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public Optional<ReservationReceipt> findExisting(
            String tenant, UUID requestId) {
        return jdbc.query(
            """
            SELECT reservation_id, request_id, sku, quantity,
                   shipping_cents, status
            FROM reservations
            WHERE tenant_id = ? AND request_id = ?
            """,
            (rs, i) -> new ReservationReceipt(
                rs.getObject("reservation_id", UUID.class),
                rs.getObject("request_id", UUID.class),
                rs.getString("sku"),
                rs.getInt("quantity"),
                rs.getLong("shipping_cents"),
                rs.getString("status")
            ),
            tenant, requestId
        ).stream().findFirst();
    }

    @Transactional
    public ReservationReceipt commitReservation(
            String tenant, UUID requestId,
            ReserveRequest command, long shippingCents) {

        UUID reservationId = UUID.randomUUID();
        int inserted = jdbc.update(
            """
            INSERT INTO reservations(
                reservation_id, tenant_id, request_id,
                sku, quantity, shipping_cents, status
            )
            VALUES (?, ?, ?, ?, ?, ?, 'RESERVED')
            ON CONFLICT (tenant_id, request_id) DO NOTHING
            """,
            reservationId, tenant, requestId,
            command.sku(), command.quantity(), shippingCents
        );

        if (inserted == 0) {
            // Một request đồng thời đã commit cùng key.
            ReservationReceipt existing = findExisting(
                tenant, requestId
            ).orElseThrow(() -> new IllegalStateException(
                "Unique conflict but row not visible"
            ));
            verifySameRequest(existing, command);
            return existing;
        }

        // Không dùng SELECT available rồi UPDATE không guard,
        // vì hai requests đồng thời có thể cùng thấy hàng đủ.
        int changed = jdbc.update(
            """
            UPDATE inventory_stock
            SET available = available - ?,
                version = version + 1
            WHERE tenant_id = ?
              AND sku = ?
              AND available >= ?
            """,
            command.quantity(), tenant, command.sku(),
            command.quantity()
        );

        if (changed != 1) {
            // SQL thành công, điều kiện tồn kho không đạt:
            // đây mới là business rejection có căn cứ.
            // RuntimeException làm rollback INSERT reservation.
            throw new StockUnavailableException();
        }

        return new ReservationReceipt(
            reservationId, requestId, command.sku(),
            command.quantity(), shippingCents, "RESERVED"
        );
    }

    static void verifySameRequest(
            ReservationReceipt prior, ReserveRequest command) {
        if (!prior.sku().equals(command.sku())
                || prior.quantity() != command.quantity()) {
            throw new IdempotencyConflictException();
        }
    }
}
~~~

**Vì sao INSERT trước UPDATE?** Để một request trùng **tenant + requestId** không trừ stock lần nữa. Nếu UPDATE không đủ hàng, Spring **@Transactional** với RuntimeException rollback INSERT đó. Một request đang cạnh tranh unique key sẽ chờ kết quả transaction trước theo PostgreSQL uniqueness/locking semantics.

**Chú ý:** Đoạn code định nghĩa idempotency payload theo **sku + quantity**. Nếu thực tế request còn **destination, currency, promotion hoặc order owner**, fingerprint so sánh phải bao gồm **mọi field có ảnh hưởng business side effect**, và version hóa request canonicalization. Nếu không, cùng idempotency key có thể bị dùng lại với payload khác mà vẫn nhận receipt cũ không chính xác.

### 9.2. Workflow kiểm tra replay trước khi gọi dependency

~~~java
import java.util.UUID;

import org.springframework.stereotype.Service;

@Service
class ReservationWorkflow {
    private final ReservationStore reservations;
    private final ShippingQuoteClient shipping;

    ReservationWorkflow(
            ReservationStore reservations,
            ShippingQuoteClient shipping) {
        this.reservations = reservations;
        this.shipping = shipping;
    }

    public ReservationReceipt reserve(
            String authenticatedTenant,
            UUID requestId,
            ReserveRequest command) {
        if (authenticatedTenant == null
                || authenticatedTenant.isBlank()
                || requestId == null
                || command == null
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0) {
            throw new InvalidQuantityException();
        }

        var previous = reservations.findExisting(
            authenticatedTenant, requestId
        );
        if (previous.isPresent()) {
            ReservationStore.verifySameRequest(
                previous.get(), command
            );
            return previous.get();
        }

        // HTTP read-only call: KHÔNG ở trong JDBC transaction.
        long quote = shipping.quoteCents(
            command.sku(), command.quantity()
        );

        // Transaction DB ngắn: INSERT + conditional UPDATE.
        return reservations.commitReservation(
            authenticatedTenant, requestId, command, quote
        );
    }
}
~~~

**Quan trọng:** Một retry của request **đã commit** không nên bị phụ thuộc vào Shipping Quote Service hiện đang down. Vì workflow đọc reservation trước khi quote, **replay của reservation đã commit** trả cùng receipt ngay cả khi quote service đang 503.

Nếu hai requests **cùng key** chạy đồng thời, cả hai có thể gọi quote trước khi một trong số chúng INSERT. Nhưng **chỉ một transaction ghi reservation/stock**. Đó là một trade-off chấp nhận được khi quote là read-only và unique key ngăn business duplicate. Nếu quote có side effects hoặc chi phí rất cao, cần **claim/idempotency operation state trước external call** và coordination mạnh hơn.

### 9.3. Kết quả quote thay đổi theo thời gian

Giá ship có thể thay đổi giữa hai concurrent requests cùng key. Trong ví dụ, request thắng INSERT lưu quote của nó vào reservation; request kia đọc lại **receipt đã commit**, không ghi đè giá.

Trong hệ thống thanh toán thật, cần quyết định khi nào quote được cố định, TTL, currency rounding và payment authorization. Một test chỉ assert không trừ stock hai lần **chưa chứng minh quote/payment correctness**.

### 9.4. Database error không tự động là business rejection

Trong **commitReservation**, các tình huống:

- **UPDATE count=0 sau SQL thành công** → StockUnavailableException → business 409.
- **INSERT uniqueness conflict** → cùng request trả receipt hoặc khác payload 409.
- **DB connection refused** → Spring DataAccessResourceFailureException hoặc exception tương đương → infrastructure 503.
- **SQL syntax error/migration chưa chạy** → có thể là programming/configuration 500, không nên giả thành 409.
- **Deadlock/serialization failure** → có thể retry transaction đúng cách nếu policy và idempotency cho phép.

**Không dùng** một catch chung DataAccessException → StockUnavailableException, vì điều đó che dấu outage và làm client không biết khi nào retry có ích.

### 9.5. Ba bất biến DB cần integration test

1. Khi dependency transport/throttle fail **trước transaction**, stock và reservations **không đổi**.
2. Khi quote thành công nhưng stock không đủ, transaction rollback reservation insert: **không có row mồ côi**.
3. Khi reservation đã commit và client retry cùng key, stock giảm **một lần**, số reservation rows **một**, receipt giữ nguyên.

Các assertions này phải đọc PostgreSQL thật **sau khi service hoàn tất** từ transaction khác; không chỉ kiểm tra Mockito verify hoặc method return value.

## 10. HTTP controller, authentication và exception translation

### 10.1. Controller lấy tenant từ principal đã xác thực

~~~java
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v1/reservations")
class ReservationController {
    private final ReservationWorkflow workflow;

    ReservationController(ReservationWorkflow workflow) {
        this.workflow = workflow;
    }

    @PreAuthorize("hasAuthority('SCOPE_reservations.write')")
    @PostMapping
    ResponseEntity<ReservationReceipt> reserve(
            @RequestHeader("Idempotency-Key") UUID requestId,
            @RequestBody ReserveRequest command,
            @AuthenticationPrincipal Jwt jwt) {
        String tenant = jwt.getClaimAsString("tenant_id");
        if (tenant == null || tenant.isBlank()) {
            throw new AccessDeniedException(
                "Verified tenant required"
            );
        }
        ReservationReceipt result = workflow.reserve(
            tenant, requestId, command
        );
        return ResponseEntity
            .status(HttpStatus.CREATED)
            .body(result);
    }
}
~~~

**Idempotency-Key** được parse thành UUID bởi Spring MVC. Khi header thiếu hoặc không hợp lệ, request bị từ chối ở tầng binding trước khi chạy business service (status thường 400, cần test). Độ dài/format bị giới hạn ngay từ kiểu dữ liệu.

Đây là Bearer JWT API; auth filter cần thực hiện **JWT signature/issuer/audience/scope validation** theo policy. **Không** lấy tenantId từ JSON body của client để xây khóa DB.

### 10.2. SecurityFilterChain (API stateless)

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
class ReservationApiSecurity {
    @Bean
    SecurityFilterChain security(HttpSecurity http)
            throws Exception {
        http
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session ->
                session.sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS
                )
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/v1/reservations")
                    .authenticated()
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth ->
                oauth.jwt(Customizer.withDefaults())
            );
        return http.build();
    }
}
~~~

**csrf.disable()** ở đây chỉ phù hợp khi endpoint là API Bearer stateless, không dựa vào cookie/session tự động gửi từ browser. Không copy sang web app dùng session cookie; CSRF cần được đánh giá riêng.

### 10.3. Error handler không trả raw stack trace

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ReservationErrors {
    @ExceptionHandler(InvalidQuantityException.class)
    ResponseEntity<ProblemDetail> invalid(InvalidQuantityException e) {
        return problem(
            HttpStatus.BAD_REQUEST,
            "Invalid reservation request", "INVALID_QUANTITY"
        );
    }

    @ExceptionHandler(StockUnavailableException.class)
    ResponseEntity<ProblemDetail> stock(StockUnavailableException e) {
        return problem(
            HttpStatus.CONFLICT,
            "Requested quantity is unavailable",
            "STOCK_NOT_AVAILABLE"
        );
    }

    @ExceptionHandler(IdempotencyConflictException.class)
    ResponseEntity<ProblemDetail> key(IdempotencyConflictException e) {
        return problem(
            HttpStatus.CONFLICT,
            "Idempotency key was used with a different request",
            "IDEMPOTENCY_CONFLICT"
        );
    }

    @ExceptionHandler(DependencyBusyException.class)
    ResponseEntity<ProblemDetail> busy(DependencyBusyException e) {
        return problem(
            HttpStatus.SERVICE_UNAVAILABLE,
            "A required service is temporarily unavailable",
            "DEPENDENCY_BUSY"
        );
    }

    @ExceptionHandler(DependencyUnreachableException.class)
    ResponseEntity<ProblemDetail> unreachable(
            DependencyUnreachableException e) {
        return problem(
            HttpStatus.SERVICE_UNAVAILABLE,
            "A required service is temporarily unavailable",
            "DEPENDENCY_UNREACHABLE"
        );
    }

    @ExceptionHandler(DependencyTimeoutException.class)
    ResponseEntity<ProblemDetail> timeout(DependencyTimeoutException e) {
        return problem(
            HttpStatus.GATEWAY_TIMEOUT,
            "A required service did not respond in time",
            "DEPENDENCY_TIMEOUT"
        );
    }

    @ExceptionHandler(BadDependencyResponseException.class)
    ResponseEntity<ProblemDetail> badResponse(
            BadDependencyResponseException e) {
        return problem(
            HttpStatus.BAD_GATEWAY,
            "A required service returned an invalid response",
            "BAD_DEPENDENCY_RESPONSE"
        );
    }

    // CannotGetJdbcConnectionException là một subtype của
    // DataAccessResourceFailureException trong Spring JDBC.
    @ExceptionHandler(DataAccessResourceFailureException.class)
    ResponseEntity<ProblemDetail> dbUnavailable(RuntimeException e) {
        return problem(
            HttpStatus.SERVICE_UNAVAILABLE,
            "Database temporarily unavailable",
            "DATABASE_UNAVAILABLE"
        );
    }

    private ResponseEntity<ProblemDetail> problem(
            HttpStatus status, String detail, String code) {
        ProblemDetail body =
            ProblemDetail.forStatusAndDetail(status, detail);
        body.setProperty("code", code);
        return ResponseEntity
            .status(status)
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}
~~~

**Spring MVC exception translation còn cần xử lý** JSON binding/validation errors, missing header, unexpected exception và authentication filters ở những tầng tương ứng. **@RestControllerAdvice không tự bắt 401/403 phát sinh trong SecurityFilterChain** trước khi request vào MVC; phải cấu hình security entry point/access-denied handling nếu cần cùng Problem Details contract.

**Lưu ý về DB mapping:** Những exception class do driver/pool dùng có thể khác nhau. Chỉ phân loại infrastructure 503 cho những lỗi đã biết; SQL syntax/programming errors không nên bị catch chung thành lỗi capacity. Khi PostgreSQL trả lời nhưng báo deadlock/lock timeout, cần policy concurrency riêng thay vì mặc định kết luận database chết.

### 10.4. Response đúng không đủ nếu side effects đã xảy ra

Test HTTP 503 chỉ chứng minh một lớp mapping. Nếu code vô tình **trừ stock trước khi gọi quote**, một 503 vẫn có thể đi kèm reservation ghi dở. Bởi vậy test phải kết hợp:

~~~text
HTTP response status + code
PostgreSQL inventory_stock.available
PostgreSQL count(reservations)
HTTP downstream request count / transport state
~~~

Nếu hệ có Kafka/outbox hoặc payment, bổ sung đối chiếu event intent và remote side effects. **Mã lỗi đúng nhưng state sai vẫn là bug nghiêm trọng**.

## 11. JUnit + Spring TestContext + PostgreSQL Testcontainers + HTTP socket thật

### 11.1. Vì sao cần cả database thật và HTTP test server?

Ta muốn kiểm tra đường đi:

~~~text
MockMvc → real Spring SecurityFilterChain
        → real ReservationController/Workflow
        → real RestClient → HTTP socket → test Quote HTTP server
        → real JdbcTemplate → PostgreSQL Testcontainers
        → real ControllerAdvice → public response
~~~

**MockMvc** ở đây mô phỏng HTTP ingress trong Spring MVC, **không mở socket ở phía client đến Reservation API**. Tuy nhiên **Shipping Quote HTTP server** thực sự mở port và RestClient đi qua TCP/HTTP. Vì vậy test phân biệt được **HTTP status do downstream trả** và **transport failure không có response hợp lệ**, đồng thời đọc được trạng thái commit của PostgreSQL.

Nếu cần kiểm tra connection reset/HTTP client disconnect ở **ingress** hoặc các proxy hop, dùng **@SpringBootTest(webEnvironment=RANDOM_PORT)** với HTTP client/gateway hoặc Toxiproxy, không tự nhận MockMvc đã kiểm tra TCP ingress.

### 11.2. Dependencies của integration suite

Ví dụ project dùng:

- Spring Boot Web, Spring JDBC, Spring Security Resource Server và PostgreSQL driver.
- JUnit Jupiter, **spring-boot-starter-test**, **spring-security-test**.
- **org.testcontainers:postgresql** và **org.testcontainers:junit-jupiter**.
- **com.squareup.okhttp3:mockwebserver** ở test scope (version tương thích với OkHttp của build).
- Flyway/Liquibase migration ở mục 7, được chạy thật trên PostgreSQL.

**MockWebServer** cung cấp HTTP server/socket thật với các response, delay và SocketPolicy được test điều khiển. Nó không phải production Shipping Service; kiểm tra **contract và transport** của client với một peer HTTP được kiểm soát.

### 11.3. Test configuration: decoder giả chỉ để kiểm tra đường nghiệp vụ

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtException;

@TestConfiguration(proxyBeanMethods = false)
class TestJwtDecoderConfig {
    @Bean
    @Primary
    JwtDecoder testJwtDecoder() {
        return jwt -> {
            throw new JwtException(
                "Use spring-security-test jwt() in this suite"
            );
        };
    }
}
~~~

Test gọi **jwt()** trong MockMvc để dựng một authenticated Jwt principal với tenant và authority cụ thể. Điều này kiểm tra **filter chain/method authorization cùng đường nghiệp vụ**, nhưng **không kiểm tra cryptographic signature/issuer/audience**. Suite riêng cho security phải gửi signed JWT thực qua Authorization header nếu muốn có bằng chứng về JwtDecoder.

### 11.4. Class setup: PostgreSQL và MockWebServer

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

import com.fasterxml.jackson.databind.ObjectMapper;
import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import okhttp3.mockwebserver.SocketPolicy;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@Testcontainers
@Execution(ExecutionMode.SAME_THREAD)
@SpringBootTest
@AutoConfigureMockMvc
@Import(TestJwtDecoderConfig.class)
class ReservationFailureClassificationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    enum QuoteScenario {
        OK, RATE_LIMITED, UNAVAILABLE, DOWNSTREAM_UNAUTHORIZED,
        MALFORMED_JSON, INVALID_AMOUNT, DISCONNECT, READ_TIMEOUT
    }

    static final MockWebServer quotes = new MockWebServer();
    static final AtomicReference<QuoteScenario> scenario =
        new AtomicReference<>(QuoteScenario.OK);
    static final AtomicInteger quoteRequests =
        new AtomicInteger();

    static {
        quotes.setDispatcher(new Dispatcher() {
            @Override
            public MockResponse dispatch(RecordedRequest request) {
                quoteRequests.incrementAndGet();
                if (!request.getPath().startsWith(
                        "/internal/quotes?")) {
                    return new MockResponse().setResponseCode(404);
                }
                return switch (scenario.get()) {
                    case OK -> new MockResponse()
                        .setResponseCode(200)
                        .setHeader("Content-Type", "application/json")
                        .setBody("{\"shippingCents\":490}");
                    case RATE_LIMITED -> new MockResponse()
                        .setResponseCode(429)
                        .setHeader("Retry-After", "3")
                        .setBody("{\"code\":\"THROTTLED\"}");
                    case UNAVAILABLE -> new MockResponse()
                        .setResponseCode(503)
                        .setBody("{\"code\":\"SERVICE_BUSY\"}");
                    case DOWNSTREAM_UNAUTHORIZED -> new MockResponse()
                        .setResponseCode(401)
                        .setBody("{\"error\":\"service credential expired\"}");
                    case MALFORMED_JSON -> new MockResponse()
                        .setResponseCode(200)
                        .setHeader("Content-Type", "application/json")
                        .setBody("{not-valid-json}");
                    case INVALID_AMOUNT -> new MockResponse()
                        .setResponseCode(200)
                        .setHeader("Content-Type", "application/json")
                        .setBody("{\"shippingCents\":-100}");
                    case DISCONNECT -> new MockResponse()
                        .setSocketPolicy(SocketPolicy.DISCONNECT_AT_START);
                    case READ_TIMEOUT -> new MockResponse()
                        .setSocketPolicy(SocketPolicy.NO_RESPONSE);
                };
            }
        });
        try {
            quotes.start();
        } catch (IOException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );
        registry.add(
            "app.shipping.base-url",
            () -> quotes.url("/").toString()
        );
    }

    @AfterAll
    static void stopQuoteServer() throws IOException {
        quotes.shutdown();
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper json;
    @Autowired ReservationWorkflow workflow;

    private final String tenant =
        "tenant-test-" + UUID.randomUUID();
    private final String sku = "SKU-TEST-" + UUID.randomUUID();
    private final UUID requestId = UUID.randomUUID();

    @BeforeEach
    void seed() {
        scenario.set(QuoteScenario.OK);
        quoteRequests.set(0);
        jdbc.update(
            """
            INSERT INTO inventory_stock(
                tenant_id, sku, available, version
            )
            VALUES (?, ?, 5, 0)
            """,
            tenant, sku
        );
    }

    @AfterEach
    void cleanup() {
        jdbc.update(
            "DELETE FROM reservations WHERE tenant_id = ?",
            tenant
        );
        jdbc.update(
            "DELETE FROM inventory_stock WHERE tenant_id = ?",
            tenant
        );
    }

    private MvcResult call(UUID key, int qty) throws Exception {
        return mvc.perform(
            post("/v1/reservations")
                .header("Idempotency-Key", key.toString())
                .contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsBytes(
                    new ReserveRequest(sku, qty)
                ))
                .with(jwt()
                    .jwt(claims ->
                        claims.claim("tenant_id", tenant))
                    .authorities(
                        new SimpleGrantedAuthority(
                            "SCOPE_reservations.write"
                        )
                    ))
        ).andReturn();
    }

    private int stock() {
        return jdbc.queryForObject(
            """
            SELECT available FROM inventory_stock
            WHERE tenant_id = ? AND sku = ?
            """,
            Integer.class, tenant, sku
        );
    }

    private int reservations() {
        return jdbc.queryForObject(
            """
            SELECT count(*) FROM reservations
            WHERE tenant_id = ?
            """,
            Integer.class, tenant
        );
    }

    private String errorCode(MvcResult result) throws Exception {
        return json.readTree(
            result.getResponse().getContentAsString()
        ).path("code").asText();
    }
}
~~~

**Các test methods ở mục 12–14** là những method bổ sung vào **ReservationFailureClassificationIT** trước dấu ngoặc đóng cuối. Khi chép vào project, hợp nhất imports/methods trong class; không tạo nhiều class trùng tên. **MockWebServer** ở đây được khởi động qua static initializer để DynamicPropertySource luôn có URL hợp lệ trước khi Spring context dùng property. Không chạy tests của class này song song với nhau vì scenario/quoteRequests là shared state.

**Giới hạn lifecycle:** Spring TestContext có thể cache ApplicationContext sau khi MockWebServer/PostgreSQLContainer của class đã dừng. Nếu tái sử dụng context giữa classes, phải điều phối lifecycle/unique properties hoặc evict đúng context; đừng dựa vào một port từ container đã chết.

### 11.5. Vì sao không đặt @Transactional trên JUnit methods?

Các HTTP request được mô phỏng qua MockMvc, service có những transaction của nó. Để quan sát **commit/rollback thật sau request**, không bọc từng JUnit method bằng test-managed **@Transactional**; nó có thể khiến test nhìn thấy dữ liệu trong transaction chưa commit hoặc tự rollback fixture, làm sai bằng chứng về durable state.

**Đặc biệt với RANDOM_PORT HTTP server hoặc background workers**, test thread transaction không truyền tự động sang thread đang xử lý request. Fixture phải được commit trước khi request bắt đầu, và cleanup theo ownership sau khi workers hoàn tất.

## 12. JUnit: chứng minh lỗi nghiệp vụ khác lỗi hệ thống

### 12.1. Request hợp lệ commit một reservation

~~~java
@Test
void happyPathCommitsOnceAfterSuccessfulQuote()
        throws Exception {
    MvcResult response = call(requestId, 2);

    assertEquals(201, response.getResponse().getStatus());
    var receipt = json.readTree(
        response.getResponse().getContentAsString()
    );
    assertEquals(
        requestId.toString(),
        receipt.path("requestId").asText()
    );
    assertEquals("RESERVED", receipt.path("status").asText());
    assertEquals(490, receipt.path("shippingCents").asLong());

    assertEquals(3, stock());
    assertEquals(1, reservations());
    assertEquals(1, quoteRequests.get());
    assertEquals(
        1L,
        jdbc.queryForObject(
            """
            SELECT version FROM inventory_stock
            WHERE tenant_id = ? AND sku = ?
            """,
            Long.class, tenant, sku
        )
    );
}
~~~

Ở đây **201** chỉ là một lớp assertion; test còn kiểm tra Shipping Quote HTTP thật được gọi một lần và PostgreSQL commit đúng giá trị. Không chỉ mock JDBC trả 1 update count rồi suy stock đã giảm thật.

### 12.2. Input sai bị từ chối trước cả dependency và database write

~~~java
@Test
void invalidQuantityIsBusinessInputErrorNotDependencyError()
        throws Exception {
    MvcResult response = call(requestId, 0);

    assertEquals(400, response.getResponse().getStatus());
    assertEquals("INVALID_QUANTITY", errorCode(response));
    assertEquals(5, stock());
    assertEquals(0, reservations());
    assertEquals(0, quoteRequests.get());
}
~~~

Nếu service đã gọi Shipping Quote dù quantity=0, ứng dụng đang tiêu phí dependency capacity vô ích và có thể khiến lỗi input bị ngụy trang bởi 503 khi downstream bận. Test count=0 bảo vệ **validation-before-I/O**.

### 12.3. Không đủ hàng: HTTP 409 và transaction rollback

~~~java
@Test
void insufficientStockIsBusinessRejectionWithRollback()
        throws Exception {
    MvcResult response = call(requestId, 9);

    assertEquals(409, response.getResponse().getStatus());
    assertEquals("STOCK_NOT_AVAILABLE", errorCode(response));
    assertEquals(5, stock());
    assertEquals(0, reservations());
    assertEquals(1, quoteRequests.get());
}
~~~

**Điều quan trọng:** Shipping Quote đã trả kết quả hợp lệ; PostgreSQL SQL update thực sự chạy và báo không có row phù hợp. Đây không phải HTTP timeout và không phải lỗi connection. Do **INSERT reservations + conditional UPDATE stock** nằm trong transaction, reservation insert được rollback khi không đủ hàng.

### 12.4. Idempotency retry khi downstream sau đó quá tải

~~~java
@Test
void replayAfterCommittedSuccessDoesNotCallBusyDependency()
        throws Exception {
    MvcResult first = call(requestId, 2);
    assertEquals(201, first.getResponse().getStatus());
    assertEquals(1, quoteRequests.get());

    scenario.set(QuoteScenario.RATE_LIMITED);
    MvcResult replay = call(requestId, 2);

    assertEquals(201, replay.getResponse().getStatus());
    assertEquals(
        json.readTree(first.getResponse().getContentAsString()),
        json.readTree(replay.getResponse().getContentAsString())
    );
    assertEquals(3, stock());
    assertEquals(1, reservations());
    assertEquals(
        1, quoteRequests.get(),
        "Replay không được hỏi quote lần nữa"
    );
}
~~~

**Mức bằng chứng:** DB có một reservation và stock bị trừ một lần; HTTP retry với cùng idempotency key trả receipt cũ. Nó không giả định quote service phải còn sẵn sàng sau operation thành công.

### 12.5. Cùng idempotency key nhưng payload khác

~~~java
@Test
void replayWithDifferentPayloadIsConflictNotSecondWrite()
        throws Exception {
    assertEquals(201, call(requestId, 2)
        .getResponse().getStatus());
    MvcResult rejected = call(requestId, 3);

    assertEquals(409, rejected.getResponse().getStatus());
    assertEquals("IDEMPOTENCY_CONFLICT", errorCode(rejected));
    assertEquals(3, stock());
    assertEquals(1, reservations());
    assertEquals(1, quoteRequests.get());
}
~~~

Đây là **business conflict** dựa trên dữ liệu đã commit, không phải database connection fault. Client muốn đặt thêm hàng phải dùng operation mới/idempotency key mới theo contract, không reuse key của operation cũ.

### 12.6. Authentication fail không tạo side effect

~~~java
@Test
void anonymousClientCannotReserveOrCallDependency()
        throws Exception {
    MvcResult response = mvc.perform(
        post("/v1/reservations")
            .header("Idempotency-Key", requestId.toString())
            .contentType(MediaType.APPLICATION_JSON)
            .content(json.writeValueAsBytes(
                new ReserveRequest(sku, 2)
            ))
    ).andReturn();

    assertEquals(401, response.getResponse().getStatus());
    assertEquals(5, stock());
    assertEquals(0, reservations());
    assertEquals(0, quoteRequests.get());
}
~~~

Test này dùng **SecurityFilterChain thật** nhưng không kiểm tra JWT signature vì jwt() helper chỉ được dùng ở các case có principal. Nếu hệ có phiên đăng nhập bằng cookie/CSRF, thứ tự middleware và security policy có thể khác và cần suite riêng.

### 12.7. Khi SKU không tồn tại, đừng tự suy luận dependency outage

Với schema và logic ví dụ, câu SQL update có điều kiện trả count=0 cho cả:

- SKU không tồn tại trong tenant.
- SKU tồn tại nhưng available không đủ.

API chọn một public code **STOCK_NOT_AVAILABLE** để không vô tình tiết lộ sự tồn tại của SKU tenant khác; đây là lựa chọn domain/privacy. Một ứng dụng khác có thể dùng 404 cho SKU không tồn tại trong tenant và 409 cho số lượng thiếu nếu policy cho phép tiết lộ danh mục.

**Chỉ khi SQL chạy thành công mới có thể phân loại theo count=0.** SQL exception vì database down không được giả là SKU không tồn tại.

## 13. JUnit: HTTP 429/503, mất kết nối, timeout và schema sai

### 13.1. Downstream trả 429: API trả dependency busy, không phải client quota

~~~java
@Test
void downstream429MeansDependencyBusyNotClientRateLimit()
        throws Exception {
    scenario.set(QuoteScenario.RATE_LIMITED);

    MvcResult response = call(requestId, 2);

    assertEquals(503, response.getResponse().getStatus());
    assertEquals("DEPENDENCY_BUSY", errorCode(response));
    assertEquals(5, stock());
    assertEquals(0, reservations());
    assertEquals(1, quoteRequests.get());
    assertFalse(response.getResponse().getContentAsString()
        .contains("THROTTLED"));
}
~~~

Downstream đã **trả một HTTP response thật** có status 429 và Retry-After:3. Inventory API mapping thành 503 do đây là **shared internal dependency capacity**, không hề có bằng chứng tenant đã vượt quota của chính Inventory. Public body không phản chiếu raw downstream JSON.

Nếu ứng dụng chọn phát public Retry-After, handler cần **cấu hình riêng và giới hạn an toàn giá trị**; ví dụ advice hiện không phát header đó. Test không được tự assert nó đã có nếu code chưa triển khai.

### 13.2. Downstream HTTP 503: cùng nhóm overload/unavailable

~~~java
@Test
void downstream503ProducesBusyCodeWithoutDatabaseWrite()
        throws Exception {
    scenario.set(QuoteScenario.UNAVAILABLE);

    MvcResult response = call(requestId, 2);

    assertEquals(503, response.getResponse().getStatus());
    assertEquals("DEPENDENCY_BUSY", errorCode(response));
    assertEquals(5, stock());
    assertEquals(0, reservations());
    assertEquals(1, quoteRequests.get());
}
~~~

HTTP 503 từ downstream là một tín hiệu nó không thể phục vụ bình thường, **không chứng minh chính xác** nguyên nhân là CPU quá tải, maintenance hay upstream khác down. Metrics/health của Shipping Service mới phân biệt được.

### 13.3. Một 401 của downstream không phải 401 của client

~~~java
@Test
void downstreamServiceCredentialFailureIsNotClient401()
        throws Exception {
    scenario.set(QuoteScenario.DOWNSTREAM_UNAUTHORIZED);

    MvcResult response = call(requestId, 2);

    assertEquals(502, response.getResponse().getStatus());
    assertEquals("BAD_DEPENDENCY_RESPONSE", errorCode(response));
    assertEquals(5, stock());
    assertEquals(0, reservations());
    assertFalse(response.getResponse().getContentAsString()
        .contains("service credential expired"));
}
~~~

Trong thực tế nên có alert riêng **DOWNSTREAM_SERVICE_AUTH_FAILURE** cho vận hành, thay vì chỉ gộp tất cả vào Bad Gateway metrics; public body vẫn generic. Việc user logout hoặc refresh token không chữa được service-to-service credential lỗi.

### 13.4. HTTP 200 nhưng JSON sai không phải business success

~~~java
@Test
void malformedQuoteResponseIsProtocolFailureNotZeroPrice()
        throws Exception {
    scenario.set(QuoteScenario.MALFORMED_JSON);

    MvcResult response = call(requestId, 2);

    assertEquals(502, response.getResponse().getStatus());
    assertEquals("BAD_DEPENDENCY_RESPONSE", errorCode(response));
    assertEquals(5, stock());
    assertEquals(0, reservations());
}

@Test
void quoteWithInvalidAmountIsNotAValidBusinessQuote()
        throws Exception {
    scenario.set(QuoteScenario.INVALID_AMOUNT);

    MvcResult response = call(requestId, 2);

    assertEquals(502, response.getResponse().getStatus());
    assertEquals("BAD_DEPENDENCY_RESPONSE", errorCode(response));
    assertEquals(5, stock());
    assertEquals(0, reservations());
}
~~~

Một bộ test chỉ assert **status HTTP 200 từ Shipping Quote** sẽ bỏ sót **body hỏng hoặc âm**. Validation của boundary adapter ngăn lưu một quote vô nghĩa vào reservation.

### 13.5. Socket disconnect trước HTTP response

~~~java
@Test
void socketDisconnectIsTransportNotBusinessStockError()
        throws Exception {
    scenario.set(QuoteScenario.DISCONNECT);

    MvcResult response = call(requestId, 2);

    // Với SimpleClientHttpRequestFactory và SocketPolicy
    // của bộ test đã pin: disconnect không có HTTP status.
    assertEquals(503, response.getResponse().getStatus());
    assertEquals(
        "DEPENDENCY_UNREACHABLE", errorCode(response)
    );
    assertEquals(5, stock());
    assertEquals(0, reservations());
    assertTrue(quoteRequests.get() >= 1);
}
~~~

**Lưu ý tương thích:** Hành vi socket disconnect có thể được HTTP client tự retry ở tầng transport hoặc biểu hiện bằng IOException/EOF khác nhau theo JDK/OkHttp version. Test phải pin HTTP client + stub versions và xác minh một lần triển khai thật; nếu không pin, assert **503/504 là failure class hợp lệ theo contract** cùng DB invariant, rồi điều tra root exception thay vì sửa ứng dụng để ép một exception type cụ thể.

### 13.6. Read timeout không phải downstream trả 504

~~~java
@Test
void readTimeoutProducesTransportTimeoutCodeAndNoWrite()
        throws Exception {
    scenario.set(QuoteScenario.READ_TIMEOUT);

    MvcResult response = call(requestId, 2);

    assertEquals(504, response.getResponse().getStatus());
    assertEquals("DEPENDENCY_TIMEOUT", errorCode(response));
    assertEquals(5, stock());
    assertEquals(0, reservations());
    assertTrue(quoteRequests.get() >= 1);
}
~~~

**SocketPolicy.NO_RESPONSE** khiến server giữ kết nối mà không trả response. Spring RestClient read timeout trong ví dụ là 500 ms; test cần deadline tổng lớn hơn thời gian timeout đã cấu hình, nhưng không assert thời gian tuyệt đối nhỏ hơn vài ms trên shared CI.

Phân biệt với **Quote Service tự trả HTTP 504**: đó là một HTTP response được downstream/gateway trả về, còn test này là **caller bị timeout khi đợi response**. Public API có thể cùng trả 504 theo contract, nhưng log/metrics phải tách **UPSTREAM_HTTP_504** và **TRANSPORT_READ_TIMEOUT** để xử lý đúng nguyên nhân.

### 13.7. Những gì suite đã chứng minh

| Bằng chứng | Đã thực hiện? | Ghi chú |
|---|---|---|
| Spring MVC/controller/error advice thực | Có | MockMvc trong SpringBootTest |
| PostgreSQL schema, SQL, transaction thật | Có | PostgreSQLContainer |
| HTTP quote dependency qua TCP/HTTP thật | Có | MockWebServer chạy socket |
| Downstream 429/503 response handling | Có | Không dùng Mockito cho client |
| Socket disconnect/read timeout | Có trong client/stub đã pin | Chưa phải toàn mạng production |
| JWT cryptographic signature verification | **Chưa** | jwt() test postprocessor |
| Full ingress network/gateway TLS behavior | **Chưa** | MockMvc không mở ingress socket |
| Kafka events/consumer/idempotency | **Chưa** | Không có Kafka trong ví dụ |
| Local DB pool saturation | **Chưa** | Cần test chuyên biệt |
| Production rate limits/circuit breaker | **Chưa** | Chưa bật chúng trong application |

**Việc có nhiều loại 5xx được test không đồng nghĩa hệ thống tự phục hồi tốt.** Để chứng minh retry/circuit/bulkhead, phải triển khai chính sách và test các trạng thái dưới tải/faults có kiểm soát.

## 14. Concurrency và kết quả không chắc chắn sau commit

### 14.1. Hai requests khác key giành một đơn vị hàng

Để thấy business rejection không bị lẫn với database race, tạo fixture còn đúng một sản phẩm. Hai requests cùng tenant và SKU, **idempotency keys khác nhau**, bắt đầu gần đồng thời:

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

@Test
void competingCommandsCannotBothReserveTheLastUnit()
        throws Exception {
    jdbc.update(
        """
        UPDATE inventory_stock
        SET available = 1
        WHERE tenant_id = ? AND sku = ?
        """,
        tenant, sku
    );

    ExecutorService pool = Executors.newFixedThreadPool(2);
    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch start = new CountDownLatch(1);

    Callable<Boolean> first = () ->
        runCompetingCommand(ready, start, UUID.randomUUID());
    Callable<Boolean> second = () ->
        runCompetingCommand(ready, start, UUID.randomUUID());

    try {
        Future<Boolean> a = pool.submit(first);
        Future<Boolean> b = pool.submit(second);
        assertTrue(ready.await(5, TimeUnit.SECONDS));
        start.countDown();

        int successful = (a.get(10, TimeUnit.SECONDS) ? 1 : 0)
            + (b.get(10, TimeUnit.SECONDS) ? 1 : 0);

        assertEquals(1, successful);
        assertEquals(0, stock());
        assertEquals(1, reservations());
    } finally {
        start.countDown();
        pool.shutdownNow();
    }
}

private boolean runCompetingCommand(
        CountDownLatch ready,
        CountDownLatch start,
        UUID newRequestId) throws Exception {
    ready.countDown();
    if (!start.await(5, TimeUnit.SECONDS)) {
        throw new IllegalStateException("Start barrier timed out");
    }

    try {
        workflow.reserve(
            tenant, newRequestId,
            new ReserveRequest(sku, 1)
        );
        return true;
    } catch (StockUnavailableException expected) {
        return false;
    }
}
~~~

Trong test này, PostgreSQL điều phối **UPDATE ... WHERE available >= qty**. Một transaction cập nhật được stock; transaction còn lại được đánh giá lại điều kiện và trả 0, dẫn đến business rejection. **Không giả định mọi SQL isolation level hay mọi database engine có behavior giống PostgreSQL**, nhất là khi đổi thành SELECT-then-UPDATE hoặc cache.

**Giới hạn:** CountDownLatch chỉ làm hai tasks bắt đầu gần nhau, chưa ép chúng chồng lên nhau đúng tại lệnh SQL UPDATE. Nếu cần interleaving deterministically, dùng test hook/barrier ngay trước câu SQL có kiểm soát, và luôn timeout/finally để không treo CI.

### 14.2. Hai requests cùng idempotency key

~~~text
Request A: key=K, sku=S, quantity=2
Request B: key=K, sku=S, quantity=2

Cả A và B thấy DB chưa có reservation.
Cả hai đều có thể gọi quote GET.
A INSERT reservation K, UPDATE stock, COMMIT.
B ON CONFLICT DO NOTHING, đọc reservation của A.
→ Chỉ một transaction thay đổi stock.
~~~

Vì UNIQUE (tenant_id, request_id) nằm ở database, không cần dựa vào process-local synchronized block. Một local Java lock không bảo vệ khi deploy nhiều pods.

Nếu B cùng key nhưng quantity=3, nó đọc row của A và trả **409 IDEMPOTENCY_CONFLICT**. Nếu B không có quyền tenant, identity validation phải từ chối trước cả việc tra cứu receipt của A.

### 14.3. HTTP response bị mất sau commit

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Reservation API
    participant D as PostgreSQL
    C->>A: POST key=K
    A->>D: INSERT reservation + UPDATE stock
    D-->>A: COMMIT successful
    A--xC: Connection reset trước 201 response
    Note over C: Không biết reservation đã tạo chưa
    C->>A: Retry POST key=K, same payload
    A->>D: SELECT reservation by tenant+K
    D-->>A: Existing receipt
    A-->>C: 201 same reservationId
~~~

**Kết quả không chắc chắn** của client **không phải một business failure**; server có thể đã commit. Idempotency và endpoint tra trạng thái là cách giúp caller đạt quyết định an toàn.

Test ở mục 12.4 mô phỏng trạng thái **đã commit rồi replay khi dependency lỗi**, nhưng **chưa cắt một TCP response thật**. Nếu muốn chứng minh việc mất response trên socket, cần dựng server qua **RANDOM_PORT**, đặt proxy/fault hook sau DB commit và cố ý đóng kết nối; đó là integration test tầng transport ingress chuyên biệt.

### 14.4. Retry sau database commit timeout

Lệnh SQL commit cũng có thể gặp tình huống caller không nhận được kết quả xác nhận khi database connection bị ngắt. Không đơn giản suy luận **SQLException trong commit ⇒ transaction rollback chắc chắn**.

Với operation ID lưu bền:

1. Khi dependency DB trở lại, tra cứu record theo **tenant + idempotency key**.
2. Nếu tìm thấy record đúng payload → trả receipt.
3. Nếu chưa thấy, cân nhắc trạng thái transaction/cơ chế retry theo contract; nếu vẫn còn concurrent transaction in flight, race vẫn có thể xuất hiện.
4. Không tự sinh idempotency key mới mỗi lần retry một operation cũ.

Một hệ yêu cầu state **IN_PROGRESS / SUCCEEDED / FAILED** cho operations dài có thể cần bảng operation riêng; unique constraint của reservation đơn giản chỉ đủ cho luồng đồng bộ minh họa.

### 14.5. Không để lỗi timeout che khuất vấn đề stock

Nếu quote service timeout, API trả dependency timeout ngay trước transaction. Nó **không có đủ dữ kiện để kết luận stock**. Không được biến timeout đó thành **STOCK_NOT_AVAILABLE** chỉ vì sau đó một lần query DB vô tình trả số 0 từ cache stale hoặc vì code dùng default false cho cả ba loại.

**Business rejection chỉ được khẳng định khi business rule thực sự được đánh giá trên dữ liệu có thẩm quyền.**

## 15. Retry đúng ngữ cảnh, không tạo retry storm

### 15.1. Retry an toàn cần nhiều điều kiện cùng đúng

Trước khi retry, hỏi:

1. Operation có **read-only/idempotent** không? Nếu không, có idempotency key và cơ chế dedup thật không?
2. Lỗi có khả năng **transient** không? DNS misconfiguration/invalid certificate thường không tự hết trong vài trăm ms.
3. Còn **deadline/budget** cho cả workflow không?
4. Có tín hiệu **Retry-After/throttling** không?
5. Một tầng khác (gateway, client SDK, service mesh) đã retry rồi chưa?
6. Khi tăng attempts, có làm bão hòa dependency đang yếu không?

Nếu không đáp ứng, **fail fast** thường an toàn hơn retry tự động.

### 15.2. Ví dụ một retry budget hữu hạn

Giả sử public gateway cho mỗi request tối đa **1.000 ms**. Một thiết kế minh họa:

~~~text
In-process validation + DB idempotency lookup: ≤ 50 ms (target)
Quote attempt 1: timeout ≤ 250 ms
Backoff/jitter (nếu transient): khoảng 80–150 ms
Quote attempt 2: timeout ≤ 250 ms
DB business commit: ngân sách còn lại khoảng 150–300 ms
Response serialization/network: phần còn lại
~~~

Đây chỉ là phép chia ngân sách minh họa, không phải SLA mặc định hay bảo đảm thực tế từng bước đạt giới hạn. **Tổng các connect/read timeouts ở nhiều lần retry phải nằm trong deadline**, có cancellation và đo thời gian thực, tránh tính độc lập rồi cộng vượt quá gateway timeout.

### 15.3. Exponential backoff và full jitter

Với lần retry thứ n:

\[
\text{cap}(n)=\min(B_{\max},B_0\times2^n),\qquad
\text{delay}(n)\sim U(0,\text{cap}(n))
\]

Ví dụ **B0=100 ms**, **Bmax=2 s**. Full jitter làm clients không tự đồng bộ gửi lại. Nhưng backoff chỉ giúp khi **sự kiện đáng retry** và còn deadline; không dùng nó để tự retry **INVALID_QUANTITY** hoặc **IDEMPOTENCY_CONFLICT**.

### 15.4. Retry amplification qua nhiều tầng

~~~text
Client retry tối đa 3 lần
  × API gateway retry tối đa 3 lần
  × Reservation Service retry Quote 3 lần
  = có thể tới 27 downstream attempts cho một ý định ban đầu
~~~

Khi dependency quá tải, số attempts như vậy làm **retry storm**. Chọn retry owner có kiểm soát, truyền deadline/cancellation và giới hạn tổng attempts theo một **shared retry budget** nếu kiến trúc hỗ trợ.

### 15.5. Throttling 429 không phải lời mời retry ngay

Khi Quote Service trả 429 kèm Retry-After:

- Không lập tức thử lại một lần nữa trong cùng request chỉ để "test xem có hết bận".
- Không cho toàn bộ pods cùng đợi chính xác 3 giây rồi dồn về dependency.
- Không kéo quá deadline của HTTP caller.
- Nếu endpoint là read-only và client đã chấp nhận eventual retry, có thể trả 503 phù hợp để caller áp backoff.
- Đo repeated throttling và nâng capacity/giảm concurrency theo nguyên nhân, không chỉ tăng số attempts.

### 15.6. Idempotency giúp chống duplicate, không miễn phí capacity

Dù GET quote hoặc POST charge có idempotency, gửi 10 retries vẫn tốn network, CPU, connection pool và đôi khi write traffic ở dependency. Vì vậy **idempotency là điều kiện bảo vệ correctness**, không phải lý do để retry vô hạn.

## 16. Circuit breaker, bulkhead và rate limiter: ba cơ chế khác nhau

### 16.1. Circuit breaker không phải retry

**Circuit breaker** theo dõi lỗi gần đây và có thể chuyển trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure rate/slow calls vượt threshold
    OPEN --> HALF_OPEN: Wait interval kết thúc
    HALF_OPEN --> CLOSED: Probe calls đạt yêu cầu
    HALF_OPEN --> OPEN: Probe calls thất bại
~~~

- **CLOSED:** cho requests qua và ghi số liệu.
- **OPEN:** từ chối nhanh một số requests thay vì tiếp tục gây áp lực lên dependency; thường biểu diễn thành lỗi tạm thời của **chính API**.
- **HALF_OPEN:** cho phép một số probe requests có giới hạn để đánh giá phục hồi.

Circuit breaker **không tự phân biệt business error và transport error** nếu bạn cấu hình sai exception predicate. Ví dụ **STOCK_NOT_AVAILABLE** là business outcome của PostgreSQL, không nên tính như lỗi availability của Shipping Quote circuit.

### 16.2. Cấu hình minh họa Resilience4j

Nếu dùng Spring Boot với starter/Actuator/AOP của **Resilience4j** tương thích version đang chạy, có thể cấu hình:

~~~yaml
resilience4j:
  circuitbreaker:
    instances:
      shippingQuote:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 10
        minimumNumberOfCalls: 5
        failureRateThreshold: 50
        waitDurationInOpenState: 5s
        permittedNumberOfCallsInHalfOpenState: 2
  bulkhead:
    instances:
      shippingQuote:
        maxConcurrentCalls: 8
        maxWaitDuration: 0ms
~~~

**Lưu ý quan trọng:** Đoạn YAML chỉ là cấu hình **nếu Resilience4j được tích hợp thực sự**; nó **không** tự động bọc **ShippingQuoteClient** trong ví dụ chỉ vì có property. Cần áp dụng decorators/aspects hoặc wiring tương ứng, test exception translation (ví dụ **CallNotPermittedException**, **BulkheadFullException**) và bảo đảm circuit/bulkhead được đặt đúng vị trí ngoài retry theo policy.

Các ngưỡng 10 calls, 50%, 5 giây, 8 concurrent chỉ là minh họa. Để chọn thông số production phải xét traffic, latency distribution, partial outage và false trip.

### 16.3. Bulkhead giới hạn số cuộc gọi đồng thời

**Bulkhead** có thể dùng semaphore/connection pool/queue bounded để tránh 1 dependency chậm chiếm toàn bộ threads/connections của ứng dụng.

~~~text
Quote dependency chậm
  → tối đa 8 requests đang gọi Quote
  → request thứ 9: không có permit
  → fail fast DEPENDENCY_BUSY hoặc LOCAL_CAPACITY_EXHAUSTED
  → không mở thêm 50 kết nối gây sập service
~~~

Một bulkhead test cần:

1. Đặt HTTP mock server trả lời **chậm có điều khiển**.
2. Khởi chạy 8 requests và giữ chúng ở boundary sau khi acquire permits.
3. Gửi request thứ 9.
4. Assert request thứ 9 bị từ chối nhanh và **không đi tới downstream socket**.
5. Thả 8 requests, assert permits được release dù thành công hay exception.
6. Readback database để xác nhận những requests bị từ chối trước dependency không tạo reservations.

Không dùng Thread.sleep ngẫu nhiên để “chứng minh bulkhead đầy”; dùng barrier/test hooks/counters có deadlines và finally để không treo CI.

### 16.4. Rate limiter khác bulkhead

- **Rate limiter** kiểm soát **số requests trên đơn vị thời gian** (ví dụ 50 requests/giây).
- **Bulkhead** kiểm soát **số requests đang đồng thời chiếm tài nguyên** (ví dụ tối đa 8 HTTP calls đang chờ).
- **Circuit breaker** từ chối khi tỷ lệ failure/slow calls cho thấy dependency có vấn đề.
- **Retry** tạo thêm attempts trong những điều kiện được phép.
- **Timeout** đặt giới hạn chờ của một bước.

Một hệ có thể cần tất cả, nhưng mỗi cơ chế có mục đích và failure semantics khác nhau. Tăng rate limit không giải quyết connection pool cạn nếu downstream latency tăng từ 100 ms lên 10 giây.

### 16.5. Tính toán capacity bằng Little's Law

Gần đúng ở trạng thái ổn định:

\[
L = \lambda W
\]

với **L** là số công việc đang chờ/xử lý trung bình, **λ** là thông lượng requests/giây, **W** là thời gian trung bình mỗi request tính bằng giây. Ví dụ 100 requests/s và latency 0,5 s cần trung bình khoảng **50 concurrent operations** trong đoạn xử lý tương ứng.

Nếu latency tăng lên 5 s mà incoming rate vẫn 100/s, số operations cần đồng thời có thể lên khoảng 500, vượt pool 64 connections. Khi đó timeout/pool full là triệu chứng **saturation**, không phải chứng cứ user gửi input sai.

**Cần phân biệt hệ ổn định và quá tải:** Little's Law không tự cho một giá trị capacity tối ưu hoặc chứng minh overload đã xảy ra; dùng metrics thật và load tests có kiểm soát.

### 16.6. Fast-fail với trạng thái OPEN/FULL

Khi circuit OPEN hoặc bulkhead FULL, API có thể trả **503 DEPENDENCY_BUSY** theo contract. Nếu chính API áp quota riêng cho user, nó có thể trả **429 RATE_LIMITED**. Không giả rằng client đã vượt rate limit chỉ vì shared upstream circuit đang OPEN.

**Không dùng fallback trả shippingCents=0** khi Quote Service down trừ khi nghiệp vụ công khai cho phép free shipping và hệ thống chấp nhận tác động kinh tế đó. Fallback vô nghĩa có thể biến lỗi availability thành sai giá có hiệu lực lâu dài.

### 16.7. Test circuit breaker bằng trạng thái, không bằng may rủi

Một suite Resilience4j bổ sung có thể:

- Cấu hình sliding window nhỏ và minimumNumberOfCalls rõ cho test profile.
- Cho HTTP stub trả 503 đúng N lần.
- Assert circuit chuyển OPEN qua CircuitBreakerRegistry hoặc metrics.
- Gửi thêm request và assert Quote HTTP request count **không tăng**.
- Chuyển thời gian/probe có kiểm soát, tránh sleep dài; nếu library cho phép dùng clock/test scheduler, áp dụng đúng.
- Xác nhận breaker không tính business 409 hoặc input validation 400 thành dependency failure.
- Đảm bảo OPEN khi đang half-open không tạo reservation DB ngoài dự kiến.

Đây là suite **cần wired Resilience4j thật**, không thể tuyên bố đã đạt từ test base ở mục 11–13 khi application chưa bọc RestClient bằng breaker.

## 17. Dependency overload và local capacity exhaustion

### 17.1. Ba vị trí có thể xuất hiện cùng symptom 503

~~~text
Client
  → API Gateway (có thể rate-limit/shed-load trước app)
  → Reservation Service (có thể bulkhead/HTTP pool full)
  → Quote Service (có thể trả 429/503)
~~~

Một **503 public** có thể bắt đầu ở bất kỳ tầng nào. Nếu request **không xuất hiện trong application access log**, gateway/proxy có thể đã từ chối. Nếu application có exception pool acquisition trước send, Quote Service không hề nhận request. Nếu Quote Service thật trả 503, outbound metrics có HTTP status cụ thể.

### 17.2. Dấu hiệu xác định saturation

| Thành phần | Cần đo | Đặc điểm khi quá tải |
|---|---|---|
| Tomcat/Jetty server | Active threads, queue, accept/reject | Queue kéo dài, response latency tăng |
| WebClient/HTTP client | Active/idle/pending connections, pool acquire time | Acquire timeouts dù downstream chưa nhận request |
| HikariCP | Active, idle, pending, max, connection timeout | Pending threads tăng, connections luôn max |
| PostgreSQL | Active sessions, locks, wait events, max_connections | Lock waits/pool exhaustion, transaction latency |
| Quote Service | Requests/s, in-flight, CPU, backlog, 429/503 | Shed load rõ ràng |
| Kafka producer | Buffer usage, request latency, broker throttle | Future timeout/buffer exhaustion |
| Circuit breaker | OPEN/HALF_OPEN, failure/slow call rate | Nhiều requests bị fast-fail |
| Rate limiter | Rejected tokens/requests theo policy | Public/user quota hoặc shared protection |

Một **connect timeout** có thể xảy ra vì mạng hoặc remote đang quá tải đến mức không accept kịp. Đừng khẳng định quá tải nếu chưa có metrics capacity/correlation tương ứng.

### 17.3. HikariCP: local pool full khác PostgreSQL bị tắt

Ví dụ với pool max=2:

~~~text
JDBC connection A đang giữ một transaction dài
JDBC connection B đang giữ một transaction dài
Request C gọi DataSource.getConnection()
  → đợi connectionTimeout
  → connection unavailable to caller
PostgreSQL server vẫn sống và trả queries cho A/B
~~~

Ở đây lỗi thuộc **capacity tại caller/pool**, dù Spring có thể ném một exception cùng họ với connection unavailable. Khắc phục bằng **transaction scope ngắn, pool sizing, query/lock diagnostics và concurrency limit**, không mặc định restart PostgreSQL.

Trong test pool exhaustion, dùng **ApplicationContext/DataSource độc lập** có maxPoolSize và connectionTimeout nhỏ, chủ động giữ connections bằng barrier rồi gọi request thứ ba. Không cạn pool dùng chung cho những JUnit tests khác, vì sẽ gây flaky suite.

### 17.4. Database lock contention có thể biểu hiện như overload

Nếu transaction A giữ row lock và B chờ quá lâu:

- B có thể nhận PostgreSQL lock timeout/cancellation.
- Một client HTTP có thể thấy gateway 504 trước khi DB query hoàn tất.
- Nếu B retry ngay, nó tạo thêm lock waiters và làm B/C/D requests chậm hơn.

Nên đo **lock waits, slow queries, transaction duration, pool pending**. Thực hành integration test có thể tạo hai transactions độc lập và giữ khóa bằng latch/hook, không chỉ giảm timeout xuống 10 ms rồi hy vọng race xuất hiện.

### 17.5. Load shedding cần lựa chọn đường ưu tiên

Nếu Quote Service đang bão hòa, API có thể từ chối sớm một số requests để duy trì health. Nhưng cần cân nhắc:

- **Replay idempotent đã commit** có thể trả receipt từ DB mà không cần Quote; không nên bị một global circuit ngăn vô điều kiện.
- **Health/read-only operations** có thể cần resource budget riêng.
- Request đang sở hữu operation/transaction không được bị hủy tùy tiện nếu side effect đã xảy ra.
- Retry/background job có thể cần pool tách khỏi synchronous traffic.

Điều này liên quan trực tiếp tới thứ tự trong ReservationWorkflow: **kiểm tra idempotency record trước khi gọi dependency** giúp phục hồi tốt hơn lúc overload.

## 18. Khi dependency thực hiện mutation: timeout là bài toán consistency

### 18.1. Ví dụ Payment API có side effect

Giả sử sau khi reserve stock, hệ thống gọi:

~~~http
POST /payments/charge
Idempotency-Key: pay-ORD-501
Content-Type: application/json

{
  "orderId": "ORD-501",
  "amountCents": 199900,
  "currency": "VND"
}
~~~

Nếu payment API xử lý và commit thành công rồi HTTP response bị mất, caller thấy **transport read timeout**. Tuy nhiên:

~~~text
Payment provider: ĐÃ THU TIỀN
Reservation API: không nhận được response
Client: nhìn thấy 504, có thể retry
~~~

**Tuyệt đối không tự phân loại là PAYMENT_DECLINED**, vì không có một business rejection đáng tin. Nếu gọi POST charge lần nữa bằng payment ID mới, người dùng có nguy cơ bị thu hai lần.

### 18.2. So sánh ba trạng thái cần phân biệt

| Payment outcome | Điều biết chắc | Hành động an toàn |
|---|---|---|
| Provider trả business code **DECLINED** có contract hợp lệ | Phương thức thanh toán từ chối | Chuyển sang business failure, không tự retry như lỗi mạng |
| Provider trả **429/503** trước khi xử lý theo contract | Capacity/throttling | Backoff, queue retry theo idempotency/deadline |
| Provider không trả response sau khi request có thể đã đến | **UNKNOWN** | Tra cứu trạng thái bằng paymentId/idempotency key, không kết luận failed |

Những trạng thái này có thể cần được lưu trong bảng **payment_operations**:

~~~sql
CREATE TABLE payment_operations (
    payment_id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    order_id VARCHAR(120) NOT NULL,
    idempotency_key VARCHAR(160) NOT NULL,
    status VARCHAR(30) NOT NULL
        CHECK (status IN (
            'PENDING', 'CONFIRMED', 'DECLINED', 'UNKNOWN'
        )),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (tenant_id, idempotency_key)
);
~~~

Ví dụ schema chỉ minh họa workflow; production cần amount/currency, provider transaction ID, attempt counters, result and reconciliation/audit data. Mọi thứ phải tenant-scoped, không dùng caller-controlled paymentId để đọc operation tenant khác.

### 18.3. Lời gọi API khác hệ thống không tự nằm trong @Transactional

~~~java
@Transactional
void chargeAndSave() {
    paymentClient.charge(...);
    paymentRepository.markConfirmed(...);
}
~~~

Nếu DB rollback sau khi provider đã charge, transaction local **không hoàn tác tiền đã thu**. Kể cả Spring Kafka transaction hoặc JTA/XA không được cấu hình, không có distributed atomicity tự phát với payment gateway.

Một thiết kế robust có thể:

1. Commit **operation intent** cùng business state/outbox trong database.
2. Worker gửi payment request với **stable idempotency key**.
3. Nếu provider trả kết quả rõ, cập nhật CONFIRMED/DECLINED có transaction.
4. Nếu timeout, ghi UNKNOWN/retryable theo policy và **query payment status**.
5. Dùng saga/compensation khi cần hoàn trả hoặc hủy reservation.
6. Không để client retry tạo payment key mới cho cùng một operation cũ.

### 18.4. Fault injection cho ambiguous payment outcome

Một test tích hợp đáng giá:

~~~text
Given payment operation PENDING, key K
And test Payment Server nhận POST K và ghi "charged K" vào DB riêng
When server đóng socket sau commit nhưng trước response
Then Reservation/Payment Service KHÔNG đánh dấu DECLINED
And operation được ghi UNKNOWN hoặc trạng thái retryable tương đương
When reconcile query trạng thái K
Then provider trả CONFIRMED
And local DB chuyển CONFIRMED chính xác một lần
And không có charge thứ hai với key khác
~~~

Nếu chỉ mock PaymentClient ném SocketTimeoutException trước khi ghi dữ liệu, bạn không chứng minh đường **provider đã thực hiện tác động**. Test cần remote fake HTTP server có **state thật** và fault injection sau remote commit, hoặc sandbox payment provider hỗ trợ idempotency/status.

### 18.5. Kafka cũng có ambiguous outcome

~~~text
PostgreSQL business COMMIT + INSERT outbox eventId E
Outbox publisher gửi Kafka record E
Kafka đã append record E
Publisher mất ACK → timeout
Publisher retry E
Kafka có thể có hai copies E
Consumer dedup theo eventId
~~~

Đây không phải lý do đổi business result từ **RESERVED** thành **STOCK_NOT_AVAILABLE**. Outbox giữ ý định publish và consumer idempotent xử lý duplicate; nếu broker quá tải thì publisher có backlog/retry riêng.

**Producer ACK ≠ consumer processed.** Một outbox row PUBLISHED chỉ phản ánh broker acknowledgment theo cấu hình; nó không đồng nghĩa Order Service đã commit projection của mình.

### 18.6. Phân loại lỗi ở consumer cũng phải nhất quán

Khi Kafka consumer đọc một event:

- Payload schema version không được hỗ trợ: **protocol/contract error**, chuyển DLT/quarantine theo policy.
- Event hợp lệ nhưng business rule từ chối: **business rejection**, có thể phát compensation/rejection event.
- PostgreSQL connection unavailable: **dependency failure**, retry/backoff mà không commit offset sớm.
- Consumer quá tải/worker pool full: **capacity failure**, giảm parallelism/pause partitions phù hợp.
- Lỗi sau consumer DB commit trước Kafka offset commit: **redelivery khả thi**, inbox idempotency bảo vệ side effects.

Không tự commit offset rồi bỏ qua message vì “nó làm service lỗi”; cần policy retry/DLT/ordering cụ thể.

## 19. Bảo mật khi dịch lỗi và quyết định retry

### 19.1. Error handling không được thành kênh lộ thông tin

Một service thường có các dữ liệu nhạy cảm:

- Authorization Bearer JWT, refresh token, session cookies.
- Internal HTTP URLs, private IPs, DNS names, service credentials.
- JDBC URL/SQL statements chứa PII.
- Kafka topic/key có tenant/user IDs, event payload.
- Stack traces, trace baggage, request/response bodies.

Public Problem Details chỉ chứa **error code và detail an toàn**, không lộ nguyên nhân kỹ thuật. Trace ID là định danh theo dõi, không thay cho authentication/authorization.

### 19.2. Thứ tự validation, security và dependency call

Một request chưa đăng nhập không nên được phép tiêu hao Shipping Quote capacity hoặc trả thông tin tồn kho. Test:

~~~text
Given client không có JWT
When POST /v1/reservations
Then HTTP 401
And không có HTTP call đến Quote Service
And không có INSERT reservation hoặc UPDATE stock
~~~

Với JWT hợp lệ nhưng thiếu scope, kết quả nên là 403 theo policy và cũng **không có side effect**. Nếu JWT thiếu tenant claim, fail closed chứ không mặc định dùng tenant "public".

**Không bật circuit breaker trước authentication như một prefilter làm lộ health dependency theo người dùng** nếu đó không phải yêu cầu của public API.

### 19.3. Resource enumeration và business errors

Khi SKU thuộc tenant-B và request đến từ tenant-A, không được trả:

~~~json
{
  "code": "STOCK_NOT_AVAILABLE",
  "detail": "SKU exists and has 12 units in tenant-B"
}
~~~

SQL phải lọc theo **tenant_id**, và contract có thể trả một thông điệp generic cho SKU không tồn tại/không đủ hàng để tránh lộ resource ownership. Hãy test với **cùng SKU ở hai tenants** và counts khác nhau, không chỉ một tenant.

### 19.4. Retry-After và external error headers cũng là dữ liệu không tin cậy

Downstream headers/body không được phép quyết định public response một cách mù quáng:

- Không copy **Set-Cookie**, **Authorization**, **Location** từ dependency sang client.
- Không phản chiếu stack trace/HTML debug page của reverse proxy.
- Nếu parser Retry-After trả thời gian không hợp lệ, bỏ qua hoặc cap theo local policy.
- Nếu downstream gửi redirect, HTTP client policy phải biết **có được follow** tới host khác không; tránh lộ service-to-service credentials qua redirect.
- Client-controlled URL/hostname không được dùng trực tiếp làm dependency target nếu có nguy cơ SSRF.

**Mã lỗi công khai do API sở hữu**, không được giao quyền thiết kế API của mình cho một dependency trả body không đáng tin.

### 19.5. Không fallback sang dữ liệu cũ nếu nghiệp vụ không cho phép

Khi Shipping Quote down, có thể dùng cached quote nếu contract cho phép **TTL, currency, region, tenant và price validity**; không tự chọn cached giá bất kỳ từ tenant khác.

Khi Inventory DB down, không tự suy ra stock đủ dựa trên Redis cache cũ rồi commit reservation ngoài authoritative DB. Việc làm đó có thể tạo oversell, sai ledger hoặc bypass giới hạn.

Một fallback phải có **business semantics rõ**, test riêng tình huống stale data/tenant leak và khả năng phục hồi khi dependency trở lại.

## 20. Ma trận fault injection: kiểm thử đúng ranh giới phát sinh lỗi

### 20.1. Ma trận theo nơi gây lỗi và quan sát cần có

| Điểm tiêm lỗi | Kỹ thuật | HTTP/contract mong đợi | Business DB invariant | Mức bằng chứng |
|---|---|---|---|---|
| Input quantity=0 | Gửi request invalid qua MockMvc | 400 INVALID_QUANTITY | Stock/rows không đổi | MVC+service+PostgreSQL |
| Không đủ stock | PostgreSQL fixture available thấp | 409 STOCK_NOT_AVAILABLE | INSERT rollback, stock không âm | Real DB transaction |
| Idempotency key replay | Gửi lại same key/payload | Same receipt | Một reservation, một stock decrement | Real DB UNIQUE |
| Key replay khác payload | Gửi same key/different quantity | 409 IDEMPOTENCY_CONFLICT | Không mutation thứ hai | Real DB |
| Downstream trả 429 | MockWebServer HTTP 429 + Retry-After | 503 DEPENDENCY_BUSY | Không mutation | Real outbound HTTP |
| Downstream trả 503 | MockWebServer HTTP 503 | 503 DEPENDENCY_BUSY | Không mutation | Real outbound HTTP |
| Downstream trả 401 | MockWebServer HTTP 401 | 502 hoặc internal error contract | Không mutation; không client logout | Real outbound HTTP |
| Downstream malformed JSON | 200 + body invalid | 502 BAD_DEPENDENCY_RESPONSE | Không mutation | Real JSON decoder |
| Downstream amount âm | 200 + domain-invalid body | 502 BAD_DEPENDENCY_RESPONSE | Không mutation | Adapter validation |
| Connect refused | Endpoint closed/unreachable trong test độc lập | 503 DEPENDENCY_UNREACHABLE | Không mutation | Real TCP connect |
| Socket disconnect | MockWebServer DISCONNECT_AT_START | Transport failure theo client config | Không mutation | Real TCP close |
| Read timeout | NO_RESPONSE, read timeout hữu hạn | 504 DEPENDENCY_TIMEOUT | Không mutation | Real client read timeout |
| Public gateway timeout | Reverse proxy đóng sau deadline | 504 từ gateway có thể không vào app | Kiểm tra app/db có xử lý chưa | Full ingress topology |
| Local HTTP bulkhead full | Giữ permits bằng barrier | Fast-fail 503 theo policy | Không phát sinh dependency call mới | Decorator/limiter thật |
| Local JDBC pool full | Giữ connections ở pool nhỏ độc quyền | 503 DATABASE_UNAVAILABLE hoặc capacity code | Không biến thành stock=0 | DB pool test |
| DB row lock timeout | Hai transactions có lock barrier | Concurrency/dependency error theo policy | Không commit reservation sai | PostgreSQL contention |
| DB commit ACK mất | Fault proxy ngắt sau commit | Client unknown outcome | Retry same key ra receipt cũ | Dedicated DB fault topology |
| Payment ACK mất sau charge | Payment HTTP server commit rồi reset | Operation UNKNOWN/reconcile | Không double charge | Stateful remote fake |
| Kafka send ACK mất | Kafka producer/chaos test | Outbox intent vẫn retryable | EventId giữ nguyên, inbox dedup | PostgreSQL+Kafka+consumer |
| Circuit breaker OPEN | Resilience4j decorator thật | 503 fast-fail theo contract | Không gọi Quote/không DB write | Circuit state test |
| Auth thiếu/invalid | Spring Security filter | 401/403 | Không Quote call/DB mutation | Security+PostgreSQL |

Một test gọi **mock repository rồi tự ném IOException** chỉ chứng minh Java branch handling. Nó không chứng minh HTTP sockets, connection pool, PostgreSQL isolation hoặc Kafka ACK behavior. Chọn công cụ phù hợp câu hỏi cần trả lời.

### 20.2. Tiêm lỗi ở phía response khác lỗi trước gửi request

Ví dụ với Payment:

~~~mermaid
sequenceDiagram
    participant A as API
    participant P as Payment fake server
    participant D as Payment fake DB
    A->>P: POST charge K
    P->>D: INSERT charge K, COMMIT
    D-->>P: Success
    P-xA: Close connection before HTTP response
    Note over A: Không biết outcome
    A->>P: GET /payments/by-key/K
    P-->>A: CONFIRMED
~~~

Nếu mock ném exception **trước** remote fake server commit, nó không mô phỏng được **unknown outcome**. Trong integration test độ trung thực cao, đặt fault hook **sau remote commit nhưng trước response**, dùng một fake DB/state container độc lập.

### 20.3. Toxiproxy có ích nhưng phải dùng đúng vị trí

**Toxiproxy** hoặc network fault proxy có thể mô phỏng latency, connection reset, bandwidth throttling, timeout tại một **specific hop**:

~~~text
Reservation API
    → proxy endpoint
        → Shipping Quote HTTP server
~~~

Muốn thử timeout trên đường **upstream quote**, trỏ RestClient đến proxy, không phải trực tiếp server. Muốn thử gateway timeout khi client gửi Reservation API, đặt proxy ở **ingress**. Hai test không thay thế nhau vì response status và khả năng commit khác nhau.

Đừng tắt network của cả Docker network/test runner nếu các JUnit classes khác đang dùng PostgreSQL/Kafka; test fault injection nên độc lập resource ownership, cleanup toxics ở finally và báo rõ timeout.

### 20.4. Test negative asynchronous cần bằng chứng tiến độ

Một HTTP/Kafka workflow async không phát event trong 300 ms **chưa chứng minh sẽ không bao giờ phát**. Khi cần assert **không có side effect**, tốt hơn:

1. Tắt scheduler/consumer auto-start theo test profile.
2. Trigger chính xác một lần worker trong test.
3. Đợi worker báo đã xử lý hết queue/transaction state phù hợp.
4. Kiểm tra DB/outbox/broker đúng commandId/eventId, không lấy “không thấy record” sau một sleep nhỏ.

Nếu dùng CDC/Kafka không thể điều khiển một bước, cần connector progress/offset watermark hoặc cách chứng minh đã quét qua mốc dữ liệu cần quan sát. Tránh suy ra không có message từ một polling window ngắn.

### 20.5. Đảm bảo fixtures không gây false positives

- Mỗi test sinh **tenant, SKU và requestId riêng**.
- Seed stock trong PostgreSQL bằng transaction đã commit trước khi gọi API.
- Cleanup reservations trước stock vì foreign key.
- Không TRUNCATE cả database khi test classes chạy song song.
- Mỗi MockWebServer scenario được reset trước method; không chạy những methods dùng scenario static cùng lúc.
- Test kết quả async nên dùng deadline hữu hạn và đọc state sau khi worker hoàn tất.
- Khi thử network fault, bắt buộc release sockets/threads/proxies ở finally.

## 21. Observability: phân biệt dấu hiệu quá tải với lỗi mạng

### 21.1. Metrics theo failure kind

| Metric | Ý nghĩa | Chẩn đoán |
|---|---|---|
| **http_server_requests_seconds{status,route}** | Latency/status API | 409 tăng hay 503 tăng? |
| **business_rejections_total{code}** | Business rules từ chối | Không tính vào dependency error rate |
| **outbound_http_calls_total{dependency,result}** | 2xx/429/503/timeout/reset | Tách status vs no-response |
| **outbound_http_duration_seconds{dependency}** | Độ trễ Quote HTTP | Phát hiện slow calls trước timeout |
| **dependency_retry_attempts_total** | Retry amplification | Tăng bất thường khi lỗi |
| **circuit_breaker_state{dependency}** | CLOSED/OPEN/HALF_OPEN | OPEN kéo dài có hợp lý? |
| **bulkhead_available_permits** | Còn bao nhiêu slots | Full trước khi downstream request |
| **hikaricp_connections_active/pending** | JDBC connection pool saturation | Pending tăng khi active=max |
| **database_lock_wait_seconds** | Chờ khóa/transaction | Phân biệt slow query và pool |
| **idempotency_replays_total** | Client retry sau commit | Không được gắn là duplicate charge |
| **kafka_producer_error_total{cause}** | Broker send failure | ACK unknown, throttling |
| **consumer_inbox_duplicates_total** | Duplicate events bị bỏ qua | Retry/rebalance/circuit scenarios |

Tránh dùng **requestId, raw tenantId, exact URL, exception message** làm label metrics: cardinality bùng nổ và có thể làm lộ dữ liệu. Lưu trace IDs trong log/traces kiểm soát quyền, không phải Prometheus labels.

### 21.2. Không chỉ xem tỷ lệ HTTP 5xx

Một service có thể có 0% 5xx nhưng 30% requests trả 409 STOCK_NOT_AVAILABLE vì stock thật hết; đây là nghiệp vụ cần tối ưu inventory, không phải dịch vụ mạng hỏng.

Ngược lại, một proxy có thể trả 504 dù application **đã commit xong** và chỉ gặp vấn đề trả response. Đánh giá hệ thống cần kết hợp:

- Business outcomes.
- API/gateway errors.
- Dependency status và transport metrics.
- Database committed state.
- Idempotency/replay metrics.
- Retry/backoff/circuit metrics.

### 21.3. Structured logging và correlation

Ví dụ logs nội bộ:

~~~text
traceId=ab23ef
operation=reserve
tenantClass=small-business
requestKeyHash=<redacted-fingerprint>
failureKind=TRANSPORT_TIMEOUT
dependency=shipping-quote
attempt=1
elapsedMs=501
dbMutated=false
publicCode=DEPENDENCY_TIMEOUT
~~~

Không log **Authorization**, payment card, raw personal data, SQL params nhạy cảm hoặc entire quote response. Nếu cần điều tra request cụ thể, dùng correlation ID trong trace storage có ACL và retention phù hợp.

### 21.4. Alert theo điều kiện hành động được

Một runbook alert tốt phân biệt:

- **Business rejections tăng**: inventory/price/product policy có thể thay đổi.
- **429 downstream tăng**: capacity/quota/rate-limiter của Quote Service.
- **503 downstream tăng**: dependency outage/maintenance/overload.
- **Transport failures tăng**: DNS/TCP/TLS/network, endpoint config.
- **Hikari pending connections tăng**: transaction scope/pool/slow DB.
- **Circuit OPEN kéo dài**: dependency chưa hồi phục hoặc probe config sai.
- **Idempotency replays tăng sau 504**: có thể ingress/gateway response problems.
- **Consumer lag tăng**: Kafka/dependency downstream cần backpressure.

Thông báo “HTTP 5xx vượt 2%” chưa chỉ ra phải xử lý cái gì; kết hợp per-dependency/failure-kind metrics giúp xác định hướng khắc phục chính xác hơn.

### 21.5. Trace một incident

**Triệu chứng:** Người dùng thấy 503 khi đặt giữ hàng, nhưng Reservation Service logs hầu như không có exceptions.

Thứ tự điều tra:

1. Kiểm tra gateway access logs: 503 do gateway tự trả hay có upstream response?
2. Nếu đến service, đối chiếu trace ID và requestId.
3. Kiểm tra downstream Quote call có status **429/503** hay **timeout**.
4. Kiểm tra Quote Service request count, latency, CPU/pool/queue và quota.
5. Nếu không có outbound call, kiểm tra circuit OPEN/bulkhead FULL/local HTTP pool.
6. Kiểm tra Hikari metrics để loại trừ database pool exhaustion.
7. Đối chiếu reservation row/stock để biết request đã commit hay chưa.
8. Với timeout sau commit, yêu cầu client retry cùng Idempotency-Key thay vì tạo operation mới.
9. Giảm retry storms, cân nhắc shed load/backoff và sửa root cause.
10. Viết lại integration test với fault window đã tìm thấy, không chỉ thay expected HTTP status.

Không kết luận “lỗi nghiệp vụ” chỉ vì trong một log có chữ **Conflict**, hoặc “dependency quá tải” chỉ vì có 503. Dữ kiện transaction/transport/capacity mới là bằng chứng.

## 22. Chiến lược CI và phạm vi bằng chứng của từng suite

### 22.1. Không phải mọi test đều cần toàn bộ hạ tầng

| Suite | Thành phần chạy thật | Kiểm chứng | Không chứng minh |
|---|---|---|---|
| **Unit/domain** | JUnit, business code | Quantity validation, error code policy, fingerprint | SQL transaction, HTTP socket |
| **Spring MVC slice** | @WebMvcTest, MockMvc, test security | Routing, binding, Problem Details | JWT crypto, PostgreSQL, Quote HTTP |
| **PostgreSQL integration** | @SpringBootTest + PostgreSQLContainer | Conditional UPDATE, UNIQUE, commit/rollback, concurrency | Downstream networking |
| **HTTP dependency integration** | RestClient + MockWebServer TCP | 2xx/429/503, disconnect, timeout, bad JSON | Gateway/TLS/proxy topology thật |
| **Combined API integration** | MockMvc + real service + PostgreSQL + HTTP peer | Status/code + dependency call + database state | Ingress TCP, JWT crypto nếu dùng jwt() |
| **Security integration** | Signed JWT + real JwtDecoder + filter chain | Issuer/audience/signature/scope | DB/HTTP nếu mock các tầng đó |
| **Resilience integration** | Circuit/Retry/Bulkhead/RateLimiter thật | OPEN/FULL/retry budget, capacity behavior | Production throughput SLA |
| **Chaos/proxy integration** | Toxiproxy/gateway/DB+network faults | Connect/read/write/restart failure windows | Mọi network failure có thể xảy ra |
| **Kafka/outbox integration** | PostgreSQL + Kafka/Testcontainers | Intent, producer ACK, replay/idempotency | Mọi broker failover trừ khi test đúng |
| **Performance** | Load/metrics/topology đại diện | Latency percentiles, saturation thresholds | Chính xác mọi production workload |

Một test chỉ có Mockito mock cho RestClient vẫn có giá trị ở **unit level**, nhưng không phải bằng chứng đã kiểm tra HTTP timeout thật. Một test chỉ dùng MockMvc không chứng minh response bị ngắt ở TCP ingress.

### 22.2. Cấu trúc project gợi ý

~~~text
src/test/java/
  ReservationDomainTest.java
  ErrorContractWebSliceTest.java
  RetryPolicyUnitTest.java

src/integrationTest/java/
  ReservationFailureClassificationIT.java
  ReservationConcurrencyIT.java
  ShippingCircuitBreakerIT.java
  PaymentUnknownOutcomeIT.java
  DatabasePoolSaturationIT.java
  KafkaOutboxRecoveryIT.java

src/main/resources/db/migration/
  V1__inventory_and_reservations.sql
~~~

Đây chỉ là **cấu trúc gợi ý cho bài học**, không phải yêu cầu worker tạo thêm file. **Gradle** chỉ chạy source set/task integrationTest khi project đã cấu hình JVM Test Suite/source set/task phù hợp. Lệnh CI tham khảo:

~~~bash
./gradlew test integrationTest
~~~

Không mặc định task **integrationTest** có sẵn trong mọi build. Nếu dự án dùng Maven Failsafe hoặc một cách tổ chức khác, cấu hình CI đúng công cụ đó. Không bật **ignoreFailures** để cho qua các bài test liên quan side effects.

### 22.3. Docker/Testcontainers và HTTP stub lifecycle

Với PostgreSQL Testcontainers:

- Runner cần Docker hoặc container runtime tương thích, đủ CPU/RAM/disk.
- Pin PostgreSQL image version được dự án hỗ trợ.
- Dùng **@DynamicPropertySource** cung cấp JDBC URL/user/password động.
- Chạy Flyway/Liquibase migration thật, không chỉ mock repository.
- Không dùng database production hay credentials thật.
- Test dữ liệu dùng tenant/requestId/SKU riêng, cleanup chính các rows đã tạo.

Với MockWebServer:

- Port được cấp động, không hardcode 8081 hoặc 9000.
- HTTP server đã start trước khi Spring bean đọc base URL.
- Test cần reset scenario, request counters; không chạy parallel nếu dùng shared Dispatcher state.
- Đóng server khi suite hoàn tất; nếu Spring TestContext cache giữ bean trỏ vào socket đã stop, điều phối context lifecycle đúng cách.
- Không chuyển mọi test thành “HTTP 200 stub luôn trả dữ liệu tĩnh”, vì sẽ không bắt được lỗi phân loại.

### 22.4. Tránh flakiness do thời gian và race

Các nguyên tắc:

- **Network read timeout** được cấu hình trong RestClient, test có deadline hữu hạn lớn hơn timeout đó.
- Không assert chính xác **elapsedMs = 500** khi CI runner bị chia CPU.
- Với retry/circuit, dùng test clock, state signal hoặc barrier phù hợp thay vì Thread.sleep cố định.
- Với hai requests tranh stock, kiểm tra **DB final invariant**, không assert task A luôn thắng task B.
- Với conditional DB failures, tiêm lỗi tại transaction boundary có kiểm soát.
- Với async Kafka/outbox, đợi progress/offset signal hoặc DB state chứ không suy ra không có event sau 100 ms.
- Khi test timeout, finally phải giải phóng threads, sockets, permits và không cleanup fixture trong khi worker vẫn có thể commit.

### 22.5. Spring TestContext cache không thay cho data isolation

**ApplicationContext caching** giúp integration suite chạy nhanh hơn, nhưng có thể giữ:

- HTTP RestClient base URL trỏ vào MockWebServer đã dừng.
- Hikari DataSource trỏ tới PostgreSQLContainer class khác đã stop.
- Circuit breaker state **OPEN** từ test trước.
- Rate limiter tokens/metrics/clock thay đổi từ test trước.
- Shared mock Dispatcher mode chưa reset.

Giải pháp cần đồng bộ lifecycle hoặc reset state của **test-owned beans**. **@DirtiesContext** chỉ evict context, không xóa PostgreSQL rows, Kafka messages, fake payment charges hay quay lại trạng thái circuit/capacity ngoài context.

### 22.6. Release gate cho một thay đổi error mapping

Nếu team đổi rule “Quote HTTP 429 → public 503” hoặc thay retry policy:

1. Chạy unit tests cho error classifier và code mapping.
2. Chạy HTTP integration test xác nhận upstream 429/503 thật, public status/code/headers đúng.
3. Chạy PostgreSQL readback test xác nhận không side effect ở đường dependency failure.
4. Chạy business 409 test để bảo đảm thiếu stock không bị biến thành 503.
5. Chạy idempotency test khi client retry sau success, không gọi dependency mới.
6. Chạy bulkhead/circuit/retry suite nếu cấu hình resilience thay đổi.
7. Kiểm tra gateway/ingress topology nếu 502/503/504 do proxy hoặc timeout settings có thay đổi.
8. Đánh giá metrics/alerts và customer-facing contract; không đột ngột chuyển toàn bộ 409 thành 500.
9. Không đưa credential/payload nhạy cảm vào JUnit report khi test failed.

### 22.7. Phạm vi của một kết luận PASS

Một test PASS cho **Downstream 429 → 503 + DB unchanged** không chứng minh:

- Đã đo được production overload capacity.
- Mọi Retry-After headers được parse đúng.
- Circuit breaker đã mở/đóng đúng.
- Payment retries không thu tiền trùng.
- Kafka producer/consumer giữ exactly-once.
- Ingress TCP connection reset được xử lý đúng.

Kết luận kiểm thử phải chỉ rõ **thành phần thật được chạy**, ranh giới nào được quan sát và những failure windows chưa được bao phủ. Đó là giá trị cốt lõi của integration testing trong module này.

## 23. Bài tập thực hành

### Bài tập A — Phân loại 12 tình huống

Với Reservation API ở mục 7, hãy lập bảng **business / transport / overload / internal bug / unknown outcome**, HTTP status, stable code và retryability cho:

1. Quantity âm.
2. Không đủ stock.
3. Cùng Idempotency-Key nhưng SKU khác.
4. Quote Service 429.
5. Quote Service 503.
6. Quote Service 401 vì service credential hết hạn.
7. Socket connect refused.
8. Read timeout sau khi gửi Quote GET.
9. Quote HTTP 200 nhưng JSON thiếu shippingCents.
10. HikariCP không cấp được connection.
11. Deadlock khi UPDATE stock.
12. PostgreSQL COMMIT thành công nhưng response tới client bị mất.

**Tiêu chí đạt:** Không gom 429, 503 và IOException thành một “business error”, đồng thời chỉ ra kết quả nào **không chắc chắn** sau timeout.

### Bài tập B — Kiểm thử không đủ stock

Given PostgreSQL có **tenant-A / SKU-1 / available=1**. When gửi reserve quantity=2 và Quote HTTP 200 hợp lệ.

Hãy viết:

~~~gherkin
Given inventory_stock available = 1
And Shipping Quote trả HTTP 200
When POST reservation quantity = 2
Then HTTP 409 STOCK_NOT_AVAILABLE
And stock available vẫn là 1
And không có reservation row mới
And Quote HTTP được gọi một lần
~~~

Vì sao assert mỗi HTTP 409 là chưa đủ? Nếu SQL insert reservation nằm ngoài transaction, trạng thái nào có thể bị sai?

### Bài tập C — Downstream HTTP 429 không phải client quota

Shipping Quote trả:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 4
Content-Type: application/json

{"code":"SHIPPING_QUOTA_EXCEEDED"}
~~~

Hãy:

1. Chọn public HTTP status/error code cho Reservation API.
2. Phân biệt throttling theo **shared service account** với quota chính người dùng.
3. Đề xuất backoff, jitter và total deadline.
4. Viết MockWebServer test kiểm tra public status/body và DB unchanged.
5. Kiểm tra không phản chiếu raw downstream error details, host hoặc credentials.
6. Nêu khi nào public Retry-After có thể được thêm an toàn.

### Bài tập D — Read timeout với GET và POST

Hai đường gọi:

~~~text
GET /internal/quotes?sku=SKU-1
POST /payments/charge {"paymentId":"P-1", "amountCents":120000}
~~~

Cả hai bị SocketTimeoutException trong lúc chờ response.

Hãy mô tả:

- Vì sao GET quote có thể retry với deadline dễ hơn POST charge?
- Làm sao biết payment provider đã thu tiền?
- Idempotency key nào phải giữ nguyên?
- Trạng thái UNKNOWN có nên được lưu không?
- Viết fault injection test remote fake server **commit charge trước rồi reset socket**.
- Vì sao một mock throw exception ở đầu method không đủ chứng minh unknown outcome?

### Bài tập E — Business error không được tính thành circuit failure

Một circuit breaker theo dõi Shipping Quote. Client request quantity=0 hoặc stock=0.

Thiết kế test:

1. Với quantity=0, không có Quote call, circuit metrics không tăng.
2. Với stock=0, Quote có thể đã trả thành công, circuit ghi **success của dependency**; business 409 không phải Quote failure.
3. Với Quote HTTP 503, circuit failure count tăng theo predicate.
4. Sau đủ failed calls, circuit OPEN và không gửi Quote network call mới.
5. Replay một reservation đã commit vẫn trả receipt nếu workflow cho phép, không bị circuit cản.

### Bài tập F — Bulkhead và pool starvation

Một Quote client có maxConcurrentCalls=4 và mock HTTP server giữ bốn requests chưa trả response.

Hãy dùng barrier/latch:

- Cho bốn calls chiếm permits.
- Gửi call thứ năm.
- Assert bị fast-fail với code phù hợp, không tăng HTTP server request count.
- Thả bốn calls, assert permits được giải phóng.
- Assert những calls bị từ chối không tạo DB side effects.
- Thử callback bị exception, vẫn phải release permits.

Vì sao **Thread.sleep(100)** không tạo bằng chứng concurrency chắc chắn?

### Bài tập G — Database connection pool cạn

Cấu hình một HikariCP test-only pool có tối đa hai connections; hai connections đang bận, request thứ ba cần DB.

Hãy:

1. Tiêm pool exhaustion mà không làm treo các integration tests khác.
2. Phân biệt local pool full với PostgreSQL server chết.
3. Kiểm tra public response không phải **STOCK_NOT_AVAILABLE**.
4. Giám sát active/pending/max/connectionTimeout.
5. Giải thích tại sao tăng pool size vô hạn không xử lý DB lock waits/slow transactions.

### Bài tập H — Idempotency trong một lần retry sau commit

Given client gửi POST reservation key=K, server đã commit nhưng HTTP 201 bị mất.

Hãy thiết kế một test có ingress socket fault:

~~~text
First attempt: PostgreSQL có reservation K, client thấy reset
Second attempt: cùng key K và cùng payload
Expected: same reservationId, một lần decrement stock
Expected: không gọi Quote mới nếu DB đã có receipt
~~~

Nếu cùng K nhưng payload khác, code/status gì phải trả? Vì sao không tạo key mới khi retry lại một operation cũ?

### Bài tập I — Lỗi API trả 500 kèm SQL và JWT

Một developer ghi:

~~~json
{
  "error": "500",
  "detail": "SELECT * FROM users WHERE email='...' failed at jdbc:postgresql://db.internal:5432/app",
  "authorization": "Bearer eyJ...",
  "stackTrace": "org.postgresql.util.PSQLException..."
}
~~~

Hãy:

- Liệt kê các dữ liệu nhạy cảm.
- Đề xuất Problem Details an toàn và stable code thích hợp với nguyên nhân.
- Viết integration assertion không thấy marker **jdbc:**, **Bearer**, **stackTrace**, private host trong response.
- Đặt correlation ID và server-side telemetry đã redacted.
- Giải thích vì sao không được đổi mọi lỗi DB thành 409 business.

### Bài tập J — Retry storm

Client retry tối đa 3 lần, gateway 3 lần, Reservation Service 3 lần. Ban đầu một user tạo một request.

1. Tính số Quote attempts tối đa nếu mỗi tầng nhân attempts với tầng sau.
2. Đề xuất một retry owner/budget có khả năng kiểm soát.
3. Chọn exponential backoff với full jitter, max attempts và total deadline.
4. Nêu tác động lên dependency đã quá tải.
5. Thiết kế metrics bắt retry amplification và alert.
6. Thử khi Quote trả 429 và khi Quote trả business 422 có code hợp lệ.

### Bài tập K — Kafka không nhận producer ACK

Inventory đã commit reservation và outbox eventId E. Publisher gửi E, broker có thể đã append nhưng producer timeout.

Hãy:

- Phân loại đây là **transport/unknown publish outcome**.
- Giữ eventId E qua retries.
- Xác định consumer inbox/dedup key.
- Kiểm tra eventual processing bằng Kafka Testcontainers và PostgreSQL consumer DB thật.
- Giải thích vì sao không tự trả “OUT_OF_STOCK” hoặc “CANCELLED” cho request ban đầu.

### Bài tập L — Release gate khi đổi mã lỗi

Team muốn đổi public mapping từ **Quote 429 → HTTP 429** thay vì 503.

Hãy đánh giá:

- Quota đó thuộc user hay shared internal service?
- Client SDK có retry 429 khác 503 không?
- Header Retry-After có an toàn và phù hợp không?
- Test contract nào phải thay đổi?
- Có gây retry storm hoặc login/logout behavior sai không?
- Metrics/alert/dashboard nào cần phân biệt lại?
- Có cần version hóa public API contract và thông báo client teams không?

**Tiêu chí đạt:** Quyết định dựa trên semantics của quota và hành vi client, không chỉ giữ nguyên mã số upstream.

## 24. Checklist review lỗi nghiệp vụ, transport và dependency quá tải

### 24.1. Phân loại và hợp đồng API

- [ ] **Business rejection** chỉ được báo khi rule đã đánh giá được từ dữ liệu đáng tin, không dựa trên timeout/default value.
- [ ] Input validation, authorization, business conflict và dependency failure có **stable error codes** riêng.
- [ ] Downstream HTTP status **không được phản chiếu mù quáng**; 401 service-to-service không biến thành 401 của end-user.
- [ ] Downstream 429 được phân biệt giữa **user quota** và **shared dependency throttling**.
- [ ] HTTP 502/503/504 được map theo vai trò gateway/contract rõ, không dùng thay nhau tùy tiện.
- [ ] Lỗi mạng được phân loại theo DNS/connect/TLS/write/read/response decode khi cần chẩn đoán.
- [ ] Timeout sau khi gửi mutation được coi có thể là **unknown outcome**, không tự đổi thành business declined.
- [ ] Business errors 400/409/422 có policy nhất quán và không được retry vô hạn với same input.
- [ ] Unexpected programming/config errors không bị biến thành STOCK_NOT_AVAILABLE hoặc QUOTE_REJECTED.
- [ ] Public errors dùng **Problem Details** và extensions code/tracing đã được định nghĩa.
- [ ] Không trả raw exception message/stack trace/SQL/JDBC URL/JWT/downstream credentials cho client.
- [ ] Headers như Retry-After chỉ được phát khi có ý nghĩa, được parse/giới hạn an toàn nếu nhận từ dependency.
- [ ] Authentication 401 và authorization 403/404 được xử lý tại đúng SecurityFilterChain/MVC boundary.
- [ ] Khi request bị từ chối, không có database writes hay downstream side effects ngoài contract.

### 24.2. Transaction và idempotency

- [ ] **PostgreSQL business transaction** không mở trong lúc HTTP dependency call dài/khó đoán.
- [ ] SQL conditional UPDATE bảo vệ inventory invariant khi concurrent requests.
- [ ] INSERT reservation và UPDATE stock commit/rollback cùng local DB transaction.
- [ ] Cùng tenant + idempotency key tạo tối đa một business operation theo UNIQUE constraint.
- [ ] Replay cùng key/payload sau commit trả receipt cũ, không trừ stock lần nữa.
- [ ] Replay cùng key nhưng khác fingerprint trả conflict, không ghi đè operation cũ.
- [ ] Replay sau success không cần gọi dependency đang down nếu đã có persisted result.
- [ ] Client retry không cấp key mới cho cùng một operation đang có unknown outcome.
- [ ] Database commit error/HTTP response loss được phân biệt với rollback chắc chắn.
- [ ] Với Payment/remote mutation, dùng stable idempotency/status lookup/saga/outbox tùy nghiệp vụ.
- [ ] Với Kafka, eventId ổn định qua publish retries, consumer inbox/dedup có transaction phù hợp.
- [ ] Không tuyên bố @Transactional JDBC bảo vệ HTTP/Redis/Kafka/payment như một distributed ACID transaction.

### 24.3. Retry, timeout và overload

- [ ] Retry chỉ được dùng cho operation có semantics an toàn/idempotent và failure có thể transient.
- [ ] Có **max attempts**, total deadline, exponential backoff/jitter và retry budget rõ ràng.
- [ ] Không tạo retry amplification ở client/gateway/service mesh/application cùng lúc mà không kiểm soát.
- [ ] Downstream 429/503 không bị retry ngay đồng loạt gây thundering herd.
- [ ] Circuit breaker chỉ ghi những failures phù hợp dependency scope; business rejection không làm circuit trip.
- [ ] OPEN/HALF_OPEN paths có fast-fail/probe policy và không tạo side effects bất ngờ.
- [ ] Bulkhead có giới hạn concurrency, timeout acquire và release permit trong finally.
- [ ] Rate limiter, bulkhead, circuit breaker và retry được hiểu là **các cơ chế khác nhau**.
- [ ] Local Hikari/HTTP connection pool full không bị đoán là remote server chết nếu chưa có metrics.
- [ ] Số concurrent calls, queue depth và latency được đo; capacity được điều chỉnh theo workload thật.
- [ ] Fallback cached data/zero-value chỉ được dùng nếu business contract cho phép và đảm bảo tenant isolation.
- [ ] Timeout per-attempt không bị nhầm với deadline toàn workflow.

### 24.4. Integration tests và fault injection

- [ ] Có JUnit test cho input invalid/business rejection và assert HTTP code **cùng DB state**.
- [ ] Có test POST thành công, readback PostgreSQL và verify quote HTTP call.
- [ ] Có test downstream HTTP 429 và 503 từ **server HTTP qua socket thật**.
- [ ] Có test disconnect/read timeout không có HTTP response hợp lệ.
- [ ] Có test HTTP 200 nhưng JSON malformed hoặc data validation fail.
- [ ] Có test downstream service-to-service 401 không bắt client logout.
- [ ] Có test 409 STOCK_NOT_AVAILABLE và transaction rollback reservation INSERT.
- [ ] Có test idempotent replay thành công khi Quote Service sau đó bận.
- [ ] Có test concurrent requests với different keys và last-stock invariant.
- [ ] Có test unknown outcome sau commit ở ingress/payment nếu workflow thật có side effect tương ứng.
- [ ] Có circuit/bulkhead/rate-limit tests khi chính sách đó đã được wire vào ứng dụng.
- [ ] Có test pool exhaustion/lock contention ở DataSource/test topology độc quyền khi liên quan.
- [ ] MockMvc được nhận diện là mock ingress, không coi nó là test TCP client disconnect thật.
- [ ] Spring TestContext cache không giữ URL/connection đến MockWebServer/PostgreSQL container đã dừng.
- [ ] Fixture có tenant/requestId riêng, cleanup theo foreign-key order; không TRUNCATE dữ liệu test khác.
- [ ] Test async/concurrency dùng barrier/progress signal và timeout hữu hạn; không chỉ Thread.sleep ngẫu nhiên.
- [ ] Có JUnit reports/structured logs redacted, không để lộ credential/raw payload.
- [ ] CI chạy đúng Gradle/Maven test suites, container runtime và pinned dependency versions phù hợp.

### 24.5. Observability và release

- [ ] Business rejection metrics tách khỏi transport 5xx/dependency failure rates.
- [ ] Outbound metrics phân biệt HTTP 429/503/504 với socket timeout/reset và pool acquire failure.
- [ ] Hikari active/pending/max, database lock waits và HTTP client connection pools được theo dõi.
- [ ] Circuit state, retry attempts, bulkhead rejects và rate-limit rejects có dashboard/alert.
- [ ] Idempotency replay metrics giúp nhận ra response loss/retry storm mà không tính là duplicate mutation.
- [ ] Logs có traceId, operation, dependency, failureKind và outcome, nhưng không in secrets.
- [ ] Runbook phân biệt gateway-generated 504, application-generated 504 và downstream-generated HTTP 504.
- [ ] Error contract thay đổi có regression tests và đánh giá tác động lên client retry behavior.
- [ ] Không tuyên bố một integration suite đã chứng minh mọi payment/Kafka/production overload failure window.

**Ghi nhớ:** **Lỗi nghiệp vụ** là một quyết định dựa trên quy tắc và dữ liệu đã xác minh; **lỗi transport** là sự thiếu chắc chắn trong quá trình gửi/nhận; **dependency quá tải** là vấn đề capacity/throttling cần kiểm soát lưu lượng. Cùng một HTTP 503 có thể bắt nguồn từ nhiều tầng, và một timeout có thể xảy ra **sau khi side effect đã commit**. Thiết kế đúng cần **error contract ổn định, transaction và idempotency rõ ràng, retry có deadline/budget, circuit breaker/bulkhead phù hợp và observability theo failure kind**. Dùng **JUnit, Spring TestContext, MockMvc, PostgreSQL Testcontainers và HTTP stub server chạy socket thật** để kiểm tra đồng thời **status, response code, dependency call và database state**, giữ fixture cô lập và kết luận chính xác phạm vi đã được chứng minh trong CI.
