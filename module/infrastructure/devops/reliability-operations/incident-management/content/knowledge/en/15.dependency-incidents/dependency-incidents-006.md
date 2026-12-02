# Kiểm soát retry để không làm trầm trọng thêm sự cố phụ thuộc

> **Chương:** Sự cố phụ thuộc  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

**Tình huống mở đầu.** Một nhà cung cấp thanh toán bắt đầu phản hồi chậm. Checkout có timeout 4 giây; SDK Payment Adapter tự retry hai lần; Checkout cũng retry hai lần; mobile client tự gửi lại khi người dùng chưa thấy kết quả. Trong vài phút, một ý định thanh toán tạo ra nhiều request tới PSP. Số 429 và 5xx tăng, connection pool cạn, p99 xấu hơn. Một số request đã được PSP chấp thuận nhưng ứng dụng không nhận được response trước deadline. Người dùng thử lại và có nguy cơ bị thu tiền hai lần.

Retry thường được thêm vào để vượt qua lỗi thoáng qua. Nhưng khi phụ thuộc đang chậm hoặc quá tải, **retry làm tăng tải đúng lúc hệ thống ít khả năng xử lý nhất**. Một retry không có ngân sách, không có deadline và không biết trạng thái side effect có thể biến một sự cố nhỏ thành retry storm, cascading failure hoặc sai lệch dữ liệu.

Trong **DEVOPS_INCIDENT_MANAGEMENT**, kiểm soát retry là một năng lực ứng phó: phát hiện retry amplification, phân cấp tác động, tổ chức Incident Command, điều tra nguồn lỗi, giảm tải an toàn, xác nhận trạng thái giao dịch và cải tiến runbook/postmortem. Mục tiêu không phải “retry càng ít càng tốt” trong mọi trường hợp, mà là **chỉ thử lại khi có lý do, còn thời gian, có khả năng thành công và không tạo tác dụng phụ trùng**.

**Kết quả học tập:** Sau bài này, người học có thể:

1. Giải thích semantics **at-most-once, at-least-once, effectively-once** và giới hạn của exactly-once.
2. Phân biệt lỗi **retryable, non-retryable, unknown outcome** theo phase, contract và operation type.
3. Phát hiện retry ở nhiều tầng và tính hệ số khuếch đại từ logical operation tới upstream attempts.
4. Thiết kế **overall deadline, per-attempt timeout, retry budget, backoff, jitter, max attempts và concurrency limit**.
5. Xử lý 429/Retry-After, 5xx, transport reset, timeout, gRPC status và lỗi xác thực đúng ngữ cảnh.
6. Dùng **idempotency key, operation ID, deduplication, status query và reconciliation** để bảo vệ side effects.
7. Phối hợp retry với circuit breaker, bulkhead, rate limit, load shedding và degraded mode.
8. Quản lý retry của queue/webhook/background jobs, DLQ, ordering và poison messages.
9. Đo retry amplification, retry success, duplicate outcomes, queue age và user SLI.
10. Điều phối xử lý retry storm trong Incident Command, truyền thông và postmortem không đổ lỗi.

## 1. Retry là gì và vì sao có thể nguy hiểm?

**Retry** là gửi lại một thao tác sau khi lần trước không hoàn thành theo kỳ vọng của caller. Lần đầu và những lần gửi lại có thể được gọi là **attempts**. Một **logical operation** là ý định nghiệp vụ ban đầu của người dùng hoặc hệ thống, ví dụ “thanh toán đơn hàng 123” hoặc “gửi thông báo xác nhận lịch hẹn”.

Điểm khác biệt rất quan trọng:

- Một logical operation có thể sinh **nhiều HTTP attempts**.
- Một HTTP attempt có thể đã đến provider dù client không nhận được response.
- Một response lỗi có thể xuất hiện **sau khi side effect đã xảy ra** hoặc do proxy tự tạo.
- Một retry có thể đi tới instance/provider khác và có kết quả khác.
- Số request tăng không đồng nghĩa số người dùng hay số nghiệp vụ tăng.

### 1.1. Retry giúp khi nào?

- Lỗi tạm thời và có xác suất tự hồi phục: connection reset ngắn, instance đang drain, một số 503 tạm thời.
- Một request **read-only/idempotent** có thể thực hiện lại mà không thay đổi trạng thái ngoài dự kiến.
- Còn đủ thời gian trong **overall deadline** để attempt tiếp theo có cơ hội hoàn tất.
- Upstream có capacity, quota và chính sách cho phép retry.
- Có thể phân loại lỗi và xác định operation trước chưa tạo side effect.

### 1.2. Retry gây hại khi nào?

- Upstream đã quá tải/chậm và mỗi retry làm tăng thêm concurrency.
- Nhiều tầng retry độc lập nhân số attempts.
- Retry tiếp tục sau khi user deadline đã hết, tạo công việc không còn giá trị.
- Operation có side effect nhưng không có idempotency hoặc status query.
- Retry 401/403 do credential/quyền sai, 400 do payload không hợp lệ, hoặc lỗi cấu hình không thể tự khỏi.
- Không tôn trọng 429/Retry-After, quota hay rate limits.
- Hàng đợi retry vô hạn khiến poison message chiếm worker và backlog.

**Nguyên tắc:** Retry là một phần của chính sách tải và tính đúng đắn dữ liệu, không chỉ là một tùy chọn HTTP client.

## 2. Phân biệt logical operation, attempt và outcome

| Khái niệm | Ý nghĩa | Ví dụ thanh toán |
| --- | --- | --- |
| **Logical operation** | Ý định nghiệp vụ duy nhất | Khách thanh toán đơn ORD-123 một lần |
| **Attempt** | Một lần gửi request tới dependency | SDK gửi authorize attempt 1, 2, 3 |
| **Provider reference** | ID provider gán cho request/giao dịch | PSP transaction reference |
| **Idempotency key** | Khóa để nhận diện cùng một ý định trong contract | Key gắn với operation ORD-123 |
| **Outcome** | Kết quả cuối được xác minh | Authorized, declined, failed definitively, pending/unknown |
| **Retry reason** | Lý do tạo attempt tiếp theo | Connect reset, 503, 429, timeout |

### 2.1. Ví dụ số liệu

Trong một phút:

- 1.000 logical checkout operations được khởi tạo.
- Adapter phát 2.400 attempts tới PSP.
- PSP trả 100 response 429.
- 60 logical operations còn UNKNOWN sau khi client timeout.
- 850 đơn hoàn tất đúng hạn.

Không thể nói “2.400 khách bị lỗi” hoặc “10% khách bị 429”. Một khách có thể tạo nhiều attempts; một logical operation có thể nhận 429 rồi cuối cùng thành công; một request timeout có thể đã được PSP xử lý.

### 2.2. Mẫu correlation

Một trace/log hữu ích liên kết:

**incident_id → business_operation_id → attempt_number → provider_request_reference → idempotency_key_reference → final_business_state**.

Giá trị nhạy cảm cần được bảo vệ hoặc tham chiếu tới kho có phân quyền. Không dùng raw user ID, token, card data hay idempotency secret làm metric label.

## 3. Semantics giao nhận và giới hạn “exactly once”

Retry luôn liên quan tới câu hỏi **một thao tác có thể được thực hiện bao nhiêu lần**.

| Semantics | Ý nghĩa khái niệm | Hệ quả |
| --- | --- | --- |
| **At-most-once** | Không thực hiện hơn một lần theo cơ chế đã định | Có thể mất thao tác nếu không có retry/recovery |
| **At-least-once** | Thử cho tới khi có xác nhận/điều kiện dừng | Có thể xử lý trùng nếu consumer không deduplicate |
| **Effectively-once** | Nhiều lần giao nhận nhưng side effect được khử trùng/ghi nhận an toàn theo key và state | Cần idempotency, durable state và reconciliation |
| **Exactly-once** | Mọi tầng đảm bảo đúng một lần trên toàn đường đi | Rất khó khẳng định xuyên nhiều hệ thống độc lập; cần nêu rõ phạm vi giao thức |

**HTTP timeout không cho biết server đã xử lý hay chưa.** Client có thể mất response sau khi provider commit. Queue ACK cũng chỉ chứng minh điều được contract của broker cam kết; không tự chứng minh business consumer đã hoàn tất.

### 3.1. Idempotent operation

Một thao tác **idempotent** có cùng hiệu ứng nghiệp vụ cuối khi thực hiện lặp với cùng định danh/điều kiện. Ví dụ PUT đặt một resource về trạng thái xác định có thể được thiết kế idempotent; nhưng không nên giả định mọi PUT đều an toàn nếu API có side effects khác. POST /charge thường không tự idempotent trừ khi API contract hỗ trợ idempotency key.

### 3.2. Retry không thể sửa contract không rõ

Nếu API không định nghĩa:

- Idempotency key có hiệu lực trong bao lâu?
- Key được scope theo account, endpoint hay merchant?
- Cùng key nhưng payload khác thì response thế nào?
- Timeout sau khi nhận request có thể query status bằng cách nào?
- Provider có thể gửi webhook trùng hoặc out-of-order không?

thì không thể tuyên bố write operation an toàn chỉ vì client gửi lại cùng một HTTP request. Cần **provider contract, adapter design và business reconciliation**.

## 4. Phân loại lỗi: retryable, non-retryable và unknown

Không dùng một danh sách mã HTTP chung cho mọi API. Phân loại dựa trên **nguồn lỗi, operation semantics, provider contract, trạng thái side effect và thời gian còn lại**.

