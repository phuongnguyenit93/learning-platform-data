# Kiểm tra hướng phụ thuộc, quyền sở hữu port và khả năng phát hiện vi phạm

## 1. Mục tiêu của architecture review

Một hệ thống có các package tên là domain, application, adapters và infrastructure chưa chắc đã tuân theo Clean Architecture. Tên thư mục chỉ mô tả cách nhóm code; điều cần review là **dependency thực tế trong mã nguồn**: lớp nào import, giữ tham chiếu, kế thừa hoặc nhận kiểu dữ liệu của lớp nào.

Review cần trả lời ba câu hỏi:

1. **Hướng phụ thuộc có đúng không?** Domain và application có độc lập với framework, database và adapter không?
2. **Port thuộc về ai?** Contract có nằm ở lớp chính sách cần khả năng đó, hay bị đặt trong adapter/framework?
3. **Vi phạm có được phát hiện tự động không?** Quy tắc có thành architecture tests chạy trong CI hay chỉ tồn tại trong tài liệu?

Clean Architecture không cấm mọi dependency hướng ra ngoài ở toàn bộ chương trình. Adapter và composition root phải biết công nghệ cụ thể. Quy tắc cốt lõi là source-code dependencies của chính sách nghiệp vụ hướng vào trong; lớp ngoài hiện thực các contract do lớp trong sở hữu.

## 2. Phân biệt hướng gọi lúc chạy và hướng phụ thuộc mã nguồn

Khi một học viên đăng ký học phần, luồng chạy có thể đi từ controller ra database:

```mermaid
sequenceDiagram
    participant Web as Web Controller
    participant UC as RegisterCourse Use Case
    participant Port as CourseRepository Port
    participant Adapter as JDBC Adapter
    participant DB as Database
    Web->>UC: register(command)
    UC->>Port: findById(courseId)
    Note over Port,Adapter: Runtime dispatch qua interface
    Port->>Adapter: implementation được gọi
    Adapter->>DB: SELECT / INSERT
    DB-->>Adapter: row
    Adapter-->>UC: Domain model
    UC-->>Web: Result
```

Luồng gọi lúc chạy đi ra ngoài để truy cập database. Nhưng hướng phụ thuộc mã nguồn vẫn hướng vào trong:

- Controller import input port của application.
- Use case import output port và domain model.
- JDBC adapter import output port để hiện thực interface.
- Composition root biết cả use case và adapter để nối object graph.

Đừng dùng sơ đồ runtime call để kết luận dependency direction. Hãy xem import, type signature, annotation, inheritance và cấu hình wiring.

## 3. Xác định các lớp và package boundary

Ví dụ package layout cho capability đăng ký học phần:

```text
com.acme.learning/
  domain/
    course/
      Course.java
      CourseId.java
  application/
    port/
      in/
        RegisterCourseUseCase.java
        RegisterCourseCommand.java
      out/
        CourseRepository.java
    service/
      RegisterCourseService.java
  adapters/
    in/
      web/
        CourseController.java
    out/
      persistence/
        JpaCourseRepositoryAdapter.java
        CourseJpaEntity.java
        SpringDataCourseRepository.java
  bootstrap/
    ApplicationConfiguration.java
```

Hướng phụ thuộc được mong đợi:

| Thành phần | Được phụ thuộc vào | Không được phụ thuộc vào |
| --- | --- | --- |
| Domain | Thư viện nền tảng cần thiết, các kiểu domain cùng lớp | Application, adapter, framework, database |
| Application | Domain và các port do application sở hữu | Adapter cụ thể, bootstrap, framework web/persistence |
| Inbound adapter | Input port, kiểu request/response của adapter, framework giao tiếp | Outbound adapter cụ thể |
| Outbound adapter | Output port, domain model, driver/framework hạ tầng | Inbound adapter |
| Bootstrap/composition root | Application, adapter cụ thể, framework cấu hình | Không có lớp chính sách nào được bootstrap gọi ngược |

Bảng này là một policy mẫu. Nếu hệ thống có thêm module như reporting hoặc messaging, hãy xác định vị trí của chúng theo cùng nguyên tắc thay vì nới lỏng mọi package cho tiện.

