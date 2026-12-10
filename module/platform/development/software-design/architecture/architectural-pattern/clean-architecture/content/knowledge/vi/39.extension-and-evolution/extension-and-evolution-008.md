# Theo dõi độ lan truyền của thay đổi và điều chỉnh ranh giới khi nghiệp vụ phát triển

Một kiến trúc tốt không phải là kiến trúc không có thay đổi xuyên nhiều lớp. Khi thêm một capability mới, thay đổi hợp lý thường đi từ adapter vào Use Case, qua Domain policy và tới một output port cần thiết. Vấn đề xuất hiện khi một thay đổi nhỏ buộc nhiều module không liên quan phải sửa, hoặc một thay đổi ở database/provider làm lộ chi tiết công nghệ vào Domain và Application.

**Độ lan truyền của thay đổi** mô tả phạm vi thành phần phải sửa để đáp ứng một yêu cầu. Theo dõi nó giúp nhận ra boundary nào đang bảo vệ đúng chính sách, boundary nào đang đặt sai và khi nào nên tách hoặc gộp module. Bài thuộc chương **Mở rộng và tiến hóa** của module SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE, hướng tới tách chính sách nghiệp vụ khỏi giao diện, database và framework theo Dependency Rule.

Trọng tâm là **“Theo dõi độ lan truyền của thay đổi và điều chỉnh ranh giới khi nghiệp vụ phát triển”**.

## 1. Thay đổi lan truyền như thế nào?

Khi một yêu cầu mới xuất hiện, các thành phần có thể bị tác động theo những con đường khác nhau:

- **Thay đổi nghiệp vụ:** thay invariant, policy hoặc quyết định của Domain.
- **Thay đổi Use Case:** thay trình tự điều phối hoặc contract của Application.
- **Thay đổi giao diện:** thay request, response, status hoặc giao thức.
- **Thay đổi hạ tầng:** thay schema, ORM, provider SDK, broker hoặc cách triển khai.
- **Thay đổi vận hành:** thêm metric, audit, retry, timeout hoặc yêu cầu quan sát.

Một yêu cầu có thể chạm nhiều layer mà vẫn hợp lý. Ví dụ thêm trạng thái “đang chờ” cho API đăng ký khóa học cần thay Application result và HTTP presenter. Điều đáng lo là đổi cách lưu trữ lại buộc sửa controller, hoặc đổi response JSON lại buộc Domain thay đổi.

~~~mermaid
flowchart TD
    CHANGE["Yêu cầu thay đổi"] --> IMPACT["Phân tích tác động"]
    IMPACT --> DOMAIN["Domain policy"]
    IMPACT --> APP["Application / Use Case"]
    IMPACT --> IN["Inbound adapter"]
    IMPACT --> OUT["Outbound adapter"]
    DOMAIN --> TEST["Tests và contract"]
    APP --> TEST
    IN --> TEST
    OUT --> TEST
    TEST --> REVIEW["Đánh giá phạm vi thực tế"]
    REVIEW --> BOUNDARY["Giữ, tách hoặc gộp boundary"]
~~~

Mục tiêu không phải giảm số file thay đổi bằng mọi giá. Mục tiêu là giữ thay đổi trong phạm vi có cùng lý do thay đổi, đồng thời cho phép các boundary cần phối hợp trao đổi qua contract ổn định.

## 2. Phân biệt lan truyền có chủ đích và lan truyền ngoài dự kiến

| Yêu cầu | Thành phần dự kiến thay đổi | Dấu hiệu lan truyền bất thường |
| --- | --- | --- |
| Quy tắc xếp hàng chờ thay đổi | Domain policy, Use Case và waitlist adapter nếu contract đổi | HTTP controller phải import SQL/ORM để quyết định vị trí |
| Đổi PostgreSQL sang database khác | Persistence adapter, migration, adapter integration tests | Domain entity hoặc Use Case phải đổi theo dialect |
| Đổi format lỗi REST | HTTP presenter/response DTO và controller test | Application result phải chứa ResponseEntity |
| Thêm message broker | Messaging adapter, wiring và contract cần thiết | Use Case phụ thuộc KafkaTemplate |
| Thay quy tắc đủ điều kiện đăng ký | Domain policy và các Use Case dùng policy đó | Mỗi controller tự triển khai một bản quy tắc riêng |

