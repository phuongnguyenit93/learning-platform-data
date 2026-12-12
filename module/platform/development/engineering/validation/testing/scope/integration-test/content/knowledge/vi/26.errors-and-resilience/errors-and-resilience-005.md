# Backpressure, hàng đợi đầy và hành vi từ chối công việc

## 1. Vấn đề: hệ thống vẫn “nhận việc” khi không còn sức xử lý

Giả sử một nền tảng học tập tiếp nhận yêu cầu chấm bài tự động. Sau HTTP `POST /api/submissions/{id}/grade`, một worker đọc dữ liệu, tính điểm, ghi PostgreSQL và phát sự kiện lên Kafka. Ngày thường có 20 yêu cầu/giây; khi kỳ thi kết thúc, 5.000 người học đồng thời gửi bài.

Nếu server chỉ đưa mọi yêu cầu vào một hàng đợi không giới hạn, ban đầu HTTP vẫn trả `202 Accepted` rất nhanh. Nhưng các bài nằm chờ ngày càng lâu, heap phình to, connection pool bị giữ, client retry và một số yêu cầu bị mất khi process bị khởi động lại. Nếu thêm số worker không giới hạn, PostgreSQL hoặc API chấm bài có thể bị quá tải nhanh hơn. Nếu đơn giản bỏ yêu cầu lúc hàng đợi đầy mà vẫn trả thành công, hệ thống tạo **thành công giả** và có nguy cơ mất việc.

Đối tượng cần kiểm tra không chỉ là tốc độ, mà là **hợp đồng quá tải**:

- Khi nào hệ thống cho phép một công việc vào?
- Đâu là mức concurrency và queue capacity tối đa?
- Khi đầy, producer **chờ**, **được làm chậm**, **bị từ chối**, **bị drop có chủ đích**, hay **được lưu bền vững để xử lý sau**?
- Ai nhìn thấy việc bị từ chối và phản hồi qua HTTP, Kafka, RabbitMQ hoặc API nội bộ như thế nào?
- Có lưu một record “đã chấp nhận” nhưng thực tế không worker nào xử lý hay không?
- Khi tải giảm, queue có được tiêu thụ và các tài nguyên được giải phóng không?

Bài học thuộc chương **Lỗi và khả năng phục hồi** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Module hướng tới thiết kế kiểm thử tích hợp cho API, service, database, messaging và hệ thống ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để chạy ổn định trong CI.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt backpressure, bounded queue, load shedding, rate limiting, bulkhead và circuit breaker.
2. Giải thích vì sao queue không giới hạn không phải chiến lược chống quá tải bền vững.
3. Thiết kế policy `AbortPolicy`, `CallerRunsPolicy`, discard và HTTP `429/503` theo business contract.
4. Cấu hình `ThreadPoolTaskExecutor` có kích thước và queue capacity xác định.
5. Viết kiểm thử JUnit **deterministic** làm đầy queue bằng latch thay vì `Thread.sleep`.
6. Kiểm tra endpoint trả lỗi thích hợp, không làm mất công việc đã được xác nhận chấp nhận.
7. Kiểm tra demand/cancel/overflow trong Reactor/`Flux` và phân biệt với socket-level flow control.
8. Hiểu backpressure của Kafka consumer, Kafka producer và RabbitMQ prefetch/queue limits.
9. Kiểm tra hàng đợi quá tải kết hợp PostgreSQL, broker, idempotency, retry và restart.
10. Quan sát metrics, resource cleanup, recovery và phát hiện lỗi trong CI.

## 2. Backpressure và từ chối công việc: bản chất khác nhau

**Backpressure** là cơ chế để bên tiêu thụ truyền tín hiệu năng lực tới bên phát, khiến tốc độ phát hoặc số lượng dữ liệu “in flight” được điều chỉnh. **Rejection/load shedding** là từ chối hoặc bỏ bớt yêu cầu khi không thể tiếp nhận theo giới hạn đã định. Chúng liên quan nhau nhưng không đồng nhất.

| Cơ chế | Tác động | Ví dụ | Câu hỏi kiểm thử |
| --- | --- | --- | --- |
| Backpressure theo demand | Consumer yêu cầu số item có thể nhận | Reactive Streams `request(n)` | Producer có tôn trọng demand? |
| Bounded queue | Giới hạn số item đợi | `ArrayBlockingQueue(100)` | Khi đầy có overflow/reject không? |
| Load shedding | Từ chối công việc mới | HTTP `503` khi pool chung quá tải | Rejected request có side effect không? |
| Rate limiting | Giới hạn tốc độ theo principal/key | `429 Too Many Requests` cho tenant | Tenant A có làm cạn quota tenant B? |
| Bulkhead | Cô lập tài nguyên theo dependency/nhóm | Pool riêng cho grading và email | Email chậm có làm nghẽn grading? |
| Circuit breaker | Ngừng gọi downstream đang lỗi theo policy | Mở circuit sau nhiều 503 | Không tiếp tục gọi dependency khi OPEN? |
| Retry/backoff | Thử lại sau failure có hạn mức | Retry với jitter và budget | Có tạo retry storm không? |
| Durable queue | Lưu việc trước khi chạy | PostgreSQL work_items/outbox, Kafka topic | Restart có mất việc đã nhận không? |

Sự khác biệt quan trọng:

1. `Executor.execute(task)` trả về mà không lỗi chỉ chứng minh **executor đã nhận task vào queue/worker tại thời điểm đó**, không chứng minh task đã chạy xong hoặc đã bền vững qua crash.
2. `Flux` có backpressure không có nghĩa mọi sink, WebSocket, SSE, database query hoặc Kafka producer ở hai đầu đều bounded.
3. Kafka topic giữ backlog bền vững theo retention; Kafka `pause()` có thể làm consumer tạm ngừng fetch, **không** khiến producer ở xa tự chậm lại.
4. HTTP `429`/`503` là tín hiệu từ chối cho client, không phải một reactive-stream `request(n)`.

## 3. Công thức định hướng: tốc độ vào, tốc độ xử lý và thời gian chờ

Đặt:

- `λ`: tốc độ công việc đến (items/giây).
- `μ`: tốc độ mỗi worker xử lý trung bình (items/giây).
- `c`: số worker đồng thời.
- `Q`: số item tối đa đang chờ, không tính item đang chạy.

Trong trạng thái đơn giản, năng lực xử lý gần đúng là `c × μ`. Khi `λ > c × μ` trong thời gian dài, backlog tăng; queue hữu hạn sẽ đầy. Khi `λ < c × μ`, burst ngắn vẫn có thể làm đầy queue nếu quá nhiều request đến cùng lúc.

Ví dụ: 4 workers, mỗi worker xử lý trung bình 5 công việc/giây, năng lực khoảng 20/giây. Nếu 100/giây đến liên tục trong 10 giây, backlog có thể tăng hàng trăm item. Queue capacity 1.000 **chỉ trì hoãn** điểm vỡ, không tăng throughput bền vững.

**Little's law** ở trạng thái ổn định: `L = λ × W`, với `L` là số công việc trung bình trong hệ thống và `W` là thời gian trung bình ở trong hệ thống. Đó là quan hệ quan sát dưới các giả định phù hợp, không phải cam kết SLA cho các burst hoặc hệ không ổn định.

### Vì sao queue lớn có thể làm vấn đề tệ hơn?

| Khi tăng queue capacity | Lợi ích | Đánh đổi |
| --- | --- | --- |
| Cho phép hấp thụ burst ngắn | Ít rejection tức thời | Độ trễ nằm chờ tăng |
| Có thêm chỗ cho task mới | Hữu ích nếu worker sớm bắt kịp | Giữ object/reference trong bộ nhớ |
| Giữ HTTP 202 xuất hiện “thành công” | Client tưởng yêu cầu đã được nhận | Công việc volatile có thể mất khi restart |
| Đẩy điểm quá tải sang sau | Có thời gian xử lý ngắn hạn | Khó phát hiện bão hòa bằng triệu chứng tức thời |

Không tối ưu queue chỉ để số lỗi `429/503` bằng 0. Hệ thống có thể cần **từ chối rõ và sớm** để bảo vệ những yêu cầu đã được chấp nhận.

## 4. Sơ đồ ranh giới: ai được phép nhận việc?

```mermaid
flowchart LR
    Client["HTTP client / producer"] --> Admission["Admission control<br/>quota + capacity"]
    Admission -->|accepted| Queue["Bounded queue / durable work log"]
    Queue --> Pool["Limited worker pool"]
    Pool --> DB[("PostgreSQL")]
    Pool --> Broker[("Kafka / RabbitMQ")]
    Admission -->|rejected| Error["429 / 503 / NACK / error result"]
    Test["JUnit integration test"] -. "Capacity + status" .-> Admission
    Test -. "Count + timing" .-> Queue
    Test -. "Committed rows" .-> DB
    Test -. "Messages/ack" .-> Broker
```

Có hai kiến trúc cần phân biệt:

**A. In-memory bounded executor.** Admission control gọi `execute()`. Task được đưa vào queue RAM, nên có thể mất khi process chết. Khi đầy, `TaskRejectedException`/`RejectedExecutionException` phải được xử lý. Không nên tuyên bố có durability chỉ vì controller trả 202.

**B. Durable acceptance.** API lưu công việc `PENDING` vào PostgreSQL hoặc broker trước khi trả 202; background worker với concurrency hữu hạn lấy việc ra và xử lý. In-memory executor đầy không nhất thiết làm mất việc: record PENDING vẫn tồn tại và worker khác có thể claim sau. Tuy nhiên, database/broker cũng cần quota/backlog limits và policy từ chối **trước khi hứa tiếp nhận**.

Chọn test scope theo lời hứa sản phẩm: một yêu cầu chỉ “đã enqueue trong RAM” khác hoàn toàn với “đã lưu bền vững và sẽ được retry”.

## 5. Xác định những invariant không được phá vỡ

Trước khi chọn annotation hay thư viện, viết bảng hợp đồng:

| Tình huống | Hành vi dự kiến | Oracle |
| --- | --- | --- |
| Pool còn sức | Work được chấp nhận | Một task chạy, kết quả hợp lệ |
| Worker đang bận nhưng queue còn chỗ | Task được queue | Không chạy vượt concurrency limit |
| Worker bận và queue đầy | Từ chối có chủ đích | Exception/status xác định, task thứ ba **không chạy** |
| Client bị từ chối | Không có “accepted” business record giả | DB/job state đúng |
| Client retry sau từ chối | Hạn mức và idempotency được giữ | Không tạo side effect trùng |
| Worker hoàn thành | Task đang đợi được lấy ra | Queue depth giảm, không bị đói |
| Task đang chạy lỗi | Resource/permit được release | Active count giảm, error observable |
| Client timeout/cancel | Side effects theo policy | Không nhầm cancel chờ HTTP với hủy job đã commit |
| Restart process | Work đã xác nhận durable không mất | DB/broker PENDING còn, worker xử lý lại |
| Một tenant gây burst | Tenant khác không bị nuốt capacity trái policy | Fairness/quota/bulkhead test |

