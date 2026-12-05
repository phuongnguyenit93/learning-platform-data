# Ngăn retry nhiều tầng khuếch đại tải và giữ connection

Retry giúp một request vượt qua lỗi tạm thời, nhưng mỗi lần thử lại cũng tạo thêm tải lên service, database, broker và network. Khi nhiều tầng cùng retry, số lần gọi có thể nhân lên theo cấp số nhân. Nếu request còn giữ connection lease, transaction, response body hoặc buffer trong lúc backoff, retry còn làm cạn pool và giữ tài nguyên lâu hơn đúng lúc dependency đang chậm.

Thiết kế an toàn cần một tầng sở hữu retry rõ ràng, giới hạn số attempt và tổng ngân sách retry theo dependency, truyền cùng deadline qua mọi lần thử, chỉ retry lỗi có thể phục hồi và bảo đảm operation an toàn khi chạy lại. Trước khi chờ backoff, phải kết thúc attempt hiện tại và trả connection/session/stream về owner. Circuit breaker, bulkhead và admission control giúp giảm tải khi dependency suy giảm; retry không được dùng để che giấu quá tải.

## 1. Retry amplification xảy ra như thế nào?

Một request có thể đi qua nhiều tầng có retry riêng:
- API client hoặc SDK.
- HTTP client.
- Service mesh hoặc proxy.
- API gateway.
- Business service.
- JDBC driver hoặc database client.
- Message broker producer.
- Downstream service khác.

Nếu mỗi tầng tự retry mà không biết tầng phía trên cũng retry, một lỗi nhỏ có thể tạo ra rất nhiều operation.

### 1.1. Số attempt nhân lên qua các tầng

Giả sử mỗi tầng cho phép tối đa 3 attempts, tính cả lần đầu:

~~~text
Caller:       3 attempts
  Service A:  3 attempts cho mỗi lần Caller gọi
    Service B: 3 attempts cho mỗi lần Service A gọi

Worst-case ở Service B = 3 × 3 × 3 = 27 attempts
~~~

Nếu cấu hình được diễn đạt là 3 retries cộng với lần gọi đầu, mỗi tầng có 4 attempts:

~~~text
4 × 4 × 4 = 64 attempts ở tầng cuối
~~~

Công thức tổng quát:

~~~text
downstream attempts
    = original logical requests
      × product(max attempts at each retrying layer)
~~~

Nếu một request còn fan-out tới F dependency hoặc partition, tổng operation có thể tiếp tục nhân với F. Đây là lý do một lỗi timeout ở downstream có thể tạo ra tải lớn hơn nhiều so với traffic gốc.

### 1.2. Retry có thể tạo vòng lặp khuếch đại

Một tình huống phổ biến:
1. Database chậm, query vượt timeout.
2. Repository retry query.
3. Service layer retry toàn bộ method.
4. HTTP client retry request.
5. Gateway retry request vì nhận 503.
6. Caller retry vì timeout.

Mỗi tầng không biết các tầng khác đã thử lại. Trong khi đó, database đang xử lý query cũ hoặc hủy query chậm, các attempt mới tiếp tục chiếm connection và CPU.

### 1.3. Retry làm tăng concurrency, không chỉ số request

Nếu mỗi attempt mất thời gian lâu hơn vì dependency đang chậm, attempt cũ có thể chưa kết thúc khi attempt mới bắt đầu. Khi retry chồng lấn, số operation in-flight tăng.

Tổng tải thực tế phụ thuộc:
- Số request gốc.
- Số attempt trên mỗi tầng.
- Thời gian một attempt còn chạy sau timeout.
- Fan-out.
- Mức concurrency.
- Retry backoff và queue.
- Khả năng cancellation thực sự dừng operation cũ.

Không giả định client timeout có nghĩa server đã dừng xử lý.

## 2. Chọn một tầng sở hữu retry

Mỗi operation nên có một tầng chịu trách nhiệm chính về retry policy. Các tầng khác chỉ retry nội bộ khi điều đó đã được tính vào ngân sách tổng và được quan sát.

Ví dụ:
- Business service sở hữu retry toàn operation HTTP.
- HTTP client chỉ retry một số lỗi transport nếu policy này được tính vào attempt budget.
- Service mesh không retry thêm cùng route, hoặc được cấu hình với một ngân sách rõ ràng.
- JDBC driver không âm thầm retry transaction nếu application cũng retry transaction.
- Message consumer retry bằng broker redelivery hoặc application retry queue theo một policy thống nhất.

### 2.1. Retry ownership matrix

