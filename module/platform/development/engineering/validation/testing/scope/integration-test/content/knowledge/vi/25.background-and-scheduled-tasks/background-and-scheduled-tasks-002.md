# Kích hoạt tác vụ theo lịch có kiểm soát thay vì chờ thời gian thực

## 1. Bài toán: một job chạy mỗi đêm, kiểm thử không thể chờ đến đêm

Một ứng dụng Order Service có tác vụ định kỳ quét các đơn hàng `PENDING_PAYMENT` đã quá hạn 15 phút, chuyển chúng thành `EXPIRED`, hoàn trả tồn kho, ghi outbox event và phát thông báo. Trong production, tác vụ được lên lịch mỗi phút. Nếu bài kiểm thử khởi động Spring Boot lúc 10:00 rồi `Thread.sleep(Duration.ofMinutes(1))` để chờ scheduler chạy, suite CI sẽ vừa chậm vừa không ổn định: runner có thể quá tải, cron có thể trượt mốc, đồng hồ của máy khác múi giờ, worker chạy trùng, hoặc test kết thúc khi side effect bất đồng bộ chưa commit.

Ngược lại, nếu test gọi trực tiếp `expireOrder(orderId)`, nó có thể chứng minh logic nghiệp vụ nhưng **không chứng minh lịch thực sự kích hoạt job, không chứng minh executor/tài nguyên/transaction đúng và không kiểm tra cạnh tranh giữa hai lần chạy**.

Bài này thuộc chương **Tác vụ nền và theo lịch**, trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Module hướng tới thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài, thực hành **JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu** nhằm tạo bộ test ổn định trong CI. Trọng tâm của bài là **chủ động kích hoạt job tại thời điểm do test kiểm soát**, thay vì phải đợi wall-clock time trôi qua, nhưng vẫn trung thực về bằng chứng mà từng cách kích hoạt cung cấp.

Sau bài học, bạn có thể:

- Phân biệt **thời gian hệ thống (wall clock)**, **đồng hồ nghiệp vụ**, **scheduler trigger**, **executor**, **job invocation** và **transaction/side effect**.
- Tách lớp `@Scheduled` khỏi use case để test không phải ngủ một phút hoặc một ngày.
- Dùng `java.time.Clock`, `Instant`, `Duration`, `ZonedDateTime` và timezone đúng cách để kiểm thử ranh giới thời gian.
- Chủ động kích hoạt một lần qua job runner, test-only trigger, Spring `TaskScheduler` hoặc Quartz `triggerJob` tùy mục tiêu.
- Kiểm chứng PostgreSQL state, outbox/Kafka, idempotency, distributed lock, retry, timeout và chồng lấn job với JUnit 5 và Testcontainers.
- Phân biệt bài kiểm thử **job business flow** với bài kiểm thử **cơ chế lên lịch thật**; không dùng test trigger giả để tuyên bố cron hay cluster scheduling đã được kiểm chứng.
- Thiết kế fixture và cleanup để không rò scheduled work sang các test khác khi Spring `ApplicationContext` được cache.

**Thông điệp chính:** chủ động điều khiển **khi nào** job được gọi, nhưng quan sát **các dependency thật** tại đúng ranh giới. Không lấy “đã gọi một method” làm bằng chứng “scheduler hoạt động đúng”, cũng không lấy việc đợi vài giây làm bằng chứng “sẽ không bao giờ có lần chạy nữa”.

## 2. Ví dụ xuyên suốt: hết hạn đơn chưa thanh toán

Giả sử luồng sản phẩm như sau:

```mermaid
flowchart LR
    SCH["Cron / TaskScheduler / Quartz"] --> TR["ExpireOrdersTrigger"]
    TEST["Test-controlled trigger"] --> RUN["ExpireOrdersRunner"]
    TR --> RUN
    RUN --> DB[("PostgreSQL: orders")]
    RUN --> OUT[("PostgreSQL: outbox")]
    OUT --> K["Kafka: order.expired"]
    RUN --> INV["Inventory release / compensating action"]
```

Đối tượng `Order` có các trường:

```text
order_id        = 8ce4...
tenant_id       = tenant-A
status          = PENDING_PAYMENT
expires_at      = 2026-12-12T10:15:00Z
version         = 3
expired_at      = null
```

Quy tắc nghiệp vụ minh họa:

\[
\text{expire}(o,t) \iff o.status=\text{PENDING\\_PAYMENT} \land o.expiresAt\leq t
\]

Tại **đúng thời điểm `expiresAt`**, đơn được xem là quá hạn nếu policy là “now greater than or equal to expiry”; nếu sản phẩm yêu cầu “strictly after”, thay `<=` bằng `<` và kiểm tra chính xác boundary ấy. Test phải ghi rõ quy tắc, không dựa vào một lời nói “đã hết hạn”.

### 2.1. Hai tầng cần tách

```text
Scheduler infrastructure:
  Khi nào hệ thống quyết định gọi runOnce()?
  Có gọi trùng khi 2 nodes cùng tick không?
  Múi giờ, DST, misfire, shutdown ảnh hưởng ra sao?

Business execution:
  Khi runOnce() với cutoff T, chọn các rows nào?
  Transaction có commit đúng không?
  Outbox/Inventory có đúng và idempotent không?
```

Một test đơn vị cho `Clock` chỉ xác minh thời gian. Một test manual trigger cho `runOnce()` với PostgreSQL thật có thể xác minh nghiệp vụ và transaction. Một test scheduler startup/trigger thực xác minh job được gọi đúng cơ chế. Cả ba có giá trị, nhưng **không thay thế lẫn nhau**.

### 2.2. Bất biến trước khi chọn công cụ

- Đơn ở trạng thái khác `PENDING_PAYMENT` không bị expire, dù `expires_at` nằm trong quá khứ.
- Đơn có `expires_at > now` không bị expire.
- Một đơn hợp lệ chỉ có một **transition** từ `PENDING_PAYMENT` sang `EXPIRED`.
- Nếu chạy lại job với cùng hoặc cutoff muộn hơn, không phát sinh duplicate `order.expired` business event.
- Không đọc nhầm thời gian giữa DB/JVM/UTC/tenant timezone.
- Hai job executions cạnh tranh không làm mất cập nhật thanh toán vừa được xác nhận.
- Khi job fail, metadata/outbox ở trạng thái có thể retry/đối soát; test không gọi một attempt thất bại là thành công.

## 3. Những loại “thời gian” thường bị trộn lẫn trong test

| Khái niệm | Mục đích | Ví dụ | Bằng chứng cần |
| --- | --- | --- | --- |
| Wall-clock của OS/JVM | Thời gian hiện tại theo máy chạy | `Instant.now()` | Không ổn định nếu CI giờ khác |
| Business clock | Nguồn `now` để quyết định hết hạn | `Clock` inject | Có thể cố định/advance theo test |
| Scheduler clock | Thời gian scheduler dùng chọn lần chạy | Cron/Trigger evaluation | Test clock có thực sự chi phối scheduler không? |
| Monotonic elapsed time | Đo duration/timeout | `System.nanoTime()` | Không dùng làm timestamp lịch |
| DB server clock | Thời gian câu lệnh SQL | `now()`/`CURRENT_TIMESTAMP` | Có thể khác test fake clock |
| Event time | Thời gian sự kiện đã xảy ra | `occurredAt` | Không đồng nhất với processing time |
| Processing time | Khi consumer thực xử lý | Job execution timestamp | Bị trễ do queue/load |
| Schedule time | Mốc trigger theo cron | 00:00 Europe/Berlin | Liên quan timezone/DST |

### 3.1. Inject Clock không tự làm @Scheduled chạy

`Clock.fixed(...)` khiến logic `Instant.now(clock)` luôn trả một thời điểm bạn chọn. **Nó không tự tăng tốc JVM timer hoặc cron scheduler**, và mặc định không đổi cách Spring `TaskScheduler` tính thời gian. Một test `clock = fixed(T+1 day)` rồi đợi không có nghĩa cron “tomorrow” đã tới.

### 3.2. `Thread.sleep` không phải đồng hồ nghiệp vụ

```java
Thread.sleep(60_000L);
assertThat(orderRepository.findById(id).orElseThrow().status())
    .isEqualTo(EXPIRED);
```

Đây là phản mẫu trong phần lớn integration tests: chờ 60 giây vẫn không chắc worker đã hoàn tất DB transaction hoặc network request; đồng thời mọi test fail có thể tốn ít nhất một phút. Thay bằng **kích hoạt có kiểm soát** và **chờ điều kiện trạng thái cuối với timeout hợp lý**.

### 3.3. Delay budget và event time không giống nhau

Nếu Order được tạo tại 10:00, timeout nghiệp vụ 15 phút thì `expiresAt=10:15` là domain timestamp. Scheduler tick lúc 10:15:37 vẫn có thể expire order đúng. Test không nên assert scheduler chạy chính xác 10:15:00.000 trên runner; hãy assert **điều kiện selection** và latency SLA riêng khi mục tiêu là timely execution.

## 4. Thiết kế khả kiểm: trigger mỏng, runner có nghiệp vụ

Đặt `@Scheduled` trên một adapter nhỏ, còn business operation nằm trong bean khác:

```java
@Component
final class ExpireOrdersSchedule {
    private final ExpireOrdersRunner runner;

    ExpireOrdersSchedule(ExpireOrdersRunner runner) {
        this.runner = runner;
    }

    @Scheduled(cron = "0 */1 * * * *", zone = "UTC")
    void runEveryMinute() {
        runner.runOnce();
    }
}
```

```java
@Service
final class ExpireOrdersRunner {
    private final Clock clock;
    private final ExpirationService expirationService;

    ExpireOrdersRunner(
            Clock clock,
            ExpirationService expirationService) {
        this.clock = clock;
        this.expirationService = expirationService;
    }

    public ExpirationSummary runOnce() {
        Instant cutoff = clock.instant();
        return expirationService.expireDueOrders(cutoff);
    }
}
```

**Ý nghĩa thiết kế:**

1. Production scheduler gọi đúng `runner.runOnce()`.
2. Integration test cũng có thể gọi `runner.runOnce()` **ngay lập tức** với `Clock.fixed` và DB test thật.
3. Logic transaction, retry, outbox và error policy có thể được test độc lập với wall-clock trigger.
4. Bài test scheduler riêng xác minh `@Scheduled` method được phát hiện và dispatch đúng; không giả rằng mục (2) chứng minh điều đó.

### 4.1. Không cho scheduled adapter chứa mọi side effect

Phản mẫu:

```java
@Scheduled(cron = "0 0 0 * * *")
@Transactional
public void expireEverything() {
    // 200 dòng query, HTTP calls, publish, logging, retry...
}
```

Với thiết kế này, test khó phân biệt “cron không chạy” với “DB query sai” và dễ vướng `@Transactional` proxy semantics. Nên tách **scheduling concern** khỏi **business use case**, để phương thức có transaction được gọi qua Spring bean/proxy thích hợp thay vì self-invocation.

### 4.2. Một lần chạy không nhất thiết xử lý mọi đơn

Nếu DB có hàng triệu orders, runner thường xử lý batch size \(N\), dùng keyset pagination, SKIP LOCKED, checkpoint hoặc retry queue. Test cần biết `runOnce()` xử lý **một batch**, **quét đến hết** hay **kích hoạt worker bất đồng bộ**; tiêu chí PASS khác nhau. Không tự assert “100% orders expired sau một lần” nếu API contract chỉ xử lý tối đa 100 rows mỗi lần.

## 5. Chọn mức test theo điều muốn chứng minh

| Loại test | Cách kích hoạt | Điều được chứng minh | Điều chưa chứng minh |
| --- | --- | --- | --- |
| Unit domain | Gọi pure policy tại `Instant T` | Boundary so sánh `expiresAt` | DB/cron |
| Runner integration | Gọi `runner.runOnce()` | Logic + PostgreSQL/outbox + dependency giả/thật tùy setup | Cron tự gọi runner |
| Adapter delegation | Gọi `schedule.runEveryMinute()` trên bean/test seam | Adapter chuyển quyền đúng | Timer/cron fire tự nhiên |
| TaskScheduler immediate | Dùng scheduler thật `schedule(runner::runOnce, instant)` | Executor/scheduling dispatch, asynchronous completion | Cron expression đã được bind |
| Quartz one-shot | `scheduler.triggerJob(jobKey)` trên scheduler thật | Quartz job detail, JobFactory, execution listeners | Cron trigger misfire nếu không kiểm riêng |
| Cron calculation | Parse/evaluate cron theo zone, clock test | Các mốc tính toán | Worker đã thực thi ở mốc đó |
| Scheduler lifecycle IT | Scheduler thực và controlled short schedule | Cron registration, start/stop, dispatch | Mọi tình huống DST/cluster |
| Full-flow CI | Trigger có kiểm soát + Postgres/Kafka/Testcontainers | Durable workflow effects và idempotency | Production vận hành chính xác mốc 02:00 |

Một bài test tốt ghi rõ **trigger thật hay fake**, **đồng hồ thật hay giả**, **DB/broker thật hay mock**, **job chạy đồng bộ hay bất đồng bộ**. Càng rõ, càng tránh “PASS giả”.

## 6. Dùng java.time.Clock để kiểm tra thời gian nghiệp vụ

Trong Spring, cung cấp `Clock` như một dependency thay vì gọi `Instant.now()` rải khắp domain:

```java
@Configuration
class TimeConfiguration {
    @Bean
    Clock businessClock() {
        return Clock.systemUTC();
    }
}
```

Trong một test context riêng, override bean có chủ đích bằng `@TestConfiguration` hoặc test bean override mechanism tương thích phiên bản Spring Boot/Spring Framework:

```java
@TestConfiguration(proxyBeanMethods = false)
class FixedClockTestConfig {
    @Bean
    @Primary
    Clock fixedTestClock() {
        return Clock.fixed(
            Instant.parse("2026-12-12T10:15:00Z"),
            ZoneOffset.UTC
        );
    }
}
```

`@Primary` giải quyết injection khi tồn tại nhiều `Clock` beans; không cần ghi `spring.main.allow-bean-definition-overriding=true` chỉ để thay bean một cách tùy tiện. Đừng import `FixedClockTestConfig` vào production component scan; `@Import(FixedClockTestConfig.class)` chỉ trong test cần nó.

### 6.1. Kiểm tra trước, bằng và sau expiry

