# Kiểm thử lỗi mạng, timeout, retry và kết quả chưa xác định

## 1. Một request báo lỗi không có nghĩa giao dịch đã thất bại

Hệ thống bán hàng A gọi API tạo đơn của hệ thống B:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.net
Authorization: Bearer <access-token>
Idempotency-Key: create-order-tenant-a-intent-781
Content-Type: application/json
Accept: application/json

{
  "externalOrderId": "partner-a-781",
  "items": [
    { "sku": "SKU-501", "quantity": 2 }
  ]
}
~~~

A đặt **read timeout 5 giây**. Sau 5 giây, thư viện HTTP báo timeout nên A không thấy response. Ba khả năng có thể đã xảy ra:

1. Request **chưa được B nhận đầy đủ** và không có đơn nào được tạo.
2. B **đang xử lý**, chưa biết sẽ commit hay thất bại.
3. B **đã commit đơn**, nhưng response bị trễ hoặc mất trên mạng.

Nếu client tự chuyển trạng thái sang `FAILED` và POST một đơn mới, A có thể tạo **hai đơn cho cùng ý định nghiệp vụ**. Nếu client tự chuyển thành `SUCCEEDED`, A có thể báo có đơn dù B chưa tạo gì. Vấn đề cốt lõi là **không biết chắc kết quả**.

Đây là lý do **kiểm thử hợp đồng API không thể chỉ kiểm tra HTTP 200/201 và JSON schema**. Với một hệ thống tích hợp đáng tin, bài kiểm thử phải cố ý làm hỏng kết nối, gây timeout, phát lại request, làm rơi response sau COMMIT rồi xác nhận **client phục hồi đúng**.

Bài học thuộc chương **“Kiểm thử hợp đồng và đánh giá chất lượng thiết kế”**, module **INTEGRATION_API_FUNDAMENTALS**. Mục tiêu xuyên suốt của module là thiết kế API như **hợp đồng giao tiếp giữa các hệ thống** từ request–response, dữ liệu HTTP, lỗi và phiên bản đến bảo mật, độ tin cậy, hiệu năng và khả năng tương thích.

### Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

- Phân loại lỗi mạng theo **giai đoạn DNS, kết nối, TLS, gửi body, xử lý server, đọc response**.
- Tách biệt **HTTP error response** với **transport exception không có HTTP status**.
- Phân biệt **operation failure**, **request failure** và **UNKNOWN_OUTCOME**.
- Xây bài kiểm thử chèn lỗi tại **ranh giới trước/sau side effect và COMMIT**.
- Kiểm chứng **idempotency key, business ID, duplicate suppression và khả năng đối soát**.
- Kiểm tra **retry policy** gồm điều kiện retry, `Retry-After`, backoff, jitter, số attempts và overall deadline.
- Thử **race condition, eventual consistency, 202 Accepted, webhook, queue redelivery**.
- Xây **test oracle**, dữ liệu đo, trace và bộ kiểm thử CI đủ xác định kết quả đúng.
- Phân biệt lỗi thật của thiết kế với test ngẫu nhiên/flaky do cách tiêm lỗi thiếu kiểm soát.

## 2. Kiểm thử hợp đồng cần chứng minh điều gì?

**Contract testing** xác minh những kỳ vọng mà các bên đã thống nhất. Với khả năng phục hồi lỗi mạng, kỳ vọng không chỉ nằm trong schema mà cả **hành vi khi giao tiếp không hoàn tất đúng cách**.

| Lớp kiểm thử | Câu hỏi trọng tâm | Ví dụ |
| --- | --- | --- |
| **Schema/validation** | Request và response hợp lệ theo mô tả? | Field `quantity` là số nguyên dương |
| **Protocol/HTTP** | Mã trạng thái, header và Content-Type đúng? | 429 có thông tin chờ theo contract |
| **Behavioral contract** | API xử lý tình huống nghiệp vụ đúng? | Cùng key và payload không tạo hai đơn |
| **Failure/recovery contract** | Khi mất response, kết quả được đối soát thế nào? | Tra cứu theo business ID |
| **Concurrency contract** | Hai attempts đồng thời có gây trùng? | Unique constraint + idempotency |
| **Operational contract** | Retry/deadline/quota có tránh quá tải? | Max 3 attempts trong budget |
| **Security contract** | Lỗi và đối soát có giữ đúng quyền? | Không tra cứu operation tenant khác |
| **End-to-end outcome** | Business side effects cuối cùng có đúng? | Chỉ một order/payment theo intent |

Một API có thể đạt 100% schema tests nhưng vẫn có lỗi nghiêm trọng: client nhận `504 Gateway Timeout`, retry ngay với key mới và tạo đơn trùng.

### 2.1. “Lỗi được xử lý” không có nghĩa “không còn lỗi”

Một hệ thống tốt không nhất thiết biến mọi sự cố thành thành công. Với downstream mất kết nối 30 phút, kết quả chấp nhận được có thể là:

- Không tạo side effect sai.
- Giới hạn attempts và tải.
- Ghi **PENDING_VERIFICATION** có hạn.
- Cho phép tra cứu và escalation.
- Không đánh dấu thành công/thất bại giả.
- Thông báo người dùng bằng ngôn ngữ phản ánh mức chắc chắn thực tế.

**Tính đúng** quan trọng hơn việc luôn trả kết quả ngay.

### 2.2. Nên tách test provider và consumer

- **Provider tests:** API/worker có chống trùng, ghi nhận đúng state và trả error contract không?
- **Consumer tests:** Client có hiểu timeout/504, giữ key ổn định, tra cứu kết quả và dừng retry đúng không?
- **Integration/E2E tests:** Hai bên kết hợp có giữ được các business invariants khi mạng đứt và message lặp không?

Chỉ kiểm thử server mà không chạy behavior của SDK thực tế có thể bỏ sót chính lỗi phục hồi nằm ở client.

## 3. Ba trạng thái không được nhập làm một: HTTP, xử lý server và nghiệp vụ

Hãy nhìn một operation theo **ba trục**:

~~~text
Trục truyền tải:
  OPEN -> RESPONSE_RECEIVED
       -> TIMEOUT
       -> CONNECTION_RESET
       -> CLIENT_CANCELLED

Trục thực thi server:
  NOT_RECEIVED -> RECEIVED -> VALIDATING -> PROCESSING -> COMMITTED
                                          \-> REJECTED
                                          \-> ABORTED

Trục nghiệp vụ:
  NOT_CREATED -> PENDING -> SUCCEEDED
                        \-> FAILED
                        \-> CANCELLED
                        \-> NEEDS_RECONCILIATION
~~~

Các trạng thái minh họa, không phải state machine bắt buộc của HTTP. **Một giá trị trên trục truyền tải không xác định duy nhất giá trị trên trục nghiệp vụ.**

| Client quan sát | Server có thể đã làm | Cách client diễn giải an toàn |
| --- | --- | --- |
| 201 với response hợp lệ | Tạo tài nguyên theo contract | Ghi nhận thành công theo contract |
| 202 với operation ID | Tiếp nhận để xử lý sau | Theo dõi đến kết quả cuối |
| 400/422 | Từ chối input theo contract | Sửa request, không retry mù |
| 409 | Xung đột theo code nghiệp vụ | Đọc trạng thái/hướng giải quyết |
| 429 | Vượt hạn mức | Chờ, backoff trong budget |
| 503/504 | Thành phần nào đó không sẵn sàng/không chờ được | Xác minh outcome trước khi retry mutation |
| Read timeout | Chưa xử lý, đang xử lý hoặc đã commit | **UNKNOWN_OUTCOME** |
| Connection reset | Có thể đứt trước hoặc sau server nhận body | Không suy ra rollback |
| Client abort | Client không tiếp tục chờ | Không coi operation đã hủy nghiệp vụ |

### 3.1. UNKNOWN_OUTCOME là trạng thái kiến thức

`UNKNOWN_OUTCOME` nghĩa là **client chưa có bằng chứng xác định kết quả**, không phải một trạng thái bắt buộc phải nằm trong DB server. Trong khi client chưa biết, server có thể đã có trạng thái cuối `SUCCEEDED`.

### 3.2. Trạng thái cuối nên được định nghĩa rõ

Một test phải biết khi nào có thể kết luận:

- **SUCCEEDED:** điều kiện business thành công đã được ghi nhận.
- **FAILED:** operation kết thúc không thành công theo hợp đồng; không còn tự âm thầm chạy tiếp.
- **CANCELLED:** đã hủy theo ngữ nghĩa cam kết, không chỉ ghi nhận yêu cầu hủy.
- **PENDING/RUNNING:** còn tiếp diễn; cần deadline hoặc theo dõi.
- **UNKNOWN:** phía quan sát thiếu bằng chứng; cần đối soát.

Không dùng cùng một từ `FAILED` cho “client bỏ cuộc”, “HTTP request lỗi” và “giao dịch thất bại thực sự” khi các trạng thái đó khác nhau.

## 4. Bản đồ lỗi theo từng giai đoạn request–response

Một HTTP attempt có thể thất bại ở nhiều giai đoạn:

~~~mermaid
flowchart TD
    A["Client chuẩn bị intent và request"] --> B["DNS resolve"]
    B --> C["TCP/QUIC connect"]
    C --> D["TLS handshake / thiết lập HTTP"]
    D --> E["Gửi headers và body"]
    E --> F["Gateway chuyển đến application"]
    F --> G["Validate, transaction và downstream"]
    G --> H["COMMIT / side effects"]
    H --> I["Serialize và gửi HTTP response"]
    I --> J["Client đọc response đầy đủ"]

    B -.-> X["DNS timeout/error"]
    C -.-> Y["Connect timeout/reset"]
    D -.-> Z["TLS failure"]
    E -.-> P["Write timeout/partial upload"]
    F -.-> Q["Gateway 502/503/504"]
    G -.-> R["Server/DB timeout"]
    H -.-> S["Commit xong nhưng response mất"]
    I -.-> T["Read timeout/partial response"]
~~~

**Điểm tiêm lỗi quyết định oracle kỳ vọng.** Nếu test đặt lỗi trước lúc B nhận body, kết quả có thể khác hoàn toàn với test đặt lỗi sau COMMIT nhưng trước khi client nhận response.

### 4.1. Bảng phân loại nhanh

| Điểm lỗi | Client thường thấy | Có thể có side effect của attempt này? |
| --- | --- | --- |
| DNS không resolve được trước khi kết nối | DNS/resolve exception, không HTTP response | Thường chưa gửi HTTP request của attempt này |
| Connect fail trước HTTP bytes | Connect timeout/refused | Chưa gửi request của attempt đó qua kết nối không thành |
| TLS handshake thất bại trước khi gửi HTTP | TLS/certificate exception | Thường chưa gửi HTTP request ứng dụng; cần xét cơ chế 0-RTT đặc thù |
| Write timeout | Write exception, không status đáng tin | **Có thể** request một phần/toàn bộ đã tới proxy/server |
| Server nhận body, trước xử lý | Timeout/reset | Có thể chưa có side effect |
| Server đang commit | Timeout/reset/504 | **UNKNOWN** cho đến khi đối soát |
| Server commit rồi response mất | Read timeout/reset | **Có side effect**, client không nhận bằng chứng |
| Client nhận một phần response | Truncated body/parse error | Server có thể đã hoàn tất |
| Proxy timeout upstream | HTTP 504 nếu client còn kết nối | Upstream có thể vẫn hoàn thành |

