# Retry theo loại lỗi thay vì thử lại mọi thất bại

Retry có thể giúp một request vượt qua lỗi tạm thời, nhưng thử lại mọi thất bại thường làm hệ thống kém tin cậy hơn. Lỗi validation không tự biến mất khi gửi lại cùng payload; lỗi quyền truy cập cần sửa credential; một request ghi đã commit nhưng response bị mất có thể tạo giao dịch trùng nếu retry không có idempotency; và retry liên tục khi dependency quá tải có thể khuếch đại sự cố thành cascading failure.

Quyết định retry phải dựa trên **loại lỗi, trạng thái xử lý của thao tác, semantics của operation và ngân sách thời gian còn lại**. Cùng một HTTP status hoặc exception có thể cần cách xử lý khác nhau tùy endpoint và thời điểm lỗi. Mục tiêu không phải retry càng nhiều càng tốt, mà là chỉ retry khi có cơ sở kỹ thuật, có giới hạn và có thể chứng minh kết quả cuối cùng.

Bài học này thuộc chương **Timeout và retry** của module **kiểm thử độ tin cậy**, tập trung vào **Retry theo loại lỗi thay vì thử lại mọi thất bại**. Nội dung hướng dẫn phân loại lỗi transient/permanent/ambiguous, quyết định theo điểm xảy ra lỗi, xử lý HTTP/gRPC và lỗi mạng, dùng idempotency, deadline, backoff, jitter, retry budget và circuit breaker. Các kịch bản kiểm thử sẽ xác minh SLI/SLO, dữ liệu, tải dependency và khả năng phục hồi sau lỗi.

## 1. Retry là quyết định có điều kiện

Retry là việc gửi lại một operation sau khi attempt trước không hoàn tất theo cách caller mong đợi. Nhưng caller không phải lúc nào cũng biết attempt trước đã thực sự thất bại.

Có ba trạng thái cần phân biệt:

- **Known not executed:** có bằng chứng thao tác chưa được thực thi. Có thể retry nếu lỗi thuộc nhóm tạm thời và còn deadline.
- **Known failed without commit:** thao tác đã chạy nhưng chắc chắn không tạo side effect bền vững. Có thể retry nếu policy cho phép.
- **Outcome unknown:** caller mất response hoặc timeout sau khi gửi request; server/dependency có thể đã commit. Cần tra cứu trạng thái hoặc dùng idempotency trước khi gửi lại.

Một HTTP timeout không tự chứng minh server chưa xử lý. Một connection reset cũng không luôn có nghĩa request chưa tới server. Quyết định retry phải xem request đã được gửi đến đâu và operation có thể được lặp an toàn không.

### 1.1. Mục tiêu của retry

Retry có thể phục vụ các mục tiêu:
- Vượt qua packet loss hoặc lỗi kết nối ngắn.
- Thử lại khi dependency tạm thời unavailable.
- Tuân thủ quota bằng cách chờ theo Retry-After.
- Khôi phục sau failover hoặc chuyển endpoint.
- Xử lý conflict có thể giải quyết bằng cách đọc lại state.
- Tăng khả năng hoàn tất một operation idempotent trong deadline.

Retry không thể:
- Sửa payload sai.
- Tự cấp quyền truy cập còn thiếu.
- Làm một dependency không có capacity trở nên khỏe.
- Biến operation không idempotent thành an toàn.
- Xác định kết quả của một commit đã xảy ra nhưng response bị mất.
- Thay thế circuit breaker, backpressure hoặc load shedding.

## 2. Phân loại lỗi trước khi quyết định retry

Một taxonomy thực tế nên phân loại lỗi theo khả năng tự hồi phục và mức độ chắc chắn về side effect.

### 2.1. Lỗi transient

Lỗi transient có thể tự biến mất sau một khoảng ngắn hoặc sau khi điều kiện hệ thống thay đổi.

Ví dụ:
- Connection refused trong lúc service khởi động hoặc endpoint chuyển đổi.
- Temporary DNS resolution failure.
- Connection reset trước khi request được gửi.
- HTTP 502/503/504 trong một sự cố ngắn, nếu operation có semantics retry an toàn.
- HTTP 429 khi quota có thể được phục hồi và server cung cấp hướng dẫn chờ.
- Database failover tạm thời làm connection cũ bị đóng.
- gRPC UNAVAILABLE khi service đang chuyển node.
- Một số serialization/deadlock conflict có thể retry sau khi transaction rollback hoàn toàn.

Transient không có nghĩa chắc chắn retry được. Vẫn phải xét operation, side effect, deadline, retry budget và tín hiệu quá tải.

### 2.2. Lỗi permanent hoặc deterministic

Lỗi permanent thường không được giải quyết bằng cách gửi lại cùng request và cùng điều kiện.

Ví dụ:
- Payload không hợp lệ.
- Thiếu trường bắt buộc hoặc sai schema.
- Credential sai hoặc token hết hạn mà caller không thể tự refresh.
- Caller không có quyền thực hiện operation.
- Resource không tồn tại theo contract.
- Business rule từ chối thao tác.
- Giá trị vượt giới hạn nghiệp vụ.
- API version không hỗ trợ request.
- Signature hoặc checksum không hợp lệ.

Retry cùng input có thể chỉ tạo thêm tải và log. Cần sửa input, credential, quyền hoặc trạng thái nghiệp vụ trước khi thử lại.

### 2.3. Lỗi conflict cần thay đổi trạng thái trước khi retry

