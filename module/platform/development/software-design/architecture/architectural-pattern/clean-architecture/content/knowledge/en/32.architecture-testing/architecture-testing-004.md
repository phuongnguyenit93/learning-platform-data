# Verifying Port Placement, Implementations, and Allowed Public APIs

## 1. Why Is Architecture Testing Needed?

Unit tests can prove that a use case returns the right result, but they will not automatically detect when a domain class starts importing Spring, a controller calls a JDBC repository directly, or an implementation is misplaced into an application package.

Those are **dependency structure** errors. They may not cause business tests to fail immediately, yet they gradually erode the ability to swap frameworks, databases, or user interfaces.

Architecture tests turn design rules into automated checks. With Clean Architecture, at least three things need protection:

1. **Placement:** ports belong in the application; implementations belong in outer adapters.
2. **Dependency direction:** domain/application do not depend on adapters, frameworks, or the composition root.
3. **Public surface:** only expose necessary contracts; do not accidentally turn implementations, ORM models, or SDK types into public APIs.

This lesson belongs to the **Architecture Testing** chapter of module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. The module applies Clean Architecture to separate business policy from UI, databases, and frameworks under the **Dependency Rule**, while designing entities, use cases, boundaries, adapters, composition roots, and dependency tests.

After this lesson, you will be able to define package rules, verify port and implementation placement with ArchUnit, restrict public APIs via module/package boundaries, and run those rules in CI.

## 2. Starting from a Clear Package Contract

An example structure:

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

Meaning of each area:

| Package | What does it contain? | Allowed to depend on |
| --- | --- | --- |
| `domain..` | Entities, Value Objects, domain policies | JDK and same-layer domain |
| `application.port.in..` | Input ports/use case contracts | Domain |
| `application.port.out..` | Output ports required by use cases | Domain |
| `application.usecase..` | Business orchestration | Domain and application ports |
| `adapter.in..` | Controllers, consumers, CLI mappers | Input ports and required contracts |
| `adapter.out..` | JDBC, ORM, HTTP clients, caches, brokers | Output ports and corresponding SDKs/frameworks |
| `bootstrap..` | Composition Root, wiring | Application and adapter implementations |

The Dependency Rule governs source code dependency direction: adapters can implement output ports owned by the application; the application does not import adapter implementations. The Composition Root is the place that knows both sides to wire them together.

## 3. Ports in Application, Implementations in Adapters

Example output port:

```java
// application/port/out/EnrollmentRepository.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.model.Enrollment;

public interface EnrollmentRepository {
    void save(Enrollment enrollment);
}
```

JDBC implementation in the outer ring:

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

The application only knows the `EnrollmentRepository` interface. Only the adapter knows `JdbcTemplate` and SQL. If switching to MongoDB, a new adapter can implement the same port; use cases do not need to import the new repository type.

Do not place the port interface in the JDBC package simply because the first implementation uses JDBC. A port's name and placement express an application need, not storage technology.

## 4. Using ArchUnit to Verify the Dependency Rule

ArchUnit reads compiled bytecode and checks package/class dependencies. With JUnit 5, add the test dependency:

```gradle
testImplementation("com.tngtech.archunit:archunit-junit5:1.4.1")
```

Example architecture test:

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

`DoNotIncludeTests` prevents fakes/test fixtures from being counted as production implementations when checking port placement. The interface placement rule verifies that `EnrollmentRepository` resides in application; the implementation rule verifies that classes implementing the port reside in the persistence adapter.

If the project uses different packages, update the patterns to match the real packages. A rule with a wrong pattern might pass without checking any classes; therefore, inspect the ArchUnit report to confirm rules are actually applied.

## 5. Checking Input Port and Inbound Adapter Placement

An input port is the contract called by an inbound adapter. For example:

```java
// application/port/in/RegisterCourse.java
package com.acme.learning.application.port.in;

public interface RegisterCourse {
    RegisterResult execute(RegisterCourseCommand command);
}
```

Two contracts placed in the same input port package, each type in its own file:

```java
package com.acme.learning.application.port.in;

public record RegisterCourseCommand(String courseId) {}
```

```java
package com.acme.learning.application.port.in;

public record RegisterResult(String courseId) {}
```

The use case implements the input port:

```java
// application/usecase/RegisterCourseService.java
package com.acme.learning.application.usecase;

import com.acme.learning.application.port.in.RegisterCourse;
import com.acme.learning.application.port.in.RegisterCourseCommand;
import com.acme.learning.application.port.in.RegisterResult;

public final class RegisterCourseService implements RegisterCourse {
    @Override
    public RegisterResult execute(RegisterCourseCommand command) {
        // Abbreviated example: real implementation orchestrates domain and output ports.
        return new RegisterResult(command.courseId());
    }
}
```

The controller only calls the input port:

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

Request and response are separate DTOs belonging to the inbound adapter, each record in its own file:

```java
package com.acme.learning.adapter.in.web;

public record RegisterCourseRequest(String courseId) {}
```

```java
package com.acme.learning.adapter.in.web;

public record RegisterCourseResponse(String courseId, String status) {}
```

Additional rules can be added for input ports:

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

Place these fields inside the architecture test class from the previous section. The use case body in the example is abbreviated to highlight class placement and dependencies; a real implementation orchestrates the domain together with the required output ports.

## 6. Controlling Which APIs Are Allowed to Be Public