```java
@ParameterizedTest
@CsvSource({
    "2026-12-12T10:14:59Z, false",
    "2026-12-12T10:15:00Z, true",
    "2026-12-12T10:15:01Z, true"
})
void expiryBoundary(String nowValue, boolean expected) {
    Instant expiry = Instant.parse("2026-12-12T10:15:00Z");
    Instant now = Instant.parse(nowValue);

    boolean due = !expiry.isAfter(now);
    assertThat(due).isEqualTo(expected);
}
```

Test này thuần logic, cực nhanh, có ích cho điều kiện cạnh biên. Nó **không kiểm tra SQL WHERE hoặc trạng thái DB**. Cần bổ sung test với PostgreSQL thật để bảo đảm `expires_at <= :cutoff` và transaction cùng theo policy.

### 6.2. Cẩn thận với thời gian trong SQL

Nếu query:

```sql
UPDATE orders SET status = 'EXPIRED'
WHERE status = 'PENDING_PAYMENT'
  AND expires_at <= NOW();
```

`NOW()` là thời gian **database transaction**, không phụ thuộc `Clock.fixed` của JVM. Test có thể fail vì fixture dùng ngày 2030 nhưng DB đang năm khác. Khi muốn test cutoff do scheduler/runner cung cấp, truyền parameter:

```sql
UPDATE orders SET status = 'EXPIRED'
WHERE status = 'PENDING_PAYMENT'
  AND expires_at <= :cutoff;
```

Nếu yêu cầu sản phẩm là DB làm authority clock, hãy test với cơ chế DB clock tương ứng và không tuyên bố đã điều khiển DB time chỉ bằng `Clock`.

## 7. Kiểm thử bằng cutoff tường minh thay vì mutate global clock

Một API nội bộ dễ test:

```java
public interface ExpirationService {
    ExpirationSummary expireDueOrders(Instant cutoff);
}
```

Và trong test:

```java
Instant cutoff = Instant.parse("2026-12-12T10:15:00Z");
arrangeOrders(
    pending("before", cutoff.minusSeconds(1)),
    pending("exact", cutoff),
    pending("after", cutoff.plusSeconds(1)),
    paid("paid", cutoff.minusSeconds(1))
);

ExpirationSummary summary =
    expirationService.expireDueOrders(cutoff);

assertCommittedStatus("before", "EXPIRED");
assertCommittedStatus("exact", "EXPIRED");
assertCommittedStatus("after", "PENDING_PAYMENT");
assertCommittedStatus("paid", "PAID");
```

Các helper `arrangeOrders`, `pending`, `paid`, `assertCommittedStatus` là **test fixture/domain methods minh họa**; phải được hiện thực bằng PostgreSQL Testcontainers và reader ở transaction độc lập. Nếu gọi service `@Transactional` ngay trong test có `@Transactional` rollback, lưu ý fixture/test transaction có thể không commit; đừng suy đó là bằng chứng qua HTTP/job executor thread.

### 7.1. Tại sao không cần advance clock ở bài test này?

Mọi quyết định đều dựa trên **cutoff argument**, nên test không cần chỉnh global time. Điều này tránh làm bẩn Spring `ApplicationContext` dùng chung. Với code cần đọc `Clock` ở nhiều bước, inject clock có kiểm soát để các bước cùng một nguồn thời gian; tránh thay một static mutable clock global khiến parallel tests ảnh hưởng nhau.

### 7.2. Chạy lại cùng cutoff

Sau run đầu, gọi `expireDueOrders(cutoff)` lần nữa. Query phải không expire lại những đơn đã `EXPIRED`; outbox unique key/transition guard ngăn phát event lặp. Nếu method trả `ExpirationSummary.expiredCount()`, lần hai thường `0` theo contract. Đếm event/outbox committed thật; đừng chỉ assert summary.

## 8. Bật lịch ở production, tắt tick tự động trong bài integration test chủ động

Một integration test gọi `runner.runOnce()` tại thời điểm T sẽ không ổn định nếu một `@Scheduled` thật cũng tự chạy đồng thời, đọc fixture và ghi DB trước assertion. Bài test cần **quyền sở hữu thời điểm kích hoạt**.

### 8.1. Cron property có trạng thái vô hiệu hóa rõ ràng

Spring hỗ trợ giá trị cron đặc biệt `"-"` để **disable cron trigger** của `@Scheduled`. Có thể dùng:

```java
@Component
class ExpireOrdersSchedule {
    private final ExpireOrdersRunner runner;

    ExpireOrdersSchedule(ExpireOrdersRunner runner) {
        this.runner = runner;
    }

    @Scheduled(
        cron = "${app.jobs.expiry.cron:-}",
        zone = "${app.jobs.expiry.zone:UTC}"
    )
    public void tick() {
        runner.runOnce();
    }
}
```

```yaml
# application-integration.yml
app:
  jobs:
    expiry:
      cron: "-"
      zone: UTC
```

```yaml
# application-production.yml (mô hình; cấu hình tùy deployment)
app:
  jobs:
    expiry:
      cron: "0 */1 * * * *"
      zone: UTC
```

Trong Spring, `cron = "${app.jobs.expiry.cron:-}"` tham chiếu cấu hình với giá trị mặc định `"-"`. Giá trị này chỉ disable **cron task này**, không tắt các `fixedRate`/`fixedDelay` tasks khác. Cần xác nhận property đã đến **effective ApplicationContext**; profile integration và production được ưu tiên ra sao.

### 8.2. Một lựa chọn khác: conditional scheduling adapter

```java
@Component
@ConditionalOnProperty(
    prefix = "app.jobs.expiry",
    name = "schedule-enabled",
    havingValue = "true"
)
class ExpireOrdersScheduledAdapter {
    private final ExpireOrdersRunner runner;

    ExpireOrdersScheduledAdapter(ExpireOrdersRunner runner) {
        this.runner = runner;
    }

    @Scheduled(cron = "0 */1 * * * *", zone = "UTC")
    public void onTick() {
        runner.runOnce();
    }
}
```

Ở production cấu hình `schedule-enabled=true`, trong test runner integration cấu hình `false` hoặc không khai báo (mặc định không match). Với lựa chọn này, **toàn bộ adapter bean không được tạo**; kiểm thử `@Scheduled` registration phải bật property trong một **context riêng**. Không đồng thời trộn nhiều cơ chế disable mà không xác định effective behavior.

### 8.3. Đừng lạm dụng một property tưởng tượng

Không mặc định rằng `spring.task.scheduling.enabled=false` là công tắc tổng quát của Spring Boot trong mọi phiên bản/configuration. Spring Boot có các properties để điều chỉnh executor/pool, nhưng việc có `@EnableScheduling`, `@Scheduled` hay `SchedulingConfigurer` tùy application. Dùng **feature flag ở chính adapter** hoặc **cron disabled value** mà bạn kiểm soát và test được.

### 8.4. Tắt tick tự động không đồng nghĩa bỏ qua scheduler tests

Nên có hai classes hoặc test slices:

- **RunnerIntegrationTest:** cron bị disable, test gọi `runner.runOnce()` với clock/cutoff có kiểm soát; không có job tự chạy tranh chấp.
- **SchedulingWiringTest:** cron được bật trong context riêng, chứng minh `@Scheduled` adapter được đăng ký, chạy qua executor và dispatch đến runner. Đây là một test focused, không nên yêu cầu đợi đến 00:00 thực.

Nếu chỉ có class đầu, phát biểu kết luận là “runner xử lý đúng khi được gọi”, không phải “cron chạy đúng ở production”.

## 9. MutableClock dành riêng cho từng test: advance thời gian mà không sleep

`Clock.fixed` phù hợp với một thời điểm, nhưng nếu cần mô phỏng nhiều mốc trong **cùng một flow**, có thể dùng một test-only `Clock` có thể dịch thời gian:

```java
final class TestClock extends Clock {
    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    TestClock(Instant initial, ZoneId zone) {
        this.current = new AtomicReference<>(initial);
        this.zone = zone;
    }

    void advance(Duration duration) {
        current.updateAndGet(now -> now.plus(duration));
    }

    void set(Instant instant) {
        current.set(instant);
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId requestedZone) {
        TestClock copy = new TestClock(instant(), requestedZone);
        return copy; // Snapshot clock; không chia sẻ mutable state.
    }

    @Override
    public Instant instant() {
        return current.get();
    }
}
```

Ví dụ dùng `AtomicReference` để tránh data race đơn giản giữa threads, nhưng không hứa toàn bộ nghiệp vụ có deterministic ordering nếu thread pool xử lý concurrent. Nếu cần `withZone` và `advance` chia sẻ **cùng timeline** trên nhiều views, thiết kế shared state thay vì snapshot như trên. Trong thực hành, dùng **một `TestClock` mỗi context/test** và cố định zone, không dựa vào behavior chưa quy định.

### 9.1. Test hai vòng chạy tại hai thời điểm

```java
TestClock clock = new TestClock(
    Instant.parse("2026-12-12T10:00:00Z"),
    ZoneOffset.UTC
);

// Fixture: order sẽ hết hạn lúc 10:15 UTC.
arrangePendingOrder(
    orderId,
    Instant.parse("2026-12-12T10:15:00Z")
);

runner.runOnce(); // Cutoff 10:00.
assertCommittedStatus(orderId, "PENDING_PAYMENT");

clock.advance(Duration.ofMinutes(15));
runner.runOnce(); // Cutoff 10:15.
assertCommittedStatus(orderId, "EXPIRED");
```

`runner` phải nhận **chính instance clock** đang advance. Nếu bean được tạo trước với `Clock.systemUTC()`, biến local `clock` trong test không ảnh hưởng nó. Wire clock qua Spring context hoặc tạo runner với DI trong test rõ ràng.

### 9.2. Mutable singleton clock và parallelism

Nếu một `TestClock` là singleton trong cached Spring context, test A gọi `clock.set(T1)` cùng lúc test B gọi `clock.set(T2)`, cả hai có thể đọc thời gian của nhau. Giải pháp:

- Tránh mutate shared context clock bằng dùng **cutoff parameter**.
- Hoặc dành context/bean clock riêng cho class/test scenario, serialize destructive cases.
- Hoặc dùng test scope/clock abstraction có isolation thiết kế rõ, không dùng static global `Clock`.

Không “khắc phục” bằng thêm `Thread.sleep`; race này đến từ **shared mutable state**, không phải CPU nhanh/chậm.

## 10. Dùng TaskScheduler để phát một lần gần như tức thời

Khi muốn kiểm tra **scheduler dispatch/executor thật** nhưng không đợi cron, Spring `TaskScheduler` có API lên lịch một lần vào một `Instant`:

```java
@Autowired TaskScheduler taskScheduler;
@Autowired ExpireOrdersRunner runner;

@Test
void scheduleOnceDispatchesJobWithoutWaitingForCron()
        throws Exception {
    CountDownLatch completed = new CountDownLatch(1);
    AtomicReference<Throwable> failure =
        new AtomicReference<>();

    Runnable task = () -> {
        try {
            runner.runOnce();
        } catch (Throwable ex) {
            failure.set(ex);
        } finally {
            completed.countDown();
        }
    };

    ScheduledFuture<?> scheduled = taskScheduler.schedule(
        task,
        Instant.now()
    );

    assertThat(scheduled).isNotNull();
    assertThat(completed.await(10, TimeUnit.SECONDS)).isTrue();
    assertThat(failure.get()).isNull();
    assertCommittedBusinessState();
}
```

**Phạm vi bằng chứng:** một TaskScheduler thật đã nhận và dispatch Runnable qua cơ chế scheduling của bean, runner thực thi, trạng thái DB được xác minh. **Chưa chứng minh** `@Scheduled(cron=...)` đã đăng ký đúng expression, zone hay thời gian production; `Instant.now()` ở đây được dùng để **yêu cầu chạy ngay**, không dùng làm `now` nghiệp vụ (runner vẫn có `Clock` riêng).

### 10.1. Bất đồng bộ: chờ completion, không sleep

`schedule(..., now)` thông thường đưa công việc vào executor scheduler; test method có thể tiếp tục **trước khi runnable chạy**. `CountDownLatch`, `CompletableFuture` hoặc Awaitility cần để đợi completion. Đặt timeout cố định để test fail có chẩn đoán thay vì treo vô hạn; trong `finally` cleanup nếu test thiết lập resource riêng.

### 10.2. TaskScheduler thực không tự bảo đảm business transaction

Nếu runnable gọi `@Transactional` service qua Spring proxy, transaction của service nằm trong scheduler worker thread. Test thread có thể có transaction riêng; `@Transactional` trên JUnit test không rollback transaction đã commit ở scheduler thread. Dùng independent committed reader.

### 10.3. Một lớp scheduled task có thể lỗi mà test không thấy

Spring scheduler có `ErrorHandler`/logging behavior theo implementation. Một exception trong `@Scheduled` method có thể được log/suppressed khác cách exception từ test gọi trực tiếp. Trong test schedule Runnable ở trên, bắt lỗi vào `AtomicReference` để không bị **false PASS** chỉ vì latch countDown. Với production scheduling, kiểm tra error reporting, retry/health state và job run ledger thay vì tin executor tự chuyển lỗi sang JUnit thread.

## 11. Kiểm tra `@Scheduled` registration mà không chờ đến ngày mai

Muốn chứng minh Spring thực sự phát hiện annotation, không chỉ gọi trực tiếp `schedule.tick()`:

1. Dựng một test context **bật scheduling** (`@EnableScheduling` nằm trong app config hoặc explicit test config).
2. Cung cấp một schedule/test cron có khoảng cách phù hợp hoặc test-only trigger registration.
3. Inject **probe runner** hoặc job-run ledger để quan sát lần gọi từ scheduler worker.
4. Đợi `CountDownLatch`/Awaitility có thời hạn.
5. Assert ít nhất một trigger thực sự dispatch đúng runner, rồi đóng context/tắt task để không chạy lại.

### 11.1. Tại sao không cần chờ lịch production?

Cron production có thể `0 0 2 * * *` (2 giờ sáng). Test wiring không cần chờ mốc ấy; nó có thể chạy một context với **cron test 1 giây** chỉ để xác minh registration/dispatch. Tuy nhiên, test như vậy **chưa chứng minh exact production cron string**; cần parse/verify production cron expression riêng (phần sau).

Một cron 1 giây có thể tạo nhiều lần gọi ngoài ý muốn. Hãy test với probe/latch, stop/close scheduler ngay sau khi đạt assertion, hoặc dùng TestTaskScheduler kiểm soát time nếu implementation hỗ trợ, và bảo đảm test không chia sẻ DB fixture với auto-tick.

### 11.2. Không dùng quá nhiều TestContext side effects

