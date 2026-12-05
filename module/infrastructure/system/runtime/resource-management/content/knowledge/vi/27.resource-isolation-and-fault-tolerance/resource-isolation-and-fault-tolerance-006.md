# Giới hạn retry riêng cho từng vùng phụ thuộc

Một ứng dụng thường gọi nhiều dependency: database, cache, payment service, identity provider, search service và các API nội bộ. Khi một dependency chậm hoặc lỗi, retry có thể giúp vượt qua lỗi tạm thời. Nhưng nếu mọi dependency dùng chung một retry quota, một hệ thống đang hỏng có thể tiêu hết ngân sách retry của toàn ứng dụng. Những dependency còn khỏe cũng mất khả năng retry, trong khi số attempt tăng làm thread, connection, socket và queue bị chiếm lâu hơn.

Giới hạn retry riêng cho từng vùng phụ thuộc giúp cô lập tác động: mỗi dependency có ngân sách retry, giới hạn concurrency, timeout và chính sách lỗi phù hợp. Một quota toàn cục vẫn có thể được giữ làm lớp bảo vệ cuối, nhưng quota riêng bảo đảm lỗi của dependency A không lấy hết phần retry dành cho dependency B.

Bài học thuộc module **RUNTIME_RESOURCE_MANAGEMENT**: học quản lý tài nguyên runtime của ứng dụng gồm CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm. Người học kiểm soát vòng đời cấp phát và thu hồi, đặt timeout, giới hạn tải, theo dõi chỉ số JVM/container và xử lý hiện tượng nghẽn hoặc rò rỉ. Trọng tâm là giới hạn retry theo failure domain để bảo vệ tài nguyên của từng dependency và giữ phần capacity cho các luồng còn khỏe.

## 1. Vì sao retry cần được cô lập theo dependency?

Giả sử một request đi qua ba dependency:

~~~text
Incoming request
      |
      +----> Catalog API
      |
      +----> Inventory API
      |
      +----> Payment API
~~~

Catalog đang khỏe, Inventory tăng latency và Payment đang trả lỗi. Nếu cả ba cùng dùng một retry budget, lỗi Payment có thể tiêu thụ hết quota. Khi Catalog gặp một lỗi mạng thoáng qua, ứng dụng không còn token để retry dù Catalog vẫn đủ capacity và thao tác an toàn.

Retry cũng làm tăng tải lên dependency đang lỗi. Nếu 1.000 request/giây đều được retry thêm hai lần, backend có thể nhận tới 3.000 attempt/giây. Backend đang quá tải sẽ càng chậm, tạo thêm timeout và retry; vòng lặp này có thể biến một lỗi cục bộ thành sự cố dây chuyền.

Giới hạn retry theo dependency giải quyết hai vấn đề:

- **Cô lập quota:** retry của Inventory không tiêu token của Catalog hoặc Payment.
- **Cô lập tài nguyên:** thread, connection, queue và concurrency dành cho một dependency không chiếm hết tài nguyên của dependency khác.

Chỉ tách retry budget là chưa đủ. Nếu tất cả request đầu tiên vẫn dùng chung một executor hoặc connection pool không giới hạn, dependency lỗi vẫn có thể làm nghẽn các luồng khác. Cần phối hợp retry budget với bulkhead và admission control.

## 2. Retry amplification và tải nhân lên

Mỗi retry là một attempt mới. Nếu một request có tối đa \(A\) attempts, trong đó có một attempt đầu tiên, số attempt bổ sung tối đa là \(A-1\).

Với \(R\) request ban đầu và tỷ lệ lỗi cần retry là \(p\), tải retry gần đúng trong một khoảng quan sát là:

\[
R_{retry}\approx R\times p\times E[\text{retry attempts per failed request}]
\]

Ví dụ 1.000 request/giây, 40% request lỗi tạm thời và trung bình mỗi request lỗi tạo thêm 1,5 attempt:

\[
1.000\times 0,4\times 1,5=600
\]

Ứng dụng tạo thêm khoảng 600 retry attempt/giây. Tổng tải tới dependency có thể lên khoảng 1.600 attempt/giây nếu các attempt đầu đều được gửi.

Đây là ước lượng theo trung bình, không mô tả burst hay tail behavior. Trong overload, tỷ lệ lỗi thường tăng cùng lúc service rate giảm, nên retry load có thể tăng đúng lúc backend ít khả năng chịu tải nhất.

