# Kiểm tra trạng thái và hành vi quan sát được thay vì chi tiết triển khai

Một test tốt mô tả điều người dùng hoặc thành phần gọi có thể quan sát: kết quả nghiệp vụ, trạng thái của aggregate, sự kiện được công bố hoặc side effect thuộc contract. Test không nên phụ thuộc vào tên biến private, cấu trúc collection nội bộ, số lần gọi helper hay thứ tự những lời gọi không có ý nghĩa với contract.

Trong Clean Architecture, Domain được kiểm tra qua hành vi công khai của entity, value object và domain service. Application được kiểm tra qua kết quả Use Case và thay đổi quan sát được qua các port. Adapter được kiểm tra qua contract với hệ thống bên ngoài. Cách phân lớp này giúp test bảo vệ chính sách nghiệp vụ trong khi cho phép thay đổi cấu trúc triển khai theo Dependency Rule.

Bài thuộc chương **Kiểm thử miền** của module SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE. Trọng tâm là **“Kiểm tra trạng thái và hành vi quan sát được thay vì chi tiết triển khai”**.

## 1. Xác định điều gì là hành vi quan sát được

Một hành vi quan sát được là kết quả có ý nghĩa bên ngoài boundary của đối tượng đang kiểm thử.

| Có thể kiểm tra | Không nên khóa chặt |
| --- | --- |
| Ghi danh thành công làm số học viên tăng | Aggregate dùng HashSet hay List |
| Ghi danh trùng bị từ chối và trạng thái không đổi | Private method kiểm tra duplicate tên gì |
| Use Case trả kết quả CourseFull | Use Case gọi helper theo thứ tự nào |
| Adapter gửi đúng amount và idempotency key theo port contract | Adapter gọi SDK qua bao nhiêu method nội bộ |
| Event nghiệp vụ được phát theo contract | Tên biến hoặc cấu trúc object trung gian |

Không có nghĩa là tuyệt đối không kiểm tra tương tác. Tương tác là hành vi quan sát được khi nó thuộc contract: ví dụ Use Case phải yêu cầu cổng thanh toán authorize đúng số tiền, hoặc consumer phải ACK sau khi xử lý thành công. Cần tránh kiểm tra những lời gọi chỉ phản ánh cách code được tổ chức.

## 2. Chọn đúng lớp test theo boundary

| Lớp | Đối tượng kiểm thử | Điều cần quan sát |
| --- | --- | --- |
| Domain | Entity, value object, domain service | Kết quả nghiệp vụ, invariant, trạng thái |
| Application | Use Case, Process Manager | Kết quả Use Case, state transition, command/event theo contract |
| Adapter | Repository, HTTP/message/payment adapter | Mapping dữ liệu, protocol, error translation |
| Integration | Database, broker, framework wiring | Transaction, serialization, delivery, cấu hình thực |

Domain test thường chạy nhanh và không cần Spring, ORM, broker hoặc database. Nếu một test Domain cần khởi động toàn bộ application context, có thể boundary đang bị trộn hoặc test đang kiểm tra quá nhiều thứ cùng lúc.

## 3. Ví dụ Domain: aggregate Course và quy tắc ghi danh

Giả sử một khóa học có sức chứa hữu hạn. Quy tắc cần bảo vệ:

- Sức chứa phải lớn hơn 0.
- Một học viên chỉ được ghi danh một lần.
- Không được ghi danh khi khóa học đã đủ chỗ.
- Khi thao tác bị từ chối, trạng thái ghi danh không thay đổi.

Model công khai:

~~~java
// domain/course/LearnerId.java
package com.acme.learning.domain.course;

public record LearnerId(String value) {
    public LearnerId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("LEARNER_ID_REQUIRED");
        }
    }
}
~~~

~~~java
// domain/course/EnrollmentResult.java
package com.acme.learning.domain.course;

public enum EnrollmentResult {
    ENROLLED,
    ALREADY_ENROLLED,
    COURSE_FULL
}
~~~

~~~java
// domain/course/Course.java
package com.acme.learning.domain.course;

import java.util.HashSet;
import java.util.Set;

public final class Course {
    private final String id;
    private final int capacity;
    private final Set<LearnerId> learners = new HashSet<>();