Distinguish three concepts:

- **Java public:** a class/method accessible from other packages within the module/classpath scope.
- **Java module export:** a package permitted by JPMS to be accessed by other modules.
- **HTTP API:** endpoints and request/response contracts consumed by external clients.

A class with the `public` modifier does not automatically become an HTTP endpoint. Conversely, a controller may be a public class for framework instantiation, while the actual external API is determined by routes, methods, authentication, and DTOs.

For projects using JPMS, `module-info.java` acts as an explicit allowlist for the Java module API:

```java
module com.acme.learning.core {
    exports com.acme.learning.application.port.in;

    // In a multi-module setup, only the persistence adapter may use this port.
    exports com.acme.learning.application.port.out
        to com.acme.learning.persistence;
    // The adapter needs domain types appearing in the output port signature.
    exports com.acme.learning.domain.model
        to com.acme.learning.persistence;
}
```

In a multi-module example, input ports are the API for inbound modules; output ports and domain types in their signatures are exported restrictively to the persistence module. If all packages reside in the same JPMS module, there is no need to export output ports just for adapters inside the same module. Do not export `adapter..` or `bootstrap..` packages. If reflective access is required for a framework, `opens` is a separate reflection permission; do not use `opens` as a substitute for API export decisions.

For HTTP, keep request/response DTOs inside the inbound adapter. Do not directly return ORM entities, persistence rows, or SDK responses externally. The controller converts DTOs into commands/input ports and converts use case results into response DTOs.

You can check that the web adapter does not depend on persistence implementations:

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

These rules keep HTTP APIs separate from database schemas and SDKs. If the project does not use JPMS, maintain an allowlist of publicly permitted API packages in architecture tests and keep implementations/helpers in internal packages with the minimum required visibility.

## 7. Verifying That Rules Actually Catch Violations

A passing architecture test does not automatically prove the rule is right. Verify rules with a controlled violation in a test fixture or separate experimental package:

| Simulated violation | Rule that must fail |
| --- | --- |
| Domain imports `JdbcTemplate` | `domain_does_not_depend_on_outer_layers` |
| Use case imports `RestController` | `application_does_not_depend_on_adapters_or_frameworks` |
| `EnrollmentRepository` moved to persistence package | `enrollment_repository_port_is_in_application` |
| JDBC implementation placed in application | `enrollment_repository_implementations_are_adapters` |
| Controller calls JDBC repository directly | `inbound_adapters_do_not_call_outbound_adapters` |
| Public helper placed in `adapter...internal` | `adapter_internal_types_are_not_public` |
| Web DTO imports JPA entity | `web_dtos_do_not_depend_on_orm_types` |

There is no need to keep violating code in production to verify this. You can create architecture fixtures in the test source set and use ArchUnit's `ClassFileImporter` to import the fixture separately. Or temporarily add an incorrect dependency in a test branch, confirm the test turns red, and remove the change.

## 8. Running Architecture Tests in CI

Architecture tests should run alongside unit tests on every pull request. When a rule fails:

1. Read the violating class and dependency path reported by ArchUnit.
2. Determine whether the inverted dependency arose from a wrong package, a framework import, or an abstraction placed in the wrong layer.
3. Move the interface back to the application if it represents a use case need.
4. Move the implementation to an adapter and wire it via the Composition Root.
5. If a rule needs changing, update it because the architecture intentionally changed; do not relax a rule just to make the build green.

Do not create rules for every naming detail or every individual helper. Protect meaningful boundaries: independent domain, framework-independent application, properly owned ports, implementations in adapters, and restricted APIs.

## 9. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Testing only business behavior | Inverted dependencies slip through | Add ArchUnit rules |
| Placing ports next to JDBC/HTTP implementations | Application depends on technology | Move ports back to application |
| Overly broad package rules or wrong patterns | Rules pass without catching classes | Check packages and violation reports |
| Scanning test fixtures too | Fakes are treated as production adapters | Use `DoNotIncludeTests` |
| Allowing controllers to call outbound adapters | Inbound/outbound become directly coupled | Controllers only call input ports |
| Exporting all packages | Implementations become unintended APIs | JPMS exports allowlist |
| Returning ORM entities over HTTP | Database schema leaks into public contract | Use response DTOs |
| Using architecture tests instead of integration tests | Real transactions/SQL go untested | Add adapter integration tests |

## 10. Adoption Checklist

- [ ] Domain does not import application, adapters, bootstrap, or frameworks.
- [ ] Application does not import adapters, bootstrap, or frameworks.
- [ ] Input/output ports reside in the application.
- [ ] Adapter implementations reside in the outer ring and implement the right ports.
- [ ] Inbound adapters do not call outbound implementations directly.
- [ ] Composition Root is where ports are wired to implementations.
- [ ] JPMS exports only approved API packages; never export adapter/bootstrap.
- [ ] HTTP APIs use dedicated DTOs, never returning ORM entities or SDK models.
- [ ] Architecture tests run in CI and include violation examples to verify rules.

**Conclusion:** Architecture tests protect decisions that business unit tests cannot guarantee: ports are in the right place, implementations are in the right ring, dependencies point in the right direction, and only required contracts are exposed publicly. Combining ArchUnit with package/module boundaries and inbound adapter DTOs keeps Clean Architecture sound as the codebase grows and multiple teams collaborate.
