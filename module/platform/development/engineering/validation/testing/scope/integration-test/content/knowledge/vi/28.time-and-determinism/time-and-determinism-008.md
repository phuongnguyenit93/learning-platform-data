# Ghi lại thời điểm, seed và điều kiện môi trường khi lỗi xảy ra

> **Chương:** Thời gian và tính xác định  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và các phụ thuộc bên ngoài. Bài học gắn với JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để giữ bộ test ổn định trong CI.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định thông tin **cần ghi ngay khi integration test thất bại** để tái hiện được: thời điểm UTC, zone, clock mode, seed, scenario, cấu hình, image, phiên bản, correlation ID, trạng thái phụ thuộc và những mốc quan sát.
2. Phân biệt **wall-clock time**, **monotonic elapsed time**, event time, processing time, database time và thời điểm của runner/container; tránh so sánh nhầm các nguồn đồng hồ.
3. Dùng `java.time.Clock` để điều khiển business time, và dùng seed cố định cho dữ liệu sinh ngẫu nhiên; hiểu giới hạn của seed khi có thread scheduling, Kafka delivery, network và database concurrency.
4. Thiết kế một **failure evidence bundle** có manifest cấu trúc, timeline, seed, phiên bản và lệnh replay mà không làm lộ token, mật khẩu hay dữ liệu khách hàng.
5. Viết test JUnit/Spring Boot có thể chạy lại bằng cùng clock/seed/fixture, đồng thời thu thập thông tin CI, PostgreSQL, Kafka và Testcontainers đúng phạm vi.
6. Phân biệt tái hiện **cùng đầu vào**, tái hiện **cùng thứ tự sự kiện** và tái hiện **cùng failure**; không tuyên bố deterministic khi còn nguồn bất định ngoài kiểm soát.
7. Đưa ra quy trình phân tích flaky test và chuẩn hóa metadata để điều tra lỗi chỉ xuất hiện trên CI.

## 2. Vì sao “test fail lúc 02:00 UTC” là một dữ kiện kỹ thuật?

Xét tình huống: Order API tạo mã ưu đãi có hạn đến `2026-12-12T02:00:00Z`. Test integration chạy tại máy cá nhân vào giữa ngày luôn PASS; trong CI, một shard chạy sát mốc hết hạn, API trả `409 EXPIRED` trong khi test kỳ vọng `201 CREATED`.

Một log như sau **không đủ**:

~~~text
OrderExpiryIT > shouldApplyCoupon FAILED
Expected: 201
Actual: 409
~~~

Nhóm phát triển không biết:

- Business clock của ứng dụng là real-time hay fixed?
- Test đã gửi request trước hay sau deadline, và thời điểm đó được lấy từ clock nào?
- PostgreSQL sử dụng `now()`, `clock_timestamp()` hay timestamp do application truyền xuống?
- Runner có timezone nào; JVM dùng `user.timezone` gì; container có timezone riêng không?
- Dữ liệu coupon, giá, quantity được tạo từ seed nào và thuật toán nào?
- Test chạy cùng những consumer/worker nào; có retry, queue hoặc CPU contention không?
- Mã commit, Java version, PostgreSQL image, broker image và migration nào được chạy?

Một failure report hữu ích phải trả lời **“điều kiện ban đầu là gì, hệ thống đã quan sát gì và cần làm gì để tái hiện?”**, chứ không chỉ chép stack trace.

### 2.1. Minh họa chuỗi điều tra

~~~mermaid
flowchart TD
    A[Test integration FAIL] --> B[Ghi failure timestamp UTC và elapsed]
    B --> C[Ghi scenario, seed, clock, timezone]
    C --> D[Ghi versions, container images, DB/broker state]
    D --> E[Ghi correlation IDs và timeline]
    E --> F[Chạy replay cùng fixture + seed + clock]
    F --> G{Lỗi tái hiện?}
    G -->|Có| H[Cô lập logic / contract / transaction]
    G -->|Không| I[Điều tra scheduling, latency, shared state, CI environment]
    I --> J[Bổ sung instrument/fault injection có kiểm soát]
~~~

Điều tra không nên bắt đầu bằng tăng timeout hoặc thêm `Thread.sleep`, vì các thao tác đó có thể che điều kiện race thay vì sửa nguyên nhân.

## 3. Sáu thành phần tối thiểu của failure context

| Nhóm | Ghi gì? | Vì sao cần? |
|---|---|---|
| Danh tính test | test class/method/display name, parameter case, test run ID, attempt/shard | Định vị chính xác ca lỗi và tránh lẫn lần rerun |
| Thời gian | failure timestamp UTC, business clock instant, zone ID, deadline, elapsed, event time | Tái dựng mốc và phát hiện sai zone/đồng hồ |
| Đầu vào | random seed, PRNG algorithm, fixture version, request/event/aggregate IDs, input đã redacted | Sinh lại cùng scenario và truy vấn đúng dữ liệu |
| Mã/chạy thử | Git commit SHA, build/job ID, JDK, framework version, test task, flags | Loại trừ khác biệt mã hoặc runtime |
| Phụ thuộc | PostgreSQL/Kafka/Redis image+version, cấu hình isolation, network fault, clock mode | Lỗi chỉ xuất hiện ở môi trường khác nhau |
| Quan sát | expected/actual, root exception, status/SQLSTATE, partition/offset, transaction outcome, trace/correlation IDs | Chứng minh mốc failure thay vì suy đoán |

Không phải test nào cũng cần mọi trường: một repository SQL test không cần Kafka offset, và một HTTP contract test không cần Redis. Nhưng **thời điểm, seed (nếu có random), context cấu hình và correlation** nên là dữ kiện chuẩn của môi trường kiểm thử.

### 3.1. Phân biệt input và observation

- **Input**: seed `68341`, expiry deadline, amount, account fixture, broker topic, retry policy, clock mode.
- **Observation**: actual HTTP 409, SQLSTATE, DB row còn lại, consumer lag, root cause, elapsed duration.
- **Environment**: Java 21, OS, timezone, container images, CPU quota, JDBC driver.
- **Identity**: test ID, build ID, correlation ID, event ID.

Không ghi status 409 vào phần “input”; không suy ra clock đã cố định chỉ vì log hiển thị timestamp cũ. Nên có tên trường và schema ổn định cho từng nhóm.

## 4. Các loại thời gian không thể dùng thay thế nhau

| Nguồn thời gian | Ví dụ | Dùng đúng cho | Sai lầm thường gặp |
|---|---|---|---|
| Wall clock | `Instant.now(clock)` | Thời điểm tuyệt đối, expiry, audit | Dùng chênh lệch wall-clock đo latency |
| Monotonic clock | `System.nanoTime()` | Đo elapsed trong cùng JVM/process | Đổi nanoTime thành epoch timestamp |
| Zoned local time | `ZonedDateTime` | Lịch theo vùng, giờ mở cửa | Coi giờ địa phương không có offset là instant |
| DB transaction timestamp | PostgreSQL `CURRENT_TIMESTAMP` / `now()` | Mốc bắt đầu transaction theo DB | Tưởng thay đổi sau mỗi statement trong cùng transaction |
| DB wall timestamp | PostgreSQL `clock_timestamp()` | Thời gian đồng hồ DB tại lúc gọi | Đồng nhất với clock ứng dụng |
| Event time | `event.occurredAt` | Khi sự kiện nghiệp vụ được công bố là xảy ra | Coi bằng consumer processing time |
| Processing time | `receivedAt/processedAt` | Khi consumer quan sát/xử lý | Kết luận sự kiện thật xảy ra lúc nhận |
| Kafka record timestamp | Producer create time/log append time theo topic policy | Thứ tự/telemetry broker | Mặc định luôn là business event time |

Một message có thể có `occurredAt=02:00:00Z`, Kafka record được append `02:00:02Z` và consumer commit `02:00:08Z`. Ba instant đều hợp lệ, nhưng mô tả ba mốc khác nhau.

