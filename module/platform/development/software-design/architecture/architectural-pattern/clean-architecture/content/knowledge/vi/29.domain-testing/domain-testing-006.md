# Thiết kế test data builder theo ngôn ngữ nghiệp vụ

## 1. Test data tốt giúp test nói đúng ngôn ngữ domain

Khi kiểm thử một nền tảng học tập, test thường cần tạo Enrollment, Student, CourseOffering và các trạng thái như đang chờ, đã xác nhận hoặc đã hủy. Nếu mỗi test tự gọi constructor với nhiều UUID, timestamp và cờ boolean, phần chuẩn bị dữ liệu có thể dài hơn chính hành vi cần kiểm tra.

Ví dụ khó đọc:

~~~java
var enrollment = new Enrollment(
    UUID.fromString("..."),
    UUID.fromString("..."),
    UUID.fromString("..."),
    EnrollmentStatus.CONFIRMED,
    Instant.parse("2026-01-01T00:00:00Z"),
    true,
    false
);
~~~

Test data builder gom việc tạo fixture vào một API nhỏ, có tên theo ngôn ngữ nghiệp vụ:

~~~java
var enrollment = anEnrollment()
    .forStudent(studentId)
    .inOffering(offeringId)
    .confirmedAt(confirmedAt)
    .build();
~~~

Người đọc tập trung vào điều kiện nghiệp vụ; chi tiết kỹ thuật mặc định được đặt ở một nơi. Builder tốt làm test ngắn hơn nhưng vẫn để lộ những dữ kiện quan trọng của scenario.

Bài thuộc chương **Kiểm thử miền** của Clean Architecture. Mục tiêu là thiết kế test data builder giữ domain model hợp lệ, dễ đọc và dễ bảo trì, không làm yếu invariant chỉ để test thuận tiện.

Sau bài, người học có thể:
- Nhận biết khi nào nên dùng builder thay fixture thủ công.
- Thiết kế method theo ubiquitous language.
- Đặt default hợp lệ, ổn định và có thể override.
- Dùng domain factory để tạo object mà vẫn giữ invariant.
- Phân biệt Test Data Builder với Object Mother và fixture factory.
- Kiểm thử builder, domain behavior và các trạng thái biên.

## 2. Test Data Builder là gì?

Test Data Builder là helper chỉ phục vụ test, cho phép tạo object với các giá trị mặc định hợp lệ và thay đổi có chọn lọc những thuộc tính liên quan đến scenario.

Một builder thường có ba phần:

1. **Default fixture:** giá trị mặc định biểu diễn một object hợp lệ, thường gặp.
2. **Fluent methods:** các method diễn đạt thay đổi theo ngôn ngữ domain.
3. **build():** tạo object hoàn chỉnh qua constructor/factory thật của domain.

Ví dụ:

~~~java
Enrollment enrollment = anEnrollment()
    .forStudent(studentId)
    .inOffering(offeringId)
    .build();
~~~

Các chi tiết như ID mặc định, thời điểm tạo và trạng thái ban đầu được ẩn đi vì không phải trọng tâm của test. Khi một chi tiết ảnh hưởng kết quả, test phải override rõ ràng:

~~~java
Enrollment confirmed = anEnrollment()
    .confirmedAt(FIXED_TIME)
    .build();
~~~

Không nên tạo builder có hàng chục method cho mọi field nếu test chỉ cần vài biến thể. Builder là công cụ làm rõ scenario, không phải bản sao đầy đủ của ORM mapper.

## 3. Đặt builder theo ngôn ngữ nghiệp vụ

Tên method nên diễn đạt hành động hoặc quan hệ mà domain expert hiểu:

| Tên kỹ thuật khó đọc | Tên theo domain |
| --- | --- |
| `setStudentId(id)` | `forStudent(id)` |
| `setOfferingId(id)` | `inOffering(id)` |
| `setStatus(CONFIRMED)` | `confirmedAt(time)` |
| `setStatus(CANCELLED)` | `cancelledAt(time)` |
| `setCreatedAt(time)` | `createdAt(time)` |

Không phải lúc nào method nghiệp vụ cũng phải suy ra từ field. Nếu trạng thái cần nhiều dữ kiện, hãy dùng method diễn tả trạng thái hoàn chỉnh, chẳng hạn `aConfirmedEnrollment()` hoặc `cancelledAt(time)`.

