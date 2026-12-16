# Detecting Infrastructure Data Types Appearing in Core Business Signatures

A method's signature is part of the contract that callers must know to use it. If a Use Case returns `ResponseEntity`, accepts `HttpServletRequest`, throws `DataAccessException`, or takes `JpaRepository` in its constructor, the business core already depends on frameworks and external technologies. Changing the web framework, ORM, or message broker can then force Domain/Application to change along with it.

In Clean Architecture, Domain and Application should expose only models and abstractions belonging to business policy. Adapters convert infrastructure data types at the boundary. This lesson belongs to the **Architecture Testing** chapter of module SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE, aimed at separating business policy from UI, databases, and frameworks according to the Dependency Rule.

The focus is on **"Detecting infrastructure data types appearing in core business signatures"**. Examples use Java and ArchUnit to turn this rule into an automated check in CI.

## 1. Why Do Signatures Leak Dependencies?

A class may not call a framework directly in its method body yet still depend on the framework through its public API:

~~~java
// COUNTEREXAMPLE: Application exposes HTTP and JPA types.
public interface CreateCourseUseCase {
    ResponseEntity<CourseJpaEntity> execute(
            HttpServletRequest request,
            Pageable pageable) throws DataAccessException;
}
~~~

Callers wishing to invoke the Use Case must know Spring MVC, Spring Data, and persistence exceptions. This signature makes the framework part of the business language.

Places to inspect include:

- Method parameter types and return types.
- Constructor and public factory parameters.
- Exposed field/property types.
- Generic types such as `Page<Entity>`, `Optional<ResponseEntity<?>>`, or `CompletionStage<VendorResponse>`.
- Declared or thrown exception types.
- Annotations, superclasses, interfaces, and types referenced in bytecode.

Generic wrappers do not hide dependencies. `List<JpaCourseEntity>` still couples the caller to `JpaCourseEntity`, even though the outermost type is `List`.

## 2. Identifying Infrastructure Types to Keep in the Outer Ring

| Category | Common examples | Why they should not appear in Domain/Application |
| --- | --- | --- |
| HTTP/Web | `HttpServletRequest`, `ResponseEntity`, `MultipartFile` | Couples core contracts to web protocol and framework |
| Persistence/ORM | `EntityManager`, `JpaRepository`, `Pageable`, `@Entity` | Couples business models to storage mechanisms |
| Database | `ResultSet`, `Connection`, `SQLException` | Couples policy to drivers and transaction APIs |
| Serialization | `ObjectMapper`, `JsonNode`, Jackson annotations | Couples core models to transport format |
| Messaging | `KafkaTemplate`, `ConsumerRecord`, broker exceptions | Couples Use Cases to brokers |
| Provider SDK | `StripeClient`, cloud SDK responses, vendor exceptions | Couples business logic to vendors |
| Dependency injection | `ApplicationContext`, framework-specific bean types | Lets the core control its own composition |

Not every type from an external library is infrastructure. `UUID`, `Instant`, `BigDecimal`, `Currency`, or JDK collections are generally appropriate foundational data types. Decisions are based on the type's role and the project's architectural policy, not solely on whether the type comes from an external dependency.

## 3. Designing Inner Signatures with Application Models and Ports

Instead of returning a JPA entity or HTTP response, the Use Case exposes a neutral result:

~~~java
// application/model/CreateCourseCommand.java
package com.acme.learning.application.model;

public record CreateCourseCommand(String title, int capacity) {}
~~~

~~~java
// application/model/CreateCourseResult.java
package com.acme.learning.application.model;

public sealed interface CreateCourseResult
        permits CreateCourseResult.Created,
                CreateCourseResult.NameAlreadyUsed {
    record Created(String courseId) implements CreateCourseResult {}
    record NameAlreadyUsed() implements CreateCourseResult {}
}
~~~

~~~java
// application/port/in/CreateCourseUseCase.java
package com.acme.learning.application.port.in;

