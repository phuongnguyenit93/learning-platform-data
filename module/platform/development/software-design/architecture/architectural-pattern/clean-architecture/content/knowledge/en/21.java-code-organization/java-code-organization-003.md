# Declaring Unidirectional Dependencies in Multi-Module Build Configurations

In Clean Architecture, **outer source code is allowed to depend on inner policies; inner policies must not depend back on outer details**. When organizing a Java project into multiple Gradle or Maven modules, this principle must be expressed directly in the **build dependency graph**, not merely in architecture diagrams or package naming.

Consider a class registration system with the following parts: domain contains `Enrollment` and confirmation rules; application contains the `ConfirmEnrollment` use case along with output ports; adapters contain REST controllers, JPA repositories, and message consumers; bootstrap contains Spring Boot configuration to wire implementations. The appropriate build relationships are:

- `application` depends on `domain`;
- `adapters` depend on `application` and `domain`;
- `bootstrap` depends on `application` and concrete adapters.

There is no dependency from `domain` to `application`, from `application` to `adapters`, or from adapters to `bootstrap`. As a result, domain does not need to know about Spring Boot, JPA, HTTP, or databases; application does not need to know which adapter implements an output port. **The Composition Root on the outer ring** is allowed to know concrete implementations to wire them into use cases.

This lesson belongs to the **Java Code Organization** chapter of the Clean Architecture module. The goal is to declare **unidirectional, acyclic** dependencies in multi-module build configurations; read and control the module graph; distinguish compile-time dependencies from runtime calls; configure Gradle Kotlin DSL and Maven reactor; choose `api`, `implementation`, `compile`, and `runtime` with the right scope; and use architecture/build tests to detect reversed dependencies. The examples serve the Clean Architecture module covering entities, use cases, boundaries, adapters, composition roots, and dependency direction testing.

## 1. Build Dependencies Are an Architectural Decision

A Java project might split packages as follows:

```text
com.example.enrollment.domain
com.example.enrollment.application
com.example.enrollment.adapters.http
com.example.enrollment.adapters.persistence
com.example.enrollment.bootstrap
```

However, if everything sits inside a single Gradle module that declares Spring Boot, Hibernate, database drivers, and every other library, the compiler does not stop a domain class from importing `JpaRepository`. Packages help organize names and access rights, but **they do not create build-level dependency boundaries on their own**.

When splitting into modules, we can express the rules more clearly:

- `:domain` is the innermost module, depending only on approved foundational Java libraries.
- `:application` depends on `:domain`, because use cases use entities, value objects, and domain policies.
- `:adapters:persistence-jpa` depends on `:application` to implement output ports, and on `:domain` to map data into entities.
- `:adapters:web-spring` depends on `:application` to invoke input ports, and may depend on `:domain` when constructing value objects at the boundary.
- `:bootstrap` depends on application and adapters to configure dependency injection.

The build graph is a **source code dependency graph**, not a runtime execution order diagram. It states which module needs which module to compile or run; it does not state that every method must be called in that direction at runtime.

### 1.1. The Dependency Rule Expressed Through Import Direction

```mermaid
flowchart BT
    D["domain"]
    A["application"]
    P["adapters:persistence-jpa"]
    W["adapters:web-spring"]
    B["bootstrap"]
    A --> D
    P --> A
    P --> D
    W --> A
    W --> D
    B --> A
    B --> P
    B --> W
```

In the diagram, an arrow means **the module at the tail depends on the module at the head**. Thus `application → domain` is valid: application imports domain. `persistence-jpa → application` is valid: the adapter imports ports owned by application to implement them. `bootstrap → persistence-jpa` is valid: the composition root knows the concrete adapter.

The same graph can be drawn bottom-up:

```text
                 bootstrap
                 /       \
                v         v
       adapters:web    adapters:persistence
                \         /
                 v       v
                  application
                       |
                       v
                     domain
```

This layout represents **build dependency direction**. Some architectural diagrams draw runtime arrows in the direction of method calls, so always state what the arrows mean to avoid confusion.

### 1.2. The Build Graph Must Be a DAG

A valid graph for production modules must generally be a **Directed Acyclic Graph (DAG)**. A module may depend on multiple inner modules; multiple adapters may depend on application; bootstrap may depend on multiple adapters. However, cycles must not exist:

```mermaid
flowchart LR
    A["application"] --> D["domain"]
    P["persistence adapter"] --> A
    B["bootstrap"] --> P
    X["domain"] -. "reversed dependency" .-> B
    style X stroke-dasharray: 4 4
```

If `domain` needs `bootstrap` to compile, then domain knows about outer implementation details. If `application` needs an adapter to invoke a use case, changing persistence or HTTP will force changes to application. Cycles destroy the ability to determine an independent compilation order and usually signal that **module boundaries are misplaced**.

**Note:** a unidirectional dependency graph does not mean only one path is allowed. Both `adapters:web-spring` and `adapters:persistence-jpa` may depend on application; what must be avoided is a dependency path curving back to form a cycle.

## 2. Distinguishing Compile-Time, Runtime, and Dependency Injection

### 2.1. Compile-Time Dependency

A module needs another module to compile its source. For example, `ChangeDeliveryAddressHandler` imports `Order` and `OrderStore`; the `application` module must have `domain` on its compile classpath.

### 2.2. Runtime Dependency

When the program runs, implementation objects are invoked. For example, a use case holds a reference to `OrderStore`; at runtime, Spring injects `JpaOrderStore`. This is an object and invocation relationship, not necessarily reflecting an implementation import in application.

### 2.3. Dependency Injection / Wiring

The composition root instantiates or receives implementations and attaches them to abstractions:

```java
// bootstrap: outermost module knows both the port and the concrete adapter
@Bean
OrderStore orderStore(SpringOrderJpaRepository jpa) {
    return new JpaOrderStore(jpa);
}

@Bean
ChangeDeliveryAddress changeDeliveryAddress(OrderStore store) {
    return new ChangeDeliveryAddressHandler(store);
}
```

`bootstrap` can import `JpaOrderStore` and `ChangeDeliveryAddressHandler`. Application only receives `OrderStore`; it does not need to import the adapter class. **Outward wiring does not invert the Dependency Rule** because inner code still knows only its own abstractions.

| Concept | Example | Where typically declared |
| --- | --- | --- |
| Compile dependency | application needs domain types | `dependencies` in the build file |
| Runtime object | `JpaOrderStore` invoked via `OrderStore` | Composition root / DI container |
| Runtime library | JDBC driver, Spring runtime | `runtimeOnly` or Maven `runtime` |
| Test dependency | ArchUnit/JUnit/Mockito | `testImplementation` or Maven `test` |
| Dependency management | Pinning Spring Boot BOM versions | `dependencyManagement` / version catalog |
| Module aggregation | Root build includes subprojects | `settings.gradle` or `<modules>` in POM |