| Lỗi/quan sát | Có thể retry? | Cần xác minh |
| --- | --- | --- |
| **DNS timeout/SERVFAIL thoáng qua** | Có thể với budget nhỏ, nếu còn deadline | Resolver/route, retry storm DNS, hostname |
| **Connection refused/reset** | Có thể khi lỗi transient và có capacity | Nguồn reset, rollout/drain, attempt trước có gửi payload không |
| **TLS verification failure** | Thường không retry liên tục | Certificate, hostname, trust store, mTLS/config |
| **HTTP 400/invalid payload** | Thường không | Sửa dữ liệu/contract; retry y nguyên không có ích |
| **HTTP 401/403** | Thường không tự retry | Credential, scope, permission, token expiry; refresh chỉ theo flow an toàn |
| **HTTP 404** | Tùy API semantics | Resource chưa có, route sai hay eventual consistency |
| **HTTP 408** | Có thể, nhưng outcome write vẫn có thể UNKNOWN | Ai phát 408, request có tới upstream không? |
| **HTTP 409** | Tùy contract | Conflict có thể yêu cầu đọc state/điều phối |
| **HTTP 429** | Có thể sau khi tuân thủ quota/Retry-After | Account scope, rate limit, attempts/operation |
| **HTTP 500** | Có thể với operation idempotent và budget | Provider có xử lý side effect trước khi trả 500 không? |
| **HTTP 502/503/504** | Có thể trong một số trường hợp | Proxy hay upstream tạo mã, request đã commit chưa |
| **Client timeout/read timeout** | Với read có thể; write thường cần status/reconciliation | Provider đã nhận và xử lý chưa? |
| **Business decline** | Không retry cùng ý định để ép thành công | Decline là kết quả cuối theo contract |
| **Circuit open** | Không tiếp tục gọi ngay | Chờ probe/half-open theo policy |
| **Unknown outcome** | Không gửi side effect mới mù quáng | Query trạng thái, idempotency, reconciliation |

### 4.1. Phân loại theo phase

1. **Trước khi gửi request:** DNS/connect/TLS thất bại trước khi payload được gửi; có thể biết attempt chưa tới application upstream, nhưng phải xác minh qua client/proxy.
2. **Đang gửi request:** Partial write hoặc reset; không mặc định server chưa nhận body.
3. **Đã gửi, chờ response:** Timeout/read reset; operation có thể đã commit.
4. **Đã có response:** Đọc mã và semantics theo API contract.
5. **Đã có business commit:** Không retry side effect; chỉ cập nhật/đối soát trạng thái.

### 4.2. “Unknown” là một trạng thái thực

Không ép mọi operation vào SUCCESS/FAILED nếu chưa có bằng chứng. Với thanh toán, đặt lịch hoặc gửi lệnh có side effect, trạng thái **PENDING/UNKNOWN/RECONCILING** giúp ngăn tạo tác dụng phụ thứ hai và định tuyến công việc tới owner phù hợp.

## 5. Vì sao nhiều tầng retry tạo khuếch đại?

Giả sử đường gọi có ba tầng:

**Mobile Client → Checkout API → Payment Adapter → PSP**.

Nếu mỗi tầng cho phép tối đa 3 attempts cho một lần gọi con, một logical operation có thể tạo tới:

\[
3 \times 3 \times 3 = 27\text{ provider attempts}
\]

Đây là **biên minh họa** khi các tầng nhân attempts lồng nhau; thực tế còn phụ thuộc việc mỗi tầng tính attempt, có retry cả downstream call hay không, và các deadline có cho phép không.

### 5.1. Bảng khuếch đại

| Tầng | Chính sách ví dụ | Số lần downstream có thể bị gọi |
| --- | --- | --- |
| Mobile | 3 lần | Checkout có thể nhận 3 lần |
| Checkout | 3 lần mỗi request | Adapter có thể nhận 9 lần |
| Adapter | 3 lần mỗi request | PSP có thể nhận 27 lần |

Nếu 1.000 logical operations cùng gặp lỗi, PSP có thể nhận tới 27.000 attempts trong ví dụ biên. Điều này có thể làm quota/queue/connection pool quá tải hơn, khiến lỗi lan sang những khách hàng trước đó vẫn có thể giao dịch.

### 5.2. Chỉ một tầng nên sở hữu retry chính

Thiết kế tốt thường xác định **một retry owner chính** cho một dependency boundary. Các tầng trên truyền deadline/correlation và hiển thị trạng thái; không tự tạo retry vòng ngoài độc lập. Có thể có retry ở nhiều lớp cho các mục đích khác nhau, nhưng phải **phối hợp tổng attempts và thời gian**, không nhân giới hạn một cách ngầm định.

### 5.3. Retry của người dùng cũng là một tầng

Người dùng bấm lại, refresh trang, app tự resend hoặc support tạo lại thao tác có thể làm logical operation mới. Giao diện nên dùng **operation reference/idempotency** để biết người dùng đang tiếp tục ý định cũ hay thật sự tạo ý định mới. Không thiết kế UX khiến người dùng phải bấm liên tục để đoán trạng thái.

## 6. Retry budget: giới hạn tổng công sức thử lại

**Retry budget** là giới hạn số lượng/tỷ lệ/tổng tải được phép dành cho attempts ngoài lần đầu trong một khoảng thời gian hoặc trong một operation. Mục tiêu là không để retry trở thành phần tải áp đảo khi dependency suy giảm.

### 6.1. Các cách biểu diễn budget

| Kiểu budget | Ví dụ khái niệm | Điều cần lưu ý |
| --- | --- | --- |
| **Max attempts per operation** | Tối đa N attempts tổng cộng, gồm lần đầu | Phải định nghĩa N có tính initial attempt không |
| **Max retries per operation** | Tối đa R lần gửi lại sau initial | Không nhầm với max attempts |
| **Retry ratio** | Retry attempts không vượt tỷ lệ đã duyệt so với original operations | Cần cùng cửa sổ và denominator |
| **Retry token bucket** | Mỗi retry tiêu một token, token hồi phục theo thời gian | Cần thiết kế scope theo service/dependency |
| **Time budget** | Attempts + backoff không vượt deadline còn lại | Tính cả pool wait và persistence |
| **Global retry QPS** | Giới hạn tổng retry traffic tới dependency | Có thể cần phân vùng fairness theo tenant |
| **Per-account/provider budget** | Giới hạn theo quota/merchant | Không dùng key khác để lách quota |

### 6.2. Retry ratio cần được đọc đúng

Ví dụ trong một phút có 10.000 original operations và 1.500 retry attempts, retry ratio là 15% nếu mẫu số/định nghĩa thống nhất. Nếu chỉ đếm request hoàn tất, bỏ request timeout hoặc gộp nhiều retry layer, con số có thể sai. Cần đo **original logical operations, initial attempts và retries** riêng.

### 6.3. Budget theo tầng và toàn hệ thống

- **Per-operation:** Không thử vượt số lần đã định.
- **Per-instance/service:** Một pod không được retry vô hạn khi upstream lỗi.
- **Per-dependency/account:** Tổng retry traffic không vượt quota/headroom.
- **Per-tenant/priority:** Một tenant không chiếm hết budget chung.
- **Incident-wide:** Khi IC kích hoạt chế độ hạn chế, có thể hạ retry budget toàn dịch vụ theo policy.

**Budget hết:** dừng attempts mới, trả lỗi/trạng thái pending phù hợp, đưa operation vào reconciliation/queue nếu contract cho phép. Không tự bỏ công việc đã được cam kết.

## 7. Deadline và timeout: không thử lại sau khi operation đã hết giá trị

Mỗi logical operation nên có **overall deadline**. Attempt tiếp theo chỉ được bắt đầu nếu còn đủ thời gian để:

1. Chờ lấy connection/pool;
2. Thiết lập DNS/connect/TLS nếu cần;
3. Gửi request và chờ kết quả;
4. Ghi kết quả nghiệp vụ;
5. Trả trạng thái hữu ích cho người gọi.

### 7.1. Các đồng hồ

| Đồng hồ | Mục tiêu |
| --- | --- |
| User deadline | Hạn người dùng chờ |
| Parent/request deadline | Hạn của request ở tầng trên |
| Overall operation deadline | Hạn tổng cho mọi attempts |
| Per-attempt timeout | Hạn cho một lần gọi |
| Pool acquisition timeout | Hạn chờ connection |
| Connect/TLS timeout | Hạn thiết lập transport |
| Response/read timeout | Hạn chờ phản hồi |
| Backoff delay | Thời gian chờ giữa attempts |
| Business deadline | Hạn nghiệp vụ thực sự còn hữu ích |

### 7.2. Quy tắc còn thời gian

**Không bắt đầu attempt mới** nếu thời gian còn lại nhỏ hơn tổng tối thiểu cần cho attempt, backoff và commit/response. Truyền **deadline còn lại** xuống các tầng thay vì mỗi tầng tự đặt timeout mới dài hơn parent.

Ví dụ giả định: overall deadline 5 giây; lần đầu tiêu 3,8 giây; backoff đề xuất 1 giây; attempt kế tiếp cần ít nhất 1 giây để có cơ hội xử lý. Không còn budget, nên dừng retry. Nếu write đã gửi và outcome chưa rõ, chuyển sang **UNKNOWN/reconciliation**, không báo FAILED chỉ vì caller hết thời gian.

### 7.3. Cancellation không đồng nghĩa rollback

Client cancel hoặc gateway đóng socket có thể không hủy được công việc đã vào queue/provider. Hệ thống phải xác định:

- Cancellation có được truyền qua các hop không?
- Upstream có hỗ trợ cancel và cam kết dừng side effect không?
- Nếu không, cách query operation state và chống duplicate là gì?
- Ai sở hữu operation tiếp tục chạy sau deadline?

## 8. Exponential backoff và jitter

Khi retry ngay lập tức, nhiều client cùng gặp một sự cố có thể gửi lại **đồng bộ**, tạo burst mới.

### 8.1. Exponential backoff

Một công thức minh họa:

\[
d_n = \min(d_{max}, d_0 \times 2^{n-1})
\]

Trong đó \(d_0\) là delay ban đầu, \(d_{max}\) là mức trần và \(n\) là số lần retry. Công thức cần được ràng buộc bởi **deadline và Retry-After/contract**.

