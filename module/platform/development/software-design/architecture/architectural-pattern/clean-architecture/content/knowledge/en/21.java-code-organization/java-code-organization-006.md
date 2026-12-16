# Extracting Shared Libraries Without Turning the Shared Module into a Catch-All

## 1. The Problem: As `shared` Grows, Features Become Harder to Change

A learning platform is divided into two business domains: **Catalog** manages courses and listed prices; **Enrollment** manages learner registrations. Initially, the team creates a Java `shared` module to avoid code duplication. After a few months, it contains:

~~~text
shared/
  dto/CourseDto.java
  entity/StudentEntity.java
  repository/BaseRepository.java
  service/EnrollmentServiceHelper.java
  config/SpringSecurityConfig.java
  money/Money.java
  util/DateUtils.java
  util/JsonUtils.java
  client/PaymentSdkClient.java
~~~

Now changing the course schema forces both Catalog and Enrollment to rebuild; the domain module depends on Spring/JPA; `shared` imports features backward to use helpers. A module called “shared” has become a **dependency accumulation point** rather than a clear boundary.

**This lesson addresses a Java code organization decision:** *when should you extract a shared library, how should it be split along business lines, and how do you keep a shared module small and stable instead of turning it into a home for every hard-to-classify class?*

This is part of **Clean Architecture**: business rules are protected from UI, databases, and frameworks according to the **Dependency Rule**. Creating JARs, packages, or Gradle modules only helps if source code dependencies continue pointing toward stable policies.

After this lesson, you will be able to:

- Distinguish a `shared kernel`, integration contracts, technical libraries, and feature-private code.
- Design an acyclic Java/Gradle dependency graph.
- Use `java-library` with `api` and `implementation` intentionally.
- Write shared value objects while keeping business policies inside bounded contexts.
- Avoid “shared DTOs”, “shared entities”, “generic repositories”, and service locators.
- Verify modules using JUnit, ArchUnit, and integration/contract tests.
- Refactor an overgrown shared module safely step by step.

## 2. Packages, Gradle Modules, JARs, and Bounded Contexts Are Not Synonymous

| Concept | Unit | What does it guarantee? |
| --- | --- | --- |
| **Java package** | Class namespace | Organizes names/visibility; does not automatically block reversed imports |
| **Gradle/Maven module** | Build/dependency unit | Manages separate dependencies, tests, and artifacts |
| **JAR library** | Binary artifact | Lets other modules consume published APIs |
| **JPMS module** | `module-info.java` | Enforces `requires`/`exports` at the Java module level when JPMS is used |
| **Bounded context** | Business semantic boundary | Determines whether a concept shares the same meaning |
| **Clean Architecture layer** | Policy/mechanism boundary | Dictates that dependencies must point inward |

A Gradle module named `shared` **does not automatically** become a proper shared kernel. Similarly, putting `application` and `adapter` in the same JAR is not necessarily wrong if package dependencies are controlled.

Good organization has two axes: **vertical by business capability** (Catalog, Enrollment) and **dependency direction** (domain → framework-free; adapter → application port). Do not use physical splits to mask unclear architectural decisions.

## 3. Three Kinds of “Shared” Code to Distinguish

**Type A — Very small business shared kernel.** Bounded contexts **genuinely agree** on the exact same concept, invariants, and evolution path. For example, a `Money` value object agreed upon by Catalog and Billing for amount and currency, containing no pricing, refund, or promotion policies.

**Type B — Contracts between features/systems.** For example, Catalog publishes `CoursePublishedV1` or a query interface for Enrollment to consume. This is a **contract with an owner and version**, not a place to hand all Catalog domain entities over to Enrollment.

**Type C — Infrastructure/technical libraries.** For example, `HttpClientFactory`, JSON serializers, logging adapters, or SDK wrappers. They may be used by many adapters, yet **do not belong in domain** merely because many places import them.