### 4.1. Wall clock cho thời điểm, monotonic cho duration

~~~java
Clock clock = Clock.systemUTC();

Instant observedAt = Instant.now(clock);
long startNanos = System.nanoTime();

callExternalService();

long durationNanos = System.nanoTime() - startNanos;
Duration elapsed = Duration.ofNanos(durationNanos);
~~~

`System.nanoTime()` dùng làm **mốc tương đối trong cùng tiến trình**, không có quan hệ trực tiếp với Unix epoch. Đừng serialize giá trị nanoTime của host A rồi so sánh với host B; chỉ đo duration hợp lệ trong cùng miền clock monotonic. Ngược lại `Instant.now()` là timestamp hữu ích để correlate log, nhưng NTP adjustment có thể làm wall clock nhảy, nên không dựa vào hiệu của hai epoch instant để đo performance chính xác.

### 4.2. Độ chính xác đồng hồ không bằng độ chính xác log

Log có dấu mili-giây không có nghĩa hệ thống có độ phân giải micro/nano-giây hay transaction xảy ra chính xác trong một mili-giây. Batch logging, buffering, database lock, thread scheduling và clock synchronization đều tạo chênh lệch. Hãy ghi **độ chính xác yêu cầu** và biên độ cho phép khi xây assertion.

## 5. Java Clock: kiểm soát business time ở ranh giới cần thiết

Đoạn mã khó test:

~~~java
public boolean isExpired(Instant deadline) {
    return !Instant.now().isBefore(deadline);
}
~~~

Hàm tự gọi wall clock thật nên outcome phụ thuộc thời điểm chạy. Thay bằng clock được inject:

~~~java
import java.time.Clock;
import java.time.Instant;

public final class ExpiryPolicy {
    private final Clock clock;

    public ExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    // Deadline được xem là hết hiệu lực đúng tại instant đó.
    public boolean isExpired(Instant deadline) {
        return !Instant.now(clock).isBefore(deadline);
    }
}
~~~

Test điều kiện biên hoàn toàn xác định:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class ExpiryPolicyTest {
    private static final Instant DEADLINE =
        Instant.parse("2026-12-12T02:00:00Z");

    @Test
    void expiresExactlyAtDeadline() {
        Clock before = Clock.fixed(
            DEADLINE.minusNanos(1), ZoneOffset.UTC);
        Clock exactly = Clock.fixed(DEADLINE, ZoneOffset.UTC);
        Clock after = Clock.fixed(
            DEADLINE.plusNanos(1), ZoneOffset.UTC);

        assertThat(new ExpiryPolicy(before).isExpired(DEADLINE))
            .isFalse();
        assertThat(new ExpiryPolicy(exactly).isExpired(DEADLINE))
            .isTrue();
        assertThat(new ExpiryPolicy(after).isExpired(DEADLINE))
            .isTrue();
    }
}
~~~

Với contract “expiry inclusive”, một nano-giây trước deadline chưa expired, đúng deadline đã expired. Nếu persistence/JSON chỉ lưu microsecond hoặc millisecond, phải thiết kế test theo **độ chính xác hệ thống thật**; đừng kỳ vọng DB giữ chính xác nanosecond nếu type/driver làm tròn hoặc cắt.

### 5.1. Cấu hình Clock trong Spring Boot

~~~java
import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class TimeConfiguration {
    @Bean
    Clock businessClock() {
        return Clock.systemUTC();
    }
}
~~~

Một test-specific Clock:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
class FixedBusinessTimeITConfig {
    static final Instant TEST_NOW =
        Instant.parse("2026-12-12T01:59:59Z");

    @Bean
    @Primary
    Clock testBusinessClock() {
        return Clock.fixed(TEST_NOW, ZoneOffset.UTC);
    }
}
~~~

Service production cần nhận `Clock` qua constructor injection. Dùng `@Import(FixedBusinessTimeITConfig.class)` trong integration test để inject bean test. Nếu có nhiều bean `Clock`, đặt qualifier phù hợp; `@Primary` chỉ chọn ưu tiên, không xóa các bean cũ. Spring context caching khiến mọi test class chia sẻ cùng config có thể chia sẻ Clock instance: **không mutate một clock global dùng chung** nếu các test chạy song song.

### 5.2. Clock.fixed, Clock.offset và clock có thể điều khiển

- `Clock.fixed(instant, zone)`: dùng cho test logic ở một instant cụ thể.
- `Clock.offset(base, duration)`: dời thời gian tương đối theo base clock; nếu base clock chạy thật thì kết quả **vẫn trôi**.
- `Clock.systemUTC()`: business clock thật cho production, không phải frozen time.
- Mutable/test clock tự thiết kế: hữu ích khi cần “advance time” nhiều bước, nhưng phải thread-safe và scope riêng cho mỗi test.

Không thay `Thread.sleep(5000)` bằng `Clock.offset(Clock.systemUTC(), FIVE_SECONDS)` rồi kết luận test đã deterministic; đồng hồ gốc vẫn chạy.

## 6. Ranh giới giữa application clock, database clock và broker clock

Giả sử service dùng injected `Clock.fixed` nhưng repository chạy:

~~~sql
insert into coupons(code, expires_at, created_at)
values (:code, :expiresAt, now());
~~~

`expiresAt` do ứng dụng truyền có thể là fixed-time, còn `now()` lấy từ PostgreSQL transaction clock **thật của database**. Một test kiểm tra `created_at` bằng fixed application instant sẽ fail nếu không kiểm soát logic này.

### 6.1. Cách xử lý có chủ đích

1. **Ownership application**: nếu business time phải do application quyết định, truyền instant rõ ràng vào SQL, ví dụ `created_at = :nowFromClock`. Unit/integration test inject fixed `Clock`.
2. **Ownership database**: nếu audit field theo DB clock, test query thời gian DB hoặc assert thuộc một khoảng hợp lý, **không** so bằng fixed Java clock.
3. **Contract giao giữa hai hệ thống**: nêu rõ ai cấp timestamp, độ chính xác, timezone và tính inclusive của deadline.
4. **Event-driven**: consumer không được mặc định `event.occurredAt == Instant.now()`; cần phân biệt event time và processing time.

PostgreSQL `now()`/`transaction_timestamp()` là timestamp tại đầu transaction. `statement_timestamp()` là mốc đầu statement, `clock_timestamp()` là clock hiện tại khi gọi. Dùng đúng hàm theo mục đích, và ghi hàm đã dùng trong failure context khi có thể ảnh hưởng kết quả.

### 6.2. Test integration với database time

Nếu mục tiêu là “row được tạo gần thời điểm request”, có thể chụp trước/sau mốc business operation:
 
~~~java
Instant lowerBound = Instant.now();
callOrderApi();
Instant upperBound = Instant.now();

Instant stored = jdbc.queryForObject(
    "select created_at from orders where request_key = ?",
    (rs, rowNum) ->
        rs.getObject("created_at", java.time.OffsetDateTime.class)
          .toInstant(),
    requestKey);

assertThat(stored).isBetween(
    lowerBound.minusSeconds(2),
    upperBound.plusSeconds(2));
~~~

Đây là **bounded wall-clock approximation** cho scenario không freeze DB time; allowance cần xuất phát từ contract và môi trường. Nếu CI có clock skew giữa JVM và PostgreSQL container, assertion có thể flaky. Với thời gian nghiệp vụ bắt buộc chính xác, ưu tiên timestamp do application kiểm soát hoặc query DB clock trong cùng miền thời gian thay vì cộng “2 giây” tùy hứng.

## 7. Timezone, locale, DST và precision

Một Unix instant như `2026-12-12T02:00:00Z` đại diện thời điểm tuyệt đối. Cách hiển thị có thể khác ở `Asia/Ho_Chi_Minh`, `UTC` hoặc `Europe/Berlin`. Nếu test phụ thuộc `ZoneId.systemDefault()`, cùng code và seed có thể PASS/FAIL ở hai runner.

