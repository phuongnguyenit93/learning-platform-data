# Retry có giới hạn số lần, thời gian và tài nguyên

Retry giúp một thao tác vượt qua lỗi tạm thời như network reset, service quá tải trong thời gian ngắn hoặc database failover. Nhưng mỗi lần retry lại tiêu thụ CPU, thread, socket, connection, buffer và capacity của dependency. Khi dependency đang chậm, retry không giới hạn có thể tạo thêm tải đúng lúc hệ thống ít khả năng chịu tải nhất. Một request ban đầu có thể biến thành nhiều request downstream, giữ tài nguyên lâu hơn và làm sự cố lan rộng.

Một retry policy an toàn phải có ít nhất ba giới hạn độc lập:

1. **Giới hạn số lần:** tổng số attempt và số retry tối đa cho một operation.
2. **Giới hạn thời gian:** một deadline tổng bao trùm queue wait, các attempt, backoff và cleanup.
3. **Giới hạn tài nguyên:** ngân sách retry dùng chung, concurrency, queue depth, bytes và các resource mà attempt có thể giữ.

Ba giới hạn này bổ sung cho nhau. Giới hạn attempt không ngăn một attempt treo quá lâu. Deadline không ngăn hàng nghìn request cùng retry đồng thời. Retry token không bảo đảm một request không giữ connection trong lúc chờ. Cần phối hợp chúng với timeout theo từng phase, idempotency, backoff, jitter, cancellation và backpressure.

Bài học này xây dựng cách thiết kế retry có giới hạn số lần, thời gian và tài nguyên; truyền deadline qua các tầng; giải phóng resource giữa các attempt; và đo tác động của retry lên JVM, connection pool và dependency.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt attempt, retry, timeout và deadline.
- Định nghĩa rõ maxAttempts có bao gồm lần gọi đầu tiên hay không.
- Đặt giới hạn elapsed time cho toàn operation.
- Dùng monotonic clock để tính deadline trong process.
- Truyền remaining deadline qua các service boundary.
- Đặt timeout riêng cho acquire, connect, request, read và database query.
- Phân loại lỗi retryable, permanent và outcome không xác định.
- Chỉ retry thao tác idempotent hoặc có idempotency key.
- Dùng exponential backoff, jitter và Retry-After.
- Thiết kế per-request retry budget và shared service retry budget.
- Giới hạn retry concurrency, queue depth, token và bytes.
- Nhận diện retry amplification qua nhiều tầng.
- Phân biệt retry với circuit breaker, fallback và hedging.
- Giải phóng connection, response body, transaction và buffer trước backoff.
- Xử lý cancellation, interruption và timeout mà không tạo tác vụ chạy ngầm.
- Theo dõi retry rate, deadline exhaustion, resource pressure và dependency health.
- Kiểm thử retry storm, ambiguous outcome và recovery behavior.

## 1. Retry nằm ở đâu trong vòng đời operation?

Một operation có thể bao gồm nhiều bước: chờ admission, lấy connection, gửi request, đọc response, ghi database và xác nhận kết quả. Retry có thể được áp dụng ở một bước hoặc toàn operation. Nếu không xác định rõ phạm vi, các tầng có thể retry lồng nhau và nhân số lần gọi.

~~~mermaid
flowchart TD
    A[Receive operation] --> B[Create deadline and budgets]
    B --> C[Admission control]
    C --> D[Attempt]
    D --> E{Outcome}
    E -- Success --> F[Return result]
    E -- Permanent failure --> G[Fail]
    E -- Retryable --> H{Attempts, time and tokens remain?}
    H -- No --> G
    H -- Yes --> I[Release attempt resources]
    I --> J[Backoff with jitter]
    J --> K[Check deadline and cancellation]
    K --> D
~~~

Một attempt là một lần thực thi operation ở tầng đang quản lý retry. Lần gọi đầu tiên cũng là attempt.

Ví dụ maxAttempts = 3 có nghĩa:

- Attempt 1: lần gọi ban đầu.
- Attempt 2: retry thứ nhất nếu attempt 1 thất bại theo policy.
- Attempt 3: retry thứ hai nếu attempt 2 tiếp tục thất bại.
- Không có attempt thứ tư.

Nếu cấu hình nói maxRetries = 3, thông thường tổng số attempt sẽ là 4, nhưng cần ghi rõ contract để tránh hiểu nhầm.

### Retry chỉ dành cho lỗi có khả năng hồi phục

Retry không sửa được dữ liệu sai, thiếu quyền, request không hợp lệ hoặc bug logic. Trước khi retry, cần trả lời:

- Lỗi có khả năng tạm thời không?
- Dependency có cơ hội phục hồi trong deadline không?
- Operation có an toàn khi chạy lại không?
- Attempt trước có thể đã tạo side effect không?
- Còn đủ attempt, thời gian và resource budget không?

Nếu thiếu một điều kiện, retry có thể làm tình hình tệ hơn.

## 2. Ba giới hạn phải được áp dụng cùng nhau

| Budget | Câu hỏi cần trả lời | Ví dụ giới hạn |
|---|---|---|
| Attempts | Một operation được gọi bao nhiêu lần? | Tối đa 3 attempts, gồm lần đầu |
| Time | Operation còn bao nhiêu thời gian? | Deadline tổng 2 giây |
| Resources | Hệ thống còn cho phép tạo thêm tải không? | Retry token, max in-flight retries, bounded queue |

### Vì sao chỉ giới hạn số lần chưa đủ?

Một operation có 3 attempts, nhưng mỗi attempt timeout 30 giây và backoff 10 giây. Tổng thời gian có thể vượt 100 giây. Nếu request đến liên tục, các operation như vậy có thể giữ worker và context rất lâu.

### Vì sao chỉ giới hạn thời gian chưa đủ?

Deadline 10 giây nhưng backoff gần bằng 0 và dependency trả lỗi rất nhanh. Một request có thể tạo hàng trăm attempt trong 10 giây, tiêu tốn CPU và network.

### Vì sao chỉ giới hạn retry token chưa đủ?

Token có thể còn nhưng retry vẫn mở nhiều connection đồng thời, hoặc hàng nghìn request cùng giữ buffer trong queue. Cần thêm concurrency, queue và byte budget.

Một operation chỉ được retry khi cả ba loại budget còn cho phép.

## 3. Đếm attempt và retry nhất quán

Chọn một quy ước và dùng trong code, metrics, log và cấu hình.

Quy ước thường dễ hiểu:

- maxAttempts: tổng số lần gọi, gồm initial attempt.
- retryCount: số lần gọi lại sau initial attempt.
- attemptNumber: bắt đầu từ 1.
- attemptNumber = retryCount + 1.

Ví dụ:

| maxAttempts | Initial attempt | Retry tối đa |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 1 | 1 |
| 3 | 1 | 2 |
| 4 | 1 | 3 |

Không trộn maxAttempts = 3 với maxRetries = 3 trong các lớp khác nhau. Nếu thư viện nhận maxAttempts còn config nội bộ dùng maxRetries, chuyển đổi ở một nơi duy nhất.