| Example | Where should it live? | Reason |
| --- | --- | --- |
| `Money` with agreed uniform semantics | `shared-primitives` or small shared kernel | Pure value object, minimal dependencies |
| `Catalog.Course` | `catalog-domain` | Aggregate and lifecycle specific to Catalog |
| `Enrollment` | `enrollment-domain` | Invariants specific to enrollment |
| `CoursePublishedV1` | `catalog-contracts` owned by Catalog | Integration API, versioned evolution |
| `JpaCourseEntity` | Catalog persistence adapter | Storage structure; not a domain contract |
| `EnrollmentRepository` | `enrollment-application` | Port owned by enrollment use cases |
| `SpringSecurityConfig` | Bootstrap/HTTP infrastructure | Framework configuration |
| `PaymentSdkClient` | Payment adapter/infrastructure | Vendor dependency |
| `DateUtils` with 2 methods used only by Catalog | Keep in Catalog first | No evidence yet that sharing is needed |

**Decision criterion:** are you sharing a **concept**, or just **code that looks similar**? Two business rules that look identical today can still evolve differently tomorrow.

## 4. The Dependency Rule Applies to Shared Modules Too

A sound dependency graph:

~~~mermaid
flowchart TB
    BOOT["bootstrap-web<br/>Composition root"] --> EAPP["enrollment-application"]
    BOOT --> EAD["enrollment-adapter-jdbc"]
    BOOT --> CAT["catalog-adapter-query"]
    EAD -.->|"implements"| EAPP
    CAT -.->|"implements CatalogReader port"| EAPP
    EAPP --> EDOM["enrollment-domain"]
    EDOM --> SHARED["shared-primitives"]
    CAT --> CAP["catalog-contracts"]
    EAD --> INF["Database driver / Spring"]
~~~

Dashed arrows on adapters show **port implementation relationships**, not runtime calls following arrow directions. `bootstrap-web` knows application and adapters to wire them, whereas `enrollment-domain` imports neither bootstrap, Spring, nor JDBC drivers.

Dependencies that must not exist:

~~~text
shared-primitives -> enrollment-domain
shared-primitives -> catalog-application
enrollment-domain -> enrollment-adapter-jdbc
enrollment-application -> bootstrap-web
catalog-contracts -> enrollment-controller
~~~

If `shared` imports both Catalog and Enrollment, it is no longer a stable foundational library. **A “shared” module with reversed dependencies into features cannot be used to safely break import cycles.**

## 5. An Intentional Multi-Module Java Structure

~~~text
learning-platform/
  settings.gradle
  build.gradle
  shared-primitives/
    build.gradle
    src/main/java/com/acme/shared/money/Money.java
  catalog-contracts/
    build.gradle
    src/main/java/com/acme/catalog/api/CourseSummary.java
  catalog-domain/
    build.gradle
    src/main/java/com/acme/catalog/domain/TuitionPrice.java
  catalog-adapter-query/
    build.gradle
    src/main/java/com/acme/catalog/adapter/CatalogCourseReader.java
  enrollment-domain/
    build.gradle
    src/main/java/com/acme/enrollment/domain/Enrollment.java
  enrollment-application/
    build.gradle
    src/main/java/com/acme/enrollment/app/
      ApproveEnrollment.java
      port/EnrollmentRepository.java
      port/CatalogReader.java
  enrollment-adapter-jdbc/
    build.gradle
    src/main/java/com/acme/enrollment/adapter/jdbc/
      JdbcEnrollmentRepository.java
  bootstrap-web/
    build.gradle
    src/main/java/com/acme/bootstrap/
      WebApplication.java
      ApprovalWiring.java
~~~

This is an illustrative layout; **not every feature must have exactly four JARs**. For small projects, domain/application/adapter packages can stay in a single feature module guarded by architecture tests. Split artifacts only when there are clear gains in ownership, build boundaries, releases, or dependency protection.

More important than the number of modules:

1. **Features own their business logic.**
2. **Shared holds only genuinely stable concepts.**
3. **Application owns the ports it needs.**
4. **Adapters depend on ports to implement them; never the reverse.**
5. **Bootstrap is allowed to know all implementations to wire them.**

## 6. Declaring Modules and Dependency Direction in Gradle

A minimal `settings.gradle`:

~~~groovy
rootProject.name = 'learning-platform'

include(
    'shared-primitives',
    'catalog-contracts',
    'catalog-domain',
    'catalog-adapter-query',
    'enrollment-domain',
    'enrollment-application',
    'enrollment-adapter-jdbc',
    'bootstrap-web'
)
~~~

In the root `build.gradle`, the Java plugin can be applied to subprojects:

~~~groovy
subprojects {
    apply plugin: 'java-library'

    repositories {
        mavenCentral()
    }

    java {
        toolchain {
            languageVersion = JavaLanguageVersion.of(17)
        }
    }

    tasks.withType(Test).configureEach {
        useJUnitPlatform()
    }
}
~~~

Example dependencies:

~~~groovy
// enrollment-domain/build.gradle
dependencies {
    // Use api only if domain's public API exposes Money.
    api project(':shared-primitives')
}

// catalog-domain/build.gradle
dependencies {
    api project(':shared-primitives')
}

// enrollment-application/build.gradle
dependencies {
    api project(':enrollment-domain')
}

// enrollment-adapter-jdbc/build.gradle
dependencies {
    implementation project(':enrollment-application')
    implementation project(':enrollment-domain')
    // JDBC driver dependency managed via version catalog/BOM.
}

// catalog-adapter-query/build.gradle
dependencies {
    implementation project(':enrollment-application')
    implementation project(':catalog-contracts')
}

// bootstrap-web/build.gradle
dependencies {
    implementation project(':enrollment-application')
    implementation project(':enrollment-adapter-jdbc')
    implementation project(':catalog-adapter-query')
}
~~~

**Note:** these `build.gradle` snippets show dependency structure; a real build also needs dependencies for JDBC, frameworks, JUnit, and entrypoint configuration. `catalog-adapter-query` is an *integration adapter*, not Catalog's domain; it understands both the `CatalogReader` port owned by Enrollment and the API published by Catalog.

### When to Use `api` vs. `implementation`?

In the `java-library` plugin:

- `api`: dependency appearing in the **public API** that consumers must see/compile against; e.g., a public method returning `Money`.
- `implementation`: dependency that is an **implementation detail**, not needing exposure on the consumer's compile classpath.

Do not use `api` for every dependency out of convenience. It makes the dependency graph public and widens the blast radius when upgrading libraries. **Nor should you misuse `implementation` if the public API truly exposes a type from the dependency**: redesign the API or declare the proper dependency.

## 7. Shared Value Objects: Share Invariants, Not Policies

Suppose Catalog and Billing agree on a `Money` concept: an immutable amount paired with a currency; addition/subtraction only with the same currency. Do not put a “tuition must be positive” rule into `Money` because an adjustment or refund can be negative.

~~~java
// shared-primitives/.../money/Money.java
package com.acme.shared.money;

import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
        // Normalize so 2.0 and 2.00 share the same record equality.
        amount = amount.stripTrailingZeros();
    }

    public Money plus(Money other) {
        requireSameCurrency(other);
        return new Money(amount.add(other.amount), currency);
    }

    public Money minus(Money other) {
        requireSameCurrency(other);
        return new Money(amount.subtract(other.amount), currency);
    }

    private void requireSameCurrency(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("CURRENCY_MISMATCH");
        }
    }
}
~~~

**Intentional boundaries:** `Money` does not convert currencies, pick rounding rules, apply taxes, or assume two decimal places for every currency. Those decisions belong to specific use cases and policies.

### Features Still Own Their Policies

~~~java
// catalog-domain/.../TuitionPrice.java
package com.acme.catalog.domain;

import com.acme.shared.money.Money;
import java.math.BigDecimal;
import java.util.Objects;

public record TuitionPrice(Money value) {
    public TuitionPrice {
        Objects.requireNonNull(value);
        if (value.amount().compareTo(BigDecimal.ZERO) < 0) {
            throw new IllegalArgumentException("NEGATIVE_TUITION");
        }
    }
}
~~~

Catalog decides that listed prices are non-negative. Billing can have different rules for refunds. **Share basic operations only when semantics are accepted by both domains.** If each domain interprets `Money` differently regarding scale, rounding, or tax, it is better to keep two separate value objects and map at boundaries.

## 8. Shared Contracts Must Have Owners and Evolution Rules

Instead of passing the entire Catalog entity to Enrollment:

~~~java
// Wrong: Enrollment imports Catalog's internal storage model.
import com.acme.catalog.adapter.jpa.CourseJpaEntity;
~~~

Catalog can publish a small read contract:

~~~java
// catalog-contracts/.../CourseSummary.java
package com.acme.catalog.api;

