# Hạn ngạch thời gian, số lần thử lại và mức độ song song

> **Ý chính:** Mỗi stage trong dataflow cần một ngân sách tài nguyên rõ ràng. Deadline giới hạn tổng thời gian một event được phép đi qua graph; timeout giới hạn một lần chờ hoặc một lần gọi; retry policy giới hạn số lần thử và thời gian chờ giữa các lần; concurrency limit giới hạn số operation đồng thời; rate limit giới hạn tốc độ nhận operation mới. Các giới hạn này bổ sung cho nhau. Nếu chỉ tăng retry hoặc số worker khi downstream chậm, pipeline có thể tạo retry storm, queue tăng vô hạn và làm sự cố lan rộng.

Bài học thuộc chương **Bảo mật và tài nguyên** của module **DATAFLOW_PROGRAMMING**. Module nghiên cứu cách biểu diễn dependency bằng graph, thiết kế pipeline, lập lịch, backpressure, xử lý phân tán và hiện thực bằng CompletableFuture hoặc Reactive Streams. Bài này tập trung vào việc phân bổ time budget, retry count và parallelism theo từng stage, để hệ thống giữ được latency, throughput, fairness và khả năng phục hồi khi tải tăng hoặc dependency lỗi.

## 1. Vì sao dataflow cần quota?

Một event có thể đi qua nhiều node: đọc source, validate, enrich qua API, aggregate, rồi ghi sink. Mỗi node tiêu thụ CPU, connection, memory, thread, queue slot và thời gian. Nếu một node không có giới hạn, nó có thể giữ tài nguyên quá lâu hoặc nhận nhiều công việc hơn khả năng xử lý.

Ví dụ một enrichment service phản hồi chậm:
- Request giữ connection lâu hơn.
- Task chờ tiếp tục chiếm slot in-flight.
- Queue trước stage tăng.
- Producer tiếp tục phát event.
- Timeout kích hoạt retry.
- Retry tạo thêm request tới chính dependency đang chậm.
- Các stage khác cũng bị thiếu worker hoặc memory.

~~~mermaid
flowchart LR
    S["Source"] --> V["Validate"]
    V --> Q["Bounded queue"]
    Q --> E["Enrichment API"]
    E --> A["Aggregate"]
    A --> K["Sink"]
    E -. "timeout / retry" .-> R["Retry scheduler"]
    R -. "bounded retry" .-> E
    E -. "concurrency cap" .-> C["Bulkhead"]
~~~

Quota ngăn một stage chiếm toàn bộ tài nguyên graph. Nó cũng giúp đưa ra hành vi xác định khi vượt capacity: chờ có giới hạn, từ chối, giảm tốc, retry có kiểm soát hoặc lưu vào durable backlog.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt timeout từng operation với deadline end-to-end.
2. Phân bổ time budget cho từng stage và giữ phần dự phòng cho sink/commit.
3. Định nghĩa max attempts, retryable error và retry budget.
4. Dùng exponential backoff và jitter để giảm đồng bộ retry.
5. Thiết kế idempotency cho operation có side effect.
6. Phân biệt concurrency limit, rate limit và queue capacity.
7. Giới hạn parallelism theo CPU, connection pool và capacity downstream.
8. Áp dụng bulkhead, admission control và bounded queue.
9. Kết hợp timeout, cancellation, retry và backpressure.
10. Theo dõi quota utilization, rejected work và retry amplification.

## 2. Năm loại quota cần phân biệt

| Quota | Câu hỏi được trả lời | Đơn vị thường dùng |
| --- | --- | --- |
| **Deadline/time budget** | Một event được phép mất tối đa bao lâu từ đầu tới cuối? | ms, s |
| **Attempt limit** | Một operation được thử tối đa bao nhiêu lần? | số lần |
| **Retry budget** | Hệ thống được phép tạo thêm bao nhiêu retry trong một khoảng thời gian? | retry/request hoặc token |
| **Concurrency limit** | Tối đa bao nhiêu operation đang in-flight cùng lúc? | task, request, connection |
| **Rate limit** | Có thể bắt đầu bao nhiêu operation trong một đơn vị thời gian? | request/s, event/s |

Queue capacity là giới hạn thứ sáu cần cấu hình cùng các quota trên: nó giới hạn số công việc đang chờ, không phải số operation đang chạy.

Không thay thế quota này bằng quota khác. Giảm concurrency không nhất thiết giới hạn request/s nếu operation rất nhanh; rate limit không giới hạn số request đồng thời nếu latency tăng; timeout không giới hạn tổng số retry; max attempts không ngăn hàng triệu event cùng retry.

## 3. Timeout, deadline và time budget