**Không kết luận chắc chắn từ giai đoạn lỗi nếu kiến trúc có proxy, retries hoặc connection pooling**. Ví dụ một thao tác đã được gửi trong attempt trước vẫn có thể đang xử lý khi attempt mới gặp DNS error.

## 5. Thiết kế test oracle trước khi tiêm lỗi

**Test oracle** là căn cứ xác định hệ thống đúng hay sai. Với fault injection, chỉ nhìn exception ở client là không đủ.

Hãy đặt business invariant cho tạo đơn:

> Với một ý định `tenant-a + externalOrderId=partner-a-781`, hệ thống không tạo quá một đơn đã được chấp nhận theo contract; nếu response bị mất, client có đường xác định kết quả mà không tạo intent mới.

Oracle có thể dùng:

- **Số row đã commit** trong kho dữ liệu test hoặc endpoint business lookup.
- **Số side effects** tại fake payment/shipping provider.
- **Operation status** và phiên bản trạng thái.
- **Idempotency record** hoặc kết quả replay theo contract.
- **HTTP attempts** và idempotency keys mà client thực tế gửi.
- **Event outbox** và số event logic, tách delivery attempts.
- **Kết quả đối soát** mà client cuối cùng ghi vào local store.

### 5.1. Ví dụ assertion hữu ích

~~~text
Given:
  tenant = A
  externalOrderId = partner-a-781
  idempotencyKey = key-K

When:
  POST tạo đơn được server commit
  HTTP response bị drop trước khi tới client
  client retry/reconcile theo contract

Then:
  count(orders where tenant=A and externalOrderId=partner-a-781) == 1
  count(actualCharge for same business intent) <= 1
  client eventually learns orderId or remains PENDING_VERIFICATION
  client never claims "FAILED_NO_ORDER" without evidence
~~~

Các điều kiện cần điều chỉnh theo hợp đồng thực tế. Ví dụ **tối đa một charge** chỉ đúng khi API cam kết chống lặp charge theo một intent; nếu không có cam kết này, test phải chỉ ra lỗ hổng thiết kế thay vì giả định sẵn nó đã được giải quyết.

### 5.2. HTTP status không phải oracle duy nhất

Một test mong 504 có thể PASS dù backend tạo **hai đơn** sau retry. Phải xác minh business invariant qua state hoặc fake downstream.

### 5.3. Bằng chứng phải có phạm vi đáng tin

Không đọc dữ liệu production không được cấp quyền để xác minh test. Dùng tenant test, fake services, test-only instrumentation hoặc endpoint truy vấn hợp đồng đã phân quyền. Tránh phơi bày bảng idempotency nội bộ ra API công khai chỉ phục vụ kiểm thử.

## 6. Đặt điểm tiêm lỗi chính xác trước và sau COMMIT

Sử dụng một **test harness** có khả năng tạm dừng tại các checkpoint thay vì sleep ngẫu nhiên:

~~~text
Checkpoint A: BEFORE_ACCEPT
Checkpoint B: AFTER_ACCEPT_BEFORE_VALIDATE
Checkpoint C: AFTER_VALIDATE_BEFORE_TRANSACTION
Checkpoint D: AFTER_DB_WRITE_BEFORE_COMMIT
Checkpoint E: AFTER_COMMIT_BEFORE_RESPONSE
Checkpoint F: AFTER_RESPONSE_SERIALIZATION_BEFORE_DELIVERY
Checkpoint G: AFTER_NOTIFICATION_ENQUEUED
~~~

Không phải endpoint nào có mọi checkpoint. Trong môi trường kiểm thử, chúng giúp tái hiện những cửa sổ lỗi khó gặp.

### 6.1. Hai ca thử đối lập

**Ca A — lỗi trước COMMIT:**

~~~text
Client sends POST with key K
Server reaches BEFORE_TRANSACTION
Harness aborts operation
Oracle:
  no business order committed
  no payment called
  outcome may be retryable only if contract permits
~~~

**Ca B — lỗi sau COMMIT:**

~~~text
Client sends POST with key K
Server commits exactly one order
Harness drops HTTP response
Client sees read timeout
Oracle:
  one order exists
  client outcome is UNKNOWN until lookup
  subsequent same-intent retry cannot create second order
~~~

Cùng một exception ở client có thể cho **hai business outcomes khác nhau**. Do đó, một bài test “timeout” duy nhất không đủ.

### 6.2. Kiểm thử transaction và external side effect riêng

Nếu API ghi DB rồi gọi shipping provider, các điểm lỗi cần bao gồm:

~~~text
BEFORE_DB_COMMIT
AFTER_DB_COMMIT_BEFORE_OUTBOX
AFTER_OUTBOX_COMMIT
BEFORE_EXTERNAL_CALL
AFTER_EXTERNAL_ACCEPT_BEFORE_LOCAL_ACK
AFTER_LOCAL_ACK_BEFORE_RESPONSE
~~~

Một mô hình transactional outbox có thể ghi business record và outbox event **trong cùng một transaction**; khi đó cần điều chỉnh checkpoint theo ranh giới transaction thực tế. **Không tự suy ra có atomic commit xuyên DB và external provider.**

## 7. Kiểm thử DNS, connect timeout và TLS handshake

Những lỗi ở giai đoạn đầu thường là loại đơn giản nhất để mô phỏng, nhưng vẫn cần assertion chính xác.

### 7.1. DNS

Giả lập resolver trả `NXDOMAIN`, timeout hoặc `SERVFAIL` theo môi trường thử. Kỳ vọng:

- Client phân loại **DNS failure**, không bịa HTTP status 500.
- Không parse error body không tồn tại.
- Retry chỉ khi policy cho phép và còn budget.
- Không gửi credential tới host khác như một “fallback” tự suy ra.
- Log ghi tên loại lỗi mà không chứa raw token/secret.

~~~text
Test DNS_TIMEOUT:
  resolver never returns within 300ms
  expect client error category = NETWORK_RESOLUTION
  expect httpStatus = absent
  expect attempts <= configured budget
  expect no direct app request on unresolved destination
~~~

### 7.2. TCP/connect

Giả lập connection refused hoặc connect timeout. Kỳ vọng client không phân loại thành server 503 khi không có HTTP response. Tuy nhiên, nếu thư viện có **automatic retries**, tổng số attempts và host đã thử cần được quan sát.

### 7.3. TLS

Giả lập certificate hết hạn, hostname mismatch hoặc handshake failure. Kỳ vọng:

- **Không bỏ TLS validation** để “cho retry chạy được”.
- Phân biệt lỗi chứng chỉ/policy với lỗi mạng tạm.
- Không retry hàng trăm lần cùng certificate invalid.
- Không gửi token tới endpoint chưa xác thực.
- Có thông báo vận hành để sửa certificate/trust store.

Đối với giao thức hỗ trợ **early data/0-RTT**, cần đánh giá replay safety riêng khi có hỗ trợ; không giả định mọi TLS handshake có hành vi giống hệt nhau. Với HTTP/2/HTTP/3, stream/connection có cơ chế khác, nhưng contract phục hồi vẫn cần xem **request đã tới application chưa**.

## 8. Kiểm thử upload body một phần và write timeout

`POST` có thể gửi body lớn. Nếu client dừng ở 60% body:

~~~http
POST /v1/batch-orders HTTP/1.1
Content-Type: application/json
Content-Length: 800000

<only first part of payload reaches server>
~~~

Những điều cần test:

1. Server không deserialize **JSON thiếu** như request hoàn chỉnh hợp lệ.
2. Có giới hạn body size và request read timeout.
3. Không xử lý một phần payload như **toàn bộ batch** trừ khi hợp đồng streaming/batch partial success định nghĩa như vậy.
4. Nếu server đã nhận **đủ body** qua proxy trước khi client báo write timeout, outcome vẫn có thể chưa biết.
5. Upload bị ngắt phải dọn resource tạm, không giữ connection/file/cursor vô hạn.
6. Nếu hỗ trợ resumable upload, server/client phải dùng **upload session ID, offset/checksum và quy tắc commit** rõ.

### 8.1. Cơ chế Content-Length và chunked transfer không phải business transaction

HTTP framing giúp phát hiện một message chưa hoàn chỉnh trong những tình huống phù hợp, nhưng **không tự cung cấp all-or-nothing cho nghiệp vụ**. Nếu API cố tình xử lý stream từng item, hợp đồng phải mô tả partial results, checkpoint và rollback/compensation.

### 8.2. Test body tới server đủ nhưng client tưởng chưa gửi xong

Trong kiến trúc có buffering proxy, server có thể nhận toàn bộ body dù client bị ngắt ở tầng khác. Vì vậy test phải có **điểm quan sát tại application**, không dựa duy nhất số byte phía client đã ghi.

### 8.3. Test chặn request smuggling hoặc header ambiguity không nằm trong phạm vi chính

Các lỗi framing có liên quan bảo mật. Trong bài học này, mục tiêu chính là **phân loại kết quả và không phát sinh side effects từ request không hợp lệ**; kiểm thử chuyên sâu request smuggling cần môi trường/kịch bản bảo mật riêng.

## 9. Đọc response bị cắt: status đã tới nhưng body chưa đầy đủ

Một failure mode thường bị bỏ sót: client có thể **nhận HTTP 201 và headers**, nhưng socket bị đóng trước khi body JSON hoàn chỉnh:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Content-Length: 80