import java.util.Objects;

public record CourseSummary(
    String courseId,
    boolean published
) {
    public CourseSummary {
        Objects.requireNonNull(courseId);
        if (courseId.isBlank()) {
            throw new IllegalArgumentException("INVALID_COURSE_ID");
        }
    }
}
~~~

Enrollment decides what information it **genuinely needs** via a port owned by Enrollment:

~~~java
// enrollment-application/.../port/CatalogReader.java
package com.acme.enrollment.app.port;

import java.util.Optional;

public interface CatalogReader {
    Optional<CourseAvailability> find(String courseId);

    record CourseAvailability(
        String courseId,
        boolean published
    ) {}
}
~~~

A bridge adapter can call the Catalog API and convert `CourseSummary` into `CatalogReader.CourseAvailability`:

~~~java
// catalog-adapter-query/.../CatalogCourseReader.java
package com.acme.catalog.adapter;

import com.acme.catalog.api.CourseSummary;
import com.acme.enrollment.app.port.CatalogReader;
import java.util.Optional;

public final class CatalogCourseReader implements CatalogReader {
    private final CatalogClient client;

    public CatalogCourseReader(CatalogClient client) {
        this.client = client;
    }

    @Override
    public Optional<CourseAvailability> find(String courseId) {
        Optional<CourseSummary> result = client.findCourse(courseId);
        return result.map(c -> new CourseAvailability(
            c.courseId(),
            c.published()
        ));
    }

}

interface CatalogClient {
    Optional<CourseSummary> findCourse(String courseId);
}
~~~

`CatalogClient` is an internal interface of the integration adapter, implemented via HTTP/SQL SDK on the outside when wired for real. The Catalog API is **owned by Catalog**, not placed in `shared/dto/Everything.java` merely because it is “shared”. If Enrollment domain does not use `Money`, remove the shared dependency from that module; declare only genuinely needed dependencies.

### When Contracts Change

- Adding a new field can be compatible if consumers are not forced to deserialize it.
- Changing the meaning of `published` or an enum can be a **breaking semantic change** even if Java still compiles.
- For cross-service events/APIs, versioning and consumer contract tests are required; do not rely on a shared classpath to assume processes always deploy simultaneously.

## 9. Do Not “Share” Aggregates and JPA Entities Across Boundaries

Two features looking at the same `Student` may only need two different views:

- Enrollment: learner ID and eligibility to enroll.
- Billing: payer ID, billing address, payment history.
- Identity: credentials and authentication status.

A `shared/StudentEntity` holding all fields causes Identity schema changes to impact Enrollment/Billing and risks exposing PII.

**Practical rule:** each bounded context has its own aggregates/representations. Communicate via **IDs, events, or owner-defined API contracts**. Do not directly import `JpaEntity`, Hibernate proxies, or another context's repository.

Similarly, a `BaseRepository<T>` class placed in shared with `findAll/save/delete` methods rarely expresses true business contracts. A use case may need `findPending`, `approveIfVersionMatches`, or `reserveOneSeat` with specific constraints; generic CRUD does not protect those postconditions.

## 10. Distinguish “Intentional Duplication” from “Bad Repetition”

