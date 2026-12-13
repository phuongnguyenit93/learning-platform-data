# Kiểm soát thời gian bằng Clock thay vì phụ thuộc đồng hồ hệ thống

## 1. Vì sao thời gian là một phụ thuộc bên ngoài?

Hãy tưởng tượng một dịch vụ phát mã truy cập có thời hạn 15 phút. Khi người dùng nhận mã, hệ thống ghi thời điểm phát và thời điểm hết hạn; khi kiểm tra mã, hệ thống so sánh giờ hiện tại với hạn sử dụng.

Một phiên bản dễ viết nhưng khó kiểm thử:

~~~java
final class AccessGrantService {
    boolean isExpired(Instant expiresAt) {
        return !Instant.now().isBefore(expiresAt);
    }
}
~~~

Bài test muốn chứng minh điều gì xảy ra **đúng tại giây hoặc nano-giây hết hạn**. Nhưng `Instant.now()` ở trên luôn lấy thời gian thực của JVM, nên test không kiểm soát được giá trị:

- Test cần đợi thời gian trôi qua, chạy chậm hoặc thất thường.
- Kết quả có thể thay đổi giữa lúc tạo fixture và lúc gọi SUT.
- Test chạy được ở IDE nhưng thất bại trên CI nếu máy bận hoặc đổi giờ hệ thống.
- Các ca sát ranh giới có thể bị bỏ qua vì khó dựng thời điểm chính xác.
- Khi code dùng `LocalDate.now()` với múi giờ mặc định, hai máy ở múi giờ khác nhau còn có thể tính **ngày nghiệp vụ khác nhau**.

**Thời gian hiện tại là một đầu vào của thuật toán**, dù nó thường bị ẩn trong lời gọi static. Java cung cấp `java.time.Clock` để biến đầu vào đó thành một **phụ thuộc có thể inject**.

~~~java
final class AccessGrantService {
    private final Clock clock;