## 4. Review quyền sở hữu input port và output port

Port là contract ở ranh giới của một chính sách. Quyền sở hữu nên thuộc về phía cần contract đó, không thuộc về công nghệ hiện thực nó.

### 4.1. Input port: application công bố hành động use case

Inbound adapter cần kích hoạt hành động đăng ký học phần. Vì vậy application định nghĩa input port:

```java
// application/port/in/RegisterCourseUseCase.java
package com.acme.learning.application.port.in;

public interface RegisterCourseUseCase {
    RegistrationResult register(RegisterCourseCommand command);
}
```

Controller phụ thuộc vào input port:

```java
// adapters/in/web/CourseController.java
package com.acme.learning.adapters.in.web;

import com.acme.learning.application.port.in.RegisterCourseCommand;
import com.acme.learning.application.port.in.RegisterCourseUseCase;

public final class CourseController {
    private final RegisterCourseUseCase registerCourse;

    public CourseController(RegisterCourseUseCase registerCourse) {
        this.registerCourse = registerCourse;
    }

    public HttpResponse register(RegisterCourseRequest request) {
        var command = new RegisterCourseCommand(
                request.learnerId(), request.courseId());
        var result = registerCourse.register(command);
        return HttpResponse.created(result.registrationId());
    }
}
```

HttpResponse, RegisterCourseRequest và CourseController thuộc ví dụ của web adapter; chúng không xuất hiện trong chữ ký của input port. Một CLI hoặc message consumer khác có thể gọi cùng port mà không cần phụ thuộc controller.

### 4.2. Output port: application định nghĩa khả năng nó cần

Use case cần đọc và lưu Course. Contract thuộc application vì application là bên quyết định cần thao tác nào:

```java
// application/port/out/CourseRepository.java
package com.acme.learning.application.port.out;

import java.util.Optional;
import com.acme.learning.domain.course.Course;
import com.acme.learning.domain.course.CourseId;

public interface CourseRepository {
    Optional<Course> findById(CourseId id);
    void save(Course course);
}
```

Adapter persistence hiện thực contract:

```java
// adapters/out/persistence/JpaCourseRepositoryAdapter.java
package com.acme.learning.adapters.out.persistence;

import java.util.Optional;
import com.acme.learning.application.port.out.CourseRepository;
import com.acme.learning.domain.course.Course;
import com.acme.learning.domain.course.CourseId;

public final class JpaCourseRepositoryAdapter implements CourseRepository {
    private final SpringDataCourseRepository repository;

    public JpaCourseRepositoryAdapter(SpringDataCourseRepository repository) {
        this.repository = repository;
    }

    @Override
    public Optional<Course> findById(CourseId id) {
        return repository.findById(id.value()).map(CourseMapper::toDomain);
    }

    @Override
    public void save(Course course) {
        repository.save(CourseMapper.toEntity(course));
    }
}
```

SpringDataCourseRepository, CourseJpaEntity và CourseMapper nằm trong package adapter. Application không import các kiểu đó và không trả JPA entity ra ngoài.

### 4.3. Không đặt port theo thói quen

Không phải mọi interface repository đều bắt buộc nằm trong domain. Hãy đặt contract ở phía tiêu thụ:

- Nếu use case cần lưu aggregate, output port thường thuộc application.
- Nếu domain policy thực sự cần một abstraction để thực hiện một quy tắc domain, hãy đánh giá xem contract có thuộc domain hay application; tránh để domain gọi database/network trực tiếp.
- Nếu interface chỉ là API do Spring Data tạo ra để adapter dùng, nó thuộc adapter persistence, không phải application port.

Một dấu hiệu sai là application định nghĩa port nhưng port lại trả về Page của Spring Data, EntityManager, HttpServletRequest hoặc JPA entity. Khi đó công nghệ đã lọt qua contract.

## 5. Kiểm tra dependency leakage qua type signature

Review không chỉ tìm import trực tiếp trong thân method. Framework có thể lọt vào lớp trong qua:

- Field hoặc constructor parameter.
- Return type, parameter type hoặc generic type.
- Superclass, implemented interface hoặc annotation.
- Exception được ném ra khỏi application boundary.
- Static helper hoặc constant của adapter.

Ví dụ không phù hợp trong application:

```java
// Sai: application port phơi bày kiểu của framework persistence.
public interface CourseRepository {
    org.springframework.data.domain.Page<CourseJpaEntity> search(
            org.springframework.data.domain.Pageable pageable);
}
```

Thiết kế này khiến caller application phải biết Spring Data và persistence entity. Có thể thay bằng contract trung lập:

```java
public record CoursePageRequest(int page, int size) {}

public record CourseSummary(String id, String title) {}

public record CoursePage(
        java.util.List<CourseSummary> items,
        int page,
        int size,
        long totalItems) {}

public interface CourseCatalog {
    CoursePage search(CoursePageRequest request);
}
```

Adapter chuyển Pageable/Page sang kiểu application. Nếu kiểu phân trang thực sự là khái niệm nghiệp vụ, hãy đặt tên và semantics theo nghiệp vụ; nếu chỉ là cơ chế hiển thị, có thể để web adapter tự xử lý.

## 6. Composition root là điểm nối được phép biết chi tiết

Composition root là nơi tạo và nối object graph. Nó có thể phụ thuộc cả application port lẫn adapter cụ thể:

```java
// bootstrap/ApplicationConfiguration.java
package com.acme.learning.bootstrap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import com.acme.learning.adapters.out.persistence.JpaCourseRepositoryAdapter;
import com.acme.learning.adapters.out.persistence.SpringDataCourseRepository;
import com.acme.learning.application.port.in.RegisterCourseUseCase;
import com.acme.learning.application.port.out.CourseRepository;
import com.acme.learning.application.service.RegisterCourseService;

@Configuration
public class ApplicationConfiguration {
    @Bean
    CourseRepository courseRepository(
            SpringDataCourseRepository springDataRepository) {
        return new JpaCourseRepositoryAdapter(springDataRepository);
    }

    @Bean
    RegisterCourseUseCase registerCourse(CourseRepository courses) {
        return new RegisterCourseService(courses);
    }
}
```

Trong cấu hình này composition root tạo adapter JDBC rồi nối interface vào use case. Với adapter in-memory, có thể khai báo một bean thay thế theo profile khác; bảo đảm mỗi môi trường chỉ có một bean CourseRepository được chọn. Không để use case tự kiểm tra môi trường và tự khởi tạo adapter.

Implementation của use case cũng chỉ nhận port:

```java
// application/service/RegisterCourseService.java
package com.acme.learning.application.service;

import java.util.Objects;
import com.acme.learning.application.port.in.RegisterCourseCommand;
import com.acme.learning.application.port.in.RegisterCourseUseCase;
import com.acme.learning.application.port.out.CourseRepository;

public final class RegisterCourseService implements RegisterCourseUseCase {
    private final CourseRepository courses;

    public RegisterCourseService(CourseRepository courses) {
        this.courses = Objects.requireNonNull(courses);
    }

    @Override
    public RegistrationResult register(RegisterCourseCommand command) {
        // Application orchestration and domain policy go here.
        // Persistence is accessed only through CourseRepository.
        return RegistrationResult.accepted(command.courseId());
    }
}
```

RegistrationResult và RegisterCourseCommand là application types. Chi tiết nghiệp vụ đầy đủ được lược bỏ vì mục tiêu đoạn này là kiểm tra kiểu dependency của use case.

Có thể cho bootstrap phụ thuộc adapter cụ thể trực tiếp khi cần tự tạo instance. Đây là ngoại lệ có chủ đích ở outermost layer, không phải lý do để cho application import adapter.

## 7. Quy trình review dependency direction

Thực hiện review theo thứ tự để tìm nguyên nhân thay vì chỉ đếm số interface:

1. Xác định package/module thực tế của domain, application, inbound adapter, outbound adapter và bootstrap.
2. Kiểm tra import, constructor, field, method signature, annotation và inheritance trong domain/application.
3. Tìm mọi tham chiếu từ application/domain tới package adapter hoặc framework.
4. Xác minh input port nằm ở application và inbound adapter gọi port đó.
5. Xác minh output port nằm ở phía policy tiêu thụ; adapter hiện thực interface đó.
6. Kiểm tra application port chỉ dùng domain/application types, không phơi bày ORM/web/driver types.
7. Kiểm tra inbound và outbound adapter không phụ thuộc trực tiếp lẫn nhau.
8. Kiểm tra composition root là nơi wiring concrete implementation.
9. Tìm dependency cycles giữa feature/package/module.
10. Xác nhận các quy tắc quan trọng được thực thi tự động trong build/CI.

Đọc cả dependency graph ở compile time và cấu hình runtime. Spring component scanning hoặc reflection có thể tạo wiring mà import graph không thể diễn tả đầy đủ; architecture test tĩnh cần được bổ sung bằng startup/configuration test khi có rủi ro.

## 8. Tự động hóa quy tắc bằng ArchUnit

ArchUnit đọc bytecode Java đã biên dịch để kiểm tra dependency giữa package, class và layer. Thêm dependency JUnit 5 của ArchUnit vào test scope theo phiên bản đã được dự án phê duyệt:

```gradle
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:<project-approved-version>")
}
```

Không dùng version placeholder trong build thật; thay bằng phiên bản đã được quản lý tập trung trong version catalog hoặc dependency management.

### 8.1. Layer rules

Ví dụ sau giả định package root là com.acme.learning:

```java
// test/architecture/ArchitectureRulesTest.java
package com.acme.learning.architecture;

import static com.tngtech.archunit.library.Architectures.layeredArchitecture;

import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import org.junit.jupiter.api.Test;
import com.acme.learning.application.port.in.RegisterCourseUseCase;
import com.acme.learning.application.port.out.CourseRepository;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.classes;
import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;
```

Đây là phần import đầu file; các rule tiếp theo là field/method trong cùng class ArchitectureRulesTest.

Có thể định nghĩa các layer và hướng truy cập:

```java
@AnalyzeClasses(
        packages = "com.acme.learning",
        importOptions = ImportOption.DoNotIncludeTests.class)
class ArchitectureRulesTest {
    @ArchTest
    static final ArchRule dependency_direction =
            layeredArchitecture()
                    .consideringAllDependencies()
                    .layer("Domain").definedBy("..domain..")
                    .layer("Application").definedBy("..application..")
                    .layer("InboundAdapters").definedBy("..adapters.in..")
                    .layer("OutboundAdapters").definedBy("..adapters.out..")
                    .layer("Bootstrap").definedBy("..bootstrap..")
                    .whereLayer("Domain").mayNotAccessAnyLayer()
                    .whereLayer("Application").mayOnlyAccessLayers("Domain")
                    .whereLayer("InboundAdapters")
                        .mayOnlyAccessLayers("Application", "Domain")
                    .whereLayer("OutboundAdapters")
                        .mayOnlyAccessLayers("Application", "Domain")
                    .whereLayer("Bootstrap")
                        .mayOnlyAccessLayers(
                                "Domain", "Application",
                                "InboundAdapters", "OutboundAdapters");
}
```

Rule này phát hiện ví dụ application import JpaCourseRepositoryAdapter hoặc domain import application. Bootstrap được phép biết các layer để wiring; các layer khác không được dùng bootstrap như một dependency.

### 8.2. Cấm framework lọt vào domain và application

```java
@ArchTest
static final ArchRule inner_layers_do_not_depend_on_frameworks =
        noClasses()
                .that().resideInAnyPackage("..domain..", "..application..")
                .should().dependOnClassesThat()
                .resideInAnyPackage(
                        "org.springframework..",
                        "org.hibernate..",
                        "jakarta.persistence..",
                        "jakarta.servlet..",
                        "java.sql..");
```

Danh sách package cần điều chỉnh theo stack thực tế. Không thêm toàn bộ thư viện ngoài vào danh sách cấm một cách máy móc: domain/application vẫn có thể dùng thư viện Java thuần hoặc thư viện không làm rò rỉ framework boundary. Điều cần bảo vệ là chính sách không phụ thuộc công nghệ delivery/persistence.

