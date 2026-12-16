# Organizing Packages by Business Feature Combined with Responsibility Boundaries

## 1. The Problem: What Should a Package Reflect?

A learning platform has features for course enrollment, course management, billing, and certificate issuance. When the codebase is small, we might place every class into a few generic packages:

- `controller` contains all REST controllers.
- `service` contains all services.
- `repository` contains all repositories.
- `entity` contains all entities.
- `config` contains framework configuration.

This **technical layer** organization is easy to understand at first. However, as the number of features grows, a business change often forces developers to navigate across many distant packages; classes serving the same use case are scattered, shared packages bloat, and dependencies between features become hard to see.

At the other extreme, if all classes of a feature are grouped into a single package, the domain may become mixed with controllers, ORM, and frameworks. In that case, a feature-based structure looks tidy, but it no longer protects the **Dependency Rule** of Clean Architecture.

This lesson uses a combined organization approach:

- **Business feature is the top-level organizing axis**: Enrollment code stays together, and Course code stays together.
- **Responsibility boundaries are the organizing axis inside a feature**: domain, application, input/output ports, and adapters have clear locations.
- **Dependency direction is controlled independently of directory placement**: inner layers do not import infrastructure details from outer layers.

The goal is not to create lots of folders. The goal is to allow a newcomer to answer quickly: *which feature does this use case belong to, where do the policies live, which port is called, which adapter implements the port, and how far can a change propagate?*

This lesson belongs to the **Java Code Organization** chapter in the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE** module. The module applies Clean Architecture to separate business policies from UI, databases, and frameworks according to the **Dependency Rule**; learners design entities, use cases, boundaries, adapters, a composition root, and dependency tests, thereby refactoring systems to be easier to change.

After this lesson, learners will be able to:

1. Explain the difference between organizing packages by technical layer and by business feature.
2. Design packages combining feature-first organization with domain/application/adapter boundaries.
3. Identify which package owns entities, use cases, input ports, output ports, and implementations.
4. Use Java visibility, package-private access, interfaces, and module boundaries intentionally.
5. Avoid reversed dependencies, package cycles, overly broad shared packages, and cross-feature coupling.
6. Organize Spring Boot wiring without pulling annotations or frameworks into the domain.
7. Design unit, integration, and architecture tests to preserve structure as the codebase grows.
8. Transition incrementally from layer-based to feature-oriented packages without rewriting the entire application.

> **Core Principle:** Organize code by feature to keep business changes close together; organize responsibilities inside a feature to keep policies independent; use dependency rules to protect the direction of dependencies.

## 2. Two Organizing Axes: Feature and Responsibility

### 2.1. Feature Answers “Which Business Capability Does This Code Serve?”

Examples in a learning platform:

- `enrollment`: enrolling, canceling enrollment, checking eligibility criteria.
- `course`: creating courses, publishing courses, managing schedules and capacity.
- `billing`: collecting payments, issuing refunds, reconciliation.
- `certificate`: issuing and revoking certificates.
- `identity`: identity, authentication, and access permissions.

A feature should group changes that typically move together. It does not necessarily correspond one-to-one with a screen, a REST endpoint, or a database table.

### 2.2. Responsibility Answers “What Is This Class Responsible For?”

Inside a feature, there may be the following groups:

| Responsibility | Question | Example |
| --- | --- | --- |
| Domain | Which business rules and models hold true? | `Enrollment`, `RegistrationPolicy` |
| Application | What does the use case orchestrate? | `RegisterEnrollment` |
| Input port | Which use cases can the outside invoke? | `RegisterEnrollmentUseCase` |
| Output port | Which infrastructure capabilities does the use case need? | `EnrollmentRepository`, `CourseCatalog` |
| Inbound adapter | How are requests/events/CLI translated into input contracts? | REST controller, queue consumer |
| Outbound adapter | Which technology implements the port? | JPA repository adapter, HTTP client |
| Bootstrap/configuration | Where are concrete implementations wired together? | Spring configuration, application main |

### 2.3. Combining the Two Axes

A hybrid structure is not “feature or layer”. It is:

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

This is an example package organization; names and depth can vary. What matters is that **feature comes first, and boundaries are delineated inside**.

## 3. Why Technical-Layer-Only Packages Often Struggle to Scale

Suppose the initial structure is:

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

When adding a “learner registers for a course” feature, a developer must look for the controller in `controller`, logic in `service`, repository in `repository`, and persistence model in `entity`. As the codebase grows, those generic packages turn into long catalogs.

A single change may touch:

- `EnrollmentService`.
- `CourseRepository`.
- `EnrollmentEntity`.
- `EnrollmentController`.
- `DatabaseConfig`.