**Timeout** là thời gian tối đa cho một operation hoặc một lần chờ. **Deadline** là thời điểm tuyệt đối mà toàn bộ công việc phải hoàn tất. **Time budget** là phần thời gian còn lại được phân bổ cho các stage.

Ví dụ event có deadline 2 giây:
- Queue wait tối đa 200 ms.
- Validate tối đa 100 ms.
- Enrichment tối đa 900 ms, bao gồm retry.
- Aggregate tối đa 200 ms.
- Sink/commit tối đa 300 ms.
- Phần còn lại dành cho scheduling và dao động.

Các con số chỉ là ví dụ. Tổng ngân sách phải phù hợp SLO thực tế và có reserve cho các bước cuối.

### 3.1. Deadline nên được truyền xuyên graph

Khi event đi qua node, node downstream cần biết thời gian còn lại. Nếu mỗi stage tự đặt timeout 2 giây, một event có thể mất 2 giây ở mỗi stage và vượt xa SLO end-to-end.

Một cách tính:

\[
RemainingBudget = Deadline - CurrentTime
\]

Trước khi bắt đầu operation:
- Nếu remaining budget đã hết, dừng hoặc chuyển sang policy timeout.
- Timeout của attempt không vượt quá remaining budget.
- Backoff chỉ được lên lịch nếu còn đủ thời gian cho lần thử tiếp theo.
- Không bắt đầu stage mới nếu không còn thời gian thực tế để hoàn tất.

### 3.2. Dùng monotonic clock để đo deadline nội bộ

Trong cùng process, dùng System.nanoTime() để đo khoảng thời gian. Không dùng wall clock có thể bị điều chỉnh bởi đồng bộ thời gian hoặc người vận hành.

~~~java
record Deadline(long atNanos) {
    static Deadline after(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("Budget must be positive");
        }
        return new Deadline(System.nanoTime() + budget.toNanos());
    }

    long remainingNanos() {
        return Math.max(0L, atNanos - System.nanoTime());
    }

    boolean expired() {
        return remainingNanos() == 0L;
    }
}
~~~

Khi truyền deadline qua network, không gửi giá trị nanoTime của process này sang process khác vì clock origin không giống nhau. Truyền deadline dạng timestamp theo giao thức hoặc truyền remaining timeout đã tính, rồi tạo monotonic deadline mới ở process nhận. Đồng hồ hệ thống giữa máy cần được quản lý nếu dùng absolute timestamp.

### 3.3. Timeout của client không đồng nghĩa operation đã dừng

Một HTTP client có thể hoàn tất future bằng TimeoutException trong khi remote server vẫn đang xử lý request. Nếu ứng dụng lập tức giải phóng semaphore hoặc phát retry, operation cũ và mới có thể cùng tồn tại.

Cần kiểm tra cancellation semantics của client và protocol:
- Cancellation có gửi tín hiệu hủy tới socket/request không?
- Remote server có dừng xử lý không?
- Connection có được trả về pool không?
- Có thể nhận response muộn sau timeout không?
- Side effect có thể đã commit trước khi timeout không?

Không coi timeout là rollback.

## 4. Phân bổ time budget cho từng stage

Đừng chia đều deadline cho mọi node. Hãy dựa vào latency distribution, dependency và yêu cầu commit.

Một phương pháp:
1. Đặt end-to-end SLO.
2. Đo p50/p95/p99 của từng stage.
3. Xác định stage bắt buộc và stage có thể bỏ qua.
4. Dành reserve cho queue, serialization và sink commit.
5. Giới hạn attempt timeout theo remaining budget.
6. Cắt retry nếu không còn đủ budget.
7. Ghi lại stage nào tiêu thụ budget.

| Stage | Budget ví dụ | Policy khi hết |
| --- | ---: | --- |
| Queue admission | 100 ms | Reject hoặc backpressure |
| Parse/validate | 80 ms | Đưa vào dead-letter nếu input lỗi |
| Remote enrichment | 700 ms | Retry transient nếu còn budget |
| Transform/aggregate | 150 ms | Cancel task nếu còn pending |
| Sink commit | 250 ms | Retry idempotent hoặc báo trạng thái chưa xác định |
| Reserve | 220 ms | Dành cho scheduling/variance |

Không cộng p99 từng stage rồi khẳng định đó là p99 end-to-end; các phân phối và tương quan không đơn giản cộng như vậy. Dùng số đo end-to-end để xác nhận budget.

## 5. Attempt limit: đếm lần thử thế nào?

Quy ước nên ghi rõ: **maxAttempts bao gồm lần gọi đầu tiên**.

Ví dụ maxAttempts = 3:
- Attempt 1: lần gọi ban đầu.
- Attempt 2: retry lần thứ nhất.
- Attempt 3: retry lần thứ hai.
- Sau đó dừng.

