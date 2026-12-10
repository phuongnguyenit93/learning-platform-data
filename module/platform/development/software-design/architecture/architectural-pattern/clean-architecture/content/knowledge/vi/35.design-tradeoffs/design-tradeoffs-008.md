# Ghi quyết định kiến trúc cùng bối cảnh, lựa chọn thay thế và điều kiện xem xét lại

## 1. ADR lưu lại lý do của một quyết định

Quyết định kiến trúc thường tạo ra chi phí thay đổi lớn: chọn ranh giới module, cách lưu dữ liệu, giao thức tích hợp, mô hình triển khai hoặc hướng phụ thuộc. Nếu chỉ ghi lại kết quả cuối cùng trong sơ đồ, người đọc sau này không biết vấn đề nào đã dẫn đến lựa chọn đó, phương án nào đã được cân nhắc và điều kiện nào có thể khiến lựa chọn không còn phù hợp.

**Architecture Decision Record (ADR)** là một bản ghi ngắn về một quyết định kiến trúc quan trọng. ADR trả lời:

- Bối cảnh và ràng buộc nào đang tồn tại?
- Những lực tác động nào cần cân bằng?
- Quyết định được chọn là gì?
- Những phương án thay thế nào đã được cân nhắc và vì sao không chọn?
- Hệ quả, chi phí và rủi ro nào được chấp nhận?
- Bằng chứng hoặc điều kiện nào sẽ khiến nhóm xem xét lại?

ADR ghi lại cả lý do và đánh đổi, không chỉ tên công nghệ. Nó giúp nhóm tránh lặp lại cuộc tranh luận cũ và giúp người bảo trì hiểu vì sao hệ thống có hình dạng hiện tại.

Bài thuộc chương **Đánh đổi thiết kế** của module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. Module áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**, đồng thời thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc.

## 2. Cấu trúc tối thiểu của một ADR hữu ích

Một ADR thường có các phần sau:

| Phần | Câu hỏi cần trả lời |
| --- | --- |
| ID và tiêu đề | Quyết định cụ thể nào đang được ghi lại? |
| Trạng thái, ngày, người quyết định | Quyết định đang đề xuất, đã chấp nhận hay bị thay thế? Ai chịu trách nhiệm? |
| Bối cảnh | Vấn đề, mục tiêu và ràng buộc hiện tại là gì? |
| Các lực tác động | Điều gì quan trọng: tính nhất quán, tốc độ phát triển, chi phí vận hành, khả năng thay thế, bảo mật? |
| Quyết định | Nhóm sẽ làm gì và phạm vi áp dụng đến đâu? |
| Phương án thay thế | Đã cân nhắc lựa chọn nào? Vì sao không chọn? |
| Hệ quả | Lợi ích, chi phí, rủi ro và công việc phát sinh là gì? |
| Xác minh | Test, metric hoặc quan sát nào chứng minh quyết định được thực hiện đúng? |
| Điều kiện xem xét lại | Sự kiện hoặc bằng chứng nào sẽ kích hoạt đánh giá lại? |

Bối cảnh nên nêu dữ kiện có thể kiểm chứng, không chỉ viết “cần hệ thống dễ mở rộng”. Hãy mô tả workload, team ownership, consistency, giới hạn vận hành hoặc ràng buộc triển khai thực sự có liên quan.

Một ADR tốt thường ghi **một quyết định chính**. Nếu một tài liệu đồng thời quyết định database, messaging, API versioning và deployment topology, hãy tách thành các ADR liên quan để mỗi quyết định có thể được xem xét độc lập.

## 3. Ví dụ: đặt persistence port ở application

Dưới đây là ADR minh họa cho một ứng dụng đăng ký khóa học dùng Clean Architecture.

### ADR-001: Cô lập persistence sau output port của application

**Trạng thái:** Accepted
**Ngày:** 2026-12-10
**Người quyết định:** Nhóm phát triển Enrollment

#### Bối cảnh

Use case đăng ký khóa học cần lưu `Enrollment` và bảo vệ các invariant như không đăng ký trùng. Ứng dụng hiện là một modular monolith, triển khai cùng nhau và dùng một relational database. Nhóm đang dùng Spring JDBC.

Domain và application cần giữ độc lập với Spring/JDBC để có thể kiểm thử use case nhanh và thay đổi adapter lưu trữ khi có lý do thực tế. Hiện chưa có nhu cầu triển khai persistence độc lập, scale riêng hoặc vận hành nhiều database.

Các lực tác động:

- Giữ quy tắc đăng ký trong domain/application.
- Duy trì transaction và constraint ở database.
- Giảm phụ thuộc framework trong core.
- Giữ quy trình triển khai và vận hành đơn giản.
- Cho phép kiểm thử use case mà không cần database.

#### Quyết định

Application sở hữu output port `EnrollmentRepository`. Use case phụ thuộc port này và nhận `Enrollment` từ domain. `JdbcEnrollmentRepository` nằm trong `adapter.out.persistence`, implement port và dùng Spring JDBC để ghi dữ liệu. Composition Root khởi tạo adapter và inject nó vào use case.

Database tiếp tục là relational database hiện tại. Adapter bảo vệ transaction và dựa vào unique constraint cho cặp học viên/khóa học để chống đăng ký trùng. Nếu một use case cần nhiều thao tác persistence cùng nguyên tử, nhóm sẽ xác định transaction boundary rõ ràng thay vì đưa annotation Spring vào domain.

Ví dụ contract và implementation:

```java
// domain/Enrollment.java
package com.acme.learning.enrollment.domain;

import java.time.Instant;

public record Enrollment(
    String id,
    String learnerId,
    String courseId,
    Instant registeredAt
) {}
```

```java
// application/port/out/EnrollmentRepository.java
package com.acme.learning.enrollment.application.port.out;

import com.acme.learning.enrollment.domain.Enrollment;

public interface EnrollmentRepository {
    void save(Enrollment enrollment);
}
```

```java
// adapter/out/persistence/JdbcEnrollmentRepository.java
package com.acme.learning.enrollment.adapter.out.persistence;

import com.acme.learning.enrollment.application.port.out.EnrollmentRepository;
import com.acme.learning.enrollment.domain.Enrollment;
import org.springframework.jdbc.core.JdbcTemplate;
import java.sql.Timestamp;

public final class JdbcEnrollmentRepository
        implements EnrollmentRepository {
    private final JdbcTemplate jdbc;

    public JdbcEnrollmentRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void save(Enrollment enrollment) {
        jdbc.update(
            """
            INSERT INTO enrollments
                (id, learner_id, course_id, registered_at)
            VALUES (?, ?, ?, ?)
            """,
            enrollment.id(),
            enrollment.learnerId(),
            enrollment.courseId(),
            Timestamp.from(enrollment.registeredAt())
        );
    }
}
```

#### Phương án thay thế đã cân nhắc

| Phương án | Lý do không chọn lúc này |
| --- | --- |
| Use case gọi trực tiếp `JdbcTemplate` | Ít lớp hơn ban đầu, nhưng application phụ thuộc Spring JDBC và khó test độc lập. |
| Đặt Spring Data/JPA repository trong domain | ORM abstraction và persistence concerns có nguy cơ rò vào model nghiệp vụ. |
| Tách persistence thành service/database riêng | Chưa có nhu cầu scale, ownership hoặc availability độc lập; tăng network failure, deployment và vận hành. |

Các phương án này không bị cấm trong mọi hệ thống. Chúng không phù hợp với bối cảnh và ràng buộc hiện tại.

#### Hệ quả

**Tích cực**

- Domain/application không cần import Spring JDBC.
- Use case có thể test bằng fake repository.
- Có thể thay JDBC adapter mà không đổi input contract của use case.
- Composition Root là nơi duy nhất cần biết implementation cụ thể.

**Chi phí và rủi ro**

- Có thêm port, adapter và mapping giữa domain object với row dữ liệu.
- Nhóm phải kiểm thử SQL, constraint và transaction ở integration test.
- Nếu abstraction chỉ chuyển tiếp một method mà không bảo vệ boundary, nó có thể trở thành lớp dư thừa; cần giữ contract theo ngôn ngữ application.
- Transaction qua nhiều output port cần thiết kế rõ; không mặc định rằng mỗi adapter tự mở transaction riêng vẫn tạo ra một thao tác nguyên tử.

#### Xác minh

- Unit test use case dùng fake `EnrollmentRepository`, kiểm tra kết quả nghiệp vụ và enrollment được tạo.
- Integration test với database kiểm tra mapping, unique constraint và rollback khi ghi thất bại.
- Architecture test kiểm tra application không phụ thuộc `adapter.out.persistence` hoặc Spring JDBC.
- Theo dõi lỗi persistence, thời gian truy vấn và lock contention trong môi trường chạy thật.

#### Điều kiện xem xét lại

Mở ADR này để đánh giá lại khi có bằng chứng như:

- Persistence cần scale hoặc triển khai độc lập với application.
- Nhiều nhóm cần ownership/release độc lập cho data boundary.
- Database contention hoặc workload đọc/ghi khiến một mô hình lưu trữ chung không còn đáp ứng SLO.
- Một adapter mới tạo ra yêu cầu consistency hoặc transaction vượt quá boundary hiện tại.