Ví dụ delay tăng 200 ms → 400 ms → 800 ms → 1,6 giây rồi dừng ở max. Không phải mọi lần retry đều cần exponential backoff; giá trị cụ thể phụ thuộc loại dependency, rate limit và mục tiêu người dùng.

### 8.2. Jitter

Jitter thêm biến thiên vào delay để nhiều client không cùng retry tại một thời điểm. Một biến thể **full jitter**:

\[
d_n = U(0, \min(d_{max}, d_0 \times 2^{n-1}))
\]

Trong đó \(U(a,b)\) là giá trị ngẫu nhiên đều trong khoảng. Một số hệ thống dùng equal jitter/decorrelated jitter; chọn theo thư viện và policy đã kiểm thử.

### 8.3. Backoff không thay thế rate limit

Khi hàng triệu client retry, full jitter phân tán burst nhưng **tổng tải vẫn có thể vượt capacity**. Cần retry budget, concurrency limit, token bucket, circuit breaker và load shedding phối hợp. Không đặt backoff tối đa lớn đến mức operation đã hết deadline từ lâu nhưng vẫn giữ worker/task.

### 8.4. Không retry trong vòng lặp nóng

Một vòng lặp retry ngay lập tức không có deadline hoặc delay có thể chiếm CPU, thread và socket, gây bão log. Mọi retry path phải có **max attempts, overall deadline, bounded wait, cancellation và telemetry**.

## 9. HTTP 429 và Retry-After

429 thường biểu thị rate limiting/throttling theo một scope nào đó. Response có thể có header **Retry-After** theo thời gian chờ hoặc mốc ngày HTTP; client cần đọc đúng contract và xử lý clock/time semantics.

### 9.1. Hành vi cần có

1. Xác định **scope** của giới hạn: API key, account, tenant, endpoint, region hay toàn provider.
2. Đọc Retry-After nếu có và tuân theo giới hạn/contract; không retry sớm hơn một cách có hệ thống.
3. Kết hợp jitter/cooldown phù hợp để tránh mọi client thức dậy đồng loạt.
4. Giảm concurrency/original request rate nếu quota đang cạn; chỉ retry không giải quyết nhu cầu vượt quota.
5. Ghi 429 theo **attempt và logical operation**, kèm account/endpoint scope.
6. Khi không còn deadline hoặc budget, dừng và trả trạng thái phù hợp; không bỏ qua rate limit bằng cách đổi credential/account trái policy.

### 9.2. Nếu Retry-After vượt deadline?

Không giữ một request đồng bộ mở tới khi thời gian Retry-After hết nếu user/business deadline đã kết thúc. Có thể:

- Trả trạng thái **temporarily unavailable/pending** theo contract;
- Đưa công việc vào queue bền vững nếu đã được chấp thuận và operation còn hạn;
- Lên lịch xử lý sau, có owner/expiry và idempotency;
- Thông báo người dùng không nên gửi lại thao tác có side effect khi chưa rõ trạng thái.

### 9.3. Retry-After không phải lệnh vô hạn

Header có thể sai định dạng, quá lớn hoặc không đáng tin nếu proxy không phải nguồn chính thức. Client cần **parse an toàn, cap theo policy và log nguồn**; không để một response độc hại treo worker vô thời hạn. Nếu contract yêu cầu tuân thủ thời gian cụ thể, escalte owner thay vì âm thầm vi phạm.

## 10. Phân loại theo HTTP, gRPC và transport

### 10.1. HTTP

| Response | Hướng xử lý khái niệm |
| --- | --- |
| **400/422** | Sửa payload/validation; retry y nguyên thường vô ích |
| **401** | Kiểm tra auth; refresh chỉ theo flow hợp lệ, không lặp mù |
| **403** | Kiểm tra quyền/policy; retry không tự cấp quyền |
| **404** | Tùy semantics; có thể eventual consistency nhưng cũng có thể route sai |
| **408** | Xác định nguồn tạo response và trạng thái request |
| **409** | Đọc conflict/state; có thể cần reconciliation hoặc concurrency control |
| **429** | Tuân quota/Retry-After, giảm load |
| **500** | Có thể retry có giới hạn nếu operation an toàn; side effect vẫn có thể đã xảy ra |
| **502/503/504** | Xác định gateway/upstream origin, deadline, retry contract |
| **2xx** | Không tự chứng minh business commit hoặc downstream effects hoàn tất |

### 10.2. gRPC

Các status như UNAVAILABLE, RESOURCE_EXHAUSTED, DEADLINE_EXCEEDED, ABORTED, INVALID_ARGUMENT, UNAUTHENTICATED và PERMISSION_DENIED có ý nghĩa khác nhau. Không ánh xạ mọi UNAVAILABLE thành retry vô hạn; cần **service config, retryable status, retry throttling, per-RPC deadline, commitment semantics** và bảo đảm idempotency của method.

### 10.3. Transport errors

DNS/connect/TLS errors có thể xảy ra trước khi request tới application upstream, nhưng partial write/reset sau khi gửi body có thể để lại **outcome UNKNOWN**. Phải dùng trace, proxy logs, provider request references và contract để phân biệt. Không suy từ tên exception duy nhất.

## 11. Một retry policy cần có những trường gì?

Tối thiểu:

- **Operation type:** read-only, idempotent write, non-idempotent side effect.
- **Retryable conditions:** lỗi nào, nguồn nào, status/exception nào.
- **Excluded conditions:** validation, authorization, business decline, circuit open, unknown state.
- **Max attempts/retries** và cách đếm initial attempt.
- **Overall deadline**, per-attempt timeout và remaining-budget check.
- **Backoff/jitter** và max delay.
- **Retry budget** theo operation/service/dependency/account.
- **Concurrency/rate limit** và fairness theo tenant/priority.
- **Idempotency/status-query/reconciliation** cho write operations.
- **Stop conditions** khi quota, pool, queue, user SLI hoặc dữ liệu xấu đi.
- **Owner/version/approval** và cách rollout/rollback.
- **Telemetry** cho initial calls, retries, reasons, outcomes và duplicates.

### 11.1. Mẫu YAML retry policy (minh họa)

~~~yaml
retry_policy:
  id: payment-authorization-retry
  version: "example-1.0"
  service: payment-adapter
  dependency: psp-a
  operation_type: stateful_payment_authorization
  default_state: ENABLED_WITH_BUDGET

  operation_identity:
    business_operation_id_required: true
    idempotency_contract_required: true
    provider_reference_persisted: true

  retry:
    max_attempts_including_initial: "<approved_limit>"
    max_retries: "<approved_retry_limit>"
    overall_deadline: "<business_deadline>"
    per_attempt_timeout: "<bounded_timeout>"
    backoff: exponential
    jitter: full
    initial_delay: "<approved_delay>"
    max_delay: "<approved_max_delay>"
    retry_budget_scope:
      - service
      - dependency_account
    respect_retry_after: true

  retryable_conditions:
    - classified_transient_connect_error_before_request_send
    - provider_retryable_response_per_contract
  non_retryable_conditions:
    - invalid_request
    - authorization_or_permission_failure
    - business_decline
    - circuit_open
  unknown_outcome:
    - read_timeout_after_request_send
    - partial_write_or_connection_reset_after_send
    action: status_query_or_reconciliation_before_new_side_effect

  guardrails:
    - timely_valid_business_completion
    - attempts_per_logical_operation
    - provider_429_and_retry_after
    - concurrency_pool_and_queue_pressure
    - unknown_transaction_age_and_count
    - duplicate_side_effect_detection
    - telemetry_freshness

  stop_conditions:
    - retry_budget_exhausted
    - overall_deadline_exhausted
    - dependency_rate_limit_or_overload
    - data_state_unknown_without_safe_status_query
    - duplicate_or_conflicting_business_outcome

  owners:
    technical: payments-integration
    data: payment-ledger-duty
    incident: incident-duty
~~~

Các giá trị dạng placeholder phải được thay bằng **policy đã phê duyệt và test**, không dùng nguyên YAML này như config production. Không phải mọi API đều nên bật retry; stateful payment authorization đặc biệt yêu cầu contract/idempotency/status handling.

## 12. Idempotency và bảo vệ side effect

Với thao tác đọc, retry thường dễ an toàn hơn. Với thao tác ghi hoặc tạo tác dụng phụ, **idempotency là điều kiện quan trọng** để gửi lại cùng một ý định mà không tạo thêm hiệu ứng nghiệp vụ.

### 12.1. Idempotency key phải gắn với ý định

Một key tốt thường:

- Được tạo **một lần cho logical operation**, không tạo key mới cho mỗi attempt.
- Được lưu bền vững và liên kết với operation, tenant/account, loại thao tác và payload fingerprint theo contract.
- Có phạm vi/TTL được hiểu rõ: provider lưu key bao lâu, key có được tái sử dụng sau expiry không?
- Không chứa PII/secret dễ đoán và không được ghi lộ trong log.
- Được giữ nguyên qua retries của client/adapter cho **cùng một ý định**.
- Không dùng chung tùy tiện cho hai ý định nghiệp vụ khác nhau.

### 12.2. Cùng key nhưng payload khác

Nếu cùng key được gửi với payload khác, API nên có hành vi được định nghĩa rõ, ví dụ conflict/reject thay vì âm thầm tạo giao dịch mới. Consumer cần biết **key trùng nhưng nội dung không khớp** là tín hiệu bất thường, không phải một retry hợp lệ.

### 12.3. Idempotency không thay thế reconciliation

Idempotency giúp khử trùng trong phạm vi contract, nhưng không tự giải quyết:

- Key đã hết hạn trước khi retry tới;
- Provider và hệ thống nội bộ dùng hai namespace khác nhau;
- Callback đến trễ hoặc sai thứ tự;
- Provider đã commit nhưng adapter không lưu provider reference;
- Một thao tác được gửi sang provider A rồi B với key không chia sẻ;
- Refund/capture/settlement cần liên kết với giao dịch gốc.

Vì vậy cần **status query, durable operation state, webhook inbox/dedup và reconciliation**.

