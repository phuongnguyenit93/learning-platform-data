# Tiêm Clock để kiểm tra hết hạn và điều kiện theo thời gian

> **Chương:** Thời gian và tính xác định  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Định hướng:** Học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

Một integration test tạo token có hiệu lực trong 15 phút rồi kiểm tra endpoint xác thực. Test chạy nhanh trên laptop nhưng đôi lúc thất bại ở CI vì máy chạy chậm. Một tác vụ xóa dữ liệu cũ chạy lúc nửa đêm, nhưng test phải chờ đồng hồ thật qua ngày mới. Một lease hết hạn sau 30 giây, song hai worker nhận thời gian từ hai máy có clock lệch nhau. Những lỗi này thường xuất hiện khi code gọi trực tiếp `Instant.now()`, `LocalDate.now()` hoặc `System.currentTimeMillis()` ở nhiều lớp mà không có một nguồn thời gian có thể điều khiển.

**Tiêm `Clock`** là cách đưa nguồn thời gian vào application như một dependency có thể thay thế. Production dùng clock hệ thống; test dùng clock cố định hoặc clock có thể điều chỉnh để kiểm tra chính xác các điều kiện **trước hạn, đúng thời điểm hết hạn và sau hạn** mà không phải chờ thật. Khi kết hợp PostgreSQL/Testcontainers, Spring TestContext, JUnit và HTTP client, ta có thể xác minh thời gian được dùng nhất quán giữa service, truy vấn database, scheduler và các phụ thuộc ngoài.

Tuy nhiên, `Clock.fixed` không làm cho mọi hệ thống thời gian trở nên xác định. Nó điều khiển những đoạn code **thực sự đọc Clock được inject**. Nó không tự thay đồng hồ của PostgreSQL, container, reverse proxy, JWT provider, scheduler thread hay hệ thống ngoài. Bài này sẽ phân biệt rõ các ranh giới đó.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `Instant`, `Duration`, `LocalDate`, `LocalDateTime`, `ZonedDateTime`, `ZoneId` và `Clock`.
2. Giải thích khi nào dùng wall-clock time để lưu mốc sự kiện/hết hạn và khi nào dùng monotonic time để đo thời lượng/timeout.
3. Tiêm `java.time.Clock` qua constructor vào service, policy và component cần quyết định theo thời gian.
4. Dùng `Clock.fixed` để kiểm tra điều kiện trước hạn, đúng hạn, sau hạn và ranh giới ngày/tháng.
5. Tạo `MutableClock` test-only an toàn để tiến/lùi thời gian có chủ đích mà không gọi `Thread.sleep`.
6. Cấu hình bean Clock trong Spring và thay bằng test clock trong Spring TestContext.
7. Kiểm tra TTL, token expiry, reservation, lease, retry-after và business time window với PostgreSQL thật.
8. Xử lý `timestamptz`/UTC, transaction timestamps, precision và khác biệt giữa clock ứng dụng với clock database.
9. Phân biệt tiêm Clock cho business logic với điều khiển trigger của `@Scheduled`, cron, time zone và DST.
10. Thiết kế integration tests có fixture thời gian tất định, cô lập giữa tests và không phụ thuộc tốc độ máy CI.
11. Nhận diện clock skew, distributed lease races, thời gian trong message và giới hạn khi test hệ thống ngoài.
12. Xây dựng ma trận kiểm thử và báo cáo rõ điều gì đã được clock test kiểm chứng, điều gì vẫn phụ thuộc đồng hồ thật.

## 1. Vấn đề: thời gian ẩn làm integration test khó lặp lại

Ví dụ một dịch vụ lưu API key:

```java
public ApiKey create(String owner) {
    Instant now = Instant.now();
    return repository.save(new ApiKey(
        UUID.randomUUID(), owner, now, now.plus(Duration.ofMinutes(15))));
}

public boolean isValid(ApiKey key) {
    return Instant.now().isBefore(key.expiresAt());
}
```

Đoạn code nhìn đơn giản nhưng thời gian được đọc **ở hai nơi khác nhau**. Test không thể chọn thời điểm chính xác; nếu assert gần ranh giới 15 phút, tốc độ chạy, scheduler, CPU load và độ phân giải timestamp có thể làm kết quả thay đổi. Nếu test muốn kiểm tra token hết hạn, nó phải chờ 15 phút hoặc thay đổi system clock — điều có thể ảnh hưởng toàn bộ process và các tests chạy song song.

Một biến thể còn nguy hiểm hơn:

```java
if (System.currentTimeMillis() > expiresAtMillis) {
    repository.delete(tokenId);
}
```

Logic thời gian bị gắn chặt với static system API. Không thể inject test time; code có thể trộn milliseconds, seconds và timestamps; phép so sánh `>` còn tạo ra một chính sách ranh giới không rõ ở đúng thời điểm expiry.

### Những câu hỏi cần trả lời

- Token có còn hợp lệ khi `now == expiresAt` không?
- Reservation có thể được xác nhận đúng tại `holdUntil` không?
- Nếu test bắt đầu ở `23:59:59 UTC` và chạy qua nửa đêm, ngày nghiệp vụ lấy từ thời điểm nào?
- PostgreSQL dùng `CURRENT_TIMESTAMP` trong khi service dùng `Clock.fixed` — hai bên có đồng ý với nhau không?
- Một worker claim lease ở máy A, worker B kiểm tra lease ở máy B có thể kết luận khác nhau do clock skew không?

Tiêm Clock làm cho các câu hỏi đó trở thành input tường minh và có thể kiểm thử.

## 2. Mô hình thời gian trong Java: chọn kiểu đúng trước khi tiêm

| Kiểu | Ý nghĩa | Dùng phù hợp |
|---|---|---|
| `Instant` | Một thời điểm trên timeline UTC | Created-at, expiry instant, event timestamp |
| `Duration` | Khoảng thời gian giữa hai mốc | TTL 15 phút, deadline budget, elapsed duration |
| `LocalDate` | Ngày lịch không có giờ/time zone | Ngày hóa đơn, business date khi zone đã được xác định |
| `LocalTime` | Giờ trên mặt đồng hồ không kèm ngày/zone | Giờ mở cửa 09:00 |
| `LocalDateTime` | Ngày + giờ không gắn offset/zone | Giá trị lịch địa phương trước khi resolve zone |
| `OffsetDateTime` | Ngày giờ kèm UTC offset | Timestamp trao đổi qua API có offset |
| `ZonedDateTime` | Ngày giờ với ZoneId và quy tắc DST | Lịch nghiệp vụ theo `Asia/Ho_Chi_Minh`, `Europe/Paris` |
| `ZoneId` | Bộ quy tắc time zone | Chuyển Instant thành ngày nghiệp vụ |
| `Clock` | Nguồn cung cấp instant và zone | Dependency để lấy “now” có thể thay trong test |

### Lưu thời điểm, không lưu “giờ địa phương” khi cần một instant

Với token expiry hoặc event creation, lưu `Instant`. Một giá trị như `2026-12-12T10:00:00` không có offset/zone chưa đủ để xác định nó xảy ra ở đâu trên timeline. Nếu đó là lịch nghiệp vụ “10 giờ sáng ở Paris”, cần `LocalDateTime + ZoneId` và quy tắc resolve DST; nếu đó là một thời điểm đã xảy ra, dùng `Instant` hoặc `OffsetDateTime`.

### `Clock` không phải một loại thời gian mới

`Clock` là abstraction để lấy instant hiện tại và zone:

```java
Clock clock = Clock.systemUTC();
Instant now = clock.instant();
ZoneId zone = clock.getZone();
LocalDate businessDate =
    LocalDate.now(clock.withZone(ZoneId.of("Asia/Ho_Chi_Minh")));
```

Một Clock thường là **nguồn wall-clock**. Nó có thể nhảy do NTP/administrator, có độ phân giải giới hạn và không phải công cụ đo elapsed time chính xác cho timeout.

## 3. Wall-clock và monotonic time: hai mục đích khác nhau

Đây là phân biệt quan trọng nhất khi thiết kế thời gian:

| Mục đích | Nguồn thích hợp | Vì sao |
|---|---|---|
| Ghi `createdAt`, `expiresAt`, `occurredAt` | `Instant` lấy từ Clock | Cần một mốc thời gian có thể lưu/trao đổi |
| Xác định token hết hạn theo instant | Clock + Instant | So sánh với mốc đã lưu |
| Tính business date theo zone | Clock + ZoneId | Quy tắc ngày phụ thuộc vùng địa lý |
| Đo một call chạy bao lâu | `System.nanoTime()` hoặc monotonic timer | Không bị ảnh hưởng bởi clock wall-time nhảy |
| Timeout trong một process | Monotonic deadline | Đo elapsed time ổn định |
| Distributed lease tồn tại qua restart | Instant/DB-authoritative timestamp + fencing | Trạng thái phải bền vững và có quy tắc giữa nodes |

### Không dùng Clock để đo thời gian chạy

```java
// Không nên dùng wall-clock để đo elapsed duration.
Instant started = clock.instant();
doWork();
Duration elapsed = Duration.between(started, clock.instant());
```

Nếu system clock bị điều chỉnh lùi trong khi `doWork` chạy, elapsed có thể âm; nếu nhảy tiến, thời gian có thể lớn bất thường. Với đo duration trong cùng process:

```java
long started = System.nanoTime();
doWork();
long elapsedNanos = System.nanoTime() - started;
Duration elapsed = Duration.ofNanos(elapsedNanos);
```

`System.nanoTime()` không biểu diễn ngày/giờ và không được lưu như timestamp cho process khác. Dùng nó để đo khoảng thời gian; dùng `Instant` để biểu diễn thời điểm.

### Clock injection không điều khiển kernel clock

`Clock.fixed` không đổi:

- `System.currentTimeMillis()` hoặc `Instant.now()` gọi trực tiếp không qua Clock.
- `System.nanoTime()` và timeout nội bộ của JVM.
- Clock của PostgreSQL, Docker container, Kafka broker hoặc HTTP provider.
- Scheduler trigger do framework/OS điều phối, trừ khi scheduler được cấu hình một clock abstraction riêng.

Khi test nhiều hệ thống, cần xác định **mỗi thành phần dùng nguồn thời gian nào** và chọn một authority cho quyết định quan trọng.

## 4. Tiêm Clock vào service bằng constructor

Sửa service ví dụ:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Optional;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

public record ApiKey(
    UUID id, String ownerId, Instant createdAt, Instant expiresAt) {}

public interface ApiKeyRepository {
    ApiKey save(ApiKey key);
    Optional<ApiKey> findValid(UUID id, Instant now);
}

@Service
public class ApiKeyService {
    private final ApiKeyRepository repository;
    private final Clock clock;
    private final Duration ttl;

    public ApiKeyService(
            ApiKeyRepository repository,
            Clock clock,
            @Value("${security.api-key.ttl:PT15M}") Duration ttl) {
        this.repository = repository;
        this.clock = clock;
        this.ttl = ttl;
    }