**Negative assertion** “task không chạy” phải được đặt sau một trạng thái terminal/reject đã rõ ràng, không chỉ đợi một khoảng ngắn rồi khẳng định task sẽ không bao giờ chạy.

## 6. Chọn hàng đợi giới hạn cho Java executor

Java `ThreadPoolExecutor` có vài kiểu queue thông dụng:

| Queue | Đặc tính | Lưu ý |
| --- | --- | --- |
| `ArrayBlockingQueue<>(N)` | FIFO, capacity cố định | Phù hợp kiểm chứng saturation rõ |
| `LinkedBlockingQueue<>(N)` | FIFO, capacity hữu hạn khi chỉ định N | Bỏ N có thể tạo queue rất lớn |
| `SynchronousQueue` | Không giữ item chờ; handoff trực tiếp | Khi mọi worker bận phải tăng worker hoặc reject |
| `PriorityBlockingQueue` | Ưu tiên theo comparator | Thường unbounded, phải quản lý capacity riêng |
| `DelayQueue` | Lấy item khi hết delay | Không tự giới hạn số task, phù hợp scheduler theo contract |

### Thứ tự ra quyết định của ThreadPoolExecutor

Thông thường:

1. Nếu số worker đang chạy nhỏ hơn `corePoolSize`, tạo thêm worker xử lý task.
2. Nếu đạt core, thử đưa task vào queue.
3. Nếu queue đầy và số worker nhỏ hơn `maximumPoolSize`, có thể tạo worker mới.
4. Nếu queue đầy **và** số worker đạt max (hoặc executor đang shutdown), áp dụng `RejectedExecutionHandler`.

Hệ quả: đặt `core=2, max=20, queue=100_000` có thể khiến pool giữ 2 workers và xếp hàng rất nhiều trước khi tạo thêm worker. Không mặc định `maxPoolSize` giúp scale ngay khi core threads bận.

Với Spring `ThreadPoolTaskExecutor`, `queueCapacity > 0` thường dùng bounded `LinkedBlockingQueue`; `queueCapacity <= 0` dùng `SynchronousQueue` theo implementation. Những chi tiết này là cơ sở để test configuration thay vì suy diễn từ tên property.

## 7. Spring ThreadPoolTaskExecutor: một pool bounded rõ ràng

Một bean ứng dụng minh họa cho workload chấm bài:

```java
import java.util.concurrent.ThreadPoolExecutor;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class GradingWorkerConfiguration {

    @Bean(name = "gradingExecutor", destroyMethod = "shutdown")
    ThreadPoolTaskExecutor gradingExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("grading-worker-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
        return executor;
    }
}
```

Ví dụ minh họa capacity, không phải con số production được khuyến nghị. Giá trị phải dựa trên CPU, DB connection pool, latency downstream, memory, quota và tải thực tế. Bean trong `@Configuration` được **Spring gọi lifecycle initialization**, vì vậy không tự `initialize()` thêm một lần trong factory method. Tham số `destroyMethod="shutdown"` biểu thị lifecycle; với Spring, `ThreadPoolTaskExecutor` cũng có lifecycle/shutdown support. Tránh tạo pool ở mỗi HTTP request: pool phải được quản lý theo context hoặc service lifecycle. Ngược lại, trong **test tự tạo executor bằng `new`** ở mục 11, phải gọi `initialize()` thủ công trước khi submit.

Với cấu hình trên, khi có 2 tasks đang chạy, tiếp theo tối đa 8 tasks có thể đang xếp hàng; trong điều kiện queue đầy, pool có thể mở thêm workers lên tối đa 4. **Số task đồng thời và capacity quan sát được phụ thuộc thứ tự submit và timing**. Bài test saturation nên dùng cấu hình nhỏ `core=max=1, queue=1` để khóa hành vi.

### Resource isolation

Không để chấm bài CPU-bound, gửi email network-bound và export CSV tốn bộ nhớ chia chung một executor không giới hạn. Một bulkhead theo workload hoặc dependency giúp ngăn email server chậm làm nghẽn mọi request chấm bài.

## 8. Các chính sách từ chối: không có một lựa chọn đúng cho mọi công việc

| Policy | Khi queue/pool đầy | Ưu điểm | Rủi ro hoặc điều cấm |
| --- | --- | --- | --- |
| `AbortPolicy` | Ném `RejectedExecutionException`; Spring có thể bọc thành `TaskRejectedException` | Thấy lỗi rõ, dễ map 503 | Caller phải bắt và xử lý |
| `CallerRunsPolicy` | Chạy task trên thread gọi `execute` nếu executor chưa shutdown | Tạo phản hồi làm chậm producer | Có thể giữ HTTP/event-loop thread, gây timeout/deadlock |
| `DiscardPolicy` | Bỏ task âm thầm | Tránh thêm tải | Mất việc mà caller có thể nghĩ đã accepted |
| `DiscardOldestPolicy` | Bỏ task ở đầu queue và thử enqueue task mới | Ưu tiên việc mới theo cách thô | Mất job cũ, vi phạm FIFO/ordering |
| Custom reject | Ghi metric, trả domain error hoặc durable fallback | Chủ động business semantics | Phải tránh block hoặc mất việc trong handler |

Với nghiệp vụ **không được mất việc**, mặc định từ chối rõ (Abort) hoặc lưu việc bền vững thường an toàn hơn các discard policies. Nếu sản phẩm **có quyền bỏ qua progress snapshots cũ**, coalescing/latest-only có thể hợp lệ, nhưng điều đó **không** áp dụng cho payment, audit logs hay cập nhật quan trọng.

### CallerRunsPolicy cần kiểm tra thread thật

`CallerRunsPolicy` không “tự gửi yêu cầu về sau”. Nó **chạy công việc ngay trên thread đã submit**, có thể là Tomcat request thread, Kafka listener thread hoặc Reactor event-loop. Kết quả:

- Producer bị chậm lại, đôi khi là backpressure hữu ích.
- HTTP latency tăng; timeout có thể gây retry storm.
- Một event-loop bị chặn bởi JDBC/CPU task có thể làm hàng loạt requests khác chậm.
- Nếu caller giữ lock đang được task cần, có nguy cơ deadlock.

Với executor đã shutdown, `CallerRunsPolicy` có thể bỏ qua task thay vì chạy nó theo JDK semantics; tuyệt đối không dựa vào nó làm bảo đảm durable delivery.

## 9. HTTP status khi server không còn nhận thêm việc

Trạng thái phản hồi phải xuất phát từ **lý do từ chối và hợp đồng API**, không phải do mọi loại exception đều được map một status.

| Nguyên nhân | Status thường phù hợp | Điều client cần biết |
| --- | --- | --- |
| Vượt quota/rate limit theo user/tenant | `429 Too Many Requests` | Giảm tốc, chờ `Retry-After` nếu có |
| Shared worker/service quá tải tạm thời | `503 Service Unavailable` | Có thể retry với backoff nếu thao tác an toàn |
| Input sai schema/không hợp lệ | `400/422` tùy API contract | Không retry cùng payload |
| Job đã tồn tại/cùng idempotency key | `200/202/409` theo contract | Tra cứu status cũ, không tạo work trùng |
| Đã nhận request và lưu bền vững | `202 Accepted` | Poll status hoặc nhận event completion |
| Client bị timeout sau khi server nhận | Client có thể thấy network timeout | Không suy rằng work chưa được accepted |

`Retry-After` có thể chứa số giây hoặc HTTP date. Nó là gợi ý cho client, **không đảm bảo** sau đúng số giây capacity đã phục hồi. API nên trả correlation/request ID và thông tin lỗi theo chuẩn nội bộ hoặc `ProblemDetail`, không tiết lộ queue internals hoặc dữ liệu tenant khác.

### Ví dụ Spring MVC map saturation thành 503

```java
import org.springframework.core.task.TaskRejectedException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class OverloadExceptionHandler {

    @ExceptionHandler(TaskRejectedException.class)
    ResponseEntity<ProblemDetail> overload(
            TaskRejectedException failure) {

        ProblemDetail problem = ProblemDetail
            .forStatusAndDetail(
                HttpStatus.SERVICE_UNAVAILABLE,
                "Worker capacity is temporarily exhausted");
        problem.setTitle("Capacity exhausted");

        return ResponseEntity
            .status(HttpStatus.SERVICE_UNAVAILABLE)
            .header("Retry-After", "3")
            .body(problem);
    }
}
```

Đây là mapping minh họa của Spring MVC: application service/controller phải cho `TaskRejectedException` truyền tới handler, không bắt rồi trả `202`. Trong dự án có `@ControllerAdvice` khác, thứ tự/exception translation cần được kiểm tra. Với quota per-tenant, có thể map domain `RateLimitExceededException` riêng sang 429; không gán mọi server saturation thành 429.

## 10. Chấp nhận việc trong RAM khác chấp nhận việc bền vững

Đây là ranh giới lỗi quan trọng nhất nếu API trả `202`.

```mermaid
sequenceDiagram
    participant Client
    participant API as Admission API
    participant DB as PostgreSQL
    participant Pool as In-memory executor
    participant Worker
    Client->>API: POST /grade requestId=R
    alt Chỉ enqueue RAM
        API->>Pool: execute(task)
        Pool-->>API: accepted in RAM
        API-->>Client: 202
        Note over Pool,Worker: JVM crash trước khi task chạy = mất việc
    else Durable admission
        API->>DB: INSERT work_requests(PENDING,R)
        DB-->>API: COMMIT
        API-->>Client: 202 + workId
        Worker->>DB: claim PENDING
        Worker->>DB: update SUCCEEDED / FAILED
    end
```

Nếu sản phẩm cam kết “đã accepted sẽ được xử lý sau restart”, phương án durable intake cần metadata trạng thái trong PostgreSQL hoặc broker có durability contract phù hợp. Khi executor đầy, worker dispatcher có thể ngừng lấy việc; backlog nằm trong DB/broker chứ không bị mất trong RAM. **Bản thân durable queue cũng phải bounded theo quota, TTL, retention và disk budget**; không chấp nhận vô hạn nếu lưu trữ không chịu nổi.

### Hợp đồng thông dụng cho durable intake

1. Validate request, auth và quota.
2. Áp dụng idempotency key/unique business key.
3. Commit `work_requests` hoặc broker publish acknowledgment trước khi trả `202`.
4. Worker riêng claim pending jobs theo concurrency cap.
5. Khi task thất bại, lưu retry state/budget/dead-letter.
6. Client truy vấn `GET /work/{workId}` để biết trạng thái bền vững.

Một response `202` trước khi DB transaction commit là lời hứa có rủi ro: commit có thể thất bại sau khi client nhận acknowledgment. Test phải bao gồm failure injection ở đúng cửa sổ này.

## 11. JUnit: làm đầy queue một cách xác định, không dùng sleep

Để kiểm tra rejection, ta cần **giữ một worker đang chạy**, **lấp đúng một vị trí queue**, rồi submit task thứ ba. Dùng hai `CountDownLatch` để kiểm soát thời điểm task đầu tiên được thả, thay vì gửi ba tasks và hy vọng chúng chưa xử lý xong.