    public Course(String id, int capacity) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("COURSE_ID_REQUIRED");
        }
        if (capacity <= 0) {
            throw new IllegalArgumentException("CAPACITY_MUST_BE_POSITIVE");
        }
        this.id = id;
        this.capacity = capacity;
    }

    public EnrollmentResult enroll(LearnerId learnerId) {
        if (learners.contains(learnerId)) {
            return EnrollmentResult.ALREADY_ENROLLED;
        }
        if (learners.size() >= capacity) {
            return EnrollmentResult.COURSE_FULL;
        }

        learners.add(learnerId);
        return EnrollmentResult.ENROLLED;
    }

    public String id() {
        return id;
    }

    public boolean hasLearner(LearnerId learnerId) {
        return learners.contains(learnerId);
    }

    public int enrolledCount() {
        return learners.size();
    }

    public int remainingSeats() {
        return capacity - learners.size();
    }
}
~~~

Người gọi chỉ thấy thao tác enroll và các truy vấn trạng thái có ý nghĩa. Cách lưu học viên bằng Set là chi tiết nội bộ; có thể đổi sang cấu trúc khác mà không phải viết lại test nếu contract vẫn giữ nguyên.

## 4. Test kết quả và trạng thái sau hành động

Test thành công phải chứng minh cả kết quả trả về lẫn trạng thái quan sát được:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CourseTest {
    @Test
    void enrollingLearnerConsumesOneSeat() {
        var course = new Course("course-1", 2);
        var learner = new LearnerId("learner-1");

        var result = course.enroll(learner);

        assertEquals(EnrollmentResult.ENROLLED, result);
        assertTrue(course.hasLearner(learner));
        assertEquals(1, course.enrolledCount());
        assertEquals(1, course.remainingSeats());
    }
}
~~~

Test từ chối ghi danh trùng:

~~~java
@Test
void duplicateEnrollmentIsRejectedWithoutChangingState() {
    var course = new Course("course-1", 2);
    var learner = new LearnerId("learner-1");

    assertEquals(EnrollmentResult.ENROLLED, course.enroll(learner));
    int countBeforeRetry = course.enrolledCount();

    var retryResult = course.enroll(learner);

    assertEquals(EnrollmentResult.ALREADY_ENROLLED, retryResult);
    assertEquals(countBeforeRetry, course.enrolledCount());
    assertEquals(1, course.remainingSeats());
}
~~~

Test hết chỗ:

~~~java
@Test
void fullCourseRejectsAnotherLearnerWithoutMutation() {
    var course = new Course("course-1", 1);
    var first = new LearnerId("learner-1");
    var second = new LearnerId("learner-2");

    assertEquals(EnrollmentResult.ENROLLED, course.enroll(first));
    int countBeforeAttempt = course.enrolledCount();

    var result = course.enroll(second);

    assertEquals(EnrollmentResult.COURSE_FULL, result);
    assertEquals(countBeforeAttempt, course.enrolledCount());
    assertTrue(course.hasLearner(first));
    assertFalse(course.hasLearner(second));
    assertEquals(0, course.remainingSeats());
}
~~~

Các assertion mô tả contract: ai được ghi danh, kết quả là gì và trạng thái cuối cùng ra sao. Test không cần biết aggregate có gọi method private nào hoặc collection được cập nhật theo cách nào.

## 5. Kiểm tra invariant ở các giá trị biên

Các điều kiện khởi tạo cũng là hành vi công khai:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class CourseValidationTest {
    @ParameterizedTest
    @ValueSource(ints = {0, -1, -10})
    void capacityMustBePositive(int invalidCapacity) {
        assertThrows(
                IllegalArgumentException.class,
                () -> new Course("course-1", invalidCapacity));
    }

    @Test
    void learnerIdMustNotBeBlank() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new LearnerId("  "));
    }
}
~~~

Ngoài các ví dụ đơn lẻ, hãy kiểm tra invariant sau một chuỗi thao tác: số học viên không âm, không vượt capacity và một learner không xuất hiện hai lần. Với Domain có nhiều tổ hợp trạng thái, property-based testing có thể sinh nhiều chuỗi command để tìm trường hợp biên mà test ví dụ chưa bao phủ.

Không nên assert message exception dài hoặc phụ thuộc thư viện nếu contract chỉ cam kết loại lỗi. Chỉ kiểm tra error code/message khi chúng thực sự là dữ liệu công khai mà caller dựa vào.

## 6. Tránh test theo chi tiết triển khai

Ví dụ test dễ vỡ:

~~~java
// PHẢN VÍ DỤ: khóa chặt cách cài đặt.
@Test
void enrollmentUsesHashSet() {
    assertTrue(course.internalLearners() instanceof HashSet);
}
~~~

Test này sẽ thất bại khi đổi collection, dù hành vi ghi danh vẫn đúng. Một phản ví dụ khác là verify số lần gọi một private collaborator chỉ để chứng minh thuật toán đang dùng đúng cấu trúc mong muốn:

~~~java
// PHẢN VÍ DỤ: test implementation detail.
verify(courseRepository, times(1)).findById("course-1");
verify(mapper, times(1)).toDomain(any());
verify(courseRepository, times(1)).save(any());
~~~