    AccessGrantService(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
~~~

Trong production, truyền `Clock.systemUTC()`. Trong test, truyền `Clock.fixed(...)`. Cùng một logic thật được kiểm tra dưới bất kỳ thời điểm nào **không cần sleep và không cần mock static**.

Bài thuộc chương **Phụ thuộc bên ngoài** của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**. Module thực hành sử dụng test double và Mockito để cô lập phụ thuộc trong unit test Java, từ stubbing, argument matcher đến `verify` và `ArgumentCaptor`; phân biệt mock, stub, fake, spy, biết kiểm thử tương tác vừa đủ và tránh làm test dễ vỡ trước refactor. Chủ đề trực tiếp của bài là **kiểm soát thời gian bằng Clock thay vì phụ thuộc đồng hồ hệ thống**.

Sau bài học, bạn sẽ:

1. Phân biệt đồng hồ hệ thống với một `Clock` được inject.
2. Sử dụng `Clock.systemUTC()`, `Clock.fixed()`, `Clock.offset()`, `Clock.withZone()` và hiểu giới hạn `Clock.tick()`.
3. Viết unit test cho thời hạn **trước, đúng tại và sau** điểm hết hạn.
4. Phân biệt `Instant`, `LocalDate` và `ZonedDateTime` khi cần vùng thời gian.
5. Dùng Mockito mock **cổng I/O khác**, giữ `Clock.fixed` là implementation thật và SUT thật.
6. Nhận diện lỗi do nhiều lần đọc đồng hồ, clock drift, mutable clock dùng chung và thời gian bất đồng bộ.
7. Biết khi nào cần `System.nanoTime()` hoặc scheduler test thay vì chỉ inject `Clock`.

## 2. Java Clock đóng vai trò gì?

`java.time.Clock` là một abstraction cho **nguồn thời gian hiện tại** và múi giờ đi kèm. Nó có các API cốt lõi:

~~~java
Clock clock = Clock.systemUTC();

Instant timestamp = clock.instant();
ZoneId zone = clock.getZone();

LocalDate today = LocalDate.now(clock);
ZonedDateTime nowInZone = ZonedDateTime.now(clock);
~~~

Trong ứng dụng, SUT **không tự quyết định** clock nào được sử dụng. SUT nhận clock qua constructor:

~~~java
final class ExpirationPolicy {
    private final Clock clock;

    ExpirationPolicy(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    boolean expiredAtOrAfter(Instant deadline) {
        return !clock.instant().isBefore(deadline);
    }
}
~~~

Trong test:

~~~java
Instant testNow = Instant.parse("2030-05-01T10:00:00Z");

Clock fixedClock =
        Clock.fixed(testNow, ZoneOffset.UTC);

ExpirationPolicy policy = new ExpirationPolicy(fixedClock);
~~~

Lúc này, `clock.instant()` luôn trả `2030-05-01T10:00:00Z`, bất kể test chạy trên máy nào hay mất bao lâu. Ta loại bỏ một phụ thuộc không xác định, nhưng **không phải thay chính SUT bằng mock**.

### 2.1. Clock và test double

`Clock.fixed(...)` là một **implementation thật của Clock với thời gian cố định**, do JDK cung cấp. Trong thực hành kiểm thử, nó đóng vai trò **nguồn thời gian kiểm soát được**, tương tự stub. Nó thường đơn giản hơn:

~~~java
Clock clock = mock(Clock.class);
when(clock.instant()).thenReturn(testNow);
~~~

Mock `Clock` bằng Mockito vẫn có thể dùng trong ca đặc biệt, nhưng thông thường không cần thiết. Với Mockito mock, `getZone()` chưa stub có thể trả `null`, khiến những lời gọi `LocalDate.now(clock)` hoặc `ZonedDateTime.now(clock)` gặp lỗi; `Clock.fixed` đã có cả instant và zone hợp lệ.

### 2.2. Thời gian hiện tại không đồng nhất với độ dài đã trôi qua

`Clock` biểu diễn **wall-clock time**: thời điểm trên dòng thời gian lịch. Đồng hồ hệ thống có thể được đồng bộ, điều chỉnh hoặc thay đổi. Nó không phải một nguồn đo khoảng thời gian đơn điệu (*monotonic*).

- Cần “mã hết hạn lúc nào?” → dùng `Instant` và `Clock`.
- Cần “tác vụ mất bao nhiêu nanosecond để chạy?” → thông thường dùng hiệu `System.nanoTime()`, không lấy hiệu hai lần `Instant.now()`.

Một phép đo hiệu năng ngắn dùng `System.nanoTime()` **không** cần giả lập thành calendar time. Các unit test muốn kiểm soát timeout hoặc lịch chạy còn có thể cần một abstraction scheduler/ticker riêng.

## 3. So sánh các nguồn Clock thường dùng

| Cách tạo | Tính chất | Phù hợp |
| --- | --- | --- |
| `Clock.systemUTC()` | Đọc đồng hồ hệ thống, múi giờ UTC | Nguồn thời gian production mặc định cho dữ liệu thời điểm |
| `Clock.system(zone)` | Đọc đồng hồ hệ thống, zone đã chọn | Nghiệp vụ có vùng thời gian cụ thể |
| `Clock.systemDefaultZone()` | Dựa vào múi giờ mặc định của host | Chỉ khi đó thực sự là chính sách; thường không nên giấu phụ thuộc này |
| `Clock.fixed(instant, zone)` | Trả cùng một instant trên mọi lần đọc | Unit test ổn định, kiểm tra ranh giới |
| `Clock.offset(base, duration)` | Trả thời gian của base clock cộng một khoảng | Mô phỏng một thời điểm khác mà không chờ |
| `Clock.tick(base, duration)` | Làm tròn xuống các mốc tick | Bài toán cần độ phân giải được quy định, nhưng không phải scheduler |
| `clock.withZone(zone)` | Clock mới với zone khác | Dùng cùng thời điểm trong ngữ cảnh vùng khác |

Ví dụ:

~~~java
Instant t0 = Instant.parse("2030-05-01T10:00:00Z");

Clock fixed = Clock.fixed(t0, ZoneOffset.UTC);

Clock fifteenMinutesLater =
        Clock.offset(fixed, Duration.ofMinutes(15));

assertEquals(t0, fixed.instant());
assertEquals(
        Instant.parse("2030-05-01T10:15:00Z"),
        fifteenMinutesLater.instant());
~~~

`Clock.offset` **không thay đổi** object `fixed` ban đầu. Nó tạo clock mới lấy thời điểm của clock nền cộng offset. Nếu nền là `Clock.fixed`, clock offset cũng trả một thời điểm không đổi.

### 3.1. Cẩn thận với tick

~~~java
Clock minutes = Clock.tick(
        Clock.systemUTC(),
        Duration.ofMinutes(1));
~~~

`minutes.instant()` được làm tròn về mốc phút theo tick. Nếu một chính sách hết hạn cần chính xác đến millisecond/nanosecond, clock tick theo phút có thể che hoặc làm lệch điểm ranh giới. `Clock.tick` **không kích hoạt tác vụ theo phút**, cũng không đảm bảo kiểm soát được thread hay scheduler.

## 4. Từ code gọi Instant.now() trực tiếp sang constructor injection

### 4.1. Thiết kế gắn chặt với đồng hồ máy

~~~java
final class CouponService {
    boolean isUsable(Instant expiration) {
        return Instant.now().isBefore(expiration);
    }
}
~~~

Nhược điểm:

- Input “thời gian hiện tại” bị ẩn.
- Test có thể đọc `Instant.now()` trước khi chạy SUT, tạo lệch vài microsecond.
- Muốn test mốc cuối phải chờ thời gian trôi hoặc mock static.
- Không thể dễ dàng tái hiện lỗi xảy ra ở một timestamp trong production.

### 4.2. Thiết kế đưa Clock qua constructor

~~~java
final class CouponService {
    private final Clock clock;

    CouponService(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    boolean isUsable(Instant expiration) {
        return clock.instant().isBefore(expiration);
    }
}
~~~

Production:

~~~java
CouponService service =
        new CouponService(Clock.systemUTC());
~~~

Unit test:

~~~java
Instant now = Instant.parse("2030-05-01T10:00:00Z");
Clock fixed = Clock.fixed(now, ZoneOffset.UTC);

CouponService service = new CouponService(fixed);

assertTrue(
        service.isUsable(
                Instant.parse("2030-05-01T10:00:01Z")));

assertFalse(
        service.isUsable(
                Instant.parse("2030-05-01T10:00:00Z")));
~~~

Trong bài, ta định nghĩa **hết hạn ngay tại timestamp expiration**:

\[
\text{active}(t) \iff t < \text{expiresAt}
\]

Tại `t == expiresAt`, mã **không còn hiệu lực**. Nếu nghiệp vụ chọn quy tắc khác (ví dụ hạn dùng bao gồm cả mốc cuối), hãy định nghĩa và test rõ; không đoán dựa vào tên method.

## 5. Quy tắc quan trọng: thời điểm và lịch dân sự không phải một

`Instant` biểu diễn **một thời điểm tuyệt đối** trên timeline UTC; nó phù hợp cho:

- Thời điểm tạo/ghi sự kiện.
- Hạn token hoặc mã truy cập.
- Mốc retry, thời điểm ghi audit.
- So sánh trước/sau giữa các hệ thống ở nhiều múi giờ.

`LocalDate`, `LocalTime`, `ZonedDateTime` phù hợp khi quy tắc cần **lịch địa phương** như “hết hạn vào cuối ngày làm việc theo múi giờ của khách hàng”.

Ví dụ một instant cụ thể:

~~~java
Instant instant =
        Instant.parse("2030-05-01T23:30:00Z");

Clock utc = Clock.fixed(instant, ZoneOffset.UTC);

Clock hcm = Clock.fixed(
        instant, ZoneId.of("Asia/Ho_Chi_Minh"));

assertEquals(
        LocalDate.of(2030, 5, 1),
        LocalDate.now(utc));

assertEquals(
        LocalDate.of(2030, 5, 2),
        LocalDate.now(hcm));
~~~

Đó là **cùng một instant**, nhưng là ngày 1/5 theo UTC và ngày 2/5 tại Việt Nam.

Không dùng `LocalDate.now()` trần nếu thời hạn nghiệp vụ dựa vào một múi giờ được chỉ định. Với date/time logic, **zone là một phần của input**, không phải cấu hình vô hình của laptop người chạy test.

### 5.1. Đổi zone không làm dịch chuyển Instant

~~~java
Instant t = Instant.parse("2030-05-01T23:30:00Z");
Clock utc = Clock.fixed(t, ZoneOffset.UTC);
Clock vietnam = utc.withZone(
        ZoneId.of("Asia/Ho_Chi_Minh"));

assertEquals(utc.instant(), vietnam.instant());
assertNotEquals(
        LocalDate.now(utc),
        LocalDate.now(vietnam));
~~~

`withZone` đổi cách diễn giải calendar tại cùng instant, không cộng 7 giờ vào `Instant` của clock. Đừng nhầm điều này với `Clock.offset(clock, Duration.ofHours(7))`: offset sẽ **thay đổi chính timestamp** và là phép toán khác.

### 5.2. DST, giờ không tồn tại hoặc lặp lại

Ở một số múi giờ có giờ mùa hè (*daylight saving time*), một `LocalDateTime` có thể:

- Không tồn tại khi đồng hồ nhảy tới.
- Xuất hiện hai lần khi đồng hồ lùi lại.

Với nghiệp vụ “mở cửa lúc 09:00 theo múi giờ Europe/Berlin”, cần `ZoneId` và chính sách xử lý giờ bất thường. Không tự cộng `Duration.ofHours(24)` rồi mặc định tương đương **một ngày lịch** qua mọi lần đổi DST.

## 6. Bài toán xuyên suốt: phát và kiểm tra quyền truy cập tạm thời

Một hệ thống cấp quyền tải tài liệu trong thời hạn nhất định. Mỗi quyền truy cập là một `Grant` có:

- `grantId` — ID cố định do caller cấp, tránh phải mock UUID generator trong bài.
- `subject` — người hoặc tài nguyên được cấp quyền.
- `issuedAt` — thời điểm phát quyền, lấy từ `Clock`.
- `expiresAt` — thời điểm hết hạn, bằng `issuedAt + validity`.

Các quy tắc nghiệp vụ:

1. `grantId` và `subject` phải là chuỗi không rỗng.
2. `validity` phải dương.
3. Một lần phát quyền đọc đồng hồ để tạo `issuedAt` và `expiresAt` **từ cùng mốc**, tránh lệch do đọc giờ nhiều lần.
4. `GrantStore.save(grant)` lưu quyền đã tạo; mock store trong unit test để không chạm database.
5. Khi tra cứu một grant không tồn tại, trả `NOT_FOUND`.
6. Grant tồn tại là `ACTIVE` khi `now < expiresAt`.
7. Grant là `EXPIRED` **ngay tại** `now == expiresAt` hoặc sau đó.

~~~mermaid
flowchart TD
    A["GrantService.issue"] --> B{"Input hợp lệ?"}
    B -- "Không" --> C["IllegalArgumentException"]
    B -- "Có" --> D["clock.instant() một lần"]
    D --> E["expiresAt = issuedAt + validity"]
    E --> F["GrantStore.save(grant)"]
    F --> G["Trả Grant"]

    H["GrantService.state(id)"] --> I["GrantStore.findById"]
    I --> J{"Tồn tại?"}
    J -- "Không" --> K["NOT_FOUND"]
    J -- "Có" --> L["clock.instant()"]
    L --> M{"now < expiresAt?"}
    M -- "Có" --> N["ACTIVE"]
    M -- "Không" --> O["EXPIRED"]
~~~

Chúng ta **giữ `GrantService` là SUT thật**, inject một `Clock.fixed` hoặc `Clock.offset` từ JDK, và mock **`GrantStore`** bằng Mockito. Đó là cách module kết hợp **test double** và **dependency injection** mà không biến nguồn thời gian thành mock Mockito phức tạp.

## 7. Mã Java 17 đầy đủ cho GrantService

Đặt trong `src/main/java/com/example/grants/GrantService.java`:

~~~java
package com.example.grants;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.Optional;

public final class GrantService {
    private final GrantStore store;
    private final Clock clock;

    public GrantService(GrantStore store, Clock clock) {
        this.store = Objects.requireNonNull(store);
        this.clock = Objects.requireNonNull(clock);
    }

    public Grant issue(
            String grantId, String subject, Duration validity) {

        if (grantId == null || grantId.isBlank()
                || subject == null || subject.isBlank()
                || validity == null
                || validity.isZero() || validity.isNegative()) {
            throw new IllegalArgumentException(
                    "Grant data and validity must be valid");
        }

        // Đọc thời gian đúng một lần cho một quyết định phát quyền.
        Instant issuedAt = clock.instant();
        Instant expiresAt = issuedAt.plus(validity);

        Grant grant = new Grant(
                grantId, subject, issuedAt, expiresAt);

        store.save(grant);
        return grant;
    }

    public GrantState state(String grantId) {
        if (grantId == null || grantId.isBlank()) {
            throw new IllegalArgumentException(
                    "Grant ID must not be blank");
        }

        Optional<Grant> found = store.findById(grantId);

        if (found.isEmpty()) {
            return GrantState.NOT_FOUND;
        }

        Instant now = clock.instant();
        Instant expiresAt = found.get().expiresAt();

        // Hết hạn đúng tại expiresAt.
        return now.isBefore(expiresAt)
                ? GrantState.ACTIVE
                : GrantState.EXPIRED;
    }
}

record Grant(
        String grantId,
        String subject,
        Instant issuedAt,
        Instant expiresAt) {}

enum GrantState {
    ACTIVE,
    EXPIRED,
    NOT_FOUND
}

interface GrantStore {
    void save(Grant grant);
    Optional<Grant> findById(String grantId);
}
~~~

Lớp có constructor injection rõ ràng: một cổng lưu dữ liệu và một nguồn thời gian. Test có thể thay chúng **độc lập**:

- `GrantStore` là Mockito mock để stub dữ liệu và verify tác động `save`.
- `Clock` là clock cố định từ JDK; không cần `when(clock.instant())`.
- `GrantService` chạy thật để kiểm tra validation, tạo deadline và logic hết hạn.

### 7.1. Đọc Clock một lần khi phát quyền

Nếu viết:

~~~java
Instant issuedAt = clock.instant();
Instant expiresAt =
        clock.instant().plus(Duration.ofMinutes(15));
~~~

hai mốc có thể chênh nhau vì thời gian đã trôi giữa hai lời gọi. Khi test với `Clock.fixed`, bug có thể tạm bị che vì cả hai lần đọc cùng trả một instant.

Cách tốt hơn:

~~~java
Instant issuedAt = clock.instant();
Instant expiresAt =
        issuedAt.plus(Duration.ofMinutes(15));
~~~

Khi đó invariant `expiresAt - issuedAt == validity` luôn đúng miễn các giá trị và phép cộng hợp lệ.

**Không dùng `verify(clock, times(1)).instant()` chỉ để bảo vệ việc gọi đúng một lần** trong mọi test. Đây là chi tiết implementation. Nếu yêu cầu là hai timestamp phải nhất quán, assert **quan hệ dữ liệu** thay vì ràng buộc mọi lời gọi vào một API cụ thể.

### 7.2. Tính deadline bằng Duration

`Instant.plus(Duration)` làm việc trên timeline với đơn vị thời gian chính xác; phù hợp với “hiệu lực 15 phút kể từ lúc phát”.

Nếu nghiệp vụ nói “đến 23:59:59 theo ngày địa phương”, phải giải thích vùng và quy tắc ngày lịch, không chỉ cộng 24 giờ tùy tiện.

### 7.3. Kiểm tra kết quả của kho lưu trữ

Phương thức `state` trả `NOT_FOUND` nếu `store.findById` trả `Optional.empty()`. Chỉ khi tìm thấy grant mới đọc giờ để quyết định active/expired.

Ở unit test, cần stub `store.findById("G-1")` với grant đã biết để tránh phụ thuộc vào default answer của mock.

## 8. Cấu hình Gradle, JUnit Jupiter và Mockito

Bài dùng Java 17. `build.gradle` minh họa theo Groovy DSL:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

Đây là **bộ phiên bản cố định cho ví dụ học tập**, không khẳng định bản mới nhất. Nếu dự án đã dùng Spring Boot BOM, hãy để hệ quản lý dependency của dự án điều phối Mockito/JUnit phù hợp.

Cấu trúc tệp:

~~~text
src/
├── main/java/com/example/grants/
│   └── GrantService.java
└── test/java/com/example/grants/
    └── GrantServiceTest.java
~~~

Chạy đúng lớp test:

~~~powershell
# Windows PowerShell
.\gradlew.bat test --tests "com.example.grants.GrantServiceTest"
~~~

~~~bash
# macOS/Linux
./gradlew test --tests 'com.example.grants.GrantServiceTest'
~~~

Không cần đợi thật 15 phút, thay đổi đồng hồ máy, kết nối database hay dùng mạng.

## 9. Bộ unit test đầy đủ với Clock.fixed

Tạo `src/test/java/com/example/grants/GrantServiceTest.java`:

~~~java
package com.example.grants;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class GrantServiceTest {
    @Mock GrantStore store;

    private static final Instant START =
            Instant.parse("2030-05-01T10:00:00Z");

    private Clock at(String timestamp) {
        return Clock.fixed(
                Instant.parse(timestamp),
                ZoneOffset.UTC);
    }

    private Grant existingGrant() {
        return new Grant(
                "G-1",
                "alice",
                START,
                START.plus(Duration.ofMinutes(15)));
    }

    @Test
    void createsGrantWithExactDeadline() {
        GrantService service =
                new GrantService(store, at(
                        "2030-05-01T10:00:00Z"));

        Grant result = service.issue(
                "G-1", "alice", Duration.ofMinutes(15));

        Grant expected = existingGrant();

        assertEquals(expected, result);
        assertEquals(
                Duration.ofMinutes(15),
                Duration.between(
                        result.issuedAt(), result.expiresAt()));

        verify(store).save(expected);
    }

    @Test
    void remainsActiveOneNanosecondBeforeDeadline() {
        when(store.findById("G-1"))
                .thenReturn(Optional.of(existingGrant()));

        GrantService service =
                new GrantService(store, at(
                        "2030-05-01T10:14:59.999999999Z"));

        assertEquals(
                GrantState.ACTIVE,
                service.state("G-1"));

        verify(store).findById("G-1");
    }

    @Test
    void expiresAtTheExactDeadline() {
        when(store.findById("G-1"))
                .thenReturn(Optional.of(existingGrant()));

        GrantService service =
                new GrantService(store, at(
                        "2030-05-01T10:15:00Z"));

        assertEquals(
                GrantState.EXPIRED,
                service.state("G-1"));
    }

    @Test
    void remainsExpiredAfterTheDeadline() {
        when(store.findById("G-1"))
                .thenReturn(Optional.of(existingGrant()));

        GrantService service =
                new GrantService(store, at(
                        "2030-05-01T10:15:00.000000001Z"));

        assertEquals(
                GrantState.EXPIRED,
                service.state("G-1"));
    }

    @Test
    void returnsNotFoundWhenStoreHasNoGrant() {
        when(store.findById("UNKNOWN"))
                .thenReturn(Optional.empty());

        GrantService service =
                new GrantService(store, at(
                        "2030-05-01T10:00:00Z"));

        assertEquals(
                GrantState.NOT_FOUND,
                service.state("UNKNOWN"));

        verify(store).findById("UNKNOWN");
    }

    @Test
    void rejectsInvalidIssueRequestWithoutWriting() {
        GrantService service =
                new GrantService(store, at(
                        "2030-05-01T10:00:00Z"));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.issue(
                        " ", "alice", Duration.ofMinutes(15)));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.issue(
                        "G-1", "alice", Duration.ZERO));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.issue(
                        "G-1", "alice", Duration.ofSeconds(-1)));

        verifyNoInteractions(store);
    }

    @Test
    void offsetClockSimulatesLaterTimeWithoutSleeping() {
        Clock firstMoment =
                Clock.fixed(START, ZoneOffset.UTC);

        GrantService atIssueTime =
                new GrantService(store, firstMoment);

        Grant created = atIssueTime.issue(
                "G-1", "alice", Duration.ofMinutes(15));

        when(store.findById("G-1"))
                .thenReturn(Optional.of(created));

        Clock later =
                Clock.offset(firstMoment, Duration.ofMinutes(16));

        GrantService atLaterTime =
                new GrantService(store, later);

        assertEquals(
                GrantState.EXPIRED,
                atLaterTime.state("G-1"));

        verify(store).save(created);
        verify(store).findById("G-1");
    }
}
~~~

### 9.1. Kết quả của ba mốc quan trọng

| Thời điểm mock clock | `expiresAt` | Kết quả |
| --- | --- | --- |
| `2030-05-01T10:14:59.999999999Z` | `10:15:00Z` | `ACTIVE` |
| `2030-05-01T10:15:00Z` | `10:15:00Z` | `EXPIRED` |
| `2030-05-01T10:15:00.000000001Z` | `10:15:00Z` | `EXPIRED` |

Khi test với `Clock.fixed`, bạn **không cần đánh cược vào độ phân giải hoặc tốc độ chạy test** để tiếp cận chính xác mốc hết hạn.

### 9.2. Mockito vẫn phục vụ mục đích của module

Trong các test trên:

~~~java
when(store.findById("G-1"))
        .thenReturn(Optional.of(existingGrant()));
~~~

là **stubbing của dependency database**; còn:

~~~java
verify(store).save(expected);
~~~

là **verification về tác động lưu dữ liệu**.

Ngược lại, `Clock.fixed` chỉ cung cấp thời gian. Chúng ta không cần `verify(clock).instant()` hoặc `MockedStatic<Instant>`. Đây là ví dụ kiểm thử tương tác vừa đủ: bảo vệ kết quả và hoạt động ngoài có ý nghĩa, không sao chép mọi lời gọi nội bộ.

### 9.3. Không tự động stub mọi thứ ở @BeforeEach

Một test validation từ chối request trước khi gọi store. Nếu luôn khai báo stubbing `store.findById` trong setup chung, `MockitoExtension` với strict stubbing có thể báo `UnnecessaryStubbingException`.

Nên tạo `Clock.fixed` và SUT theo từng kịch bản, đặt `when(...)` đúng ở test cần nó, không cần `lenient()` đại trà.

## 10. Mô phỏng đồng hồ tiến lên mà không dùng Thread.sleep

Một anti-pattern là:

~~~java
GrantService service =
        new GrantService(store, Clock.systemUTC());

Grant grant = service.issue(
        "G-1", "alice", Duration.ofMillis(100));

Thread.sleep(150); // Chậm và có thể flaky.

assertEquals(
        GrantState.EXPIRED,
        service.state("G-1"));
~~~

Ngay cả khi thường pass, test vẫn phụ thuộc vào lịch CPU, timer, CI và khả năng bị gián đoạn. Với một mốc hết hạn, **chủ đích chỉ là mô phỏng hai thời điểm khác nhau**, không phải kiểm tra cơ chế scheduler thật.

Cách tốt hơn:

~~~java
Instant start = Instant.parse("2030-05-01T10:00:00Z");
Clock atStart = Clock.fixed(start, ZoneOffset.UTC);
Clock atLater = Clock.offset(
        atStart, Duration.ofMinutes(16));

GrantService issueService =
        new GrantService(store, atStart);

GrantService checkService =
        new GrantService(store, atLater);
~~~

Hai service dùng **cùng logic**, chỉ khác nguồn thời gian. Test đưa grant đã issue vào stub `store.findById` rồi gọi check; không cần đợi 16 phút.

### 10.1. Khi muốn tiến thời gian trong cùng một SUT instance

Có kịch bản cần một đối tượng SUT duy nhất, chẳng hạn cache hoặc session giữ state nội bộ. Khi ấy bạn có thể tạo một **Clock có thể điều chỉnh trong test**:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

final class AdjustableClock extends Clock {
    private final AtomicReference<Instant> instant;
    private final ZoneId zone;