{"orderId":"ord-501","status":"CRE
~~~

Client nên:

- Phân biệt **response incomplete/truncated** với response JSON hợp lệ.
- Không mặc định `orderId` không tồn tại vì parse body thất bại.
- Không tự POST tạo một intent mới để “lấy lại response”.
- Tra cứu theo business ID hoặc idempotency key.
- Tôn trọng checksum/length/framing khi có.
- Không lưu partial body thành kết quả nghiệp vụ hoàn chỉnh.

### 9.1. Status line thành công chưa chắc đủ cho client biết business result

Nếu body cần `orderId` mà bị cắt, client có thể chưa đủ bằng chứng để liên kết kết quả. Tuy nhiên, server **có thể đã commit** trước khi bắt đầu response. Hãy ghi **UNKNOWN_OUTCOME/PENDING_VERIFICATION** thay vì `FAILED_NO_ORDER`.

### 9.2. Streaming

Với báo cáo dạng stream, mất connection giữa chừng có thể tạo file nửa vời. Test phải xác minh:

- Client đánh dấu incomplete.
- Không parse/nhập dữ liệu 60% như đủ 100%.
- Nếu có resume qua HTTP Range hoặc session, kiểm chứng **ETag/checksum/version** theo hợp đồng.
- Không ghép hai phiên bản resource khác nhau.

Nếu API không hỗ trợ resume, client phải tải lại theo policy thay vì tự giả lập resume.

## 10. HTTP error response, lỗi proxy và lỗi không có HTTP response

### 10.1. Bảng phân biệt

| Quan sát | Ý nghĩa thường gặp | Lưu ý cho test |
| --- | --- | --- |
| **408 Request Timeout** | Server hết thời gian chờ nhận đủ request message | Không phải mã chung cho mọi client read timeout |
| **425 Too Early** | Server không muốn xử lý request có nguy cơ replay trong early data | Chủ yếu liên quan HTTP early data/0-RTT; không coi như 429 |
| **429 Too Many Requests** | Caller vượt rate limit theo policy | `Retry-After` có thể được cung cấp |
| **500 Internal Server Error** | Server gặp điều kiện bất ngờ | Không tự biết side effect đã commit chưa |
| **502 Bad Gateway** | Gateway nhận response upstream không hợp lệ | Không suy ra operation chắc chắn chưa chạy |
| **503 Service Unavailable** | Server tạm không thể xử lý do quá tải/bảo trì | Retry có giới hạn khi an toàn |
| **504 Gateway Timeout** | Gateway chưa nhận upstream response kịp | Upstream có thể vẫn chạy hoặc đã commit |
| **499 trong log proxy** | Mã **không chuẩn** do một số server/proxy ghi khi client đóng kết nối | Client có thể không nhận HTTP status nào |
| **Client timeout exception** | SDK/client tự hết thời gian chờ | **Không có status HTTP** nếu chưa nhận response |
| **TLS/reset/DNS exception** | Lỗi transport | Không dùng `response.status` nếu không có response |

### 10.2. Thử nghiệm gateway timeout sau khi backend commit

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Order Service
    participant D as Database
    C->>G: POST /orders key K
    G->>S: Forward request
    S->>D: Transaction create order
    D-->>S: COMMIT thành công
    Note over S,D: Side effect đã commit
    G-->>C: 504 Gateway Timeout
    S-->>G: Response 201 đến quá muộn
    C->>S: GET outcome theo key/business ID
    S-->>C: Một đơn đã tồn tại
~~~

Kết quả hợp lệ của test: **client không coi 504 là bằng chứng đơn chưa tạo**, và server không tạo đơn thứ hai khi lặp đúng ý định.

### 10.3. Test không tạo status giả cho exception

Pseudocode:

~~~text
try:
    response = http.post(...)
    if response.exists:
        handleHttpResponse(response.status, response.headers, response.body)
catch NetworkTimeout:
    handleOutcomeUnknown()
    # Không set httpStatus = 504 nếu client chưa nhận response từ gateway
~~~

Một SDK có thể có exception riêng cho HTTP response `504` và exception riêng cho **read timeout**; contract tests nên kiểm tra cả hai đường.

## 11. Client disconnect, abort và deadline không tự hủy nghiệp vụ

Client bấm hủy một request hoặc dùng cancellation token:

~~~javascript
const controller = new AbortController();

async function fetchStatus(operationId) {
  return fetch("/v1/operations/" + encodeURIComponent(operationId), {
    signal: controller.signal
  });
}

// Người dùng rời màn hình đọc trạng thái:
controller.abort();
~~~

Đây là ví dụ JavaScript cho việc **dừng chờ request ở phía client**. Không có cam kết rằng `controller.abort()` sẽ rollback một transaction server đã commit hoặc hủy job nền đã được chấp nhận.

### 11.1. Bốn kiểm thử riêng

| Test | Kỳ vọng |
| --- | --- |
| Abort GET đang truy vấn | Client dừng chờ; server có thể dừng công việc có thể hủy và dọn resource |
| Abort POST trước khi gửi | Không gửi HTTP attempt nếu abort xảy ra kịp trước khi bắt đầu; test phân biệt triển khai |
| Abort POST sau server COMMIT | Business state còn đó; client phải tra cứu |
| POST business cancellation endpoint | Được xử lý theo state machine `CANCEL_REQUESTED/CANCELLED`, không đồng nhất với network abort |

### 11.2. Timeout per attempt vs overall deadline

Ví dụ:

~~~text
perAttemptTimeout = 5 seconds
overallDeadline = 12 seconds
maxAttempts = 3
backoff = exponential with jitter
~~~

Nếu attempt đầu tốn 5 giây, backoff 3 giây, attempt sau tốn 5 giây, tổng đã vượt 12 giây. Client phải **tôn trọng overall deadline**; không tự cho mỗi attempt một deadline mới độc lập khiến operation kéo dài vô hạn.

### 11.3. Deadline propagation phải có policy

Server có thể truyền thời gian còn lại tới downstream, nhưng không tin vô điều kiện deadline cực dài từ caller. Test cần xác minh giới hạn theo **server maximum, business deadline và budget nội bộ**, đồng thời không để request cancellation vô tình xóa job nền đã được nhận bền vững.

## 12. Retry safety: phương thức HTTP và nghiệp vụ là hai lớp khác nhau

| Method | Semantics HTTP | Khi retry sau lỗi mạng cần cân nhắc |
| --- | --- | --- |
| **GET/HEAD** | Safe, idempotent theo HTTP | Quota, consistency, cache, resource freshness |
| **PUT** | Idempotent theo HTTP | Version/precondition, ghi đè dữ liệu mới, side effects phụ |
| **DELETE** | Idempotent theo HTTP | Response lần sau có thể 404 dù trạng thái đích đã đạt |
| **POST** | Không mặc nhiên idempotent | Tạo đơn/charge trùng nếu retry không có bảo vệ |
| **PATCH** | Không mặc nhiên idempotent | Merge/replace, lost update, version checking |
| **POST cancel** | Semantics phụ thuộc business contract | Không tạo refund/cancel operation trùng khi retry |

**HTTP idempotent không có nghĩa response lặp lại giống hệt** hoặc không có logging/billing side effect. Nó nói đến tác dụng dự kiến của nhiều request giống nhau lên trạng thái server trong ngữ nghĩa của method, với những điều kiện chuẩn tương ứng.

### 12.1. Test response khác nhau nhưng outcome đúng

Ví dụ DELETE lần đầu có thể trả `204`, retry cùng URI trả `404`. Nếu tài nguyên thực sự đã bị xóa, **idempotent effect** có thể vẫn đúng; contract phải quy định client diễn giải 404 sau retry thế nào.

### 12.2. PUT với ETag

PUT thường idempotent, nhưng khi dùng `If-Match` để tránh lost update, retry với ETag cũ sau một lần đã thành công có thể nhận `412 Precondition Failed`. **Không xem 412 như bằng chứng attempt đầu thất bại**; GET lại để đối chiếu resource mới.

### 12.3. POST với Idempotency-Key

Một provider có thể tạo **idempotent operation** cho POST bằng key và storage phù hợp. Test phải xác minh implementation, không tự suy từ header tồn tại.

## 13. Ma trận quyết định retry dựa trên kết quả và loại operation

| Quan sát | GET status | POST tạo đơn có key | POST tạo đơn không key |
| --- | --- | --- | --- |
| DNS/connect failure trước gửi request | Retry có giới hạn | Có thể retry cùng intent/key theo policy | Cân nhắc điều kiện đã chắc chắn chưa gửi |
| Read timeout | Retry GET có giới hạn | Tra cứu theo key/business ID, rồi retry an toàn nếu cần | **Không retry mù**; cần đối soát hoặc escalation |
| HTTP 429 | Backoff theo Retry-After/quota | Backoff, key không đổi, kiểm tra outcome khi cần | Không gửi dồn; còn rủi ro duplicate |
| HTTP 503 | Có thể retry có giới hạn | Xét outcome và idempotency | Không coi chắc chắn chưa commit |
| HTTP 504 | Retry GET có giới hạn | **UNKNOWN**, đối soát | **UNKNOWN**, nguy cơ tạo trùng |
| HTTP 400/422 | Thường sửa request | Sửa request; key mới cho intent mới theo policy | Sửa request |
| HTTP 409 | Đọc error code và state | Phân biệt idempotency conflict/business conflict | Không mặc định retry |
| HTTP 401/403 | Xử lý auth/quyền hợp lệ | Không retry nguyên trạng vô hạn | Không retry nguyên trạng vô hạn |

Ma trận có tính định hướng; **retry phải theo hợp đồng cụ thể và ranh giới có thể phát sinh side effect**. Một GET thiếu authorization có thể trả 404 để không tiết lộ tài nguyên; nó không đồng nghĩa lỗi mạng.

### 13.1. Test “phân loại trước retry”

Một assertion quan trọng:

~~~text
Given:
  HTTP 422 with code INVALID_QUANTITY
When:
  client handles response
Then:
  no automated retry with identical invalid payload
  client displays actionable validation issue
~~~

### 13.2. Test “timeout không có body/status”

~~~text
Given:
  socket read times out before HTTP response is available
When:
  client handles exception
Then:
  client does not invent HTTP 500 or 504
  client records UNKNOWN_OUTCOME for non-idempotent mutation
  client starts safe reconciliation
~~~

## 14. Retry-After, backoff và jitter: phải kiểm thử bằng đồng hồ giả

Một API có thể trả:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json

{
  "type": "https://api.example.net/problems/rate-limited",
  "title": "Vượt giới hạn yêu cầu",
  "status": 429
}
~~~

`Retry-After: 30` nghĩa **30 giây**. Nó cũng có thể là HTTP-date:

~~~http
Retry-After: Sat, 28 Nov 2026 01:00:00 GMT
~~~

Client cần một bộ quy tắc rõ cho việc đọc header hợp lệ, áp giới hạn chờ, clock skew, deadline và điều kiện retry.

### 14.1. Exponential backoff

~~~text
baseDelay = 1 second
maxDelay = 30 seconds

cap(attempt) = min(maxDelay, baseDelay * 2^(attempt - 1))
~~~

### 14.2. Full jitter

~~~text
sleep(attempt) = random(0, cap(attempt))
~~~

Các chính sách jitter có nhiều biến thể. **Jitter không có nghĩa retry vô hạn**; còn có max attempts, overall deadline, quota và cancellation.

### 14.3. Dùng fake clock + deterministic random

Thay vì đợi 30 giây thực để kiểm thử:

~~~text
fakeClock = 2026-11-27T00:00:00Z
randomSequence = [0.25, 0.50, 0.75]

When 429 Retry-After: 30
Then retry is scheduled no earlier than effective policy delay
And no retry occurs after overall deadline
And maxAttempts is respected
~~~

Nếu contract quy định **luôn tôn trọng Retry-After tối thiểu**, jitter không được làm retry sớm hơn mốc đó. Nếu policy khác, phải công bố và test đúng policy; ví dụ backoff có thể được kết hợp bằng `max(retryAfterDelay, randomizedBackoff)`.

### 14.4. Test header không hợp lệ

Một số server/proxy có thể trả Retry-After sai cú pháp hoặc giá trị quá lớn. Client cần policy **bỏ qua/fallback/giới hạn** thay vì overflow, sleep vô hạn hoặc retry ngay lập tức với lưu lượng lớn.

## 15. Tính toán retry budget và tránh nhân attempts qua các tầng

Nếu SDK retry ba lần, gateway retry ba lần và service cũng retry downstream ba lần, một yêu cầu có thể gây **nhiều lượt gọi hơn dự tính**.

~~~text
Client SDK        x3
  Gateway         x3
    API -> Payment x3

Potential downstream attempts: 3 * 3 * 3 = 27
~~~

Đây là ví dụ **giới hạn trên đơn giản** nếu các tầng đều dùng ba attempts cho mỗi lời gọi và không có cơ chế cắt sớm. Trong thực tế, retry có thể bị hạn chế bởi budget, policies và errors.

### 15.1. Contract test phải đo tổng requests quan sát được

Test cấu hình một lỗi tạm thời ở downstream rồi đếm:

- Số lần client gửi.
- Số lần gateway forward.
- Số lần handler xử lý.
- Số lần downstream được gọi.
- Số side effects thực sự được tạo.

Chỉ assert `clientAttempts == 3` là chưa đủ nếu gateway tự retry làm downstream nhận 9 attempts.

### 15.2. Retry ownership

Nên xác định **tầng chịu trách nhiệm retry** theo operation:

- SDK có thể retry GET hoặc connection transient theo policy.
- Gateway có thể retry một subset an toàn khi chưa chuyển request tới upstream, nhưng không tự retry mutation nguy hiểm.
- Service có thể retry read-only DB query hoặc downstream call idempotent có giới hạn.
- Background job có retry và idempotency riêng.

Không có một policy áp dụng cho mọi tầng. **Retry coordination** mới tránh retry storm và duplicate side effects.

### 15.3. Rate limits và circuit breaker

Khi server quá tải, retry có thể làm tải tăng thêm. Test nên đo 429/503, concurrency cap, backpressure và thời gian hồi phục. Nếu circuit breaker mở, phải có hành vi trả lỗi rõ, không spam downstream.

## 16. Idempotency: thiết kế gì thì phải kiểm thử đúng điều đó

Một header `Idempotency-Key` chỉ là **dữ liệu**. Hợp đồng mới quyết định:

- Key thuộc phạm vi **tenant, client, endpoint hoặc operation type** nào.
- Thời gian lưu key (**TTL/retention**) bao lâu.
- Cùng key + cùng payload được nhận dạng như cùng intent thế nào.
- Cùng key + payload khác bị từ chối bằng status/error code nào.
- Khi hai requests đồng thời cùng key thì xử lý race ra sao.
- Response replay là **kết quả ban đầu** hay **trạng thái hiện tại của operation**.
- Những lỗi nào được ghi nhận cùng key và khi nào cho phép retry.
- Bên nhận phối hợp key, business unique constraint và external side effects ra sao.

### 16.1. Bộ test idempotency cốt lõi

| Test | Oracle |
| --- | --- |
| Cùng key, cùng payload gửi tuần tự | Một business effect |
| Cùng key, cùng payload đồng thời | Không tạo hai effect dù concurrency |
| Cùng key, khác payload | Conflict theo contract, không đổi ý định cũ |
| Khác key, cùng business ID | Business unique constraint/policy quyết định, không vô tình tạo trùng |
| Key trùng nhưng tenant khác | Scope đúng, không lộ dữ liệu tenant khác |
| Response đầu mất sau commit | Retry được nhận dạng, trả cùng outcome/operation phù hợp |
| Key sắp hết TTL | Trong retention có chống trùng; sau TTL phải có policy |
| Server restart giữa ghi key và tạo effect | Không có trạng thái “key ghi rồi mà effect không biết” không phục hồi được |
| Payment provider timeout | Không double-charge khi retry cùng payment intent |
| Client cố ý bắt đầu intent mới | Key mới theo contract, không tái sử dụng key cũ sai mục đích |

### 16.2. Test race với barrier

~~~text
Test TWO_CONCURRENT_POSTS_SAME_KEY:
  prepare two HTTP requests with same key K and identical body
  pause both before idempotency reservation
  release concurrently
  wait for terminal state

Assert:
  one logical operation/one order by business intent
  second request gets documented replay/in-progress response
  no duplicate external charges
~~~

Dùng **barrier/latch** thay cho `sleep(10ms)` để tăng khả năng tái hiện.

### 16.3. Không đồng nhất request ID với idempotency key

- `requestId`: truy vết **một HTTP attempt**, thường thay đổi mỗi lần retry.
- `idempotencyKey`: định danh **một business intent** qua nhiều attempts.
- `operationId`: định danh công việc server đã nhận.
- `externalOrderId`: định danh nghiệp vụ bên gọi để đối soát.

Test cần xác minh các ID được liên kết nhưng không đánh đồng.

## 17. Khôi phục kết quả UNKNOWN: thiết kế và test từng nhánh

Giả sử client timeout sau POST. Một recovery flow gợi ý:

~~~mermaid
flowchart TD
    A["POST không có response chắc chắn"] --> B["Ghi UNKNOWN_OUTCOME"]
    B --> C["Tra cứu bằng operationId, business ID hoặc key theo contract"]
    C --> D{"Tìm thấy outcome?"}
    D -->|"SUCCEEDED"| E["Ghi nhận kết quả, không tạo lại"]
    D -->|"FAILED chắc chắn"| F["Phân loại lỗi, sửa request hoặc intent mới"]
    D -->|"RUNNING/QUEUED"| G["Theo dõi trong deadline"]
    D -->|"NOT_FOUND/chưa đồng bộ"| H["Xét consistency, retention và tra cứu lại"]
    D -->|"Không thể xác minh"| I["Giữ pending, escalate hoặc đối soát thủ công"]
    H --> C
    G --> C
~~~

Luồng minh họa. **`NOT_FOUND` không tự chứng minh request ban đầu chưa tới**, nhất là nếu status store eventual consistency, replica lag, operation ID chưa được trả hoặc key đã hết retention.

### 17.1. Kiểm thử lookup theo business ID

~~~http
GET /v1/orders/by-client-reference/partner-a-781 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

Response minh họa:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "ord-501",
  "externalOrderId": "partner-a-781",
  "status": "CREATED"
}
~~~