### 12.4. Mô hình trạng thái một payment operation

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> SENT_PENDING: Gửi attempt
    SENT_PENDING --> CONFIRMED_SUCCESS: Provider xác nhận
    SENT_PENDING --> CONFIRMED_FAILURE: Provider xác nhận thất bại cuối
    SENT_PENDING --> UNKNOWN: Timeout / mất response
    UNKNOWN --> RECONCILING: Query trạng thái / đối soát
    RECONCILING --> CONFIRMED_SUCCESS: Ledger/provider xác nhận
    RECONCILING --> CONFIRMED_FAILURE: Có bằng chứng thất bại cuối
    RECONCILING --> UNKNOWN: Chưa đủ dữ liệu
    CONFIRMED_SUCCESS --> [*]
    CONFIRMED_FAILURE --> [*]
~~~

Không chuyển UNKNOWN trở lại NEW chỉ vì thời gian chờ đã hết. Nếu cần tạo ý định thanh toán mới, đó là **quyết định nghiệp vụ mới** và phải tránh charge trùng.

## 13. Retry và concurrency: giảm số lần thử chưa đủ

Khi upstream chậm, mỗi attempt tồn tại lâu hơn. Dù attempts/operation không tăng, **in-flight concurrency** vẫn có thể tăng và giữ hết pool.

### 13.1. Hai đại lượng khác nhau

- **Retry rate:** attempts ngoài lần đầu trên mỗi logical operation hoặc theo thời gian.
- **In-flight concurrency:** số attempts đang chờ/được xử lý đồng thời.

Nếu mỗi attempt mất 5 giây thay vì 0,5 giây, cùng một QPS có thể giữ lượng request đồng thời cao hơn nhiều. Vì vậy cần kết hợp **retry budget + concurrency limit + admission control**.

### 13.2. Bulkhead

Bulkhead tách tài nguyên để một dependency chậm không chiếm hết capacity của service:

- Pool/worker riêng theo dependency hoặc nhóm operation;
- Giới hạn concurrency cho call tới provider;
- Dành capacity cho thao tác critical;
- Giới hạn queue và thời gian chờ;
- Không cho batch/background jobs chiếm toàn bộ tài nguyên interactive.

Bulkhead có thể làm một nhóm request bị từ chối sớm, nhưng giúp **giữ phần còn lại hoạt động**. Phải đo impact và xác định priority/business policy.

### 13.3. Token bucket cho retry

Một retry token bucket có thể cấp số token theo thời gian. Initial attempts không nhất thiết tiêu token; retry cần token. Khi bucket cạn, client dừng retry và trả/đưa operation vào trạng thái phù hợp. Phải xác định scope:

- Per-process: đơn giản nhưng tổng retry toàn fleet vẫn có thể lớn;
- Per-service/dependency: cần phối hợp hoặc giới hạn phân tán;
- Per-account/tenant: hỗ trợ fairness nhưng phải tuân contract;
- Incident-wide: có thể được điều chỉnh qua policy có audit.

Không giả định token bucket phân tán luôn chính xác khi control plane hoặc network partition lỗi; cần **default an toàn** và giới hạn local.

## 14. Phối hợp retry với circuit breaker

Circuit breaker theo dõi lỗi/chậm và tạm ngừng gọi dependency khi điều kiện mở circuit được thỏa mãn. Nó bảo vệ consumer và giảm áp lực lên upstream.

### 14.1. Các trạng thái phổ biến

| Trạng thái | Hành vi |
| --- | --- |
| **Closed** | Cho phép call theo policy, theo dõi lỗi/latency |
| **Open** | Fail-fast hoặc chọn degraded path, không tiếp tục call bình thường |
| **Half-open** | Cho phép một lượng probe nhỏ để đánh giá phục hồi |

### 14.2. Retry không được phá circuit

Nếu mỗi retry tạo một request mới mà circuit breaker chỉ đếm lỗi ở tầng ngoài, nhiều attempts có thể lọt qua. Cần xác định **breaker đặt ở đâu so với retry loop** và breaker tính:

- Một logical operation hay từng attempt?
- Lỗi transport, 429, 5xx và timeout có trọng số khác nhau không?
- Slow call rate có thể mở breaker dù HTTP status vẫn 200 không?
- Probe half-open có giới hạn concurrency và operation side effect không?
- Circuit state được chia sẻ giữa instance hay cục bộ?

### 14.3. Half-open không phải lúc để gửi payment thật tùy tiện

Probe nên là **read-only/synthetic không side effect** hoặc operation được thiết kế idempotent và được duyệt. Một giao dịch thật có thể tạo charge dù chỉ dùng để kiểm tra sức khỏe. Circuit hồi phục khi đủ tín hiệu đáng tin, không chỉ một request thành công.

## 15. Retry và rate limiting/load shedding

Rate limiting bảo vệ quota/capacity. Load shedding từ chối một phần công việc để tránh hệ thống sụp dây chuyền.

### 15.1. Khi nào nên giảm original traffic?

Nếu original QPS đã vượt capacity, giảm retries một mình có thể chưa đủ. Có thể cần:

- Hạn chế traffic không trọng yếu;
- Ưu tiên operation có giá trị/khẩn theo business policy;
- Từ chối sớm request mới trước khi giữ thread/connection;
- Giảm batch hoặc background jobs;
- Tạm ẩn chức năng tùy chọn;
- Đặt giới hạn concurrency/queue để giữ hệ thống ổn định.

### 15.2. Không retry một phản hồi do chính mình load shed

Nếu hệ thống trả 429/503 vì **nội bộ đang chủ động từ chối** nhưng client tự retry nhanh, nó tự tạo tải mới và phá tác dụng load shedding. Cần:

- Trả mã/metadata đúng semantics và hướng dẫn retry phù hợp;
- Đặt Retry-After khi có thể và đúng contract;
- Client tôn trọng deadline/budget;
- Dùng jitter để tránh đồng loạt;
- Định nghĩa rõ công việc nào được queue thay vì reject.

### 15.3. Retry budget không phải quota người dùng

Không dùng retry budget để âm thầm từ chối khách theo thứ tự ngẫu nhiên. Nếu cần ưu tiên tenant/operation, phải có policy công bằng, minh bạch, được Business Owner phê duyệt và đo tác động.

## 16. Retry trong queue, webhook và background jobs

Retry bất đồng bộ có thể kéo dài nhiều phút/giờ, khác retry đồng bộ bị ràng buộc bởi user deadline.

### 16.1. Những trường cần quản lý

| Trường | Ý nghĩa |
| --- | --- |
| **Event/operation ID** | Nhận diện công việc gốc và dedup |
| **Attempt count** | Số lần consumer đã xử lý |
| **First enqueued at** | Thời điểm công việc được nhận |
| **Next eligible retry at** | Thời điểm được phép thử lại |
| **Business expiry/deadline** | Sau mốc nào công việc không còn giá trị |
| **Retry reason/error class** | Vì sao attempt trước thất bại |
| **Provider reference** | Liên kết với side effect bên ngoài |
| **Last error / trace reference** | Điều tra và phân loại |
| **DLQ state/owner** | Công việc không thể xử lý tự động |

### 16.2. Retry queue không được trở thành kho vô hạn

Đặt max attempts, exponential backoff/jitter, TTL/expiry, queue capacity và DLQ. Với message quá hạn, cần quyết định **drop có audit, hủy theo nghiệp vụ, bù trừ hoặc xử lý thủ công**; không xóa im lặng.

### 16.3. Poison message

Một message lỗi do schema không tương thích hoặc payload invalid sẽ thất bại lặp lại. Retry liên tục:

- Chiếm worker;
- Tạo log/alert noise;
- Làm message sau bị chậm;
- Có thể tạo side effect một phần trước khi lỗi.

Phân loại **permanent error** để đưa vào DLQ/quarantine, giữ payload trong kho được kiểm soát, gán owner và quy trình sửa/replay. Không replay hàng loạt trước khi fix nguyên nhân và test idempotency.

### 16.4. Ordering và partition

Nếu event có thứ tự nghiệp vụ, retry một event cũ trong khi event mới đã xử lý có thể làm state quay ngược. Cần dùng sequence/version, partition key, optimistic concurrency hoặc logic bỏ qua event stale theo contract. Không tự ý chuyển queue/partition khi chưa hiểu ordering guarantees.

## 17. Webhook: provider retry và consumer retry

Một webhook có thể được provider gửi lại khi không nhận ACK. Consumer cũng có thể retry xử lý nội bộ sau khi đã nhận event. Đây là **hai retry loop độc lập**.

### 17.1. Các mốc phải phân biệt

1. Provider tạo event.
2. Provider gửi HTTP request.
3. Receiver xác thực signature và ghi event bền vững.
4. Receiver trả ACK theo contract.
5. Consumer xử lý event.
6. Business state commit.
7. Downstream effects hoàn tất.

ACK 2xx trước khi event được ghi bền vững có thể làm mất event khi crash. Ngược lại, xử lý xong rồi mất ACK có thể khiến provider gửi lặp. Vì vậy cần **durable inbox + deduplication** trước ACK khi contract/kiến trúc yêu cầu.

### 17.2. Mẫu xử lý webhook

~~~mermaid
sequenceDiagram
    participant P as Provider
    participant W as Webhook receiver
    participant I as Durable inbox
    participant C as Consumer
    participant D as Business DB
    P->>W: Event + event ID + signature
    W->>W: Verify signature / schema
    W->>I: Persist event idempotently
    I-->>W: Durable accept
    W-->>P: ACK theo contract
    C->>I: Lấy event
    C->>D: Commit business state idempotently
    D-->>C: Commit result
    C->>I: Mark processed
~~~

Sơ đồ chỉ mô tả pattern khái niệm; transaction boundary và cách đánh dấu processed phải được thiết kế để không tạo cửa sổ mất/trùng event.

### 17.3. Không retry webhook vô hạn khi lỗi vĩnh viễn