| Tầng | Vai trò | Quyết định cần thống nhất |
| --- | --- | --- |
| Caller/API gateway | Có thể retry khi nhận lỗi từ service | Có retry cùng request ID không? |
| Business service | Biết idempotency và deadline nghiệp vụ | Có phải owner chính của retry không? |
| HTTP/Redis/DB client | Có thể có retry transport nội bộ | Số lần retry ẩn là bao nhiêu? |
| Service mesh/proxy | Có thể retry connect hoặc status code | Có trùng retry ở application không? |
| Message broker | Redelivery, retry topic hoặc DLQ | Attempt count và expiry nằm ở đâu? |
| Database | Deadlock/serialization retry theo transaction | Có retry cả transaction ở application không? |

Một policy tốt ghi rõ retry owner cho từng dependency và từng operation. Không chỉ ghi “retry tối đa 3 lần”; cần ghi tầng nào đếm attempt, attempt nào được tính, và tầng nào chịu trách nhiệm khi hết budget.

### 2.2. Kiểm kê retry ẩn

Trước khi thêm retry ở application, kiểm tra:
- HTTP client retry-on-connection-failure.
- SDK retry policy.
- Proxy/service mesh retry.
- JDBC driver hoặc transaction framework retry.
- Broker redelivery và consumer retry.
- DNS resolver hoặc connection establishment retry.
- Load balancer failover.
- Retry trong wrapper/helper nội bộ.

Đọc đúng cấu hình và version. Một thư viện có thể retry connect nhưng không retry request body; một proxy có thể retry chỉ trước khi request được gửi. Những khác biệt này ảnh hưởng cả semantics lẫn số attempt.

### 2.3. Không retry ở mọi tầng để tăng độ tin cậy

Retry nhiều tầng thường làm lỗi kéo dài và khó phân loại. Thay vào đó:
- Chọn một owner chính hiểu idempotency.
- Giữ retry transport ẩn ở mức nhỏ và được tính vào budget.
- Truyền request ID, attempt number và deadline.
- Ghi rõ khi nào operation không thể retry an toàn.
- Dừng retry khi dependency có dấu hiệu quá tải.

## 3. Phân biệt attempt, retry và logical request

Một logical request là một đơn vị nghiệp vụ từ caller. Attempt là một lần thực hiện operation đến dependency. Retry là attempt bổ sung sau lần đầu.

Ví dụ:
- 1 logical request.
- Attempt 1 timeout.
- Attempt 2 nhận 503.
- Attempt 3 thành công.

Kết quả là 1 logical request, 3 attempts, 2 retries.

Metrics và logs cần tách ba khái niệm này. Nếu chỉ đếm request cuối cùng, retry storm có thể bị che khuất vì tỷ lệ success vẫn cao trong khi dependency nhận lượng operation gấp nhiều lần.

### 3.1. Không reset attempt count qua tầng con

Nếu service A nhận request với attempt number 2 rồi gọi service B, service B không nên tự hiểu đó là logical attempt 1 để áp dụng một policy không giới hạn. Có thể truyền metadata:
- Logical operation ID.
- Parent attempt ID.
- Retry owner.
- Attempt number.
- Original deadline.
- Remaining budget hoặc retry budget token.

Không nhất thiết truyền mọi chi tiết nội bộ ra public API; nhưng tracing và internal context phải giúp nhận ra operation nào là retry của operation nào.

## 4. Retry budget theo dependency

Giới hạn max attempts trên từng request là cần thiết nhưng chưa đủ. Khi traffic gốc tăng, tổng số retries vẫn có thể rất lớn. Retry budget giới hạn tổng retry được phép trong một khoảng thời gian hoặc theo tỷ lệ request gốc.

### 4.1. Token bucket cho retry

Một retry budget có thể dùng token bucket:
- Request gốc không tiêu token retry.
- Mỗi retry bổ sung cần một token.
- Token được nạp lại theo tốc độ cấu hình.
- Bucket có burst capacity hữu hạn.
- Hết token thì không retry, trả lỗi gốc hoặc lỗi overload phù hợp.

Ví dụ:
- Bucket tối đa 100 token.
- Refill 10 token/giây.
- Mỗi retry tiêu một token.
- Khi downstream lỗi diện rộng, retries không thể tăng vô hạn theo số caller.

Đây là con số minh họa; phải chọn theo capacity và SLO của dependency.

### 4.2. Budget theo tỷ lệ retry

Một policy khác giới hạn tỷ lệ retries so với request gốc trong một cửa sổ:
- 1.000 original requests.
- Cho phép tối đa 50 retries bổ sung.
- Retry ratio tối đa 5% trong cửa sổ đó.

Nếu tỷ lệ retry vượt budget, ngừng retry bổ sung hoặc chỉ cho phép probe rất hạn chế. Tỷ lệ này cần tính trên logical request và attempts nhất quán, tránh đếm retry của một tầng thành original request ở tầng khác.

### 4.3. Budget cần scope theo dependency