### 7.1. Ghi rõ ZoneId và offset

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

Instant instant = Instant.parse("2026-12-12T02:00:00Z");

ZonedDateTime vietnam =
    instant.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
ZonedDateTime utc =
    instant.atZone(ZoneId.of("UTC"));
~~~

Lưu trữ audit/deadline bằng `Instant` hoặc timezone-aware type khi phù hợp; chỉ chuyển qua local zone ở ranh giới hiển thị/lịch. `LocalDateTime` không chứa zone/offset, nên không đại diện duy nhất cho một instant quanh DST gap/overlap.

### 7.2. Kiểm tra DST gap/overlap thay vì hard-code đồng hồ

~~~java
import java.time.LocalDateTime;
import java.time.ZoneId;

ZoneId zone = ZoneId.of("Europe/Berlin");
LocalDateTime requested =
    LocalDateTime.of(2025, 10, 26, 2, 30);

int validOffsetCount =
    zone.getRules().getValidOffsets(requested).size();

// Tại overlap, có thể có hai offsets hợp lệ.
assertThat(validOffsetCount).isEqualTo(2);
~~~

Bài test lịch nên xác minh behavior khi một local time không tồn tại (DST gap) hoặc có hai offset hợp lệ (DST overlap). Ghi tên zone IANA và phiên bản tzdb/JDK khi lỗi; quy định timezone thay vì dựa vào máy developer. Ngay cả cùng seed, cập nhật tzdb có thể ảnh hưởng lịch trong một số vùng.

### 7.3. Thống nhất precision

| Ranh giới | Rủi ro |
|---|---|
| Java `Instant` | Hỗ trợ nanosecond precision |
| PostgreSQL `timestamp/timestamptz` | Thường lưu microsecond precision |
| JSON số epoch milliseconds | Cắt phần micro/nanosecond |
| Message event time | Có thể là seconds/milliseconds tùy schema |
| API deadline | So sánh inclusive/exclusive khác nhau |

Không assert bằng `assertEquals` trên hai instant nếu một bên đã serialize xuống precision thấp hơn. Contract cần công bố precision và normalization; test dùng exactly-equal khi thật sự bảo đảm equal hoặc so sánh có biên đã được định nghĩa, tránh “khoảng vài giây cho chắc”.

## 8. Seed: biến dữ liệu ngẫu nhiên thành đầu vào tái lập

Một test sinh account ID, quantity, SKU, amount, danh sách event hoặc thứ tự fixture một cách ngẫu nhiên. Nếu seed được tạo từ `System.currentTimeMillis()` rồi không ghi, failure không thể tái dựng đúng dữ liệu.

### 8.1. Dùng seed do CI truyền và log ngay đầu test

~~~java
import java.util.SplittableRandom;

public final class TestRandom {
    public static long configuredSeed() {
        return Long.parseLong(
            System.getProperty("it.seed", "20261212"));
    }

    public static SplittableRandom forScenario(String caseId) {
        long seed = configuredSeed();
        // Chỉ để diễn giải. Nếu cần ổn định qua JDK/algorithms,
        // hãy định nghĩa hash/PRNG có version hoặc lưu generated fixture.
        long derived = seed ^ (long) caseId.hashCode();
        return new SplittableRandom(derived);
    }
}
~~~

~~~java
@Test
void createsOrderWithSeededQuantity() {
    long seed = TestRandom.configuredSeed();
    SplittableRandom random =
        TestRandom.forScenario("createsOrderWithSeededQuantity");
    int quantity = random.nextInt(1, 6);

    System.out.printf(
        "TEST_SEED=%d quantity=%d%n", seed, quantity);
    // Seed + case ID + PRNG version + call order đều phải ổn định.
}
~~~

Giữ `seed` dạng signed 64-bit hoặc định nghĩa định dạng canonical rõ ràng; đừng ghi “randomized” mà bỏ seed. Nếu dùng framework property-based testing, dùng **seed/counterexample do framework công bố** và lệnh replay của framework, không tự suy diễn seed của một PRNG khác.

### 8.2. Vì sao cùng seed vẫn có thể cho dữ liệu khác?

- Thứ tự gọi PRNG thay đổi khi thêm một fixture hoặc branch.
- Một `Random` chung bị nhiều thread tiêu thụ theo lịch khác nhau.
- Duyệt `HashMap/HashSet`/thứ tự DB không có `ORDER BY` rồi dùng random theo thứ tự đó.
- Mã hash/PRNG library hoặc algorithm thay đổi giữa phiên bản.
- Seed chỉ điều khiển dữ liệu; UUID.randomUUID(), clock, network, DB sequence và Kafka offset vẫn biến thiên.
- External service dùng bộ sinh ngẫu nhiên riêng; seed của JUnit không kiểm soát nó.

**Quy tắc:** seed + thuật toán/phiên bản + fixture + thứ tự gọi cần được coi là một gói. Đối với dữ liệu quan trọng, ghi luôn các **generated inputs đã redacted**, không chỉ seed.

### 8.3. Không dùng seed test cho bảo mật

`SplittableRandom`/`Random` có tính tái lập, không phải nguồn entropy bảo mật để tạo key/token production. Test có thể dùng seeded PRNG để sinh dữ liệu giả; production secrets phải dùng API bảo mật và không ghi lại vào failure artifact.

## 9. Những nguồn bất định seed không thể đóng băng

Ngay cả khi clock fixed và seed cố định:

- Threads có thể chạy theo lịch khác nhau.
- Kafka partition assignment và consumer rebalance thay đổi.
- PostgreSQL row lock/transaction commit order thay đổi.
- TCP timeout, packet loss, DNS cache và connection pool khác nhau.
- Retry/backoff jitter và circuit breaker state khác nhau.
- Docker image tag có thể trỏ tới build mới; runner CPU quota khác.
- External provider không nhất thiết hỗ trợ deterministic replay.

Ví dụ race:

~~~text
Thread A: đọc stock=1
Thread B: đọc stock=1
Thread A: update stock=0
Thread B: update stock=0
~~~

Nếu test dùng `Thread.sleep` để “sắp xếp” thread, vẫn có thể PASS/FAIL ngẫu nhiên dù seed không đổi.

### 9.1. Điều khiển interleaving khi cần

- Dùng `CountDownLatch`/`CyclicBarrier` ở những mốc hợp lệ để bảo đảm hai transaction đã tới điểm cạnh tranh.
- Mỗi thread cần transaction/connection riêng nếu đang test optimistic locking hoặc deadlock.
- Dùng timeout hữu hạn cho barrier; không chờ vô hạn khi một thread fail sớm.
- Log sequence các mốc “A read”, “B read”, “A commit”, “B rollback” với correlation/test thread ID.
- Không biến test-only barrier thành behavior production; cấu hình hook chỉ cho integration test khi phù hợp.

**Giới hạn:** barrier có thể tái hiện một điều kiện interleaving cụ thể, nhưng không chứng minh mọi lịch xen kẽ đều an toàn. Seed không tái hiện scheduler; cần ghi timeline/trace và kiểm thử nhiều interleavings có chủ đích.

## 10. Dấu thời gian có tương quan: trace và timeline

Một failure ở consumer có thể bắt nguồn từ HTTP request vài giây trước, outbox publisher, broker hoặc database. Ghi timeline bằng **mốc logic + timestamp UTC**:

~~~text
runId=ci-58241 attempt=1 test=OrderExpiryIT
seed=68341 clockMode=FIXED businessNow=2026-12-12T01:59:59Z
2026-12-12T02:00:00.001Z [API] request-start requestKey=it-7fe...
2026-12-12T02:00:00.028Z [DB] order/outbox transaction committed
2026-12-12T02:00:00.081Z [Kafka] producer ack partition=0 offset=39
2026-12-12T02:00:00.127Z [consumer] event received eventId=e83...
2026-12-12T02:00:00.179Z [consumer] transaction rolled back SQLSTATE=23505
2026-12-12T02:00:00.355Z [test] expected=APPLIED actual=RETRYING
~~~

