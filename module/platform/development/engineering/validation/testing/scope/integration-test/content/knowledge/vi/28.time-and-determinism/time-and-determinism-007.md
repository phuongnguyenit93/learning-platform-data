# Tránh assert thời lượng quá chặt gây thất bại do nhiễu

## Mục tiêu học tập

Một integration test gọi API tạo báo cáo, sau đó đo từ lúc gửi request đến lúc trạng thái job chuyển sang `SUCCEEDED`. Trên máy lập trình, job thường hoàn tất trong 180–250 ms; tác giả viết `assertThat(elapsed).isLessThan(300)`. Khi chạy CI, cùng một nghiệp vụ vẫn đúng nhưng đôi lúc mất 340 ms vì JVM warm-up, container vừa khởi động, PostgreSQL đang checkpoint, executor bị chia sẻ CPU hoặc network stack có jitter. Test đỏ dù không có hồi quy chức năng. Ngược lại, nếu chỉ kiểm “không quá 60 giây” thì một thay đổi làm job chậm lên 20 giây có thể bị bỏ qua.

Bài này hướng dẫn **tránh assert thời lượng quá chặt gây thất bại do nhiễu**, nhưng không đánh đổi thành việc bỏ qua lỗi timeout thực sự. Nội dung thuộc chương **Thời gian và tính xác định** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**: thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit 5, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI. Không có yêu cầu SPECIAL_NOTE bổ sung.

Sau bài này, bạn có thể:

1. Phân biệt **giá trị thời gian là quy tắc nghiệp vụ**, **thời gian chờ một trạng thái hoàn tất** và **thời gian chạy để đánh giá hiệu năng/SLO**.
2. Hiểu nhiễu của hệ điều hành, JVM, thread pool, GC, database, network và Testcontainers; không xem một số đo duy nhất là hợp đồng hiệu năng.
3. Thay `Thread.sleep`/assert thời lượng chính xác bằng **event-based synchronization**, **bounded polling** và kiểm bất biến của trạng thái.
4. Chọn `Clock` cho business time, `System.nanoTime()` cho elapsed time, và virtual time cho những logic thực sự kiểm soát được scheduler.
5. Đặt deadline theo rủi ro và nguồn nhiễu, tránh `assertTimeoutPreemptively` làm rối Spring transaction/ThreadLocal.
6. Kiểm các ca HTTP timeout, retry/backoff, scheduled task, Kafka consumer và database timestamp mà không cần chờ thời gian thực dài.
7. Tách regression test chức năng khỏi performance test với percentile, tải thực và môi trường đo được kiểm soát.
8. Thiết kế fixture, teardown và CI diagnostics đủ tốt để không “chữa flaky test” bằng cách tăng timeout tùy tiện.

## 1. Ba câu hỏi khác nhau thường bị trộn vào một assert

| Câu hỏi | Mục tiêu | Bằng chứng phù hợp |
| --- | --- | --- |
| **Nghiệp vụ có đúng không?** | Job hoàn tất, đơn hàng đúng trạng thái, event được xử lý | Assert trạng thái, DB row, payload, side effect |
| **Hệ thống có dừng chờ sau deadline không?** | Không treo vô hạn, timeout/fallback/recovery hoạt động | Deadline hữu hạn, lỗi phân loại đúng, resource release |
| **Hệ thống có đạt mục tiêu hiệu năng không?** | Latency/throughput ở tải xác định | Benchmark/load test, percentiles, warm-up, baseline, môi trường ổn định |

Ví dụ API trả `202 Accepted`, worker bất đồng bộ lưu tệp:

~~~java
// Anti-pattern: kết quả đúng nhưng ngưỡng đặt bằng
// thời gian quan sát ngẫu nhiên trên laptop.
long start = System.nanoTime();
requestReport();
awaitReportStatus("SUCCEEDED");
long millis = TimeUnit.NANOSECONDS.toMillis(
    System.nanoTime() - start);

assertThat(millis).isLessThan(300);
~~~

Nếu yêu cầu nghiệp vụ thực là “trả `202` ngay và cuối cùng xử lý thành công”, assertion quan trọng là HTTP status, metadata/outbox và trạng thái terminal. Nếu yêu cầu vận hành thực là “99% job hoàn tất trong 2 giây ở tải 100 RPS”, một integration test một request trong CI **không thể** chứng minh tiêu chí percentile đó.

**Nguyên tắc:** Viết assertion về điều hệ thống **cam kết**, không về thời gian mà người viết tình cờ nhìn thấy ở một lần chạy.

## 2. Vì sao thời lượng chạy tích hợp bị nhiễu?

Một test Java chạy qua API, Spring, JDBC, PostgreSQL Testcontainers và Kafka/WireMock nhận nhiều nguồn dao động:

| Nguồn nhiễu | Triệu chứng | Cách kiểm soát thực tế |
| --- | --- | --- |
| JVM class loading/JIT | Request đầu chậm hơn | Warm-up trước khi đo hiệu năng |
| GC | Pause thỉnh thoảng vượt ngưỡng | Đủ heap, xem GC logs khi phân tích |
| CPU contention trong CI | Scheduling delay | Tránh ms-level latency contract trên shared runners |
| Docker/container startup | Lần đầu rất chậm | Tách readiness/startup khỏi operation timing |
| PostgreSQL checkpoint/vacuum/lock | Query thỉnh thoảng chậm | Kiểm lock/query và cô lập DB fixture |
| Connection pool cold start | Lần đầu mượn connection lâu | Warm-up, quan sát Hikari pool |
| DNS/TLS/HTTP keep-alive | Thời gian handshake biến thiên | Phân biệt cold/warm requests |
| Broker polling/rebalance | Event nhận sau nhiều ticks | Poll theo event ID/offset với deadline |
| Executor/scheduler queue | Task phải chờ worker | Dùng completion signal, đo queue nếu cần |
| Test parallelism | Fixture hoặc thread contention | Per-test namespace, hạn chế parallel resource tests |
| Máy ảo/quota | Clock chạy đúng nhưng work trì hoãn | Không đặt ngưỡng theo laptop |
| OS timer granularity | Timer không thức chính xác tại một tick | Không assert “đúng 100 ms” |
| Framework retries | Độ trễ cộng dồn backoff | Kiểm attempt count + cấu hình retry |
| Log/coverage/profiling | Test dưới coverage chậm hơn | Tách timing performance khỏi coverage run |

Test có thể bị nhiễu ngay cả trên cùng commit/code. Vì vậy cần ghi lại **môi trường và phase** của phép đo, không chỉ tăng timeout cho đến khi CI xanh.

### Timeline minh họa

~~~mermaid
sequenceDiagram
    participant T as JUnit
    participant API as Spring API
    participant D as PostgreSQL
    participant Q as Executor
    participant C as CI scheduler
    T->>API: POST /reports
    API->>D: Commit READY job
    D-->>API: Committed
    API-->>T: 202 + jobId
    C-->>Q: CPU available / scheduling jitter
    Q->>D: Claim + process job
    D-->>Q: SUCCEEDED
    T->>D: Poll status with deadline
    D-->>T: SUCCEEDED
~~~

Từ `POST` đến `SUCCEEDED` bao gồm thời gian xếp lịch của worker **không được điều khiển bởi test**. Một assert tổng duration ± vài ms không kiểm được tính đúng của service.

## 3. Định nghĩa rõ “đo thời gian” đang đo cái gì

Có ba loại thời gian:

- **Wall-clock time**: mốc lịch/thời gian thật, dùng cho `created_at`, hạn thanh toán, UTC và timezone. Dùng `Instant`/`Clock`.
- **Elapsed (monotonic) time**: khoảng thời gian đã trôi qua trong cùng process, dùng để đo test latency/deadline. Java `System.nanoTime()` phù hợp; không dùng `Instant.now()` trừ hai mốc để benchmark khi clock có thể nhảy.
- **Virtual/business time**: đồng hồ do test/ứng dụng kiểm soát để kiểm TTL, retry due, expiration; có thể advance mà không chờ thật. Không mặc định điều khiển được JDBC, Kafka, OS scheduler hay HTTP network.

~~~mermaid
flowchart LR
    W["Instant / Clock UTC"] --> B["Business rules: due date, expiry"]
    M["System.nanoTime"] --> E["Elapsed latency / deadline in JVM"]
    V["Mutable Clock / virtual scheduler"] --> L["Deterministic retry, TTL, timer logic"]
    N["Real network + PostgreSQL + Kafka"] --> I["Use bounded real-time observation"]
~~~

### Đo elapsed time bằng monotonic clock

~~~java
long startedNanos = System.nanoTime();

runOperation();

long elapsedNanos = System.nanoTime() - startedNanos;
Duration elapsed = Duration.ofNanos(elapsedNanos);

// Chỉ ghi diagnostic ở functional test;
// không biến median đo trên laptop thành contract.
log.debug("operation_elapsed_ms={}", elapsed.toMillis());
~~~

`System.nanoTime()` có điểm gốc tùy ý, không dùng làm timestamp hay lưu vào DB; phép **hiệu hai giá trị** của cùng monotonic time source mới có ý nghĩa. Đặt code đo đúng điểm bắt đầu/kết thúc cần quan sát; không tính container startup khi chỉ muốn đo query.

### Dùng Clock thay gọi now rải rác

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

final class ExpiryPolicy {
    private final Clock clock;

    ExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }

    Instant nextRetryAfter(Duration backoff) {
        return clock.instant().plus(backoff);
    }
}
~~~

Với `Clock.fixed(...)`, kiểm ranh giới expiration trở thành so sánh logic, không cần `Thread.sleep(1000)`. Nhưng nếu SQL dùng `CURRENT_TIMESTAMP` của PostgreSQL, advance Clock trong Java **không** làm DB clock chạy theo.

## 4. Những anti-pattern phổ biến