The DRY rule (“Don't Repeat Yourself”) aims to avoid **duplicating knowledge that must change together**, not necessarily avoiding every snippet that looks similar.

| Two similar snippets | Should they be shared? | Reason |
| --- | --- | --- |
| Same `Money.plus` and same currency invariants | Likely yes | A single stable, agreed rule |
| `Catalog.validateTitle` and `Enrollment.validateNote` both cap at 120 characters | Not necessarily | Two business policies may change independently |
| Two adapters construct HTTP clients with the same timeout/TLS handling | Can put utility in infrastructure | Purely technical; do not put in domain |
| Two aggregates both have a `status` field | No | Different state machines |
| Two controllers parse UUIDs | Can use adapter-level parser utility | Does not warrant a domain shared kernel |
| Two modules call `save()` | Do not default to a generic repository | Transaction/consistency semantics may differ |

**Duplicating a few lines across two contexts is sometimes cheaper than a dependency coupling that lasts for years.** Extract to shared only after confirming the reasons to change are genuinely identical.

## 11. When Does Shared Become a “God Module”?

There are easy-to-check warning signs:

1. `shared` depends on Spring Boot, JPA, HTTP, payment SDKs **and** domain classes.
2. Every feature imports `shared.*`, yet uses only a few classes.
3. Editing one DTO in shared triggers rebuilds/releases across unrelated features.
4. `shared` has `service`, `repository`, and `controller` packages with no business owner.
5. To fix an import cycle, the team moves class A from a feature into shared instead of fixing dependency direction.
6. Shared has helpers like `CommonService`, `GlobalContext`, and `AppUtils` with dozens of unrelated methods.
7. Features want different invariants yet are forced to share one validation.
8. Shared exports ORM entities/SDK responses, causing core's public API to depend on vendors.

### Measure Coupling Instead of Judging by Name

Inspect **fan-in/fan-out**: how many modules depend on shared and how many modules/technologies shared depends on. High fan-in can be reasonable for a tiny value object; high fan-out to features and infrastructure is a clear sign of responsibility leakage.

Do not view “bloated shared” solely as a line-count issue. A 200-line shared module defining `AdminContext` pulled from Spring Security can damage Clean Architecture more than a large but self-contained pure utility module.

## 12. Module Ownership and the Change-Together Principle

A shared library used by multiple teams needs an **accountable owner and an upgrade contract**, not merely shared push permissions.

For each candidate to be shared, answer:

- **Who owns the meaning of the type?** Catalog, Enrollment, or a council agreeing on the shared kernel?
- **Who approves breaking changes?** Which consumers must be notified and tested?
- **How often does it change?** If a business rule churns constantly, putting it in shared easily locks contexts into each other's release cadence.
- **Who is responsible when an invariant breaks?** Shared cannot be an “unowned” zone.
- **Does it need independent deployment/release?** An integration contract may need its own version; a utility in a monorepo might not.

For example, `CatalogCourseReader` is a bridge adapter owned by the Enrollment integration team; `CourseSummary` is a contract published by Catalog. Putting both into `shared` merely because “both are used” erases real ownership.

### A Review Rule

A pull request adding a class to shared should briefly state: **specific consumers**, **uniform semantics**, **why it cannot live in a single feature**, **new dependencies**, and **tests proving the contract**. If those cannot be answered, prefer placing the class inside a feature first.

## 13. Do Not Turn Shared into a Global Dependency Injection Container

A `shared/GlobalServices` often makes core actively look up implementations:

~~~java
// Anti-pattern in domain:
public void approve() {
    var repo = GlobalServices.get(EnrollmentRepository.class);
    repo.save(this);
}
~~~

It breaks both boundaries:

1. Domain is performing I/O and depending on a service locator.
2. Dependency creation, adapter selection, and transaction boundaries are hidden inside shared.

Better, the use case declares ports via constructor:

~~~java
// enrollment-application/.../ApproveEnrollment.java
package com.acme.enrollment.app;

import com.acme.enrollment.app.port.EnrollmentRepository;

public final class ApproveEnrollment {
    private final EnrollmentRepository repository;

    public ApproveEnrollment(EnrollmentRepository repository) {
        this.repository = repository;
    }

    // execute(command) orchestrates policy and repository;
    // the domain aggregate knows nothing about persistence.
}
~~~

`EnrollmentRepository` is an **Enrollment application port**, not a generic interface in shared. At the **composition root**, Spring configuration or a Java factory selects `JdbcEnrollmentRepository` as the implementation. Shared does not need to contain `ApplicationContext`, `BeanFactory`, or `ServiceRegistry`.

## 14. Shared Technical Libraries Must Still Stay on the Outer Ring

There are infrastructure utilities worth extracting:

- Standardized HTTP client retry/backoff and TLS settings.
- Shared observability/logging adapters for entrypoints.
- JDBC query tracing or driver configuration.
- A provider's SDK authentication wrapper.

However, their dependencies may include Spring, JPA, SDKs, or networking libraries. Mixing them into `shared-primitives` pulls those dependencies onto the domain compile classpath if domain imports shared.

A better layout:

~~~text
shared-primitives/
  com.acme.shared.money.Money

platform-adapters/
  http/HttpClientFactory.java
  telemetry/TraceDecorator.java
  jdbc/JdbcTracing.java

bootstrap-web/
  ApprovalWiring.java
  WebApplication.java
~~~

If `platform-adapters` grows too large, split into `platform-http`, `platform-jdbc`, and `platform-telemetry`. They remain on the **outer ring**, and domain does not depend on them.

### A Difference in Language

`Money` is a **domain-meaningful concept** when contexts genuinely agree on it. `HttpClientFactory` is an **operational mechanism**. Both may be used by multiple modules, yet **must not be merged solely because both are “shared”**.

## 15. Testing Shared Value Objects with JUnit 5

The shared kernel needs **unit tests protecting its own invariants**, without booting Spring, a database, or an HTTP server.

~~~java
// shared-primitives/src/test/java/com/acme/shared/money/MoneyTest.java
package com.acme.shared.money;

import java.math.BigDecimal;
import java.util.Currency;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class MoneyTest {
    private final Currency usd = Currency.getInstance("USD");

    @Test
    void additionRequiresSameCurrency() {
        Money a = new Money(new BigDecimal("10.00"), usd);
        Money b = new Money(new BigDecimal("2.0"), usd);

        assertEquals(
            new Money(new BigDecimal("12"), usd),
            a.plus(b)
        );
    }

    @Test
    void normalizationMakesEqualAmountsEqual() {
        assertEquals(
            new Money(new BigDecimal("2.0"), usd),
            new Money(new BigDecimal("2.00"), usd)
        );
    }

    @Test
    void cannotAddDifferentCurrencies() {
        Money usdAmount =
            new Money(BigDecimal.ONE, usd);
        Money eurAmount = new Money(
            BigDecimal.ONE, Currency.getInstance("EUR")
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> usdAmount.plus(eurAmount)
        );
    }

    @Test
    void negativeAmountsAreRepresentable() {
        Money refund = new Money(
            new BigDecimal("-5.00"), usd
        );
        assertEquals(
            new BigDecimal("-5"),
            refund.amount()
        );
    }
}
~~~

The last test intentionally accepts negative values because **the “non-negative tuition” rule lives in Catalog**. Do not put a rule that only holds in Catalog into the shared kernel, otherwise Billing will have to write workarounds for refunds.

### Testing Policy in the Feature Itself

~~~java
// catalog-domain/src/test/java/.../TuitionPriceTest.java
package com.acme.catalog.domain;

import com.acme.shared.money.Money;
import java.math.BigDecimal;
import java.util.Currency;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class TuitionPriceTest {
    @Test
    void rejectsNegativeTuition() {
        Money amount = new Money(
            new BigDecimal("-1.00"),
            Currency.getInstance("USD")
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> new TuitionPrice(amount)
        );
    }
}
~~~

Thus **shared tests verify shared rules**, while feature tests verify **feature-specific invariants**. Do not mix both test suites and assume every business policy belongs in shared.

## 16. Architecture Tests Check Java Dependency Direction

Beyond unit tests, prevent bad imports via **structural tests**. For example, with ArchUnit in a test module having the relevant classes on its classpath:

~~~java
// bootstrap-web/src/test/java/com/acme/architecture/BoundaryTest.java
package com.acme.architecture;

import com.tngtech.archunit.core.importer.ClassFileImporter;
import org.junit.jupiter.api.Test;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.*;

class BoundaryTest {
    @Test
    void domainCannotDependOnInfrastructure() {
        var classes = new ClassFileImporter()
            .importPackages("com.acme");

        noClasses()
            .that().resideInAPackage("..enrollment.domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "org.springframework..",
                "jakarta.persistence..",
                "..adapter..",
                "..bootstrap.."
            )
            .check(classes);
    }

    @Test
    void sharedCannotDependOnFeatures() {
        var classes = new ClassFileImporter()
            .importPackages("com.acme");

        noClasses()
            .that().resideInAPackage("..shared..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "..enrollment..",
                "..catalog..",
                "org.springframework..",
                "jakarta.persistence.."
            )
            .check(classes);
    }
}
~~~

**Conditions for applicability:** the test must have `enrollment-domain`, `shared-primitives`, and the inspected classes on the test runtime classpath; add ArchUnit/JUnit dependencies via the project's dependency management. Adjust package patterns to match actual package layouts rather than copying verbatim.

The tests above block two kinds of imports, but **do not** prove the module graph is cycle-free. Combine them with Gradle project dependency checks and code reviews: `:shared-primitives` must not depend on `:catalog-*` or `:enrollment-*`; `:enrollment-domain` must not depend on `:enrollment-adapter-jdbc`.

### Checking with Gradle

~~~bash
./gradlew projects
./gradlew :shared-primitives:test
./gradlew :enrollment-domain:test
./gradlew :bootstrap-web:test

./gradlew :enrollment-domain:dependencies \
  --configuration compileClasspath
~~~

These are commands for learners to run in a configured Gradle project, **not claims that this lesson executed a build**. A Java 17 build with JUnit/ArchUnit requires compatible dependency versions declared in Gradle or a version catalog; `useJUnitPlatform()` does not download JUnit libraries by itself.

## 17. Testing Adapter Contracts When Extracting from Shared

Suppose a legacy `shared/repository/BaseRepository` module is replaced with Enrollment's `EnrollmentRepository` port. Two implementations (fake and JDBC) may both compile yet **do not necessarily preserve identical concurrency/transaction semantics**.

A sensible contract for `approveIfVersionMatches`:

| Scenario | Expected Outcome |
| --- | --- |
| Row exists, status `PENDING`, version matches | Exactly one transition to `APPROVED`; version increments |
| Stale version | `conflict`, no overwrite |
| Write and outbox in same transaction, outbox fails | Both state and outbox roll back |
| Invalid row | Data error, does not silently restore into another state |
| Two concurrent requests | Never two commits from the same version |
| Database timeout | Technical error, never disguised as `not-found` |

A fake repository helps test the use case; **only integration tests against a real database** uncover isolation, constraint, and rollback bugs. A shared module should not “solve” these with a generic transaction helper forcing application to import driver types.

### Contract of the Catalog Integration Adapter

For `CatalogCourseReader`, tests should verify:

- `CourseSummary` does not exist → `Optional.empty()`.
- `published` true/false → mapped accurately.
- Catalog API timeout → classified as an infrastructure error, not “course does not exist”.
- Catalog changes API schema → contract tests catch it early; Enrollment does not depend on Catalog's JPA entity.

**Splitting modules improves architecture when each boundary has a verified contract**, not merely when the Gradle build turns green.

## 18. Incrementally Refactoring an Overloaded Shared Module

You do not have to move every class in a single commit. A safe workflow:

1. **Build an inventory:** list public classes, consumers, and external dependencies of `shared`.
2. **Assign owners:** for each class, determine which context owns the business concept, whose contract it is, or whether it is a technical utility.
3. **Categorize:** tiny shared kernel, feature-private code, owner-published contract, outer infrastructure utilities, unused code.
4. **Map the dependency graph:** locate reversed imports and cycles; identify where port/adapter bridges are needed.
5. **Maintain temporary API compatibility** if needed, using deprecation/migration guides for consumers.
6. **Move independent groups one by one:** `CatalogDto` → Catalog contract, `EnrollmentServiceHelper` → Enrollment, `JpaEntity` → persistence adapter.
7. **Replace imports with ports/mappers:** do not alter business logic just to change package names.
8. **Add before-and-after tests:** shared value objects, feature policies, contracts, integration, and dependency direction.
9. **Trim Gradle dependencies:** strip Spring/JPA/SDKs out of `shared-primitives`.
10. **Delete legacy APIs once consumers reach zero:** do not keep forwarding wrappers indefinitely.

### Sample Migration Table

| Old Class | New Destination | Verification |
| --- | --- | --- |
| `shared/Money` | `shared-primitives` if semantics agree | JUnit value-object tests |
| `shared/CourseDto` | `catalog-contracts` if it is a published contract | Consumer contract tests |
| `shared/StudentJpaEntity` | Identity/Student persistence adapter | DB mapping integration test |
| `shared/EnrollmentServiceHelper` | Enrollment domain/application | Use-case/domain tests |
| `shared/PaymentSdkClient` | Payment outbound adapter | Sandbox/SDK adapter test |
| `shared/SpringSecurityConfig` | Bootstrap/security adapter | HTTP authentication integration test |
| `shared/BaseRepository` | Remove or localize per need | Repository contract tests |

**Schema/serialization migration note:** moving classes across modules is not just changing imports if those classes serve as JSON types, Java serialization types, or JPA entity names. Verify API/DB compatibility so data is not lost and consumers do not break.

## 19. Exercises and Suggested Answers

**Exercise 1.** Catalog and Enrollment both check for non-empty strings; should we create `shared/StringRules`?

*Hint:* Not enough justification yet. Validations may look identical yet belong to two distinct rules. Keep them local until proven that both depend on a single stable policy.

**Exercise 2.** `shared` imports `org.springframework.security.core.Authentication` and `enrollment.domain.Enrollment`. Why is this risky?

*Hint:* Shared both depends on a framework and imports a feature, inverting dependency direction and dragging Spring into core consumers. Separate the auth adapter and Enrollment policy.

**Exercise 3.** Catalog publishes `CoursePublishedV1`, and Enrollment wants course status. Do they need to share `CourseJpaEntity`?

*Hint:* No. Catalog owns the event/API contract; Enrollment uses its own port/query DTO and a translating adapter.

**Exercise 4.** `Money` shares semantics and is a return type in `enrollment-domain`'s public API. Should Gradle use `api` or `implementation` for the shared dependency?

*Hint:* When a shared type appears in a consumer-facing public API, `api` can be appropriate. If used only internally in implementations, prefer `implementation`.

**Exercise 5.** Two modules `enrollment-domain` and `shared-primitives` import each other. Does merging both into one JAR solve the problem?

*Hint:* It only hides the cycle at the build level. You must fix dependency direction, place shared concepts properly, or extract clear contracts.

**Exercise 6.** A `BaseRepository<T>` is used across every feature, yet lacks optimistic locking. The team considers adding the SQL driver to application to handle conflicts.

*Hint:* Wrong boundary. Define repository ports matching each use case's semantics; the JDBC adapter implements version checks and tests.

**Exercise 7.** The shared kernel changes `Money` to always round to two decimal places, but one context uses a zero-decimal currency.

*Hint:* Shared invariants are broken. Re-examine currency semantics, API/rule ownership, and tests for all consumers rather than patching shared to optimize one context.

**Exercise 8.** A project has only one small feature; should we split 12 Gradle modules to be “proper Clean Architecture”?

*Hint:* Not required. Package boundaries + architecture tests can be enough; split modules when there are real benefits in ownership, dependency isolation, or artifact lifecycles.

## 20. Decision Checklist for a Shared Library

- Does this class represent **a unified concept**, or merely duplicated code?
- Who owns its meaning, and who approves breaking changes?
- Which consumers currently use it? Does it truly need sharing right now?
- Does shared import feature-specific domain/application code?
- Does shared contain JPA entities, controllers, SDK clients, or Spring configuration?
- Can the class stay local in a feature first and be shared later once semantics stabilize?
- Does the public API expose dependencies requiring an `api` declaration?
- Is `implementation` used for dependencies that are implementation details?
- Does it create Gradle/package cycles or force the root to know business policies?
- Does the new module have its own import boundaries and tests?
- Do API/event contracts have owners, versions, and consumer tests?

## 21. Summary

**A good shared module is not a place holding every class called from more than one place.** It is a small library with an **owner, unified semantics, minimal dependencies, and tested contracts**.

To organize Java with Clean Architecture:

1. **Split by business first:** Catalog, Enrollment, and bounded contexts keep their own domain/application.
2. **Share only a genuinely stable shared kernel:** pure value objects, without forcing context-specific policies onto every context.
3. **Put contracts where owners live:** Catalog's APIs/events belong to Catalog; ports needed by Enrollment belong to Enrollment application.
4. **Keep infrastructure outside:** ORM/JPA entities, Spring configs, and JDBC/SDK utilities live in adapters/bootstrap, not in domain-facing shared modules.
5. **Protect dependency direction:** use Gradle `api`/`implementation` appropriately and architecture tests against reversed imports and cycles.
6. **Evaluate behavior, not structure alone:** shared unit tests, feature policy tests, and adapter contract/integration tests verify real outcomes.

A few intentional lines of duplicated code across two features are often **cheaper** than binding them to a shared library that forces every business change to happen simultaneously. Extract shared code to **reduce coupling**, not merely to “eliminate all repetition”.