### 2.1. Retry ở nhiều tầng làm số attempt nhân lên

Nếu ba tầng độc lập đều cho phép tối đa ba attempts, một logical request có thể tạo tới:

\[
3\times3\times3=27\ \text{attempts ở tầng cuối}
\]

Không phải mọi request đều đạt mức tối đa, nhưng retry lồng nhau có thể khuếch đại tải rất mạnh. Nên chọn một tầng chịu trách nhiệm retry cho mỗi dependency call, hoặc truyền retry context/budget xuyên các tầng để tránh mỗi tầng tự cấp lại quota.

### 2.2. Timeout và retry overlap

Caller timeout không chứng minh attempt cũ đã dừng. Nếu ứng dụng khởi chạy attempt mới ngay trong khi attempt trước vẫn đang chạy, dependency có thể nhận hai operation đồng thời cho cùng một logical request. Với query hoặc HTTP call chưa được hủy thật sự, retry overlap làm tăng concurrency và có thể lặp side effect.

Tính attempt đang chạy vào bulkhead. Chỉ cho phép overlap khi có chủ đích, giới hạn số hedge/attempt song song và bảo đảm idempotency.

## 3. Xác định failure domain của từng dependency

Retry budget cần gắn với một vùng lỗi có ý nghĩa vận hành. Không nên gom mọi API vào một quota chỉ vì chúng cùng nằm trong một client class.

Một dependency key có thể được xác định theo:

- Service/host hoặc cluster đích.
- Operation class, ví dụ read, write, search hoặc payment.
- Pool/connection route nếu các endpoint có capacity độc lập.
- Region hoặc shard nếu lỗi chỉ ảnh hưởng một vùng.
- Tenant/workload class nếu cần bảo vệ fairness.

Không tạo quota riêng cho từng URL hoặc từng request ID; số lượng budget phải hữu hạn và có thể vận hành được. Nếu một service có nhiều endpoint cùng phụ thuộc vào một database chung, quota có thể nên gắn ở database failure domain thay vì từng endpoint.

### 3.1. Dependency riêng không có nghĩa là mọi operation đều giống nhau

Một service có thể có read operation rẻ và write operation quan trọng. Nếu hai nhóm dùng chung quota, retry read traffic có thể chiếm phần retry của write. Có thể tách budget theo operation class, nhưng cần thêm một global cap để tổng retry của service vẫn bị giới hạn.

Ví dụ:

| Failure domain | Budget riêng | Bulkhead |
|---|---|---|
| Catalog read | Catalog-read retry quota | Catalog-read concurrency |
| Inventory lookup | Inventory retry quota | Inventory connection/concurrency |
| Payment write | Payment-write retry quota | Payment-write concurrency |
| Identity lookup | Identity retry quota | Identity client pool |

Tên và số lượng quota phải phản ánh những vùng có thể hỏng độc lập. Tách quá nhỏ làm cấu hình phức tạp và khó đo; tách quá rộng làm mất khả năng cô lập.

## 4. Retry budget là gì?

Retry budget là giới hạn số attempt bổ sung mà hệ thống được phép gửi trong một khoảng thời gian hoặc theo một tỷ lệ so với request gốc. Attempt đầu tiên thường không tiêu retry token; mỗi lần retry thực sự được dispatch mới tiêu một token.

Budget có thể được biểu diễn theo:

- Số retry tối đa trong một cửa sổ thời gian.
- Token bucket với capacity và tốc độ refill.
- Tỷ lệ retry trên số request gốc hoặc số request thành công.
- Hạn mức theo dependency và operation class.

Retry budget bổ sung cho max attempts. Max attempts giới hạn số lần thử của một logical request; retry budget giới hạn tổng số lần thử bổ sung của nhiều request cùng lúc.

### 4.1. Token bucket

Token bucket có:

- \(C\): số token tối đa trong bucket.
- \(r\): tốc độ refill, token/giây.
- \(T(t)\): số token hiện có tại thời điểm \(t\).

Số token tăng theo thời gian nhưng không vượt capacity:

\[
T(t)=\min(C,\ T(t_0)+r(t-t_0))
\]

Biểu thức trên mô tả bước refill trước khi trừ token của các retry được dispatch trong khoảng đó.

Một retry chỉ được dispatch nếu bucket có ít nhất một token. Khi bucket rỗng, ứng dụng dừng retry, trả lỗi phù hợp hoặc dùng fallback.