| Anti-pattern | Vì sao không đáng tin | Thay bằng |
| --- | --- | --- |
| `assert elapsed == 200 ms` | Scheduler/timer không chính xác tuyệt đối | Assert business invariant hoặc deadline |
| `assert elapsed < 250 ms` từ laptop | CI chia sẻ CPU | Bound dựa contract hoặc performance suite |
| `Thread.sleep(100)` rồi kiểm DB | Worker có thể chạy sau 100 ms | Awaitility + trạng thái có correlation ID |
| `Thread.sleep(2000)` để “đảm bảo event tới” | Ngủ thừa và vẫn flaky dưới tải | Poll Kafka/test observer có deadline |
| `assert message arrives between 90–110 ms` | Poll/broker scheduling nhiễu | Retry configuration/attempt order và eventual delivery |
| Dùng `Instant.now()` đo elapsed | Wall clock có thể điều chỉnh | `System.nanoTime()` |
| Assert timestamp đúng từng nanosecond | Driver/DB precision khác nhau | Normalize precision/timezone theo contract |
| `assertTimeoutPreemptively` trên test transaction | Chạy code trong thread khác | `assertTimeout`/bounded async deadline và cleanup |
| Retry test bằng thời gian thật 5 phút | CI chậm; không tất định | Inject Clock/Sleeper hoặc virtual scheduler |
| Tăng timeout từ 1 đến 120 giây vô lý | Che hồi quy, làm suite chậm | Phân tích nguồn wait, budget có lý do |
| Không có timeout để khỏi flaky | Test có thể treo vô hạn | Deadline hữu hạn + diagnostics |
| Test cleanup trước worker kết thúc | Late write làm nhiễm test sau | Await quiescence, rồi cleanup |
| Tắt mọi retry/scheduler trong test | Bỏ mất behavior thực cần kiểm | Test business path + wiring test riêng |

### Ví dụ sai: sleep không tạo quan hệ happens-before đủ mạnh

~~~java
startAsyncJob();
Thread.sleep(100);
assertThat(repository.status(jobId))
    .isEqualTo("SUCCEEDED");
~~~

Một sleep không nói worker có đã được submit, chạy, commit, hay đọc chính xác fixture chưa. Ngay cả khi sleep 10 giây, job có thể bị lock/pool exhausted, test sẽ chờ vô ích.

## 5. Biến “thời gian kỳ vọng” thành một hợp đồng kiểm thử

Trước khi viết assert, ghi rõ:

1. **Điều kiện kích hoạt:** sau khi API trả `202`, sau DB commit, sau event ACK hay sau scheduler tick?
2. **Điều kiện thành công:** row `SUCCEEDED`, message consumed, object upload xong hay response body đủ bytes?
3. **Deadline thuộc ai:** client/partner timeout, workflow SLO hay test harness watchdog?
4. **Mốc đo:** HTTP response time, time-to-terminal, retry due time hay producer-to-consumer lag?
5. **Nhiễu được phép:** executor scheduling, DB, network; có máy đo chuyên dụng không?
6. **Lỗi cần phát hiện:** outcome sai, không hết timeout, duplicate effect, deadline quá mức, hang sau cancellation?
7. **Cleanup:** nếu deadline hết nhưng worker vẫn chạy, ai dừng/await/reconcile và dọn fixture?

### Một công thức hữu ích

- **Functional integration:** `eventually(condition, atMost = finite budget)` và assert outcome cụ thể.
- **Timeout behavior:** tiêm fault có duration vượt configured deadline, assert lỗi deadline **và bounded return**, kiểm recovery.
- **Performance/SLO:** thu nhiều samples dưới controlled load, percentiles và regression threshold có thống kê; không dựa một test duy nhất.

Đừng dùng một “buffer 20%” chung cho mọi timeout. Budget nên dựa vào timeout cấu hình và môi trường test thực, có chỗ dự phòng cho jitter nhưng **không** làm vô hiệu mục tiêu liveness.

## 6. Chờ một điều kiện có ý nghĩa bằng Awaitility

Ví dụ service tạo job ở PostgreSQL sau API `202`. Test cần chờ job terminal, không đo exact elapsed:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;

@Test
void reportEventuallyCompletes() {
    UUID jobId = submitReportAndReadJobId();

    await()
        .atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            var row = jobs.findById(jobId).orElseThrow();
            assertThat(row.status()).isEqualTo("SUCCEEDED");
            assertThat(row.outputKey()).isNotBlank();
        });

    assertThat(storage.read(jobs.outputKey(jobId)))
        .isNotEmpty();
}
~~~

`submitReportAndReadJobId`, `jobs`, `storage` là application/test fixture APIs. Đây là một pattern, chưa phải class hoàn chỉnh. Thực tế nên assert byte/checksum nếu file export là output business, không chỉ “không rỗng”.

**Những gì test này chứng minh:** job cụ thể đã đi tới trạng thái terminal trong deadline và output được lưu. Nó **không chứng minh** job luôn mất dưới 200 ms, cũng không chứng minh phân phối P99 nếu chỉ một lần chạy.

### Poll interval không phải SLA

`pollInterval(100 ms)` là nhịp quan sát của test, không phải cấu hình scheduler production hoặc một upper bound cho event delivery. Khi condition trở thành true ngay sau một lần poll, lần poll tiếp có thể đến trễ do CI. Không assert “thấy trạng thái đúng sau chính xác 100 ms”.

### Chờ trạng thái đúng, không chờ một giá trị time-based vô nghĩa

~~~java
// Nên:
await().atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(jobs.status(jobId))
            .isIn("SUCCEEDED", "FAILED"));

// Nhưng sau đó PHẢI kiểm outcome chính xác:
assertThat(jobs.status(jobId)).isEqualTo("SUCCEEDED");
~~~

Nếu job chuyển nhanh sang FAILED, lần chờ terminal sẽ kết thúc rồi assertion cuối phát hiện lỗi; có thể gộp bằng `untilAsserted(status == SUCCEEDED)` để failure diagnostics trực tiếp. Đừng coi “terminal bất kỳ” là thành công.

## 7. Chờ bằng sự kiện cụ thể thay vì poll nếu có thể

Khi test có quyền kiểm soát điểm đồng bộ, một `CountDownLatch`/`CompletableFuture` có thể tạo tín hiệu rõ “worker đã tới checkpoint”:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

final class WorkerCheckpoint {
    private final CountDownLatch committed =
        new CountDownLatch(1);

    void markCommitted() {
        committed.countDown();
    }

    boolean awaitCommitted() throws InterruptedException {
        return committed.await(10, TimeUnit.SECONDS);
    }
}
~~~

Test:

~~~java
WorkerCheckpoint checkpoint =
    checkpoints.installFor(jobId);

try {
    triggerDispatcherFor(jobId);

    assertThat(checkpoint.awaitCommitted()).isTrue();
    assertThat(jobs.status(jobId)).isEqualTo("SUCCEEDED");

} finally {
    checkpoints.remove(jobId);
}
~~~

**Quan trọng:** Chỉ gọi `markCommitted()` **sau khi transaction commit thực** nếu test muốn chứng minh DB visibility. Nếu callback chạy trong `@Transactional` trước commit, latch báo xong trong khi test thread vẫn đọc trạng thái cũ. Một cách là dùng Spring transaction synchronization `afterCommit`/outbox ACK, hoặc chờ bằng truy vấn PostgreSQL từ transaction khác sau khi callback.

### Latch không phải API timeout của production

Giới hạn 10 giây của test ngăn suite treo; nó không thay thế configured timeout của HTTP client hay job retry. Latch được tạo theo **job ID/test case**, không dùng singleton dùng chung khi test parallel.

## 8. Không dùng Thread.sleep để “đồng bộ” thread

Thread.sleep chỉ làm thread hiện tại không chạy trong một khoảng tối thiểu gần đúng; nó **không** bảo đảm:

- Worker đã bắt đầu.
- Database đã commit.
- Kafka consumer đã xử lý.
- HTTP server đã nhận request.
- Scheduler đã chạy tick.
- Mọi task trong executor đã thoát.
- Khi sleep hoàn tất, một background worker không còn khả năng ghi dữ liệu.

Thay bằng công cụ phù hợp:

| Điều đang đợi | Đồng bộ tốt hơn |
| --- | --- |
| HTTP server ready | Readiness probe/health check của Testcontainers/server |
| Worker bắt đầu | `CountDownLatch` tại điểm start |
| Job DB terminal | Awaitility polling committed rows |
| Kafka event được consume | Test consumer/listener probe theo correlation ID |
| Lock đã được lấy | Barrier sau SQL `SELECT FOR UPDATE` |
| HTTP request đến mock server | WireMock verify request journal / latch in handler |
| Scheduled tick đã chạy | Counter/event của dispatcher, bounded await |
| Test-owned executor kết thúc | `shutdown + awaitTermination` |
| Remote side effect kết thúc | Provider response/reconciliation có operation ID |
| Không còn queued work | Submission/completion probe và scheduler disabled |

Một số trường hợp cần chờ thời gian thực khi kiểm **chính việc delay** (connect timeout, retry timer wiring). Hãy giữ các ca đó riêng, dùng deadline và điều kiện quan sát rõ; không biến chúng thành cơ chế đồng bộ mặc định.

## 9. Positive và negative assertions về thời gian

**Positive event:** “Event cuối cùng xảy ra” — kiểm bằng event/poll đến deadline hữu hạn.  
**Negative event:** “Event không được xảy ra trước hạn X” — cần phân biệt bất biến logic và sự vắng mặt tạm thời.

Ví dụ:

~~~java
// Positive: cuối cùng job thành công.
await().atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(jobStatus(id)).isEqualTo("SUCCEEDED"));
~~~

~~~java
// Không nên: kiểm "chưa có event" sau đúng 50 ms.
// Scheduler có thể chưa tick nên điều này vô nghĩa.
Thread.sleep(50);
assertThat(eventCount(id)).isZero();
~~~

Nếu nghiệp vụ nói “không xử lý trước `nextRunAt`”, giải pháp mạnh hơn là:

1. Inject Clock cố định trước `nextRunAt`.
2. Gọi dispatcher `runDueOnce()` ngay ở thời điểm logic đó.
3. Assert không claim và không có event.
4. Advance Clock đúng đến boundary, gọi lại dispatcher, assert claim/event.
5. Nếu hệ thống dùng scheduler thật, có một integration test riêng kiểm wiring/delay với deadline chấp nhận jitter.

Điều này kiểm **quy tắc eligibility**, không chỉ chứng minh worker tình cờ chưa được CPU.

## 10. JUnit assertTimeout khác assertTimeoutPreemptively

JUnit 5 có hai cơ chế quan trọng:

~~~java
import static org.junit.jupiter.api.Assertions.assertTimeout;
import static org.junit.jupiter.api.Assertions.assertTimeoutPreemptively;

assertTimeout(
    Duration.ofSeconds(5),
    () -> synchronousOperation());

assertTimeoutPreemptively(
    Duration.ofSeconds(5),
    () -> synchronousOperation());
~~~

| API | Cơ chế | Rủi ro và ý nghĩa |
| --- | --- | --- |
| `assertTimeout` | Chạy executable **trong thread hiện tại**, đo sau khi trả | Giữ ThreadLocal/Spring transaction context; **không chặn** operation treo vô hạn |
| `assertTimeoutPreemptively` | Chạy executable ở thread **khác** và dừng chờ khi timeout | Có thể phá thread-bound transaction/security context; task có thể tiếp tục |
| Awaitility `atMost` | Poll điều kiện đến deadline hữu hạn | Không chủ động hủy worker bên dưới |
| `Future.get(timeout)` | Chặn caller tối đa deadline | Không tự cancel task đã submit |
| `@Timeout` | JUnit kiểm timeout test lifecycle theo cấu hình | Cần hiểu mode/threading và cleanup thực tế |
| HTTP/JDBC timeout | Do client/driver/server thực thi | Cần đặt riêng cho từng layer |

### Vì sao preemptive timeout đặc biệt nguy hiểm với Spring TestContext?

Spring test-managed `@Transactional` gắn state/rollback với thread test. Nếu `assertTimeoutPreemptively` chạy service code trong thread khác, code đó có thể **không tham gia transaction test** và commit dữ liệu thật dù test có rollback annotation:

~~~java
// Anti-pattern trong transactional integration test:
@Transactional
@Test
void dangerousPreemptiveTimeout() {
    assertTimeoutPreemptively(
        Duration.ofSeconds(1),
        () -> repository.save(new Entity(...)));
    // Save chạy ở thread khác, có thể không
    // tham gia rollback của test thread.
}
~~~

Kết quả là dữ liệu có thể lưu lại, gây nhiễm test kế tiếp. Dùng test không có outer transaction và các deadline ở service/HTTP/driver khi kiểm commit boundary; dùng `assertTimeout` chỉ khi operation chắc chắn không block vô hạn (hoặc đã có timeout bên trong).

**Bắt buộc:** Nếu test cần chạy bất đồng bộ rồi timeout, phải có logic shutdown/cancel/await theo đúng owner; không coi timeout assertion là worker đã ngừng hay external resource đã rollback.

## 11. Nên assert deadline như thế nào?

Giả sử client HTTP có read timeout 800 ms. Trên CI không nên:

~~~java
assertThat(elapsed.toMillis())
    .isBetween(790L, 810L);
~~~

JVM scheduling, socket timers và error handling có thể khiến kết quả 840–1050 ms dù timeout logic vẫn đúng. Cũng không nên chỉ assert “dưới 60 giây” khi user request deadline là 1 giây.

Tách hai lớp hợp đồng:

1. **Client error semantics:** request gặp đúng timeout type, fallback/retry đúng, side effect không duplicate.
2. **End-to-end boundedness:** request/worker kết thúc trong một **test watchdog** có cơ sở, ví dụ vài giây để bao gồm jitter cộng cleanup, nhưng không lớn đến mức che hang.

Với hard business deadline thực sự quan trọng, viết test có **kiểm soát clock/fault** để chứng minh timeout xảy ra khi thời gian hợp lệ hết, rồi làm performance/reliability gate riêng trong môi trường đáng tin cậy để đo latency thực.

### Một quy tắc chọn ngưỡng

`testDeadline = configured component budgets + bounded scheduling slack + expected cleanup allowance`.

Đây là một **phương pháp lập luận**, không phải công thức cộng cơ học cho mọi workflow: timeouts có thể diễn ra song song, retry attempts có backoff, some deadlines áp dụng toàn operation. Tính critical path thật của flow trước khi chọn ngưỡng.
## 12. Test HTTP timeout bằng fault có kiểm soát

Giả sử Partner API có thể chậm hoặc không trả response. Một integration test cần kiểm:

- Request đã thật sự đi đến mock partner, trừ trường hợp circuit breaker chủ động chặn.
- Client áp dụng configured connect/read/overall timeout phù hợp.
- Ứng dụng trả lỗi nghiệp vụ đã chuẩn hóa hoặc retry/fallback đúng policy.
- HTTP response body/connection được release.
- Một request thành công sau lỗi vẫn hoạt động.
- Không có side effect từ attempt quá hạn tiếp tục ghi sau khi test cleanup.

### Ví dụ dùng WireMock với fixed delay

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;

@Test
void slowPartnerIsBoundedAndAHealthyCallStillWorks() {
    partner.stubFor(get(urlEqualTo("/partners/slow"))
        .willReturn(aResponse()
            .withFixedDelay(2000)
            .withStatus(200)
            .withBody("{\"status\":\"OK\"}")));

    // restClient/adapter đã được cấu hình request timeout
    // ngắn hơn 2000ms theo production/test profile.
    var result = service.checkPartner("slow");

    assertThat(result.kind())
        .isEqualTo(PartnerCheckKind.UNAVAILABLE);

    partner.verify(
        getRequestedFor(urlEqualTo("/partners/slow")));

    await().atMost(Duration.ofSeconds(5))
        .untilAsserted(() ->
            assertThat(httpPoolLeasedConnections())
                .isZero());

    partner.stubFor(get(urlEqualTo("/partners/healthy"))
        .willReturn(okJson("{\"status\":\"OK\"}")));

    assertThat(service.checkPartner("healthy").kind())
        .isEqualTo(PartnerCheckKind.OK);
}
~~~

`partner`, `service`, `PartnerCheckKind` và `httpPoolLeasedConnections()` là fixture/adapter APIs cần triển khai. Nếu client dùng keep-alive, **idle socket vẫn mở là bình thường**: test đo *leased* connections, không đòi tổng socket bằng 0. Nếu service có retry policy, `verify` số attempts phải phù hợp policy thay vì giả định một request.

**Cách đặt deadline:** delay giả lập 2 giây là để lỗi timeout chắc chắn xảy ra khi component timeout thấp hơn; test poll pool tối đa 5 giây là watchdog, không phải yêu cầu latency production là 5 giây. Không assert “request trả trong 790–810 ms” nếu client timeout là 800 ms.

### Hai test có trách nhiệm khác nhau

| Test | Điều kiện | Assertion |
| --- | --- | --- |
| Timeout contract | Partner cố tình trễ hơn configured timeout | Error classification, no hang, recovery, cleanup |
| Performance benchmark | Partner bình thường dưới tải định nghĩa | Percentile latency, throughput, resource budget |

Nếu muốn bảo đảm **hard upper bound end-to-end** 1 giây cho một user-facing API, không chỉ chỉnh test thành 5 giây. Hãy dùng môi trường kiểm thử latency chuyên biệt và phân tích critical path; giữ integration test chức năng tập trung vào behavior và liveness.

## 13. Retry và exponential backoff: kiểm quy tắc, không kiểm OS sleep

Một retry policy có thể cấu hình:

- Attempt 1 ngay khi nhận request.
- Attempt 2 sau backoff danh nghĩa 200 ms.
- Attempt 3 sau backoff danh nghĩa 400 ms.
- Có jitter để nhiều client không retry cùng thời điểm.
- Tổng operation deadline 3 giây.
- Chỉ retry các lỗi transient có thể replay an toàn.

**Sai lầm:** test đo khoảng giữa hai HTTP requests và assert chính xác 200/400 ms. Request có thể đến server muộn vì thread scheduling, HTTP client queue và network. Ngay cả khi backoff function đúng, observed gap không nhất thiết bằng cấu hình.

### Tách backoff computation khỏi scheduler thực

~~~java
import java.time.Duration;

final class RetryBackoffPolicy {
    Duration nominalDelay(int retryIndex) {
        if (retryIndex < 1) {
            throw new IllegalArgumentException(
                "retryIndex starts at 1");
        }
        long baseMillis = 200L;
        long exponent = 1L << Math.min(retryIndex - 1, 10);
        return Duration.ofMillis(
            Math.min(baseMillis * exponent, 5000L));
    }
}
~~~

Đây là policy tính delay **thuần**. Kiểm đúng ngay lập tức:

~~~java
@Test
void backoffValuesAreDeterministic() {
    var policy = new RetryBackoffPolicy();

    assertThat(policy.nominalDelay(1))
        .isEqualTo(Duration.ofMillis(200));
    assertThat(policy.nominalDelay(2))
        .isEqualTo(Duration.ofMillis(400));
    assertThat(policy.nominalDelay(3))
        .isEqualTo(Duration.ofMillis(800));
}
~~~

Test trên là **unit test** cho phép tính, nên hoàn toàn hợp lý assert chính xác. Sai lầm chỉ xảy ra khi lấy thời gian thực tế của scheduling/network làm đại diện cho **giá trị logic** của backoff.

### Backoff có jitter

Nếu thêm jitter:

- Tiêm random source có seed xác định khi test function.
- Hoặc assert delay nằm trong **miền policy quy định** và attempt count đúng.
- Không assert một lần quay random phải tạo chính xác 237 ms khi đó không phải quy tắc công bố.
- Khi dùng một seed cố định, test vẫn cần cases biên của jitter và số lần retry.
- Với production retries, cần tránh retry storm, thêm overall deadline và idempotency.

### Integration test nên assert gì?

