# Tránh dùng thời gian máy hoặc trạng thái toàn cục ngoài kiểm soát

Một test có thể cho kết quả khác nhau dù code và dữ liệu đầu vào không đổi nếu nó phụ thuộc vào đồng hồ của máy, timezone mặc định, biến môi trường, cache tĩnh hoặc trạng thái dùng chung trong process. Test kiểm tra thời hạn có thể pass vào buổi sáng nhưng fail sau nửa đêm; test chạy riêng có thể pass nhưng fail khi chạy song song vì một test khác thay đổi cấu hình toàn cục.

Tính xác định đòi hỏi test kiểm soát được các nguồn trạng thái ảnh hưởng tới kết quả. Với thời gian, ứng dụng nên nhận clock hoặc nguồn thời gian qua dependency injection. Với trạng thái toàn cục, nên chuyển cấu hình và dữ liệu có thể thay đổi thành dependency có vòng đời rõ ràng. Khi không thể tránh thay đổi global state, phải cô lập, khóa truy cập và khôi phục trạng thái trong mọi đường kết thúc của test.

## 1. Nhận diện nguồn không xác định

Các nguồn thường khiến test phụ thuộc môi trường gồm:

| Nguồn | Ví dụ | Vì sao gây khác biệt | Cách kiểm soát |
|---|---|---|---|
| Wall clock của máy | `Instant.now()`, `new Date()`, `Date.now()` | Kết quả thay đổi theo thời điểm chạy và clock có thể bị điều chỉnh. | Inject clock hoặc fake time trong test. |
| Timezone mặc định | `ZoneId.systemDefault()`, `new Date().toString()` | Cùng instant có thể hiển thị thành ngày/giờ khác ở máy khác. | Chỉ định `ZoneId` rõ ràng. |
| Locale mặc định | Định dạng số/ngày, sort hoặc message | Dấu thập phân, ngôn ngữ và quy tắc định dạng khác nhau. | Truyền `Locale` cụ thể. |
| Global mutable state | Static field, singleton có setter, cache dùng chung | Test trước có thể để lại trạng thái cho test sau. | Dependency có scope riêng, reset hoặc chạy trong process cô lập. |
| System properties | `System.getProperty()` và `System.setProperty()` | Thay đổi có hiệu lực toàn JVM. | Inject config; nếu phải sửa thì khóa và restore. |
| Environment variables | `System.getenv()` | Giá trị được kế thừa từ process/runner và khó đổi an toàn trong JVM đang chạy. | Cấp env khi khởi chạy process hoặc inject config object. |
| Random generator dùng chung | `new Random()` hoặc singleton RNG | Kết quả phụ thuộc thứ tự gọi và luồng thực thi. | Inject generator và seed rõ ràng. |
| Scheduler/timer thật | `Thread.sleep`, timer, cron | Phụ thuộc thời gian thực và tải máy. | Clock/scheduler có thể điều khiển và bounded wait. |
| Cache dùng chung | Static cache, browser cache, local in-memory cache | Test đọc dữ liệu cũ hoặc chịu ảnh hưởng từ test khác. | Cache instance riêng, namespace hoặc API reset có phạm vi. |
| Tài nguyên hệ thống | Filesystem order, default charset, current directory | Khác biệt giữa OS, runner hoặc cấu hình máy. | Sắp xếp kết quả, chỉ định encoding và đường dẫn rõ ràng. |

Không phải mọi nguồn đều cần fake. Mục tiêu là xác định nguồn nào có thể ảnh hưởng kết quả của test, rồi quyết định inject, cố định, cô lập hoặc xác minh rõ ràng.

## 2. Phân biệt thời gian lịch và thời gian đo khoảng

Hai loại thời gian có mục đích khác nhau:

- **Wall clock / thời gian lịch:** biểu diễn một thời điểm trên lịch, ví dụ `2026-12-11T04:00:00Z`. Có thể được đồng bộ hoặc điều chỉnh bởi hệ điều hành, NTP hoặc người quản trị.
- **Monotonic clock / đồng hồ đơn điệu:** đo thời lượng trôi qua. Giá trị không được dùng như timestamp lịch và không bị lùi khi đồng hồ hệ thống được chỉnh.

| Nhu cầu | Nguồn phù hợp | Ví dụ Java |
|---|---|---|
| Ghi thời điểm tạo đơn hàng | Wall clock được inject | `clock.instant()` |
| Tính ngày hết hạn theo timezone nghiệp vụ | Instant kết hợp ZoneId rõ ràng | `instant.atZone(businessZone)` |
| Đo timeout HTTP hoặc thời gian chờ | Monotonic clock | `System.nanoTime()` |
| Đo thời lượng một đoạn code | Monotonic clock | `System.nanoTime()` hoặc `System.nanoTime()` qua timer abstraction |
| Kiểm thử lịch chạy theo thời điểm | Clock và scheduler có thể điều khiển | Clock injection và controllable scheduler |

