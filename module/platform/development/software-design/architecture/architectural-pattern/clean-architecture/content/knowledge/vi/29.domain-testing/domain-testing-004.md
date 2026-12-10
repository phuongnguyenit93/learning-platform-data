# Cố định thời gian và nguồn sinh định danh để có kết quả xác định

## 1. Vì sao test cần kiểm soát thời gian và ID?

Một use case đăng ký khóa học thường cần thời điểm tạo và một định danh mới. Nếu code gọi trực tiếp `Instant.now()` và `UUID.randomUUID()`, cùng một test có thể cho kết quả khác nhau ở mỗi lần chạy. Test phụ thuộc đồng hồ máy, múi giờ, thứ tự thực thi hoặc dữ liệu ngẫu nhiên thường khó tái hiện khi thất bại.

**Kết quả xác định (deterministic)** nghĩa là cùng đầu vào và cùng dependency thì test cho cùng kết quả. Muốn đạt điều đó, hãy đưa các nguồn không xác định vào qua dependency có thể thay thế:

- Thời gian: inject `java.time.Clock`; use case đọc `clock.instant()`.
- Định danh: inject `EnrollmentIdGenerator`; production dùng UUID generator, test dùng ID cố định.
- Domain model nhận thời điểm và ID tường minh; không tự đọc system clock hoặc tự sinh random ID.

Bài thuộc chương **Kiểm thử miền** của module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. Module áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**, đồng thời thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc.

Sau bài này, bạn có thể inject clock và ID generator, viết test không cần `sleep`, kiểm tra quy tắc thời gian tại ranh giới chính xác, và giữ domain độc lập với đồng hồ hệ thống cùng bộ sinh UUID.

## 2. Đặt nguồn không xác định ở đúng tầng

| Thành phần | Trách nhiệm |
| --- | --- |
| Domain | Nhận `Instant` và ID làm dữ liệu; thực thi invariant/quy tắc thuần |
| Application use case | Lấy thời điểm từ `Clock`, lấy ID từ generator, phối hợp lưu dữ liệu |
| Outbound adapter / Composition Root | Cung cấp `Clock.systemUTC()` và UUID generator trong production |
| Unit test | Cung cấp `Clock.fixed()` và ID cố định |

`Clock` là abstraction có sẵn trong JDK, không phụ thuộc framework. Port `EnrollmentIdGenerator` do application sở hữu vì use case cần khả năng tạo ID. Adapter cụ thể có thể dùng UUID hoặc một dịch vụ ID khác.

Không viết các lệnh này bên trong Entity/use case:

```java
Instant registeredAt = Instant.now();
EnrollmentId id = new EnrollmentId(UUID.randomUUID());
```

Chúng gắn logic với nguồn thời gian/ngẫu nhiên toàn cục và khiến test khó điều khiển. Thay vào đó, truyền dependency qua constructor.

## 3. Domain nhận thời điểm và ID tường minh

Ví dụ domain model tối giản. Mỗi public top-level type được đặt trong file Java riêng.

```java
// domain/EnrollmentId.java
package com.acme.learning.enrollment.domain;

import java.util.Objects;
import java.util.UUID;

public record EnrollmentId(UUID value) {
    public EnrollmentId {
        Objects.requireNonNull(value, "value");
    }
}
```

```java
// domain/LearnerId.java
package com.acme.learning.enrollment.domain;

import java.util.Objects;
import java.util.UUID;

public record LearnerId(UUID value) {
    public LearnerId {
        Objects.requireNonNull(value, "value");
    }
}
```

```java
// domain/CourseId.java
package com.acme.learning.enrollment.domain;

import java.util.Objects;
import java.util.UUID;

public record CourseId(UUID value) {
    public CourseId {
        Objects.requireNonNull(value, "value");
    }
}
```

```java
// domain/EnrollmentStatus.java
package com.acme.learning.enrollment.domain;

public enum EnrollmentStatus {
    ACTIVE, CANCELLED
}
```

