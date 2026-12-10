# Kiểm thử entity và Value Object bằng đối tượng thuần không khởi động framework

## 1. Vì sao domain nên kiểm thử độc lập?

Trong Clean Architecture, domain chứa quy tắc và trạng thái cốt lõi của nghiệp vụ. Một StudyPlan có thể quy định mục tiêu học mỗi tuần phải nằm trong giới hạn, ngày kết thúc không được trước ngày bắt đầu và chỉ kế hoạch đang hoạt động mới được hoàn thành. Đây là hành vi của mô hình miền; nó không cần Spring, JPA, HTTP, database hay container để xác định đúng sai.

Nếu mỗi test phải khởi động Spring context, tạo kết nối database hoặc dựng mock cho repository dù chỉ kiểm tra một value object, phản hồi test sẽ chậm và nguyên nhân lỗi khó xác định. Kiểm thử bằng **plain objects** tạo trực tiếp entity/value object trong bộ nhớ giúp:

- Kiểm tra invariant và chuyển trạng thái ở đúng nơi sở hữu chúng.
- Chạy nhanh, ổn định, không phụ thuộc môi trường ngoài.
- Phát hiện domain vô tình phụ thuộc framework hoặc persistence.
- Thiết kế API của entity/value object quanh hành vi nghiệp vụ thay vì getter/setter phục vụ ORM.

Một unit test domain nên trả lời câu hỏi: *với trạng thái và dữ liệu đầu vào này, mô hình miền có cho phép hành vi đó và tạo ra kết quả đúng không?*

## 2. Phân biệt entity và Value Object khi kiểm thử

| Đặc điểm | Entity | Value Object |
| --- | --- | --- |
| Nhận diện | Có identity ổn định | Không có identity riêng |
| So sánh | Theo identity của entity | Theo giá trị/thành phần |
| Thay đổi | Có thể đổi trạng thái qua hành vi hợp lệ | Thường bất biến; thay đổi bằng cách tạo giá trị mới |
| Điều cần test | Invariant, lifecycle, transition, identity | Constructor/factory, miền giá trị, equality, hash code, phép toán |
| Ví dụ | StudyPlan, Learner, Enrollment | WeeklyTarget, StudyPeriod, Money, EmailAddress |

Không nên test entity chỉ bằng cách so sánh mọi field. Hai instance biểu diễn cùng một entity vẫn là cùng identity dù trạng thái hiện tại khác nhau. Ngược lại, hai value object có cùng thành phần phải được xem là bằng nhau.

## 3. Ví dụ domain thuần cho kế hoạch học tập

Ta dùng một ví dụ nhỏ xuyên suốt:

- Mỗi kế hoạch thuộc về một học viên.
- Mục tiêu học mỗi tuần từ 1 đến 7 buổi.
- Khoảng học có ngày bắt đầu và kết thúc; ngày kết thúc không trước ngày bắt đầu.
- Kế hoạch bắt đầu ở trạng thái DRAFT.
- Chỉ kế hoạch DRAFT chưa hết hạn mới được kích hoạt.
- Chỉ kế hoạch ACTIVE mới được hoàn thành.

Các quy tắc này là chính sách domain. Không đưa annotation của Spring/JPA hoặc kiểu dữ liệu của framework vào các class dưới đây.

### 3.1. Lỗi vi phạm quy tắc miền

```java
// domain/shared/DomainRuleViolation.java
package vn.edu.learning.domain.shared;

public final class DomainRuleViolation extends RuntimeException {
    private final String code;

    public DomainRuleViolation(String code, String message) {
        super(message);
        this.code = code;
    }

    public String code() {
        return code;
    }
}
```

Exception này thuộc domain và mang mã ổn định để application/presenter ánh xạ thành kết quả phù hợp. Domain không quyết định HTTP status hoặc câu thông báo đã dịch.

### 3.2. Value Object: WeeklyTarget