Một feature có thể cần thay nhiều layer theo chiều dọc. Đó là propagation có chủ đích nếu mỗi layer chỉ chuyển đổi hoặc thực thi trách nhiệm của mình. Propagation bất thường xảy ra khi một layer phải biết chi tiết thuộc layer khác hoặc khi các module không liên quan cùng bị sửa vì một contract không ổn định.

## 3. Ghi nhận phạm vi thay đổi thay vì dựa vào cảm giác

Sau mỗi thay đổi đáng kể, ghi lại một change-impact record ngắn:

| Trường | Câu hỏi cần trả lời |
| --- | --- |
| Trigger | Yêu cầu hoặc sự cố nào tạo ra thay đổi? |
| Policy owner | Quy tắc nghiệp vụ thuộc Domain/module nào? |
| Expected scope | Những package, module và adapter nào dự kiến phải sửa? |
| Actual scope | Những thành phần nào thực tế đã thay đổi? |
| Unexpected edges | Có dependency, API hoặc module không liên quan nào bị kéo vào không? |
| Test impact | Test nào phải sửa và vì sao? |
| Follow-up | Cần giữ boundary, đổi contract, tách hay gộp module? |

Ví dụ:

~~~text
Change: Cho phép đưa học viên vào danh sách chờ khi khóa học đã đủ chỗ
Policy owner: Course registration
Expected: Domain registration policy, RegisterLearner use case,
          Waitlist port/adapter, HTTP response contract
Actual: Domain, Application, HTTP presenter, PostgreSQL adapter
Unexpected: CourseJpaEntity được import trong controller
Action: Chuyển persistence detail về adapter; giữ presenter chỉ biết
        RegistrationResult
~~~

Ghi lại lý do quan trọng hơn chỉ đếm file. Nếu presenter đổi vì API cần biểu diễn trạng thái mới thì đó là thay đổi contract có chủ đích. Nếu presenter phải sửa vì một cột database được đổi tên, đó là dấu hiệu persistence model đã rò ra ngoài.

## 4. Theo dõi lịch sử đồng thay đổi

Một lần thay đổi riêng lẻ chưa đủ để kết luận boundary sai. Hãy xem lịch sử nhiều feature và tìm các package thường xuyên cùng xuất hiện trong một pull request hoặc commit.

Có thể khám phá file đã thay đổi trong Git:

~~~bash
git log --since="90 days ago" --name-only --pretty=format:
~~~

Để xem các lần thay đổi liên quan tới một khu vực:

~~~bash
git log --since="90 days ago" --oneline --name-only -- src/main/java/com/acme/learning
~~~

Khi đọc lịch sử, phân biệt:

- **Co-change có lý do:** Use Case và một adapter cùng thay đổi vì thêm capability mới.
- **Co-change do coupling:** đổi một field persistence khiến nhiều caller phải sửa.
- **Co-change do refactor diện rộng:** rename/package move hoặc formatting làm nhiễu thống kê.
- **Co-change do contract chung:** nhiều module cùng cập nhật một schema hoặc API được quản lý tập trung.

Không lấy số lần đồng thay đổi làm bằng chứng duy nhất. Kết hợp lịch sử với dependency graph, ownership của policy, contract test và nguyên nhân của từng lần sửa.

## 5. Ví dụ tiến hóa: từ đăng ký khóa học tới danh sách chờ

Ban đầu, Use Case chỉ cho phép đăng ký nếu khóa học còn chỗ. Sau khi sản phẩm phát triển, yêu cầu mới là: nếu khóa học đã đầy và bật chế độ waitlist, học viên được đưa vào hàng chờ theo thứ tự.

Một thiết kế kém thường gom HTTP, policy, persistence và email vào một service:

~~~java
// PHẢN VÍ DỤ: service trộn nhiều lý do thay đổi.
public class CourseRegistrationService {
    private final CourseJpaRepository courses;
    private final EnrollmentJpaRepository enrollments;
    private final JavaMailSender mail;
    private final ObjectMapper mapper;

    public ResponseEntity<?> register(HttpServletRequest request) {
        // Parse HTTP, đọc entity JPA, quyết định chỗ trống,
        // ghi enrollment, xếp hàng và gửi email tại cùng một nơi.
        // ...
        return ResponseEntity.ok().build();
    }
}
~~~