Package names do not indicate whether those classes belong to the same feature or relate to another feature. It is also hard to determine who owns an interface or a DTO when multiple features use it.

**Layer-based organization is not automatically wrong.** For small applications with few features, a few layer packages may suffice. Problems arise when generic packages become dumping grounds for every class in the entire system, resulting in low business cohesion and hard-to-control dependencies.

## 4. Why Grouping by Feature Alone Is Also Not Enough

A feature-only structure might look like this:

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

The classes are close together, but proximity does not automatically protect the Dependency Rule. If `EnrollmentService` imports `EnrollmentJpaRepository` and `EnrollmentEntity`, the application still depends on the ORM.

A package can have high cohesion yet have the wrong dependency direction. Therefore, feature-first organization must go hand-in-hand with responsibility boundaries:

```text
enrollment/
  domain/
  application/
  adapter/
  configuration/
```

**Placing classes in the right package is the first step; keeping import directions right is what protects the architecture.**

## 5. Recommended Package Structure for a Java Modular Monolith

A reference structure:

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

This structure illustrates a **modular monolith**: multiple features running in a single process/deployment while maintaining separate source code boundaries.

### 5.1. When Should You Have Subpackages?

Create subpackages when they express a meaningful group of responsibilities or help control visibility/imports. Do not create folders just so every class has its own directory.

For example, a small feature can use:

```text
enrollment/
  domain/
  application/
  adapter/
```

When the feature grows larger, you can split it into:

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

Do not start with 8 package levels when you only have 5 classes. Structure should support discoverability and restrict dependencies, not become a maintenance chore of its own.

## 6. Determining Ownership: Which Feature Owns Which Type?

An important question when organizing packages: **who is the owner of a concept?**

### 6.1. Domain Types Belong to the Feature That Owns the Rules

`Enrollment` has an enrollment lifecycle and rules, so it belongs to `enrollment.domain`. `Course` has publishing, scheduling, and capacity policies, so it belongs to `course.domain`.

Enrollment may hold `CourseId` as a reference. That does not mean it needs to import the entire `Course` aggregate or own Course policies.

### 6.2. Use Cases Belong to the Application Layer of the Feature Fulfilling the Goal

The “register for a course” use case modifies Enrollment state, so it belongs to `enrollment.application.usecase`. It may need facts from Course through an output port.

A use case does not necessarily live in the feature of every entity it reads. Determine ownership by the **business goal and the aggregate being coordinated**, then create explicit contracts for external capabilities.

### 6.3. Output Ports Belong to the Side Needing the Capability

If the Enrollment use case needs to read Course registration status, the interface can belong to `enrollment.application.port.out`:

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

The adapter can use the Course feature's repository/read model or a projection query. The Enrollment application does not need to import `CourseJpaRepository`.

### 6.4. Do Not Create a “Shared Interface” Just to Avoid Imports

If an interface expresses a need of Enrollment, let Enrollment own that port. Moving an interface into `shared` merely because both Course and Enrollment mention Course will blur ownership.

The shared kernel is suitable for concepts that are truly shared, stable, and have semantics agreed upon by the features. Not every DTO or enum with overlapping fields needs to move into shared.

## 7. Dependency Direction Inside a Feature

The Enrollment feature structure can have the following dependency directions:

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

The arrows represent **import/source dependencies**:

- Domain does not import application or adapters.
- Application imports domain and application contracts.
- Inbound adapters call input ports.
- Outbound adapters implement output ports.
- Configuration wires concrete classes.

In Java code, an interface and its implementation often reside in different packages. The implementation imports the interface; the interface does not import the implementation.

### 7.1. An Input Port Is Not a Controller Interface

An input port describes a use case that can be invoked:

```java
package com.acme.learning.enrollment.application.port.in;

public interface RegisterEnrollmentUseCase {
    RegisterEnrollmentResult execute(
        RegisterEnrollmentCommand command
    );
}
```

A REST controller, CLI, and queue consumer can all call the same input port. The input port does not contain `HttpServletRequest`, Spring Security principal, Kafka record, or command-line parser types.

### 7.2. An Output Port Is Not a Spring Data Repository

An output port describes a need of the use case:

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

The contract types used in the example are declared in application, with each public top-level type in its corresponding Java file:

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

`CourseRegistrationFacts` is declared in Section 14.2; the contracts above belong to application because the use case needs them and they do not depend on Spring Data/JPA.

`EnrollmentRepository` here is an application-owned contract. It does not extend `JpaRepository`, does not accept `Pageable`, and does not return `EnrollmentJpaEntity`.

The persistence adapter can use an internal Spring Data repository and then convert:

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

The persistence entity is a separate adapter type:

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

The Spring Data interface above is an adapter detail. Do not export it as a port for application.