**Declaring a module in the project list does not automatically create a compile dependency.** Conversely, declaring a compile dependency does not automatically create beans or DI wiring. Both must be designed separately.

## 3. Define Module Boundaries Before Writing Build Files

For example, a class enrollment module can be organized as follows:

```text
enrollment-platform/
  settings.gradle.kts
  build.gradle.kts

  domain/
    build.gradle.kts
    src/main/java/com/example/enrollment/domain/
      Enrollment.java
      EnrollmentStatus.java
      Offering.java
      EnrollmentPolicy.java

  application/
    build.gradle.kts
    src/main/java/com/example/enrollment/application/
      ConfirmEnrollment.java
      ConfirmEnrollmentCommand.java
      ConfirmEnrollmentResult.java
      EnrollmentRepository.java
      OfferingCapacityPort.java
      EnrollmentOutboxPort.java

  adapters/
    persistence-jpa/
      build.gradle.kts
      src/main/java/com/example/enrollment/adapters/persistence/
        EnrollmentRecord.java
        JpaEnrollmentRepository.java
        JpaEnrollmentAdapter.java
        EnrollmentRecordMapper.java

    web-spring/
      build.gradle.kts
      src/main/java/com/example/enrollment/adapters/web/
        EnrollmentController.java
        EnrollmentRequest.java
        EnrollmentResponse.java

  bootstrap/
    build.gradle.kts
    src/main/java/com/example/enrollment/bootstrap/
      EnrollmentApplication.java
      EnrollmentConfiguration.java
```

Folder structure is merely storage layout. **True module boundaries** live in project dependency declarations and API visibility. Classes in `domain` must not import `application`, `adapters`, or `bootstrap` even though all source files may be open in the same IDE.

### 3.1. Why Not Create One Module per Class?

Modules carry overhead: build configuration, versioning, test setup, public APIs, dependency resolution, and maintenance. Split only when there is a meaningful **change/ownership boundary**:

- Domain and application need protection from frameworks.
- Adapters use different technical libraries.
- Multiple teams own independent parts.
- A part needs to be built/tested without pulling in the entire runtime.
- Implementations can be swapped without changing policies.
- The build needs to reject reversed dependencies right in the compile graph.

For small systems, `domain` and `application` can remain in the same module while using packages and ArchUnit for enforcement. When the need becomes clearer, split into independent modules. **Module splitting is a boundary-enforcement tool, not a formalistic goal.**

## 4. Graph Design Rules for Clean Architecture

A pragmatic rule set for Java modules:

1. **Domain does not depend on application.** Entities and value objects do not need to know which use cases call them.
2. **Application depends on domain.** Use cases coordinate policies and define required output ports.
3. **Adapters depend on application and domain.** Adapters implement ports and map data/protocols to inner types.
4. **Bootstrap depends on adapters and application.** The composition root knows concrete implementations for configuration.
5. **No reversed dependencies “for convenience”.** If an adapter needs a shared abstraction, check whether it belongs to application/domain or needs a genuinely neutral contract module.
6. **Do not use a `common` module as a dumping ground for passing everything around.** Only place shared types with stable semantics in a shared module.
7. **Do not let test modules become production dependencies.** Test modules may depend broadly; production modules must never depend on test modules.
8. **Each module exports only intentional APIs.** Avoid making every implementation package public and leaking transitive dependencies outward.

### Incorrect Example: Domain Imports Application to Grab an Interface

```java
// domain/Enrollment.java — DO NOT DO THIS
import com.example.enrollment.application.EnrollmentRepository;

public class Enrollment {
    private final EnrollmentRepository repository;
    // An entity should not hold a repository to save itself.
}
```

A domain entity does not need to save itself. An inner use case or domain service can request the repository through a port; an outer adapter performs it. If an entity needs to call a repository to enforce a rule, reconsider the aggregate boundary or where behavior is coordinated.

### Incorrect Example: Application Imports Adapter to Instantiate an Implementation

```java
// application/ConfirmEnrollmentHandler.java — DO NOT DO THIS
import com.example.enrollment.adapters.persistence.JpaEnrollmentAdapter;

public class ConfirmEnrollmentHandler {
    private final JpaEnrollmentAdapter repository =
        new JpaEnrollmentAdapter();
}
```

This forces application to know the JPA adapter and instantiate the implementation itself. Replace it with a constructor accepting `EnrollmentRepository`; bootstrap will supply `JpaEnrollmentAdapter`.

## 5. Gradle Multi-Project: Declaring Modules and a Unidirectional Graph

A Gradle multi-project build has one root project and subprojects. `settings.gradle.kts` defines **which projects belong to the build**; each module's `build.gradle.kts` declares **which modules a module depends on**.

### 5.1. Declaring Projects in `settings.gradle.kts`

```kotlin
// settings.gradle.kts
rootProject.name = "enrollment-platform"

include(
    ":domain",
    ":application",
    ":adapters:persistence-jpa",
    ":adapters:web-spring",
    ":bootstrap"
)
```

With the standard directory layout, Gradle maps `:adapters:persistence-jpa` to the folder `adapters/persistence-jpa`. If the folder sits elsewhere, `projectDir` can be configured explicitly:

```kotlin
project(":adapters:persistence-jpa").projectDir =
    file("modules/persistence-jpa")
```

`include(...)` only states that the projects are members of the build. It does **not** mean `domain` depends on `application`, nor does it automatically create dependencies between modules.

### 5.2. Common Configuration at Root

```kotlin
// build.gradle.kts (root)
plugins {
    id("org.springframework.boot") version "3.4.0" apply false
    id("io.spring.dependency-management") version "1.1.7" apply false
}

allprojects {
    repositories {
        mavenCentral()
    }
}

subprojects {
    tasks.withType<Test>().configureEach {
        useJUnitPlatform()
    }
}
```

The versions here are **illustrative examples**; align them with the JDK, Spring Boot, and Gradle wrapper supported by your actual project. `apply false` declares plugins so subprojects can use them without applying them to the root project itself.

In larger projects, you can use a Gradle version catalog (`gradle/libs.versions.toml`) or convention plugins to centralize versions and configuration. There is no need to copy version strings across every module.

### 5.3. Domain Module Does Not Pull in Spring/JPA

```kotlin
// domain/build.gradle.kts
plugins {
    id("java-library")
}

dependencies {
    // Add only libraries the domain truly needs.
    // No spring-boot-starter, spring-data-jpa,
    // hibernate-core, or database drivers.
}
```

`java-library` provides configurations such as `api` and `implementation`. Domain may only need the JDK and a test framework. If domain uses a specialized library (such as a money library), that is still a dependency decision to evaluate; **being an external library does not automatically violate Clean Architecture**.

### 5.4. Application Depends on Domain

```kotlin
// application/build.gradle.kts
plugins {
    id("java-library")
}

dependencies {
    // Application's public API contains domain types,
    // e.g., EnrollmentRepository returning Enrollment.
    api(project(":domain"))

    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testImplementation("org.mockito:mockito-core:5.14.2")
}
```