Đây chỉ là ví dụ log giả định; chính instrumentation phải phát dữ liệu thật. Không “điền” các mốc không được quan sát hoặc khẳng định transaction commit dựa vào log trước commit.

### 10.1. Tách correlation IDs

| ID | Mục đích |
|---|---|
| `runId` | Một pipeline invocation |
| `testCaseId` | Một scenario/parameterized test |
| `attempt` | Lần chạy/retry của test |
| `requestKey` | Một ý định nghiệp vụ/API request |
| `traceId` | Distributed trace liên dịch vụ |
| `eventId` | Một event logic giữ nguyên qua redelivery |
| `orderId` | Aggregate/business identity |
| `seed` | Đầu vào của random generator, không phải business ID |

Không gộp hết thành cùng một UUID nếu lifecycle khác nhau; một request có thể phát nhiều events, một event có thể được xử lý nhiều attempts.

### 10.2. Ghi hai mốc đối với latency

Log `observedAtUtc` và `elapsedMillis` đo bằng monotonic clock. Khi nhiều host có clock skew, so sánh timestamp của các host có thể sai thứ tự tuyệt đối; trace propagation, server spans, broker offsets và causal sequence giúp định vị. Không tự suy ra network latency bằng phép trừ hai wall timestamps từ hai máy không đồng bộ.

## 11. Failure manifest: cấu trúc dữ liệu có thể dùng để replay

Một artifact mẫu (dữ liệu giả, **không** phải output của một test thực tế):

~~~json
{
  "schemaVersion": "test-failure-context/v1",
  "runId": "ci-58241",
  "attempt": 1,
  "test": {
    "class": "com.example.order.OrderExpiryIT",
    "method": "expiresExactlyAtDeadline",
    "displayName": "expiry boundary / coupon",
    "parameterCase": "at-deadline"
  },
  "failure": {
    "observedAtUtc": "2026-12-12T02:00:00.412Z",
    "type": "AssertionFailedError",
    "expected": "HTTP 201",
    "actual": "HTTP 409",
    "traceId": "7b93...",
    "requestKey": "it-7fe..."
  },
  "time": {
    "businessClockMode": "FIXED",
    "businessInstant": "2026-12-12T01:59:59Z",
    "jvmZone": "UTC",
    "locale": "vi-VN",
    "dbTimeSource": "PostgreSQL transaction_timestamp",
    "deadline": "2026-12-12T02:00:00Z"
  },
  "random": {
    "seed": "68341",
    "generator": "SplittableRandom",
    "generatorVersion": "JDK-21",
    "fixtureVersion": "coupon-fixture-v3"
  },
  "build": {
    "commit": "a1b2c3d4",
    "jdk": "21.0.x",
    "testTask": "integrationTest",
    "ciJobId": "58241",
    "shard": "2-of-6"
  },
  "environment": {
    "os": "linux-x64",
    "postgresImage": "postgres:16-alpine",
    "kafkaImage": "apache/kafka-native:3.8.0",
    "springProfile": "integration-test",
    "dockerAvailable": true,
    "timezoneDataVersion": "record-from-runtime"
  },
  "observations": {
    "ordersCommitted": 0,
    "outboxCommitted": 0,
    "consumerLastState": "NOT_APPLICABLE"
  },
  "replay": {
    "clock": "2026-12-12T01:59:59Z",
    "seed": "68341",
    "requires": "same fixture, migrations, broker/DB versions"
  }
}
~~~

**Không lưu giả giá trị như “record-from-runtime” trong artifact thực**: tại runtime phải thay bằng phiên bản thật nếu thu thập được, hoặc ghi `unknown`/`unavailable` trung thực. Đừng kết luận bản ghi này hoàn toàn tái lập network race chỉ vì manifest đủ trường.

### 11.1. Tách manifest và dữ liệu nhạy cảm

Cho phép logging theo allowlist:

- Được: test ID, nonsecret feature flag, JVM timezone, image version, SQLSTATE, topic name, record offset, synthetic fixture IDs.
- Cần redaction: raw HTTP body chứa PII, SQL bind values có customer info, payment fields, access tokens, cookies, JDBC URL có credentials.
- Tuyệt đối không: env dump nguyên xi, private key, password, auth token, production customer data.
- Với exception message, lọc secret trước khi đưa vào CI artifacts.
- Với JSON snapshot/fixture, tạo dữ liệu synthetic hoặc mã hóa/hash những trường nhạy cảm nếu phù hợp chính sách.

Retention của failure artifacts nên có giới hạn và quyền truy cập theo mức độ nhạy cảm. Correlation ID không được mặc định biến thành nơi ghi email/phone thật.

## 12. Thu thập metadata từ environment mà không log toàn bộ environment

Một helper test minh họa:

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;

public final class TestEnvironmentSnapshot {

    public static Map<String, String> capture() {
        Map<String, String> values = new LinkedHashMap<>();
        values.put("observedAtUtc", Instant.now().toString());
        values.put("jvmZone", ZoneId.systemDefault().getId());
        values.put("locale", Locale.getDefault().toLanguageTag());
        values.put("javaVersion",
            System.getProperty("java.version", "unknown"));
        values.put("osName",
            System.getProperty("os.name", "unknown"));
        values.put("osArch",
            System.getProperty("os.arch", "unknown"));
        values.put("seed",
            System.getProperty("it.seed", "20261212"));
        values.put("clockMode",
            System.getProperty("it.clock.mode", "SYSTEM_UTC"));

        // Chỉ những env variables đã được cho phép.
        values.put("ciRunId",
            System.getenv().getOrDefault("CI_RUN_ID", "local"));
        values.put("commit",
            System.getenv().getOrDefault("GIT_COMMIT", "unknown"));
        return values;
    }
}
~~~

**Lưu ý:** `System.getenv()` trong code chỉ được truy vấn **hai tên allowlisted**; không serialize cả map môi trường, vì có thể chứa secrets. Các tên env CI thực tế khác nhau giữa GitHub Actions, GitLab, Jenkins; map chúng về `CI_RUN_ID`/`GIT_COMMIT` trong runner hoặc ghi adapter phù hợp.

Trong mọi test, hãy log version và seed **trước khi thực thi bước có thể fail**. Nếu chỉ ghi khi `@AfterEach` chạy, một process kill/OOM/hang có thể khiến không có manifest. Có thể phát metadata khi test bắt đầu và bổ sung failure details ở callback sau.

## 13. JUnit Jupiter extension: ghi artifact khi test thất bại

Một cách triển khai là đăng ký extension để ghi metadata khi test bắt đầu, rồi xuất JSON khi test method có exception/assertion failure.

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.extension.AfterTestExecutionCallback;
import org.junit.jupiter.api.extension.BeforeEachCallback;
import org.junit.jupiter.api.extension.ExtensionContext;