Signature sai, event schema không hỗ trợ hoặc quyền không hợp lệ thường cần quarantine/alert và phối hợp vendor, không retry liên tục cùng payload. Nếu receiver 5xx do DB tạm thời, retry có thể phù hợp theo contract, nhưng cần durable acceptance và giới hạn.

## 18. Retry và cache stampede

Khi cache miss đồng loạt, nhiều request cùng truy vấn DB/upstream. Nếu những request này timeout rồi retry, tải bị khuếch đại thêm.

Biện pháp có thể phối hợp:

- **Request coalescing/single-flight:** Gộp nhiều truy vấn giống nhau thành một công việc khi semantics cho phép.
- **Jittered refresh:** Phân tán thời điểm refresh cache.
- **Bounded concurrency:** Giới hạn số refresh đồng thời.
- **Serve-stale có điều kiện:** Chỉ với loại dữ liệu/freshness được duyệt.
- **Negative caching có kiểm soát:** Tránh query lặp cho kết quả không tồn tại, nhưng không che thay đổi mới quá lâu.
- **Retry budget:** Không cho từng caller tự retry một miss đang chậm.

Không dùng cache cũ cho số dư, quyền, giá hoặc tồn kho nếu không có policy dữ liệu/nghiệp vụ cho phép.

## 19. Retry storm: dấu hiệu và vòng khuếch đại

~~~mermaid
flowchart TD
    A["Dependency chậm / 429 / 5xx"] --> B["Client timeout"]
    B --> C["SDK retry"]
    C --> D["Service retry"]
    D --> E["User retry / background replay"]
    E --> F["Attempts và concurrency tăng"]
    F --> G["Pool / quota / queue saturation"]
    G --> H["Latency tăng và nhiều timeout hơn"]
    H --> B
~~~

### 19.1. Dấu hiệu cảnh báo

- Attempts/original operation tăng nhanh;
- Retry success rate giảm;
- 429, 503, timeout và connection resets tăng;
- In-flight requests, pool wait, worker queue hoặc NAT pressure tăng;
- Circuit breaker mở liên tục/flapping;
- Provider p99 tăng dù original business QPS không tăng tương ứng;
- User SLI xấu đi trong khi số HTTP requests/second tăng;
- Queue retry/DLQ/oldest age tăng;
- Metrics p99 có vẻ giảm khi traffic bị drop hoặc circuit ngừng gọi upstream.

### 19.2. Tách trigger, amplifier và latent weakness

| Lớp | Ví dụ | Hành động học hỏi |
| --- | --- | --- |
| **Trigger** | Provider latency/429 tăng | Vendor escalation, SLI và quota monitoring |
| **Amplifier** | Retry nhiều tầng, không jitter, user resend | Retry budget, deadline, idempotency |
| **Latent weakness** | Pool dùng chung, không có bulkhead, thiếu operation state | Isolation, backpressure, durable state |
| **Recovery gap** | Không biết transaction nào đã commit | Reconciliation, status query, runbook |

Postmortem không chỉ nói “PSP quá tải” hoặc “client retry nhiều”; phải giải thích **tại sao hệ thống cho phép retry khuếch đại và vì sao guardrail không dừng sớm**.

## 20. Quy trình điều tra retry amplification

### 20.1. Thu thập dữ liệu

| Câu hỏi | Metric/log cần xem |
| --- | --- |
| Bao nhiêu ý định ban đầu? | Eligible logical operations, original request count |
| Có bao nhiêu attempts? | Attempts by dependency, operation, attempt index |
| Ai tạo retry? | Retry layer/owner, client version, SDK/config revision |
| Vì sao retry? | Error class, HTTP/gRPC status, timeout phase |
| Còn deadline không? | Remaining deadline at attempt, total elapsed, backoff |
| Upstream đã nhận chưa? | Provider request ID, proxy/upstream logs, send phase |
| Có side effect chưa? | Provider ledger, operation state, idempotency record |
| Tải có tăng? | QPS, in-flight, pool wait, quota, queue age |
| Có ảnh hưởng người dùng? | Timely valid completion, abandoned, pending, duplicate |
| Telemetry có đủ tin cậy? | Freshness, sample coverage, missing regions/cohorts |

### 20.2. Bảng facts/hypotheses

| Giả thuyết | Dữ kiện ủng hộ | Phép kiểm tra có thể bác bỏ |
| --- | --- | --- |
| Provider chậm kích hoạt retries | Provider latency tăng trước attempt surge | Request IDs/account timings và nguồn độc lập |
| Client retry ở nhiều tầng | Attempt tree/trace có nhiều layer | So sánh config và retry owner từng boundary |
| Retry policy quá rộng | 400/401/decline cũng bị retry | Error class và retry reason |
| Deadline không được truyền | Child attempt tiếp tục sau parent deadline | Remaining deadline theo trace |
| Pool starvation tạo timeout giả | Pool wait cao trước khi gửi request | Pool acquisition vs upstream duration |
| Idempotency không hiệu lực | Cùng operation có nhiều provider refs/side effects | Key scope, TTL, payload fingerprint và ledger |
| Retry queue không có expiry | Oldest age/DLQ tăng không dừng | Message TTL, attempt count, poison payload |
| Metrics bị thiếu | Retry rate “giảm” cùng lúc collector mất mẫu | Ingest freshness, gateway count, independent source |

Mỗi giả thuyết phải có **owner, next test, thời điểm cập nhật và giới hạn kết luận**. Không gửi giao dịch thật lặp lại chỉ để xác minh idempotency trong incident.

## 21. Cây quyết định có retry hay không

~~~mermaid
flowchart TD
    A["Attempt thất bại / response không rõ"] --> B{"Operation đã có side effect hoặc outcome UNKNOWN?"}
    B -->|"Có"| C["Query status / idempotency / reconciliation"]
    B -->|"Không"| D{"Lỗi có retryable theo contract và phase?"}
    C --> E{"Có bằng chứng thất bại cuối hoặc cùng key an toàn?"}
    E -->|"Không"| F["Giữ UNKNOWN/PENDING; không gửi side effect mới"]
    E -->|"Có"| D
    D -->|"Không"| G["Dừng retry; trả lỗi/đưa xử lý đúng owner"]
    D -->|"Có"| H{"Còn deadline và retry budget?"}
    H -->|"Không"| I["Dừng; trả trạng thái phù hợp hoặc queue có expiry"]
    H -->|"Có"| J{"Upstream/circuit/quota cho phép?"}
    J -->|"Không"| K["Backpressure / hold / safe mode"]
    J -->|"Có"| L["Backoff + jitter + concurrency limit"]
    L --> M["Attempt tiếp theo và ghi correlation"]
~~~

**Cây là khung quyết định**, không thay thế contract từng API. Với write operation, bước xác định side effect/outcome là quan trọng; không đi thẳng từ timeout tới retry.

## 22. Điều phối retry storm bằng Incident Command

### 22.1. Các workstream

| Vai trò | Việc cần làm | Đầu ra cho IC |
| --- | --- | --- |
| **Service on-call** | Đo user impact, operation volume, deadline success | Affected journeys/cohorts và severity |
| **Integration owner** | Tìm retry layer, timeout, idempotency, SDK/config | Attempt tree, retry reasons, đề xuất giảm |
| **Platform/Network** | Pool, egress, NAT, DB, queue và capacity | Saturation/shared failure domain |
| **Data/Business owner** | UNKNOWN, duplicate, ledger/booking consistency | Hard stops, reconciliation plan |
| **Vendor liaison** | Account quota, 429/Retry-After, request IDs | Vendor evidence và support checkpoint |
| **Technical Lead** | Đề xuất thay retry budget/circuit/limit | Change plan, scope, rollback/stop |
| **Incident Commander** | Severity, ưu tiên, phê duyệt theo policy, nhịp cập nhật | Decision record và canonical timeline |
| **Communications/Scribe** | Hướng dẫn khách, facts/unknowns, log quyết định | Bản tin và audit trail |

### 22.2. Hành động ban đầu khi nghi retry storm

1. Xác nhận **user impact** và telemetry freshness.
2. Đo logical operations so với attempts; tìm layer phát retry.
3. Kiểm tra deadline, attempt count, backoff, 429 và retry budget.
4. Kiểm tra operation có side effect/UNKNOWN và ngăn resend mù.
5. Hạn chế attempts/concurrency theo policy, cân nhắc circuit/load shedding.
6. Theo dõi upstream, pool, queue và business outcomes sau thay đổi.
7. Gọi Data Owner và Vendor Liaison khi có giao dịch hoặc quota liên quan.

Không đồng thời chỉnh retry, timeout, circuit và concurrency ở nhiều service mà không có một người điều phối; nếu làm, rất khó biết thay đổi nào giúp hoặc làm hại.

### 22.3. Khi nào cần nâng cấp incident?

Không dựa vào số lần retry đơn thuần. Xem **critical journey, số người dùng, giao dịch UNKNOWN/duplicate, tài nguyên dùng chung, tốc độ backlog tăng và khả năng kiểm soát**. Một retry storm nhỏ trên tác vụ nền có thể ít khẩn; một số ít payment UNKNOWN cũng có thể cần escalation vì rủi ro tài chính.

## 23. Truyền thông khi chủ động giảm retry

### 23.1. Cập nhật nội bộ

~~~text
RETRY CONTROL UPDATE — INTERNAL
Incident ID: <INC-ID>
As of: <timestamp + timezone>
User impact: <journey, timely completion, scope>
Original operations: <count/rate>
Attempts: <count/rate, retry ratio definition>
Retry sources: <client / service / SDK / queue / user>
Error classes: <429 / 5xx / transport / timeout / business>
Data state: <UNKNOWN / pending / duplicate / reconciled>
Action: <budget/concurrency/circuit change, scope, approver, change ID>
Guardrails: <deadline, quota, pool, queue, data invariants>
Result: <before/after and sample window>
Next checkpoint: <timestamp + owner>
~~~

### 23.2. Thông báo khách hàng