### 11.1. Test trực tiếp executor có cấu hình thật

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import org.springframework.core.task.TaskRejectedException;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class BoundedExecutorIT {

    @Test
    void rejectsThirdTaskWhenWorkerAndQueueAreFull()
            throws Exception {

        ThreadPoolTaskExecutor executor =
            new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(1);
        executor.setMaxPoolSize(1);
        executor.setQueueCapacity(1);
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(5);
        executor.initialize();

        CountDownLatch firstStarted = new CountDownLatch(1);
        CountDownLatch releaseFirst = new CountDownLatch(1);
        CountDownLatch secondRan = new CountDownLatch(1);
        AtomicBoolean rejectedTaskRan = new AtomicBoolean();

        try {
            executor.execute(() -> {
                firstStarted.countDown();
                try {
                    if (!releaseFirst.await(5, TimeUnit.SECONDS)) {
                        throw new IllegalStateException(
                            "test failed to release worker");
                    }
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                }
            });

            assertThat(firstStarted.await(
                5, TimeUnit.SECONDS)).isTrue();

            executor.execute(secondRan::countDown);

            assertThat(executor.getThreadPoolExecutor()
                .getQueue().size()).isEqualTo(1);

            assertThatThrownBy(() ->
                executor.execute(() ->
                    rejectedTaskRan.set(true)))
                .isInstanceOf(TaskRejectedException.class);

            assertThat(rejectedTaskRan.get()).isFalse();
        } finally {
            releaseFirst.countDown();
            executor.shutdown();
        }

        assertThat(secondRan.getCount()).isZero();
        assertThat(rejectedTaskRan.get()).isFalse();
    }
}
```

Đây là integration/component test cho **chính executor thật** (Spring `ThreadPoolTaskExecutor` bọc JDK thread pool), không phải full API/DB test. `setWaitForTasksToCompleteOnShutdown(true)` và `setAwaitTerminationSeconds(5)` cho phép task thứ hai được hoàn tất trước khi kết luận. Nếu startup/CI rất chậm, lần đợi tối đa 5 giây có thể cần được cấu hình rộng hơn; không assert thời gian thực chính xác.

**Vì sao test ít flaky?**

1. `firstStarted` chứng minh worker đầu đã bắt đầu.
2. `releaseFirst` giữ worker đầu bận.
3. Queue capacity bằng một, nên task thứ hai nằm chờ.
4. Vì `max=1` và queue đầy, task thứ ba chắc chắn bị reject.
5. `finally` luôn thả worker và đóng pool để tránh treo JVM.

### 11.2. Test không được thả latch trước lúc submit thứ ba

Nếu thả worker sớm, task đầu/nhì có thể kết thúc trước khi task ba được submit; khi đó queue không còn đầy và test tình cờ pass. Nếu dùng `Thread.sleep(1000)`, tốc độ CPU/scheduler quyết định kết quả. Thứ cần kiểm soát là **state đồng bộ**, không phải thời gian ước lượng.

### 11.3. Các assertions bổ sung

- `activeCount` không vượt giới hạn khi work được giữ.
- Task thứ hai cuối cùng được chạy sau khi worker đầu được thả.
- Task thứ ba không được thực thi và caller nhìn thấy rejection.
- Khi executor shutdown, không chấp nhận task mới theo policy.
- Không còn threads/tasks của fixture sống sau test.

Một test nhiều tasks có thể dùng `Phaser`/barrier và correlation IDs để kiểm tra giới hạn đồng thời; không dựa vào thứ tự completion nếu có nhiều workers.

## 12. Spring @Async: rejection khi submit khác exception trong task

Spring `@Async` thường dispatch method vào executor qua proxy. Có **hai lỗi ở hai thời điểm**:

1. **Submission rejection:** executor không nhận task do queue đầy hoặc đã shutdown. Exception có thể phát sinh ngay ở caller tại lúc dispatch.
2. **Execution failure:** task đã được nhận và chạy, nhưng code bên trong thất bại; khi trả `CompletableFuture<T>`, caller quan sát failure qua future.

```java
import java.util.UUID;
import java.util.concurrent.CompletableFuture;

import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
class GradingAsyncService {
    private final GradingEngine gradingEngine;

    GradingAsyncService(GradingEngine gradingEngine) {
        this.gradingEngine = gradingEngine;
    }

    @Async("gradingExecutor")
    public CompletableFuture<GradeResult> grade(UUID submissionId) {
        GradeResult result = gradingEngine.grade(submissionId);
        return CompletableFuture.completedFuture(result);
    }
}
```

`GradingEngine` và `GradeResult` là application types giả định. `@EnableAsync` phải được bật nếu dự án không cấu hình async bằng cách khác, và method phải được gọi **qua Spring proxy từ một bean khác**, không phải `this.grade(...)` nội bộ cùng bean (self-invocation có thể bỏ qua `@Async`).

### Test theo hai nhánh

| Nhánh | Đầu vào | Assertion |
| --- | --- | --- |
| Submit bị reject | Pool full khi gọi proxy | Caller thấy exception chính xác; không trả accepted giả |
| Worker đã nhận nhưng lỗi | Engine ném domain/DB exception trong task | Future hoàn thành exceptional; trạng thái job/DB đúng |
| Worker thành công | Engine trả result | Future complete với payload đúng |
| Caller cancel future | Future bị cancel | Không tự mặc định task/DB rollback; kiểm tra cancellation semantics thật |

Với method `@Async void`, exception có thể đi tới `AsyncUncaughtExceptionHandler` chứ caller không nhận một `Future` lỗi để xử lý. Không chọn `void` cho công việc yêu cầu báo lỗi/retry/durable status mà không có kênh trạng thái khác.

## 13. Bản đồ HTTP integration test: quota, queue full và side effects

Test executor trực tiếp chứng minh policy của pool; test HTTP cần chứng minh **admission layer** xử lý rejection và phản hồi đúng protocol.

### Đề xuất fixture

Giả sử controller:

```java
@RestController
@RequestMapping("/api/grading")
class GradingController {
    private final TaskExecutor executor;
    private final GradingWork work;

    GradingController(
            @Qualifier("gradingExecutor") TaskExecutor executor,
            GradingWork work) {
        this.executor = executor;
        this.work = work;
    }

    @PostMapping("/{submissionId}")
    ResponseEntity<Void> request(
            @PathVariable UUID submissionId) {
        executor.execute(() -> work.grade(submissionId));
        return ResponseEntity.accepted().build();
    }
}
```

Ví dụ minh họa **in-memory admission**, không cung cấp durable acceptance. Không dùng nó làm production implementation nếu `202` của sản phẩm cam kết request vẫn còn sau crash. `GradingWork` là interface của application; với test HTTP admission, có thể dùng **test fake worker có latch**, nhưng giữ controller, executor, HTTP server và exception mapping thật.

### Kịch bản HTTP RANDOM_PORT

```text
Given:
  Spring Boot HTTP server chạy thật trên RANDOM_PORT.
  Pool test có core=max=1, queueCapacity=1, AbortPolicy.
  GradingWork fake cho request A đang blocked bởi latch.

When:
  POST A → 202; đợi worker A thực sự bắt đầu.
  POST B → 202; kiểm tra B đang nằm trong queue.
  POST C → 503 và Retry-After theo contract.

Then:
  C không được thực thi; không có accepted work record giả cho C.
  Release A; B chạy và hoàn tất.
  POST D sau khi capacity hồi phục → được chấp nhận.
  Worker/subscription/resource counters trở về giá trị ban đầu.
```

**Cần phân biệt:** `POST C` trả 503 khi queue full là đúng với cấu hình demo. Nếu implementation production dùng durable intake, `POST C` có thể vẫn trả 202 vì record đã commit vào database. Lúc ấy test phải kiểm tra durable backlog và quota bền vững, không ép worker pool saturation trở thành HTTP rejection.

### Không chỉ assert status

Test cần ba oracle độc lập:

1. **Response:** `202` hoặc `503`, `Retry-After` và error body đúng.
2. **Executor/worker:** số task chạy/đợi/reject đúng, task C không chạy.
3. **Database:** trạng thái “accepted” chỉ tồn tại khi đã thực sự được chấp nhận theo hợp đồng.

Nếu một endpoint tự catch `TaskRejectedException` nhưng vẫn lưu `status=ACCEPTED`, chỉ assert 503 sẽ bỏ qua lỗi dữ liệu; chỉ assert DB cũng có thể bỏ qua HTTP status sai.

## 14. HTTP client retry: quá tải không được biến thành bão retry

Một client nhận `429` hoặc `503` có thể retry theo `Retry-After`, exponential backoff và jitter. Nhưng **không có API nào tự động retry mọi POST một cách an toàn**:

- Request có thể đã được nhận/commit nhưng response bị mất trên mạng.
- Nếu client tạo idempotency key mới ở mỗi attempt, work có thể được tạo nhiều lần.
- 1.000 clients cùng retry sau đúng 3 giây có thể tạo **thundering herd**.
- Mỗi request retry có thể tiếp tục giữ HTTP thread, memory và DB connection.
- Unlimited retry chuyển quá tải ngắn thành sự cố kéo dài.

### Ma trận test client

| Phản hồi | Hành vi client theo contract | Oracle |
| --- | --- | --- |
| `429 + Retry-After: 3` | Giảm tốc/đợi có giới hạn | Không retry ngay lập tức |
| `503` không Retry-After | Backoff bounded nếu retryable | Attempts tối đa, jitter policy |
| `400/422` validation | Không retry payload sai | Một request |
| `202` sau commit | Tra status thay vì POST lại liên tục | Không tạo duplicate |
| Timeout sau POST | Reconcile bằng idempotency key/work status | Không tạo hai jobs |
| Hết retry budget | Trả terminal error/đưa vào DLQ theo policy | Không giả success |

Để kiểm tra HTTP client retry, dùng WireMock trả `503 → 202` hoặc `429 → 202` theo scenario; xác minh request journal có số attempts hữu hạn và **cùng idempotency key**. WireMock chỉ điều khiển response, không tự bật retry cho client. Đừng dùng clock/sleep thật để đo backoff quá sát; tách test policy bằng virtual/test clock khi có thể.

### Retry-After không phải SLA chắc chắn

`Retry-After` là hướng dẫn. Server có thể tiếp tục quá tải sau thời gian ấy. Test không nên giả định request kế tiếp **bắt buộc** thành công, mà kiểm tra client không retry vượt budget và vẫn xử lý rejection hợp lệ.

## 15. Reactor: backpressure dựa trên Reactive Streams demand

Project Reactor có cơ chế demand truyền từ subscriber ngược lên upstream. Một subscriber có thể gọi `request(n)`; publisher tuân thủ contract chỉ phát trong giới hạn demand đã được cấp.

### Một test StepVerifier minh họa

```java
import java.time.Duration;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class ReactiveDemandTest {

    @Test
    void emitsOnlyAccordingToRequestedDemand() {
        Flux<Integer> items = Flux.range(1, 3);

        StepVerifier.create(items, 0)
            .expectSubscription()
            .thenRequest(1)
            .expectNext(1)
            .thenRequest(2)
            .expectNext(2, 3)
            .expectComplete()
            .verify(Duration.ofSeconds(5));
    }
}
```

Đây là **component test của Reactor publisher**, không phải HTTP/TCP test. `Flux.range` tuân theo demand, giúp kiểm tra cơ chế cơ bản. Để kiểm tra một pipeline thực có queue hoặc sink riêng, phải kiểm tra bộ phận đó, không suy từ `Flux.range` rằng mọi code ứng dụng đã có backpressure.

### Những operator khác nhau về semantics

| Operator/cách tiếp cận | Tác động | Khi nào phù hợp |
| --- | --- | --- |
| `onBackpressureBuffer(max,...)` | Giữ tối đa một số item, báo overflow theo strategy | Cần buffer ngắn và fail rõ |
| `onBackpressureDrop(...)` | Bỏ item khi downstream không kịp | Dữ liệu có thể mất có chủ đích |
| `onBackpressureLatest()` | Giữ trạng thái mới nhất | Progress/telemetry snapshots |
| `limitRate(n)` | Điều tiết cách request upstream theo prefetch | Điều tiết demand nội bộ, không phải giới hạn tốc độ/giây |
| `flatMap(mapper, concurrency)` | Giới hạn số inner publishers đồng thời | Bảo vệ downstream khi làm I/O |
| `concatMap(...)` | Xử lý inner publishers tuần tự | Giữ thứ tự khi contract yêu cầu |
| `buffer(n)` | Gom items thành lists n phần tử | **Không** tự tạo total memory bound cho luồng vô hạn |

### Giới hạn bộ đệm phải đi cùng chính sách overflow

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.BufferOverflowStrategy;

Flux<GradeEvent> bounded = incomingEvents
    .onBackpressureBuffer(
        32,
        dropped -> metrics.recordQueueOverflow("grading"),
        BufferOverflowStrategy.ERROR
    );
```