Không dùng `Instant.now()` để đo thời lượng một operation bằng cách lấy hiệu hai timestamp. Nếu clock bị chỉnh giữa hai lần đọc, thời lượng có thể âm hoặc sai. Ngược lại, không dùng `System.nanoTime()` làm thời điểm tạo record vì giá trị này không có ý nghĩa lịch và không thể so sánh giữa process/máy.

## 3. Inject `java.time.Clock` thay vì gọi `now()` trực tiếp

Trong Java, `Clock` là abstraction được thiết kế để cung cấp thời gian hiện tại và timezone. Production có thể dùng `Clock.systemUTC()`; test truyền `Clock.fixed()` để cố định thời điểm.

### 3.1. Ví dụ code không có tính xác định

```java
public final class SubscriptionService {
    public boolean isExpired(Instant expiresAt) {
        return Instant.now().isAfter(expiresAt);
    }
}
```

Test cho method này phải dựa vào thời gian thực. Khi chạy đúng tại biên hết hạn, kết quả có thể thay đổi giữa hai lần thực thi. Test cũng khó tạo chính xác tình huống trước, đúng tại và sau thời điểm hết hạn.

### 3.2. Truyền Clock qua constructor

```java
import java.time.Clock;
import java.time.Instant;

public final class SubscriptionService {
    private final Clock clock;

    public SubscriptionService(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
```

Ở composition root của ứng dụng, tạo service với clock production:

```java
Clock applicationClock = Clock.systemUTC();
SubscriptionService subscriptionService =
    new SubscriptionService(applicationClock);
```

Trong test, truyền clock cố định. Test không cần thay đồng hồ của máy hoặc chờ tới ngày hết hạn thật.

### 3.3. Kiểm thử trước, đúng tại và sau biên

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;

class SubscriptionServiceTest {
    private static final Instant EXPIRY =
        Instant.parse("2026-12-31T00:00:00Z");

    @Test
    void isNotExpiredImmediatelyBeforeExpiry() {
        Clock clock = Clock.fixed(
            Instant.parse("2026-12-30T23:59:59.999Z"),
            ZoneOffset.UTC
        );

        assertFalse(new SubscriptionService(clock).isExpired(EXPIRY));
    }

    @Test
    void isExpiredAtTheExpiryInstant() {
        Clock clock = Clock.fixed(EXPIRY, ZoneOffset.UTC);

        assertTrue(new SubscriptionService(clock).isExpired(EXPIRY));
    }

    @Test
    void isExpiredAfterExpiry() {
        Clock clock = Clock.fixed(
            Instant.parse("2026-12-31T00:00:00.001Z"),
            ZoneOffset.UTC
        );

        assertTrue(new SubscriptionService(clock).isExpired(EXPIRY));
    }
}
```

Ba test xác định rõ semantics ở biên: method xem thời điểm bằng `expiresAt` là đã hết hạn. Nếu nghiệp vụ quy định ngược lại, thay toán tử và test theo đúng contract. Điều quan trọng là quyết định biên phải tường minh.

### 3.4. Clock cố định và clock dịch chuyển

`Clock.fixed()` phù hợp khi test chỉ cần một thời điểm không đổi. `Clock.offset()` tạo clock có thời gian lệch so với clock khác:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

Clock base = Clock.fixed(
    Instant.parse("2026-01-01T00:00:00Z"),
    ZoneOffset.UTC
);

Clock oneHourLater = Clock.offset(base, Duration.ofHours(1));
```

Nếu test cần tiến thời gian qua nhiều bước, có thể dùng một `Clock` có thể điều chỉnh trong test hoặc fake scheduler. Không tạo mutable clock singleton dùng chung giữa test song song.

Ví dụ `AdjustableClock` tối giản cho test:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.util.concurrent.atomic.AtomicReference;

final class AdjustableClock extends Clock {
    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    AdjustableClock(Instant initial, ZoneId zone) {
        this(new AtomicReference<>(initial), zone);
    }

    private AdjustableClock(AtomicReference<Instant> current, ZoneId zone) {
        this.current = current;
        this.zone = zone;
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        return new AdjustableClock(current, newZone);
    }

    @Override
    public Instant instant() {
        return current.get();
    }