Không tách service chỉ vì số lượng class tăng hoặc vì microservices đang phổ biến. Nếu điều kiện chưa xuất hiện, giữ quyết định hiện tại và tiếp tục đo lường.

## 4. Kiểm tra quyết định bằng test và bằng chứng

ADR không thay thế test. Phần xác minh phải chỉ ra cách nhóm biết quyết định đã được triển khai đúng.

Ví dụ ArchUnit bảo vệ hướng phụ thuộc đã ghi trong ADR:

Thêm thư viện vào test scope (ví dụ Gradle):

```kotlin
testImplementation("com.tngtech.archunit:archunit-junit5:1.4.1")
```

```java
package com.acme.learning.architecture;

import com.acme.learning.application.port.out.EnrollmentRepository;
import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.classes;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
    packages = "com.acme.learning",
    importOptions = ImportOption.DoNotIncludeTests.class
)
class PersistenceBoundaryTest {
    @ArchTest
    static final ArchRule application_does_not_depend_on_jdbc_adapter =
        noClasses()
            .that().resideInAPackage("..application..")
            .should().dependOnClassesThat().resideInAnyPackage(
                "..adapter.out.persistence..",
                "org.springframework.jdbc.."
            );

    @ArchTest
    static final ArchRule jdbc_repository_implements_application_port =
        classes()
            .that().implement(EnrollmentRepository.class)
            .should().resideInAPackage("..adapter.out.persistence..");
}
```

Unit test cho use case kiểm tra hành vi qua fake, không kiểm tra chi tiết JDBC:

```java
// application/RegisterCommand.java
package com.acme.learning.enrollment.application;

public record RegisterCommand(String learnerId, String courseId) {}
```

```java
// application/RegisterResult.java
package com.acme.learning.enrollment.application;

public enum RegisterResult { CREATED }
```

```java
// application/EnrollmentIdGenerator.java
package com.acme.learning.enrollment.application;

@FunctionalInterface
public interface EnrollmentIdGenerator {
    String nextId();
}
```

```java
// application/RegisterEnrollment.java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.EnrollmentRepository;
import com.acme.learning.enrollment.domain.Enrollment;
import java.time.Clock;
import java.util.Objects;

public final class RegisterEnrollment {
    private final EnrollmentRepository repository;
    private final EnrollmentIdGenerator ids;
    private final Clock clock;

    public RegisterEnrollment(
            EnrollmentRepository repository,
            EnrollmentIdGenerator ids,
            Clock clock) {
        this.repository = Objects.requireNonNull(repository);
        this.ids = Objects.requireNonNull(ids);
        this.clock = Objects.requireNonNull(clock);
    }

    public RegisterResult execute(RegisterCommand command) {
        repository.save(new Enrollment(
            ids.nextId(), command.learnerId(), command.courseId(), clock.instant()
        ));
        return RegisterResult.CREATED;
    }
}
```

```java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.EnrollmentRepository;
import com.acme.learning.enrollment.domain.Enrollment;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class RegisterEnrollmentTest {
@Test
void savesEnrollmentThroughApplicationPort() {
    var saved = new AtomicReference<Enrollment>();
    EnrollmentRepository repository = saved::set;
    var useCase = new RegisterEnrollment(
        repository,
        () -> "enrollment-42",
        Clock.fixed(
            Instant.parse("2026-12-10T09:00:00Z"),
            ZoneOffset.UTC
        )
    );

    var result = useCase.execute(new RegisterCommand("learner-7", "course-9"));

    assertEquals(RegisterResult.CREATED, result);
    assertEquals("enrollment-42", saved.get().id());
    assertEquals("learner-7", saved.get().learnerId());
    assertEquals("course-9", saved.get().courseId());
    assertEquals(
        Instant.parse("2026-12-10T09:00:00Z"),
        saved.get().registeredAt()
    );
}
}
```

Integration test riêng phải dùng database thật hoặc test container để chứng minh unique constraint và transaction; fake không thể chứng minh các thuộc tính đó.

Ngoài test tự động, ghi nhận metric liên quan đến lý do chọn kiến trúc. Nếu quyết định được đưa ra để tránh database contention, hãy theo dõi lock wait, transaction duration và tỷ lệ lỗi. Nếu quyết định nhằm giữ core độc lập framework, architecture test phải bắt được một import ngược có chủ đích.

## 5. Điều kiện nào đủ mạnh để xem xét lại?