Ví dụ một dependency có capacity 60 token và refill 6 token/giây. Sau một burst, tối đa 60 retry có thể được chấp nhận ngay; sau đó budget phục hồi dần theo tốc độ 6 retry/giây.

Token bucket cho phép burst có giới hạn. Nếu dependency cần hạn chế retry đều hơn, giảm capacity hoặc dùng sliding window/ratio budget.

### 4.2. Ratio budget

Một policy khác giới hạn retry theo tỷ lệ request gốc trong một cửa sổ:

\[
\text{retry ratio}=
\frac{\text{retry attempts}}{\text{original requests}}
\]

Ví dụ cho phép tối đa 10 retry trên 100 request gốc trong cửa sổ đo. Ratio budget tự điều chỉnh theo traffic: traffic gốc cao có thể tạo thêm quota, traffic thấp không tích lũy quota vô hạn.

Phải định nghĩa mẫu số rõ ràng. Có thể dùng request gốc được nhận, request gốc thành công hoặc một baseline ổn định. Nếu dùng số request thành công, khi dependency hỏng hoàn toàn thì quota mới có thể không được refill; đó có thể là hành vi mong muốn để nhanh chóng ngăn retry storm.

### 4.3. Max attempts vẫn cần thiết

Retry budget toàn dependency không thay thế giới hạn từng logical request. Một request có thể tiếp tục retry nhiều lần nếu budget còn token và deadline dài. Vì vậy cần cả:

- Max attempts cho từng request.
- Max elapsed time/deadline.
- Retry budget theo dependency.
- Bulkhead/concurrency limit cho operation đang chạy.

## 5. Mỗi dependency có budget riêng

Không dùng một bộ đếm retry duy nhất cho toàn ứng dụng. Mỗi dependency policy giữ quota riêng:

~~~text
                 Retry admission
                       |
          +------------+------------+
          |            |            |
       Catalog      Inventory     Payment
       budget        budget        budget
          |            |            |
       Catalog      Inventory     Payment
       bulkhead     bulkhead      bulkhead
          |            |            |
       client        client        client
~~~

Khi Inventory lỗi liên tục và tiêu hết token, retry Inventory bị chặn. Catalog vẫn có quota riêng và tiếp tục retry lỗi tạm thời nếu còn deadline, idempotency và capacity.

### 5.1. Thêm global budget như lớp bảo vệ cuối

Per-dependency budget ngăn một dependency chiếm quota của dependency khác, nhưng nếu tất cả dependency cùng gặp sự cố, tổng retry vẫn có thể cao. Có thể thêm:

- Budget riêng cho từng dependency.
- Global retry budget cho toàn process hoặc service.
- Fleet-wide budget nếu cần kiểm soát tổng retry qua nhiều replica.

Retry chỉ được dispatch khi tất cả quota bắt buộc đều cho phép. Global budget phải đủ rộng để không triệt tiêu isolation giữa các dependency.

Budget local ở mỗi replica dễ triển khai và không cần network call trên đường retry, nhưng tổng quota fleet tăng theo số replica. Nếu cần hard cap toàn fleet, dùng quota phân bổ theo instance hoặc bộ điều phối phân tán; cân nhắc chi phí, độ trễ và failure mode của bộ điều phối. Không thêm một service trung tâm đồng bộ vào mỗi retry nếu chính nó có thể trở thành bottleneck.

## 6. Retry budget không thay thế bulkhead

Retry budget giới hạn số attempt bổ sung. Bulkhead giới hạn số operation đang chạy và tài nguyên mà một dependency được phép chiếm.

Một dependency chậm có thể làm connection pool đầy dù không có retry nào. Ngược lại, retry budget có thể còn token nhưng executor đã hết worker. Hai cơ chế bảo vệ các chiều khác nhau:

| Cơ chế | Bảo vệ |
|---|---|
| Retry budget | Tổng số retry attempt |
| Max attempts | Số lần thử của một logical request |
| Semaphore/bulkhead | Số operation in-flight |
| Dedicated executor | Worker và queue của dependency |
| Connection pool limit | Connection đang được mượn |
| Bounded queue | Task đang chờ và payload được giữ |
| Deadline/timeout | Thời gian tài nguyên bị chiếm |
| Circuit breaker | Ngừng gọi dependency đang có tỷ lệ lỗi cao |