    void advance(Duration duration) {
        current.updateAndGet(value -> value.plus(duration));
    }
}
```

`AtomicReference` giúp các lần đọc/cập nhật instant an toàn khi nhiều thread của cùng test dùng clock. Mỗi test vẫn phải tạo instance riêng. Chỉ dùng clock này để điều khiển logic đọc clock; nó không tự làm `Thread.sleep`, executor hoặc scheduler thật chạy nhanh hơn.

## 4. Quy tắc chọn kiểu thời gian

Không dùng một kiểu thời gian cho mọi nhu cầu. Chọn kiểu theo ý nghĩa nghiệp vụ:

| Kiểu | Ý nghĩa | Dùng khi |
|---|---|---|
| `Instant` | Một điểm duy nhất trên timeline UTC. | Audit timestamp, thời điểm event, thời điểm tạo/cập nhật record. |
| `LocalDate` | Một ngày lịch không gắn timezone. | Ngày sinh, ngày nghỉ, ngày kế toán theo quy tắc địa phương. |
| `LocalTime` | Giờ trên đồng hồ không gắn ngày/timezone. | Giờ mở cửa, giờ bắt đầu ca. |
| `LocalDateTime` | Ngày và giờ không gắn timezone/offset. | Dữ liệu lịch địa phương cần được kết hợp với ZoneId theo nghiệp vụ. |
| `OffsetDateTime` | Ngày giờ cùng UTC offset cụ thể. | Payload API cần biểu diễn offset tại thời điểm đó. |
| `ZonedDateTime` | Ngày giờ theo quy tắc của một timezone. | Lịch hẹn, lịch chạy theo vùng địa lý. |
| `Duration` | Khoảng thời gian theo giây/nanosecond. | Timeout, thời lượng xử lý, TTL dạng duration. |
| `Period` | Khoảng ngày/tháng/năm theo lịch. | Một tháng hợp đồng, một năm tuổi, chu kỳ theo ngày lịch. |

Không cộng `Duration.ofDays(1)` để thay thế mọi phép tính “ngày tiếp theo” theo lịch địa phương. Ngày có thể dài 23 hoặc 25 giờ khi chuyển DST. Với quy tắc lịch, dùng `LocalDate.plusDays(1)` hoặc phép tính dựa trên `ZonedDateTime` và ZoneId.

## 5. Timezone và Daylight Saving Time

Timezone mặc định của máy là một nguồn không xác định. Developer có thể chạy ở UTC, runner CI ở UTC, còn máy QA ở một timezone khác. Nếu code gọi `ZoneId.systemDefault()`, cùng một timestamp có thể được chuyển thành ngày khác hoặc làm thay đổi kết quả lọc dữ liệu.

### 5.1. Chỉ định timezone nghiệp vụ

```java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
Instant createdAt = clock.instant();
ZonedDateTime localCreatedAt = createdAt.atZone(businessZone);
LocalDate businessDate = localCreatedAt.toLocalDate();
```

Tên vùng như `Asia/Ho_Chi_Minh` biểu diễn bộ quy tắc timezone theo vùng. Dùng region ID thay vì hard-code offset `+07:00` nếu nghiệp vụ gắn với một vùng địa lý và cần quy tắc lịch sử.

### 5.2. DST tạo giờ không tồn tại hoặc bị lặp

Ở vùng có Daylight Saving Time, khi chuyển sang giờ mùa hè, một số giờ địa phương không tồn tại. Khi quay lại giờ chuẩn, một khoảng giờ có thể xuất hiện hai lần. Ví dụ một `LocalDateTime` như `02:30` có thể không ánh xạ được tới instant nào trong ngày chuyển DST, hoặc có hai instant hợp lệ.

Khi test lịch hẹn hoặc lịch chạy:

- Chọn timezone vùng cụ thể.
- Xác định cách xử lý giờ không tồn tại: từ chối, dịch tới giờ hợp lệ kế tiếp hay áp dụng chính sách nghiệp vụ khác.
- Xác định cách xử lý giờ bị lặp: chọn offset sớm, offset muộn hay yêu cầu người dùng chọn.
- Viết test cho cả ngày bình thường và ngày chuyển DST.
- Không giả định một ngày lịch luôn bằng 24 giờ.

### 5.3. Không thay timezone mặc định toàn JVM trong test song song

`TimeZone.setDefault()` và `ZoneId.systemDefault()` tác động tới trạng thái mặc định của JVM. Test thay đổi giá trị này có thể ảnh hưởng test khác đang chạy song song. Ưu tiên truyền `ZoneId` trực tiếp vào code cần timezone.

Nếu bắt buộc kiểm tra hành vi legacy phụ thuộc default timezone, chạy test trong process riêng hoặc khóa resource dùng chung, lưu giá trị cũ và khôi phục trong `finally`. Không chỉ khôi phục khi assertion pass.

## 6. Không dùng wall clock để chờ hoặc đo timeout

Timeout là khoảng thời gian, không phải thời điểm lịch. Trong Java, dùng `System.nanoTime()` để tính deadline:

```text
long timeoutNanos = Duration.ofSeconds(5).toNanos();
long deadline = System.nanoTime() + timeoutNanos;