Tránh các trigger mơ hồ như “khi hệ thống lớn hơn”. Hãy mô tả tín hiệu quan sát được:

| Trigger yếu | Trigger có thể hành động |
| --- | --- |
| “Khi có nhiều người dùng” | P95 query hoặc lock wait vượt SLO trong nhiều kỳ đo và index/tối ưu query không giải quyết được. |
| “Khi nhóm phát triển lớn” | Hai nhóm thường xuyên bị chặn release bởi cùng persistence boundary và có owner/contract độc lập rõ ràng. |
| “Khi cần scale” | Read workload gây ảnh hưởng write latency, có số liệu tải và mục tiêu scale độc lập. |
| “Khi cần linh hoạt hơn” | Một thay đổi database/framework cụ thể làm core phải sửa hoặc test nghiệp vụ phải khởi tạo framework. |

Không nhất thiết ghi một con số cố định nếu chưa có baseline. Có thể ghi cách đo, người theo dõi và thời điểm đánh giá tiếp theo. Khi có SLO hoặc ngưỡng vận hành, hãy ghi ngưỡng cụ thể vào ADR.

## 6. Quản lý vòng đời ADR

Các trạng thái thường dùng:

- **Proposed:** đang thảo luận, chưa được chấp nhận.
- **Accepted:** đã được chọn và là quyết định hiện hành.
- **Rejected:** đã xem xét nhưng không chọn.
- **Superseded:** bị một ADR mới thay thế.
- **Deprecated:** không còn được khuyến nghị, nhưng có thể chưa có thay thế trực tiếp.

Sau khi ADR được chấp nhận, tránh sửa lịch sử để làm như quyết định cũ chưa từng tồn tại. Khi bối cảnh thay đổi, tạo ADR mới, dẫn chiếu ADR cũ và ghi rõ quyết định nào bị thay thế. Bản ghi cũ vẫn giải thích vì sao hệ thống từng được thiết kế như vậy.

Đặt ADR ở vị trí dễ tìm, thường là `docs/architecture/decisions/ADR-001-enrollment-persistence-boundary.md`. Dùng ID tăng dần và tiêu đề mô tả quyết định. Link ADR liên quan khi một quyết định phụ thuộc hoặc thay thế quyết định khác.

ADR trả lời **vì sao**. Tài liệu kiến trúc hiện hành trả lời **hệ thống đang được tổ chức thế nào**. Runbook trả lời **vận hành và xử lý sự cố ra sao**. Đừng dùng ADR thay cho hướng dẫn vận hành hoặc tài liệu API.

## 7. Checklist trước khi chấp nhận ADR

- [ ] Tiêu đề mô tả một quyết định cụ thể.
- [ ] Bối cảnh có dữ kiện, ràng buộc và mục tiêu liên quan.
- [ ] Các lực tác động quan trọng được nêu rõ.
- [ ] Quyết định có phạm vi và cách triển khai đủ rõ để thực hiện.
- [ ] Có ít nhất một phương án thay thế thực tế và lý do không chọn.
- [ ] Hệ quả tích cực, chi phí và rủi ro đều được ghi.
- [ ] Có cách xác minh bằng test, metric hoặc quan sát.
- [ ] Điều kiện xem xét lại có thể nhận biết và hành động được.
- [ ] Người quyết định, ngày và trạng thái được ghi.
- [ ] ADR liên quan được dẫn chiếu; quyết định cũ được supersede khi cần.

## 8. Bài tập thực hành

1. Viết ADR cho quyết định dùng một database chung hay read store riêng. Ghi rõ read/write workload, yêu cầu read-your-writes và chi phí vận hành.
2. Viết ba phương án thực tế, trong đó ít nhất một phương án đơn giản hơn phương án được chọn.
3. Bổ sung hai hệ quả tiêu cực mà nhóm phải chấp nhận và cách giảm thiểu từng hệ quả.
4. Định nghĩa hai trigger xem xét lại có thể đo hoặc quan sát; tránh các cụm từ như “khi cần scale”.
5. Viết một architecture test hoặc integration test chứng minh một phần quyết định, rồi ghi rõ điều test đó **không** chứng minh.

**Kết luận:** ADR có giá trị khi người đọc hiểu được bối cảnh, quyết định, phương án bị loại, hệ quả và điều kiện xem xét lại mà không phải hỏi lại người đã chọn. Ghi một quyết định mỗi ADR, xác minh bằng test/metric phù hợp và tạo ADR mới khi quyết định bị thay thế. Cách làm này giữ lịch sử thiết kế có thể kiểm tra được và giúp các đánh đổi của Clean Architecture trở nên minh bạch.