Không có một URI tra cứu chuẩn chung cho mọi API. Cần kiểm thử **endpoint thật theo hợp đồng**, phạm vi tenant và thời điểm khi resource được ghi nhận.

### 17.2. Lookup trả 404 ngay sau COMMIT

Nếu read replica cập nhật trễ:

~~~text
t0: write primary committed
t1: client timeout
t2: lookup via lagging replica -> 404
t3: replication catches up
t4: lookup -> 200 SUCCEEDED
~~~

Client không được POST intent mới chỉ vì `t2` trả 404, trừ khi contract chứng minh rõ **không có operation đã được nhận** theo một cơ chế nhất quán đủ mạnh.

### 17.3. Recovery có deadline và escalation

Nếu kết quả không thể xác minh trong thời hạn đã công bố, client cần trạng thái `PENDING_VERIFICATION` hoặc tương đương cùng đường escalation. **Đừng để vòng polling/retry vô hạn**, cũng không tự gán FAILED khi deadline theo dõi hết mà server có thể còn xử lý.

## 18. Kiểm thử asynchronous 202, status endpoint và webhook

Một API có thể trả:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-701
Content-Type: application/json

{
  "operationId": "op-701",
  "status": "QUEUED",
  "statusUrl": "/v1/operations/op-701"
}
~~~

Với job dài, cần test độc lập:

1. Response `202` nghĩa **đã tiếp nhận**, không gán SUCCEEDED ngay.
2. Operation được ghi nhận bền vững theo contract trước khi server cam kết.
3. GET status có thể trả `200 + RUNNING` hoặc `200 + FAILED`.
4. Client poll với interval, budget và rate limits.
5. Network timeout khi GET status không làm tạo lại job.
6. Webhook đến **trước khi client thấy status mới trên replica** phải có reconciliation policy.
7. Webhook gửi lặp phải được dedup theo event ID.
8. Webhook đến sai thứ tự không được làm state terminal quay về RUNNING.
9. Khi client hủy HTTP request ban đầu, job nền không tự bị cancel nếu contract không quy định.
10. Khi user gọi business cancel, phân biệt `CANCEL_REQUESTED` với `CANCELLED`.

### 18.1. Test delivery acknowledgement bị mất

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant R as Webhook receiver
    participant DB as Durable inbox
    S->>R: POST eventId=evt-901
    R->>DB: INSERT evt-901 COMMIT
    R--xS: Response 204 bị mất
    S->>R: Retry same eventId=evt-901
    R->>DB: Duplicate recognized
    R-->>S: 204 No Content
~~~

Oracle: **một business effect** dù có nhiều delivery attempts.

### 18.2. Test worker crash sau COMMIT trước khi ack queue

Queue có thể phát message lại. Test phải kiểm tra worker không tái chạy tác dụng phụ nguy hiểm, không chuyển terminal status về RUNNING và không phát event logic mới không cần thiết.

## 19. Kiểm thử những điểm tranh chấp về thời gian

Các lỗi khó nhất thường chỉ xuất hiện dưới concurrency:

- Client retry ngay khi request đầu vừa tới điểm COMMIT.
- Hai instances cùng nhận một `Idempotency-Key`.
- Operation status ghi SUCCEEDED cùng lúc cancel request tới.
- Webhook đến trước read replica cập nhật.
- Worker crash sau khi downstream chấp nhận thao tác nhưng trước khi ghi local status.
- Cache trả ETag cũ đúng lúc client gửi `If-Match`.
- Rate limiter cập nhật quota trong lúc hàng loạt retry bùng lên.

### 19.1. Dùng barrier để điều khiển race

~~~text
prepare request A and B with same intent
pause A just before commit
start B, pause before key reservation
release both at the same logical instant
observe transaction outcomes and generated effects
~~~

Một test chỉ dựa vào `sleep(100)` dễ flaky vì tốc độ máy CI thay đổi.

### 19.2. Dùng compare-and-set cho trạng thái

Ví dụ SQL kiểm tra transition:

~~~sql
UPDATE operations
SET status = 'SUCCEEDED',
    version = version + 1
WHERE id = :operationId
  AND tenant_id = :tenantId
  AND status = 'RUNNING'
  AND version = :expectedVersion;
~~~

Nếu `affectedRows=0`, caller phải đọc lại state theo policy. Một test concurrency nên xác nhận không có hai terminal outcomes mâu thuẫn cho cùng operation. **CAS trong DB không tự rollback external charge**; cần idempotency/đối soát ở downstream.

### 19.3. Test stale event

~~~text
Given: receiver state version=9, status=CANCELLED
When: delayed webhook version=8, status=RUNNING arrives
Then: no stale overwrite
And event is deduped/ignored or reconciled according to contract
~~~

**Versioning theo resource** và snapshots/deltas cần được mô tả; không mặc định các timestamps tạo được thứ tự tuyệt đối.

## 20. Bảng test plan: mỗi fault phải có thời điểm, kích hoạt và oracle

Một test case **“network timeout”** là quá mơ hồ. Nên mô tả tối thiểu:

| Trường | Câu hỏi |
| --- | --- |
| **Test ID** | Ca thử định danh thế nào? |
| **Precondition** | DB, queue, credentials, business IDs đang ở trạng thái nào? |
| **Client operation** | Method, endpoint, headers, payload, SDK version? |
| **Fault point** | Trước gửi, sau body, trước COMMIT, sau COMMIT, trước response...? |
| **Fault type** | Delay, drop, reset, partial body, 429, 503, 504, crash...? |
| **Duration / trigger** | Lỗi kéo dài bao lâu hoặc sau sự kiện nào? |
| **Expected client behavior** | Retry/lookup/wait/stop/escalate thế nào? |
| **Expected provider behavior** | Ghi transaction, idempotency, error, status thế nào? |
| **Business invariant** | Được có bao nhiêu đơn/charge/event? |
| **Observability** | Trace/metric/log nào là bằng chứng? |
| **Cleanup** | Sau test, dữ liệu giả và fault injector được khôi phục thế nào? |

### 20.1. Một ca thử đầy đủ

~~~yaml
testId: NET-POST-AFTER-COMMIT-001
description: Mất response sau khi đơn đã commit
environment: isolated-integration
preconditions:
  tenant: tenant-a
  clientReference: partner-a-781
  idempotencyKey: key-K
  existingOrdersForIntent: 0