while (System.nanoTime() < deadline) {
    if (conditionIsSatisfied()) {
        return;
    }
    // Chờ một khoảng ngắn có giới hạn trước lần kiểm tra kế tiếp.
}

throw new AssertionError("Condition was not satisfied before deadline");
```

Trong code production, bounded wait cần giới hạn cả thời gian mỗi lần gọi, poll interval và trạng thái lỗi kết thúc. Không dùng vòng lặp bận như ví dụ tối giản trên; thêm cơ chế chờ phù hợp hoặc dùng thư viện polling đã được dự án chuẩn hóa.

Không giả lập `System.nanoTime()` bằng cách thay wall clock. Hai nguồn có mục đích riêng. Với test scheduler, inject cả `Clock` và scheduler abstraction nếu cần điều khiển thời gian lịch lẫn tác vụ được lên lịch.

## 7. Thời gian trong database và hệ thống phân tán

Một ứng dụng có thể có nhiều nguồn thời gian: JVM, database, message broker, service khác và client browser. Các đồng hồ có thể lệch nhau. Nếu test so sánh timestamp tuyệt đối giữa các hệ thống, kết quả có thể thay đổi theo clock skew và độ trễ truyền dữ liệu.

### 7.1. Phân biệt thời gian do ứng dụng và database tạo

Nếu cột dùng `DEFAULT CURRENT_TIMESTAMP`, timestamp được database cấp. Inject `Clock` trong JVM không điều khiển được giá trị này. Test cần quyết định đang kiểm tra điều gì:

- Nếu kiểm tra logic nghiệp vụ của ứng dụng, truyền timestamp hoặc clock qua application layer.
- Nếu kiểm tra database default, xác minh giá trị được tạo bởi database nằm trong khoảng hợp lý quanh thời điểm thực thi.
- Nếu cần một thời điểm chính xác, ghi giá trị tường minh qua bind parameter thay vì dựa vào default.

Ví dụ kiểm tra database-generated timestamp với tolerance:

```java
import java.time.Instant;

import static org.junit.jupiter.api.Assertions.assertFalse;

// Đọc clock từ chính database đang được kiểm thử.
Instant beforeInsert = readDatabaseClock();
long id = insertRecordUsingDatabaseDefaultTimestamp();
Instant afterInsert = readDatabaseClock();