import com.acme.learning.application.model.*;

public interface CreateCourseUseCase {
    CreateCourseResult execute(CreateCourseCommand command);
}
~~~

Output ports are also owned by Application:

~~~java
// application/port/out/CourseWriter.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.course.Course;

public interface CourseWriter {
    void save(Course course);
}
~~~

The persistence adapter can use JPA, JDBC, or a document database to implement `CourseWriter`. The HTTP adapter converts JSON into `CreateCourseCommand`, calls the Use Case, and maps `CreateCourseResult` to a status/body. The core does not need to know those types.

## 4. Verifying the Dependency Rule with ArchUnit

ArchUnit reads bytecode and checks dependency relationships between packages and classes. A rule forbidding Domain and Application from depending on infrastructure packages catches many leaks through signatures, fields, annotations, inheritance, or method calls.

Add a test dependency compatible with the project's Java version and build:

~~~gradle
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:<compatible-version>")
}
~~~

Create an architecture test:

~~~java
// src/test/java/com/acme/learning/architecture/CoreDependencyTest.java
package com.acme.learning.architecture;

import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.acme.learning")
class CoreDependencyTest {

    @ArchTest
    static final ArchRule domainAndApplicationMustNotDependOnInfrastructure =
            noClasses()
                .that().resideInAnyPackage(
                        "..domain..",
                        "..application..")
                .should().dependOnClassesThat()
                .resideInAnyPackage(
                        "org.springframework..",
                        "jakarta.persistence..",
                        "jakarta.servlet..",
                        "jakarta.validation..",
                        "org.hibernate..",
                        "java.sql..",
                        "com.fasterxml.jackson..",
                        "org.apache.kafka..",
                        "com.vendor..",
                        "..adapter..",
                        "..infrastructure..");
}
~~~

This rule is broader than checking method signatures alone: it protects the overall dependency direction of the core. When a Use Case adds `ResponseEntity` as a return type, ArchUnit reports an Application class depending on a Spring package. When a Domain entity adds `@Entity`, the rule also detects the JPA dependency.

Adjust package patterns to match the project's real structure. Do not add packages containing core code to the forbidden list; nor should you remove an infrastructure package just to make the test green.

## 5. Checking Dependency Direction Between Layers

You can declare a layer rule to prevent Application from depending on adapters and Domain from depending on Application:

~~~java
// src/test/java/com/acme/learning/architecture/LayerDependencyTest.java
package com.acme.learning.architecture;

import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.library.Architectures.layeredArchitecture;

@AnalyzeClasses(packages = "com.acme.learning")
class LayerDependencyTest {

    @ArchTest
    static final ArchRule dependenciesPointInward =
            layeredArchitecture()
                .consideringAllDependencies()
                .layer("Domain").definedBy("..domain..")
                .layer("Application").definedBy("..application..")
                .layer("Adapters").definedBy("..adapter..", "..infrastructure..")
                .whereLayer("Domain").mayNotAccessAnyLayer()
                .whereLayer("Application").mayOnlyAccessLayers("Domain")
                .whereLayer("Adapters").mayOnlyAccessLayers(
                        "Application", "Domain");
}
~~~

In this model, Adapters are allowed to call Application and Domain; Application may only call Domain; Domain depends on no inner application layer. Adapters implement output ports without being imported backward by Application.

Layer rules complement rules that ban framework packages. A dependency-direction rule does not necessarily know every vendor package to forbid; a rule banning infrastructure packages does not by itself fully describe inter-layer relationships.

## 6. Reading Architecture Test Failures and Fixing at the Right Boundary

Suppose a Use Case accidentally returns `ResponseEntity`:

~~~java
// COUNTEREXAMPLE: placed in application/port/in.
public interface PublishCourseUseCase {
    ResponseEntity<CourseJpaEntity> publish(String courseId);
}
~~~

ArchUnit reports a dependency from the core class to Spring/JPA types. Fix it by having the Use Case return a neutral result:

~~~java
// application/model/PublishCourseResult.java
public sealed interface PublishCourseResult
        permits PublishCourseResult.Published,
                PublishCourseResult.NotFound {
    record Published(String courseId) implements PublishCourseResult {}
    record NotFound() implements PublishCourseResult {}
}
~~~

The HTTP adapter maps the result:

~~~java
public ResponseEntity<?> publish(String courseId) {
    var result = useCase.execute(new PublishCourseCommand(courseId));

    if (result instanceof PublishCourseResult.Published published) {
        return ResponseEntity.ok(
                new PublishCourseHttpResponse(published.courseId()));
    }
    return ResponseEntity.notFound().build();
}
~~~

Do not merely replace `ResponseEntity` with `Object` or `Map<String, Object>` to bypass the rule. Signatures must describe clear, typed, meaningful contracts rather than hiding dependencies inside generic catch-all types.

## 7. Watching Out for Generics, Annotations, and Exceptions

Commonly overlooked leaks:

~~~java
// Examples that should not appear in core signatures.
Page<CourseJpaEntity> search(Pageable pageable);
Optional<ResponseEntity<CourseResponse>> find(String id);
void importFile(MultipartFile file) throws IOException;
void publish(KafkaTemplate<String, Object> broker);
void save(EntityManager entityManager) throws SQLException;
~~~

| Infrastructure type | Inner contract that can be used |
| --- | --- |
| `Pageable` | `CourseSearchCriteria` and `PageRequest` defined by Application |
| `Page<Entity>` | `PageResult<CourseSummary>` defined by Application |
| `MultipartFile` | `DocumentContent` or `InputStream` via an input port with a clear contract |
| `HttpServletRequest` | `AuthenticatedActor`, necessary request metadata |
| `KafkaTemplate` | `DomainEventPublisher` or output port owned by Application |
| `EntityManager` | `CourseWriter`/`CourseReader` |
| `SQLException` | Neutral exception such as `CourseStoreUnavailableException` |

Annotations are also dependencies. For instance, `@Entity`, `@Table`, `@JsonProperty`, or `@KafkaListener` on Domain classes can couple the core to persistence, serialization, or brokers even when method signatures look clean. Place mappings and listeners on adapters.

## 8. Avoiding Accidentally Banning Foundational Data Types

An overly broad rule like "Domain/Application may not import any external package" can ban standard Java types or stable value libraries permitted by the architecture.

Categorize them:

- **Allowed by policy:** `java.time.Instant`, `java.util.UUID`, `java.math.BigDecimal`, collections, and language types.
- **Requires consideration:** money libraries, supplementary date/time libraries, validation APIs, or serialization annotations.
- **Forbidden in the core:** web frameworks, ORMs, drivers, broker clients, cloud/provider SDKs, and DI containers.

If the project chooses to use `jakarta.validation` in Domain, that is an intentional architectural decision that must be documented; do not silently exclude the package from rules without reviewing trade-offs. With the goal of keeping the core pure, business validation belongs in Domain methods/constructors, while request validation belongs in adapters.

## 9. Checking Both Public APIs and Indirect Dependencies

Infrastructure types can appear indirectly:

- A core interface extends a framework interface.
- A result record contains a field whose type is an ORM entity.
- A generic collection wraps a vendor response.
- A provider exception appears in `throws`.
- Annotations on methods or constructors pull frameworks into bytecode.
- A shared base class causes multiple Use Cases to depend on a container.

Therefore, simply grepping imports or reviewing method signatures alone is insufficient. Architecture rules should run across all core packages. When a narrower audit is needed, inspect public/protected methods, constructors, fields, generic signatures, and annotations on exposed classes.

A bytecode dependency rule generally detects more forms of coupling than a grep script; however, packages must still be configured accurately and rule results checked against the codebase. Do not treat a green test as proof if the package pattern fails to scan the modules that need protection.

## 10. Verifying That Rules Actually Catch Violations