action:
  method: POST
  path: /v1/orders
fault:
  checkpoint: AFTER_COMMIT_BEFORE_RESPONSE
  type: DROP_RESPONSE
expect:
  clientTransportOutcome: TIMEOUT_OR_RESET
  clientBusinessKnowledge: UNKNOWN_UNTIL_RECONCILED
  maxCommittedOrders: 1
  safeReconciliation: true
  stableIdempotencyKeyAcrossRetry: true
  noDuplicateExternalCharge: true
cleanup:
  removeTestTenantData: true
  restoreFaultControls: true
~~~

Đây là **schema test case minh họa**, không phải định dạng chuẩn do HTTP/OpenAPI định nghĩa. Các assertion phải dựa trên **đặc tả đã chốt của API**.

### 20.2. Không kiểm tra một nhánh response duy nhất

Cùng ca test có thể kết thúc bằng:

- Client tra cứu được order và ghi SUCCEEDED.
- Client vẫn PENDING_VERIFICATION khi lookup endpoint cũng bị lỗi, nhưng **không tạo trùng**.
- Provider cuối cùng ghi FAILED có bằng chứng chưa commit, rồi client được phép tạo intent mới theo policy.

**Test oracle nên cho phép mọi kết quả hợp lệ của contract**, thay vì quá ràng buộc vào timing bất ổn của network.

## 21. Thiết kế fault-injection harness trong môi trường cô lập

Một **fault-injection harness** kiểm soát hoặc quan sát việc giao tiếp giữa client, gateway, API, database và các downstream để tái hiện lỗi.

~~~text
Client under test
      |
      v
Controllable HTTP Proxy / Fake Transport
      |
      v
API under test
      |
      +--> Fault checkpoints in test instrumentation
      |
      +--> Test Database
      |
      +--> Fake Payment / Fake Shipping
      |
      +--> Test Queue / Outbox
      |
      +--> Trace + Assertion Collector
~~~

### 21.1. Những loại fault hữu ích

| Lỗi chèn | Mục tiêu |
| --- | --- |
| **Delay** | Làm response đến sau client deadline |
| **Drop** | Bỏ response hoặc message tại điểm xác định |
| **Reset** | Đóng kết nối đột ngột |
| **Partial write** | Chỉ gửi một phần request/response bytes |
| **HTTP injection** | Giả 429/503/504, `Retry-After` hợp lệ hoặc lỗi |
| **Process crash** | Kill worker sau COMMIT/trước ack |
| **Network partition** | Tách client hoặc service khỏi downstream |
| **DB latency/failure** | Kiểm tra cancellation/transaction và deadline |
| **Queue redelivery** | Kiểm tra message lặp |
| **Clock skew** | Kiểm tra Retry-After HTTP-date, token/lease expiry |
| **Concurrent release** | Kích hoạt nhiều attempts tại một điểm race |

Các biện pháp cần được dùng trong **môi trường thử nghiệm được phép kiểm soát**. Không chèn fault ngẫu nhiên vào production hoặc hệ thống đối tác thật mà không có cơ chế giới hạn và phê duyệt phù hợp.

### 21.2. Fault ở proxy khác fault ở application

Một proxy có thể drop response **sau khi application commit**, rất phù hợp để kiểm tra UNKNOWN_OUTCOME. Nhưng muốn dừng worker **ngay trước COMMIT**, cần test hook/checkpoint ở application hoặc database, vì proxy không biết chính xác transaction tiến tới đâu.

### 21.3. Test hook phải tách khỏi production behavior

Nếu cần endpoint nội bộ để dừng trước commit, phải bảo đảm:

- Chỉ có trong build/môi trường test hoặc bị khóa bằng control nghiêm ngặt.
- Không cho client public điều khiển side effects của request khác.
- Không log payload nhạy cảm trong công cụ tiêm lỗi.
- Có thời hạn fault và auto cleanup.
- Không biến lỗi injection thành lỗ hổng denial-of-service trong production.

### 21.4. Mỗi test cần môi trường sạch

Nếu một test trước đã để lại idempotency record/operation, test sau có thể bị ảnh hưởng và kết luận sai. Dùng **tenant, key, business ID duy nhất theo test run**, dọn dữ liệu có kiểm soát hoặc snapshot test database.

## 22. Fake clock, deterministic scheduler và test doubles

Các bài test retry dùng `sleep(30s)` thực có thể chậm và flaky. Tách clock/scheduler thành abstraction để quan sát thời điểm retry mà không cần chờ thời gian thật.

### 22.1. Interface minh họa

~~~typescript
interface Clock {
  nowMillis(): number;
}

interface Scheduler {
  sleepMillis(duration: number): Promise<void>;
}

interface RandomSource {
  nextUnit(): number; // [0, 1)
}

interface HttpTransport {
  send(request: ApiRequest): Promise<ApiResponse>;
}
~~~

Đây là **interface mô tả ý tưởng**, `ApiRequest` và `ApiResponse` cần được định nghĩa theo SDK thật. Một client testable có thể nhận các dependency này từ bên ngoài, giúp kiểm tra retry policy độc lập với network thật.

### 22.2. Test delay bằng fake clock

~~~text
Given:
  fakeClock.now = T0
  attempt 1 returns HTTP 429 Retry-After: 30
  overallDeadline = T0 + 60 seconds

When:
  client schedules next attempt

Then:
  scheduledAt >= T0 + 30 seconds
  no busy loop
  no request is sent before allowed delay
  no attempt after overallDeadline
~~~

Nếu implementation hỗ trợ cancellation trong lúc backoff, test cần xác nhận scheduler bị hủy **không gửi thêm request**.

### 22.3. Seeded randomness

Jitter phụ thuộc số ngẫu nhiên. Trong unit test, cung cấp **seed cố định hoặc fake random sequence** để assertion tái hiện được. Trong production, random source phải phù hợp mục tiêu kỹ thuật; **không tạo jitter dựa trên dữ liệu bí mật hoặc token**.

### 22.4. Không ép thời gian thực thi job trùng fake clock

Fake clock có thể điều khiển retry/poll scheduling, nhưng DB hoặc queue thật vẫn tiến triển theo thời gian thực. Với integration tests, cần điểm đồng bộ rõ; không suy ra worker đã hoàn thành chỉ vì tăng fake clock 5 phút.

## 23. Unit, component, integration, E2E và chaos tests có vai trò khác

| Tầng | Dùng tốt cho | Giới hạn |
| --- | --- | --- |
| **Unit** | Retry decision, parse Retry-After, delay, status classification | Không thấy side effects server |
| **Component** | SDK với fake transport, API handler với fake downstream | Có thể bỏ qua proxy/DB thật |
| **Integration** | Application + DB/queue + controllable proxy | Chậm hơn, khó tái hiện hoàn hảo mọi mạng |
| **Consumer-driven contract** | Tương thích request/response/error kỳ vọng | Không bao phủ mọi production behavior |
| **E2E** | Business workflow qua nhiều service | Khó cô lập lỗi và oracle có thể phức tạp |
| **Resilience/chaos có kiểm soát** | Sự cố lan truyền, backpressure, hồi phục | Cần guardrails, quan sát và kế hoạch dừng |

### 23.1. Đừng dùng chaos testing để thay unit test logic retry

Nếu hàm retry tính sai `Retry-After`, nên test bằng fake clock nhanh và xác định. Chaos test mạng ngẫu nhiên khó chứng minh logic parser/header đúng.

### 23.2. Đừng dùng unit test để chứng minh transaction không trùng

Một unit test mock DB luôn trả thành công không kiểm tra được **atomic reservation/idempotency** dưới concurrency thật. Cần integration tests với DB/queue có semantics đại diện.

### 23.3. Consumer-driven tests là một phần, không phải bảo đảm tuyệt đối

Một consumer chỉ khai báo mong 201 + orderId có thể phát hiện chuyển sang 202; nhưng nếu không có expectation cho retry timeout, test hợp đồng có thể vẫn xanh khi client tạo đơn trùng. **Contract tests phải được mở rộng bằng failure behavior**.

## 24. Property-based và metamorphic testing cho hệ thống phục hồi

Thay vì chỉ test một key và hai requests, có thể sinh nhiều chuỗi lỗi và chứng minh **bất biến** luôn giữ.

### 24.1. Bất biến mạnh cần đo

- **Không tạo quá một business entity** cho một intent nếu contract cam kết idempotency.
- **Không chuyển từ terminal SUCCEEDED thành RUNNING** khi nhận event cũ.
- **Không vượt maxAttempts/overallDeadline**.
- **Không gọi retry trên một request validation 422 không thay đổi**.
- **Không gửi credential tới host không được xác thực**.
- **Không coi timeout là bằng chứng rollback**.
- **Không áp business update của tenant B vào tenant A**.
- **Không nhân charge khi delivery/retry lặp lại**.

### 24.2. Metamorphic relation

Nếu lặp lại **cùng ý định và cùng idempotency key** thêm N lần, kết quả nghiệp vụ theo hợp đồng phải tương đương một lần, dù số HTTP attempts khác nhau.

~~~text
run(intent K, attempts = 1) -> orderCount = 1
run(intent K, attempts = 2) -> orderCount = 1
run(intent K, attempts = 20) -> orderCount = 1
~~~

Các run phải có trạng thái test độc lập hoặc cùng business intent được thiết kế rõ để tránh ảnh hưởng lẫn nhau.

### 24.3. Sinh thứ tự sự kiện khác nhau

~~~text
Sequence A: POST, COMMIT, RESPONSE, webhook
Sequence B: POST, COMMIT, timeout, retry, webhook
Sequence C: POST, COMMIT, webhook, delayed response
Sequence D: POST, COMMIT, webhook retry, consumer GET
Sequence E: POST, timeout, lookup 404 due lag, lookup 200
~~~

Nếu contract yêu cầu cùng **business outcome cuối** cho một intent, các chuỗi hợp lệ phải hội tụ về cùng kết quả mà không nhân side effect.

### 24.4. Đừng biến mọi phép biến đổi thành kỳ vọng giống nhau

Nếu payload thay đổi, key khác, quyền khác hoặc deadline hết, kết quả có thể hợp lệ khác nhau. Property tests phải phản ánh **ngữ nghĩa hợp đồng**, không khẳng định “mọi request giống URI đều tương đương”.

## 25. Kiểm thử error contract và OpenAPI: mô tả được điều gì?

Một đặc tả OpenAPI có thể liệt kê các response:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API Reliability Contract
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Tạo đơn có bảo vệ idempotency
      security:
        - clientOAuth: [orders:create]
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          description: >
            Giữ nguyên cho cùng business intent qua retry.
            Phạm vi và retention được công bố trong API guide.
          schema:
            type: string
            minLength: 8
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [externalOrderId, items]
              additionalProperties: false
              properties:
                externalOrderId:
                  type: string
                items:
                  type: array
                  minItems: 1
                  items:
                    type: object
                    required: [sku, quantity]
                    properties:
                      sku:
                        type: string
                      quantity:
                        type: integer
                        minimum: 1
      responses:
        "201":
          description: Đơn đã được tạo
          content:
            application/json:
              schema:
                type: object
                required: [orderId, status]
                properties:
                  orderId:
                    type: string
                  status:
                    type: string
        "202":
          description: Đã chấp nhận để xử lý sau
          headers:
            Location:
              schema:
                type: string
        "409":
          description: Xung đột nghiệp vụ/idempotency
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        "422":
          description: Request không hợp lệ
        "429":
          description: Vượt hạn mức
          headers:
            Retry-After:
              schema:
                type: string
        "503":
          description: Service tạm không sẵn sàng
        "504":
          description: Gateway timeout nếu nhận response từ gateway
  /v1/operations/{operationId}:
    get:
      summary: Đọc trạng thái operation
      security:
        - clientOAuth: [orders:read]
      parameters:
        - name: operationId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Operation có thể QUEUED, RUNNING, SUCCEEDED hoặc FAILED
          content:
            application/json:
              schema:
                type: object
                required: [operationId, status]
                properties:
                  operationId:
                    type: string
                  status:
                    type: string
                    enum: [QUEUED, RUNNING, SUCCEEDED, FAILED, CANCELLED]
                  result:
                    type: object
        "404":
          description: Operation không tìm thấy/không được tiết lộ