### Attempt thất bại trước khi gửi request có tính là attempt không?

Phụ thuộc định nghĩa operation. Nếu attempt đã được dispatch tới dependency, nó thường phải được tính, kể cả khi lỗi xảy ra trước khi response về. Nếu lỗi xảy ra ở admission control trước khi gọi dependency, có thể không tính là dependency attempt nhưng vẫn tiêu thụ elapsed deadline.

Ghi rõ metric:

- operation_started.
- attempt_started.
- dependency_request_sent nếu đo được.
- attempt_completed.
- retry_scheduled.
- retry_abandoned.

Nhờ vậy, không nhầm retry budget với số request thực sự đến backend.

## 4. Deadline tổng khác timeout của một attempt

**Timeout** giới hạn thời gian chờ của một thao tác hoặc phase.

**Deadline** là thời điểm cuối cùng operation được phép tiếp tục. Mọi phase và retry đều phải dùng chung deadline đó.

Ví dụ request có deadline 2 giây:

- Chờ worker: 100 ms.
- Lấy connection: 150 ms.
- Attempt 1: 500 ms.
- Backoff: 100 ms.
- Attempt 2: tối đa phần thời gian còn lại.
- Cleanup và trả kết quả: cần có thời gian dự phòng.

Nếu mỗi layer tự đặt timeout 2 giây, tổng operation có thể kéo dài nhiều lần 2 giây. Deadline phải được truyền xuống để các tầng không tự khởi động lại đồng hồ.

### Tính remaining time

Trong một process Java, dùng System.nanoTime() để đo elapsed time và deadline tương đối. nanoTime() không phải giờ lịch; nó phù hợp để tính khoảng thời gian và không bị thay đổi bởi NTP hoặc chỉnh đồng hồ hệ thống.

~~~java
long deadlineNanos = System.nanoTime() + timeout.toNanos();

long remainingNanos = deadlineNanos - System.nanoTime();
~~~

Đây là ví dụ khái niệm; production code cần giới hạn duration để phép cộng không overflow và coi remaining nhỏ hơn hoặc bằng 0 là hết deadline. Không dùng System.currentTimeMillis() để đo elapsed duration vì đồng hồ wall-clock có thể nhảy.

### Deadline qua service boundary

Không gửi giá trị System.nanoTime() từ process này sang process khác vì monotonic clock chỉ có ý nghĩa trong clock domain của process/host tương ứng.

Có thể truyền:

- Remaining timeout budget, ví dụ 750 ms.
- Deadline theo wall-clock/epoch với cơ chế xử lý clock skew.
- Deadline metadata theo protocol/framework hỗ trợ, như gRPC deadline.

Ở mỗi hop, tính remaining budget mới và trừ thời gian đã tiêu thụ. Nếu chỉ truyền timeout ban đầu rồi mỗi service reset lại, tổng thời gian có thể vượt deadline của caller.

## 5. Chia deadline cho từng phase

Một request có thể tiêu thụ thời gian ở nhiều nơi:

| Phase | Ví dụ timeout | Resource có thể giữ |
|---|---:|---|
| Admission/queue wait | 100 ms | Queue slot, request context |
| Connection pool acquire | 150 ms | Waiter, task context |
| DNS/connect/TLS | 300 ms | Socket, handshake buffer |
| Request write | 200 ms | Connection, outbound buffer |
| Response/read | 700 ms | Socket, response body |
| Database query | 500 ms | DB connection, transaction |
| Cleanup/ack | 100 ms | Delivery/context |

Các con số chỉ là ví dụ. Không cộng tất cả timeout độc lập rồi mặc định tổng là deadline. Mỗi phase nhận min(configuredPhaseTimeout, remainingDeadline - cleanupReserve).

### Timeout cần đặt ở đúng tầng

- Pool acquire timeout giới hạn thời gian chờ resource.
- Connect timeout giới hạn thiết lập connection.
- TLS handshake timeout giới hạn handshake.
- Request timeout có thể giới hạn tổng request theo contract client.
- Read/idle timeout giới hạn khoảng không có dữ liệu hoặc thời gian đọc tùy API.
- Query timeout giới hạn database statement theo driver.
- Operation deadline giới hạn toàn nghiệp vụ.

Một timeout ở tầng application không tự bảo đảm socket, JDBC driver hoặc remote server dừng làm việc. Cần cancellation và cleanup theo contract của thư viện.

### Dành thời gian cho cleanup

Không dùng toàn bộ deadline cho lần gọi cuối nếu sau đó còn phải rollback, đóng response body, trả connection hoặc gửi ack. Có thể dành một cleanup margin nhỏ, nhưng margin phải được tính trong deadline tổng và phù hợp workload.

Nếu remaining time không đủ cho một attempt hữu ích cộng cleanup, dừng retry và trả lỗi deadline exceeded.

## 6. Phân loại lỗi trước khi retry

Một retry policy cần phân loại outcome, không chỉ bắt mọi exception.

| Nhóm | Ví dụ | Hành động thường gặp |
|---|---|---|
| Permanent client error | Validation, malformed request, permission denied | Không retry |
| Transient dependency error | Connection reset, temporary unavailable | Có thể retry nếu idempotent |
| Overload/rate limit | 429, 503 hoặc quota response | Backoff, tôn trọng Retry-After |
| Timeout/unknown outcome | Request timeout sau khi gửi | Chỉ retry nếu an toàn với duplicate |
| Local capacity failure | Pool exhausted, executor rejected | Backpressure hoặc fail fast; tránh tạo thêm tải |
| Cancellation | Caller không còn cần kết quả | Dừng, không retry |
| Deadline exceeded | Không còn thời gian | Dừng, không retry |
| Programming error | Null dereference, invariant bug | Không retry tự động |

HTTP status là gợi ý chứ không phải policy đầy đủ. Ví dụ 500 có thể là lỗi tạm thời hoặc lỗi logic; 409 có thể cần conflict resolution; 401 có thể cho phép refresh credential một lần nếu contract xác định. Dựa vào API contract và error code cụ thể.

### Timeout không nói được operation đã thất bại ở remote

Client có thể timeout sau khi server đã commit side effect nhưng response bị mất. Retry lúc đó có thể thực hiện side effect lần thứ hai.

Đây là ambiguous outcome. Phải xử lý bằng idempotency key, operation status lookup hoặc protocol có deduplication.

### Không retry lỗi do chính mình gây ra

Nếu application đã hết connection pool, thêm retry acquire connection có thể tạo nhiều waiter hơn. Nếu executor queue đầy, retry submit task vào cùng queue không giải quyết overload. Local saturation thường cần admission control, load shedding hoặc giảm concurrency.

## 7. Idempotency quyết định retry có an toàn không

Một operation idempotent có thể được thực hiện nhiều lần mà kết quả quan sát được vẫn tương đương một lần theo contract nghiệp vụ.

Ví dụ:

- GET dữ liệu thường an toàn để retry nếu không có side effect.
- PUT đặt resource về một trạng thái xác định thường có semantics idempotent.
- DELETE thường idempotent về kết quả trạng thái, nhưng response code có thể khác giữa lần đầu và lần sau.
- POST tạo đơn hàng thường không tự idempotent nếu mỗi lần gọi tạo một đơn mới.

Không suy luận idempotency chỉ từ HTTP method. Kiểm tra semantics thực tế của endpoint.

### Idempotency key

Với operation tạo side effect, caller tạo một key ổn định cho cùng một business operation và gửi key đó trong mọi attempt.

Server lưu key cùng kết quả hoặc trạng thái operation trong một storage có unique constraint. Khi nhận lại key:

- Nếu operation đã hoàn tất, trả lại kết quả trước đó.
- Nếu đang xử lý, trả trạng thái hoặc cho caller chờ theo contract.
- Nếu key được dùng với payload khác, từ chối conflict.
- Nếu chưa có, bắt đầu xử lý và ghi nhận key một cách atomic.

Không tạo idempotency key mới cho từng retry; làm vậy mất tác dụng deduplication.

### Idempotency record phải sống đủ lâu

Retention của idempotency record cần bao phủ cửa sổ retry, message redelivery và client retry có thể xảy ra. Xóa record quá sớm có thể cho phép một retry muộn tạo side effect lần nữa.

## 8. Retry toàn transaction hay chỉ statement?

Nếu database báo deadlock hoặc serialization failure, transaction thường đã bị rollback hoặc không còn hợp lệ. Retry nên chạy lại toàn transaction với cùng business idempotency key, không tiếp tục trên transaction cũ.

~~~java
void executeWithTransactionRetry(
        DataSource dataSource,
        Command command,
        int maxAttempts) throws SQLException, InterruptedException {

    if (maxAttempts < 1) {
        throw new IllegalArgumentException();
    }

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        try {
            executeTransactionOnce(dataSource, command);
            return;
        } catch (SQLException failure) {
            if (!isRetryableTransactionFailure(failure) || attempt == maxAttempts) {
                throw failure;
            }
            sleepWithBackoff(attempt);
        }
    }
}

void executeTransactionOnce(DataSource dataSource, Command command)
        throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);
        try {
            applyBusinessChanges(connection, command);
            connection.commit();
        } catch (SQLException | RuntimeException failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }
}
~~~

Trong ví dụ này, executeTransactionOnce đóng connection khi return hoặc throw; vòng lặp chỉ quyết định retry sau khi scope connection đã kết thúc. Các helper classifier/backoff phải dùng cùng deadline, retry budget và idempotency key của operation. Lỗi runtime không được retry trừ khi policy phân loại rõ ràng và operation an toàn.

Với lỗi connection xảy ra trong lúc commit, outcome có thể không rõ: DB có thể đã commit nhưng acknowledgement về client bị mất. Idempotency/inbox hoặc truy vấn trạng thái theo operation key là cần thiết trước khi thực hiện lại side effect.

## 9. Exponential backoff

Retry ngay lập tức có thể tạo hot loop. Exponential backoff tăng thời gian chờ sau mỗi lần thất bại:

\[
cap_n = \min(maxDelay,\ initialDelay \times multiplier^{n-1})
\]

Ví dụ với initial delay 100 ms, multiplier 2 và max delay 2 giây:

| Retry index | Delay cap |
|---:|---:|
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1.600 ms |
| 6 | 2.000 ms |
| 7 | 2.000 ms |

Delay cap không phải thời gian thực thi attempt. Tổng thời gian operation còn gồm queue wait, mỗi attempt, backoff và cleanup.

### Cần cap và chống overflow

Nếu attempt tăng lớn, phép nhân lũy thừa có thể overflow. Tính theo cách saturating: nếu giá trị hiện tại lớn hơn maxDelay / multiplier, đặt thẳng bằng maxDelay. Giới hạn multiplier lớn hơn 1 và maxDelay hợp lệ.

Không dùng delay vô hạn hoặc số attempt không giới hạn.

## 10. Jitter để tránh retry đồng loạt

Nếu hàng nghìn client cùng thất bại và dùng cùng backoff 1 giây, chúng có thể retry cùng thời điểm. Jitter phân tán thời gian retry.

### Full jitter

Chọn delay ngẫu nhiên trong khoảng từ 0 đến cap:

\[
delay_n \sim Uniform(0,\ cap_n)
\]

Full jitter giảm đồng bộ mạnh và thường phù hợp khi cần giảm retry storm.

### Equal jitter

Có thể giữ một nửa cap rồi thêm ngẫu nhiên trong nửa còn lại:

\[
delay_n = cap_n/2 + Uniform(0,\ cap_n/2)
\]

Cách này đặt một lower bound nhưng phân tán ít hơn full jitter.

### Decorrelated jitter

Một số policy dùng delay mới dựa trên delay trước đó, rồi cap trong khoảng cấu hình. Cách này tạo phân bố khác; chọn một thuật toán rõ ràng, không kết hợp ngẫu nhiên tùy tiện.

### Jitter không thay thế budget

Jitter chỉ dàn thời gian. Nếu mọi request vẫn được retry vô hạn, tổng tải vẫn không có giới hạn. Luôn kết hợp với max attempts, deadline và shared retry budget.

## 11. Tôn trọng Retry-After và rate limit

Một số API trả Retry-After trong response 429 hoặc 503. Header có thể biểu diễn số giây hoặc HTTP date tùy protocol.

Nếu Retry-After là HTTP date, dùng wall clock để chuyển ngày đó thành một khoảng chờ tại thời điểm nhận response; sau khi có khoảng chờ, tiếp tục đo deadline/backoff bằng monotonic clock. Xử lý clock skew và giá trị header sai theo policy, không để một ngày trong quá khứ tạo delay âm.

Nếu server yêu cầu chờ lâu hơn local backoff, không retry sớm hơn thời điểm server cho phép. Có thể dùng:

\[
wait = \max(localBackoff,\ serverRetryAfter)
\]

Sau đó có thể thêm jitter dương nhỏ để tránh nhiều client cùng retry đúng một thời điểm, miễn không vi phạm deadline hoặc policy của server.

Nếu Retry-After vượt remaining deadline, dừng và trả lỗi phù hợp. Không rút ngắn Retry-After chỉ để cố retry trong deadline.

### Rate limit và retry budget khác nhau

- Rate limit giới hạn tổng request được gửi trong một đơn vị thời gian.
- Retry budget giới hạn phần traffic phát sinh thêm do retry.
- Concurrency limit giới hạn số operation đang chạy cùng lúc.
- Deadline giới hạn tuổi của operation.

Một service có thể cần cả bốn.

## 12. Per-request budget

Mỗi operation nên mang theo context có:

- Start time/deadline.
- Maximum attempts.
- Current attempt number.
- Remaining retry tokens hoặc retry allowance.
- Cancellation signal.
- Idempotency key nếu cần.
- Trace/correlation context.
- Operation name để metrics.

Ví dụ policy:

~~~text
maxAttempts = 3
totalDeadline = 2 seconds
perAttemptTimeout = 700 milliseconds
initialBackoff = 50 milliseconds
maxBackoff = 250 milliseconds
cleanupReserve = 100 milliseconds
maxRetryTokens = 2
~~~

Đây là ví dụ, không phải cấu hình mặc định cho mọi API. Attempt timeout phải bị cắt theo remaining deadline. Backoff chỉ được bắt đầu nếu còn đủ thời gian cho một attempt hữu ích và cleanup.

### Retry token per operation

Nếu maxAttempts đã giới hạn số lần, retry token per request có thể dư thừa; nhưng nó hữu ích khi một operation có nhiều loại retry hoặc nhiều child calls. Token giúp tổng số retry trong cả operation không vượt allowance.

Ví dụ operation có ba dependency calls; mỗi call được phép retry tối đa 2 lần có thể tạo 9 request phụ. Một budget tổng 3 retry cho cả operation giới hạn tổng chi phí chặt hơn.

## 13. Shared retry budget cho cả service

Per-request limits không ngăn hàng triệu request cùng retry. Cần một ngân sách dùng chung để kiểm soát phần tải phát sinh do retry.

Một mô hình token bucket:

- Retry cần một token.
- Token được nạp lại theo tốc độ cấu hình.
- Bucket có capacity giới hạn burst.
- Initial attempt không tiêu thụ retry token.
- Nếu bucket hết, operation dừng retry và trả lỗi/đẩy vào retry queue có kiểm soát.

Ví dụ policy:

- Mỗi 20 initial request được admission, cấp 1 retry token.
- Bucket giữ tối đa 20 token.
- Một retry tiêu thụ 1 token.
- Khi dependency quá tải và retry tăng, token cạn nhanh và traffic retry tự giảm.

Đây là ví dụ về ratio budget; cách nạp token phải được chọn theo traffic và SLO. Có thể tính theo số request ban đầu, thời gian hoặc throughput. Không để token bucket refill vô hạn khi không có capacity downstream.

Chọn rõ thời điểm tiêu thụ token. Một policy bảo thủ tiêu thụ token khi retry được admission/lên lịch, trước khi đưa vào delayed queue; nếu task bị hủy sau đó, không tự động hoàn token trừ khi có cơ chế reservation an toàn. Nếu chỉ tiêu thụ token ngay lúc attempt bắt đầu, delayed queue vẫn phải có giới hạn riêng để không tích lũy quá nhiều retry đang chờ.

Token bucket nằm trong memory của từng process chỉ giới hạn process đó. Nếu cần giới hạn burst ở cấp cluster, dùng budget dùng chung hoặc chia tổng burst thành quota cho từng instance; nếu mỗi instance có bucket riêng, tổng burst có thể tăng theo số replica. Khi autoscale, điều chỉnh quota để tổng capacity không tăng ngoài dự kiến.

### Budget theo dependency

Nếu service gọi nhiều dependency, nên có budget riêng theo dependency hoặc workload class. Một dependency đang quá tải không nên làm cạn toàn bộ retry budget của những dependency khỏe.

Có thể có:

- Global retry budget.
- Per-dependency retry budget.
- Per-tenant quota.
- Critical/non-critical operation budget.

Tránh tạo quá nhiều bucket có cardinality cao theo từng user hoặc key.

### Khi budget hết

Không retry tiếp chỉ vì request chưa hết deadline. Có thể:

- Fail fast với error rõ ràng.
- Trả fallback đã được định nghĩa.
- Đẩy vào durable retry queue nếu semantics cho phép.
- Shed non-critical traffic.
- Mở circuit breaker khi dependency đang unhealthy.

Không giữ connection hoặc worker chỉ để đợi token refill.

## 14. Giới hạn concurrency của retry

Token bucket giới hạn tốc độ retry nhưng không giới hạn số retry đang chạy cùng lúc. Cần thêm semaphore hoặc bulkhead riêng.

~~~java
if (!retrySemaphore.tryAcquire()) {
    throw new RetryCapacityExceededException();
}

try {
    return executeRetryAttempt();
} finally {
    retrySemaphore.release();
}
~~~

Ví dụ minh họa; semaphore phải được acquire trước khi dispatch retry và release trong mọi đường thoát. Nếu acquire chờ, thời gian chờ phải nằm trong deadline và queue phải bounded.

### Không giữ semaphore trong backoff

Không giữ retry permit trong lúc chờ delay. Thứ tự:

1. Attempt thất bại.
2. Giải phóng resource của attempt.
3. Xác minh budget.
4. Lên lịch backoff mà không giữ worker/connection/permit.
5. Khi đến giờ, acquire retry concurrency permit.
6. Kiểm tra deadline và cancellation.
7. Bắt đầu attempt tiếp theo.

Nếu giữ permit trong backoff, các retry đang ngủ chiếm capacity của các retry có thể chạy ngay.

### Retry concurrency không thay thế dependency concurrency

Dependency có thể cần max in-flight requests tổng, bao gồm cả initial attempts và retries. Nếu chỉ giới hạn retry, initial traffic vẫn có thể quá tải backend. Dùng bulkhead/concurrency limit tổng và retry-specific limit phù hợp.

## 15. Retry amplification qua nhiều tầng

Giả sử một request đi qua gateway, service A, service B và database. Nếu mỗi tầng tự retry 3 attempts, một lỗi ở tầng cuối có thể tạo số lần gọi tăng theo tích.

\[
MaxDownstreamCalls = \prod_{i=1}^{k} MaxAttempts_i
\]

Nếu có 3 tầng, mỗi tầng tối đa 3 attempts:

\[
3 \times 3 \times 3 = 27
\]

Đây là upper bound khi mọi tầng đều retry độc lập cho mỗi lần gọi. Nếu mỗi tầng có maxRetries = 3 ngoài initial attempt, mỗi tầng có 4 attempts và tích là 64.

### Chọn một retry owner

Một số cách:

- Retry ở client gần dependency để xử lý lỗi transport cụ thể.
- Retry ở orchestration layer khi toàn operation có thể chạy lại an toàn.
- Tắt retry ở tầng trung gian nếu tầng ngoài đã quản lý deadline và idempotency.
- Chia budget giữa các tầng thay vì cho mỗi tầng toàn bộ deadline.

Không để mỗi layer tự đặt 3 retries mà không tính tổng số call.

### Truyền attempt metadata

Trace/log có thể ghi attempt number, retry reason và dependency. Không dựa vào header do caller tùy ý gửi làm nguồn sự thật cho security hoặc quota. Nếu có propagation metadata, xác thực và giới hạn giá trị.

## 16. Circuit breaker, bulkhead và retry phối hợp ra sao?

Các cơ chế giải quyết vấn đề khác nhau:

| Cơ chế | Mục đích |
|---|---|
| Timeout/deadline | Giới hạn thời gian chờ |
| Retry | Thử lại lỗi tạm thời |
| Retry budget | Giới hạn tải tăng thêm do retry |
| Rate limiter | Giới hạn tốc độ request |
| Bulkhead | Giới hạn concurrency và cô lập resource |
| Circuit breaker | Tạm ngừng gọi dependency đang lỗi |
| Load shedding | Từ chối công việc không còn capacity |
| Fallback | Trả kết quả thay thế theo contract |
| Queue | Tách thời điểm nhận và thời điểm xử lý |