Đừng để profile integration vừa bật cron mỗi giây cho tất cả job, vừa dùng database của các tests khác. Cô lập context/property, hạn chế scope, khóa ownership và cleanup. `@DirtiesContext` có thể giải quyết một số context cache leakage nhưng không tự xóa PostgreSQL rows hoặc Kafka events đã commit.

### 11.3. Test probe không phải business evidence

```java
CountDownLatch fired = new CountDownLatch(1);
// Test-only runner hoặc listener báo fired.countDown().
assertThat(fired.await(5, TimeUnit.SECONDS)).isTrue();
```

Chứng minh scheduler gọi probe, **không chứng minh** business task đã cập nhật DB nếu business runner bị thay bằng mock. Chạy focused wiring test và runner integration test riêng, hoặc dùng một full-flow scenario với committed state.

## 12. Cron expression, timezone và DST: test lịch chứ không đoán theo máy

Spring `@Scheduled` dùng cron thường có **6 trường**, bao gồm seconds, khác nhiều cron hệ điều hành dùng 5 trường. Ví dụ:

```text
0 */1 * * * *  = tại giây 0, mỗi phút
0 0 2 * * *    = lúc 02:00:00 mỗi ngày trong zone được chọn
0 0 0 * * MON  = lúc 00:00:00 mỗi thứ Hai
```

Xem parser/version Spring thực tế trước khi dùng các toán tử đặc biệt; không trộn cú pháp Spring cron với Quartz cron dù chúng gần giống nhau.

### 12.1. Parse và tính next fire không cần scheduler thread

```java
CronExpression cron =
    CronExpression.parse("0 */15 * * * *");

LocalDateTime base =
    LocalDateTime.of(2026, 12, 12, 10, 7);

LocalDateTime next = cron.next(base);
assertThat(next).isEqualTo(
    LocalDateTime.of(2026, 12, 12, 10, 15)
);
```

Đây là test tính toán `CronExpression` của Spring Framework phiên bản hỗ trợ API này; nó kiểm tra **next execution logic** theo `LocalDateTime`, **không kiểm tra timezone** vì LocalDateTime không có zone. Để kiểm tra zone/DST, cần dùng `ZonedDateTime` và đúng library/API semantics.

### 12.2. Múi giờ lịch không phải timezone của database

Đơn có `expires_at` lưu dạng `Instant` UTC. Cron chạy mỗi ngày theo `Asia/Ho_Chi_Minh`, `Europe/Berlin` hoặc UTC là **lịch khai hỏa job**. Job chạy lúc 02:00 local vẫn có thể dùng `clock.instant()` làm cutoff UTC. Không lưu `LocalDateTime` của business event như một absolute timestamp mà không có zone.

### 12.3. DST làm giờ local biến mất hoặc lặp

Ở zone có daylight saving time, giờ 02:30 có thể **không tồn tại** vào ngày spring-forward hoặc xuất hiện **hai lần** vào ngày fall-back. Test phải định nghĩa policy:

- Skip lần chạy tại local time không tồn tại, hay chuyển đến mốc khác?
- Lần local time lặp lại có được chạy một lần hay hai lần?
- Một daily business operation có cần unique `businessDate` để idempotent bất kể số triggers?

Không ngầm áp “mỗi ngày = đúng 24 giờ”. `Duration.ofDays(1)` cộng 24 giờ trên `Instant` khác với `ZonedDateTime.plusDays(1)` theo local calendar khi DST thay đổi.

### 12.4. Chọn ZoneId tường minh

```java
ZoneId zone = ZoneId.of("Europe/Berlin");
ZonedDateTime local =
    Instant.parse("2026-10-25T00:30:00Z").atZone(zone);
```

Đây là ví dụ về vùng có DST, không phải assertion rằng mọi local schedule đều chạy đúng theo một quy tắc duy nhất. Kiểm tra exact `CronExpression.next(ZonedDateTime)`/Quartz `CronTrigger` behavior theo framework/version đã chọn; phân biệt chính sách sản phẩm với library default.

## 13. Fixed-rate và fixed-delay: không phải hai tên của cùng một lịch

Spring cung cấp các mode phổ biến:

```java
@Scheduled(fixedRate = 10_000L)
public void atFixedRate() { /* ... */ }

@Scheduled(fixedDelay = 10_000L)
public void withFixedDelay() { /* ... */ }
```

| Mode | Mốc kế tiếp tính từ | Tác động khi task chạy lâu |
| --- | --- | --- |
| `fixedRate` | Mốc schedule/start theo rate | Có thể bị dồn/trễ nếu executor bận; concurrency phụ thuộc config |
| `fixedDelay` | Kết thúc của lần chạy trước | Chờ delay sau completion mới đến lần kế |
| `cron` | Calendar expression + zone | Có thể skip/misfire; không mặc định catch up mọi missed ticks |

Không suy `fixedRate` luôn chạy nhiều instances song song. Điều đó phụ thuộc scheduler implementation, pool size và có hay không nhiều scheduled registrations/replicas. Cần đo **actual overlap** bằng latches/job-run IDs thay vì đoán từ annotation.

### 13.1. Test rate/delay không cần ngủ hàng phút

Với thiết kế executor có thể điều khiển, dùng short delays và controlled barriers để kiểm tra thứ tự start/finish; nếu library có virtual scheduler có chức năng advance time, dùng nó cho policy-level tests. Nhưng một `VirtualTimeScheduler` của Reactor **chỉ điều khiển các timers được đặt trên Reactor scheduler ấy**, không tự làm `@Scheduled`/Quartz/OS timer tiến theo virtual time.

### 13.2. Một job mất 90 giây trong lịch 60 giây

Phải định nghĩa hệ thống cho phép overlap, skip tick hay queue backlog. Test tốt sẽ **giữ lần chạy đầu tại checkpoint**, tạo trigger thứ hai có kiểm soát, rồi assert đúng một trong các hành vi đã định:

- Chạy hai instances có isolation/lock phù hợp.
- Skip trigger thứ hai với audit.
- Queue trigger thứ hai để chạy sau.
- Reject trigger vì job already running.

Không chỉ `Thread.sleep(90_000)` để hi vọng bắt được overlap; dùng latches và explicit execution/run IDs.

## 14. Khi test không thể chờ: trigger dịch vụ nghiệp vụ, không gọi thủ thuật reflection

Một API nội bộ rõ ràng:

```java
public record JobExecutionRequest(
    String requestedBy,
    String operationId,
    Instant cutoff
) {}

public record ExpirationSummary(
    int expiredCount,
    int retryableFailures
) {}

@Service
class ExpireOrdersRunner {
    private final ExpirationService service;
    private final Clock clock;

    // Constructor được lược bỏ.

    public ExpirationSummary runOnce() {
        return service.expireDueOrders(clock.instant());
    }

    public ExpirationSummary runAt(Instant cutoff) {
        return service.expireDueOrders(cutoff);
    }
}
```

Đây là **mẫu minh họa về API**, không phải yêu cầu có hai overloads trên mọi sản phẩm. `runAt` chỉ nên được lộ như method nội bộ/test service nếu nghiệp vụ không cho người dùng ngoài tự chọn một cutoff tùy ý; nếu có admin endpoint manual trigger, phải có authorization/audit/idempotency phù hợp.

**Không** dùng reflection gọi private `@Scheduled` method để “test scheduler” vì chỉ chứng minh method body được thực thi. Nếu cần kiểm tra scheduling wiring, dùng test riêng cho adapter/framework dispatch.

## 15. Transaction PostgreSQL của scheduled job và cách đọc kết quả đã commit

Một tác vụ hết hạn đơn phải cập nhật `orders` và ghi `outbox` **trong cùng transaction** nếu contract yêu cầu phát một event cho mỗi transition. Có thể dùng PostgreSQL với optimistic update hoặc row locking.

### 15.1. Schema tối thiểu

```sql
CREATE TABLE orders (
    order_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    status TEXT NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    expired_at TIMESTAMPTZ,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE outbox_events (
    event_id TEXT PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);

CREATE INDEX orders_expiry_scan_idx
    ON orders (expires_at, order_id)
    WHERE status = 'PENDING_PAYMENT';
```

Đây là schema minh họa; production cần tenancy/access policy, foreign keys, partitioning/retention và event schema contract. Index partial phù hợp khi job quét pending orders; benchmark với dữ liệu và query thực thay vì coi nó luôn tối ưu.

### 15.2. Batch với khóa row và transaction

```java
@Service
class JdbcExpirationService {
    private final JdbcTemplate jdbc;

    JdbcExpirationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public ExpirationSummary expireDueOrders(Instant cutoff) {
        List<UUID> selected = jdbc.query(
            """
            SELECT order_id
            FROM orders
            WHERE status = 'PENDING_PAYMENT'
              AND expires_at <= ?
            ORDER BY expires_at, order_id
            LIMIT 100
            FOR UPDATE SKIP LOCKED
            """,
            (rs, rowNum) ->
                (UUID) rs.getObject("order_id"),
            Timestamp.from(cutoff)
        );

        int expired = 0;
        for (UUID id : selected) {
            int updated = jdbc.update(
                """
                UPDATE orders
                SET status = 'EXPIRED',
                    expired_at = ?,
                    version = version + 1
                WHERE order_id = ?
                  AND status = 'PENDING_PAYMENT'
                  AND expires_at <= ?
                """,
                Timestamp.from(cutoff),
                id,
                Timestamp.from(cutoff)
            );

            if (updated == 1) {
                jdbc.update(
                    """
                    INSERT INTO outbox_events
                        (event_id, aggregate_id,
                         event_type, payload)
                    VALUES (?, ?, 'order.expired',
                            jsonb_build_object('orderId', ?))
                    ON CONFLICT (event_id) DO NOTHING
                    """,
                    "order-expired:" + id,
                    id,
                    id.toString()
                );
                expired++;
            }
        }
        return new ExpirationSummary(expired, 0);
    }
}
```

Đây là code **mô hình cho PostgreSQL**; `ExpirationSummary` là type được định nghĩa ở ví dụ trước, `expires_at`/schema phải có migrations, `FOR UPDATE SKIP LOCKED` là PostgreSQL-specific. Event ID theo order như trên phù hợp **chỉ nếu mỗi order có tối đa một transition `PENDING_PAYMENT -> EXPIRED` hợp lệ**; nếu domain cho reopen/re-expire nhiều lần, event identity phải bao gồm transition/version. Đưa retry/DLT/error handling của outbox publisher vào phần riêng.

**Điểm quan trọng:** nếu `UPDATE orders` hoặc insert outbox fail, cả hai rollback nếu chạy trong cùng Spring transaction manager và `@Transactional` được áp qua proxy. Một test gọi trực tiếp `repository.saveAndFlush()` rồi query trong cùng transaction **chưa chứng minh commit**. Transaction service không bao trùm Inventory HTTP call hoặc Kafka producer send ngoài DB transaction.

### 15.3. Test transaction không bám vào test thread

Nếu JUnit test có `@Transactional` mặc định rollback khi test kết thúc, nó **không rollback** một giao dịch đã commit trong thread của `TaskScheduler`, RabbitMQ/Kafka listener hoặc embedded HTTP server. Đồng thời, fixture JUnit tạo trong uncommitted test transaction có thể **không visible** với job chạy thread khác.

Để test:

1. Seed dữ liệu bằng `TransactionTemplate` kết thúc/commit trước trigger, hoặc setup method không có test-managed transaction.
2. Kích hoạt job qua runner/scheduler.
3. Đợi job completion.
4. Query committed state với transaction/connection độc lập, tránh persistence context stale.
5. Cleanup exact IDs sau khi background work quiescent.

### 15.4. `@Transactional` trên adapter và self-invocation

```java
@Scheduled(...)
void tick() {
    this.expireAllInSameBean();  // Nguy cơ bypass transactional proxy
}
```

Với Spring proxy-based transaction management, internal self-invocation có thể không đi qua transaction advice. Đưa transactional work vào **bean khác** được inject như `ExpirationService` hoặc dùng `TransactionTemplate`; test transaction boundary từ committed DB, không chỉ nhìn annotation.

## 16. Một lần gọi runner phải được đo ở ba nguồn dữ liệu

Với hệ thống Order:

| Nguồn | Assertion | Không suy |
| --- | --- | --- |
| Return value `ExpirationSummary` | Count và lỗi đã ghi nhận | DB chắc chắn commit nếu method trả trước async |
| PostgreSQL orders | Đúng rows đổi từ pending thành expired | Kafka đã nhận event |
| PostgreSQL outbox | Có đúng một intent publish cho transition | Consumer downstream đã xử lý |
| Kafka topic | Event thực đã được publish | Inventory đã release hàng |
| Inventory/provider ledger | Một release effect theo operation key | HTTP client chỉ gửi một request |
| Job-run ledger | Run trạng thái COMPLETED/FAILED | Tất cả downstream công việc đã hoàn tất nếu model async |

### 16.1. Đừng chỉ `verify(mock).runOnce()`

```java
verify(runner, times(1)).runOnce();
```

Điều này chỉ chứng minh một **invocation observed by mock/spy**. Nó không bảo đảm transaction commit, update count, outbox uniqueness hoặc trigger scheduling đúng múi giờ. Với integration test, thêm independent committed-state assertions phù hợp.

### 16.2. Trạng thái eventual được kiểm bằng polling có giới hạn

Nếu job ghi outbox rồi worker phát Kafka bất đồng bộ, một test có thể:

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        assertThat(
            readCommittedOrderStatus(orderId)
        ).isEqualTo("EXPIRED");
        assertThat(
            countCommittedOutboxEvents(orderId)
        ).isEqualTo(1);
    });
```

Đây là pattern Awaitility, dùng helpers có DB transaction mới. Nếu test còn yêu cầu Kafka delivery, chờ event có đúng `eventId` bằng consumer thật. Đừng chỉ chờ cứng 2 giây rồi đếm một lần; dưới CI tải cao, async job có thể chưa hoàn tất dù đúng chức năng.

### 16.3. Kiểm tra absence khó hơn presence

Muốn assert “order còn hạn **không bị expired**”, cần bảo đảm run đã hoàn tất qua completion checkpoint, rồi đọc DB. Một lần kiểm tra ngay sau `schedule(...)` có thể thấy `PENDING` đơn giản vì task chưa chạy. Bài test dùng **runner đồng bộ** hoặc completion latch trước khi khẳng định negative result.

## 17. Chồng lấn lịch: hai lần trigger trong khi một job chưa xong

Một job có thể chạy lâu hơn chu kỳ lịch. Nếu 2 nodes cùng có `@Scheduled` hoặc test manual trigger hai lần, ta phải biết **concurrency policy**:

- **Allow overlap:** hai job executions chạy song song nhưng DB update/outbox idempotent.
- **Skip if running:** chỉ một execution tại một thời điểm; lần khác ghi trạng thái SKIPPED.
- **Queue:** nhận request lần hai nhưng xử lý sau run đầu.
- **Fail/reject:** từ chối với reason code `ALREADY_RUNNING`.

Không có một đáp án đúng cho mọi sản phẩm. Định nghĩa semantics từ business requirement rồi kiểm thử đúng.

### 17.1. Checkpoint để tái hiện overlap

```java
CountDownLatch firstEntered = new CountDownLatch(1);
CountDownLatch releaseFirst = new CountDownLatch(1);
AtomicInteger concurrent = new AtomicInteger();
AtomicInteger peak = new AtomicInteger();