components:
  securitySchemes:
    clientOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://login.example.net/token
          scopes:
            orders:create: Tạo đơn
            orders:read: Đọc đơn và operation
  schemas:
    Problem:
      type: object
      required: [type, title]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
~~~

**Đây là OpenAPI minh họa**, chưa mô tả đủ mọi error schema, header và operation lifecycle. `code` là extension member của API, không phải member bắt buộc của RFC 9457.

### 25.1. OpenAPI không thể liệt kê mọi network exception bằng status

Một read timeout ở client có thể xảy ra **mà không có HTTP response**; không thể đơn giản thêm `"599": Client timeout` như response chuẩn của server và coi vấn đề đã được giải quyết. Nên mô tả **SDK exception model và recovery behavior** trong tài liệu ngoài schema OpenAPI.

### 25.2. Phần semantics cần văn bản và tests

OpenAPI cho biết có header Idempotency-Key, nhưng **không tự bảo đảm atomicity**, TTL, payload matching hoặc thời điểm một operation được coi accepted. Những điều này cần doc và contract/integration tests.

### 25.3. Problem Details cần test chính xác

Ví dụ:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.net/problems/idempotency-conflict",
  "title": "Khóa idempotency được dùng cho payload khác",
  "status": 409,
  "code": "IDEMPOTENCY_KEY_REUSED"
}
~~~

Test response status/body phải nhất quán, mã lỗi ổn định, không chứa stack trace/credential/PII; client không nên parse text `title` để quyết định retry.

## 26. Bảo mật trong kiểm thử lỗi mạng và đối soát

Lỗi mạng có thể làm nhiều lớp bảo vệ bị “nới tạm” trong debug. Test cần xác minh **khả năng phục hồi không đánh đổi xác thực và phân quyền**.

### 26.1. Token, TLS và retry

- Không tắt certificate validation khi gặp TLS handshake error.
- Không tự gửi token qua host khác vì DNS/redirect fallback.
- Nếu 401 do token hết hạn, chỉ refresh credential theo policy rồi retry có giới hạn.
- Nếu 403 do thiếu scope/tenant, không thử tăng quyền hoặc đoán resource ID.
- Không log raw `Authorization`, Cookie, API key hoặc webhook HMAC secret vào trace.

### 26.2. Tenant isolation trong idempotency và lookup

Test:

~~~text
Given:
  tenant A uses idempotency key "K"
  tenant B also uses idempotency key "K"

When:
  A and B perform authorized independent operations

Then:
  no cross-tenant collision outside the declared key scope
  A cannot inspect B operation via key/business reference
  B cannot read A result or secret metadata
~~~

Nếu contract quy định key global thì phạm vi phải được thiết kế khác, nhưng **không được trả kết quả của tenant B cho A chỉ do trùng key**.

### 26.3. Không biến test hooks thành endpoint tấn công

Fault injection endpoints, fake credentials và API để đọc internal DB state phải được hạn chế đúng test environment, không đưa vào môi trường công khai một cách tình cờ.

### 26.4. Privacy trong quan sát kết quả UNKNOWN

Một trace có thể cần `requestId`, `operationId`, `clientId`, `errorCategory` và status, nhưng không cần raw payload thanh toán, số thẻ, địa chỉ hay dữ liệu người dùng. **Sử dụng synthetic data và redaction** trong artifacts test.

## 27. Kiểm thử hiệu năng, backpressure và retry storm

Khi một downstream chậm, clients có thể retry và làm nó chậm hơn. Thử nghiệm chỉ một request không thấy được tác động này.

### 27.1. Mô hình tải minh họa

~~~text
Normal traffic: 100 requests/s
Downstream p99 latency: 500 ms
During fault: latency rises to 8 s
Client timeout: 3 s
Client retries: 3 attempts without jitter
Potential request attempts: up to ~300 requests/s
~~~

Đây là một mô hình đơn giản, không phải kết quả đo. Trong thực tế attempts có thể chồng lên nhau và retry của các tầng có thể nhân thêm tải.

### 27.2. Test có giới hạn an toàn

Thay vì đẩy tải không kiểm soát:

1. Tạo một workload synthetic có quota cố định.
2. Tăng latency downstream ở mức được phép.
3. Quan sát retry count, queue depth, concurrency, 429/503 và recovery time.
4. Kiểm tra backoff+jitter/circuit breaker giới hạn tải.
5. Khôi phục downstream và đo hệ thống có hồi phục không.
6. Xác minh không tồn tại business duplicates hoặc stuck operations sau sự cố.

### 27.3. SLO và deadline

Một server trả 200 sau 30 giây có thể là “thành công” trong log backend nhưng **client đã timeout ở giây thứ 5**. Bài kiểm thử chất lượng cần nhìn qua **client-perceived outcome** và sự khớp với deadline/cam kết API.

### 27.4. Retry queues cần tránh dồn tải khi phục hồi

Nếu hàng nghìn jobs cùng được phát lại ngay khi downstream trở lại, có thể gây đợt quá tải thứ hai. Test cần có jitter, rate limiting, batch size, fairness và priority khi cần.

## 28. Observability: kết nối request attempt với business operation

Một test lỗi mạng muốn phân tích rõ cần dữ liệu ở **nhiều lớp**:

~~~text
HTTP attempt:
  requestId = req-901
  transportOutcome = READ_TIMEOUT
  observedHttpStatus = none

Business operation:
  operationId = op-701
  idempotencyKeyHash = [redacted/hashed reference]
  businessOutcome = SUCCEEDED
  orderId = ord-501

Client reconciliation:
  intentId = partner-a-781
  knowledgeState = UNKNOWN -> SUCCEEDED
~~~

Không ghi raw idempotency key nếu key có nguy cơ được sử dụng như một tín hiệu nhạy cảm; dùng mã tham chiếu/hàm băm theo chính sách.

### 28.1. Metrics hữu ích

| Metric | Điều nó giúp đo |
| --- | --- |
| DNS/connect/TLS/read/write errors | Lỗi ở tầng nào chiếm ưu thế |
| Gateway 502/503/504 rates | Upstream/proxy có vấn đề không |
| Client unknown outcome rate | Bao nhiêu mutation phải đối soát |
| Reconciliation success/latency | Tìm lại kết quả mất bao lâu |
| Duplicate prevention hits | Bao nhiêu attempts được dedup |
| Retry attempts per intent | Có retry amplification không |
| Retry budget exhaustion | Có phải hệ thống dừng đúng hạn |
| 429 and Retry-After adherence | Client có tôn trọng rate limit |
| Business side effects per intent | Bất biến không tạo trùng |
| Stuck operation age | Có job PENDING/RUNNING quá lâu |
| Queue redelivery/inbox duplicates | Event/worker có xử lý an toàn |
| Compensation backlog | Có side effect phải xử lý bù trừ |
| p95/p99 latency and recovery | Lỗi có làm vượt deadline không |

### 28.2. Structured log ví dụ

~~~json
{
  "event": "api.client.reconciliation.completed",
  "requestId": "req-901",
  "operationId": "op-701",
  "clientApplication": "partner-a-orders",
  "transportOutcome": "READ_TIMEOUT",
  "observedHttpStatus": null,
  "businessOutcome": "SUCCEEDED",
  "recoveryMethod": "LOOKUP_BY_CLIENT_REFERENCE",
  "retryCount": 0
}
~~~

`observedHttpStatus=null` cho thấy client **không nhận HTTP response**. Không ghi 504 giả cho một timeout chỉ do SDK gây ra.

### 28.3. Không suy ra consistency từ thứ tự log

Trong hệ thống phân tán, clock skew và buffering có thể làm log đến khác thứ tự. Dùng **correlation IDs, event sequence/version và transaction evidence** khi xác định side effect thực tế.

## 29. Tình huống xuyên suốt: thanh toán đơn hàng với response bị mất

Một hệ thống A gọi dịch vụ thanh toán B để **thu tiền**. Đây là trường hợp rủi ro cao: retry thiếu kiểm soát có thể gây **double charge**.

### 29.1. Hợp đồng minh họa

~~~http
POST /v1/payments HTTP/1.1
Host: payments.example.net
Authorization: Bearer <access-token>
Idempotency-Key: pay-tenant-a-order-781
Content-Type: application/json

{
  "merchantReference": "partner-a-781",
  "amountMinor": 150000,
  "currency": "VND"
}
~~~

Response thành công minh họa:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/payments/pay-501

{
  "paymentId": "pay-501",
  "status": "SUCCEEDED",
  "merchantReference": "partner-a-781"
}
~~~

`amountMinor` và đơn vị nhỏ nhất là **quy ước của API ví dụ**, không phải quy tắc chung cho mọi loại tiền; số 150000 phải được diễn giải theo contract thanh toán thực tế.

### 29.2. Lỗi sau provider commit

~~~mermaid
sequenceDiagram
    participant A as Merchant A
    participant B as Payment API B
    participant P as Processor
    participant DB as Payment DB
    A->>B: POST /payments + key K
    B->>P: Charge với external idempotency/reference
    P-->>B: Charge accepted, id pay-501
    B->>DB: COMMIT SUCCEEDED + external reference
    DB-->>B: COMMIT OK
    B--xA: Response 201 bị drop
    Note over A: A thấy READ_TIMEOUT
    A->>B: GET payment outcome by merchantReference/key
    B-->>A: SUCCEEDED pay-501
~~~

B phải dùng contract idempotency/lookup phù hợp với processor thật; một DB local duy nhất không bảo đảm bên ngoài không charge trùng nếu call outbound được gửi lại với intent khác.

### 29.3. Bộ ca thử minh họa

| Test | Lỗi chèn | Oracle |
| --- | --- | --- |
| PAY-01 | DNS fail trước HTTP | Không có request thanh toán của attempt đó |
| PAY-02 | Write timeout sau proxy buffer | Không kết luận chưa charge; đối soát |
| PAY-03 | Processor chấp nhận charge rồi B timeout | Không double-charge khi B retry/lookup |
| PAY-04 | B commit rồi response 201 mất | A có UNKNOWN rồi tìm lại pay-501 |
| PAY-05 | A retry cùng key + body | Một charge theo intent |
| PAY-06 | A retry cùng key + amount khác | Conflict, không charge thêm |
| PAY-07 | Hai POST cùng key đồng thời | Một charge/operation theo contract |
| PAY-08 | GET lookup replica lag trả 404 | A không tạo intent mới ngay |
| PAY-09 | Processor trả unknown trong 20 phút | A pending/escalation, không báo thất bại giả |
| PAY-10 | Webhook SUCCEEDED gửi lại | A không ghi nhận thanh toán hai lần |
| PAY-11 | HTTP 429 khi A đối soát | A backoff, không gây flood |
| PAY-12 | Tenant B đoán merchantReference của A | Không tiết lộ payment của A |