Không dùng một token bucket chung cho mọi dependency nếu một dependency lỗi có thể tiêu hết ngân sách của tất cả dependency khác.

Nên có budget riêng theo:
- Dependency hoặc cluster.
- Operation class nếu latency/capacity khác nhau.
- Tenant hoặc priority class nếu cần fairness.
- Instance và fleet-level policy.

Local budget bảo vệ từng process; fleet-wide budget hoặc quota ở gateway/coordinator giúp kiểm soát tổng tải khi có nhiều replica. Nếu chỉ có local budget, tổng retries tối đa có thể bằng budget mỗi instance nhân số replica.

### 4.4. Retry budget không thay thế max attempts

Kết hợp:
- Max attempts per logical request.
- Max elapsed time/deadline.
- Retry token budget.
- Backoff cap.
- Concurrency/bulkhead limit.

Một request không được tiếp tục retry chỉ vì còn token nếu deadline đã hết hoặc attempt limit đã đạt.

## 5. Chỉ retry lỗi có thể phục hồi

Không phải mọi exception hoặc status code đều nên retry. Retry chỉ có ý nghĩa khi lỗi có khả năng tạm thời và operation có thể chạy lại an toàn.

### 5.1. Có thể cân nhắc retry

Tùy protocol và operation:
- Connection failure xảy ra trước khi request được gửi.
- Một số lỗi reset/network transient.
- HTTP 429 hoặc 503 nếu policy cho phép và có thời gian chờ phù hợp.
- HTTP 502/504 trong một số kiến trúc gateway.
- Database deadlock hoặc serialization failure khi retry toàn bộ transaction.
- Broker unavailable tạm thời.
- DNS hoặc endpoint failover được xác định là transient.

Phải kiểm tra request đã được gửi đến đâu và side effect có thể đã xảy ra chưa.

### 5.2. Không nên retry mặc định

- Validation error hoặc malformed request.
- Authentication/authorization failure.
- Business rule rejection.
- Permanent configuration hoặc certificate error.
- Unsupported protocol/version.
- Caller cancellation.
- Deadline đã hết.
- Local queue/pool exhaustion do chính service quá tải.
- Lỗi dữ liệu không thể sửa bằng cách thử lại.

Retry khi pool acquisition timeout cục bộ có thể tạo thêm waiter và làm pool pressure nặng hơn. Thường nên reject/backpressure hoặc giảm admission thay vì retry ngay.

### 5.3. Timeout có kết quả không xác định

Nếu client timeout sau khi gửi request, server có thể:
- Chưa nhận request.
- Đã nhận nhưng chưa bắt đầu.
- Đang xử lý.
- Đã commit side effect nhưng response chưa đến.
- Đã trả response nhưng network làm mất response.

Vì vậy timeout không chứng minh operation thất bại. Chỉ retry khi có idempotency hoặc protocol cho phép xác định kết quả.

## 6. Idempotency và khả năng phát lại request

Idempotent operation có thể được thực hiện lặp lại mà không làm thay đổi kết quả nghiệp vụ ngoài ý muốn. GET thường được thiết kế an toàn hơn POST, nhưng semantics thực tế vẫn phụ thuộc endpoint. PUT/DELETE có thể idempotent theo contract, nhưng implementation cần bảo đảm.

Với operation tạo đơn hàng, chuyển tiền hoặc tạo resource:
- Dùng idempotency key ổn định cho logical request.
- Lưu kết quả theo key ở phía server.
- Cùng key và cùng payload trả về kết quả đã xử lý.
- Phát hiện cùng key nhưng payload khác.
- Giữ deduplication record đủ lâu để bao phủ retry window.

### 6.1. Idempotency key không đổi giữa các attempts

Không tạo key mới cho mỗi retry. Nếu key đổi, server không nhận ra đây là cùng một logical operation và có thể thực hiện side effect nhiều lần.

Có thể ghi attempt number riêng, nhưng giữ logical operation ID/idempotency key không đổi.

### 6.2. Request body phải phát lại được

Retry upload cần nguồn body có thể đọc lại:
- byte[] hoặc immutable payload có thể tạo publisher mới.
- File có thể mở lại từ đầu nếu file còn tồn tại và không bị sửa.
- InputStream dùng một lần thường không thể phát lại.
- Streaming source có side effect có thể không replay được.

Nếu body không replayable, không tự động retry sau khi đã bắt đầu gửi. Có thể spool body vào file có quota hoặc yêu cầu caller cung cấp replayable body factory.

### 6.3. Transaction và retry

Nếu một statement lỗi do deadlock hoặc serialization conflict, thường phải rollback transaction rồi chạy lại toàn bộ transaction với connection/transaction mới. Không tiếp tục transaction đã bị đánh dấu rollback-only.