Runnable controlledJob = () -> {
    int active = concurrent.incrementAndGet();
    peak.accumulateAndGet(active, Math::max);
    try {
        firstEntered.countDown();
        if (!releaseFirst.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                "Test did not release first execution"
            );
        }
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new RuntimeException(e);
    } finally {
        concurrent.decrementAndGet();
    }
};
```

Đây là **test probe skeleton**; để chạy hai executions đồng thời cần executor/scheduler có concurrency phù hợp, dùng futures và đợi completion. Nếu chỉ một scheduler thread, lần thứ hai có thể queue thay vì overlap. Test phải xác định chính xác nó đo **scheduler pool behavior** hay **business lock**.

### 17.2. Unique DB key là lớp phòng thủ cuối cùng

Ngay cả khi distributed lock hứa “chỉ một job chạy”, lock có thể hết hạn/mất kết nối; DB update có `WHERE status='PENDING_PAYMENT'` và unique outbox event ID vẫn giúp một order transition không bị ghi hai lần. Kết hợp **application lock** với **idempotent data writes** thay vì chỉ dựa vào một mutex in-memory.

### 17.3. Bài test hai runner instances thật

Muốn chứng minh cluster-safe scheduling:

1. Khởi động **hai Spring Boot worker instances** hoặc hai executors dùng shared PostgreSQL test database.
2. Seed cùng một tập orders và job state.
3. Kích hoạt cả hai gần đồng thời bằng barrier.
4. Quan sát lock claim/lease hoặc `SKIP LOCKED` row allocation.
5. Assert không double-transition, không duplicate outbox/business effects.
6. Kiểm tra cả trường hợp holder bị kill trước release.

Hai lần gọi cùng một synchronized Java method trong **một JVM** không chứng minh khóa phân tán giữa hai application instances.

## 18. Distributed lock, lease và fencing: đừng test chỉ bằng hai câu lệnh

Trong môi trường nhiều replicas, mỗi replica có thể đăng ký cùng `@Scheduled` annotation và cùng tick. Cần chiến lược tùy yêu cầu:

| Cơ chế | Khả năng | Giới hạn cần test |
| --- | --- | --- |
| In-memory `synchronized`/`Lock` | Bảo vệ trong một JVM | Không bảo vệ hai pods |
| PostgreSQL `FOR UPDATE SKIP LOCKED` | Phân chia rows cho concurrent workers | Không tự làm chỉ có một **whole job** |
| DB lease table | Có thể claim một job tại một mốc | Lease expiry, clock skew, stale owner |
| ShedLock-like library | Lock cho scheduled execution qua shared store | Lock TTL, crash recovery, DB/connectivity |
| Redis lock | Coordination dùng Redis | TTL, failover, stale owner và fencing |
| Quartz clustered JDBC store | Cluster-aware job acquisition | Misfire, store config, instance IDs, DB availability |

### 18.1. Lease hết hạn khi job vẫn đang chạy

Ví dụ job A lấy lease 30 giây nhưng bị block 50 giây. Job B thấy lease hết hạn và bắt đầu xử lý. Nếu A hồi phục và tiếp tục ghi, có **hai owners** cùng hoạt động. Một lock `SET NX PX` hoặc DB lease **không tự loại bỏ stale worker**. Với effects đòi exclusivity cao, cần **fencing token/generation** được checked bởi resource writer hoặc DB conditional versioning, ngoài idempotency.

### 18.2. Test crash của lock holder

1. Tạo holder A, acquire lock, đứng tại checkpoint.
2. Kích hoạt runner B, assert B không phá policy khi A còn sở hữu.
3. Kill A (không graceful) và advance/fake lease clock hoặc đợi TTL ngắn trong **isolated test**.
4. B có thể claim/recover sau lease expiry theo contract.
5. Nếu A có thể sống lại/chạy tiếp (network pause thay vì kill), stale A không được overwrite kết quả của B.

Không tăng TTL xuống 1 millisecond rồi hy vọng CI sẽ test đúng: cần clock/lease interface có thể điều khiển hoặc checkpoint phù hợp. Bài kiểm tra Redis/Postgres store thật quan trọng khi claim **distributed coordination**.

### 18.3. Lock khác idempotency

Lock giảm số workers thực thi đồng thời, idempotency ngăn **hiệu ứng nghiệp vụ trùng** khi có retries, overlapping triggers hoặc resume sau crash. Nếu job mất lock sau khi đã gửi Inventory request, việc “chỉ một holder” không tự thu hồi remote effect. Test nên đối chiếu ledger của external provider khi job có side effect ra ngoài DB.

## 19. Cố định run identity: một ngày/mốc nghiệp vụ khác một lần thử

Một scheduler có thể kích hoạt cùng logical operation nhiều lần, đặc biệt sau restart, retry hoặc admin manual trigger. Phân biệt:

```text
logicalJobKey = expire-pending-orders:2026-12-12:tenant-A
attemptId     = 0a6b...   (thay đổi mỗi attempt)
scheduleId    = production-expiry-cron
triggerSource = CRON / MANUAL / RECOVERY
cutoff        = 2026-12-12T10:15:00Z
```

Một lần retry cùng logical operation thường giữ logical key; attempt ID thay đổi để trace. Khi quét toàn bộ backlog theo cutoff, không nhất thiết chỉ một logical job mỗi ngày: cần xác định identity **theo business period, partition, entity transition hoặc batch**.

### 19.1. Job-run ledger

```sql
CREATE TABLE job_runs (
    run_id UUID PRIMARY KEY,
    job_name TEXT NOT NULL,
    logical_key TEXT NOT NULL,
    status TEXT NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ,
    error_code TEXT
);

CREATE INDEX job_runs_logical_idx
    ON job_runs(job_name, logical_key);
```

Nếu business contract yêu cầu **một COMPLETED result cho logical operation** bất kể bao nhiêu retries, schema thường cần thêm unique/conditional constraints hoặc separate operation state table. **Không** đặt `UNIQUE(job_name, logical_key)` ngay trên bảng attempts nếu muốn lưu nhiều attempts của cùng logical key; cần tách `job_operations` và `job_attempts` hoặc dùng constraint tương ứng.

### 19.2. Test run ledger không thay business state

Một `job_runs.status=COMPLETED` có thể chỉ nghĩa “job runner đã hoàn tất enqueue work”, chứ chưa nghĩa consumer đã cập nhật Inventory/Kafka. Define completion semantics và assert committed orders/outbox/provider ledger theo scope. Nếu job thất bại giữa chừng, ledger phải ghi `FAILED/RETRYABLE` theo transaction strategy, không bị rollback mất mọi dấu vết chỉ vì business transaction fail.

## 20. Quartz: triggerJob thay vì đợi CronTrigger thật tới mốc

Với ứng dụng dùng Quartz, có thể giữ `JobDetail` production-like nhưng test **kích hoạt ngay** bằng API Quartz:

```java
@Component
public class ExpireOrdersQuartzJob implements Job {
    private final ExpireOrdersRunner runner;

    public ExpireOrdersQuartzJob(ExpireOrdersRunner runner) {
        this.runner = runner;
    }

    @Override
    public void execute(JobExecutionContext context)
            throws JobExecutionException {
        try {
            runner.runOnce();
        } catch (RuntimeException ex) {
            throw new JobExecutionException(ex);
        }
    }
}
```

Job sử dụng constructor DI giả định Quartz JobFactory/Spring integration đã cấu hình phù hợp. Không phải mọi Quartz configuration tự inject constructor này; kiểm tra `SpringBeanJobFactory`/auto-configuration và tạo `JobDetail` theo đúng application setup.

### 20.1. Kích hoạt Quartz từ JUnit

```java
@Autowired Scheduler quartzScheduler;
@Autowired JdbcTemplate jdbc;

@Test
void quartzTriggerJobRunsImmediately() throws Exception {
    JobKey key = JobKey.jobKey(
        "expireOrders", "maintenance"
    );
    assertThat(quartzScheduler.checkExists(key)).isTrue();

    // Nếu test profile tắt auto-start, khởi động có chủ đích.
    if (!quartzScheduler.isStarted()) {
        quartzScheduler.start();
    }
    quartzScheduler.triggerJob(key);

    await()
        .atMost(Duration.ofSeconds(15))
        .untilAsserted(() -> {
            assertThat(readCommittedExpiredOrderCount())
                .isEqualTo(1);
        });
}
```

`triggerJob(JobKey)` yêu cầu `JobDetail` tồn tại; nếu JobDetail không có cron trigger và cần tồn tại độc lập, khai báo nó như **durable job**. Với test Quartz real dispatch, dùng `JobListener`/run ledger để nhận biết completion. Chỉ kiểm tra expired count có thể PASS vì một trigger tự động khác chạy; tắt/kiểm soát cron trigger và dùng fixture/run ID riêng.

### 20.2. Không đồng nhất triggerJob với CronTrigger semantics

`triggerJob` chứng minh Quartz Scheduler có thể dispatch một job có `JobDetail` và JobFactory phù hợp. Nó **không tự chứng minh** cron string, timezone, misfire instruction, persisted triggers hay cluster failover. Viết tests riêng cho `CronTrigger`, `getNextFireTime()`, `misfireInstruction`, JDBC job store và cluster behavior khi thuộc contract.

### 20.3. Quartz job concurrency

`@DisallowConcurrentExecution` trên Quartz Job class có semantics ngăn concurrent executions của **cùng JobDetail/JobKey** theo Quartz configuration, không phải một distributed mutex cho mọi hệ thống. Test hai triggers của cùng job key, khác job keys và (nếu clustered) hai scheduler instances cùng JDBC store; kiểm chứng effective behavior. Không suy “annotation có rồi” là tất cả effects outside DB exactly once.

### 20.4. Misfire khác manual trigger

Nếu scheduler down lúc cron 02:00 và restart 03:00, Quartz có thể áp **misfire policy**: fire now, skip hoặc reschedule theo cấu hình. `triggerJob` trong test chủ động tạo một manual firing, **không tái hiện tự động** misfire decision. Để test misfire phải tạo persisted trigger đã quá hạn trong controlled Quartz store/clock/setup, restart scheduler thật và quan sát trigger state/results.

## 21. Spring Batch, Quartz và @Scheduled: công cụ khác nhau, test oracle khác nhau

| Hệ thống | Đơn vị điều phối | Trạng thái cần kiểm tra |
| --- | --- | --- |
| Spring `@Scheduled` | Method + timer/cron registration | Tick, delegate, completion (app-defined) |
| Spring `TaskScheduler` | Scheduled Runnable/Trigger task | Future, dispatch, exception |
| Quartz | JobDetail, Trigger, Scheduler, JobStore | JobKey, trigger state, misfire, recovery |
| Spring Batch | Job, JobExecution, StepExecution, JobRepository | Job parameters, status, read/write counts, restartability |
| External Kubernetes CronJob | Pod/job created by cluster controller | Schedule, concurrencyPolicy, deadline, pod result |
| External cloud scheduler | Event/HTTP/pubsub invocation | Delivery/retry/identity, downstream idempotency |

Spring Batch `JobLauncher.run(job, params)` cho phép kích hoạt batch job trực tiếp; nó chứng minh batch execution và repository/steps theo setup, **không chứng minh external cron đã fire**. Nếu production dùng Kubernetes CronJob, một Spring `@Scheduled` test không thay thế kiểm tra CronJob manifest/controller behavior. Chọn adapter test theo **cơ chế thực được triển khai**, không cố đưa tất cả vào một annotation.

## 22. Khi tác vụ bị restart giữa chừng: checkpoint và khả năng chạy tiếp

Một scheduled batch job có thể:

```text
10:00:00  Trigger starts run 15
10:00:01  Job selects 100 pending orders
10:00:04  First 40 orders committed
10:00:05  Worker process crashes
10:01:00  New trigger starts run 16
```

Nếu cả 100 orders được xử lý trong một DB transaction, crash trước commit có thể rollback toàn bộ local DB changes. Nếu job commit theo chunks, 40 orders đã commit **không tự biến mất**. Nếu job còn gửi HTTP Inventory trước crash, kết quả ở provider có thể đã commit, dù DB transaction rollback.

### 22.1. Chọn resume semantics

| Thiết kế | Sau crash | Test cần xác minh |
| --- | --- | --- |
| Một transaction lớn | Rollback toàn batch khi crash | Không có partial committed DB rows, lock timeout phù hợp |
| Chunk transactions | Các chunks đã commit tồn tại | Restart không double-process chunks đã hoàn tất |
| Cursor/checkpoint | Resume sau last processed key | Cursor atomically consistent với data mutations |
| Status-based retry | Scan rows chưa `EXPIRED` | Không có rows bị bỏ sót/transition lặp |
| Durable workflow state | Resume theo `PENDING/PROCESSING/DONE` | Lease timeout/recovery không kẹt vĩnh viễn |
| Spring Batch JobRepository | `JobExecution`/`StepExecution` persisted | Restart cùng JobInstance theo JobParameters policy |

### 22.2. Test crash có checkpoint, không random sleep

Để kiểm chứng resume ở chunk 40/100:

1. Seed 100 rows trong PostgreSQL Testcontainer.
2. Khởi động job worker process riêng với chunk size 20.
3. Dùng test-only checkpoint sau khi 2 chunks đã commit.
4. Quan sát 40 rows đã commit từ connection độc lập.
5. Kill worker không graceful.
6. Khởi động worker mới với cùng durable state/key, trigger recovery.
7. Assert đủ 100 rows cuối cùng và **mỗi transition/outbox event đúng một lần**.

Nếu chỉ gọi `runner.runOnce()` và nó return thành công, chưa kiểm tra crash/restart. Nếu job worker ở cùng JVM với JUnit, không thể kill toàn JVM rồi tiếp tục assertions; cần process/container riêng hoặc test seam mô phỏng failure được ghi rõ giới hạn.

### 22.3. Cẩn trọng với persisted cursor

Phản ví dụ: lưu `last_processed_id=40` **trước** khi update row 40 commit; crash khiến job skip row 40 sau restart. Ngược lại update rows commit nhưng cursor chưa lưu có thể khiến replay; idempotency guard giúp xử lý. Test chèn lỗi ở **hai thứ tự** commit cursor/data để xác minh correctness.

### 22.4. Retry job không được tái sinh operation ID bừa bãi

Nếu mỗi retry publish event có ID ngẫu nhiên dù business transition là một, consumer có thể xem đó là nhiều events hợp lệ. Chọn event ID ổn định theo entity transition hoặc unique outbox record, và attempt ID riêng cho tracing. Với external Inventory release, giữ idempotency key qua retry cùng logical operation.

## 23. Outbox, Kafka và tác vụ định kỳ: tạo intent cùng transaction

Một tác vụ có thể thay đổi PostgreSQL rồi publish Kafka. Không có transaction phân tán tự động bao cả hai:

```mermaid
flowchart LR
    R["ExpireOrdersRunner"] --> TX["PostgreSQL transaction"]
    TX --> ORD[("orders.status=EXPIRED")]
    TX --> OUT[("outbox order.expired")]
    OUT --> PUB["Outbox publisher scheduled / event-driven"]
    PUB --> K[("Kafka broker")]
    K --> C["Downstream consumer"]
    C --> INV["Inventory release, idempotent"]