Khi thêm waitlist, class này phải biết thêm queue schema, thứ tự ưu tiên, response HTTP và cách gửi email. Khi thay mail provider hoặc database, cùng class lại tiếp tục thay đổi. Những lý do thay đổi độc lập bị gom vào một boundary.

## 6. Đặt policy trong Domain và điều phối trong Application

Domain giữ invariant cơ bản của Course:

~~~java
// domain/course/Course.java
package com.acme.learning.domain.course;

public final class Course {
    private final String id;
    private final int capacity;
    private final boolean waitlistEnabled;
    private int enrolledCount;

    public Course(
            String id, int capacity, int enrolledCount, boolean waitlistEnabled) {
        if (capacity <= 0 || enrolledCount < 0 || enrolledCount > capacity) {
            throw new IllegalArgumentException("INVALID_COURSE_CAPACITY");
        }
        this.id = id;
        this.capacity = capacity;
        this.enrolledCount = enrolledCount;
        this.waitlistEnabled = waitlistEnabled;
    }

    public boolean hasSeat() {
        return enrolledCount < capacity;
    }

    public boolean waitlistEnabled() {
        return waitlistEnabled;
    }

    public void enroll() {
        if (!hasSeat()) throw new IllegalStateException("COURSE_FULL");
        enrolledCount++;
    }

    public String id() { return id; }
    public int enrolledCount() { return enrolledCount; }
}
~~~

Danh sách chờ có vòng đời và thứ tự riêng, nên có thể sở hữu aggregate/port riêng khi quy tắc của nó phát triển:

~~~java
// domain/waitlist/WaitlistEntry.java
package com.acme.learning.domain.waitlist;

import java.time.Instant;
import java.util.UUID;

public record WaitlistEntry(
        String id, String courseId, String learnerId, Instant createdAt) {
    public static WaitlistEntry create(
            String courseId, String learnerId, Instant now) {
        if (courseId == null || courseId.isBlank()
                || learnerId == null || learnerId.isBlank()) {
            throw new IllegalArgumentException("INVALID_WAITLIST_ENTRY");
        }
        return new WaitlistEntry(
                UUID.randomUUID().toString(), courseId, learnerId, now);
    }
}
~~~

Application định nghĩa input/output contract:

~~~java
// application/model/RegisterLearnerCommand.java
package com.acme.learning.application.model;

public record RegisterLearnerCommand(String courseId, String learnerId) {}
~~~

~~~java
// application/model/RegistrationResult.java
package com.acme.learning.application.model;

public sealed interface RegistrationResult
        permits RegistrationResult.CourseNotFound,
                RegistrationResult.Enrolled,
                RegistrationResult.Waitlisted,
                RegistrationResult.CourseFull {
    record CourseNotFound() implements RegistrationResult {}
    record Enrolled(String courseId, String learnerId)
            implements RegistrationResult {}
    record Waitlisted(String courseId, String learnerId, int position)
            implements RegistrationResult {}
    record CourseFull() implements RegistrationResult {}
}
~~~

Output ports chỉ thể hiện capability Use Case cần:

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

~~~java
// application/port/out/EnrollmentRepository.java
package com.acme.learning.application.port.out;

public interface EnrollmentRepository {
    void add(String courseId, String learnerId);
}
~~~

~~~java
// application/port/out/WaitlistRepository.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.waitlist.WaitlistEntry;

public interface WaitlistRepository {
    // Thêm vào cuối hàng một cách nguyên tử và trả về vị trí được cấp.
    int enqueue(WaitlistEntry entry);
}
~~~

## 7. Use Case phối hợp các boundary mới

Input port và interactor điều phối policy, không biết REST hay database cụ thể:

~~~java
// application/port/in/RegisterLearnerUseCase.java
package com.acme.learning.application.port.in;

import com.acme.learning.application.model.*;

public interface RegisterLearnerUseCase {
    RegistrationResult execute(RegisterLearnerCommand command);
}
~~~

~~~java
// application/usecase/RegisterLearnerInteractor.java
package com.acme.learning.application.usecase;

import com.acme.learning.application.model.*;
import com.acme.learning.application.port.in.RegisterLearnerUseCase;
import com.acme.learning.application.port.out.*;
import com.acme.learning.domain.waitlist.WaitlistEntry;
import java.time.Clock;