Nếu tài liệu ghi “retry 3 lần” nhưng code lại hiểu “tổng cộng 3 attempts”, hành vi sẽ khác nhau. Tên cấu hình nên là maxAttempts hoặc maxRetries rõ ràng, không dùng mơ hồ.

Attempt limit cần áp dụng cho một logical operation. Nếu mỗi node trong graph tự retry 3 lần và có 5 node, một event có thể tạo nhiều request hơn dự kiến. Cần tính retry ở cấp stage và end-to-end.

## 6. Phân loại lỗi trước khi retry

Không phải lỗi nào cũng nên retry.

| Nhóm lỗi | Ví dụ | Hành động thường phù hợp |
| --- | --- | --- |
| Transient | Connection reset, 503 tạm thời, throttling có Retry-After | Retry có backoff nếu còn deadline |
| Permanent input | Schema sai, field bắt buộc thiếu | Không retry; reject/DLQ |
| Authentication/authorization | Token hết hạn, 403 | Refresh credential theo policy hoặc fail |
| Resource exhausted | Pool đầy, queue đầy, quota exceeded | Backpressure/admission; retry chỉ khi có tín hiệu hồi phục |
| Conflict/version | Optimistic lock conflict | Đọc lại và thử lại theo semantics |
| Unknown outcome | Timeout sau khi gửi side effect | Kiểm tra idempotency/status trước khi lặp |

Retry một lỗi permanent chỉ lặp lại cùng thất bại và tiêu tốn capacity. Retry lỗi authentication liên tục có thể tạo tải lên identity provider. Retry lỗi validation không làm dữ liệu tự hợp lệ.

### 6.1. Retry-After và server guidance

Nếu dependency trả Retry-After hoặc một tín hiệu throttling chuẩn, client nên tôn trọng giới hạn đó trong phạm vi deadline và policy. Không retry sớm hơn thời điểm server yêu cầu chỉ vì local backoff ngắn hơn.

## 7. Exponential backoff và jitter

Retry đồng loạt ngay sau timeout có thể tạo thundering herd. Exponential backoff tăng khoảng chờ sau mỗi lần thất bại:

\[
Delay_n = \min(MaxDelay,\ InitialDelay \times 2^{n-1})
\]

Jitter thêm ngẫu nhiên vào delay để các client không cùng retry một thời điểm. Một lựa chọn phổ biến là full jitter:

\[
ActualDelay_n \sim Uniform(0, Delay_n)
\]

Ví dụ:
- Initial delay: 100 ms.
- Max delay: 2 s.
- Attempts: tối đa 4.
- Backoff cap: 100 ms, 200 ms, 400 ms.
- Mỗi lần chọn delay ngẫu nhiên trong khoảng 0 tới cap.

~~~java
static Duration fullJitterDelay(
        int failedAttempt,
        Duration initialDelay,
        Duration maxDelay,
        RandomGenerator random) {

    if (failedAttempt < 1
            || initialDelay.isZero()
            || initialDelay.isNegative()
            || maxDelay.compareTo(initialDelay) < 0
            || random == null) {
        throw new IllegalArgumentException("Invalid retry delay policy");
    }

    long cap = initialDelay.toNanos();
    long maximum = maxDelay.toNanos();

    for (int i = 1; i < failedAttempt && cap < maximum; i++) {
        cap = cap > maximum / 2 ? maximum : cap * 2;
    }

    cap = Math.min(cap, maximum);
    long delay = (long) (random.nextDouble() * cap);

    return Duration.ofNanos(delay);
}
~~~

Hàm trên nhận failedAttempt = 1 cho lần đầu thất bại. Delay bị chặn bởi maxDelay. Trong production cần kiểm tra duration dương và giá trị hợp lệ khi tạo policy.

Không dùng Thread.sleep trên event-loop hoặc worker cần phục vụ task khác. Lên lịch retry bằng scheduler/timer để không giữ thread trong thời gian backoff.

## 8. Retry budget để ngăn retry storm

Max attempts giới hạn retry của một event. Retry budget giới hạn tổng retry của một service trong khoảng thời gian.

Ví dụ policy:
- Tối đa 3 attempts cho một operation.
- Trong mỗi cửa sổ 1 phút, retry không vượt quá 10% số request gốc, hoặc dùng một token bucket retry riêng.
- Khi retry budget cạn, fail fast, trả lỗi có kiểm soát hoặc để source replay sau.
- Phát metric retry_budget_exhausted.

Retry budget giúp ngăn tình trạng 100% traffic tiếp tục tạo thêm traffic khi dependency đã quá tải.

### 8.1. Retry amplification