Các assertion tương tác trên có thể phù hợp nếu contract của Use Case yêu cầu một thao tác cụ thể, nhưng thường chúng không chứng minh trạng thái nghiệp vụ cuối cùng. Với test hành vi, dùng fake repository và kiểm tra kết quả đã lưu hoặc trạng thái trả ra.

## 7. Test Use Case bằng fake port và trạng thái quan sát được

Giả sử Use Case tải Course, gọi Domain và lưu aggregate khi ghi danh thành công. Fake repository giữ dữ liệu trong bộ nhớ để test Application mà không cần database:

~~~java
// application/port/out/CourseRepository.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.course.Course;
import java.util.Optional;

public interface CourseRepository {
    Optional<Course> findById(String courseId);
    void save(Course course);
}
~~~

Kết quả Use Case nên có kiểu tường minh:

~~~java
// application/model/EnrollLearnerResult.java
package com.acme.learning.application.model;

import com.acme.learning.domain.course.EnrollmentResult;

public sealed interface EnrollLearnerResult
        permits EnrollLearnerResult.CourseNotFound,
                EnrollLearnerResult.Completed {
    record CourseNotFound() implements EnrollLearnerResult {}
    record Completed(EnrollmentResult outcome)
            implements EnrollLearnerResult {}
}
~~~

~~~java
// application/usecase/EnrollLearnerInteractor.java
package com.acme.learning.application.usecase;

import com.acme.learning.application.model.EnrollLearnerResult;
import com.acme.learning.application.port.out.CourseRepository;
import com.acme.learning.domain.course.*;
import java.util.Optional;

public final class EnrollLearnerInteractor {
    private final CourseRepository courses;

    public EnrollLearnerInteractor(CourseRepository courses) {
        this.courses = courses;
    }

    public EnrollLearnerResult execute(String courseId, LearnerId learnerId) {
        Optional<Course> found = courses.findById(courseId);
        if (found.isEmpty()) {
            return new EnrollLearnerResult.CourseNotFound();
        }

        Course course = found.get();
        EnrollmentResult outcome = course.enroll(learnerId);
        if (outcome == EnrollmentResult.ENROLLED) {
            courses.save(course);
        }
        return new EnrollLearnerResult.Completed(outcome);
    }
}
~~~

Fake repository:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryCourseRepository implements CourseRepository {
    private final Map<String, Course> data = new HashMap<>();
    private int saveCount;

    void add(Course course) {
        data.put(course.id(), course);
    }

    @Override
    public Optional<Course> findById(String id) {
        return Optional.ofNullable(data.get(id));
    }

    @Override
    public void save(Course course) {
        data.put(course.id(), course);
        saveCount++;
    }

    int saveCount() {
        return saveCount;
    }
}
~~~

Test Use Case bằng result và trạng thái:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

@Test
void useCaseReturnsEnrollmentOutcomeAndExposesUpdatedState() {
    var repository = new InMemoryCourseRepository();
    var course = new Course("course-1", 2);
    repository.add(course);

    var useCase = new EnrollLearnerInteractor(repository);
    var result = useCase.execute(
            "course-1", new LearnerId("learner-1"));

    assertEquals(
            new EnrollLearnerResult.Completed(EnrollmentResult.ENROLLED),
            result);
    assertEquals(1,
            repository.findById("course-1").orElseThrow().enrolledCount());
    assertEquals(1, repository.saveCount());
}
~~~

Fake trên giữ cùng object reference để ví dụ ngắn gọn; saveCount cho biết Use Case đã yêu cầu lưu qua port. Trong test cần mô phỏng persistence chặt hơn, hãy lưu snapshot khi save và trả bản sao khi load. Integration test mới xác minh mapping và transaction thực tế.

## 8. Khi nào kiểm tra tương tác là đúng?

Không phải mọi interaction assertion đều xấu. Hãy kiểm tra tương tác khi nó là một phần của contract quan sát được:

- Use Case phát command thanh toán với đúng order ID, amount và idempotency key.
- Consumer chỉ ACK message sau khi transaction commit.
- Adapter gửi request với tenant scope hoặc correlation ID bắt buộc.
- Khi hành động bị từ chối, không phát business event hoặc không gọi cổng ghi dữ liệu.

Ngược lại, không nên kiểm tra số lần gọi helper, thứ tự truy vấn không ảnh hưởng kết quả hoặc việc một class cụ thể được khởi tạo. Nếu refactor implementation mà hành vi contract không đổi, test nên tiếp tục pass.