### 6.1. Tách worker và connection pool

Nếu Catalog và Payment dùng chung executor, một đợt Payment timeout có thể chiếm hết worker và khiến Catalog không được xử lý. Có thể dùng executor hoặc semaphore riêng cho mỗi failure domain.

Connection pool cũng cần được sizing theo dependency. Không tạo pool lớn cho mọi service vì tổng socket, thread và connection có thể vượt ngân sách process hoặc giới hạn backend.

### 6.2. Retry lane có quota thấp hơn request đầu

Khi overload, request mới có thể quan trọng hơn retry của một request cũ. Có thể:

- Dành phần lớn concurrency cho attempt đầu.
- Giới hạn retry concurrency thấp hơn initial concurrency.
- Dùng queue retry riêng có capacity nhỏ.
- Ưu tiên task còn deadline đủ dài.
- Reject retry khi queue hoặc dependency pool đã đạt watermark.

Không giữ semaphore permit trong thời gian backoff. Release permit sau khi attempt kết thúc; chờ backoff bên ngoài permit rồi mới xin slot cho attempt kế tiếp.

## 7. Phân loại lỗi trước khi tiêu retry token

Không phải lỗi nào cũng retry được. Phân loại theo semantics và trạng thái operation:

| Lỗi | Hành động thường phù hợp |
|---|---|
| Connection reset trước khi gửi request | Có thể retry nếu còn budget/deadline |
| DNS/connect lỗi tạm thời | Có thể retry có giới hạn |
| HTTP 429 | Tôn trọng Retry-After và budget |
| HTTP 503/502 | Có thể retry nếu dependency xác định lỗi tạm thời |
| Timeout sau khi gửi write request | Outcome có thể không rõ; cần idempotency/status lookup |
| Validation/authentication error | Không retry tự động |
| Schema/serialization mismatch | Không retry; cần sửa contract |
| Circuit breaker open | Fail fast, không tiêu token retry |
| Local bulkhead full | Không retry ngay; local capacity đang thiếu |
| Deadline hết | Dừng retry |

Chỉ tiêu token ngay trước khi dispatch một attempt đã được phân loại retryable. Nếu token được lấy trước khi biết lỗi có retry được hay không, quota có thể bị tiêu hao bởi lỗi không cần retry.

## 8. Backoff và jitter theo dependency

Backoff làm giãn khoảng cách giữa các attempt để backend có thời gian hồi phục. Một công thức exponential backoff có giới hạn:

\[
d_n=\min(d_{max},d_0\times 2^{n-1})
\]

Thêm jitter để các client không retry đồng thời:

\[
d_{actual}\sim U(0,d_n)
\]

Hoặc dùng equal/decorrelated jitter theo policy thư viện. Với HTTP 429/503, nếu server gửi Retry-After, hãy tôn trọng nhưng vẫn áp dụng deadline và local max delay.

Mỗi dependency có thể cần backoff khác nhau. Database lock contention, rate-limited API và connection reset có recovery pattern khác nhau. Không dùng một delay cố định cho mọi service.

Không giữ worker hoặc connection trong lúc sleep. Backoff phải interruptible và nằm trong deadline tổng.

## 9. Deadline phải bao gồm mọi lần retry

Retry budget còn token không có nghĩa request còn đủ thời gian. Tổng ngân sách request phải bao gồm:

\[
T_{total}=
T_{attempts}
+T_{backoff}
+T_{queue/pool\ wait}
\]

Trước mỗi attempt:

1. Tính remaining deadline.
2. Nếu hết hạn, dừng.
3. Chờ backoff nếu cần, nhưng không vượt remaining time.
4. Xin bulkhead permit trong giới hạn remaining time.
5. Với attempt sau lần đầu, kiểm tra retry budget.
6. Gọi dependency với timeout nhỏ hơn hoặc bằng remaining deadline.
7. Release permit khi attempt kết thúc thực tế.

Nếu attempt trước đã timeout ở caller nhưng vẫn chạy, đừng giả định permit đã được trả. Operation owner phải kết thúc hoặc abort an toàn trước khi resource được tái sử dụng.

## 10. Idempotency và outcome unknown

Một timeout sau khi gửi request không cho biết server đã xử lý hay chưa. Với write operation, retry có thể lặp side effect.

Ví dụ:

~~~text
Client gửi lệnh tạo payment
        |
        v