Nếu timeout xảy ra trong commit, client có thể không biết commit đã thành công hay chưa. Cần idempotency key, transaction status lookup hoặc reconciliation trước khi retry side effect.

## 7. Deadline tổng phải bao trùm tất cả attempts

Mỗi attempt không được nhận lại toàn bộ timeout ban đầu. Retry phải dùng chung deadline từ logical request.

Dùng monotonic clock trong một process:

~~~java
long deadlineNanos =
        System.nanoTime() + TimeUnit.SECONDS.toNanos(3);

long remainingNanos() {
    return deadlineNanos - System.nanoTime();
}
~~~

Trước mỗi phase:
- Kiểm tra remaining time.
- Giới hạn connect/read/query timeout theo remaining budget.
- Trừ thời gian backoff.
- Giữ một phần safety margin cho cleanup và trả response.
- Không bắt đầu attempt mới nếu không còn đủ thời gian hữu ích.

### 7.1. Timeout từng attempt và deadline tổng

Ví dụ:
- Deadline tổng: 3 giây.
- Attempt 1: tối đa 900 ms.
- Backoff: 100 ms.
- Attempt 2: tối đa 900 ms.
- Backoff: 200 ms.
- Attempt 3: chỉ được chạy nếu còn đủ ngân sách.

Các con số chỉ minh họa. Nếu attempt 1 mất 1,4 giây, attempt 2 không thể được cấp lại 900 ms cộng với toàn bộ backoff mà vượt deadline tổng.

### 7.2. Deadline xuyên qua service boundary

Service A còn 1 giây deadline thì không gửi cho service B timeout 5 giây. Child operation phải nhận deadline hoặc remaining budget nhỏ hơn parent, có safety margin cho A cleanup và response.

Không tin header deadline từ caller một cách vô điều kiện. Validate giá trị, giới hạn maximum và dùng clock policy phù hợp. Với cross-process, truyền absolute deadline UTC hoặc remaining budget theo protocol đã thống nhất; chuyển sang monotonic deadline local khi nhận.

### 7.3. Deadline và timeout phase

Connect timeout, pool acquisition timeout, query timeout và read timeout bảo vệ các phase riêng. Chúng không cộng thêm ngân sách ngoài deadline. Mỗi phase phải bị giới hạn bởi phần remaining time.

## 8. Backoff và jitter để tránh retry đồng loạt

Nếu nhiều caller gặp cùng lỗi và đều retry sau đúng 1 giây, chúng có thể tạo một đợt tải mới cùng thời điểm. Đây là synchronized retry storm.

Exponential backoff tăng khoảng chờ theo attempt:
~~~text
capDelay = min(maxDelay, baseDelay × 2^(attempt - 1))
~~~

Full jitter chọn delay ngẫu nhiên trong khoảng:
~~~text
delay = random(0, capDelay)
~~~

Ví dụ base 100 ms, max 2 giây:
- Retry 1: random 0–100 ms.
- Retry 2: random 0–200 ms.
- Retry 3: random 0–400 ms.
- Retry 4: random 0–800 ms.
- Các retry sau: cap ở 2 giây.

### 8.1. Vì sao jitter quan trọng?

Jitter phân tán retries theo thời gian, tránh hàng nghìn caller cùng retry ở một mốc. Nó giảm đỉnh concurrency nhưng không làm retry miễn phí; tổng retry vẫn phải bị giới hạn bằng budget và deadline.

### 8.2. Retry-After

Với HTTP 429 hoặc 503, server có thể gửi Retry-After:
- Parse delta-seconds hoặc HTTP date theo contract.
- Không retry trước thời điểm server yêu cầu.
- Giới hạn thời gian chờ theo deadline tổng.
- Nếu Retry-After vượt remaining deadline, dừng retry.
- Không bỏ qua max attempts và retry budget.

Không coi Retry-After là lệnh phải chờ vô hạn. Caller vẫn cần deadline và admission policy.

### 8.3. Không giữ worker thread chỉ để sleep

Với synchronous code đơn giản, Thread.sleep có thể phù hợp ở tải thấp nếu thread không giữ scarce resource. Với hệ thống nhiều task, dùng scheduler/delayed queue có giới hạn để lên lịch attempt sau.

Scheduled retry vẫn chiếm queue slot và payload memory. Nó cần max pending, deadline, cancellation và cleanup như queue task thông thường.

## 9. Không giữ connection trong lúc backoff

Một lỗi phổ biến là đặt retry loop bên trong scope đang giữ connection lease:

~~~java
try (ConnectionLease lease = pool.acquire()) {
    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        try {
            return callDependency(lease);
        } catch (TransientFailure failure) {
            sleep(backoff(attempt));
        }
    }
}
~~~

Nếu callDependency thất bại nhưng lease vẫn mở, code giữ connection trong toàn bộ backoff. Nhiều request làm tương tự sẽ chiếm hết pool dù không có operation nào đang sử dụng connection.

