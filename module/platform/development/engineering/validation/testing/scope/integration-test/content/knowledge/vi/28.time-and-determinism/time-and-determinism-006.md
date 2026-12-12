# Phân biệt thời gian ảo với thời gian thực của dependency ngoài

## 1. Bài toán: chỉnh đồng hồ trong test nhưng dependency vẫn chạy theo thời gian thật

Một nền tảng học tập cho phép học viên tạo đường dẫn tải chứng chỉ có hiệu lực 15 phút. API lưu thời điểm hết hạn vào PostgreSQL, phát sự kiện `CertificateLinkCreated` và có một worker dọn các đường dẫn quá hạn. Để kiểm thử nhanh, nhóm dùng `Clock.fixed(...)`, sau đó “tua” thêm 16 phút rồi kỳ vọng đường dẫn hết hạn ngay.

Nhưng bộ test vẫn có thể thất bại:

- Spring service dùng `Clock` giả đã thấy 16 phút trôi qua, trong khi câu SQL `WHERE expires_at <= now()` vẫn dựa trên đồng hồ PostgreSQL thật.
- `@Scheduled(fixedDelay = ...)` không tự chạy chỉ vì `Clock` trong application được tăng.
- Kafka/RabbitMQ, Redis, object storage hoặc dịch vụ xác thực bên ngoài vẫn dùng đồng hồ và timer của chính chúng.
- `Mono.delay` có thể chạy theo virtual scheduler của Reactor, nhưng HTTP socket và broker consumer vẫn cần thời gian thật để hoàn thành.
- WireMock đã cài delay 800 ms vẫn giữ response thật trong khoảng đó dù test tăng `Clock` của ứng dụng một giờ.
- Một `Future.get(200, MILLISECONDS)` hết hạn theo thời gian chờ của thread, không theo fake `Clock` của business logic.
- Test local và CI có múi giờ, độ trễ, scheduling và timezone database khác nhau, làm một phép assert chính xác mili-giây trở nên không ổn định.

Tất cả tình huống đều bắt nguồn từ việc **gộp nhiều khái niệm “thời gian” làm một**. Trong integration test, thay đổi đồng hồ của ứng dụng không có nghĩa bạn đã kiểm soát thời gian của tất cả dependency.

Bài này thuộc chương **Thời gian và tính xác định**, module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Module hướng dẫn kiểm thử tích hợp tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài, thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt thời gian nghiệp vụ (wall-clock), thời gian trôi qua (elapsed/monotonic), đồng hồ giả, scheduler ảo và thời gian của hệ thống ngoài.
2. Xác định dependency nào sử dụng `java.time.Clock` của ứng dụng và dependency nào giữ timer hoặc đồng hồ riêng.
3. Kiểm thử expiry, deadline, cron, retry/backoff và timeouts với đúng mức ảo hóa.
4. Thiết kế integration test dùng PostgreSQL, Kafka/RabbitMQ, Redis, HTTP/WireMock và Testcontainers mà không trộn hai loại thời gian.
5. Phân biệt assertion xác định theo business timestamp với assertion bất đồng bộ cần timeout thời gian thực.
6. Tránh các false positive do fake time, timezone, clock skew, transaction và cleanup.
7. Tạo ma trận phép thử có chủ đích: business time ảo để nhanh và chính xác; external dependency dùng real time để kiểm chứng ranh giới.

## 2. Bản đồ các loại thời gian

| Loại | Ví dụ API | Ý nghĩa | Có bị ảnh hưởng khi thay Spring `Clock`? |
| --- | --- | --- | --- |
| **Wall-clock / UTC instant** | `Instant.now(clock)` | “Bây giờ là lúc nào?” theo mốc UTC | Có, **nếu code thực sự dùng bean Clock đó** |
| **Local/civil time** | `LocalDate.now(clock)` và `ZoneId` | Ngày học, lịch theo múi giờ, DST | Có, nếu có Clock + ZoneId phù hợp |
| **Elapsed/monotonic time** | `System.nanoTime()`, timer cấp OS | Khoảng thời gian trôi qua | Không |
| **Virtual scheduler time** | Reactor `VirtualTimeScheduler` | Khi nào task/operator do scheduler quản lý được kích hoạt | Chỉ scheduler được thay bằng virtual scheduler |
| **HTTP client timeout** | connect/read/response timeout | Chờ network I/O bao lâu | Thường không |
| **Database server clock** | PostgreSQL `now()` | Thời gian của DB/transaction | Không |
| **Broker timer/clock** | Kafka retention, RabbitMQ TTL | Lifecycle message/partition/queue | Không |
| **External service clock** | Redis TTL, S3 URL expiry, OAuth/JWT verifier | Quyết định hết hạn do service đó thực hiện | Không, trừ khi service cung cấp cơ chế test clock riêng |
| **Test harness deadline** | JUnit `assertTimeout`, Awaitility | Ngưỡng chờ để test kết thúc | Không vì thay business Clock đơn lẻ |

Bảng trả lời một câu hỏi cơ bản: **ai là chủ sở hữu của thời gian được quan sát?** Nếu timestamp do Spring service tính bằng `Clock` đã inject, có thể ảo hóa trực tiếp. Nếu thứ tự/timeout do broker, socket, database hoặc scheduler của thư viện quyết định, phải kiểm soát đúng cơ chế đó hoặc kiểm thử bằng thời gian thật.

### “Thời gian ảo” không chỉ có một hình thức

Có hai cách khác nhau:

- **Giả đồng hồ (fake/fixed/mutable Clock):** thay giá trị trả về khi code hỏi “bây giờ là lúc nào”. Nó không tự làm bất kỳ tác vụ nào chạy.
- **Lịch thực thi ảo (virtual scheduler):** điều khiển cả đồng hồ của scheduler và thời điểm nó kích hoạt các tác vụ đã đăng ký trên scheduler. Tăng virtual time có thể kích hoạt nhiều timer gần như tức thì, nhưng chỉ những timer thuộc scheduler này.

Không thể suy rằng vì một service dùng `Clock.fixed` nên `@Scheduled`, `Thread.sleep`, `CompletableFuture` hay HTTP client sẽ chạy nhanh hơn.

## 3. Ví dụ xuyên suốt: chứng chỉ hết hạn sau 15 phút

Một hệ thống phát chứng chỉ khi học viên hoàn thành khóa học:

```mermaid
flowchart LR
    API["POST /certificates/links"] --> S["CertificateLinkService"]
    S --> DB[("PostgreSQL link + expires_at")]
    S --> O[("Outbox")]
    O --> K["Kafka / RabbitMQ"]
    K --> W["Cleanup / notification worker"]
    S --> URL["Storage pre-signed URL"]
    U["Student"] --> READ["GET /certificates/links/{id}"]
    READ --> DB
    READ --> EXT["Object storage"]
```

Cùng một đường dẫn có thể có nhiều mốc thời gian:

- `createdAt` do application ghi.
- `expiresAt = createdAt + 15 phút` do application tính.
- PostgreSQL lưu timestamp theo kiểu dữ liệu của DB.
- Job cleanup chạy theo scheduler riêng.
- Broker gắn timestamp hoặc quản lý TTL/retention.
- Object storage kiểm tra hạn của URL theo đồng hồ service từ xa.
- HTTP request có timeout chờ network.
- JUnit có deadline để kết thúc test nếu hệ thống treo.

**Không mặc định các mốc này đồng bộ hoặc có chung clock.** Cần định nghĩa hợp đồng: API từ chối ngay khi `clock.instant() >= expiresAt`, hay DB làm việc đó bằng `now()`? Link hết hạn theo application policy hay theo chữ ký URL của object storage? Worker cleanup chạy tức thì, theo phút hay eventual?