```java
// domain/studyplan/WeeklyTarget.java
package vn.edu.learning.domain.studyplan;

import vn.edu.learning.domain.shared.DomainRuleViolation;

public record WeeklyTarget(int sessionsPerWeek) {
    public WeeklyTarget {
        if (sessionsPerWeek < 1 || sessionsPerWeek > 7) {
            throw new DomainRuleViolation(
                    "WEEKLY_TARGET_OUT_OF_RANGE",
                    "Weekly target must be between 1 and 7");
        }
    }
}
```

WeeklyTarget biểu diễn một giá trị đã hợp lệ. Sau khi tạo thành công, caller không thể thay đổi số buổi bên trong; muốn dùng mục tiêu khác thì tạo value object mới. Vì là record, Java tự cung cấp equality/hash code theo thành phần sessionsPerWeek.

### 3.3. Value Object: StudyPeriod

```java
// domain/studyplan/StudyPeriod.java
package vn.edu.learning.domain.studyplan;

import java.time.LocalDate;
import java.util.Objects;
import vn.edu.learning.domain.shared.DomainRuleViolation;

public record StudyPeriod(LocalDate startsOn, LocalDate endsOn) {
    public StudyPeriod {
        Objects.requireNonNull(startsOn);
        Objects.requireNonNull(endsOn);
        if (endsOn.isBefore(startsOn)) {
            throw new DomainRuleViolation(
                    "END_BEFORE_START",
                    "Study period end must not be before start");
        }
    }

    public boolean hasEndedBy(LocalDate date) {
        return endsOn.isBefore(date);
    }

    public boolean includes(LocalDate date) {
        return !date.isBefore(startsOn) && !date.isAfter(endsOn);
    }
}
```

StudyPeriod bất biến và có equality theo cả hai ngày. Hai khoảng có cùng ngày bắt đầu/kết thúc là cùng giá trị, dù được tạo ở hai nơi khác nhau. Phương thức includes định nghĩa rõ hai đầu mút đều được tính trong khoảng học.

### 3.4. Identity types và trạng thái

```java
// domain/studyplan/StudyPlanId.java
package vn.edu.learning.domain.studyplan;

import java.util.Objects;
import java.util.UUID;

public record StudyPlanId(UUID value) {
    public StudyPlanId {
        Objects.requireNonNull(value);
    }
}
```

```java
// domain/learner/LearnerId.java
package vn.edu.learning.domain.learner;

import java.util.Objects;
import java.util.UUID;

public record LearnerId(UUID value) {
    public LearnerId {
        Objects.requireNonNull(value);
    }
}
```

```java
// domain/studyplan/StudyPlanStatus.java
package vn.edu.learning.domain.studyplan;

public enum StudyPlanStatus {
    DRAFT,
    ACTIVE,
    COMPLETED
}
```

ID có kiểu riêng giúp tránh truyền nhầm learner ID thành plan ID dù cả hai cùng dùng UUID bên trong.

### 3.5. Entity: StudyPlan