Use `api(project(":domain"))` when domain types appear in application's **public API** that consumers need to compile against. If the domain dependency is used only in implementations and does not appear in public signatures, `implementation(project(":domain"))` can be used. This choice affects the **transitive compile classpath**, without changing architectural direction: application still depends on domain.

### 5.5. Persistence Adapter Depends on Application/Domain and JPA

```kotlin
// adapters/persistence-jpa/build.gradle.kts
plugins {
    id("java-library")
    id("io.spring.dependency-management")
}

dependencyManagement {
    imports {
        mavenBom("org.springframework.boot:spring-boot-dependencies:3.4.0")
    }
}

dependencies {
    implementation(project(":application"))
    implementation(project(":domain"))

    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}
```

The adapter is allowed to import JPA, Spring Data, and drivers because it is an outer detail. `runtimeOnly` suits JDBC drivers if source code does not import driver classes directly; if the adapter uses vendor-specific APIs at compile time, declare the appropriate dependency in a compile configuration.

### 5.6. Web Adapter Depends on Application and Spring MVC

```kotlin
// adapters/web-spring/build.gradle.kts
plugins {
    id("java-library")
    id("io.spring.dependency-management")
}

dependencyManagement {
    imports {
        mavenBom("org.springframework.boot:spring-boot-dependencies:3.4.0")
    }
}

dependencies {
    implementation(project(":application"))
    implementation(project(":domain"))

    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

The web adapter translates HTTP requests/principals into commands and application results into HTTP responses. It does not need to import the JPA adapter; HTTP and persistence are **two sibling adapters** both depending inward.

If the controller does not directly import domain types (because the application API provides dedicated DTOs), a direct dependency on domain may be unnecessary. Declare dependencies strictly according to source imports and public contracts rather than adding project dependencies wholesale “just in case”.

### 5.7. Bootstrap Is the Outermost Module Wiring Implementations

```kotlin
// bootstrap/build.gradle.kts
plugins {
    id("java")
    id("org.springframework.boot")
    id("io.spring.dependency-management")
}

dependencyManagement {
    imports {
        mavenBom("org.springframework.boot:spring-boot-dependencies:3.4.0")
    }
}

dependencies {
    implementation(project(":application"))
    implementation(project(":adapters:persistence-jpa"))
    implementation(project(":adapters:web-spring"))

    implementation("org.springframework.boot:spring-boot-starter")
    runtimeOnly("org.postgresql:postgresql")
}
```

Bootstrap is allowed to know both use cases and concrete adapters. It is where the Spring Boot application, component scanning, security, datasource, transaction manager, and bean wiring are configured. If application/domain need to be used in tests or other tools, those modules can be consumed without pulling in the entire web runtime.

### 5.8. Complete Gradle Dependency Diagram

```mermaid
flowchart BT
    D["project :domain"]
    A["project :application"]
    P["project :adapters:persistence-jpa"]
    W["project :adapters:web-spring"]
    B["project :bootstrap"]
    A --> D
    P --> A
    P --> D
    W --> A
    W --> D
    B --> A
    B --> P
    B --> W
```

If a `domain -> adapters:persistence-jpa` dependency is added, Gradle detects a cycle with `adapters:persistence-jpa -> domain` and cannot establish a valid build order. **This is a practical benefit of splitting modules**: certain dependency-direction violations become build/configuration errors rather than merely review warnings.

## 6. Gradle `api`, `implementation`, `compileOnly`, and `runtimeOnly`

Choosing the wrong configuration can cause dependencies to leak unnecessarily or prevent consumers from compiling.

| Configuration | On current module's compile classpath? | Exposed to consumers? | Common use case |
| --- | --- | --- | --- |
| `api` | Yes | Yes, as a public API dependency | Public methods/fields/supertypes use types from the dependency |
| `implementation` | Yes | Not as a compile API dependency | Internal implementation details |
| `compileOnly` | Yes | No, and excluded from default runtime | Annotations/APIs needed only at compile time, runtime provided by environment |
| `runtimeOnly` | No | Yes, in runtime graph via dependency propagation | JDBC drivers/providers needed at runtime |
| `testImplementation` | Test compile/test runtime | Not in production artifacts | JUnit, Mockito, ArchUnit |
| `testRuntimeOnly` | Test runtime | Not in production artifacts | Test engine/launcher |

### 6.1. `api` Does Not Mean “Stronger Architectural Dependency”

Example application public API:

```java
public interface EnrollmentRepository {
    Optional<Enrollment> findById(EnrollmentId id);
}
```

If `Enrollment` and `EnrollmentId` belong to `:domain`, consumers of `:application` need to see domain types when compiling. Gradle's `api(project(":domain"))` expresses a dependency exposed through the public API. It does **not** mean domain depends on application; the direction remains application → domain.

If application's public API uses only primitives or DTOs owned by application:

```java
public interface EnrollmentLookup {
    EnrollmentSummary findById(String enrollmentId);
}
```

and `EnrollmentSummary` belongs to application, domain can use `implementation(project(":domain"))` if it does not appear in public signatures. Do not choose `api` just to “let other modules see everything”.

### 6.2. Avoid Using `api` in Every Module

If an adapter declares Spring/JPA via `api`, consumer modules can see framework libraries on their compile classpath even when unneeded. This expands the surface area, makes consumers more likely to accidentally import frameworks, and increases coupling risk.

Prefer `implementation` for internal details; use `api` only when a dependency's types actually appear in public contracts. **`api`/`implementation` manages compile-dependency visibility, not as a substitute for the Dependency Rule.**

### 6.3. `compileOnly` Is Not a Tool to Hide Bad Dependencies

Marking Spring/JPA as `compileOnly` in domain does not make domain independent if source code still imports those annotations/APIs. It only changes the runtime classpath. To keep domain pure, **remove the framework dependency and imports from domain**, rather than merely switching configurations.

## 7. Maven Multi-Module: Aggregator, Parent, and Dependency Declarations

Maven can organize the same graph using an aggregator root POM. Distinguish:

- **Aggregator** lists child modules so the Maven reactor knows what to build.
- **Parent POM** supplies inherited configuration and versions.
- **Project dependency** specifies that a module needs another artifact to compile/run.
- **`dependencyManagement`** manages default versions/scopes, without automatically adding dependencies to the classpath.

A root POM can act as both aggregator and parent, though the two concepts are **not synonymous**.

### 7.1. Root `pom.xml` as Aggregator and Parent

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>enrollment-platform</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>pom</packaging>

    <modules>
        <module>domain</module>
        <module>application</module>
        <module>adapters/persistence-jpa</module>
        <module>adapters/web-spring</module>
        <module>bootstrap</module>
    </modules>

    <properties>
        <java.version>17</java.version>
        <maven.compiler.release>\${java.version}</maven.compiler.release>
        <spring-boot.version>3.4.0</spring-boot.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-dependencies</artifactId>
                <version>\${spring-boot.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

Versions are illustrative only; real projects must choose versions compatible with their JDK and plugins. `packaging=pom` allows the root to aggregate modules and shared configuration. `dependencyManagement` imports the Spring Boot BOM so child modules can declare dependencies without repeating versions.

**There is no `<dependency>` from root to all child modules.** The `<modules>` list only declares aggregation; compile dependencies must be declared in the consuming module's POM.

### 7.2. Minimal Domain POM

```xml
<!-- domain/pom.xml -->
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example</groupId>
        <artifactId>enrollment-platform</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>domain</artifactId>
    <dependencies>
        <!-- Domain does not depend on Spring/JPA. -->
    </dependencies>