### Circuit breaker không phải retry

Circuit breaker thường có các trạng thái Closed, Open và Half-Open. Khi tỷ lệ lỗi hoặc slow call vượt ngưỡng, breaker mở và từ chối call trong một khoảng. Sau đó một số probe được phép thử lại.

Retry bên trong circuit breaker có thể làm breaker thấy một operation kéo dài và che số lần failure. Đặt thứ tự rõ ràng: breaker có thể bao quanh toàn operation hoặc từng attempt, nhưng metrics và policy phải nhất quán.

Không để retry tiếp khi breaker đang Open. Half-Open chỉ cho số probe giới hạn, không để mọi request đồng loạt thử lại.

## 17. Retry không đồng nghĩa hedging

Retry tuần tự chờ attempt trước thất bại rồi mới thử lại. Hedging gửi một bản sao request tới endpoint/replica khác trước khi attempt đầu timeout, rồi hủy request thừa khi có kết quả.

Hedging có thể giảm tail latency trong một số hệ thống phân tán, nhưng tăng tải đồng thời và tạo duplicate execution. Nó cần:

- Idempotency.
- Deadline.
- Giới hạn hedge concurrency.
- Chỉ dùng cho operation an toàn.
- Hủy request thừa đúng contract.
- Metrics riêng.

Không gọi hedging là retry thông thường và không bật cho dependency đang quá tải. Trong phần lớn hệ thống, bắt đầu bằng timeout, retry budget và backoff trước khi cân nhắc hedging.

## 18. Ví dụ Java: deadline và backoff có jitter

Ví dụ sau minh họa full jitter với exponential cap. Nó không phải một retry framework hoàn chỉnh; classifier, cancellation và shared budget cần được bổ sung theo ứng dụng.

~~~java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

static long fullJitterDelayNanos(
        int retryNumber,
        Duration initialDelay,
        Duration maxDelay) {

    if (retryNumber < 1 || initialDelay.isZero() || initialDelay.isNegative()
            || maxDelay.compareTo(initialDelay) < 0) {
        throw new IllegalArgumentException();
    }

    long initial = initialDelay.toNanos();
    long maximum = maxDelay.toNanos();
    long cap = initial;

    for (int i = 1; i < retryNumber && cap < maximum; i++) {
        cap = cap > maximum / 2 ? maximum : Math.min(maximum, cap * 2);
    }

    if (cap <= 0) {
        return 0;
    }
    return ThreadLocalRandom.current().nextLong(cap);
}
~~~

Hàm giả định duration không âm, initialDelay và maxDelay nằm trong miền biểu diễn nanosecond, và initialDelay <= maxDelay. retryNumber bắt đầu từ 1 cho lần backoff đầu tiên.

### Kiểm tra deadline trước và sau backoff

~~~java
long deadline = System.nanoTime() + totalTimeout.toNanos();

long remaining = deadline - System.nanoTime();
if (remaining <= 0) {
    throw new TimeoutException("deadline exceeded");
}

long delay = fullJitterDelayNanos(
    retryNumber, initialDelay, maxDelay);

if (delay >= remaining - cleanupReserve.toNanos()) {
    throw new TimeoutException("insufficient time for another attempt");
}

TimeUnit.NANOSECONDS.sleep(delay);
~~~

Đây là đoạn minh họa. Trong code thực tế, cần kiểm tra cancellation/interruption trước khi sleep và sau khi thức dậy; phép tính deadline cần giới hạn timeout để tránh overflow. Nếu thread bị interrupt, khôi phục interrupt status hoặc propagate InterruptedException; không nuốt interrupt rồi tiếp tục retry.

### Retry loop đơn giản

~~~java
<T> T executeWithRetry(
        Callable<T> operation,
        int maxAttempts,
        long deadlineNanos) throws Exception {

    if (maxAttempts < 1) {
        throw new IllegalArgumentException();
    }

    Exception lastFailure = null;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        long remaining = deadlineNanos - System.nanoTime();
        if (remaining <= 0) {
            throw new TimeoutException("deadline exceeded");
        }

        try {
            return operation.call();
        } catch (Exception failure) {
            lastFailure = failure;

            if (failure instanceof InterruptedException) {
                Thread.currentThread().interrupt();
                throw failure;
            }

            if (!isRetryable(failure) || attempt == maxAttempts) {
                throw failure;
            }

            // Production: check idempotency, shared retry token,
            // cancellation, remaining deadline and backoff here.
            sleepWithBackoff(attempt, remaining);
        }
    }

    throw lastFailure;
}
~~~

Loop này chỉ là skeleton. operation.call() phải tự giới hạn attempt timeout theo remaining deadline và tự đóng resource của attempt trước khi ném lỗi; nếu không, một call có thể vượt deadline hoặc giữ connection qua backoff. sleepWithBackoff phải giới hạn delay và kiểm tra cancellation. Không dùng đoạn code này nguyên trạng nếu operation không idempotent hoặc chưa có shared resource budget.

## 19. Ví dụ: timeout từng attempt không vượt deadline tổng

Giả sử client cho phép đặt request timeout:

~~~java
Duration remaining = deadline.remaining();
Duration attemptTimeout =
    min(configuredAttemptTimeout, remaining.minus(cleanupReserve));

if (attemptTimeout.isNegative() || attemptTimeout.isZero()) {
    throw new TimeoutException("no time for another attempt");
}

HttpRequest request = HttpRequest.newBuilder(uri)
    .timeout(attemptTimeout)
    .GET()
    .build();
~~~

deadline.remaining() và min() là helper của ứng dụng. HttpRequest.timeout giới hạn thời gian request theo semantics của Java HttpClient, nhưng không tự bao gồm thời gian admission/connection-pool wait do application quản lý bên ngoài hoặc các bước nghiệp vụ sau response. Deadline tổng vẫn phải được kiểm tra ở mọi boundary.

Khi response có body stream, đóng hoặc tiêu thụ body trước khi retry. Không giữ response stream và connection trong lúc backoff.

## 20. Giải phóng resource giữa các attempt

Mỗi attempt có thể mượn:

- HTTP connection hoặc stream.
- DB connection và transaction.
- Response body/InputStream.
- Byte buffer/direct buffer.
- Semaphore/bulkhead permit.
- Thread hoặc executor slot.
- Temporary file.
- Trace/context object.

Trước khi backoff, phải xác định resource nào không còn cần và trả chúng.

### HTTP

- Đóng response body khi không đọc tiếp.
- Hủy request nếu client hỗ trợ và operation không còn cần.
- Không giữ pooled connection trong lúc sleep.
- Không retry khi response body chưa được đóng nếu client yêu cầu consume/close để tái sử dụng connection.
- Giới hạn response bytes để không tích lũy payload lỗi quá lớn.

### Database

