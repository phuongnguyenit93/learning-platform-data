# Package mang tên Clean Architecture nhưng đồ thị phụ thuộc vẫn hướng ra ngoài

Đặt class vào package có tên `domain` hoặc `application` không làm cho nó tự động tuân thủ Clean Architecture. Nếu `application` import repository implementation trong `infrastructure`, Domain dùng annotation ORM, hoặc Use Case nhận kiểu HTTP, đồ thị phụ thuộc mã nguồn vẫn hướng ra ngoài dù cấu trúc thư mục trông có vẻ đúng.

Điều cần kiểm tra là **ai phụ thuộc vào ai**. Theo Dependency Rule, mã nguồn của vòng ngoài có thể phụ thuộc vào abstraction và model ở vòng trong; Domain không phụ thuộc Application, Application không phụ thuộc adapter hoặc framework. Luồng điều khiển lúc chạy có thể đi từ Use Case tới adapter bên ngoài thông qua interface, nhưng dependency trong mã nguồn vẫn hướng vào trong.

Bài thuộc chương **Nhận diện vi phạm** của module SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE, hướng tới tách chính sách nghiệp vụ khỏi giao diện, database và framework theo Dependency Rule. Trọng tâm là **“Package mang tên Clean Architecture nhưng đồ thị phụ thuộc vẫn hướng ra ngoài”**.

## 1. Tên package không chứng minh được hướng phụ thuộc

Giả sử dự án có cấu trúc:

~~~text
com.acme.learning
├── domain
│   └── course
├── application
│   └── usecase
├── adapters
│   ├── in
│   └── out
├── infrastructure
│   ├── persistence
│   └── payment
└── bootstrap
~~~

Cây package chỉ cho biết vị trí đặt class. Nó không cho biết class nào import class nào. Một Use Case đặt trong `application.usecase` vẫn có thể phụ thuộc trực tiếp vào `JpaCourseRepository`.

Quy ước trong sơ đồ dưới đây: `A --> B` nghĩa là mã nguồn trong A phụ thuộc vào type của B.

~~~mermaid
flowchart TD
    subgraph BAD["Đồ thị sai dù tên package trông đúng"]
        UC1["application.usecase"] --> INF1["infrastructure.persistence"]
        DOM1["domain.course"] --> ORM1["Hibernate / JPA"]
    end
    subgraph GOOD["Hướng phụ thuộc mong muốn"]
        AD["adapters"] --> AP["application"]
        AP --> DO["domain"]
        BOOT["bootstrap / composition root"] --> AD
        BOOT --> AP
    end
~~~

Trong đồ thị đúng, adapter và Composition Root là chi tiết vòng ngoài. Application sở hữu port mà nó cần; adapter hiện thực port đó. Domain giữ quy tắc cốt lõi và không biết Application, framework hay adapter.

## 2. Phân biệt dependency graph và runtime control flow

Hai loại mũi tên này thường bị nhầm:

- **Dependency graph** mô tả quan hệ mã nguồn/compile-time: import, field, parameter, return type, inheritance, annotation hoặc lời gọi type.
- **Runtime control flow** mô tả thứ tự các thành phần thực thi khi một request chạy.

Ví dụ, Use Case gọi `CourseRepository.save()` qua interface do Application sở hữu. Runtime call đi tới implementation trong persistence adapter, nhưng mã nguồn Application chỉ phụ thuộc interface bên trong. Adapter phụ thuộc interface để implement nó.

~~~mermaid
sequenceDiagram
    participant HTTP as HTTP Adapter
    participant UC as CreateCourseUseCase
    participant Port as CourseWriter port
    participant DB as JpaCourseWriter adapter
    HTTP->>UC: execute(command)
    UC->>Port: save(course)
    Note over Port,DB: Runtime dispatch tới implementation
    Port-->>DB: implementation được bind
    DB-->>UC: kết quả lưu
    UC-->>HTTP: application result
~~~

Một lời gọi chạy ra ngoài không có nghĩa dependency source code phải hướng ra ngoài. Đây chính là vai trò của polymorphism và Dependency Inversion.

## 3. Ví dụ vi phạm: Application phụ thuộc persistence implementation

Đoạn code sau đặt đúng package theo tên nhưng sai hướng phụ thuộc:

~~~java
// application/usecase/PublishCourseInteractor.java
package com.acme.learning.application.usecase;

import com.acme.learning.infrastructure.persistence.JpaCourseRepository;

public final class PublishCourseInteractor {
    private final JpaCourseRepository courses;

    public PublishCourseInteractor(JpaCourseRepository courses) {
        this.courses = courses;
    }