Server commit payment
        |
        v
Response bị mất
        |
        v
Client timeout và thử lại
~~~

Trước khi retry write:

- Dùng idempotency key ổn định cho cùng logical operation.
- Server lưu kết quả theo key với transaction semantics phù hợp.
- Có API tra cứu trạng thái khi outcome không rõ.
- Không đổi key mỗi lần retry.
- Chỉ retry operation có semantics an toàn hoặc có cơ chế deduplicate.

Retry budget giới hạn số lần gửi, nhưng không bảo đảm side effect chỉ xảy ra một lần.

## 11. Circuit breaker phối hợp với retry budget

Circuit breaker theo dõi lỗi/latency của dependency và chuyển trạng thái:

- **Closed:** cho phép request theo bulkhead và retry budget.
- **Open:** fail fast khi dependency có dấu hiệu hỏng; không dispatch retry.
- **Half-open:** cho một số probe giới hạn để kiểm tra hồi phục.

Khi breaker open, retry token không nên bị tiêu hao bởi các request bị fail fast tại local. Half-open probe nên có quota riêng rất nhỏ, không chạy toàn bộ retry queue vào lúc dependency vừa hồi phục.

Retry budget và circuit breaker có vai trò khác nhau. Budget giới hạn tổng retry; breaker quyết định có nên gửi request tới dependency ngay lúc này không. Bulkhead giới hạn số request đang được gửi. Kết hợp cả ba giúp tránh retry storm và giữ capacity cho phần còn khỏe.

## 12. Ví dụ Java: token bucket riêng cho một dependency

Đoạn code dưới đây minh họa một retry budget thread-safe. Mỗi dependency có một instance riêng; attempt đầu tiên không gọi `tryAcquire()`, chỉ retry mới tiêu token.

~~~java
final class RetryBudget {
    private final double capacity;
    private final double refillTokensPerNano;
    private double tokens;
    private long lastRefillNanos;

    RetryBudget(int capacity, double refillPerSecond) {
        if (capacity <= 0 || !Double.isFinite(refillPerSecond)
                || refillPerSecond <= 0) {
            throw new IllegalArgumentException("budget values must be positive");
        }
        this.capacity = capacity;
        this.refillTokensPerNano = refillPerSecond / 1_000_000_000.0;
        this.tokens = capacity;
        this.lastRefillNanos = System.nanoTime();
    }

    synchronized boolean tryAcquire() {
        long now = System.nanoTime();
        long elapsedNanos = now - lastRefillNanos;
        if (elapsedNanos > 0) {
            tokens = Math.min(
                    capacity,
                    tokens + elapsedNanos * refillTokensPerNano);
            lastRefillNanos = now;
        }

        if (tokens < 1.0) {
            return false;
        }

        tokens -= 1.0;
        return true;
    }
}
~~~

Ví dụ dùng `System.nanoTime()` để refill theo thời gian đơn điệu; synchronized bảo vệ token state khi nhiều thread gọi đồng thời. Giá trị capacity và refill là cấu hình của từng dependency, không phải con số dùng chung cho mọi service.

Đăng ký policy riêng:

~~~java
Map<String, RetryBudget> retryBudgets = Map.of(
        "catalog-read", new RetryBudget(80, 8),
        "inventory-read", new RetryBudget(30, 2),
        "payment-write", new RetryBudget(10, 0.5)
);
~~~

Các con số chỉ minh họa cách cấu hình. Trong ứng dụng thật, dùng enum hoặc dependency descriptor thay vì string tùy ý, validate cấu hình lúc khởi động và không tạo budget mới theo từng request.

## 13. Ví dụ điều phối retry theo dependency

Pseudocode sau thể hiện thứ tự admission. Các helper như Deadline, RetryBudget, Bulkhead và client timeout là abstraction của ứng dụng:

~~~java
Result callDependency(
        DependencyPolicy policy,
        Deadline deadline,
        Request request) throws Exception {

    Exception lastFailure = null;

    for (int attempt = 1; attempt <= policy.maxAttempts(); attempt++) {
        Duration remaining = deadline.remaining();
        if (remaining.isZero() || remaining.isNegative()) {
            throw new RequestDeadlineExceededException(lastFailure);
        }

        boolean acquired = policy.bulkhead().tryAcquire(
                remaining.toNanos(), TimeUnit.NANOSECONDS);
        if (!acquired) {
            throw new DependencySaturatedException(policy.name(), lastFailure);
        }

        try {
            Duration attemptRemaining = deadline.remaining();
            if (attemptRemaining.isZero() || attemptRemaining.isNegative()) {
                throw new RequestDeadlineExceededException(lastFailure);
            }

            if (attempt > 1 && !policy.retryBudget().tryAcquire()) {
                throw new RetryBudgetExhaustedException(
                        policy.name(), lastFailure);
            }

            Duration attemptTimeout =
                    min(policy.perAttemptTimeout(), attemptRemaining);
            // Client này phải return/throw sau khi attempt đã kết thúc hoặc abort an toàn.
            return policy.client().execute(request, attemptTimeout);
        } catch (RequestDeadlineExceededException expired) {
            throw expired;
        } catch (RetryBudgetExhaustedException exhausted) {
            throw exhausted;
        } catch (Exception failure) {
            lastFailure = failure;
            if (!policy.isRetryable(failure)
                    || attempt == policy.maxAttempts()) {
                throw failure;
            }
        } finally {
            policy.bulkhead().release();
        }

        Duration delay = policy.backoffWithJitter(attempt);
        if (delay.compareTo(deadline.remaining()) >= 0) {
            throw new RequestDeadlineExceededException(lastFailure);
        }
        sleepInterruptibly(delay);
    }

    throw new IllegalStateException("unreachable");
}
~~~

Đây là pseudocode để giải thích policy, không phải một implementation copy/paste hoàn chỉnh. Trong code production:

- `bulkhead.tryAcquire` phải giới hạn thời gian chờ bằng deadline và release permit đúng một lần.
- Retry token chỉ bị tiêu khi chuẩn bị dispatch retry; nếu local admission thất bại trước dispatch, không nên tính đó là một retry attempt.
- Nếu cần cả per-dependency và global budget, hãy kiểm tra/consume hai quota bằng một coordinator nguyên tử hoặc có rollback reservation rõ ràng để tránh tiêu một token mà không dispatch.
- Pseudocode giả định `client.execute` chỉ return/throw khi attempt đã kết thúc hoặc abort an toàn. Với async client hoặc caller timeout trước khi I/O kết thúc, gắn permit vào completion/termination callback và release tại đó.
- `client.execute` phải áp dụng timeout xuống HTTP/JDBC/socket layer; timeout ở caller không tự dừng I/O.
- Backoff chạy ngoài bulkhead permit để không giữ concurrency slot trong lúc chờ.
- Không retry khi circuit breaker open hoặc lỗi không thuộc retryable set.

## 14. Cấu hình retry budget theo failure domain

Ví dụ cấu hình minh họa:

~~~yaml
dependencies:
  catalog-read:
    max-attempts: 3
    per-attempt-timeout: 400ms
    retry-budget:
      capacity: 80
      refill-per-second: 8
    bulkhead:
      max-in-flight: 40
      queue-capacity: 20

  inventory-read:
    max-attempts: 2
    per-attempt-timeout: 250ms
    retry-budget:
      capacity: 30
      refill-per-second: 2
    bulkhead:
      max-in-flight: 20
      queue-capacity: 10

  payment-write:
    max-attempts: 2
    per-attempt-timeout: 700ms
    retry-budget:
      capacity: 10
      refill-per-second: 0.5
    bulkhead:
      max-in-flight: 8
      queue-capacity: 2
~~~

Các số chỉ dùng để minh họa cấu trúc. Giá trị production phải dựa trên service rate, SLA, dependency quota, connection pool, traffic peak, payload size và retry success rate. Với payment write, idempotency là điều kiện trước khi tự động retry.

## 15. Retry budget local và fleet-wide

Nếu có 10 replica và mỗi replica có bucket capacity 80, toàn fleet có thể phát burst tới 800 retry. Refill rate 8 token/giây trên mỗi replica cũng có thể thành 80 retry/giây.

Điều này có thể phù hợp nếu budget được thiết kế theo instance capacity. Nếu backend có hard quota toàn fleet, cần phối hợp:

- Chia quota backend cho từng replica theo số instance dự kiến.
- Điều chỉnh quota khi scale up/down.
- Dùng centralized quota service hoặc distributed limiter khi hard global cap thật sự cần thiết.
- Giữ local emergency cap để dependency vẫn được bảo vệ khi quota coordinator lỗi.