</project>
```

Domain inherits compiler configuration and version properties from the parent; **it does not thereby depend at runtime on all sibling modules**. Parent inheritance is not the same as a dependency.

### 7.3. Application POM Depends on Domain

```xml
<!-- application/pom.xml -->
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example</groupId>
        <artifactId>enrollment-platform</artifactId>
        <version>1.0.0-SNAPSHOT</version>
    </parent>

    <artifactId>application</artifactId>

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>domain</artifactId>
            <version>\${project.version}</version>
        </dependency>
    </dependencies>
</project>
```

Maven's default scope is `compile`. Application uses domain types in source code and public APIs, so a compile dependency is appropriate. If a dependency is only needed at runtime/test, the scope must reflect actual needs; do not downgrade scope to mask an import needed at compile time.

### 7.4. Persistence Adapter POM Depends on Application/Domain and Spring Data

```xml
<!-- adapters/persistence-jpa/pom.xml -->
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example</groupId>
        <artifactId>enrollment-platform</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../../pom.xml</relativePath>
    </parent>

    <artifactId>persistence-jpa</artifactId>

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>application</artifactId>
            <version>\${project.version}</version>
        </dependency>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>domain</artifactId>
            <version>\${project.version}</version>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-data-jpa</artifactId>
        </dependency>
        <dependency>
            <groupId>org.postgresql</groupId>
            <artifactId>postgresql</artifactId>
            <scope>runtime</scope>
        </dependency>
    </dependencies>
</project>
```

The adapter imports application ports and domain models to implement mapping. JPA/Spring appear only on the outer ring. The PostgreSQL driver stays in `runtime` if source code does not need driver compile-time APIs.

### 7.5. Bootstrap POM Depends on Concrete Adapters

```xml
<!-- bootstrap/pom.xml -->
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example</groupId>
        <artifactId>enrollment-platform</artifactId>
        <version>1.0.0-SNAPSHOT</version>
    </parent>

    <artifactId>bootstrap</artifactId>

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>application</artifactId>
            <version>\${project.version}</version>
        </dependency>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>persistence-jpa</artifactId>
            <version>\${project.version}</version>
        </dependency>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>web-spring</artifactId>
            <version>\${project.version}</version>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter</artifactId>
        </dependency>
    </dependencies>
</project>
```

Bootstrap is where depending on concrete adapters is allowed. Do not declare a reverse dependency from `persistence-jpa` to `bootstrap` to obtain Spring configuration or a datasource bean.

### 7.6. Maven Reactor Orders Builds by Dependency

When running at root:

```bash
mvn verify
```

The Maven reactor can order modules by project dependency relationships to build required modules before consuming ones. However, if the root only lists modules while child POMs do not declare dependencies, the order inside `<modules>` **does not replace** compile dependency relationships.

Useful commands when working with the reactor:

```bash
# View projects/modules participating in the build
mvn -pl domain,application,bootstrap validate

# Build bootstrap and the modules it needs in the reactor
mvn -pl bootstrap -am verify

# Build a module along with modules that depend on it
mvn -pl domain -amd verify
```

Flags `-pl`, `-am`, and `-amd` select projects in the reactor. Results also depend on artifactId/path declarations and Maven configuration; verify with an actual build. **Do not use `-am` as a way to mask missing dependencies**: modules must still declare proper dependencies in their POMs.

## 8. Gradle and Maven: Comparing How They Express the Same Graph

| Concept | Gradle | Maven |
| --- | --- | --- |
| Declare modules in the build | `include(...)` in settings | `<modules>` in aggregator POM |
| Compile module dependency | `implementation(project(":domain"))` / `api(...)` | `<dependency>` default `compile` scope |
| Runtime dependency | `runtimeOnly(...)` | `<scope>runtime</scope>` |
| Test-only dependency | `testImplementation(...)` | `<scope>test</scope>` |
| Version management | Version catalog, plugin/BOM, constraints | Parent properties, `dependencyManagement`, BOM |
| Build order | Task graph based on project dependencies | Maven reactor sorting |
| Cycle prevention | Gradle project task/dependency graph | Maven reactor/project dependency validation |
| Package rule checking | ArchUnit, custom checks | ArchUnit, Maven test/plugin |
| Java module system | JPMS `module-info.java` | Same JPMS; build tool manages build/module path |

Both tools can express the proper graph. **Choosing Gradle or Maven does not determine Clean Architecture**; how modules declare and use dependencies determines dependency direction.

### 8.1. Do Not Confuse Parent POM with Project Dependency

If `application` declares the root POM as `<parent>`, it receives shared configuration. That does not mean `application` can import classes in `bootstrap`. To compile a class, a proper dependency is required. Parent provides **inherited configuration**, whereas dependencies establish **classpath relationships**.

Similarly, a Gradle root project does not automatically become a library that subprojects depend on. Root typically coordinates the build; child modules declare direct project dependencies according to the graph.

### 8.2. Do Not Use `dependencyManagement` in Place of a Dependency

In Maven, `dependencyManagement` manages version/scope when a module declares a dependency. It does not put libraries onto the compile classpath by itself. A POM with the Spring Boot BOM but without `spring-boot-starter-data-jpa` in `<dependencies>` does not automatically have JPA APIs.

A Gradle version catalog likewise only provides aliases/versions; source code will not compile merely because an alias is defined. The dependency must be added to the appropriate configuration.

## 9. Avoiding Cycles: What to Do When a Module “Needs to Call Back”?

A cycle often appears when the design has not yet distinguished **port** from **implementation**:

```text
application -> domain
adapters    -> application
domain      -> adapters
```

For example, domain needs to call `EmailSender` to send an email. The team places the `EmailSender` interface in the email adapter thinking “email is infrastructure”, and the domain entity imports that interface. Domain then depends on the adapter. There are three ways to reason about this:

1. If sending email is a **side effect orchestrated by a use case**, place an output port `NotificationPort` in application; the use case calls the port after the business decision, and the email adapter implements it.
2. If there is an abstraction truly belonging to the **domain language** (for example, a policy needing to check deliverability), place the contract inside where the policy owns it; an outer adapter implements it.
3. If two modules share a stable contract belonging to neither specific domain/application, a **narrow contracts module** may be extracted, provided it is proven not to become a dumping ground for every DTO/utility.

Do not resolve a cycle by creating a `common` module and moving entities, repositories, DTOs, and Spring configuration into it. **An intermediate module still needs a clear architectural position and intentional dependency direction.**

### 9.1. Pulling the Port Inward

Before:

```java
// domain -> adapters.email (reversed dependency)
import com.example.adapters.email.SmtpEmailSender;