### 8.3. Cấm adapter phụ thuộc chéo

```java
@ArchTest
static final ArchRule inbound_adapter_does_not_depend_on_outbound_adapter =
        noClasses()
                .that().resideInAPackage("..adapters.in..")
                .should().dependOnClassesThat()
                .resideInAPackage("..adapters.out..");

@ArchTest
static final ArchRule outbound_adapter_does_not_depend_on_inbound_adapter =
        noClasses()
                .that().resideInAPackage("..adapters.out..")
                .should().dependOnClassesThat()
                .resideInAPackage("..adapters.in..");
```

Nếu web controller cần gửi message, controller nên gọi input port/use case; use case gọi output port messaging. Controller không nên import Kafka producer adapter để bỏ qua application boundary.

### 8.4. Kiểm tra port ownership và implementation

Với port quan trọng, kiểm tra chính xác package và class triển khai:

```java
@Test
void courseRepositoryPortIsOwnedByApplication() {
    JavaClasses imported = new ClassFileImporter()
            .withImportOption(ImportOption.DoNotIncludeTests.class)
            .importPackages("com.acme.learning");

    assertEquals(
            "com.acme.learning.application.port.out",
            imported.get(CourseRepository.class).getPackageName());
    assertEquals(
            "com.acme.learning.application.port.in",
            imported.get(RegisterCourseUseCase.class).getPackageName());
}

@ArchTest
static final ArchRule jpa_adapter_implements_application_port =
        classes()
                .that().haveSimpleName("JpaCourseRepositoryAdapter")
                .should().implement(CourseRepository.class);
```

Đây là kiểm tra package của hai contract cụ thể và xác minh adapter thực hiện output port. Với nhiều port, có thể tạo convention hoặc test theo danh sách contract quan trọng; tránh phụ thuộc hoàn toàn vào hậu tố tên class vì đổi tên không nên làm mất bảo vệ.

### 8.5. Phát hiện package cycle

```java
@ArchTest
static final ArchRule feature_slices_are_free_of_cycles =
        slices()
                .matching("com.acme.learning.(*)..")
                .should().beFreeOfCycles();
```

Cycle giữa các feature thường là dấu hiệu ownership chưa rõ hoặc shared package đang chứa logic thuộc nhiều capability. Tách contract ổn định hoặc chuyển orchestration lên application layer thay vì thêm import ngược để giải quyết nhanh.

Các snippet ArchUnit trên là các phần tiếp nối của cùng test class. Đặt static import assertEquals ở đầu file và giữ CourseRepository/RegisterCourseUseCase trong danh sách import của test. Trong dự án thực tế, chạy test này cùng test suite thường xuyên để lỗi kiến trúc được phát hiện ngay ở pull request.

## 9. Kiểm tra bằng module boundary ở build time

ArchUnit kiểm tra bytecode dependency, còn build modules có thể ngăn dependency sai ngay khi compile. Với modular monolith, có thể tách Gradle/Maven modules:

| Module | Dependency được phép |
| --- | --- |
| domain | Không phụ thuộc module ứng dụng/hạ tầng |
| application | domain |
| adapter-web | application, domain và framework web |
| adapter-jdbc | application, domain và framework persistence |
| bootstrap | application, adapters và framework runtime |

Ví dụ quan hệ module:

```text
domain
  ^
  |
application
  ^              ^
  |              |
adapter-web   adapter-jdbc
  ^              ^
   \            /
    \          /
      bootstrap
```

Trong Gradle, khai báo dependency theo hướng này giúp compiler từ chối import adapter từ application nếu application không khai báo dependency tới module đó. Không tạo dependency ngược chỉ để dùng một DTO hoặc helper; chuyển kiểu trung lập vào module sở hữu đúng contract.

## 10. Đọc kết quả architecture test và xử lý vi phạm

Khi rule fail, đừng chỉ thêm exception vào test. Xác định:

1. Dependency là type nào và được dùng ở field, constructor, method hay annotation?
2. Lớp nào đang sở hữu chính sách và lớp nào chỉ hiện thực công nghệ?
3. Có thể thay concrete dependency bằng port do consumer sở hữu không?
4. Adapter có đang trả framework model qua boundary không?
5. Dependency đó là wiring hợp lệ ở bootstrap hay logic đã lọt vào lớp trong?