```java
// domain/Enrollment.java
package com.acme.learning.enrollment.domain;

import java.time.Instant;
import java.util.Objects;

public final class Enrollment {
    private final EnrollmentId id;
    private final LearnerId learnerId;
    private final CourseId courseId;
    private final Instant registeredAt;
    private EnrollmentStatus status;

    private Enrollment(
            EnrollmentId id,
            LearnerId learnerId,
            CourseId courseId,
            Instant registeredAt,
            EnrollmentStatus status) {
        this.id = Objects.requireNonNull(id);
        this.learnerId = Objects.requireNonNull(learnerId);
        this.courseId = Objects.requireNonNull(courseId);
        this.registeredAt = Objects.requireNonNull(registeredAt);
        this.status = Objects.requireNonNull(status);
    }

    public static Enrollment register(
            EnrollmentId id,
            LearnerId learnerId,
            CourseId courseId,
            Instant now) {
        return new Enrollment(
            id, learnerId, courseId, now, EnrollmentStatus.ACTIVE
        );
    }

    public EnrollmentId id() { return id; }
    public LearnerId learnerId() { return learnerId; }
    public CourseId courseId() { return courseId; }
    public Instant registeredAt() { return registeredAt; }
    public EnrollmentStatus status() { return status; }
}
```

Domain không cần biết ID được tạo bằng UUID, sequence database hay ID service. Nó chỉ kiểm tra ID hợp lệ và giữ giá trị được truyền vào. Cách này cũng giúp test Entity bằng dữ liệu cố định, không cần mock static method.

## 4. Application inject Clock và ID generator

Định nghĩa port sinh ID và repository ở application:

```java
// application/port/out/EnrollmentIdGenerator.java
package com.acme.learning.enrollment.application.port.out;

import com.acme.learning.enrollment.domain.EnrollmentId;

@FunctionalInterface
public interface EnrollmentIdGenerator {
    EnrollmentId nextId();
}
```

```java
// application/port/out/EnrollmentRepository.java
package com.acme.learning.enrollment.application.port.out;

import com.acme.learning.enrollment.domain.Enrollment;

public interface EnrollmentRepository {
    void save(Enrollment enrollment);
}
```

Use case nhận các dependency qua constructor:

```java
// application/RegisterEnrollment.java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.*;
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class RegisterEnrollment {
    private final Clock clock;
    private final EnrollmentIdGenerator ids;
    private final EnrollmentRepository enrollments;

    public RegisterEnrollment(
            Clock clock,
            EnrollmentIdGenerator ids,
            EnrollmentRepository enrollments) {
        this.clock = Objects.requireNonNull(clock);
        this.ids = Objects.requireNonNull(ids);
        this.enrollments = Objects.requireNonNull(enrollments);
    }

    public EnrollmentId execute(LearnerId learnerId, CourseId courseId) {
        Instant registeredAt = clock.instant();
        EnrollmentId id = ids.nextId();

        Enrollment enrollment = Enrollment.register(
            id, learnerId, courseId, registeredAt
        );
        enrollments.save(enrollment);
        return id;
    }
}
```

Đọc clock một lần cho một thao tác và dùng cùng giá trị đó xuyên suốt use case. Nếu gọi clock nhiều lần, các field của cùng một nghiệp vụ có thể nhận timestamp khác nhau chỉ vì thao tác chạy qua một ranh giới thời gian.

## 5. Production wiring và test wiring

Production composition root cung cấp nguồn thật:

```java
// bootstrap/TimeAndIdConfiguration.java
package com.acme.learning.bootstrap;

import com.acme.learning.enrollment.application.port.out.EnrollmentIdGenerator;
import com.acme.learning.enrollment.domain.EnrollmentId;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TimeAndIdConfiguration {
    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }

    @Bean
    EnrollmentIdGenerator enrollmentIdGenerator() {
        return () -> new EnrollmentId(UUID.randomUUID());
    }
}
```

Spring chỉ xuất hiện ở Composition Root. Nếu ứng dụng không dùng Spring, main/bootstrap code có thể khởi tạo cùng hai dependency trực tiếp.

Trong test, thay chúng bằng giá trị cố định:

```java
import com.acme.learning.enrollment.application.port.out.EnrollmentIdGenerator;
import com.acme.learning.enrollment.domain.EnrollmentId;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;

Clock fixedClock = Clock.fixed(
    Instant.parse("2026-03-10T09:30:00Z"),
    ZoneOffset.UTC
);

EnrollmentIdGenerator fixedIds = () ->
    new EnrollmentId(UUID.fromString(
        "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
    ));
```