    public void execute(String courseId) {
        var course = courses.findEntityById(courseId);
        course.publish();
        courses.saveEntity(course);
    }
}
~~~

Hậu quả:

- Application biết implementation cụ thể và có thể biết cả entity ORM.
- Test Use Case cần tạo hoặc mock class persistence cụ thể.
- Đổi JPA sang JDBC hoặc document database có thể kéo theo sửa Application.
- Quy tắc nghiệp vụ có nguy cơ bị trộn với mapping, transaction và lifecycle của ORM.

Đổi tên `JpaCourseRepository` thành `CourseRepository` mà vẫn đặt implementation ở vòng trong không sửa được dependency. Cần chuyển **abstraction mà Use Case cần** về phía trong và để infrastructure implement abstraction đó.

## 4. Sửa bằng port do Application sở hữu

Application định nghĩa output port theo capability của Use Case:

~~~java
// application/port/out/CourseWriter.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.course.Course;

public interface CourseWriter {
    void save(Course course);
}
~~~

~~~java
// application/model/PublishCourseResult.java
package com.acme.learning.application.model;

public sealed interface PublishCourseResult
        permits PublishCourseResult.Published, PublishCourseResult.NotFound {
    record Published(String courseId) implements PublishCourseResult {}
    record NotFound() implements PublishCourseResult {}
}
~~~

Use Case chỉ biết port:

~~~java
// application/usecase/PublishCourseInteractor.java
package com.acme.learning.application.usecase;

import com.acme.learning.application.model.PublishCourseResult;
import com.acme.learning.application.port.out.CourseReader;
import com.acme.learning.application.port.out.CourseWriter;
import com.acme.learning.domain.course.Course;

public final class PublishCourseInteractor {
    private final CourseReader reader;
    private final CourseWriter writer;

    public PublishCourseInteractor(CourseReader reader, CourseWriter writer) {
        this.reader = reader;
        this.writer = writer;
    }

    public PublishCourseResult execute(String courseId) {
        Course course = reader.findById(courseId).orElse(null);
        if (course == null) return new PublishCourseResult.NotFound();

        course.publish();
        writer.save(course);
        return new PublishCourseResult.Published(course.id());
    }
}
~~~

Output port đọc dữ liệu cũng thuộc Application:

~~~java
// application/port/out/CourseReader.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.course.Course;
import java.util.Optional;

public interface CourseReader {
    Optional<Course> findById(String courseId);
}
~~~

Adapter persistence phụ thuộc các port này:

~~~java
// infrastructure/persistence/JpaCoursePersistenceAdapter.java
package com.acme.learning.infrastructure.persistence;

import com.acme.learning.application.port.out.CourseReader;
import com.acme.learning.application.port.out.CourseWriter;
import com.acme.learning.domain.course.Course;
import java.util.Optional;

public final class JpaCoursePersistenceAdapter
        implements CourseReader, CourseWriter {
    private final SpringDataCourseRepository repository;
    private final CourseMapper mapper;

    public JpaCoursePersistenceAdapter(
            SpringDataCourseRepository repository,
            CourseMapper mapper) {
        this.repository = repository;
        this.mapper = mapper;
    }

    @Override
    public Optional<Course> findById(String id) {
        return repository.findById(id).map(mapper::toDomain);
    }

    @Override
    public void save(Course course) {
        repository.save(mapper.toEntity(course));
    }
}
~~~

Các type `SpringDataCourseRepository`, `CourseMapper` và entity JPA chỉ xuất hiện ở infrastructure. Mapper chuyển giữa persistence model và Domain model. Nếu đổi ORM, chỉ adapter và cấu hình liên quan cần thay đổi, miễn là port vẫn đáp ứng đúng contract.

## 5. Composition Root nối implementation mà không đảo Dependency Rule

Composition Root là nơi biết cả abstraction bên trong và implementation bên ngoài để tạo object graph:

~~~java
package com.acme.learning.bootstrap;

import com.acme.learning.application.port.out.CourseReader;
import com.acme.learning.application.port.out.CourseWriter;
import com.acme.learning.application.usecase.PublishCourseInteractor;
import com.acme.learning.infrastructure.persistence.CourseMapper;
import com.acme.learning.infrastructure.persistence.JpaCoursePersistenceAdapter;
import com.acme.learning.infrastructure.persistence.SpringDataCourseRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CourseConfiguration {
    @Bean
    PublishCourseInteractor publishCourseInteractor(
            CourseReader reader,
            CourseWriter writer) {
        return new PublishCourseInteractor(reader, writer);
    }

    @Bean
    JpaCoursePersistenceAdapter coursePersistenceAdapter(
            SpringDataCourseRepository repository,
            CourseMapper mapper) {
        return new JpaCoursePersistenceAdapter(repository, mapper);
    }
}
~~~