- Rollback transaction thất bại.
- Đóng ResultSet/Statement.
- Trả connection về pool.
- Chỉ sau đó mới backoff.
- Retry toàn transaction nếu semantics yêu cầu.

### Queue và executor

- Không giữ worker thread trong lúc chờ backoff dài.
- Không giữ message payload lớn trong hàng đợi retry không giới hạn.
- Dùng scheduler/queue bounded hoặc durable delayed retry mechanism.
- Cancellation phải gỡ task pending và giải phóng resource owner.

### Semaphore và permit

- Release permit của attempt trước trong finally.
- Không giữ permit trong lúc backoff.
- Acquire permit mới ngay trước khi dispatch attempt tiếp theo.
- Nếu acquire permit timeout, dừng theo deadline/budget.

## 21. Retry bất đồng bộ mà không giữ thread ngủ

Với backoff dài, không dùng Thread.sleep() trên request worker. Lên lịch attempt tiếp theo bằng scheduler hoặc delayed queue bounded.

~~~java
scheduler.schedule(
    () -> retryExecutor.execute(this::runNextAttempt),
    delay.toNanos(),
    TimeUnit.NANOSECONDS
);
~~~

Đây là pseudocode. Cần xử lý executor rejection, cancellation, deadline hết hạn và scheduler shutdown. Timer callback chỉ nên dispatch công việc nhẹ; không chạy blocking I/O trên timer thread.

### Delayed retry queue cần bounded

Queue retry cũng tiêu thụ memory:

- Operation context.
- Payload hoặc reference tới payload.
- Idempotency key.
- Deadline và attempt state.
- Trace context.
- Scheduled task metadata.

Giới hạn số task và bytes. Nếu queue đầy, fail fast, shed load hoặc persist vào durable queue theo contract. Không chuyển mọi retry sang một in-memory queue vô hạn.

### Retry qua process boundary

Nếu retry delay dài hơn lifecycle của request hoặc process, cân nhắc durable retry queue/broker. Persist attempt count, next-attempt time, deadline/expiry và idempotency key. Khi replay, vẫn áp dụng retry budget, maximum age và deduplication.

Không persist monotonic timestamp từ process cũ; lưu wall-clock time/epoch hoặc relative schedule có semantics rõ ràng, rồi dựng monotonic deadline mới khi consumer nhận lại.

## 22. Cancellation và interruption

Caller có thể hủy request vì user đã rời trang, upstream timeout hoặc service đang shutdown. Không tiếp tục retry một operation mà không còn consumer cần kết quả, trừ khi nghiệp vụ yêu cầu hoàn tất độc lập.

Khi cancellation xảy ra:

1. Đánh dấu operation cancelled.
2. Ngừng schedule retry mới.
3. Hủy pending task nếu chưa chạy.
4. Yêu cầu attempt đang chạy dừng theo API.
5. Chờ owner thực tế ngừng sử dụng resource.
6. Đóng response/body/transaction và trả permit.
7. Không biến cancellation thành retryable failure.

### Interrupt không phải bằng chứng operation đã dừng

Future.cancel(true) thường yêu cầu interrupt thread. JDBC driver, native I/O hoặc HTTP client có thể không dừng ngay. Không đóng buffer hoặc trả lease khi worker vẫn đang sử dụng nó.

Cancellation cần gắn với contract của thư viện và một owner chịu trách nhiệm cleanup sau khi operation thực sự kết thúc.

### Không nuốt InterruptedException

Nếu method không thể propagate InterruptedException, thường khôi phục interrupt status bằng Thread.currentThread().interrupt() rồi kết thúc operation. Không catch rồi tiếp tục retry như một lỗi network thông thường.

## 23. Retry và message queue

Với consumer xử lý message, retry có thể được quản lý bởi broker hoặc application:

- Nack/requeue.
- Delayed retry queue.
- Visibility timeout.
- Retry topic.
- Dead-letter queue.
- Scheduler/durable retry record.

Không sleep trên consumer thread trong khi giữ delivery unacked nếu có thể dùng delayed retry mechanism. Nếu requeue ngay, message có thể tạo hot loop.

### Giới hạn retry theo attempts và age

Một message có thể có:

- Maximum delivery attempts.
- Maximum retry age.
- Per-attempt timeout.
- Backoff cap.
- Maximum payload bytes.
- DLQ terminal route.

Khi hết retry age, không tiếp tục chỉ vì attempt count chưa chạm trần. Ngược lại, message có thể hết attempt trước deadline. Cả hai giới hạn đều phải được kiểm tra.

### Redelivery count không luôn là application retry count

Broker có thể redeliver sau connection loss, consumer restart hoặc visibility timeout mà application không chủ động gửi retry. Theo dõi broker delivery count và application retry attempt riêng.

Đặt một canonical attempt metadata nếu cần, nhưng bảo đảm nó không bị reset khi message đi qua retry topic hoặc queue khác.

## 24. Timeout và retry cho HTTP client

Một policy HTTP cần phân biệt:

- DNS/connect/TLS failure.
- Connection pool acquisition timeout.
- Request write failure.
- Response header timeout.
- Body read timeout.
- HTTP status retry policy.
- Cancellation.
- End-to-end deadline.

Không retry mọi status code. Một số gợi ý:

| Outcome | Hướng xử lý |
|---|---|
| 400/422 | Thường permanent; sửa request |
| 401 | Có thể refresh credential một lần theo contract |
| 403 | Thường không retry |
| 404 | Tùy eventual consistency và nghiệp vụ |
| 409 | Conflict resolution hoặc idempotency; không retry mù |
| 408 | Có thể retry nếu operation an toàn |
| 429 | Tôn trọng Retry-After/rate limit |
| 500 | Phân loại theo API; outcome có thể không rõ |
| 502/503/504 | Có thể transient; backoff và budget |
| Connection reset | Có thể retry; side effect có thể đã tới server |
| TLS certificate validation | Không retry tự động |

### Không retry POST tạo tài nguyên nếu thiếu idempotency

Nếu client gửi POST tạo order và timeout, server có thể đã tạo order nhưng response bị mất. Gửi POST lần nữa có thể tạo order trùng.

Dùng idempotency key hoặc API operation-status. Nếu server không hỗ trợ deduplication, retry có thể không an toàn.

## 25. Timeout và retry cho database

Một số SQLState/vendor error biểu thị deadlock, serialization failure hoặc transient connection issue. Phân loại theo database và driver version.

Nguyên tắc:

- Transaction bị deadlock/serialization abort: rollback và retry toàn transaction nếu operation idempotent.
- Connection acquisition timeout: thường là local pool saturation; không tạo thêm retry waiter vô hạn.
- Query timeout: hủy statement theo driver, rollback nếu cần và đóng resources.
- Connection lost trong commit: outcome có thể ambiguous; tra idempotency record hoặc operation status.
- Constraint violation: thường là permanent/business conflict, không retry mù.

Đặt query timeout nhỏ hơn remaining deadline. Transaction timeout và pool acquire timeout cũng phải nằm trong cùng deadline tổng.

