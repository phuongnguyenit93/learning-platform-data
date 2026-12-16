# Managing Java Dependencies, Annotation Processors, and Generated Code to Prevent Core Leakage

## 1. The Problem: A Build Library Can Also Violate the Dependency Rule

In Clean Architecture, domain and use cases hold business policies, whereas Spring, JPA, HTTP, and code generation tools are outer details. However, splitting packages into `domain`, `application`, and `infrastructure` alone is not enough:

```java
// Counter-example: application port bound to storage technology.
package example.application;

import org.springframework.data.domain.Page;
import example.adapter.jpa.InvoiceJpaEntity;

public interface InvoiceReader {
    Page<InvoiceJpaEntity> findAll();
}
```

The interface is named `InvoiceReader`, yet its return type forces application to know Spring Data and JPA entities. Leaks can also happen more subtly: the domain uses annotations from a code-generation library, imports a generated `*MapperImpl` class, or the core module build automatically pulls the ORM into its public API.

**The lesson's challenge** is managing three things simultaneously:

1. **Source dependencies:** which packages/modules are permitted to import which packages/modules?
2. **Build dependencies:** does a dependency belong on the compile classpath, runtime classpath, or annotation processor path?
3. **Generated code:** in which module are generated files created, by which tool, and do they appear in domain/use-case signatures?

This lesson belongs to the **Java Code Organization** chapter, module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. The module objective is applying Clean Architecture to separate business policies from UI, databases, and frameworks under the Dependency Rule; learners build entities, use cases, boundaries, adapters, composition roots, and dependency tests so systems are easier to change.

**After this lesson, you will be able to** organize Java modules by dependency direction, select appropriate dependency scopes, place annotation processors in the right modules, detect leakage of generated types, and verify rules with unit tests, compile tests, and dependency analysis tools.

## 2. Four Types of Dependencies Not to Conflate

| Type | When does it occur? | Example | Risk to control |
| --- | --- | --- | --- |
| **Source dependency** | Java source imports or references a type | `GetInvoice` imports `InvoiceJpaEntity` | The Dependency Rule is inverted |
| **Compile classpath** | `javac` needs a library to compile | `implementation(libs.mapstruct)` in adapter | External libraries can slip into core and public signatures |
| **Annotation processor path** | `javac` runs a processor at compile time | `annotationProcessor(libs.mapstruct.processor)` | Processor may generate code in the wrong module, increasing build coupling |
| **Runtime dependency** | Application loads classes/drivers/frameworks at runtime | JDBC driver, Spring Boot, MapStruct runtime | Missing dependencies or unnecessary runtimes bundled into artifacts |

**An annotation processor is not a business dependency.** It is a tool executed during compilation to inspect annotations/type information and potentially generate Java sources, metadata, or resources. For example:

- **MapStruct** reads `@Mapper` to generate type-mapping implementations.
- **Lombok** participates in compilation to reduce boilerplate; how it integrates with the compiler differs from standard processors that only emit new files.
- **JPA Metamodel/QueryDSL/Dagger** can generate helper types for queries or dependency injection, depending on tool and configuration.

Not every annotation needs a processor, and not every annotation generates Java sources. JPA's `@Entity` is primarily metadata for persistence frameworks; MapStruct's `@Mapper` needs a processor to generate implementations. When builds change, distinguish the **library containing annotations** from the **tool processing annotations**.

### 2.1. Generated Code Is Not Automatically “Inner-Ring” Code

An auto-generated `InvoiceRowMapperImpl.java` file is still **adapter code** if it maps `InvoiceJpaEntity` into `Invoice`. It does not become domain code merely because nobody wrote it by hand.

Conversely, if a use case imports `InvoiceRowMapperImpl`, `QInvoiceJpaEntity`, protobuf-generated messages, or a framework builder, policy now depends on details. **Evaluate generated code by its responsibility and the types it references, not by who authored the file.**

## 3. Designing Boundaries with Java Modules

Example invoice-reading application:

```text
invoice-domain/
  example.domain.Invoice

invoice-application/
  example.application.InvoiceReader
  example.application.GetInvoiceInputPort
  example.application.GetInvoiceInteractor

invoice-adapter-jpa/
  example.adapter.jpa.InvoiceJpaEntity
  example.adapter.jpa.InvoiceJpaRepository
  example.adapter.jpa.InvoiceRowMapper
  example.adapter.jpa.JpaInvoiceReader
  build/generated/.../InvoiceRowMapperImpl.java

invoice-bootstrap/
  example.bootstrap.InvoiceConfiguration
  Spring Boot entry point
```

Valid build dependency edges:

```mermaid
flowchart LR
    DOMAIN["invoice-domain"]
    APP["invoice-application"]
    ADAPTER["invoice-adapter-jpa"]
    BOOT["invoice-bootstrap"]
    APP -->|"uses domain"| DOMAIN
    ADAPTER -->|"implements ports"| APP
    ADAPTER -->|"maps domain"| DOMAIN
    BOOT -->|"wiring"| APP
    BOOT -->|"wiring"| ADAPTER
```

Here an arrow `A → B` means **A depends on B**. Application **does not depend on adapters**. Domain depends on none of the other three modules.

### 3.1. Responsibilities and Libraries per Module

| Module | Contains | May use | Avoid |
| --- | --- | --- | --- |
| `invoice-domain` | Entities, value objects, domain policies | JDK, carefully chosen pure libraries | Spring/JPA annotations, MapStruct mappers, generated persistence types |
| `invoice-application` | Use cases, input/output ports, commands/results | Domain and JDK | Controllers, repository implementations, Spring Data `Page` |
| `invoice-adapter-jpa` | JPA entities, Spring Data repositories, mappers | Application/domain, Spring Data, JPA, MapStruct | Exposing ORM entities in application port signatures |
| `invoice-bootstrap` | DI configuration, environment, launcher | Modules to wire, frameworks | Pricing rules or business invariants |

Splitting into multiple Gradle/Maven modules helps **the compiler catch wrong dependency directions sooner**. A package-only project can still be sound if architecture tests/enforcement are in place, though directory names alone do not stop reversed imports.

## 4. Java 17 Example: MapStruct Belongs in the Adapter, Domain Stays Independent

Business assumptions: an invoice has an ID, an integer total amount in VND, and status `DRAFT` or `PAID`. The use case reads an invoice and returns details; the JPA adapter fetches from the `invoices` table and MapStruct generates the mapper.

Each code block represents a **separate logical file**. This example focuses on Java type boundaries and omits security, pagination, write transactions, or full production runtime configuration.

### 4.1. Domain: No Framework Annotations Needed

```java
// invoice-domain: example/domain/Invoice.java
package example.domain;

public record Invoice(String id, long totalVnd, Status status) {
    public enum Status { DRAFT, PAID }

    public Invoice {
        if (id == null || id.isBlank() || totalVnd < 0
                || status == null) {
            throw new IllegalArgumentException("Invalid invoice");
        }
    }
}
```

No `@Entity`, `@Getter`, or `@Mapper`. Domain compiles and tests using only JDK 17. Using `record` reduces boilerplate when immutable semantics fit; not every entity has to be a record.

### 4.2. Application: Input/Output Ports Without Exposing Schema

```java
// invoice-application: example/application/InvoiceReader.java
package example.application;

import example.domain.Invoice;
import java.util.Optional;

@FunctionalInterface
public interface InvoiceReader {
    Optional<Invoice> findById(String id);
}
```

```java
// invoice-application: example/application/GetInvoiceInputPort.java
package example.application;

public interface GetInvoiceInputPort {
    InvoiceDetails execute(String id);
}
```

```java
// invoice-application: example/application/InvoiceDetails.java
package example.application;

public record InvoiceDetails(
        String id, long totalVnd, String statusCode) {}
```