Instant createdAt = readCreatedAt(id);
assertFalse(createdAt.isBefore(beforeInsert.minusSeconds(1)));
assertFalse(createdAt.isAfter(afterInsert.plusSeconds(1)));
```

Đây chỉ là cách kiểm tra integration khi database clock là đối tượng cần kiểm thử. `readDatabaseClock()` phải truy vấn clock của cùng database, ví dụ PostgreSQL `SELECT clock_timestamp()`, và các thao tác phải có transaction boundary phù hợp với semantics của default timestamp. Tolerance phải dựa trên precision của cột và driver. Nếu kiểm thử business logic, tránh so sánh với đồng hồ máy thật theo cách này.

### 7.2. Semantics timestamp phụ thuộc DBMS

Không giả định mọi hàm thời gian database có cùng semantics. Ví dụ PostgreSQL phân biệt `CURRENT_TIMESTAMP`/`transaction_timestamp()` (thời điểm bắt đầu transaction) với `clock_timestamp()` (thời gian thực tại lúc gọi). Một transaction kéo dài có thể nhận cùng `CURRENT_TIMESTAMP` ở nhiều câu lệnh, trong khi `clock_timestamp()` tiếp tục thay đổi.

Khi test timestamp database, xác định rõ hàm đang dùng, timezone của session, kiểu cột (`timestamp with time zone` hay `timestamp without time zone`) và precision. Tránh dùng một expectation chung cho mọi DBMS.

### 7.3. Event ordering không nên dựa duy nhất vào timestamp

Hai service có thể ghi timestamp theo clock khác nhau; event đến muộn có thể mang timestamp sớm hơn event khác. Nếu cần thứ tự nhân quả, ưu tiên version, sequence do broker cấp, aggregate version hoặc correlation/causation ID thay vì so sánh timestamp wall clock giữa các máy.

### 7.4. Clock skew trong test phân tán

Nếu mục tiêu là kiểm tra khả năng chịu clock skew, mô phỏng skew rõ ràng qua clock abstraction của từng service. Không chỉnh đồng hồ host của runner. Test nên xác định mức skew, hướng lệch và kết quả mong đợi, sau đó ghi lại cấu hình của từng clock.

## 8. Scheduler và tác vụ chạy theo thời gian

Inject `Clock` vào logic xác định thời điểm chạy là bước đầu. Nhưng một scheduler thật có thể dùng timer của runtime hoặc OS; thay Clock không tự động làm scheduler chạy nhanh hơn.

### 8.1. Tách quyết định lịch khỏi cơ chế thực thi

Tách hai trách nhiệm:

- Logic quyết định “đã tới thời điểm chạy chưa?” sử dụng `Clock` được inject.
- Cơ chế thực thi/chờ tới thời điểm đó sử dụng scheduler hoặc timer abstraction.

Trong test, dùng scheduler có thể điều khiển để tiến thời gian và kích hoạt task theo cách xác định. Nếu test dùng executor thật, đặt timeout bounded và đồng bộ bằng latch/future/condition thay vì sleep cố định.

### 8.2. Không chờ cron thật trong unit test

Không cần chờ tới 00:00 để kiểm tra daily job. Test logic tính lần chạy tiếp theo bằng `Clock.fixed()` và timezone cụ thể. Tích hợp scheduler thật chỉ cần một số test smoke xác minh cấu hình trigger, không dùng làm cách kiểm tra mọi nhánh lịch.

### 8.3. Fake clock không điều khiển network timeout

Clock được inject trong ứng dụng không điều khiển timeout socket, DNS, TLS hoặc timer nội bộ của HTTP client. Những phần đó cần cấu hình timeout và test bằng công cụ tương ứng. Không kỳ vọng `clock.advance()` sẽ làm request mạng hết hạn ngay lập tức.

## 9. Kiểm soát static field, singleton và cache dùng chung

Static mutable field và singleton thường sống lâu hơn một test method. Nếu một test thay đổi chúng mà không khôi phục, test sau có thể nhận trạng thái cũ.

Ví dụ rủi ro:

```java
public final class FeatureFlags {
    public static boolean newCheckoutEnabled = false;
}
```

Test bật flag rồi quên reset:

```java
@Test
void enablesNewCheckout() {
    FeatureFlags.newCheckoutEnabled = true;
    // Assertion...
}
```

Test khác có thể chạy sau hoặc đồng thời và nhìn thấy flag đã bật. Thiết kế tốt hơn là truyền một cấu hình bất biến vào service:

```java
public record CheckoutConfig(boolean newCheckoutEnabled) {}

public final class CheckoutService {
    private final CheckoutConfig config;

    public CheckoutService(CheckoutConfig config) {
        this.config = config;
    }
}
```

Mỗi test tạo config riêng. Không cần thay đổi trạng thái JVM-wide.

### 9.1. Singleton có thể giữ cache hoặc dependency cũ

Singleton có thể giữ:

- Cache dữ liệu theo user/tenant.
- Feature flag đã đọc từ lần khởi tạo đầu tiên.
- Client kết nối tới endpoint của test trước.
- Clock hoặc timezone được tạo theo default lúc JVM khởi động.
- Registry/plugin được đăng ký một lần.

Nếu test thay cấu hình nhưng singleton không được tạo lại, test có thể dùng giá trị cũ. Ưu tiên instance scope rõ ràng và dependency injection. Nếu singleton là yêu cầu kiến trúc, cung cấp API reset/test fixture có phạm vi và bảo đảm không chạy đồng thời khi reset.

### 9.2. Cache phải có namespace và invalidation rõ

Cache test nên được phân vùng theo tenant/run ID khi chứa dữ liệu có thể thay đổi. Test cần kiểm tra cả cache hit/miss và invalidation nếu đó là hành vi cần bảo vệ. Không xóa cache toàn cục trong `@AfterEach` khi test khác đang dùng nó.

### 9.3. Static immutable không giống static mutable

Hằng số bất biến như `static final` với object thực sự immutable thường an toàn để chia sẻ. Nhưng `static final Map` vẫn có thể mutable nếu map không được bảo vệ. Xem xét khả năng thay đổi sâu của object, không chỉ modifier `final`.

## 10. System properties, environment variables và default locale

### 10.1. System properties là trạng thái toàn JVM

`System.setProperty()` thay đổi cấu hình cho mọi code trong JVM đọc cùng property. Nếu test phải thay đổi property, lưu giá trị cũ và khôi phục trong `finally`:

```java
String key = "app.feature.mode";
String previous = System.getProperty(key);