public final class RegisterLearnerInteractor implements RegisterLearnerUseCase {
    private final CourseRepository courses;
    private final EnrollmentRepository enrollments;
    private final WaitlistRepository waitlist;
    private final Clock clock;

    public RegisterLearnerInteractor(
            CourseRepository courses,
            EnrollmentRepository enrollments,
            WaitlistRepository waitlist,
            Clock clock) {
        this.courses = courses;
        this.enrollments = enrollments;
        this.waitlist = waitlist;
        this.clock = clock;
    }

    @Override
    public RegistrationResult execute(RegisterLearnerCommand command) {
        var course = courses.findById(command.courseId()).orElse(null);
        if (course == null) return new RegistrationResult.CourseNotFound();

        if (course.hasSeat()) {
            course.enroll();
            courses.save(course);
            enrollments.add(course.id(), command.learnerId());
            return new RegistrationResult.Enrolled(
                    course.id(), command.learnerId());
        }

        if (!course.waitlistEnabled()) {
            return new RegistrationResult.CourseFull();
        }

        var entry = WaitlistEntry.create(
                course.id(), command.learnerId(), clock.instant());
        int position = waitlist.enqueue(entry);
        return new RegistrationResult.Waitlisted(
                course.id(), command.learnerId(), position);
    }
}
~~~

Clock được inject để test thời gian một cách xác định. Interactor không import Spring, JPA, HTTP hoặc email SDK. HTTP presenter có thể ánh xạ Enrolled thành 201, Waitlisted thành 202 hoặc 200 theo contract API, và CourseFull thành 409; một message consumer có thể dùng cùng input port nhưng biểu diễn kết quả theo giao thức khác.

Ví dụ trên tập trung vào ranh giới và luồng điều phối. Trong production, cập nhật số chỗ, tạo enrollment và enqueue cần transaction/concurrency semantics rõ ràng. Có thể dùng optimistic locking trên Course, atomic reservation ở persistence adapter và queue position được cấp trong transaction. Không dùng một lần đọc hasSeat() đơn lẻ để bảo đảm chống overbooking khi có request đồng thời.

## 8. Kiểm thử hành vi sau khi thêm capability

Fake adapter giúp kiểm tra Application mà không cần khởi động database:

~~~java
package com.acme.learning.application.usecase;

import com.acme.learning.application.port.out.CourseRepository;
import com.acme.learning.domain.course.Course;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class FakeCourseRepository implements CourseRepository {
    private final Map<String, Course> courses = new HashMap<>();

    void put(Course course) { courses.put(course.id(), course); }

    @Override
    public Optional<Course> findById(String id) {
        return Optional.ofNullable(courses.get(id));
    }

    @Override
    public void save(Course course) {
        courses.put(course.id(), course);
    }
}
~~~

~~~java
package com.acme.learning.application.usecase;

import com.acme.learning.application.port.out.EnrollmentRepository;
import java.util.ArrayList;
import java.util.List;

final class FakeEnrollmentRepository implements EnrollmentRepository {
    final List<String> enrolledLearners = new ArrayList<>();

    @Override
    public void add(String courseId, String learnerId) {
        enrolledLearners.add(courseId + ":" + learnerId);
    }
}
~~~

~~~java
package com.acme.learning.application.usecase;

import com.acme.learning.application.port.out.WaitlistRepository;
import com.acme.learning.domain.waitlist.WaitlistEntry;
import java.util.ArrayList;
import java.util.List;

final class FakeWaitlistRepository implements WaitlistRepository {
    final List<WaitlistEntry> entries = new ArrayList<>();

    @Override
    public int enqueue(WaitlistEntry entry) {
        entries.add(entry);
        return entries.size();
    }
}
~~~

Các test dưới đây kiểm tra ba nhánh chính:

~~~java
package com.acme.learning.application.usecase;

import com.acme.learning.application.model.RegisterLearnerCommand;
import com.acme.learning.application.model.RegistrationResult;
import com.acme.learning.domain.course.Course;
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.*;

class RegisterLearnerInteractorTest {
    private final Clock clock = Clock.fixed(
            Instant.parse("2026-01-10T10:00:00Z"), ZoneOffset.UTC);

