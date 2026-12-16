# Checking Dependency Direction, Port Ownership, and Violation Detection

## 1. Objective of an Architecture Review

Having packages named `domain`, `application`, `adapters`, and `infrastructure` does not guarantee compliance with Clean Architecture. Folder names only describe how code is grouped; what must be reviewed are the **actual dependencies in source code**: which class imports, holds references to, inherits from, or accepts types from which other class.

A review must answer three questions:

1. **Is the dependency direction correct?** Are domain and application independent of frameworks, databases, and adapters?
2. **Who owns the ports?** Do contracts live in the policy layer that needs the capability, or are they placed in adapters/frameworks?
3. **Are violations detected automatically?** Are the rules enforced as architecture tests running in CI, or do they exist only in documentation?

Clean Architecture does not forbid all outward dependencies across the entire program. Adapters and the composition root must know concrete technologies. The core rule is that source-code dependencies of business policies point inward; outer layers implement contracts owned by inner layers.

## 2. Distinguishing Runtime Call Flow from Source-Code Dependency Direction

When a learner registers for a course, the runtime execution flow may go from the controller out to the database:

```mermaid
sequenceDiagram
    participant Web as Web Controller
    participant UC as RegisterCourse Use Case
    participant Port as CourseRepository Port
    participant Adapter as JDBC Adapter
    participant DB as Database
    Web->>UC: register(command)
    UC->>Port: findById(courseId)
    Note over Port,Adapter: Runtime dispatch via interface
    Port->>Adapter: implementation is invoked
    Adapter->>DB: SELECT / INSERT
    DB-->>Adapter: row
    Adapter-->>UC: Domain model
    UC-->>Web: Result
```

The runtime call flow goes outward to access the database. Yet source-code dependencies still point inward:

- The controller imports the application's input port.
- The use case imports the output port and domain model.
- The JDBC adapter imports the output port to implement the interface.
- The composition root knows both the use case and the adapter to wire the object graph.

Do not use runtime call diagrams to infer dependency direction. Inspect imports, type signatures, annotations, inheritance, and wiring configuration.

## 3. Defining Layers and Package Boundaries

Example package layout for the course registration capability:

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

Expected dependency directions:

| Component | May Depend On | Must Not Depend On |
| --- | --- | --- |
| Domain | Required foundational libraries, domain types in the same layer | Application, adapters, frameworks, databases |
| Application | Domain and ports owned by application | Concrete adapters, bootstrap, web/persistence frameworks |
| Inbound adapter | Input ports, adapter request/response types, communication frameworks | Concrete outbound adapters |
| Outbound adapter | Output ports, domain models, infrastructure drivers/frameworks | Inbound adapters |
| Bootstrap/composition root | Application, concrete adapters, configuration frameworks | No policy class may call back into bootstrap |

This table is a sample policy. If the system adds modules such as reporting or messaging, define their placement using the same principles rather than relaxing every package boundary for convenience.

## 4. Reviewing Input Port and Output Port Ownership

A port is a contract at the boundary of a policy. Ownership should belong to the side that needs the contract, not the technology implementing it.

### 4.1. Input Port: Application Publishes the Use Case Action

Inbound adapters need to trigger the course registration action. Therefore, the application layer defines the input port:

```java
// application/port/in/RegisterCourseUseCase.java
package com.acme.learning.application.port.in;

public interface RegisterCourseUseCase {
    RegistrationResult register(RegisterCourseCommand command);
}
```

The controller depends on the input port:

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

`HttpResponse`, `RegisterCourseRequest`, and `CourseController` belong to the web adapter example; they do not appear in the input port signature. A CLI or message consumer can invoke the same port without depending on the controller.

### 4.2. Output Port: Application Defines the Capability It Needs

The use case needs to read and save `Course`. The contract belongs to the application layer because the application decides which operations are needed:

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

The persistence adapter implements the contract:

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

`SpringDataCourseRepository`, `CourseJpaEntity`, and `CourseMapper` reside in the adapter package. The application layer does not import those types and never leaks JPA entities outward.

### 4.3. Do Not Place Ports by Habit

Not every repository interface must reside in the domain layer. Place the contract on the consuming side:

- If a use case needs to persist an aggregate, the output port typically belongs to the application layer.
- If a domain policy genuinely needs an abstraction to execute a domain rule, assess whether the contract belongs in domain or application; avoid letting the domain call databases or networks directly.
- If an interface is simply an API generated by Spring Data for the adapter to use, it belongs in the persistence adapter, not as an application port.

