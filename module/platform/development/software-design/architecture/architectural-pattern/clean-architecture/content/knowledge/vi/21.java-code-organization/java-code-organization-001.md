# Tổ chức package theo tính năng nghiệp vụ kết hợp ranh giới trách nhiệm

## 1. Vấn đề: package nên phản ánh điều gì?

Một nền tảng học tập có các chức năng đăng ký khóa học, quản lý khóa học, thanh toán và phát hành chứng chỉ. Khi codebase còn nhỏ, ta có thể đặt mọi class vào vài package tổng quát:

- `controller` chứa tất cả REST controller.
- `service` chứa tất cả service.
- `repository` chứa mọi repository.
- `entity` chứa tất cả entity.
- `config` chứa cấu hình framework.

Cách tổ chức theo **layer kỹ thuật** này ban đầu dễ hiểu. Nhưng khi số tính năng tăng, một thay đổi nghiệp vụ thường buộc developer đi qua nhiều package ở xa nhau; các class cùng phục vụ một use case bị phân tán, package chung phình to, và dependency giữa các tính năng khó nhìn thấy.

Ở thái cực còn lại, nếu gom mọi class của một tính năng vào một package duy nhất, domain có thể bị trộn với controller, ORM và framework. Khi đó, cấu trúc theo feature có vẻ gọn nhưng không còn bảo vệ **Dependency Rule** của Clean Architecture.

Bài này sử dụng cách tổ chức kết hợp:

- **Tính năng nghiệp vụ (feature) là trục tổ chức cấp cao**: code của Enrollment ở gần nhau, code của Course ở gần nhau.
- **Ranh giới trách nhiệm là trục tổ chức bên trong feature**: domain, application, input/output ports và adapters có vị trí rõ.
- **Chiều phụ thuộc được kiểm soát độc lập với vị trí thư mục**: lớp trong không import chi tiết hạ tầng ở lớp ngoài.

Mục tiêu không phải tạo thật nhiều thư mục. Mục tiêu là để một người mới có thể trả lời nhanh: *use case này thuộc tính năng nào, chính sách nằm ở đâu, port nào được gọi, adapter nào hiện thực port và thay đổi có thể lan đến đâu?*

Bài thuộc chương **Tổ chức mã Java** trong module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. Module áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**; người học thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc, từ đó tái cấu trúc hệ thống dễ thay đổi hơn.

Sau bài này, người học có thể:

1. Giải thích sự khác nhau giữa tổ chức package theo layer kỹ thuật và theo feature nghiệp vụ.
2. Thiết kế package kết hợp feature-first với domain/application/adapter boundaries.
3. Xác định package nào sở hữu entity, use case, input port, output port và implementation.
4. Dùng Java visibility, package-private, interface và module boundary có chủ đích.
5. Tránh dependency ngược, package cycle, shared package quá rộng và coupling giữa feature.
6. Tổ chức Spring Boot wiring mà không kéo annotation/framework vào domain.
7. Thiết kế unit, integration và architecture tests để giữ cấu trúc khi codebase phát triển.
8. Chuyển dần từ package layer-based sang feature-oriented mà không phải viết lại toàn bộ ứng dụng.

> **Nguyên tắc chính:** Tổ chức code theo feature để giữ các thay đổi nghiệp vụ gần nhau; tổ chức trách nhiệm bên trong feature để giữ chính sách độc lập; dùng dependency rules để bảo vệ hướng phụ thuộc.

## 2. Hai trục tổ chức: feature và responsibility

### 2.1. Feature trả lời “code này phục vụ nghiệp vụ nào?”

Ví dụ trong nền tảng học tập:

- `enrollment`: ghi danh, hủy ghi danh, kiểm tra điều kiện tham gia.
- `course`: tạo khóa, công bố khóa, quản lý lịch và sức chứa.
- `billing`: thu tiền, hoàn tiền, đối soát.
- `certificate`: cấp và thu hồi chứng chỉ.
- `identity`: danh tính, xác thực và quyền truy cập.

Một feature nên gom những thay đổi thường đi cùng nhau. Nó không nhất thiết trùng với một màn hình, một REST endpoint hay một bảng database.

### 2.2. Responsibility trả lời “class này chịu trách nhiệm gì?”

Trong một feature có thể có các nhóm:

| Trách nhiệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Domain | Quy tắc và mô hình nghiệp vụ nào đúng? | `Enrollment`, `RegistrationPolicy` |
| Application | Use case điều phối điều gì? | `RegisterEnrollment` |
| Input port | Bên ngoài được yêu cầu use case nào? | `RegisterEnrollmentUseCase` |
| Output port | Use case cần khả năng hạ tầng nào? | `EnrollmentRepository`, `CourseCatalog` |
| Inbound adapter | Request/event/CLI được chuyển thành input contract ra sao? | REST controller, queue consumer |
| Outbound adapter | Port được hiện thực bằng công nghệ nào? | JPA repository adapter, HTTP client |
| Bootstrap/configuration | Concrete implementations được lắp ghép ở đâu? | Spring configuration, application main |

### 2.3. Kết hợp hai trục

Cấu trúc hybrid không phải “feature hoặc layer”. Nó là:

```mermaid
flowchart TB
    Root["learning-platform"]
    Root --> Enrollment["enrollment feature"]
    Root --> Course["course feature"]
    Root --> Billing["billing feature"]

    Enrollment --> EDomain["domain"]
    Enrollment --> EApp["application"]
    Enrollment --> EAdapters["adapters"]

    EApp --> EIn["port/in"]
    EApp --> EOut["port/out"]
    EApp --> EUse["usecase"]

    EAdapters --> EHttp["in/web"]
    EAdapters --> EDb["out/persistence"]
    EAdapters --> EConfig["configuration"]

    Course --> CDomain["domain"]
    Course --> CApp["application"]
    Course --> CAdapters["adapters"]
```

Đây là một ví dụ tổ chức package; tên và độ sâu có thể thay đổi. Điều quan trọng là **feature đứng trước, boundary được phân định bên trong**.

## 3. Vì sao package chỉ theo layer kỹ thuật thường khó mở rộng?

Giả sử cấu trúc ban đầu:

```text
src/main/java/com/acme/learning/
  controller/
    EnrollmentController.java
    CourseController.java
    BillingController.java
  service/
    EnrollmentService.java
    CourseService.java
    BillingService.java
  repository/
    EnrollmentRepository.java
    CourseRepository.java
    BillingRepository.java
  entity/
    EnrollmentEntity.java
    CourseEntity.java
    InvoiceEntity.java
  config/
    DatabaseConfig.java
```

Khi thêm tính năng “học viên đăng ký khóa học”, developer phải tìm controller ở `controller`, logic ở `service`, repository ở `repository` và persistence model ở `entity`. Khi codebase lớn, những package tổng quát trở thành danh mục dài.

Một thay đổi có thể đụng đến:

- `EnrollmentService`.
- `CourseRepository`.
- `EnrollmentEntity`.
- `EnrollmentController`.
- `DatabaseConfig`.

Tên package không cho biết các class đó thuộc cùng một feature hay có quan hệ với tính năng khác. Cũng khó xác định ai sở hữu một interface hoặc một DTO khi nhiều feature cùng dùng.

**Layer-based không tự động sai.** Với ứng dụng nhỏ, ít feature, một vài layer package có thể đủ. Vấn đề xuất hiện khi package tổng quát trở thành nơi tập hợp mọi class của toàn hệ thống, khiến cohesion theo nghiệp vụ thấp và dependency khó kiểm soát.

## 4. Vì sao chỉ gom theo feature cũng chưa đủ?

Một cấu trúc feature-only có thể trông như sau:

```text
enrollment/
  EnrollmentController.java
  EnrollmentService.java
  Enrollment.java
  EnrollmentJpaRepository.java
  EnrollmentEntity.java
  EnrollmentMapper.java
  EnrollmentConfig.java
```

Các class ở gần nhau, nhưng vị trí không tự bảo vệ Dependency Rule. Nếu `EnrollmentService` import `EnrollmentJpaRepository` và `EnrollmentEntity`, application vẫn phụ thuộc vào ORM.

Một package có thể có cohesion cao nhưng dependency direction sai. Vì vậy, feature-first cần đi cùng ranh giới trách nhiệm:

```text
enrollment/
  domain/
  application/
  adapter/
  configuration/
```

**Đặt class đúng package là bước đầu; giữ chiều import đúng mới là bảo vệ kiến trúc.**

## 5. Cấu trúc package đề xuất cho một modular monolith Java

Một cấu trúc tham khảo:

```text
src/main/java/com/acme/learning/
  enrollment/
    domain/
      Enrollment.java
      EnrollmentId.java
      EnrollmentStatus.java
      RegistrationPolicy.java
      RegistrationFacts.java
      RegistrationDecision.java

    application/
      port/
        in/
          RegisterEnrollmentUseCase.java
          RegisterEnrollmentCommand.java
          RegisterEnrollmentResult.java
        out/
          EnrollmentRepository.java
          EnrollmentSnapshot.java
          NewEnrollment.java
          CourseRegistrationView.java
          CourseRegistrationFacts.java
          Clock.java
          EnrollmentIdGenerator.java
      usecase/
        RegisterEnrollmentService.java
        CancelEnrollment.java

    adapter/
      in/
        web/
          EnrollmentController.java
          EnrollmentRequest.java
          EnrollmentResponse.java
      out/
        persistence/
          EnrollmentJpaEntity.java
          SpringDataEnrollmentRepository.java
          EnrollmentPersistenceAdapter.java
          EnrollmentMapper.java
      configuration/
        EnrollmentConfiguration.java

  course/
    domain/
    application/
    adapter/

  billing/
    domain/
    application/
    adapter/

  bootstrap/
    LearningPlatformApplication.java
    ApplicationConfiguration.java

  shared/
    kernel/
      TenantId.java
      DomainEvent.java
    infrastructure/
      TimeConfiguration.java
```

Cấu trúc này minh họa một **modular monolith**: nhiều feature cùng chạy trong một process/deployment nhưng có ranh giới mã nguồn riêng.

### 5.1. Khi nào nên có package con?

Tạo package con khi nó diễn đạt một nhóm trách nhiệm có ý nghĩa hoặc giúp kiểm soát visibility/import. Không tạo thư mục chỉ vì mỗi class phải có một folder riêng.

Ví dụ, feature nhỏ có thể dùng:

```text
enrollment/
  domain/
  application/
  adapter/
```

Khi feature lớn hơn, có thể tách:

```text
enrollment/
  application/
    port/in/
    port/out/
    usecase/
    policy/
  adapter/
    in/web/
    in/messaging/
    out/persistence/
    out/course-catalog/
  domain/
    model/
    service/
    event/
```

Đừng bắt đầu với 8 cấp package khi chỉ có 5 class. Cấu trúc phải hỗ trợ tìm kiếm và giới hạn phụ thuộc, không trở thành công việc bảo trì riêng.

## 6. Xác định ownership: feature nào sở hữu type nào?

Một câu hỏi quan trọng khi tổ chức package: **ai là chủ sở hữu khái niệm?**

### 6.1. Domain type thuộc feature sở hữu quy tắc

`Enrollment` có vòng đời và quy tắc ghi danh, nên thuộc `enrollment.domain`. `Course` có chính sách công bố, lịch và sức chứa, nên thuộc `course.domain`.

Enrollment có thể giữ `CourseId` làm reference. Điều đó không có nghĩa nó cần import toàn bộ `Course` aggregate hoặc sở hữu chính sách của Course.

### 6.2. Use case thuộc application của feature thực hiện mục tiêu

Use case “đăng ký khóa học” thay đổi trạng thái Enrollment, nên thuộc `enrollment.application.usecase`. Nó có thể cần dữ kiện từ Course qua một output port.

Use case không nhất thiết phải nằm trong feature của mọi entity mà nó đọc. Xác định ownership theo **mục tiêu nghiệp vụ và aggregate được điều phối**, sau đó tạo contract rõ cho các khả năng bên ngoài.

### 6.3. Output port thuộc phía cần capability

Nếu use case Enrollment cần đọc trạng thái đăng ký của Course, interface có thể thuộc `enrollment.application.port.out`:

```java
package com.acme.learning.enrollment.application.port.out;

import java.util.Optional;

public interface CourseRegistrationView {
    Optional<CourseRegistrationFacts> findForRegistration(
        String tenantId,
        String courseId
    );
}
```

Adapter có thể dùng repository/read model của feature Course hoặc một projection query. Application Enrollment không cần import `CourseJpaRepository`.

### 6.4. Không tạo một “shared interface” chỉ để tránh import

Nếu một interface diễn đạt nhu cầu của Enrollment, hãy để Enrollment sở hữu port đó. Đưa interface vào `shared` chỉ vì Course và Enrollment cùng nhắc đến Course sẽ làm ownership mơ hồ.

Shared kernel phù hợp với khái niệm thực sự dùng chung, ổn định và có semantics được các feature đồng thuận. Không phải mọi DTO/enum trùng field đều cần chuyển vào shared.

## 7. Hướng phụ thuộc bên trong một feature

Cấu trúc feature Enrollment có thể có hướng phụ thuộc:

```mermaid
flowchart TB
    Domain["enrollment.domain"]
    App["enrollment.application"]
    InPort["application.port.in"]
    OutPort["application.port.out"]
    UseCase["application.usecase"]
    InAdapter["adapter.in.web"]
    OutAdapter["adapter.out.persistence"]
    Config["adapter.configuration"]

    App --> Domain
    UseCase --> InPort
    UseCase --> OutPort
    UseCase --> Domain
    InPort --> Domain
    InAdapter --> InPort
    OutAdapter --> OutPort
    OutAdapter --> Domain
    Config --> InAdapter
    Config --> OutAdapter
    Config --> UseCase
```

Mũi tên thể hiện **import/source dependency**:

- Domain không import application hay adapter.
- Application import domain và contract của application.
- Inbound adapter gọi input port.
- Outbound adapter implement output port.
- Configuration lắp concrete classes.

Trong code Java, một interface và implementation thường nằm ở package khác nhau. Implementation import interface; interface không import implementation.

### 7.1. Input port không phải controller interface

Input port mô tả use case có thể được gọi:

```java
package com.acme.learning.enrollment.application.port.in;

public interface RegisterEnrollmentUseCase {
    RegisterEnrollmentResult execute(
        RegisterEnrollmentCommand command
    );
}
```

REST controller, CLI và queue consumer đều có thể gọi cùng input port. Input port không chứa `HttpServletRequest`, Spring Security principal, Kafka record hay command-line parser type.

### 7.2. Output port không phải Spring Data repository

Output port mô tả nhu cầu của use case:

```java
package com.acme.learning.enrollment.application.port.out;

import java.util.Optional;

public interface EnrollmentRepository {
    Optional<EnrollmentSnapshot> findActive(
        String tenantId,
        String learnerId,
        String courseId
    );

    void save(NewEnrollment enrollment);
}
```

Các kiểu contract mà ví dụ sử dụng được khai báo ở application, mỗi public top-level type nằm trong file Java tương ứng:

```java
// application/port/out/EnrollmentSnapshot.java
package com.acme.learning.enrollment.application.port.out;

public record EnrollmentSnapshot(String enrollmentId) {}
```

```java
// application/port/out/NewEnrollment.java
package com.acme.learning.enrollment.application.port.out;

import com.acme.learning.enrollment.domain.Enrollment;
import java.time.Instant;

public record NewEnrollment(
    String tenantId,
    String enrollmentId,
    String learnerId,
    String courseId,
    Instant registeredAt
) {
    public static NewEnrollment from(
            String tenantId,
            Enrollment enrollment) {
        return new NewEnrollment(
            tenantId,
            enrollment.id().value(),
            enrollment.learnerId(),
            enrollment.courseId(),
            enrollment.registeredAt()
        );
    }
}
```

```java
// application/port/out/CourseRegistrationView.java
package com.acme.learning.enrollment.application.port.out;

import java.util.Optional;

public interface CourseRegistrationView {
    Optional<CourseRegistrationFacts> findForRegistration(
        String tenantId,
        String courseId
    );
}
```

```java
// application/port/out/Clock.java
package com.acme.learning.enrollment.application.port.out;

import java.time.Instant;

public interface Clock {
    Instant now();
}
```