Một số lỗi không phải transient đơn giản cũng không hẳn permanent. Caller có thể cần đọc lại state, lấy version mới hoặc chạy lại business decision.

Ví dụ:
- HTTP 409 Conflict do resource đã được cập nhật.
- HTTP 412 Precondition Failed khi If-Match/version không còn đúng.
- Optimistic concurrency conflict.
- Database serialization failure.
- Deadlock victim sau khi transaction đã rollback hoàn toàn.

Cách xử lý thường là:
1. Xác định transaction trước đã rollback hay chưa.
2. Đọc lại state/version hiện tại.
3. Tính lại operation theo state mới.
4. Retry trong giới hạn và deadline.
5. Giữ logical operation ID và idempotency semantics phù hợp.

Không retry nguyên payload cũ nếu điều kiện nghiệp vụ đã thay đổi. Với conflict, retry phải có bước giải quyết conflict, không chỉ lặp request.

### 2.4. Lỗi outcome unknown

Đây là nhóm rủi ro cao nhất với operation có side effect.

Ví dụ:
- Caller gửi lệnh thanh toán; provider đã charge nhưng response bị mất.
- Database commit thành công; connection đứt trước khi client nhận ACK.
- Message consumer ghi dữ liệu xong nhưng chết trước khi ack; broker redeliver.
- Server tạo reservation rồi timeout ở tầng gateway.
- Request ghi được gửi qua proxy; proxy trả 504 nhưng backend vẫn tiếp tục xử lý.

Không gửi một operation mới ngay. Trước tiên:
- Tra cứu theo transaction ID hoặc operation ID.
- Gửi lại cùng idempotency key nếu endpoint cam kết deduplication.
- Đọc commit/audit record.
- Reconcile trạng thái ở hệ thống liên quan.
- Chỉ retry sau khi xác định attempt trước chưa tạo side effect hoặc thao tác lặp được bảo vệ.

## 3. Ma trận quyết định retry

| Loại lỗi | Ví dụ | Hành động khuyến nghị | Điều kiện bắt buộc |
|---|---|---|---|
| Validation | HTTP 400, schema sai | Không retry | Sửa request |
| Authentication | HTTP 401 | Refresh credential theo flow rồi thử lại nếu phù hợp | Có cơ chế refresh hợp lệ |
| Authorization | HTTP 403 | Không retry tự động | Quyền phải được thay đổi |
| Business rejection | Không đủ số dư, hết hàng | Không retry mù | Chờ trạng thái nghiệp vụ thay đổi |
| Not found | HTTP 404 | Thường không retry | Chỉ retry nếu contract cho eventual creation |
| Rate limit | HTTP 429 | Retry có chờ | Tuân thủ Retry-After, budget và deadline |
| Temporary unavailable | HTTP 503, gRPC UNAVAILABLE | Có thể retry | Operation an toàn, còn budget |
| Gateway failure | HTTP 502/504 | Phân loại theo điểm xử lý | Outcome có thể unknown |
| Connection failure trước send | DNS/connect refused trước khi gửi | Có thể retry | Còn deadline, giới hạn attempts |
| Connection loss sau send | Reset/timeout sau khi gửi | Kiểm tra outcome | Idempotency hoặc reconciliation |
| Version conflict | HTTP 409/412 | Đọc lại và tính lại | Không lặp state cũ |
| Deadlock/serialization abort | Database báo transaction rollback | Có thể retry transaction | Rollback chắc chắn, retry có backoff |
| Circuit open | Breaker đang OPEN | Không retry ngay | Chờ probe/half-open theo policy |
| Local overload | Bulkhead full, queue full | Thường từ chối hoặc backpressure | Không đẩy retry sang caller vô hạn |
| Unknown exception | Lỗi chưa phân loại | Không retry vô hạn | Log, triage và policy fallback |

Ma trận là điểm khởi đầu. Mỗi API cần ghi rõ semantics riêng. HTTP 500 không phải lúc nào cũng retry được; một số server có thể trả 500 sau khi side effect đã commit. HTTP 404 cũng có thể retry trong một hệ thống eventual provisioning nếu contract định nghĩa rõ thời gian tạo resource.

## 4. HTTP status không đủ để quyết định

Status code mô tả kết quả ở tầng HTTP, không luôn mô tả transaction state.

### 4.1. 4xx

- **400 Bad Request:** request sai; không retry cùng payload.
- **401 Unauthorized:** xác thực thất bại; có thể refresh token theo flow rồi thử lại một lần có kiểm soát.
- **403 Forbidden:** thiếu quyền; không retry tự động cùng identity.
- **404 Not Found:** thường là permanent theo request hiện tại; chỉ retry nếu tài nguyên có thể xuất hiện sau đó theo contract.
- **409 Conflict:** cần đọc lại trạng thái hoặc giải quyết conflict.
- **412 Precondition Failed:** precondition/version không còn đúng; refresh state trước khi retry.
- **422 Unprocessable Content:** dữ liệu hoặc business semantics không hợp lệ; thường không retry.
- **429 Too Many Requests:** tôn trọng Retry-After, quota và retry budget.

### 4.2. 5xx

- **500 Internal Server Error:** cần biết lỗi xảy ra trước hay sau side effect. Không mặc định an toàn.
- **502 Bad Gateway:** gateway không nhận được response hợp lệ từ upstream; upstream có thể đã xử lý request.
- **503 Service Unavailable:** có thể là overload, maintenance hoặc failover. Retry cần backoff, jitter và deadline.
- **504 Gateway Timeout:** gateway hết thời gian chờ; backend có thể vẫn đang chạy.