```java
// domain/studyplan/StudyPlan.java
package vn.edu.learning.domain.studyplan;

import java.time.LocalDate;
import java.util.Objects;
import vn.edu.learning.domain.learner.LearnerId;
import vn.edu.learning.domain.shared.DomainRuleViolation;

public final class StudyPlan {
    private final StudyPlanId id;
    private final LearnerId learnerId;
    private final WeeklyTarget weeklyTarget;
    private final StudyPeriod period;
    private StudyPlanStatus status;

    private StudyPlan(
            StudyPlanId id,
            LearnerId learnerId,
            WeeklyTarget weeklyTarget,
            StudyPeriod period,
            StudyPlanStatus status) {
        this.id = Objects.requireNonNull(id);
        this.learnerId = Objects.requireNonNull(learnerId);
        this.weeklyTarget = Objects.requireNonNull(weeklyTarget);
        this.period = Objects.requireNonNull(period);
        this.status = Objects.requireNonNull(status);
    }

    public static StudyPlan draft(
            StudyPlanId id,
            LearnerId learnerId,
            WeeklyTarget target,
            StudyPeriod period) {
        return new StudyPlan(
                id, learnerId, target, period, StudyPlanStatus.DRAFT);
    }

    public void activate(LocalDate today) {
        Objects.requireNonNull(today);
        if (status != StudyPlanStatus.DRAFT) {
            throw new DomainRuleViolation(
                    "PLAN_NOT_DRAFT", "Only a draft plan can be activated");
        }
        if (period.hasEndedBy(today)) {
            throw new DomainRuleViolation(
                    "PLAN_PERIOD_EXPIRED", "An expired plan cannot be activated");
        }
        status = StudyPlanStatus.ACTIVE;
    }

    public void complete() {
        if (status != StudyPlanStatus.ACTIVE) {
            throw new DomainRuleViolation(
                    "PLAN_NOT_ACTIVE", "Only an active plan can be completed");
        }
        status = StudyPlanStatus.COMPLETED;
    }

    public StudyPlanId id() {
        return id;
    }

    public LearnerId learnerId() {
        return learnerId;
    }

    public WeeklyTarget weeklyTarget() {
        return weeklyTarget;
    }

    public StudyPeriod period() {
        return period;
    }

    public StudyPlanStatus status() {
        return status;
    }

    @Override
    public boolean equals(Object other) {
        return this == other
                || other instanceof StudyPlan that && id.equals(that.id);
    }

    @Override
    public int hashCode() {
        return id.hashCode();
    }
}
```

Entity giữ state riêng và chỉ thay đổi qua hành vi có quy tắc. activate nhận ngày hiện tại từ caller thay vì tự gọi system clock; test vì thế không phụ thuộc ngày chạy. Equality dựa trên StudyPlanId, không dựa trên mục tiêu, khoảng học hoặc trạng thái có thể thay đổi.

Ví dụ giả định ID ổn định được cấp khi tạo entity (chẳng hạn UUID do ứng dụng sinh). Nếu ID chỉ được database cấp sau insert, phải định nghĩa semantics equality cho entity chưa được lưu; không để mọi entity có ID null bị xem là cùng một entity hoặc làm hash code thay đổi sau khi object đã được đưa vào Set/Map.

## 4. Kiểm thử Value Object bằng đối tượng thuần

Test trực tiếp constructor/factory và phương thức công khai. Không cần mock cho một value object không có dependency.

### 4.1. Kiểm tra miền giá trị và biên

```java
// test/domain/studyplan/WeeklyTargetTest.java
package vn.edu.learning.domain.studyplan;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import vn.edu.learning.domain.shared.DomainRuleViolation;

class WeeklyTargetTest {
    @Test
    void acceptsBothBoundaryValues() {
        assertEquals(1, new WeeklyTarget(1).sessionsPerWeek());
        assertEquals(7, new WeeklyTarget(7).sessionsPerWeek());
    }

    @ParameterizedTest
    @ValueSource(ints = {0, -1, 8, 100})
    void rejectsValuesOutsideAllowedRange(int value) {
        DomainRuleViolation error = assertThrows(
                DomainRuleViolation.class, () -> new WeeklyTarget(value));

        assertEquals("WEEKLY_TARGET_OUT_OF_RANGE", error.code());
    }

    @Test
    void hasValueBasedEqualityAndHashCode() {
        var first = new WeeklyTarget(3);
        var second = new WeeklyTarget(3);

        assertEquals(first, second);
        assertEquals(first.hashCode(), second.hashCode());
    }
}
```

Test boundary values xác nhận cả hai đầu miền hợp lệ; test ngoài miền chứng minh invariant được bảo vệ ngay lúc tạo object. Equality/hash code là một phần semantics của Value Object, không chỉ là chi tiết tiện ích của Java.

### 4.2. Kiểm tra StudyPeriod