Đây là **snippet trong service giả định**: `incomingEvents` và `metrics` phải được định nghĩa, error phải được map sang typed failure/retry state, không bị nuốt im lặng. Buffer của Reactor chỉ giới hạn chỗ này; phía trước có thể vẫn có Kafka/Netty/DB buffers. `BufferOverflowStrategy.ERROR` không phải “không mất việc”; upstream đã phát và không có durable replay thì item có thể mất khi stream error.

### Các câu hỏi cần test

- Upstream có tôn trọng demand hay vẫn phát không kiểm soát?
- Khi buffer đủ 32 items, item thứ 33 làm gì?
- Subscriber bị cancel thì buffer, subscription và scheduled tasks có cleanup không?
- Khi client chậm, CPU/memory và số outbound requests có bị giới hạn?
- Drop/latest có được phép theo business contract không?

## 16. Sinks và những publisher nóng có thể làm tràn queue

Với một `Sinks.Many` do nhiều threads phát vào, kết quả `tryEmitNext` có thể trả trạng thái thất bại như `FAIL_OVERFLOW` hoặc `FAIL_NON_SERIALIZED` tùy loại sink/điều kiện. Nếu code bỏ qua `EmitResult` rồi trả success, event có thể mất mà người gọi không biết.

```java
Sinks.EmitResult emission = sink.tryEmitNext(event);

if (emission.isFailure()) {
    metrics.recordRejectedEvent(emission.name());
    throw new EventAdmissionException(emission.name());
}
```

Code trên minh họa xử lý kết quả; `sink`, `event`, `metrics` và custom exception do ứng dụng cung cấp. Với emitter `emitNext(...)` và failure handler, cần xem rõ semantics retry/serialization. Không retry vô hạn từ event loop khi sink đầy.

### Broadcast khác work queue

Một hot multicast sink phát cùng event cho nhiều subscribers; một slow subscriber có thể làm buffer tăng hoặc gây overflow, tùy sink variant. Một queue work-stealing thường giao mỗi item cho **một** worker. Không dùng một multicast sink làm queue giao việc duy nhất rồi giả định chỉ một worker xử lý mỗi item.

### SSE và WebSocket

Browser `EventSource` nhận SSE một chiều và không có API gửi Reactive Streams demand mỗi event. `Flux` phía server có request/cancel semantics **không tự bảo đảm** mạng/bộ nhớ/browser được backpressure end-to-end. Với slow SSE clients, cần buffer policy, heartbeat/cancel cleanup, snapshot/latest strategy hoặc durable cursor/replay tùy data contract.

## 17. Cancellation và timeout: phân biệt dừng chờ với hủy công việc

Một HTTP request có thể timeout sau khi server đã accept job bền vững. Client đóng kết nối **không mặc nhiên** có nghĩa hủy job đã nằm trong PostgreSQL/Kafka. Tương tự, `CompletableFuture.cancel(...)` không thay thế business cancellation, compensation hay transaction rollback.

| Tín hiệu | Những gì có thể kết thúc | Điều chưa được bảo đảm |
| --- | --- | --- |
| Client HTTP cancel | Đọc response, subscription ở phía client | Job đã dừng hoặc DB rollback |
| Reactor `doFinally(CANCEL)` | Subscription đã nhận cancel | Mọi background job khác đã bị hủy |
| Executor `shutdown()` | Không nhận công việc mới; task handling theo shutdown policy | Durable pending jobs đã được xử lý |
| Executor `shutdownNow()` | Best-effort interrupt và trả queued tasks chưa chạy | Task đã chạy tuân thủ interrupt hoặc rollback |
| Kafka consumer `pause()` | Tạm ngừng fetch theo partitions | Broker producer ngừng publish |
| RabbitMQ consumer cancel | Ngừng nhận deliveries mới theo protocol | In-flight/unacked messages đã xử lý xong |

### Test cleanup

Tạo worker bị giữ bằng latch, hủy caller/đóng HTTP connection, rồi kiểm tra riêng worker/job state theo hợp đồng. Nếu việc đã được xác nhận bền vững, test phải thấy nó còn PENDING/RUNNING hoặc bị cancel theo **API hủy nghiệp vụ** rõ ràng. Nếu chỉ là volatile task, shutdown phải có policy đối với tasks chưa chạy; không được tuyên bố “tất cả đã xử lý” dựa trên executor terminated.

## 18. Kafka producer: buffer đầy không giống consumer lag

Kafka producer có buffer cục bộ trước khi records được gửi tới broker. Một số ngưỡng quan trọng:

| Cấu hình/khái niệm | Ý nghĩa | Tình huống test |
| --- | --- | --- |
| `buffer.memory` | Memory budget gần đúng cho producer records chờ send | Broker chậm, buffer bị bão hòa |
| `max.block.ms` | Giới hạn block của một số producer operations khi metadata/buffer không sẵn | Không chờ vô hạn trong submit |
| `delivery.timeout.ms` | Deadline giao record được cấu hình (liên quan retry/linger/request timeout) | Future thất bại hữu hạn |
| `acks` | Mức acknowledgement broker theo cấu hình | Không nhầm ack với consumer applied |
| `batch.size`/`linger.ms` | Gom batches theo partition | Tối ưu throughput/latency |
| `max.in.flight.requests.per.connection` | In-flight requests trên connection | Ordering/retry semantics theo producer settings |

`KafkaTemplate.send(...)` thường trả `CompletableFuture<SendResult<...>>` trong Spring Kafka 3.x; lỗi có thể phát sinh **khi gọi send** hoặc đến sau qua **future**. Nếu code chỉ gọi `send` rồi bỏ qua future, producer failure có thể trở thành công việc “đã accepted” nhưng không có broker record.

### Ranh giới test

1. Test serializer/producer wiring và topic metadata với Kafka Testcontainers.
2. Tạo tình huống broker unavailable hoặc kiểm soát latency/producer buffer ở một test riêng.
3. Xác minh send future báo failure trong deadline cấu hình; metric ghi nhận rejection.
4. Khi producer hồi phục, không gửi duplicate trái hợp đồng; outbox có thể retry đúng eventId.
5. Nếu cần downstream, dùng consumer group riêng, đợi partition assignment và kiểm tra message theo key/eventId.

**Không suy:** Kafka consumer lag cao đồng nghĩa Java producer `buffer.memory` đầy. Consumer lag là backlog broker theo group offsets; producer buffer full xảy ra khi producer không gửi/ack được nhanh đủ hoặc metadata không sẵn. Hai trạng thái có thể độc lập.

## 19. Kafka consumer: pause/resume và điều tiết công việc nội bộ

Một consumer polling broker cần đưa events qua handler/DB. Nếu handler chậm hoặc executor nhận xử lý hữu hạn, việc đọc liên tục rồi enqueue không giới hạn tạo memory pressure.

Các đòn bẩy:

- `max.poll.records` giới hạn số records một `poll()` trả về, **không** giới hạn tổng backlog đang có trong broker.
- `max.poll.interval.ms` giới hạn khoảng giữa các lần poll thành công theo group protocol; xử lý quá lâu có thể dẫn đến rebalance.
- Listener concurrency và partition assignment giới hạn lượng xử lý song song.
- Spring Kafka listener container có pause/resume để tạm ngừng fetch từ các partitions được gán; hành vi áp dụng tại poll boundaries.
- Với manual ack, offset commit chỉ sau side effect theo policy; cần handle duplicate khi replay.

### Backpressure qua pause không phải exact queue capacity

Nếu queue nội bộ vượt high watermark, consumer có thể pause; khi queue giảm dưới low watermark, resume. Dùng hai ngưỡng khác nhau để tránh liên tục pause/resume (oscillation). Tuy nhiên, records đã fetch và in-flight processing vẫn tồn tại sau khi yêu cầu pause; cần bounded local queue và metrics.

```text
Kafka topic/log (durable backlog)
    |
    v
Consumer poll (max.poll.records)
    |
    v
Bounded local work queue --[full]--> pause partitions / reject + retry policy
    |
    v
DB worker commits side effect
    |
    v
Ack/commit offset theo contract
```

### Một test integration hữu ích

Với Kafka Testcontainers và consumer thật:

1. Tạo topic và group riêng, chờ assignment.
2. Giữ worker DB bị block bằng latch.
3. Publish nhiều events có event IDs riêng.
4. Đợi queue đạt high watermark rồi xác minh pause state/lag tăng theo policy.
5. Thả worker; đợi queue giảm, consumer resume và DB effects hoàn tất.
6. Kiểm tra mỗi event ID chỉ tạo một business side effect, kể cả khi có redelivery.

Không chỉ assert `pause()` đã được gọi trên mock; nếu mục tiêu là Kafka integration, phải quan sát listener container/offset và broker thật. Đừng cố chứng minh no-loss bằng một `Thread.sleep` khi consumer chưa hoàn tất.

## 20. RabbitMQ: prefetch và queue length giới hạn

RabbitMQ có **prefetch** để giới hạn số unacknowledged deliveries mà consumer/channel nhận trước khi ack. Prefetch là flow control phía consumer; nó không tự giới hạn tổng số messages đang nằm trong broker queue.

### Một topology có queue limit

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;