```java
// application/port/out/EnrollmentIdGenerator.java
package com.acme.learning.enrollment.application.port.out;

public interface EnrollmentIdGenerator {
    String next();
}
```

`CourseRegistrationFacts` được khai báo ở mục 14.2; các contract trên thuộc application vì use case cần chúng và không phụ thuộc Spring Data/JPA.

`EnrollmentRepository` ở đây là contract application-owned. Nó không extends `JpaRepository`, không nhận `Pageable` và không trả `EnrollmentJpaEntity`.

Adapter persistence có thể dùng Spring Data repository nội bộ rồi chuyển đổi:

```java
package com.acme.learning.enrollment.adapter.out.persistence;

import java.util.Optional;

public interface SpringDataEnrollmentRepository
        extends org.springframework.data.jpa.repository.JpaRepository<
            EnrollmentJpaEntity, String> {
    Optional<EnrollmentJpaEntity> findByTenantIdAndLearnerIdAndCourseIdAndStatus(
        String tenantId,
        String learnerId,
        String courseId,
        String status
    );
}
```

Persistence entity là một type riêng của adapter:

```java
// adapter/out/persistence/EnrollmentJpaEntity.java
package com.acme.learning.enrollment.adapter.out.persistence;

import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "enrollments")
public class EnrollmentJpaEntity {
    @Id
    private String id;
    @Column(name = "tenant_id", nullable = false)
    private String tenantId;
    @Column(name = "learner_id", nullable = false)
    private String learnerId;
    @Column(name = "course_id", nullable = false)
    private String courseId;
    @Column(nullable = false)
    private String status;
    @Column(name = "registered_at", nullable = false)
    private Instant registeredAt;

    protected EnrollmentJpaEntity() {}

    public EnrollmentJpaEntity(
            String id, String tenantId, String learnerId,
            String courseId, String status, Instant registeredAt) {
        this.id = id;
        this.tenantId = tenantId;
        this.learnerId = learnerId;
        this.courseId = courseId;
        this.status = status;
        this.registeredAt = registeredAt;
    }

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getLearnerId() { return learnerId; }
    public String getCourseId() { return courseId; }
    public String getStatus() { return status; }
    public Instant getRegisteredAt() { return registeredAt; }
}
```

Interface Spring Data trên là chi tiết của adapter. Không export nó thành port cho application.

## 8. Tổ chức domain package: giữ model và invariant gần nhau

### 8.1. Entity và Value Object

Một domain model đơn giản:

```java
package com.acme.learning.enrollment.domain;

import java.util.Objects;

public record EnrollmentId(String value) {
    public EnrollmentId {
        Objects.requireNonNull(value, "value");
        if (value.isBlank()) {
            throw new IllegalArgumentException("EnrollmentId is blank");
        }
    }
}
```

`EnrollmentId` là Value Object; nó không biết database column, HTTP path hay ORM annotation.

Một entity:

```java
package com.acme.learning.enrollment.domain;

import java.time.Instant;
import java.util.Objects;

public final class Enrollment {
    private final EnrollmentId id;
    private final String learnerId;
    private final String courseId;
    private EnrollmentStatus status;
    private final Instant registeredAt;

    private Enrollment(
            EnrollmentId id,
            String learnerId,
            String courseId,
            EnrollmentStatus status,
            Instant registeredAt) {
        this.id = Objects.requireNonNull(id);
        this.learnerId = requireText(learnerId);
        this.courseId = requireText(courseId);
        this.status = Objects.requireNonNull(status);
        this.registeredAt = Objects.requireNonNull(registeredAt);
    }

    public static Enrollment register(
            EnrollmentId id,
            String learnerId,
            String courseId,
            Instant now) {
        return new Enrollment(
            id, learnerId, courseId, EnrollmentStatus.ACTIVE, now
        );
    }

    public void cancel() {
        if (status != EnrollmentStatus.ACTIVE) {
            throw new IllegalStateException("Enrollment is not active");
        }
        status = EnrollmentStatus.CANCELLED;
    }

    public EnrollmentId id() { return id; }
    public String learnerId() { return learnerId; }
    public String courseId() { return courseId; }
    public EnrollmentStatus status() { return status; }
    public Instant registeredAt() { return registeredAt; }

    private static String requireText(String value) {
        Objects.requireNonNull(value);
        if (value.isBlank()) throw new IllegalArgumentException("Blank value");
        return value;
    }
}
```

Đây là code minh họa. Một domain thật có thể dùng `LearnerId`, `CourseId` và `TenantId` riêng thay vì chuỗi để tránh truyền nhầm ID. Entity giữ hành vi `cancel()` để bảo vệ transition, không để controller tự gán status.

### 8.2. Enum và policy cùng feature

```java
package com.acme.learning.enrollment.domain;

public enum EnrollmentStatus {
    ACTIVE,
    CANCELLED,
    COMPLETED
}
```

`RegistrationPolicy` cũng thuộc domain vì nó biểu diễn quy tắc ghi danh, không phải service framework:

```java
package com.acme.learning.enrollment.domain;

import java.time.Instant;

public final class RegistrationPolicy {
    public RegistrationDecision decide(
            RegistrationFacts facts,
            Instant now) {
        if (facts.existingEnrollmentId() != null) {
            return RegistrationDecision.alreadyRegistered(
                facts.existingEnrollmentId()
            );
        }
        if (!facts.published()
                || !facts.registrationOpen()
                || !now.isBefore(facts.startsAt())) {
            return RegistrationDecision.unavailable();
        }
        if (facts.activeCount() >= facts.capacity()) {
            return RegistrationDecision.full();
        }
        return RegistrationDecision.allowed();
    }
}
```

Hai kiểu dữ liệu chính sách được khai báo trong domain. Chúng không chứa transport type hoặc persistence model:

```java
// domain/RegistrationFacts.java
package com.acme.learning.enrollment.domain;

import java.time.Instant;
import java.util.Objects;

public record RegistrationFacts(
    boolean published,
    boolean registrationOpen,
    Instant startsAt,
    int capacity,
    int activeCount,
    String existingEnrollmentId
) {
    public RegistrationFacts {
        Objects.requireNonNull(startsAt);
        if (capacity < 0 || activeCount < 0 || activeCount > capacity) {
            throw new IllegalArgumentException("Invalid capacity facts");
        }
    }
}
```

```java
// domain/RegistrationDecision.java
package com.acme.learning.enrollment.domain;

public record RegistrationDecision(Kind kind, String enrollmentId) {
    public enum Kind {
        ALREADY_REGISTERED, UNAVAILABLE, FULL, ALLOWED
    }

    public static RegistrationDecision alreadyRegistered(String id) {
        return new RegistrationDecision(Kind.ALREADY_REGISTERED, id);
    }

    public static RegistrationDecision unavailable() {
        return new RegistrationDecision(Kind.UNAVAILABLE, null);
    }

    public static RegistrationDecision full() {
        return new RegistrationDecision(Kind.FULL, null);
    }

    public static RegistrationDecision allowed() {
        return new RegistrationDecision(Kind.ALLOWED, null);
    }
}
```

Nếu một record chỉ là transport DTO dùng giữa adapter và use case, đặt nó ở application/adapter tương ứng thay vì domain.

### 8.3. Package-private trong Java có giới hạn theo package chính xác

Java package không phải namespace phân cấp theo kiểu “package cha thấy package con”. Ví dụ:

- `com.acme.enrollment.domain`
- `com.acme.enrollment.domain.policy`

là **hai package khác nhau**. Class package-private trong `domain` không truy cập được từ `domain.policy` chỉ vì tên có chung prefix.

Điều này có ảnh hưởng khi muốn giấu constructor hoặc helper. Có thể:

- Giữ những class cần package-private trong cùng package.
- Dùng public API nhỏ có chủ đích khi cần qua package boundary.
- Dùng nested class hoặc factory phù hợp.
- Không chia package con quá sớm nếu việc đó phá encapsulation.

## 9. Application package: use case và contracts

### 9.1. Command/result đặt gần input port

```java
package com.acme.learning.enrollment.application.port.in;

public record RegisterEnrollmentCommand(
    String tenantId,
    String learnerId,
    String courseId
) {}
```