public final class FailureContextExtension
        implements BeforeEachCallback, AfterTestExecutionCallback {

    private static final ExtensionContext.Namespace NS =
        ExtensionContext.Namespace.create(
            FailureContextExtension.class);

    private static final ObjectMapper JSON = new ObjectMapper();

    @Override
    public void beforeEach(ExtensionContext context) {
        context.getStore(NS).put(
            "startedNanos", System.nanoTime());

        // Phát metadata sớm cho CI, kể cả khi về sau
        // có timeout hoặc failure trước callback cuối.
        context.publishReportEntry(Map.of(
            "testId", context.getUniqueId(),
            "it.seed", System.getProperty("it.seed", "20261212"),
            "it.clock.instant",
                System.getProperty("it.clock.instant", "SYSTEM"),
            "java.version",
                System.getProperty("java.version", "unknown")
        ));
    }

    @Override
    public void afterTestExecution(ExtensionContext context) {
        if (context.getExecutionException().isEmpty()) {
            return;
        }

        long start = context.getStore(NS)
            .get("startedNanos", Long.class);
        long elapsedNanos = System.nanoTime() - start;

        String runId = System.getenv()
            .getOrDefault("CI_RUN_ID", "local");
        String attempt =
            System.getProperty("it.attempt", "1");

        Map<String, Object> report = new LinkedHashMap<>();
        report.put("schemaVersion", "it-failure/v1");
        report.put("testId", context.getUniqueId());
        report.put("testName", context.getDisplayName());
        report.put("runId", runId);
        report.put("attempt", attempt);
        report.put("failedAtUtc", Instant.now().toString());
        report.put("elapsedNanos", elapsedNanos);
        report.put("seed",
            System.getProperty("it.seed", "20261212"));
        report.put("businessClockInstant",
            System.getProperty("it.clock.instant", "SYSTEM"));
        report.put("zone",
            java.time.ZoneId.systemDefault().getId());
        report.put("javaVersion",
            System.getProperty("java.version", "unknown"));
        report.put("exceptionType",
            context.getExecutionException().orElseThrow()
                .getClass().getName());

        // Không lưu nguyên exception message/stack trace chưa redacted.
        // Test artifacts cần allowlist thông tin đã kiểm duyệt.
        String filename =
            "failure-" + UUID.randomUUID() + ".json";
        Path target = Path.of(
            "build", "reports", "integration-failures", filename);

        try {
            Files.createDirectories(target.getParent());
            String json = JSON.writerWithDefaultPrettyPrinter()
                .writeValueAsString(report);
            Files.writeString(
                target, json, StandardCharsets.UTF_8);
            context.publishReportEntry(
                "failureContextFile", target.toString());
        } catch (IOException ex) {
            // Không che lỗi assertion gốc bằng lỗi ghi diagnostic.
            context.publishReportEntry(
                "failureContextWriteError",
                ex.getClass().getSimpleName());
        }
    }
}
~~~

~~~java
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
@ExtendWith(FailureContextExtension.class)
class OrderExpiryIT {
    // Tests với Clock, fixture, Testcontainers...
}
~~~

### 13.1. Những gì extension này chứng minh và chưa chứng minh

- `beforeEach` thu monotonic start và publish seed/clock properties trước khi chạy test method.
- `afterTestExecution` thấy exception của **test method** và ghi JSON tối thiểu; nếu assertion fail, file giúp nối lại scenario.
- Các lỗi trong `@BeforeEach`, `@AfterEach`, process crash, JVM OOM, abrupt termination hoặc CI runner kill có thể **không được bắt đầy đủ** bởi extension này. Cần thêm JUnit Platform listener/test task report, runner logs và artifact upload chính sách để bao quát lifecycle khác.
- TestWatcher là lựa chọn khác để quan sát kết quả test đã kết thúc, nhưng callback cũng không phải bảo đảm khi JVM bị kill và không thay thế build-level diagnostics.
- `Instant.now()` ở extension là **failure observation time thật**; không dùng nó thay cho business Clock đã freeze. Property `it.clock.instant` chỉ là tuyên bố cấu hình; nếu Clock bean lấy giá trị từ nguồn khác, cần ghi **Clock bean thực tế** hoặc snapshot tại domain boundary.
- Một filename có UUID khác mỗi lần là ổn cho artifact identity; replay dựa vào nội dung seed/test ID/config, không dựa vào tên file.
- Exception message/SQL bind values có thể chứa dữ liệu nhạy cảm; chỉ lưu exception type hoặc bản đã redacted.

**Cần bổ sung cho production-quality harness:** version của failure manifest schema, kiểm tra khả năng ghi thư mục, upload artifact với retention, và báo rõ nếu không ghi được. Không âm thầm coi “không có artifact” là bằng chứng test đã PASS.

## 14. Lệnh replay có kiểm soát: Gradle, JUnit và Clock

Để có lệnh chạy lại thật sự tái lập, phải bảo đảm property từ Gradle **được forward vào test JVM**, chứ không chỉ tồn tại trong Gradle daemon.

### 14.1. Ví dụ cấu hình Gradle Groovy DSL

~~~groovy
tasks.withType(Test).configureEach {
    useJUnitPlatform()

    systemProperty 'it.seed',
        (project.findProperty('itSeed') ?: '68341').toString()

    systemProperty 'it.clock.instant',
        (project.findProperty('itClock')
            ?: '2026-12-12T01:59:59Z').toString()

    systemProperty 'it.zone',
        (project.findProperty('itZone') ?: 'UTC').toString()

    systemProperty 'user.timezone',
        (project.findProperty('itZone') ?: 'UTC').toString()

    systemProperty 'it.attempt',
        (project.findProperty('itAttempt') ?: '1').toString()

    testLogging {
        events 'FAILED', 'SKIPPED'
        exceptionFormat 'FULL'
    }
}
~~~

Nếu build có task `integrationTest` riêng, cần cấu hình task đó (ví dụ nó cũng thuộc type `Test`). Đừng giả định tên class kết thúc `IT` được Gradle `test` khám phá; test source set, filtering và task wiring phải được định nghĩa trong project.

### 14.2. Bean Clock đọc property replay

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneId;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
class ReplayClockITConfig {
    @Bean
    @Primary
    Clock replayClock() {
        Instant fixed = Instant.parse(
            System.getProperty(
                "it.clock.instant", "2026-12-12T01:59:59Z"));
        ZoneId zone = ZoneId.of(
            System.getProperty("it.zone", "UTC"));
        return Clock.fixed(fixed, zone);
    }
}
~~~

Bằng cách này, giá trị `-PitClock` được chuyển thành system property `it.clock.instant` và đọc bởi test bean. Không dùng `Clock.systemUTC()` trong replay bean rồi chỉ ghi “fixed” trong manifest.

### 14.3. Lệnh replay minh họa

~~~bash
./gradlew integrationTest \
  --tests 'com.example.order.OrderExpiryIT' \
  -PitSeed=68341 \
  -PitClock=2026-12-12T01:59:59Z \
  -PitZone=UTC \
  -PitAttempt=2
~~~

Lệnh này chỉ có ý nghĩa khi project đã khai báo task `integrationTest`, test filter và service fixture tương ứng. Trên Windows PowerShell, có thể dùng `.\gradlew.bat` và đưa options trên cùng dòng hoặc dùng dấu tiếp dòng phù hợp PowerShell; cú pháp backslash ở trên dành cho shell POSIX.

**Bản replay đủ ngữ cảnh** cần thêm Git SHA, Testcontainers images, migration version, generated inputs, feature flags, lịch sử retry và fault injection. Cùng `itSeed` và `itClock` không tự đồng bộ được broker consumer hoặc DB scheduler.

### 14.4. Seed cho parameterized tests

Với `@ParameterizedTest`, mỗi case cần một danh tính ổn định để derive PRNG:

~~~java
@ParameterizedTest(name = "quantity {0}")
@ValueSource(ints = {1, 2, 5})
void checksQuantity(int quantity) {
    SplittableRandom random = TestRandom.forScenario(
        "checksQuantity/q=" + quantity);
    int discount = random.nextInt(0, 100);
    // Assertion dùng quantity và discount.
}
~~~

Nếu tên test thay đổi hoặc parameter order thay đổi, derived seed từ string có thể đổi. Vì vậy khi failure, **ghi actual generated inputs**; đừng chỉ dựa vào tên display name được framework render.

## 15. Testcontainers và metadata môi trường lúc thất bại

Khi integration test phụ thuộc PostgreSQL, Kafka, Redis hoặc HTTP stub, cần biết phiên bản/config đã chạy.

### 15.1. Thu thập các metadata có ích