@Bean
Queue gradingQueue() {
    return QueueBuilder.durable("grading.work")
        .withArgument("x-max-length", 1000)
        .withArgument("x-overflow", "reject-publish")
        .deadLetterExchange("grading.dlx")
        .build();
}
```

Đây là cấu hình minh họa RabbitMQ queue arguments. Thực tế cần xem queue type, policy broker, version và cách khai báo DLX; không redeclare cùng tên queue với arguments khác rồi mong broker chấp nhận. Trong nhiều hệ thống nên dùng **operator policy** quản lý giới hạn thay vì hardcode application declarations.

### Khi queue đạt giới hạn

RabbitMQ có thể có chính sách `drop-head` hoặc `reject-publish` tùy config. Với publisher confirms được bật, cách báo kết quả khi broker reject cần kiểm tra bằng **publisher confirm callback/future**; return của `RabbitTemplate.convertAndSend` không tự chứng minh message đã nằm trong queue và sẽ được xử lý.

**Message bị reject bởi broker khi queue đầy khác message được dead-letter do consumer nack**. Một test DLQ không tự thay thế test producer rejection.

### Prefetch và ack

Nếu prefetch=10, một consumer có thể giữ tối đa số deliveries chưa ack theo semantics/protocol/config tương ứng. Khi chậm, các message còn lại có thể chờ trong broker queue. Nếu worker gọi DB và ack trước khi commit, crash có thể mất effect; ack sau commit có thể dẫn tới duplicate/redelivery, cần idempotency.

### Test queue saturation

1. Khởi tạo RabbitMQ Testcontainer và topology đúng: exchange, bounded queue, binding.
2. Tạm giữ consumer chưa ack để làm queue đạt ngưỡng.
3. Publish thêm message với correlation ID riêng.
4. Đợi/kiểm tra publisher confirms và queue metrics để xác định rejection.
5. Đảm bảo client không trả accepted giả; không mặc định message sẽ vào DLQ.
6. Thả consumer/ack; queue giảm, producer có thể publish lại theo policy.

Lưu ý queue count metrics có độ trễ và phân biệt **ready messages** với **unacked messages**; không dùng một phép đọc queue depth đơn lẻ làm oracle cho mọi loại saturation.

## 21. Database connection pool cũng là một hàng đợi hữu hạn

Thêm 200 worker threads không giúp tăng throughput nếu PostgreSQL/HikariCP chỉ cho 10 connections, mỗi query mất 1 giây và nhiều transactions giữ lock lâu. Lúc ấy threads chờ connection, queue tăng và timeout bùng phát.

| Tài nguyên | Giới hạn cần hiểu | Hệ quả khi bão hòa |
| --- | --- | --- |
| HikariCP `maximumPoolSize` | Số connections pool tối đa | Thread chờ acquire |
| HikariCP `connectionTimeout` | Giới hạn đợi connection | SQL/connection timeout exception |
| DB server connections | Giới hạn backend sessions | Broker/driver có thể từ chối kết nối |
| Transaction lock | Row/table locks, deadlock/lock wait | Transactions kéo dài, rollback/retry |
| API downstream connection pool | Số sockets/connections | I/O in-flight backlog |
| Thread/CPU | Context switching/CPU utilization | Latency tăng dù queue chưa đầy |

### Chọn capacity theo dependency

Ví dụ PostgreSQL pool 10 connections, một worker luôn giữ một connection và một API request khác cũng cần DB. Đặt 100 concurrent grading workers có thể làm toàn application hết connections. Một giới hạn `gradingConcurrency=4` để dành capacity cho các endpoints khác đôi khi có ý nghĩa hơn việc tăng `maxPoolSize` vô hạn.

### Test DB saturation bằng PostgreSQL Testcontainers

Một bài tích hợp có thể:

1. Chạy PostgreSQL Testcontainer, bật HikariCP pool với size nhỏ **trong test profile**.
2. Dùng hai transactions giữ connections trong một vùng test-controlled latch.
3. Gửi request/worker thứ ba và xác minh timeout/rejection theo policy.
4. Assert không có partial committed business rows.
5. Release transactions trong `finally` và đợi pool active connections trở về baseline.

**Cẩn trọng:** cố ý giữ toàn DB connection pool có thể làm Spring Batch JobRepository, security filter hoặc health check cùng bị nghẽn; điều đó có thể đúng để tìm lỗi cascade, nhưng không phù hợp mọi test. Một bộ test hẹp nên dùng dedicated datasource/connection fixture hoặc cô lập scope để không phá test song song.

### Fail-fast không đồng nghĩa rollback hoàn toàn

Nếu worker đã commit phần A rồi acquire connection khác cho phần B và timeout, phần A vẫn có thể tồn tại. Test phải phân biệt transaction boundaries, không suy từ exception rằng mọi side effect bị rollback.

## 22. Durable work queue trên PostgreSQL: nhận việc và claim có kiểm soát

Một cách đảm bảo công việc không mất khi executor RAM đầy là lưu command vào bảng `work_requests` trước khi trả `202`, rồi worker lấy các rows ở trạng thái PENDING bằng transaction/lock rõ ràng.

### 22.1. Schema minh họa

```sql
CREATE TABLE work_requests (
    work_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    idempotency_key TEXT NOT NULL,
    submission_id UUID NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN (
            'PENDING', 'RUNNING', 'SUCCEEDED',
            'RETRYABLE', 'FAILED', 'CANCELLED'
        )),
    attempt_count INTEGER NOT NULL DEFAULT 0,
    available_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_until TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, idempotency_key)
);

CREATE INDEX idx_work_ready
    ON work_requests (available_at, created_at, work_id)
    WHERE status IN ('PENDING', 'RETRYABLE');
```

Đây là schema học tập, không phải migration production. Khi triển khai thật, trạng thái phải được map với nghiệp vụ, có thể cần `last_error_code`, `owner_token`, `lease_version`, retry budget và expiration. Unique constraint bảo vệ idempotency ngay cả khi hai API requests đến đồng thời.

### 22.2. Claim bằng PostgreSQL SKIP LOCKED

```sql
WITH picked AS (
    SELECT work_id
    FROM work_requests
    WHERE status IN ('PENDING', 'RETRYABLE')
      AND available_at <= now()
    ORDER BY available_at, created_at, work_id
    FOR UPDATE SKIP LOCKED
    LIMIT :claimLimit
)
UPDATE work_requests AS w
SET status = 'RUNNING',
    attempt_count = attempt_count + 1,
    lease_until = now() + interval '2 minutes',
    updated_at = now()
FROM picked
WHERE w.work_id = picked.work_id
RETURNING w.work_id, w.submission_id, w.attempt_count;
```

Query là mẫu PostgreSQL chạy trong transaction claim và commit ngắn. `SKIP LOCKED` giúp workers tranh các hàng khác nhau thay vì chờ lock đã giữ; nó **không** bảo đảm fairness tuyệt đối và không loại bỏ nhu cầu retry/idempotency. `claimLimit` phải có giới hạn và phù hợp số worker slots trống, không claim 10.000 rows rồi giữ chúng ở trạng thái RUNNING trong khi executor chỉ có một worker.

### 22.3. Lease, reclaim và fencing

Nếu process chết sau khi claim, row có thể kẹt RUNNING. Một cơ chế lease có thể cho reclaimer đưa row hết hạn về RETRYABLE. Nhưng worker cũ có thể “sống lại” sau khi lease đã bị worker mới nhận; cần kiểm soát **fencing token/version** hoặc compare-and-set theo owner/attempt để ngăn ghi kết quả từ worker cũ.

```text
Worker A claim work R, leaseVersion=10.
A bị network pause, lease hết hạn.
Worker B reclaim R, leaseVersion=11, hoàn tất.
A hoạt động trở lại với version=10.
→ Commit của A phải bị từ chối, không ghi đè B.
```

Nếu business side effect nằm ngoài DB (gọi partner API), fencing trong DB chưa tự ngăn remote request của A. Cần idempotency key tại partner, reconciliation hoặc compensation theo contract.

### 22.4. Bounded acceptance cho durable queue

Thậm chí bảng PENDING có thể tăng không giới hạn. Admission service có thể áp dụng quota theo tenant, age, priority và `maxPendingPerTenant`. **Không dùng riêng `SELECT count(*)` rồi `INSERT` để bảo vệ giới hạn nếu có concurrent requests:** hai transactions có thể cùng thấy dưới ngưỡng. Dùng atomic reservation/counter, row lock, serializable transaction hoặc cơ chế quota có semantics được kiểm tra.

### Test quan trọng

- 100 requests cùng idempotency key chỉ tạo một row.
- Hai claimers đồng thời không claim cùng work row trong một lease hợp lệ.
- Executor đầy: row chưa được claim vẫn PENDING, không biến mất.
- Rejected submission không tạo accepted record nếu quota không cho phép.
- Crash sau DB commit trước ack: request được tra theo workId.
- Lease expired: reclaim và fencing không cho worker cũ ghi đè.

## 23. PostgreSQL Testcontainers và Spring TestContext cho bài toán quá tải

Khi business contract yêu cầu trạng thái PENDING/RUNNING và unique constraint thật, H2 không đại diện đầy đủ cho PostgreSQL lock, `SKIP LOCKED`, SQLSTATE và transaction semantics.

### 23.1. Cấu hình môi trường integration

```java
import org.junit.jupiter.api.Tag;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.annotation.DirtiesContext;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Tag("integration")
@Tag("resilience")
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = {
        "app.grading.scheduler.enabled=false",
        "app.grading.pool.core=1",
        "app.grading.pool.max=1",
        "app.grading.pool.queue-capacity=1"
    }
)
@ActiveProfiles("test")
@DirtiesContext(classMode =
    DirtiesContext.ClassMode.AFTER_CLASS)
class GradingCapacityIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    // Inject HTTP test client, JobAdmissionService, JdbcTemplate
    // và test-controlled GradingWork ở test class này.
}
```

**Lưu ý:** các property `app.grading.*` là hợp đồng cấu hình minh họa; nếu production `GradingWorkerConfiguration` hardcode capacity như mục 7, cần sửa bean production đọc config properties hoặc thay bean trong `@TestConfiguration`. Annotation không tự làm executor có capacity=1 khi application bỏ qua property.

Để chạy, dự án cần PostgreSQL driver, Testcontainers, Spring Boot Test, migration thật và application components tương ứng. `@DirtiesContext` được dùng có chủ đích vì container class-scoped có thể dừng trong khi Spring context cache còn datasource; với suite có container sống cùng context, có thể quản lý lifecycle khác để tiết kiệm thời gian.

### 23.2. Một HTTP + DB test mô hình Given–When–Then

```text
Given:
  PostgreSQL work_requests có unique(tenant_id,idempotency_key).
  HTTP server và admission service là bean thật.
  Test-controlled worker A chiếm executor; task B đang queued.

When:
  Gửi request C từ HTTP client thật.

Then:
  Nếu policy là reject before durable acceptance:
    HTTP 503, Retry-After hiện diện;
    không có row status=ACCEPTED/PENDING cho C.
  Nếu policy là durable acceptance:
    HTTP 202 chỉ sau DB COMMIT;
    row C còn PENDING khi executor bận;
    sau khi release workers, row C được claim đúng một lần.
  Không có business result giả cho C trước khi worker chạy.