Một result có thể dùng sealed interface (Java 17+):

```java
package com.acme.learning.enrollment.application.port.in;

public sealed interface RegisterEnrollmentResult {
    record Created(String enrollmentId)
        implements RegisterEnrollmentResult {}

    record AlreadyRegistered(String enrollmentId)
        implements RegisterEnrollmentResult {}

    record NotFound()
        implements RegisterEnrollmentResult {}

    record Full()
        implements RegisterEnrollmentResult {}

    record Unavailable()
        implements RegisterEnrollmentResult {}
}
```

Command/result là hợp đồng application. Không dùng Spring MVC response, JPA entity hoặc exception của driver làm output của input port.

### 9.2. Use case implement input port

```java
package com.acme.learning.enrollment.application.usecase;

import com.acme.learning.enrollment.application.port.in.*;
import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.*;

public final class RegisterEnrollmentService
        implements RegisterEnrollmentUseCase {

    private final EnrollmentRepository enrollments;
    private final CourseRegistrationView courses;
    private final RegistrationPolicy policy;
    private final Clock clock;
    private final EnrollmentIdGenerator ids;

    public RegisterEnrollmentService(
            EnrollmentRepository enrollments,
            CourseRegistrationView courses,
            RegistrationPolicy policy,
            Clock clock,
            EnrollmentIdGenerator ids) {
        this.enrollments = enrollments;
        this.courses = courses;
        this.policy = policy;
        this.clock = clock;
        this.ids = ids;
    }

    @Override
    public RegisterEnrollmentResult execute(
            RegisterEnrollmentCommand command) {
        var course = courses.findForRegistration(
            command.tenantId(), command.courseId()
        );

        if (course.isEmpty()) {
            return new RegisterEnrollmentResult.NotFound();
        }

        var existing = enrollments.findActive(
            command.tenantId(),
            command.learnerId(),
            command.courseId()
        );

        var courseFacts = course.get();
        var facts = new RegistrationFacts(
            courseFacts.published(),
            courseFacts.registrationOpen(),
            courseFacts.startsAt(),
            courseFacts.capacity(),
            courseFacts.activeCount(),
            existing.map(EnrollmentSnapshot::enrollmentId).orElse(null)
        );

        var now = clock.now();
        var decision = policy.decide(facts, now);

        if (decision.kind() == RegistrationDecision.Kind.FULL) {
            return new RegisterEnrollmentResult.Full();
        }
        if (decision.kind() == RegistrationDecision.Kind.UNAVAILABLE) {
            return new RegisterEnrollmentResult.Unavailable();
        }
        if (decision.kind() == RegistrationDecision.Kind.ALREADY_REGISTERED) {
            return new RegisterEnrollmentResult.AlreadyRegistered(
                decision.enrollmentId()
            );
        }

        var enrollment = Enrollment.register(
            new EnrollmentId(ids.next()),
            command.learnerId(),
            command.courseId(),
            now
        );
        enrollments.save(NewEnrollment.from(command.tenantId(), enrollment));

        return new RegisterEnrollmentResult.Created(
            enrollment.id().value()
        );
    }
}
```

Đoạn code tập trung vào package và constructor dependencies. Production cần một transaction/concurrency contract đủ mạnh để bảo vệ quota và uniqueness; ví dụ nhiều port độc lập có thể cần được gom vào Unit of Work nếu đọc/ghi phải nhất quán nguyên tử.

### 9.3. Không biến application thành “service package” chung

Đặt mọi use case vào `application.service` ở root toàn hệ thống lại tái tạo vấn đề layer-based. Nên giữ chúng trong feature:

```text
enrollment/application/usecase/RegisterEnrollmentService.java
course/application/usecase/PublishCourseService.java
billing/application/usecase/CapturePaymentService.java
```

Tên `Service` không bắt buộc. Có thể đặt `RegisterEnrollment`, `RegisterEnrollmentHandler` hoặc `RegisterEnrollmentUseCaseImpl` tùy convention. Tên nên thể hiện vai trò, tránh một class `EnrollmentService` chứa mọi hành động của feature.

## 10. Adapter package: phân biệt inbound và outbound

### 10.1. Inbound adapter

Inbound adapter chuyển một giao thức bên ngoài thành input port:

```text
enrollment/adapter/in/
  web/
    EnrollmentController.java
    RegisterEnrollmentRequest.java
    EnrollmentResponse.java
  messaging/
    EnrollmentCommandConsumer.java
  cli/
    EnrollmentCommand.java
```

REST, queue và CLI đều là **inbound** nếu chúng khởi động use case. Chúng không nên gọi thẳng persistence adapter.

Controller ví dụ:

```java
package com.acme.learning.enrollment.adapter.in.web;

import com.acme.learning.enrollment.application.port.in.*;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/courses/{courseId}/enrollments")
public final class EnrollmentController {
    private final RegisterEnrollmentUseCase register;

    public EnrollmentController(RegisterEnrollmentUseCase register) {
        this.register = register;
    }

    @PostMapping
    public ResponseEntity<?> register(
            @PathVariable String courseId,
            @RequestAttribute("tenantId") String tenantId,
            @RequestAttribute("learnerId") String learnerId) {
        var result = register.execute(
            new RegisterEnrollmentCommand(
                tenantId, learnerId, courseId
            )
        );

        return switch (result) {
            case RegisterEnrollmentResult.Created created ->
                ResponseEntity.status(201).body(created);
            case RegisterEnrollmentResult.AlreadyRegistered existing ->
                ResponseEntity.ok(existing);
            case RegisterEnrollmentResult.NotFound ignored ->
                ResponseEntity.notFound().build();
            case RegisterEnrollmentResult.Full ignored ->
                ResponseEntity.status(409).body("COURSE_FULL");
            case RegisterEnrollmentResult.Unavailable ignored ->
                ResponseEntity.status(409).body("COURSE_UNAVAILABLE");
        };
    }
}
```

Đây là ví dụ Spring MVC/Java 21 pattern matching cho switch. Trong phiên bản Java thấp hơn, có thể dùng `instanceof` hoặc switch phù hợp. `tenantId` và `learnerId` phải do authentication/tenant middleware đã xác minh đưa vào request attributes, không lấy từ body rồi tin ngay.

### 10.2. Outbound adapter

Outbound adapter hiện thực output port:

```text
enrollment/adapter/out/
  persistence/
    EnrollmentJpaEntity.java
    SpringDataEnrollmentRepository.java
    EnrollmentPersistenceAdapter.java
    EnrollmentMapper.java
  course/
    CourseRegistrationHttpClient.java
    CourseRegistrationAdapter.java
```

Persistence adapter import application port và domain types. Nó có thể import Spring Data/JPA vì nó ở phía ngoài.

```java
package com.acme.learning.enrollment.adapter.out.persistence;

import com.acme.learning.enrollment.application.port.out.*;
import java.util.Optional;

public final class EnrollmentPersistenceAdapter
        implements EnrollmentRepository {

    private final SpringDataEnrollmentRepository jpa;
    private final EnrollmentMapper mapper;

    public EnrollmentPersistenceAdapter(
            SpringDataEnrollmentRepository jpa,
            EnrollmentMapper mapper) {
        this.jpa = jpa;
        this.mapper = mapper;
    }

    @Override
    public Optional<EnrollmentSnapshot> findActive(
            String tenantId,
            String learnerId,
            String courseId) {
        return jpa.findByTenantIdAndLearnerIdAndCourseIdAndStatus(
                tenantId, learnerId, courseId, "ACTIVE"
            )
            .map(mapper::toSnapshot);
    }

    @Override
    public void save(NewEnrollment enrollment) {
        jpa.save(mapper.toJpaEntity(enrollment));
    }
}
```

`SpringDataEnrollmentRepository` là chi tiết persistence. Nó không được import trong application use case. Mapper chuyển persistence entity sang contract/domain snapshot, không đưa JPA proxy qua boundary.

Vì `EnrollmentConfiguration` nằm trong package `adapter.configuration`, còn mapper và Spring Data repository nằm trong `adapter.out.persistence`, hai type được nhắc trong signature của configuration phải truy cập được từ package khác. Có thể giữ mapping methods package-private vì adapter và mapper ở cùng package, nhưng class/constructor mapper cần public nếu root tự tạo instance:

```java
// adapter/out/persistence/EnrollmentMapper.java
package com.acme.learning.enrollment.adapter.out.persistence;

import com.acme.learning.enrollment.application.port.out.EnrollmentSnapshot;
import com.acme.learning.enrollment.application.port.out.NewEnrollment;

public final class EnrollmentMapper {
    public EnrollmentMapper() {}

    EnrollmentSnapshot toSnapshot(EnrollmentJpaEntity row) {
        return new EnrollmentSnapshot(row.getId());
    }

    EnrollmentJpaEntity toJpaEntity(NewEnrollment input) {
        return new EnrollmentJpaEntity(
            input.enrollmentId(),
            input.tenantId(),
            input.learnerId(),
            input.courseId(),
            "ACTIVE",
            input.registeredAt()
        );
    }
}
```

Mapper chỉ chuyển đổi dữ liệu, không chứa quy tắc đăng ký. JPA entity cũng cần đáp ứng yêu cầu constructor/access của provider đang dùng. Trong ví dụ này, mapper public vì configuration ở package khác tạo nó; nếu adapter tự quản lý mapper trong cùng package, class có thể package-private.

### 10.3. Đừng đặt adapter theo vendor ở package application

Không đặt:

```text
enrollment/application/
  PostgresEnrollmentRepository.java
  KafkaEnrollmentConsumer.java
  StripePaymentGateway.java
```

Những class trên là implementation chi tiết, thuộc adapter. Nếu chúng nằm trong application, source dependency direction bị đảo dù interface có thể tồn tại ở package khác.

## 11. Configuration và Composition Root theo feature

Mỗi feature có thể cung cấp một configuration module để lắp implementation của chính nó; bootstrap root của ứng dụng lắp các feature modules lại.

Ví dụ Spring configuration:

```java
package com.acme.learning.enrollment.adapter.configuration;

import com.acme.learning.enrollment.application.port.in.*;
import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.application.usecase.*;
import com.acme.learning.enrollment.domain.*;
import com.acme.learning.enrollment.adapter.out.persistence.*;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class EnrollmentConfiguration {

    @Bean
    RegistrationPolicy registrationPolicy() {
        return new RegistrationPolicy();
    }

    @Bean
    EnrollmentMapper enrollmentMapper() {
        return new EnrollmentMapper();
    }

    @Bean
    RegisterEnrollmentUseCase registerEnrollmentUseCase(
            EnrollmentRepository enrollments,
            CourseRegistrationView courses,
            RegistrationPolicy policy,
            Clock clock,
            EnrollmentIdGenerator ids) {
        return new RegisterEnrollmentService(
            enrollments, courses, policy, clock, ids
        );
    }

    @Bean
    EnrollmentRepository enrollmentRepository(
            SpringDataEnrollmentRepository jpa,
            EnrollmentMapper mapper) {
        return new EnrollmentPersistenceAdapter(jpa, mapper);
    }
}
```

Đây là một cách cấu hình Spring bằng explicit bean definitions. Có thể dùng constructor injection với component scanning, nhưng cần biết class nào đang được framework khởi tạo và annotation nào đang tạo dependency.

Ví dụ rút gọn này giả định các bean `CourseRegistrationView`, `Clock` và `EnrollmentIdGenerator` được cung cấp bởi configuration của feature Course hoặc shared infrastructure. Trong ứng dụng thật, mọi tham số constructor cần có đúng một implementation phù hợp; nếu thiếu bean, startup phải báo lỗi wiring thay vì âm thầm tạo fallback không an toàn.

### 11.1. Composition Root có thể biết cả hai phía

Configuration được phép import:

- Application input port/implementation.
- Domain policy.
- Outbound adapter.
- Spring configuration APIs.

Đây là lớp ngoài nên có thể nhìn thấy concrete types. Domain/application không import ngược configuration package.

### 11.2. Một configuration cho mỗi feature hay một root chung?

Có thể dùng cả hai:

```text
enrollment/adapter/configuration/EnrollmentConfiguration.java
course/adapter/configuration/CourseConfiguration.java
billing/adapter/configuration/BillingConfiguration.java

bootstrap/ApplicationConfiguration.java
bootstrap/LearningPlatformApplication.java
```

Feature configuration đăng ký components thuộc feature; application bootstrap bật các configuration và cung cấp infrastructure chung như datasource, clock, security, metrics.

Nếu cấu hình phụ thuộc framework nằm ngoài feature adapter, có thể đặt ở `bootstrap` hoặc `infrastructure`. Điều quan trọng là nó không trở thành dependency của domain/application.

## 12. Package-private, public và encapsulation trong Java

Java cung cấp bốn mức truy cập chính: `private`, package-private (không ghi modifier), `protected` và `public`. Chọn visibility là một phần của thiết kế package.

### 12.1. Dùng package-private để giấu implementation nội bộ

Ví dụ mapper chỉ được dùng trong persistence package:

```java
package com.acme.learning.enrollment.adapter.out.persistence;

import com.acme.learning.enrollment.application.port.out.EnrollmentSnapshot;

final class EnrollmentRowMapper {
    EnrollmentSnapshot toSnapshot(EnrollmentJpaEntity row) {
        return new EnrollmentSnapshot(row.getId());
    }
}
```

Nếu mapper chỉ được dùng trong persistence package và không được configuration ở package khác tham chiếu, class không khai báo `public` nên chỉ truy cập được trong cùng package. Điều này giúp không biến mapper thành API mà các feature khác có thể tùy tiện gọi. Nếu composition/configuration ở package khác cần tạo hoặc tham chiếu type đó, hãy chọn public API có chủ đích hoặc đặt factory cùng package; package-private không vượt qua package boundary.

### 12.2. Subpackage không kế thừa quyền package-private

Hai package:

```text
com.acme.learning.enrollment.adapter.out
com.acme.learning.enrollment.adapter.out.persistence
```

là hai package khác nhau. Class package-private ở `adapter.out` không truy cập được từ `adapter.out.persistence`. Java không có “package cha/con” về visibility.

Vì vậy, tránh chia package con chỉ theo độ sâu thư mục mà không cân nhắc class cần giao tiếp. Nếu cần API giữa hai package, hãy khai báo public contract nhỏ hoặc điều chỉnh grouping.

### 12.3. Đừng public mọi class cho tiện wiring

Nếu mọi class đều `public`, package mất khả năng biểu đạt phần API được hỗ trợ và phần implementation nội bộ. Một convention tốt:

- Public: input/output port, domain types cần dùng qua boundary, adapter/configuration được composition root tham chiếu.
- Package-private: mapper, persistence helper, query builder, internal factory không cần truy cập ngoài package.
- Private: state và helper implementation trong class.

Quy tắc cụ thể tùy module và language version; không phải class domain nào cũng bắt buộc public nếu mọi caller ở cùng package.

### 12.4. Package-private constructor và factory

Có thể giấu constructor để buộc tạo object qua factory:

```java
package com.acme.learning.enrollment.domain;

public final class Enrollment {
    private Enrollment() {
        // ...
    }

    static Enrollment reconstitute(/* fields */) {
        return new Enrollment();
    }
}
```

Trong ví dụ này, `reconstitute` package-private chỉ được gọi từ cùng package. Nếu mapper ở package adapter cần gọi nó, cách này không hoạt động. Có thể:

- Đưa một factory public có kiểm soát vào domain.
- Dùng persistence-specific factory contract nếu phù hợp.
- Thiết kế entity có public static reconstitution method nhưng vẫn giữ constructor private.
- Chấp nhận public API có giới hạn thay vì cố dùng package-private sai ranh giới.

Không hy sinh kiến trúc chỉ để tránh một modifier `public`.

## 13. Java module system: package boundary và module boundary khác nhau

Java package tổ chức namespace và visibility; **JPMS module** (module system) có thể kiểm soát package nào được export và dependency module nào được yêu cầu.

### 13.1. Package không phải module

Một dự án Maven/Gradle có thể có hàng trăm package nhưng chỉ là một Java module/classpath application. Ngược lại, một Java module có thể chứa nhiều package.