Tránh builder API chỉ là một dãy setter. Mục đích là để test đọc như mô tả scenario:

~~~java
var cancelled = anEnrollment()
    .forStudent(studentA)
    .inOffering(advancedJava)
    .confirmedAt(yesterday)
    .cancelledAt(today)
    .build();
~~~

Đoạn test này thể hiện người học đã đăng ký, được xác nhận rồi hủy; người đọc không cần suy luận từ một tổ hợp boolean.

## 4. Default phải hợp lệ và không che điều kiện test

Một default tốt có các đặc điểm:

- Tạo ra object hợp lệ theo invariant domain.
- Ổn định, dễ hiểu và không phụ thuộc thời gian hệ thống.
- Chỉ chứa những giá trị không quan trọng với phần lớn test.
- Không ngầm cấp quyền, bỏ qua validation hoặc tạo trạng thái đặc biệt.
- Có thể override bằng method mang ý nghĩa nghiệp vụ.

Ví dụ mặc định:
- Enrollment có trạng thái PENDING.
- createdAt là một Instant cố định.
- Student và Offering có ID fixture rõ ràng.
- Không có confirmedAt/cancelledAt khi trạng thái còn PENDING.

Không dùng `Instant.now()` trong builder mặc định. Test có thể thay đổi kết quả theo thời gian chạy hoặc múi giờ. Dùng hằng thời gian cố định; nếu hành vi cần kiểm tra clock, inject `Clock.fixed(...)` vào use case.

Tránh default “thành công” như `isAdmin=true`, `paymentApproved=true` hoặc `capacity=999999` nếu điều đó làm test vô tình bỏ qua policy cần kiểm tra. Default nên là trạng thái bình thường, không phải trạng thái đặc quyền.

## 5. Ví dụ domain model và builder bằng Java

Domain object giữ invariant trong constructor/factory. Builder chỉ gọi API domain, không dùng reflection hoặc sửa field private.

~~~java
// domain/EnrollmentStatus.java
package com.acme.enrollment.domain;

public enum EnrollmentStatus {
    PENDING, CONFIRMED, CANCELLED
}
~~~

~~~java
// domain/Enrollment.java
package com.acme.enrollment.domain;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class Enrollment {
    private final UUID id;
    private final UUID studentId;
    private final UUID offeringId;
    private final EnrollmentStatus status;
    private final Instant createdAt;
    private final Instant confirmedAt;
    private final Instant cancelledAt;

    private Enrollment(
        UUID id,
        UUID studentId,
        UUID offeringId,
        EnrollmentStatus status,
        Instant createdAt,
        Instant confirmedAt,
        Instant cancelledAt
    ) {
        this.id = Objects.requireNonNull(id);
        this.studentId = Objects.requireNonNull(studentId);
        this.offeringId = Objects.requireNonNull(offeringId);
        this.status = Objects.requireNonNull(status);
        this.createdAt = Objects.requireNonNull(createdAt);

        if (status == EnrollmentStatus.PENDING &&
            (confirmedAt != null || cancelledAt != null)) {
            throw new IllegalArgumentException("INVALID_PENDING_STATE");
        }
        if (status == EnrollmentStatus.CONFIRMED &&
            (confirmedAt == null || cancelledAt != null)) {
            throw new IllegalArgumentException("INVALID_CONFIRMED_STATE");
        }
        if (status == EnrollmentStatus.CANCELLED && cancelledAt == null) {
            throw new IllegalArgumentException("CANCEL_TIME_REQUIRED");
        }

        this.confirmedAt = confirmedAt;
        this.cancelledAt = cancelledAt;
    }

    // Factory dùng để khôi phục state đã lưu và cũng kiểm invariant.
    public static Enrollment reconstitute(
        UUID id, UUID studentId, UUID offeringId,
        EnrollmentStatus status, Instant createdAt,
        Instant confirmedAt, Instant cancelledAt
    ) {
        return new Enrollment(
            id, studentId, offeringId, status,
            createdAt, confirmedAt, cancelledAt
        );
    }

    public Enrollment confirm(Instant at) {
        if (status != EnrollmentStatus.PENDING) {
            throw new IllegalStateException("INVALID_TRANSITION");
        }
        return reconstitute(
            id, studentId, offeringId, EnrollmentStatus.CONFIRMED,
            createdAt, Objects.requireNonNull(at), null
        );
    }

    public Enrollment cancel(Instant at) {
        if (status == EnrollmentStatus.CANCELLED) {
            throw new IllegalStateException("ALREADY_CANCELLED");
        }
        return reconstitute(
            id, studentId, offeringId, EnrollmentStatus.CANCELLED,
            createdAt, confirmedAt, Objects.requireNonNull(at)
        );
    }

    public UUID id() { return id; }
    public UUID studentId() { return studentId; }
    public UUID offeringId() { return offeringId; }
    public EnrollmentStatus status() { return status; }
    public Instant createdAt() { return createdAt; }
    public Instant confirmedAt() { return confirmedAt; }
    public Instant cancelledAt() { return cancelledAt; }
}
~~~