```java
// test/domain/studyplan/StudyPeriodTest.java
package vn.edu.learning.domain.studyplan;

import static org.junit.jupiter.api.Assertions.*;

import java.time.LocalDate;
import org.junit.jupiter.api.Test;
import vn.edu.learning.domain.shared.DomainRuleViolation;

class StudyPeriodTest {
    @Test
    void includesBothStartAndEndDates() {
        var start = LocalDate.of(2026, 3, 1);
        var end = LocalDate.of(2026, 3, 31);
        var period = new StudyPeriod(start, end);

        assertTrue(period.includes(start));
        assertTrue(period.includes(end));
        assertFalse(period.includes(start.minusDays(1)));
        assertFalse(period.includes(end.plusDays(1)));
    }

    @Test
    void permitsSingleDayPeriod() {
        var day = LocalDate.of(2026, 3, 1);

        assertEquals(new StudyPeriod(day, day), new StudyPeriod(day, day));
    }

    @Test
    void rejectsEndBeforeStart() {
        var start = LocalDate.of(2026, 3, 2);
        var end = LocalDate.of(2026, 3, 1);

        var error = assertThrows(
                DomainRuleViolation.class,
                () -> new StudyPeriod(start, end));

        assertEquals("END_BEFORE_START", error.code());
    }
}
```

Các test tập trung vào semantics của khoảng ngày: đầu mút, khoảng một ngày và thứ tự ngày. Chúng không kiểm tra cách ORM lưu LocalDate; đó là trách nhiệm của persistence adapter tests.

## 5. Kiểm thử Entity và vòng đời

Entity cần được kiểm tra qua hành vi công khai. Test nên xác nhận trạng thái ban đầu, chuyển trạng thái hợp lệ, chuyển trạng thái không hợp lệ, invariant sau hành vi và equality/hash code theo identity.

### 5.1. Test lifecycle và quy tắc

```java
// test/domain/studyplan/StudyPlanTest.java
package vn.edu.learning.domain.studyplan;

import static org.junit.jupiter.api.Assertions.*;

import java.time.LocalDate;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import vn.edu.learning.domain.learner.LearnerId;
import vn.edu.learning.domain.shared.DomainRuleViolation;

class StudyPlanTest {
    private StudyPlan draft(
            UUID planId, LocalDate startsOn, LocalDate endsOn) {
        return StudyPlan.draft(
                new StudyPlanId(planId),
                new LearnerId(UUID.fromString(
                        "00000000-0000-0000-0000-000000000007")),
                new WeeklyTarget(3),
                new StudyPeriod(startsOn, endsOn));
    }

    @Test
    void activatesAValidDraft() {
        var today = LocalDate.of(2026, 3, 10);
        var plan = draft(
                UUID.fromString("00000000-0000-0000-0000-000000000001"),
                LocalDate.of(2026, 3, 1),
                LocalDate.of(2026, 3, 31));

        plan.activate(today);

        assertEquals(StudyPlanStatus.ACTIVE, plan.status());
    }

    @Test
    void rejectsActivationAfterPeriodHasEnded() {
        var plan = draft(
                UUID.fromString("00000000-0000-0000-0000-000000000002"),
                LocalDate.of(2026, 2, 1),
                LocalDate.of(2026, 2, 28));

        var error = assertThrows(
                DomainRuleViolation.class,
                () -> plan.activate(LocalDate.of(2026, 3, 1)));

        assertEquals("PLAN_PERIOD_EXPIRED", error.code());
        assertEquals(StudyPlanStatus.DRAFT, plan.status());
    }

    @Test
    void onlyAnActivePlanCanBeCompleted() {
        var plan = draft(
                UUID.fromString("00000000-0000-0000-0000-000000000003"),
                LocalDate.of(2026, 3, 1),
                LocalDate.of(2026, 3, 31));

        var error = assertThrows(
                DomainRuleViolation.class, plan::complete);

        assertEquals("PLAN_NOT_ACTIVE", error.code());
        assertEquals(StudyPlanStatus.DRAFT, plan.status());
    }

    @Test
    void activePlanCanBeCompleted() {
        var plan = draft(
                UUID.fromString("00000000-0000-0000-0000-000000000004"),
                LocalDate.of(2026, 3, 1),
                LocalDate.of(2026, 3, 31));
        plan.activate(LocalDate.of(2026, 3, 10));

        plan.complete();

        assertEquals(StudyPlanStatus.COMPLETED, plan.status());
    }

    @Test
    void entityEqualityUsesIdentityNotMutableState() {
        var id = UUID.fromString(
                "00000000-0000-0000-0000-000000000099");
        var first = draft(
                id, LocalDate.of(2026, 3, 1), LocalDate.of(2026, 3, 31));
        var second = draft(
                id, LocalDate.of(2026, 4, 1), LocalDate.of(2026, 4, 30));

        first.activate(LocalDate.of(2026, 3, 10));

        assertEquals(first, second);
        assertEquals(first.hashCode(), second.hashCode());
    }
}
```