Không cần thay đổi code production để chạy test. Chỉ thay object được truyền vào constructor.

## 6. Test use case không dùng sleep hoặc random ID

JUnit 5 có thể kiểm tra chính xác ID và timestamp được lưu:

```java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class RegisterEnrollmentTest {
    @Test
    void savesEnrollmentWithFixedTimeAndId() {
        Instant expectedTime =
            Instant.parse("2026-03-10T09:30:00Z");
        EnrollmentId expectedId = new EnrollmentId(
            UUID.fromString("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
        );

        Clock clock = Clock.fixed(expectedTime, ZoneOffset.UTC);
        EnrollmentIdGenerator ids = () -> expectedId;
        AtomicReference<Enrollment> saved = new AtomicReference<>();

        EnrollmentRepository repository = saved::set;
        var useCase = new RegisterEnrollment(clock, ids, repository);

        LearnerId learnerId = new LearnerId(
            UUID.fromString("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
        );
        CourseId courseId = new CourseId(
            UUID.fromString("cccccccc-cccc-4ccc-8ccc-cccccccccccc")
        );

        EnrollmentId result = useCase.execute(learnerId, courseId);

        assertEquals(expectedId, result);
        assertNotNull(saved.get());
        assertEquals(expectedId, saved.get().id());
        assertEquals(expectedTime, saved.get().registeredAt());
        assertEquals(EnrollmentStatus.ACTIVE, saved.get().status());
    }
}
```

Test không phụ thuộc thời gian chạy, timezone máy hay xác suất va chạm của UUID. Nếu thất bại, cùng test có thể chạy lại với cùng dữ liệu và cho cùng kết quả.

## 7. Kiểm thử quy tắc thời gian tại ranh giới

Đừng chỉ kiểm tra timestamp được ghi. Các quy tắc như “đăng ký mở từ thời điểm A đến trước B” cần test ở trước, đúng tại và sau biên.

Domain policy nhận `now` tường minh, nên không cần phụ thuộc `Clock`:

```java
package com.acme.learning.enrollment.domain;

import java.time.Instant;
import java.util.Objects;

public record RegistrationWindow(Instant opensAt, Instant closesAt) {
    public RegistrationWindow {
        Objects.requireNonNull(opensAt);
        Objects.requireNonNull(closesAt);
        if (!opensAt.isBefore(closesAt)) {
            throw new IllegalArgumentException("INVALID_WINDOW");
        }
    }

    // Khoảng thời gian mở là [opensAt, closesAt).
    public boolean isOpenAt(Instant now) {
        Objects.requireNonNull(now);
        return !now.isBefore(opensAt) && now.isBefore(closesAt);
    }
}
```

Test ranh giới:

```java
package com.acme.learning.enrollment.domain;

import java.time.Instant;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class RegistrationWindowTest {
    private final Instant opens =
        Instant.parse("2026-03-10T09:00:00Z");
    private final Instant closes =
        Instant.parse("2026-03-10T10:00:00Z");

    private final RegistrationWindow window =
        new RegistrationWindow(opens, closes);

    @Test
    void isClosedBeforeOpening() {
        assertFalse(window.isOpenAt(opens.minusNanos(1)));
    }

    @Test
    void isOpenAtOpeningInstant() {
        assertTrue(window.isOpenAt(opens));
    }

    @Test
    void remainsOpenJustBeforeClosing() {
        assertTrue(window.isOpenAt(closes.minusNanos(1)));
    }

    @Test
    void isClosedAtClosingInstant() {
        assertFalse(window.isOpenAt(closes));
    }
}
```

Quy ước khoảng nửa mở `[opensAt, closesAt)` loại bỏ nhập nhằng ở đúng thời điểm đóng. Nếu nghiệp vụ chọn quy ước khác, hãy ghi rõ và thay test tương ứng.

## 8. Instant, timezone và lịch địa phương

Dùng đúng kiểu thời gian cho đúng ý nghĩa:

- `Instant`: một thời điểm tuyệt đối trên timeline; phù hợp timestamp tạo/cập nhật, audit và trao đổi giữa service.
- `LocalDate`: ngày lịch không gắn thời điểm, ví dụ ngày học bắt đầu.
- `LocalTime`: giờ trên đồng hồ địa phương, ví dụ lớp bắt đầu lúc 09:00.
- `ZonedDateTime` hoặc cặp `LocalDateTime` + `ZoneId`: lịch địa phương cần quy tắc múi giờ.

Không dùng timezone mặc định của máy để diễn giải thời gian nghiệp vụ. Nếu lịch học theo giờ địa phương, zone phải là dữ liệu/chính sách rõ ràng:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZonedDateTime;

ZoneId courseZone = ZoneId.of("Asia/Ho_Chi_Minh");
ZonedDateTime classStartsAt =
    LocalDate.of(2026, 3, 10)
        .atTime(9, 0)
        .atZone(courseZone);
Instant scheduledInstant = classStartsAt.toInstant();
```

Một số timezone có daylight saving time: giờ địa phương có thể không tồn tại hoặc xuất hiện hai lần khi đổi giờ. Với lịch ở những vùng đó, cần quy định cách xử lý gap/overlap và lưu zone ID cùng lịch gốc nếu nghiệp vụ cần tái hiện lịch địa phương. Test nên dùng zone cụ thể, không dựa vào `ZoneId.systemDefault()`.

`Clock.fixed(instant, zone)` giữ nguyên instant nhưng cung cấp zone khi code gọi `clock.getZone()` hoặc chuyển sang local time. Dùng `Clock.fixed` cho test thời điểm; dùng zone tường minh cho quy tắc lịch.

## 9. Những lỗi cần tránh

| Lỗi | Vì sao gây test không ổn định | Cách sửa |
| --- | --- | --- |
| Gọi `Instant.now()` trong domain/use case | Kết quả thay đổi theo thời điểm chạy | Inject `Clock` |
| Gọi `UUID.randomUUID()` trong use case | ID thay đổi mỗi lần test | Inject ID generator |
| Dùng `Thread.sleep()` để chờ TTL/deadline | Chậm và phụ thuộc scheduler | Dùng fixed/offset clock hoặc fake ticker phù hợp |
| Đọc `ZoneId.systemDefault()` | Máy CI và developer có thể khác zone | Truyền zone rõ ràng |
| Gọi clock nhiều lần trong một use case | Một thao tác có timestamp không nhất quán | Chụp một `Instant` và truyền tiếp |
| Mock static `Instant.now()` | Test gắn với kỹ thuật mock và khó hiểu | Constructor injection |
| Domain tự sinh ID | Khó tái tạo dữ liệu và trộn policy với nguồn ID | Truyền ID vào factory |
| Chỉ test một thời điểm giữa window | Bỏ sót lỗi ở biên | Test trước, đúng tại và sau biên |

Không cần mock `Clock` nếu `Clock.fixed` đã diễn đạt được thời điểm mong muốn. Fake nhỏ và giá trị cụ thể thường dễ đọc hơn mock nhiều hành vi.

## 10. Quy trình áp dụng

1. Tìm mọi lời gọi `Instant.now()`, `LocalDate.now()` và `UUID.randomUUID()` trong domain/application.
2. Xác định use case nào cần thời điểm hoặc ID.
3. Inject `Clock` và một ID generator port qua constructor.
4. Đọc clock một lần cho mỗi thao tác; truyền `Instant` vào domain factory/policy.
5. Để adapter/bootstrap cung cấp system clock và UUID generator.
6. Trong test, dùng `Clock.fixed` và ID cố định.
7. Kiểm tra trước/đúng tại/sau ranh giới thời gian và các timezone liên quan.
8. Chạy lại test nhiều lần; kết quả phải giống nhau mà không cần sleep.

**Kết luận:** Thời gian và nguồn sinh định danh là dependency có thể thay thế. Inject `Clock` và ID generator giúp use case kiểm soát được dữ liệu tạo ra; domain nhận `Instant`/ID tường minh nên vẫn thuần và dễ kiểm thử. Dùng `Clock.fixed`, ID cố định và test các biên thời gian để loại bỏ phụ thuộc vào đồng hồ, timezone mặc định và randomness. Đây là cách giữ **Dependency Rule** đồng thời làm test có thể tái hiện.