```

### 23.1. Tại sao không publish ngay trong transaction rồi tin mọi thứ đồng bộ?

Nếu producer send thành công nhưng PostgreSQL rollback, downstream thấy event cho order không thực sự expired. Nếu PostgreSQL commit trước rồi broker down, Order EXPIRED nhưng event chưa có ở Kafka. Với **transactional outbox**, job ghi order transition và intent publish trong cùng DB transaction; publisher retry sau broker recovery. Điều này giảm lost intent nhưng event có thể được phát lại khi Kafka ack thành công mà marker `published_at` chưa commit.

### 23.2. Một bài test có hai trigger chủ động

1. **Expire job trigger:** gọi runner ở cutoff T, assert Order EXPIRED và outbox event E đã commit.
2. **Outbox publish trigger:** điều khiển publisher một lần (hoặc chạy worker/broker thật), assert Kafka nhận E.
3. **Downstream completion:** chờ consumer đọc E, assert Inventory release một lần theo operation key.

Việc chia rõ giúp không phải chờ hai scheduled jobs tình cờ tick cùng lúc trên CI. Khi một hệ thống dùng event-driven publisher, kích hoạt qua sự kiện/worker API phù hợp, không gắn `@Scheduled` giả vào production chỉ để test.

### 23.3. Broker lỗi và recovery

Khi Kafka Testcontainer không reachable, expire job vẫn có thể commit Order + outbox nếu chính sách cho phép; outbox publisher không đánh dấu sent thành công. Sau broker recovery, publisher gửi lại cùng E và consumer xử lý duplicate-safe bằng inbox/idempotency. Test cần kiểm tra committed DB/outbox, producer acknowledgement và consumer effect riêng; không chỉ `verify(kafkaTemplate).send(...)`.

### 23.4. HTTP dependency trong job

Nếu expire job gọi Inventory HTTP release, **timeout sau khi provider commit** là kết quả chưa rõ: retry giữ operation key cũ, provider có thể nhận hai requests nhưng chỉ một release effect. Cần provider-side ledger hoặc stateful Inventory test service; WireMock stub 200 hai lần không tự chứng minh provider idempotency.

## 24. Failure injection: test ranh giới thay vì sleep để bắt race

Một tác vụ có nhiều mốc:

```text
t0  Scheduler decides task is due
t1  Job execution is dispatched
t2  Business lock acquired (if any)
t3  Database candidates selected
t4  Database transaction committed
t5  Outbox publisher picked event
t6  Kafka broker acknowledged event
t7  Downstream consumer committed effect
t8  Job-run ledger marked COMPLETED
```

Đừng giả định `t8` sau `t7` nếu workflow async. Đặt `COMPLETED` theo contract: “local expire pass completed” có thể xảy ra trước “Inventory released”.

### 24.1. Chèn lỗi tại đúng thời điểm

| Mốc fault | Outcome có thể | Cần kiểm tra |
| --- | --- | --- |
| Trước `t1` | Job chưa chạy | Không có business side effects; trigger có thể retry |
| Sau `t1`, trước `t2` | Execution chờ lock | Không double-run/đói tài nguyên |
| Sau `t2`, trước `t4` | DB transaction rollback khi crash | Không có orphan outbox |
| Sau `t4`, trước `t5` | Order+outbox commit, chưa publish | Publisher recover |
| Sau `t6`, trước marker published | Kafka có event dù DB chưa đánh dấu published | Duplicate delivery tolerated |
| Sau Inventory commit, trước HTTP response | Remote effect có, job không nhận ack | Idempotent retry/reconciliation |
| Sau completion, trước manual caller response | Job thành công nhưng manual trigger timeout | Stable logical key, no duplicate |
| Trước shutdown/lease expiry | Job đang chạy, node mất | Recovery, stale-owner protection |

### 24.2. Test seam: signal, block, release

```java
interface JobCheckpoint {
    void reached(String phase, String runId);
}

final class BlockingCheckpoint implements JobCheckpoint {
    final CountDownLatch reached = new CountDownLatch(1);
    final CountDownLatch release = new CountDownLatch(1);

    @Override
    public void reached(String phase, String runId) {
        if (!"after-db-commit".equals(phase)) return;
        reached.countDown();
        try {
            if (!release.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Test never released job checkpoint"
                );
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new RuntimeException(ex);
        }
    }
}
```

Đây là **test-only synchronization design**, không phải API Spring có sẵn. Chỉ gọi `checkpoint.reached("after-db-commit", runId)` **sau khi transaction method đã return và thật sự commit**, không đặt ngay sau `saveAndFlush()` trong transaction. Với multi-process test, JUnit cần IPC/test endpoint nhận signal, không dùng `CountDownLatch` giữa hai JVM.

### 24.3. Giải phóng checkpoint an toàn

```java
try {
    triggerInBackground();
    assertThat(checkpoint.reached.await(5, TimeUnit.SECONDS))
        .isTrue();
    assertDatabaseCommitted();
    injectFaultOrTriggerCompetitor();
} finally {
    checkpoint.release.countDown();
}
```

Nếu test fail trước release latch, job thread có thể giữ connection/lock khiến các tests tiếp theo treo. Đặt bounded timeout trong checkpoint, `finally` release, đóng futures/executors và bảo đảm fixture chỉ thuộc test.

### 24.4. Injected exception khác real network outage

Mockito mock `InventoryClient` ném `SocketTimeoutException` có ích để test retry classification; nó **không chứng minh** TCP timeout, TLS, DNS, connection-pool recovery hoặc provider đã commit. Với network boundary, dùng HTTP stub chạy trên socket hoặc Toxiproxy/Testcontainers và nhận biết chính xác phase fault.

## 25. Spring Batch: chạy bằng JobLauncher, kiểm tra JobRepository thật

Nếu sản phẩm dùng Spring Batch, `JobLauncher` là điểm kích hoạt test không cần đợi `@Scheduled`:

```java
@Autowired JobLauncher jobLauncher;
@Autowired Job expireOrdersBatchJob;

@Test
void batchJobCanBeLaunchedOnDemand() throws Exception {
    JobParameters params = new JobParametersBuilder()
        .addString("businessDate", "2026-12-12")
        .addString("testRunId", UUID.randomUUID().toString())
        .toJobParameters();

    JobExecution execution =
        jobLauncher.run(expireOrdersBatchJob, params);

    await()
        .atMost(Duration.ofSeconds(15))
        .untilAsserted(() ->
            assertThat(execution.getStatus())
                .isEqualTo(BatchStatus.COMPLETED)
        );
    assertCommittedBusinessState();
}
```

`Job`, `JobParameters`, `JobExecution` và `BatchStatus` thuộc Spring Batch. Một số JobLauncher implementations chạy đồng bộ, một số bất đồng bộ; với async launch, có thể cần reload `JobExecution` từ **JobRepository/JobExplorer** thay vì tin object state local luôn phản ánh thay đổi mới nhất. Đây là skeleton: `expireOrdersBatchJob` và business fixture phải được provision, JobRepository cần datasource/schema theo Batch version.

### 25.1. JobParameters là JobInstance identity

Spring Batch phân biệt `JobInstance` bằng job name và **identifying JobParameters**. Nếu thêm `testRunId=UUID` như identifying parameter cho mỗi retry, bạn đang tạo **JobInstance mới**, không phải restart cùng instance đã fail. Để test **restartability**, giữ identifying parameters đúng logical run và điều chỉnh API start/restart theo Batch semantics; dùng non-identifying attempt metadata khi cần.

### 25.2. Test JobRepository cần DB thật

Với PostgreSQL Testcontainer/Spring Batch JDBC JobRepository, có thể assert `JobExecution`, `StepExecution`, read/write/skip counts, failure status và persisted execution context sau kill/restart. In-memory test repository/fake launcher không chứng minh transaction/checkpoint persistence qua process restart.

### 25.3. Không đồng nhất step skipped với business already done

Một job restart có thể skip một step theo Batch metadata, nhưng external HTTP side effects trước crash vẫn cần idempotency. Test đúng source: DB row state, outbox record, provider ledger và JobRepository status. Không chỉ assert `BatchStatus.COMPLETED`.

## 26. Các mốc lịch có liên quan business day, tenant và calendar

Một “daily job” không nhất thiết chạy ở UTC midnight. Ví dụ sản phẩm cần tổng hợp doanh thu tenant theo ngày làm việc ở timezone tenant:

```text
tenant-A zone = Asia/Ho_Chi_Minh
tenant-B zone = Europe/Berlin
jobName = close-day
businessDate = 2026-12-12 (theo tenant zone)
```

### 26.1. Tính boundary bằng ZonedDateTime

```java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate businessDate = LocalDate.of(2026, 12, 12);

Instant start = businessDate
    .atStartOfDay(zone).toInstant();
Instant endExclusive = businessDate
    .plusDays(1)
    .atStartOfDay(zone).toInstant();
```

Khoảng `[start,endExclusive)` tránh lỗi so sánh timestamp “23:59:59.999” và phù hợp với DST days dài 23 hoặc 25 giờ ở zones có DST. Query SQL dùng `created_at >= :start AND created_at < :endExclusive`, truyền `Instant`/timezone-aware types, không ép mọi tenant một zone.

### 26.2. BusinessDate khác execution timestamp

Nếu daily aggregation cho 2026-12-12 bị trễ tới 2026-12-13, `businessDate` vẫn là 2026-12-12. Không dùng `LocalDate.now()` khi chạy lại job để tự đổi business date; manual trigger/recovery phải chỉ định logical period rõ. Test “chạy bù ngày hôm qua” bằng cutoff/period argument và DB fixture, không lùi đồng hồ hệ điều hành.

### 26.3. Calendar exceptions

Nếu job chạy vào cuối tháng, ngày làm việc hoặc ngày lễ, cần calendar service/hợp đồng riêng: business holidays, weekends, end-of-month, leap day, timezone. Test inject **calendar fixture có phiên bản/nguồn rõ** để chọn due periods, không điều khiển lịch bằng static giả định. Cron chỉ biết mốc giờ/ngày theo parser, không tự hiểu mọi business calendar.

### 26.4. Misfire và catch-up policy

Nếu hệ thống không chạy ba ngày, khi trở lại có thể **skip** mốc cũ, **fire once** để xử lý backlog, **run once per missed businessDate**, hoặc **batch catch-up** theo cutoff lớn. Một test chỉ kiểm tra “job chạy lại khi start” chưa chứng minh catch-up policy. Seed nhiều logical periods, manual-trigger/recover mỗi period, assert job-run ledger và business state theo policy.

## 27. Test sự kiện bất đồng bộ sau job: không dùng sleep làm điều kiện thành công

Khi job chạy:

```text
ExpireOrdersRunner -> PostgreSQL orders/outbox
OutboxPublisher     -> Kafka
InventoryConsumer   -> external Inventory
```

Một test có thể có ba mốc hoàn thành: **local completion** (orders/outbox commit), **publish completion** (Kafka ack), **downstream completion** (provider commit).

### 27.1. Awaitility theo invariant

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        assertThat(
            readCommittedOrderStatus(orderId)
        ).isEqualTo("EXPIRED");
        assertThat(
            readCommittedInventoryReleaseCount(operationKey)
        ).isEqualTo(1);
    });
```

Điều kiện cuối phải đọc **source of truth** thật, không đọc mock counter thay cho external provider state. Nếu Inventory được stub stateless và chỉ có HTTP request journal, bằng chứng chỉ tới mức **request được gửi**, chưa tới mức provider effect commit.

### 27.2. Poison events và permanent failures

Consumer downstream có thể fail vì event schema sai. Scheduled job đã commit outbox đúng vẫn có thể cần DLT/alert/retry; test nên phân biệt `Job COMPLETED locally` với `End-to-end completed`. Nếu job runner nuốt exception rồi trả success, job-run ledger/metrics phải phản ánh partial failure theo contract.

### 27.3. Tránh negative assertion quá sớm

Sau manual trigger, `countEvents("order.expired")=0` trong 100 ms không chứng minh event sẽ không bao giờ được publish. Để kiểm tra event không tạo cho order chưa quá hạn, hãy chờ **expire transaction completion** rồi assert không có outbox record trong database. Nếu publisher có background queues, cần quiescent checkpoint hoặc observation window có ý nghĩa.

## 28. Manual trigger endpoint: hữu ích khi cần, nguy hiểm nếu mở ra ngoài

Một số sản phẩm cần cho operator kích hoạt job khi cần (backfill, retry, maintenance). Có thể định nghĩa API internal:

```http
POST /internal/jobs/expire-orders/runs
Authorization: Bearer <operator-test-token>
Idempotency-Key: expire-orders:tenant-A:2026-12-12
Content-Type: application/json

{"tenantId":"tenant-A","cutoff":"2026-12-12T10:15:00Z"}
```

Response có thể `202 Accepted` kèm `runId` nếu job chạy async, hoặc `200 OK` với `ExpirationSummary` nếu operation chạy đồng bộ theo contract. Không tự chọn 200 hay 202 mà không xem workflow semantics.

### 28.1. Đừng bật endpoint test-only trong production một cách tình cờ