Nếu ba tầng retry bọc lồng nhau và mỗi tầng cho phép ba attempts, số lần gọi tới tầng sâu nhất có thể lên tới 3 × 3 × 3 = 27. Ngược lại, nếu ba stage tuần tự retry độc lập và mỗi stage được gọi đúng một lần, số lần gọi tối đa cộng dồn là 3 + 3 + 3 = 9. Cần mô hình hóa đúng vị trí retry wrapper để ước lượng traffic; tránh retry lồng nhau không có phối hợp:
- Xác định stage nào sở hữu retry.
- Không retry ở nhiều tầng cho cùng một lỗi nếu không cần.
- Truyền deadline và attempt context.
- Đếm original request và retry riêng.
- Dùng retry budget theo dependency hoặc tenant.
- Giữ một nơi chịu trách nhiệm retry side effect.

## 9. Idempotency trước khi retry side effect

Retry an toàn nhất khi operation có thể lặp mà không tạo thêm kết quả nghiệp vụ. Read-only GET thường dễ retry hơn một lệnh tạo giao dịch hoặc gửi thanh toán.

Với side effect:
- Dùng idempotency key ổn định theo logical operation.
- Lưu key và kết quả commit tại boundary durable.
- Dùng unique constraint hoặc transaction để ngăn duplicate.
- Nếu timeout tạo unknown outcome, tra cứu trạng thái theo key trước khi gửi lại.
- Không dùng local boolean hoặc static map để đánh dấu đã xử lý.

~~~java
record PaymentCommand(
    String paymentId,
    String idempotencyKey,
    long amountCents
) {}

CompletableFuture<PaymentResult> charge(PaymentCommand command) {
    return paymentClient.charge(
        command.idempotencyKey(),
        command.amountCents()
    );
}
~~~

Ví dụ giả định payment provider hỗ trợ idempotency key. Nếu dependency không hỗ trợ, cần thiết kế transaction/outbox/reconciliation phù hợp; không thể tự tạo exactly-once chỉ bằng retry wrapper.

## 10. Concurrency limit khác rate limit

**Concurrency limit** giới hạn số operation đang chạy cùng lúc. **Rate limit** giới hạn số operation bắt đầu trong một khoảng thời gian.

Ví dụ:
- Mỗi request mất trung bình 2 giây.
- Concurrency = 20.
- Lý thuyết có thể duy trì khoảng 10 request/s nếu latency ổn định.
- Nếu request chỉ mất 10 ms, concurrency 20 có thể cho rate cao hơn rất nhiều.

Rate limit bảo vệ quota theo thời gian; concurrency limit bảo vệ tài nguyên đang bị giữ. Nhiều hệ thống cần cả hai.

### 10.1. Queue capacity là một giới hạn riêng

- Concurrency: bao nhiêu việc đang chạy.
- Rate: bao nhiêu việc được bắt đầu mỗi giây.
- Queue: bao nhiêu việc được phép chờ.
- Deadline: việc chờ tối đa bao lâu.
- Retry budget: bao nhiêu traffic bổ sung được phép tạo.

Queue lớn không làm tăng capacity; nó chỉ giữ nhiều công việc hơn và có thể làm latency tăng.

## 11. Ước lượng concurrency theo capacity

Little’s Law:

\[
L = \lambda \times W
\]

Trong đó:
- L: số operation trung bình đang in-flight.
- lambda: throughput trung bình.
- W: latency trung bình.

Nếu downstream xử lý 100 request/s và latency trung bình 200 ms:

\[
L = 100 \times 0.2 = 20
\]

Khoảng 20 request đang in-flight là mức trung bình tương ứng với throughput/latency đó. Đây không phải khuyến nghị đặt concurrency đúng 20; cần headroom, tail latency, burst, connection limit và overload behavior.

### 11.1. Giới hạn theo dependency nhỏ nhất

Nếu service A có 100 worker nhưng database chỉ cho phép 30 connection, concurrency tới database phải tôn trọng capacity database. Tăng worker không làm database nhanh hơn.

Đặt quota riêng cho từng resource:
- CPU transform.
- Database connection.
- HTTP client connection.
- File descriptor.
- Memory/in-flight payload.
- Sink write throughput.
- Per-tenant quota.

## 12. Bulkhead: cô lập tài nguyên giữa các stage

Bulkhead chia pool hoặc concurrency budget theo dependency/stage để một thành phần chậm không chiếm toàn bộ worker.

Ví dụ:
- CPU transform: fixed CPU executor.
- Database calls: semaphore và pool theo DB.
- External API A: concurrency cap riêng.
- External API B: concurrency cap khác.
- Sink: queue và batch riêng.

~~~mermaid
flowchart TD
    G["Dataflow graph"] --> C["CPU pool: 8"]
    G --> D["Database bulkhead: 24"]
    G --> A["API A bulkhead: 12"]
    G --> B["API B bulkhead: 6"]
    C --> O["Downstream stages"]
    D --> O
    A --> O
    B --> O