    AdjustableClock(Instant initial) {
        this(new AtomicReference<>(initial), ZoneOffset.UTC);
    }

    private AdjustableClock(
            AtomicReference<Instant> sharedTime,
            ZoneId zone) {
        this.instant = sharedTime;
        this.zone = Objects.requireNonNull(zone);
    }

    void advance(Duration amount) {
        instant.updateAndGet(old -> old.plus(amount));
    }

    @Override
    public Instant instant() {
        return instant.get();
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        return new AdjustableClock(
                instant, Objects.requireNonNull(newZone));
    }
}
~~~

Lớp này là fixture minh họa; đặt trong mã test với các import đã cho, không dùng làm singleton production.

Dùng trong test:

~~~java
AdjustableClock clock = new AdjustableClock(
        Instant.parse("2030-05-01T10:00:00Z"));

GrantService service = new GrantService(store, clock);

Grant grant = service.issue(
        "G-1", "alice", Duration.ofMinutes(15));

when(store.findById("G-1"))
        .thenReturn(Optional.of(grant));

clock.advance(Duration.ofMinutes(14));
assertEquals(GrantState.ACTIVE, service.state("G-1"));

clock.advance(Duration.ofMinutes(1));
assertEquals(GrantState.EXPIRED, service.state("G-1"));
~~~

**Điểm cần nhớ:** `AdjustableClock` là **fixture có mutable state**, không phải clock production. Hãy tạo **mới cho từng test**, không để static singleton rồi reset qua lại. `AtomicReference` bảo vệ cập nhật instant trong ví dụ, nhưng không làm toàn bộ quy trình nhiều phụ thuộc tự trở nên an toàn khi chạy song song.

### 10.2. Không cần AdjustableClock cho mọi bài

Nếu mục đích chỉ là kiểm tra một nhánh tại timestamp cụ thể, `Clock.fixed` là lựa chọn đơn giản, rõ ràng nhất. Chỉ tạo mutable clock khi **một kịch bản thật sự yêu cầu thời gian thay đổi trong vòng đời của cùng SUT**.

## 11. Spring Boot: cấu hình Clock làm bean

Một ứng dụng Spring có thể quản lý `Clock` dưới dạng bean:

~~~java
@Configuration(proxyBeanMethods = false)
class TimeConfiguration {
    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }
}
~~~