```

Hai nhánh **loại trừ nhau theo contract**, không viết một test chờ cả `202` và `503` cho cùng policy. Trong test PostgreSQL, dùng `JdbcTemplate` hoặc repository trong transaction độc lập để đọc committed rows. Không bọc toàn bộ method JUnit bằng `@Transactional` nếu application xử lý HTTP trên thread khác và fixture chưa commit.

### 23.3. Test nhiều claimers thật

Cho hai `TransactionTemplate` trên hai threads/connection khác nhau cùng gọi claim query, dùng latch để bắt đầu gần nhau, rồi assert hai `workId` trả về khác nhau. Nếu chỉ có một row, một claimer có thể lấy row, người còn lại nhận 0 row. Để tái tạo contention một cách chắc chắn, giữ transaction A sau khi chọn/khóa row, cho B claim và assert B skip row ấy theo PostgreSQL semantics, cuối cùng release A trong `finally`.

Kiểm tra **không bị duplicate** bằng committed DB business state, không chỉ bằng số lần method Java được gọi: at-least-once retry vẫn có thể gọi handler hai lần nhưng idempotency ngăn side effect kép.

## 24. Outbox và broker: tách áp lực nhận việc khỏi tốc độ downstream

Một pipeline có thể:

```mermaid
flowchart LR
    HTTP["HTTP POST"] --> AC["Admission + quota"]
    AC --> DB[("PostgreSQL work_requests")]
    DB --> CLAIM["Bounded claim workers"]
    CLAIM --> RESULT[("Result + outbox in one DB transaction")]
    RESULT --> PUB["Limited outbox publisher"]
    PUB --> BROKER[("Kafka / RabbitMQ")]
    BROKER --> CON["Downstream consumer"]
    AC --> REJ["429 / 503 if acceptance quota full"]
```

Ở đây queue RAM của dispatcher có thể chỉ vài tasks, còn `work_requests` làm nguồn sự thật. Nếu downstream Kafka chậm, outbox rows tăng; cần quan sát `outbox_age`, backlog size và disk/storage quota. Không làm API trả `202` mãi mãi đến khi PostgreSQL hết dung lượng.

### Những ranh giới commit cần test riêng

| Ranh giới | Khi quá tải | Oracle |
| --- | --- | --- |
| HTTP → DB acceptance | Quota bị vượt | 429/503 rõ và không lưu accepted giả |
| DB pending → executor | Executor đầy | Row còn PENDING, không mất |
| Worker → DB result/outbox | Constraint/transaction rollback | Result/outbox atomic |
| Outbox → Kafka | Producer buffer full/broker unavailable | Outbox retryable, không mark published giả |
| Outbox → RabbitMQ | Broker reject publish khi queue full | Publisher confirm fail; outbox chưa mark |
| Broker → consumer | Consumer prefetch/lag/DB chậm | Backlog rõ, ack/offset theo policy |

### Idempotency qua nhiều lần retry

Nếu producer gửi event thành công nhưng process chết trước khi update outbox `published_at`, message có thể được gửi lại. Consumer phải deduplicate theo `eventId`/business key và unique DB constraint. Exactly-once của một công nghệ không tự tạo ACID transaction chung cho PostgreSQL + Kafka/RabbitMQ + HTTP.

## 25. Bulkhead và rate limit: không để một tenant nuốt tất cả

Giả sử course A có 2.000 submission chấm bài, course B chỉ có 10. Một queue FIFO dùng chung không có quota có thể khiến B phải chờ sau hàng nghìn tasks A.

### Các lựa chọn công bằng

- Quota per tenant: tối đa N active + M pending.
- Weighted fair queue: ưu tiên theo class/tenant nhưng vẫn có giới hạn starvation.
- Pool/queue riêng cho loại việc quan trọng và batch việc phụ.
- Admission token theo tài nguyên (semaphore) dùng `tryAcquire` thay vì block vô hạn.
- Giảm tải theo priority khi policy cho phép; không bỏ việc đã được xác nhận durable.

### Test fairness

```text
Given:
  Tenant A đạt quota active+pending.
  Tenant B còn quota và shared capacity đã được dành theo policy.

When:
  A gửi thêm một request và B gửi một request.

Then:
  A nhận 429 (hoặc reject domain tương ứng).
  B vẫn được accept, không bị thiếu quota vì A.
  Metric/rejected-count được phân tách theo tenant class,
  không xuất raw tenant IDs làm label cardinality cao.
```

Nếu hệ thống chỉ có **shared global queue không reservation**, không thể kết luận B luôn được accept khi A đã chiếm toàn queue. Test phải phản ánh fairness/bulkhead policy được thiết kế và cấu hình thật, không tự áp đặt một guarantee không tồn tại.

### Bulkhead không phải circuit breaker

Bulkhead bảo vệ **concurrency/capacity**; circuit breaker bảo vệ tránh gọi dependency có failure rate/slow-call rate cao theo threshold. Với Resilience4j, semaphore/thread-pool bulkhead có exception đầy theo API, còn circuit breaker OPEN trả `CallNotPermittedException`; rate limiter không cấp permit có exception riêng. Hãy map metric, status và retry behavior theo từng nguyên nhân, không gom tất cả thành “queue full”.

## 26. Resilience dưới sự cố: overload, timeout và recovery

Thiết kế chỉ kiểm tra queue full rồi kết thúc sẽ bỏ qua hậu quả: yêu cầu bị reject phải được xử lý đúng, hệ thống phải hồi phục khi tải giảm.

### Trình tự test phục hồi

```text
Phase 1 — Normal:
  Queue depth=0; một request thành công.

Phase 2 — Saturate:
  Giữ active workers bằng latch; lấp bounded queue.
  Request vượt giới hạn bị reject hoặc lưu durable theo policy.

Phase 3 — Fault:
  Worker bị DB timeout / HTTP partner 503 / broker unavailable.
  Lỗi được ghi; permit/connection không leak;
  retry hữu hạn, không vòng lặp nóng.

Phase 4 — Recover:
  Release latch / restore downstream.
  Queue giảm; pending durable work được xử lý;
  request mới được accept theo capacity.

Phase 5 — Verify:
  Không side effect kép; không work bền vững bị mất;
  active/queued counters về baseline;
  retry/DLQ/final status đúng.
```

### Circuit breaker phải có half-open recovery

Với dependency ngoài, khi circuit OPEN do lỗi, request có thể fail-fast và không chiếm worker chờ timeout. Khi đi vào HALF_OPEN sau wait duration, chỉ một số calls được phép thăm dò. Test bằng fake clock/controlled responses hoặc WireMock; không đo những mốc thời gian sát từng millisecond trên CI. Đừng nhầm `CircuitBreaker OPEN` với rejection do `ThreadPoolExecutor`; cần metrics/exception riêng.

### Không tự retry tasks đã discard

`DiscardPolicy` và `DiscardOldestPolicy` có thể làm caller không biết task bị mất. Nếu ứng dụng muốn retry, phải có durable record/ack/nack để biết work cần retry; một metric `queueRejected` không thể dựng lại payload đã bị bỏ nếu không lưu nó.

## 27. Spring Batch và scheduled jobs: giới hạn concurrency theo kế hoạch

Một tác vụ nền có thể được khởi chạy bởi `@Scheduled`, `@Async` hoặc Spring Batch partitioned steps. Backpressure không chỉ áp dụng cho HTTP APIs.

### 27.1. Scheduler chạy trùng

Giả sử mỗi instance có scheduler đọc `work_requests` mỗi giây. Nếu ba instances đều scan và enqueue một danh sách `PENDING` mà không claim atomically, cùng work có thể bị enqueue nhiều lần. Dùng DB claim/lease, unique constraint và `JobRepository`/business job identity đúng lúc.

Một integration test có thể gọi **hai scheduler triggers đồng thời** qua hai Spring contexts/claimers cùng PostgreSQL Testcontainer, assert không hai workers claim cùng work item hợp lệ. Đừng chỉ test `@Scheduled` bằng việc gọi method trực tiếp và bỏ qua concurrency.

### 27.2. Spring Batch partitions

Spring Batch có mô hình partitioning/parallel steps với executor. Tăng concurrency vượt connection pool hoặc reader/writer thread-safety có thể làm job thất bại và mất thứ tự. Trong test:

- Cấu hình pool bounded và giới hạn số partition/steps active.
- Dùng dữ liệu fixture đủ để thực sự có nhiều partitions.
- Assert mỗi business key được xử lý đúng một lần ở database.
- Lỗi một partition được đưa vào `StepExecution`/`JobExecution` status đúng.
- Restart không tạo duplicate effects.

**Không phải mọi ItemReader/ItemWriter đều thread-safe.** Dùng một instance shared reader cho nhiều threads mà không có synchronization/partition isolation có thể gây skip/duplicate rows. Test qua database thật phát hiện tốt hơn mock invocation.

### 27.3. Batch queue full

Khi pool chạy partitioned steps đầy, `TaskRejectedException` có thể làm Job/Step thất bại hoặc bị framework xử lý theo cấu hình. Đừng catch exception rồi đánh dấu batch COMPLETED. Nếu source input là tệp hoặc database, restart/checkpoint phải bảo đảm phần chưa xử lý có thể được chạy lại an toàn.

## 28. Đo lường đúng: queue depth không đủ nói hệ thống khỏe

Các metric nên được theo dõi cùng nhau:

| Metric | Mục đích | Lưu ý |
| --- | --- | --- |
| Active workers / pool max | Độ bão hòa concurrency | Không đồng nghĩa CPU usage |
| Queue depth / queue capacity | Backlog trong RAM | Queue 0 vẫn có thể quá tải ở direct handoff |
| Rejection count/rate | Công việc bị từ chối | Gắn reason: quota, full pool, shutdown |
| Queue wait age (p50/p95/p99) | Thời gian ở trạng thái chờ | Quan trọng với SLA |
| Execution latency/error rate | Thời gian xử lý và lỗi business | Tách khỏi queue wait |
| Durable pending count và oldest age | Backlog PostgreSQL/broker | Nguy cơ mất SLA/retention |
| Kafka consumer lag | Vị trí group so với log | Không phải producer buffer usage |
| Rabbit ready/unacked | Hàng đợi vs in-flight deliveries | Phải đọc cùng nhau |
| DB pool active/pending | Resource contention | Liên hệ với worker concurrency |
| Retry attempts/DLQ | Khả năng phục hồi | Tránh retry storm vô hạn |
| Memory/GC/thread count | Sức khỏe process | Queue hữu hạn không chắc toàn heap hữu hạn |

Micrometer/Spring Actuator có thể thu thập một số metric executor, HTTP, Hikari và JVM; metric workload hoặc queue wait business-specific có thể cần custom instrumentation. Tránh thêm `tenantId`, `userId`, `workId` làm nhãn metric độ phân biệt không giới hạn; correlation IDs thuộc logs/traces có kiểm soát.

### Định nghĩa đơn vị đo

Một request có thể được nhận ở API, enqueue, claim, bắt đầu thực thi, gọi DB và hoàn tất. Đo riêng:

```text
receivedAt
acceptedAt
queuedAt
claimedAt
startedAt
finishedAt