## 4. Nguyên tắc đầu tiên: xác định “nguồn thời gian” của từng quyết định

Trước khi viết test, lập bảng phụ thuộc:

| Quyết định / trạng thái | Nguồn thời gian | Kiểm thử phù hợp |
| --- | --- | --- |
| “Thời hạn học thử 7 ngày đã hết chưa?” | `Clock` trong domain service | Fake Clock và assert ranh giới chính xác |
| “Cache application trả dữ liệu stale chưa?” | Clock/scheduler của cache cụ thể | Tiêm clock/scheduler nếu thư viện hỗ trợ; nếu không, test TTL thực |
| “DB tìm row quá hạn bằng `now()`” | Clock của DB | Dùng timestamp chủ động hoặc kiểm thử với DB thời gian thực |
| “Cleanup cron đã trigger chưa?” | Spring scheduler | Điều khiển scheduler/trigger hoặc test lịch chạy thời gian thật |
| “Kafka record bị retention xóa chưa?” | Broker config, log/clock broker | Test broker thật, timeout thực, config test rút ngắn |
| “RabbitMQ message đi DLQ sau TTL chưa?” | RabbitMQ timer/queue policy | Broker thật, chờ event có deadline thực |
| “WireMock response delay bao lâu?” | Server timer thực | Kiểm tra bằng HTTP client timeout, có biên dư |
| “JWT có hết hạn chưa?” | Clock/verifier thực sự kiểm tra token | Điều khiển clock tại verifier (nếu có API) hoặc tạo token `exp` thích hợp |
| “Link S3 presigned được chấp nhận không?” | Đồng hồ storage và signing logic | Kiểm thử URL với storage tương thích thật hoặc seam riêng |
| “Awaitility đợi worker hoàn tất” | Đồng hồ của test process | Chờ thực với deadline; không bị fake Clock tua nhanh |

**Quy tắc:** test phải mô tả rõ *bộ phận nào được ảo hóa* và *bộ phận nào vẫn thật*. Một bài integration test có thể cố ý trộn hai loại, miễn là assertion không giả định toàn hệ thống dùng cùng một nguồn.

## 5. Wall-clock và monotonic clock: cùng đo thời gian nhưng trả lời câu hỏi khác

### Wall-clock: thời điểm tuyệt đối

`Instant.now(clock)` trả về một mốc có thể lưu database, so sánh với `expiresAt`, in trong audit log và truyền qua event. Wall-clock có thể chịu ảnh hưởng clock skew, NTP adjustment hoặc lỗi cấu hình timezone ở tầng hiển thị.

Ví dụ:

```java
Instant createdAt = clock.instant();
Instant expiresAt = createdAt.plus(Duration.ofMinutes(15));
boolean expired = !clock.instant().isBefore(expiresAt);
```

Ở đúng bằng `expiresAt`, predicate trên trả **expired = true**. Contract này cần được định nghĩa rõ ở biên: `now >= expiresAt` hay `now > expiresAt`.

### Monotonic/elapsed time: khoảng thời gian trôi qua

Timeout và đo latency thường dùng nguồn thời gian trôi qua như `System.nanoTime()` hoặc timer cấp hệ điều hành. Nguồn này không đại diện cho ngày/giờ calendar và không thể chuyển trực tiếp sang `Instant`.

```java
long startNanos = System.nanoTime();
operation();
long elapsedNanos = System.nanoTime() - startNanos;
Duration elapsed = Duration.ofNanos(elapsedNanos);
```

Giá trị này chỉ có ý nghĩa khi lấy **hiệu giữa hai lần đọc** trong cùng đồng hồ monotonic. Không lưu giá trị nanoTime làm business timestamp hoặc so sánh giữa hai máy.

### Vì sao liên quan đến test?

Nếu test tăng `MutableClock` hai giờ trong một microsecond, nghiệp vụ “certificate expired” có thể đổi tức thì; nhưng network timeout 300 ms không nên bị coi là đã hết chỉ vì Clock tăng. Ngược lại, `Thread.sleep(300)` không nhất thiết làm một `Clock.fixed` tiến tới mốc hết hạn.

## 6. Thiết kế Spring bean Clock làm nguồn thời gian nghiệp vụ

Production dùng đồng hồ thật, test có thể thay thế bằng đồng hồ kiểm soát được. Ví dụ Java 17+ và Spring Boot:

```java
import java.time.Clock;
import java.time.ZoneOffset;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TimeConfiguration {
    @Bean
    public Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

Service nghiệp vụ nhận `Clock` qua constructor:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import org.springframework.stereotype.Service;

@Service
public class CertificateExpiryPolicy {
    private static final Duration TTL = Duration.ofMinutes(15);
    private final Clock clock;

    public CertificateExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    public Instant computeExpiry() {
        return clock.instant().plus(TTL);
    }

    public boolean expired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
```

Code đang dùng `Clock` do Spring inject nên có thể kiểm soát từ test. Nếu một chỗ khác gọi trực tiếp `Instant.now()`, `new Date()` hoặc `System.currentTimeMillis()` thì nó vẫn dùng đồng hồ hệ thống. Tìm và chuẩn hóa nguồn thời gian ở các lớp chịu quyết định nghiệp vụ.

### Vì sao UTC và Instant?

- `Instant` biểu diễn mốc thời gian tuyệt đối, giảm nhầm lẫn DST.
- `Clock.systemUTC()` giúp default ổn định giữa developer workstation và CI.
- `ZonedDateTime`/`ZoneId` vẫn cần cho lịch học theo địa phương, nhưng nên chuyển sang `Instant` tại boundary lưu trữ hoặc truyền sự kiện nếu schema cho phép.
- Một service có thể cần đồng hồ và timezone nghiệp vụ riêng; đừng âm thầm dùng default timezone của máy chạy test.

## 7. JUnit: dùng Clock.fixed để test biên chính xác

`Clock.fixed` là lựa chọn đơn giản nhất khi test không cần làm thời gian di chuyển. Chỉ thay đồng hồ của đối tượng đang kiểm tra, không can thiệp system clock.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class CertificateExpiryPolicyTest {

    private static final Instant T0 =
            Instant.parse("2030-01-01T12:00:00Z");

    @Test
    void expiresExactlyAtTheDeadline() {
        Clock beforeDeadline = Clock.fixed(
                T0.plus(Duration.ofMinutes(15)).minusNanos(1),
                ZoneOffset.UTC);
        Clock exactlyAtDeadline = Clock.fixed(
                T0.plus(Duration.ofMinutes(15)),
                ZoneOffset.UTC);

        var before = new CertificateExpiryPolicy(beforeDeadline);
        var at = new CertificateExpiryPolicy(exactlyAtDeadline);
        Instant expiry = T0.plus(Duration.ofMinutes(15));

        assertFalse(before.expired(expiry));
        assertTrue(at.expired(expiry));
    }
}
```

Đây là **unit test của policy**, không phải test PostgreSQL hoặc scheduler. Nó kiểm tra hai trường hợp khó tái hiện bằng thời gian thực: “1 ns trước hạn” và “đúng tại hạn”.

Điểm mạnh: test chạy ngay và kết quả không phụ thuộc tốc độ máy. Giới hạn: không chứng minh API/DB/broker đã dùng cùng quy tắc hoặc các tác vụ chạy nền đã xử lý.

## 8. Clock.offset và MutableClock: chỉ thay thứ gì thực sự dùng Clock

`Clock.offset(baseClock, offset)` tạo một clock nhìn thấy thời gian lệch so với clock gốc. Nếu `baseClock = Clock.systemUTC()`, nó **vẫn tiến theo real time**, chỉ lệch theo offset; do đó test không hoàn toàn deterministic. Khi cần tiến thời gian bằng lệnh rõ ràng, có thể dùng test Clock giữ `Instant` trong `AtomicReference`.

Ví dụ test-support thuần Java:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class MutableClock extends Clock {
    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    public MutableClock(Instant initial, ZoneId zone) {
        this(new AtomicReference<>(Objects.requireNonNull(initial)), zone);
    }

    private MutableClock(AtomicReference<Instant> current, ZoneId zone) {
        this.current = current;
        this.zone = Objects.requireNonNull(zone);
    }

    public void advance(Duration duration) {
        current.updateAndGet(value -> value.plus(duration));
    }

    public void set(Instant value) {
        current.set(Objects.requireNonNull(value));
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId zone) {
        // Giữ chung trạng thái thời gian khi đổi cách diễn giải múi giờ.
        return new MutableClock(current, zone);
    }

    @Override
    public Instant instant() {
        return current.get();
    }
}
```