~~~

Các con số chỉ là ví dụ. Bulkhead giúp khoanh vùng, nhưng cần tính tổng thread, connection, queue và memory để không cấp vượt resource limit toàn process.

## 13. Semaphore để giới hạn operation in-flight

Với asynchronous client, có thể dùng Semaphore để giới hạn số operation đang thực sự chạy. Ví dụ minh họa:

~~~java
final class LimitedClient {
    private final Semaphore permits = new Semaphore(24);
    private final RemoteClient client;

    LimitedClient(RemoteClient client) {
        this.client = client;
    }

    CompletableFuture<Response> call(Request request) {
        if (!permits.tryAcquire()) {
            return CompletableFuture.failedFuture(
                new RejectedExecutionException("Concurrency quota exhausted")
            );
        }

        try {
            return client.callAsync(request)
                .whenComplete((response, error) -> permits.release());
        } catch (RuntimeException error) {
            permits.release();
            throw error;
        }
    }
}
~~~

Đoạn code giả định client.callAsync trả future hoàn tất khi operation thực sự kết thúc và exception đồng bộ được ném trước khi trả future. Nếu timeout wrapper hoàn tất future nhưng request remote vẫn chạy, không được giải phóng permit quá sớm; cần dựa vào tín hiệu hoàn tất/hủy thực tế của client.

tryAcquire từ chối ngay khi hết quota. Nếu muốn chờ, cần queue có giới hạn và deadline; không chờ vô hạn trên event-loop.

## 14. Rate limiting bằng token bucket

Token bucket cho phép một burst nhỏ nhưng giới hạn tốc độ trung bình:
- Bucket có capacity B.
- Token được bổ sung theo rate r token/s.
- Mỗi operation cần một token.
- Nếu không có token, operation phải chờ có giới hạn hoặc bị từ chối.

~~~mermaid
flowchart LR
    T["Token refill rate"] --> B["Token bucket"]
    R["Incoming requests"] --> B
    B -->|"token available"| A["Admit request"]
    B -->|"empty"| Q["Wait / reject"]
~~~

Token bucket phù hợp giới hạn API request/s hoặc tenant quota. Leaky bucket có thể tạo tốc độ ra đều hơn. Fixed window và sliding window có đặc tính burst khác nhau; chọn thuật toán theo contract của dependency.

Rate limiter phải dùng clock và state phù hợp khi chạy nhiều process. Một limiter local trên mỗi worker có thể nhân tổng quota theo số worker; quota toàn cluster cần centralized/distributed coordination hoặc chia budget rõ cho từng worker.

## 15. Bounded queue và admission control

Mọi queue giữ payload cần capacity. Khi đầy, hệ thống phải có policy:
- Backpressure upstream.
- Reject sớm.
- Persist vào durable broker/store.
- Drop chỉ với dữ liệu được phép mất.
- Giảm producer rate.
- Tách tenant hoặc priority.

Không chuyển việc từ bounded queue sang một hàng đợi khác không giới hạn. Ví dụ executor có ArrayBlockingQueue nhưng caller tạo hàng triệu future trước khi submit vẫn có thể giữ hàng triệu object trong heap.

Admission control nên diễn ra trước khi tạo nhiều task hoặc copy payload. Khi deadline còn quá ít để hoàn tất, reject sớm thường tiết kiệm tài nguyên hơn nhận việc rồi timeout muộn.

## 16. Kết hợp quota với backpressure trong Reactive Streams

Reactive Streams dùng request(n) để subscriber báo số phần tử sẵn sàng nhận. Demand là cơ chế điều tiết số phần tử được truyền, nhưng application vẫn cần giới hạn concurrency bên trong mỗi element.

Một subscriber request 100 phần tử rồi tạo 1000 async task không giới hạn vẫn có thể làm quá tải executor. Cần phối hợp:
- Demand batch.
- Số operation in-flight.
- Queue capacity.
- Retry budget.
- Deadline của từng event.
- Cancellation và error propagation.

Không request thêm dữ liệu chỉ vì callback đã enqueue task; request thêm khi capacity downstream thực sự cho phép.

## 17. Retry và deadline phải phối hợp

Trước khi lên lịch retry:
1. Lỗi có retryable không?
2. Attempt count còn cho phép không?
3. Retry budget còn token không?
4. Deadline còn đủ thời gian cho backoff và một attempt mới không?
5. Dependency có yêu cầu Retry-After không?
6. Side effect có idempotent hoặc có thể kiểm tra outcome không?
7. Concurrency quota còn chỗ không?

Nếu không đáp ứng, dừng retry và chuyển sang error handling, DLQ, source replay hoặc trạng thái pending phù hợp.