queueWait   = startedAt - queuedAt
serviceTime = finishedAt - startedAt
endToEnd    = finishedAt - receivedAt
```

Không dùng latency của riêng HTTP `202` để tuyên bố grading job nhanh. Một `202` 20 ms nhưng queue wait 30 phút không đáp ứng SLA sản phẩm.

### Threshold và cảnh báo

Alert có thể dựa trên oldest pending age, rejection rate, queue saturation kéo dài, backlog growth và error budget. Capacity planning nên dùng dữ liệu production, không lấy vài fixture nhỏ trong JUnit làm benchmark tốc độ của cluster thật.

## 29. Ma trận integration test theo ranh giới

| Kịch bản | Components thật | Điều kiểm tra |
| --- | --- | --- |
| Executor bounded | Spring `ThreadPoolTaskExecutor` | 1 running + 1 queued, task ba bị reject |
| HTTP admission overload | HTTP server, admission/executor | 503/429, `Retry-After` và không fake accept |
| Quota theo tenant | HTTP/security/quota | Tenant A bị từ chối nhưng B không bị chặn trái policy |
| Reactor demand | `Flux`/`StepVerifier` | Chỉ emit khi có demand và cancel đúng |
| Reactor overflow | Sink/queue thật | Item quá capacity có error/drop theo contract |
| DB connection pool full | Spring + Hikari + PostgreSQL | Acquire timeout, rollback/cleanup |
| Durable DB acceptance | HTTP + PostgreSQL Testcontainer | `202` chỉ sau commit, PENDING không mất |
| Two-worker claim race | PostgreSQL transactions thật | `SKIP LOCKED`/lease không claim trùng |
| Process/worker restart | Durable queue + worker | Work còn và được retry idempotent |
| Kafka producer overload | KafkaTemplate + broker | Future fail/ack policy, outbox state |
| Kafka consumer pause/resume | Kafka broker + listener | Queue high watermark, pause/resume, lag |
| Rabbit queue max length | RabbitMQ container + publisher confirms | Broker reject/drop đúng config |
| Rabbit prefetch/unacked | RabbitMQ + listener | In-flight hữu hạn, ack/requeue đúng |
| Outbox retry | PostgreSQL + broker | Không mark published giả, duplicate safe |
| Circuit breaker overload | Resilience layer + HTTP stub | OPEN/HALF_OPEN và recovery |
| Shutdown | Managed executor/worker | Queued/durable work semantics và resource release |

### Test isolation

Với cùng broker/container được chia sẻ, dùng topic/group/queue namespace riêng hoặc IDs riêng và cleanup có ownership. Với executor, reset counters/latches và không share static pool giữa test classes chạy parallel nếu mỗi test đều cố fill pool. Với PostgreSQL, dùng unique `tenantId`, `submissionId`, `workId` và tránh `TRUNCATE` bảng đang được test khác sử dụng.

## 30. Những kiểu “test xanh giả” phổ biến

| Anti-pattern | Vì sao nguy hiểm? | Thay bằng |
| --- | --- | --- |
| Gửi 3 tasks thật nhanh rồi assert rejection | Task có thể hoàn thành trước task thứ ba | Latches giữ active worker |
| `Thread.sleep(2000)` rồi đếm queue | Dựa vào tốc độ CI và race | Readiness/terminal condition có timeout |
| Dùng queue unbounded để không có lỗi | Che saturation, memory vẫn tăng | Capacity và overflow policy rõ |
| `DiscardPolicy` cho nghiệp vụ critical | Task mất mà caller không biết | Reject rõ hoặc durable fallback |
| `CallerRunsPolicy` trên event-loop | Chặn thread phục vụ nhiều requests | Admission/worker riêng, kiểm tra thread |
| Catch mọi exception và trả HTTP 202 | Thành công giả | Map rejection/error thành status đúng |
| Assert `executor.execute` không ném là job thành công | Task chỉ mới được nhận | Đợi terminal job/DB status |
| HTTP 202 trước khi DB commit | Crash có thể làm mất accepted work | Durable ack sau commit |
| Test mock service và claim kiểm tra overflow | Không đi qua executor/admission thật | Bean executor/controller thực |
| Assert queue size=1 không giữ worker | Queue có thể được drain trước assert | Block worker và quan sát state |
| Tắt timeout cho test race | Suite có thể treo | Await/latch deadline |
| Coi Kafka pause là producer backpressure | Kafka log vẫn nhận record | Broker backlog/retention/lag oracle |
| Coi consumer lag là producer buffer full | Hai đại lượng khác nhau | Metrics riêng |
| Rabbit prefetch=10 rồi khẳng định queue chỉ 10 messages | Prefetch không giới hạn broker queue | Queue max-length/policy test riêng |
| Chỉ mock `KafkaTemplate.send` trả success | Không kiểm tra broker ack/buffer | Kafka Testcontainer + future |
| Chỉ assert Rabbit `convertAndSend` không lỗi | Không chứng minh routed/persisted | Publisher confirms/returns và consumer probe |
| Dùng `SELECT count` rồi `INSERT` quota không khóa | Hai requests có thể cùng vượt limit | Atomic reservation/concurrency test |
| Retry POST với key mới | Có thể tạo hai công việc | Same idempotency key + status lookup |
| Retry vô hạn khi queue full | Thundering herd, không hồi phục | Budget, backoff, jitter, DLQ |
| Cleanup chỉ khi success | Leak permits/listeners nếu error/cancel | `finally`/`doFinally`, cleanup oracle |
| Assert từ test-managed transaction | Có thể thấy row chưa commit | Đọc ngoài transaction theo ranh giới thực |
| Đặt max workers > DB pool tùy tiện | Chuyển bottleneck sang connection pool | Đo pool saturation và quota |
| Dùng timestamp nano sát làm SLA assertion | CI tải khác nhau | Test hành vi, benchmark riêng |
| Không tách accepted vs processed | API success che job tồn dài | Work state và completion metrics |

## 31. Quy trình chẩn đoán khi hàng đợi đầy

```mermaid
flowchart TD
    A["Công việc chậm / rejected / mất"] --> B{"Admission có nhận và commit?"}
    B -->|Không| C["Kiểm tra 429/503, quota,<br/>idempotency và transaction"]
    B -->|Có| D{"Work nằm ở đâu?"}
    D -->|In-memory| E["ThreadPool size/queue/rejection,<br/>shutdown, heap"]
    D -->|PostgreSQL| F["Pending/claim/lease/locks,<br/>SKIP LOCKED, DB pool"]
    D -->|Broker| G["Producer confirm/future,<br/>topic/queue, lag/prefetch"]
    E --> H{"Worker có xử lý xong?"}
    F --> H
    G --> H
    H -->|Không| I["Timeout, retries, downstream<br/>circuit/bulkhead, dead letters"]
    H -->|Có| J{"Side effect committed?"}
    J -->|Không| K["Rollback, outbox, ack/offset,<br/>idempotency/reconciliation"]
    J -->|Có| L["Kiểm tra oracle, metrics,<br/>recovery và test timing"]