Test rejectsActivationAfterPeriodHasEnded còn kiểm tra state không bị thay đổi khi hành vi thất bại. Entity không được cập nhật một phần trước khi ném lỗi.

## 6. Cách viết test domain đáng tin cậy

### 6.1. Tạo object thật, không mock domain object

Với entity/value object thuần, hãy gọi constructor hoặc factory thật. Mock một WeeklyTarget hoặc StudyPlan sẽ bỏ qua chính logic cần kiểm tra. Mock chỉ phù hợp với collaborator nằm ngoài domain object, chẳng hạn output port trong test use case.

### 6.2. Dùng thời gian và dữ liệu xác định

Không dùng LocalDate.now() hoặc Instant.now() trực tiếp trong assertion. Truyền ngày/clock vào hành vi cần thời gian hoặc dùng giá trị cố định. Test phải cho cùng kết quả dù chạy hôm nay hay vài tháng sau.

### 6.3. Test hành vi, không test cấu trúc nội bộ

Không dùng reflection để đọc private field, không kiểm tra số getter hoặc cách class lưu dữ liệu. Kiểm tra kết quả qua state/query công khai và hành vi nghiệp vụ. Nếu test phải biết quá nhiều chi tiết private, có thể API domain chưa thể hiện đúng hành vi hoặc class đang gánh quá nhiều trách nhiệm.

### 6.4. Bao phủ biên và chuyển trạng thái

Với Value Object, kiểm tra giá trị nhỏ nhất/lớn nhất hợp lệ, ngay ngoài biên, null/empty nếu kiểu cho phép và equality/hash code. Với Entity, kiểm tra state ban đầu, transition hợp lệ, transition bị cấm, state sau lỗi và identity khi thuộc tính nghiệp vụ thay đổi.

Không cần viết test cho mọi getter đơn giản nếu chúng không có logic. Tập trung vào invariant và quyết định nghiệp vụ.

## 7. Vì sao không khởi động framework?

Một domain unit test chỉ cần JVM và test runner như JUnit. Nó không cần:

- SpringBootTest, DataJpaTest hoặc application context.
- Database, Docker container hoặc migration.
- Mock HTTP client, message broker hay filesystem nếu domain không phụ thuộc chúng.
- JPA entity manager hoặc repository.

Nếu một entity cần Spring để được tạo, hoặc một value object cần kết nối database để xác minh miền giá trị, hãy xem lại thiết kế. Có thể framework annotation đang nằm nhầm trong domain, hoặc invariant đang bị đặt ở persistence/application thay vì domain.

Ví dụ dependency tối thiểu cho test source với Gradle:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}