try {
    System.setProperty(key, "test");
    // Chạy code cần kiểm tra.
} finally {
    if (previous == null) {
        System.clearProperty(key);
    } else {
        System.setProperty(key, previous);
    }
}
```

Trong JUnit parallel execution, test cùng thay đổi property phải dùng cùng một resource lock hoặc được chạy tuần tự. Restore không đủ nếu hai test ghi cùng lúc.

```java
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

@ResourceLock(
    value = "jvm-system-properties",
    mode = ResourceAccessMode.READ_WRITE
)
class SystemPropertyTest {
    // Các test trong class cùng khóa resource này.
}
```

Mọi test khác truy cập cùng property cũng cần dùng cùng resource key nếu chạy trong cùng JUnit engine. Resource lock chỉ phối hợp giữa test tuân thủ cùng cơ chế; nó không khóa code bên ngoài test runner.

### 10.2. Environment variables nên được inject

Environment variables được process nhận khi khởi chạy. Java không cung cấp API công khai, portable để thay đổi environment variables của process hiện tại. Tránh dùng reflection để sửa cấu trúc nội bộ của `System.getenv()`.

Thay vì code đọc env trực tiếp ở mọi nơi:

```java
String endpoint = System.getenv("PAYMENT_ENDPOINT");
```

hãy đọc ở composition root rồi truyền vào config:

```java
import java.net.URI;

public record PaymentConfig(URI endpoint) {}
```

Unit test tạo `PaymentConfig` trực tiếp. Integration test cần kiểm tra env parsing thì khởi chạy process test với env được cấp trước, hoặc dùng abstraction `Environment` có thể thay thế.

### 10.3. Locale mặc định

Không dùng `String.format()` hoặc `NumberFormat.getInstance()` mà không chỉ định locale khi kết quả cần ổn định. Ví dụ:

```java
import java.text.NumberFormat;
import java.util.Locale;

String amount = NumberFormat
    .getNumberInstance(Locale.US)
    .format(1234.5);
```

Nếu test kiểm tra hiển thị theo ngôn ngữ người dùng, truyền locale mong đợi như `Locale.forLanguageTag("vi-VN")`. Không thay `Locale.setDefault()` cho cả JVM chỉ để một test có output mong muốn.

## 11. Randomness và dữ liệu test

Random data có thể làm test khó tái lập nếu seed không được ghi nhận. Ví dụ test tạo email ngẫu nhiên rồi fail, lần chạy sau không thể tạo lại đúng input.

### 11.1. Inject random generator

```java
import java.util.Random;

public final class ReferenceGenerator {
    private final Random random;

    public ReferenceGenerator(Random random) {
        this.random = random;
    }

    public String nextReference() {
        return "REF-" + random.nextInt(1_000_000);
    }
}
```

Test có thể dùng seed cố định:

```java
ReferenceGenerator generator = new ReferenceGenerator(new Random(1842L));
```

Seed cố định giúp tái lập chuỗi kết quả trong cùng implementation. Nếu nhiều test dùng chung một generator, thứ tự gọi vẫn ảnh hưởng kết quả; tạo generator riêng cho mỗi test.

### 11.2. Ghi seed khi dùng random có chủ đích

Nếu property-based test hoặc fuzz test chọn seed ngẫu nhiên, lưu seed trong report để chạy lại đúng trường hợp lỗi. Có thể tạo seed từ test run ID, nhưng cần log seed thực tế và cách tái sử dụng.

### 11.3. Không dùng random giả cho mục tiêu bảo mật

Test logic nghiệp vụ có thể inject `Random` seeded. Mã bảo mật cần `SecureRandom` và test không nên thay nó bằng RNG dự đoán được trong production path. Nếu cần test token/nonce, mock abstraction ở ranh giới phù hợp hoặc kiểm tra tính chất, không giảm độ an toàn của code thật.

## 12. Cô lập trạng thái trong JUnit lifecycle và chạy song song

Test nên tự tạo dữ liệu và dependency có thể thay đổi trong scope của test. `@BeforeEach` có thể tạo fixture mới; `@AfterEach` cleanup. Nhưng lifecycle annotation không tự động cô lập static field, system property, default locale hoặc database dùng chung.

### 12.1. Ưu tiên instance test và fixture mới

Với JUnit Jupiter, lifecycle mặc định `PER_METHOD` tạo test instance riêng cho từng test method. Điều này giúp cô lập instance field nhưng không reset static field, singleton hoặc external state. Nếu dùng `PER_CLASS`, các instance field được chia sẻ giữa method; cần reset state hoặc chỉ giữ dependency bất biến.

### 12.2. Reset trong finally/teardown

Nếu test buộc phải thay đổi global state, lưu snapshot trước khi thay đổi và khôi phục trong teardown luôn được gọi. Đảm bảo cleanup không bỏ qua khi setup hoặc assertion thất bại.

### 12.3. Khóa resource toàn cục

JUnit `@ResourceLock` có thể tuần tự hóa test cùng truy cập resource được đặt tên. Dùng cùng resource key cho system property, default timezone hoặc singleton cụ thể. Tránh khóa quá rộng vì sẽ làm giảm concurrency; nhưng cũng không giả định lock bảo vệ test không khai báo cùng key.

### 12.4. Chạy test độc lập để phát hiện phụ thuộc thứ tự

Kiểm tra test bằng các cách:

- Chạy riêng từng test.
- Chạy cả class theo thứ tự mặc định.
- Chạy suite với parallel execution bật.
- Chạy lại test thất bại trong process mới.
- Chạy test nhiều lần với cùng input/seed.

Nếu test chỉ pass khi chạy sau một test khác, có thể nó đang dựa vào trạng thái được test trước tạo ra. Nếu test chỉ fail song song, kiểm tra race condition và global mutable state.

## 13. JavaScript/TypeScript: fake timers và khôi phục global state

Trong test frontend hoặc Node.js, thời gian thường được đọc qua `Date`, `setTimeout`, `setInterval` và scheduler. Vitest/Jest có fake timers để kiểm soát những API này.

Ví dụ với Vitest:

```typescript
import { afterEach, expect, it, vi } from 'vitest';

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});