```java
// invoice-application: example/application/GetInvoiceInteractor.java
package example.application;

import example.domain.Invoice;
import java.util.Objects;

public final class GetInvoiceInteractor implements GetInvoiceInputPort {
    private final InvoiceReader invoices;

    public GetInvoiceInteractor(InvoiceReader invoices) {
        this.invoices = Objects.requireNonNull(invoices, "invoices");
    }

    @Override
    public InvoiceDetails execute(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Missing invoice ID");
        }
        Invoice invoice = invoices.findById(id)
                .orElseThrow(() -> new InvoiceNotFound(id));
        return new InvoiceDetails(
                invoice.id(),
                invoice.totalVnd(),
                invoice.status().name());
    }

    public static final class InvoiceNotFound
            extends RuntimeException {
        public InvoiceNotFound(String id) {
            super("Invoice not found: " + id);
        }
    }
}
```

Application knows only `InvoiceReader` **owned by application itself** and domain `Invoice`. It imports neither `JpaRepository`, `Pageable`, `InvoiceJpaEntity`, nor generated mappers. `InvoiceDetails` belongs to the use case; a web presenter can translate it into dedicated HTTP JSON.

### 4.3. JPA Entity: A Storage Adapter Detail

```java
// invoice-adapter-jpa: example/adapter/jpa/InvoiceJpaEntity.java
package example.adapter.jpa;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "invoices")
public class InvoiceJpaEntity {
    @Id
    private String id;

    @Column(name = "total_vnd", nullable = false)
    private long totalVnd;

    @Column(name = "status_code", nullable = false)
    private String statusCode;

    protected InvoiceJpaEntity() {} // Constructor for JPA.

    public String getId() {
        return id;
    }

    public long getTotalVnd() {
        return totalVnd;
    }

    public String getStatusCode() {
        return statusCode;
    }
}
```

The JPA entity knows table/column names and `jakarta.persistence` annotations. Domain does not need to change if the schema renames `total_vnd`; the adapter handles mapping. Choosing a dedicated JPA type adds conversion cost, yet protects boundaries when domain and storage have different reasons to change.

### 4.4. Spring Data Repository Is Not an Application Port

```java
// invoice-adapter-jpa: example/adapter/jpa/InvoiceJpaRepository.java
package example.adapter.jpa;

import org.springframework.data.jpa.repository.JpaRepository;

public interface InvoiceJpaRepository
        extends JpaRepository<InvoiceJpaEntity, String> {}
```

`JpaRepository` exposes many technical capabilities that the use case does not need. Only `JpaInvoiceReader` uses it; never let `GetInvoiceInteractor` depend directly on this repository.

### 4.5. MapStruct Annotations and Generated Code Both Live in the Adapter

```java
// invoice-adapter-jpa: example/adapter/jpa/InvoiceRowMapper.java
package example.adapter.jpa;

import example.domain.Invoice;
import org.mapstruct.Mapper;
import org.mapstruct.Mapping;
import org.mapstruct.ReportingPolicy;

@Mapper(unmappedTargetPolicy = ReportingPolicy.ERROR)
public interface InvoiceRowMapper {
    @Mapping(source = "statusCode", target = "status")
    Invoice toDomain(InvoiceJpaEntity row);

    default Invoice.Status decode(String statusCode) {
        if (statusCode == null) {
            throw new IllegalStateException("Missing status");
        }
        try {
            return Invoice.Status.valueOf(statusCode);
        } catch (IllegalArgumentException ex) {
            throw new IllegalStateException(
                    "Unsupported stored status", ex);
        }
    }
}
```

When the MapStruct processor runs, it generates an implementation likely named `InvoiceRowMapperImpl` **in the generated sources output of the `invoice-adapter-jpa` module**. That implementation invokes the corresponding mapping logic; the application uses **the `InvoiceRowMapper` interface**, without manually importing the generated file.

`unmappedTargetPolicy = ERROR` causes the build to fail if a target property is left unmapped, catching certain schema/domain changes. It **does not verify full business semantics**: a monetary field in the wrong unit or a source status with a different meaning still requires tests and reviews.

So the bootstrap module does not have to import MapStruct, the adapter can provide a tiny factory while generated code remains in the adapter:

```java
// invoice-adapter-jpa: example/adapter/jpa/InvoiceRowMappers.java
package example.adapter.jpa;

import org.mapstruct.factory.Mappers;

public final class InvoiceRowMappers {
    private InvoiceRowMappers() {}

    public static InvoiceRowMapper create() {
        return Mappers.getMapper(InvoiceRowMapper.class);
    }
}
```

### 4.6. Adapter Implements the Application Port

```java
// invoice-adapter-jpa: example/adapter/jpa/JpaInvoiceReader.java
package example.adapter.jpa;

import example.application.InvoiceReader;
import example.domain.Invoice;
import java.util.Objects;
import java.util.Optional;

public final class JpaInvoiceReader implements InvoiceReader {
    private final InvoiceJpaRepository repository;
    private final InvoiceRowMapper mapper;

    public JpaInvoiceReader(
            InvoiceJpaRepository repository, InvoiceRowMapper mapper) {
        this.repository = Objects.requireNonNull(repository);
        this.mapper = Objects.requireNonNull(mapper);
    }

    @Override
    public Optional<Invoice> findById(String id) {
        return repository.findById(id).map(mapper::toDomain);
    }
}
```

The `InvoiceReader.findById` signature returns the domain model and Java's `Optional`. Although JPA/MapStruct are adapter dependencies, application compiles without them. **Database errors must not be turned into `Optional.empty()`**; “not found” and “storage failure” are two different situations.

### 4.7. Composition Root May Wire Both Sides

```java
// invoice-bootstrap: example/bootstrap/InvoiceConfiguration.java
package example.bootstrap;

import example.adapter.jpa.InvoiceJpaRepository;
import example.adapter.jpa.InvoiceRowMapper;
import example.adapter.jpa.InvoiceRowMappers;
import example.adapter.jpa.JpaInvoiceReader;
import example.application.GetInvoiceInputPort;
import example.application.GetInvoiceInteractor;
import example.application.InvoiceReader;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;
import org.springframework.boot.autoconfigure.domain.EntityScan;
import example.adapter.jpa.InvoiceJpaEntity;

@Configuration
@EnableJpaRepositories(basePackageClasses = InvoiceJpaRepository.class)
@EntityScan(basePackageClasses = InvoiceJpaEntity.class)
public class InvoiceConfiguration {
    @Bean
    public InvoiceRowMapper invoiceRowMapper() {
        return InvoiceRowMappers.create();
    }

    @Bean
    public InvoiceReader invoiceReader(
            InvoiceJpaRepository repository, InvoiceRowMapper mapper) {
        return new JpaInvoiceReader(repository, mapper);
    }

    @Bean
    public GetInvoiceInputPort getInvoice(InvoiceReader reader) {
        return new GetInvoiceInteractor(reader);
    }
}
```

Root knows Spring, the concrete repository, and the mapper interface. The adapter factory calls `Mappers.getMapper(...)` to locate the MapStruct-generated implementation; this configuration requires a build that has completed annotation processing successfully. Because `mapstruct` is an `implementation` dependency of the adapter, bootstrap does not need to import MapStruct types directly and does not rely on transitive compile dependencies hidden by the Gradle Java Library plugin. A real application also needs a `DataSource` and appropriate Spring Boot configuration. **Do not instantiate `InvoiceRowMapperImpl` with `new` inside a use case**, nor require application to import the generated class.

## 5. Gradle Configuration: Dependencies in the Right Place and Scope

Gradle has several dependency configurations; picking the wrong one can put a processor on the runtime classpath or expose unnecessary frameworks to inner modules.

```text
settings.gradle.kts:
  include(":invoice-domain",
          ":invoice-application",
          ":invoice-adapter-jpa",
          ":invoice-bootstrap")
```

The declarations below use **Gradle Kotlin DSL**. The `libs.*` aliases represent the project's version catalog; real versions must be defined and pinned in the catalog/BOM to run, so this is a **layered pattern**, not a complete standalone runnable build script.

```kotlin
// :invoice-domain/build.gradle.kts
plugins { `java-library` }

java {
    toolchain { languageVersion = JavaLanguageVersion.of(17) }
}

// No Spring, JPA, MapStruct, or annotation processors needed.
```