Service được Spring khởi tạo nhận `Clock` bằng constructor injection:

~~~java
@Service
class GrantApplicationService {
    private final Clock clock;

    GrantApplicationService(Clock clock) {
        this.clock = clock;
    }

    Instant now() {
        return clock.instant();
    }
}
~~~

Trong unit test **không cần mở Spring Context**:

~~~java
Clock fixed = Clock.fixed(
        Instant.parse("2030-05-01T10:00:00Z"),
        ZoneOffset.UTC);

GrantApplicationService service =
        new GrantApplicationService(fixed);

assertEquals(
        Instant.parse("2030-05-01T10:00:00Z"),
        service.now());
~~~

Nếu thực sự cần Spring TestContext để kiểm tra wiring, có thể cung cấp một bean `Clock.fixed` dành cho test bằng test configuration phù hợp với phiên bản Spring đang dùng. Không cần mock static `Instant.now()` hoặc thay JVM timezone.

### 11.1. Cấu hình timezone là một quyết định kiến trúc

Một backend lưu timestamp cho nhiều khách hàng thường nên:

- Lưu instant theo UTC.
- Chỉ chuyển sang local timezone khi giải thích lịch/giờ cho nghiệp vụ hay giao diện.
- Nhận `ZoneId` theo tenant/người dùng ở nơi cần tính “hôm nay”, “cuối ngày” hoặc lịch hẹn.
- Không dựa vào timezone mặc định của máy CI.