A red flag is when the application layer defines a port that returns Spring Data's `Page`, `EntityManager`, `HttpServletRequest`, or a JPA entity. At that point, technology has leaked through the contract.

## 5. Checking Dependency Leakage Through Type Signatures

Reviews must look beyond direct imports inside method bodies. Frameworks can leak into inner layers via:

- Fields or constructor parameters.
- Return types, parameter types, or generic types.
- Superclasses, implemented interfaces, or annotations.
- Exceptions thrown across the application boundary.
- Adapter static helpers or constants.

Inappropriate example in the application layer:

```java
// Wrong: application port exposes persistence framework types.
public interface CourseRepository {
    org.springframework.data.domain.Page<CourseJpaEntity> search(
            org.springframework.data.domain.Pageable pageable);
}
```

This design forces application callers to know about Spring Data and persistence entities. Replace it with a neutral contract:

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

The adapter translates `Pageable`/`Page` to application types. If pagination is genuinely a business concept, name and define its semantics in business terms; if it is purely a presentation mechanism, let the web adapter handle it.

## 6. The Composition Root Is Allowed to Know Concrete Details

The composition root creates and wires the object graph. It may depend on both application ports and concrete adapters:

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

In this configuration, the composition root creates the JDBC/JPA adapter and wires its interface into the use case. For an in-memory adapter, an alternative bean can be declared under a different profile; ensure each environment selects exactly one `CourseRepository` bean. Never let the use case inspect the environment and instantiate adapters itself.

The use case implementation also accepts only the port:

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

`RegistrationResult` and `RegisterCourseCommand` are application types. Full business details are omitted because the goal of this snippet is to inspect the use case's dependency types.

Bootstrap may directly depend on concrete adapters when instantiating them manually. This is a deliberate exception at the outermost layer, not an excuse to let the application layer import adapters.

## 7. Dependency Direction Review Process

Follow this sequence to find root causes rather than merely counting interfaces:

1. Identify the actual packages/modules for domain, application, inbound adapters, outbound adapters, and bootstrap.
2. Inspect imports, constructors, fields, method signatures, annotations, and inheritance in domain/application.
3. Find any references from application/domain to adapter or framework packages.
4. Verify input ports reside in application and inbound adapters invoke those ports.
5. Verify output ports reside on the consuming policy side; adapters implement those interfaces.
6. Verify application ports use only domain/application types and do not expose ORM/web/driver types.
7. Verify inbound and outbound adapters do not depend directly on each other.
8. Verify the composition root is where concrete implementations are wired.
9. Search for dependency cycles across features, packages, or modules.
10. Confirm that key rules are enforced automatically in build/CI.

Inspect both the compile-time dependency graph and runtime configuration. Spring component scanning or reflection can create wiring relationships not fully visible via imports; static architecture tests should be complemented by startup/configuration tests where risk exists.

## 8. Automating Rules with ArchUnit

ArchUnit reads compiled Java bytecode to check dependencies across packages, classes, and layers. Add ArchUnit's JUnit 5 dependency to test scope using your project-approved version:

```gradle
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:<project-approved-version>")
}
```

Do not use a version placeholder in a real build; replace it with the version centrally managed in your version catalog or dependency management.

### 8.1. Layer Rules

The following example assumes the root package is `com.acme.learning`:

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

This is the import header of the file; the rules below are fields/methods within the same `ArchitectureRulesTest` class.

You can define layers and allowed access directions:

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

This rule detects cases such as application importing `JpaCourseRepositoryAdapter` or domain importing application. Bootstrap is allowed to know the layers for wiring; other layers must not depend on bootstrap.

### 8.2. Prohibiting Frameworks from Leaking into Domain and Application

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

Adjust the package list to match the actual tech stack. Do not mechanically ban every external library: domain/application may still use pure Java libraries or utilities that do not leak framework boundaries. What must be protected is keeping policies free of delivery and persistence technologies.

### 8.3. Prohibiting Cross-Adapter Dependencies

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

If a web controller needs to send a message, the controller should invoke an input port/use case; the use case invokes a messaging output port. The controller must not import a Kafka producer adapter to bypass the application boundary.

### 8.4. Checking Port Ownership and Implementation

For critical ports, verify the exact package and implementing class:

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

This checks the packages of two specific contracts and verifies the adapter implements the output port. With many ports, you can create conventions or test against a list of critical contracts; avoid relying solely on class name suffixes so renaming does not strip protection.

### 8.5. Detecting Package Cycles

```java
@ArchTest
static final ArchRule feature_slices_are_free_of_cycles =
        slices()
                .matching("com.acme.learning.(*)..")
                .should().beFreeOfCycles();
```