    @Test
    void enrollsLearnerWhenSeatIsAvailable() {
        var courses = new FakeCourseRepository();
        courses.put(new Course("course-1", 2, 1, true));
        var enrollments = new FakeEnrollmentRepository();
        var waitlist = new FakeWaitlistRepository();

        var useCase = new RegisterLearnerInteractor(
                courses, enrollments, waitlist, clock);

        var result = useCase.execute(
                new RegisterLearnerCommand("course-1", "learner-1"));

        assertInstanceOf(RegistrationResult.Enrolled.class, result);
        assertEquals(2, courses.findById("course-1").orElseThrow().enrolledCount());
        assertEquals(List.of("course-1:learner-1"), enrollments.enrolledLearners);
        assertTrue(waitlist.entries.isEmpty());
    }

    @Test
    void queuesLearnerWhenCourseIsFullAndWaitlistIsEnabled() {
        var courses = new FakeCourseRepository();
        courses.put(new Course("course-2", 1, 1, true));
        var enrollments = new FakeEnrollmentRepository();
        var waitlist = new FakeWaitlistRepository();

        var useCase = new RegisterLearnerInteractor(
                courses, enrollments, waitlist, clock);

        var result = useCase.execute(
                new RegisterLearnerCommand("course-2", "learner-2"));

        assertEquals(
                new RegistrationResult.Waitlisted(
                        "course-2", "learner-2", 1), result);
        assertTrue(enrollments.enrolledLearners.isEmpty());
        assertEquals(1, waitlist.entries.size());
    }

    @Test
    void rejectsFullCourseWhenWaitlistIsDisabled() {
        var courses = new FakeCourseRepository();
        courses.put(new Course("course-3", 1, 1, false));
        var enrollments = new FakeEnrollmentRepository();
        var waitlist = new FakeWaitlistRepository();

        var useCase = new RegisterLearnerInteractor(
                courses, enrollments, waitlist, clock);

        var result = useCase.execute(
                new RegisterLearnerCommand("course-3", "learner-3"));

        assertInstanceOf(RegistrationResult.CourseFull.class, result);
        assertTrue(enrollments.enrolledLearners.isEmpty());
        assertTrue(waitlist.entries.isEmpty());
    }
}
~~~

Các test chứng minh policy mới được điều phối qua port riêng: có chỗ thì enroll, hết chỗ nhưng cho phép thì enqueue, hết chỗ và không cho phép thì trả CourseFull. Test adapter riêng cần xác minh thứ tự FIFO, cấp position nguyên tử và transaction/locking với database thật.

## 9. Đánh giá boundary sau nhiều lần thay đổi

Không nên tách module chỉ vì một feature vừa chạm hai package. Hãy xem liệu những thay đổi có cùng một lý do và cùng một nhịp tiến hóa hay không.

| Quan sát qua nhiều change request | Hướng xử lý có thể phù hợp |
| --- | --- |
| Course registration và waitlist luôn đổi cùng nhau vì chung invariant | Giữ trong cùng bounded context; có thể là các aggregate riêng |
| Waitlist có queue order, expiry, promotion và retention riêng, thay đổi độc lập | Tách Waitlist module/boundary với port rõ |
| Nhiều Use Case tự lặp quy tắc “còn chỗ hay không” | Đưa policy về Domain owner dùng chung |
| Mọi adapter phải sửa khi đổi response HTTP | Kiểm tra Application có lộ HTTP DTO/status |
| Chỉ persistence adapter thay khi đổi schema | Boundary đang cô lập tốt; không cần tách thêm |
| Hai module liên tục import internals của nhau | Xem lại ownership, contract và khả năng gộp hoặc tách |

Tách boundary khi có lý do thay đổi độc lập, ownership rõ và contract đủ ổn định. Gộp boundary khi hai phần luôn phải thay đổi cùng nhau, chia sẻ cùng invariant và việc tách chỉ tạo giao tiếp vòng vèo. Một module nhỏ có thể vẫn là boundary tốt; số lượng package không phải mục tiêu.

## 10. Đo mức độ lan truyền qua các lần phát hành

Có thể theo dõi một số chỉ báo theo thời gian:

- **Change amplification:** số module bị sửa ngoài phạm vi dự kiến của change request.
- **Co-change frequency:** tần suất hai module cùng thay đổi và lý do của các lần đó.
- **Contract churn:** số lần thay đổi public port/DTO khiến caller khác phải cập nhật.
- **Cross-boundary leakage:** số dependency từ core tới framework/adapter hoặc type ngoài.
- **Test blast radius:** số test suite không liên quan phải sửa chỉ vì một thay đổi nội bộ.

Đừng dùng một ngưỡng số học cố định cho mọi dự án. So sánh xu hướng trong cùng codebase, phân loại nguyên nhân và xem xét độ lớn của change request. Một thay đổi lớn hợp lý có thể chạm nhiều module; một sửa lỗi nhỏ nhưng làm vỡ hàng loạt caller là tín hiệu mạnh hơn về boundary yếu.

Một change-impact matrix có thể được lưu cùng pull request:

~~~text
Feature: Waitlist enrollment
Expected modules: domain.course, application.registration,
                  application.waitlist-port, adapter.persistence,
                  adapter.http
Actual modules:   same as expected
Unexpected:       none
Contract changes: RegistrationResult adds Waitlisted
Tests:            domain + use case + HTTP + persistence integration
Decision:         keep registration boundary; observe waitlist lifecycle
~~~

## 11. Bảo vệ boundary bằng architecture tests

Architecture tests biến Dependency Rule thành kiểm tra lặp lại. Ví dụ, Domain/Application không được import adapter hoặc framework:

~~~java
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.acme.learning")
class CoreBoundaryTest {
    @ArchTest
    static final ArchRule coreDoesNotDependOnAdapters =
            noClasses()
                .that().resideInAnyPackage("..domain..", "..application..")
                .should().dependOnClassesThat()
                .resideInAnyPackage(
                        "..adapter..",
                        "..infrastructure..",
                        "org.springframework..",
                        "jakarta.persistence..");
}
~~~

Có thể kiểm tra thêm module cycle:

~~~java
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

@AnalyzeClasses(packages = "com.acme.learning")
class PackageCycleTest {
    @ArchTest
    static final ArchRule slicesAreAcyclic =
            slices()
                .matching("com.acme.learning.(*)..")
                .should().beFreeOfCycles();
}
~~~

Các rule phải scan đúng package thực tế. Chúng không thay thế review change-impact: dependency graph sạch vẫn có thể có boundary không phù hợp nếu một module phải đổi vì nhiều lý do độc lập. Ngược lại, co-change giữa các layer trong cùng một Use Case không tự nó là vi phạm.

## 12. Khi nào nên tách hoặc gộp boundary?

Dùng các câu hỏi sau để đưa ra quyết định:

**Nên tách khi:**

- Có policy hoặc lifecycle riêng, thay đổi độc lập với module hiện tại.
- Có owner hoặc nhóm chịu trách nhiệm khác nhau.
- Cần triển khai, scale hoặc bảo mật độc lập.
- Contract giữa hai phần đã đủ rõ để tránh chia sẻ internals.
- Lịch sử cho thấy một phần thường xuyên thay đổi mà không cần phần kia.

**Nên gộp khi:**

- Hai phần cùng bảo vệ một invariant và gần như luôn thay đổi cùng nhau.
- Contract giữa chúng quá chatty, buộc gọi nhiều bước để hoàn thành một thao tác nghiệp vụ.
- Không có nhu cầu ownership, triển khai hoặc vận hành độc lập.
- Việc tách chỉ chuyển coupling từ import thành network/API call mà không giảm rủi ro.

Không tách Domain entity chỉ vì class lớn; trước tiên xem các hành vi có thuộc cùng invariant không. Không gộp mọi adapter vào Application chỉ để giảm số module. Quyết định phải dựa trên lý do thay đổi và quyền sở hữu policy.

## 13. Quy trình tiến hóa boundary an toàn

