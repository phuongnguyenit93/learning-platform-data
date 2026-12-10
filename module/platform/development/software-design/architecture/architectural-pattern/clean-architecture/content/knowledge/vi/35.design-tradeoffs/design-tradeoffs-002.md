# Lựa chọn mức cô lập cho ứng dụng CRUD đơn giản và miền nghiệp vụ phức tạp

## 1. Không phải ứng dụng nào cũng cần cùng một mức cô lập

Clean Architecture giúp giữ chính sách nghiệp vụ độc lập với giao diện, database và framework. Tuy nhiên, mức cô lập cần thiết phụ thuộc vào bản chất hệ thống. Một màn hình quản trị chỉ tạo, sửa, xem và xóa vài danh mục có thể không cần nhiều lớp port/adapter. Một hệ thống đăng ký học, tính điều kiện tốt nghiệp, phân bổ chỗ học hoặc xử lý thanh toán thường có quy tắc và vòng đời đủ phức tạp để cần ranh giới rõ.

Chọn kiến trúc là một quyết định đánh đổi:

- Cô lập nhiều giúp thay đổi công nghệ và kiểm thử chính sách dễ hơn, nhưng tạo thêm abstraction, mapping và wiring.
- Cô lập ít giúp triển khai nhanh, ít mã và dễ lần theo luồng CRUD, nhưng có thể làm use case gắn chặt vào ORM/framework khi nghiệp vụ lớn dần.
- Thiết kế phù hợp giữ được độ đơn giản hiện tại và có đường tiến hóa khi xuất hiện lý do thực tế.

Mục tiêu không phải tối đa số lớp. Mục tiêu là đặt mỗi quy tắc ở nơi có thể thay đổi và được kiểm thử với chi phí hợp lý.

## 2. Nhìn kiến trúc như một phổ lựa chọn

Có thể hình dung ba mức phổ biến:

| Mức | Cấu trúc | Phù hợp khi |
| --- | --- | --- |
| CRUD tối giản | Controller → service → repository/framework → database | Quy tắc ít, thao tác chủ yếu là lưu/đọc dữ liệu |
| Modular layered | Module theo capability, service rõ trách nhiệm, domain types ở nơi cần; một số dependency framework vẫn được chấp nhận | Nghiệp vụ vừa phải, vài quy tắc có thể cô lập riêng |
| Clean Architecture rõ boundary | Input port/use case → domain; output port do application sở hữu → adapter; composition root nối implementation | Nhiều invariant, workflow, tích hợp hoặc thay đổi công nghệ độc lập |

Đây là các mức lựa chọn, không phải ba khuôn mẫu bắt buộc. Có thể dùng Clean Architecture cho một capability quan trọng trong ứng dụng CRUD lớn, hoặc giữ một module CRUD đơn giản bên cạnh domain phức tạp trong cùng modular monolith.

## 3. Ứng dụng CRUD đơn giản: ưu tiên đường đi ngắn và rõ

Giả sử hệ thống nội bộ quản lý danh mục chủ đề học tập. Người quản trị tạo, đổi tên, xem danh sách và xóa chủ đề. Quy tắc chỉ gồm tên bắt buộc, độ dài giới hạn và mã slug duy nhất. Chưa có workflow, quyền theo trạng thái phức tạp, tính toán liên aggregate hay tích hợp ngoài.

Một module theo feature có thể đủ:

```text
course-topic/
  CourseTopicController.java
  CourseTopicService.java
  CourseTopicRepository.java
  CourseTopicEntity.java
  CourseTopicRequest.java
  CourseTopicResponse.java
```

Ví dụ service dùng Spring Data trực tiếp:

Đây là đoạn trích trong service của Spring; các import, DTO, entity, repository và hàm Slug được lược bỏ để tập trung vào quyết định phụ thuộc.

```java
@Service
@Transactional
public class CourseTopicService {
    private final CourseTopicRepository repository;

    public CourseTopicService(CourseTopicRepository repository) {
        this.repository = repository;
    }

    public CourseTopicResponse create(CourseTopicRequest request) {
        String name = request.name() == null
                ? "" : request.name().trim();
        if (name.isBlank() || name.length() > 80) {
            throw new IllegalArgumentException("Invalid topic name");
        }

        String slug = Slug.from(name);
        if (repository.existsBySlug(slug)) {
            throw new IllegalArgumentException("Topic slug already exists");
        }

        CourseTopicEntity saved =
                repository.save(new CourseTopicEntity(name, slug));
        return new CourseTopicResponse(
                saved.getId(), saved.getName(), saved.getSlug());
    }
}
```