- Package: nhóm type, namespace, package-private access.
- JPMS module: nhóm package, dependency declarations, exports/opens.
- Build module (Maven/Gradle): đơn vị build/dependency/artifact; có thể hoặc không tương ứng một JPMS module.

Không đồng nhất ba khái niệm.

### 13.2. Khi nào nên tách JPMS module?

Khi có nhu cầu kiểm soát exports, encapsulation mạnh, library boundary hoặc ứng dụng lớn với dependency rõ, có thể tách:

```text
modules/
  enrollment-domain/
  enrollment-application/
  enrollment-adapter-persistence/
  enrollment-adapter-web/
  application-bootstrap/
```

Nhưng không cần tạo năm artifact cho mỗi feature ngay từ đầu. Nhiều module làm build graph, test fixture và versioning phức tạp hơn.

### 13.3. Ví dụ module-info.java

Domain module:

```java
module com.acme.learning.enrollment.domain {
    exports com.acme.learning.enrollment.domain;
}
```

Application module:

```java
module com.acme.learning.enrollment.application {
    requires com.acme.learning.enrollment.domain;

    exports com.acme.learning.enrollment.application.port.in;
    exports com.acme.learning.enrollment.application.port.out;
}
```

Persistence adapter module:

```java
module com.acme.learning.enrollment.persistence {
    requires com.acme.learning.enrollment.domain;
    requires com.acme.learning.enrollment.application;

    exports com.acme.learning.enrollment.adapter.out.persistence;
}
```

Cần bổ sung dependency của framework/JDBC/JPA thực tế và `opens` nếu ORM cần reflection. Các module descriptors trên chỉ minh họa chiều module dependency, không phải cấu hình chạy đầy đủ.

### 13.4. Export ít nhất có thể

Không export toàn bộ package chỉ vì muốn Spring hoặc feature khác nhìn thấy class. Export đúng boundary; dùng `opens` có giới hạn cho reflection framework khi cần. Cấu hình JPMS cần test ở runtime vì một số framework cần quyền reflective access.

## 14. Ranh giới giữa các feature

Tổ chức theo feature làm câu hỏi ownership rõ hơn, nhưng không có nghĩa feature được import tùy ý mọi package của feature khác.

### 14.1. Giao tiếp qua contract

Giả sử Enrollment cần biết Course có mở đăng ký không. Có ba cách thường gặp:

1. Enrollment gọi output port của chính nó; adapter đọc Course data hoặc gọi API Course.
2. Một application workflow ở cấp cao hơn phối hợp Enrollment và Course qua input/output contracts.
3. Nếu hai khái niệm thực sự thuộc cùng bounded context/aggregate boundary, có thể tái cấu trúc ownership.

Tránh để `enrollment.application` import `course.adapter.out.persistence.CourseJpaEntity` hoặc `course.adapter.out.persistence.SpringDataCourseRepository`.

### 14.2. Không chia sẻ persistence entity giữa feature

Một JPA entity `CourseJpaEntity` không nên trở thành kiểu trao đổi giữa Enrollment và Course. Điều đó khiến cả hai phụ thuộc schema và lazy proxy.

Dùng contract/read model trung lập:

```java
package com.acme.learning.enrollment.application.port.out;

import java.time.Instant;

public record CourseRegistrationFacts(
    String courseId,
    boolean published,
    boolean registrationOpen,
    Instant startsAt,
    int capacity,
    int activeCount
) {}
```

Adapter Enrollment có thể map từ query projection của database hoặc gọi Course API. Application chỉ cần những facts được định nghĩa trong contract.

### 14.3. Đừng lạm dụng event để tránh gọi interface

Event phù hợp khi consumer không cần kết quả đồng bộ và workflow cho phép eventual consistency. Nếu Enrollment cần biết ngay Course có tồn tại và đang mở hay không, việc phát một event rồi chờ phản hồi có thể làm hệ thống phức tạp hơn một query port.

Chọn interaction theo semantics, không theo xu hướng.

## 15. Shared kernel và package common

Một package `shared` thường bắt đầu để “đỡ duplicate”. Sau một thời gian, nó chứa mọi thứ:

```text
shared/
  BaseEntity.java
  AbstractService.java
  CommonRepository.java
  GenericResponse.java
  StringUtils.java
  Status.java
  Constants.java
  UserContext.java
  AllExceptions.java
```

Package này dễ trở thành **dumping ground** và nguồn coupling toàn hệ thống.

### 15.1. Khi nào một type xứng đáng vào shared kernel?

- Có ý nghĩa domain ổn định, được nhiều feature hiểu giống nhau.
- Có ownership và người chịu trách nhiệm thay đổi.
- Không kéo framework hoặc database vào lớp trong.
- Thay đổi của type có thể được đánh giá tác động đến các consumer.
- Không chỉ là vài field trùng nhau về hình thức.

Ví dụ `TenantId` hoặc `Money` có thể là shared kernel nếu chúng có semantics thực sự chung. Một enum `Status` chung cho Enrollment, Invoice và Certificate thường không nên dùng vì mỗi feature có lifecycle riêng.

### 15.2. Shared infrastructure khác shared domain

Có thể có:

```text
shared/
  kernel/
    TenantId.java
    Money.java
  infrastructure/
    SystemClock.java
    JsonConfiguration.java
    MetricsConfiguration.java
```

`shared.kernel` chứa khái niệm trung lập có thể được domain dùng; `shared.infrastructure` chứa implementation phía ngoài. Không cho domain import `shared.infrastructure` chỉ vì hai thư mục cùng nằm dưới `shared`.

### 15.3. Không tạo generic repository cho mọi aggregate

Một interface `GenericRepository<T, ID>` có thể phù hợp cho vài thao tác kỹ thuật, nhưng nếu nó ép mọi feature dùng cùng CRUD semantics, domain language sẽ bị mất.

`EnrollmentRepository` có thể cần `findActive` và `save`; `InvoiceRepository` có thể cần `findOutstanding` và `recordPayment`. Contract nên diễn đạt nhu cầu cụ thể.

## 16. Naming conventions giúp người đọc dự đoán được vai trò

Tên package/class nên trả lời “đây là cái gì?” thay vì “người viết thích gọi thế nào?”.

| Vai trò | Tên gợi ý | Ví dụ |
| --- | --- | --- |
| Domain entity | Danh từ nghiệp vụ | `Enrollment` |
| Value Object | Danh từ có ý nghĩa giá trị | `EnrollmentId`, `Money` |
| Domain policy/service | Quy tắc nghiệp vụ | `RegistrationPolicy` |
| Input port | Hành động/use case | `RegisterEnrollmentUseCase` |
| Command | Dữ liệu yêu cầu use case | `RegisterEnrollmentCommand` |
| Output port | Capability cần từ ngoài | `EnrollmentRepository`, `CourseRegistrationView` |
| Use case implementation | Tên hành động + vai trò | `RegisterEnrollmentService` |
| Inbound adapter | Protocol + feature | `EnrollmentController` |
| Outbound adapter | Technology + capability | `JpaEnrollmentRepositoryAdapter` |
| Persistence model | Hậu tố rõ persistence | `EnrollmentJpaEntity` |
| Mapper | Nêu hai phía mapping | `EnrollmentMapper` |
| Configuration | Feature + configuration | `EnrollmentConfiguration` |

Không có một hậu tố bắt buộc cho mọi codebase. Hãy thống nhất convention và tránh tên mơ hồ như `Manager`, `Helper`, `Processor` nếu không diễn đạt trách nhiệm.

## 17. Spring Boot: tổ chức package mà không để component scan quyết định kiến trúc

Spring Boot thường component-scan từ package chứa `@SpringBootApplication` xuống các package con. Điều đó tiện nhưng có thể vô tình đăng ký class hoặc tạo dependency vượt ý định.

### 17.1. Đặt main class ở root hợp lý

```java
package com.acme.learning;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class LearningPlatformApplication {
    public static void main(String[] args) {
        SpringApplication.run(
            LearningPlatformApplication.class, args
        );
    }
}
```

Đặt main class ở package root giúp scan các feature con. Tuy nhiên, component scan không phải architecture rule. Một class được scan không có nghĩa dependency direction của nó đúng.

### 17.2. Constructor injection rõ ràng