Centralized limiter tạo thêm network dependency và có thể làm đường retry chậm hoặc hỏng theo. Không để retry admission phụ thuộc vào một service trung tâm duy nhất mà không có local fallback.

## 16. Nhiều tenant và fairness

Một tenant có thể tạo nhiều lỗi tạm thời và tiêu hết retry budget của dependency nếu quota chỉ chia theo service. Có thể áp dụng tầng quota:

1. Per-tenant retry quota để giới hạn tenant nóng.
2. Per-dependency retry quota để bảo vệ service đích.
3. Global retry quota để giới hạn tổng retry.

Retry được dispatch khi mọi quota cần thiết đều cho phép. Cần tránh tạo bucket không giới hạn theo tenant ID; chỉ giữ state cho tenant active với TTL hoặc dùng limiter có cardinality được kiểm soát.

Quota tenant không thay thế fairness ở queue và bulkhead. Một tenant vẫn có thể chiếm connection bằng attempt đầu nếu không có concurrency quota riêng.

## 17. Metrics cần theo dõi theo từng dependency

Không chỉ đo tổng retry toàn service. Mỗi failure domain cần metric riêng:

| Metric | Ý nghĩa |
|---|---|
| Original request rate | Số logical request đầu tiên |
| Retry attempt rate | Số attempt bổ sung mỗi giây |
| Retry ratio | Retry attempts / original requests |
| Retry budget available | Số token còn lại hoặc quota còn lại |
| Retry budget exhausted | Số lần retry bị chặn do hết quota |
| Retry success rate | Tỷ lệ retry attempt thành công |
| Attempts per logical request | Số attempt trung bình/tối đa |
| Bulkhead in-flight | Operation đang chiếm slot |
| Bulkhead rejected/wait | Admission thất bại hoặc thời gian chờ |
| Pool active/pending | Connection đang dùng và borrower đang chờ |
| Dependency latency/error | Latency và lỗi theo operation |
| Circuit state/probe | Closed/open/half-open và số probe |
| Orphan attempts | Attempt timeout ở caller nhưng vẫn chạy |

Dùng dependency name và operation class có cardinality hữu hạn làm label. Không dùng URL đầy đủ, request ID, user ID hoặc exception message làm label metric. Dùng trace để nối các attempt với cùng logical operation.

### 17.1. Diễn giải tín hiệu

- Retry rate tăng, budget giảm nhanh, dependency latency tăng: dependency đang suy giảm và retry đang khuếch đại tải.
- Budget cạn nhưng initial request vẫn thành công: retry policy có thể đang quá nhạy hoặc error classification quá rộng.
- Retry budget còn token nhưng bulkhead reject: vấn đề là concurrency/resource capacity, không phải retry quota.
- Retry attempt thấp nhưng pool pending cao: initial load hoặc operation bị giữ lâu đang gây nghẽn.
- Retry thành công thấp trong thời gian dài: giảm retry, mở circuit hoặc chuyển sang fallback.
- Một dependency budget cạn nhưng dependency khác bình thường: isolation đang ngăn lỗi lan rộng; điều tra riêng dependency đó.

## 18. Quy trình xử lý khi một dependency tiêu hết retry budget

1. Xác định dependency và operation class có budget cạn.
2. So sánh original request rate, retry rate và retry ratio.
3. Xem latency, error code, timeout phase và circuit state.
4. Kiểm tra attempt cũ có còn chạy sau caller timeout không.
5. Kiểm tra bulkhead, executor queue và connection pool của dependency.
6. Xác minh lỗi có thật sự retryable và operation có idempotent không.
7. Dừng retry khi budget cạn; không tạo loop retry mới ở tầng khác.
8. Mở circuit hoặc load shed nếu dependency không còn capacity.
9. Dùng fallback/cache/stale response nếu semantics cho phép.
10. Giữ capacity cho dependency khỏe bằng executor, pool và budget riêng.
11. Khi dependency hồi phục, cho phép retry quota refill từ từ và half-open probe có giới hạn.
12. Xác nhận retry ratio, queue, pool pending và latency trở về baseline.

Không tăng retry budget chỉ vì request đang thất bại nhiều. Trước hết xác định dependency có capacity để nhận thêm attempt hay không.

## 19. Load test và fault injection

Kiểm thử các tình huống:

1. Catalog lỗi liên tục trong khi Inventory và Payment vẫn khỏe.
2. Hai dependency cùng lỗi nhưng có retry budget riêng.
3. Một dependency trả 429/503 và Retry-After dài.
4. Dependency timeout nhưng attempt cũ vẫn chạy.
5. Initial request traffic tăng trong khi retry budget gần cạn.
6. Một tenant tạo retry storm.
7. Replica scale từ ít lên nhiều và tổng local budget thay đổi.
8. Retry token bucket cạn rồi refill dần.
9. Circuit breaker open/half-open khi retry đang chờ.
10. Bulkhead đầy dù retry budget vẫn còn.
11. Executor queue reject và connection pool pending tăng.
12. Remote write timeout với outcome unknown và idempotency key.
13. Global quota coordinator không khả dụng.
14. Backend phục hồi chậm và nhiều replica cùng bắt đầu retry.

Đo retry rate theo dependency, total attempt amplification, budget exhaustion, in-flight, queue/pool, downstream latency và recovery time. Xác nhận lỗi một dependency không làm quota retry của dependency khác cạn, retry không vượt budget, và request đầu vẫn được kiểm soát bằng bulkhead.

## 20. Những sai lầm thường gặp

1. **Dùng một retry budget toàn cục duy nhất:** dependency lỗi có thể lấy hết quota của dependency khỏe.
2. **Chỉ tách retry budget:** thread và connection vẫn có thể bị chia sẻ đến mức một dependency làm nghẽn tất cả.
3. **Không giới hạn initial request:** retry bị chặn nhưng tải gốc vẫn có thể overload backend.
4. **Không có max attempts:** một request tiêu nhiều token và giữ deadline quá lâu.
5. **Retry ở nhiều tầng:** số attempt nhân lên theo từng layer.
6. **Tiêu token trước khi xác định retryable:** lỗi không thể retry vẫn làm cạn quota.
7. **Giữ bulkhead permit trong backoff:** slot bị chiếm dù không có operation chạy.
8. **Release permit khi caller timeout:** operation có thể vẫn đang sử dụng resource.
9. **Retry write không idempotency:** side effect có thể lặp.
10. **Retry khi circuit open:** gửi attempt vào dependency đã bị local policy chặn.
11. **Mọi tenant dùng chung quota không fairness:** tenant nóng chiếm phần retry.
12. **Mỗi replica có bucket lớn mà không tính fleet total:** tổng retry vượt quota backend.
13. **Centralized limiter không có local fallback:** limiter lỗi làm toàn bộ retry admission lỗi theo.
14. **Không đo retry success rate:** hệ thống tiếp tục trả chi phí cho retry không hiệu quả.
15. **Tăng quota khi backend đang quá tải:** khuếch đại sự cố thay vì phục hồi.

## 21. Checklist giới hạn retry riêng cho từng dependency

- Xác định failure domain và operation class của từng dependency.
- Mỗi dependency có retry budget riêng, không chia sẻ token ngoài chủ đích.
- Có global retry cap nếu cần giới hạn tổng tải.
- Max attempts và deadline được áp dụng cho từng logical request.
- Chỉ retry lỗi tạm thời đã được phân loại.
- Token chỉ bị tiêu khi retry attempt thực sự được dispatch.
- Backoff có jitter và tôn trọng Retry-After trong deadline.
- Không giữ bulkhead permit trong backoff.
- Có concurrency, executor, queue và connection pool limit riêng phù hợp.
- Retry concurrency thấp hơn hoặc được quota riêng so với initial attempts khi cần.
- Attempt timeout không vượt remaining request deadline.
- Attempt cũ được cancel/terminate hoặc được tính vào in-flight trước khi retry overlap.
- Write operation có idempotency key và cách tra cứu outcome unknown.
- Circuit breaker ngăn retry khi dependency open.
- Tenant fairness và fleet-wide quota được tính nếu phù hợp.
- Metrics theo dõi retry ratio, budget exhaustion, in-flight và pool pending theo dependency.
- Fault test chứng minh lỗi một dependency không làm cạn retry budget của dependency khác.

Retry budget riêng giúp giới hạn số attempt bổ sung trong từng failure domain. Khi kết hợp với bulkhead, timeout/deadline, circuit breaker, idempotency và quan sát theo dependency, ứng dụng có thể thử lại lỗi tạm thời mà không để một dependency đang hỏng chiếm hết thread, connection, queue và cơ hội phục hồi của các dependency còn khỏe.