```kotlin
// :invoice-application/build.gradle.kts
plugins { `java-library` }

dependencies {
    // Public port InvoiceReader uses domain's Invoice in its method signature.
    api(project(":invoice-domain"))
}
```

```kotlin
// :invoice-adapter-jpa/build.gradle.kts
plugins { `java-library` }

dependencies {
    implementation(project(":invoice-application"))
    implementation(project(":invoice-domain"))

    implementation(libs.spring.data.jpa)
    implementation(libs.jakarta.persistence.api)

    // @Mapper and compile-time annotations.
    implementation(libs.mapstruct)
    // Processor runs on the annotation processor path, not as an
    // API that domain/application must use.
    annotationProcessor(libs.mapstruct.processor)

    testImplementation(libs.junit.jupiter)
    testRuntimeOnly(libs.junit.platform.launcher)
}

tasks.test { useJUnitPlatform() }
```

```kotlin
// :invoice-bootstrap/build.gradle.kts
plugins { `java-library` }

dependencies {
    implementation(project(":invoice-application"))
    implementation(project(":invoice-adapter-jpa"))
    implementation(libs.spring.boot.starter)
    implementation(libs.spring.boot.starter.data.jpa)
}
```

### 5.1. `api`, `implementation`, `compileOnly`, and `annotationProcessor`

| Gradle scope | Practical meaning | Reasonable example |
| --- | --- | --- |
| `api` | Dependency required for consumers to compile against the library module's **public API** | Application public port returning domain `Invoice` |
| `implementation` | Dependency used internally by the module; not promoted as a Java Library API dependency | Adapter using Spring Data, MapStruct annotation API |
| `compileOnly` | Present during compilation but excluded from the runtime classpath by this configuration | Compile-only annotations, if tools and runtime semantics allow |
| `annotationProcessor` | Provides the processor to `javac` when compiling the module | MapStruct processor in `invoice-adapter-jpa` |
| `runtimeOnly` | Needed at runtime but not when compiling sources | JDBC driver in runtime composition |
| `testImplementation` | Dependency solely for test compilation/runtime | JUnit, AssertJ, fakes/test helpers |
| `testAnnotationProcessor` | Processor needed for test sources if tests declare processed annotations | Mapper declared specifically under `src/test/java` |

**Rule:** place dependencies needed by source APIs where the API is owned; place processors in the module containing the annotations to process; place runtime drivers in the appropriate startup/adapter layer. Do not add `mapstruct-processor`, `hibernate-jpamodelgen`, or `lombok` to core modules merely for build “convenience”.

If an annotation library is only needed at compile time, `compileOnly` can fit; in the MapStruct example, keeping `mapstruct` in `implementation` of the adapter avoids premature assumptions about runtime use of the mapper factory. Processors are always declared separately via `annotationProcessor`. Do not use `api` for annotation processors or frameworks just because adapter classes use them.

### 5.2. Maven Follows the Same Principles

In Maven, `maven-compiler-plugin` can declare `annotationProcessorPaths` or the processor path mechanism matching the compiler plugin and JDK version. What matters is not Gradle vs. Maven syntax, but that:

- Compiling `invoice-domain` does not load JPA/MapStruct processors.
- Compiling `invoice-adapter-jpa` has the annotation API and corresponding processor.
- Output is generated within the adapter's source output area.
- The application artifact does not expose generated/framework types in public contracts.

With newer JDK builds, processor discovery and configuration options can change across tool versions. **Pin the toolchain, compiler plugin, and processor versions**; verify clean builds in CI rather than relying on one machine's incremental compile results.

## 6. Managing Generated Sources

With the Gradle Java plugin, sources generated by annotation processing typically reside under a path like:

```text
invoice-adapter-jpa/build/generated/sources/annotationProcessor/java/main/
  example/adapter/jpa/InvoiceRowMapperImpl.java
```

Exact paths depend on build tool, version, and configuration. This file is an **output**, not a place to hand-edit mapping logic.

**Operational principles:**