Một client không thể chỉ nhìn status code để suy ra backend đã commit hay chưa. Với write operation, transaction ID và idempotency là phần quan trọng của retry contract.

### 4.3. Header và metadata có ích

Có thể dùng:
- Retry-After: thời điểm hoặc số giây server yêu cầu chờ.
- Idempotency-Key: định danh ổn định cho logical operation.
- ETag/If-Match: version để bảo vệ conditional update.
- Request/operation ID: tra cứu kết quả.
- Deadline metadata: ngân sách thời gian còn lại.
- Error code có cấu trúc: phân biệt quota, overload, conflict và validation.

Không tự tạo header không có trong contract. Client và server phải thống nhất semantics, thời hạn lưu idempotency key và cách trả lại kết quả của request trùng.

## 5. Lỗi mạng: xác định request đã đi đến đâu

Lỗi mạng cần được phân loại theo giai đoạn.

| Giai đoạn | Ví dụ | Khả năng request đã được xử lý |
|---|---|---|
| DNS lookup | Không phân giải được hostname | Chưa gửi đến endpoint |
| TCP connect | Connection refused trước khi kết nối | Thường chưa gửi request |
| TLS handshake | Certificate/handshake failure | Thường chưa gửi HTTP payload |
| Request write | Socket reset trong lúc gửi | Có thể đã gửi một phần hoặc toàn bộ |
| Server processing | Client chờ response | Có thể đã commit |
| Response read | Response bị mất hoặc client timeout | Backend có thể đã hoàn tất |
| Proxy response | Gateway trả 502/504 | Upstream có thể vẫn đang chạy |

Các thư viện client có thể che giấu một phần chi tiết. Hãy kiểm tra error type, request write state, proxy behavior và telemetry server-side. Nếu không xác định được request đã tới đâu, xem outcome là unknown.

### 5.1. Connection refused và connection reset

Connection refused trước khi request được gửi thường là lỗi có thể retry nếu endpoint đang khởi động hoặc failover. Connection reset có thể xảy ra trước, trong hoặc sau khi gửi request; cần phân loại theo transport state.

Không gom tất cả exception như IOException, SocketException hoặc ECONNRESET vào một retry rule mà không xem operation semantics.

### 5.2. DNS và service discovery

DNS failure có thể transient trong lúc cập nhật record, nhưng cũng có thể do hostname sai hoặc cấu hình vĩnh viễn. Retry DNS với cùng hostname sai không giải quyết được. Nếu endpoint vừa failover, cần tôn trọng TTL và cơ chế service discovery; tránh retry dồn dập vào endpoint cũ.

## 6. gRPC và lỗi có cấu trúc

Với gRPC, status code giúp phân loại nhưng vẫn cần kết hợp semantics của method.

| gRPC status | Cách xem xét |
|---|---|
| INVALID_ARGUMENT | Không retry cùng input |
| UNAUTHENTICATED | Refresh credential nếu flow hỗ trợ |
| PERMISSION_DENIED | Không retry nếu quyền không đổi |
| NOT_FOUND | Thường không retry, trừ eventual resource creation |
| ALREADY_EXISTS | Tra cứu resource hoặc coi là kết quả idempotent nếu contract cho phép |
| ABORTED | Có thể retry transaction sau khi đọc lại state |
| FAILED_PRECONDITION | Sửa precondition trước |
| RESOURCE_EXHAUSTED | Backpressure; retry chỉ theo quota/resource policy |
| UNAVAILABLE | Có thể retry nếu operation an toàn |
| DEADLINE_EXCEEDED | Outcome có thể unknown nếu server đã xử lý |
| CANCELLED | Xác định ai cancel và side effect đã xảy ra chưa |
| INTERNAL | Phải xem method và server semantics; không retry mặc định |
| UNKNOWN | Không đủ thông tin; triage hoặc policy giới hạn |

gRPC service có thể khai báo retry policy theo method và status code. Không nên áp dụng cùng một policy cho cả read, write, streaming và transaction method. Với streaming RPC, retry có thể cần resume token, sequence number hoặc application-level checkpoint.

## 7. Retry theo loại operation

Cùng một lỗi có thể retry an toàn với read nhưng nguy hiểm với write.

### 7.1. Read-only operation

GET hoặc query thuần đọc thường có thể retry khi lỗi transient, miễn là:
- Request không có side effect ẩn.
- Còn deadline và budget.
- Stale read có được contract cho phép không?
- Retry có dồn tải vào replica đang yếu không?

Nếu API đọc có side effect như cập nhật last-access hoặc consume token, không coi nó là read-only chỉ vì dùng HTTP GET.

### 7.2. Idempotent write

Một operation idempotent có cùng tác động nghiệp vụ khi thực hiện nhiều lần với cùng identity và input.

Ví dụ:
- PUT đặt trạng thái resource thành một giá trị xác định.
- Conditional update theo version.
- Upsert có unique business key.
- Ghi một trạng thái đã xác định với idempotency key.

Idempotency phải được định nghĩa ở tầng nghiệp vụ và lưu trữ. Hai request cùng idempotency key nhưng payload khác nhau cần bị từ chối hoặc xử lý theo contract, không được âm thầm trả kết quả cũ cho input mới.

### 7.3. Non-idempotent write