Ví dụ cấu hình rút gọn; trong ứng dụng thực, Spring có thể inject cùng một adapter bean vào cả hai port. Điểm kiến trúc là Application không tự gọi `ApplicationContext.getBean()`, không tự đọc config để chọn ORM và không tự khởi tạo adapter.

Composition Root có thể phụ thuộc vào cả hai phía vì nó là chi tiết vòng ngoài. Không đưa dependency ngược từ Domain/Application vào package bootstrap.

## 6. Phát hiện vi phạm bằng ArchUnit

Review thủ công dễ bỏ sót một import hoặc một field trong package sâu. ArchUnit đọc bytecode và kiểm tra dependency giữa class/package trong test suite.

Thêm dependency test phù hợp với build:

~~~gradle
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:<compatible-version>")
}
~~~

Tạo rule cấm Domain và Application phụ thuộc vào adapter, infrastructure và framework:

~~~java
// src/test/java/com/acme/learning/architecture/DependencyDirectionTest.java
package com.acme.learning.architecture;

import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.acme.learning")
class DependencyDirectionTest {

    @ArchTest
    static final ArchRule coreMustNotDependOnOuterLayers =
            noClasses()
                .that().resideInAnyPackage(
                        "..domain..",
                        "..application..")
                .should().dependOnClassesThat()
                .resideInAnyPackage(
                        "..adapters..",
                        "..infrastructure..",
                        "..bootstrap..",
                        "org.springframework..",
                        "jakarta.persistence..",
                        "org.hibernate..");
}
~~~

Rule này bắt dependency từ class lõi tới package vòng ngoài. Nó có thể phát hiện vi phạm qua field, constructor parameter, method signature, annotation, inheritance hoặc method call vì các quan hệ đó tạo dependency trong bytecode.

Danh sách package phải khớp với kiến trúc thực tế. Nếu dự án dùng package khác như `adapter.out.persistence` hoặc `config`, hãy đưa đúng pattern vào rule. Đừng mở rộng allowlist để che một dependency sai.

Chạy các rule trong build bằng Gradle:

~~~bash
./gradlew test --tests "*DependencyDirectionTest" --tests "*LayerRulesTest"
~~~

## 7. Kiểm tra layer rule thay vì chỉ cấm package framework

Một rule tổng thể mô tả rõ layer nào được phép truy cập layer nào:

~~~java
// src/test/java/com/acme/learning/architecture/LayerRulesTest.java
package com.acme.learning.architecture;

import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.library.Architectures.layeredArchitecture;

@AnalyzeClasses(packages = "com.acme.learning")
class LayerRulesTest {

    @ArchTest
    static final ArchRule dependenciesPointInward =
            layeredArchitecture()
                .consideringAllDependencies()
                .layer("Domain").definedBy("..domain..")
                .layer("Application").definedBy("..application..")
                .layer("Adapters").definedBy(
                        "..adapters..", "..infrastructure..")
                .whereLayer("Domain").mayNotAccessAnyLayer()
                .whereLayer("Application").mayOnlyAccessLayers("Domain")
                .whereLayer("Adapters").mayOnlyAccessLayers(
                        "Application", "Domain");
}
~~~

Rule này cho phép Adapter phụ thuộc Application và Domain; Application chỉ phụ thuộc Domain; Domain không truy cập các layer đã khai báo. Composition Root nằm ngoài ba layer và được phép khởi tạo graph. Nếu muốn kiểm tra chặt hơn, khai báo layer Bootstrap riêng và quy định không layer nào được phụ thuộc vào Bootstrap.

Cần phân biệt rule này với rule cấm framework: layer rule kiểm tra hướng giữa các layer nội bộ; rule package cấm framework kiểm tra lõi có kéo công nghệ ngoài vào hay không. Hai loại bổ sung cho nhau.

## 8. Phát hiện chu trình phụ thuộc giữa package

Đồ thị có thể hướng vào trong ở một số chỗ nhưng vẫn chứa chu trình giữa các package. Ví dụ Application import adapter để lấy implementation, trong khi adapter implement input port của Application. Chu trình làm khó tách module và kiểm thử độc lập.

ArchUnit có thể kiểm tra package slice không tạo cycle:

~~~java
// src/test/java/com/acme/learning/architecture/PackageCycleTest.java
package com.acme.learning.architecture;

import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

@AnalyzeClasses(packages = "com.acme.learning")
class PackageCycleTest {