| Thành phần | Nên ghi | Không nên ghi |
|---|---|---|
| PostgreSQL container | image tag/digest nếu xác định được, server_version, TimeZone, isolation, migration version, startup/health | Password, raw JDBC URL có credentials |
| Kafka container | image/tag, topic, partition count, serializer, group ID, offset, ack mode, retry/DLT policy | SASL credentials, secrets |
| Redis container | image/version, TTL config/key prefix, logical DB trong test | Toàn bộ keyspace của môi trường khác |
| HTTP stub/provider | stub version/scenario, response status, delay/fault mode, request count | Authorization headers, raw PII payload |
| Docker/CI runner | Docker available, architecture, CPU/memory constraints, shard, runner type | Host secrets/full env dump |
| Spring application | active profiles, relevant feature flags, Spring/JDK versions | Whole `application.yml` khi chứa secrets |

Image tag như `postgres:16-alpine` có thể thay đổi theo thời gian. Nếu cần replay dài hạn, ghi image digest/immutable reference và cách lấy version thực; không chỉ tin rằng cùng tag luôn cho cùng bytes.

### 15.2. Query thông số thật từ PostgreSQL

~~~sql
select current_setting('server_version') as pg_version;
select current_setting('TimeZone') as pg_timezone;
select current_setting('transaction_isolation') as isolation;
select clock_timestamp() as db_observed_at;
~~~

`server_version` và zone là thông tin có thể thu được từ JDBC của application. Với migration tool như Flyway/Liquibase, có thể ghi schema history version **nếu phạm vi test cần**; không đọc file config riêng ngoài bài trong công việc worker.

### 15.3. So sánh clock app và clock DB có giới hạn

~~~java
Instant appBefore = Instant.now();
OffsetDateTime dbObserved = jdbc.queryForObject(
    "select clock_timestamp()",
    (rs, i) -> rs.getObject(1, OffsetDateTime.class));
Instant appAfter = Instant.now();
Instant dbInstant = dbObserved.toInstant();
~~~

Nếu đồng hồ hai process đồng bộ tốt, `dbInstant` thường nằm gần khoảng `[appBefore, appAfter]`. Nhưng có network latency, driver buffering và skew; không dùng phép đo này làm chứng cứ microsecond-accurate. Nếu DB instant nằm xa khoảng kỳ vọng, ghi nhận nghi vấn clock skew và điều tra NTP/container time. Không tự ý chỉnh system clock của CI runner dùng chung để “sửa” test.

### 15.4. Context cache và lifecycle ảnh hưởng replay

Spring TestContext có thể cache ApplicationContext, gồm bean Clock, connection pool và Testcontainers integration. Nếu một test đổi mutable Clock bean hoặc cấu hình fake provider mà không reset, test sau chịu state cũ. Nếu container reuse, database/topic còn state trước.

- Prefer fixed immutable Clock cho mỗi context variant.
- Dùng fixture ownership/correlation ID riêng.
- Reset fake server queues/probes đúng scope.
- Không đóng container vẫn được tham chiếu bởi context cache.
- Khi cần cách ly tuyệt đối, dùng database/schema/container riêng hoặc cấu hình context riêng.
- Ghi rõ reuse/no-reuse, context profile, initialization/migration.

## 16. Mốc failure cần ghi ở từng boundary API–DB–messaging

Một test xử lý order đi qua nhiều service cần bằng chứng tại ranh giới, không phải một timestamp cuối cùng.

### 16.1. API và external HTTP

Ghi tối thiểu:

- Request ID/correlation ID và thời điểm request start.
- HTTP method, URL **template** (không ghi query PII), timeout policy, attempt number.
- Response status, codec/contract outcome hoặc root cause type.
- Elapsed đo bằng monotonic timer.
- Business response code phân biệt timeout với validation rejection.

**Không coi** HTTP status 503 do API trả là bằng chứng trực tiếp remote HTTP 503: API có thể map TCP timeout thành 503. Cần quan sát provider/stub và root cause để phân biệt.

### 16.2. Service và transaction

Ghi:

- Transaction bắt đầu, commit, rollback hoặc unknown; tránh ghi “committed” trước commit.
- Request/event/aggregate ID để query row theo owner.
- SQLSTATE nếu database exception phát sinh.
- Isolation level, lock wait/timeout nếu race liên quan transaction.
- Data fixture version và schema migration version.
- Số order/outbox/dedup row đã **commit**, không chỉ EntityManager persisted trong một transaction chưa kết thúc.

### 16.3. Messaging

Ghi:

- Producer ack time và topic/partition/offset nhận từ SendResult.
- Event ID ổn định, Kafka key, header schema version.
- Consumer received/processed/failed timestamps cùng group ID, attempt.
- DLT reason/exception type và retry budget.
- Offset commit khi đó là điều test thực sự cần xác nhận.
- Downstream projection/ledger effect, terminal business outcome theo event ID.

Producer ack và DB commit của consumer là hai mốc khác nhau. Lỗi chỉ xuất hiện khi consumer rebalance hoặc retry có thể không tái hiện từ seed nếu không biết attempt, partition và thứ tự sự kiện.

### 16.4. Chuỗi timeline với causal ordering

~~~text
run=ci-58241 seed=68341
t=02:00:00.001Z api.start requestKey=R
t=02:00:00.028Z db.commit outbox.eventId=E
t=02:00:00.081Z kafka.ack partition=0 offset=39
t=02:00:00.127Z consumer.receive eventId=E attempt=1
t=02:00:00.179Z db.rollback SQLSTATE=23505
t=02:00:00.355Z test.timeout expected=APPLIED actual=RETRYING
~~~

Đây là ví dụ minh họa. Vì log ở các process có thể có clock skew, nên **correlation, trace parent-child, partition offset và business state** quan trọng không kém timestamp. Mốc `db.rollback` phải do transaction instrumentation báo, không suy từ một log exception bất kỳ.

## 17. Clock cố định không thay thế việc chờ tác vụ bất đồng bộ

Một test có thể freeze business time nhưng Kafka consumer vẫn nhận event theo real scheduler; PostgreSQL vẫn xử lý transaction trong real time; network timeout vẫn đo wall elapsed.

### 17.1. Awaitility chờ condition thay vì ngủ

~~~java
publisher.publish(event);

await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        ProjectionRow row = probe.findByEventId(event.eventId())
            .orElseThrow();
        assertThat(row.status()).isEqualTo("APPLIED");
    });
~~~

`Clock.fixed` giúp kết quả business logic deterministic; `Awaitility` giải quyết việc consumer hoàn tất **không cùng thời điểm**. Chúng giải quyết hai bài toán khác nhau.

Nếu cần chứng minh không có side effect, đừng chỉ đợi timeout rồi query trống. Hãy chờ outcome terminal `REJECTED`/DLT hoặc mốc handler completion đã định nghĩa, sau đó mới assert row không tồn tại.

### 17.2. Virtual time chỉ tác động đến scheduler được cấu hình

Trong Reactor, `StepVerifier.withVirtualTime` có thể điều khiển một số scheduler/timer reactive. Nó **không tự nhảy thời gian của Kafka broker, PostgreSQL, TCP socket hay một ScheduledExecutorService bên ngoài**. Một bài kiểm thử reactive virtual-time chỉ chứng minh behavior trong vùng scheduler/stream đã được virtualize.

### 17.3. Không ép timeout chính xác theo millisecond

Test failure như “phải timeout đúng 500 ms” dễ flaky dưới CI load, GC và pool contention. Hãy kiểm tra:

1. Lỗi đúng loại (ví dụ read timeout thay vì business rejection).
2. Không có domain outcome không hợp lệ.
3. Tổng deadline hữu hạn.
4. Không có side effect bất thường sau mốc terminal.
5. Có elapsed duration thực để điều tra, nhưng không dùng một giá trị ±1 ms làm correctness oracle khi chưa có hợp đồng.

## 18. Đồng bộ concurrency: seed, barrier và timeline bổ trợ nhau