class Enrollment {
    void confirm(SmtpEmailSender email) {
        // Domain calls the SMTP service.
    }
}
```

After:

```java
// application: contract owned by the inner layer
public interface EnrollmentNotificationPort {
    void requestConfirmation(EnrollmentId enrollmentId);
}

// application: use case orchestrates
public final class ConfirmEnrollmentHandler {
    private final EnrollmentRepository enrollments;
    private final EnrollmentNotificationPort notifications;
    // ...
}

// adapters: outer implementation
public final class SmtpEnrollmentNotificationAdapter
        implements EnrollmentNotificationPort {
    // Use SMTP provider here.
}
```

Domain only decides the state transition; application orchestrates notification; the adapter knows SMTP. If the notification must be sent reliably after commit, consider an outbox instead of calling SMTP directly inside the transaction.

### 9.2. Two Adapters Should Not Depend on Each Other Just to Share DTOs

For example, the web adapter imports `JpaEnrollmentAdapter` to use `EnrollmentRecordMapper`. That is unnecessary horizontal coupling. If conversion logic is genuinely shared and meaningful on the inside, create a neutral contract/model. If it is solely persistence mapping, keep it in the JPA adapter. If it is solely HTTP response mapping, keep it in the web adapter.

**Sharing code does not automatically mean sharing a module.** Consider ownership, semantics, and the direction of change of the shared code.

### 9.3. A `common` Module Can Be a Sign of Unclear Design

A `common` module often gradually accumulates:
- Domain entities;
- HTTP DTOs;
- JPA entities;
- Framework exceptions;
- Date/money utilities;
- Repository interfaces;
- Spring configuration.

When every module depends on `common`, that module can become a **coupling hub** and cause every change to propagate widely. Instead of grouping by “sharedness”, group by **responsibility and stability**: domain, application contracts, adapter-specific models, or a genuinely neutral technical library.

## 10. Splitting Adapters by Technology and Preventing Bootstrap from Flowing Backward

In a large project, adapters can be split:

```text
:adapters:web-spring
:adapters:persistence-jpa
:adapters:messaging-kafka
:adapters:payment-http
:bootstrap
```

Each adapter depends on application/domain and its own libraries. Bootstrap depends on the adapters needed by a specific deployment. For example, a command-line batch deployment might have a different bootstrap selecting only persistence + batch adapters; it does not need web controllers.

```mermaid
flowchart BT
    Domain["domain"]
    App["application"]
    Web["adapters:web-spring"]
    Jpa["adapters:persistence-jpa"]
    Kafka["adapters:messaging-kafka"]
    BootWeb["bootstrap:web-app"]
    BootBatch["bootstrap:batch-app"]
    App --> Domain
    Web --> App
    Web --> Domain
    Jpa --> App
    Jpa --> Domain
    Kafka --> App
    Kafka --> Domain
    BootWeb --> Web
    BootWeb --> Jpa
    BootWeb --> Kafka
    BootWeb --> App
    BootBatch --> Jpa
    BootBatch --> Kafka
    BootBatch --> App
```

What matters is that **multiple composition roots can select different adapters** without modifying application/domain. For example, the web deployment uses Spring MVC, while the batch deployment uses a scheduler; both can call the same `ConfirmEnrollment` through an input port.

### 10.1. Do Not Let Adapters Import Bootstrap to Fetch Beans

If `JpaEnrollmentAdapter` needs a datasource, receive `DataSource` or `EntityManager` via constructor/configuration from the outside. Do not import `EnrollmentApplication` or `BootstrapConfiguration` to fetch beans. Bootstrap is the wiring site, not a shared library.

### 10.2. Do Not Put Business Logic in Build Plugins

Gradle plugins, Maven plugins, or build scripts can check graphs, generate sources, and package artifacts. They **should not hold runtime business policies** of the system. Build configuration is responsible for describing modules, dependencies, and tooling, not replacing use cases.

## 11. Dependency Configuration Is Not Synonymous with Package Access Rights

Java build modules and Java package visibility are two distinct layers of control:

- **Build modules** specify which projects/artifacts are present on the classpath/module path.
- **Java package access** specifies `public`, `protected`, package-private, and `private`.
- **JPMS** (`module-info.java`) provides a runtime/compiler module system with `requires`, `exports`, and `opens`.
- **Architecture tests** can verify bytecode relationships between packages and classes.

If a module exports all implementation packages and every class is public, consumers can couple deeply to details they should not use. Keep adapter classes package-private when possible, exposing only factories/configurations or interfaces needed by the composition root.

### 11.1. JPMS Can Reinforce Boundaries

Example domain module:

```java
// domain/src/main/java/module-info.java
module com.example.enrollment.domain {
    exports com.example.enrollment.domain;
    exports com.example.enrollment.domain.value;
}
```

Application module:

```java
// application/src/main/java/module-info.java
module com.example.enrollment.application {
    requires com.example.enrollment.domain;

    exports com.example.enrollment.application;
    exports com.example.enrollment.application.port;
}
```

Module names and exports must match the actual module path. JPMS can prevent other modules from accessing unexported packages, but **it does not replace** designing the right dependency graph. An application module could still declare `requires` on an architecturally wrong module; reviews and architecture rules are needed to prevent that.

### 11.2. JPA and Reflection Require Careful Consideration of `opens`

Some frameworks/ORMs use reflection to access entity constructors/fields. With JPMS, you may need to `opens` the persistence entity package to the corresponding ORM module. Exact syntax and module names depend on versions and providers; verify against the actual stack. **Do not open the domain package broadly to every framework** just to avoid reflection errors if the domain does not need ORM access.

JPMS increases control but adds configuration, debugging, and framework-compatibility overhead. Not every project needs to enable it from the start.

## 12. Testing Dependency Direction: Today's Valid Graph Must Stay Valid Tomorrow

Reading build files alone is not enough. A developer could add a dependency to `application/build.gradle.kts` and import Spring in a use-case class while the build still succeeds if Gradle allows it. You need **architecture tests** or stronger module boundaries.

### 12.1. ArchUnit Prevents Domain/Application from Depending on Frameworks and Adapters

```java
// architecture-tests/src/test/java/.../DependencyRuleTest.java
import com.tngtech.archunit.core.importer.ClassFileImporter;
import org.junit.jupiter.api.Test;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