tasks.test {
    useJUnitPlatform()
}
```

Phiên bản chỉ là ví dụ; dùng phiên bản JUnit được quản lý bởi build hiện tại. Không thêm Spring test dependency chỉ để chạy domain unit tests.

## 8. Phân biệt domain unit test với các loại test khác

| Loại test | Phạm vi | Có khởi động framework/database? |
| --- | --- | --- |
| Value Object unit test | Miền giá trị, equality, phép toán | Không |
| Entity unit test | Invariant, hành vi, lifecycle | Không |
| Application unit test | Use case với fake/mock ports | Thường không |
| Persistence integration test | Mapping, query, transaction | Có thể cần database/framework |
| Web/API integration test | Serialization, routing, HTTP mapping | Thường có |
| Architecture test | Quy tắc package/dependency | Có thể dùng công cụ chuyên biệt |

Một test domain pass không chứng minh JPA mapping đúng hoặc API trả JSON đúng. Ngược lại, integration test pass cũng không thay thế được bộ test domain nhanh và tập trung.

## 9. Anti-pattern thường gặp

| Anti-pattern | Vì sao có hại | Cách sửa |
| --- | --- | --- |
| Dùng SpringBootTest cho mọi domain test | Chậm và phụ thuộc môi trường | Khởi tạo object trực tiếp |
| Mock entity/value object | Bỏ qua logic cần kiểm tra | Dùng instance thật |
| Test private field bằng reflection | Khóa test vào triển khai | Test hành vi công khai |
| Entity chỉ có getter/setter | Invariant nằm rải rác ở service | Đưa hành vi vào entity/value object |
| Value Object mutable | Equality/hash code có thể đổi khi đang dùng làm key | Thiết kế bất biến |
| Entity equality theo mọi field | Thay đổi trạng thái làm thay đổi identity | So sánh theo ID |
| Dùng thời gian hệ thống trong test | Test phụ thuộc ngày chạy | Truyền ngày/Clock |
| Test chỉ happy path | Bỏ sót biên và transition bị cấm | Test boundary và invalid state |
| Dùng integration test thay mọi unit test | Feedback chậm, khó định vị lỗi | Chia test theo boundary |

## 10. Quy trình xây dựng bộ test domain

1. Liệt kê invariant của từng entity/value object từ quy tắc nghiệp vụ.
2. Xác định identity của entity và thành phần equality của value object.
3. Tạo model thuần, không import framework/persistence.
4. Viết test miền giá trị, null/boundary và equality cho value object.
5. Viết test state ban đầu, transition hợp lệ và transition bị cấm cho entity.
6. Kiểm tra object không đổi trạng thái khi hành vi thất bại.
7. Dùng dữ liệu và thời gian cố định; tránh mock domain object.
8. Chạy test độc lập, sau đó chạy toàn bộ suite ở bước CI phù hợp.
9. Đặt integration tests riêng cho persistence, HTTP và framework adapters.

## 11. Kết luận

Kiểm thử entity và Value Object bằng đối tượng thuần giúp xác minh quy tắc miền nhanh, rõ và không phụ thuộc Spring, JPA hay database. Value Object cần được kiểm tra miền giá trị, tính bất biến và equality theo giá trị; Entity cần được kiểm tra identity, invariant và các chuyển trạng thái qua hành vi công khai.

Giữ test domain ở mức JVM/JUnit, dùng ngày và dữ liệu xác định, tạo object thật và tập trung vào kết quả nghiệp vụ. Những vấn đề về mapping, transaction, HTTP và wiring thuộc các adapter/integration tests riêng. Cách phân lớp này giúp phát hiện lỗi đúng nơi sở hữu quy tắc và giữ domain độc lập với framework.

**Câu hỏi tự đánh giá:** Nếu bỏ Spring context, database và mọi adapter khỏi test, tôi vẫn có thể tạo entity/value object, kích hoạt hành vi và chứng minh các invariant quan trọng đúng hoặc bị từ chối không? Nếu có, domain đang đủ độc lập để được kiểm thử như mô hình nghiệp vụ thuần.