Đây là lựa chọn thực dụng: service phụ thuộc repository của Spring Data và transaction annotation. Vì vậy nó không đạt mức độc lập framework nghiêm ngặt của Clean Architecture. Sự phụ thuộc này có thể chấp nhận khi module thực sự là CRUD đơn giản, ranh giới công nghệ ổn định và chi phí tách port chưa mang lại lợi ích tương xứng.

Giữ một vài nguyên tắc để tránh biến sự đơn giản thành mớ code khó sửa:

- Đặt controller, service, repository và entity cùng feature; tránh package dùng chung khổng lồ theo loại kỹ thuật.
- Giữ validation và thao tác CRUD gần feature; không tạo generic repository/service chỉ để bọc lại một lời gọi.
- Dùng request/response DTO để không vô tình công khai toàn bộ persistence entity.
- Đặt unique constraint ở database cho slug; kiểm tra trong service chỉ cải thiện thông báo, không chống được race condition.
- Không để controller chứa query, transaction và quy tắc nghiệp vụ.

Nếu service chỉ chuyển request thành entity rồi gọi save, thêm input port, output port, mapper và adapter riêng có thể chỉ làm tăng số file mà không làm thay đổi được kiểm soát tốt hơn.

## 4. Miền nghiệp vụ phức tạp: cô lập chính sách khỏi công nghệ

Xét chức năng đăng ký học phần trong nền tảng học tập. Một yêu cầu đăng ký có thể phải kiểm tra:

- Học viên đang hoạt động và đủ điều kiện.
- Học phần đang mở đăng ký.
- Các học phần tiên quyết đã hoàn thành.
- Học viên chưa đăng ký hoặc chưa hoàn thành học phần đó.
- Số chỗ còn lại và giới hạn tín chỉ không bị vượt.
- Thời hạn đăng ký và chính sách ngoại lệ.

Các điều kiện có thứ tự, có thể thay đổi theo học kỳ và phải giữ nhất quán giữa nhiều request. Đây không còn là CRUD. Nếu controller hoặc service gắn trực tiếp với ORM vừa đọc nhiều bảng, vừa tính quy tắc, vừa cập nhật trạng thái, việc thay đổi một chính sách có thể gây tác động ngoài dự kiến.

Ở đây nên cô lập domain và use case:

```mermaid
flowchart TB
    HTTP["HTTP / UI adapter"] --> IN["RegisterCourse input port"]
    IN --> UC["RegisterCourse use case"]
    UC --> DOM["Enrollment domain model"]
    UC --> P1["CourseCatalog output port"]
    UC --> P2["EnrollmentRepository output port"]
    UC --> P3["SeatReservation output port"]
    P1 --> A1["Catalog adapter"]
    P2 --> A2["Persistence adapter"]
    P3 --> A3["Seat / transaction adapter"]
```

Application định nghĩa những gì use case cần. Adapter quyết định đọc bảng nào, dùng ORM nào, gọi dịch vụ nào và cách ánh xạ dữ liệu. Domain giữ invariant như một học viên không thể đăng ký hai lần cùng học phần hoặc không thể chuyển từ trạng thái đã hủy sang trạng thái đang học nếu chính sách không cho phép.

### 4.1. Domain model tập trung vào invariant

Các kiểu miền tối thiểu trong ví dụ:

Các snippet Java trong phần này lược bỏ một số package/import để tập trung vào dependency và hành vi. Mỗi public top-level type nằm trong file riêng theo đường dẫn minh họa.

```java
// domain/enrollment/LearnerId.java
public record LearnerId(String value) {}
```

```java
// domain/enrollment/CourseId.java
public record CourseId(String value) {}
```

```java
// domain/enrollment/EnrollmentId.java
public record EnrollmentId(java.util.UUID value) {
    public static EnrollmentId newId() {
        return new EnrollmentId(java.util.UUID.randomUUID());
    }
}
```

```java
// domain/enrollment/EnrollmentStatus.java
public enum EnrollmentStatus {
    ACTIVE,
    CANCELLED
}
```

```java
// domain/catalog/CourseOffering.java
public record CourseOffering(CourseId id, boolean isOpen) {}
```

```java
// domain/shared/DomainRuleViolation.java
public final class DomainRuleViolation extends RuntimeException {
    public DomainRuleViolation(String code) {
        super(code);
    }
}
```

Ví dụ rút gọn:

```java
public final class Enrollment {
    private final EnrollmentId id;
    private final LearnerId learnerId;
    private final CourseId courseId;
    private EnrollmentStatus status;

    private Enrollment(
            EnrollmentId id,
            LearnerId learnerId,
            CourseId courseId,
            EnrollmentStatus status) {
        this.id = id;
        this.learnerId = learnerId;
        this.courseId = courseId;
        this.status = status;
    }

    public static Enrollment register(
            EnrollmentId id,
            LearnerId learnerId,
            CourseId courseId,
            boolean courseOpen,
            boolean prerequisitesMet) {
        if (!courseOpen) {
            throw new DomainRuleViolation("COURSE_CLOSED");
        }
        if (!prerequisitesMet) {
            throw new DomainRuleViolation("PREREQUISITES_NOT_MET");
        }
        return new Enrollment(
                id, learnerId, courseId, EnrollmentStatus.ACTIVE);
    }

    public void cancel() {
        if (status != EnrollmentStatus.ACTIVE) {
            throw new DomainRuleViolation("ENROLLMENT_NOT_ACTIVE");
        }
        status = EnrollmentStatus.CANCELLED;
    }

    public EnrollmentId id() {
        return id;
    }

    public LearnerId learnerId() {
        return learnerId;
    }

    public CourseId courseId() {
        return courseId;
    }
}
```

Đoạn code chỉ minh họa invariant cục bộ. Trong model thực tế, thay các boolean bằng value object hoặc policy có ngữ nghĩa nếu điều kiện trở nên phong phú; đừng để aggregate truy vấn database hoặc gọi HTTP để tự kiểm tra tiên quyết.

### 4.2. Application sở hữu output ports

```java
public interface CourseCatalog {
    // Application imports CourseOffering from the domain model.
    java.util.Optional<CourseOffering> find(CourseId courseId);
}

public interface EnrollmentRepository {
    boolean exists(LearnerId learnerId, CourseId courseId);
    void save(Enrollment enrollment);
}

public interface PrerequisiteChecker {
    boolean areSatisfied(LearnerId learnerId, CourseId courseId);
}
```

```java
// application/enrollment/RegisterCourseCommand.java
public record RegisterCourseCommand(
        LearnerId learnerId, CourseId courseId) {}
```

```java
// application/enrollment/CourseNotFound.java
public final class CourseNotFound extends RuntimeException {}
```

```java
// application/enrollment/DuplicateEnrollment.java
public final class DuplicateEnrollment extends RuntimeException {}
```

Use case phối hợp các boundary:

Đoạn use case dưới đây cũng lược bỏ package/import; các port, command và model được khai báo ở trên.

```java
public final class RegisterCourseService {
    private final CourseCatalog catalog;
    private final EnrollmentRepository enrollments;
    private final PrerequisiteChecker prerequisites;

    public RegisterCourseService(
            CourseCatalog catalog,
            EnrollmentRepository enrollments,
            PrerequisiteChecker prerequisites) {
        this.catalog = catalog;
        this.enrollments = enrollments;
        this.prerequisites = prerequisites;
    }

    public EnrollmentId execute(RegisterCourseCommand command) {
        CourseOffering course = catalog.find(command.courseId())
                .orElseThrow(CourseNotFound::new);
        if (enrollments.exists(command.learnerId(), command.courseId())) {
            throw new DuplicateEnrollment();
        }

        Enrollment enrollment = Enrollment.register(
                EnrollmentId.newId(),
                command.learnerId(),
                command.courseId(),
                course.isOpen(),
                prerequisites.areSatisfied(
                        command.learnerId(), command.courseId()));

        enrollments.save(enrollment);
        return enrollment.id();
    }
}
```

Use case không biết JpaRepository, SQL, REST client hoặc message broker. Nó điều phối chính sách và các port. Cần chú ý tính đồng thời: kiểm tra exists rồi save không ngăn được hai request chạy cùng lúc; persistence adapter/database vẫn cần unique constraint hoặc cơ chế khóa phù hợp.

## 5. Tiêu chí quyết định mức cô lập

Không quyết định chỉ dựa trên số bảng hoặc số endpoint. Hãy đánh giá các yếu tố sau:

| Tiêu chí | Nghiêng về CRUD tối giản | Nghiêng về boundary rõ |
| --- | --- | --- |
| Quy tắc nghiệp vụ | Chủ yếu required/range/unique | Nhiều invariant và transition |
| Workflow | Một thao tác ghi/đọc | Nhiều bước, điều kiện và ngoại lệ |
| Domain model | CRUD gần với bảng dữ liệu | Khái niệm nghiệp vụ khác schema lưu trữ |
| Tích hợp | Ít, ổn định | Nhiều provider hoặc giao thức biến động |
| Tính nhất quán | Một bảng, transaction đơn giản | Nhiều aggregate, reservation, outbox hoặc workflow |
| Thay đổi công nghệ | Khó xảy ra hoặc chi phí thấp | Có khả năng đổi database/framework/provider |
| Kiểm thử | CRUD test đủ nhanh và rõ | Cần test domain/use case không khởi động hạ tầng |
| Tuổi thọ và mức độ quan trọng | Công cụ nội bộ nhỏ, phạm vi hẹp | Capability cốt lõi, tồn tại lâu và rủi ro cao |

Một tiêu chí đơn lẻ không quyết định kiến trúc. Chẳng hạn, một CRUD có yêu cầu audit pháp lý và phân quyền nhiều cấp có thể cần port rõ cho audit/authorization dù phần lưu dữ liệu vẫn đơn giản.

## 6. Những gì nên cô lập và những gì có thể giữ đơn giản

Ngay cả trong ứng dụng CRUD, không phải mọi thứ đều cần port riêng. Ngược lại, trong miền phức tạp, không phải mọi getter hoặc mapper đều cần abstraction.

**Nên cô lập khi:**

- Có chính sách nghiệp vụ cần kiểm thử độc lập.
- Dependency có khả năng thay đổi hoặc khó kiểm thử (payment, email, identity, clock, file storage).
- Một thao tác cần phối hợp nhiều nguồn dữ liệu hoặc hệ thống ngoài.
- Tính nhất quán, retry, audit hoặc idempotency là yêu cầu rõ ràng.
- Nhiều adapter cần thực hiện cùng một contract.

**Có thể giữ đơn giản khi:**

- Logic chỉ là mapping một-một, không có semantics riêng.
- Một class chỉ bọc lại một repository method mà không thêm chính sách.
- Chỉ có một implementation ổn định và abstraction không có người dùng thứ hai hoặc lý do thay thế.
- Tách lớp khiến luồng dữ liệu khó theo dõi hơn nhưng không cải thiện testability hay changeability.

Đừng tạo IRepository, IService, IManager cho mọi class theo thói quen. Đặt tên port theo capability mà application cần, chẳng hạn CourseCatalog hoặc PaymentGateway, thay vì tên công nghệ như JpaCourseRepository.

## 7. Chi phí thực tế của từng lựa chọn

| Chi phí/lợi ích | CRUD tối giản | Clean Architecture rõ boundary |
| --- | --- | --- |
| Số file và wiring ban đầu | Ít | Nhiều hơn |
| Tốc độ CRUD ban đầu | Thường nhanh | Chậm hơn nếu domain chưa có quy tắc |
| Test use case không DB | Có thể khó nếu service gắn ORM | Tự nhiên qua fake/stub port |
| Thay ORM/database | Có thể lan vào service | Thường giới hạn ở adapter |
| Mapping | Ít lớp mapping | Có thể có nhiều DTO/projection |
| Tìm luồng thực thi | Dễ khi feature nhỏ | Cần hiểu port/adapter |
| Bảo vệ invariant | Dễ phân tán nếu service phình to | Có vị trí rõ trong domain/use case |
| Bảo trì khi workflow tăng | Có thể phát sinh coupling | Có cấu trúc để quản lý thay đổi |

Chi phí của Clean Architecture không chỉ là số class. Cần duy trì contract, mapper, wiring và test cho các boundary. Lợi ích xuất hiện khi các ranh giới đó giúp thay đổi độc lập hoặc giảm rủi ro. Nếu không có thay đổi tương ứng, abstraction chỉ là chi phí.

## 8. Chiến lược kiểm thử phù hợp với mức cô lập

### 8.1. Với CRUD đơn giản

- Unit test service cho validation và nhánh nghiệp vụ nhỏ.
- Controller test cho request/response và status code.
- Repository integration test cho query, unique constraint và mapping ORM.
- Không cần fake mọi repository nếu test chỉ kiểm tra query database.

Ví dụ test service trực tiếp, không khởi động Spring context:

```java
@Test
void rejectsBlankTopicNameBeforeWriting() {
    var repository = org.mockito.Mockito.mock(CourseTopicRepository.class);
    var service = new CourseTopicService(repository);

    assertThrows(
            IllegalArgumentException.class,
            () -> service.create(new CourseTopicRequest("  ")));
    org.mockito.Mockito.verifyNoInteractions(repository);
}
```