~~~text
Chúng tôi đang ghi nhận một số thao tác <chức năng> xử lý chậm
hoặc chưa trả được kết quả trong thời gian dự kiến.
Đội ứng phó đang giới hạn việc gửi lại yêu cầu tự động để tránh
phát sinh thao tác trùng và đang kiểm tra trạng thái các yêu cầu đã gửi.
Nếu giao dịch của bạn đang chờ, vui lòng <hướng dẫn tra cứu đã duyệt>
trước khi thử lại. Chúng tôi sẽ cập nhật tại <kênh> vào <thời điểm>.
~~~

Không thông báo “đã thất bại” cho giao dịch UNKNOWN. Không hứa tất cả giao dịch sẽ tự hoàn tất nếu chưa có bằng chứng provider/ledger.

## 24. Xác nhận giảm retry đã thực sự cải thiện

Sau khi giảm retry, số HTTP requests có thể giảm ngay; nhưng cần xác minh **business success và hậu quả**.

| Trục | Bằng chứng cần xem |
| --- | --- |
| **User outcome** | Timely valid completion theo logical operations |
| **Retry behavior** | Attempts/operation, retry ratio, reasons và layer |
| **Dependency health** | p95/p99, 429, 5xx, quota, provider latency |
| **Consumer capacity** | Pool wait, in-flight, worker/CPU, queue |
| **Business integrity** | UNKNOWN, duplicate, provider ledger, reconciliation |
| **Async work** | Queue age, DLQ, webhook, callbacks |
| **Coverage** | Đủ traffic, cohort/region/tenant, metric freshness |

### 24.1. Hai kết quả có thể cùng xảy ra

- Retry giảm, upstream p99 cải thiện, nhưng một số user operations bị từ chối sớm. Đây có thể là **mitigation tải**, chưa chắc business recovery.
- Retry giảm, user success tăng, pool/quota hồi phục và UNKNOWN được đối soát. Đây là bằng chứng mạnh hơn về cải thiện tổng thể.

### 24.2. Điều kiện recovered

Không tuyên bố recovered chỉ vì attempts giảm. Cần user SLI đúng hạn, capacity và quota ổn định, operation state rõ, backlog/queue có owner hoặc đã xử lý, và telemetry đủ mới để chứng minh. Nếu vẫn còn giao dịch pending, thông báo rõ phạm vi còn tồn.

## 25. Thứ tự xử lý khi nghi retry storm

### 25.1. Những việc cần làm trước

1. **Xác định user impact:** Hành trình nào không hoàn tất, nhóm nào, từ lúc nào và nguồn đo có mới không?
2. **Đếm logical operations và attempts:** Đừng nhầm số request với số khách hoặc số giao dịch.
3. **Tìm retry owner:** Client, SDK, service, gateway, worker, broker hay thao tác lặp của người dùng?
4. **Phân loại error và phase:** 429/5xx/timeout/connect/validation/business decline; provider có nhận request không?
5. **Kiểm tra side effects:** Operation nào UNKNOWN, provider đã commit chưa, có nguy cơ duplicate?
6. **Kiểm tra capacity:** Pool, in-flight, thread, NAT, quota, queue và DB lock.
7. **Chọn biện pháp giới hạn:** Hạ retry budget, concurrency, rate, mở circuit hoặc load shed theo quyền và runbook.
8. **Xác minh sau thay đổi:** User outcome, upstream, data, backlog và telemetry freshness.

### 25.2. Không đổi nhiều biến cùng lúc

Nếu cùng lúc giảm retry, tăng timeout, scale pool và chuyển provider, đội sẽ khó biết tác động nào làm cải thiện hoặc gây hại. Ưu tiên **một thay đổi có mục tiêu, scope và stop condition**, trừ trường hợp khẩn cần nhiều thao tác phối hợp trong một kế hoạch đã được IC/owner duyệt.

### 25.3. Hành vi bảo vệ ngay

Khi xuất hiện duplicate payment, mất tính nhất quán hoặc side effect không kiểm soát, đây là **hard stop**. Dừng tạo thêm attempts có rủi ro, giữ evidence, gọi Data/Business Owner và chuyển sang reconciliation. Không đợi đủ mẫu thống kê mới ngăn tác hại.

## 26. Các lựa chọn giảm retry và đánh đổi

| Biện pháp | Tác dụng | Đánh đổi/rủi ro |
| --- | --- | --- |
| **Hạ max attempts** | Giảm tải và thời gian giữ tài nguyên | Có thể giảm tỷ lệ tự phục hồi của lỗi transient |
| **Tắt retry cho một error class** | Ngăn retry lỗi permanent/không có ích | Phải phân loại đúng, không bỏ retry hữu ích |
| **Giảm retry budget** | Giới hạn phần tải phụ trên dependency | Cần thông báo caller/queue và quản lý pending |
| **Tăng backoff/jitter** | Phân tán burst | Tăng thời gian hoàn tất, có thể vượt deadline |
| **Giảm concurrency** | Bảo vệ pool/upstream | Từ chối/chờ nhiều request hơn |
| **Circuit breaker** | Fail-fast khi dependency suy giảm | Không tự cung cấp business fallback |
| **Load shedding** | Giữ hệ thống khỏi saturation | Một phần yêu cầu bị từ chối rõ ràng |
| **Queue bền vững** | Tách thời gian nhận và xử lý | Phải quản lý expiry, ordering, dedup, DLQ |
| **Idempotency/status query** | Bảo vệ side effect khi outcome không rõ | Cần contract, storage và reconciliation |
| **Degraded mode** | Giữ chức năng cốt lõi | Cần Business/Risk Owner phê duyệt và truyền thông |

### 26.1. Không phải lúc nào cũng nên giảm retry về zero

Nếu một dependency có lỗi transient ngắn, read operation an toàn và có budget/deadline rõ, retry giới hạn có thể cải thiện user outcome. Mục tiêu là **retry vừa đủ và có điều kiện**, không cực đoan hóa một giá trị max attempts cho mọi operation.

## 27. Retry theo loại operation

| Loại operation | Chính sách khái niệm | Cần bảo vệ |
| --- | --- | --- |
| **Read-only GET** | Có thể retry lỗi transient trong deadline | Không vượt quota; cache consistency |
| **Read có chi phí cao** | Budget nhỏ, concurrency limit, coalescing | Không tạo thundering herd |
| **Idempotent PUT/DELETE theo contract** | Có thể retry nếu semantics và preconditions rõ | Version/ETag, race, resource state |
| **Create/charge/booking POST** | Chỉ retry với idempotency và outcome handling | Duplicate side effect, status query |
| **Refund/capture** | Theo state machine và transaction reference | Không thực hiện hai lần hoặc sai thứ tự |
| **Auth/token refresh** | Retry có giới hạn cho transient errors | Không lặp credential sai, không bỏ MFA |
| **Webhook consumer** | At-least-once với dedup/state | Duplicate, ordering, poison event |
| **Email/SMS send** | Retry theo delivery contract, idempotent message identity | Duplicate notification, consent, expiry |
| **Batch job** | Checkpoint, resumable processing và bounded retry | Không lặp toàn bộ batch, không mất record |
| **Schema/config validation** | Không retry nếu lỗi permanent | Sửa input/contract trước khi replay |

### 27.1. Retry read vẫn có thể gây hại

Một GET có thể rất tốn DB hoặc tính toán. Khi upstream quá tải, retry GET có thể làm CPU/IO/connection pool bão hòa và kéo theo critical writes. **Read-only không đồng nghĩa chi phí bằng không**; vẫn cần budget, cache/coalescing và concurrency limit.

### 27.2. Retry write cần kiểm tra cả payload

Nếu retry cùng idempotency key nhưng payload khác (ví dụ giá, currency hoặc account thay đổi), có thể vi phạm contract. Operation state nên giữ **request fingerprint/immutable intent** và từ chối thay đổi không hợp lệ thay vì tự tạo ý định mới.

## 28. Thiết kế retry worker cho queue

### 28.1. Chính sách retry có giới hạn

Một worker nên xác định:

- Max attempts và cách tính attempt đầu;
- Error classification: transient/permanent/unknown;
- Exponential backoff/jitter và next eligible time;
- Business expiry và queue TTL;
- Concurrency/rate limit theo dependency/account;
- Deduplication key và transaction boundary;
- DLQ/quarantine, owner và replay approval;
- Metrics: age, attempts, successes, permanent failures, DLQ.

### 28.2. Không để retry chiếm toàn bộ worker

Có thể tách:

- **Fresh work queue** cho công việc mới;
- **Retry queue** cho lỗi transient;
- **DLQ/quarantine** cho lỗi permanent hoặc cần người xử lý;
- **Priority lanes** cho công việc gần business deadline nếu semantics cho phép.

Phải tránh starvation: retry cũ không chiếm hết worker, nhưng công việc mới cũng không làm các operation cũ hết hạn vô hạn. Priority và fairness là quyết định nghiệp vụ/kiến trúc, không phải chỉ là cấu hình broker.

### 28.3. Replay DLQ cần có quy trình

Trước replay:

1. Xác định root cause đã được sửa.
2. Kiểm tra schema/version và payload.
3. Xác định operation có side effect đã thực hiện một phần chưa.
4. Chọn batch nhỏ, giới hạn tốc độ và có thể dừng.
5. Dùng dedup/idempotency và quan sát downstream.
6. Ghi actor, approver, batch ID, count và kết quả.

Không bấm replay all trong lúc provider vẫn đang quá tải.

## 29. Retry khi nhiều client/tenant cùng dùng một dependency

Retry budget toàn service có thể bị một tenant tiêu hết. Cần xem fairness và blast radius:

- Giới hạn per-tenant/account khi quota và contract phân biệt tenant;
- Giữ capacity cho operation critical đã được định nghĩa;
- Tránh một client version cũ tạo retry storm ảnh hưởng các client khác;
- Theo dõi retry ratio và user success theo tenant/cohort;
- Không đổi credential/merchant account để né giới hạn;
- Thông báo đúng phạm vi khách hàng bị suy giảm.