1. Commit the **source of truth**: `InvoiceRowMapper` interface, JPA entity, conversion rules, and processor configuration.
2. By default, do not commit `build/` or `target/generated-sources/` if the project can regenerate code during builds; if a workflow requires committing generated outputs, enforce regeneration checks and dedicated review rules.
3. Never edit `InvoiceRowMapperImpl.java` directly: the next compile can overwrite it.
4. Do not let inner sources import generated implementations; always depend on appropriate abstractions.
5. Inspect generated code when debugging mapping or performance, but modify the original mapper/adapter declarations.
6. When renaming properties, run a clean build to catch mappers that fail to compile or map incorrectly.

### 6.1. Why Not Move Generated Sources into Domain?

Running the MapStruct processor inside `invoice-domain` just for convenience when mapping from JPA entities forces domain to know JPA types or open outer build dependencies. That is **dependency inversion in the wrong direction**.

Keeping the mapper and processor in `invoice-adapter-jpa` solves both source and build dependencies: the adapter knows domain, application, and the storage model; domain does not need to know the adapter.

### 6.2. The Case of Lombok

Lombok can reduce getter/builder code, yet introduces a build-time tool dependency and can affect IDEs, incremental compilation, or JDK upgrades. A typical configuration in a **module that genuinely needs Lombok**:

```kotlin
dependencies {
    compileOnly(libs.lombok)
    annotationProcessor(libs.lombok)
    testCompileOnly(libs.lombok)
    testAnnotationProcessor(libs.lombok)
}
```

There is no absolute ban on Lombok in domain; however, if the goal is an independent, easy-to-compile Java core, `record`, explicit constructors, or plain Java classes usually lower tool dependency. If choosing Lombok, evaluate which annotations are genuinely needed, which compiler/toolchain versions support it, and its impact on generated public APIs.

### 6.3. Generators in Bootstrap or Other Adapters

- **MapStruct for JDBC/JPA DTO mapping:** place in the persistence adapter.
- **OpenAPI/protobuf client models:** place in network/API adapters; convert to commands/domain values at the boundary.
- **Dagger DI code:** place in the composition/bootstrap module where it wires the object graph.
- **QueryDSL/JPA metamodels:** place in the persistence adapter; never let use cases import `QInvoiceJpaEntity` or `InvoiceJpaEntity_`.

The principle is **to keep generated types in the layer owning their details**, never pulling them into inner contracts solely for reuse.

## 7. Testing and Enforcing Dependency Direction

### 7.1. Unit Testing Use Cases Without ORM or Processors

```java
// invoice-application: example/application/GetInvoiceInteractorTest.java
package example.application;

import example.domain.Invoice;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class GetInvoiceInteractorTest {
    @Test
    void readsInvoiceViaApplicationPort() {
        InvoiceReader fake = id -> Optional.of(
                new Invoice("INV-42", 150_000L, Invoice.Status.PAID));
        GetInvoiceInputPort useCase = new GetInvoiceInteractor(fake);

        InvoiceDetails result = useCase.execute("INV-42");

        assertEquals("INV-42", result.id());
        assertEquals(150_000L, result.totalVnd());
        assertEquals("PAID", result.statusCode());
    }
}
```

The test imports only domain/application and JUnit. Neither the generated mapper, Spring context, nor database is needed to verify use-case logic.

### 7.2. Testing Mappers with the Real Processor

```java
// invoice-adapter-jpa: example/adapter/jpa/InvoiceRowMapperTest.java
package example.adapter.jpa;

import example.domain.Invoice;
import org.junit.jupiter.api.Test;
import org.mapstruct.factory.Mappers;
import static org.junit.jupiter.api.Assertions.*;

class InvoiceRowMapperTest {
    private final InvoiceRowMapper mapper =
            Mappers.getMapper(InvoiceRowMapper.class);

    @Test
    void mapsStoredStatusAndAmountToDomain() {
        // Test fixture uses a package-local constructor/helper;
        // in the example, the entity can add a factory for mapping.
        InvoiceJpaEntity row = testRow(
                "INV-42", 150_000L, "PAID");

        Invoice invoice = mapper.toDomain(row);

        assertEquals("INV-42", invoice.id());
        assertEquals(150_000L, invoice.totalVnd());
        assertEquals(Invoice.Status.PAID, invoice.status());
    }

    @Test
    void rejectsUnknownStoredStatus() {
        assertThrows(IllegalStateException.class,
                () -> mapper.toDomain(
                        testRow("INV-43", 1L, "UNSUPPORTED")));
    }

    private InvoiceJpaEntity testRow(
            String id, long totalVnd, String statusCode) {
        return new InvoiceJpaEntity(id, totalVnd, statusCode);
    }
}
```