`Clock.systemUTC()` là lựa chọn hợp lý cho clock của service **dùng Instant**, nhưng không có nghĩa mọi chính sách ngày địa phương phải áp dụng UTC. Chính sách phải mô tả rõ zone.

## 12. Không nhầm Clock.fixed với Mockito mock Clock

Ví dụ tạo Mockito mock:

~~~java
Clock clock = mock(Clock.class);

when(clock.instant()).thenReturn(
        Instant.parse("2030-05-01T10:00:00Z"));
~~~

Đoạn này có thể phù hợp nếu code chỉ gọi `clock.instant()`. Nhưng nếu SUT chuyển sang:

~~~java
LocalDate today = LocalDate.now(clock);
~~~

việc thiếu stub `clock.getZone()` có thể gây lỗi. Một `Clock.fixed` đã thực thi đúng API `Clock` và có `ZoneId` hợp lệ, giúp test **ít phụ thuộc vào cách SUT đọc thời gian**.

Nếu cần kiểm tra nhiều lần đọc đồng hồ có thứ tự khác nhau:

~~~java
when(clock.instant())
        .thenReturn(firstInstant, secondInstant);
~~~

có thể làm được, nhưng test sẽ phụ thuộc vào **số lần gọi `instant()`** và dễ vỡ nếu implementation được refactor. Thường tốt hơn là:

- Giữ một instant cố định trong một hành động.
- Chuyển sang `AdjustableClock` cho kịch bản cần thời gian tiến lên.
- Assert timestamp/kết quả thay vì verify clock được gọi đúng `times(2)`.

### 12.1. Mock Clock không chữa mọi lỗi về thời gian

Nếu một method vẫn gọi `Instant.now()` hoặc `System.currentTimeMillis()` trực tiếp, việc inject một `Clock` vào constructor nhưng không **sử dụng nó ở mọi nơi cần thiết** vẫn để lại nguồn thời gian thật trong SUT.

Tìm các điểm truy cập thời gian trong code cần kiểm thử, sau đó thay bằng một abstraction nhất quán, chứ không chỉ thêm field `Clock` rồi giữ nguyên các lời gọi static.