class DependencyRuleTest {
    @Test
    void coreMustNotDependOnSpringOrInfrastructure() {
        var classes = new ClassFileImporter()
                .importPackages("com.example.enrollment");

        noClasses()
            .that().resideInAnyPackage(
                "..domain..",
                "..application.."
            )
            .should().dependOnClassesThat().resideInAnyPackage(
                "org.springframework..",
                "jakarta.persistence..",
                "org.hibernate..",
                "..adapters..",
                "..bootstrap.."
            )
            .check(classes);
    }
}
```

You can place the test in `bootstrap` test sources or in an `architecture-tests` module that depends only on the production modules under inspection. **Do not let domain/application depend back on the architecture test module.**

This rule illustrates package-level enforcement; adjust package patterns and library lists to match the project. If application is permitted to use a specific small library, create a narrowly scoped exception with clear rationale rather than whitelisting the entire framework.

### 12.2. Checking Layer Access by Package

```java
@Test
void domainMustNotDependOnApplicationOrOuterLayers() {
    var classes = new ClassFileImporter()
            .importPackages("com.example.enrollment");

    noClasses()
        .that().resideInAnyPackage("..domain..")
        .should().dependOnClassesThat().resideInAnyPackage(
            "..application..",
            "..adapters..",
            "..bootstrap.."
        )
        .check(classes);
}
```

In addition to this rule, you can verify that adapters implement the right ports, controllers only call input boundaries, and persistence packages are not imported from web adapters. **Architecture tests are executable documentation**: anyone modifying code clearly sees which relationships are allowed.

### 12.3. Checking Module Dependencies in CI

A pipeline can run:

```bash
# Gradle
./gradlew clean build

# Maven
mvn -B clean verify
```

The build must include unit tests, architecture tests, adapter integration tests under appropriate profiles, and packaging. Not every test needs to run in every step if runtime is long; however, **architecture tests must be a mandatory quality gate**, not just a file sitting in the repo unexecuted.

### 12.4. Testing Dependency Direction Differs from Testing Behavior

| Test type | Question answered |
| --- | --- |
| Domain unit test | Does the entity preserve invariants? |
| Use-case unit test | Does application invoke ports properly? |
| Adapter integration test | Does the JPA/HTTP/message adapter implement the contract properly? |
| Architecture test | Do modules/classes depend in the wrong direction? |
| Build graph validation | Are there dependency cycles or invalid project references? |
| End-to-end test | Do the assembled components achieve the user's goal? |

An acyclic build graph **does not automatically prove** all dependencies are semantically valid. For instance, `application -> adapters` could still form a DAG if adapters do not depend back on application, yet it still violates the Dependency Rule. Both **acyclicity and layer direction** must be verified.

## 13. Test Dependency Scope: Tests Can Be Broader Than Production

A test module may need visibility into more modules than production code. For example, `architecture-tests` needs to read bytecode from domain, application, adapters, and bootstrap; that does not mean domain must depend on those modules.

In Gradle:

```kotlin
// architecture-tests/build.gradle.kts
plugins {
    id("java")
}

dependencies {
    testImplementation(project(":domain"))
    testImplementation(project(":application"))
    testImplementation(project(":adapters:persistence-jpa"))
    testImplementation(project(":adapters:web-spring"))
    testImplementation(project(":bootstrap"))

    testImplementation("com.tngtech.archunit:archunit-junit5:1.3.0")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}
```

If this is a separate test module, do not add a dependency from production modules to `:architecture-tests`. Alternatively, place ArchUnit tests inside the bootstrap module to reduce the number of projects. The choice depends on build scale and test ownership.

In Maven, `test`-scoped dependencies allow an architecture test module to read the artifacts to verify; they must not enter the production runtime dependencies of domain/application. **The test graph may be broader than the production graph, but it must never alter production dependency direction.**

## 14. Managing Versions and Shared Libraries Without Breaking the Graph

Multiple modules using JUnit, Spring, Hibernate, or drivers may require unified versions.

### 14.1. Gradle Version Catalog

Example:

```toml
# gradle/libs.versions.toml
[versions]
spring-boot = "3.4.0"
junit = "5.11.4"
archunit = "1.3.0"

[libraries]
spring-boot-data-jpa = {
  module = "org.springframework.boot:spring-boot-starter-data-jpa",
  version.ref = "spring-boot"
}
junit-jupiter = {
  module = "org.junit.jupiter:junit-jupiter",
  version.ref = "junit"
}
archunit-junit5 = {
  module = "com.tngtech.archunit:archunit-junit5",
  version.ref = "archunit"
}
```

Inside a module:

```kotlin
dependencies {
    testImplementation(libs.junit.jupiter)
}
```

The catalog manages aliases/versions; each module must still declare dependencies in the proper configuration. **An alias is not an automatic project dependency**.

### 14.2. Maven BOM and dependencyManagement

A BOM helps multiple modules share a compatible set of versions. Child modules must still declare dependencies under `<dependencies>`. Avoid overriding versions separately in an adapter without good reason, as that can cause classpath conflicts and differing runtime/test behavior.

### 14.3. Do Not Create Arbitrary `platform`/`common` Modules

A version-management module or Java platform can be useful in large builds. However, it differs from a `common` module containing business code. Do not use a BOM or platform module as a place to put entities/ports merely because every module sees it.

## 15. When a Separate Contract Module Is Needed, Where Does It Go?

Sometimes two independent modules need a stable message schema or API contract. For example, application emits an `EnrollmentConfirmed` event and a Kafka adapter serializes it. Contract types can live inside application if they are outputs/ports of the use case. If multiple bounded contexts need to share a public schema, a dedicated `enrollment-events-contract` module can exist.

What must be avoided is letting domain depend on the Kafka adapter just for serialization DTOs. A good contract module should:

- Have a narrow scope and clear purpose.
- Contain no Spring/JPA implementations.
- Have clear ownership/versioning.
- Not depend back on specific consumers or producers.
- Not become a `common` catch-all for every kind of object.

### Example Graph with an Event Contract

```mermaid
flowchart BT
    Contract["enrollment-events-contract"]
    App["application"]
    Domain["domain"]
    Kafka["adapters:messaging-kafka"]
    Boot["bootstrap"]
    App --> Domain
    App --> Contract
    Kafka --> App
    Kafka --> Contract
    Boot --> Kafka
    Boot --> App