Cycles between features are usually a sign of unclear ownership or a shared package containing logic belonging to multiple capabilities. Extract a stable contract or move orchestration up to the application layer instead of adding reverse imports as a quick fix.

The ArchUnit snippets above are continuations of the same test class. Place the static `assertEquals` import at the top of the file and keep `CourseRepository`/`RegisterCourseUseCase` in the test imports. In real projects, run these tests regularly with the test suite so architectural errors are caught immediately on pull requests.

## 9. Verifying via Build-Time Module Boundaries

ArchUnit checks bytecode dependencies, whereas build modules can prevent invalid dependencies at compile time. In a modular monolith, you can separate Gradle/Maven modules:

| Module | Allowed Dependencies |
| --- | --- |
| `domain` | Does not depend on application/infrastructure modules |
| `application` | `domain` |
| `adapter-web` | `application`, `domain`, and web framework |
| `adapter-jdbc` | `application`, `domain`, and persistence framework |
| `bootstrap` | `application`, adapters, and runtime framework |

Example module relationships:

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

In Gradle, declaring dependencies in this direction lets the compiler reject imports of adapters from `application` when `application` does not declare a dependency on those modules. Do not create a reverse dependency just to reuse a DTO or helper; move the neutral type to the module that properly owns the contract.

## 10. Reading Architecture Test Results and Resolving Violations

When a rule fails, do not simply add an exception to the test. Determine:

1. Which type is the dependency, and is it used in a field, constructor, method, or annotation?
2. Which class owns the policy, and which class merely implements the technology?
3. Can the concrete dependency be replaced by a port owned by the consumer?
4. Is an adapter returning a framework model across the boundary?
5. Is that dependency valid wiring in bootstrap, or has logic leaked into an inner layer?

Example violation:

```java
// Wrong: application knows the concrete adapter.
package com.acme.learning.application.service;

import com.acme.learning.adapters.out.persistence.JpaCourseRepositoryAdapter;

public final class RegisterCourseService {
    private final JpaCourseRepositoryAdapter repository;
}
```

Fix by depending on the output port:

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

After fixing, the bootstrap/DI container wires `JpaCourseRepositoryAdapter` to `CourseRepository`. Use-case tests can inject a fake repository; architecture rules prevent dependencies on adapters from returning.

Do not weaken rules by allowing the entire application layer to access the infrastructure package. If a legitimate exception exists, scope it to the exact class/package and record the reason, owner, and review conditions.

## 11. Limitations of Static Architecture Tests

ArchUnit and module boundaries are very useful, but they do not catch everything:

- Reflection, service loaders, dependency injection, and runtime configuration can create relationships not visible through imports.
- A port may reside in the right package while its contract still exposes framework types or is overly broad.
- An adapter may implement an interface correctly yet map semantics incorrectly.
- A class may have valid dependencies yet still hold too many responsibilities.
- Naming/package rules can pass even when code fails to express proper policy ownership.

Therefore, combine static rules with contract reviews, adapter contract tests, integration tests, and startup wiring checks. Architecture tests verify dependency structure; behavior tests verify that implementations fulfill their contracts.

## 12. Pull Request Review Checklist

Before approving an architectural change, check:

- [ ] Domain does not import application, adapters, web, ORM, or database drivers.
- [ ] Application depends only on domain and approved foundational libraries.
- [ ] Input ports are owned by application; inbound adapters call through input ports.
- [ ] Output ports are owned by the consuming policy; outer adapters implement those ports.
- [ ] Ports use domain/application types and do not expose framework types.
- [ ] Inbound and outbound adapters do not depend directly on each other.
- [ ] Concrete adapters are selected and wired only in the composition root.
- [ ] No package/module cycles are introduced.
- [ ] Architecture tests run in CI and produce clear failure messages.
- [ ] Any exceptions have narrow scope, clear justification, and an assigned owner.

## 13. Conclusion

Clean Architecture reviews must be grounded in actual dependencies, not package names or runtime diagrams. Domain and application keep policies on the inside; input/output ports belong to the side needing the contract; adapters depend on ports to implement technology; the composition root wires concrete implementations on the outside.

Combining import/type-signature reviews with ArchUnit layer rules, port ownership tests, cycle detection, and build module boundaries turns the Dependency Rule into a repeatable check. Static tests must be paired with contract/integration tests and semantic reviews to ensure both structure and behavior are sound.

**Self-assessment question:** If you swap the Spring Data adapter for another adapter, which packages need to change? If the answer includes domain or application policies, trace imports and type signatures to locate the misdirected dependency and add an architecture test to prevent the violation from returning.