### 29.4. Khi test phát hiện thiếu idempotency

Nếu processor không hỗ trợ idempotent external charge và B không có cách đối soát sau timeout, **đó là khoảng trống thiết kế cần làm rõ**, không thể sửa hoàn toàn bằng client retry policy. Có thể phải thiết kế **business reference duy nhất, trạng thái trung gian, quy trình đối soát và manual review**.

### 29.5. Kết quả test phải phản ánh giới hạn thực

Không yêu cầu một hệ thống cuối cùng “bảo đảm exactly once toàn cục” chỉ nhờ queue hoặc header. Hãy xác định **phạm vi bảo đảm**, đặc biệt ở ranh giới giữa B và processor, rồi kiểm thử từng side effect và trạng thái cần phục hồi.

## 30. Ma trận kiểm thử chấp nhận tổng hợp

Ma trận sau là điểm khởi đầu cho một API tích hợp có mutation, status lookup và retry. Mỗi ô cần được điều chỉnh theo contract thật.

| ID | Kịch bản | Bằng chứng chấp nhận |
| --- | --- | --- |
| N-01 | DNS NXDOMAIN | Không có HTTP status giả; error phân loại đúng |
| N-02 | DNS timeout | Attempts/budget có giới hạn |
| N-03 | TCP connect refused | Không parse response không tồn tại |
| N-04 | TLS certificate invalid | Không tắt verify/không retry vô hạn |
| N-05 | Request upload bị cắt ở 30% | Không commit batch hoàn chỉnh sai |
| N-06 | Client write timeout sau proxy buffer | Không suy ra server chưa nhận body |
| N-07 | Server nhận body nhưng fail validation | 400/422, không retry nguyên body |
| N-08 | DB fail trước commit | Không có side effect commit sai |
| N-09 | DB commit nhưng response mất | UNKNOWN rồi reconcile ra outcome |
| N-10 | Response 201 bị truncate | Không parse partial body thành order hoàn chỉnh |
| N-11 | Read timeout với POST | Không tạo intent mới mù |
| N-12 | 504 từ gateway sau backend commit | Client đối soát, không tạo trùng |
| N-13 | Proxy log 499 | Không coi như HTTP status client nhận |
| N-14 | HTTP 408 | Phân loại khác client read timeout |
| N-15 | HTTP 425 trong early data policy | Không retry unsafe request theo cách vi phạm replay policy |
| N-16 | HTTP 429 + Retry-After seconds | Không retry trước thời gian cho phép |
| N-17 | HTTP 429 + Retry-After HTTP-date | Parse đúng, xét clock/deadline |
| N-18 | Retry-After malformed | Fallback an toàn, không overflow |
| N-19 | HTTP 503 sau quá tải | Retry/backoff/limit phù hợp |
| N-20 | HTTP 401 expired credential | Refresh theo policy, không lộ token |
| N-21 | HTTP 403 thiếu quyền | Không retry xin quyền trái phép |
| N-22 | HTTP 409 business conflict | Client sửa/tra cứu theo error code |
| N-23 | HTTP 412 stale ETag | GET lại, không overwrite lost update |
| N-24 | HTTP 422 validation | Không retry vô hạn cùng input |
| N-25 | PUT retry với ETag cũ | Không suy ra attempt đầu thất bại từ 412 |
| N-26 | DELETE 204 rồi retry nhận 404 | Đánh giá target state theo contract |
| N-27 | POST cùng key/body tuần tự | Một business effect |
| N-28 | POST cùng key/body đồng thời | Một effect dù race |
| N-29 | Cùng key khác body | Conflict, không ghi đè |
| N-30 | Key trùng giữa tenant | Không rò dữ liệu/collision ngoài scope |
| N-31 | Key gần hết TTL | Hành vi trong retention đúng policy |
| N-32 | Worker restart giữa key reservation và commit | Không mất/nhân business effect |
| N-33 | Reconcile GET trả 404 vì lag | Không tự tạo intent mới ngay |
| N-34 | Reconcile endpoint cũng timeout | Pending verification có deadline |
| N-35 | GET status RUNNING lâu | Poll có giới hạn, không nhân POST |
| N-36 | 202 Accepted nhưng chưa SUCCEEDED | Không báo thành công giả |
| N-37 | Client abort sau COMMIT | Không gán CANCELLED giả |
| N-38 | Cancel request và complete race | Một terminal outcome theo state machine |
| N-39 | Webhook ack 204 bị mất | Sender retry, receiver dedup |
| N-40 | Webhook version thấp đến trễ | Không rollback state mới |
| N-41 | Queue message redelivery | Không nhân external side effects |
| N-42 | Retry đồng thời qua SDK/gateway | Không vượt request budget |
| N-43 | Circuit breaker mở | Không flood downstream |
| N-44 | Backoff bị cancel giữa chừng | Không gửi attempt sau cancel |
| N-45 | Overall deadline hết | Dừng network attempts, không giả outcome |
| N-46 | Payment processor charge rồi timeout | Lookup/idempotency tránh double charge |
| N-47 | Problem Details chứa PII/token | Test fail, response phải an toàn |
| N-48 | GET operation bằng tenant khác | 403/404 theo policy, không lộ state |
| N-49 | Crash sau outbox commit trước gửi event | Event còn để xử lý lại |
| N-50 | Cache stale status sau success | Client xử lý consistency và retention theo contract |
| N-51 | Polling/retry trong tải cao | 429/backoff và recovery, không retry storm |
| N-52 | Dữ liệu test/dedup còn từ run trước | Test isolation và cleanup chính xác |
| N-53 | Timeout sau response headers trước body | Không coi 201 như đủ dữ liệu nếu body bắt buộc |
| N-54 | Client đổi idempotency key khi retry | Test phát hiện nguy cơ intent mới |
| N-55 | Operation hoàn tất nhưng lookup retention hết | Client dùng business lookup/escalation theo policy |

### 30.1. Tránh biến ma trận thành kiểm thử “chạy cho có”

Mỗi test cần **fault point xác định, khả năng thu thập bằng chứng và pass/fail rõ**. Nếu fault injector không chắc response đã bị drop sau COMMIT hay trước COMMIT, test không thể chứng minh invariant tương ứng.

### 30.2. Ghi nhận cả negative guarantees

Một ca đạt không chỉ vì tìm thấy order; còn phải chứng minh **không xuất hiện order thứ hai**, không double-charge, không leak dữ liệu, không có background retry vô hạn.

## 31. CI pipeline: chạy những kiểm thử nào ở mức nào?

Một pipeline thực dụng:

~~~text
Pull Request:
  - Retry classification unit tests
  - Retry-After/fake-clock tests
  - SDK consumer contract tests
  - Schema + error examples validation

Integration branch:
  - Client + API + DB/queue/fake downstream
  - Checkpoint fault injection
  - Idempotency concurrency tests
  - Read timeout after commit
  - Reconciliation/event dedup tests

Pre-release / sandbox:
  - Canary với SDK versions đang được hỗ trợ
  - Controlled gateway timeout tests
  - Load/retry amplification tests
  - Security/tenant isolation checks

Operational review:
  - Compare error/reconciliation metrics
  - Check runbooks, rollback, alerting and support contacts
~~~

### 31.1. Test nhanh trước, test nặng sau

Unit tests với fake clock có thể rất nhanh và deterministic. E2E/fault-injection tests chậm và nhiều thành phần hơn; nên chạy có lịch và gate phù hợp. Không có một mô hình pipeline chuẩn chung; quan trọng là **không bỏ qua failure behavior của mutation trước phát hành**.

### 31.2. Các consumer đang triển khai phải được đại diện

Một SDK mới nhất pass không chứng minh SDK cũ đang chạy ở đối tác cũng pass. Duy trì consumer test fixtures cho những version còn được hỗ trợ hoặc được sử dụng quan trọng.

### 31.3. Không dùng production secrets trong CI

Dùng tenant/test data riêng, service giả, credentials với quyền tối thiểu và secrets do môi trường test quản lý. Không log signature/token trong artifact hoặc test failure screenshots.

## 32. Xác định test PASS hay FLAKY trong tình huống bất đồng bộ

Một test có thể fail do **race trong test harness**, không hẳn do sản phẩm; cũng có thể “pass” vì chưa kích hoạt đúng cửa sổ lỗi.

### 32.1. Tiêu chí test đáng tin

- Biết **fault đã kích hoạt thành công tại checkpoint nào**.
- Có correlation giữa attempt, transaction và business intent.
- Có điều kiện chờ **theo sự kiện/trạng thái** thay vì sleep cố định.
- Có thời hạn test rõ và giải thích vì sao hết hạn.
- Có assertion trên state/side effects, không chỉ exception.
- Có cleanup/tách tenant/key giữa các runs.
- Seed jitter/clock nếu logic cho phép.
- Có traces để chẩn đoán khi fail.

### 32.2. Anti-pattern: sleep 100ms rồi giả định commit xong

~~~text
send POST
sleep(100ms)
close connection
assert order committed
~~~

Trên CI chậm, 100 ms có thể chưa tới COMMIT; trên máy nhanh, COMMIT đã xong. Test này **không ổn định và không kiểm soát fault timing**.

Thay thế:

~~~text
send POST
waitForCheckpoint(AFTER_COMMIT_BEFORE_RESPONSE)
dropResponseAtControlledProxy()
assertClientUnknown()
assertBusinessStateExactlyOnce()
~~~

### 32.3. Quarantine không đồng nghĩa bỏ qua lỗi

Nếu test flaky, nên ghi issue và điều tra nguyên nhân: harness không ổn định, race trong product hay phụ thuộc thời gian. Không mặc định tắt test quan trọng mãi vì nó “thỉnh thoảng đỏ”.

### 32.4. Kiểm thử eventual consistency có timeout nhưng không giả định kết quả tức thì

Dùng polling có deadline để chờ eventual state, cùng điều kiện dừng rõ. Nếu deadline hết, báo lỗi kèm các observation và timestamps. **Không thay thế bằng sleep vô hạn**.

## 33. Các ngộ nhận phổ biến