Test này xác minh validation cục bộ. Unique slug vẫn cần repository/database integration test vì hai request đồng thời có thể cùng vượt qua bước exists.

### 8.2. Với miền nghiệp vụ phức tạp

- Domain unit test cho invariant và state transition bằng object thuần.
- Application unit test cho thứ tự điều phối và kết quả use case với fake/stub output ports.
- Adapter integration test cho SQL, transaction, serialization và provider protocol.
- Contract test để bảo đảm adapter thực hiện đúng port.
- Architecture test để phát hiện dependency hướng sai vào framework hoặc adapter.

### 8.3. Ví dụ test use case bằng fake

Fake repository lưu trạng thái trong bộ nhớ; catalog được thay bằng lambda trả kết quả cố định. Các double này đủ cho unit test use case, không mô phỏng transaction hoặc truy vấn database.

```java
// test/enrollment/InMemoryEnrollmentRepository.java
package vn.edu.learning.application.enrollment;

import java.util.HashSet;
import java.util.Set;
import vn.edu.learning.domain.enrollment.*;

final class InMemoryEnrollmentRepository implements EnrollmentRepository {
    private final Set<String> keys = new HashSet<>();

    private String key(LearnerId learnerId, CourseId courseId) {
        return learnerId.value() + ":" + courseId.value();
    }

    @Override
    public boolean exists(LearnerId learnerId, CourseId courseId) {
        return keys.contains(key(learnerId, courseId));
    }

    @Override
    public void save(Enrollment enrollment) {
        keys.add(key(enrollment.learnerId(), enrollment.courseId()));
    }

    boolean isEmpty() {
        return keys.isEmpty();
    }
}
```

```java
// test/enrollment/RegisterCourseServiceTest.java
package vn.edu.learning.application.enrollment;

import static org.junit.jupiter.api.Assertions.*;

import java.util.Optional;
import org.junit.jupiter.api.Test;
import vn.edu.learning.domain.catalog.CourseOffering;
import vn.edu.learning.domain.enrollment.*;
import vn.edu.learning.domain.shared.DomainRuleViolation;

class RegisterCourseServiceTest {
    @Test
    void rejectsRegistrationWhenPrerequisitesAreMissing() {
        var learnerId = new LearnerId("learner-7");
        var courseId = new CourseId("course-42");
        CourseCatalog catalog = id ->
                Optional.of(new CourseOffering(id, true));
        var repository = new InMemoryEnrollmentRepository();
        PrerequisiteChecker prerequisites = (learner, course) -> false;
        var useCase = new RegisterCourseService(
                catalog, repository, prerequisites);
        var command = new RegisterCourseCommand(learnerId, courseId);

        assertThrows(DomainRuleViolation.class,
                () -> useCase.execute(command));
        assertTrue(repository.isEmpty());
    }
}
```

Test này xác minh một quy tắc và kết quả quan sát được: không tạo enrollment khi thiếu tiên quyết. Fake không chứng minh query adapter lấy đúng dữ liệu; điều đó cần integration test riêng.

## 9. Khi nào nên tiến hóa từ CRUD sang Clean Architecture?

Không cần viết lại toàn bộ module ngay khi xuất hiện quy tắc đầu tiên. Có thể tiến hóa theo từng capability:

1. Giữ controller mỏng và gom logic vào service theo feature.
2. Khi service bắt đầu chứa nhiều invariant, chuyển quy tắc đó vào domain object hoặc domain policy.
3. Khi use case phụ thuộc framework/database làm test khó, định nghĩa output port cho dependency đang gây coupling.
4. Di chuyển implementation của port sang adapter và nối ở composition root.
5. Tách application command/result khỏi ORM entity nếu schema persistence đang chi phối contract nghiệp vụ.
6. Thêm test ở domain, use case và adapter trước khi tiếp tục tách các boundary khác.

Ví dụ, module CourseTopic vẫn có thể giữ CRUD tối giản, trong khi module Enrollment dùng domain model và ports. Đây là cách tổ chức hợp lý trong modular monolith; không cần tách microservice chỉ để có ranh giới.

### 9.1. Dấu hiệu cần xem xét tái cấu trúc

- Service chứa nhiều nhánh if/else theo trạng thái và vai trò.
- Cùng một quy tắc được lặp trong controller, job và consumer.
- Thay đổi ORM làm thay đổi chữ ký use case hoặc API.
- Unit test cần khởi động database chỉ để kiểm tra chính sách.
- Một request gọi nhiều hệ thống ngoài nhưng không có failure/consistency policy rõ.
- Entity chỉ còn getter/setter, invariant nằm rải rác ở service.
- Mock/stub quá nhiều vì class vừa điều phối vừa truy vấn và định dạng response.