Nếu endpoint chỉ dành cho integration tests, hãy tạo `@Profile("integration")`/conditional test configuration với **mặc định tắt trong production**, network restrictions và test-only credentials. Đừng dùng `@Profile("!prod")` nếu developer/staging có tài nguyên dùng chung mà bạn không muốn job bị trigger tùy ý.

Nếu manual trigger là một **tính năng production thật**, bảo vệ bằng Spring Security authorization, rate-limit, request validation, audit, concurrency control và scope theo tenant. Một client không được chọn arbitrary tenant/cutoff nằm ngoài phạm vi được cấp.

### 28.2. Tách trigger acceptance với completion

```text
POST /runs -> 202 Accepted, runId=R
GET /runs/R -> RUNNING
GET /runs/R -> COMPLETED / FAILED / RETRYABLE
```

Test kiểm tra `202` là bằng chứng yêu cầu **đã được chấp nhận**, chưa là business completion. Poll job-run endpoint hoặc đọc committed ledger với timeout và correlation ID; nếu `GET /runs/R` trả COMPLETED ngay khi enqueue, định nghĩa đó rõ trong contract.

### 28.3. Manual retry phải có idempotency key

Client có thể timeout khi `POST /runs` đã được server tiếp nhận, rồi gọi lại. Dùng một stable operation key cho cùng logical run, DB uniqueness/claim state và policy `ALREADY_RUNNING`/`COMPLETED` rõ để không tạo hai parallel executions ngoài ý muốn.

### 28.4. Unit test endpoint không thay scheduler integration

Một `MockMvc` test gọi manual endpoint chứng minh HTTP controller/security mapping theo test environment. Nó không chứng minh production `@Scheduled` hay Quartz CronTrigger sẽ dispatch. Tách manual API tests, runner integration và scheduler wiring/cron tests.

## 29. Observability và test oracle: lần chạy nào đã xử lý đơn nào?

Với background tasks, logs thường xuất hiện sau khi HTTP request test đã kết thúc; test phải có **correlation IDs** đủ để biết outcome thuộc đúng run.

```text
testRunId          = it-20261212-7ca2
jobName            = expire-orders
logicalJobKey      = expire-orders:tenant-A:2026-12-12
runId              = 45cf...
attemptId          = 3eea...
triggerSource      = TEST_MANUAL
configuredZone     = UTC
cutoff             = 2026-12-12T10:15:00Z
startedAt          = 2026-12-12T10:15:01Z
completedAt        = 2026-12-12T10:15:01Z
selectedCount      = 4
expiredCount       = 3
skippedCount       = 1
outboxEventCount   = 3
failureCode        = null
commitStatus       = COMMITTED
```

Giá trị trên là **log minh họa**. Thời gian đã chọn không bắt buộc test phải đạt chính xác millisecond đó; job-run ledger và committed state mới là bằng chứng kết quả. Không log passwords, bearer tokens, payload chứa PII hoặc raw tenant personal data; dùng aliases/sanitized IDs theo chính sách.

### 29.1. Các trạng thái phải được định nghĩa

| Trạng thái | Ý nghĩa gợi ý | Điều chưa được suy ra |
| --- | --- | --- |
| `SCHEDULED` | Có trigger/run request đã ghi | Executor đã nhận |
| `QUEUED` | Có yêu cầu được enqueue | Task đã bắt đầu |
| `RUNNING` | Worker đã claim execution | DB business commit xong |
| `SKIPPED` | Policy bỏ qua do lock/không có work | Mọi rows đã xử lý từ trước |
| `COMPLETED` | Scope completion theo contract | Mọi downstream async effect nếu chưa await |
| `FAILED` | Attempt fail vĩnh viễn theo policy | Không có partial committed side effect |
| `RETRYABLE` | Cần retry/recovery | Retry đã chạy |

Không dùng những trạng thái này như API cố định cho mọi thư viện; tên/meaning thuộc domain, Quartz và Spring Batch có riêng status model.

### 29.2. Job metrics không thay DB assertions

Một counter `job_runs_total{status="success"}` hữu ích để monitoring nhưng có thể được increment trước commit hoặc mất khi process crash, tùy implementation. Test cần đối soát **run ledger / business DB / broker/provider** trong những scenarios quan trọng. Metrics/traces giúp chẩn đoán, không phải source of truth thay transaction.

### 29.3. Ghi mốc thực tế và mốc mong đợi

Đối với cron, ghi **scheduled fire time**, **actual start time** và **finished time** riêng khi framework hỗ trợ. Nếu actual start trễ vì executor bận, đó khác lỗi tính cron timezone. Đối với manual trigger, ghi explicit `triggerSource=MANUAL` để không dùng nhầm nó làm bằng chứng production cron.

### 29.4. Diagnostic khi lỗi phải nêu tên boundary

Một failure report có thể gồm:

```text
SCHEDULER_DISPATCH_TIMEOUT
JOB_LOCK_NOT_ACQUIRED
DB_TRANSACTION_ROLLBACK
OUTBOX_PUBLISH_RETRYABLE
KAFKA_ACK_TIMEOUT
INVENTORY_OUTCOME_UNKNOWN
JOB_RUN_COMPLETED_WITH_WARNINGS
```

Không map tất cả thành “cron did not run”; nếu task được dispatch nhưng DB timeout, thay đổi cron expression không giải quyết nguyên nhân.

## 30. CI isolation: scheduler vô hình vẫn có thể làm bẩn cả suite

Khi Spring `@EnableScheduling` được bật trong một cached `ApplicationContext`, các scheduled tasks có thể chạy **trong suốt nhiều test classes** hoặc tiếp tục khi JUnit đang cleanup fixture. Nếu test dùng cùng database, task có thể expire rows trước khi test B assert trạng thái ban đầu.

| Shared resource | Rủi ro | Biện pháp |
| --- | --- | --- |
| Spring cached context | Cron tick bất ngờ | Disable bằng cron `"-"` trong runner IT; context riêng cho wiring |
| Singleton mutable `TestClock` | Test A advance ảnh hưởng B | Per-test clock/context hoặc explicit cutoff |
| `TaskScheduler` thread pool | Job từ test trước chạy muộn | Cancel futures, wait completion, ownership |
| Quartz JDBC JobStore | Trigger/job cũ tự fire | Namespace JobKey/group, pause/cleanup owned triggers |
| PostgreSQL orders | Job A quét rows của test B | Unique tenant/run IDs hoặc test-owned schema, targeted selection |
| Job lock table/Redis | Holder cũ/TTL ảnh hưởng test sau | Lock namespace, controlled lease cleanup |
| Kafka topic/outbox | Late events sau teardown | Event IDs, listener quiescence, isolated topic/group |
| Inventory HTTP stub | Request journal lẫn tests | Per-test stub hoặc reset khi không concurrent |
| Spring Batch JobRepository | Identifying JobParameters collision | Unique run identity cho fresh instances; stable cho restart tests |
| Docker Testcontainers | Context giữ mapped port đã stop | Container lifetime phù hợp ApplicationContext cache |

### 30.1. Config profile phải nhất quán

```yaml
app:
  jobs:
    expiry:
      cron: "-"
```

Trong runner IT, cron adapter không tự fire. Nếu ứng dụng có **nhiều scheduled jobs**, phải disable hoặc cô lập **tất cả những jobs có thể tác động fixture của test**, không chỉ expire-orders. Một job housekeeping, purge, reconciliation hoặc outbox publisher vẫn chạy nếu có lịch riêng.

### 30.2. Test dùng chung context và mutable resources

Một `@TestConfiguration` cung cấp `TestClock` singleton có thể được reuse cùng Spring context. Đổi `clock.set` trong test có thể làm tất cả app components thấy thời gian mới. Nếu có parallel tests, đây là data race về logical time. Prefer explicit `cutoff` per invocation và context per distinct clock fixture khi cần.

### 30.3. Teardown an toàn

1. Ngừng nhận các manual job requests mới của test.
2. Dừng/hoãn scheduled adapter hoặc cancel **test-owned** future/Quartz trigger.
3. Đợi in-flight job executions hoàn tất, hoặc kill isolated worker process có chủ đích.
4. Release latches/locks/fault proxies trong `finally`.
5. Đảm bảo publisher/consumer không còn xử lý event của test sau cleanup.
6. Xóa exact test-owned rows/job-runs/outbox/keys hoặc dispose isolated containers.
7. Không dừng shared scheduler thread pool/DB/Redis phục vụ tests khác.

Một `ScheduledFuture.cancel(true)` chỉ gửi yêu cầu interruption theo executor semantics; **không bảo đảm remote HTTP/database operation bị rollback** hoặc tất cả side effects dừng tức thì. Test cleanup phải dựa vào completion/quiescence/owner-safe isolation.

### 30.4. `@Transactional` ở JUnit thread không đủ

Nếu job chạy trong scheduler thread, JUnit `@Transactional` test thường không bao trùm transaction của job. Commit sẽ tồn tại sau test và ảnh hưởng class khác nếu không cleanup. Seed fixture đã commit, quan sát committed state từ connection độc lập, và dọn đúng IDs.

### 30.5. Không test production cron trên môi trường dùng chung bằng cách chờ

Không để test CI kết nối production hoặc shared staging với credentials có quyền expire mọi orders rồi tự `sleep` chờ job. Sử dụng PostgreSQL Testcontainers, test tenants/namespace và scoped credentials; nếu kiểm tra deployment scheduler thật, dùng smoke môi trường được cấp phép với operation vô hại/test-owned.

## 31. Chẩn đoán khi bài scheduled-job integration test thất bại

```mermaid
flowchart TD
    A["Test không thấy kết quả mong đợi"] --> B{"Trigger có được đăng ký/chấp nhận?"}
    B -->|Không| C["Profile, cron '-', conditional bean, Quartz JobDetail"]
    B -->|Có| D{"Executor/job đã thực sự bắt đầu?"}
    D -->|Không| E["Pool, scheduler lifecycle, JobStore, lock, queue"]
    D -->|Có| F{"Business transaction commit?"}
    F -->|Không| G["Clock cutoff, fixture visibility, SQL, transaction, permissions"]
    F -->|Có| H{"Outbox/broker/provider đã hoàn tất?"}
    H -->|Không| I["Async publisher, Kafka, HTTP timeout, idempotency"]
    H -->|Có| J{"Test đọc đúng run/state?"}
    J -->|Không| K["Correlation IDs, stale context, cleanup, reader transaction"]
    J -->|Có| L["PASS trong phạm vi test"]
```

### A. `Clock.fixed` đã cộng một ngày mà cron không chạy

`Clock` được inject vào domain không tự làm Spring scheduler timer tiến theo. Nếu đang test business expiry, gọi runner ngay với cutoff mới. Nếu muốn test cron, dùng focused scheduler registration/dispatch test hoặc scheduler implementation có điều khiển clock được một cách thật sự.

### B. Job không chạy vì `cron="-"`

Đó là **hành vi mong đợi** của runner IT profile đã tắt tick tự động. Nếu test cần scheduler wiring, tạo context riêng bật cron test và quan sát probe. Đừng xóa `"-"` ở global integration profile rồi làm toàn suite chạy jobs bất chợt.

### C. Test gọi runner nhưng Order vẫn `PENDING`

Kiểm tra cutoff/zone, `expires_at`, status predicate, DB query dùng `NOW()` thay tham số cutoff, seeded data chưa commit và batch limit. Một `@Transactional` JUnit test có thể giữ fixture chưa visible với job thread. Đừng chỉ tăng Awaitility timeout khi query không bao giờ match.

### D. `@Scheduled` chạy hai lần

Có thể nhiều app instances, bean được đăng ký hai lần, repeatable `@Scheduled` annotations, cron + manual trigger cùng bật, hoặc distributed lock không hoạt động. Ghi `runId`, `triggerSource`, instance ID và lock state; assert business idempotency, không chỉ count invocations.

### E. Quartz `triggerJob` không thấy kết quả

Kiểm tra `JobDetail` có tồn tại, `Scheduler` đã start, JobFactory inject Spring collaborators, JobKey group/name chính xác và job exception/error listener. Nếu job store là JDBC, kiểm tra Quartz tables/migrations/instance IDs. `triggerJob` có thể request dispatch async, không được coi job hoàn tất ngay khi API return.

### F. Job được chạy nhưng không có Kafka event

Nếu runner commit outbox và publisher async, cần trigger/await publisher. Nếu broker down, outbox có thể còn retryable; Kafka ack không đồng nghĩa consumer đã xử lý. Kiểm tra outbox ID, producer ack, topic/group and consumer readiness theo từng boundary.

### G. Test riêng xanh, toàn suite fail ngẫu nhiên

Spring cached context đang có cron khác tự chạy, shared `TestClock` bị mutate, Quartz trigger của test trước chưa cleanup, latches giữ thread, hoặc fixture ID không unique. Kiểm tra effective config, scheduler state, job-run ledger và test ownership trước khi tăng timeout.

### H. Job chạy lần hai tạo duplicate notification/release

DB status guard có thể chặn update lặp nhưng outbox event ID không unique hoặc external Inventory HTTP retry tạo operation key mới. Kiểm tra event identity theo transition, inbox uniqueness, provider ledger và job logical key. `synchronized` ở một JVM không thay thế idempotency multi-replica.

### I. Chạy ngày có DST trả kết quả sai

Kiểm tra có dùng `LocalDateTime` không timezone, `Duration.ofDays(1)` thay calendar day, cron zone mặc định theo server hoặc DB `NOW()` không dùng policy timezone. Assert start/end exclusive Instants của business date và next-fire logic với `ZonedDateTime`.

### J. Test báo COMPLETED nhưng chỉ một nửa orders expired

Runner có batch size 100, quét đúng một batch rồi return; completion có thể nghĩa “một batch hoàn thành” chứ không phải “toàn bộ backlog xong”. Hoặc transaction chunk commit một phần trước crash. Đọc contract của `runOnce`, job-run summary, selection cursor, remaining rows; thiết kế test cho complete backlog nếu requirement có.

### K. Mock time test xanh nhưng DB date vẫn theo thực tế

Code domain dùng injected `Clock`, nhưng SQL query dùng `CURRENT_TIMESTAMP` hoặc trigger DB tự set `updated_at`; source of truth thời gian bị chia làm hai. Dùng explicit cutoff parameter hoặc test DB server clock policy riêng; không kết luận `Clock.fixed` kiểm soát mọi timestamps.

### L. Consumer nhận event muộn sau khi test đã xóa fixture