## 26. Retry storm và overload cascade

Retry storm thường xuất hiện theo chuỗi:

1. Dependency chậm hoặc lỗi.
2. Client timeout.
3. Client retry làm traffic tăng.
4. Dependency càng quá tải.
5. Connection pool và queue chạm giới hạn.
6. Request timeout tăng.
7. Nhiều tầng retry đồng thời.
8. CPU, network và memory bị tiêu thụ bởi retry thay vì request mới.

~~~mermaid
flowchart TD
    A[Dependency latency rises] --> B[Requests time out]
    B --> C[Clients retry]
    C --> D[Traffic amplification]
    D --> E[Dependency saturation]
    E --> F[Pool and queue exhaustion]
    F --> B
~~~

### Dấu hiệu nhận biết

- Retry rate tăng cùng dependency latency.
- Request volume ổn định nhưng backend request count tăng.
- 429/503/timeout tăng.
- Connection pool pending và active tăng.
- Executor queue/rejection tăng.
- CPU/network tăng trong khi success throughput giảm.
- Deadline exceeded tăng.
- Circuit breaker mở thường xuyên.
- Nhiều service cùng có spike retry.

### Cách giảm tải

- Dừng retry không an toàn hoặc không cần thiết.
- Giảm retry budget.
- Tăng backoff/jitter.
- Giới hạn concurrency và queue.
- Mở circuit breaker.
- Shed non-critical traffic.
- Giảm payload/response work.
- Tạm ngừng background refresh/batch.
- Giảm fan-out và retry lồng nhau.
- Khôi phục dependency capacity trước khi tăng client traffic.

Không tăng pool size ngay khi pool cạn mà chưa kiểm tra dependency. Thêm connection có thể làm database/service quá tải hơn.

## 27. Observability cho retry budget

Theo dõi theo dependency, operation và workload class.

### Attempts và kết quả

- operation_started_total.
- attempt_started_total.
- retry_scheduled_total.
- retry_executed_total.
- retry_abandoned_total theo reason.
- attempts_per_operation histogram.
- operation_success/failure.
- final_error_class.

### Time

- end-to-end duration.
- remaining deadline khi bắt đầu attempt.
- attempt duration.
- backoff duration.
- queue/admission wait.
- pool acquire wait.
- time spent cleaning up.
- deadline exceeded count.

### Resources

- in-flight initial attempts.
- in-flight retries.
- retry token balance.
- retry queue depth/bytes.
- executor queue and rejection.
- connection pool active/idle/pending.
- socket count.
- heap/live set and allocation rate.
- response bytes retained.
- cancellation-to-stop latency.

### Dependency health

- request rate và success rate.
- status/error code.
- latency p50/p95/p99.
- rate-limit response.
- server Retry-After.
- circuit breaker state.
- backend saturation nếu có.

Không dùng raw request ID, user ID hoặc URL có query parameter làm metric label. Dùng dependency name, operation template, outcome class và retry reason ổn định.

### Retry ratio

Có thể theo dõi:

\[
RetryRatio =
\frac{RetryAttempts}{InitialAttempts}
\]

Đây là tỷ lệ retry attempt trên initial attempt, không phải tỷ lệ operation có retry. Hai metric khác nhau:

- Retry attempt ratio: số lần gọi thêm trên số initial call.
- Retried operation ratio: số operation có ít nhất một retry trên tổng operation.

Báo cả hai để phân biệt một số ít operation retry rất nhiều với nhiều operation retry một lần.

## 28. Ví dụ budget và cách tính

Giả sử một service có 10.000 initial requests/giây và shared retry budget cho phép retry traffic bằng tối đa 5% initial traffic trong cửa sổ đo.

\[
RetryRateLimit = 10{,}000 \times 0.05 = 500\ retries/second
\]

Nếu dependency đang lỗi và client muốn retry 2.000 lần/giây, chỉ 500 retry/giây có thể được admission theo budget; phần còn lại phải fail, fallback hoặc chờ durable retry queue tùy semantics.

Đây là ví dụ về tỷ lệ, không phải cấu hình phổ quát. Cần thêm:

- Burst capacity.
- Per-dependency token bucket.
- Maximum in-flight retry.
- Deadline còn lại.
- Per-operation max attempts.
- Backend capacity và rate limit.
- Retry traffic của các service khác.

### Attempt budget và thời gian budget

Giả sử maxAttempts = 3, deadline = 1.5s, attemptTimeout = 500ms, backoff caps 100ms và 200ms:

- Attempt 1 có thể tiêu thụ tối đa 500ms.
- Backoff 1 tối đa 100ms.
- Attempt 2 tối đa 500ms.
- Backoff 2 tối đa 200ms.
- Attempt 3 chỉ còn tối đa phần deadline còn lại, trừ cleanup reserve.

Tổng worst-case theo cấu hình có thể chạm 1.8s nếu cộng độc lập. Do đó attempt cuối phải bị cắt theo remaining deadline; không được xem các timeout là ngân sách cộng thêm ngoài deadline.

## 29. Thiết kế cấu hình retry dễ kiểm soát

Một policy nên gom các giá trị có quan hệ:

~~~yaml
retry:
  maxAttempts: 3
  totalDeadline: 2s
  attemptTimeout: 700ms
  initialBackoff: 50ms
  maxBackoff: 300ms
  multiplier: 2.0
  jitter: full
  cleanupReserve: 100ms
  maxRetryTokensPerOperation: 2
  maxInFlightRetries: 40
  retryBudget:
    ratio: 0.05
    burst: 20
  retryable:
    - CONNECTION_RESET
    - TEMPORARY_UNAVAILABLE
    - RATE_LIMITED
~~~

Đây là cấu hình minh họa, không phải YAML schema chuẩn. Validation nên kiểm tra:

- maxAttempts >= 1.
- Duration dương và nằm trong miền hợp lệ.
- attemptTimeout không vượt total deadline một cách vô nghĩa.
- maxBackoff không âm và không nhỏ hơn initial nếu policy yêu cầu.
- Cleanup reserve nhỏ hơn total deadline.
- Retry token và concurrency không âm.
- Retryable error list không bao gồm cancellation, validation hoặc permanent business error.
- Retry policy không vượt rate limit/dependency contract.

Không để config sai âm thầm biến retry thành vô hạn hoặc sleep 0 ms.