### 9.1. Kết thúc attempt trước khi backoff

Mẫu đúng về lifecycle:

~~~java
for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
        return executeOneAttempt();
    } catch (RetryableFailure failure) {
        if (!retryPolicy.mayRetry(attempt, failure, deadline)) {
            throw failure;
        }
    } // executeOneAttempt đã đóng response/lease tại đây

    sleepOrScheduleRetry(backoffFor(attempt));
}
~~~

Mỗi executeOneAttempt phải:
- Acquire connection trong scope riêng.
- Gửi request và consume/close response body.
- Đóng statement/result set hoặc trả lease.
- Không trả resource về pool khi I/O còn chạy.
- Ném lỗi retryable sau khi cleanup attempt đã hoàn tất.

Backoff xảy ra ngoài connection lease, transaction và response stream.

### 9.2. HTTP response body phải được đóng

Nếu response body là stream:
- Đọc hết body khi có thể tái sử dụng connection.
- Hoặc cancel/close body theo contract.
- Không giữ InputStream qua thời gian backoff.
- Không retry khi body cũ còn đang được đọc bởi worker khác.

Nếu response lỗi có body lớn, có thể đọc một lượng giới hạn để ghi diagnostic rồi đóng phần còn lại theo API. Không buffer toàn bộ error body không giới hạn.

### 9.3. JDBC transaction phải kết thúc trước retry

Khi retry transaction:
1. Hủy/đợi statement cũ kết thúc.
2. Rollback transaction cũ nếu còn hợp lệ.
3. Đóng ResultSet và Statement.
4. Trả connection lease.
5. Chờ backoff mà không giữ connection.
6. Lấy connection mới và bắt đầu transaction mới.

Không ngủ trong transaction đang giữ row lock hoặc connection. Nếu commit có kết quả không xác định, kiểm tra idempotency/status trước khi chạy lại.

### 9.4. Thread và virtual thread vẫn là tài nguyên

Virtual thread làm việc chờ thread rẻ hơn trong nhiều workload, nhưng không làm connection, file descriptor, direct memory hoặc downstream quota trở nên vô hạn. Không giữ connection trong lúc virtual thread ngủ backoff. Dùng semaphore/bulkhead để giới hạn resource thực sự khan hiếm.

## 10. Retry budget và connection pool phải phối hợp

Một pool giới hạn số connection, còn retry budget giới hạn số lần gọi lại. Nếu retry tăng, connection acquisition và lease rate cũng tăng.

Cần theo dõi:
- Pool active/leased.
- Pool idle/available.
- Pool pending/waiters.
- Connection acquisition latency.
- Connection lease duration.
- Query/request duration.
- Retry count theo dependency.
- Retry budget remaining.
- Backoff duration.
- In-flight attempts.
- Connection creation/churn.

### 10.1. Pool exhaustion có thể là nguyên nhân, không phải lỗi cần retry

Nếu caller chờ pool rồi acquisition timeout:
- Không retry acquisition liên tục trong cùng request.
- Không giữ thêm resource khác khi chờ.
- Reject/backpressure nếu pool pending đã cao.
- Tìm connection bị giữ lâu, leak hoặc query chậm.
- Chỉ tăng pool khi database hoặc remote dependency còn capacity.

Retry local pool acquisition có thể làm pending queue dài hơn và giữ request context lâu hơn.

### 10.2. Không giữ semaphore permit qua backoff nếu permit giới hạn active operation

Nếu semaphore giới hạn concurrent operation thực sự đang gọi dependency, release permit sau khi attempt kết thúc trước khi backoff. Khi attempt tiếp theo bắt đầu, acquire lại permit.

Nếu permit đại diện ownership toàn bộ logical workflow hoặc reservation nghiệp vụ, semantics có thể khác; đặt tên và scope rõ. Không giữ permit scarce chỉ vì caller đang chờ thời gian retry.

### 10.3. Retry budget có thể dừng trước khi pool cạn

Khi dependency chậm:
- Retry token bucket nhanh chóng cạn.
- Request mới vẫn có thể chạy attempt đầu theo admission policy.
- Retry bổ sung bị từ chối.
- Circuit breaker có thể mở nếu failure rate vượt ngưỡng.
- Bulkhead giới hạn số operation đang in-flight.

Cách này giảm áp lực do retries trong khi vẫn cho phép traffic mới được xử lý theo capacity còn lại.

## 11. Circuit breaker, bulkhead và admission control

Các cơ chế này bổ sung cho retry:

| Cơ chế | Mục tiêu | Hành vi khi dependency lỗi |
| --- | --- | --- |
| Retry | Thử lại lỗi transient | Tạo attempt bổ sung có giới hạn |
| Retry budget | Giới hạn tổng retries | Từ chối retry khi hết token |
| Circuit breaker | Ngăn gọi dependency đang lỗi | Open, fail fast; sau đó probe có giới hạn |
| Bulkhead | Giới hạn concurrency theo dependency | Không cho một dependency chiếm toàn bộ worker/connection |
| Admission control | Giới hạn công việc được nhận | Reject hoặc queue bounded khi quá tải |
| Rate limiter | Giới hạn tốc độ request | Delay/reject theo quota |
| Deadline | Giới hạn tổng thời gian | Dừng bước mới khi hết ngân sách |

### 11.1. Circuit breaker không phải retry loop

Circuit breaker thường có CLOSED, OPEN và HALF_OPEN:
- CLOSED: cho request đi qua và đo lỗi.
- OPEN: fail fast trong thời gian cooldown.
- HALF_OPEN: cho một số probe hạn chế.
 
Không retry liên tục khi breaker đang OPEN. Nếu breaker mở, trả lỗi phù hợp hoặc fallback; chỉ probe theo policy.

### 11.2. Bulkhead theo dependency

Dùng concurrency limit riêng cho DB, HTTP service, Redis hoặc broker. Một dependency chậm không được chiếm hết thread, virtual task, connection hoặc queue của toàn service.

Giới hạn concurrency phải tính theo capacity dependency và số replica. Semaphore local 20 trên 10 replica có thể tạo tối đa 200 operation toàn fleet.

### 11.3. Admission control trước khi giữ payload lớn

Nếu queue hoặc retry budget đã đầy, reject trước khi đọc toàn bộ upload hoặc allocate buffer lớn nếu protocol cho phép. Không nhận payload hàng trăm MB rồi mới phát hiện không còn capacity.

## 12. Hedging không giống retry tuần tự

Hedged request gửi thêm một attempt trước khi attempt đầu timeout hoàn toàn, nhằm giảm tail latency. Nó tạo concurrent duplicate operation, không phải retry tuần tự.

Hedging có thể giảm latency khi một replica chậm bất thường, nhưng tăng tải và cần:
- Operation idempotent hoặc deduplication.
- Giới hạn số hedge.
- Retry/hedge budget chung.
- Hủy loser khi một attempt thành công.
- Chỉ hedge khi dependency còn capacity.
- Không giữ response body/connection của loser sau cancellation.

Không bật hedging trong lúc dependency quá tải; nó có thể khuếch đại chính vấn đề cần giải quyết.

## 13. Ví dụ: retry loop có deadline, budget và lease scope

Ví dụ dưới đây mô tả cấu trúc điều khiển. Các interface RetryBudget, RetryPolicy và executeOneAttempt là abstraction của ứng dụng:

~~~java
Result callWithRetry(Request request, Deadline deadline) {
    RetryableFailure lastFailure = null;

    for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
        Duration remaining = deadline.remaining();
        if (remaining.isZero() || remaining.isNegative()) {
            throw new DeadlineExceededException(lastFailure);
        }

        try {
            // Method này tự acquire và release connection/response.
            return executeOneAttempt(request, min(remaining, PER_ATTEMPT_CAP));
        } catch (RetryableFailure failure) {
            lastFailure = failure;

            if (attempt == MAX_ATTEMPTS
                    || !request.isReplayableAndIdempotent()
                    || !retryPolicy.isRetryable(failure)) {
                throw failure;
            }

            Duration delay = fullJitterDelay(attempt);
            Duration remainingAfterAttempt = deadline.remaining();

            if (delay.plus(MIN_USEFUL_ATTEMPT)
                    .compareTo(remainingAfterAttempt) >= 0) {
                throw new DeadlineExceededException(lastFailure);
            }

            if (!retryBudget.tryConsume(request.dependency())) {
                throw failure;
            }

            sleepInterruptibly(delay);
        }
    }

    throw new IllegalStateException("unreachable");
}
~~~

Điểm quan trọng:
- Attempt đầu cũng chịu deadline.
- Mỗi attempt nhận timeout không vượt remaining budget.
- Retry cần idempotency/replayability.
- Retry budget được tiêu cho attempt bổ sung.
- Backoff không giữ connection vì executeOneAttempt đã kết thúc scope.
- Không retry nếu phần thời gian còn lại không đủ cho một attempt hữu ích.
- Interruption phải dừng retry và giữ interrupt semantics.

Trong async service, thay sleep bằng delayed scheduling có giới hạn; không tạo queue retry unbounded.

### 13.1. executeOneAttempt phải sở hữu lifecycle của một attempt

~~~java
Result executeOneAttempt(Request request, Duration timeout) {
    try (ConnectionLease lease = connectionPool.acquire(timeout)) {
        try (Response response = client.execute(lease, request, timeout)) {
            return consumeBoundedResponse(response);
        }
    }
}
~~~