## 13. Có nên mockStatic Instant.now hoặc LocalDate.now?

Mockito có `MockedStatic`, nhưng mock các class lõi của `java.time` thường làm bài test khó hiểu và phụ thuộc cách SUT gọi API. Đặc biệt, static mocking trên các class nền tảng có thể có giới hạn/cạm bẫy instrumentation và dẫn tới stubbing ảnh hưởng những phương thức khác trong scope.

Ví dụ kiểu code mà ta muốn tránh:

~~~java
try (MockedStatic<Instant> instants =
             Mockito.mockStatic(Instant.class)) {
    instants.when(Instant::now).thenReturn(fixedInstant);
    // Gọi service bên trong scope.
}
~~~

Ngoài chuyện phải đóng scope đúng, một static mock như vậy dễ làm test ràng buộc vào **việc SUT gọi `Instant.now()`**, thay vì đưa thời gian vào như một dependency rõ ràng.

**Ưu tiên:**

~~~java
Clock fixed =
        Clock.fixed(fixedInstant, ZoneOffset.UTC);

GrantService service = new GrantService(store, fixed);
~~~

Khi code legacy chưa thể refactor, có thể cân nhắc một adapter tập trung việc đọc thời gian rồi inject vào service trong bước chuyển đổi. Không cần mở rộng static mock ra toàn bộ chương trình chỉ để test một điều kiện hết hạn.

### 13.1. Lợi ích lớn của việc inject

- Lý do thời gian ảnh hưởng hành vi được thể hiện qua constructor.
- Test dễ tạo bất kỳ mốc nào, kể cả thời gian trước/sau deadline vài nano-giây.
- Các service có thể dùng chung một nguồn thời gian được cấu hình có chủ đích.
- Không cần quan tâm static mock scope theo thread cho các lời gọi đọc giờ.
- Refactor implementation từ `clock.instant()` sang `Instant.now(clock)` có thể giữ nguyên test.

## 14. Ranh giới hết hạn: before, equal và after

Trong ví dụ Grant:

~~~java
return now.isBefore(expiresAt)
        ? GrantState.ACTIVE
        : GrantState.EXPIRED;
~~~

Ta có một ranh giới rõ ràng:

~~~text
issuedAt                     expiresAt
   |-----------------------------|
   ACTIVE cho mọi now < expiresAt
                                 ^
                                 EXPIRED từ chính mốc này
~~~

Ba ca kiểm thử tối thiểu:

| Ca | `now` | Điều cần assert |
| --- | --- | --- |
| Trước hạn | `expiresAt.minusNanos(1)` | `ACTIVE` |
| Đúng hạn | `expiresAt` | `EXPIRED` |
| Sau hạn | `expiresAt.plusNanos(1)` | `EXPIRED` |

Đừng chỉ test “còn 10 phút” và “quá 2 giờ”: những ca ấy không phát hiện lỗi toán tử `<` so với `<=` ngay tại ranh giới.

### 14.1. Inclusive hay exclusive phải được chỉ rõ

Có hai chính sách phổ biến:

- **Exclusive expiration:** quyền hợp lệ khi `now < expiresAt`. Đúng hạn là hết hạn.
- **Inclusive expiration:** quyền hợp lệ cả khi `now == expiresAt`; chỉ hết hạn khi `now > expiresAt`.

Không có một chính sách phù hợp với mọi domain. Ở đây, ta **chủ đích** chọn exclusive expiration. Khi thiết kế API thực, tên trường, tài liệu và test phải thống nhất.

### 14.2. Độ chính xác và dữ liệu lưu

Cơ sở dữ liệu có thể làm tròn timestamp xuống microsecond/millisecond tùy kiểu cột và driver. Một unit test với nanosecond đúng toán học chưa chứng minh round-trip qua DB giữ nguyên precision.

Nếu production lưu deadline ở độ chính xác thấp hơn, cần integration test cho chuyển đổi timestamp và quy tắc làm tròn. Không vá bằng cách thêm sleep vào unit test.

## 15. Thời hạn theo ngày địa phương khác với Duration

Giả sử quy tắc là:

> “Mã khuyến mại có hiệu lực đến hết ngày 31/12 theo múi giờ của cửa hàng.”

Ta không nên dựng:

~~~java
// Không phản ánh rõ ngày theo múi giờ:
Instant deadline = clock.instant()
        .plus(Duration.ofDays(1));
~~~

Thay vào đó, biểu diễn quy tắc ngày lịch:

~~~java
ZoneId shopZone =
        ZoneId.of("Asia/Ho_Chi_Minh");

LocalDate lastValidDay =
        LocalDate.of(2030, 12, 31);

// Đầu ngày kế tiếp: mốc hết hạn exclusive.
Instant expiration =
        lastValidDay.plusDays(1)
                .atStartOfDay(shopZone)
                .toInstant();
~~~

Khi đó mã còn hiệu lực nếu `clock.instant().isBefore(expiration)`. Cách tính này phù hợp với “đến hết ngày theo vùng”, không phụ thuộc giờ hiện tại lúc test chạy.

Với một múi giờ có DST, cách lấy `atStartOfDay(zone)` còn giúp xử lý những ngày có giờ bắt đầu không theo giả định 00:00 đơn giản, theo quy tắc vùng thời gian của JDK.

### 15.1. Khoảng thời gian không phải ngày lịch

`Duration.ofHours(24)` là 24 giờ thật trên timeline. `Period.ofDays(1)` hoặc `LocalDate.plusDays(1)` là một ngày trên lịch. Qua ngày chuyển DST, hai khái niệm có thể cho timestamp khác nhau.

Chọn theo ngôn ngữ nghiệp vụ:

- “Sau 15 phút”, “sau 24 giờ” → `Duration`.
- “Ngày mai theo múi giờ cửa hàng”, “cuối ngày 31/12” → `LocalDate`/`ZoneId`.
- “Đúng 09:00 thứ Hai theo lịch vùng” → `ZonedDateTime` và chính sách DST.

## 16. Thời gian trong retry, backoff và xử lý bất đồng bộ

Inject `Clock` giúp quyết định **đã tới deadline hay chưa** một cách kiểm thử được, nhưng không tự điều khiển **lịch chạy của thread**.

Xét code:

~~~java
while (clock.instant().isBefore(deadline)) {
    tryFetch();
    Thread.sleep(100);
}
~~~

Dù clock đã là dependency, test vẫn có `Thread.sleep(100)` thật. Để test nhanh và xác định:

- Tách **quyết định** “còn thời gian thử hay không?” khỏi **cơ chế chờ**.
- Inject scheduler/sleeper/executor hoặc dùng virtual/test scheduler phù hợp.
- Dùng `Clock.fixed`/`AdjustableClock` để kiểm tra điều kiện thời gian.
- Dùng future/latch hoặc bộ thực thi được điều khiển để kiểm tra hoàn tất bất đồng bộ.
- Không dựa vào `Thread.sleep` may rủi và timeout quá rộng.