Ví dụ:
- Charge một khoản tiền.
- Trừ tồn kho.
- Tạo một đơn hàng mới.
- Gửi email hoặc notification.
- Tăng counter bằng một lệnh increment.
- Phát hành một lần payout.

Không retry mù khi outcome unknown. Cần idempotency key, deduplication, transaction record hoặc reconciliation.

### 7.4. Transaction và workflow nhiều bước

Một workflow có thể có side effect ở nhiều service. Nếu bước 1 thành công và bước 2 timeout, retry toàn workflow có thể lặp bước 1.

Cần:
- Logical operation ID ổn định.
- State machine và checkpoint.
- Idempotency riêng cho từng side effect.
- Retry đúng bước thất bại nếu state cho phép.
- Reconciliation khi kết quả không rõ.
- Compensation nếu workflow cần bù trừ.

Không retry toàn bộ saga chỉ vì một bước cuối trả timeout.

## 8. Idempotency và deduplication

Idempotency cho phép client gửi lại cùng một logical operation mà server không tạo thêm side effect.

Một cơ chế thường gồm:
1. Client tạo idempotency key ổn định cho business operation.
2. Server ghi key cùng trạng thái xử lý.
3. Server bảo đảm key có uniqueness trong phạm vi phù hợp.
4. Nếu key đã hoàn tất, trả lại kết quả đã lưu.
5. Nếu key đang xử lý, trả trạng thái pending hoặc cho client truy vấn.
6. Nếu key được gửi lại với payload khác, áp dụng contract rõ ràng.
7. Key được giữ đủ lâu cho retry window và khả năng redelivery.

### 8.1. Idempotency record

Một record có thể gồm:
- Key hash.
- Logical operation ID.
- Payload hash.
- Processing state.
- Result/reference.
- Created/updated time.
- Expiry time.
- Version.

Key cần có scope rõ: theo tenant, endpoint, account hoặc business transaction. Nếu scope quá rộng, các operation độc lập có thể va chạm; nếu quá hẹp, retry qua instance khác có thể không được deduplicate.

### 8.2. Race giữa hai request cùng key

Hai request cùng key có thể đến hai instance đồng thời. Server cần atomic claim hoặc unique constraint để chỉ một request trở thành owner. Request còn lại phải đọc trạng thái của owner hoặc chờ theo deadline.

Chỉ lưu key trong local memory của process không đủ khi load balancing, restart hoặc failover. Deduplication state cần bền vững và có consistency phù hợp.

### 8.3. Thời hạn key

Nếu idempotency key hết hạn trước khi client retry hoặc broker redeliver, side effect có thể xảy ra lần nữa. Retention phải dài hơn:
- Client retry window.
- Queue redelivery window.
- Workflow recovery window.
- Thời gian reconciliation dự kiến.

Không giữ key vô hạn nếu chi phí storage lớn; cần chính sách archival hoặc compact phù hợp với audit requirement.

## 9. Retry budget và deadline tổng

Retry budget giới hạn tải phát sinh do retry. Deadline giới hạn thời gian còn lại để hoàn tất logical operation. Cả hai cần được áp dụng đồng thời.

### 9.1. Giới hạn attempt

Ghi rõ max_attempts có bao gồm lần đầu hay không. Ví dụ:
- max_attempts: 3 nghĩa là tối đa 3 lần gửi tổng cộng.
- max_retries: 3 thường nghĩa là 1 lần đầu cộng 3 lần retry, tổng cộng 4 attempts.

Không thống nhất semantics sẽ làm tải thực tế khác thiết kế.

### 9.2. Deadline propagation

Một request có deadline tổng 2 giây. Nếu attempt đầu dùng 1 giây, backoff 500 ms, attempt tiếp theo không thể tiếp tục dùng timeout 2 giây như request mới. Nó chỉ còn khoảng 500 ms, chưa kể overhead.

Mỗi hop nên:
- Nhận deadline hoặc remaining budget.
- Tính thời gian còn lại bằng monotonic clock.
- Không bắt đầu attempt mới nếu không còn đủ thời gian hữu ích.
- Tôn trọng cancellation.
- Ghi deadline remaining trong trace.

Timeout ở caller không tự hủy công việc phía server. Cần cancellation propagation hoặc trạng thái operation có thể truy vấn.

### 9.3. Retry budget theo dependency

Có thể giới hạn tỷ lệ retry trên request gốc trong một cửa sổ, hoặc giới hạn tổng retry in-flight. Nếu mỗi pod có budget độc lập, scale-out có thể làm tổng retry tăng theo số pod. Cần hiểu scope của budget: process, service, dependency hay toàn cụm.

Khi budget cạn:
- Từ chối retry mới.
- Trả lỗi có cấu trúc hoặc fallback.
- Ghi reason code.
- Giữ khả năng phục vụ request không cần dependency suy giảm.
- Tránh caller tự retry ngay lập tức mà không có budget.

## 10. Backoff, jitter và Retry-After

Retry ngay lập tức có thể làm hàng nghìn client đồng bộ và quay lại cùng lúc.

Exponential backoff tăng khoảng chờ sau mỗi attempt:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Full jitter chọn ngẫu nhiên khoảng chờ trong giới hạn:

\[
wait_n \sim U(0,d_n)
\]

Ví dụ:
- Base delay: 100 ms.
- Cap: 2 giây.
- Attempt 1: random 0–100 ms.
- Attempt 2: random 0–200 ms.
- Attempt 3: random 0–400 ms.