Tại mức integration: WireMock/HTTP fake trả `503` hai lần rồi `200`, kiểm service có đúng 3 attempts (theo policy), payload/idempotency key không đổi, cuối cùng thành công và response body của attempts lỗi được đóng. Nếu scheduler và retry chính là đối tượng cần test, dùng **injectable sleeper/scheduler** để advance virtual time cho retry logic, rồi có một wiring test với timer thực và deadline thoáng đủ.

## 14. Clock có thể thay đổi cho business time

`Clock.fixed` đủ cho một mốc bất biến; nhiều bài cần mô phỏng “trước hạn” và “đến hạn” bằng cùng injected clock. Một `MutableClock` thread-safe:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.util.concurrent.atomic.AtomicReference;

final class MutableClock extends Clock {
    private final AtomicReference<Instant> now;
    private final ZoneId zone;

    MutableClock(Instant initial) {
        this(new AtomicReference<>(initial),
            ZoneId.of("UTC"));
    }

    private MutableClock(
            AtomicReference<Instant> now, ZoneId zone) {
        this.now = now;
        this.zone = zone;
    }

    void advance(Duration duration) {
        now.updateAndGet(value -> value.plus(duration));
    }

    void set(Instant instant) {
        now.set(instant);
    }

    @Override
    public Instant instant() {
        return now.get();
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        return new MutableClock(now, newZone);
    }
}
~~~

`withZone` trong ví dụ chia sẻ cùng underlying `AtomicReference`: mọi Clock instance phản ánh một mốc UTC, nhưng biểu diễn zone khác nhau. Nếu cần cô lập test clock, hãy tạo instance riêng thay vì dùng global static mutable singleton.

### Test expiry boundary mà không sleep

~~~java
@Test
void tokenExpiresExactlyAtExpiryInstant() {
    MutableClock clock = new MutableClock(
        Instant.parse("2026-01-01T00:00:00Z"));

    ExpiryPolicy policy = new ExpiryPolicy(clock);
    Instant expiry =
        Instant.parse("2026-01-01T00:05:00Z");

    assertThat(policy.isExpired(expiry)).isFalse();

    clock.advance(Duration.ofMinutes(5));
    assertThat(policy.isExpired(expiry)).isTrue();
}
~~~

Ở đây **assert đúng ranh giới 5 phút** là điều nên làm: đó là logic thời gian mà code quyết định, không phải đo scheduler latency. Test không có chờ 5 phút trong thế giới thực.

### Clock không thay được tất cả

- Hikari connection timeout thường dựa trên monotonic time/runtime driver, không dùng `MutableClock` của business.
- PostgreSQL `CURRENT_TIMESTAMP` do database quản lý; nếu test SQL tính due time bằng `NOW()` thì Java Clock fake không điều khiển.
- `@Scheduled` chạy theo scheduler của Spring/JVM, không tự dùng business Clock tiêm vào service.
- WireMock fixed delay vẫn dựa vào thời gian thật.
- Kafka consumer poll/rebalance vẫn chạy theo runtime/network timer.
- Tất cả remote services ngoài tiến trình có clock riêng.

## 15. Spring TestContext: đưa Clock vào ứng dụng một cách cô lập

Có thể cấp test clock qua `@TestConfiguration` và `@Primary`:

~~~java
import java.time.Instant;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration
class TimeTestConfiguration {
    @Bean
    @Primary
    MutableClock testClock() {
        return new MutableClock(
            Instant.parse("2026-01-01T00:00:00Z"));
    }
}
~~~

Với test class:

~~~java
@SpringBootTest
@Import(TimeTestConfiguration.class)
class RetryDueIntegrationIT {

    @Autowired MutableClock clock;
    @Autowired JobDispatcher dispatcher;

    @BeforeEach
    void resetTime() {
        clock.set(Instant.parse(
            "2026-01-01T00:00:00Z"));
    }

    // Test asserts job eligibility and DB state.
}
~~~

`JobDispatcher` là service ứng dụng phải dùng injected `Clock` khi xác định `now`. Cần import JUnit/Spring types tương ứng; các block ngắn này minh họa pattern, chưa phải một file Java hoàn chỉnh.

**Cảnh báo Spring context cache:** Bean `MutableClock` có thể sống giữa test methods/classes nếu context được cache; test A advance clock nhưng không reset sẽ khiến test B bắt đầu ở “ngày mai”. Reset `clock.set(BASE)` trong `@BeforeEach`, không chạy parallel những tests chia sẻ mutable clock, hoặc cấu hình context/clock per test. Nếu một job còn chạy, reset clock sớm cũng làm job nhìn thời gian bất nhất; cần await quiescence trước cleanup.

### Kết hợp Clock và committed PostgreSQL fixture

Trong Spring integration test:

1. Seed `job.next_run_at` dựa vào `MutableClock.instant()` rồi commit row.
2. Gọi dispatcher đúng bean bằng public method.
3. Assert job chưa được claim trước hạn.
4. Advance clock tới boundary.
5. Gọi dispatcher lần nữa; đợi async worker terminal bằng Awaitility.
6. Cleanup sau khi tasks kết thúc; reset clock.

Không mở `@Transactional` trên cả JUnit method nếu dispatcher/worker chạy thread khác, vì worker không thấy row chưa commit và test có thể timeout giả.

## 16. @Scheduled: kiểm nghiệp vụ khác kiểm timer wiring

Một component:

~~~java
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
    name = "app.jobs.scheduler.enabled",
    havingValue = "true",
    matchIfMissing = true)
class JobScheduledTrigger {
    private final JobDispatcher dispatcher;

    JobScheduledTrigger(JobDispatcher dispatcher) {
        this.dispatcher = dispatcher;
    }

    @Scheduled(
        fixedDelayString =
            "${app.jobs.scheduler.fixed-delay-ms:10000}")
    public void tick() {
        dispatcher.runDueOnce();
    }
}
~~~

Đối với đa số integration tests, dùng property:

~~~yaml
app:
  jobs:
    scheduler:
      enabled: false
~~~

Sau đó gọi **dispatcher thật** để kiểm job claim, transaction, worker, queue và DB. Đây là test business behavior quyết định hơn vì bạn điều khiển tick.

### Một scheduler wiring test riêng

Khi cần xác minh annotation `@Scheduled` thực sự kích hoạt:

- Dùng context riêng với enabled true, interval nhỏ hợp lý (ví dụ 200–500 ms).
- Seed committed job với ID riêng.
- Dùng Awaitility đợi worker xử lý thành công trong một **deadline đủ cho startup/thread scheduling**.
- Quan sát một counter/event ghi nhận tick hoặc output DB; không assert tick chạy chính xác ở 200 ms sau startup.
- Đảm bảo không có tick/worker của fixture chạy lại sau cleanup.
- Nếu context bị cố ý làm bẩn, dùng `@DirtiesContext(classMode=AFTER_CLASS)` cho class riêng, nhưng vẫn cleanup external resources.

**Không** tắt scheduler ở mọi test rồi kết luận production timer wiring đã được kiểm. Cũng **không** bật scheduler tự động trong mọi PR integration class khiến nó đua với fixture/trạng thái chưa commit.

### fixedRate và fixedDelay không giống nhau

- `fixedRate` được lập lịch theo chu kỳ mốc start; khi task kéo dài, behavior overlap/queued scheduling tùy scheduler và configuration.
- `fixedDelay` tính từ khi lần chạy trước kết thúc đến lần kế tiếp bắt đầu.
- Cron dựa trên lịch/timezone (và có quy tắc khi DST).
- Kết quả thực có thể trễ vì thread scheduler đang bận, resource contention hoặc process pause.

Test nên kiểm **không xử lý cùng job hai lần** và scheduler wiring, thay vì đòi interval thực bằng cấu hình từng millisecond.

## 17. @Async, executor và việc chờ Future

Với `@Async`, request thread có thể trả trước khi worker commit:

~~~java
@Service
class ExportWorker {
    private final ExportProcessor processor;

    ExportWorker(ExportProcessor processor) {
        this.processor = processor;
    }

    @Async("exportExecutor")
    public CompletableFuture<Void> execute(
            UUID jobId) {

        processor.run(jobId);
        return CompletableFuture.completedFuture(null);
    }
}
~~~

Cần bật `@EnableAsync` và gọi bean qua Spring proxy (không tự gọi `this.execute(...)`) để thật sự chuyển thread. `processor.run` là code nghiệp vụ cần commit result/outbox theo contract.

Integration test:

~~~java
CompletableFuture<Void> future =
    exportWorker.execute(jobId);

// Đợi completion của method async có hạn.
future.get(10, TimeUnit.SECONDS);

// Đọc DB committed state, không chỉ Future succeeded.
await().atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(jobRepository.status(jobId))
            .isEqualTo("SUCCEEDED"));
~~~

Không assert `future.get(...)` mất chính xác 250 ms. Khi `future.get(timeout)` timeout, worker **có thể vẫn chạy**. `CompletableFuture.cancel(true)` không bảo đảm underlying worker bị interrupt trong mọi implementation; cần worker completion probe, bounded cancellation/reconciliation và teardown theo owner.

### Đo xếp hàng executor

Nếu latency do queue chứ không phải business logic, instrument:

- submission time và start time (monotonic).
- execution duration.
- completion time và exceptions.
- queue depth và active workers.
- jobId/correlation ID.

Thông tin đó hỗ trợ chẩn đoán, nhưng functional integration test vẫn nên assert **job trạng thái đúng và eventual completion**. Performance test riêng kiểm queue latency/throughput dưới tải có định nghĩa.

## 18. Reactor virtual time: rất hữu ích nhưng có phạm vi

Với reactive timing logic do Reactor scheduler kiểm soát, `StepVerifier.withVirtualTime` có thể advance 5 phút ngay lập tức:

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void reactorDelayUsesVirtualTime() {
    StepVerifier.withVirtualTime(
            () -> Mono.delay(Duration.ofMinutes(5))
                .map(ignored -> "DONE"))
        .expectSubscription()
        .expectNoEvent(Duration.ofMinutes(4))
        .thenAwait(Duration.ofMinutes(1))
        .expectNext("DONE")
        .verifyComplete();
}
~~~