```java
@RestController
public class EnrollmentController {
    private final RegisterEnrollmentUseCase register;

    public EnrollmentController(RegisterEnrollmentUseCase register) {
        this.register = register;
    }
}
```

Spring tạo controller và inject input port implementation. Nếu không có bean phù hợp, startup fail; đó là lỗi wiring nên được phát hiện lúc khởi động.

### 17.3. Annotation framework trong application: cân nhắc trade-off

Một số dự án đặt `@Service` lên use case implementation. Điều đó tiện component scanning nhưng làm application source import Spring annotation.

Hai lựa chọn:

- **Explicit configuration:** application class thuần Java; outer configuration khai báo `@Bean`. Dependency framework nằm ở adapter/bootstrap.
- **Annotation-based application:** use case có `@Service` hoặc `@Transactional`. Dễ wiring nhưng application có compile-time dependency vào framework.

Nếu mục tiêu là framework-independent core, ưu tiên explicit configuration. Nếu chọn annotation trong application vì trade-off có chủ đích, cần hiểu rằng boundary đó đã chấp nhận coupling và bảo vệ domain bằng quy tắc khác. Không gọi kiến trúc “framework-free” khi source code vẫn import framework.

### 17.4. Transaction annotation có thể đặt sai ranh giới

`@Transactional` trên application use case thường khiến application phụ thuộc Spring transaction semantics. Có thể thay bằng output port `RegistrationUnitOfWork` và adapter hiện thực transaction. Nếu dùng Spring transaction annotation, hãy coi đó là quyết định kiến trúc có chủ đích và test rollback/commit behavior.

## 18. Tổ chức test package tương ứng với production code

Cấu trúc test có thể phản chiếu feature và trách nhiệm:

```text
src/test/java/com/acme/learning/
  enrollment/
    domain/
      RegistrationPolicyTest.java
      EnrollmentTest.java
    application/
      RegisterEnrollmentTest.java
    adapter/
      in/web/
        EnrollmentControllerTest.java
      out/persistence/
        EnrollmentPersistenceAdapterTest.java
        EnrollmentRepositoryIntegrationTest.java
  architecture/
    PackageDependencyTest.java
```

### 18.1. Domain tests

Test entity/policy thuần Java, không Spring context, không DB:

- Enrollment chỉ hủy được khi ACTIVE.
- Policy từ chối khi course đã bắt đầu.
- Capacity không bị vượt theo facts.
- Value Object từ chối giá trị không hợp lệ.

### 18.2. Application tests

Dùng fake output ports:

- Port trả course không tồn tại → result not found.
- Port trả enrollment ACTIVE hiện tại → already registered.
- Transaction/save thành công → created.
- Adapter port ném lỗi → use case không giả báo success.

Không mock private method hoặc framework internals; fake contract công khai của application.

### 18.3. Adapter tests

- Controller map request/response và authentication context đúng.
- Persistence mapper chuyển row ↔ domain snapshot.
- SQL adapter áp dụng tenant scope, uniqueness và transaction.
- HTTP adapter map status/payload/error đúng.
- Queue consumer validate schema và deduplicate.

### 18.4. Architecture tests

Có thể dùng ArchUnit hoặc rule import khác để kiểm tra:

```java
// Ví dụ ArchUnit dạng minh họa.
noClasses()
    .that().resideInAPackage("..enrollment.domain..")
    .should().dependOnClassesThat()
    .resideInAnyPackage(
        "..enrollment.application..",
        "..enrollment.adapter..",
        "org.springframework..",
        "jakarta.persistence.."
    );
```

Cú pháp/rule cụ thể phụ thuộc phiên bản ArchUnit. Nên viết rule riêng cho từng feature và chiều dependency, tránh một rule rộng đến mức cấm cả những type shared kernel được phép.

## 19. Ngăn package cycles và dependency xuyên feature

### 19.1. Package cycle là dấu hiệu ownership chưa rõ

Ví dụ:

```text
enrollment.application → course.application
course.application → enrollment.application
```

Hai feature có thể đang sở hữu một workflow chung hoặc cùng cần một abstraction chưa được định nghĩa.

Cách giải quyết:

1. Xác định use case nào sở hữu mục tiêu cuối cùng.
2. Đưa coordination vào application workflow phù hợp.
3. Để feature khác cung cấp contract/capability rõ.
4. Nếu cần integration bất đồng bộ, dùng event có semantics và version.
5. Tránh tạo một `CommonService` chỉ để cắt vòng import.

### 19.2. Package cycle không giống runtime call cycle

Hai service có thể gọi qua lại ở runtime trong một workflow hợp lệ mà source import vẫn không có cycle nếu cả hai phụ thuộc port/contracts ở phía trong. Tuy nhiên, runtime recursion hoặc orchestration vòng vẫn có thể là vấn đề nghiệp vụ; dependency rule không tự giải quyết logic loop.

### 19.3. Dùng công cụ phát hiện

Có thể dùng:

- ArchUnit để kiểm tra package/class dependency.
- `jdeps` để xem dependency ở cấp class/module.
- Build module graph của Maven/Gradle.
- IDE dependency analysis.
- Rule cấm import adapter package từ application/domain.

Đặt kiểm tra trong CI để package structure không chỉ phụ thuộc vào trí nhớ reviewer.

## 20. Từ package layer-based sang feature-first: chuyển đổi từng bước

Không cần di chuyển hàng trăm class trong một PR. Có thể chuyển theo một feature có ranh giới rõ.

### Bước 1: Chọn một vertical slice

Ví dụ bắt đầu với Enrollment, xác định:

- Controller nào phục vụ use case.
- Service/use case nào chứa logic.
- Repository nào đọc/ghi.
- Entity/DTO nào thuộc nghiệp vụ.
- Adapter/framework dependency nào đang rò vào application.

### Bước 2: Xác định input/output contracts

Tạo `RegisterEnrollmentUseCase` và các output ports theo nhu cầu thực. Không đổi semantics của endpoint trong cùng bước nếu không cần.

### Bước 3: Di chuyển domain model

Tách domain entity/value objects khỏi JPA model. Nếu entity hiện tại có annotation, có thể tạo domain class thuần và mapper trong adapter.

### Bước 4: Tạo persistence adapter

Adapter implement output port và dùng Spring Data/JPA nội bộ. Giữ repository interface application-owned; không cho use case import Spring Data type.

### Bước 5: Chuyển controller sang input port

Controller chỉ nhận command và map result. Xóa direct dependency tới repository/service infrastructure nếu không còn cần.

### Bước 6: Lắp ghép ở configuration

Dùng constructor injection/`@Bean` hoặc wiring hiện có, nhưng đảm bảo implementation được chọn ở outer layer.

### Bước 7: Thêm architecture tests

Sau khi feature hoạt động, thêm rule ngăn dependency ngược để cấu trúc mới không bị phá lại.

### Bước 8: Lặp với feature tiếp theo

Chỉ đưa code vào shared khi đã chứng minh có semantics dùng chung; không chuyển tất cả class “common” cùng một lần.

## 21. Ví dụ cây package trước và sau

### Trước: technical layer làm trục chính

```text
com.acme.learning.controller
com.acme.learning.service
com.acme.learning.repository
com.acme.learning.entity
com.acme.learning.dto
com.acme.learning.config
```

### Sau: feature + boundary

```text
com.acme.learning
  enrollment
    domain
    application
      port.in
      port.out
      usecase
    adapter
      in.web
      out.persistence
      configuration
  course
    domain
    application
    adapter
  billing
    domain
    application
    adapter
  shared
    kernel
  bootstrap
```

### Khi nào package layer-based vẫn hợp lý?

- Ứng dụng rất nhỏ, một bounded context và ít use case.
- Các class thực sự có vòng đời/ownership chung theo layer.
- Team có convention và dependency checks đủ rõ.
- Tổ chức feature-first sẽ tạo nhiều package rỗng mà không tăng khả năng hiểu.

Không áp dụng template một cách máy móc. **Cấu trúc tốt là cấu trúc giúp thay đổi cục bộ, kiểm soát phụ thuộc và tìm code nhanh**, không phải cấu trúc có nhiều thư mục nhất.

## 22. Anti-pattern thường gặp