## 8. Organizing the Domain Package: Keeping Models and Invariants Together

### 8.1. Entities and Value Objects

A simple domain model:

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

`EnrollmentId` is a Value Object; it has no knowledge of database columns, HTTP paths, or ORM annotations.

An entity:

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

This is illustrative code. A real domain might use dedicated `LearnerId`, `CourseId`, and `TenantId` types instead of strings to avoid passing the wrong ID. The entity keeps the `cancel()` behavior to protect state transitions, rather than letting the controller assign status directly.

### 8.2. Enums and Policies in the Same Feature

```java
package com.acme.learning.enrollment.domain;

public enum EnrollmentStatus {
    ACTIVE,
    CANCELLED,
    COMPLETED
}
```

`RegistrationPolicy` also belongs to the domain because it expresses enrollment rules, not a framework service:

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

Two policy data types are declared in the domain. They contain no transport types or persistence models:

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

If a record is solely a transport DTO used between an adapter and a use case, place it in the corresponding application/adapter package instead of the domain.

### 8.3. Package-Private in Java Is Scoped Strictly to the Exact Package

Java packages are not hierarchical namespaces in the sense of “parent package sees child package”. For example:

- `com.acme.enrollment.domain`
- `com.acme.enrollment.domain.policy`

are **two different packages**. A package-private class in `domain` cannot be accessed from `domain.policy` merely because the names share a prefix.

This affects how you hide constructors or helpers. You can:

- Keep classes that need package-private access in the same package.
- Use an intentionally small public API when crossing package boundaries.
- Use nested classes or appropriate factories.
- Avoid splitting into subpackages too early if doing so breaks encapsulation.

## 9. Application Package: Use Cases and Contracts

### 9.1. Place Commands/Results Close to the Input Port

```java
package com.acme.learning.enrollment.application.port.in;

public record RegisterEnrollmentCommand(
    String tenantId,
    String learnerId,
    String courseId
) {}
```

A result can use a sealed interface (Java 17+):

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

Command/result types are application contracts. Do not use Spring MVC responses, JPA entities, or driver exceptions as outputs of an input port.

### 9.2. Use Cases Implement Input Ports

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

This snippet focuses on packages and constructor dependencies. Production code needs a strong enough transaction/concurrency contract to protect quotas and uniqueness; for instance, multiple independent ports may need to be grouped into a Unit of Work if reads and writes must be atomically consistent.

### 9.3. Do Not Turn Application into a Generic “Service Package”

Putting every use case into a system-wide root `application.service` recreates the layer-based problem. Keep them inside the feature:

```text
enrollment/application/usecase/RegisterEnrollmentService.java
course/application/usecase/PublishCourseService.java
billing/application/usecase/CapturePaymentService.java
```

The `Service` suffix is not mandatory. You can name them `RegisterEnrollment`, `RegisterEnrollmentHandler`, or `RegisterEnrollmentUseCaseImpl` depending on convention. Names should reflect the role, avoiding a single `EnrollmentService` class containing every action of the feature.

## 10. Adapter Package: Distinguishing Inbound and Outbound

### 10.1. Inbound Adapter

An inbound adapter translates an external protocol into an input port call:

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

REST, queues, and CLIs are all **inbound** if they trigger use cases. They should not call persistence adapters directly.

Example controller:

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

This is a Spring MVC/Java 21 pattern matching switch example. In earlier Java versions, `instanceof` or an appropriate switch can be used. `tenantId` and `learnerId` must be populated into request attributes by verified authentication/tenant middleware, rather than taken from the body and trusted blindly.

### 10.2. Outbound Adapter

An outbound adapter implements an output port:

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

The persistence adapter imports application ports and domain types. It may import Spring Data/JPA because it resides on the outside.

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

`SpringDataEnrollmentRepository` is a persistence detail. It must not be imported in application use cases. The mapper converts persistence entities to contract/domain snapshots without passing JPA proxies across boundaries.

Because `EnrollmentConfiguration` lives in `adapter.configuration`, while the mapper and Spring Data repository live in `adapter.out.persistence`, the two types referenced in configuration signatures must be accessible from another package. Mapping methods can remain package-private since the adapter and mapper share the same package, but the mapper class and constructor need to be public if the root creates the instance directly:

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

The mapper only transforms data and contains no registration rules. The JPA entity must also satisfy the constructor/access requirements of the provider in use. In this example, the mapper is public because configuration in another package instantiates it; if the adapter manages the mapper internally within the same package, the class can be package-private.

### 10.3. Do Not Place Vendor Adapters in the Application Package

Do not place:

```text
enrollment/application/
  PostgresEnrollmentRepository.java
  KafkaEnrollmentConsumer.java
  StripePaymentGateway.java
```