For the fixture above to compile directly, add a package-private constructor **on the JPA entity in the adapter module**:

```java
// Added to example.adapter.jpa.InvoiceJpaEntity:
InvoiceJpaEntity(String id, long totalVnd, String statusCode) {
    this.id = id;
    this.totalVnd = totalVnd;
    this.statusCode = statusCode;
}
```

This constructor serves only to build entities with adapter-appropriate semantics; do not move the constructor or `InvoiceJpaEntity` into domain. Mapper tests can run without a database if only testing object conversion. Separate JPA integration tests must verify entity mapping and queries against a database matching production.

### 7.3. ArchUnit Checks Compiled Source Dependencies

Architecture tests can live in a test module that sees all classes:

```java
// example/architecture/DependencyRulesTest.java — ArchUnit + JUnit 5
package example.architecture;

import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "example")
class DependencyRulesTest {
    @ArchTest
    static final ArchRule domainIsIndependent =
        noClasses().that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "..application..", "..adapter..", "..bootstrap..",
                "org.springframework..", "jakarta.persistence..",
                "org.mapstruct..");

    @ArchTest
    static final ArchRule applicationHasNoInfrastructureImports =
        noClasses().that().resideInAPackage("..application..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "..adapter..", "..bootstrap..",
                "org.springframework..", "jakarta.persistence..",
                "org.mapstruct..");
}
```

This test detects inner classes that directly depend on frameworks/adapters. Configure the test classpath to include all modules to scan; also inspect **module build dependencies**, not imports alone. An indirectly pulled runtime dependency might not show up in source code, while an annotation on a method signature can still create coupling requiring public API review.

### 7.4. Checking Dependencies and Clean Builds

The example commands below are for **learners to run in a project with a matching Gradle configuration**, not commands executed within this lesson:

```bash
./gradlew :invoice-domain:dependencies --configuration compileClasspath
./gradlew :invoice-application:dependencies --configuration compileClasspath
./gradlew :invoice-adapter-jpa:dependencies --configuration annotationProcessor
./gradlew clean test
```

Expected results: domain requires no Spring/MapStruct/JPA; application depends only on domain and approved libraries; the processor resides in the adapter; a clean build generates `InvoiceRowMapperImpl`; unit tests and architecture tests pass. You can use Gradle dependency insight, Maven dependency tree, or `jdeps` to further investigate bytecode dependencies.

## 8. Common Issues and Remedies

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `ClassNotFoundException: InvoiceRowMapperImpl` | Processor did not run or generated output is missing from classpath | Check adapter's `annotationProcessor`, clean compile, and output directory |
| `No implementation was created for ... Mapper` | Mapper has unresolvable types/properties, or processor conflict | Inspect compiler diagnostics, processor version config, and source mappings |
| Use case imports `QInvoiceJpaEntity` | Generated query type leaked across boundary | Move query into adapter and return application/domain-owned types |
| Domain compiles only when Spring Boot is present | Core uses framework annotations/types or transitive dependencies | Remove framework from public API, separate adapter, fix build graph |
| Local build passes, CI fails | Stale IDE cache/generated files or differing JDK/processor versions | Pin toolchain, clean CI builds, and lock dependency versions |
| Two mapper implementations registered | Mixing `componentModel="spring"` with manual factory/beans | Pick one explicit wiring mechanism, avoid duplicate beans |
| Mapping renames a field yet compiles | Auto-mapping does not express full semantics | Use explicit mappings, `unmappedTargetPolicy`, and contract tests |

### 8.1. Never Edit Generated Sources to Fix Bugs