Một retry không có thời gian để hoàn tất chỉ làm tăng tải và tạo thêm timeout.

## 18. Cancellation và công việc mồ côi

Khi deadline hết, cancel future hoặc subscription có thể ngăn một số công việc tiếp tục, nhưng không bảo đảm mọi I/O hoặc remote side effect đã dừng.

Cần:
- Propagate cancellation qua các stage.
- Hủy timer retry đang chờ.
- Không submit stage downstream mới sau cancel.
- Đóng resource và trả permit đúng thời điểm.
- Kiểm tra client có hỗ trợ cancellation thật không.
- Dùng idempotency/reconciliation cho operation có unknown outcome.
- Theo dõi orphan task và request còn chạy sau khi caller timeout.

Nếu retry được lên lịch nhưng event đã hết deadline, timer phải được hủy hoặc callback phải kiểm tra deadline lần nữa trước khi gọi dependency.

## 19. Quota theo tenant và fairness

Một tenant có thể phát burst lớn và chiếm connection/worker của tenant khác. Có thể đặt:
- Global concurrency cap.
- Per-tenant concurrency cap.
- Per-tenant rate limit.
- Priority queue có giới hạn.
- Weighted fair scheduling.
- Retry budget riêng theo tenant hoặc dependency.

Không chỉ giới hạn từng tenant mà quên global cap. Tổng quota của tất cả tenant vẫn phải nhỏ hơn capacity thực tế của downstream.

Với partition theo key, hot key có thể chiếm một worker trong khi partition khác rảnh. Theo dõi queue age, key skew và per-partition throughput; scale worker không giải quyết được một key bị tuần tự hóa nếu semantics yêu cầu ordering theo key.

## 20. Ví dụ policy cho một pipeline

Một pipeline nhận OrderEvent, enrich qua API, tính toán và ghi database. Policy minh họa:

| Thành phần | Giới hạn |
| --- | --- |
| End-to-end deadline | 2.000 ms |
| Queue admission | Tối đa 100 ms |
| Enrichment attempt timeout | Tối đa 500 ms hoặc remaining deadline |
| Max attempts | 3, gồm lần đầu |
| Backoff | Exponential, full jitter, cap 200 ms |
| Retry budget | 10% request gốc trong cửa sổ 1 phút |
| API concurrency | 24 in-flight |
| API rate | 100 request/s |
| API waiting queue | 200 operation |
| DB concurrency | Theo connection pool, ví dụ 16 |
| Sink reserve | 300 ms |
| Khi hết deadline | Không bắt đầu stage/attempt mới |

Các con số chỉ minh họa cách ghép quota. Phải benchmark và điều chỉnh theo SLO, API contract, database capacity và payload size.

### 20.1. Dòng xử lý khi API timeout

~~~mermaid
flowchart TD
    A["Receive event + deadline"] --> B["Admission / rate limit"]
    B --> C{"Concurrency permit?"}
    C -->|"No"| R["Reject or bounded wait"]
    C -->|"Yes"| D["Call API with remaining timeout"]
    D --> E{"Success?"}
    E -->|"Yes"| F["Release permit and continue graph"]
    E -->|"No"| G{"Retryable + attempts left?"}
    G -->|"No"| H["Fail / DLQ"]
    G -->|"Yes"| I{"Retry budget and deadline?"}
    I -->|"No"| H
    I -->|"Yes"| J["Backoff + jitter"]
    J --> B
~~~

Mỗi vòng retry quay lại admission và concurrency control. Không giữ permit trong lúc backoff. Permit chỉ được giữ khi operation thực sự đang in-flight.

## 21. Metric và alert cần có

| Metric | Điều nó cho biết |
| --- | --- |
| Deadline exceeded count | Bao nhiêu event không kịp hoàn tất |
| Remaining budget at stage entry | Stage bắt đầu với bao nhiêu thời gian |
| Queue wait duration | Thời gian chờ admission/worker |
| Attempt count distribution | Số lần thử trung bình và tail |
| Retry rate / original request rate | Retry amplification |
| Retry budget exhausted | Retry quota đã cạn |
| Backoff scheduled duration | Thời gian chờ trước retry |
| In-flight concurrency | Số operation đang chạy |
| Semaphore rejection | Request bị từ chối vì hết permit |
| Rate-limit rejection | Request vượt tốc độ cho phép |
| Queue depth and oldest age | Backlog và độ cũ của công việc |
| Cancellation/orphan count | Công việc còn chạy sau deadline |
| Downstream latency/error | Sức khỏe dependency |
| Per-tenant quota usage | Fairness và tenant noisy neighbor |

Alert không nên chỉ dựa vào retry count tuyệt đối. Theo dõi retry/original ratio, error rate và dependency latency cùng nhau để phân biệt tải cao bình thường với retry storm.