    public ApiKey create(String owner) {
        Instant createdAt = clock.instant();
        ApiKey key = new ApiKey(
            UUID.randomUUID(),
            owner,
            createdAt,
            createdAt.plus(ttl));
        return repository.save(key);
    }

    public boolean isValid(ApiKey key) {
        Instant now = clock.instant();
        return now.isBefore(key.expiresAt());
    }

    public boolean isValid(UUID id) {
        Instant now = clock.instant();
        return repository.findValid(id, now).isPresent();
    }
}
```

**Chính sách trong ví dụ:** key hợp lệ khi `now < expiresAt`; tại đúng thời điểm expiry, key đã hết hạn. Việc dùng `isBefore` làm quy tắc ranh giới rõ ràng. Nếu nghiệp vụ muốn grace period hoặc expiry inclusive, hãy biểu diễn rõ trong policy và test đúng boundary.

### Vì sao constructor injection?

- Dependency thời gian nhìn thấy ngay trong contract của class.
- Test có thể đưa `Clock.fixed` hoặc mutable clock vào.
- Không phải sửa global static clock hoặc dùng static mock.
- Không phụ thuộc vào Spring để test domain service đơn giản.
- Tránh service tự gọi `Instant.now()` ở các method khác.

### Đừng tạo Clock mới bên trong method

```java
public boolean expired(ApiKey key) {
    Clock clock = Clock.systemUTC(); // vẫn hard-code system clock
    return !clock.instant().isBefore(key.expiresAt());
}
```

Đây chỉ chuyển lời gọi static sang một object được tạo tại chỗ; test vẫn không điều khiển được nguồn thời gian. Clock phải được **tiêm từ bên ngoài**.

## 5. Production Clock trong Spring

Khai báo một bean duy nhất cho wall-clock của ứng dụng:

```java
import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class TimeConfiguration {
    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

`ApiKeyService` đã được đánh dấu `@Service` trong ví dụ trước; Spring inject `ApiKeyRepository`, `Clock` cùng TTL từ configuration. Đây là cùng một service được dùng trong unit test và integration test; không tạo một lớp application service khác với logic thời gian riêng.

### Vì sao ưu tiên `Clock.systemUTC()`?

`Instant` vốn biểu diễn timeline UTC; dùng `Clock.systemUTC()` tránh vô tình phụ thuộc default zone của JVM khi code gọi `LocalDate.now(clock)`. Khi nghiệp vụ cần business date theo vùng, tạo `clock.withZone(zone)` hoặc dùng `LocalDate.now(clock.withZone(zone))` một cách tường minh. Không đổi timezone của toàn JVM chỉ để xử lý một business rule.

### Một nguồn hay nhiều Clock?

Thông thường một bean `Clock` system UTC là đủ. Nếu một module cần business zone, truyền `ZoneId` riêng hoặc tạo qualifier bean có tên rõ (ví dụ `businessClock`) để không inject nhầm. Tránh có nhiều `Clock` beans không qualifier vì Spring có thể báo ambiguous dependency hoặc chọn `@Primary` ngoài ý muốn.

## 6. Test boundary bằng `Clock.fixed`

`Clock.fixed` trả cùng một instant mỗi lần đọc. Đây là lựa chọn tốt nhất cho các test không cần tiến thời gian:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class ApiKeyServiceTest {
    @Test
    void keyIsValidImmediatelyBeforeExpiry() {
        Instant expiresAt =
            Instant.parse("2026-12-12T10:15:00Z");
        Clock clock = Clock.fixed(
            expiresAt.minusNanos(1), ZoneOffset.UTC);
        ApiKey key = new ApiKey(
            UUID.randomUUID(), "owner",
            expiresAt.minusSeconds(900), expiresAt);
        ApiKeyService service =
            new ApiKeyService(repositoryStub(), clock,
                Duration.ofMinutes(15));

        assertThat(service.isValid(key)).isTrue();
    }

    @Test
    void keyIsExpiredAtExactExpiryInstant() {
        Instant expiresAt =
            Instant.parse("2026-12-12T10:15:00Z");
        Clock clock = Clock.fixed(expiresAt, ZoneOffset.UTC);
        ApiKey key = new ApiKey(
            UUID.randomUUID(), "owner",
            expiresAt.minusSeconds(900), expiresAt);
        ApiKeyService service =
            new ApiKeyService(repositoryStub(), clock,
                Duration.ofMinutes(15));

        assertThat(service.isValid(key)).isFalse();
    }
}
```

Đây là **unit-test minh họa**; `ApiKey`, `ApiKeyRepository` và `repositoryStub()` là domain fixture giả định. Với integration test, thay stub bằng repository + PostgreSQL Testcontainers để kiểm tra mapping, query và transaction.

### Ba mốc tối thiểu cho mọi expiry rule

1. `expiresAt - 1 nanosecond`: còn hiệu lực.
2. `expiresAt`: đúng chính sách ranh giới (ví dụ đã hết hạn).
3. `expiresAt + 1 nanosecond`: đã hết hạn.

Nếu database chỉ lưu timestamp tới microsecond hoặc millisecond, test phải chọn độ chính xác phù hợp với schema/driver; không khẳng định nanosecond round-trip khi cột và database không lưu độ phân giải đó.

## 7. MutableClock: tiến thời gian có chủ đích trong test

`Clock.fixed` không thay đổi được instant. Khi cần test một vòng đời nhiều bước (tạo token → còn hạn → tiến 15 phút → hết hạn), ta có thể tạo `MutableClock` chỉ dành cho test. Không sửa đồng hồ hệ điều hành, không ảnh hưởng process khác.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.ZoneId;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class MutableClock extends Clock {
    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    public MutableClock(Instant initial, ZoneId zone) {
        this(new AtomicReference<>(Objects.requireNonNull(initial)),
             zone);
    }

    private MutableClock(
            AtomicReference<Instant> current, ZoneId zone) {
        this.current = current;
        this.zone = Objects.requireNonNull(zone);
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        if (zone.equals(newZone)) return this;
        // Chia sẻ cùng instant; chỉ thay cách biểu diễn theo zone.
        return new MutableClock(current, newZone);
    }

    @Override
    public Instant instant() {
        return current.get();
    }

    public void set(Instant instant) {
        current.set(Objects.requireNonNull(instant));
    }

    public Instant advance(Duration amount) {
        if (amount.isNegative()) {
            throw new IllegalArgumentException(
                "Use set() explicitly when moving backwards");
        }
        return current.updateAndGet(value -> value.plus(amount));
    }
}
```

`AtomicReference` giúp đọc/ghi instant an toàn khi nhiều threads trong test cùng sử dụng. `withZone` chia sẻ cùng instant vì zone là cách biểu diễn, không phải một đồng hồ độc lập. `advance` chỉ cho tiến thời gian; nếu scenario cần mô phỏng clock bị lùi, gọi `set` rõ ràng và nêu lý do. Đây là **test utility**, không dùng làm production time source.

### Test một vòng đời không cần sleep

```java
import java.util.UUID;
import static org.assertj.core.api.Assertions.assertThat;

@Test
void apiKeyExpiresWhenClockAdvances() {
    Instant start = Instant.parse("2026-12-12T10:00:00Z");
    MutableClock clock =
        new MutableClock(start, ZoneOffset.UTC);
    ApiKeyService service = new ApiKeyService(
        repositoryStub(), clock, Duration.ofMinutes(15));

    ApiKey key = service.create("owner");
    assertThat(key.createdAt()).isEqualTo(start);
    assertThat(service.isValid(key)).isTrue();

    clock.advance(Duration.ofMinutes(14).plusSeconds(59));
    assertThat(service.isValid(key)).isTrue();

    clock.advance(Duration.ofSeconds(1));
    assertThat(clock.instant()).isEqualTo(
        start.plus(Duration.ofMinutes(15)));
    assertThat(service.isValid(key)).isFalse();
}
```

Test chuyển instant chính xác từ 10:00:00 tới 10:15:00; không phải đợi 15 phút thực. Nếu service đọc Clock nhiều lần trong cùng một operation, hãy cân nhắc lấy `now` **một lần ở đầu operation** rồi truyền tiếp để không có các kết quả khác nhau khi clock thay đổi giữa các bước.

### Không dùng MutableClock chung cho tests song song

Nếu hai tests cùng inject một singleton mutable clock, test A tiến 1 ngày trong khi test B đang kiểm tra expiry 15 phút. Kết quả có thể sai dù từng test chạy riêng đều đúng. Cách cô lập:

- Tạo clock mới cho mỗi test instance/test context.
- Dùng `@Execution(SAME_THREAD)` hoặc tắt parallel execution cho suite có mutable singleton.
- Reset clock trong `@BeforeEach`/`@AfterEach` bằng instant đã biết.
- Không chia sẻ một test application context với các tests thay clock đồng thời.

`AtomicReference` bảo vệ thao tác đọc/ghi, **không** bảo vệ ý nghĩa nghiệp vụ của hai tests cùng thay thời gian.

## 8. Test nhiều business rule tại các ranh giới thời gian

Một token chỉ là ví dụ. Cùng một Clock có thể điều khiển các quyết định:

| Business rule | Mốc quyết định | Ranh giới nên test |
|---|---|---|
| API key/JWT expiry | `expiresAt` | Trước 1 ns, đúng hạn, sau hạn |
| Reservation/seat hold | `holdUntil` | Confirm đúng lúc hold hết hạn |
| Coupon validity | `validFrom`/`validUntil` | Trước/sau cửa sổ, inclusivity |
| Idempotency key retention | `expiresAt` | Request duplicate ngay trước và sau purge |
| Password reset token | `expiresAt` + used state | Expiry và reuse race |
| Lease | `leaseUntil` | Worker cũ và worker mới cùng claim |
| Retry scheduling | `nextAttemptAt` | Chưa đến hạn/đúng hạn/đã đến hạn |
| Billing date | LocalDate + ZoneId | Qua nửa đêm và DST |
| Data retention | `createdAt` + retention | Cutoff inclusive/exclusive |
| Trial/subscription | `startsAt`/`endsAt` | Activation, renewal, grace period |

### Ví dụ policy coupon

```java
public record CouponWindow(Instant validFrom, Instant validUntil) {
    public boolean accepts(Instant now) {
        return !now.isBefore(validFrom)
            && now.isBefore(validUntil);
    }
}
```

Policy này là **[validFrom, validUntil)**: bắt đầu inclusive, kết thúc exclusive. Tại đúng `validFrom`, coupon hợp lệ; tại đúng `validUntil`, coupon hết hạn. Hãy ghi quy tắc này trong API/domain contract để UI, DB query và background cleanup cùng hiểu một cách.

### Một nguồn now cho một quyết định

Không viết:

```java
if (clock.instant().isBefore(coupon.validUntil())) {
    auditRepository.save(clock.instant());
}
```

Nếu clock có thể thay đổi giữa hai lần đọc, timestamp audit có thể sau thời điểm coupon đã bị coi hết hạn hoặc khác instant dùng cho quyết định. Thay bằng:

```java
Instant now = clock.instant();
if (coupon.accepts(now)) {
    auditRepository.save(now);
}
```

Một operation nên lấy **một snapshot thời gian** cho các quyết định cần nhất quán. Nếu nó qua nhiều service/processes hoặc kéo dài, truyền mốc/expiry rõ ràng và kiểm tra lại theo policy tại commit boundary.

## 9. Time zone và business date: Clock phải đi cùng ZoneId

`Instant` không có khái niệm ngày địa phương. Cùng một instant có thể là ngày khác nhau tùy zone:

```java
Instant instant = Instant.parse("2026-12-31T17:30:00Z");
LocalDate utcDate = instant.atZone(ZoneOffset.UTC).toLocalDate();
LocalDate vnDate = instant.atZone(
    ZoneId.of("Asia/Ho_Chi_Minh")).toLocalDate();
```

Một báo cáo “doanh thu ngày 31/12” phải nêu rõ **ngày ở zone nào**. Không dùng default JVM zone để xác định kỳ kế toán vì môi trường dev/CI/container có thể khác.

### Service tính business date bằng Clock + ZoneId

```java
public final class BusinessDateService {
    private final Clock clock;
    private final ZoneId businessZone;

    public BusinessDateService(
            Clock clock, ZoneId businessZone) {
        this.clock = clock;
        this.businessZone = businessZone;
    }

    public LocalDate today() {
        return LocalDate.now(clock.withZone(businessZone));
    }
}
```

Test có thể cố định một instant sát nửa đêm UTC:

```java
Instant atUtcBoundary =
    Instant.parse("2026-12-31T17:00:00Z");
Clock clock = Clock.fixed(atUtcBoundary, ZoneOffset.UTC);
BusinessDateService service = new BusinessDateService(
    clock, ZoneId.of("Asia/Ho_Chi_Minh"));

assertThat(service.today())
    .isEqualTo(LocalDate.of(2027, 1, 1));
```

Kết quả là ngày 1/1 theo giờ Việt Nam dù instant vẫn là 31/12 UTC. Test này không cần thay timezone máy CI.

### DST: giờ địa phương có thể bị thiếu hoặc lặp

Ở một số time zones, đồng hồ mùa hè có:

- **Gap:** một số giờ địa phương không tồn tại khi chuyển tiến.
- **Overlap:** một số giờ địa phương xảy ra hai lần khi chuyển lùi.

`LocalDateTime.of(2026, 3, 29, 02, 30)` không tự mang đủ thông tin để phân biệt một instant nếu zone có gap tại giờ đó. Khi xây lịch định kỳ theo zone, cần policy cho gap/overlap (skip, shift forward, chọn offset sớm/muộn). `ZonedDateTime`/`ZoneRules` có API để xem valid offsets và transition; test nên dùng một zone có DST để kiểm tra quy tắc, không chỉ `UTC` hoặc `Asia/Ho_Chi_Minh`.

### Clock zone không thay thế business zone

`Clock.getZone()` có thể là UTC trong production. Nếu một service tính business date cho khách hàng ở nhiều quốc gia, truyền `ZoneId` theo tenant/config và kiểm tra nó được validate; không tạo Clock system default theo từng request hoặc thay đổi default JVM zone.

## 10. Spring TestContext: thay bean Clock trong test

Một cách phổ biến là production có `Clock.systemUTC`, test import `@TestConfiguration` cung cấp `MutableClock` với `@Primary`:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
class FixedTimeTestConfiguration {
    @Bean
    @Primary
    MutableClock testClock() {
        return new MutableClock(
            Instant.parse("2026-12-12T10:00:00Z"),
            ZoneOffset.UTC);
    }
}
```

Integration test:

```java
@SpringBootTest
@Import(FixedTimeTestConfiguration.class)
class ApiKeyApplicationIT {
    @Autowired ApiKeyService service;
    @Autowired MutableClock testClock;

    @BeforeEach
    void resetTime() {
        testClock.set(
            Instant.parse("2026-12-12T10:00:00Z"));
    }

    @Test
    void expiresWithoutWaiting() {
        ApiKey key = service.create("tenant-a");
        assertThat(service.isValid(key.id())).isTrue();

        testClock.advance(Duration.ofMinutes(15));
        assertThat(service.isValid(key.id())).isFalse();
    }
}
```

**Điều kiện:** Đây là khung Spring Boot Test; cần `@Import`, JUnit `@BeforeEach`, beans service/repository và test schema phù hợp. Nếu production config có nhiều `Clock` beans hoặc `@Primary` khác, cần dùng qualifier/bean override rõ thay vì hy vọng Spring chọn đúng. Một số Spring Boot versions hỗ trợ bean overriding/`@TestBean`/`@MockitoBean` với semantics khác; ví dụ này tránh phụ thuộc API override riêng bằng test configuration.

### Context cache và MutableClock

Spring TestContext cache application contexts giữa các test classes khi cấu hình tương đương. Nếu clock là singleton và một test đã tiến nó tới 2030, test tiếp theo có thể thừa hưởng instant đó. Hãy:

- Reset clock ở `@BeforeEach` cho **mọi test method** dùng context.
- Không chạy song song các methods cùng mutable singleton clock, hoặc tạo context/test fixture riêng.
- Tránh `@DirtiesContext` sau mỗi method nếu reset state đơn giản đủ; nó làm chậm suite.
- Khi cần một fixed instant không thay đổi, ưu tiên `Clock.fixed` để giảm shared mutable state.

### Không dùng `@MockBean` để giả Clock nếu cần kiểm tra thời gian thật

Mock `Clock.instant()` có thể hữu ích cho unit test tương tác, nhưng một fake clock cụ thể dễ đọc/điều chỉnh và không cần stub từng lần gọi. Integration test nên dùng `Clock.fixed`/`MutableClock`, trừ khi test mục tiêu là verify service chỉ đọc clock đúng một lần.

## 11. PostgreSQL và thời gian: ai là authority?

Khi một service dùng `Clock.fixed` nhưng repository lại dùng `CURRENT_TIMESTAMP` trong SQL, test không còn được điều khiển bởi clock của service. Điều đó có thể đúng nếu **database được chọn làm authority** cho thời gian, nhưng phải có chủ đích.

Có hai thiết kế phổ biến:

| Thiết kế | Nguồn quyết định expiry | Ưu điểm | Giới hạn |
|---|---|---|---|
| **Application-authoritative** | Service đọc Clock, truyền `now` vào SQL | Dễ kiểm tra bằng fixed/mutable clock; business logic có một snapshot | Nhiều app nodes cần đồng bộ clock; DB không tự quyết định |
| **Database-authoritative** | SQL dùng `CURRENT_TIMESTAMP`/`clock_timestamp()` | Một nguồn chung cho các writers cùng DB | Clock injection trong app không điều khiển DB; cần test riêng |

### PostgreSQL `timestamptz`

Với thời điểm expiry:

```sql
CREATE TABLE api_keys (
    id UUID PRIMARY KEY,
    owner_id TEXT NOT NULL,
    created_at TIMESTAMPTZ(6) NOT NULL,
    expires_at TIMESTAMPTZ(6) NOT NULL,
    revoked_at TIMESTAMPTZ(6)
);

CREATE INDEX idx_api_keys_expiry
    ON api_keys(expires_at);
```

`TIMESTAMPTZ` lưu một instant; PostgreSQL chuẩn hóa giá trị thời gian theo timeline và hiển thị theo session timezone. Nó **không lưu ZoneId gốc** như `Asia/Ho_Chi_Minh`. Nếu cần biết zone mà người dùng đã chọn cho lịch, lưu riêng ZoneId.

Precision `(6)` biểu diễn microsecond. Java `Instant` có nanosecond precision; khi ghi/đọc qua driver/database có thể bị làm tròn hoặc cắt theo precision column/driver. Hãy chọn test values ở microsecond boundary hoặc so sánh theo precision thực của schema, không assert round-trip mọi nanoseconds.

### Truyền mốc `now` vào repository

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.sql.PreparedStatement;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;

@org.springframework.stereotype.Repository
public final class ApiKeyJdbcRepository implements ApiKeyRepository {
    private final JdbcTemplate jdbc;

    public ApiKeyJdbcRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public ApiKey save(ApiKey key) {
        jdbc.update(connection -> {
            PreparedStatement ps = connection.prepareStatement("""
                INSERT INTO api_keys
                    (id, owner_id, created_at, expires_at)
                VALUES (?, ?, ?, ?)
                """);
            ps.setObject(1, key.id());
            ps.setString(2, key.ownerId());
            ps.setObject(3, key.createdAt().atOffset(ZoneOffset.UTC));
            ps.setObject(4, key.expiresAt().atOffset(ZoneOffset.UTC));
            return ps;
        });
        return key;
    }

    public Optional<ApiKey> findValid(UUID id, Instant now) {
        var rows = jdbc.query("""
            SELECT id, owner_id, created_at, expires_at
              FROM api_keys
             WHERE id = ?
               AND revoked_at IS NULL
               AND expires_at > ?
            """,
            (rs, rowNum) -> new ApiKey(
                rs.getObject("id", UUID.class),
                rs.getString("owner_id"),
                rs.getObject("created_at", OffsetDateTime.class)
                    .toInstant(),
                rs.getObject("expires_at", OffsetDateTime.class)
                    .toInstant()),
            id,
            now.atOffset(ZoneOffset.UTC));
        return rows.stream().findFirst();
    }

    public int deleteExpired(Instant cutoff) {
        return jdbc.update("""
            DELETE FROM api_keys
             WHERE expires_at <= ?
            """, cutoff.atOffset(ZoneOffset.UTC));
    }
}
```

Đây là ví dụ dùng PostgreSQL JDBC driver hỗ trợ `OffsetDateTime` cho `TIMESTAMPTZ`. Project cần import `java.time.OffsetDateTime`. Nếu dùng JPA/Hibernate, mapping `Instant` và precision có thể khác theo provider/version; test phải dùng đúng stack production.

### Quy tắc ranh giới phải khớp giữa service và SQL

Service định nghĩa hợp lệ khi `now < expiresAt`. Query `expires_at > :now` khớp chính sách đó; query cleanup `expires_at <= :cutoff` xóa đúng tại expiry. Nếu repository dùng `>=` trong khi service dùng `isBefore`, API có thể từ chối key nhưng cleanup chưa xóa hoặc ngược lại. Integration test phải kiểm tra cả hai phía trên cùng mốc.

### PostgreSQL `CURRENT_TIMESTAMP` và `clock_timestamp()`

- `CURRENT_TIMESTAMP` trong PostgreSQL trả thời điểm bắt đầu transaction hiện tại; các câu lệnh trong cùng transaction nhìn cùng timestamp.
- `clock_timestamp()` trả wall-clock hiện tại tại thời điểm hàm được gọi, có thể thay đổi giữa các câu lệnh trong cùng transaction.
- `statement_timestamp()` gắn với thời điểm bắt đầu statement.

Nếu nghiệp vụ cần một snapshot ổn định trong transaction, `CURRENT_TIMESTAMP` có thể phù hợp. Nếu cần thời điểm wall-clock tại mỗi lần gọi, `clock_timestamp()` có semantics khác. Đừng thay một hàm bằng hàm khác mà không xem transaction semantics. Khi dùng DB-authoritative time, test PostgreSQL thật và **không tuyên bố Clock.fixed đã điều khiển clock DB**.

## 12. Integration test với PostgreSQL Testcontainers

Mục tiêu: tạo key bằng application Clock cố định, lưu `created_at`/`expires_at` trong PostgreSQL thật, rồi query tại **trước hạn, đúng hạn và sau hạn**. Test không đợi thời gian trôi.

### Test fixture PostgreSQL

```java
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(properties = {
    "spring.batch.job.enabled=false"
})
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@Import(FixedTimeTestConfiguration.class)
class ApiKeyPostgresIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("clock_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired MutableClock testClock;
    @Autowired ApiKeyService service;

    @BeforeEach
    void createSchemaAndResetClock() {
        jdbc.execute("""
            CREATE TABLE IF NOT EXISTS api_keys (
                id UUID PRIMARY KEY,
                owner_id TEXT NOT NULL,
                created_at TIMESTAMPTZ(6) NOT NULL,
                expires_at TIMESTAMPTZ(6) NOT NULL,
                revoked_at TIMESTAMPTZ(6)
            )
            """);
        testClock.set(
            Instant.parse("2026-12-12T10:00:00Z"));
    }

    @Test
    void databaseLookupUsesInjectedClockAtExactExpiry() {
        ApiKey key = service.create("tenant-a");

        assertThat(service.isValid(key.id())).isTrue();
        testClock.advance(Duration.ofMinutes(15));
        assertThat(service.isValid(key.id())).isFalse();

        Integer remaining = jdbc.queryForObject(
            "SELECT count(*) FROM api_keys WHERE id = ?",
            Integer.class, key.id());
        assertThat(remaining).isEqualTo(1);
    }
}
```

**Điều kiện:** Đây là khung test tích hợp, chưa được compile/chạy trong repository. Cần Spring Boot Test, Spring JDBC, PostgreSQL driver, Testcontainers PostgreSQL/JUnit Jupiter, AssertJ, các beans `ApiKeyService`/`ApiKeyJdbcRepository` và `FixedTimeTestConfiguration` từ các mục trước. Service phải truyền `clock.instant()` vào repository query; nếu repository dùng `CURRENT_TIMESTAMP` thì test này không còn điều khiển expiry bằng `MutableClock`. `CREATE TABLE IF NOT EXISTS` chỉ là setup minh họa; dự án thực nên áp dụng migration giống production.

### Vì sao test không dùng `@Transactional`?

Test gọi service qua Spring bean và truy vấn DB bằng `JdbcTemplate`; mục tiêu là thấy rows đã commit qua transaction thật. Nếu thêm `@Transactional` lên test method, test-managed transaction có thể rollback sau test và làm sai cách quan sát các worker/threads khác. Với một test đồng bộ, transaction test có thể vẫn thấy own writes, nhưng nó không chứng minh commit boundary của service. Test ở đây không cần rollback tự động; cleanup theo UUID hoặc database container riêng.

### Cô lập dữ liệu

- Mỗi test tạo key UUID riêng.
- Không truncate bảng chung nếu tests có thể chạy song song.
- Có thể xóa key của test trong `@AfterEach` theo UUID; hoặc dùng container/schema riêng cho class.
- `@DirtiesContext(AFTER_CLASS)` đóng context sau class để tránh giữ connection tới container đã stop; nó không tự xóa rows.
- Nếu tests chạy song song, mỗi test dùng clock instance riêng hoặc đồng bộ việc thay mutable clock.

### Oracle quan trọng

| Thời điểm test clock | Query `expires_at > :now` | Kết quả |
|---|---|---|
| `expiresAt - 1 microsecond` | true | key còn hợp lệ |
| `expiresAt` | false | key hết hạn |
| `expiresAt + 1 microsecond` | false | key hết hạn |

Dùng microsecond trong ví dụ vì schema `TIMESTAMPTZ(6)`. Nếu application policy yêu cầu nanosecond boundary, DB schema/driver phải có precision đủ hoặc policy phải được định nghĩa theo precision lưu trữ thực.

## 13. Kiểm tra cleanup theo thời gian và transaction

Một scheduled cleanup xóa các API keys hết hạn:

```java
@org.springframework.stereotype.Service
public final class ApiKeyCleanupService {
    private final Clock clock;
    private final ApiKeyJdbcRepository repository;

    public ApiKeyCleanupService(
            Clock clock, ApiKeyJdbcRepository repository) {
        this.clock = clock;
        this.repository = repository;
    }

    public int purgeExpired() {
        Instant cutoff = clock.instant();
        return repository.deleteExpired(cutoff);
    }
}
```

Test dùng fixed/mutable clock:

```java
import java.util.UUID;

@Autowired MutableClock testClock;
@Autowired ApiKeyJdbcRepository apiKeyRepository;
@Autowired ApiKeyCleanupService cleanupService;

@Test
void cleanupDeletesOnlyKeysExpiredAtCutoff() {
    Instant base = Instant.parse("2026-12-12T10:00:00Z");
    testClock.set(base);
    ApiKey expiresSoon = new ApiKey(
        UUID.randomUUID(), "a", base, base.plus(Duration.ofMinutes(15)));
    ApiKey expiresLater = new ApiKey(
        UUID.randomUUID(), "b", base, base.plus(Duration.ofMinutes(30)));
    apiKeyRepository.save(expiresSoon);
    apiKeyRepository.save(expiresLater);

    testClock.advance(Duration.ofMinutes(15));
    int deleted = cleanupService.purgeExpired();

    assertThat(deleted).isEqualTo(1);
    assertThat(apiKeyRepository.findValid(
        expiresLater.id(), testClock.instant())).contains(expiresLater);
}
```

Test tạo hai expiry khác nhau và xác minh chỉ key đúng cutoff bị xóa. Các dependencies `apiKeyRepository` và `cleanupService` được inject trong test; schema phải có cùng migration như repository.

### Transaction boundary của cleanup batch

Nếu cleanup xử lý nhiều rows theo batch/chunk, mỗi chunk có thể commit riêng. Test một lỗi ở chunk 2 phải kiểm tra chunk 1 đã commit hay chưa, số rows còn lại và restart behavior. `Clock.fixed` điều khiển cutoff **mỗi lần service lấy now**; để cả job dùng cùng cutoff, chụp instant một lần ở đầu job và truyền vào mọi chunk, thay vì đọc Clock mỗi chunk khiến cutoff trôi trong khi job chạy.

### Tránh race giữa cleanup và request sử dụng token

Một request xác thực có thể kiểm tra token đúng lúc cleanup xóa. Chính sách phải dựa trên query authorization atomically: query chỉ trả key nếu chưa revoked và `expires_at > now`. Cleanup chỉ là tối ưu storage; không nên là cơ chế duy nhất quyết định token có hợp lệ. Test hai concurrent operations với transaction/locking phù hợp nếu race ảnh hưởng business correctness.

## 14. Token/JWT expiry: clock của issuer và verifier

Một JWT có claim `iat` (issued at), `nbf` (not before) và `exp` (expiration). Issuer và resource server có thể chạy ở hai nodes với clocks hơi khác nhau. Nếu verifier dùng system clock trực tiếp, test khó kiểm tra:

- Token chưa tới `nbf` có bị từ chối không?
- Tại đúng `exp`, token đã hết hạn theo policy chưa?
- Clock skew tolerance 30 giây có được áp dụng đúng?
- Issuer tạo token theo Clock test nhưng verifier lại dùng wall-clock thật, có tạo kết quả lệch không?

### Một policy timestamp validator có thể kiểm tra

Về nguyên tắc:

```text
now = injectedClock.instant()
notBefore = token.nbf
expiresAt = token.exp

Accept only if:
  notBefore is absent OR now + allowedSkew >= notBefore
  expiresAt is absent OR now - allowedSkew < expiresAt
```

Đây là biểu diễn khái niệm; **không tự viết lại JWT validation bằng phép so sánh này** nếu thư viện bảo mật đã cung cấp validator đã được kiểm chứng. Hãy dùng validator của framework, tiêm Clock/skew qua API được phiên bản đó hỗ trợ và kiểm tra đúng semantics inclusive/exclusive của thư viện.

### Test thời điểm token hết hạn

```java
Instant now = Instant.parse("2026-12-12T10:00:00Z");
MutableClock clock = new MutableClock(now, ZoneOffset.UTC);
Duration skew = Duration.ofSeconds(30);

// Test fixture token có exp = now + 5 phút.
String token = jwtIssuer.issue(
    subjectId, now, now.plus(Duration.ofMinutes(5)));

assertThat(jwtVerifier.isValid(token)).isTrue();

clock.advance(Duration.ofMinutes(5));
assertThat(jwtVerifier.isValid(token)).isFalse();
```

Đoạn code minh họa yêu cầu cả `jwtIssuer` và `jwtVerifier` dùng **cùng test Clock** hoặc verifier có Clock riêng được điều khiển. Nếu thư viện cho phép clock skew 30 giây, test thêm các mốc `exp - skew - 1`, `exp - skew`, `exp - skew + 1` theo đúng contract. Không dùng token đã ký bằng thời gian cố định rồi xác thực bằng system clock thật và mong kết quả ổn định qua nhiều ngày.

### Clock skew tolerance là một policy, không phải cách che lỗi đồng bộ giờ

Một grace period giúp nodes chịu được lệch clock nhỏ, nhưng càng rộng thì token có thể được chấp nhận lâu hơn sau expiry hoặc trước activation. Đặt skew có chủ đích, giám sát NTP/host clock và kiểm thử cả ranh giới. Không tăng skew chỉ để test CI ngừng flaky.

## 15. Reservation, lease và worker: kiểm tra thời điểm hết hạn không giải quyết stale owner

Một worker claim công việc với lease 30 giây. Khi `lease_until <= now`, worker khác có thể claim lại. Clock injection giúp test ranh giới expiry nhưng **không tự chống worker cũ tiếp tục ghi**.

Schema ví dụ:

```sql
CREATE TABLE work_items (
    id UUID PRIMARY KEY,
    status TEXT NOT NULL,
    lease_owner TEXT,
    lease_token BIGINT NOT NULL DEFAULT 0,
    lease_until TIMESTAMPTZ(6),
    completed_at TIMESTAMPTZ(6)
);
```

Một lần claim dùng mốc `now` do authority đã chọn:

```sql
UPDATE work_items
   SET status = 'RUNNING',
       lease_owner = :worker,
       lease_token = lease_token + 1,
       lease_until = :now + INTERVAL '30 seconds'
 WHERE id = :id
   AND (
       status = 'PENDING'
       OR (status = 'RUNNING' AND lease_until <= :now)
   )
RETURNING lease_token, lease_until;
```

Khi hoàn tất, worker phải dùng fencing token:

```sql
UPDATE work_items
   SET status = 'COMPLETED',
       completed_at = :now
 WHERE id = :id
   AND status = 'RUNNING'
   AND lease_owner = :worker
   AND lease_token = :my_token;
```

Nếu worker A giữ token 4, lease hết hạn và worker B claim token 5, A không được hoàn tất bằng token 4. **Affected row count=0** là bằng chứng A đã mất quyền sở hữu. Clock fixed có thể làm test hai mốc claim dễ dàng, còn unique/conditional update + fencing mới bảo vệ race giữa workers.

### DB time hay application Clock cho lease?

Lease chia sẻ giữa nhiều nodes thường an toàn hơn khi dùng **một authority thống nhất**, ví dụ PostgreSQL time trong các câu claim/renew/complete, thay vì mỗi pod gửi `Instant.now()` từ host clock riêng. Nếu chọn application-authoritative time, cần clock synchronization, maximum skew policy và fencing. Test với một MutableClock trong cùng JVM **không mô phỏng clock skew giữa hai pods**; cần test thiết kế authority hoặc mô phỏng hai clocks lệch nhau.

### Test lease bằng MutableClock và PostgreSQL

```java
@Test
void expiredLeaseCanBeClaimedButStaleOwnerCannotComplete() {
    Instant start = Instant.parse("2026-12-12T10:00:00Z");
    testClock.set(start);
    UUID id = seedPendingWorkItem();

    Lease first = workRepository.claim(id, "worker-A",
        testClock.instant(), Duration.ofSeconds(30)).orElseThrow();

    testClock.advance(Duration.ofSeconds(30));
    Lease second = workRepository.claim(id, "worker-B",
        testClock.instant(), Duration.ofSeconds(30)).orElseThrow();

    assertThat(second.token()).isGreaterThan(first.token());
    assertThat(workRepository.complete(
        id, "worker-A", first.token(), testClock.instant()))
        .isZero();
    assertThat(workRepository.complete(
        id, "worker-B", second.token(), testClock.instant()))
        .isEqualTo(1);
}
```

Đây là **test skeleton**: `Lease`, `seedPendingWorkItem`, `claim` và `complete` là API repository giả định; cần triển khai SQL tương ứng và chạy PostgreSQL Testcontainers. Nếu repository dùng DB time, bỏ tham số `testClock.instant()` và tạo test riêng cho database-authoritative behavior. Không kết luận `Clock.fixed` đã điều khiển đồng hồ DB.

## 16. `@Scheduled`, cron và thời gian nghiệp vụ là hai lớp riêng

Một component:

```java
@Component
public class ExpiredKeyJob {
    private final ApiKeyCleanupService cleanupService;

    public ExpiredKeyJob(ApiKeyCleanupService cleanupService) {
        this.cleanupService = cleanupService;
    }

    @Scheduled(
        cron = "${jobs.api-key-cleanup.cron}",
        zone = "${jobs.api-key-cleanup.zone:UTC}")
    public void run() {
        cleanupService.purgeExpired();
    }
}
```

`Clock` được tiêm vào `ApiKeyCleanupService` điều khiển **cutoff nghiệp vụ**. Nó không mặc định điều khiển thời điểm cron trigger thực sự chạy. Cron do Spring scheduler/TaskScheduler và runtime điều phối; một `Clock.fixed` bean khác không làm scheduler chờ hoặc nhảy tới lịch tương lai.

Ứng dụng cần bật scheduling bằng `@EnableScheduling` trong configuration phù hợp; test logic cleanup có thể gọi `run()` trực tiếp mà không cần chờ scheduler trigger.

### Test business logic của scheduled job mà không chờ cron

Gọi `run()` trực tiếp trong integration test:

1. Inject fixed/mutable Clock vào cleanup service.
2. Seed records có expiry trước/sau cutoff.
3. Gọi `job.run()` trực tiếp.
4. Query PostgreSQL để xác minh đúng records bị xóa.

Test này chứng minh **logic của scheduled task**, không chứng minh cron được trigger đúng giờ.

### Test trigger riêng

Nếu yêu cầu cần kiểm tra scheduler trigger:

- Test cấu hình cron expression, zone và next-fire time với API schedule/cron của đúng Spring version.
- Với test integration scheduler, dùng scheduler test có thể điều khiển hoặc một trigger abstraction có clock riêng.
- Đợi trigger bằng latch với timeout hữu hạn; không sleep tới giờ cron thật.
- Kiểm tra timezone/DST và behavior khi ứng dụng restart/missed trigger.

Một số phiên bản Spring cung cấp `TaskScheduler.getClock()`/cơ chế trigger liên quan clock; API cụ thể phụ thuộc version. Đừng giả định bean `Clock` của business service tự động được dùng bởi scheduler.

### Missed executions và nhiều instances

`@Scheduled` trong nhiều application replicas có thể chạy cùng một cron trên mỗi replica. Clock injection không cung cấp distributed lock, durable trigger history hoặc exactly-once execution. Nếu cleanup/job không được chạy trùng, dùng scheduler cluster/lease/JobRepository và idempotent SQL; test multi-instance riêng.

## 17. DST và lịch định kỳ: kiểm thử bằng ZoneRules

Một cron “02:30 mỗi ngày theo giờ địa phương” có thể rơi vào DST gap hoặc overlap. Chính sách cần được ghi rõ:

| Tình huống | Hệ quả | Câu hỏi cần test |
|---|---|---|
| Giờ 02:30 không tồn tại trong ngày chuyển DST | Trigger có thể bị bỏ qua/đẩy tới giờ hợp lệ theo scheduler | Có chạy bù không? |
| Giờ 02:30 xảy ra hai lần khi DST lùi | Có thể có hai instants mang cùng local time | Chạy một lần hay hai lần? |
| Server restart trong giờ scheduled | Trigger bị miss | Catch-up hay bỏ qua? |
| Hai nodes cùng trigger | Duplicate launch | Shared identity/lock nào ngăn xử lý trùng? |

### Kiểm tra gap/overlap bằng Java

```java
ZoneId zone = ZoneId.of("Europe/Berlin");
LocalDateTime gapLocal = LocalDateTime.of(2026, 3, 29, 2, 30);
var gapOffsets = zone.getRules().getValidOffsets(gapLocal);
assertThat(gapOffsets).isEmpty();

LocalDateTime overlapLocal =
    LocalDateTime.of(2026, 10, 25, 2, 30);
var overlapOffsets = zone.getRules().getValidOffsets(overlapLocal);
assertThat(overlapOffsets).hasSize(2);
```

Ngày trong ví dụ phụ thuộc tzdb của JDK/container; với integration tests cần pin JDK/container image và cập nhật timezone database có chủ đích. Test `ZoneRules` chứng minh quy tắc zone đã được JDK áp dụng, **không** chứng minh Spring scheduler/Quartz đã trigger đúng số lần.

### Lưu business date và scheduled instant

Nếu job xử lý “business date 2026-10-25 tại Europe/Berlin”, lưu cả `business_date` và `zone_id` hoặc một schedule identity rõ. Nếu chỉ lưu `LocalDateTime 02:30`, khi DST overlap có thể không biết đó là instant thứ nhất hay thứ hai. Để chống chạy trùng, identifying key nên là business date + schedule revision/occurrence ID theo contract.

## 18. Clock trong retry, backoff và thời điểm chạy lại

Một durable retry record có `next_attempt_at` là thời điểm wall-clock để worker biết khi nào item đủ điều kiện:

```sql
CREATE TABLE retry_tasks (
    id UUID PRIMARY KEY,
    status TEXT NOT NULL,
    attempts INTEGER NOT NULL,
    next_attempt_at TIMESTAMPTZ(6) NOT NULL,
    last_error_code TEXT
);

CREATE INDEX idx_retry_tasks_due
    ON retry_tasks(status, next_attempt_at);
```

Application-authoritative worker:

```java
public List<RetryTask> findDue(Clock clock) {
    Instant now = clock.instant();
    return repository.findDue(now);
}
```

Test có thể seed `next_attempt_at` đúng ở ba mốc:

- `now - 1 microsecond`: đã đến hạn.
- `now`: đúng hạn theo điều kiện inclusive `next_attempt_at <= now`.
- `now + 1 microsecond`: chưa đến hạn.

### Backoff duration và wall-clock

Khi tính delay trong một process, dùng `Duration` và monotonic elapsed time để timeout nội bộ. Khi lưu lịch retry qua restart, lưu `next_attempt_at` là Instant/UTC. Không lưu `System.nanoTime()` vào DB vì giá trị monotonic không có nghĩa ngoài process và không sống qua reboot.

### Jitter làm test ngẫu nhiên nếu không inject

Nếu backoff dùng random jitter, inject một `RandomGenerator`/jitter strategy có seed hoặc deterministic implementation trong test. Clock cố định **không cố định randomness**. Test policy nên kiểm tra khoảng delay/upper bound; integration test cần seed cụ thể để có kết quả lặp lại.

## 19. Clock.offset và Clock.tick: fake clock tiện ích, không thay policy

Java cung cấp các factory để biến đổi Clock:

```java
Clock system = Clock.systemUTC();
Clock tenMinutesAhead =
    Clock.offset(system, Duration.ofMinutes(10));
Clock roundedToSeconds =
    Clock.tick(system, Duration.ofSeconds(1));

Clock fixed = Clock.fixed(
    Instant.parse("2026-12-12T10:00:00Z"), ZoneOffset.UTC);
Clock fixedPlusOneDay =
    Clock.offset(fixed, Duration.ofDays(1));
```

- `Clock.offset` tạo clock có instant bằng clock gốc cộng một offset. Nó hữu ích để mô phỏng một clock node lệch giờ hoặc tạo mốc tương đối.
- `Clock.tick` làm instant quan sát được theo nhịp đã chọn (ví dụ giây hoặc phút), hữu ích khi ứng dụng cố ý làm tròn thời gian.
- `Clock.fixed` giữ một instant không đổi, phù hợp test boundary.

### Không dùng Clock.tick để che precision bug

Nếu production lưu expiry tới microsecond, test dùng `Clock.tickMinutes` có thể bỏ qua lỗi so sánh ở giây cuối. Chỉ dùng tick khi ứng dụng có policy làm tròn/truncate rõ ràng; nếu không, dùng instant chính xác và test các giá trị sát boundary.

### Clock.offset để mô phỏng skew, không phải sửa đồng hồ production

Có thể tạo:

```java
Clock nodeA = Clock.fixed(
    Instant.parse("2026-12-12T10:00:00Z"), ZoneOffset.UTC);
Clock nodeB = Clock.offset(
    nodeA, Duration.ofSeconds(5));
```

Node B nhìn thời gian muộn hơn 5 giây. Đây là test fixture để kiểm tra policy clock skew, không thay thế test nhiều processes thật. Nếu hai nodes dùng `Instant` khác nhau để claim cùng lease, test nên xác minh fencing/DB authority bảo vệ business state.

## 20. Business window và khoảng thời gian inclusive/exclusive

Nhiều lỗi thời gian đến từ việc không định nghĩa ranh giới:

| Policy | Biểu thức | Ý nghĩa |
|---|---|---|
| TTL phổ biến | `now < expiresAt` | Hết hạn tại đúng expiresAt |
| Reservation window | `now >= startsAt && now < endsAt` | Bắt đầu inclusive, kết thúc exclusive |
| Retry due | `nextAttemptAt <= now` | Đúng thời điểm là có thể chạy |
| Lease expired | `leaseUntil <= now` | Đúng hạn là có thể claim lại |
| Retention purge | `createdAt < cutoff` | Chỉ xóa dữ liệu cũ hơn cutoff |
| Coupon date-only | `validFrom <= today && today <= validThrough` | Cả hai ngày đều inclusive |

Không trộn quy tắc theo ngày với quy tắc theo instant. Coupon “đến hết ngày 31/12 tại giờ Việt Nam” nên được biểu diễn thành khoảng instant phù hợp với zone, ví dụ từ đầu ngày validFrom inclusive đến đầu ngày sau validThrough exclusive.

### Tính khoảng ngày theo ZoneId

```java
LocalDate validThrough = LocalDate.of(2026, 12, 31);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
Instant expiresAtExclusive =
    validThrough.plusDays(1).atStartOfDay(zone).toInstant();
```

Không cộng `Duration.ofHours(24)` để tính ngày lịch tiếp theo ở mọi zone; ngày có DST có thể dài 23 hoặc 25 giờ. Dùng `LocalDate.plusDays(1)` rồi resolve qua `ZoneId`.

### Test ranh giới ngày cuối tháng/năm

Với `Clock.fixed`, kiểm tra:

- 31/12 23:59:59.999... theo business zone vẫn thuộc năm cũ.
- Đầu ngày 01/01 theo business zone thuộc năm mới.
- Ngày 28/02/2028 và 29/02/2028 trong năm nhuận.
- Ngày cuối tháng có 28/29/30/31 ngày.

Không giả định tháng luôn có 30 ngày hoặc cộng 30 × 24 giờ là một tháng lịch.

## 21. Clock trong HTTP request, cache và rate limit

### API key/token expiry qua HTTP

Integration test nên dùng server Spring Boot thật và cùng test Clock bean với service:

1. Gửi request tạo token qua HTTP, nhận `expiresAt` từ response.
2. Gửi request dùng token ngay trước hạn, expect 2xx.
3. Tiến test clock tới đúng `expiresAt`.
4. Gửi request lại, expect 401/403 theo security contract.
5. Query PostgreSQL xác minh token vẫn tồn tại nếu policy chỉ kiểm tra expiry, hoặc đã bị revoke nếu cleanup là một hành động riêng.

**Điểm quan trọng:** Spring Security/JWT decoder có thể dùng Clock riêng của thư viện. Thay bean `Clock` trong application context không tự động thay clock của mọi security component; phải cấu hình validator/decoder bằng cùng clock nếu API test muốn điều khiển token expiry.

### Cache TTL

Một cache có thể tính expiration dựa trên:

- wall-clock `Instant` (cần lưu/trao đổi expiry qua nodes),
- monotonic ticker (đo TTL trong process, không bị clock nhảy),
- hoặc TTL do Redis/cache server quản lý.

Test `Clock.fixed` chỉ điều khiển cache nếu cache adapter thực sự nhận Clock. Nếu dùng Caffeine, Redis hoặc một cache server, cần test abstraction/ticker/TTL API tương ứng. Đừng mong `MutableClock.advance()` làm Redis tự xóa key ngay; Redis TTL chạy theo clock của Redis server.

### Rate limit window

Fixed-window rate limiter dựa trên epoch bucket có thể test với `Instant` cố định:

```java
long bucket = Math.floorDiv(
    clock.instant().getEpochSecond(), 60);
```

Ở ranh giới phút, bucket thay đổi. Tuy nhiên rate limit phân tán dùng Redis Lua/server time hoặc token bucket có monotonic elapsed time cần test theo implementation thật. Kiểm tra hai requests ở `59.999s` và `60.000s`, nhiều clients đồng thời và clock skew giữa app nodes.

### HTTP `Retry-After`

Header có thể biểu diễn số giây hoặc HTTP-date. Khi parse HTTP-date, cần xử lý UTC/GMT, độ chính xác và server/client clock skew. Khi sinh header, dùng Clock được inject; khi test client retry, điều khiển Clock/jitter của retry policy riêng và không chờ thời gian thực.

## 22. Clock trong event/message và hệ thống phân tán

Một event có thể mang:

```json
{
  "eventId": "evt-123",
  "occurredAt": "2026-12-12T10:00:00Z",
  "publishedAt": "2026-12-12T10:00:02Z",
  "schemaVersion": 1
}
```

Hai timestamp có nghĩa khác nhau:

- `occurredAt`: thời điểm nghiệp vụ xảy ra ở producer (theo clock/authority của producer).
- `publishedAt`: thời điểm publisher phát event, có thể muộn hơn do outbox delay.
- Consumer có thể ghi `processedAt` theo clock riêng; không dùng nó để suy ra thứ tự nghiệp vụ giữa producers nếu clocks chưa đồng bộ.

### Không dùng timestamp làm event ordering tuyệt đối

Hai producers có thể lệch clock hoặc tạo event cùng timestamp. Để ordering, dùng aggregate sequence/version, partition ordering hoặc logical clock theo domain. `occurredAt` hữu ích cho audit/analytics nhưng không thay thế event sequence.

### Test event time bằng fixed Clock

- Producer test dùng `Clock.fixed` để xác minh payload `occurredAt`.
- Outbox integration test xác minh timestamp cùng transaction với business row nếu policy yêu cầu.
- Kafka Testcontainers xác minh serialized timestamp format, timezone offset và consumer mapping.
- Consumer test dùng clock riêng để tính “event quá cũ” hoặc SLA; kiểm tra boundary với `Duration.between(event.occurredAt(), consumerClock.instant())`.

Không so sánh timestamp producer và consumer như thể hai máy có cùng wall-clock chính xác; nếu policy cần maximum age, định nghĩa skew tolerance và đo source clock health.

### Retention và event replay

Khi replay event cũ, giữ `occurredAt` gốc; không ghi đè bằng thời gian replay. Nếu cần audit thời điểm reprocess, ghi thêm `replayedAt`/`processedAt`. Test đảm bảo replay không làm event trở thành “mới” chỉ vì consumer dùng `Clock.instant()` để thay payload gốc.

## 23. Testcontainers và đồng hồ database: những gì test có thể điều khiển

Testcontainers tạo PostgreSQL thật, nhưng không cung cấp một API Java chuẩn để đặt đồng hồ của container về năm 2026 cho từng test. Không thay system time trong container bằng privileged commands chỉ để làm một integration test đơn giản; điều đó có thể ảnh hưởng host/container runtime và tạo test phụ thuộc quyền.

### Ba chiến lược

| Chiến lược | Test có thể điều khiển | Phù hợp |
|---|---|---|
| Application Clock truyền `:now` vào SQL | Toàn bộ cutoff do test chọn | Expiry/query/business policy do service quyết định |
| Database `CURRENT_TIMESTAMP` | Không điều khiển trực tiếp bằng Clock bean | Kiểm tra semantics thật của DB time, transaction start |
| Test DB time abstraction qua SQL function/view riêng | Có thể inject authority test nếu schema cho phép | Hệ thống có abstraction DB time được thiết kế sẵn |

Nếu database là authority, có thể kiểm tra các phép so sánh với `CURRENT_TIMESTAMP` tương đối bằng cách tạo rows `now() - interval '1 second'` và `now() + interval '1 hour'` trong cùng DB transaction/test. Nhưng đây là test **tương đối theo DB clock**, không phải fixed date. Tránh assert một timestamp lịch tuyệt đối khi không điều khiển clock database.

### SQL `CURRENT_TIMESTAMP` trong transaction

PostgreSQL `CURRENT_TIMESTAMP` là transaction timestamp. Nếu test mở transaction rồi chờ 10 giây, query thứ hai trong cùng transaction vẫn thấy transaction start time. Nếu muốn thời gian thay đổi giữa statements, dùng `clock_timestamp()` nhưng nhớ semantics khác và kết quả phụ thuộc thời gian thật.

Testcontainers giúp kiểm tra đúng behavior này, không làm database time trở nên giả lập.

### Dùng Testcontainers với ứng dụng có nhiều datasource

Nếu business repository dùng datasource A còn JobRepository/outbox dùng datasource B, tiêm một Clock bean không tự bảo đảm cả hai DB ghi cùng cutoff hoặc transaction. Truyền một `Instant cutoff` như JobParameter hoặc operation input vào cả hai adapters, và kiểm tra commit/rollback riêng. Nếu DB time là authority, quyết định rõ DB nào là nguồn chuẩn.

## 24. Tạo test time fixture có thể tái sử dụng

Một fixture tốt giữ các mốc thời gian dễ đọc:

```java
public final class TestTimes {
    public static final Instant BASE =
        Instant.parse("2026-12-12T10:00:00Z");
    public static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    private TestTimes() {}

    public static Clock fixedBase() {
        return Clock.fixed(BASE, ZoneOffset.UTC);
    }

    public static MutableClock mutableBase() {
        return new MutableClock(BASE, ZoneOffset.UTC);
    }

    public static Instant expiryAfter(Duration ttl) {
        return BASE.plus(ttl);
    }
}
```

### Quy tắc của fixture

- Mốc base có ngày/giờ tường minh và UTC offset rõ.
- Mỗi test tạo clock mới hoặc reset nó trước khi chạy.
- Dùng `Duration` cho khoảng thời gian, `Period`/`LocalDate` cho lịch ngày/tháng.
- Chọn precision khớp DB schema khi test persistence.
- Không dùng `Instant.now()` trong fixture để tạo expected values.
- Không dùng shared mutable clock trong tests chạy song song.
- Không thay đồng hồ hệ điều hành hoặc PostgreSQL container.

### Fixture không nên che logic cần kiểm thử

Nếu helper `TestTimes.expiryAfter(ttl)` tự tính expiry, nhưng production service lại tính bằng một cách khác, test có thể xác minh helper chứ không xác minh service. Dùng fixture để cung cấp **input/expected values**, còn production code phải tự đọc Clock và tạo output; assert output bằng expected được tính độc lập.

## 25. Ma trận kiểm thử thời gian và tính xác định

Một bộ test hữu ích cần bao phủ **boundary, zone, persistence, scheduler và concurrency**, không chỉ một test token expiry.

| ID | Scenario | Clock/fixture | Oracle |
|---|---|---|---|
| `TIME-01` | Tạo token | Fixed instant T | createdAt=T, expiresAt=T+TTL |
| `TIME-02` | Token ngay trước hạn | T=expiry−1 precision unit | Valid |
| `TIME-03` | Token đúng hạn | T=expiry | Expired theo policy |
| `TIME-04` | Token sau hạn | T=expiry+1 precision unit | Expired |
| `TIME-05` | Mutable clock advance | Advance đúng TTL | State chuyển đúng boundary |
| `TIME-06` | Mutable clock set lùi | Set instant sớm hơn | Policy clock rollback được xác định |
| `TIME-07` | Coupon validFrom | T=validFrom | Inclusive start |
| `TIME-08` | Coupon validUntil | T=validUntil | Exclusive end |
| `TIME-09` | Business date UTC vs VN | Fixed instant gần midnight | LocalDate theo zone đúng |
| `TIME-10` | Ngày nhuận | 2028-02-28/29 | Calendar arithmetic đúng |
| `TIME-11` | DST gap | ZoneRules tại gap | Không có valid offsets |
| `TIME-12` | DST overlap | ZoneRules tại overlap | Hai valid offsets |
| `TIME-13` | PostgreSQL TIMESTAMPTZ mapping | Fixed instant microsecond | Round-trip theo precision schema |
| `TIME-14` | Query expiry boundary | SQL `expires_at > :now` | Cùng semantics service |
| `TIME-15` | Cleanup cutoff | Rows trước/đúng/sau cutoff | Chỉ rows đúng policy bị xóa |
| `TIME-16` | DB transaction timestamp | Real PostgreSQL transaction | `CURRENT_TIMESTAMP` giữ transaction start |
| `TIME-17` | Clock vs DB time | App fixed, DB current time | Test chứng minh hai nguồn độc lập |
| `TIME-18` | Lease expiry | Mutable clock + PostgreSQL | Worker mới claim đúng hạn |
| `TIME-19` | Stale lease owner | Fencing token tăng | Worker cũ update 0 rows |
| `TIME-20` | Scheduler business logic | Fixed Clock, gọi method trực tiếp | Cleanup cutoff chính xác |
| `TIME-21` | Cron trigger | Controlled scheduler/zone | Next fire theo cấu hình |
| `TIME-22` | Clock skew nodes | Clock.offset hai node | Fencing/authority ngăn double claim |
| `TIME-23` | Retry nextAttemptAt | T−1/T/T+1 | Chỉ task đến hạn được claim |
| `TIME-24` | Backoff jitter | Seeded random strategy | Delay trong range, deterministic |
| `TIME-25` | JWT exp/nbf | Issuer/verifier cùng test Clock | Claims được chấp nhận/từ chối đúng |
| `TIME-26` | Clock skew tolerance | Mốc quanh allowed skew | Policy boundary đúng |
| `TIME-27` | HTTP Retry-After | Fixed server clock | Header date/seconds đúng |
| `TIME-28` | Event occurredAt | Fixed producer clock | Timestamp payload không phụ thuộc wall clock |
| `TIME-29` | Replay event | Giữ occurredAt gốc | Không thay timestamp gốc bằng replay time |
| `TIME-30` | Parallel test isolation | Hai MutableClock độc lập | Test A không làm thay giờ test B |
| `TIME-31` | Spring context cache | Shared context reset | Test sau bắt đầu ở instant mong đợi |
| `TIME-32` | Container lifecycle | PostgreSQL Testcontainers | Không reuse datasource tới container đã stop |

### Phân loại mức bằng chứng

| Mức | Ví dụ | Kết luận có thể đưa ra |
|---|---|---|
| Unit | Service + Clock.fixed | Business boundary logic đúng với input thời gian |
| Spring context | Test Clock bean thay production bean | Dependency wiring dùng đúng Clock |
| Database integration | PostgreSQL Testcontainers + app Clock | Mapping/query/transaction dùng mốc truyền vào |
| Scheduler integration | Trigger thực + controlled scheduler | Trigger/zone/next fire theo scheduler config |
| Distributed integration | Hai processes + shared DB/lock | Clock authority/fencing hoạt động giữa nodes |
| External integration | Kafka/Redis/JWT provider thật | Clock boundary của dependency cụ thể |

Không ghi “time integration tested” chung chung. Báo cáo cần nói rõ test đã điều khiển clock nào và **những clocks nào vẫn là thật**.

## 26. CI: tránh test flaky vì thời gian

### Những nguyên nhân phổ biến

| Anti-pattern | Vì sao flaky/sai | Cách sửa |
|---|---|---|
| Gọi `Instant.now()` trực tiếp trong service | Test không chọn được thời điểm | Inject Clock |
| `Thread.sleep(15 minutes)` để test expiry | Chậm, phụ thuộc scheduler/CI | Fixed/mutable clock |
| Assert `now` trong một khoảng quá hẹp | CPU load và độ phân giải timestamp | Fixed instant và boundary rõ |
| Dùng `Clock.systemDefaultZone()` | Khác zone giữa laptop/CI/container | `Clock.systemUTC()` + ZoneId tường minh |
| Dùng `System.nanoTime()` để lưu expiry | Không có ý nghĩa qua process/restart | Instant cho persistence |
| Dùng Clock để đo request duration | Wall clock có thể nhảy | Monotonic timer |
| Một mutable singleton dùng song song | Test thay clock lẫn nhau | Clock riêng, reset hoặc serialize |
| Test clock app nhưng SQL dùng `CURRENT_TIMESTAMP` | DB vẫn dùng thời gian thật | Truyền `:now` hoặc test DB authority riêng |
| `@Transactional` trên test method | Che commit boundary ở thread khác | Query bằng connection độc lập |
| Chờ cron thật trong CI | Chậm, DST/timezone/missed trigger | Test logic trực tiếp và trigger abstraction |
| Thay system clock của container | Cần quyền, ảnh hưởng runtime | Không làm; inject mốc hoặc DB time test |
| Test timestamp nanosecond với `TIMESTAMPTZ(6)` | Precision không khớp | Dùng microsecond hoặc normalize |
| Giả định 24 giờ = một ngày lịch | Sai ở DST | `LocalDate.plusDays` + ZoneId |
| Giả định hai nodes cùng clock | Clock lệch | Shared time authority/fencing |
| Dùng timestamp để ordering events | Clock lệch/trùng | Aggregate sequence/version |
| Không reset test clock | Context cache giữ instant cũ | Reset ở `@BeforeEach` |
| Dùng test cleanup xóa toàn bảng | Race với suite khác | IDs riêng/container/schema riêng |
| Dùng `@DirtiesContext` thay cleanup DB | Context đóng không xóa business data | Cleanup theo resource ownership |

### Mẫu cấu hình test

```properties
spring.batch.job.enabled=false
spring.datasource.hikari.maximum-pool-size=8
logging.level.org.springframework.jdbc=INFO
```

Các properties chỉ là ví dụ cho Spring Boot integration test. `spring.batch.job.enabled=false` ngăn job tự launch khi context khởi động; pool size phải đủ cho test observer và worker nếu có hai connections cùng lúc. Không đưa một giá trị Hikari chung vào production chỉ vì test cần hai connections.

### JUnit lifecycle và Spring TestContext cache

- Dùng `@BeforeEach` reset MutableClock về instant base.
- Dùng `@AfterEach` release latches/tasks và dọn dữ liệu thuộc test.
- Không chạy parallel methods dùng cùng mutable singleton Clock.
- Với `@Container static`, kiểm tra Spring context không giữ datasource sau khi container stop.
- Nếu một test dùng nhiều application contexts, mỗi context có Clock bean riêng.
- Nếu test sử dụng scheduler/executor, shutdown và đợi task terminal trước khi teardown container.

### Không dùng `@Transactional` như công cụ reset thời gian

Transaction rollback chỉ hoàn tác DB writes trong transaction đó; nó không reset Clock, scheduler, HTTP provider hoặc Kafka. Clock phải reset riêng, DB data cleanup riêng và background tasks phải dừng riêng.

### Test reports


## 27. Bài thực hành có đáp án định hướng

**Bối cảnh:** Một nền tảng cung cấp API key, coupon và reservation. API key hết hạn sau 15 phút, coupon có business window theo giờ Việt Nam, reservation giữ chỗ trong 30 giây, cleanup job chạy theo cron và worker claim task bằng lease. PostgreSQL lưu timestamps; Kafka nhận event khi reservation được xác nhận.

### Bài 1 — Refactor code gọi system clock trực tiếp

Cho code:

```java
public boolean canRedeem(Coupon coupon) {
    LocalDate today = LocalDate.now();
    return !today.isBefore(coupon.validFrom())
        && !today.isAfter(coupon.validThrough());
}
```

Yêu cầu:

1. Tiêm Clock qua constructor.
2. Tiêm ZoneId businessZone tường minh.
3. Lấy LocalDate từ clock.withZone(businessZone) một lần.
4. Kiểm tra trước validFrom, đúng validFrom, đúng validThrough và ngày sau validThrough.
5. Nêu rõ coupon end date inclusive hay exclusive.

**Đáp án định hướng:** Với end date inclusive, điều kiện là ngày hiện tại không trước validFrom và không sau validThrough. Nếu lưu expiry instant, chuyển thành khoảng từ đầu ngày validFrom inclusive đến đầu ngày sau validThrough exclusive theo business zone.

### Bài 2 — Test API key expiry bằng fixed clock

Tạo token lúc 2026-12-12T10:00:00Z, TTL 15 phút:

- Test tại 10:14:59.999999Z.
- Test tại 10:15:00Z.
- Test tại 10:15:00.000001Z.
- Kiểm tra service và SQL query có cùng boundary.

**Đáp án định hướng:** Nếu column là TIMESTAMPTZ(6), dùng microsecond values. Policy expires_at > now và service now.isBefore(expiresAt) khớp; query dùng >= không khớp.

### Bài 3 — Tiến thời gian bằng MutableClock

Triển khai MutableClock với AtomicReference<Instant>:

1. Tạo key bằng clock base.
2. Advance 14 phút 59 giây, key còn valid.
3. Advance 1 giây, key hết hạn.
4. Gọi withZone và xác minh instant vẫn được chia sẻ.
5. Tạo hai clock instances độc lập, advance clock A không thay đổi B.

**Đáp án định hướng:** withZone là một cách biểu diễn khác của cùng instant trong utility này; hai instances tạo mới cần state riêng. Không dùng shared singleton mutable clock cho tests parallel.

### Bài 4 — PostgreSQL Testcontainers và DB authority

Viết hai tests:

- Test A: service truyền fixed now vào query expires_at > now; tiến MutableClock và kiểm tra kết quả đổi.
- Test B: query dùng CURRENT_TIMESTAMP; xác minh Clock bean không điều khiển kết quả DB. Dùng rows tương đối với thời điểm DB hiện tại để tránh assert ngày tuyệt đối.

**Đáp án định hướng:** Test A kiểm tra application-authoritative time. Test B kiểm tra PostgreSQL transaction time thật. Không kết luận Clock injection điều khiển DB time.

### Bài 5 — Cleanup chỉ xóa đúng rows đã hết hạn

Seed ba keys:

| Key | expiresAt so với cutoff | Kỳ vọng |
|---|---|---|
| A | cutoff − 1 microsecond | Delete |
| B | cutoff | Delete nếu rule là nhỏ hơn hoặc bằng cutoff |
| C | cutoff + 1 microsecond | Keep |

Chạy cleanup service bằng fixed clock, assert affected rows=2 và C vẫn query được.

**Đáp án định hướng:** Dùng repository fixture với expiry khác nhau; không tạo tất cả keys bằng cùng TTL rồi suy ra cleanup giữ lại một subset.

### Bài 6 — Business date và DST

1. Dùng fixed instant sát nửa đêm UTC, tính ngày ở Asia/Ho_Chi_Minh.
2. Dùng Europe/Berlin để test một DST gap và một overlap.
3. Đề xuất policy cho cron lúc 02:30 khi giờ địa phương không tồn tại hoặc xuất hiện hai lần.
4. Nêu cách tạo schedule identity để tránh duplicate execution.

**Đáp án định hướng:** Clock cố định kiểm tra business logic theo zone; ZoneRules kiểm tra gap/overlap; scheduler integration riêng xác minh trigger behavior.

### Bài 7 — Lease và stale worker

Hai workers A/B cùng claim một row:

1. A claim ở T, lease 30 giây, token 4.
2. Clock tiến 30 giây.
3. B claim token 5.
4. A cố complete bằng token 4, update count=0.
5. B complete bằng token 5, update count=1.

**Đáp án định hướng:** Clock injection tạo mốc expiry tất định; conditional update/fencing bảo vệ ownership. Một clock duy nhất trong test không mô phỏng skew giữa nodes; thêm scenario clock offset nếu application-authoritative.

### Bài 8 — Retry task đến hạn

Seed next_attempt_at trước, đúng và sau now; worker query tasks đủ điều kiện.

- Xác minh điều kiện next_attempt_at nhỏ hơn hoặc bằng now.
- Dùng MutableClock advance để chuyển task từ future sang due.
- Nếu có jitter, inject deterministic strategy/seed.
- Đo timeout trong worker bằng monotonic time, không dùng wall-clock.

**Đáp án định hướng:** Persist next_attempt_at bằng Instant; dùng Duration cho delay; Clock cố định không làm random jitter trở nên deterministic.

### Bài 9 — Scheduler và Clock

Tạo scheduled cleanup:

1. Test gọi method trực tiếp với fixed clock, assert cutoff và rows.
2. Test cron expression/zone riêng với scheduler abstraction.
3. Thử hai application instances cùng trigger.
4. Giải thích tại sao scheduled annotation không tự cung cấp distributed lock.

**Đáp án định hướng:** Bài A kiểm tra business logic, bài B kiểm tra trigger, bài C kiểm tra multi-instance coordination. Không chờ cron thật trong CI.

### Bài 10 — Viết báo cáo phạm vi test

Hoàn thiện mẫu:

```text
Requirement: TIME-EXPIRY-001
Test: ApiKeyPostgresIT.databaseLookupUsesInjectedClockAtExactExpiry
Clock:
  MutableClock at 2026-12-12T10:00:00Z
Real:
  Spring TestContext, ApiKeyService bean, JdbcTemplate,
  PostgreSQL Testcontainers, TIMESTAMPTZ(6)
Stimulus:
  Create key; advance injected clock by 15 minutes
Evidence:
  Service query changes from valid to expired at boundary;
  stored row remains present; query uses expires_at > :now
Excluded:
  PostgreSQL CURRENT_TIMESTAMP, multi-node clock skew,
  real cron trigger, JWT provider clock
Residual:
  Host clock synchronization and external dependency time sources
```

**Tiêu chí đạt:** reviewer biết chính xác test điều khiển clock nào, database time có bị điều khiển không, timestamp precision bao nhiêu và test đã thực sự chạy dependency nào.

## 28. Checklist trước khi chấp nhận test có điều kiện thời gian

- [ ] Service/domain code nhận `Clock` qua constructor hoặc dependency rõ ràng.
- [ ] Không gọi `Instant.now()`/`LocalDate.now()` trực tiếp trong logic cần kiểm thử.
- [ ] Production dùng một nguồn Clock system có cấu hình rõ, thường là UTC.
- [ ] Business ZoneId được truyền riêng, không dựa vào default JVM timezone.
- [ ] Dùng `Instant` cho mốc thời gian tuyệt đối và `Duration` cho khoảng thời gian.
- [ ] Dùng `LocalDate`/`Period` cho quy tắc lịch ngày/tháng.
- [ ] Dùng `System.nanoTime()` hoặc monotonic ticker cho elapsed time trong process.
- [ ] Không lưu giá trị `System.nanoTime()` vào DB hoặc message.
- [ ] Expiry boundary được định nghĩa rõ: inclusive hay exclusive.
- [ ] Có test trước hạn, đúng hạn và sau hạn.
- [ ] Precision của test khớp cột database/driver.
- [ ] `Clock.fixed` được dùng cho scenario không cần tiến thời gian.
- [ ] `MutableClock` chỉ nằm trong test support và có state riêng cho từng test.
- [ ] `MutableClock.withZone` giữ semantics cùng instant.
- [ ] Tests parallel không chia sẻ một mutable singleton clock.
- [ ] Clock reset trong `@BeforeEach` hoặc context fixture có lifecycle rõ.
- [ ] Spring TestContext chọn đúng test Clock bean qua qualifier/primary.
- [ ] Production Clock bean và test Clock bean không bị ambiguous.
- [ ] Service và repository dùng cùng một cutoff instant nếu application là authority.
- [ ] SQL boundary khớp với domain policy, ví dụ `expires_at > :now`.
- [ ] DB-authoritative time được phân biệt rõ với application Clock.
- [ ] Không tuyên bố `Clock.fixed` điều khiển PostgreSQL `CURRENT_TIMESTAMP`.
- [ ] `TIMESTAMPTZ` được dùng cho instant; ZoneId lịch được lưu riêng khi cần.
- [ ] Test timestamp round-trip theo precision schema thực tế.
- [ ] TestContainers dùng PostgreSQL thật cho SQL/transaction semantics cần xác minh.
- [ ] Không thay system clock của host/container chỉ để test expiry.
- [ ] Scheduler business logic và scheduler trigger được test riêng.
- [ ] Cron có zone tường minh; DST gap/overlap có policy.
- [ ] Missed trigger/catch-up và nhiều scheduler instances có cơ chế điều phối.
- [ ] Lease dùng một time authority thống nhất và fencing token khi cần.
- [ ] Test stale worker không thể commit sau khi lease owner thay đổi.
- [ ] Retry schedule lưu nextAttemptAt theo Instant; timeout nội bộ dùng monotonic time.
- [ ] Random jitter được seed/inject riêng; Clock không cố định randomness.
- [ ] JWT issuer/verifier dùng clock có thể điều khiển ở đúng validator.
- [ ] Clock skew tolerance là policy được test, không phải cách che host clock lệch.
- [ ] Cache/Redis TTL được test bằng abstraction/ticker hoặc server semantics tương ứng.
- [ ] Event occurredAt gốc không bị thay bằng thời gian replay.
- [ ] Event ordering dựa vào sequence/version khi clock skew có thể xảy ra.
- [ ] JUnit tests không dùng sleep dài để chờ expiry hoặc cron.
- [ ] Latches/async waits có timeout hữu hạn và teardown đầy đủ.
- [ ] Test fixture có expected instant độc lập với code production.
- [ ] Mỗi test có dữ liệu riêng; không truncate bảng dùng chung.
- [ ] Không dùng `@Transactional` test method để che commit boundary ở worker thread.
- [ ] Spring context/container lifecycle không giữ connection tới container đã stop.
- [ ] CI report xác nhận đúng test methods đã executed, không skipped/0 tests.
- [ ] Báo cáo nêu rõ clock nào đã được điều khiển và clock nào vẫn là thật.

## 29. Tổng kết

**Tiêm Clock để kiểm tra hết hạn và điều kiện theo thời gian** giúp biến “bây giờ” từ một dependency ẩn thành input có thể điều khiển. Với `Clock.fixed`, test kiểm tra chính xác các mốc trước hạn, đúng hạn và sau hạn. Với `MutableClock`, test tiến thời gian qua nhiều bước mà không chờ thật. Khi đưa Clock vào Spring qua constructor injection và thay bean trong Spring TestContext, integration tests có thể xác minh cả service wiring, PostgreSQL mapping/query, transaction và business state.

Nhưng Clock injection chỉ điều khiển những thành phần thực sự nhận Clock. PostgreSQL `CURRENT_TIMESTAMP`, Redis TTL, Kafka broker, HTTP provider, scheduler trigger và kernel monotonic timers vẫn có nguồn thời gian riêng. Vì vậy phải phân biệt **wall-clock Instant** dùng để lưu mốc tuyệt đối, **monotonic time** dùng để đo duration, **ZoneId** dùng để xác định business date và **DB time** khi database được chọn làm authority. DST, precision, clock skew và lease ownership là những phần cần policy riêng.

Một bộ kiểm thử đáng tin kết hợp JUnit cho boundary logic, Spring TestContext cho Clock bean, PostgreSQL Testcontainers cho persistence và SQL semantics, cùng scheduler/message/cache tests đúng ranh giới. Hãy dùng fixtures thời gian tất định, IDs riêng, latches có timeout và terminal-state oracle. Đừng dùng sleep dài hoặc thay system clock của CI. Khi báo cáo, ghi rõ test đã điều khiển clock nào, dependency nào chạy thật và phần nào vẫn phụ thuộc đồng hồ ngoài.

**Câu hỏi tự đánh giá:** Nếu service dùng Clock.fixed nhưng SQL dùng CURRENT_TIMESTAMP, test đang kiểm tra clock nào? Nếu token hết hạn đúng tại expiresAt, service và repository có cùng quyết định không? Nếu job chạy theo giờ địa phương rơi vào DST gap, hệ thống skip, shift hay chạy bù? Nếu worker B claim lease sau khi A hết hạn, fencing nào ngăn A cũ commit? Một bài test tốt phải trả lời bằng **instant cụ thể, zone, precision, transaction và bằng chứng từ dependency thật**, không chỉ bằng việc test chạy nhanh.