Architecture tests must run in the regular build, not only manually on developer machines.

With Gradle:

~~~bash
./gradlew test --tests "*CoreDependencyTest" --tests "*LayerDependencyTest"
~~~

You can verify rules using a separate violation fixture outside the scanned production packages, or run ArchUnit test rules on classes imported in a test. When adding a method returning `ResponseEntity` to Application, the architecture test must fail and name the class depending on the forbidden type.

Rule verification checklist:

1. An Application class referencing `ResponseEntity` must be caught.
2. A Domain entity annotated with `@Entity` must be caught if JPA is forbidden.
3. An Adapter depending on Application must be allowed.
4. Application depending on an Adapter must be caught.
5. Foundational types permitted by policy do not produce false positives.
6. Package patterns cover all Domain/Application modules, including subpackages.

## 11. Integrating Architecture Tests into CI and Addressing Legacy Violations

If the existing codebase has many violations, do not disable the rule entirely. Follow a sequence:

1. Start with new core packages or a clean bounded context.
2. Add rules forbidding new dependencies in the controlled area.
3. List existing violations and group them by framework/type.
4. Extract request/response DTOs, persistence entities, and provider models into adapters.
5. Replace framework types with commands, results, value objects, or inner-owned ports.
6. Run tests after each refactoring batch and expand the protected packages.
7. Make the rule a required check in CI to prevent violations from returning.

Do not create broad allowlists for an entire package because of one legacy class. If a temporary exception is needed, scope it to a specific class, record the reason, and set conditions for removing the exception.

## 12. Common Anti-Patterns

| Anti-pattern | Problem | Remedy |
| --- | --- | --- |
| Use Case returns `ResponseEntity` | HTTP becomes part of the core contract | Application result + HTTP mapper |
| Domain uses `JpaRepository` | Domain depends on persistence | Repository port in Application |
| Core DTO contains `MultipartFile` | Contract tied to Spring MVC | Neutral input model |
| Using `Object` to evade rules | Loses type safety, hides dependencies | Business-typed models |
| Only grepping imports | Misses generics, annotations, inheritance | ArchUnit bytecode rules |
| Rule scans wrong packages | False green tests | Verify package patterns and violation fixtures |
| Allowing entire framework packages | Rules lose effectiveness | Narrow allowlist, reasoned reviews |
| Running architecture tests only locally | Violations return in PRs | Add to CI required checks |

## 13. Review Checklist

- [ ] Domain/Application do not expose HTTP, ORM, JDBC, broker, or vendor SDK types.
- [ ] Method parameters, return types, constructors, and exceptions do not pull infrastructure types into the core.
- [ ] Generic wrappers do not hide entity/response/provider types.
- [ ] Annotations and superclasses also comply with the Dependency Rule.
- [ ] Request/response DTOs and persistence entities reside in adapters.
- [ ] Ports and result models are defined in business language.
- [ ] ArchUnit scans all Domain and Application packages.
- [ ] Layer rules confirm dependencies point inward.
- [ ] Fixtures or checks prove rules fail when forbidden dependencies are added.
- [ ] JDK/value library types are allowed under an explicit policy.
- [ ] Architecture tests run in CI.

## 14. Summary

Core business signatures are an important boundary. When they expose types from HTTP, ORMs, databases, brokers, or providers, external technologies become part of the contract that callers must depend on.

- Use commands, results, value objects, and ports owned by Domain/Application.
- Keep request/response DTOs, ORM entities, SDKs, and framework exceptions in adapters.
- Use ArchUnit to inspect bytecode dependencies and dependency direction between layers.
- Inspect generics, annotations, constructors, and exceptions as well, not just imports.
- Run architecture tests in CI and verify that rules can catch real violations.

Final review question: **"If we replace Spring MVC, Hibernate, or Kafka tomorrow, would callers of the Use Case have to change signatures or add new imports?"** If the answer is yes, move those infrastructure types to adapters and have the core expose neutral contracts.