```

This is only one option when the contract is genuinely a **public integration contract**. If the event is only an internal output of a use case, the event type can stay in application and the Kafka adapter can serialize it; there is no need to add a module just for one Java record.

## 16. Java Platform Module System (JPMS) vs. Gradle/Maven Modules

The two concepts are related but differ in scope:

| Gradle/Maven module | JPMS module |
| --- | --- |
| Project/artifact/build unit | Java runtime/compiler module unit |
| Project dependencies declared in build files | `requires` declared in `module-info.java` |
| Can produce multiple JARs/modules | A JAR can be an automatic or explicit module depending on configuration |
| Manages dependency resolution and task graphs | Controls readability, exports, and opens |
| Can check project cycles | Controls module graph at compile/runtime |

A project can use Gradle multi-project without enabling JPMS. It is still a multi-module build and can enforce the Dependency Rule at the project level. JPMS is an additional control layer when the system and frameworks are compatible.

### 16.1. `requires` Must Also Be Unidirectional

If using JPMS, the corresponding relationship could be:

```java
// application/module-info.java
module com.example.enrollment.application {
    requires com.example.enrollment.domain;
    exports com.example.enrollment.application;
    exports com.example.enrollment.application.port;
}
```

Do not add `requires com.example.enrollment.adapters.persistence` to domain/application. `exports` only exposes packages for reading by other modules; it does not fix a misdirected dependency graph.

### 16.2. Use `requires transitive` Cautiously

If the application module's public API uses domain types, `requires transitive` may be necessary so consumers can read the domain module through application. Evaluate module descriptors, the build module path, and the actual API. Do not use `requires transitive` on every dependency just to fix compile errors without understanding what consumers need.

### 16.3. Framework Reflection and `opens`

A JPA provider may need reflection on persistence entities. With JPMS, you may need `opens` on the entity package for the ORM module. Exact module names depend on versions and providers. Keep `opens` in the persistence adapter; do not open domain packages to every framework unless genuinely required. That is an outer implementation detail.

## 17. Common Configuration Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `domain` declares dependency on `application` | Inverts the Dependency Rule | Move ports inward or adjust ownership |
| `application` imports `JpaEnrollmentAdapter` | Use case knows persistence implementation | Inject output port; bootstrap wires adapter |
| `adapters:web` depends on `adapters:persistence` to reuse mapper | Horizontal coupling between adapters | Extract contract to right owner or keep mapper in owning adapter |
| `bootstrap` depends on application without adapters to configure | Wiring implementations cannot compile | Declare project dependencies on concrete adapters |
| Only `include()` projects without declaring dependencies | Module missing from consumer compile classpath | Add proper `project(...)` or Maven `<dependency>` |
| Confusing parent POM with dependency | Assuming inheritance grants sibling classpath | Declare separate dependencies |
| Using `api` for all libraries | Frameworks exposed widely | Default to `implementation`, use `api` when public API needs it |
| Using `compileOnly` to hide Spring imports in domain | Runtime may lack classes, coupling remains | Remove framework imports/dependencies from domain |
| Creating `common` module with both domain and JPA | Coupling hub, hard to change | Split by ownership/contract |
| Production module depends on test module | Test dependencies leak into production graph | Only test modules depend on production |
| `application` and adapter depend on each other | Build cycle | Keep port in application, implementation in adapter |
| Module graph is a DAG yet application depends on adapter | Acyclic but architecturally wrong | Add layer direction tests |
| Broad `@ComponentScan` makes bean wiring opaque | Hard-to-control composition root | Explicit scan/bean configuration, separate bootstrap |
| Different versions configured per module | Runtime/classpath conflicts | BOM / version catalog / dependency management |
| JPMS `exports` all packages | Overly broad public API | Export only necessary packages |
| Running compile only, skipping architecture tests | Wrong dependencies slip in | Make architecture tests a CI gate |

### 17.1. When the Build Reports a Circular Dependency

Do not rush to rename modules or switch a dependency to `runtimeOnly` to make the build green. Instead:

1. Read the Gradle/Maven message to identify the edge creating the cycle.
2. Identify which class/import forces the inner module to require the outer module.
3. Determine whether that abstraction belongs to policy/application or an integration contract.
4. Move the interface/contract to the inner owner if the use case needs it.
5. Place the implementation in an outer adapter.
6. Let bootstrap depend on both and wire them.
7. Re-run compile/tests and architecture rules.

**Do not remove a dependency from the build if source code still needs that class**; that only hides the symptom rather than fixing the design.

## 18. Complete Example of Unidirectional Wiring

Consider the application port:

```java
// application/EnrollmentRepository.java
package com.example.enrollment.application;

import com.example.enrollment.domain.Enrollment;
import java.util.Optional;
import java.util.UUID;

public interface EnrollmentRepository {
    Optional<Enrollment> findById(UUID enrollmentId);
    void save(Enrollment enrollment);
}
```

Use case:

```java
// application/ConfirmEnrollmentHandler.java
package com.example.enrollment.application;

import com.example.enrollment.domain.Enrollment;

public final class ConfirmEnrollmentHandler {
    private final EnrollmentRepository enrollments;

    public ConfirmEnrollmentHandler(EnrollmentRepository enrollments) {
        this.enrollments = enrollments;
    }

    public void handle(String enrollmentId) {
        var id = java.util.UUID.fromString(enrollmentId);
        Enrollment enrollment = enrollments.findById(id)
                .orElseThrow(() -> new IllegalArgumentException("NOT_FOUND"));

        enrollment.confirm();
        enrollments.save(enrollment);
    }
}
```

Adapter:

```java
// adapters/persistence-jpa/JpaEnrollmentAdapter.java
package com.example.enrollment.adapters.persistence;

import com.example.enrollment.application.EnrollmentRepository;
import com.example.enrollment.domain.Enrollment;
import org.springframework.stereotype.Repository;

import java.util.Optional;
import java.util.UUID;

@Repository
public final class JpaEnrollmentAdapter implements EnrollmentRepository {
    private final SpringDataEnrollmentRepository jpa;
    private final EnrollmentMapper mapper;

    public JpaEnrollmentAdapter(
            SpringDataEnrollmentRepository jpa,
            EnrollmentMapper mapper
    ) {
        this.jpa = jpa;
        this.mapper = mapper;
    }

    @Override
    public Optional<Enrollment> findById(UUID id) {
        return jpa.findById(id).map(mapper::toDomain);
    }

    @Override
    public void save(Enrollment enrollment) {
        jpa.save(mapper.toRecord(enrollment));
    }
}
```

Composition root:

```java
// bootstrap/EnrollmentConfiguration.java
package com.example.enrollment.bootstrap;