These classes are implementation details belonging to adapters. If they reside in application, the source dependency direction is inverted even if interfaces exist in another package.

## 11. Configuration and Composition Root per Feature

Each feature can provide a configuration module to wire its own implementations; the application bootstrap root assembles the feature modules together.

Spring configuration example:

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

This is one way to configure Spring with explicit bean definitions. Constructor injection with component scanning can be used, provided you know which classes the framework instantiates and which annotations create dependencies.

This simplified example assumes beans for `CourseRegistrationView`, `Clock`, and `EnrollmentIdGenerator` are supplied by the Course feature configuration or shared infrastructure. In a real application, every constructor parameter needs a single matching implementation; if a bean is missing, startup should fail with a wiring error rather than silently creating an unsafe fallback.

### 11.1. The Composition Root Can Know Both Sides

Configuration is allowed to import:

- Application input ports/implementations.
- Domain policies.
- Outbound adapters.
- Spring configuration APIs.

This is the outer layer, so it can see concrete types. Domain and application must not import the configuration package in reverse.

### 11.2. One Configuration per Feature or One Shared Root?

You can use both:

```text
enrollment/adapter/configuration/EnrollmentConfiguration.java
course/adapter/configuration/CourseConfiguration.java
billing/adapter/configuration/BillingConfiguration.java

bootstrap/ApplicationConfiguration.java
bootstrap/LearningPlatformApplication.java
```

Feature configuration registers components belonging to the feature; application bootstrap enables those configurations and provides shared infrastructure such as datasource, clock, security, and metrics.

If framework-dependent configuration sits outside a feature adapter, it can live in `bootstrap` or `infrastructure`. What matters is that it does not become a dependency of domain or application.

## 12. Package-Private, Public, and Encapsulation in Java

Java provides four main access levels: `private`, package-private (no modifier), `protected`, and `public`. Choosing visibility is part of package design.

### 12.1. Use Package-Private to Hide Internal Implementations

For example, a mapper used only within the persistence package:

```java
package com.acme.learning.enrollment.adapter.out.persistence;

import com.acme.learning.enrollment.application.port.out.EnrollmentSnapshot;

final class EnrollmentRowMapper {
    EnrollmentSnapshot toSnapshot(EnrollmentJpaEntity row) {
        return new EnrollmentSnapshot(row.getId());
    }
}
```

If the mapper is only used within the persistence package and is not referenced by configuration in another package, omitting `public` restricts access to the same package. This prevents the mapper from becoming an API that other features can arbitrarily call. If composition/configuration in another package needs to create or reference that type, choose an intentional public API or place a factory in the same package; package-private does not cross package boundaries.

### 12.2. Subpackages Do Not Inherit Package-Private Access

The two packages:

```text
com.acme.learning.enrollment.adapter.out
com.acme.learning.enrollment.adapter.out.persistence
```

are two distinct packages. A package-private class in `adapter.out` cannot be accessed from `adapter.out.persistence`. Java has no “parent/child package” visibility.

Therefore, avoid splitting subpackages purely for directory depth without considering which classes need to communicate. If an API is needed between two packages, declare a small public contract or adjust the grouping.

### 12.3. Do Not Make Every Class Public Just for Wiring Convenience

If every class is `public`, packages lose the ability to express which parts are supported APIs and which are internal implementations. A good convention:

- Public: input/output ports, domain types needed across boundaries, adapters/configurations referenced by the composition root.
- Package-private: mappers, persistence helpers, query builders, internal factories not needed outside the package.
- Private: internal state and helper implementations within a class.

Specific rules depend on the module and language version; not every domain class has to be public if all callers live in the same package.

### 12.4. Package-Private Constructors and Factories

Constructors can be hidden to force object creation through factories:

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

In this example, package-private `reconstitute` can only be called from the same package. If a mapper in the adapter package needs to call it, this approach will not work. You can:

- Provide a controlled public factory in the domain.
- Use a persistence-specific factory contract if appropriate.
- Design the entity with a public static reconstitution method while keeping the constructor private.
- Accept a limited public API instead of misusing package-private across boundaries.

Do not sacrifice architecture merely to avoid a single `public` modifier.

## 13. Java Module System: Package Boundaries and Module Boundaries Differ

Java packages organize namespaces and visibility; **JPMS modules** (Java Platform Module System) can control which packages are exported and which module dependencies are required.

### 13.1. A Package Is Not a Module

A Maven/Gradle project can have hundreds of packages while still being a single Java module/classpath application. Conversely, a Java module can contain multiple packages.

- Package: type grouping, namespace, package-private access.
- JPMS module: package grouping, dependency declarations, exports/opens.
- Build module (Maven/Gradle): build/dependency/artifact unit; may or may not correspond to a JPMS module.