Ví dụ abstraction đơn giản:

~~~java
interface Sleeper {
    void sleep(Duration delay) throws InterruptedException;
}
~~~

Production có thể có implementation chờ thật; unit test cung cấp fake sleeper ghi nhận delay hoặc điều khiển lịch mô phỏng. Khi kiểm tra backoff, bạn có thể assert các khoảng chờ được yêu cầu và kết quả retry, mà không thực sự ngủ.

### 16.1. Clock không nhất thiết là monotonic clock

Thời gian hệ thống có thể bị NTP điều chỉnh. Với **deadline nghiệp vụ tuyệt đối** lưu dưới dạng `Instant`, đó là quy tắc hợp lệ. Với **timeout đo thời gian trôi của một thao tác đang chạy**, hiệu `System.nanoTime()` thường phù hợp hơn vì là nguồn đo độ dài thời gian trôi.

Đừng dùng `System.nanoTime()` để tạo timestamp lưu DB: giá trị nanoTime không phải UTC epoch và không có ý nghĩa tuyệt đối giữa các tiến trình.

## 17. Kiểm tra thời gian với Spring: unit test trước, context test khi cần

Nếu ứng dụng Spring Boot có:

~~~java
@Bean
Clock clock() {
    return Clock.systemUTC();
}
~~~

bạn vẫn có thể viết unit test service **không nạp Spring**:

~~~java
Clock fixed = Clock.fixed(
        Instant.parse("2030-05-01T10:00:00Z"),
        ZoneOffset.UTC);

GrantService service = new GrantService(mockStore, fixed);
~~~

Chỉ dùng Spring TestContext khi mục tiêu cần kiểm tra **wiring bean hoặc cấu hình ứng dụng**. Trong context test, tạo một bean clock cố định cho môi trường test và bảo đảm test không chia sẻ mutable clock gây rò rỉ state giữa các lớp.

Đừng dùng `@MockBean` hoặc `@MockitoBean` để mock Clock theo thói quen nếu một bean `Clock.fixed` thật đơn giản hơn. Kỹ thuật replace bean thay đổi theo phiên bản Spring Boot/Framework; chọn API đúng nhánh dự án khi thật sự cần override bean.

## 18. Các bẫy thường gặp và hướng xử lý

| Dấu hiệu | Nguyên nhân thường gặp | Cách sửa |
| --- | --- | --- |
| Test deadline chạy riêng pass nhưng CI fail | Đọc `Instant.now()` thật giữa Arrange và Act | Inject `Clock.fixed` |
| Test phải `sleep` vài giây/phút | Đang chờ đồng hồ thật | Dùng fixed/offset hoặc adjustable clock |
| Mã được coi là active đúng tại deadline | Sai toán tử ranh giới | Test equal case, dùng `isBefore` khi expiration exclusive |
| Hai timestamp lệch nhau vài microsecond | Đọc clock nhiều lần cho cùng một quyết định | Đọc `clock.instant()` một lần rồi tính deadline |
| Ngày nghiệp vụ khác nhau giữa máy | `LocalDate.now()` dùng default timezone | Dùng `LocalDate.now(clock)` với zone rõ |
| Test đổi zone nhưng timestamp bị cộng thêm giờ | Dùng `Clock.offset` thay `withZone` | Phân biệt thay instant và thay cách nhìn theo zone |
| Test mất dữ liệu ở DST | Cộng 24 giờ thay một ngày lịch | Dùng LocalDate, ZoneId và zone rules |
| Mockito mock Clock làm `LocalDate.now(clock)` lỗi | Quên stub `getZone()` | Dùng JDK `Clock.fixed` |
| Mockito static mock thời gian ảnh hưởng method khác | Quá phụ thuộc vào static scope | Inject Clock |
| Test trả `NOT_FOUND` ngoài dự kiến | `GrantStore.findById` không được stub như hợp đồng | Stub Optional rõ ràng |
| Test flaky với retry/scheduler | Clock giả nhưng scheduler vẫn chạy thật | Inject scheduler/sleeper hoặc đồng bộ hoàn tất |
| Hai test ảnh hưởng nhau | Chia sẻ `AdjustableClock` static | Tạo clock mới cho từng test |
| Timestamp không khớp sau round-trip DB | DB giảm độ chính xác | Integration test và quy tắc precision |
| Test verify mỗi lần gọi clock | Quá ràng buộc implementation | Assert timestamp và state nghiệp vụ |
| Spring bean Clock khác dự kiến | Có nhiều bean hoặc cấu hình override sai | Dùng qualifier/test configuration rõ ràng |
| Timezone production mơ hồ | Dựa `Clock.systemDefaultZone()` trên host | Xác định UTC hay zone nghiệp vụ |

### 18.1. Checklist debug nhanh

Khi thấy unit test phụ thuộc thời gian:

1. Tìm `Instant.now()`, `LocalDate.now()`, `new Date()` hoặc `System.currentTimeMillis()` trong đường gọi của SUT.
2. Xác định đang cần **instant**, **ngày theo vùng**, hay **thời gian trôi**.
3. Chuyển nguồn thời gian tương ứng thành dependency phù hợp; với business timestamp ưu tiên `Clock`.
4. Xác định chính sách mốc cuối: inclusive hay exclusive.
5. Dựng `Clock.fixed` tại ba mốc trước, đúng và sau deadline.
6. Không dùng sleep để làm thời gian trôi.
7. Nếu test bất đồng bộ, kiểm soát scheduler và điểm hoàn tất.
8. Assert output/state và tác động ngoài; không verify số lần đọc clock nếu không thuộc hợp đồng.
9. Kiểm tra precision của dữ liệu lưu qua integration test khi cần.
10. Đảm bảo mỗi test có fixture độc lập và không thay giờ/múi giờ hệ thống toàn cục.

## 19. Các anti-pattern cần tránh

### 19.1. Đổi đồng hồ của máy chạy test

Không yêu cầu người dùng hoặc CI thay ngày/giờ hệ thống để chạy một unit test. Điều đó ảnh hưởng các ứng dụng khác, TLS, file timestamp và task khác trên máy.

### 19.2. Đổi timezone mặc định toàn JVM

~~~java
TimeZone.setDefault(TimeZone.getTimeZone("UTC"));
~~~

Cách này thay **global state** của JVM, có thể ảnh hưởng test khác chạy song song. Nếu một test không thể chạy khi timezone mặc định là bất kỳ giá trị nào, cân nhắc đổi SUT để nhận `ZoneId` hoặc `Clock` rõ ràng.

### 19.3. Để một AdjustableClock static

~~~java
static final AdjustableClock CLOCK = new AdjustableClock(
        Instant.parse("2030-05-01T10:00:00Z"));
~~~