Ví dụ minh họa ownership, không đại diện API cụ thể. Response body phải được consume hoặc close; connection lease chỉ được trả sau khi client kết thúc exchange và không còn I/O dùng nó. Nếu request timeout nhưng operation nền chưa dừng, không release lease sớm.

## 14. Retry cho database và transaction

Database retry cần đặc biệt cẩn trọng vì connection, lock và transaction có thể còn tồn tại sau lỗi.

### 14.1. Retry transaction ở boundary ngoài cùng

Với deadlock hoặc serialization failure:
- Rollback transaction.
- Đóng statement/result set.
- Trả connection.
- Backoff ngoài transaction.
- Lấy connection mới.
- Chạy lại toàn bộ transaction nếu operation idempotent.

Không retry một câu SQL trong transaction đã bị đánh dấu aborted/rollback-only.

### 14.2. Commit timeout và kết quả không xác định

Nếu connection bị mất khi commit:
- DB có thể đã commit.
- Client có thể chưa nhận acknowledgement.
- Rollback sau đó có thể không còn tác dụng.
- Retry có thể thực hiện side effect lần hai.

Dùng transaction ID, idempotency key, unique constraint hoặc reconciliation query để xác định trạng thái. Không coi lỗi network trong commit là bằng chứng transaction thất bại.

### 14.3. Không giữ connection khi backoff

Connection lease và row lock phải được giải phóng trước delay. Nếu rollback không hoàn tất hoặc connection state không tin cậy, để pool loại bỏ connection thay vì trả connection bẩn về pool.

## 15. Retry cho message broker

Broker redelivery, retry topic và application retry có thể cộng dồn.

Cần định nghĩa:
- Maximum delivery attempts.
- Original message deadline/expiry.
- Retry topic hoặc delay queue.
- Dead-letter policy.
- Idempotency/message ID.
- Consumer concurrency.
- Ack/commit point.
- Backoff và retry budget.

Không vừa nack/requeue ngay lập tức, vừa retry trong consumer, vừa để broker redeliver không giới hạn. Immediate requeue có thể tạo hot loop.

### 15.1. Ack và retry phải gắn với side effect

Nếu consumer đã ghi DB thành công nhưng mất kết nối trước khi ack, broker có thể redeliver. Consumer cần idempotent processing hoặc inbox/dedup record.

Nếu message hết deadline, không retry chỉ vì consumer bị lỗi sau khi message đã hết giá trị. Dead-letter hoặc acknowledge theo business policy.

## 16. Quan sát retry amplification

Metrics nên phân biệt logical request và attempt:

| Metric | Ý nghĩa |
| --- | --- |
| logical_requests_total | Số request gốc |
| dependency_attempts_total | Tổng attempts gửi đến dependency |
| dependency_retries_total | Attempts bổ sung |
| retry_ratio | Retries / original requests hoặc attempts theo định nghĩa rõ |
| attempts_per_logical_request | Số attempt trung bình và phân vị |
| retry_budget_tokens | Token còn lại |
| retry_budget_exhausted_total | Số lần không retry vì hết budget |
| retry_backoff_duration | Thời gian chờ trước attempt mới |
| retry_reason_total | Retry theo nguyên nhân |
| deadline_exceeded_total | Operation hết deadline |
| in_flight_attempts | Attempts đang chạy |
| connection_pool_pending | Caller đang chờ connection |
| connection_lease_duration | Thời gian giữ connection |
| connection_pool_timeout_total | Acquisition timeout |
| downstream_latency | Latency theo attempt và logical request |
| circuit_breaker_state | CLOSED/OPEN/HALF_OPEN |
| cancellation_completion_duration | Thời gian operation dừng sau cancel |

Không dùng request ID hoặc dependency URL có cardinality cao làm metric label. Dùng trace/log có kiểm soát để liên kết logical request với attempt.

### 16.1. Trace parent và attempt span

Một trace có thể có:
- Span logical request.
- Child span cho mỗi attempt.
- Attribute attempt number, retry reason, backoff.
- Dependency name và endpoint class.
- Deadline remaining.
- Connection reused/new nếu client cung cấp.

Nhờ vậy có thể thấy một request chậm do một attempt dài hay nhiều attempts ngắn.

### 16.2. Cảnh báo theo tỷ lệ và tải

Cảnh báo khi:
- Retry ratio tăng nhanh.
- Attempts per logical request vượt baseline.
- Retry budget cạn liên tục.
- Pool pending và lease duration cùng tăng.
- Downstream latency tăng đồng thời retry tăng.
- Circuit breaker mở thường xuyên.
- Retry queue age tăng.
- Deadline exceeded tăng dù success rate vẫn cao.