`AtomicReference` làm thao tác đọc/đặt/advance an toàn về tính nguyên tử; nó **không** khiến toàn bộ quá trình nhiều services/threads tự đồng bộ. Nếu worker đọc clock trước khi test advance, worker có thể tiếp tục xử lý theo snapshot cũ. Muốn test đúng interleaving, cần thêm latch/barrier hoặc trạng thái nghiệp vụ.

Test ranh giới:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class MutableClockTest {

    @Test
    void advancesBusinessTimeWithoutSleeping() {
        Instant t0 = Instant.parse("2030-06-01T00:00:00Z");
        MutableClock clock = new MutableClock(t0, ZoneOffset.UTC);
        CertificateExpiryPolicy policy = new CertificateExpiryPolicy(clock);

        Instant expiry = policy.computeExpiry();
        assertFalse(policy.expired(expiry));

        clock.advance(Duration.ofMinutes(14));
        assertFalse(policy.expired(expiry));

        clock.advance(Duration.ofMinutes(1));
        assertTrue(policy.expired(expiry));
    }
}
```

Không cần `Thread.sleep(15 * 60 * 1000)`. Nhưng test này vẫn **không** làm Redis key TTL hết hạn hoặc Kafka log segment bị retention xóa.

## 9. Spring TestContext: thay Clock mà không gây rò trạng thái giữa test classes

Trong test Spring, có thể khai báo bean `@Primary` thuộc test configuration. Ví dụ, `CertificateExpiryPolicy` và `TimeConfiguration` nằm trong application được `@SpringBootTest` quét:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;

@SpringBootTest
@Import(FixedClockIntegrationIT.FrozenTime.class)
class FixedClockIntegrationIT {

    @TestConfiguration(proxyBeanMethods = false)
    static class FrozenTime {
        @Bean
        @Primary
        Clock fixedTestClock() {
            return Clock.fixed(
                Instant.parse("2030-05-20T10:00:00Z"), ZoneOffset.UTC);
        }
    }

    @Autowired CertificateExpiryPolicy policy;
    @Autowired Clock clock;

    @Test
    void springServiceReadsTheInjectedClock() {
        assertEquals(
            Instant.parse("2030-05-20T10:15:00Z"),
            policy.computeExpiry());
        assertEquals(
            Instant.parse("2030-05-20T10:00:00Z"),
            clock.instant());
    }
}
```

Ví dụ minh họa wiring, chưa đi qua HTTP/DB. Với test muốn thay đổi clock giữa các method, bean `MutableClock` có thể được inject. Tuy nhiên Spring TestContext **cache ApplicationContext**; một mutable singleton Clock có thể còn giữ thời điểm do test trước thay đổi, nhất là khi chạy song song.

Giải pháp phù hợp:

- Ưu tiên `Clock.fixed` bất biến và cấu hình tách biệt theo test class/context.
- Nếu dùng mutable Clock chung một context, reset trong `@BeforeEach`/**`@AfterEach`**, đồng thời không chạy song song các methods đang thao tác clock đó.
- Nếu nhiều test classes cần mốc khác nhau, dùng cấu hình riêng/context riêng; `@DirtiesContext` chỉ khi cần thiết, vì khởi tạo Spring context tốn chi phí.
- Tránh đổi `TimeZone.setDefault` hoặc system property toàn JVM trong một test chạy song song.
- Đảm bảo code dưới test nhận bean Clock đúng qualifier; nếu có nhiều bean, dùng `@Qualifier` hoặc thiết kế tách clock rõ.

**Lưu ý:** `@DirtiesContext` chỉ quản lý Spring context; nó không reset clock của PostgreSQL, broker, Redis, container hoặc máy CI.

## 10. Thời gian ảo của Reactor: điều khiển scheduler thay vì chỉ thay Clock

Một số luồng dùng Reactor `Mono.delay`, `Flux.interval`, `timeout`, `delayElements`, `retryWhen`. Chúng được điều khiển bởi **Scheduler**, có thể được thay thế bằng `VirtualTimeScheduler` của Reactor Test.

Ví dụ thuần Reactor (`reactor-test`):

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveTimeTest {

    @Test
    void delayedMonoCompletesUnderVirtualScheduler() {
        StepVerifier.withVirtualTime(
                () -> Mono.delay(Duration.ofHours(2))
                          .map(tick -> "READY"))
            .expectSubscription()
            .expectNoEvent(Duration.ofHours(1))
            .thenAwait(Duration.ofHours(1))
            .expectNext("READY")
            .verifyComplete();
    }
}
```

Test này không chờ hai giờ thật vì `Mono.delay` được đặt dưới virtual scheduler. Tuy nhiên, điều đó chỉ đúng khi operator/scheduler được dựng hoặc có thể sử dụng đúng virtual scheduler trong phạm vi thiết lập. Với publisher được tạo quá sớm, scheduler hardcoded hoặc custom executor không được ảo hóa, test có thể vẫn đợi real time hoặc timeout.

Có thể thay `expectNoEvent` bằng `thenAwait(...)` khi mục tiêu chỉ là tiến thời gian và đọc kết quả; `expectNoEvent` là assertion bổ sung rằng chưa có signal trước hạn.

### Giới hạn khi kết hợp WebClient, R2DBC, Kafka hoặc HTTP thật

- Virtual scheduler không làm socket HTTP hoàn tất tức thì.
- WebClient Reactor Netty và connection timeout có event loop/timer riêng, không tự bị StepVerifier điều khiển như `Mono.delay`.
- Kafka listener/Redis hoặc database vẫn cần xử lý thật.
- Một reactive stream chứa cả `Mono.delay` và `WebClient.get()` có **hai nguồn thời gian**; test có thể tua qua delay nhưng vẫn phải chờ network, dữ liệu và commit thực tế.
- Test virtual-time unit cho một pipeline có thể hợp lý; integration test network thật nên có timeout hữu hạn theo wall/elapsed time để phát hiện lỗi.

Không “chữa” test WebClient bằng việc tua virtual time rất xa khi HTTP connection đang thất bại. Trước tiên xác định publisher còn phụ thuộc gì bên ngoài scheduler ảo.

## 11. @Scheduled và cron: fake Clock không tự gọi phương thức đã lên lịch

Giả sử Spring có job:

```java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class CertificateCleanupSchedule {
    private final CertificateCleanupService service;

    public CertificateCleanupSchedule(CertificateCleanupService service) {
        this.service = service;
    }

    @Scheduled(cron = "0 0 * * * *", zone = "UTC")
    public void hourlyCleanup() {
        service.cleanupExpiredLinks();
    }
}
```

Nếu application inject `Clock.fixed` và test advance clock lên ngày mai, Spring scheduler **không đột nhiên gọi** `hourlyCleanup()`. Cron triggering phụ thuộc `TaskScheduler`/trigger và clock/scheduler của nó, không mặc định sử dụng custom bean Clock của service.

### Tách hai điều cần xác minh

1. **Quy tắc cleanup:** Cho thời điểm kiểm soát, service chọn/xóa đúng links hết hạn. Test có thể gọi service trực tiếp với fake Clock và DB thật, đảm bảo query nhận mốc “bây giờ” rõ ràng.
2. **Adapter scheduler:** Trigger có thực sự gọi đúng service ở lịch đã cấu hình, với timezone, concurrency và lifecycle phù hợp? Test riêng với scheduler controllable hoặc chạy lịch ngắn trên real scheduler có deadline.

Không dùng `Thread.sleep(3600000)` để đợi cron hàng giờ. Một integration test có thể trigger scheduler adapter chủ động trong môi trường test, còn test cấu hình cron expression được thực hiện riêng với next execution calculation.

### Đừng gọi service rồi khẳng định scheduler hoạt động

Gọi `cleanupService.cleanupExpiredLinks()` qua Spring bean chỉ chứng minh **business cleanup** và DB integration. Nó không chứng minh `@Scheduled` đã được kích hoạt. Đặt tên và scope của test chính xác để tránh false positive.

## 12. Đồng bộ virtual Clock với PostgreSQL: vấn đề phổ biến nhất

Khi service tạo `expiresAt` bằng fake Clock, nhưng query sử dụng `now()` của PostgreSQL:

```sql
SELECT id
FROM certificate_links
WHERE expires_at <= now()
  AND status = 'ACTIVE';
```

`now()` thuộc **database server**, không thuộc `Clock` của Spring. Tua app Clock từ 2030-05-20 sang 2030-05-21 không đổi `now()` của PostgreSQLContainer. Nếu test tự nghĩ hai clock đã đồng bộ, nó sẽ kết luận sai về logic cleanup.

### Cách A: truyền thời điểm as-of rõ ràng vào query

Thay vì để SQL tự đọc clock, service lấy thời gian từ Clock đã inject rồi truyền qua parameter:

```java
public int expireLinks() {
    Instant asOf = clock.instant();
    return repository.markExpiredAsOf(asOf);
}
```

Ví dụ SQL:

```sql
UPDATE certificate_links
SET status = 'EXPIRED'
WHERE expires_at <= :asOf
  AND status = 'ACTIVE';
```

Cách này đặc biệt phù hợp cho **business expiry theo application clock**. Test advance MutableClock, gọi service qua Spring và kiểm tra row đã commit trên PostgreSQL thật; database chỉ so sánh giá trị parameter và column, không cần chỉnh system clock.

### Cách B: dùng DB clock làm nguồn chân lý

Nếu nghiệp vụ quy định DB là source of truth (ví dụ mốc transaction do server ghi), test cần giữ semantics `now()` thật hoặc thiết kế seam để injection tại database. Có thể tạo fixture timestamp nằm chắc chắn trong quá khứ/tương lai so với DB clock, tránh chờ 15 phút:

```sql
-- Fixture: link đã hết hạn so với clock hiện tại của DB.
INSERT INTO certificate_links (id, expires_at, status)
VALUES (:id, now() - interval '1 hour', 'ACTIVE');
```

Khi kiểm tra “chưa hết hạn”, tạo `expires_at = now() + interval '1 hour'`. Đừng assert chênh lệch vài mili-giây giữa app và DB; hai bên có thể lệch clock/precision và transaction snapshot.

### Phân biệt PostgreSQL now() và clock_timestamp()

Trong PostgreSQL, `now()`/`CURRENT_TIMESTAMP` gắn với **thời điểm bắt đầu transaction**; giá trị có thể không tăng giữa nhiều câu lệnh cùng transaction. `clock_timestamp()` trả thời gian thực tại thời điểm gọi (có thể thay đổi ngay trong transaction).

Nếu test kéo dài transaction rồi mong `now()` tăng sau `Thread.sleep`, đó là **hiểu sai semantics PostgreSQL**, không phải bug của Spring Clock.

## 13. @Transactional trong integration test làm thay đổi quan sát thời gian

Spring test method có `@Transactional` thường được rollback cuối test. Điều này có thể che hai vấn đề:

- Fixture do test thread tạo chưa commit, worker/HTTP server thread khác không nhìn thấy; test hiểu nhầm “cleanup quá hạn không chạy”.
- Worker có transaction độc lập, commit kết quả thật, trong khi test rollback fixture; kết quả trở thành trạng thái mồ côi hoặc lỗi foreign key.

Một integration test về cleanup job nên:

1. Tạo committed fixture qua transaction ứng dụng.
2. Lưu `expiresAt` có contract rõ (app-clock hoặc DB-clock).
3. Trigger service/scheduler theo phạm vi đang kiểm thử.
4. Chờ trạng thái worker hoàn tất với timeout thật nếu bất đồng bộ.
5. Query DB sau commit bằng transaction/connection độc lập.
6. Cleanup đúng fixture ID, không dùng `deleteAll()` trong database chung.

**Không dùng test-managed rollback làm oracle để chứng minh worker transaction rollback.** Đây là hai transaction khác nhau.

### Ví dụ biên dưới dạng ma trận

| Fixture `expiresAt` | `asOf` theo Clock | Kỳ vọng |
| --- | --- | --- |
| 2030-01-01T09:59:59Z | 2030-01-01T10:00:00Z | Đã hết hạn |
| 2030-01-01T10:00:00Z | 2030-01-01T10:00:00Z | Đã hết hạn nếu predicate `<=` |
| 2030-01-01T10:00:00.001Z | 2030-01-01T10:00:00Z | Chưa hết hạn |
| 2030-01-01T11:00:00Z | 2030-01-01T10:00:00Z | Chưa hết hạn |

Khi PostgreSQL column lưu timestamp với precision microsecond, Java `Instant` có thể mang nanosecond; tránh dùng khác biệt 1 ns cho **DB persistence assertion** nếu schema/driver làm tròn hoặc cắt precision. Test 1 ns có thể đặt ở unit policy layer; integration test chọn chênh lệch đủ lớn hoặc kiểm tra chính xác quy tắc conversion được yêu cầu.

## 14. Kafka và RabbitMQ: broker không dùng đồng hồ giả của ứng dụng

### Kafka

Kafka record có timestamp; tùy cấu hình topic, timestamp có thể phản ánh producer `CreateTime` hoặc broker `LogAppendTime`. Retention, segment cleanup, broker-side management và consumer offset không tự chạy nhanh vì Spring fake Clock được tăng.

- `retention.ms` do broker thực thi trên lifecycle của log/segment; không nên giả định record biến mất đúng tuyệt đối ở mili-giây đặt trong config.
- Retry do consumer/listener error handler có scheduler, backoff và clock thuộc client/runtime; không chắc dùng bean Clock nghiệp vụ.
- `KafkaTemplate.send(...).get()` chỉ xác nhận kết quả gửi từ producer; không đợi consumer xử lý/commit DB.
- Test dùng record `eventTime` từ payload có thể kiểm tra expiry logic bằng fake Clock, nhưng **broker retention** phải kiểm chứng riêng bằng broker thật.
- Hai Kafka consumers dùng group ID chung chia partition, gây flaky nếu fixture trùng; cần group/topic namespace riêng theo test.

### RabbitMQ

RabbitMQ TTL và dead-lettering là chính sách do broker quản lý:

- `x-message-ttl` hoặc expiration per-message được broker tính theo timer thật.
- Nack/requeue/retry queue với TTL có lifecycle và routing riêng.
- Tăng Spring `MutableClock` không làm message đi DLQ ngay.
- Thời gian message vào DLQ không nhất thiết đúng tại một thời điểm mà test có thể assert bằng `Thread.sleep(100)`; cần chờ với timeout và quan sát queue/event phù hợp.

### Hai phép thử khác nhau

| Mục tiêu | Thời gian nên điều khiển |
| --- | --- |
| Consumer từ chối event có `expiresAt` đã qua theo app policy | Fake Clock ở consumer; event timestamp fixture riêng |
| Broker tự xóa record qua retention hoặc chuyển message qua TTL/DLQ | Timer/clock thật của broker, test timeout thật |
| Backoff do application có scheduler injectable | Có thể virtualize scheduler **nếu đúng implementation** |
| Backoff do broker, plugin hoặc thư viện bên ngoài | Cấu hình duration ngắn trong test và quan sát thật |

Với thư viện retry không cung cấp cách thay scheduler, cần kiểm tra cơ chế hẹn giờ và cấu hình thực tế trước khi quyết định kiểm thử bằng thời gian ảo hay thời gian thực.

## 15. Redis TTL và cache: kiểm tra đúng chủ sở hữu expiration

Redis TTL là thời gian do Redis server quản lý. Nếu ứng dụng gọi:

```text
SET certificate:abc payload EX 900
```

thì 900 giây là TTL do Redis thực thi. Chỉnh `Clock` trong Spring không làm `TTL certificate:abc` giảm 900 giây. Ngược lại, nếu cache là một map ứng dụng và service kiểm tra `expiresAt` bằng Clock, có thể dùng fake Clock.

Ba lựa chọn test:

1. **Logic expiry của ứng dụng:** lưu `expiresAt` và kiểm tra bằng fake Clock, không phụ thuộc Redis TTL.
2. **Redis TTL thật:** đặt TTL ngắn theo config test, truy vấn Redis thật qua Testcontainers, chờ key biến mất có timeout thực.
3. **Kết hợp:** test tách riêng business policy và Redis eviction; trong test end-to-end, dùng deadline/buffer phù hợp với cả hai timer.

Không kiểm tra Redis TTL bằng cách giả định `Thread.sleep(900)` đồng nghĩa key đã bị xóa chính xác ở một thời điểm. Redis thực hiện expiration theo semantics của server và lệnh truy vấn; đo kết quả bằng truy vấn key/TTL trong khoảng deadline.

Cache phía client có thể có scheduler/clock riêng khác Redis. Cần xác minh `Caffeine`/Ehcache/custom cache dùng clock/ticker nào trong version ứng dụng, không mặc định mọi cache có thể chỉnh bằng bean Clock.

## 16. HTTP/WireMock: fixed delay là real time

WireMock trả response chậm là cách hữu ích để test HTTP client timeout thật.

Ví dụ:

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.Test;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;

class HttpClockBoundaryTest {

    @Test
    void fakeBusinessClockDoesNotSkipSocketTimeout() {
        WireMockServer stub = new WireMockServer(options().dynamicPort());
        stub.start();
        try {
            stub.stubFor(get(urlEqualTo("/catalog/slow"))
                    .willReturn(aResponse()
                            .withStatus(200)
                            .withFixedDelay(1000)
                            .withBody("late")));

            var transport = new SimpleClientHttpRequestFactory();
            transport.setConnectTimeout(250);
            transport.setReadTimeout(250);

            RestClient client = RestClient.builder()
                    .baseUrl(stub.baseUrl())
                    .requestFactory(transport)
                    .build();

            assertThrows(ResourceAccessException.class,
                    () -> client.get()
                            .uri("/catalog/slow")
                            .retrieve()
                            .body(String.class));

            stub.verify(1, getRequestedFor(
                    urlEqualTo("/catalog/slow")));
        } finally {
            stub.stop();
        }
    }
}
```

Ví dụ là HTTP integration test tối thiểu với Spring RestClient (Spring Framework 6.1+/Boot 3.2+ tương thích) và WireMock. Bản thân test không cần `Clock` vì nó kiểm chứng **timeout của transport** chứ không phải expiry nghiệp vụ.

Nếu muốn chứng minh clock giả không ảnh hưởng, có thể đặt `MutableClock` trong service trước/sau lời gọi; HTTP client vẫn hoạt động theo timeout thật. Không cần dùng sleep trong test để tính thời gian. Kiểm tra **exception, request journal và hạn hữu hạn**, không assert “chắc chắn tốn đúng 250 ms” trên CI.

### Những điều cần chú ý

- Stub delay phải lớn đáng kể hơn read timeout để tránh race ở sát ngưỡng.
- Cấu hình phải áp dụng cho **đúng HTTP client bean** đang gọi; WebClient/Feign/JDK HttpClient có timeout APIs riêng.
- Nếu retry được bật, có thể có nhiều HTTP attempts. Khi test transport timeout thuần, tắt retry hoặc assert đúng retry budget.
- `Future.get(timeout)` chỉ giới hạn thread chờ, không thay connect/read timeout.
- Với streaming response, header và body có thể có timeout semantics khác; chọn fault injection đúng phase.
- WireMockServer cần cổng động và owner; không reset/stop server đang phục vụ test khác.

## 17. Toxiproxy và kết nối thực: không thể tua nhanh mạng bằng Clock

Toxiproxy cho phép mô phỏng latency, bandwidth, packet loss hoặc reset connection giữa ứng dụng và dependency. Toxic của proxy ảnh hưởng kết nối đi qua nó, hoạt động theo real time.

```mermaid
flowchart LR
    A["App với fake Clock"] --> P["Toxiproxy: 500 ms latency"]
    P --> R["Redis / Catalog / DB"]
    C["JUnit + Awaitility"] --> A
```

Dù `MutableClock` tăng một ngày, network packet vẫn không tự đi qua proxy nhanh hơn. Tùy loại toxic, HTTP/JDBC client có thể timeout trước khi nhận dữ liệu.

Quy tắc tổ chức test:

- Dùng proxy/container thuộc test; không tạo toxic trên đường mạng được nhiều tests khác dùng chung.
- Đảm bảo application thật sự gọi **qua proxy**, không gọi thẳng dependency.
- Kiểm tra baseline kết nối khỏe trước fault; bật toxic; gọi request mục tiêu; gỡ toxic trong `finally`; kiểm tra recovery.
- So sánh exception, request count, transaction state và business outcome, thay vì chỉ đo wall-time.
- Nếu muốn thử retry 60 giây nhưng CI không thể chờ, đưa retry policy/scheduler vào seam có thể kiểm soát. Không chỉnh clock nghiệp vụ để giả lập socket đã timeout.

## 18. External authentication và object storage: đồng hồ của verifier mới quyết định

JWT có claim `iat`, `nbf`, `exp`. Token do service tạo với fake Clock không nhất thiết được verifier khác chấp nhận; verifier có thể dùng thời gian thật và clock-skew tolerance của riêng nó.

Ví dụ:

- Service A tạo token với `exp = 2030-01-01T11:00Z` nhờ `Clock.fixed`.
- Service B chạy năm khác theo đồng hồ thật, nên xem token là đã hết hạn hoặc chưa hợp lệ.
- Test gắn `@WithMockUser` bỏ qua toàn bộ JWT parsing/validation và có thể xanh giả cho mục tiêu token expiry.

Giải pháp là kiểm thử **token issuer** và **verifier** tại ranh giới phù hợp. Với verifier hỗ trợ clock injection hoặc time override, có thể kiểm thử biên deterministically. Với hệ thống xác thực thực bên ngoài, dùng token TTL ngắn cho test hoặc test claim validation ở mức component riêng; không giả định thay Clock trên một service sẽ đổi đồng hồ của IdP/JWT decoder kia.

Tương tự, URL presigned của S3-compatible storage có thể bị từ chối dựa trên chữ ký, thời hạn, clock skew và clock của storage server. Fake Clock ở service phát URL **không** buộc MinIO/S3 tin mốc đó. Cần tách:

1. Logic tính thời hạn URL của application.
2. Logic ký URL với SDK thực tế.
3. Storage thật chấp nhận/từ chối URL vào thời điểm nào.

Một integration test storage cần nói rõ có dùng MinIO/Testcontainers, AWS real endpoint hay mock; không dùng fake Clock để kết luận service từ xa đã hết hạn URL.

## 19. Retry, backoff và circuit breaker: ai sở hữu scheduler?

Resilience4j, Spring Retry, Reactor Retry và các HTTP client có thể có retry timer khác nhau. Một số hỗ trợ injection scheduler, một số dựa vào executor/sleep hoặc timer của thư viện.

| Thao tác | Nguồn thời gian thường gặp | Test phù hợp |
| --- | --- | --- |
| Business “quá 15 phút thì không retry” | App Clock hoặc timestamp trong job | Fake Clock + oracle về policy |
| Backoff giữa HTTP attempts | Retry library scheduler/thread | Cấu hình test ngắn hoặc scheduler injectable |
| Circuit breaker OPEN 30 giây | CircuitBreaker state/clock của library | Kiểm tra config/state thực tế; test ảo chỉ khi API hỗ trợ |
| Kafka retry topic delay | Broker/consumer processing | Broker thật + wait/poll có timeout |
| Delayed queue RabbitMQ | Broker TTL/plugin | Broker thật + thời gian thực |
| Overall request deadline | HTTP client/operation timeout | Timeout thật và kiểm soát attempt count |

**Không suy từ tên `TimeLimiter` rằng nó sử dụng business Clock.** Một time limiter có thể làm `Future` hoàn tất bằng `TimeoutException` trong khi network task vẫn chạy; cancellation không bảo đảm I/O/transaction đã dừng. Tăng fake Clock chỉ ảnh hưởng việc đặt deadline nếu implementation được viết dùng nó.

### Phân biệt logical duration và physical wait

Giả sử `Retry` cho phép ba attempts với 100 ms backoff. Test có thể:

- Kiểm tra quyết định “retry được hay không” bằng policy unit test với fake time.
- Kiểm tra Spring AOP/wiring và số attempts qua WireMock có thời gian thực, cấu hình backoff ngắn.
- Kiểm tra cơ chế scheduling riêng bằng scheduler ảo nếu thư viện cho phép.
- Kiểm tra side effect (DB/outbox) sau retry bằng query độc lập và Awaitility.

Bốn mục tiêu này không nên gộp vào một assertion “test chạy dưới 300 ms”.

## 20. Awaitility, Future và timeout của test: chờ điều kiện ngoài thật

Khi dependency nằm ngoài virtual clock, test cần chờ một trạng thái quan sát được, có deadline hữu hạn. `Awaitility` và `CompletableFuture.get(timeout)` thường dùng thời gian chờ thật của process.

Ví dụ worker xử lý event rồi cập nhật PostgreSQL:

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;

await()
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        CertificateJob job = repository.findByJobId(jobId).orElseThrow();
        assertEquals("COMPLETED", job.getStatus());
    });
```

`CertificateJob` và `repository` thuộc application minh họa. Đây là **oracle cho kết quả bất đồng bộ**, khác với business expiry predicate. Có thể dùng fake Clock để khiến job đủ điều kiện xử lý, sau đó phải chờ worker/broker/DB commit thật.

### Cách phối hợp hai đồng hồ

```text
1. Tạo fixture và commit DB.
2. MutableClock.advance(15 phút) để đổi business eligibility.
3. Chủ động trigger job hoặc phát event nếu đúng scope.
4. Awaitility đợi DB/consumer result trong tối đa 10 giây THẬT.
5. Assert dữ liệu cuối cùng theo ID fixture và dọn resource.
```

Với test dùng virtual scheduler, việc gọi `thenAwait` có thể khiến operator ảo phát signal ngay; nhưng một `Awaitility` chờ DB thật vẫn cần thời gian thật. Không trộn nguồn thời gian trong cùng một phép so sánh deadline nếu chưa biết chính xác clock của từng thành phần.

## 21. Timezone, DST và clock skew: những lỗi fake time cần bao phủ

**Thời gian tuyệt đối** nên được lưu/truyền bằng `Instant` hoặc định dạng UTC rõ ràng. Nhưng nghiệp vụ như “bài thi mở lúc 8:00 theo giờ địa phương” còn cần timezone cụ thể.

### Múi giờ khác nhau tạo kết quả khác nhau

```java
import java.time.*;

Instant event = Instant.parse("2030-03-31T00:30:00Z");
LocalDate londonDate =
    event.atZone(ZoneId.of("Europe/London")).toLocalDate();
LocalDate vietnamDate =
    event.atZone(ZoneId.of("Asia/Ho_Chi_Minh")).toLocalDate();
```

Hai nơi có thể thuộc ngày/giờ địa phương khác; các ngày chuyển DST có thời điểm **không tồn tại** hoặc **lặp lại** ở một số timezone. `LocalDateTime` không đủ để xác định một `Instant` duy nhất tại vùng có chuyển DST.

### Bài test cần có

- Chính xác tại `expiresAt`.
- 1 giây hoặc mốc precision phù hợp trước/sau hạn.
- Qua nửa đêm theo timezone của tenant.
- Qua ngày cuối tháng/năm nhuận.
- Trường hợp DST gap/overlap nếu sản phẩm phục vụ vùng timezone có DST.
- Clock skew nhỏ giữa issuer và verifier, nếu contract cho phép tolerance.
- Trên DB/serialization, kiểm tra offset, precision và mapping JDBC thực tế.

Không thay đổi timezone mặc định của JVM rồi quên khôi phục; test khác có thể đọc cùng global setting. Dùng `ZoneId` như parameter/bean bất biến thay vì `TimeZone.setDefault` trong suite chạy song song.

## 22. Cô lập Clock và scheduler trong CI

Thời gian ảo giúp test nhanh nhưng lại tạo shared mutable state nếu dùng sai.

Các nguy cơ:

- `MutableClock` singleton bị test A `advance(1 day)` trong khi test B đang tính token TTL.
- Reactor `VirtualTimeScheduler` hoặc scheduler hooks bị reset trong lúc một reactive test khác còn chạy.
- Spring context cache giữ Clock bị advance từ method trước.
- Test A stop executor/scheduler/container mà test B vẫn sử dụng.
- Test dùng fixed date quá xa làm JWT hoặc pre-signed URL không hợp lệ tại dependency thật.
- Test sửa giờ OS hoặc timezone toàn hệ thống trên shared CI runner.
- JUnit `@Timeout` hết hạn, nhưng background work không dừng, vẫn ghi vào fixture sau teardown.

### Cách kiểm soát

1. Không thay system clock, NTP hay timezone toàn máy cho integration test thông thường.
2. Sở hữu clock/scheduler ở cấp test hoặc Spring context; reset khi teardown và tránh chạy song song trên state mutable dùng chung.
3. Nếu phải chia sẻ server/container, mỗi test có run ID, tenant ID, event ID, topic/group/queue riêng.
4. Spring context phải sống tối thiểu lâu bằng executor/client đang sử dụng.
5. Container reuse cần dọn namespace và state tồn đọng; fake Clock không reset Redis/Kafka/DB.
6. Phân biệt deadline của test harness với business deadline; timeout thật phải hữu hạn để tránh treo CI.
7. Trên failure, log thời điểm giả, thời điểm thật, zone, test ID và dependency endpoint (đã mask dữ liệu nhạy cảm).

**Không nên dùng `@ResourceLock` như distributed lock.** Nó có phạm vi JUnit execution trong JVM/launcher tương ứng; hai Gradle worker processes hoặc hai CI shards vẫn có thể đụng resource nhau. Khi chạy đa tiến trình, cần isolation tài nguyên thực.

## 23. Ma trận phối hợp fake time và external real time

| Kịch bản | App Clock | External dependency | Oracle chính | Điều không được giả định |
| --- | --- | --- | --- | --- |
| Certificate expiry policy | Fixed/mutable | Không cần | Predicate đúng biên | Không chứng minh DB cleanup |
| Spring service + Postgres explicit `:asOf` | Mutable | PostgreSQL thật | Row status sau commit | DB `now()` đã tua |
| SQL `expires_at <= now()` | Không cần fake | PostgreSQL thật | Query result theo fixture quá khứ/tương lai | `now()` tăng giữa statements cùng transaction |
| Reactive `Mono.delay` | Virtual Scheduler | Không có I/O | Signal sau virtual delay | Network cũng hoàn thành ngay |
| HTTP read timeout | Không liên quan | WireMock delay thật | Exception + request count | Fake Clock làm socket timeout |
| Redis TTL | Không ảnh hưởng | Redis thật | Key hết hạn trong deadline thật | Clock của Redis chạy theo Spring |
| RabbitMQ TTL/DLQ | Không ảnh hưởng | RabbitMQ thật | Message đến đúng DLQ | Fake Clock kích hoạt TTL |
| Kafka retention | Không ảnh hưởng | Kafka thật | Log/retention theo policy | Xóa record đúng tuyệt đối tại `retention.ms` |
| Scheduled cleanup job | Mutable (eligibility) | Scheduler thật hoặc manual trigger | Service chọn đúng rows và adapter trigger đúng | Clock.advance tự chạy cron |
| OAuth/JWT expiry | Có thể fake issuer | Verifier thật | Token hợp lệ/hết hạn theo verifier | Đồng hồ issuer = verifier |
| S3/MinIO presigned URL | App Clock để tính hạn | Storage service thật | HTTP GET accept/reject | Storage tự dùng fake clock của issuer |
| Distributed async workflow | Fake Clock cho điều kiện nghiệp vụ | DB/broker/worker thật | Final state theo ID + Awaitility | Callback đã kết thúc khi test clock tăng |

## 24. Bài thực hành: link chứng chỉ và worker cleanup

### Bối cảnh

`CertificateLinkService` tạo link có TTL 15 phút và ghi `expiresAt` vào PostgreSQL. API trả `linkId` và `expiresAt`. Một job dọn link hết hạn chạy theo giờ; sau khi link hết hạn, downstream không cho tải chứng chỉ và outbox phát `CertificateLinkExpired`. Một số link có pre-signed URL đến MinIO; Redis giữ key metadata trong 15 phút.

### Thiết kế contract trước

1. Quy tắc application: link hết hạn tại `clock.instant() >= expiresAt`.
2. Source of truth: `expiresAt` được lưu bằng UTC timestamp; SQL cleanup nhận parameter `:asOf` từ Clock của service.
3. Scheduled adapter: nhiệm vụ chỉ gọi cleanup service; có test riêng về trigger.
4. Redis TTL: hành vi eviction của server, **không** phải nguồn quyết định authorization nếu business policy dựa vào PostgreSQL.
5. Pre-signed URL: storage service có policy expiry riêng, kiểm chứng tại boundary MinIO/S3 tương thích.
6. Outbox: một sự kiện `CertificateLinkExpired` cho một link theo contract; consumer có idempotency.

### Bước triển khai

1. Tạo `Clock` bean production là `Clock.systemUTC()`.
2. Dùng `CertificateLinkService` và `CertificateExpiryPolicy` inject Clock thay vì gọi trực tiếp `Instant.now()`.
3. Test policy với `Clock.fixed` ở mốc trước hạn, đúng hạn và sau hạn.
4. Test PostgreSQL integration bằng Testcontainers: fixture committed, query `expires_at <= :asOf`, assert trạng thái cuối qua connection độc lập.
5. Test scheduled adapter trigger service bằng scheduler/test trigger có kiểm soát; **không** đợi một giờ thật.
6. Test Redis TTL trên Redis container: cấu hình TTL test ngắn, query đến khi key biến mất với deadline thật, không advance Clock.
7. Test HTTP timeout bằng WireMock fixed delay dài hơn HTTP client read timeout; assert exception và request journal.
8. Test broker event: gửi `CertificateLinkExpired` qua Kafka/RabbitMQ thật và xác minh consumer side effect sau commit bằng Awaitility.
9. Test MinIO/S3 URL với storage endpoint thật nếu nằm trong scope; kiểm tra token/signature expiry theo thời gian của storage service, tránh tua Clock mâu thuẫn.
10. Chạy song song các test methods/classes với Clock/fixture/consumer namespace riêng; không reset shared scheduler hoặc stop shared container giữa chừng.
11. Thu log gồm `testRunId`, `linkId`, `clock.instant()`, `Instant.now()` thực để phân biệt hai nguồn, không lộ URL có chữ ký.
12. Cleanup đúng DB rows, topic/group/queue, Redis keys và object prefix do test sở hữu.

### Given–When–Then

| Case | Given | When | Then |
| --- | --- | --- | --- |
| Policy before expiry | `T0 + 14m59s` | Check access | Hợp lệ |
| Policy at expiry | `T0 + 15m` | Check access | Bị từ chối |
| PostgreSQL explicit time | Row `expiresAt=T0+15m`, app `asOf=T0+16m` | Cleanup service | Row EXPIRED đã commit |
| PostgreSQL clock independence | App fake Clock tăng, query vẫn dùng `now()` | Query trực tiếp | Kết quả phụ thuộc clock thật của DB |
| Scheduled adapter | Trigger theo test scheduler | Run adapter | Service được gọi đúng một lần |
| Redis TTL | Key có TTL test 1–3 giây | Poll Redis | Key biến mất theo thời gian thực |
| HTTP delay | WireMock delay 1 giây, client timeout 250 ms | HTTP call | ResourceAccessException hoặc lỗi timeout đã map |
| Kafka/Rabbit event | Event chứa `linkId` riêng | Publish | Consumer commit side effect theo ID |
| MinIO URL | Presigned URL có hạn thật ngắn | GET trước/sau thời hạn | Kết quả theo storage verifier |
| CI isolation | Hai tests có clock/IDs riêng | Chạy song song | Không đọc clock/state của nhau |

### Câu hỏi tự kiểm tra

1. `Clock.fixed` khác `VirtualTimeScheduler` ở khả năng kích hoạt task như thế nào?
2. Vì sao `Clock.advance` không làm `@Scheduled` chạy?
3. Vì sao `now()` trong PostgreSQL không tăng trong cùng một transaction dài?
4. Thay `Clock` trong Spring có ảnh hưởng tới Redis TTL không?
5. Tại sao WireMock `withFixedDelay` không nhanh hơn khi tăng fake Clock?
6. Khi StepVerifier tua hai giờ, WebClient có tự nhận HTTP response không?
7. Khác nhau giữa kiểm tra app `expiresAt` và kiểm tra Kafka retention là gì?
8. Khi dùng `JWT exp` do issuer fake Clock tạo ra, verifier thật có thể gặp vấn đề gì?
9. Làm sao test SQL expired links mà không phải đợi 15 phút?
10. Vì sao thời gian chờ Awaitility vẫn nên có deadline thật khi worker dùng Kafka/PostgreSQL?
11. Nếu test có `@Transactional`, vì sao worker không nhìn thấy fixture chưa commit?
12. Vì sao không so sánh `Instant.now(clock)` với `System.nanoTime()` trực tiếp?
13. Unit test 1 nanosecond quanh expiry có phù hợp với một column PostgreSQL độ chính xác microsecond không?
14. Clock singleton mutable trong Spring TestContext cache có nguy cơ gì khi chạy song song?
15. Làm sao tách lỗi timeout thật của network khỏi lỗi logic expiry sử dụng fake time?

## 25. Quy trình chẩn đoán một bài test thời gian bị flaky

Khi test fail, hãy trả lời theo thứ tự:

1. **Quyết định nào sai?** Business expiry, cron trigger, retry backoff, network timeout, DB query, broker TTL hay test harness timeout?
2. **Thành phần nào sở hữu clock?** Spring bean, Reactor scheduler, database, Redis, RabbitMQ, Kafka, HTTP client hay test framework?
3. **Clock được tiêm đúng chỗ chưa?** Xem constructor/qualifier, direct `Instant.now()` và scheduler bị hardcode.
4. **Có nhiều clock chênh nhau không?** Log app fake instant và DB/server instant riêng.
5. **Có dependency thật vẫn đang chạy không?** Xem thread, pending Future, retry queue, broker lag và transaction trạng thái.
6. **Vấn đề precision/timezone có làm thay kết quả không?** Kiểm tra UTC, DB timestamp type và DST.
7. **Fixture đã commit chưa?** Query từ worker/server transaction độc lập.
8. **Test có dùng sleep và ngưỡng sát nhau không?** Đổi sang điều kiện quan sát được với deadline phù hợp.
9. **State test trước có rò không?** Mutable Clock, scheduler hooks, Spring context, Redis keys, Kafka offsets, topic và object prefixes.
10. **Mục tiêu nên test ảo hay thật?** Tách phép thử thành policy test và boundary integration test nếu đang kiểm chứng hai nguồn thời gian.

### Bảng triệu chứng

| Triệu chứng | Khả năng thường gặp | Kiểm tra đầu tiên |
| --- | --- | --- |
| Fake Clock tăng mà SQL không đổi | Query dùng DB `now()` | SQL thực tế và bind params |
| `@Scheduled` không chạy sau advance | Scheduler dùng clock/timer riêng | TaskScheduler và trigger |
| Reactor test vẫn treo | Scheduler tạo trước virtual setup; I/O thật chưa xong | Operator setup và HTTP clients |
| Redis key vẫn còn | Redis server TTL thật | TTL query/Redis time |
| Rabbit DLQ chưa có message | TTL/dead-letter chạy theo broker | Queue policy, ack, exchange binding |
| Kafka record vẫn tồn tại | Retention/segment policy của broker | Topic config và segment cleanup |
| JWT fail bất ngờ | Issuer/verifier lệch đồng hồ hoặc token exp/nbf | Clock và allowed skew ở verifier |
| S3 URL không hoạt động ở mốc fake | Storage verifier dùng clock khác | Actual signing time, service clock |
| Timeout test xanh nhưng DB có row về sau | Future timeout không cancel worker/DB transaction | Worker logs và side effects sau deadline |
| Pass local nhưng fail trong suite | Shared MutableClock/context/scheduler hoặc fixture | Context lifecycle và parallelism |
| Lỗi sát 1 ns trong DB test | Precision conversion của JDBC/PostgreSQL | Column type, round/truncate |
| Cần chờ nhiều phút | Dùng real time để test pure business policy | Tách Clock policy test, trigger chủ động |

## 26. Checklist review trước khi đưa vào CI

- [ ] Mỗi quyết định liên quan đến thời gian đã ghi rõ **nguồn clock/timer sở hữu**.
- [ ] Đã phân biệt wall-clock, elapsed/monotonic time và virtual scheduler.
- [ ] Business service dùng `Clock` được inject, không gọi trực tiếp `Instant.now()` rải rác.
- [ ] Timezone/UTC được quy định rõ; các ca DST và boundary được xét khi phù hợp.
- [ ] Unit/component test có Clock.fixed hoặc MutableClock cho expiry/eligibility.
- [ ] Spring TestContext không chia sẻ Clock mutable giữa các tests song song ngoài ý muốn.
- [ ] Fake Clock không được giả định sẽ kích hoạt Spring `@Scheduled`.
- [ ] Reactor virtual scheduler chỉ dùng cho những timer/operators thực sự được ảo hóa.
- [ ] PostgreSQL `now()`/`CURRENT_TIMESTAMP` được hiểu theo transaction time.
- [ ] Test DB có fixture committed và oracle sau commit bằng transaction độc lập.
- [ ] Nếu dùng query `:asOf`, nó được lấy từ đúng Clock của domain service.
- [ ] Redis TTL, Kafka retention, RabbitMQ TTL và object storage expiry được kiểm chứng theo clock thực của service đó.
- [ ] HTTP/Toxiproxy/WireMock timeout được kiểm tra ở network boundary thật.
- [ ] Cancellation/time limiter không bị nhầm với việc hủy I/O hoặc rollback DB.
- [ ] Awaitility/Future/JUnit timeout có deadline hữu hạn dựa vào trạng thái quan sát được.
- [ ] Không dùng `Thread.sleep` lâu hoặc assertion thời gian sát ngưỡng để “chờ” ngoại vi.
- [ ] Fixture có ID riêng, topic/group/queue/cache key/object prefix riêng theo test/run.
- [ ] Container, context, executor, scheduler và background task có vòng đời phù hợp.
- [ ] CI logs có cả business clock và real clock (không rò secret/token).
- [ ] Test policy thời gian ảo và test external dependency thời gian thật được đặt tên/scope rõ ràng.

## 27. Tổng kết

**Thời gian ảo chỉ kiểm soát thành phần thực sự đọc đồng hồ hoặc scheduler mà ta đã thay thế.** `Clock.fixed` và `MutableClock` giúp test các mốc hết hạn, quy tắc thời gian, ngày theo timezone và ranh giới nghiệp vụ chính xác mà không phải chờ. Reactor `VirtualTimeScheduler` có thể tiến nhanh các timer của reactive pipeline được nối đúng scheduler. Nhưng HTTP sockets, PostgreSQL `now()`, Redis TTL, Kafka retention, RabbitMQ TTL, object storage và các service xác thực bên ngoài vẫn có đồng hồ, scheduler và lifecycle riêng.

Với integration test giữa API, service, database và messaging, hãy xác định owner của từng nguồn thời gian, tách policy test khỏi boundary test, truyền `asOf` rõ ràng khi nghiệp vụ cho phép, và dùng deadline thời gian thật để chờ external side effect hoàn tất. Kết hợp JUnit, Spring TestContext, Testcontainers, fixture độc lập và oracle sau commit giúp kiểm thử vừa nhanh và xác định ở phần logic, vừa trung thực với dependency ngoài trong CI.