## 22. Các sai lầm thường gặp

1. Đặt timeout riêng 2 giây cho từng stage nhưng không có deadline end-to-end.
2. Coi maxAttempts = 3 là ba retry trong khi cấu hình muốn ba lần gọi tổng cộng.
3. Retry mọi exception, kể cả lỗi validation và authorization.
4. Retry ngay lập tức khiến client đồng bộ thành một đợt.
5. Không dùng jitter nên mọi worker retry cùng lúc.
6. Retry lồng nhau ở nhiều layer làm số request nhân lên.
7. Retry side effect mà không có idempotency key.
8. Giữ semaphore permit trong lúc backoff.
9. Chỉ giới hạn concurrency mà không giới hạn rate hoặc queue.
10. Dùng queue vô hạn để tránh reject.
11. Tăng worker dù database/API đã bão hòa.
12. Giải phóng permit ngay khi caller timeout dù remote operation vẫn chạy.
13. Dùng rate limiter local nhưng nghĩ đó là quota toàn cluster.
14. Để một tenant chiếm toàn bộ worker và connection.
15. Không đo retry amplification, queue age và remaining deadline.

## 23. Quy trình thiết kế quota

1. **Xác định SLO:** end-to-end latency, throughput, freshness và availability.
2. **Vẽ graph:** source, operator, dependency, queue và sink.
3. **Đo baseline:** latency distribution, CPU, memory, connection và queue.
4. **Đặt deadline:** truyền remaining budget xuyên graph.
5. **Đặt timeout attempt:** không vượt deadline và dependency contract.
6. **Định nghĩa retry:** error classification, maxAttempts và retry owner.
7. **Đặt retry budget:** giới hạn retry traffic theo dependency/tenant.
8. **Chọn backoff:** exponential, jitter và Retry-After.
9. **Bảo vệ side effect:** idempotency key hoặc transaction.
10. **Đặt concurrency:** theo CPU, connection pool và downstream capacity.
11. **Đặt rate limit:** theo quota API hoặc business tenant.
12. **Đặt queue capacity:** bounded buffer và admission policy.
13. **Kết nối backpressure:** demand, pause, reject hoặc durable backlog.
14. **Thiết kế cancellation:** timer, future, permit và remote request.
15. **Load/failure test:** burst, dependency slowdown, timeout và retry storm.
16. **Theo dõi và điều chỉnh:** retry ratio, deadline, queue age và resource.

## 24. Bài thực hành: bảo vệ enrichment stage

Một dataflow xử lý OrderEvent:
- Arrival rate bình thường: 80 event/s.
- Burst: 180 event/s trong 20 giây.
- Enrichment API có quota 100 request/s.
- Latency API bình thường p95 120 ms, nhưng có thể tăng lên 700 ms.
- End-to-end deadline: 1.500 ms.
- API cho phép tối đa 20 request đồng thời từ ứng dụng.
- Một số lỗi 503 có thể retry; lỗi 400 không retry.
- Sink cần reserve 250 ms để commit.
- Event có thể replay sau restart.

Hãy thiết kế policy và trả lời:

1. Deadline còn lại cho enrichment tối đa là bao nhiêu nếu queue admission và validate đã dùng 200 ms?
2. Max attempts nên được định nghĩa thế nào để không mơ hồ?
3. Retry 503 nên dùng backoff và jitter ra sao?
4. Vì sao không retry 400?
5. Cần concurrency limit và rate limit nào cho API?
6. Khi burst 180 event/s, admission/backpressure xử lý phần vượt quota thế nào?
7. Retry budget nên giới hạn theo dependency ra sao?
8. Idempotency key nào phù hợp nếu enrichment có side effect?
9. Khi deadline hết nhưng remote call chưa dừng, permit được xử lý thế nào?
10. Metric nào giúp phát hiện retry storm và queue growth?
11. Nếu API p95 tăng lên 700 ms, có nên tăng maxAttempts không?
12. Làm sao kiểm tra event replay không tạo duplicate side effect?

<details>
<summary>Gợi ý lời giải</summary>

Sau 200 ms đã dùng, còn 1.300 ms cho enrichment, aggregate và sink. Sink cần reserve 250 ms; cần giữ thêm thời gian cho aggregate và scheduling nên không cấp toàn bộ 1.050 ms còn lại cho API. Chọn attempt timeout tối đa theo remaining deadline, chẳng hạn 500 ms mỗi attempt, nhưng retry chỉ khi còn đủ thời gian.