Ví dụ vi phạm:

```java
// Sai: application biết adapter cụ thể.
package com.acme.learning.application.service;

import com.acme.learning.adapters.out.persistence.JpaCourseRepositoryAdapter;

public final class RegisterCourseService {
    private final JpaCourseRepositoryAdapter repository;
}
```

Sửa bằng cách phụ thuộc output port:

```java
package com.acme.learning.application.service;

import com.acme.learning.application.port.out.CourseRepository;

public final class RegisterCourseService {
    private final CourseRepository repository;

    public RegisterCourseService(CourseRepository repository) {
        this.repository = repository;
    }
}
```

Sau sửa, bootstrap/DI container nối JpaCourseRepositoryAdapter vào CourseRepository. Test use case có thể inject fake repository; architecture rule bảo vệ việc không quay lại phụ thuộc adapter.

Không nên làm rule yếu đi bằng cách cho phép toàn bộ application truy cập package infrastructure. Nếu có một ngoại lệ hợp lệ, giới hạn ở đúng class/package và ghi lý do, người chịu trách nhiệm cùng điều kiện xem xét lại.

## 11. Giới hạn của static architecture tests

ArchUnit và module boundaries rất hữu ích nhưng không phát hiện mọi vấn đề:

- Reflection, service loader, dependency injection và cấu hình runtime có thể tạo quan hệ không hiện rõ qua import.
- Một port có thể nằm đúng package nhưng contract vẫn phơi bày kiểu framework hoặc quá rộng.
- Một adapter có thể implement interface đúng nhưng mapping sai semantics.
- Một class có dependency hợp lệ nhưng vẫn chứa quá nhiều trách nhiệm.
- Quy tắc tên/package có thể pass dù code không diễn đạt đúng policy ownership.

Vì vậy, kết hợp static rules với review contract, adapter contract tests, integration tests và kiểm tra startup wiring. Architecture tests xác nhận cấu trúc phụ thuộc; behavior tests xác nhận implementation thực hiện đúng contract.

## 12. Checklist review pull request

Trước khi duyệt thay đổi kiến trúc, kiểm tra:

- [ ] Domain không import application, adapter, web, ORM hoặc database driver.
- [ ] Application chỉ phụ thuộc domain và các thư viện nền tảng được chấp nhận.
- [ ] Input port được application sở hữu; inbound adapter gọi qua input port.
- [ ] Output port được policy tiêu thụ sở hữu; adapter bên ngoài hiện thực port.
- [ ] Port dùng domain/application types, không phơi bày framework types.
- [ ] Inbound và outbound adapter không phụ thuộc trực tiếp lẫn nhau.
- [ ] Concrete adapters chỉ được chọn/nối ở composition root.
- [ ] Không phát sinh package/module cycle.
- [ ] Architecture tests chạy trong CI và có failure message dễ hiểu.
- [ ] Ngoại lệ có phạm vi hẹp, lý do rõ và người chịu trách nhiệm.

## 13. Kết luận

Review Clean Architecture phải dựa trên dependency thực tế, không dựa vào tên package hoặc sơ đồ runtime. Domain và application giữ chính sách ở phía trong; input/output ports thuộc phía cần contract; adapters phụ thuộc vào các port để hiện thực công nghệ; composition root nối implementation cụ thể ở phía ngoài.

Kết hợp review import/type signature với ArchUnit layer rules, port ownership tests, cycle detection và build module boundaries sẽ biến Dependency Rule thành quy tắc có thể kiểm tra lặp lại. Static tests cần đi cùng contract/integration tests và review semantics để bảo đảm cả cấu trúc lẫn hành vi đều đúng.

**Câu hỏi tự đánh giá:** Nếu đổi Spring Data adapter sang một adapter khác, những package nào cần thay đổi? Nếu câu trả lời bao gồm domain hoặc application policy, hãy lần theo import/type signature để tìm dependency đã đi sai hướng và thêm architecture test ngăn vi phạm quay lại.
