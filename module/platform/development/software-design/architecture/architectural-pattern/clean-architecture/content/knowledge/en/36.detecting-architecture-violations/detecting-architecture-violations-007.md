# Packages Named After Clean Architecture Whose Dependency Graph Still Points Outward

Placing classes into a package named `domain` or `application` does not automatically make them conform to Clean Architecture. If `application` imports a repository implementation from `infrastructure`, `domain` uses ORM annotations, or a Use Case accepts HTTP types, the source-code dependency graph still points outward even though the directory structure looks right.

What must be inspected is **who depends on whom**. Under the Dependency Rule, source code in outer rings may depend on abstractions and models in inner rings; Domain must not depend on Application, and Application must not depend on adapters or frameworks. Runtime control flow can pass from a Use Case out to an external adapter through an interface, yet source-code dependencies still point inward.

This lesson belongs to the **Detecting Architecture Violations** chapter of module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`, aimed at separating business policies from the UI, database, and frameworks according to the Dependency Rule. The focus is **"Packages Named After Clean Architecture Whose Dependency Graph Still Points Outward."**

## 1. Package Names Do Not Prove Dependency Direction

Suppose a project has the following structure:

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

A package tree only shows where classes are placed. It does not tell you which class imports which class. A Use Case placed inside `application.usecase` can still directly depend on `JpaCourseRepository`.

Convention in the diagram below: `A --> B` means source code in `A` depends on types from `B`.

~~~mermaid
flowchart TD
    subgraph BAD["Wrong graph even though package names look right"]
        UC1["application.usecase"] --> INF1["infrastructure.persistence"]
        DOM1["domain.course"] --> ORM1["Hibernate / JPA"]
    end
    subgraph GOOD["Desired dependency direction"]
        AD["adapters"] --> AP["application"]
        AP --> DO["domain"]
        BOOT["bootstrap / composition root"] --> AD
        BOOT --> AP
    end
~~~

In the proper graph, adapters and the Composition Root are outer-ring details. Application owns the ports it needs; adapters implement those ports. Domain holds core rules and knows nothing about Application, frameworks, or adapters.

## 2. Distinguishing the Dependency Graph from Runtime Control Flow

These two kinds of arrows are frequently confused:

- **Dependency graph** describes source-code/compile-time relationships: imports, fields, parameters, return types, inheritance, annotations, or type references.
- **Runtime control flow** describes the sequence in which components execute when a request runs.

For example, a Use Case calls `CourseRepository.save()` through an interface owned by Application. The runtime call goes to an implementation in the persistence adapter, yet Application's source code depends only on the inner interface. The adapter depends on the interface in order to implement it.

~~~mermaid
sequenceDiagram
    participant HTTP as HTTP Adapter
    participant UC as CreateCourseUseCase
    participant Port as CourseWriter port
    participant DB as JpaCourseWriter adapter
    HTTP->>UC: execute(command)
    UC->>Port: save(course)
    Note over Port,DB: Runtime dispatch to implementation
    Port-->>DB: bound implementation
    DB-->>UC: save result
    UC-->>HTTP: application result
~~~

An outward runtime call does not mean source-code dependencies must point outward. That is precisely the role of polymorphism and Dependency Inversion.

## 3. Violation Example: Application Depends on a Persistence Implementation

The following code sits in the right package by name, but with the wrong dependency direction:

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

Consequences:

- Application knows the concrete implementation and may also know the ORM entity.
- Use Case tests must instantiate or mock a concrete persistence class.
- Switching from JPA to JDBC or a document database can require modifying Application.
- Business rules risk getting mixed with ORM mapping, transactions, and lifecycle concerns.

Renaming `JpaCourseRepository` to `CourseRepository` while leaving the implementation in the inner ring does not fix the dependency. You must move **the abstraction the Use Case needs** inward and let infrastructure implement that abstraction.

## 4. Fixing with Ports Owned by Application

Application defines output ports aligned with the Use Case's capabilities:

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

The Use Case knows only the ports:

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

The read output port also belongs to Application:

~~~java
// application/port/out/CourseReader.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.course.Course;
import java.util.Optional;

public interface CourseReader {
    Optional<Course> findById(String courseId);
}
~~~

The persistence adapter depends on these ports:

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

The types `SpringDataCourseRepository`, `CourseMapper`, and the JPA entity appear only in `infrastructure`. The mapper converts between the persistence model and the Domain model. If the ORM changes, only the adapter and related configuration need to change, provided the port contract continues to be met.

## 5. Composition Root Wires Implementations Without Inverting the Dependency Rule

The Composition Root is the place that knows both inner abstractions and outer implementations in order to build the object graph:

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

This is a condensed configuration example; in a real application, Spring can inject the same adapter bean into both ports. The architectural point is that Application never calls `ApplicationContext.getBean()`, never reads configuration to pick an ORM, and never instantiates adapters itself.

The Composition Root may depend on both sides because it is an outer-ring detail. Never introduce reverse dependencies from Domain/Application into the `bootstrap` package.

## 6. Detecting Violations with ArchUnit

Manual reviews easily overlook an import or a field buried in a deep package. ArchUnit reads bytecode and checks dependencies between classes/packages in the test suite.

Add the test dependency suited to your build:

~~~gradle
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:<compatible-version>")
}
~~~

Create rules forbidding Domain and Application from depending on adapters, infrastructure, and frameworks:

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

This rule catches dependencies from core classes to outer-ring packages. It can detect violations through fields, constructor parameters, method signatures, annotations, inheritance, or method calls because those relationships generate bytecode dependencies.

Package lists must match the actual architecture. If a project uses different packages such as `adapter.out.persistence` or `config`, put those exact patterns into the rule. Do not widen an allowlist to mask an improper dependency.

Run the rules in the build with Gradle:

~~~bash
./gradlew test --tests "*DependencyDirectionTest" --tests "*LayerRulesTest"
~~~

## 7. Checking Layer Rules Instead of Only Banning Framework Packages

A holistic rule clearly specifies which layer may access which layer:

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

This rule allows Adapters to depend on Application and Domain; Application depends only on Domain; Domain accesses none of the declared layers. The Composition Root sits outside the three layers and is allowed to wire the graph. For stricter enforcement, declare a separate `Bootstrap` layer and specify that no layer may depend on `Bootstrap`.

Distinguish this rule from framework-banning rules: layer rules check direction among internal layers; framework package rules check whether the core pulls external technology inward. The two complement each other.

## 8. Detecting Dependency Cycles Between Packages

A graph may point inward in some spots while still containing cycles between packages. For example, Application imports an adapter to obtain an implementation while the adapter implements an Application input port. Cycles make module extraction and independent testing difficult.

ArchUnit can verify that package slices form no cycles:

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

Patterns need to be tailored to the root package and module layout. If every tiny subpackage becomes its own slice, results can be noisy; if the pattern is too broad, cycles in deeper packages can be hidden. Read the diagnostics to trace the cycle path and choose meaningful slice boundaries.

To verify that a rule itself catches violations, you can import an intentional violating fixture in a self-test:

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

Violating fixtures must only be imported explicitly in the self-test and never placed in production source sets. This test ensures the rule is not misconfigured as empty or scanning the wrong package.

## 9. Protecting Dependency Direction at the Build Module Level

Package rules check bytecode after compilation. With Gradle multi-module builds, improper dependencies can be blocked right in the build configuration:

~~~text
:domain
:application
:adapters:persistence
:adapters:web
:bootstrap
~~~

Allowed dependency directions:

~~~text
:application          -> :domain
:adapters:persistence -> :application, :domain
:adapters:web         -> :application
:bootstrap            -> :application, :domain,
                         :adapters:persistence, :adapters:web
~~~

Example in Application's build file:

~~~gradle
// application/build.gradle
dependencies {
    implementation(project(":domain"))
    // Does not depend on :adapters:persistence, Spring Data, or web.
}
~~~

And the persistence adapter:

~~~gradle
// adapters/persistence/build.gradle
dependencies {
    implementation(project(":application"))
    implementation(project(":domain"))
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
}
~~~

If Application declares a dependency on the persistence module, the build exposes the violation even before any concrete class is imported. Conversely, a Gradle module graph cannot catch violations inside a single module with mixed packages; in that case ArchUnit or finer module separation is required.

## 10. Using `jdeps` to Inspect the Bytecode Graph

`jdeps` is a JDK tool for viewing which packages a class/package depends on. It can be used to investigate a module or verify build output:

~~~bash
jdeps --recursive --verbose:class build/classes/java/main
~~~

Focus on finding dependency paths from Domain/Application packages to Spring, Hibernate, JDBC drivers, or infrastructure packages. `jdeps` is helpful when exploring an existing graph or verifying a major refactor.

This tool does not replace architecture tests: its output can be large, it does not fully express layer semantics, and it does not know which packages are the core. ArchUnit is suited to encoding policies as repeatable assertions in CI.

## 11. Process for Investigating an Invalid Dependency Graph

When an architecture test fails:

1. Read the source class and target class in the diagnostic; identify which dependency caused the rule to fail.
2. Check whether that dependency comes from an import, field, constructor, return type, annotation, or inheritance.
3. Ask which capability the Use Case actually needs instead of keeping the implementation's API.
4. Define a port in the inner layer that owns the need.
5. Move the implementation and mapping into an adapter.
6. Update the Composition Root to bind the adapter to the port.
7. Re-run unit tests and architecture tests; verify runtime wiring still works.
8. If the violation lies in inter-module dependencies, fix the build graph and re-run the build.

For example, if Application only needs to save a `Course`, it needs a `CourseWriter` with a `save` method matching the contract. It does not need to know about `EntityManager`, `JpaRepository`, transaction annotations, or how the entity maps to tables.

## 12. Commonly Misunderstood Cases

| Observation | Correct conclusion |
| --- | --- |
| Package named `domain` | Insufficient; inspect the class's dependencies |
| Runtime Use Case calls an adapter | Valid if going through a port owned by the inner layer |
| Adapter imports an Application port | Valid; the adapter implements the inner contract |
| Domain imports JPA annotations | Dependency points outward even though the entity is in the `domain` package |
| Composition Root imports every adapter | Valid if it acts solely as the assembly point |
| An interface resides in `infrastructure` | Not necessarily an inner port; check ownership and dependency direction |
| Architecture tests pass | Meaningful only if scanning the right packages and rules are strict enough |
| No package cycles | Does not prove the entire Dependency Rule; layer and framework checks are still needed |

In particular, never equate "outward runtime control flow" with "outward source-code dependency." Ports/adapters allow runtime calls to outer implementations while keeping source dependencies pointing inward.

## 13. Anti-Patterns to Avoid

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Only naming packages after layers | Creates a false sense of cleanliness | Inspect the dependency graph |
| Application injects infrastructure classes | Core gets locked to an implementation | Inner ports + adapters |
| Domain uses ORM annotations | Domain depends on persistence | Keep mapping in the persistence adapter |
| Application reads `ApplicationContext` | Core looks up framework beans itself | Composition Root wiring |
| Allowing every layer to access every layer | Rules stop protecting boundaries | Clear layer rules |
| Checking only for cycles | Wrong-direction dependencies without cycles still slip through | Check layer directions separately |
| Checking only packages, ignoring module builds | Bad module dependencies still compile | Gradle/Maven dependency constraints |
| Ignoring ArchUnit diagnostics | Fixing the wrong package or loosening rules | Trace every edge in the report |

## 14. Review Checklist

- [ ] Package names are not treated as sole proof of Clean Architecture.
- [ ] Source dependency graph and runtime control flow are clearly distinguished.
- [ ] Domain does not depend on Application, Adapters, ORM, or frameworks.
- [ ] Application does not depend on `adapter`/`infrastructure`/`bootstrap` packages.
- [ ] Output ports are owned by Application and describe required capabilities.
- [ ] Adapters depend on ports and convert models at the boundary.
- [ ] The Composition Root is the only place that knows concrete implementations for wiring.
- [ ] ArchUnit forbids dependencies from core to outer layers.
- [ ] Layer rules verify access direction across Domain, Application, and Adapters.
- [ ] Package slices form no unintended cycles.
- [ ] The build module graph prevents Application from depending on adapters.
- [ ] Architecture tests run in CI and scan the right packages.

## 15. Summary

A project truly conforms to Clean Architecture only when **the source-code dependency graph points inward**, regardless of package names or runtime call order.

- Package names are just labels; imports, fields, signatures, annotations, and module dependencies reflect real relationships.
- Application defines ports; adapters in the outer ring implement ports.
- The Composition Root may know implementations in order to assemble the object graph.
- ArchUnit verifies packages/layers/cycles; Gradle enforces inter-module dependencies; `jdeps` aids bytecode investigation.
- Outward runtime control flow through interfaces does not invert the Dependency Rule.

Final review question: **"If we replace the ORM or web framework, do we have to modify code in Domain/Application just because a core class imports an implementation or type from that technology?"** If yes, the packages may bear Clean Architecture names, but the dependency graph does not yet obey the rule.