Builder trong test source set:

~~~java
// src/test/java/.../EnrollmentBuilder.java
package com.acme.enrollment.testdata;

import com.acme.enrollment.domain.*;
import java.time.Instant;
import java.util.UUID;

public final class EnrollmentBuilder {
    private static final Instant CREATED_AT =
        Instant.parse("2026-01-01T00:00:00Z");

    private UUID id = UUID.fromString(
        "00000000-0000-0000-0000-000000000101"
    );
    private UUID studentId = UUID.fromString(
        "00000000-0000-0000-0000-000000000201"
    );
    private UUID offeringId = UUID.fromString(
        "00000000-0000-0000-0000-000000000301"
    );
    private Instant createdAt = CREATED_AT;
    private EnrollmentStatus status = EnrollmentStatus.PENDING;
    private Instant confirmedAt;
    private Instant cancelledAt;

    private EnrollmentBuilder() {}

    public static EnrollmentBuilder anEnrollment() {
        return new EnrollmentBuilder();
    }

    public static EnrollmentBuilder aPendingEnrollment() {
        return anEnrollment();
    }

    public static EnrollmentBuilder aConfirmedEnrollment() {
        return anEnrollment().confirmedAt(CREATED_AT.plusSeconds(60));
    }

    public static EnrollmentBuilder aCancelledEnrollment() {
        return anEnrollment().cancelledAt(CREATED_AT.plusSeconds(120));
    }

    public EnrollmentBuilder withId(UUID value) {
        id = value;
        return this;
    }

    public EnrollmentBuilder forStudent(UUID value) {
        studentId = value;
        return this;
    }

    public EnrollmentBuilder inOffering(UUID value) {
        offeringId = value;
        return this;
    }

    public EnrollmentBuilder createdAt(Instant value) {
        createdAt = value;
        return this;
    }

    public EnrollmentBuilder confirmedAt(Instant value) {
        status = EnrollmentStatus.CONFIRMED;
        confirmedAt = value;
        cancelledAt = null;
        return this;
    }

    public EnrollmentBuilder cancelledAt(Instant value) {
        status = EnrollmentStatus.CANCELLED;
        cancelledAt = value;
        return this;
    }

    public EnrollmentBuilder pending() {
        status = EnrollmentStatus.PENDING;
        confirmedAt = null;
        cancelledAt = null;
        return this;
    }

    public Enrollment build() {
        return Enrollment.reconstitute(
            id, studentId, offeringId, status,
            createdAt, confirmedAt, cancelledAt
        );
    }
}
~~~

Các ID mặc định cố định giúp test dễ đọc và tái lập. Khi một test cần nhiều Enrollment cùng lúc, hãy đặt ID rõ ràng bằng `withId(...)`; không để fixture vô tình trùng khóa khi lưu vào database test.

Builder là mutable helper, không thread-safe. Mỗi test nên tạo builder mới; không chia sẻ một instance giữa các test chạy song song.

## 6. Dùng builder để làm nổi bật điều kiện và kết quả

Ví dụ JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static com.acme.enrollment.testdata.EnrollmentBuilder.*;
import org.junit.jupiter.api.Test;
import java.time.Instant;

class EnrollmentTest {
    private static final Instant CONFIRMED_AT =
        Instant.parse("2026-02-01T10:00:00Z");

    @Test
    void confirmsPendingEnrollment() {
        Enrollment pending = aPendingEnrollment().build();

        Enrollment confirmed = pending.confirm(CONFIRMED_AT);

        assertEquals(EnrollmentStatus.PENDING, pending.status());
        assertEquals(EnrollmentStatus.CONFIRMED, confirmed.status());
        assertEquals(CONFIRMED_AT, confirmed.confirmedAt());
    }