Đặt maxAttempts = 3 gồm lần đầu và tối đa hai retry. Retry 503 với exponential backoff và full jitter, tôn trọng Retry-After; 400 là lỗi input permanent nên fail/DLQ. Giới hạn API concurrency 20 và rate 100/s; queue hữu hạn, producer phải backpressure hoặc lưu durable backlog khi burst vượt capacity. Retry budget có thể bắt đầu ở mức 10% original request trong rolling window rồi điều chỉnh theo đo. Idempotency key phải ổn định theo logical enrichment operation/event ID. Khi timeout, chỉ giải phóng permit khi client xác nhận request thực sự kết thúc/hủy; nếu remote vẫn chạy thì tính nó trong in-flight capacity. Theo dõi retry/original ratio, 503 rate, deadline exceeded, queue age, in-flight, semaphore rejection và orphan request. API chậm là lý do xem lại concurrency, timeout và capacity; tăng maxAttempts có thể khuếch đại tải. Replay cần sink idempotency hoặc dedup theo event/operation ID.

</details>

### Câu hỏi tự kiểm tra

1. **Timeout và deadline khác nhau thế nào?** Timeout giới hạn một operation; deadline giới hạn tổng thời gian tới một thời điểm.
2. **MaxAttempts có bao gồm lần đầu không?** Nên quy định rõ; trong bài này có.
3. **Vì sao cần retry budget?** Để giới hạn traffic bổ sung khi dependency lỗi.
4. **Jitter giải quyết điều gì?** Tránh các client retry đồng bộ.
5. **Có nên retry lỗi 400?** Thông thường không vì input không đổi thì lỗi vẫn lặp.
6. **Idempotency key dùng để làm gì?** Ngăn một logical side effect bị thực hiện nhiều lần.
7. **Concurrency limit khác rate limit thế nào?** Một cái giới hạn in-flight; một cái giới hạn số operation bắt đầu theo thời gian.
8. **Queue capacity có thay thế concurrency không?** Không; queue giữ việc chờ, concurrency giới hạn việc chạy.
9. **Vì sao không giữ permit khi backoff?** Vì operation không còn in-flight và permit cần dành cho công việc thực.
10. **Timeout có chắc remote operation dừng không?** Không; phải kiểm tra cancellation semantics.
11. **Reactive Streams request(n) có đủ bảo vệ toàn pipeline không?** Không nếu subscriber tạo task hoặc queue không giới hạn phía sau.
12. **Khi nào dừng retry?** Khi lỗi không retryable, hết attempts/budget/deadline hoặc side effect chưa an toàn để lặp.

## 25. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Timeout** | Thời gian tối đa cho một operation hoặc lần chờ |
| **Deadline** | Thời điểm cuối cùng toàn bộ operation phải hoàn tất |
| **Time budget** | Thời gian còn lại được phân bổ cho các stage |
| **Attempt** | Một lần thực hiện operation |
| **Max attempts** | Số lần thực hiện tối đa, theo quy ước có thể gồm lần đầu |
| **Retry budget** | Hạn ngạch tổng retry traffic trong một khoảng |
| **Exponential backoff** | Tăng thời gian chờ theo cấp số nhân |
| **Jitter** | Ngẫu nhiên hóa delay retry |
| **Idempotency key** | Khóa nhận diện một logical operation để chống side effect lặp |
| **Concurrency limit** | Giới hạn số operation đang in-flight |
| **Rate limit** | Giới hạn tốc độ bắt đầu operation |
| **Bulkhead** | Cô lập tài nguyên giữa stage/dependency |
| **Admission control** | Quyết định nhận, chờ hay từ chối công việc |
| **Bounded queue** | Queue có capacity hữu hạn |
| **Backpressure** | Điều tiết upstream theo capacity downstream |
| **Retry amplification** | Mức traffic tăng thêm do retry |
| **Orphan request** | Request còn chạy sau khi caller timeout/cancel |
| **Retry-After** | Tín hiệu dependency đề nghị client chờ trước khi thử lại |

## 26. Kết luận

Quota thời gian, retry và parallelism là các cơ chế bảo vệ lẫn nhau. Deadline giữ latency end-to-end trong SLO; attempt limit và retry budget ngăn lỗi tạm thời biến thành retry storm; backoff và jitter giảm đồng bộ; idempotency bảo vệ side effect; concurrency limit và bulkhead giới hạn tài nguyên đang sử dụng; rate limit bảo vệ quota theo thời gian; bounded queue và backpressure kiểm soát lượng việc chờ.

Hãy truyền deadline xuyên graph, chỉ retry lỗi phù hợp và khi còn đủ budget, giữ permit trong đúng vòng đời operation, đồng thời giới hạn cả concurrency, rate và queue. Cuối cùng, đo retry amplification, remaining budget, queue age, in-flight work và downstream health trong steady state lẫn burst. Một pipeline an toàn cần biết khi nào tiếp tục, khi nào chờ có giới hạn và khi nào từ chối công việc để bảo vệ toàn hệ thống.