Do not conflate these three concepts.

### 13.2. When Should You Split JPMS Modules?

When you need export control, strong encapsulation, library boundaries, or have a large application with clear dependencies, you can split into:

```text
modules/
  enrollment-domain/
  enrollment-application/
  enrollment-adapter-persistence/
  enrollment-adapter-web/
  application-bootstrap/
```

However, there is no need to create five artifacts per feature from the start. Many modules make the build graph, test fixtures, and versioning more complex.

### 13.3. `module-info.java` Example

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

Actual framework/JDBC/JPA dependencies and `opens` directives must be added if the ORM requires reflection. The module descriptors above only illustrate module dependency direction, not a complete runnable configuration.

### 13.4. Export as Little as Possible

Do not export every package just so Spring or another feature can see classes. Export only the boundary packages; use targeted `opens` for reflection frameworks when needed. JPMS configuration must be tested at runtime because some frameworks require reflective access permissions.

## 14. Boundaries Between Features

Organizing by feature makes ownership clearer, but it does not mean a feature can arbitrarily import any package from another feature.

### 14.1. Communicate Through Contracts

Suppose Enrollment needs to know whether Course is open for registration. There are three common approaches:

1. Enrollment calls its own output port; the adapter reads Course data or calls the Course API.
2. A higher-level application workflow coordinates Enrollment and Course via input/output contracts.
3. If two concepts truly belong to the same bounded context/aggregate boundary, refactor ownership.

Avoid letting `enrollment.application` import `course.adapter.out.persistence.CourseJpaEntity` or `course.adapter.out.persistence.SpringDataCourseRepository`.

### 14.2. Do Not Share Persistence Entities Between Features

A JPA entity `CourseJpaEntity` should not become the exchange type between Enrollment and Course. Doing so couples both to the schema and lazy proxies.

Use a neutral contract/read model:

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

The Enrollment adapter can map from a database query projection or call the Course API. Application only needs the facts defined in the contract.

### 14.3. Do Not Overuse Events to Avoid Calling Interfaces

Events fit well when the consumer does not need a synchronous result and the workflow allows eventual consistency. If Enrollment needs to know immediately whether a Course exists and is open, publishing an event and waiting for a reply can make the system more complex than a query port.

Choose the interaction style based on semantics, not trends.

## 15. Shared Kernel and the Common Package

A `shared` package often starts out to “avoid duplication”. Over time, it ends up holding everything:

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

This package easily becomes a **dumping ground** and a source of system-wide coupling.

### 15.1. When Does a Type Deserve to Be in the Shared Kernel?

- It has a stable domain meaning understood identically across multiple features.
- It has clear ownership and someone responsible for changes.
- It does not pull frameworks or databases into inner layers.
- Impact on consumers can be evaluated when the type changes.
- It is not merely a few fields that happen to look structurally similar.

For example, `TenantId` or `Money` can belong to the shared kernel if they have truly shared semantics. A shared `Status` enum across Enrollment, Invoice, and Certificate is usually a bad idea because each feature has its own lifecycle.

### 15.2. Shared Infrastructure Differs from Shared Domain

You can have:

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

`shared.kernel` holds neutral concepts usable by the domain; `shared.infrastructure` holds outer implementations. Do not allow domain to import `shared.infrastructure` simply because both directories sit under `shared`.

### 15.3. Do Not Create a Generic Repository for Every Aggregate

A `GenericRepository<T, ID>` interface may suit a few technical operations, but if it forces every feature to use the same CRUD semantics, the domain language is lost.

`EnrollmentRepository` may need `findActive` and `save`; `InvoiceRepository` may need `findOutstanding` and `recordPayment`. Contracts should express specific needs.

## 16. Naming Conventions That Help Readers Predict Roles

Package and class names should answer “what is this?” rather than “what did the author feel like calling it?”.

| Role | Suggested Name | Example |
| --- | --- | --- |
| Domain entity | Business noun | `Enrollment` |
| Value Object | Meaningful value noun | `EnrollmentId`, `Money` |
| Domain policy/service | Business rule | `RegistrationPolicy` |
| Input port | Action/use case | `RegisterEnrollmentUseCase` |
| Command | Use-case request data | `RegisterEnrollmentCommand` |
| Output port | Capability needed from outside | `EnrollmentRepository`, `CourseRegistrationView` |
| Use case implementation | Action name + role | `RegisterEnrollmentService` |
| Inbound adapter | Protocol + feature | `EnrollmentController` |
| Outbound adapter | Technology + capability | `JpaEnrollmentRepositoryAdapter` |
| Persistence model | Clear persistence suffix | `EnrollmentJpaEntity` |
| Mapper | Names both mapping sides | `EnrollmentMapper` |
| Configuration | Feature + configuration | `EnrollmentConfiguration` |