| Anti-pattern | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Một package `service` cho toàn hệ thống | Mất cohesion theo feature, khó tìm ownership | Gom use case vào feature tương ứng |
| Một package feature trộn controller/JPA/domain | Dependency direction bị che | Tách domain/application/adapter |
| Application import JPA entity | Core phụ thuộc persistence schema | Mapper và persistence DTO ở adapter |
| Feature import adapter của feature khác | Coupling xuyên hạ tầng | Port/read contract hoặc integration event |
| Package `common` chứa mọi thứ | Thay đổi một type ảnh hưởng toàn hệ thống | Shared kernel nhỏ, ownership rõ |
| Generic repository ép mọi feature CRUD | Mất domain language | Port theo use case/capability |
| Public mọi class | Không có API boundary nội bộ | Package-private/private có chủ đích |
| Tạo package con quá sâu | Khó tìm type, phá package-private | Chỉ chia khi có cohesion/visibility reason |
| Dùng package name như module security | Hiểu sai mức bảo vệ | JPMS/build module hoặc architecture tests |
| Spring annotation lan vào domain | Framework dependency vào core | Domain thuần, wiring ngoài |
| Controller gọi repository trực tiếp | Bỏ qua use case | Controller gọi input port |
| Shared entity giữa nhiều feature | Chia sẻ persistence model và lifecycle | Chia sẻ ID/value contract phù hợp |
| Dependency cycle giữa feature | Ownership và orchestration không rõ | Coordinator/port/event hoặc tái cấu trúc boundary |
| Chỉ dựa convention, không có test | Cấu trúc bị phá âm thầm | ArchUnit/import rules trong CI |
| Tách microservice chỉ để có package boundary | Thêm network/ops không cần thiết | Modular monolith với source boundaries trước |

## 23. Checklist thiết kế package cho feature mới

Trước khi thêm class, hãy tự hỏi:

- **Feature owner rõ?** Class thuộc Enrollment, Course, Billing hay shared kernel?
- **Domain thuần?** Entity/policy không import Spring, JPA, HTTP hoặc messaging framework?
- **Use case ở application?** Controller không chứa business workflow?
- **Input port rõ?** Inbound adapter chỉ cần biết contract use case?
- **Output port thuộc phía cần?** Interface được application sở hữu và mô tả capability?
- **Implementation ở adapter?** SQL, HTTP client, filesystem, broker SDK nằm phía ngoài?
- **Cross-feature contract rõ?** Không import JPA entity/repository của feature khác?
- **Visibility hợp lý?** Public API nhỏ, helper/mapper package-private khi có thể?
- **Shared kernel có thật sự chung?** Không dùng common package làm nơi chứa code chưa biết đặt đâu?
- **Package cycle được kiểm tra?** Có rule dependency trong CI?
- **Composition Root dễ tìm?** Concrete adapters được lắp ở bootstrap/configuration?
- **Test phản chiếu boundary?** Domain/application tests không cần framework; adapter tests kiểm tra technology?
- **Cấu trúc vừa đủ?** Không tạo package rỗng hoặc module build chỉ để theo một sơ đồ mẫu?

## 24. Bài tập thực hành

### Bài 1 — Phân loại class theo feature và responsibility

Một hệ thống có các class:

`EnrollmentController`, `RegisterEnrollmentService`, `EnrollmentJpaEntity`, `EnrollmentMapper`, `RegistrationPolicy`, `CourseController`, `CourseJpaEntity`, `PaymentGatewayAdapter`, `IssueCertificateUseCase`.

Hãy đặt từng class vào cây package feature-first + Clean Architecture. Giải thích vì sao `EnrollmentJpaEntity` không nằm trong domain và `PaymentGatewayAdapter` không nằm trong application.

### Bài 2 — Tách package service chung

Codebase hiện có `com.acme.learning.service` chứa 40 class. Chọn 5 class và xác định feature owner. Đề xuất cách di chuyển từng vertical slice, đảm bảo import cũ có thể được cập nhật mà không đổi API công khai ngoài phạm vi.

### Bài 3 — Xác định output port ownership

Enrollment cần biết Course có đang mở đăng ký không. Course có một `CourseJpaRepository`. Thiết kế port ở phía Enrollment, adapter thực hiện query hoặc gọi Course API, và giải thích vì sao Enrollment application không import Spring Data repository.

### Bài 4 — Java visibility

Một `EnrollmentMapper` chỉ dùng trong package persistence. Chọn access modifier phù hợp. Nếu mapper ở `adapter.out.persistence` cần gọi factory package-private trong `domain`, vì sao không truy cập được? Đề xuất ba cách giải quyết và trade-off.

### Bài 5 — Phát hiện dependency cycle

Bạn phát hiện `enrollment.application` import `course.application`, còn `course.application` import `enrollment.application`. Hãy vẽ source graph, xác định use case owner và đề xuất coordinator hoặc port để loại bỏ cycle.

### Bài 6 — Spring wiring

Tạo `EnrollmentConfiguration` khai báo bean cho policy, use case và persistence adapter. Chỉ ra những annotation/package nào được phép import Spring. Nếu use case có `@Service`, dependency framework nào được thêm vào application?

### Bài 7 — Shared kernel

Ba feature có enum tên `Status` với các giá trị khác nhau. Có nên chuyển một enum vào `shared.kernel` không? Hãy xác định khi nào một `TenantId` hoặc `Money` có semantics chung đủ ổn định để chia sẻ.

### Bài 8 — Architecture test

Viết một rule ArchUnit cấm `..domain..` phụ thuộc `..adapter..`, Spring và JPA; viết thêm rule cấm `..application..` phụ thuộc `..adapter..`. Nêu lý do cần chạy trong CI.

### Bài 9 — Chọn JPMS

Một modular monolith có 12 feature và nhiều package. Hãy phân biệt package, Maven module và JPMS module. Khi nào nên tách artifact/module thật, khi nào chỉ cần package + ArchUnit?

### Bài 10 — Migration

Một endpoint đăng ký khóa học đang gọi service trực tiếp, service gọi JPA repository. Lập kế hoạch chuyển sang input port, output port và persistence adapter trong 3 PR nhỏ. Nêu test nào chứng minh behavior không đổi và dependency đã đúng.

### Câu hỏi tự kiểm tra

1. **Feature-first có thay thế responsibility boundary không?** Không; feature tổ chức cấp cao, boundary kiểm soát trách nhiệm bên trong.
2. **Package `domain` và `domain.policy` có cùng package-private visibility không?** Không; chúng là hai package Java khác nhau.
3. **Output port nên nằm ở adapter hay application?** Application sở hữu contract; adapter hiện thực.
4. **Controller có thể gọi JPA repository trực tiếp không?** Không nếu use case cần orchestration/business policy; controller gọi input port.
5. **Hai feature có thể dùng chung một domain type không?** Có khi semantics và ownership thực sự chung, nhưng không nên chia sẻ ORM entity.
6. **Shared kernel có phải package tiện ích tổng hợp?** Không; nó chỉ chứa khái niệm domain chung có kiểm soát.
7. **Package là security boundary mạnh không?** Không; dùng Java visibility, JPMS/build modules và architecture tests theo nhu cầu.
8. **Spring component scan có bảo đảm Dependency Rule không?** Không; nó chỉ tìm và khởi tạo bean.
9. **Có phải mỗi feature cần một Maven module?** Không; package boundaries có thể đủ cho modular monolith.
10. **Architecture tests có thay review code không?** Không; chúng tự động hóa một phần quy tắc cấu trúc, không đánh giá toàn bộ semantics.

**Kết luận:** Tổ chức package theo **tính năng nghiệp vụ kết hợp ranh giới trách nhiệm** giúp Java codebase vừa dễ tìm theo mục tiêu thay đổi, vừa giữ được cấu trúc Clean Architecture. Feature gom những thay đổi thường đi cùng nhau; domain và application giữ chính sách cùng contract; adapter chứa framework và công nghệ; Composition Root lắp concrete implementation. Dùng visibility, module boundaries và architecture tests để bảo vệ hướng phụ thuộc. Khi package phản ánh ownership và responsibility thay vì chỉ phản ánh loại file, hệ thống có thể phát triển thành modular monolith mà không phải vội chia microservice, đồng thời vẫn giữ **Dependency Rule**.