Jitter giảm đồng bộ retry nhưng không thay thế attempt limit, deadline hoặc retry budget.

### 10.1. Retry-After

Khi server trả 429 hoặc 503 kèm Retry-After, client cần:
- Parse đúng dạng số giây hoặc HTTP date theo contract.
- Không retry sớm hơn thời điểm server yêu cầu.
- Kiểm tra deadline còn đủ không.
- Áp dụng giới hạn tối đa để không giữ request vô hạn.
- Thêm jitter sau thời điểm được phép nếu nhiều client có thể đồng bộ.
- Không retry nếu operation không an toàn.

Nếu Retry-After vượt deadline của request, trả lỗi có kiểm soát hoặc chuyển sang asynchronous workflow; không giữ connection chờ vô hạn.

### 10.2. Backoff không nên giữ tài nguyên

Trong thời gian backoff, không nên giữ thread, database connection hoặc bulkhead permit nếu thiết kế không yêu cầu. Dùng scheduler/async delay hoặc đưa công việc vào queue có giới hạn. Nếu worker ngủ trong lúc giữ connection, retry policy có thể làm cạn chính tài nguyên cần phục hồi.

## 11. Phối hợp retry với circuit breaker và overload control

Retry có thể làm dependency quá tải hơn. Circuit breaker và admission control giúp ngăn caller tiếp tục gửi request khi dependency không thể phục vụ.

- **Circuit breaker:** mở khi dependency có dấu hiệu lỗi; ngăn các call tiếp theo trong thời gian nhất định.
- **Bulkhead:** giới hạn số request in-flight hoặc tài nguyên dành cho dependency.
- **Admission control:** từ chối sớm khi không còn capacity.
- **Backpressure:** điều tiết tốc độ producer theo consumer.
- **Load shedding:** bỏ hoặc từ chối workload không thiết yếu theo policy.
- **Retry budget:** giới hạn phần tải tăng thêm từ attempt.

Một lỗi circuit open thường không nên bị retry ngay ở tầng caller. Nếu tầng trên retry liên tục, breaker bị vô hiệu hóa về mặt tải.

Cần xác minh vị trí breaker so với retry wrapper vì nó quyết định breaker quan sát từng attempt hay kết quả cuối của toàn chuỗi. Ghi rõ semantics thực tế của thư viện.

## 12. Lỗi failover và chuyển endpoint

Failover thường làm connection hiện tại mất hiệu lực hoặc endpoint cũ không còn nhận request. Retry có thể cần thiết nhưng phải phân biệt read và write.

### 12.1. Read sau failover

Read-only request có thể được gửi lại tới endpoint mới nếu:
- Discovery trả endpoint hợp lệ.
- Read consistency contract được giữ.
- Replica mới đã đủ dữ liệu hoặc stale read được cho phép.
- Còn deadline.
- Không retry vào endpoint cũ đã bị loại.

### 12.2. Write sau failover

Với write:
- Connection reset có thể xảy ra sau khi primary đã commit.
- Gateway có thể trả 504 trong khi primary vẫn xử lý.
- Client có thể chưa biết leader mới đã nhận operation chưa.
- Replication lag có thể khiến read sau write thấy dữ liệu cũ.
- Stale writer có thể vẫn chạy sau khi quyền đã chuyển.

Cần idempotency key, transaction ID, fencing/term và reconciliation. Không gửi cùng một write sang primary mới với một operation ID mới chỉ vì connection cũ mất.

### 12.3. Kiểm tra retry sau failover

Đo:
- Số attempt trên primary cũ và mới.
- Logical operation ID và idempotency key.
- Commit position trước/sau failover.
- Request có được xử lý hai lần không.
- Acknowledged writes có còn không.
- Retry delay và thời gian phát hiện endpoint mới.
- RTO và stable recovery window.

## 13. Những trường hợp không nên retry tự động

Không retry tự động khi:
- Input hoặc schema không hợp lệ.
- Credential sai và không có refresh flow.
- Authorization bị từ chối.
- Business rule từ chối.
- Resource không tồn tại theo contract.
- Operation không idempotent và outcome unknown.
- Circuit breaker OPEN hoặc bulkhead full mà policy yêu cầu từ chối.
- Deadline đã hết.
- Retry budget đã cạn.
- Lỗi không được phân loại và không có policy rõ.
- Thao tác cần người dùng hoặc hệ thống khác thay đổi trạng thái trước.

Có thể chuyển các trường hợp này sang:
- Trả lỗi rõ ràng cho caller.
- Yêu cầu sửa input hoặc quyền.
- Đưa vào reconciliation queue.
- Trả trạng thái pending có thể truy vấn.
- Chuyển sang dead-letter queue nếu message không thể xử lý.
- Mở incident nếu lỗi phản ánh sự cố hệ thống.

Không retry không có nghĩa bỏ qua lỗi. Cần ghi nhận, hiển thị và xử lý theo contract.

## 14. Xây dựng retry policy theo dependency và operation

Một policy nên được định nghĩa theo cặp dependency-operation, không chỉ theo exception class toàn cục.

Ví dụ:
- GET inventory: retry UNAVAILABLE tối đa hai attempts, nếu còn deadline.
- POST reserve: retry chỉ với idempotency key và deduplication bền vững.
- POST payment: outcome unknown phải tra cứu provider trước; không tạo key mới.
- UPDATE account: conflict cần đọc lại version và tính lại; không lặp payload cũ.
- PUBLISH message: dùng outbox/inbox hoặc producer idempotence để xử lý kết quả publish không rõ.
- DELETE resource: chỉ retry nếu semantics idempotent và response contract xác định.