Các dấu hiệu này là tín hiệu để xem xét boundary, không phải lệnh phải tạo thêm lớp. Xác định nguyên nhân coupling trước khi chọn refactor.

## 10. Các sai lầm khi chọn mức cô lập

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Áp mọi port/adapter cho CRUD một bảng | Boilerplate và mapping không cần thiết | Bắt đầu với feature service rõ ràng |
| Giữ mọi logic trong CRUD service khi domain lớn dần | Invariant phân tán, test khó | Trích domain behavior và use case |
| Dùng ORM entity làm API/domain model ở mọi nơi | Schema persistence chi phối thay đổi | Tách model ở boundary có lý do |
| Tạo abstraction chung chung trước khi biết nhu cầu | Contract yếu, khó hiểu | Đặt port theo capability thực |
| Cho domain gọi repository/HTTP trực tiếp | Vi phạm hướng phụ thuộc | Use case điều phối qua port |
| Tách microservice để giải quyết coupling trong code | Tăng chi phí vận hành và phân tán transaction | Ưu tiên module boundary trước |
| Coi nhiều interface là kiến trúc tốt | Không bảo đảm dependency đúng | Kiểm tra hướng import và quyền sở hữu contract |
| Refactor toàn module cùng lúc | Rủi ro lớn, khó đối chiếu hành vi | Tiến hóa từng use case/capability |

## 11. Ghi lại quyết định kiến trúc

Với lựa chọn có ảnh hưởng dài hạn, ghi một Architecture Decision Record (ADR) ngắn:

- **Context:** vấn đề và quy mô nghiệp vụ hiện tại.
- **Decision:** module nào dùng CRUD tối giản, module nào cần domain/use case/ports.
- **Consequences:** chi phí wiring/test/mapping và lợi ích dự kiến.
- **Revisit triggers:** dấu hiệu nào khiến nhóm xem xét lại, ví dụ workflow mới, provider thứ hai, audit bắt buộc hoặc transaction xuyên nhiều aggregate.

ADR tránh việc lựa chọn tạm thời bị hiểu nhầm là nguyên tắc cứng cho mọi module. Nó cũng giúp nhóm mới biết tại sao một dependency framework được chấp nhận ở một feature nhưng bị cấm ở feature khác.

## 12. Checklist ra quyết định

Trước khi thêm lớp hoặc port, hãy tự hỏi:

- Quy tắc nghiệp vụ có phức tạp hoặc thay đổi độc lập với schema không?
- Có hành vi nào cần test mà không cần database/framework không?
- Dependency này có khả năng thay thế, biến động hoặc khó kiểm thử không?
- Port mô tả capability của ứng dụng hay chỉ đổi tên một API framework?
- Boundary mới có giảm coupling hoặc làm rõ transaction/failure semantics không?
- Chi phí mapper, wiring và test có tương xứng lợi ích không?
- Có thể cô lập một capability thay vì tái cấu trúc toàn module không?

Nếu chưa có lợi ích cụ thể, giữ thiết kế đơn giản và ghi nhận trigger để xem xét lại sau.

## 13. Kết luận

Ứng dụng CRUD đơn giản thường cần đường đi ngắn, module theo feature và service mỏng; chấp nhận một mức phụ thuộc framework có chủ đích có thể hợp lý khi quy tắc ít và công nghệ ổn định. Miền nghiệp vụ phức tạp cần cô lập invariant trong domain, điều phối qua use case và định nghĩa output ports để adapter/framework nằm phía ngoài.

Không chọn kiến trúc theo số lượng lớp. Hãy chọn mức cô lập dựa trên độ phức tạp của quy tắc, workflow, tích hợp, yêu cầu nhất quán, khả năng thay đổi và chi phí kiểm thử. Tiến hóa từng capability khi có bằng chứng coupling đang cản trở thay đổi; một modular monolith có thể chứa cả CRUD tối giản lẫn các module Clean Architecture.

**Câu hỏi tự đánh giá:** Với feature đang thiết kế, lợi ích cụ thể nào khiến một port hoặc adapter đáng để duy trì? Nếu chưa thể nêu rõ thay đổi, invariant hoặc kiểm thử nào được cải thiện, có lẽ mức cô lập hiện tại đã đủ.