**Vì sao tạo Publisher trong supplier?** Virtual-time scheduler cần được cài trước khi reactive operator dùng scheduler được khởi tạo; nếu Mono/timer được tạo và capture scheduler từ trước, virtual time có thể không điều khiển như mong muốn.

### Cần phân biệt virtual time với real integration

Virtual time chỉ điều khiển các operators sử dụng scheduler virtual được thay thế (hoặc scheduler được tiêm thích hợp). Nó **không** làm PostgreSQL Testcontainers, Kafka broker, TCP socket, file I/O hay external REST call tiến nhanh hơn. Nếu một `Mono` có JDBC blocking call, virtual-time test không biến nó thành nonblocking hay hoàn tất ngay.

Có thể chia test:

1. Reactive operator/time policy test với StepVerifier virtual time.
2. Integration test dùng WebClient và HTTP test server thực, Awaitility/StepVerifier với real-time deadline hữu hạn.
3. Performance test ở tải xác định khi SLO là yêu cầu.

### Không dùng expectNoEvent sai

Trong Reactor test, subscription tự nó là một signal; sử dụng `expectSubscription()` trước `expectNoEvent(...)`. Cố dùng `expectNoEvent(Duration...)` ngay lúc start có thể fail vì subscription, không phải vì timer sai.

## 19. Database time: precision, transaction timestamp và timezone

PostgreSQL có các khái niệm khác nhau:

- `CURRENT_TIMESTAMP`/`transaction_timestamp()`: thường cố định trong một transaction.
- `statement_timestamp()`: thời điểm bắt đầu statement.
- `clock_timestamp()`: thời gian thực tại lúc gọi, có thể thay đổi trong transaction.
- `TIMESTAMPTZ`: lưu mốc thời gian tuyệt đối, hiển thị theo timezone session.
- PostgreSQL thường có độ phân giải timestamp microsecond, trong khi Java `Instant` mang nanoseconds.

Test không nên mặc định:

~~~java
assertThat(entity.getCreatedAt())
    .isEqualTo(Instant.now());
~~~

Hai lần gọi `now()` không cùng thời điểm; driver, JDBC conversion, DB precision và timezone còn có thể thay đổi kết quả.

### Giải pháp theo nguồn timestamp

| Nguồn timestamp | Test phù hợp |
| --- | --- |
| Java injected Clock | So chính xác với `clock.instant()` nếu mapping không làm tròn |
| PostgreSQL `DEFAULT now()` | Assert nằm trong thời gian giao dịch có chặn khoảng hợp lý, normalize precision |
| `created_at` nghiệp vụ phải UTC | Dùng `Instant`, test zone conversion |
| `expires_at` tính theo duration | Với Clock fixed: assert exact business boundary |
| Audit timestamp theo commit DB | Quan sát từ transaction khác, kiểm thứ tự/monotonicity phù hợp |
| “Không sớm hơn mốc” | Assert bất biến ordering, không assert cách nhau đúng 10 ms |

Ví dụ với DB default timestamp, chụp mốc trước/sau bằng injected/test Clock system khi không làm leap adjustment và cho một sai số đo đã lý giải:

~~~java
Instant before = Instant.now();
insertRowWithDatabaseDefaultTimestamp();
Instant after = Instant.now();

Instant saved = loadCreatedAtFromPostgres();

assertThat(saved)
    .isAfterOrEqualTo(before.minusMillis(100))
    .isBeforeOrEqualTo(after.plusMillis(100));
~~~

**Đây chỉ là assertion ví dụ khi có nguồn thời gian đáng tin**, không phải recipe tổng quát cho distributed clocks. Nếu DB clock bị lệch với JVM, khoảng trên có thể fail dù DB hoạt động đúng; trường hợp đó cần clock synchronization contract, hoặc query nguồn thời gian ngay từ PostgreSQL trong cùng workflow để chọn bounds.

### Normalize precision khi hợp đồng yêu cầu exact match

Nếu ứng dụng ghi `Instant` vào column có microsecond resolution, test có thể dùng `truncatedTo(ChronoUnit.MICROS)` **chỉ khi** ORM/driver/database mapping của ứng dụng được xác định làm tròn/cắt đúng cách. Nếu DB thực hiện rounding thay vì truncation trong một edge case, hãy kiểm logic thực thay vì nới assert tùy ý.

## 20. Timezone và DST: đúng thời điểm khác đúng thời lượng

Một công việc chạy “mỗi ngày lúc 09:00 theo giờ địa phương” là một quy tắc lịch, không phải “sau đúng 24 giờ” trong mọi timezone. Vào ngày chuyển daylight saving time, khoảng giữa hai mốc local 09:00 có thể là 23 hoặc 25 giờ tùy zone.

~~~java
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

ZoneId zone = ZoneId.of("Europe/Berlin");

ZonedDateTime first = ZonedDateTime.of(
    LocalDate.of(2026, 3, 28),
    LocalTime.of(9, 0),
    zone);

ZonedDateTime second = ZonedDateTime.of(
    LocalDate.of(2026, 3, 29),
    LocalTime.of(9, 0),
    zone);

assertThat(Duration.between(first, second))
    .isEqualTo(Duration.ofHours(23));
~~~

Đây là **assert thời lượng chính xác hợp lệ** vì test kiểm quy tắc calendar/DST với hai mốc deterministic, không đo network runtime. Tương tự, test cron timezone phải dùng explicit `ZoneId` và date examples qua DST gap/overlap, không phụ thuộc timezone của máy CI.

### Quy tắc thực dụng

- Lưu timestamp tuyệt đối dưới dạng `Instant`/UTC trong DB và event payload khi thích hợp.
- Dùng `ZoneId` cụ thể để áp dụng quy tắc giờ địa phương.
- Không dùng `LocalDateTime` không timezone để biểu diễn một instant toàn cục.
- Test trường hợp DST, leap day, month-end bằng Clock/control calculation.
- Khi assert event timestamp, kiểm source, precision và zone normalization theo contract.

## 21. Kafka và messaging: không assert “message đến đúng 150 ms”

Một producer đã gửi event vào Kafka không bảo đảm consumer đọc ngay; delivery chịu ảnh hưởng batching, poll, partition assignment/rebalance, broker scheduling, listener thread và retry.

~~~mermaid
sequenceDiagram
    participant T as Test
    participant S as Service
    participant DB as PostgreSQL
    participant K as Kafka
    participant C as Consumer
    T->>S: Trigger domain operation
    S->>DB: Write aggregate + outbox
    DB-->>S: COMMIT
    S-->>T: 202 / 201
    S->>K: Publish after commit
    K-->>C: Deliver when polled/assigned
    C->>DB: Consumer transaction/update
    T->>DB: Await expected projection by event ID
    DB-->>T: Projection updated
~~~

### Đúng cách kiểm eventual delivery

~~~java
@Test
void publishedEventEventuallyUpdatesProjection() {
    UUID operationId = submitOrderAndCommit();

    await().atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(150))
        .untilAsserted(() -> {
            var projection =
                projectionRepository.findByOperationId(operationId);

            assertThat(projection).isPresent();
            assertThat(projection.get().status())
                .isEqualTo("CONFIRMED");
        });

    assertThat(outboxRepository.countFor(operationId))
        .isEqualTo(1);
}
~~~

`submitOrderAndCommit`, `projectionRepository` và `outboxRepository` là APIs của test fixture/service. Không assert consumer “phải commit trước 200 ms” trong functional test khi không có SLA như vậy.

### Test message absence cần điều kiện mạnh

Không thấy message trong 100 ms **không chứng minh nó sẽ không đến**. Nếu yêu cầu “không publish khi DB rollback”, hãy kiểm outbox row không tồn tại sau rollback và chỉ observer Kafka với một bounded observation window nếu có thể đảm bảo producer đã quiescent. Với scheduled message/retry, dùng fake clock/timer nếu logic hỗ trợ, rồi assert không đủ điều kiện publish trước due time.

### Consumer observer và isolation

Nếu test listener dùng **cùng consumer group** với application consumer, hai bên có thể tranh partition khiến test không thấy event mặc dù app đã consume đúng. Dùng group ID riêng, offset policy rõ và correlation ID/test namespace; không dùng việc “đợi đủ lâu” để che lỗi cấu hình group.

## 22. Testcontainers startup/readiness không phải latency nghiệp vụ

Một Testcontainers PostgreSQL/Kafka/Redis container có thể khởi động lâu khi image cold, Docker daemon bận hoặc CI runner thiếu CPU. Thời gian startup không nên được cộng nhầm vào phép đo latency của endpoint nghiệp vụ.

~~~mermaid
flowchart LR
    A["Pull image/start container"] --> B["Wait readiness"]
    B --> C["Spring context & Flyway migrations"]
    C --> D["Warm-up HTTP/DB clients"]
    D --> E["Seed committed fixture"]
    E --> F["Start operation measurement"]
    F --> G["Observe outcome / deadline"]
~~~

### Ví dụ readiness trên container

~~~java
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class JobIntegrationIT {
    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
}
~~~

PostgreSQLContainer có startup/readiness integration phù hợp module Testcontainers; khi test đến phần `@Test`, container đã được thiết lập theo lifecycle của extension. Không chạy `Thread.sleep(2000)` rồi tự giả định database đã sẵn sàng. Nếu startup thật sự fail, xem Docker/container logs, chứ không tăng timeout business endpoint.

### Phân biệt ba deadline

1. **Container startup timeout**: phụ thuộc image/service readiness.
2. **Spring context initialization timeout**: Flyway, bean creation, client init, health checks.
3. **Application operation deadline**: tính từ trigger request/event đến business outcome.

Các timeout này khác trách nhiệm, không nên gom vào một assert “test class chạy dưới 5 giây”.

## 23. Cold start, warm start và caching của Spring context

Trong Spring TestContext, ApplicationContext có thể được cache giữa các test classes có cấu hình tương đương. Do đó:

- Test đầu tiên có thể tốn thời gian tạo context, khởi tạo connection pool và JIT.
- Test sau dùng context đã cache nên nhanh hơn.
- `@DirtiesContext` cưỡng bức tạo context mới, làm thay đổi timing và tăng chi phí.
- Context khác properties/profile/mock bean có thể tạo cache miss.
- Bật nhiều test parallel gây CPU/DB contention, làm elapsed time thay đổi.
- JUnit test order có thể khiến lần đầu chạy job chậm hơn lần sau.

**Không** lấy thời gian chạy một test class độc lập sau warm cache làm cam kết latency cho startup lạnh, cũng không ép mỗi test method dưới 250 ms khi context lifecycle khác nhau.

### Cách tổ chức suite

- Unit tests: kiểm tính toán thời gian/expiry/backoff, cực nhanh và exact.
- Integration tests: Testcontainers + Spring thật, assert outcome và deadline.
- Wiring tests: test scheduler/@Async/context behavior riêng, bounded waits.
- Performance tests: môi trường/lifecycle cố định, warm-up có kiểm soát, metrics và percentiles.

Nếu mục tiêu là tối ưu tốc độ CI chứ không phải API SLO, đo **tổng thời gian suite**, startup vs execution breakdown và resource utilization; đừng biến mọi functional assertion thành stopwatch.
## 24. Fail đúng lỗi thời gian: kiểm soát fault, không chờ may rủi

Một integration test timeout sẽ không đáng tin nếu đối tác được giả lập “đôi khi chậm”. Hãy tạo fault có điều kiện rõ ràng:

- HTTP response delay **vượt** configured read timeout.
- Database statement chạy `pg_sleep` lâu hơn `statement_timeout`.
- Job retry chỉ được claim khi injected Clock đạt `next_run_at`.
- Kafka consumer cố tình bị giữ tại checkpoint có bounded wait, sau đó được release.
- Executor queue saturation do latches giữ đúng số workers, rồi được thu hồi.
- Expiry calculation dùng Clock fixed/advanced, không chạy `Thread.sleep` trong nhiều phút.

### SQL timeout trên PostgreSQL thật

~~~sql
-- Chạy trên connection riêng trong transaction;
-- statement_timeout đủ thấp hơn thời gian pg_sleep.
BEGIN;
SET LOCAL statement_timeout = '250ms';
SELECT pg_sleep(2);
-- PostgreSQL có thể trả SQLSTATE 57014;
-- transaction phải rollback trước khi tái sử dụng.
ROLLBACK;
~~~

**Trong Java test:** Sau khi PostgreSQL cancel một statement trong transaction, connection có thể ở trạng thái aborted until rollback. Dùng try/finally hoặc transaction manager để rollback và release; kiểm query sau thành công, không chỉ assert SQLSTATE.

**Không** assert “exception đến lúc 250 ms ± 10 ms”. Kiểm error type, rollback/release và bounded completion. Nếu cần đánh giá SLA về thời gian phản hồi SQL thực, đo riêng dưới tải/môi trường đúng.

### Fault injection phải có tín hiệu đã kích hoạt

WireMock stub trả timeout nhưng circuit breaker đang open trước khi request đi tới server sẽ làm test tưởng đã kiểm HTTP timeout. Dùng request journal/verification chứng minh **đã có request**; với database có thể dùng query/correlation info hoặc một latch được đặt sau acquisition. Mục tiêu là test branch mà bạn nêu, không phải bất kỳ lỗi nào khiến API trả 503.

## 25. Bounded polling: test vẫn có timeout nhưng không assert latency tuyệt đối

Một pattern đáng tin:

~~~java
await()
    .atMost(Duration.ofSeconds(10))
    .pollDelay(Duration.ZERO)
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        assertThat(jobRepository.getStatus(jobId))
            .isEqualTo("SUCCEEDED");
        assertThat(outputRepository.countByJobId(jobId))
            .isEqualTo(1);
    });
~~~

Hãy chọn các tham số có lý do:

- `atMost` phải hữu hạn, đủ cho CI/container scheduling, nhưng đủ ngắn để phát hiện hang thực.
- `pollInterval` kiểm soát chi phí truy vấn và thời gian phát hiện, **không** thay đổi tốc độ thực của job.
- `pollDelay` thường có thể zero khi trạng thái có thể đến ngay; nhưng test không nên thăm dò quá dày làm nghẽn database.
- `untilAsserted` liên tục thử assertion đến khi đạt hoặc hết deadline; failure sau timeout nên hiển thị trạng thái cuối và correlation ID.
- Với exception không nên bỏ qua (ví dụ lỗi schema/permission), dùng rule fail-fast thay vì để test tiếp tục poll vô ích.
- Với trạng thái trung gian có thể bị đảo ngược, cần bất biến về transaction/terminal state, không chỉ một khoảnh khắc nhìn thấy giá trị đúng.

### Không để polling che sự cố transaction

Nếu một worker ghi `SUCCEEDED` **trước khi external effect hoàn tất** hoặc trước khi DB commit, polling có thể nhìn thấy “thành công” quá sớm. Thiết kế state machine phải định nghĩa `SUCCEEDED` sau outcome đúng và commit; test nên đọc từ một transaction khác (đã committed) và kiểm output/external effect.

### Awaitility có thể quan sát trạng thái bền vững

Với case cần bảo đảm trạng thái giữ ổn định trong một khoảng thời gian thực, Awaitility có API `during(Duration)`. Nhưng việc một condition luôn đúng trong 300 ms **không chứng minh nó mãi đúng**. Với “không publish trước expiry”, fake clock/eligibility test mạnh hơn negative polling dựa wall clock.

## 26. Ví dụ full integration test: committed DB row + mutable Clock

Một ví dụ gom các thành phần chính vào cùng thiết kế.

**Hợp đồng ứng dụng:** `retry_jobs` có `job_id UUID`, `next_run_at TIMESTAMPTZ`, `status`; dispatcher đọc trạng thái đã commit, dùng injected `Clock` để chọn job đến hạn. Worker thực sự chạy trong executor và cập nhật `SUCCEEDED` trong PostgreSQL.

Migration mẫu:

~~~sql
CREATE TABLE retry_jobs (
    job_id UUID PRIMARY KEY,
    status VARCHAR(20) NOT NULL
        CHECK (status IN (
            'READY', 'RUNNING', 'SUCCEEDED', 'FAILED')),
    next_run_at TIMESTAMPTZ NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX idx_retry_jobs_due
    ON retry_jobs(next_run_at, job_id)
    WHERE status = 'READY';
~~~

Repository dùng injected Clock trong application (đơn giản hóa một phần để tập trung vào bài):

~~~java
import java.sql.Timestamp;
import java.time.Clock;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class RetryJobDueRepository {
    private final JdbcTemplate jdbc;
    private final Clock clock;

    RetryJobDueRepository(JdbcTemplate jdbc, Clock clock) {
        this.jdbc = jdbc;
        this.clock = clock;
    }

    boolean isDue(UUID id) {
        Boolean due = jdbc.queryForObject(
            """
            SELECT status = 'READY'
               AND next_run_at <= ?
            FROM retry_jobs
            WHERE job_id = ?
            """,
            Boolean.class,
            Timestamp.from(clock.instant()), id);

        return Boolean.TRUE.equals(due);
    }
}
~~~

Đoạn này **chỉ kiểm eligibility**, không claim atomically, không chống double-processing. Production dispatcher cần `SELECT ... FOR UPDATE SKIP LOCKED`/CAS và transaction đúng; test concurrency phải kiểm riêng. Mục tiêu đoạn này là cho thấy business Clock đã điều khiển so sánh với `TIMESTAMPTZ`, không dựa `NOW()` của database.

Test integration:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.TestPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
@Import(TimeTestConfiguration.class)
@TestPropertySource(properties = {
    "app.jobs.scheduler.enabled=false"
})
class RetryDueClockIT {
    private static final Instant BASE =
        Instant.parse("2026-01-01T00:00:00Z");

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired JdbcTemplate jdbc;
    @Autowired MutableClock clock;
    @Autowired RetryJobDueRepository dueRepository;

    @BeforeEach
    void resetClock() {
        clock.set(BASE);
    }

    @Test
    void dueAtBoundaryWithoutRealTimeSleep() {
        UUID id = UUID.randomUUID();
        Instant dueAt = BASE.plus(Duration.ofMinutes(5));

        try {
            // JdbcTemplate call commits automatically outside
            // an outer Spring test-managed transaction.
            jdbc.update(
                """
                INSERT INTO retry_jobs(
                    job_id, status, next_run_at, updated_at)
                VALUES (?, 'READY', ?, ?)
                """,
                id,
                Timestamp.from(dueAt),
                Timestamp.from(BASE));

            assertThat(dueRepository.isDue(id)).isFalse();

            clock.advance(Duration.ofMinutes(5));

            assertThat(dueRepository.isDue(id)).isTrue();

        } finally {
            // Chỉ xóa row test-owned, khi không có async
            // worker đang dùng fixture.
            jdbc.update(
                "DELETE FROM retry_jobs WHERE job_id = ?", id);
        }
    }
}
~~~

**Giá trị của test:** So sánh `next_run_at` thật trong PostgreSQL và `Clock` ứng dụng tại boundary 5 phút, **không chờ 5 phút**. Vì code mẫu không chạy scheduler, nó không chứng minh `@Scheduled` tick. Bài test scheduler wiring nên nằm ở class khác. Nếu muốn test dispatcher/worker, gọi dispatcher thật và dùng Awaitility quan sát SUCCEEDED sau commit, không giữ row ở transaction test chưa commit.

### Vì sao cleanup chỉ có một row?

Ví dụ này không có task bất đồng bộ. Nếu dispatcher/worker thực sự được kích hoạt, teardown phải **ngăn thêm attempt, chờ quiescence rồi mới delete**; không đưa code xóa row ngay vào mọi test.

## 27. Deadline budget: tính đúng critical path của request

Giả sử một HTTP request có tối đa ba attempts tới đối tác:

| Thành phần | Cấu hình giả định |
| --- | --- |
| Connect + read timeout mỗi attempt | Tối đa 600 ms |
| Backoff trước attempt 2 | 200 ms |
| Backoff trước attempt 3 | 400 ms |
| Deserialize/DB work | Có giới hạn riêng |
| Overall business deadline | 2.000 ms |

Nếu tất cả ba attempts dùng hết 600 ms, cộng hai backoffs đã là 2.400 ms **chưa tính DB/serialization**. Business deadline 2.000 ms phải **cắt ngắn/không cho phép** attempt vượt budget còn lại. Không assert thời gian thực của mỗi attempt bằng đúng 600 ms rồi cho qua.

Một budget test tốt:

1. Inject một deadline/remaining-budget abstraction hoặc test `Clock`/scheduler khi thiết kế hỗ trợ.
2. Kiểm không submit attempt mới khi budget không đủ; không cố sleep/backoff rồi tạo attempt cuối vượt deadline.
3. Kiểm request dừng chờ hữu hạn khi downstream không trả.
4. Kiểm số attempts, idempotency key, returned error và cleanup.
5. Đo elapsed real time chỉ làm sanity/liveness guard, không dùng làm phép chứng minh toàn bộ policy.

### Deadline propagation

Nếu API nhận deadline từ client, nó có thể truyền **thời gian còn lại** xuống HTTP client, DB query timeout hoặc worker; không phải mọi dependency đều hỗ trợ một deadline chung. Test kiểm timeout không vượt budget tại từng tầng và việc hủy/chuyển trạng thái đúng contract, không chỉ một stopwatch tổng.

### Timeouts trong chuỗi async

Request có thể trả `202` trong 50 ms còn job chạy 15 giây. Hai deadline này khác nhau. Test `POST` chỉ cần xác minh response/metadata và API contract; test worker dùng job-specific completion deadline; performance suite có thể đo riêng time-to-terminal.

## 28. Phân biệt timing correctness và performance regression

Không phải mọi assert thời gian đều xấu. Vấn đề là **ngưỡng không có ý nghĩa** hoặc **đo ở môi trường không hỗ trợ kết luận**.

| Kiểu assert | Có nên? | Vì sao |
| --- | --- | --- |
| Token hết hạn đúng khi `Clock` đạt expiry | **Nên** | Bất biến logic deterministic |
| Backoff policy trả 200/400/800 ms | **Nên** | Test giá trị cấu hình thuần |
| UTC timestamp giữ đúng instant qua DB | **Nên**, sau normalization cần thiết | Contract dữ liệu |
| Cron daily 09:00 qua DST đúng lịch | **Nên** | Calendar rule deterministic |
| HTTP client không chờ vô hạn khi remote treo | **Nên** | Resilience/liveness contract |
| `202` trả dưới 300 ms trên shared CI | Thường **không nên** | Nhiễu môi trường, thiếu load model |
| Kafka consumer luôn xử lý trong 100 ms | Thường **không nên** | Poll/assignment/network jitter |
| P99 dưới 200 ms ở 100 RPS | **Nên kiểm**, nhưng bằng performance suite | Nhiều samples, môi trường và load kiểm soát |
| Testcontainers khởi động dưới 2 giây | Thường **không nên** | Image cold, Docker/CI variability |
| Không có event trong 50 ms | **Không đủ** | Chưa thấy không chứng minh không bao giờ phát |
| Service timeout trong đúng 800±5 ms | Thường **không nên** | OS timer và transport jitter |
| Timeout error + pool recovered + bound hợp lý | **Nên** | Xác minh hành vi đầy đủ |

### SLO cần phương pháp thống kê

Một service có thể đặt SLO “P99 dưới 200 ms ở tải 100 RPS”. Kiểm nó cần:

- Môi trường đo xác định CPU/memory/network và dependencies.
- Warm-up JIT/cache/connection pools.
- Request mix, data sizes và concurrency đúng thực tế.
- Đủ samples để percentile có ý nghĩa; khoảng tin cậy và variation giữa runs khi cần.
- Loại trừ hoặc đo riêng container startup, load generator overhead.
- Baseline hiện tại và ngưỡng regression được thỏa thuận.
- Thông tin GC, database wait/locks, pool saturation, downstream behavior.
- Dùng metric server-side/client-side phù hợp ranh giới SLO.

Một test chạy **một** request dưới CI shared runner không tạo ra P99. Ngược lại, nếu SLO thật bị vi phạm, “nới deadline functional test” không thay cho điều tra performance regression.

## 29. Khi điều kiện “không xảy ra” mới là điều cần kiểm

Test negative assertions khó hơn positive assertions vì không thấy sự kiện trong một cửa sổ nhỏ không đồng nghĩa sự kiện không tồn tại.

### Cách chứng minh không được retry sớm

Thay vì sleep:

~~~java
// Trạng thái READY/RETRY có next_run_at = BASE + 5min.
assertThat(dispatcher.runDueOnce()).isZero();
assertThat(outbox.countFor(jobId)).isZero();

clock.advance(Duration.ofMinutes(5));

assertThat(dispatcher.runDueOnce()).isEqualTo(1);
await().atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(jobs.status(jobId))
            .isEqualTo("SUCCEEDED"));
~~~

Bằng cách **gọi dispatcher thủ công trước và sau boundary**, test chứng minh rule eligibility. Nếu business policy là “không bao giờ gửi event khi DB rollback”, test cần xác minh outbox không có row/event ở transaction boundary và listener không thể phát theo đường khác; một `poll(Duration.ofMillis(50))` trống chưa đủ.

### Khi cần test negative với timer thật

Có trường hợp ứng dụng phải “không gửi reminder trước 09:00”. Có thể:

1. Test rule bằng Clock fixed và exact boundary ở unit/service integration.
2. Test scheduler wiring riêng để chắc timer đăng ký/tick đúng.
3. Trong staging, dùng controlled clock/time-source khi framework/provider hỗ trợ, quan sát correlation ID.
4. Nếu chỉ có real-time observation, nêu rõ observation window và giới hạn kết luận; không gọi nó là chứng minh vĩnh viễn.

## 30. Thời gian là một phần của fixture và test isolation

Các tests dùng mutable clock, delay gate, retry timer hoặc cron có thể làm nhiễm lẫn nhau nếu không dọn.

| Fixture/tài nguyên | Lỗi do chia sẻ | Cleanup |
| --- | --- | --- |
| `MutableClock` singleton | Test B thấy thời gian do A advance | Reset sau khi worker A quiescent |
| ScheduledFuture | Timer cũ tick vào test sau | Cancel theo owner và await in-flight |
| `@Async` worker | Late DB write sau test | Await future/job terminal + probe |
| Kafka consumer group | Event cũ/offset không rõ | Per-test event ID/group namespace |
| WireMock fixed delay | Stub cũ chặn request test mới | Reset per-class/per-test sau in-flight |
| Hikari pool | Active do transaction test chưa đóng | Test không có outer tx, bounded quiescence |
| PostgreSQL `NOW()` vs fake Clock | Due time lệch | Một nguồn thời gian được chọn rõ |
| Global virtual scheduler | Test khác bị ảnh hưởng timer | Scope/restore scheduler theo library lifecycle |
| HTTP client timeout config | Test trước sửa singleton bean config | Test-owned config/context riêng |
| Container startup/caching | First test chậm, next nhanh | Tách readiness khỏi latency |
| Retry fault gate | Lỗi test A bị bắn vào operation B | Per-operation ID, remove in finally |
| CI parallel runs | Cùng key/row/event ID | Unique namespaces, workload isolation |

Một test dừng chờ vì timeout không chắc worker đã dừng. Với `Future.get(timeout)`, phải xử lý cancel/await/reconciliation. Với `@Scheduled` Spring bean đang được context cache, không tự shutdown shared executor trong `@AfterEach`; hãy tắt tick theo test property hoặc dùng context riêng và đúng lifecycle.

### Một quy tắc teardown tối thiểu

~~~mermaid
flowchart TD
    A["Test result observed / deadline reached"] --> B["Prevent new work for fixture"]
    B --> C["Release delay gates / test latches"]
    C --> D["Await futures and consumer attempts"]
    D --> E{"Quiescent?"}
    E -->|No| F["Fail + diagnostics, avoid blind delete"]
    E -->|Yes| G["Cleanup DB/outbox/external resources by ID"]
    G --> H["Reset clock, mocks, probes"]
    H --> I["Leave Spring-managed pools to context lifecycle"]
~~~

Không xóa row job khi worker còn có thể ghi lại sau deadline. Nếu cleanup timeout, test fail và thu thập diagnostic state; không “giải quyết flaky” bằng cách luôn bỏ qua lỗi cleanup.

## 31. Diagnosing flaky timing tests: thu bằng chứng trước khi sửa ngưỡng

Khi một timing test fail, hãy ghi lại:

- Test case/operation ID, run ID, code revision.
- Deadline/timeout config thực và số attempts.
- Mốc trigger, commit và terminal (phân biệt wall-clock với monotonic durations).
- Java executor active/queue, worker completion và retry state.
- PostgreSQL query/lock wait, `pg_stat_activity`, Hikari active/awaiting.
- Kafka consumer group/lag/partition assignment nếu có.
- HTTP client leased/idle, WireMock request journal, injected delay.
- Container ready time, Spring context startup và first-request warm-up.
- CPU/GC clues nếu đo latency performance.
- Poll interval, timeout của Awaitility, exception cuối cùng.
- Thông tin fixture cleanup, late writes và kết quả rerun.

### Ma trận nguyên nhân