Policy cần ghi:
- Error classifier.
- Operation type.
- Retryable error codes.
- Non-retryable error codes.
- Unknown outcome behavior.
- Attempt limit.
- Per-attempt timeout.
- Total deadline.
- Backoff/jitter.
- Retry budget.
- Idempotency requirements.
- Circuit breaker/bulkhead behavior.
- Logging/metrics.
- Fallback hoặc terminal action.

### 14.1. Mẫu policy trung lập

~~~yaml
retry_policy:
  dependency: inventory-api
  operation: reserve-stock

  classification:
    retryable:
      - connect_refused_before_send
      - dns_temporary_failure
      - http_429_with_retry_after
      - http_503
      - grpc_unavailable
    non_retryable:
      - validation_error
      - authentication_error
      - authorization_error
      - business_rejection
    outcome_unknown:
      - timeout_after_request_send
      - connection_reset_after_send
      - gateway_timeout_after_upstream_dispatch

  safety:
    idempotency_key_required: true
    stable_logical_operation_id: true
    lookup_before_retry_when_unknown: true

  limits:
    max_attempts: 3
    per_attempt_timeout_ms: 400
    total_deadline_ms: 1500
    retry_budget_percent: 10

  backoff:
    strategy: exponential
    initial_delay_ms: 80
    max_delay_ms: 300
    jitter: full
    respect_retry_after: true

  overload:
    circuit_breaker: enabled
    bulkhead_max_in_flight: 30
    queue_limit: 0
    exhausted_budget_action: reject_with_reason

  observability:
    record_error_class: true
    record_attempt_number: true
    record_deadline_remaining: true
    record_idempotency_reference: true
~~~

Các giá trị chỉ minh họa. max_attempts, timeout, retry budget, queue limit và retryable codes phải dựa trên SLO, capacity và semantics thật của dependency.

## 15. Kịch bản kiểm thử phân loại lỗi

Một test tốt phải chứng minh cả hai điều:
1. Lỗi được retry khi policy cho phép.
2. Lỗi không được retry khi retry không thể giúp hoặc không an toàn.

### 15.1. Lỗi validation và business rejection

- Gửi payload thiếu field.
- Gửi giá trị ngoài giới hạn.
- Gửi request không có quyền.
- Gửi operation vi phạm business rule.
- Xác minh attempt count bằng một.
- Xác minh không có retry ở client, proxy hoặc service mesh.
- Xác minh error reason được trả về và log đúng.

### 15.2. Lỗi transient trước khi gửi

- Làm endpoint từ chối TCP connect trước khi request được gửi.
- Inject DNS temporary failure.
- Khôi phục endpoint trong retry window.
- Xác minh client retry có giới hạn.
- Xác minh không có duplicate side effect.
- Đo thời gian hoàn tất và deadline.

### 15.3. Lỗi sau khi gửi nhưng trước response

- Cho server nhận và commit write.
- Làm mất response hoặc reset connection.
- Caller nhận timeout.
- Xác minh caller không tạo operation ID mới.
- Tra cứu transaction/idempotency record.
- Xác minh retry cùng key trả lại kết quả cũ hoặc trạng thái pending.
- Đối soát side effect đúng một lần.

### 15.4. Rate limit và Retry-After

- Dependency trả 429 kèm Retry-After.
- Xác minh client không retry sớm hơn.
- Xác minh jitter và retry budget.
- Cho Retry-After vượt deadline và kiểm tra client từ chối chờ vô hạn.
- Đo request rate tại dependency.

### 15.5. Dependency unavailable và circuit breaker

- Inject 503 trong một cửa sổ.
- Xác minh retry có giới hạn.
- Xác minh breaker mở theo policy.
- Xác minh caller không retry liên tục khi breaker OPEN.
- Khôi phục dependency.
- Xác minh half-open probe và traffic ramp-up không tạo burst.

### 15.6. Conflict và transaction abort

- Tạo optimistic version conflict.
- Tạo deadlock victim có kiểm soát trong database test.
- Xác minh transaction trước rollback hoàn toàn.
- Xác minh client đọc lại state trước retry.
- Kiểm tra logical operation hoàn tất đúng một lần.
- Đo conflict rate, retry count và lock wait.

## 16. Ma trận fault injection

| Kịch bản | Fault injection | Hành vi mong đợi |
|---|---|---|
| Validation error | Payload sai schema | Không retry |
| Credential expired | Token hết hạn | Chỉ refresh theo flow, không retry vô hạn |
| Authorization denied | Trả 403 | Không retry cùng identity |
| DNS transient | Tạm thời không phân giải hostname | Retry có giới hạn nếu còn deadline |
| Connect refused | Endpoint chưa listen | Retry theo backoff |
| Reset trước send | Đóng socket trước khi gửi payload | Retry nếu operation an toàn |
| Reset sau send | Đóng socket sau khi backend nhận request | Outcome unknown; tra cứu/idempotency |
| HTTP 429 | Trả quota response | Tuân thủ Retry-After |
| HTTP 503 | Dependency unavailable | Retry có budget; breaker bảo vệ |
| HTTP 504 | Gateway timeout | Không suy ra backend chưa commit |
| gRPC UNAVAILABLE | Failover hoặc node tạm unavailable | Retry theo method semantics |
| gRPC INVALID_ARGUMENT | Request sai | Không retry |
| Optimistic conflict | Version thay đổi | Đọc lại và tính lại |
| Database deadlock | Abort một transaction | Retry transaction sau rollback |
| Circuit OPEN | Dependency đang bị bảo vệ | Không retry ngay |
| Deadline exhausted | Caller hết thời gian | Dừng attempt mới và cancel khi phù hợp |
| Retry budget exhausted | Budget cạn | Từ chối/fallback theo policy |
| Failover giữa write | Primary đổi sau khi request gửi | Reconcile trước retry |