    @Test
    void cannotConfirmAnAlreadyConfirmedEnrollment() {
        Enrollment confirmed = aConfirmedEnrollment().build();

        assertThrows(
            IllegalStateException.class,
            () -> confirmed.confirm(CONFIRMED_AT)
        );
    }

    @Test
    void cancellationKeepsPreviousConfirmationTime() {
        Enrollment confirmed = anEnrollment()
            .confirmedAt(CONFIRMED_AT)
            .build();

        Instant cancelledAt = CONFIRMED_AT.plusSeconds(3600);
        Enrollment cancelled = confirmed.cancel(cancelledAt);

        assertEquals(EnrollmentStatus.CANCELLED, cancelled.status());
        assertEquals(CONFIRMED_AT, cancelled.confirmedAt());
        assertEquals(cancelledAt, cancelled.cancelledAt());
    }
}
~~~

Builder làm setup ngắn hơn, nhưng assertion vẫn kiểm tra hành vi domain. Đừng viết test chỉ xác nhận builder trả đúng những field mà builder vừa gán; điều đó ít giá trị hơn kiểm tra invariant hoặc behavior.

## 7. Test Data Builder và Object Mother khác nhau thế nào?

| Pattern | Đặc điểm | Khi dùng |
| --- | --- | --- |
| Test Data Builder | Tạo object linh hoạt qua fluent methods | Nhiều test cần biến thể nhỏ |
| Object Mother | Cung cấp fixture có tên và cấu hình cố định | Scenario phổ biến, lặp lại |
| Fixture factory | Tạo graph object hoặc dữ liệu phức tạp | Test cần nhiều aggregate liên kết |
| Random data generator | Sinh dữ liệu ngẫu nhiên theo schema | Property-based/fuzz testing |

Hai pattern đầu có thể kết hợp. Ví dụ `aConfirmedEnrollment()` là convenience method kiểu Object Mother xây trên `EnrollmentBuilder`.

Không tạo một Object Mother khổng lồ với hàng chục method khó dự đoán. Nếu test cần thay đổi một thuộc tính riêng, builder thường rõ hơn.

## 8. Xử lý object graph và quan hệ giữa aggregate

Test use case có thể cần Enrollment cùng CourseOffering, Student và repository fixture. Builder nên giúp tạo dữ liệu liên quan mà vẫn tôn trọng aggregate boundary.

Ví dụ:

~~~java
CourseOffering offering = anOpenOffering()
    .withId(offeringId)
    .withCapacity(30)
    .withReservedSeats(12)
    .build();

Enrollment enrollment = anEnrollment()
    .withId(enrollmentId)
    .forStudent(studentId)
    .inOffering(offering.id())
    .build();
~~~

Mỗi aggregate có builder riêng. Không để `EnrollmentBuilder` âm thầm tạo database rows cho Student, Course, Payment hoặc các aggregate khác. Test fixture factory cấp cao có thể phối hợp builders nếu scenario thực sự cần cả graph.

Giữ ID liên kết rõ ràng trong test để người đọc thấy quan hệ. Nếu có nhiều aggregate, đặt ID riêng cho từng object thay vì dựa vào default trùng nhau.

## 9. Builder phải giữ invariant, kể cả khi test trạng thái biên

Không thêm method kiểu `withoutValidation()`, `forceStatus(...)` hoặc reflection để tạo object bất hợp lệ. Cách đó làm test không còn đại diện cho object mà production có thể tạo ra.

Muốn kiểm tra constructor/factory từ chối dữ liệu sai, gọi trực tiếp API domain với input sai:

~~~java
@Test
void rejectsConfirmedEnrollmentWithoutConfirmationTime() {
    assertThrows(IllegalArgumentException.class, () ->
        Enrollment.reconstitute(
            UUID.randomUUID(),
            UUID.randomUUID(),
            UUID.randomUUID(),
            EnrollmentStatus.CONFIRMED,
            Instant.parse("2026-01-01T00:00:00Z"),
            null,
            null
        )
    );
}
~~~

Đây là test input/invariant boundary; không nên thêm builder chuyên phá invariant chỉ để viết test này.