Retry success không đồng nghĩa hệ thống khỏe nếu số attempts để đạt success đang tăng mạnh.

## 17. Quy trình xử lý retry storm

1. Xác định dependency có latency/error tăng.
2. Đo logical request rate và downstream attempt rate.
3. Kiểm tra retry policy ở application, SDK, proxy và service mesh.
4. Tính worst-case attempts theo từng tầng.
5. Xác định attempt nào đang giữ connection/transaction.
6. Kiểm tra pool leased, pending và lease duration.
7. Tắt hoặc giảm retry trùng tầng theo rollout an toàn.
8. Giới hạn retry budget và max attempts.
9. Áp dụng jitter và deadline còn lại.
10. Mở circuit breaker hoặc giảm admission nếu dependency quá tải.
11. Xác minh cancellation thực sự dừng attempt cũ.
12. Theo dõi attempt rate, pool pressure và latency sau điều chỉnh.

Không tăng pool size chỉ để chứa thêm retry. Nếu dependency đang bão hòa, nhiều connection hơn có thể làm tải và lock contention tăng.

## 18. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Retry ở mọi tầng | Attempts nhân lên theo cấp số nhân | Chọn retry owner và kiểm kê retry ẩn |
| Chỉ giới hạn retries mỗi request | Tổng retry vẫn tăng theo traffic | Thêm retry budget theo dependency |
| Reset timeout cho mỗi attempt | Vượt SLA end-to-end | Giữ original deadline |
| Backoff khi còn giữ connection | Pool bị chiếm dù không có I/O | Kết thúc attempt và release lease trước delay |
| Retry pool acquisition timeout | Tạo thêm waiter và pool pressure | Backpressure/reject và tìm nguyên nhân pool cạn |
| Retry timeout không idempotent | Side effect trùng | Idempotency key/deduplication |
| Retry body không replayable | Request lỗi hoặc gửi dữ liệu sai | Replayable body factory hoặc không retry |
| Fixed backoff không jitter | Caller retry đồng bộ | Exponential backoff với jitter |
| Retry-After không giới hạn | Chờ quá deadline | So sánh với remaining budget |
| Retry transaction trong cùng connection state lỗi | Transaction tiếp tục fail/lock giữ lâu | Rollback, trả connection, retry toàn transaction |
| Future timeout nhưng attempt cũ vẫn chạy | Concurrent duplicate operation | Cancellation protocol và chờ operation dừng |
| Retry trong lúc breaker OPEN | Tiếp tục đánh dependency lỗi | Fail fast, probe giới hạn |
| Tăng pool để chịu retry | Downstream quá tải thêm | Retry budget, bulkhead và admission |
| Queue retry không giới hạn | Giữ payload và memory | Bounded delayed queue và byte budget |

## 19. Checklist thiết kế

- [ ] Có một retry owner chính cho từng dependency/operation.
- [ ] Đã kiểm kê retry ẩn trong SDK, client, proxy, mesh, driver và broker.
- [ ] Phân biệt logical request, attempt và retry.
- [ ] Tính worst-case amplification qua mọi tầng và fan-out.
- [ ] Có max attempts per request.
- [ ] Có retry budget theo dependency và scope phù hợp.
- [ ] Chỉ retry lỗi transient được phân loại rõ.
- [ ] Timeout không được coi là bằng chứng side effect chưa xảy ra.
- [ ] Operation có idempotency/deduplication phù hợp.
- [ ] Request body có thể replay trước khi bật retry upload.
- [ ] Dùng cùng deadline qua attempts và backoff.
- [ ] Backoff có exponential cap và jitter.
- [ ] Tôn trọng Retry-After trong deadline.
- [ ] Kết thúc response/transaction và release connection trước backoff.
- [ ] Không retry pool exhaustion cục bộ như lỗi transient thông thường.
- [ ] Cancellation thực sự dừng attempt cũ trước khi giải phóng resource.
- [ ] Có circuit breaker, bulkhead và admission control phù hợp.
- [ ] Retry queue có giới hạn task count và payload bytes.
- [ ] Theo dõi attempts/original request, budget, pool wait và lease duration.
- [ ] Kiểm thử dependency slow, timeout không rõ kết quả, retry storm và shutdown.

Retry chỉ tăng khả năng phục hồi khi được giới hạn và đặt đúng tầng. Nhiều lớp retry độc lập có thể nhân số attempt, làm dependency quá tải và kéo dài thời gian giữ connection. Một thiết kế có retry owner rõ, budget theo dependency, deadline end-to-end, backoff jitter, idempotency và cancellation đúng semantics sẽ giảm khuếch đại tải. Mỗi attempt phải kết thúc resource lifecycle trước khi backoff; connection, transaction, response body và permit chỉ được trả khi operation thực sự ngừng sử dụng chúng.