Chạy từng fault riêng trước. Sau đó có thể kết hợp dependency unavailable với peak load để kiểm tra retry amplification và resource isolation. Mỗi lần cần có target, duration, fault ID, Run ID và cleanup verification.

## 17. Metric và evidence cần thu thập

| Metric/evidence | Câu hỏi trả lời |
|---|---|
| Logical operation count | Có bao nhiêu nghiệp vụ gốc? |
| Attempt count theo hop | Mỗi nghiệp vụ tạo bao nhiêu lời gọi? |
| Retry ratio | Tỷ lệ tải phát sinh từ retry là bao nhiêu? |
| Error class count | Lỗi nào được retry hoặc từ chối? |
| Outcome unknown count | Có bao nhiêu operation chưa rõ commit? |
| Idempotency hit/miss | Retry có được deduplicate không? |
| Retry delay histogram | Backoff có được áp dụng đúng không? |
| Retry-After compliance | Client có chờ đủ không? |
| Deadline remaining | Attempt mới còn đủ thời gian không? |
| Circuit breaker state | Breaker có ngăn call khi dependency suy giảm? |
| Bulkhead in-flight/rejection | Tài nguyên có được giới hạn? |
| Dependency RPS/latency | Retry có làm dependency quá tải hơn? |
| Logical success rate | Bao nhiêu nghiệp vụ thực sự hoàn tất? |
| Duplicate side effect | Có operation nào thực hiện nhiều lần? |
| Recovery stable window | Dịch vụ ổn định khi nào sau khi gỡ fault? |

Không dùng attempt success rate làm SLI chính nếu nhiều attempt thuộc cùng một logical operation. Theo dõi logical success, latency end-to-end, error budget và side effect correctness.

### 17.1. Log fields

Mỗi attempt nên có:
- run_id, scenario_id.
- logical_operation_id, attempt_id.
- dependency, operation.
- error_class, error_code.
- request_sent_state hoặc transport phase nếu có.
- idempotency_reference đã giả danh.
- attempt_number, max_attempts.
- retry_delay_ms, retry_budget_remaining.
- deadline_remaining_ms.
- circuit_state, bulkhead_state.
- transaction/commit reference.
- result và outcome_known.

Không ghi secret, raw token hoặc thông tin thanh toán vào log. Dùng hash/reference an toàn cho idempotency key và transaction identifier.

## 18. Đánh giá kết quả theo SLI/SLO và phục hồi

Retry policy tốt cần đạt đồng thời:
- Request được retry đúng loại lỗi.
- Lỗi permanent không tạo attempt thừa.
- Outcome unknown được xử lý an toàn.
- Logical operation không tạo side effect trùng.
- Retry traffic nằm trong budget.
- Dependency không bị retry storm.
- Deadline và cancellation được tôn trọng.
- Các request không phụ thuộc vẫn tiếp tục phục vụ.
- Sau khi dependency phục hồi, traffic trở lại ổn định.

Đo:
- Error rate theo logical operation.
- p95/p99 end-to-end latency.
- Retry ratio và attempts per operation.
- Dependency saturation.
- Queue age và backlog.
- Circuit breaker open duration.
- Time to first successful operation after recovery.
- Stable recovery window.
- RTO và data reconciliation/RPO khi có failover.

Một request thành công sau retry không đủ chứng minh policy tốt nếu nó làm p99 vượt SLO hoặc tạo tải khiến các request khác thất bại.

## 19. Điều kiện đạt và điều kiện dừng

### Tiêu chí đạt

- Error classifier phân biệt transient, permanent, conflict và outcome unknown.
- Validation/auth/business errors không bị retry mù.
- Retryable errors chỉ được thử lại khi operation an toàn và còn budget.
- Write retry dùng idempotency hoặc reconciliation phù hợp.
- Conflict được giải quyết bằng cách đọc lại state/version.
- Retry-After, backoff, jitter và attempt limit được tôn trọng.
- Deadline propagation và cancellation hoạt động đúng.
- Circuit breaker, bulkhead và admission control giới hạn tải.
- Failover không tạo duplicate write hoặc stale side effect.
- Logical success rate, latency và retry ratio đáp ứng SLO.
- Sau khi gỡ fault, dependency và service đạt stable recovery window.
- Evidence đủ để truy vết từng logical operation và attempt.

### Điều kiện dừng

- Duplicate payment/order/reservation hoặc invariant violation.
- Retry vượt budget hoặc gây overload dây chuyền.
- Operation outcome unknown vượt safety limit.
- Deadline/cancellation không giải phóng tài nguyên.
- Circuit breaker không ngăn được retry storm.
- Dependency hoặc test environment vượt ngưỡng an toàn.
- Fault injector không gỡ được fault.
- Evidence bị thiếu đến mức không thể xác định side effect.

Dừng test trước khi sự cố lan ra ngoài scope. Không tiếp tục retry chỉ để đạt một response success khi dữ liệu hoặc tải đã ở trạng thái không an toàn.