Hai test chạy cùng seed nhưng khác transaction interleaving có thể kết quả khác nhau. Để tái hiện lost update/optimistic conflict, hãy dùng barrier ở điểm đọc state.

~~~java
CountDownLatch bothRead = new CountDownLatch(2);
CountDownLatch releaseWrites = new CountDownLatch(1);

// Trong mỗi worker transaction, sau khi đọc cùng version:
bothRead.countDown();
if (!releaseWrites.await(5, TimeUnit.SECONDS)) {
    throw new AssertionError("Timed out waiting for release");
}
// Sau đó thử update trong transaction riêng.

// Trong orchestration thread:
if (!bothRead.await(5, TimeUnit.SECONDS)) {
    throw new AssertionError("Workers did not reach read point");
}
releaseWrites.countDown();
~~~

Đây là sơ đồ code minh họa, không phải test chạy độc lập: cần executor, Spring TransactionTemplate/transaction riêng cho từng thread, try/finally release latch và cleanup. Nếu worker fail trước barrier, orchestrator phải unblock/fail có diagnostics, không treo CI.

Ghi vào failure artifact:

- Seed và dữ liệu row/version ban đầu.
- Thread/transaction ID tại mỗi mốc.
- Thứ tự logical events: `A.read`, `B.read`, `A.write`, `B.rollback`.
- Isolation level và optimistic lock/SQLSTATE nếu có.
- Thời gian chờ lock và trạng thái transaction cuối.

**Giới hạn:** một barrier chỉ kiểm soát một vài mốc, không chứng minh tính đúng cho mọi lịch xen kẽ. Muốn có replay gần hơn cần có fault hooks, deterministic scheduler mô phỏng hoặc model-based exploration phù hợp.

## 19. Khi replay không tái hiện được: phân biệt ba cấp độ

| Cấp độ | Điều giữ cố định | Chưa giữ cố định | Kết luận đúng |
|---|---|---|---|
| Replay input | Seed, fixture, request payload, clock instant | Scheduling, broker, network, lock order | Cùng đầu vào, chưa chắc cùng failure |
| Replay scenario | Input + environment images/config + fault scenario + correlation | Một phần interleaving/host load | Gần điều kiện cũ, nhưng có thể khác outcome |
| Replay interleaving | Input + mốc synchronization/fault injection + transaction isolation | Những phụ thuộc/đồng hồ chưa kiểm soát | Có khả năng tái hiện race cụ thể |
| End-to-end reproduction | Phục dựng đủ boundary quan trọng | Production-only dependencies | Evidence mạnh, nhưng không bảo đảm mọi thứ giống 100% |

“Không repro được” không đồng nghĩa bug không tồn tại. Nó có thể chỉ ra đầu vào khác, thiếu một mốc timing, race chưa được điều khiển hoặc environment drift.

### 19.1. Kế hoạch điều tra từng bước

1. Xác minh test filter/task có thực sự chạy đúng test/parameter case.
2. Chạy lại đúng Git SHA, seed, fixture, fixed clock, timezone, image/migration.
3. So sánh generated inputs và initial DB/broker state, không chỉ seed.
4. So sánh first divergent event trong timeline và trạng thái terminal.
5. Tắt chia sẻ state giữa tests; chạy một mình, rồi chạy full suite/shard để tìm order dependence.
6. Nếu chỉ fail khi parallel, ghi và điều khiển interleaving bằng barrier/fault injection.
7. Nếu chỉ fail trên CI, kiểm tra CPU quota, network, timezone/tzdb, Docker version, clock skew, connection pool và test report.
8. Sau khi sửa, giữ regression test tập trung vào bất biến nghiệp vụ; không chỉ tăng retry/sleep để làm xanh pipeline.

## 20. Ma trận lỗi thời gian và bằng chứng cần giữ

| ID | Triệu chứng | Thu thập tối thiểu | Thiết kế test đúng |
|---|---|---|---|
| TD-01 | Expiry fail sát deadline | Business instant, deadline, zone, precision | Fixed Clock, test trước/đúng/sau mốc |
| TD-02 | Test fail chỉ trên runner khác zone | ZoneId, JVM timezone, Locale | Explicit UTC + conversion tại boundary |
| TD-03 | Lỗi quanh DST | IANA zone, local time, tzdb/JDK version | Valid offsets/gap-overlap cases |
| TD-04 | DB created_at khác Java time | App/DB timestamps, SQL function, skew | Cùng owner clock hoặc bounded assertion |
| TD-05 | TTL Redis expire khác kỳ vọng | Redis TTL/key/prefix, app time, network delay | TTL probe thực + bounded wait, không chỉ freeze JVM |
| TD-06 | Retry backoff test flaky | Attempt count, jitter seed, elapsed, deadline | Bounded policy, poll terminal state |
| TD-07 | Seed giống, fixture khác | PRNG version, generated inputs, call order | Ghi actual inputs và case ID |
| TD-08 | Concurrency fail chỉ parallel | Barrier milestones, thread/tx IDs, lock state | Controlled transactions/interleavings |
| TD-09 | Consumer lag | Event time, broker append, partition/offset, group lag | Await eventual effect, có timeout |
| TD-10 | Kafka duplicate processing | Event ID, attempt, DB marker, offset | Idempotent side effect |
| TD-11 | Docker image drift | Image digest/version, migration, test task | Pin version/digest hợp lý |
| TD-12 | Test pass local, fail CI | Commit, JVM flags, CPU, shard, timezone, env | Replay same run context |
| TD-13 | AfterEach cleanup che side effect | Cleanup timing, request ID, SQL probe | Assert trước cleanup, per-owner delete |
| TD-14 | CI rerun pass nhưng lần đầu fail | Attempt/run ID riêng, original artifact | Bảo toàn first-failure evidence |
| TD-15 | Clock fixed nhưng scheduler không chạy | Clock mode, executor scheduler, task trigger | Kiểm soát scheduler độc lập |
| TD-16 | Randomized test không replay | Seed, PRNG algorithm, generated values | Seed input + example-based regression |

Không gom tất cả thành một “determinism integration test”: TD-01/03 có thể kiểm ở unit/clock level; TD-04/05 cần DB/Redis thật; TD-09/10 cần broker/consumer thật; TD-08 cần đồng bộ transaction.

## 21. CI runner: metadata phải tồn tại ngay cả khi fail trước assertion

Một cơ chế capture có thể có **ba lớp**:

1. **Preflight manifest:** tại bắt đầu job/test, ghi Git SHA, task, JDK, OS, zone, seed, clock config, shard, image versions và feature flags allowlisted.
2. **Per-scenario evidence:** request/event IDs, generated fixtures, fault injection, observations/timeline theo correlation.
3. **Failure bundle:** JUnit XML, exception type, logs đã redacted, SQL/broker probes, replay command, last known state. Upload ngay cả khi test task fail theo CI workflow.

### 21.1. Phân biệt retry của ứng dụng và retry của CI

- Application retries: một operation gửi HTTP/Kafka nhiều attempts trong **cùng test run**.
- CI rerun: test method/chunk được chạy lại sau failure, có **attempt** riêng.

Nếu CI tự rerun làm job xanh, vẫn phải giữ **attempt=1** artifact và đánh dấu test flaky/rerun. Không thay thế failure của attempt 1 bằng kết quả attempt 2 mà mất seed/clock ban đầu.

### 21.2. Không thu thập môi trường bằng cách dump tất cả secrets

Không đưa output nguyên vẹn của `env`, `printenv`, toàn bộ Spring environment hay system properties vào artifact khi có secret. Dùng allowlist rõ (ví dụ JAVA_VERSION, CI_RUN_ID, GIT_COMMIT, TZ), và với Docker chỉ ghi metadata container cần thiết, không ghi container env passwords.

### 21.3. Tránh oversharing và dữ liệu không ổn định