Background outbox publisher/consumer còn running, cleanup xảy ra trước quiescence. Stop/cancel đúng test-owned workers, chờ processing terminal checkpoint rồi cleanup. Không xóa Kafka topics/rows dùng chung khi job khác còn hoạt động.

## 32. Ma trận kiểm thử: kích hoạt có kiểm soát và quan sát đúng ranh giới

Ma trận này ưu tiên **điều kiện và bằng chứng**, không chạy tất cả như một full-flow test. Một số kịch bản là unit/domain; một số cần `@SpringBootTest`, PostgreSQL/Kafka Testcontainers, Quartz JobStore hoặc nhiều worker instances.

| Mã | Given | When | Then / bằng chứng |
| --- | --- | --- | --- |
| `TIME01` | `expiresAt=T` | Run with cutoff `T-1ns` | Order chưa expire |
| `TIME02` | `expiresAt=T` | Run with cutoff `T` | Order expire theo inclusive policy |
| `TIME03` | `expiresAt=T` | Run with cutoff `T+1ns` | Expire một lần |
| `TIME04` | Order đã PAID trước T | Run cutoff sau T | Không expire |
| `TIME05` | Two orders in different tenants | Run tenant-scoped job | Không xử lý sai tenant |
| `TIME06` | Injected `Clock.fixed(T)` | Runner reads business clock | Cutoff bằng T, không phụ thuộc OS |
| `TIME07` | Mutable TestClock at T | Advance 15 phút rồi run | Domain logic đổi theo fake clock |
| `TIME08` | SQL uses explicit cutoff | DB server clock khác | Selection theo cutoff được truyền |
| `TIME09` | Cron every 15 phút | `CronExpression.next` | Đúng mốc kế tiếp |
| `TIME10` | Daily cron zone UTC | Evaluate local/UTC day | Zone semantics đúng |
| `TIME11` | DST spring-forward zone | Compute next schedule | Policy cho giờ không tồn tại |
| `TIME12` | DST fall-back zone | Compute next schedule | Policy cho giờ lặp |
| `TIME13` | Business day zone khác UTC | Close-day job cutoff | Correct start/end-exclusive Instants |
| `TIME14` | Missed three daily runs | Controlled catch-up | Skip/fire-once/per-day đúng contract |
| `SCHED01` | Integration cron set `"-"` | Start test context | Không có auto tick làm bẩn DB |
| `SCHED02` | Separate wiring context | Short test cron tick | `@Scheduled` thực dispatch probe |
| `SCHED03` | Runner context, no cron | Call `runOnce()` | DB/outbox committed đúng |
| `SCHED04` | TaskScheduler available | Schedule Runnable at now | Executor dispatch/completion được quan sát |
| `SCHED05` | Task runs longer than rate | Trigger second time | Overlap/queue/skip theo policy |
| `SCHED06` | `fixedDelay` scheduler | Complete first run | Next relative to completion theo framework |
| `SCHED07` | `fixedRate` scheduler | Block first run | Queue/overlap theo effective pool |
| `SCHED08` | Scheduler thread throws | Dispatch job | Error captured/health/audit đúng |
| `SCHED09` | App shutdown while job running | Graceful stop | Completion/cancel state rõ, không side effect mất |
| `SCHED10` | Spring context cached | Test class changes profile/clock | Không reuse auto tick ngoài phạm vi |
| `DB01` | Three pending around cutoff | Run once | Correct rows updated in PostgreSQL |
| `DB02` | Expire transition successful | Commit transaction | Outbox exactly one per transition |
| `DB03` | Outbox insert fails | Run job | Order transition rolls back cùng outbox |
| `DB04` | Retry same cutoff | Run twice | No duplicate transition/event |
| `DB05` | Batch size 100, 250 eligible | Run once | Xử lý đúng một batch theo contract |
| `DB06` | 250 eligible and drain policy | Trigger repeatedly | Eventually 250 processed, no duplicates |
| `DB07` | Payment commits before expiry lock | Run expiry | Không expire PAID order |
| `DB08` | Payment and expiry concurrent | Two transactions race | Only one valid state transition |
| `DB09` | Test fixture uncommitted | Scheduler job thread starts | Test nhận diện cross-thread isolation |
| `DB10` | Job DB transaction rollback | Retry | No stuck marker or orphan outbox |
| `LOCK01` | Two triggers same JVM | Hit barrier concurrently | Skip/overlap theo policy |
| `LOCK02` | Two worker replicas shared DB | Fire same logical run | At most one protected effect |
| `LOCK03` | Lease expires while worker A paused | Worker B claims | Stale A không overwrite B nếu fencing required |
| `LOCK04` | Lock holder crashes | Trigger after lease timeout | Recovery không kẹt vĩnh viễn |
| `LOCK05` | Redis/DB lock temporarily unavailable | Run job | Fail/retry policy đúng, không vô tình chạy unlocked |
| `QUARTZ01` | JobDetail registered | `triggerJob(JobKey)` | Quartz dispatch job without cron wait |
| `QUARTZ02` | JobDetail missing | Try `triggerJob` | Structured failure, no silent pass |
| `QUARTZ03` | Quartz cron + zone configured | Calculate next fire | Calendar policy đúng |
| `QUARTZ04` | Persisted missed trigger | Restart scheduler | Misfire policy applied |
| `QUARTZ05` | Clustered JDBC JobStore | Two schedulers same DB | Cluster trigger ownership đúng |
| `BATCH01` | Batch Job and fresh params | `JobLauncher.run` | JobExecution/Steps committed |
| `BATCH02` | Batch fails after 2 chunks | Restart same JobInstance | Resume without double writes |
| `BATCH03` | Identifying params changed | Relaunch | New JobInstance, không gọi là restart |
| `BATCH04` | Async JobLauncher | Request returns | Await JobRepository completion |
| `FLOW01` | Expiry committed, Kafka down | Trigger outbox publisher | Event remains retryable |
| `FLOW02` | Kafka recovers | Trigger publisher again | E eventually acknowledged |
| `FLOW03` | Kafka ack lost after publish | Publisher retry | Duplicate message tolerated |
| `FLOW04` | Inventory commits, HTTP ack lost | Retry release | Same key, one provider effect |
| `FLOW05` | Job runner completed | Async consumer still running | Local completion distinguished end-to-end |
| `FLOW06` | Manual endpoint accepts run | Return 202 | User polls status, not assume immediate commit |
| `FLOW07` | Duplicate manual request same key | Trigger twice | One logical operation, attempts policy |
| `CI01` | Clock singleton across tests | Parallel advance | Test detects isolation problem |
| `CI02` | Two test job namespaces | Run concurrently | No cross-test data cleanup |
| `CI03` | Fault before job completion | Assertion fails | Barriers released, executor/futures cleaned |
| `CI04` | Cached context + stopped Testcontainer | Next class begins | No stale DB/broker endpoint |
| `CI05` | Scheduled task unexpectedly active | Test runner IT | Guard detects unauthorized auto tick |

### 32.1. Mỗi scenario cần khai báo rõ phạm vi

Với từng test, mô tả:

1. **Given:** fixture, clock/cutoff, job identity, scheduler state và dependencies thật/giả.
2. **When:** manual trigger, Quartz `triggerJob`, TaskScheduler one-shot, direct runner call hoặc cron tick thật.
3. **Then tại dispatch:** job đã bắt đầu/chấp nhận run chưa.
4. **Then tại durable state:** PostgreSQL, job ledger, outbox, Kafka, Inventory.
5. **Then về isolation:** resources/futures/locks có còn thuộc test không.
6. **Không chứng minh:** ranh giới nào chưa được test (ví dụ chưa verify cron production).

### 32.2. Nhóm suite theo chi phí

- **Domain/time unit (rất nhanh):** boundary UTC, timezone, status predicates, idempotency keys.
- **Runner + PostgreSQL Testcontainers:** transaction, outbox, batch, concurrency.
- **Scheduler-focused Spring TestContext:** cron registration, TaskScheduler dispatch, error handling.
- **Quartz/Spring Batch job store:** manual trigger và persisted restart semantics.
- **Fault/full-flow:** worker process kill, broker/Inventory failures, distributed lock, reconciliation.
- **CI smoke:** lịch thật trong test environment được phép, logs/traces và no unexpected shared side effects.

Mức coverage tốt không phải số tests nhiều nhất mà là **mỗi failure mode quan trọng có bằng chứng từ đúng boundary**.

## 33. Bài thực hành từ runner đơn giản đến recovery nhiều thành phần

### Bài A — Tách @Scheduled ra khỏi logic xử lý đơn hết hạn

**Mục tiêu:** kiểm thử nghiệp vụ tức thời, không chờ tick.

1. Tạo `ExpireOrdersSchedule` chỉ delegate vào `ExpireOrdersRunner`.
2. Runner lấy `clock.instant()` rồi truyền explicit cutoff vào service.
3. Service chỉ expire orders đang `PENDING_PAYMENT` có `expires_at <= cutoff`.
4. Cấu hình profile integration với `app.jobs.expiry.cron="-"`, bảo đảm không có cron tự chạy.
5. Seed bốn orders: trước cutoff, đúng cutoff, sau cutoff, PAID trước cutoff.
6. Gọi `runner.runOnce()` trực tiếp một lần.
7. Dùng committed PostgreSQL reader assert đúng hai orders expired, các order còn lại không đổi.
8. Gọi lần hai cùng cutoff, assert không duplicate outbox `order.expired`.

**Tiêu chí nghiệm thu:** không có `Thread.sleep`, business cutoff deterministic, committed state đúng và repeat invocation idempotent. Kết luận: **runner integration PASS**, chưa kết luận cron wiring.

### Bài B — Test Clock và thời điểm giả lập

**Mục tiêu:** kiểm tra nhiều mốc thời gian trong cùng scenario.

- Dùng `TestClock` per-test với initial `2026-12-12T10:00:00Z`.
- Seed order hết hạn lúc 10:15 UTC.
- Trigger runner tại 10:00, assert vẫn pending.
- Advance TestClock 15 phút, trigger lại, assert expired.
- Advance thêm 1 giờ, trigger lần ba, assert không có additional event/release.
- Thêm một JUnit parameterized test cho `T-1ns`, `T`, `T+1ns`.
- Giải thích vì sao advance `TestClock` không làm một `@Scheduled` timer thật “chạy tới tương lai”.

**Tiêu chí nghiệm thu:** time decisions controlled, không mutate global JVM clock, không leak shared context state.

### Bài C — TaskScheduler one-shot với committed DB effect

**Mục tiêu:** chứng minh dispatch qua scheduler executor thật.

1. Tạo PostgreSQL Testcontainer và fixture đã commit.
2. Dùng `TaskScheduler.schedule(task, Instant.now())` để thực thi một lần sớm nhất.
3. Runnable gọi Spring runner bean và báo `CountDownLatch` trong `finally`.
4. Bắt lỗi từ task vào `AtomicReference<Throwable>`.
5. Test chờ latch với deadline rồi assert không có failure.
6. Query DB từ transaction mới, assert đúng expired rows/outbox.
7. Đóng/cancel test-owned task resources.

**Tiêu chí nghiệm thu:** scheduler dispatch thực và business state đúng. Chưa khẳng định production cron string đã được đăng ký.

### Bài D — Cron và timezone không phải lúc nào cũng 24 giờ

**Mục tiêu:** kiểm tra schedule calculation tách khỏi wall-clock.

1. Dùng Spring `CronExpression` để test next-fire của lịch mỗi 15 phút.
2. Parse cron production lúc 02:30 theo `Europe/Berlin` nếu sản phẩm dùng zone đó.
3. Kiểm tra các lần next-fire trước/sau chuyển DST ở năm có lịch cụ thể.
4. Định nghĩa chính sách ngày 02:30 không tồn tại và ngày 02:30 lặp, so với actual library behavior.
5. Tạo business date range `[startOfDay(zone), nextStartOfDay(zone))`.
6. So sánh một ngày 23/25 giờ với `Duration.ofDays(1)` trên `Instant`.
7. Có focused scheduling context với cron test ngắn, assert `@Scheduled` thực dispatch probe.

**Tiêu chí nghiệm thu:** cron parser/zone và actual dispatch được test **riêng**, không đợi tới 02:30 production.

### Bài E — Hai job tranh cùng một order

**Mục tiêu:** ngăn double-transition khi có concurrency.

- Seed order PENDING trong PostgreSQL Testcontainer.
- Tạo hai runner instances với transaction managers kết nối cùng DB.
- Đưa cả hai vào barrier, thả cùng lúc.
- Dùng `UPDATE ... WHERE status='PENDING_PAYMENT'` hoặc row lock strategy.
- Assert chỉ một status transition, outbox có một event business.
- Tăng fixture lên nhiều rows, kiểm tra `SKIP LOCKED` xử lý batch phân chia hợp lý.
- Thêm case payment đồng thời update status `PAID`, assert không có đơn vừa PAID vừa EXPIRED.

**Tiêu chí nghiệm thu:** DB transaction/constraint thật xử lý race; không dùng Mockito verify count làm bằng chứng duy nhất.

### Bài F — Distributed lock/lease và stale worker

**Mục tiêu:** xác minh nhiều replicas không chạy ngoài concurrency policy.

1. Tạo shared lock store (PostgreSQL/Redis Testcontainer) và hai worker instances.
2. A claim lock, dừng tại checkpoint trước business write.
3. B trigger cùng logical key, assert skip/reject/queue theo contract.
4. Mô phỏng A mất heartbeat/lease hết hạn.
5. B claim lock và xử lý.
6. Nếu A tiếp tục (network pause scenario), fencing/version check chặn stale write khi policy yêu cầu.
7. Dùng unique business keys/outbox constraint để bảo vệ kể cả lock sai.

**Tiêu chí nghiệm thu:** lock ownership/recovery được test trên **shared real store**; một JVM synchronized lock không bị diễn giải là distributed proof.

### Bài G — Quartz manual trigger và misfire riêng

**Mục tiêu:** kiểm tra Quartz JobDetail/JobFactory mà không đợi CronTrigger.

- Dùng Spring Boot + Quartz, đăng ký durable `ExpireOrdersQuartzJob` với JobKey rõ.
- Trong test context, không bật production cron; gọi `scheduler.triggerJob(jobKey)` sau khi scheduler started.
- Await `JobListener` hoặc job-run ledger cho completion, assert PostgreSQL state.
- Tạo test khác cho CronTrigger expression/timezone.
- Nếu production cần misfire, dùng JDBC JobStore + controlled persisted trigger đã past-due, restart scheduler và kiểm tra misfire instruction.
- Thử `@DisallowConcurrentExecution` với cùng JobKey, ghi lại phạm vi chính xác.