## 20. Ví dụ: thanh toán timeout sau khi provider đã nhận request

Một client gửi POST /payments với logical operation ID pay-482. Payment provider nhận request và tạo authorization, nhưng response bị mất trên đường về. Client timeout.

Hành vi sai:
1. Client coi timeout là thất bại chắc chắn.
2. Tạo idempotency key mới.
3. Gửi payment lần nữa.
4. Provider tạo authorization thứ hai.

Hành vi an toàn:
1. Giữ nguyên logical operation ID và idempotency key.
2. Tra cứu trạng thái payment theo transaction reference.
3. Nếu provider xác nhận đã tạo authorization, trả lại kết quả đã lưu.
4. Nếu trạng thái đang pending, chờ/tra cứu theo deadline.
5. Nếu có bằng chứng request chưa được xử lý, retry cùng key theo contract.
6. Reconcile payment ledger trước khi kết thúc.

Test phải xác minh chỉ có một authorization cho logical operation, kể cả khi có nhiều attempts và response loss.

## 21. Ví dụ: 429 và Retry-After vượt deadline

Một dependency trả 429 với Retry-After: 5. Request của caller chỉ còn 2 giây deadline.

Client không nên giữ request chờ 5 giây rồi thử lại. Hành vi hợp lý có thể là:
- Trả lỗi rate-limited có thể retry sau.
- Chuyển công việc sang queue bất đồng bộ nếu contract hỗ trợ.
- Dùng fallback đã được phê duyệt.
- Từ chối sớm và ghi reason code.

Không bỏ qua Retry-After rồi retry ngay. Cũng không chờ vượt deadline chỉ để tuân thủ header. Policy cần cân bằng server instruction với caller deadline.

## 22. Những sai lầm thường gặp

- **Retry mọi exception:** validation và authorization không tự hồi phục.
- **Retry mọi 5xx:** backend có thể đã commit trước khi lỗi response.
- **Retry write không idempotent:** tạo side effect trùng.
- **Tạo idempotency key mới mỗi attempt:** deduplication mất tác dụng.
- **Không phân biệt retries với attempts:** tải thực tế bị tính sai.
- **Timeout độc lập ở từng tầng:** tổng deadline bị vượt.
- **Backoff cố định không jitter:** client retry đồng bộ.
- **Không tôn trọng Retry-After:** tiếp tục vượt quota.
- **Retry khi circuit OPEN:** breaker bị vô hiệu hóa bởi caller.
- **Ngủ trong lúc giữ connection/permit:** retry tự làm cạn tài nguyên.
- **Retry conflict với state cũ:** cùng một conflict lặp lại.
- **Retry toàn workflow:** side effect của các bước đã thành công bị lặp.
- **Coi timeout là rollback:** outcome unknown bị xử lý sai.
- **Không reconcile sau failover:** acknowledged write hoặc transaction bị mất/nhân đôi.
- **Chỉ đo attempt success:** che giấu logical operation thất bại.
- **Không giới hạn retry budget:** một dependency lỗi kéo sập các caller.

## 23. Checklist kiểm thử retry theo loại lỗi

- [ ] Đã phân loại lỗi transient, permanent, conflict và outcome unknown.
- [ ] Đã xác định request đã được gửi/commit đến đâu.
- [ ] Đã định nghĩa retry policy theo dependency và operation.
- [ ] Validation, authorization và business rejection không retry mù.
- [ ] 429/503 và Retry-After được xử lý đúng contract.
- [ ] 502/504/connection reset được xem xét theo khả năng upstream đã xử lý.
- [ ] gRPC status được ánh xạ theo semantics của method.
- [ ] Write operation có idempotency key ổn định hoặc reconciliation.
- [ ] Conflict yêu cầu đọc lại state/version trước khi thử lại.
- [ ] Attempt limit và retry budget có scope rõ.
- [ ] Deadline propagation, per-attempt timeout và cancellation được kiểm tra.
- [ ] Backoff có jitter và không giữ tài nguyên trong lúc chờ.
- [ ] Circuit breaker, bulkhead, admission control và backpressure phối hợp.
- [ ] Failover không tạo duplicate side effect hoặc stale write.
- [ ] Metrics tách logical operations khỏi attempts.
- [ ] Fault injection bao phủ lỗi trước send, sau send, sau commit và trước response.
- [ ] Có stop condition và cleanup verification.
- [ ] SLI/SLO, RTO/RPO và stable recovery window được xác minh.

## 24. Ghi nhớ

Retry chỉ phù hợp khi lỗi có khả năng hồi phục, operation có thể được lặp an toàn, caller còn deadline và hệ thống còn retry budget. Lỗi validation, quyền truy cập và business rejection thường cần sửa điều kiện; conflict cần đọc lại state; timeout sau khi gửi write cần xử lý như outcome unknown cho đến khi có bằng chứng.

Hãy phân loại theo error semantics và transport phase, giữ logical operation ID, dùng idempotency cho side effect, áp dụng attempt limit, deadline, backoff, jitter và retry budget. Phối hợp retry với circuit breaker, bulkhead và admission control để bảo vệ dependency. Kiểm thử cả trường hợp phải retry lẫn trường hợp tuyệt đối không nên retry; chỉ kết luận đạt khi dữ liệu đúng, logical operation hoàn tất theo contract và SLI/SLO cùng recovery evidence đáp ứng mục tiêu.