Nguyên tắc thực tế: **assert state/result trước; assert interaction chỉ khi tương tác mang ý nghĩa nghiệp vụ hoặc giao thức**.

## 9. Kiểm thử quy tắc phụ thuộc thời gian một cách xác định

Nếu Domain có quy tắc hết hạn, không dùng Thread.sleep để đợi thời gian trôi. Tiêm Clock hoặc truyền Instant vào hành vi để test điều kiện biên xác định.

~~~java
public boolean isExpired(Instant now) {
    return !now.isBefore(expiresAt);
}
~~~

~~~java
@Test
void subscriptionExpiresAtExactBoundary() {
    var expiry = Instant.parse("2026-12-01T10:00:00Z");
    var subscription = new Subscription(expiry);

    assertFalse(subscription.isExpired(
            Instant.parse("2026-12-01T09:59:59Z")));
    assertTrue(subscription.isExpired(expiry));
}
~~~

Test kiểm tra kết quả tại trước, đúng và sau thời điểm hết hạn. Nó không phụ thuộc tốc độ máy hoặc scheduler.

## 10. Phân biệt unit test với integration test

Unit test Domain xác minh quy tắc độc lập. Nó không chứng minh transaction database, unique constraint, broker delivery hoặc ORM mapping hoạt động đúng.

| Câu hỏi | Loại test phù hợp |
| --- | --- |
| Ghi danh trùng có bị từ chối? | Domain unit test |
| Use Case trả CourseFull và không tạo event thành công? | Application test với fake ports |
| Repository lưu/đọc đúng Course? | Persistence integration test |
| Transaction rollback khi save thất bại? | Database integration test |
| Message duplicate không gây side effect lần hai? | Consumer integration test |
| Dependency Rule không bị đảo chiều? | Architecture test/static analysis |

Giữ unit test nhanh và nhiều; thêm integration test đúng nơi cần chứng minh semantics của framework hoặc hạ tầng. Không dùng mock database để kết luận transaction thật đã hoạt động.

## 11. Dùng mutation và coverage đúng cách

Code coverage cho biết dòng/nhánh đã chạy, không chứng minh assertion có giá trị. Test có thể chạy qua điều kiện capacity nhưng không phát hiện nếu điều kiện bị xóa.

Mutation testing cố ý thay đổi code, ví dụ:

- Bỏ kiểm tra duplicate.
- Đổi >= capacity thành > capacity.
- Luôn trả ENROLLED.
- Không thêm learner vào aggregate.

Test tốt phải thất bại trước các mutation làm sai hành vi. Không cần đặt mục tiêu 100% coverage bằng cách test getter hoặc private helper; ưu tiên invariant và nhánh nghiệp vụ có rủi ro.

## 12. Checklist review

- [ ] Test được đặt tên theo hành vi và kết quả, không theo method private.
- [ ] Có test thành công, từ chối và trạng thái không đổi khi thất bại.
- [ ] Assert kết quả trả về cùng trạng thái quan sát được.
- [ ] Invariant được kiểm tra tại giá trị biên.
- [ ] Test không phụ thuộc collection, field private hoặc thứ tự helper.
- [ ] Fake port giữ contract đủ gần để test Application có ý nghĩa.
- [ ] Interaction assertion chỉ dùng khi tương tác thuộc contract.
- [ ] Quy tắc thời gian dùng Clock/Instant xác định, không dùng sleep.
- [ ] Database, broker và framework semantics được kiểm tra ở integration test.
- [ ] Coverage được xem cùng chất lượng assertion; mutation test được dùng khi phù hợp.
- [ ] Refactor nội bộ mà không đổi hành vi không làm test thất bại.

## 13. Tổng kết

Kiểm thử miền tốt bảo vệ **quy tắc và kết quả mà bên ngoài có thể quan sát**, không đóng băng cách cài đặt bên trong.

- Kiểm tra trạng thái trước/sau, kết quả nghiệp vụ và invariant.
- Test Domain trực tiếp qua public behavior, không cần framework.
- Test Application qua Use Case và fake ports; kiểm tra result cùng state transition.
- Kiểm tra interaction khi nó là một phần của contract, không phải chỉ vì mock có thể verify.
- Dùng integration test cho transaction, persistence, broker và framework.
- Refactor cấu trúc nội bộ mà giữ nguyên hành vi nên không buộc phải sửa test.

Câu hỏi review cuối cùng: **“Nếu thay HashSet bằng một cấu trúc khác hoặc tách Course thành nhiều class, các test có tiếp tục chứng minh học viên không thể ghi danh trùng hay vượt sức chứa không?”** Nếu test vẫn bảo vệ được invariant mà không biết cách triển khai, chúng đang kiểm tra đúng điều quan trọng.