it('expires a session after the configured duration', () => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date('2026-12-11T00:00:00.000Z'));

  const session = createSession({ ttlMs: 60_000 });
  expect(session.isExpired()).toBe(false);

  vi.advanceTimersByTime(60_000);
  expect(session.isExpired()).toBe(true);
});
```

Fake timers và system time là trạng thái global trong môi trường test tương ứng. Luôn restore sau test và tránh chạy song song các test dùng fake timers trong cùng environment nếu runner không cô lập chúng. Không dùng fake timers một cách tràn lan trong test cần browser/network timer thật; chỉ fake những API nằm trong phạm vi mục tiêu.

`vi.setSystemTime()` thay thời gian được fake `Date` nhìn thấy, còn `vi.advanceTimersByTime()` tiến timer giả. Hai thao tác có mục đích khác nhau; test cần xác định đang kiểm tra timestamp hay callback được lên lịch.

## 14. Tài nguyên global khác cần kiểm soát

Ngoài time và state, các mặc định máy có thể làm test khác nhau:

| Tài nguyên | Rủi ro | Thực hành xác định |
|---|---|---|
| Default charset | Đọc/ghi file khác encoding. | Chỉ định UTF-8 rõ trong API file và fixture. |
| Current working directory | Đường dẫn tương đối trỏ tới nơi khác. | Dùng project root/config path rõ ràng. |
| Filesystem enumeration | Thứ tự file không được bảo đảm. | Sort danh sách trước khi assert hoặc xử lý. |
| Line ending | Windows dùng CRLF, Unix thường LF. | Chuẩn hóa nếu nội dung logic không phụ thuộc line ending. |
| Environment | Endpoint/feature flag khác giữa runner. | Inject config và ghi cấu hình không nhạy cảm vào evidence. |
| Process-wide cache | Test đọc giá trị từ lần chạy trước. | Cache instance riêng hoặc reset có ownership. |
| Port ngẫu nhiên | Port cố định bị chiếm khi chạy song song. | Bind port động và truyền địa chỉ thực tế. |
| PID/thread name | Thay đổi giữa các lần chạy. | Không dùng làm business assertion; chỉ dùng diagnostics. |

Không cố làm mọi thứ giống hệt mọi máy nếu không cần. Chỉ cố định các yếu tố ảnh hưởng tới hành vi đang kiểm thử; ghi lại những yếu tố còn lại để giải thích kết quả.

## 15. Chẩn đoán test phụ thuộc thời gian hoặc global state

| Triệu chứng | Nguyên nhân có thể có | Cách kiểm tra |
|---|---|---|
| Test hết hạn chỉ fail vào một số thời điểm trong ngày | Dùng wall clock thật hoặc timezone mặc định. | Tìm `now()`, `systemDefault()` và kiểm tra instant/zone được dùng. |
| Test pass trên máy cá nhân nhưng fail CI | Timezone, locale, env hoặc system property khác. | Ghi nhận runtime defaults và inject cấu hình rõ ràng. |
| Test fail gần nửa đêm/cuối tháng/cuối năm | Logic biên ngày hoặc tháng phụ thuộc thời điểm chạy. | Dùng fixed clock và test boundary cụ thể. |
| Test fail quanh ngày DST | Cộng duration thay vì tính theo lịch hoặc không xử lý giờ lặp/khuyết. | Test với ZoneId và các ngày chuyển DST. |
| Timestamp hai service lệch nhau | Clock skew hoặc nguồn thời gian khác nhau. | Xác định clock owner, tolerance và correlation/version. |
| Test pass riêng nhưng fail trong suite | Static field, singleton hoặc cache còn state. | Chạy theo thứ tự khác, reset state và kiểm tra ownership. |
| Test fail khi parallel | Global state bị ghi đồng thời. | Tách instance, dùng resource lock hoặc chạy process riêng. |
| Test dùng config cũ sau khi đổi property | Singleton/cache khởi tạo trước khi property thay đổi. | Inject config hoặc tạo lại instance đúng scope. |
| Random test không tái lập | Seed không được ghi nhận hoặc RNG dùng chung. | Log seed và tạo generator riêng theo test. |
| File test khác giữa Windows và Linux | Encoding, line ending hoặc thứ tự filesystem. | Chỉ định UTF-8, chuẩn hóa line ending và sort. |

Khi điều tra, ghi nhận instant UTC, ZoneId, locale, seed, test run ID, worker ID và config key không nhạy cảm. Không ghi credential hoặc toàn bộ environment vào log.

## 16. Checklist review tính xác định

### Thời gian

- [ ] Code nghiệp vụ nhận `Clock` hoặc time provider qua dependency injection.
- [ ] Test dùng `Clock.fixed()` hoặc clock điều chỉnh riêng cho test.
- [ ] Biên trước/tại/sau thời hạn được kiểm tra rõ.
- [ ] Timezone nghiệp vụ được chỉ định bằng `ZoneId`.
- [ ] Test DST, ngày cuối tháng/năm và leap day khi có liên quan.
- [ ] Timeout/duration dùng monotonic clock.
- [ ] Scheduler và timer có abstraction điều khiển được khi cần.
- [ ] Không thay đồng hồ hệ điều hành hoặc default timezone của runner.

### Global state và cấu hình

- [ ] Không có static mutable state không được quản lý.
- [ ] Singleton/cache có scope, invalidation và reset rõ ràng.
- [ ] System properties được inject hoặc khóa/restore an toàn.
- [ ] Environment variables được cấp trước khi process chạy hoặc bọc trong config abstraction.
- [ ] Locale, charset, working directory và filesystem order được chỉ định khi cần.
- [ ] Random generator được inject; seed được ghi lại khi test cần tái lập.

### Parallel và CI

- [ ] Test không phụ thuộc thứ tự chạy.
- [ ] Test song song không ghi cùng global resource ngoài kiểm soát.
- [ ] Resource lock dùng chung key cho các test truy cập cùng tài nguyên.
- [ ] Cleanup chạy khi test pass, fail hoặc bị interrupt.
- [ ] CI ghi nhận timezone, JDK/runtime version và config không nhạy cảm.
- [ ] Có chạy test riêng, suite và parallel để phát hiện state leakage.

## 17. Duy trì tính xác định trong CI/CD

CI nên ghi nhận các yếu tố môi trường ảnh hưởng tới test: runtime version, timezone cấu hình, locale, database version, test profile và seed khi có random. Chỉ ghi thông tin cần thiết, không dump secret hoặc toàn bộ environment.

Khi test flaky, không bắt đầu bằng cách tăng timeout hoặc retry. Trước tiên phân loại nguồn biến thiên: thời gian lịch, monotonic timeout, timezone/DST, clock database, scheduler, global mutable state, config hoặc random. Tạo một test tái hiện với clock cố định hoặc state cô lập để chứng minh nguyên nhân.

Khi thay đổi logic ngày giờ, thêm test boundary. Khi thêm singleton/cache hoặc system property, xác định owner, scope, reset và tương tác với parallel execution. Khi nâng JDK, browser hoặc DBMS, kiểm tra lại timezone database, locale, timestamp precision và semantics của hàm thời gian.

Test xác định không phụ thuộc vào giờ hiện tại của máy hay trạng thái còn sót từ test khác. Inject clock, chọn timezone rõ ràng, dùng monotonic time cho duration và quản lý global state theo scope giúp kết quả có thể tái lập, chẩn đoán và tin cậy trong CI/CD.