Nếu cần tạo trạng thái lịch sử phức tạp, cung cấp method có ngữ nghĩa rõ như `aConfirmedEnrollment()` hoặc `aCancelledConfirmedEnrollment()`. Mỗi method phải tạo tổ hợp field hợp lệ qua domain factory.

## 10. Những lỗi thiết kế builder thường gặp

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Default thiếu invariant | Test chạy với object production không thể tạo | Build qua domain constructor/factory |
| Method chỉ là setter kỹ thuật | Test khó đọc theo nghiệp vụ | Dùng ubiquitous language |
| Quá nhiều default ẩn | Test phụ thuộc dữ liệu không thấy trong setup | Override điều kiện quan trọng ngay trong test |
| Dùng now()/random không kiểm soát | Test flaky, khó tái lập | Fixed clock và deterministic values |
| Builder dùng chung giữa tests | State rò giữa test/chạy song song | Tạo builder mới mỗi lần |
| Một builder tạo cả hệ thống | Coupling và fixture graph khó hiểu | Một builder cho mỗi aggregate |
| Dùng reflection để sửa private field | Bypass domain invariant | Gọi factory/API domain |
| Builder có hàng trăm method | Khó bảo trì hơn constructor | Chỉ hỗ trợ biến thể test thực sự cần |
| Dùng builder cho mọi DTO đơn giản | Abstraction thừa | Dùng constructor/record trực tiếp khi rõ ràng |

## 11. Kiểm thử chính builder và fixture

Builder cũng là code; cần kiểm tra các default và transition fixture quan trọng:

~~~java
@Test
void defaultBuilderCreatesValidPendingEnrollment() {
    Enrollment enrollment = anEnrollment().build();

    assertNotNull(enrollment.id());
    assertNotNull(enrollment.studentId());
    assertNotNull(enrollment.offeringId());
    assertEquals(EnrollmentStatus.PENDING, enrollment.status());
    assertNull(enrollment.confirmedAt());
    assertNull(enrollment.cancelledAt());
}

@Test
void confirmedMotherCreatesAValidConfirmedEnrollment() {
    Enrollment enrollment = aConfirmedEnrollment().build();

    assertEquals(EnrollmentStatus.CONFIRMED, enrollment.status());
    assertNotNull(enrollment.confirmedAt());
    assertNull(enrollment.cancelledAt());
}

@Test
void cancelledMotherCreatesAValidCancelledEnrollment() {
    Enrollment enrollment = aCancelledEnrollment().build();

    assertEquals(EnrollmentStatus.CANCELLED, enrollment.status());
    assertNotNull(enrollment.cancelledAt());
}
~~~

Không cần test mọi method builder một cách máy móc. Ưu tiên test các named fixture và tổ hợp state có nguy cơ vi phạm invariant; các method gán ID đơn giản thường được xác nhận gián tiếp qua test domain/use case.

## 12. Checklist review

Trước khi đưa builder vào test suite, hãy hỏi:

- Tên builder/method có dùng ngôn ngữ nghiệp vụ?
- Default có tạo object hợp lệ và dễ hiểu?
- Giá trị thời gian/random có deterministic?
- Test có override rõ những điều kiện ảnh hưởng kết quả?
- build() có gọi domain factory/constructor thật?
- Builder có vô tình bypass validation hoặc invariant?
- Nhiều aggregate có builder riêng và liên kết bằng ID rõ?
- Builder có mutable state bị chia sẻ giữa tests?
- Có cần builder hay constructor/record đã đủ rõ?
- Có test các named fixtures và trạng thái domain quan trọng?

## 13. Tổng kết

Test Data Builder giúp test mô tả scenario bằng ngôn ngữ nghiệp vụ thay vì lặp lại constructor dài và dữ liệu kỹ thuật. Builder nên có default hợp lệ, method fluent có ý nghĩa, và tạo object qua API domain để giữ invariant.

Trong Clean Architecture, builder thuộc **test support**, không phải production domain/application API. Nó hỗ trợ kiểm thử entity, use case và policy mà không làm domain phụ thuộc framework test. Kết hợp builder với fixture factory khi cần object graph, và dùng Object Mother cho một số scenario chuẩn có tên rõ.

**Một builder tốt không che giấu điều kiện của test; nó loại bỏ nhiễu và làm điều kiện nghiệp vụ nổi bật hơn.**