```

### Triệu chứng → hướng điều tra

| Triệu chứng | Nguyên nhân có thể | Bằng chứng ưu tiên |
| --- | --- | --- |
| Task thứ ba đôi lúc được nhận | Task đầu kết thúc trước khi submit | Latch state, queue/pool config |
| Request bị 500 thay vì 503 | Rejection chưa được map | `TaskRejectedException`, controller advice |
| Request trả 202 nhưng không xử lý | In-memory work mất khi restart | Work source-of-truth DB/broker |
| Pool active thấp nhưng queue dài | Core nhỏ, queue quá rộng, downstream idle | Core/max/queue setting |
| Pool active cao, CPU thấp | Threads chờ DB/I/O/locks | Hikari pending, thread dumps |
| DB timeout hàng loạt | Worker concurrency vượt connections | Pool metrics, SQL durations |
| Kafka topic tăng lag nhưng CPU bình thường | Consumer pause/chậm hoặc partition assignment | Group offsets, listener logs |
| Rabbit queue đầy dù prefetch thấp | Producer nhanh hơn consumer | Ready/unacked, queue policy |
| Publisher không báo lỗi khi broker reject | Không bật publisher confirms/returns | Broker config và future/callback |
| Retry queue không giảm | Policy retry vô hạn/poison messages | Attempts, DLQ, next available time |
| Hai workers claim cùng row | Claim không atomic/lease fencing thiếu | SQL transaction log và version |
| Chạy riêng xanh, suite song song đỏ | Shared pool/latch/topic/group/table | Resource namespace, lifecycle |
| Hết timeout test sau shutdown | Executor không được release | Threads, unfinished tasks, `finally` |
| Worker B ghi đè worker A sau lease | Không có fencing token | Lease version, conditional update |

**Nguyên tắc:** tìm đúng nơi backlog nằm trước khi tăng pool size. Nếu broker đầy, nới queue RAM có thể không giải quyết gì; nếu DB pool nghẽn, tăng worker threads có thể khiến lỗi nặng hơn.

## 32. Thiết kế kiểm thử chạy ổn định trong CI

### 32.1. Quy trình thiết lập một test overload

1. Chọn duy nhất **một boundary** cần ép đầy (executor, producer buffer, Rabbit queue hoặc DB pool).
2. Tạo resource riêng cho test, capacity nhỏ và nhất quán.
3. Đặt readiness latch để xác nhận worker/subscriber đang hoạt động.
4. Giữ service downstream không hoàn tất bằng test-controlled signal, **không sleep**.
5. Lấp chính xác số slots theo cấu hình.
6. Gửi yêu cầu vượt capacity, đo status/exception/queue state.
7. Quan sát **không có side effect sai** của request bị từ chối.
8. Release tất cả latches trong `finally`, đợi processing/recovery có timeout.
9. Xác minh không leak resources, queue giảm, request mới được nhận.
10. Teardown broker/container/test DB theo đúng ownership.

### 32.2. Chọn fixture chặn đúng chỗ

Để kiểm tra pool saturation, test fake/controlled port chặn trong worker là hợp lý vì mục tiêu là executor + HTTP admission, không phải latency của API chấm bài thật. Để kiểm tra PostgreSQL connection pool, cần dùng **connections thật trong container** và giữ transaction/connection có kiểm soát. Để kiểm tra Kafka producer buffer, cần Kafka producer/broker thật hoặc network fault proxy đúng ranh giới; mock không kiểm tra buffer.

### 32.3. Không lạm dụng thời gian thực

`CountDownLatch.await(5, SECONDS)` không phải `Thread.sleep`: nó chờ **sự kiện cụ thể** và có giới hạn. Reactor `StepVerifier.withVirtualTime` giúp test retry/backoff trong publisher được viết để dùng virtual scheduler, nhưng không tua nhanh đồng hồ của socket, PostgreSQL hay Kafka Testcontainer.

### 32.4. Tách tải lớn ra khỏi contract test

Một bài test 1 running + 1 queued + 1 rejected đủ bắt lỗi capacity/rejection. Test throughput với 100.000 tasks, nhiều tenant và p99 dưới tải là một **load/soak benchmark** cần môi trường và ngưỡng riêng. Không dùng thời gian tuyệt đối trên runner CI dùng chung làm điều kiện pass/fail cho mọi commit.

### 32.5. Test discovery và cấu hình

```java
@Tag("integration")
@Tag("resilience")
class GradingCapacityIT {
    // ...
}
```

JUnit tags chỉ là metadata; Gradle/Maven phải discover và chạy nhóm này. Kiểm tra report có số tests executed/skipped, logs của resource test và dấu hiệu lỗi. Không để application schedulers, Kafka listeners hoặc auto-started jobs khác khởi động ngoài ý muốn trước khi fixture đã sẵn sàng.

## 33. Bài thực hành: “hệ thống bận phải từ chối minh bạch”

### Bối cảnh

Nền tảng chấm bài có API:

```http
POST /api/grading/{submissionId}
Idempotency-Key: request-123
```

Hợp đồng giả định:

- Mỗi tenant có tối đa 2 tasks active và 4 tasks pending.
- Khi vượt tenant quota, trả `429` và `Retry-After` có giới hạn.
- Khi global executor hết capacity trước khi durable accept, trả `503`.
- Nếu request đã được lưu trong bảng `work_requests`, trả `202` và `workId`; job vẫn có thể hoàn tất sau khi caller disconnect.
- Worker claim PENDING từ PostgreSQL, xử lý và ghi trạng thái cuối.
- Sau completion, outbox publisher phát `GradeCompleted` lên Kafka.
- Consumer downstream xử lý idempotently theo `eventId`.

### Yêu cầu

1. Tạo executor test `core=max=1, queue=1`; thực hiện test latch chứng minh rejection.
2. Dùng HTTP client thật tới `RANDOM_PORT` để kiểm tra `503` và response body.
3. Viết test tenant quota nhận `429` nhưng tenant khác không bị ảnh hưởng theo isolation design.
4. Thiết kế durable admission `work_requests` với unique tenant/idempotency key.
5. Dùng PostgreSQL Testcontainer và hai claimers cùng lúc để chứng minh không claim trùng.
6. Giữ worker A, để request B chờ rồi crash/restart worker, kiểm tra durable pending không mất.
7. Khi Kafka unavailable, outbox còn PENDING và publisher có retry budget.
8. Tạo subscriber chậm, kiểm tra Reactor overflow policy và cancellation cleanup.
9. Tạo RabbitMQ queue max length và kiểm tra publisher confirms lúc reject publish.
10. Thả worker, khôi phục broker, quan sát queue giảm và các workIds đi đến terminal state.

### Test case bảng Given–When–Then

| Test | Given | When | Then |
| --- | --- | --- | --- |
| `rejectsWhenFull` | 1 running, 1 queued | Submit task thứ ba | `TaskRejectedException`, task không chạy |
| `mapsRejectionTo503` | HTTP admission pool full | POST new work | 503/Retry-After, không fake accepted |
| `limitsTenantQuota` | Tenant A hết quota, B còn | Gửi A và B | A=429, B accepted theo contract |
| `keepsAcceptedWorkDurable` | DB commit thành công | Process restart | Work vẫn PENDING/RUNNING recoverable |
| `rejectsBeforeCommitOnQuota` | Quota full | POST với requestId mới | Không có accepted DB row |
| `claimersDoNotCollide` | Hai PostgreSQL transactions | Claim đồng thời | Không claim cùng row |
| `recoveryAfterQueueDrain` | Pool full rồi release | Gửi request mới | Capacity hồi phục, request xử lý |
| `retriesOutboxAfterBrokerFail` | Kafka unavailable | Publisher attempts | Outbox chưa mark published giả |
| `rabbitRejectsWhenQueueFull` | Bounded Rabbit queue | Publish vượt limit | Confirm/error theo policy |
| `cancelDoesNotDeleteDurableJob` | Client disconnect sau 202 | Worker tiếp tục | DB status cuối đúng |

### Mutation testing thủ công

Thử cố ý gây từng lỗi trong một branch:

- Thay `queueCapacity=1` bằng queue unbounded.
- Đổi `AbortPolicy` thành `DiscardPolicy`.
- Bắt `TaskRejectedException` rồi trả `202`.
- Bỏ unique constraint trên `(tenant_id, idempotency_key)`.
- Dùng `SELECT count(*)` rồi `INSERT` quota không có locking.
- Cho client retry mọi POST bằng idempotency key mới.
- Mark outbox published **trước** broker ack.
- Bỏ `finally` giải phóng permit/worker latch.
- Tăng concurrency vượt xa Hikari pool không có bulkhead.

Với mỗi mutation, ít nhất một test phải **đỏ ở đúng bất biến bị phá**. Khôi phục code sau thí nghiệm, không giữ mutation lỗi trong nhánh chính.

## 34. Câu hỏi tự đánh giá

1. Backpressure theo `request(n)` khác HTTP 503 thế nào?
2. Vì sao queue unbounded không tăng throughput bền vững?
3. Thứ tự ưu tiên core threads, queue và max threads của `ThreadPoolExecutor` là gì?
4. Với `core=max=1, queueCapacity=1`, vì sao phải dùng latch để test rejection?
5. `AbortPolicy` khác `CallerRunsPolicy` ra sao khi caller là HTTP request thread?
6. `DiscardPolicy` nguy hiểm thế nào với công việc cần bảo đảm không mất?
7. Khi nào nên trả HTTP 429, khi nào 503?
8. `Retry-After` có bảo đảm lần retry tiếp theo sẽ thành công không?
9. Vì sao không thể dùng `202` in-memory làm lời hứa durable sau JVM restart?
10. `@Async` submission failure khác execution failure qua `CompletableFuture` ở điểm nào?
11. Vì sao gọi `this.methodAnnotatedAsync()` có thể không async?
12. `Flux.limitRate` khác bộ giới hạn requests/giây ra sao?
13. Khi `Sinks.tryEmitNext` báo FAIL_OVERFLOW, producer phải làm gì?
14. Vì sao SSE `Flux` không tự đảm bảo browser có end-to-end backpressure?
15. Kafka producer buffer full khác consumer lag thế nào?
16. Kafka consumer `pause` có buộc publisher ngừng gửi không?
17. RabbitMQ prefetch có giới hạn tổng số messages trong queue không?
18. Queue RabbitMQ đầy với `reject-publish` kiểm tra bằng tín hiệu gì?
19. Khi pool worker lớn hơn Hikari pool, bottleneck nào xuất hiện?
20. `FOR UPDATE SKIP LOCKED` giúp gì và không giúp gì?
21. Tại sao durable worker cần lease và fencing token?
22. Vì sao API quota check `count` rồi `insert` có thể vượt quota khi concurrent?
23. Client cancel sau 202 có tự hủy work đã commit không?
24. Outbox giúp giải quyết rủi ro nào khi Kafka quá tải?
25. Oracle nào chứng minh hết quá tải hệ thống thực sự phục hồi?

## 35. Checklist review trước khi đưa integration test quá tải vào CI

- [ ] Có định nghĩa rõ “accepted”, “queued”, “running”, “rejected”, “processed”, “durable”.
- [ ] Pool thread và queue capacity được cấu hình hữu hạn, giá trị test ổn định.
- [ ] Rejection policy phù hợp nghiệp vụ, không discard âm thầm critical work.
- [ ] Test dùng latches/readiness, không dùng `Thread.sleep` để tạo saturation.
- [ ] Có test `core=max=1, queue=1` với task thứ ba chắc chắn bị reject.
- [ ] Rejected task không được thực thi hoặc tạo business side effect.
- [ ] `TaskRejectedException`/domain errors được map đúng HTTP `429`/`503`.
- [ ] `Retry-After`/error body được kiểm tra nếu nằm trong contract.
- [ ] HTTP `202` chỉ xuất hiện sau mức acceptance được hứa; durable acceptance có commit oracle.
- [ ] Idempotency key/unique constraint bảo vệ retry và concurrent duplicate requests.
- [ ] Tenant quotas và bulkheads không cho một nhóm chiếm hết tài nguyên trái policy.
- [ ] Đã phân biệt `@Async` submission error và future execution failure.
- [ ] Reactor subscriber request, buffer overflow và cancellation được kiểm tra ở đúng boundary.
- [ ] Hot sink/`tryEmitNext` failures không bị bỏ qua.
- [ ] Slow SSE/WebSocket client có buffer/replay/drop policy theo data contract.
- [ ] Kafka producer send future và broker ack được xác minh khi nằm trong scope.
- [ ] Consumer pause/resume, poll settings và offset commit được kiểm tra theo policy.
- [ ] RabbitMQ queue max-length, overflow và publisher confirms được kiểm tra riêng với prefetch.
- [ ] Hikari/DB connection pool không bị dùng hết bởi worker không giới hạn.
- [ ] PostgreSQL Testcontainers dùng schema/transaction/unique constraints thật.
- [ ] `SKIP LOCKED` claims, lease expiration và fencing có test concurrent nếu nghiệp vụ cần.
- [ ] Outbox giữ dữ liệu pending khi broker unavailable, không mark published giả.
- [ ] Rejection/retry/timeout có budget hữu hạn và không tạo retry storm.
- [ ] Recovery được test: queue giảm, pending jobs hoàn thành, capacity trở lại.
- [ ] Cleanup xảy ra cả khi test fail/cancel; pool/latches/subscriptions không leak.
- [ ] Fixture IDs/topic/group/queue/database namespace độc lập khi chạy song song.
- [ ] Spring TestContext cache và Testcontainers lifecycle được quản lý phù hợp.
- [ ] Metrics đo rejection reason, queue wait, pending age, active workers và DB/broker lag.
- [ ] CI thực sự discover/chạy suite, có test count, diagnostics và logs đã mask secrets.

## 36. Tổng kết

**Backpressure và hành vi từ chối công việc không chỉ là chọn kích thước queue.** Chúng là một phần của hợp đồng hệ thống: khi tài nguyên bão hòa, ai được chấp nhận, ai phải chờ, ai bị từ chối, lỗi được công bố ra sao và những yêu cầu đã được xác nhận sẽ được giữ lại như thế nào?

Với `ThreadPoolTaskExecutor`, dùng capacity hữu hạn và kiểm thử rejection bằng latch xác định; với HTTP, phân biệt `429`, `503` và `202` đã commit; với Reactor, kiểm tra demand, bounded buffer, overflow và cancel. Với Kafka/RabbitMQ, tách producer buffer, broker backlog, prefetch, consumer lag và ack; với PostgreSQL, kiểm tra connection pool, quota, atomic claim/lease và idempotency. Đừng mặc định một lớp backpressure bảo vệ mọi thành phần ở phía sau.

Cuối cùng, một bài test tốt phải **chứng minh hệ thống hồi phục sau quá tải**, không chỉ chứng minh có lỗi lúc queue đầy. Khi kết hợp JUnit, Spring TestContext, Testcontainers, đồng bộ có deadline, oracle độc lập ở HTTP/DB/broker và quản lý tài nguyên theo đúng vòng đời, bộ kiểm thử tích hợp sẽ phát hiện mất việc, retry storm, rò tài nguyên và thành công giả một cách đáng tin cậy trong CI.