If `InvoiceRowMapperImpl` generates the wrong mapping, fix `InvoiceRowMapper`, the JPA model, or the conversion rules. Editing the generated file directly may make tests pass temporarily and disappear after a clean build, causing dev environments and CI to diverge.

### 8.2. Distinguish Real Generated APIs from Generated Details

Sometimes an **external system integration contract** itself is code generated from an OpenAPI/protobuf schema. In that case:

- The schema and generated DTOs can act as the **public contract at the adapter/network boundary**.
- Application should receive appropriate commands/results or domain snapshots.
- The adapter translates between generated messages and application models.
- If a use case genuinely needs to update protocol contract fields, that is an intentional architectural decision rather than a license to import every generated type into domain.

Generated code can be useful and standardize protocols; the issue is **where it is owned and from where it is depended upon**.

## 9. Process for Applying This to an Existing Java Project

1. **Draw the actual module graph.** List modules/packages and all imports from domain/application to frameworks/adapters.
2. **Audit public signatures** of ports: remove `Page`, `JpaEntity`, SDK DTOs, and generated messages if they are purely infrastructure details.
3. **Place JPA models and mappers in the persistence adapter.** Domain retains entities/value objects independent of code generation tools.
4. **Adjust Gradle/Maven dependencies by owner.** Processors go in modules with annotations; do not add dependencies “for the whole repo” just to speed up setup.
5. **Move implementation-instantiating code into the composition root.** Root knows adapters and can call `Mappers.getMapper`; use cases receive only `InvoiceReader`.
6. **Pin toolchains and versions.** Confirm clean builds produce identical generated code on CI.
7. **Write tests by boundary.** Unit test use cases with fake ports, test mappers against generated implementations, and write JPA integration tests and architecture tests.
8. **Swap one detail to verify.** Change JPA mapping/adapters or build tools; domain and use cases should require no changes if business contracts remain intact.

Some small projects accept sharing JPA/domain entities to reduce mapping. That can be a reasoned trade-off, yet **it does not achieve the JPA-independent core goal** of this example. Document the trade-off explicitly instead of calling any annotated code Clean Architecture.

## 10. Practice Exercises

**Exercise A — Choose dependency scopes.** An adapter module has a MapStruct `@Mapper`, a Spring Data repository, and JUnit tests. Classify dependencies into `implementation`, `annotationProcessor`, and `testImplementation`. Why does domain not need `mapstruct-processor`?

**Exercise B — Fix a leaked port.** Application has `Page<InvoiceJpaEntity> search(Pageable pageable)`. Define `SearchInvoicesQuery` and `InvoiceSlice` (or a structured application result), then show which adapter handles conversion with Spring Data.

**Exercise C — Debug a generated mapper.** After renaming `statusCode` to `stateCode` on the JPA entity, a clean build reports the mapper cannot find the property. State where to fix it, how to inspect diagnostics, which tests to run, and why `InvoiceRowMapperImpl.java` must not be edited.

**Exercise D — Block wrong-way dependencies.** Write an ArchUnit rule forbidding `example.application` from importing `example.adapter` and `org.springframework`. Try adding a bad import to a use case and explain why the test must fail.

**Exercise E — Swap storage technology.** Write `JdbcInvoiceReader implements InvoiceReader` without MapStruct. Identify which modules change, where implementations are rewired, and which tests prove `GetInvoiceInteractor` remains untouched.

## 11. Key Takeaways

**Java dependency management is part of enforcing the Dependency Rule.** Domain and application know only inner contracts and types; JPA, Spring Data, MapStruct, Lombok, and generated persistence code belong to the modules that actually own those details. `api`, `implementation`, `compileOnly`, and `annotationProcessor` differ in classpath and purpose, and should not be declared carelessly.

**Generated code does not break architecture when kept at the right boundary.** Place processors and generated implementations in the appropriate adapter/bootstrap modules, do not import generated classes into use cases, and verify with clean builds, architecture tests, and contract tests. When changing ORMs, processors, or storage structures, the goal is to **change adapters and the composition root without pulling technical changes into business policies**.