import com.example.enrollment.application.*;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class EnrollmentConfiguration {
    @Bean
    ConfirmEnrollmentHandler confirmEnrollmentHandler(
            EnrollmentRepository repository
    ) {
        return new ConfirmEnrollmentHandler(repository);
    }
}
```

**Source code dependency direction:**

- `ConfirmEnrollmentHandler` imports `EnrollmentRepository` and `Enrollment`.
- `JpaEnrollmentAdapter` imports `EnrollmentRepository` and `Enrollment`, as well as Spring Data.
- `Enrollment` imports neither application nor Spring.
- `EnrollmentConfiguration` imports application and Spring; the implementation is supplied by Spring via the `JpaEnrollmentAdapter` bean.

`bootstrap` does not need to pass `JpaEnrollmentAdapter` into the use case by concrete type; it accepts the `EnrollmentRepository` abstraction, and Spring locates the matching bean. If multiple implementations exist, configure `@Qualifier` or `@Primary` on the outside.

**Business note:** the handler example above omits transactions and error/concurrency handling to focus on the dependency graph. In a real application, `save()` needs a commit/versioning contract, and if multiple adapters must change together, a Unit of Work or appropriate transaction boundary is needed. A valid build graph does not automatically guarantee correct transactions.

## 19. Step-by-Step Implementation Process

1. **List policies and adapters:** identify domain, application, web, persistence, messaging, and bootstrap.
2. **Determine port owners:** interfaces needed by use cases live inside; concrete adapters live outside.
3. **Draw the graph by import direction:** explicitly state `A -> B` means A depends on B.
4. **Verify the graph is acyclic:** every module can be built after its dependencies.
5. **Create build projects/modules:** `include(...)` or `<modules>` only establish aggregator membership.
6. **Declare production dependencies accurately:** Gradle `api`/`implementation`, Maven `<dependency>` and scope.
7. **Keep frameworks in adapters/bootstrap:** Spring/JPA must not be pulled into domain just for wiring convenience.
8. **Wire implementations at the composition root:** bootstrap depends on concrete adapters and application.
9. **Separate test dependencies:** JUnit/Mockito/ArchUnit reside in test configurations/scopes.
10. **Add architecture tests:** forbid domain/application from importing adapters, bootstrap, and disallowed frameworks.
11. **Run individual module builds and root build:** verify modules compile independently according to the graph.
12. **Review public APIs:** avoid exposing ORM/web types via `api` or module exports.
13. **Verify runtime wiring:** confirm the right implementation is injected with no ambiguous duplicate beans.
14. **Put rules into CI:** the dependency graph and architecture tests must run on every change.
15. **Refactor per use case:** you do not have to split the entire project at once; prioritize areas with critical policies and frequent changes.

### Pull Request Review Checklist

- Was any project dependency added from `domain`/`application` to `adapters`/`bootstrap`?
- Does any inner class import Spring, JPA, web, database drivers, or disallowed external libraries?
- Is `api` truly required because dependency types appear in public signatures?
- Does `runtimeOnly` truly require no compile-time APIs?
- Are Maven parent/aggregator/dependencyManagement being confused?
- Does any adapter depend horizontally on another adapter?
- Is bootstrap the sole place selecting concrete implementations?
- Do architecture tests run in CI?
- Does the build detect cycles?
- Was a test module accidentally added to the production dependency graph?
- Are JPMS exports/opens overly broad?
- Is there a short note explaining the rationale for any dependency exception?

## 20. Practice Exercises

**Exercise A — Draw the graph:** A project has `domain`, `application`, `persistence-jpa`, `web-spring`, and `bootstrap`. Draw the module graph using the convention of arrows from dependent module to depended-upon module. Explain why `bootstrap -> persistence-jpa` is valid whereas `application -> persistence-jpa` does not fit Clean Architecture.

**Exercise B — Fix a cycle:** Currently `domain -> application`, `application -> persistence`, and `persistence -> domain`. Identify which interface must move inward, which module implements it, and the new dependency graph. State why moving packages alone is insufficient if build dependencies remain reversed.

**Exercise C — Gradle:** Write `settings.gradle.kts` for five projects and dependency blocks for each module. Use `api(project(":domain"))` in application when public APIs return domain types; explain when it can change to `implementation`.

**Exercise D — Maven:** The root POM has `<modules>` and `dependencyManagement`. A child module fails to compile because it cannot find `Order`. Examine the differences between parent inheritance, module aggregation, and project dependencies, then write the required `<dependency>`.

**Exercise E — `api` vs. `implementation`:** The JPA adapter uses Spring Data internally while bootstrap only needs `JpaEnrollmentAdapter` for wiring. Should the Spring Data library be `api` or `implementation`? If the adapter's public API returns `Pageable`, what changes and why should that be avoided?

**Exercise F — Multiple composition roots:** The application has a web bootstrap and a batch bootstrap sharing application/domain, each needing different input adapters. Draw the graph and explain why the batch scheduler is not placed in application.

**Exercise G — Architecture tests:** Write an ArchUnit rule forbidding `domain` and `application` from depending on `org.springframework..`, `jakarta.persistence..`, and `..infrastructure..`. Place the test in a separate module without creating a reversed dependency.

**Exercise H — `common` module:** The team wants to move `Enrollment`, `EnrollmentJpaEntity`, `EnrollmentControllerRequest`, and `EnrollmentRepository` into `common` to fix a cycle. Analyze why this only masks the problem; propose the appropriate owner for each type.

**Exercise I — JPMS:** Write `module-info.java` for domain and application. State when to use `exports`, `requires transitive`, and why JPA might need `opens` in the persistence adapter.

**Exercise J — CI:** Design a Gradle/Maven pipeline running build graph validation, unit tests, ArchUnit, and integration tests. Distinguish what is checked at compile-time, test-time, and runtime.

### Self-Check Questions

1. Why must the build graph reflect the Dependency Rule instead of relying only on folders/packages?
2. What does the arrow `application -> domain` mean in this lesson?
3. Why does `include(":domain")` not automatically make application depend on domain?
4. Why can bootstrap depend on concrete adapters while application cannot?
5. When is Gradle `api` more appropriate than `implementation`?
6. Can `compileOnly` make domain independent of Spring if source code still imports Spring?
7. How do Maven aggregator, parent POM, and dependencies differ?
8. Does `dependencyManagement` automatically add libraries to the classpath?
9. Why can a DAG still violate the Dependency Rule?
10. When should you extract `common` or a contract module, and when should you not?
11. What two different problems do architecture tests and build cycle checks verify?
12. What does JPMS add compared to Gradle/Maven multi-project builds?
13. Why is a test module allowed to depend on many modules while production modules must not depend back on tests?
14. Can one module have multiple adapter implementations? Who selects them?
15. What must remain unchanged when migrating from Gradle to Maven or vice versa?

## 21. Conclusion

**Declaring unidirectional dependencies in multi-module build configurations** brings the Dependency Rule from architectural diagrams into the compiler and verification mechanisms of a Java project. Domain is the foundation; application depends on domain; adapters depend on application/domain; bootstrap depends on application and concrete adapters to wire them together. The production graph must be **acyclic**, and imports must point from outside to inside.

Gradle expresses this with `include` alongside `api`/`implementation`/`runtimeOnly`; Maven uses aggregator, parent, dependencies, and scopes; JPMS can add `requires`/`exports`/`opens`. These tools differ in syntax but serve the same decision: **the inside knows nothing about outer frameworks and adapters**. `include`, `<modules>`, BOMs, or dependency management do not create a sound architecture by themselves; proper project dependencies must be declared and verified through builds and architecture tests.

The Composition Root retains the right to know concrete implementations for injection; adapters can still use Spring Boot, JPA, database drivers, and brokers. What matters is that those details **do not flow backward into entities and use cases**. When a unidirectional graph is enforced, teams can build and test domain and application independently, swap adapters or frameworks as needed, and refactor the system without forcing business policies to change alongside storage or interface technologies.