**Tiêu chí nghiệm thu:** có bằng chứng dispatch Quartz thật; không gọi manual trigger là bằng chứng misfire.

### Bài H — Spring Batch restart sau hai chunks

**Mục tiêu:** kiểm tra persisted JobRepository và không double-write.

1. Khởi động PostgreSQL Testcontainer cho business tables + Batch metadata.
2. Seed 100 orders, chunk size 20, identifying JobParameters cố định cho business run.
3. Khởi động JobExecution, chèn checkpoint sau 40 committed rows.
4. Fail/kill worker process theo test harness, query DB/JobRepository từ reader độc lập.
5. Restart **cùng JobInstance** theo Spring Batch semantics.
6. Assert cuối cùng đủ 100 rows, không có duplicate events, StepExecution counts/chunk checkpoints đúng.
7. Chạy thêm lần với identifying JobParameters khác, giải thích vì sao đó là JobInstance mới.

**Tiêu chí nghiệm thu:** process restart và persisted checkpoint thật, không dùng một `JobLauncher.run` thành công để suy mọi failure window.

### Bài I — Expire job, outbox, Kafka và Inventory

**Mục tiêu:** kiểm tra full-flow nhưng không đợi hai scheduled tick.

1. Dựng PostgreSQL và Kafka Testcontainers; Inventory test provider có state.
2. Seed một order quá hạn, transaction committed.
3. Trigger expire runner tại cutoff T, assert DB/outbox.
4. Chặn Kafka publish tạm thời bằng fault test setup; assert event còn retryable.
5. Khôi phục broker, **trigger publisher trực tiếp**; chờ producer ack.
6. Consumer thật xử lý E, gọi Inventory với stable operation key K.
7. Làm mất HTTP response sau provider commit, cho consumer retry/redeliver.
8. Assert provider chỉ có một release effect, Order/ledger cuối đúng.

**Tiêu chí nghiệm thu:** không lấy invocation count làm committed effect; có bằng chứng ở DB, broker và provider state.

### Bài J — CI parallelism và scheduler bất ngờ

**Mục tiêu:** suite chạy lặp lại không chồng chéo.

- Tạo hai test classes sử dụng namespace/runId khác nhau, nhưng cùng Spring context.
- Bật một scheduled adapter ở context có chủ đích, quan sát nó có gây thay đổi fixture ngoài scope không.
- Chuyển runner IT về cron disabled, đảm bảo chỉ manual trigger mới xử lý.
- Thử mutable singleton TestClock để thấy race, sửa bằng explicit cutoff hoặc context isolation.
- Test fail giữa checkpoint, bảo đảm `finally` release latch và cleanup.
- Chạy suite với parallel test mode, lặp lại nhiều lần trong CI nếu môi trường cho phép.

**Tiêu chí nghiệm thu:** no stray scheduled effects, no leaked threads/locks, correct cleanup theo ownership.

### Câu hỏi tự kiểm tra

1. Vì sao `Thread.sleep(60_000)` không chứng minh job đã commit?
2. `Clock.fixed` có làm `@Scheduled` tự chạy sớm hơn không?
3. `TaskScheduler.schedule(task, Instant.now())` chứng minh gì, chưa chứng minh gì?
4. Khi gọi `runner.runOnce()` trực tiếp, test có đi qua scheduler annotation dispatch không?
5. Tại sao nên tách `@Scheduled` adapter khỏi transactional business service?
6. Cấu hình cron `"-"` có tác dụng gì trong Spring?
7. Làm thế nào để bật một focused scheduling test mà không khiến mọi runner IT tự tick?
8. `Instant.now(clock)` khác `NOW()` trong PostgreSQL khi test dùng fake clock ra sao?
9. `LocalDateTime` và `ZonedDateTime` khác nhau như thế nào khi kiểm tra DST?
10. `fixedRate` và `fixedDelay` lấy mốc kế tiếp khác nhau thế nào?
11. Một executor một thread có nhất thiết chạy chồng hai fixed-rate tasks không?
12. Vì sao `@Transactional` trên JUnit test không rollback commit trong scheduler thread?
13. Nếu job xử lý theo batch 100 rows, một lần `runOnce()` có tự chứng minh 250 rows xong không?
14. Vì sao `SKIP LOCKED` giúp chia rows nhưng không tương đương singleton whole-job lock?
15. Distributed lease hết hạn khi owner còn chạy tạo rủi ro gì?
16. Fencing token khác idempotency key ở mục đích nào?
17. Quartz `triggerJob(JobKey)` kiểm tra misfire policy hay chỉ manual dispatch?
18. Spring Batch JobParameters nào định nghĩa một JobInstance?
19. Outbox giúp giải quyết cửa sổ lỗi nào giữa PostgreSQL và Kafka?
20. Vì sao Kafka producer ack không chứng minh Inventory đã release?
21. Khi manual trigger trả 202, khi nào test có thể assert job COMPLETED?
22. Nếu job đã EXPIRED Order nhưng HTTP Inventory response mất, retry cần giữ gì ổn định?
23. Nếu cleanup xóa rows ngay khi runner return nhưng Kafka consumer còn chạy, điều gì có thể xảy ra?
24. Khi nào một test phải có hai worker processes thay vì hai threads trong một JVM?

## 34. Checklist trước khi merge bộ integration tests cho scheduled jobs

### 34.1. Thời gian và logic nghiệp vụ

- [ ] Đã phân biệt wall-clock, business clock, scheduler clock và DB server time.
- [ ] Business logic lấy `Clock` được inject hoặc `Instant cutoff` làm parameter; không rải `Instant.now()` khó kiểm soát.
- [ ] Có test cho cutoff **trước / bằng / sau** `expiresAt` với semantics `<=` hay `<` đúng contract.
- [ ] Các orders ở trạng thái `PAID/CANCELLED/EXPIRED` không bị transition trái phép.
- [ ] Test fake clock không tuyên bố đã điều khiển timer của `@Scheduled`/Quartz.
- [ ] Không dùng `Thread.sleep` làm điều kiện chứng minh job đã commit.
- [ ] Với DB SQL, đã xác định dùng explicit cutoff hay DB clock (`NOW()`) và test đúng nguồn.
- [ ] Cron 6 trường của Spring/Quartz syntax được phân biệt; production cron/zone được kiểm tra bằng parser.
- [ ] DST, local business date, end-exclusive intervals, tháng/ngày đặc biệt được xét nếu có scheduling theo calendar.
- [ ] Catch-up/misfire policy khi ứng dụng offline được định nghĩa và kiểm tra riêng.

### 34.2. Scheduling adapter và manual trigger

- [ ] `@Scheduled` adapter mỏng, runner/job transaction nằm trong bean có injection rõ.
- [ ] Integration runner suite disable auto tick bằng cron `"-"` hoặc conditional adapter phù hợp.
- [ ] Có test riêng xác minh `@Scheduled` registration/dispatch qua scheduler thật nếu thuộc scope.
- [ ] TaskScheduler one-shot test đợi **completion signal**, không chỉ gọi schedule().
- [ ] Exceptions trong scheduler worker được quan sát qua test probe, run ledger hoặc error reporting.
- [ ] `fixedRate` vs `fixedDelay` được hiểu đúng, không giả định chắc chắn overlap.
- [ ] Manual trigger API được bảo vệ bằng authentication/authorization, namespace, audit và idempotency khi dùng thật.
- [ ] Test manual endpoint 202 không gọi là business completed trước khi downstream work hoàn tất.
- [ ] Test runner direct invocation không bị mô tả là proof cron timing.
- [ ] Không dùng reflection tự gọi private scheduled method để gọi đó là framework scheduling test.

### 34.3. Transaction, outbox và idempotency

- [ ] PostgreSQL Testcontainers dùng schema/migrations và committed readers thật.
- [ ] Seed fixture đã commit **trước** khi job chạy ở thread/process khác.
- [ ] `@Transactional` service được gọi qua Spring proxy hoặc TransactionTemplate phù hợp.
- [ ] Order status transition và outbox intent được commit cùng DB transaction khi contract yêu cầu.
- [ ] Retry cùng logical key không tạo duplicate Order transition/outbox event.
- [ ] Event ID giữ ổn định theo business transition; attempt ID có thể đổi để trace.
- [ ] Kafka publish/consumer completion được đo riêng khỏi PostgreSQL transaction commit.
- [ ] Inventory HTTP timeout sau provider commit được coi là ambiguous outcome, retry có idempotency key ổn định.
- [ ] Nếu batch/chunk processing, partial commits và restart cursor được kiểm tra.
- [ ] Job-run ledger `COMPLETED` có phạm vi nghĩa rõ, không đồng nhất với mọi downstream effects.

### 34.4. Concurrency, lock và crash recovery

- [ ] Hai simultaneous triggers có policy allow/skip/queue/reject rõ.
- [ ] Test concurrency dùng latches/barriers thay vì ngủ đoán thứ tự.
- [ ] Nếu sản phẩm multi-replica, lock tests có ít nhất hai workers cùng shared store.
- [ ] Không dùng `synchronized` làm bằng chứng distributed locking.
- [ ] Lease expiry, stale worker và fencing/version policy được kiểm tra nếu cần exclusivity.
- [ ] DB conditional update/unique constraints hỗ trợ idempotency kể cả khi lock fail.
- [ ] Fault sau DB commit, trước outbox/broker/publisher ack được đặt bằng checkpoint chính xác.
- [ ] Process crash test thực sự restart worker/process khi kết luận cần chứng minh durability.
- [ ] Với Spring Batch, JobInstance và JobExecution được phân biệt; restart dùng identifying parameters đúng.
- [ ] Với Quartz, `triggerJob` được phân biệt CronTrigger/misfire; JobDetail, JobFactory và JobStore thực được test.

### 34.5. TestContainers, CI và teardown

- [ ] Scheduled jobs có khả năng làm bẩn fixture đều bị disable/cô lập trong runner IT profile.
- [ ] Không mutate `TestClock` singleton cùng context khi tests chạy parallel không được cô lập.
- [ ] Mỗi test có unique `testRunId`, order IDs, job-run IDs và logical keys phù hợp.
- [ ] Quartz job/trigger groups và Batch JobParameters không collision giữa suites.
- [ ] TaskScheduler/Quartz futures, triggers, latches và locks được release/cleanup trong `finally`.
- [ ] Không stop shared broker/Postgres/Redis nếu test khác đang sử dụng.
- [ ] Spring TestContext cache và Testcontainers lifecycle tương thích; không giữ port/container đã dừng.
- [ ] Không đợi cron thật hàng phút/giờ trong CI; dùng triggers và condition awaits có deadline.
- [ ] Test-wide `@Timeout` không bị nhầm là scheduler/business deadline.
- [ ] Background workers không ghi vào rows đã cleanup; có quiescent checkpoint hoặc isolated disposal.
- [ ] Không dùng production DB/Redis/broker/credentials để test destructive scheduled job.
- [ ] Diagnostic có `runId`, cutoff, triggerSource, instance, selected/committed counts, failure phase và correlation IDs.
- [ ] Secrets/PII không xuất hiện trong logs, test report hoặc metric labels không phù hợp.

### 34.6. Ranh giới bằng chứng trước khi công bố PASS

- [ ] Unit policy test chỉ kết luận cutoff/status logic đúng.
- [ ] Runner IT có assertions trên **committed PostgreSQL state**, không chỉ return value.
- [ ] Scheduler-focused test thật sự đi qua framework dispatch, không gọi method bằng tay rồi coi cron đúng.
- [ ] Quartz/Spring Batch test có persisted job metadata khi requirement là restartability.
- [ ] Distributed lock test có shared storage/cluster topology khi requirement là multi-node.
- [ ] Full-flow Kafka/Inventory test quan sát broker/provider state, không chỉ Mockito invocation.
- [ ] Tình huống **không có effect** được assert sau completion/quiescence hoặc một durable invariant, không chỉ đọc DB ngay khi chưa chắc job chạy.
- [ ] Báo cáo nêu rõ những điều chưa chứng minh, ví dụ production 02:00 cron precision, cloud scheduler SLA hoặc real deployment leader election.

## 35. Tổng kết

**Kích hoạt tác vụ theo lịch có kiểm soát thay vì chờ thời gian thực** giúp bộ integration test vừa nhanh vừa có khả năng chứng minh điều quan trọng. Bắt đầu bằng việc **tách trigger adapter khỏi business runner**: cron, `fixedRate`, `fixedDelay`, Quartz hoặc external scheduler chỉ là nguồn yêu cầu thực thi; runner nhận `Clock` hoặc `Instant cutoff` rõ ràng, cập nhật PostgreSQL/outbox theo transaction và bảo vệ hiệu ứng nghiệp vụ bằng idempotency.

Để thử **logic tại thời điểm T**, dùng `Clock.fixed`, `TestClock` hoặc explicit cutoff và gọi runner ngay. Để thử **framework dispatch**, dùng `TaskScheduler.schedule(..., Instant.now())`, focused `@Scheduled` registration test hoặc Quartz `scheduler.triggerJob(jobKey)`; chờ completion bằng latch/Awaitility và xác minh committed state. **Không đồng nhất** những cách manual trigger này với bằng chứng rằng production cron đúng 02:00, timezone/DST, Quartz misfire hay Kubernetes CronJob đã vận hành chuẩn; các yêu cầu đó cần test riêng đúng framework.

Tại lớp dữ liệu và integration, hãy kiểm tra các failure windows giữa **job dispatch → DB commit → outbox publish → Kafka ack → downstream provider effect**. `@Transactional` của JUnit thread không rollback các transaction trong scheduler worker; `@Scheduled` tự động có thể gây race với fixture; distributed lock/lease không thay thế row-level guard, unique outbox event và provider-side idempotency. Với nhiều replicas hoặc crash recovery, dùng checkpoints, two-worker tests và Testcontainers thật thay vì `Thread.sleep` hoặc một `verify(mock)`.

Trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, hãy phối hợp **JUnit 5, Spring TestContext, PostgreSQL/Kafka/Redis Testcontainers, Spring TaskScheduler/Quartz/Spring Batch, fixture cô lập, transaction và bounded polling**. Một bộ test đạt mục tiêu phải trả lời được: **tác vụ được kích hoạt do đâu, tại cutoff nào, trên instance nào, các điều kiện thời gian có đúng không, transaction nào đã commit, side effect nào còn chưa hoàn tất, retry có tạo trùng hay không, và CI có được bảo vệ khỏi những ticks/background workers ngoài ý muốn hay không?**