1. Chọn một change request đại diện và mô tả phạm vi thay đổi mong đợi.
2. Lần theo dependency graph, runtime flow và các contract mà feature sử dụng.
3. Ghi lại file/module thực tế bị sửa cùng nguyên nhân.
4. Phân loại thay đổi hợp lý và thay đổi ngoài dự kiến.
5. Xác định policy owner; chuyển rule về Domain/Application nếu đang nằm trong adapter.
6. Tạo hoặc điều chỉnh port chỉ khi nó bảo vệ capability/boundary có ý nghĩa.
7. Di chuyển implementation/mapping ra adapter và cập nhật Composition Root.
8. Chạy Domain, Use Case, adapter integration và architecture tests liên quan.
9. Theo dõi các change request tiếp theo để xác nhận boundary mới thực sự giảm lan truyền.
10. Nếu tách/gộp không cải thiện ownership hoặc change scope, điều chỉnh lại thay vì giữ cấu trúc vì đã đầu tư.

Ưu tiên refactor theo lát cắt nhỏ, có test bảo vệ hành vi trước và sau. Không cần tái cấu trúc toàn bộ module chỉ để giải quyết một đường dependency cụ thể.

## 14. Anti-pattern cần tránh

| Anti-pattern | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Đếm số file sửa rồi kết luận boundary xấu | Bỏ qua độ lớn và lý do của change | Phân loại module và nguyên nhân |
| Tách module theo từng entity | Nhiều interface và giao tiếp vụn | Tổ chức theo policy và lý do thay đổi |
| Gộp mọi thứ vào service lớn | Mọi thay đổi kéo theo nhiều trách nhiệm | Chia theo boundary có ownership |
| Tạo port cho mọi class | Indirection và mapping không cần thiết | Chỉ tạo port cho dependency/boundary đáng bảo vệ |
| Tách microservice vì co-change một lần | Thêm network/consistency cost | Quan sát nhiều lần thay đổi trước |
| Dựa vào package name để khẳng định kiến trúc tốt | Bỏ sót dependency thực | Architecture tests và review import graph |
| Tách waitlist nhưng chia sẻ trực tiếp internals Course | Boundary mới vẫn coupling | Contract rõ, aggregate ownership rõ |
| Không kiểm tra concurrency khi thêm queue | Overbooking hoặc cấp position trùng | Optimistic locking/atomic operation và integration tests |

## 15. Checklist review

- [ ] Mỗi change request có expected scope và actual scope.
- [ ] Đã phân biệt thay đổi xuyên layer có chủ đích với dependency leakage.
- [ ] Domain policy có owner rõ ràng.
- [ ] Adapter chỉ chuyển đổi giao thức/công nghệ, không sở hữu policy.
- [ ] Port mô tả capability cần thiết và được phía trong sở hữu.
- [ ] Co-change được xem qua nhiều feature và có giải thích nguyên nhân.
- [ ] Contract churn và test blast radius được theo dõi.
- [ ] Tách/gộp module dựa trên ownership, lifecycle và lý do thay đổi.
- [ ] Transaction/concurrency được xem xét khi thay đổi nhiều aggregate hoặc queue.
- [ ] Architecture tests bảo vệ dependency direction và cycle.
- [ ] Refactor được thực hiện theo bước nhỏ, có regression tests.
- [ ] Boundary mới được đánh giá lại qua các change request tiếp theo.

## 16. Tổng kết

Theo dõi độ lan truyền giúp kiến trúc tiến hóa dựa trên bằng chứng từ thay đổi thật. Một feature mới có thể chạm Domain, Application và adapter; điều cần bảo vệ là mỗi layer chỉ thay đổi vì đúng trách nhiệm của nó.

- Ghi expected scope và actual scope cho các thay đổi đáng kể.
- Dùng lịch sử Git, co-change, contract churn và test blast radius để tìm coupling lặp lại.
- Giữ policy trong Domain/Application, đặt port theo capability và để adapter giữ chi tiết hạ tầng.
- Tách boundary khi ownership/lifecycle độc lập; gộp khi cùng invariant và luôn thay đổi cùng nhau.
- Bảo vệ hướng phụ thuộc bằng architecture tests và xác minh thay đổi bằng test ở đúng boundary.
- Đánh giá lại sau nhiều change request, không quyết định chỉ từ một lần sửa.

Câu hỏi review cuối cùng: **“Thay đổi này lan tới những module nào, mỗi module có lý do chính đáng để thay đổi không, và lịch sử các feature trước có cho thấy cùng một đường lan truyền bất thường lặp lại không?”** Trả lời được ba phần đó giúp điều chỉnh boundary có căn cứ thay vì chạy theo số lượng package.
