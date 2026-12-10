# Kiểm tra vị trí port, implementation và các API được phép công khai

## 1. Vì sao cần kiểm thử kiến trúc?

Unit test có thể chứng minh một use case trả đúng kết quả, nhưng không tự phát hiện việc một class trong domain bắt đầu import Spring, một controller gọi thẳng JDBC repository, hoặc một implementation bị đặt nhầm vào package application.

Đó là các lỗi về **cấu trúc phụ thuộc**. Chúng có thể không làm test nghiệp vụ thất bại ngay, nhưng dần phá vỡ khả năng thay framework, database hoặc giao diện.

Architecture test biến các quy tắc thiết kế thành kiểm tra tự động. Với Clean Architecture, cần bảo vệ ít nhất ba điều:

1. **Vị trí:** port thuộc application; implementation thuộc adapter ở vòng ngoài.
2. **Hướng phụ thuộc:** domain/application không phụ thuộc adapter, framework hoặc composition root.
3. **Phạm vi công khai:** chỉ công khai những contract cần thiết; không vô tình biến implementation, ORM model hoặc SDK type thành API.

Bài thuộc chương **Kiểm thử kiến trúc** của module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. Module áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**, đồng thời thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc.

Sau bài này, bạn có thể định nghĩa package rule, kiểm tra vị trí port và implementation bằng ArchUnit, giới hạn API công khai bằng module/package boundary, và chạy các quy tắc đó trong CI.

## 2. Bắt đầu từ package contract rõ ràng

Một cấu trúc ví dụ:

```text
com.acme.learning
├── domain
│   ├── model
│   └── policy
├── application
│   ├── port
│   │   ├── in
│   │   └── out
│   └── usecase
├── adapter
│   ├── in
│   │   └── web
│   └── out
│       ├── persistence
│       └── payment
└── bootstrap
```

Ý nghĩa của từng vùng:

| Package | Chứa gì? | Được phụ thuộc vào |
| --- | --- | --- |
| `domain..` | Entity, Value Object, domain policy | JDK và domain cùng tầng |
| `application.port.in..` | Input port/use case contract | Domain |
| `application.port.out..` | Output port mà use case cần | Domain |
| `application.usecase..` | Điều phối nghiệp vụ | Domain và application ports |
| `adapter.in..` | Controller, consumer, CLI mapper | Input ports và contract cần thiết |
| `adapter.out..` | JDBC, ORM, HTTP client, cache, broker | Output ports và SDK/framework tương ứng |
| `bootstrap..` | Composition Root, wiring | Application và adapter implementation |

Dependency Rule nói về hướng phụ thuộc mã nguồn: adapter có thể implement output port do application sở hữu; application không import adapter implementation. Composition Root là nơi biết cả hai phía để nối chúng.

## 3. Port thuộc application, implementation thuộc adapter

Ví dụ output port:

```java
// application/port/out/EnrollmentRepository.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.model.Enrollment;

public interface EnrollmentRepository {
    void save(Enrollment enrollment);
}
```

Implementation JDBC ở vòng ngoài:

```java
// adapter/out/persistence/JdbcEnrollmentRepository.java
package com.acme.learning.adapter.out.persistence;

import com.acme.learning.application.port.out.EnrollmentRepository;
import com.acme.learning.domain.model.Enrollment;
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
            enrollment.id().value(),
            enrollment.learnerId().value(),
            enrollment.courseId().value(),
            Timestamp.from(enrollment.registeredAt())
        );
    }
}
```

Application chỉ biết interface `EnrollmentRepository`. Adapter mới biết `JdbcTemplate` và SQL. Nếu đổi sang MongoDB, adapter mới có thể implement cùng port; use case không phải import loại repository mới.

Không đặt interface port trong package JDBC chỉ vì implementation đầu tiên dùng JDBC. Tên và vị trí port diễn đạt nhu cầu của application, không diễn đạt công nghệ lưu trữ.

## 4. Dùng ArchUnit để kiểm tra Dependency Rule

ArchUnit đọc bytecode đã biên dịch và kiểm tra package/class dependency. Với JUnit 5, thêm dependency test:

```gradle
testImplementation("com.tngtech.archunit:archunit-junit5:1.4.1")
```

Ví dụ test kiến trúc:

```java
package com.acme.learning.architecture;

import com.acme.learning.application.port.in.RegisterCourse;
import com.acme.learning.application.port.out.EnrollmentRepository;
import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.domain.JavaClass;
import com.tngtech.archunit.core.domain.JavaModifier;
import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.classes;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;
import static org.junit.jupiter.api.Assertions.assertTrue;

@AnalyzeClasses(
    packages = "com.acme.learning",
    importOptions = ImportOption.DoNotIncludeTests.class
)
class CleanArchitectureRulesTest {

    @ArchTest
    static final ArchRule domain_does_not_depend_on_outer_layers =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat().resideInAnyPackage(
                "..application..",
                "..adapter..",
                "..bootstrap..",
                "org.springframework..",
                "jakarta.persistence..",
                "org.hibernate.."
            );

    @ArchTest
    static final ArchRule application_does_not_depend_on_adapters_or_frameworks =
        noClasses()
            .that().resideInAPackage("..application..")
            .should().dependOnClassesThat().resideInAnyPackage(
                "..adapter..",
                "..bootstrap..",
                "org.springframework..",
                "jakarta.persistence..",
                "org.hibernate.."
            );

    @ArchTest
    static final ArchRule adapters_do_not_depend_on_composition_root =
        noClasses()
            .that().resideInAPackage("..adapter..")
            .should().dependOnClassesThat()
            .resideInAPackage("..bootstrap..");

    @ArchTest
    static final ArchRule inbound_adapters_do_not_call_outbound_adapters =
        noClasses()
            .that().resideInAPackage("..adapter.in..")
            .should().dependOnClassesThat()
            .resideInAPackage("..adapter.out..");

    @ArchTest
    static final ArchRule enrollment_repository_port_is_in_application =
        classes()
            .that().areAssignableTo(EnrollmentRepository.class)
            .and().areInterfaces()
            .should().resideInAPackage("..application.port.out..");

    @ArchTest
    static final ArchRule enrollment_repository_implementations_are_adapters =
        classes()
            .that().implement(EnrollmentRepository.class)
            .should().resideInAPackage("..adapter.out.persistence..");

    @ArchTest
    static final ArchRule rest_controllers_are_in_inbound_adapter =
        classes()
            .that().areAnnotatedWith(RestController.class)
            .should().resideInAPackage("..adapter.in.web..");

    @ArchTest
    static void adapter_internal_types_are_not_public(JavaClasses imported) {
        List<String> leakedTypes = imported.stream()
            .filter(type -> type.getPackageName()
                .startsWith("com.acme.learning.adapter."))
            .filter(type -> type.getPackageName().contains(".internal"))
            .filter(type -> type.getModifiers().contains(JavaModifier.PUBLIC))
            .map(JavaClass::getName)
            .toList();

        assertTrue(
            leakedTypes.isEmpty(),
            () -> "Internal adapter types must not be public: " + leakedTypes
        );
    }
}
```

`DoNotIncludeTests` tránh để fake/test fixture bị tính như production implementation khi kiểm tra vị trí port. Rule vị trí interface kiểm tra `EnrollmentRepository` nằm trong application; rule implementation kiểm tra các class implement port nằm trong persistence adapter.

Nếu project dùng package khác, hãy đổi các pattern cho khớp package thật. Một rule sai pattern có thể pass mà không kiểm tra được class nào; vì vậy hãy kiểm tra báo cáo ArchUnit để chắc rằng rule thực sự được áp dụng.

## 5. Kiểm tra vị trí input port và adapter vào

Input port là contract mà inbound adapter gọi. Ví dụ:

```java
// application/port/in/RegisterCourse.java
package com.acme.learning.application.port.in;

public interface RegisterCourse {
    RegisterResult execute(RegisterCourseCommand command);
}
```

Hai contract được đặt cùng package input port, mỗi type ở một file riêng:

```java
package com.acme.learning.application.port.in;

public record RegisterCourseCommand(String courseId) {}
```

```java
package com.acme.learning.application.port.in;

public record RegisterResult(String courseId) {}
```

Use case implement input port:

```java
// application/usecase/RegisterCourseService.java
package com.acme.learning.application.usecase;

import com.acme.learning.application.port.in.RegisterCourse;
import com.acme.learning.application.port.in.RegisterCourseCommand;
import com.acme.learning.application.port.in.RegisterResult;

public final class RegisterCourseService implements RegisterCourse {
    @Override
    public RegisterResult execute(RegisterCourseCommand command) {
        // Ví dụ rút gọn: implementation thật điều phối domain và output ports.
        return new RegisterResult(command.courseId());
    }
}
```