    @ArchTest
    static final ArchRule packageSlicesShouldBeAcyclic =
            slices()
                .matching("com.acme.learning.(*)..")
                .should().beFreeOfCycles();
}
~~~

Pattern cần điều chỉnh theo package root và cách chia module. Nếu mọi package con đều được đưa vào một slice quá nhỏ, kết quả có thể nhiều nhiễu; nếu pattern quá rộng, chu trình ở package sâu có thể bị che. Hãy đọc diagnostic để xác định đường đi tạo cycle và chọn ranh giới slice có ý nghĩa.

Để kiểm tra chính rule có bắt được vi phạm, có thể import một fixture lỗi có chủ đích trong self-test:

~~~java
// test fixture: package com.acme.learning.application.fixture
package com.acme.learning.application.fixture;

import com.acme.learning.infrastructure.persistence.JpaCourseRepository;

public final class LeakingUseCaseFixture {
    private final JpaCourseRepository repository;

    public LeakingUseCaseFixture(JpaCourseRepository repository) {
        this.repository = repository;
    }
}
~~~

~~~java
package com.acme.learning.architecture;

import com.acme.learning.application.fixture.LeakingUseCaseFixture;
import com.acme.learning.infrastructure.persistence.JpaCourseRepository;
import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class DependencyRuleSelfTest {
    @Test
    void ruleRejectsApplicationFixtureThatImportsInfrastructure() {
        JavaClasses classes = new ClassFileImporter().importClasses(
                LeakingUseCaseFixture.class, JpaCourseRepository.class);

        assertThrows(AssertionError.class,
                () -> DependencyDirectionTest.coreMustNotDependOnOuterLayers
                        .check(classes));
    }
}
~~~

Fixture vi phạm chỉ được import tường minh trong self-test, không đặt trong source set production. Test này bảo đảm rule không bị cấu hình rỗng hoặc quét nhầm package.

## 9. Bảo vệ hướng phụ thuộc ở cấp module build

Package rule kiểm tra bytecode sau khi compile. Với Gradle multi-module, có thể ngăn dependency sai ngay từ cấu hình build:

~~~text
:domain
:application
:adapters:persistence
:adapters:web
:bootstrap
~~~

Hướng dependency được phép:

~~~text
:application          -> :domain
:adapters:persistence -> :application, :domain
:adapters:web         -> :application
:bootstrap            -> :application, :domain,
                         :adapters:persistence, :adapters:web
~~~

Ví dụ trong build file của Application:

~~~gradle
// application/build.gradle
dependencies {
    implementation(project(":domain"))
    // Không phụ thuộc :adapters:persistence, Spring Data hoặc web.
}
~~~

Và persistence adapter:

~~~gradle
// adapters/persistence/build.gradle
dependencies {
    implementation(project(":application"))
    implementation(project(":domain"))
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
}
~~~

Nếu Application khai báo dependency tới module persistence, build đã thể hiện vi phạm ngay cả khi code chưa import class cụ thể. Ngược lại, Gradle module graph không phát hiện mọi vi phạm trong một module đơn có package lẫn lộn; khi đó cần ArchUnit hoặc tách module rõ hơn.

## 10. Dùng jdeps để quan sát đồ thị bytecode

`jdeps` là công cụ JDK giúp xem class/package phụ thuộc vào package nào. Có thể dùng để điều tra một module hoặc kiểm tra đầu ra build:

~~~bash
jdeps --recursive --verbose:class build/classes/java/main
~~~

Tập trung tìm đường phụ thuộc từ package Domain/Application tới Spring, Hibernate, JDBC driver hoặc package infrastructure. `jdeps` hữu ích khi cần khám phá đồ thị hiện tại hoặc xác nhận một refactor lớn.

Công cụ này không thay thế architecture tests: output có thể lớn, không biểu đạt đầy đủ ý nghĩa layer và không tự biết package nào là core. ArchUnit phù hợp để mã hóa policy thành assertion có thể chạy lại trong CI.

## 11. Quy trình điều tra một đồ thị phụ thuộc sai

Khi architecture test thất bại:

1. Đọc class nguồn và class đích trong diagnostic; xác định dependency nào làm rule fail.
2. Kiểm tra dependency đó đến từ import, field, constructor, return type, annotation hay inheritance.
3. Hỏi Use Case thực sự cần capability nào, thay vì giữ nguyên API của implementation.
4. Định nghĩa port ở layer phía trong sở hữu nhu cầu.
5. Chuyển implementation và mapping sang adapter.
6. Cập nhật Composition Root để bind adapter với port.
7. Chạy lại unit test và architecture test; xác minh runtime wiring vẫn hoạt động.
8. Nếu vi phạm nằm trong dependency giữa module, sửa build graph và chạy lại build.