| Triệu chứng | Câu hỏi trước khi tăng ngưỡng |
| --- | --- |
| Test pass local, fail CI | Runner đang bị CPU quota hay container cold? |
| Fail đúng lần đầu sau startup | Context/pool/JIT warm-up tính nhầm vào timing? |
| Awaitility timeout, DB vẫn READY | Scheduler disabled, chưa commit hoặc wrong clock? |
| Awaitility timeout, DB FAILED | Lỗi nghiệp vụ, không phải jitter |
| Event đến muộn ở Kafka | Group assignment/poll/consumer backlog? |
| Timeout response sớm bất ngờ | Circuit breaker hay client cancel trước remote? |
| Test không bao giờ kết thúc | Có Future/network/DB query thiếu deadline? |
| Test fail sau rerun | Timer/fault gate/clock từ test trước còn sót? |
| `SUCCEEDED` thấy rồi nhưng output thiếu | State được ghi trước side effect/commit? |
| Hikari active cao lúc poll | Có test-managed transaction/background borrower? |

**Sửa đúng nguyên nhân:** Nếu test chờ sai event thì sửa điều kiện; nếu clock không được dùng trong SQL thì sửa thiết kế nguồn thời gian; nếu có race thì thêm barrier; nếu SLO thực vi phạm thì cải thiện ứng dụng; chỉ điều chỉnh deadline khi có **bằng chứng** deadline cũ không phản ánh nhiễu hợp lệ.

## 32. Ma trận kiểm thử thời gian và tính xác định

| Kịch bản | Cách kiểm có tính xác định | Tránh |
| --- | --- | --- |
| TTL/expiry đúng boundary | `Clock.fixed` / `MutableClock` | Sleep đến hết hạn |
| Retry backoff arithmetic | Pure policy unit test | Đo khoảng giữa HTTP packets |
| Retry với jitter | Seeded random/cap assertion | Assert một số ngẫu nhiên cố định |
| Job due time | Inject Clock + manual dispatcher | Sleep 5 phút |
| @Scheduled wiring | Dedicated context + bounded await | Assert tick chính xác từng ms |
| @Async completion | Future + committed DB state | Assert duration < 300 ms |
| HTTP read timeout | Fault delay > configured limit | Assert 800±5 ms |
| HTTP cleanup sau timeout | Leased pool metrics + healthy follow-up | Chỉ assert HTTP 503 |
| DB statement timeout | PostgreSQL Testcontainers + rollback | Sleep và đo `Instant.now` |
| DB timestamp precision | Normalize theo schema/driver | Exact nanoseconds |
| DST daily schedule | `ZonedDateTime` + `ZoneId` explicit | “Mỗi ngày = 24 giờ” |
| Kafka eventual delivery | Per-ID projection + Awaitility | Sleep 500 ms |
| Kafka non-delivery khi rollback | Outbox boundary + quiescent producer | No record within 50 ms |
| Reactor delay | `StepVerifier.withVirtualTime` | Chờ real 5 phút |
| Timer không hỗ trợ virtual clock | Real wiring smoke test | Giả rằng Clock business điều khiển hết |
| Testcontainers readiness | Built-in wait strategy/health | Delay arbitrary |
| Context cold start | Đo riêng startup | Gộp vào API latency |
| Performance SLO | Load test + P95/P99 trên môi trường chuẩn | Một assert trên shared runner |
| Repeated CI run | Namespace, reset clock/gates, await work | Nới timeout vô hạn |
| Canceled worker | Bounded completion/reconciliation | Tin rằng cancel=true là đã stop |

## 33. Bài thực hành

**Bối cảnh:** Một Spring Boot Order & Notification Service lưu đơn hàng ở PostgreSQL, ghi outbox, phát Kafka event và có scheduled retry; một API gọi đối tác HTTP có read timeout. Test CI đang flaky vì assert tất cả operations hoàn tất dưới 250 ms.

Thực hiện:

1. Phân loại assertions hiện tại thành business correctness, timeout contract và performance/SLO; ghi vì sao mỗi ngưỡng thời gian tồn tại.
2. Đổi các asserts “dưới 250 ms” của workflow async thành Assert HTTP status + Awaitility wait DB committed state với deadline hữu hạn.
3. Tạo PostgreSQL Testcontainers và các rows có unique operation IDs; seed qua transaction đã commit.
4. Tạo mutable `Clock` trong Spring test context, reset ở `@BeforeEach` sau khi mọi worker cũ đã quiescent.
5. Viết test retry due time trước hạn và đúng hạn bằng gọi dispatcher thủ công, không `Thread.sleep`.
6. Viết unit test exact values 200/400/800 ms cho `RetryBackoffPolicy`; thêm jitter test seeded/bounded.
7. Dùng WireMock giả lập slow HTTP response và connection reset; assert timeout/fallback/recovery thay vì thời lượng 800±5 ms.
8. Đo Hikari/HTTP pool sau timeout để đảm bảo connection release và request tiếp theo vẫn chạy.
9. Viết scheduler wiring test riêng enabled=true; dùng Awaitility, context isolation và cleanup đúng owner.
10. Dùng Kafka Testcontainers và per-event correlation ID để await consumer projection; không poll chung consumer group với app.
11. Viết Reactor `StepVerifier.withVirtualTime` cho delay operator thuần, giữ HTTP/Kafka integration dùng real-time bounds.
12. Tạo timestamp tests với PostgreSQL `TIMESTAMPTZ` và Java `Instant`; giải thích microsecond precision và UTC.
13. Viết calendar test qua DST với `ZoneId` explicit; không dựa timezone local của CI.
14. Tạo một test intentionally failed assertion trong lúc worker bị latch giữ; chứng minh `finally` release latch, worker đã stop trước cleanup.
15. Chạy suite hai lần theo thứ tự khác và trên runner có CPU contention; thay “tăng timeout” bằng diagnostic evidence nếu fail.
16. Nếu có SLO latency, thiết kế performance suite riêng: warm-up, cố định tải, đủ requests và P99 threshold, không dùng một request integration.
17. Viết báo cáo ngắn: condition đang chờ, nguồn clock, deadline, nguồn jitter, tín hiệu complete, cleanup strategy, lý do ngưỡng test.

**Tiêu chí hoàn thành:** Test không dựa vào một khoảng thời gian thực ngắn ngẫu nhiên để suy ra correctness; business time có thể được advance logic; async state có chứng cứ commit/terminal; timeout fault có deadline; các pools/workers được cleanup; những mục thực sự là performance requirements được kiểm trong suite phù hợp.

## 34. Checklist trước khi review

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| Phân biệt business time, elapsed và performance latency? | Test purpose rõ |
| Assert có xuất phát từ contract thay vì một lần đo? | Requirement/decision |
| Có tránh exact millisecond elapsed trong CI shared runner? | No accidental stopwatch assert |
| Có dùng `System.nanoTime()` khi đo elapsed? | Correct monotonic source |
| Có dùng injected `Clock` cho expiry/retry? | Deterministic boundary |
| Business Clock không bị lẫn PostgreSQL NOW? | Time source design |
| Clock mutable được reset và cô lập? | No stale time between tests |
| Có tránh `Thread.sleep` làm synchronization? | Event/condition waits |
| Awaitility kiểm correct committed state? | Status/output assertions |
| Polling có bounded deadline? | `atMost` hữu hạn |
| Có giải thích poll interval không phải SLA? | Test timing semantics |
| Có test negative pre-expiry bằng logic? | Eligibility before/after boundary |
| `assertTimeoutPreemptively` có được tránh trong test tx? | Thread-bound context preserved |
| Future timeout có cleanup task bên dưới? | Await quiescence |
| HTTP timeout có fault vượt configured timeout? | WireMock request evidence |
| HTTP pool/stream có release sau lỗi? | Leased metrics and next healthy call |
| Retry test không assert real packet intervals? | Attempts + backoff policy |
| Retry có total deadline và idempotency? | Bounded attempts/effects |
| Scheduler business tests có manual trigger? | Property enabled=false |
| Có scheduler wiring test riêng? | Enabled context + bounded await |
| @Async test có kết quả DB/worker terminal? | Future + committed state |
| Reactor virtual time chỉ dùng nơi áp dụng? | Operator-vs-real-I/O distinction |
| PostgreSQL timestamp precision/timezone đúng? | Instant/driver schema |
| Có DST test khi có calendar scheduling? | ZoneId explicit |
| Kafka delivery được await theo correlation ID? | Projection/outbox evidence |
| Testcontainers readiness không dựa sleep? | Wait strategy/container lifecycle |
| Startup/warmup tách khỏi operation time? | Measurement phases |
| Performance SLO có suite riêng khi cần? | Load/percentiles/baseline |
| CI parallelism/GC/container noise có được ghi nhận? | Failure diagnostics |
| Khi test timeout có phân tích nguyên nhân? | Metrics, logs, operation ID |
| Teardown có chặn work mới và await cũ? | No late writes |
| Không shutdown Spring-managed bean mỗi method? | Context lifecycle |
| Không xóa fixture khi worker còn chạy? | Quiescence before cleanup |
| Suite rerun không có stale clock/gates/events? | Repeated-run evidence |
| Không nới deadline vô hạn để che bug? | Budget rationale |

## 35. Tổng kết

**Thời lượng quan sát được** của một integration test luôn là tổng của nhiều yếu tố ngoài chức năng đang kiểm: scheduling, CI CPU, network, database, JVM, broker và startup. Một assertion như “job phải hoàn tất trong 250 ms” dễ trở thành phép kiểm mức tải máy chạy test, không phải phép kiểm tính đúng của ứng dụng.

Hãy dùng **exact assertions cho quy tắc thời gian deterministic** (expiry boundary, backoff calculation, timezone/calendar), **Awaitility hoặc event signals để chờ kết quả bất đồng bộ có deadline**, và **fault injection có kiểm soát để xác minh timeout/recovery**. Với latency SLO, xây performance suite dùng nhiều samples và môi trường kiểm soát. Dù test có fail vì deadline, vẫn phải dọn worker, connection, scheduler, messaging và fixture đúng owner.

**Ghi nhớ:** Tránh assert thời lượng quá chặt **không có nghĩa bỏ qua timeout**. Điều quan trọng là chọn đúng điều cần chứng minh: *tính đúng của trạng thái, quy tắc thời gian, khả năng dừng chờ và phục hồi*, thay vì kỳ vọng một hệ thống tích hợp chạy đúng từng millisecond trên mọi máy CI.