Controller chỉ gọi input port:

```java
// adapter/in/web/CourseController.java
package com.acme.learning.adapter.in.web;

import com.acme.learning.application.port.in.RegisterCourse;
import com.acme.learning.application.port.in.RegisterCourseCommand;
import com.acme.learning.application.port.in.RegisterResult;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/courses")
public final class CourseController {
    private final RegisterCourse registerCourse;

    public CourseController(RegisterCourse registerCourse) {
        this.registerCourse = registerCourse;
    }

    @PostMapping
    public RegisterCourseResponse register(
            @RequestBody RegisterCourseRequest request) {
        RegisterResult result = registerCourse.execute(
            new RegisterCourseCommand(request.courseId())
        );
        return new RegisterCourseResponse(result.courseId(), "ACCEPTED");
    }
}
```

Request và response là DTO riêng của inbound adapter, mỗi record nằm trong file riêng:

```java
package com.acme.learning.adapter.in.web;

public record RegisterCourseRequest(String courseId) {}
```

```java
package com.acme.learning.adapter.in.web;

public record RegisterCourseResponse(String courseId, String status) {}
```

Có thể bổ sung rule cho input port:

```java
@ArchTest
static final ArchRule register_course_input_port_is_in_application =
    classes()
        .that().areAssignableTo(RegisterCourse.class)
        .and().areInterfaces()
        .should().resideInAPackage("..application.port.in..");

@ArchTest
static final ArchRule register_course_use_case_is_in_application =
    classes()
        .that().implement(RegisterCourse.class)
        .should().resideInAPackage("..application.usecase..");
```

Đặt các field này trong class test kiến trúc ở phần trước. Phần thân use case ở ví dụ được rút gọn để làm rõ vị trí class và dependency; implementation thực tế sẽ điều phối domain cùng các output ports cần thiết.

## 6. Kiểm soát API nào được phép công khai

Cần phân biệt ba khái niệm:

- **Java public:** class/method có thể được truy cập từ package khác trong phạm vi module/classpath.
- **Java module export:** package được JPMS cho phép module khác truy cập.
- **HTTP API:** endpoint và request/response contract mà client bên ngoài sử dụng.

Một class có modifier `public` không tự động trở thành endpoint HTTP. Ngược lại, controller có thể là class public để framework khởi tạo nhưng API bên ngoài thực tế được xác định bởi route, method, authentication và DTO.

Với dự án dùng JPMS, `module-info.java` là allowlist rõ ràng cho Java module API:

```java
module com.acme.learning.core {
    exports com.acme.learning.application.port.in;

    // Trong cấu trúc nhiều module, chỉ persistence adapter được dùng port này.
    exports com.acme.learning.application.port.out
        to com.acme.learning.persistence;
    // Adapter cần kiểu domain xuất hiện trong chữ ký của output port.
    exports com.acme.learning.domain.model
        to com.acme.learning.persistence;
}
```

Trong ví dụ nhiều module, input port là API cho inbound module; output port và kiểu domain trong chữ ký được export có giới hạn cho persistence module. Nếu mọi package nằm trong cùng một JPMS module, không cần export output port chỉ để adapter trong cùng module sử dụng. Không export package `adapter..` hoặc `bootstrap..`. Nếu cần truy cập phản chiếu cho framework, `opens` là quyền reflection riêng; không dùng `opens` thay cho quyết định export API.

Với HTTP, giữ request/response DTO ở inbound adapter. Không trả trực tiếp ORM entity, persistence row hoặc SDK response ra ngoài. Controller chuyển DTO thành command/input port và chuyển kết quả use case thành response DTO.

Có thể kiểm tra web adapter không phụ thuộc persistence implementation:

```java
@ArchTest
static final ArchRule web_adapter_does_not_depend_on_persistence =
    noClasses()
        .that().resideInAPackage("..adapter.in.web..")
        .should().dependOnClassesThat().resideInAnyPackage(
            "..adapter.out.persistence..",
            "..adapter.out.payment.."
        );

@ArchTest
static final ArchRule web_dtos_do_not_depend_on_orm_types =
    noClasses()
        .that().resideInAPackage("..adapter.in.web.dto..")
        .should().dependOnClassesThat().resideInAnyPackage(
            "jakarta.persistence..",
            "org.hibernate..",
            "..adapter.out.persistence.entity.."
        );
```