Ví dụ, nếu Application chỉ cần lưu Course, nó cần một CourseWriter có method save theo contract. Nó không cần biết EntityManager, JpaRepository, transaction annotation hay cách entity được map vào bảng.

## 12. Những trường hợp dễ hiểu nhầm

| Quan sát | Kết luận đúng |
| --- | --- |
| Package tên `domain` | Chưa đủ; phải xem dependency của class |
| Runtime Use Case gọi adapter | Có thể hợp lệ nếu qua port do phía trong sở hữu |
| Adapter import Application port | Hợp lệ; adapter hiện thực contract phía trong |
| Domain import JPA annotation | Dependency hướng ra ngoài dù entity vẫn nằm trong package domain |
| Composition Root import tất cả adapter | Hợp lệ nếu chỉ là nơi lắp ráp |
| Một interface nằm trong infrastructure | Chưa chắc là port phía trong; kiểm tra quyền sở hữu và chiều dependency |
| Architecture test xanh | Chỉ có ý nghĩa nếu scan đúng package và rule đủ chặt |
| Không có chu trình package | Không chứng minh toàn bộ Dependency Rule; vẫn cần kiểm tra layer và framework |

Đặc biệt, không đồng nhất “control flow chạy ra ngoài” với “source dependency hướng ra ngoài”. Port/adapter cho phép runtime gọi implementation vòng ngoài trong khi source dependency vẫn hướng vào trong.

## 13. Anti-pattern cần tránh

| Anti-pattern | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ đặt tên package theo layer | Tạo cảm giác sạch giả | Kiểm tra dependency graph |
| Application inject class infrastructure | Core bị khóa vào implementation | Port phía trong + adapter |
| Domain dùng annotation ORM | Domain phụ thuộc persistence | Mapping ở persistence adapter |
| Application đọc ApplicationContext | Core tự tìm framework bean | Composition Root wiring |
| Cho phép mọi layer truy cập mọi layer | Rule không còn bảo vệ boundary | Layer rules rõ ràng |
| Chỉ kiểm tra chu trình | Dependency sai nhưng không tạo cycle vẫn lọt | Kiểm tra chiều layer riêng |
| Chỉ kiểm tra package, bỏ qua module build | Module dependency sai vẫn compile | Gradle/Maven dependency constraints |
| Bỏ qua diagnostic của ArchUnit | Sửa nhầm package hoặc nới rule | Theo từng edge trong report |

## 14. Checklist review

- [ ] Package name không được dùng làm bằng chứng duy nhất về Clean Architecture.
- [ ] Đã xác định rõ source dependency graph và runtime control flow.
- [ ] Domain không phụ thuộc Application, Adapter, ORM hoặc framework.
- [ ] Application không phụ thuộc package adapter/infrastructure/bootstrap.
- [ ] Output port được sở hữu bởi Application và mô tả capability cần thiết.
- [ ] Adapter phụ thuộc port và chuyển đổi model ở boundary.
- [ ] Composition Root là nơi duy nhất biết implementation cụ thể để wiring.
- [ ] ArchUnit cấm dependency từ core ra outer layer.
- [ ] Layer rule kiểm tra hướng truy cập giữa Domain, Application và Adapter.
- [ ] Package slices không tạo chu trình ngoài dự kiến.
- [ ] Build module graph không cho Application phụ thuộc adapter.
- [ ] Architecture tests chạy trong CI và scan đúng package.

## 15. Tổng kết

Một dự án chỉ thực sự tuân thủ Clean Architecture khi **đồ thị phụ thuộc mã nguồn hướng vào trong**, bất kể tên package hoặc thứ tự runtime call.

- Tên package chỉ là nhãn; import, field, signature, annotation và module dependency mới thể hiện quan hệ thực.
- Application định nghĩa port; adapter ở vòng ngoài hiện thực port.
- Composition Root có thể biết các implementation để lắp ráp object graph.
- ArchUnit kiểm tra package/layer/cycle; Gradle kiểm soát dependency giữa module; jdeps hỗ trợ điều tra bytecode.
- Runtime control flow đi ra adapter qua interface không làm đảo Dependency Rule.

Câu hỏi review cuối cùng: **“Nếu thay ORM hoặc web framework, có phải sửa code trong Domain/Application chỉ vì một class lõi đang import implementation hoặc type của công nghệ đó không?”** Nếu có, package có thể mang tên Clean Architecture nhưng đồ thị phụ thuộc chưa tuân thủ quy tắc.