There is no single mandatory suffix for every codebase. Agree on a consistent convention and avoid vague names like `Manager`, `Helper`, or `Processor` when they do not express responsibility.

## 17. Spring Boot: Organizing Packages Without Letting Component Scan Dictate Architecture

Spring Boot typically component-scans downward from the package containing `@SpringBootApplication`. This is convenient, but it can inadvertently register classes or create unintended dependencies.

### 17.1. Place the Main Class at a Sensible Root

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

Placing the main class at the root package allows scanning sub-features. However, component scanning is not an architecture rule. A scanned class does not automatically have the right dependency direction.

### 17.2. Explicit Constructor Injection

```java
@RestController
public class EnrollmentController {
    private final RegisterEnrollmentUseCase register;

    public EnrollmentController(RegisterEnrollmentUseCase register) {
        this.register = register;
    }
}
```

Spring creates the controller and injects the input port implementation. If no matching bean exists, startup fails; that is a wiring error that should be caught at startup.

### 17.3. Framework Annotations in Application: Weigh the Trade-off

Some projects put `@Service` on use-case implementations. This makes component scanning convenient, but causes application source code to import Spring annotations.

Two options:

- **Explicit configuration:** application classes are plain Java; outer configuration declares `@Bean`. Framework dependencies stay in adapters/bootstrap.
- **Annotation-based application:** use cases have `@Service` or `@Transactional`. Easy wiring, but application has a compile-time dependency on the framework.

If the goal is a framework-independent core, prefer explicit configuration. If choosing annotations in application as an intentional trade-off, recognize that the boundary has accepted that coupling and protect the domain with other rules. Do not call an architecture “framework-free” when source code still imports the framework.

### 17.4. Transaction Annotations Can Be Placed at the Wrong Boundary

`@Transactional` on application use cases often couples application to Spring transaction semantics. It can be replaced by an output port like `RegistrationUnitOfWork` with an adapter implementing the transaction. If using Spring transaction annotations, treat that as an intentional architectural decision and test rollback/commit behavior.

## 18. Organizing Test Packages to Match Production Code

The test structure can mirror features and responsibilities:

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

### 18.1. Domain Tests

Test entities/policies in plain Java, without a Spring context or database:

- Enrollment can only be canceled when ACTIVE.
- Policy rejects when the course has already started.
- Capacity is not exceeded according to facts.
- Value Objects reject invalid values.

### 18.2. Application Tests

Use fake output ports:

- Port returns course not found -> result is not found.
- Port returns an existing ACTIVE enrollment -> already registered.
- Transaction/save succeeds -> created.
- Adapter port throws an error -> use case does not falsely report success.

Do not mock private methods or framework internals; fake the application's public contracts.

### 18.3. Adapter Tests

- Controller maps requests/responses and authentication context correctly.
- Persistence mapper converts row <-> domain snapshot.
- SQL adapter enforces tenant scope, uniqueness, and transactions.
- HTTP adapter maps status/payload/errors correctly.
- Queue consumer validates schema and deduplicates.

### 18.4. Architecture Tests

You can use ArchUnit or other import rules to verify:

```java
// Illustrative ArchUnit example.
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

Exact syntax and rules depend on the ArchUnit version. Write dedicated rules per feature and dependency direction, avoiding rules so broad that they forbid permitted shared kernel types.

## 19. Preventing Package Cycles and Cross-Feature Dependencies

### 19.1. Package Cycles Indicate Unclear Ownership

Example:

```text
enrollment.application → course.application
course.application → enrollment.application
```

Two features may own a shared workflow or both need an abstraction that has not yet been defined.

How to resolve:

1. Identify which use case owns the ultimate goal.
2. Move coordination into the appropriate application workflow.
3. Have the other feature provide a clear contract/capability.
4. If asynchronous integration is needed, use events with clear semantics and versioning.
5. Avoid creating a `CommonService` just to break an import cycle.

### 19.2. Package Cycles Differ from Runtime Call Cycles

Two services can call each other at runtime in a valid workflow without creating a source import cycle if both depend on inner ports/contracts. However, runtime recursion or cyclic orchestration can still be a business logic issue; the dependency rule alone does not resolve logic loops.

### 19.3. Use Detection Tools

You can use:

- ArchUnit to check package/class dependencies.
- `jdeps` to inspect class/module-level dependencies.
- Maven/Gradle build module graphs.
- IDE dependency analysis.
- Rules forbidding imports of adapter packages from application/domain.

Put checks into CI so package structure does not rely solely on reviewer memory.

## 20. From Layer-Based to Feature-First Packages: Step-by-Step Migration

You do not need to move hundreds of classes in a single PR. You can migrate one well-bounded feature at a time.

### Step 1: Pick a Vertical Slice

For example, starting with Enrollment, identify:

- Which controller serves the use case.
- Which service/use case holds the logic.
- Which repository performs reads/writes.
- Which entities/DTOs belong to the business logic.
- Which adapter/framework dependencies are leaking into application.

### Step 2: Define Input/Output Contracts

Create `RegisterEnrollmentUseCase` and output ports based on actual needs. Do not change endpoint semantics in the same step unless necessary.

### Step 3: Move the Domain Model

Separate domain entities/value objects from JPA models. If the current entity has annotations, you can create a plain domain class and a mapper in the adapter.

### Step 4: Create the Persistence Adapter

The adapter implements the output port and uses Spring Data/JPA internally. Keep the repository interface application-owned; do not let the use case import Spring Data types.

### Step 5: Switch the Controller to the Input Port

The controller only accepts commands and maps results. Remove direct dependencies on infrastructure repositories/services once no longer needed.

### Step 6: Wire in Configuration

Use constructor injection/`@Bean` or existing wiring, ensuring concrete implementations are selected in the outer layer.

### Step 7: Add Architecture Tests

Once the feature works, add rules preventing reversed dependencies so the new structure cannot regress.

### Step 8: Repeat with the Next Feature

Only move code into shared after proving shared semantics exist; do not move all “common” classes at once.

## 21. Before and After Package Tree Example

### Before: Technical Layers as the Main Axis

```text
com.acme.learning.controller
com.acme.learning.service
com.acme.learning.repository
com.acme.learning.entity
com.acme.learning.dto
com.acme.learning.config
```

### After: Feature + Boundaries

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

### When Are Layer-Based Packages Still Reasonable?

- Very small applications with a single bounded context and few use cases.
- Classes truly share a common lifecycle/ownership by layer.
- The team has sufficiently clear conventions and dependency checks.
- Feature-first organization would create many empty packages without improving understandability.

Do not apply templates mechanically. **A good structure is one that localizes changes, controls dependencies, and makes code fast to find**, not the structure with the most folders.

## 22. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| A single `service` package for the entire system | Loses feature cohesion, hard to find ownership | Group use cases into their corresponding features |
| A feature package mixing controller/JPA/domain | Dependency direction is obscured | Separate domain/application/adapter |
| Application imports JPA entities | Core depends on persistence schema | Keep mappers and persistence DTOs in adapter |
| Feature imports another feature's adapter | Cross-infrastructure coupling | Use ports/read contracts or integration events |
| `common` package holds everything | Changing one type impacts the whole system | Small shared kernel with clear ownership |
| Generic repository forces CRUD on every feature | Domain language is lost | Ports tailored to use case/capability |
| Making every class public | No internal API boundary | Intentional package-private/private access |
| Creating overly deep subpackages | Hard to find types, breaks package-private | Only split for cohesion/visibility reasons |
| Using package names as module security | Misunderstanding protection level | Use JPMS/build modules or architecture tests |
| Spring annotations leaking into domain | Framework dependency in core | Pure domain, outer wiring |
| Controller calls repository directly | Bypasses use case | Controller calls input port |
| Shared entity across multiple features | Couples persistence models and lifecycles | Share appropriate IDs/value contracts |
| Dependency cycles between features | Unclear ownership and orchestration | Coordinator/port/event or refactor boundaries |
| Relying on convention alone without tests | Structure silently degrades | ArchUnit/import rules in CI |
| Splitting into microservices just for package boundaries | Unnecessary network/ops overhead | Modular monolith with source boundaries first |

## 23. Package Design Checklist for a New Feature

Before adding a class, ask yourself:

- **Is the feature owner clear?** Does the class belong to Enrollment, Course, Billing, or the shared kernel?
- **Is the domain pure?** Do entities/policies avoid importing Spring, JPA, HTTP, or messaging frameworks?
- **Are use cases in application?** Do controllers avoid holding business workflows?
- **Are input ports clear?** Do inbound adapters only need to know the use-case contract?
- **Do output ports belong to the needing side?** Are interfaces owned by application and describing capabilities?
- **Are implementations in adapters?** Do SQL, HTTP clients, filesystem, and broker SDKs stay on the outside?
- **Are cross-feature contracts clear?** Do you avoid importing another feature's JPA entities/repositories?
- **Is visibility appropriate?** Is the public API small, with helpers/mappers package-private where possible?
- **Is the shared kernel truly shared?** Are you avoiding a common package as a catch-all for unplaced code?
- **Are package cycles checked?** Are there dependency rules in CI?
- **Is the Composition Root easy to locate?** Are concrete adapters wired in bootstrap/configuration?
- **Do tests reflect boundaries?** Are domain/application tests framework-free; do adapter tests verify technology?
- **Is the structure just enough?** Are you avoiding empty packages or build modules created only to match a diagram?

## 24. Practical Exercises

### Exercise 1 — Classify Classes by Feature and Responsibility

A system has the following classes:

`EnrollmentController`, `RegisterEnrollmentService`, `EnrollmentJpaEntity`, `EnrollmentMapper`, `RegistrationPolicy`, `CourseController`, `CourseJpaEntity`, `PaymentGatewayAdapter`, `IssueCertificateUseCase`.

Place each class into a feature-first + Clean Architecture package tree. Explain why `EnrollmentJpaEntity` does not belong in domain and `PaymentGatewayAdapter` does not belong in application.

### Exercise 2 — Splitting a Shared Service Package

The codebase currently has `com.acme.learning.service` containing 40 classes. Pick 5 classes and identify their feature owners. Propose how to migrate one vertical slice at a time, ensuring old imports can be updated without changing out-of-scope public APIs.

### Exercise 3 — Determining Output Port Ownership

Enrollment needs to know whether Course is open for registration. Course has a `CourseJpaRepository`. Design a port on the Enrollment side, an adapter executing the query or calling the Course API, and explain why Enrollment application does not import the Spring Data repository.

### Exercise 4 — Java Visibility

An `EnrollmentMapper` is used only inside the persistence package. Choose the appropriate access modifier. If a mapper in `adapter.out.persistence` needs to call a package-private factory in `domain`, why is it inaccessible? Propose three solutions and their trade-offs.

### Exercise 5 — Detecting Dependency Cycles

You discover `enrollment.application` imports `course.application`, and `course.application` imports `enrollment.application`. Draw the source graph, identify the use-case owner, and propose a coordinator or port to eliminate the cycle.

### Exercise 6 — Spring Wiring

Create an `EnrollmentConfiguration` declaring beans for policy, use case, and persistence adapter. Identify which annotations/packages are allowed to import Spring. If the use case has `@Service`, what framework dependency is added to application?

### Exercise 7 — Shared Kernel

Three features have enums named `Status` with different values. Should one enum be moved into `shared.kernel`? Determine when a `TenantId` or `Money` has sufficiently stable shared semantics to be shared.

### Exercise 8 — Architecture Tests

Write an ArchUnit rule forbidding `..domain..` from depending on `..adapter..`, Spring, and JPA; add a rule forbidding `..application..` from depending on `..adapter..`. Explain why these must run in CI.

### Exercise 9 — Choosing JPMS

A modular monolith has 12 features and many packages. Distinguish between packages, Maven modules, and JPMS modules. When should you split real artifacts/modules, and when are packages + ArchUnit enough?

### Exercise 10 — Migration

A course registration endpoint currently calls a service directly, and the service calls a JPA repository. Plan the transition to input port, output port, and persistence adapter in 3 small PRs. State which tests prove behavior is unchanged and dependencies are correct.

### Self-Check Questions

1. **Does feature-first replace responsibility boundaries?** No; features organize at the top level, while boundaries control responsibilities inside.
2. **Do `domain` and `domain.policy` packages share package-private visibility?** No; they are two distinct Java packages.
3. **Should output ports live in adapter or application?** Application owns the contract; adapter implements it.
4. **Can a controller call a JPA repository directly?** Not if the use case requires orchestration/business policy; the controller calls an input port.
5. **Can two features share a domain type?** Yes, when semantics and ownership are truly shared, though ORM entities should not be shared.
6. **Is the shared kernel a general utility package?** No; it only holds controlled shared domain concepts.
7. **Are packages a strong security boundary?** No; use Java visibility, JPMS/build modules, and architecture tests as needed.
8. **Does Spring component scan guarantee the Dependency Rule?** No; it only discovers and instantiates beans.
9. **Does every feature need a Maven module?** No; package boundaries can be sufficient for a modular monolith.
10. **Do architecture tests replace code reviews?** No; they automate part of structural enforcement, not full semantic evaluation.

**Conclusion:** Organizing packages by **business feature combined with responsibility boundaries** makes a Java codebase both easy to navigate by change target and faithful to Clean Architecture. Features group changes that move together; domain and application hold policies and contracts; adapters hold frameworks and technology; the Composition Root wires concrete implementations. Use visibility, module boundaries, and architecture tests to protect dependency direction. When packages reflect ownership and responsibility rather than just file types, a system can evolve into a modular monolith without prematurely splitting into microservices, while preserving the **Dependency Rule**.