## 30. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Không giới hạn attempts | Hot loop và tải tăng | maxAttempts rõ ràng |
| Chỉ giới hạn attempts | Một attempt treo quá lâu | Deadline tổng và phase timeout |
| Mỗi layer reset timeout | Tổng latency vượt SLO | Truyền remaining deadline |
| Retry mọi exception | Lặp lỗi permanent | Error classifier |
| Retry POST không idempotent | Duplicate side effect | Idempotency key |
| Retry timeout như chắc chắn thất bại | Operation remote có thể đã commit | Xử lý ambiguous outcome |
| Backoff cố định không jitter | Client retry đồng loạt | Exponential backoff + jitter |
| Không tôn trọng Retry-After | Vi phạm rate limit | Chờ ít nhất server yêu cầu |
| Chỉ per-request budget | Retry storm toàn service | Shared retry budget |
| Chỉ token bucket | Nhiều retry đồng thời | Max in-flight/bulkhead |
| Giữ connection trong backoff | Pool exhaustion | Close/rollback trước delay |
| Sleep trên request worker | Thread starvation | Async scheduler/delayed queue |
| Retry pool exhaustion | Tạo thêm waiter | Admission control/fail fast |
| Retry lồng nhau ở mọi layer | Amplification | Chọn retry owner và chia budget |
| Cancel Future rồi trả resource | Worker vẫn dùng resource | Chờ operation thực sự dừng |
| Queue retry vô hạn | Heap tăng/OOM | Bounded queue hoặc durable retry |
| Không đo retry attempts | Không thấy traffic amplification | Metrics theo attempt và operation |
| Retry sau deadline | Tạo work vô ích | Check remaining trước dispatch |
| Backoff vượt deadline | Giữ request vô ích | Abandon nếu không còn thời gian |
| Retry DB statement trong transaction đã abort | Transaction vẫn lỗi | Rollback và retry toàn transaction |

## 31. Quy trình điều tra retry tăng bất thường

Khi retry rate tăng:

1. Xác định dependency, operation và phiên bản client bị ảnh hưởng.
2. So sánh initial request rate với retry attempt rate.
3. Xem error class: timeout, 429/503, connection reset hay local saturation.
4. Kiểm tra deadline và attempt timeout có bị reset ở các layer không.
5. Xem maxAttempts, backoff, jitter và Retry-After.
6. Kiểm tra shared retry token balance và in-flight retry count.
7. Xem connection pool pending/active, executor queue và queue bytes.
8. Tìm retry amplification qua gateway/service/client.
9. Xác minh operation idempotent hoặc có idempotency key.
10. Kiểm tra attempt trước có thể vẫn đang chạy sau timeout không.
11. Giảm retry budget/concurrency và mở circuit breaker khi cần.
12. Chỉ tăng traffic trở lại khi dependency phục hồi và latency ổn định.

Không chỉ nhìn số lần retry trung bình. Một vài request retry nhiều lần có thể tạo tail latency rất lớn; xem phân bố attempts per operation và oldest pending retry.

## 32. Kiểm thử retry và deadline

Một bộ kiểm thử nên bao gồm:

- Thành công ngay ở attempt đầu.
- Lỗi retryable rồi thành công.
- Lỗi permanent không retry.
- Hết maxAttempts.
- Deadline hết trước attempt tiếp theo.
- Deadline hết trong attempt.
- Backoff bị cắt bởi deadline.
- Retry-After lớn hơn remaining deadline.
- Retry token hết.
- Retry semaphore/queue đầy.
- Cancellation trước backoff.
- Cancellation trong attempt.
- Interrupt trong sleep.
- Timeout sau khi server đã commit side effect.
- Duplicate request với cùng idempotency key.
- Connection pool acquire timeout.
- DB deadlock/serialization failure.
- Cleanup/rollback ném exception.
- Executor reject delayed retry.
- Process shutdown khi retry đang pending.
- Retry lồng nhau qua nhiều service.
- Dependency 429/503 và phục hồi.

### Assertions quan trọng

- Tổng attempt không vượt maxAttempts.
- Không dispatch attempt sau deadline.
- Mọi attempt timeout bị cắt theo remaining deadline.
- Retry chỉ xảy ra với classifier cho phép.
- Không retry cancellation.
- Resource được release trước backoff.
- Retry token/concurrency không vượt budget.
- Một idempotency key không tạo duplicate side effect.
- Delayed queue không vượt capacity.
- Metrics phân biệt attempt, operation và retry reason.

### Fault injection

Dùng test server hoặc dependency giả để mô phỏng:

- Response chậm hơn timeout.
- Connection reset sau khi nhận request body.
- Server commit rồi đóng socket trước response.
- 429 với Retry-After.
- 503 theo burst.
- Database deadlock.
- Connection pool hết slot.
- Executor shutdown/rejection.
- Process restart khi retry đang pending.

Mục tiêu là kiểm chứng failure window và cleanup, không chỉ kiểm tra hàm backoff trả đúng con số.

## 33. Checklist code review

- [ ] maxAttempts được định nghĩa gồm initial attempt.
- [ ] Có deadline tổng cho operation.
- [ ] Dùng monotonic clock để đo elapsed time trong process.
- [ ] Deadline/remaining time được truyền qua service boundary.
- [ ] Timeout từng phase không reset deadline.
- [ ] Có cleanup reserve nếu operation cần cleanup sau timeout.
- [ ] Error classifier tách retryable và permanent.
- [ ] Cancellation và deadline exceeded không retry.
- [ ] Operation idempotent hoặc có idempotency key ổn định.
- [ ] Ambiguous outcome được xử lý.
- [ ] Exponential backoff có cap và jitter.
- [ ] Retry-After được tôn trọng.
- [ ] Có per-operation retry allowance.
- [ ] Có shared retry budget theo service/dependency.
- [ ] Có max in-flight retry và bounded delayed queue.
- [ ] Không giữ connection, transaction, buffer hoặc permit trong backoff.
- [ ] Không ngủ trên request worker cho delay dài.
- [ ] Retry owner được xác định để tránh amplification.
- [ ] Circuit breaker/bulkhead/load shedding phối hợp với retry.
- [ ] Cancellation chờ operation thực sự dừng trước cleanup.
- [ ] Metrics phân biệt attempt, operation, retry reason và budget exhaustion.
- [ ] Test crash/timeout/ambiguous outcome/cancellation và overload.

## Kết luận

Retry chỉ hữu ích khi lỗi có khả năng tạm thời, operation có thể chạy lại an toàn và hệ thống còn đủ thời gian cùng capacity để thử lại. Một policy cần giới hạn tổng attempts, deadline toàn operation và resource budget dùng chung; đồng thời đặt timeout theo từng phase, backoff có jitter và classifier rõ ràng.

Deadline phải được truyền xuyên suốt các tầng thay vì reset ở mỗi service. Attempt timeout phải nhỏ hơn hoặc bằng remaining deadline sau khi dành thời gian cleanup. Timeout không chứng minh remote operation đã dừng hoặc chưa commit, vì vậy idempotency là điều kiện quan trọng khi outcome không xác định.

Giải phóng connection, transaction, response body, buffer và permit trước backoff. Không giữ worker thread ngủ hoặc queue retry không giới hạn. Shared retry budget, concurrency limit, circuit breaker và load shedding giúp ngăn retry storm; metrics theo attempt, deadline, token, queue và pool cho biết retry đang phục hồi request hay đang khuếch đại sự cố.

Một retry policy tốt kết thúc khi hết attempts, hết deadline, hết retry budget hoặc operation bị hủy. Khi các giới hạn đó được áp dụng nhất quán, retry có thể xử lý lỗi tạm thời mà không biến tài nguyên runtime thành nguồn gây quá tải thứ cấp.