### 29.1. Một tenant lỗi không nhất thiết phải mở circuit toàn cục

Nếu provider throttling chỉ theo merchant account, circuit breaker toàn service có thể từ chối nhầm những tenant còn khỏe. Ngược lại, breaker cục bộ theo từng pod có thể không thấy tổng quota account đã cạn. Scope breaker/budget cần phù hợp **scope thật của failure/rate limit**.

## 30. Tín hiệu telemetry cho retry

### 30.1. Metric đề xuất

| Metric | Đơn vị/nhãn gợi ý | Câu hỏi |
| --- | --- | --- |
| **Logical operations** | operations/s, operation type | Nhu cầu ban đầu bao nhiêu? |
| **Initial attempts** | attempts/s, dependency | Bao nhiêu lần gọi đầu? |
| **Retry attempts** | attempts/s, retry reason/layer | Retry tăng ở đâu? |
| **Attempts per operation** | ratio/histogram | Khuếch đại bao nhiêu? |
| **Retry success rate** | tỷ lệ attempts retry thành công, định nghĩa rõ | Retry có ích không? |
| **Remaining deadline** | histogram tại attempt | Retry có bắt đầu quá muộn? |
| **Backoff wait** | histogram | Client có tuân policy? |
| **429/Retry-After** | count theo dependency/account scope | Quota/rate limit? |
| **Idempotency duplicate/conflict** | count | Có cùng ý định gửi lặp không? |
| **UNKNOWN operations** | count + age | Hậu quả chưa rõ tồn bao lâu? |
| **Circuit state/transitions** | state/gauge + event count | Breaker mở/đóng có dao động? |
| **Queue retry/DLQ age** | count, oldest age | Công việc có quá hạn? |

### 30.2. Nhãn metric nên tránh

Không gắn **raw business ID, user ID, payment reference, token, email, phone, payload** làm label có cardinality cao hoặc lộ dữ liệu. Dùng nhãn hữu hạn như dependency, operation type, error class, retry layer, region và version; chi tiết giao dịch tra trong log/trace có phân quyền.

### 30.3. Freshness và denominator

Khi collector mất mẫu, retry rate có thể trông thấp. Khi chỉ tính completed requests, attempt thất bại hoặc operation in-flight bị bỏ. Dashboard nên cho thấy:

- Original operations được khởi tạo;
- Initial attempts và retries;
- In-flight/timeout/abandoned;
- Outcome cuối và pending/unknown;
- Sample count, ingest delay và vùng/tenant thiếu dữ liệu.

## 31. SLO và cảnh báo retry

Retry ratio cao tự nó chưa đủ để tuyên bố incident nếu user outcome vẫn tốt và tải còn trong capacity. Nhưng retry ratio tăng đột ngột có thể là **early warning** trước khi user SLI suy giảm.

### 31.1. Kết hợp nhiều tín hiệu

| Cảnh báo | Tín hiệu kết hợp |
| --- | --- |
| **Retry amplification** | Attempts/logical operation tăng + retry success giảm |
| **Overload risk** | Retry tăng + in-flight/pool/queue tăng |
| **Provider throttling** | 429 tăng + quota/headroom giảm |
| **Data integrity risk** | Timeout after send + UNKNOWN/duplicate tăng |
| **Deadline waste** | Attempts bắt đầu khi remaining deadline quá thấp |
| **Queue retry spiral** | Oldest age tăng + retry queue/DLQ tăng + throughput giảm |
| **False recovery** | Error rate giảm nhưng original volume/user completion cũng giảm |

### 31.2. Alert không nên tạo thêm retry storm

Alert receiver hoặc automation không nên tự gọi dependency đang lỗi với tần suất cao để kiểm tra. Synthetic probes cần **rate, timeout và scope riêng**, có ngân sách và không tạo side effects. Nếu một health endpoint dùng chung quota với production API, probe cũng có thể góp phần vào overload.

## 32. Mẫu incident evidence về retry storm

YAML dưới đây là **mẫu dữ liệu đào tạo**, không phải config thực thi:

~~~yaml
retry_incident:
  version: "example-1.0"
  incident_id: INC-EXAMPLE-2026-506
  journey: paid-checkout
  dependency: psp-a
  observed_at: "2026-11-20T10:14:00+07:00"

  user_impact:
    eligible_logical_operations: "<count and window>"
    timely_valid_completion: "<percent and baseline>"
    unknown_payment_operations: "<count and age>"
    duplicate_side_effects: "<count or verified none>"
    affected_scope:
      - region-a
      - prepaid-methods

  retry_observations:
    original_operations_per_second: "<measured>"
    initial_attempts_per_second: "<measured>"
    retry_attempts_per_second: "<measured>"
    attempts_per_operation: "<measured distribution>"
    retry_layers:
      - mobile-client
      - checkout
      - payment-adapter
    retry_reasons:
      - read_timeout
      - provider_429
    remaining_deadline_at_retry: "<histogram reference>"

  dependency_and_capacity:
    provider_p95_p99: "<window and sample count>"
    provider_429_5xx: "<counts and source>"
    pool_wait_and_in_flight: "<metric references>"
    quota_headroom: "<verified source>"
    queue_age_and_dlq: "<metric references>"
    telemetry_freshness: VERIFIED_AT_CHECKPOINT

  data_safety:
    operation_state_unknown: true
    idempotency_contract_verified: "<yes/no/partial>"
    provider_status_query_available: "<yes/no>"
    reconciliation_owner: payments-data-duty
    no_blind_retry: true

  hypotheses:
    - id: nested_retry_amplification
      confidence: CREDIBLE
      evidence: attempt_count_by_layer
      owner: payments-integration
    - id: provider_latency_trigger
      confidence: INVESTIGATING
      evidence: provider_request_timing
      owner: vendor-liaison

  decisions:
    - id: DEC-EXAMPLE-01
      action: reduce_retry_budget_and_bound_concurrency
      approval: "<approver and timestamp>"
      scope: "<operation/tenant/region>"
      stop_conditions:
        - duplicate_charge
        - data_state_uncontrolled
        - telemetry_unavailable
      next_checkpoint: "<timestamp + timezone>"
~~~

## 33. Ví dụ pseudocode retry có deadline và budget

Đây là **giả mã khái niệm**, không phải thư viện dùng trực tiếp. Nó nhấn mạnh rằng retry chỉ được thực hiện sau khi phân loại lỗi, kiểm tra deadline/budget và bảo vệ side effect.

~~~text
function execute(operation, policy):
    state = load_durable_operation_state(operation.id)

    if state.is_confirmed:
        return state.result

    if state.is_unknown:
        return query_or_reconcile_before_new_side_effect(state)

    deadline = operation.overall_deadline

    for attempt in allowed_attempts(policy):
        remaining = deadline - monotonic_now()

        if remaining <= policy.minimum_useful_attempt_time:
            return mark_pending_or_fail_by_contract(operation)

        if attempt.number > 1 and not retry_budget_available(operation.dependency):
            return stop_with_budget_exhausted(operation)

        if circuit_is_open(operation.dependency):
            return use_approved_degraded_path_or_fail_fast(operation)

        result = send_attempt(
            operation,
            timeout=min(policy.per_attempt_timeout, remaining),
            same_idempotency_key_for_same_intent=true
        )

        persist_attempt_result(operation.id, attempt, result)

        if result.is_confirmed_success:
            return persist_confirmed_business_state(operation, result)

        if result.is_unknown_after_send:
            return mark_unknown_and_schedule_reconciliation(operation)

        if not is_retryable_by_contract(result):
            return return_final_or_route_to_owner(result)

        if attempt.is_last:
            break

        delay = backoff_with_jitter(attempt.number, policy)
        if delay + policy.minimum_useful_attempt_time >= remaining:
            break

        sleep_or_schedule_retry(delay)

    return stop_with_retry_exhausted(operation)
~~~

**Các chi tiết phải được hiện thực hóa:** Deadline dùng monotonic clock cho đo thời gian; operation state được lưu bền vững; retry budget có scope rõ; cancellation và async scheduling không giữ thread vô hạn; write side effects dùng idempotency/status query; retry được ghi audit. Không copy giả mã thành production mà bỏ kiểm tra race condition và transaction boundaries.

## 34. Tình huống A — PSP chậm và retry khuếch đại thành charge risk

### 34.1. Bối cảnh

Checkout gửi thanh toán tới PSP-A. Trong một cửa sổ ngắn:

- PSP p95 tăng từ 500 ms lên 6 giây, 2xx vẫn cao.
- Gateway deadline 4 giây.
- Adapter retry 2 lần; Checkout retry thêm 2 lần.
- Attempts/operation tăng từ 1,1 lên 4,5.
- PSP báo 429 ở một số merchant account.
- Một số transaction đã authorized nhưng Order DB vẫn pending.

Các con số là **giả định để huấn luyện**.

### 34.2. Những câu hỏi phải trả lời

1. Retry phát sinh ở tầng nào? Có phải client/mobile cũng resend?
2. Attempt nào đã được provider nhận? Có provider reference?
3. Key idempotency có được giữ nguyên qua mọi attempts không?
4. Provider 429 scope theo account, endpoint hay toàn merchant?
5. Retry có còn deadline và budget không?
6. Các transaction UNKNOWN có thể query status bằng cách nào?
7. Nếu hạ retry budget, operation chưa hoàn tất sẽ được quản lý ra sao?

### 34.3. Biện pháp

- Chặn retry ở các tầng không sở hữu retry policy chính.
- Giảm attempts/concurrency theo policy; tôn trọng rate limit và Retry-After.
- Giữ cùng idempotency key cho cùng ý định nếu contract bảo đảm.
- Đánh dấu UNKNOWN cho request đã gửi nhưng mất response; reconciliation trước side effect mới.
- Gọi Vendor Liaison và Data Owner; không chỉ báo lỗi cho PSP.
- Đo lại **timely valid checkout completion**, attempts/operation, pending và duplicate.