Nếu các test gọi `CLOCK.advance(...)` rồi dùng chung, test sau có thể bắt đầu ở thời điểm do test trước để lại. `Mockito.reset(store)` cũng không đưa `CLOCK` về instant ban đầu. Tạo fixture mới cho mỗi test.

### 19.4. Mock luôn lớp nghiệp vụ cần kiểm thử

~~~java
GrantService service = mock(GrantService.class);

when(service.state("G-1"))
        .thenReturn(GrantState.EXPIRED);
~~~

Test chỉ chứng minh Mockito trả enum đã stub, không chạy điều kiện hạn sử dụng thật. Hãy dùng **GrantService thật**, inject clock cố định và mock `GrantStore`.

### 19.5. Cố kiểm tra thời gian bằng verification quá mức

~~~java
verify(clock, times(1)).instant();
~~~

Ngay cả khi test này pass, nó không chứng minh grant hết hạn đúng. SUT có thể sử dụng timestamp sai, sai comparator hoặc sai validity. Assert **IssuedAt, ExpiresAt, ACTIVE/EXPIRED** và dữ liệu được lưu.

## 20. Bài tập thực hành

### Bài 1 — Refactor Instant.now

Cho một method `isExpired` gọi `Instant.now()` trực tiếp. Chuyển sang constructor injection `Clock`. Viết test cho mốc ngay trước và đúng tại deadline.

### Bài 2 — Tạo grant với TTL 30 phút

Dùng `Clock.fixed(Instant.parse("2030-05-01T10:00:00Z"), ZoneOffset.UTC)`, issue grant với `Duration.ofMinutes(30)`. Assert `issuedAt`, `expiresAt` và `verify(store).save(expected)`.

### Bài 3 — Ranh giới nano-giây

Test `now = expiresAt.minusNanos(1)`, `now = expiresAt`, `now = expiresAt.plusNanos(1)`. Giải thích vì sao “trước vài phút” và “sau vài giờ” chưa đủ bắt lỗi off-by-one.

### Bài 4 — Bỏ Thread.sleep

Viết lại một test sử dụng `Thread.sleep(100)` để chờ grant hết hạn bằng `Clock.offset`. So sánh thời gian chạy và khả năng lặp lại.

### Bài 5 — AdjustableClock và SUT một instance

Dùng `AdjustableClock` của mục 10, tạo một `GrantService` rồi cho clock tiến 14 phút và thêm 1 phút. Assert hai trạng thái ACTIVE, EXPIRED trên cùng grant.

### Bài 6 — Zone của cùng Instant

Dùng một instant `2030-05-01T23:30:00Z`. So sánh `LocalDate.now` theo `UTC` và `Asia/Ho_Chi_Minh`. Giải thích vì sao `withZone` không thay instant.

### Bài 7 — Quy tắc cuối ngày địa phương

Tính thời điểm hết hạn exclusive của mã khuyến mại có hiệu lực đến hết ngày `2030-12-31` theo `Asia/Ho_Chi_Minh`. Test trước mốc, đúng mốc và sau mốc.

### Bài 8 — Đồng hồ không phải scheduler

Cho một service polling dùng `Clock` nhưng vẫn `Thread.sleep` thật. Đề xuất một interface `Sleeper` hoặc executor/scheduler có thể điều khiển. Test số lần retry mà không đợi thật.

### Bài 9 — Mockito mock Clock vs Clock.fixed

Viết thử `Clock clock = mock(Clock.class)` chỉ stub `instant()`; gọi `LocalDate.now(clock)` và giải thích lỗi `getZone()` chưa stub. Đổi sang `Clock.fixed` để giải quyết.

### Bài 10 — Phân biệt timestamp và elapsed time

Thiết kế hai hàm: một tạo mốc hết hạn của token, một đo thời lượng xử lý. Chọn `Clock/Instant` hay `System.nanoTime()` cho từng việc, giải thích lý do.

### Bài 11 — Không dùng timezone global

Một test gọi `TimeZone.setDefault` để làm `LocalDate.now()` trả ngày mong muốn. Refactor SUT để dùng `LocalDate.now(clock)`; tạo clock với zone test thay vì đổi global JVM.

### Bài 12 — Kiểm tra persistence precision

Giả định DB cắt nanosecond thành millisecond khi lưu `expiresAt`. Nêu test unit nào bảo vệ logic deadline và integration test nào cần để xác minh precision/round-trip lưu trữ.

## 21. Checklist kết thúc bài

- [ ] Nhận ra thời gian hiện tại là một phụ thuộc bên ngoài cần kiểm soát trong unit test.
- [ ] Biết inject `Clock` qua constructor, giữ SUT thật.
- [ ] Dùng `Clock.systemUTC()` cho nguồn thời gian production khi phù hợp.
- [ ] Dùng `Clock.fixed(Instant, ZoneId)` để dựng thời điểm test.
- [ ] Dùng `Clock.offset` để mô phỏng một thời điểm khác mà không sleep.
- [ ] Hiểu `Clock.withZone` không đổi instant, chỉ đổi zone.
- [ ] Biết `Clock.tick` điều chỉnh độ phân giải chứ không lên lịch task.
- [ ] Phân biệt `Instant`, `LocalDate`, `ZonedDateTime` và `ZoneId`.
- [ ] Không dùng timezone JVM mặc định khi hợp đồng yêu cầu zone cụ thể.
- [ ] Biết ý nghĩa của inclusive/exclusive expiration.
- [ ] Kiểm tra đủ mốc trước, đúng và sau deadline.
- [ ] Đọc clock một lần khi tính các timestamp từ cùng quyết định.
- [ ] Biết khi nào dùng `Duration` và khi nào dùng ngày lịch.
- [ ] Không dùng `Thread.sleep` để kiểm tra expiration.
- [ ] Không coi Clock là scheduler hoặc monotonic timer.
- [ ] Biết dùng Mockito cho store/gateway, không mock SUT.
- [ ] Chỉ verify tác động ngoài quan trọng thay vì số lần gọi clock.
- [ ] Không để một AdjustableClock có mutable state chia sẻ giữa các test.
- [ ] Biết rủi ro DST, precision của DB và hệ thống phân tán.
- [ ] Có thể giải thích vì sao test dùng Clock sẽ bền hơn khi refactor hợp lệ.

**Ghi nhớ:** `Clock` biến thời gian hiện tại từ một phụ thuộc ẩn của đồng hồ hệ thống thành một đầu vào **rõ ràng, kiểm soát được**. Trong production, sử dụng clock theo chính sách vùng thời gian của ứng dụng; trong unit test, dùng `Clock.fixed` hoặc `Clock.offset` để dựng chính xác thời điểm cần kiểm tra. **Giữ SUT thật**, mock các cổng I/O bằng Mockito, assert kết quả và tương tác có ý nghĩa. Nhờ vậy, kiểm thử thời hạn không cần ngủ, không cần sửa giờ máy và không trở nên mong manh trước tốc độ chạy của CI.