- Ghi absolute path test source nếu cần, nhưng không đưa home directory/username máy cá nhân vào log public.
- Dùng timestamp UTC ISO-8601; kèm zone ID khi business logic phụ thuộc local time.
- Ưu tiên test run ID, event ID và fixture key thay vì log toàn bộ database.
- Không ghi full request body chứa PII; dùng payload schema/hash và synthetic test values.
- Không ghi credentials/Authorization/cookies.
- Nếu lưu network trace, áp chính sách retention và redaction riêng.

## 22. Bài tập thực hành

### Bài tập A — Thiết kế failure manifest

Một test OrderExpiryIT fail trên CI nhưng PASS local. Bạn có log “Expected 201, actual 409”.

**Yêu cầu:** thiết kế manifest có ít nhất mười trường thuộc bốn nhóm: time, seed/input, environment và observation. Giải thích trường nào cho biết **business Clock** và trường nào là **thời điểm test harness ghi failure**.

**Gợi ý đáp án:** businessClockInstant, deadline, timestampUtc, JVM zone, DB timezone, seed, generated input, Git SHA, JDK, image versions, requestKey/traceId, expected/actual status, SQLSTATE nếu có.

### Bài tập B — Boundary expiry và precision

Một coupon deadline là `2026-12-12T02:00:00Z`; contract quy định expired tại instant bằng hoặc sau deadline. Viết ba case: trước deadline, đúng deadline, sau deadline. Inject `Clock.fixed` trong mỗi case. Nếu DB chỉ lưu microsecond precision, giải thích tại sao cần chọn test instants phù hợp hoặc normalize precision.

**Gợi ý:** trước deadline false, đúng deadline true, sau deadline true. Không dùng `Thread.sleep` để chờ đúng mốc.

### Bài tập C — Cùng seed nhưng khác outcome

Hai runner dùng seed 68341 và cùng JSON payload, nhưng một run tạo double order, run kia chỉ một order. Hãy liệt kê ít nhất năm nguyên nhân **không do seed**: thread interleaving, transaction isolation, Kafka redelivery, listener offset, retry, shared fixture, container drift, external provider latency. Thiết kế barrier/correlation và DB probe để chứng minh race.

### Bài tập D — Clock nào thực sự được freeze?

Một Spring service inject fixed Clock, nhưng repository chạy `INSERT ... created_at = now()`. Test assert `created_at == businessClockInstant` bị fail. Hãy giải thích sự khác biệt, chọn một clock owner rõ và sửa test/application theo mục tiêu nghiệp vụ.

### Bài tập E — Replay Gradle

Cho failure manifest:

~~~json
{
  "test": "com.example.order.OrderExpiryIT",
  "seed": "68341",
  "businessInstant": "2026-12-12T01:59:59Z",
  "zone": "UTC",
  "task": "integrationTest"
}
~~~

Viết lệnh `./gradlew integrationTest --tests ...` và các Gradle systemProperties cần forward. Nêu thêm ba dữ kiện để replay đáng tin hơn: Git SHA, image digest/migration, generated fixture/attempt.

### Bài tập F — Thứ tự log ở nhiều host

API host ghi `02:00:00.200Z`, Kafka worker ghi `02:00:00.100Z` cho event từ API. Có chắc worker chạy trước API không?

**Đáp án:** không. Host clock skew, log buffer và event creation/processing timestamps có thể khác. Dùng trace parent-child, Kafka offset, correlation/event ID và mốc commit để dựng causal order; đo duration bằng monotonic clock trong từng process.

### Bài tập G — Fail nhanh nhưng không mất diagnostics

Một consumer test chờ side effect 10 giây rồi timeout. Hãy bổ sung failure details:

- Event ID, topic/partition/offset, group ID, key.
- Producer ack succeeded hay failed.
- Latest outcome/DB marker/projection.
- Consumer retry/DLT state, root exception type.
- Clock mode, seed, timezone, run/attempt ID.
- Replay command và image versions.

Giải thích vì sao chỉ tăng timeout từ 10 lên 60 giây có thể che lỗi.

### Bài tập H — Thử tái hiện một race

Hai transaction đồng thời đọc cùng version row. Hãy dùng CountDownLatch để bảo đảm cả hai đọc xong trước khi write, sau đó assert một commit thành công và một optimistic conflict theo contract. Ghi initial version, thread IDs, commit/rollback và isolation. Cùng seed không thay thế barrier.

## 23. Checklist trước khi kết luận test có thể tái hiện

- [ ] Tiêu đề/mục tiêu bài test và scenario/parameter case được ghi chính xác.
- [ ] Có run ID, attempt/shard ID và Git SHA.
- [ ] Có failure timestamp UTC ISO-8601, khác với business clock instant.
- [ ] Có wall-clock observation và monotonic elapsed time khi cần đo duration.
- [ ] Có ZoneId, JVM timezone/locale và tzdb/JDK version khi logic lịch phụ thuộc zone.
- [ ] Đã chỉ rõ clock owner: application, DB, provider hay broker.
- [ ] Nếu business time cần cố định, service nhận Clock qua DI; không còn Instant.now() vô thức tại boundary liên quan.
- [ ] DB now()/clock_timestamp() không bị giả định tuân theo fixed Java Clock.
- [ ] Timestamp precision/rounding và inclusive/exclusive deadline được nêu trong contract.
- [ ] Random test ghi seed, PRNG algorithm/version và generated input đủ để replay.
- [ ] PRNG không bị chia sẻ không kiểm soát giữa threads.
- [ ] Fixture/query/sort có thứ tự ổn định, không phụ thuộc iteration order/SELECT thiếu ORDER BY.
- [ ] Không dùng seed cố định để tạo production secrets.
- [ ] Có correlation ID, requestKey, eventId và aggregate ID đúng phạm vi.
- [ ] Test chỉ chờ condition với timeout hữu hạn, không sleep fixed như oracle.
- [ ] Negative assertion có terminal state hoặc mốc xử lý hoàn tất rõ.
- [ ] Dùng barrier/fault injection có kiểm soát nếu cần tái hiện concurrency interleaving.
- [ ] Spring TestContext và Testcontainers lifecycle không rò state giữa tests.
- [ ] Đã ghi PostgreSQL/Kafka/Redis image versions và môi trường runner khi liên quan.
- [ ] Cùng seed không được suy thành cùng scheduler/network/offset order.
- [ ] Failure artifact gồm expected/actual và root exception type; không dùng status chung che tầng lỗi.
- [ ] Lệnh replay forward đúng Gradle properties vào test JVM.
- [ ] Test task/filter thực sự khám phá và chạy đúng scenario.
- [ ] Original failure artifact được giữ ngay cả khi CI rerun pass.
- [ ] Logging/redaction không tiết lộ credentials, PII, raw sensitive payload hay full env.
- [ ] Chỉ kết luận phần **đã quan sát và kiểm chứng**, không khẳng định full determinism vô căn cứ.

## 24. Tổng kết

**Ghi lại thời điểm, seed và điều kiện môi trường khi lỗi xảy ra là phần của thiết kế kiểm thử, không phải thao tác chữa cháy sau khi CI đỏ.** Thời điểm tuyệt đối phải được ghi bằng UTC và nguồn clock rõ; elapsed phải đo bằng monotonic timer; nghiệp vụ phụ thuộc deadline phải có Clock có thể inject; random input cần seed/algorithm/fixture đã ghi; và mỗi failure cần run/attempt ID, Git/JDK/container versions, correlation cùng actual observations.

Cùng seed không bảo đảm tái hiện thread scheduling, Kafka redelivery, PostgreSQL lock order hay network timeout. Kết hợp **fixed business time + seeded inputs + fixture ownership + observation timeline + controlled interleaving khi cần** mới tạo bằng chứng hữu ích để cô lập flaky test. Với JUnit, Spring TestContext và Testcontainers, một failure manifest có cấu trúc, được ghi sớm và redacted, giúp nhóm phát triển replay điều kiện quan trọng và xác định mốc sai thay vì che race bằng sleep, retry hoặc timeout lớn hơn.