### 34.4. Không được làm

- Tạo key mới mỗi lần timeout;
- Chuyển sang PSP-B cho mọi operation đã gửi A;
- Retry 429 ngay lập tức;
- Đánh dấu transaction FAILED khi chưa query;
- Đóng incident khi attempts giảm nhưng khách không thể hoàn tất thanh toán.

## 35. Tình huống B — Retry của webhook và consumer làm trùng thông báo

### 35.1. Bối cảnh

SMS provider gửi webhook trạng thái delivery. Receiver ghi event vào DB nhưng bị timeout khi ACK. Provider gửi lại. Consumer xử lý event đầu thành công rồi crash trước khi đánh dấu processed; event thứ hai được xử lý lại và gửi thêm một SMS follow-up.

### 35.2. Phân tích

| Lớp | Lỗi | Guardrail |
| --- | --- | --- |
| Provider delivery | Không nhận ACK, retry webhook | Event ID, provider retry policy |
| Receiver | Persist xong nhưng ACK bị mất | Durable inbox, unique constraint |
| Consumer | Side effect xong nhưng chưa mark processed | Idempotency/transaction boundary |
| SMS send | Gửi follow-up hai lần | Message intent ID, provider idempotency nếu hỗ trợ |
| Customer outcome | Nhận tin trùng | Dedup, reconciliation, support |

### 35.3. Bài học

At-least-once delivery là bình thường trong nhiều hệ thống. Thiết kế phải chấp nhận **duplicate delivery** và bảo vệ side effect. Không chỉ tăng ACK timeout; cần durable state và idempotent processing.

## 36. Tình huống C — Retry queue làm trễ công việc mới

### 36.1. Bối cảnh

Notification Worker có một queue chung. Provider email chậm, mỗi message retry tối đa 10 lần với delay ngắn. Message cũ chiếm hết worker; OTP mới, thông báo lịch sắp tới và báo cáo nền đều bị trễ. DLQ tăng, oldest age vượt deadline.

### 36.2. Phương án

- Phân loại permanent/transient/unknown errors.
- Đưa retries vào queue có lịch đủ delay, không giữ worker chờ.
- Tách fresh work, retry work và DLQ nếu semantics cho phép.
- Bảo đảm priority/fairness theo business deadline, không bỏ event đã nhận.
- Giới hạn concurrency tới provider, đo oldest age và delivery completion.
- Quarantine poison messages; replay theo batch nhỏ sau khi sửa.

### 36.3. Recovery

Không chỉ xem queue depth. Xác minh **message IDs đã xử lý, message hết hạn, DLQ, delivery receipts và các khách chưa nhận thông báo**. Có thể phải thông báo khách qua kênh tra cứu khác theo policy.

## 37. Tình huống D — 401 và lỗi cấu hình bị retry liên tục

### 37.1. Bối cảnh

Một secret mới được rotate nhưng một nhóm instance vẫn dùng credential cũ. Provider trả 401/invalid signature. SDK mặc định retry tất cả non-2xx ba lần. Retry làm tăng load và log noise, nhưng không có attempt nào thành công.

### 37.2. Cách xử lý

1. Phân loại 401 là lỗi auth, không tự coi là transient.
2. Kiểm tra token/secret version, propagation và clock theo quy trình bảo mật.
3. Dừng retry cho error class này theo policy.
4. Sửa credential bằng cơ chế secret management được duyệt; không copy key vào chat.
5. Kiểm tra các request đang pending/outcome unknown riêng nếu có write side effects.
6. Xác minh login/API operation thực sự hoạt động sau khi credential được cập nhật.

**Không retry 401 cho tới khi provider khỏe** nếu nguyên nhân là credential/config. Cũng không tự bỏ signature verification để vượt qua lỗi.

## 38. Tình huống E — Retry khi DB lock contention

### 38.1. Bối cảnh

Một batch cập nhật inventory giữ lock lâu. Các request cập nhật đơn hàng bị deadlock/lock timeout; ứng dụng retry ngay lập tức. Mỗi retry lại tranh cùng row/lock, làm contention tăng.

### 38.2. Biện pháp

- Phân biệt deadlock được DB chọn victim với query/transaction timeout.
- Retry chỉ khi transaction rollback được xác nhận và operation idempotent hoặc có concurrency control.
- Dùng backoff/jitter và giới hạn số attempts.
- Xem lại transaction duration, lock ordering, batch size và isolation semantics.
- Giảm batch/background concurrency khi được owner phê duyệt.
- Tránh retry transaction partial nếu không biết phần nào đã commit.

Retry có thể hợp lý với deadlock victim trong một số DB/transaction design, nhưng không thể thay việc sửa **long transaction hoặc lock ordering**.

## 39. Postmortem không đổ lỗi cho retry

Phân tích bốn lớp:

1. **Trigger:** Provider chậm, 429, network reset, DB lock hay credential rotation?
2. **Amplifier:** Retry ở bao nhiêu tầng, có backoff/jitter, budget, deadline không?
3. **Latent weakness:** Thiếu idempotency, operation state, bulkhead, telemetry hoặc quota awareness?
4. **Recovery gap:** Ai phát hiện, ai sở hữu retry policy, làm sao đối soát UNKNOWN, runbook có guardrail?

### 39.1. Câu hỏi postmortem

- Retry nào đã giúp operation hoàn tất, retry nào chỉ tăng tải?
- Có retry sau khi deadline/business expiry đã hết không?
- Có tầng nào retry không biết tầng khác đã retry?
- Error classification có nhầm 401/400/decline thành transient?
- Có attempt nào đã tạo side effect nhưng response mất?
- Idempotency key có ổn định và đúng scope?
- Có 429/Retry-After nhưng client không tuân thủ?
- Retry queue có poison messages hoặc thiếu DLQ?
- Dashboard có đo logical operations, attempts, unknown và user outcome?
- Action item nào có thể chứng minh guardrail hoạt động qua test/game day?

### 39.2. Ví dụ action items tốt

| Action | Owner | Tiêu chí nghiệm thu |
| --- | --- | --- |
| Hợp nhất retry policy cho Checkout→Adapter→PSP | Payments Integration | Test chứng minh attempts/operation không nhân ngoài budget |
| Thêm operation state và reconciliation cho payment UNKNOWN | Payments Data | Đối soát test không tạo duplicate charge |
| Thêm alert attempts/original operation và 429 scope | SRE | Tabletop phát hiện amplification trước user SLI breach |
| Tách retry queue khỏi fresh work | Messaging owner | Game day không để poison message chặn công việc mới |
| Phân loại lỗi auth/permanent | SDK owner | Test 400/401 không retry vô ích |

Không viết action “kỹ sư phải cẩn thận hơn”; hãy sửa **cơ chế, mặc định, quan sát và quy trình**.

## 40. Checklist nghiệm thu năng lực kiểm soát retry

- [ ] Phân biệt **logical operation, attempt, retry, provider reference và business outcome**.
- [ ] Hiểu at-most-once, at-least-once, effectively-once và giới hạn exactly-once.
- [ ] Biết rằng timeout sau khi gửi write có thể tạo **UNKNOWN**, không tự kết luận FAILED.
- [ ] Phân loại retryable/non-retryable/unknown theo **error origin, phase, contract và operation type**.
- [ ] Có một retry owner rõ cho mỗi dependency boundary; tổng attempts giữa các tầng được tính.
- [ ] Có **max attempts, retry budget, overall deadline, per-attempt timeout, backoff, jitter** và cancellation.
- [ ] Không bắt đầu retry sau deadline hoặc khi không đủ thời gian cho attempt/commit.
- [ ] Xử lý 429/Retry-After đúng scope/quota, không retry tức thời hoặc lách limit.
- [ ] Không retry mù 400/401/403/business decline hoặc lỗi cấu hình/permanent.
- [ ] Có idempotency key ổn định cho cùng logical operation và hiểu scope/TTL/payload behavior.
- [ ] Có status query, durable operation state, webhook dedup và reconciliation cho write operations.
- [ ] Retry phối hợp với **circuit breaker, bulkhead, rate limiting, load shedding và admission control**.
- [ ] Queue retry có TTL/expiry, max attempts, DLQ, poison-message handling và replay approval.
- [ ] Webhook receiver ghi bền vững và consumer chống duplicate side effects theo contract.
- [ ] Metric tách **original operations, initial attempts, retries, attempts/operation, in-flight, UNKNOWN và user SLI**.
- [ ] Dashboard có telemetry freshness, sample count, retry reason/layer, quota và queue age.
- [ ] Incident runbook có bước phát hiện retry storm, hard stops và người chịu trách nhiệm.
- [ ] Giảm retry có kiểm soát; không đồng thời thay nhiều biến không có kế hoạch/owner.
- [ ] Truyền thông khách hàng không gọi transaction UNKNOWN là thất bại và có hướng dẫn tra cứu an toàn.
- [ ] Recovery được xác minh bằng **business outcome, data integrity, capacity và backlog**, không chỉ số request giảm.
- [ ] Đã diễn tập provider slow/429, timeout sau commit, retry đa tầng, webhook duplicate, poison message và auth failure.
- [ ] Postmortem không đổ lỗi xác định trigger/amplifier/latent weakness/recovery gap, action có owner và retest.

**Ghi nhớ:** Retry chỉ hữu ích khi **lỗi có thể hồi phục, operation còn thời gian, tổng tải còn ngân sách và side effect được bảo vệ**. Khi chưa biết request đã được xử lý hay chưa, giữ trạng thái UNKNOWN và đối soát. Khi dependency đang quá tải, giảm retry có thể là biện pháp giảm tải quan trọng, nhưng phải đo lại **kết quả người dùng, dữ liệu, capacity và công việc tồn**. Kiểm soát retry tốt giúp đội ứng phó giảm tác động mà không biến một lỗi phụ thuộc thành một sự cố lớn hơn.