Các rule này giữ API HTTP tách khỏi schema database và SDK. Nếu dự án không dùng JPMS, hãy duy trì danh sách package API được phép công khai trong architecture test và để implementation/helper ở package nội bộ với visibility tối thiểu cần thiết.

## 7. Kiểm tra quy tắc có thật sự bắt được vi phạm

Một architecture test pass chưa chắc chứng minh rule đúng. Hãy kiểm tra rule bằng một vi phạm có kiểm soát trong test fixture hoặc package thử nghiệm riêng:

| Vi phạm giả lập | Rule phải thất bại |
| --- | --- |
| Domain import `JdbcTemplate` | `domain_does_not_depend_on_outer_layers` |
| Use case import `RestController` | `application_does_not_depend_on_adapters_or_frameworks` |
| `EnrollmentRepository` chuyển sang package persistence | `enrollment_repository_port_is_in_application` |
| JDBC implementation đặt trong application | `enrollment_repository_implementations_are_adapters` |
| Controller gọi thẳng JDBC repository | `inbound_adapters_do_not_call_outbound_adapters` |
| Public helper nằm trong `adapter...internal` | `adapter_internal_types_are_not_public` |
| DTO web import JPA entity | `web_dtos_do_not_depend_on_orm_types` |

Không cần giữ code vi phạm trong production để kiểm tra. Có thể tạo fixture kiến trúc trong test source set và dùng ArchUnit `ClassFileImporter` để import fixture riêng. Hoặc tạm thêm dependency sai trong branch thử nghiệm, xác nhận test đỏ rồi loại bỏ thay đổi đó.

## 8. Chạy architecture test trong CI

Architecture test nên chạy cùng unit test ở mỗi pull request. Khi rule thất bại:

1. Đọc class vi phạm và dependency path mà ArchUnit báo.
2. Xác định dependency ngược xuất hiện do package sai, import framework hay một abstraction đặt sai tầng.
3. Chuyển interface về application nếu đó là nhu cầu của use case.
4. Chuyển implementation sang adapter và nối bằng Composition Root.
5. Nếu cần thay đổi rule, cập nhật vì kiến trúc đã thay đổi có chủ đích; không nới rule chỉ để làm build xanh.

Không tạo rule cho mọi chi tiết đặt tên hoặc từng helper. Bảo vệ các ranh giới có ý nghĩa: domain độc lập, application độc lập framework, port đúng chủ sở hữu, implementation ở adapter, API được giới hạn.

## 9. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Chỉ test business behavior | Dependency ngược vẫn lọt qua | Thêm ArchUnit rules |
| Đặt port cạnh JDBC/HTTP implementation | Application phụ thuộc công nghệ | Đưa port về application |
| Rule package quá rộng hoặc sai pattern | Rule pass nhưng không bắt class | Kiểm tra package và báo cáo violation |
| Quét cả test fixture | Fake bị coi là production adapter | Dùng `DoNotIncludeTests` |
| Cho controller gọi outbound adapter | Inbound/outbound bị ghép trực tiếp | Controller chỉ gọi input port |
| Export toàn bộ package | Implementation thành API ngoài ý muốn | JPMS exports allowlist |
| Trả ORM entity qua HTTP | Database schema rò vào public contract | Dùng response DTO |
| Dùng architecture test thay integration test | Không kiểm tra transaction/SQL thật | Bổ sung adapter integration test |

## 10. Checklist áp dụng

- [ ] Domain không import application, adapter, bootstrap hoặc framework.
- [ ] Application không import adapter, bootstrap hoặc framework.
- [ ] Input/output ports nằm trong application.
- [ ] Adapter implementation nằm ở vòng ngoài và implement đúng port.
- [ ] Inbound adapter không gọi trực tiếp outbound implementation.
- [ ] Composition Root là nơi nối port với implementation.
- [ ] JPMS chỉ export package API đã duyệt; không export adapter/bootstrap.
- [ ] HTTP API dùng DTO riêng, không trả ORM entity hoặc SDK model.
- [ ] Architecture tests chạy trong CI và có ví dụ vi phạm để xác minh rule.

**Kết luận:** Architecture test bảo vệ những quyết định mà unit test nghiệp vụ không thể bảo đảm: port ở đúng nơi, implementation ở đúng vòng, dependency đi đúng hướng và chỉ contract cần thiết được công khai. Kết hợp ArchUnit với package/module boundary và DTO của inbound adapter giúp Clean Architecture tiếp tục đúng khi codebase lớn lên và nhiều nhóm cùng phát triển.