| Ngộ nhận | Điều đúng hơn |
| --- | --- |
| “Timeout nghĩa request thất bại và chưa có side effect.” | Server có thể đã COMMIT; client phải đối soát |
| “504 chứng minh backend không xử lý.” | Gateway timeout không mô tả kết quả upstream |
| “Client read timeout là HTTP 408.” | Client exception có thể không có HTTP status |
| “Proxy log 499 nghĩa client nhận 499.” | 499 không phải status HTTP chuẩn, có thể chỉ ở log |
| “Có 201 status line thì JSON body chắc chắn đầy đủ.” | Body có thể truncate sau headers |
| “Mọi lỗi mạng đều retry ngay.” | Phải xét safety, deadline, outcome và backoff |
| “GET không cần kiểm tra rate limits.” | GET retry/poll quá dày cũng gây quá tải |
| “PUT idempotent nên lần retry phải trả cùng code.” | Effect idempotent không đòi response y hệt |
| “POST có Idempotency-Key là tự chống trùng.” | Server phải triển khai atomic dedup và business constraints |
| “Request ID là idempotency key.” | Request ID cho attempt; key cho intent |
| “Cùng key nhưng payload khác vẫn nên thực hiện.” | Thường phải conflict theo contract |
| “Hai POST đồng thời ít gặp nên khỏi test.” | Race idempotency là lỗi cốt lõi |
| “404 sau lookup nghĩa POST chưa tới server.” | Replica lag/TTL/quyền có thể gây 404 |
| “202 nghĩa job đã hoàn tất.” | Chỉ được tiếp nhận để xử lý về sau |
| “GET status 200 nghĩa job SUCCEEDED.” | Có thể trả business status FAILED |
| “Client abort có thể rollback thanh toán.” | Abort transport không phải business cancellation |
| “Hết overall deadline nghĩa operation chắc chắn FAILED.” | Chỉ client ngừng chờ; server có thể tiếp tục |
| “Retry-After là milliseconds.” | Header dùng delay-seconds hoặc HTTP-date |
| “Jitter vô hạn là cách tốt tránh retry storm.” | Vẫn cần attempts/deadline/quota |
| “SDK retry 3 lần nghĩa downstream tối đa 3 attempts.” | Gateway/service có thể retry thêm |
| “Unit tests mock DB đủ chứng minh exactly once.” | Cần transaction/concurrency/external side effect tests |
| “Outbox đảm bảo webhook chỉ gửi đúng một lần.” | Delivery có thể lặp nếu ack mất |
| “Webhook 204 chứng minh nghiệp vụ receiver xong.” | Có thể mới persist inbox |
| “Test gặp timeout và exception như dự kiến là PASS.” | Còn phải xác minh business oracle |
| “Sleep vài ms giúp race test đáng tin.” | Cần checkpoint/barrier và controlled fault |
| “Chỉ cần CI chạy pass, không cần metrics.” | Production và consumer behavior có thể khác |
| “Log raw token/body giúp debug nhanh nên được phép.” | Privacy/security và phân quyền vẫn bắt buộc |
| “Nếu test flaky, cứ bỏ qua.” | Phải xác minh harness và bug concurrency thật |
| “Một ca test lỗi mạng bao phủ mọi giai đoạn.” | Trước/sau COMMIT tạo các kết quả khác nhau |

## 34. Câu hỏi tự kiểm tra

**Câu 1.** Client gửi POST, nhận read timeout. Có thể kết luận server chưa tạo đơn không?

**Trả lời:** Không. Request có thể đã commit và response bị mất. Cần trạng thái UNKNOWN và đối soát theo business ID/key.

**Câu 2.** Vì sao phải inject lỗi cả trước và sau COMMIT?

**Trả lời:** Vì cùng một timeout ở client có thể tương ứng không có side effect hoặc đã commit. Test cần chứng minh phục hồi đúng cả hai.

**Câu 3.** Khi GET operation trả HTTP 200 nhưng body có `status=FAILED`, test nên phân loại ra sao?

**Trả lời:** GET request thành công, business operation thất bại theo contract.

**Câu 4.** Tại sao một lỗi DNS trước khi kết nối không nên được gắn HTTP status 504?

**Trả lời:** Client chưa nhận HTTP response của server/gateway; đó là network exception, không phải HTTP status.

**Câu 5.** Nếu gateway trả 504 sau khi DB đã commit, client nên làm gì?

**Trả lời:** Đối soát bằng business ID/idempotency key hoặc operation ID trước khi retry mutation; không tạo intent mới mù.

**Câu 6.** Khi server trả 429 với `Retry-After: 30`, client có thể retry sau 5 giây do jitter không?

**Trả lời:** Không nếu contract yêu cầu tôn trọng ít nhất 30 giây. Jitter phải kết hợp với Retry-After đúng policy và overall deadline.

**Câu 7.** Test idempotency cùng key/body gửi tuần tự đã đủ chưa?

**Trả lời:** Chưa. Cần test concurrent attempts, payload khác, tenant scope, TTL, restart và external side effects.

**Câu 8.** Response 201 bị cắt giữa body có thể coi business thất bại không?

**Trả lời:** Không. Server có thể đã commit; client không đủ response để xác định, cần lookup.

**Câu 9.** Nếu lookup trả 404 ngay sau commit trên replica lagging thì client nên thế nào?

**Trả lời:** Không tự suy request ban đầu không được nhận. Thử lại tra cứu có giới hạn hoặc dùng nguồn nhất quán theo contract.

**Câu 10.** Tại sao cần fake clock và seeded randomness?

**Trả lời:** Để test Retry-After/backoff/jitter deterministically, nhanh và ít flaky hơn chờ thời gian thật.

**Câu 11.** Hai worker cùng nhận một event, làm sao test không double charge?

**Trả lời:** Dùng barrier để đồng thời xử lý, kiểm tra unique/idempotency/business state và số external charge ở fake processor.

**Câu 12.** Vì sao số HTTP attempts đúng 3 chưa chứng minh retry policy đúng?

**Trả lời:** Gateway và service có thể retry thêm, gây nhiều downstream attempts. Cần quan sát tổng số lời gọi và side effects.

**Câu 13.** Khi client bấm AbortController.abort() sau COMMIT, có được ghi CANCELLED không?

**Trả lời:** Không. Abort HTTP chỉ dừng phía client; hủy nghiệp vụ cần hợp đồng và xác nhận riêng.

**Câu 14.** Kết quả một test 504 đúng như mong đợi nhưng có hai đơn trong database có PASS không?

**Trả lời:** Không nếu contract yêu cầu một đơn theo một intent. Business invariant mới là oracle quyết định.

**Câu 15.** Tại sao không để fault-injection endpoint công khai trên production?

**Trả lời:** Nó có thể bị lạm dụng gây gián đoạn hoặc tiết lộ trạng thái; chỉ dùng trong phạm vi được bảo vệ/chủ động kiểm soát.

**Câu 16.** Nếu timeout trong lúc gọi payment processor, phía API đã ghi local FAILED, có đủ kết luận tiền chưa bị charge không?

**Trả lời:** Không. Processor có thể đã chấp nhận charge. Phải đối soát external reference và xác minh trước khi retry hoặc ghi kết quả cuối.

## 35. Checklist thiết kế và kiểm thử lỗi mạng

- [ ] Xác định rõ **HTTP attempt outcome**, **server execution outcome** và **business outcome**.
- [ ] Client có `UNKNOWN_OUTCOME/PENDING_VERIFICATION` khi mutation mất response.
- [ ] Có business ID/idempotency key/operation ID đủ để đối soát sau timeout.
- [ ] Thống nhất test oracle về **số side effects, transaction state và kết quả cuối**.
- [ ] Fault injection có checkpoint trước/after commit và sau external provider acceptance.
- [ ] Test DNS resolution, connect refused/timeout và TLS handshake failure.
- [ ] Test write timeout, partial request body và proxy buffering.
- [ ] Test response headers tới được nhưng body truncate.
- [ ] Test read timeout sau COMMIT và network reset sau COMMIT.
- [ ] Test phân biệt 408/429/500/502/503/504 với client exception không status.
- [ ] Không coi proxy 499 là HTTP status chuẩn mà client đã nhận.
- [ ] Đánh giá 425/early-data replay nếu công nghệ được dùng.
- [ ] Test cancel HTTP request không đồng nghĩa hủy business operation.
- [ ] Test overall deadline giới hạn attempts và backoff.
- [ ] Test retry safety riêng GET/PUT/DELETE/POST/PATCH theo contract.
- [ ] Test Retry-After dạng delay-seconds và HTTP-date, malformed và clock skew.
- [ ] Backoff và jitter được kiểm bằng fake clock/random deterministic.
- [ ] Có maxAttempts, retry horizon/budget và bảo vệ quá tải.
- [ ] Quan sát tổng retries tại SDK, gateway, API và downstream.
- [ ] Test cùng Idempotency-Key/body **tuần tự và đồng thời**.
- [ ] Test key trùng khác body, tenant scope, TTL và server restart.
- [ ] Business unique constraints và external provider idempotency được xác minh.
- [ ] Lookup 404 do eventual consistency không gây gửi lại intent mới bừa bãi.
- [ ] Test job `202 Accepted`, status RUNNING/FAILED và cancel race.
- [ ] Test queue redelivery, webhook duplicate/out-of-order và lost ack.
- [ ] Các terminal state không bị event cũ ghi đè.
- [ ] Test bảo mật TLS, token/scope, tenant isolation, error payload.
- [ ] Test lỗi trong tải cao nhưng có guardrails, tránh ảnh hưởng production ngoài ý muốn.
- [ ] Metrics/trace nối được request attempts với operation/business outcome.
- [ ] Không log raw bearer token, payment data, secret hoặc PII.
- [ ] Test harness có barrier/checkpoint, cleanup và bằng chứng fault đã kích hoạt.
- [ ] CI gồm unit/component/integration/consumer contract/E2E phù hợp.
- [ ] Kết quả PASS dựa trên business invariants, không chỉ status/error shape.
- [ ] Các test flaky được điều tra và xử lý, không chỉ bỏ qua.
- [ ] Có runbook escalation nếu sau timeout không thể xác minh kết quả.
- [ ] Hành vi phục hồi được tài liệu hóa trong API/SDK và được kiểm thử với consumer version thật.

## 36. Kết luận và tài liệu tham khảo

**Lỗi mạng, timeout và retry là một phần của hợp đồng tích hợp, không phải ngoại lệ nằm ngoài API design.** Với một mutation, client không nhận response có thể do request chưa tới, đang xử lý hoặc đã commit. Vì vậy trạng thái **UNKNOWN_OUTCOME** là một cách biểu diễn sự thiếu bằng chứng, không đồng nghĩa nghiệp vụ đã FAILED.

Một bộ kiểm thử đáng tin phải **chèn lỗi có kiểm soát tại từng ranh giới**, đặc biệt **sau COMMIT nhưng trước response**, rồi xác minh **business invariants và khả năng đối soát**. Cần kiểm tra thêm idempotency dưới concurrency, retry budgets, backoff+jitter, Retry-After, eventual consistency, cancellation, async jobs/webhooks, security/tenant isolation và tổng số lời gọi xuyên các tầng.

Kết quả của contract testing không nên chỉ là “nhận đúng HTTP status”. Kết quả đúng hơn là: **client diễn giải lỗi chính xác, không tạo side effects trùng, không kết luận sai trạng thái nghiệp vụ, có đường phục hồi khi mất phản hồi và không làm hệ thống quá tải trong sự cố**. Đó là nền tảng để đánh giá chất lượng một API phục vụ tích hợp hệ thống.

**Tài liệu tham khảo định hướng:** RFC 9110 (*HTTP Semantics*, method semantics, 202/408/409/412/503/504 và Retry-After); RFC 6585 (*Additional HTTP Status Codes*, gồm 429); RFC 8470 (*Using Early Data in HTTP*, gồm 425); RFC 9457 (*Problem Details for HTTP APIs*); OpenAPI Specification 3.1; JSON Schema 2020-12; RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); tài liệu nền tảng về idempotency, consumer-driven contract testing, transactional outbox/inbox, distributed transactions, exponential backoff và fault injection. **Tất cả URI, code, số lần retry, thời hạn, trạng thái và kịch bản trong bài là ví dụ học tập; cần xác minh với hợp đồng, bảo mật và môi trường vận hành thực tế trước khi áp dụng.**


