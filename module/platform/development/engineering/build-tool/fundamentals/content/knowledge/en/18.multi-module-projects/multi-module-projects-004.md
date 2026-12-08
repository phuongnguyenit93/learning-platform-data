# Extracting a Shared Library from the Application That Uses It

As a Java project grows, multiple applications or modules often need the same functionality: shared data types, input validation rules, date/time handling, API clients, data encryption, or foundational utilities. The fastest initial approach may be to place that code in one application and let another application reference it directly. However, as the number of consumers grows, this setup tightly couples the shared library to the first application: changes in that application can force other modules to rebuild, the dependency graph can easily form cycles, and each module's responsibilities become hard to understand.

The solution is to identify what is genuinely a shared capability, move it into an independent library module, and have applications depend on that library in a single direction. The library owns a stable API and the dependencies needed for its own functionality; the application uses that API and remains responsible for its own configuration, UI, deployment, or application-specific workflows. This separation makes the build graph readable, enables independent testing and publishing of the library, and reduces the risk of circular dependencies between modules.

## 1. Why Extract a Shared Library?

Suppose an organization has two Java applications: `order-app` and `billing-app`. Both need to normalize currency codes, validate customer codes, and convert several data types. Initially, these classes were placed inside `order-app`, and later `billing-app` wanted to reuse them, so it referenced that application's output or source directly.

```text
Initial design prone to tight coupling:

billing-app  --->  order-app
                      |
                      +-- CustomerCode
                      +-- MoneyFormatter
                      +-- CurrencyRules
                      +-- OrderController
                      +-- OrderRepository
```

`billing-app` only needs a few rules and data types, yet it depends on the entire application module. When `order-app` changes a controller, web configuration, or repository, `billing-app`'s dependencies can be affected even though the shared functionality did not change.

A cleaner structure:

```mermaid
flowchart TD
    S["shared-library"] --> O["order-app"]
    S --> B["billing-app"]
```

The shared library lives in an independent module. Both applications depend on the library, while the library depends on neither application. Changes in the shared portion are managed in one place; applications can evolve their own parts without pulling them into each other's classpaths.

### 1.1. Benefits at the Build Level

- **Unidirectional dependency graph:** applications are consumers, and the library is the producer; avoids A depending on B while B also depends on A.
- **More independent builds:** you can compile, test, and package the library without building the entire application.
- **Controlled reuse:** multiple applications use the same API without copying source code or depending on each other's internal details.
- **Small, clear classpath:** applications receive only the libraries that the shared module actually exposes.
- **Clear version management:** you can release the library by version and control when consumers upgrade.
- **Focused testing:** shared rules are verified once in the owning module, then verified further through each application's integration tests.

### 1.2. Benefits at the Design Level

Splitting out a module forces the team to decide which API is stable and which responsibilities belong to the application. This reduces coupling to controllers, database schemas, framework configuration, or internal classes of a specific application.

However, not every class used in two places needs to become a separate library. A shared module also carries costs: naming, API management, versioning, testing, publishing, and compatibility. Split only when there is a sufficiently clear responsibility boundary and a real reuse need.

## 2. Identifying What Should Become a Library

Before creating a new module, classify code by responsibility. A good library encapsulates a meaningful capability rather than becoming a dumping ground for every class that lacks a home.

| Code Type | Should it go into a shared library? | Reason |
|---|---|---|
| Data types/DTOs exchanged across multiple modules | Yes, if the contract is truly shared | Consumers need the same data structure |
| Value objects and stable business rules | Yes, if part of a shared domain | Rules have a single owner and test suite |
| Pure utility functions with no application dependency | Yes | Easy to reuse with minimal environment coupling |
| Client communicating with an external service | Possibly | Multiple applications need the same protocol, retry, or serialization |
| Adapter for one specific application's database | Usually not | Likely belongs to that application's own infrastructure |
| Controllers, routes, and user interface | Usually not | Tied to how an application interacts with users |
| Deployment configuration or secrets | No | Depends on each application's environment and access rights |
| Classes used in only one place | Not yet | Splitting a module may add unnecessary overhead |
| Classes directly depending on an application | Should not be placed in a foundational library | Reverses dependency direction |

### 2.1. A Library Should Own a Named Responsibility

Names like `shared`, `common`, or `utils` are easy to start with, but over time they can turn into modules holding all sorts of unrelated code. Prefer names that express a capability or contract, such as:

- `customer-contracts`: DTOs and API contracts related to customers.
- `money-domain`: value objects and currency rules.
- `http-client`: HTTP client used by multiple applications.
- `logging-support`: shared logging configuration or adapters.
- `validation-core`: validators independent of application interfaces.

A module name should help readers understand why an application needs that dependency. If one module contains multiple unrelated feature groups, consider splitting it into smaller modules once boundaries become clear.

### 2.2. Do Not Turn the Library into a Copy of the Application

A shared library should not pull in all runtime configuration, controllers, database migrations, or bootstrap logic from the original application. If a consumer only needs one class yet ends up bringing dozens of framework dependencies onto its classpath, the module likely contains too many implementation details.

Separate the shared API/logic from application-specific integration. For example, `customer-contracts` can hold `CustomerId` and `CustomerCreated`; `customer-service` holds business processing and database logic; `customer-web` holds REST controllers. A consumer needing only the contract does not have to depend on the entire web application.

## 3. Dependency Direction: Library as Producer, Application as Consumer

A useful rule for multi-module builds is that dependencies should flow from the concrete component using a capability toward the component providing that capability.

```mermaid
flowchart BT
    L["shared-library"]
    A["order-app"] --> L
    B["billing-app"] --> L
```

In the diagram, arrows show consumers depending on the producer. `order-app` and `billing-app` know the API of `shared-library`. The library does not need to know which applications use it.

### 3.1. What Happens If the Library Depends Back on the Application?

Suppose `shared-library` calls a service in `order-app`, while `order-app` declares a dependency on `shared-library`:

```mermaid
flowchart LR
    A["order-app"] --> L["shared-library"]
    L --> A
```

This relationship creates a cycle. In Gradle, the task graph may be unable to order the related compile/package tasks. In the Maven reactor, the module relationships may also be impossible to order by dependency order. Even when build tools have ways to handle certain edge cases, the design signals unstable module boundaries.

If the library needs to invoke behavior provided by an application, consider defining an interface on the abstraction side owned by the library or in an independent contract module. The application implements that interface and passes the implementation into the library. Compile-time dependencies then remain unidirectional.

### 3.2. Dependency Inversion at the Module Level

The Dependency Inversion Principle encourages high-level and low-level parts to both depend on abstractions rather than having high-level parts call concrete implementations directly. In a multi-module build, you can apply this by placing interfaces/contracts in a stable module:

```mermaid
flowchart TD
    C["payment-contract"]
    A["checkout-app"] --> C
    I["payment-adapter"] --> C
    A --> I
```

`checkout-app` uses abstractions from `payment-contract`. `payment-adapter` implements the abstractions and can depend on external SDKs or systems. Both depend on the contract, while the contract depends on neither the adapter nor the application.

In some architectures, an application module may hold the interface while an adapter module depends on the application API. That can still yield a unidirectional dependency if the module containing the interface does not depend on the adapter. The key is not placing the abstraction inside a module that itself requires that implementation.

## 4. Gradle Multi-Project Build Structure

A Gradle multi-project build allows multiple projects/modules to live in the same build and be coordinated by a root project. This is convenient when modules share a repository and need coordinated builds and tests.

Example structure:

```text
shop-platform/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── shared-library/
│   ├── build.gradle
│   └── src/
│       ├── main/java/
│       └── test/java/
├── order-app/
│   ├── build.gradle
│   └── src/
│       ├── main/java/
│       └── test/java/
└── billing-app/
    ├── build.gradle
    └── src/
        ├── main/java/
        └── test/java/
```

### 4.1. Declaring Projects in `settings.gradle`

```groovy
rootProject.name = 'shop-platform'

include 'shared-library'
include 'order-app'
include 'billing-app'
```

The settings file defines which projects belong to the build. Each directory can have its own build script. The root project can manage plugin versions, repositories, or shared configuration.

### 4.2. Configuring the Shared Library

`shared-library/build.gradle`:

```groovy
plugins {
    id 'java-library'
}

group = 'com.example.shop'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
}

tasks.test {
    useJUnitPlatform()
}
```

A library uses `java-library` when it needs to distinguish between public API and implementation dependencies. If only the basic Java plugin is needed, `java` may suffice; `java-library` adds the `api`/`implementation` model useful for library modules.

Example class in the library:

```java
package com.example.shop.money;

import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
    }
}
```

`Money` is a value object whose meaning is independent of any application's controllers, database, or framework. Consumers can use it without knowing how a module creates REST endpoints or persists data.

### 4.3. Applications Declaring Project Dependencies

`order-app/build.gradle`:

```groovy
plugins {
    id 'application'
}

dependencies {
    implementation project(':shared-library')
}

application {
    mainClass = 'com.example.shop.order.OrderApplication'
}
```

`billing-app/build.gradle`:

```groovy
plugins {
    id 'application'
}

dependencies {
    implementation project(':shared-library')
}

application {
    mainClass = 'com.example.shop.billing.BillingApplication'
}
```

`project(':shared-library')` represents a project dependency within the same Gradle build. Gradle knows the application modules require the library's outputs and automatically arranges the task graph to build the library before compiling or packaging the applications.

### 4.4. Inspecting Structure and Building Individual Modules

From the build root:

```bash
# List projects in the build
./gradlew projects

# Build the library alone
./gradlew :shared-library:build

# Build an application and its required prerequisites
./gradlew :order-app:build

# Build the entire system
./gradlew build
```

On Windows:

```powershell
.\gradlew.bat projects
.\gradlew.bat :shared-library:build
.\gradlew.bat :order-app:build
.\gradlew.bat build
```

When running `:order-app:build`, Gradle can execute the required tasks of `:shared-library`. There is no need to run a manual JAR copy command between the two modules.

## 5. API and Implementation Dependencies in Gradle

With the `java-library` plugin, Gradle distinguishes dependencies exposed via the library's API from dependencies needed only internally for implementation.

### 5.1. `api`

Use `api` when types or APIs from the dependency appear in the library's public API and consumers need that dependency on their compile classpath to compile code using the library.

For example:

```groovy
dependencies {
    api 'com.example:money-types:2.0.0'
}
```

If a public method of `shared-library` accepts or returns a type from `money-types`, consumers may need that type at compile time. Exposing the dependency via `api` expresses that it is part of the API visible to consumers.

### 5.2. `implementation`

Use `implementation` when the dependency is used only internally by the library and does not appear in the public API required for consumers to compile.

```groovy
dependencies {
    implementation 'org.apache.commons:commons-text:1.12.0'
}
```

If the library uses `StringEscapeUtils` internally without exposing Commons Text types in public signatures, consumers do not need this dependency on their compile classpath merely to compile against the library's API. The dependency may still be needed on the runtime classpath when running the library's code.

### 5.3. Why Not Use `api` for Every Dependency?

Declaring `api` too broadly bloats the consumer's dependency graph and turns implementation details into part of the public contract. Consumers can be impacted when the library swaps an internal dependency even if the public API has not changed.

Prefer `implementation`; expose `api` only when consumers truly need that dependency to use the public API. This shrinks the compile classpath, reduces coupling, and keeps internal changes from affecting consumers unnecessarily.

### 5.4. Other Configurations

| Configuration | Common Purpose |
|---|---|
| `api` | Dependency appearing in the library's public API |
| `implementation` | Internal dependency needed for the module's compile/runtime |
| `compileOnly` | Needed at compile time but not automatically provided at runtime |
| `runtimeOnly` | Needed only at runtime, e.g., a JDBC driver |
| `testImplementation` | Dependency used only to compile and run tests |
| `annotationProcessor` | Annotation processor run during compilation |

Choosing the right configuration ensures consumers receive only the dependencies they need. Do not declare JUnit with `implementation` in a library if JUnit is only used for writing the library's own tests.

## 6. Maven Multi-Module Structure

Maven uses an aggregator POM to group multiple modules in a reactor build. A module can be built individually or alongside other modules depending on aggregator configuration and dependency relationships.

Example:

```text
shop-platform/
├── pom.xml
├── shared-library/
│   └── pom.xml
├── order-app/
│   └── pom.xml
└── billing-app/
    └── pom.xml
```

### 6.1. Aggregator POM

`shop-platform/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.shop</groupId>
    <artifactId>shop-platform</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>shared-library</module>
        <module>order-app</module>
        <module>billing-app</module>
    </modules>
</project>
```

`packaging` is `pom` because this module acts as an aggregator/parent. It lists child modules; listing modules does not automatically mean every module depends on all other modules.

### 6.2. Library POM

`shared-library/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.shop</groupId>
        <artifactId>shop-platform</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>shared-library</artifactId>
    <packaging>jar</packaging>
</project>
```

The library module builds a JAR with coordinates `com.example.shop:shared-library:1.0.0`. The parent POM manages shared configuration; it is not synonymous with an application's runtime/compile dependency.

### 6.3. Applications Declaring a Dependency on the Library

In `order-app/pom.xml`:

```xml
<dependencies>
    <dependency>
        <groupId>com.example.shop</groupId>
        <artifactId>shared-library</artifactId>
        <version>${project.version}</version>
    </dependency>
</dependencies>
```

`billing-app/pom.xml` declares a similar dependency. The Maven reactor recognizes dependencies between modules in the same reactor and orders the build so the library is processed before its consumers.

### 6.4. Running the Build

From the aggregator directory:

```bash
# Build the entire reactor
./mvnw clean verify

# Build one module and its dependencies in the reactor
./mvnw -pl order-app -am verify

# Build only the library
./mvnw -pl shared-library verify
```

`-pl` selects projects/modules in the reactor; `-am` (also make) instructs Maven to also build the projects that the selected module depends on. When running a child module without the aggregator or without having installed/published the dependency, Maven may require the corresponding artifact in a repository.

### 6.5. Parent POM and Dependency Are Two Different Relationships

A parent POM provides inherited configuration such as properties, plugin management, and dependency management. A dependency declared in `<dependencies>` states that the module needs that library for compile/runtime/test according to its scope.

A module can inherit from the same parent as another module without depending on that module. Conversely, a module can use an artifact without inheriting from that artifact's parent. Do not use a parent relationship solely to express library usage.

## 7. API Contract and Implementation: Extracting the Right Shared Part

When multiple applications need to exchange data or invoke the same capability, decide which part is the contract and which part is the implementation.

For example:

```text
shop-platform/
├── customer-contracts/
├── customer-domain/
├── customer-persistence/
├── order-app/
└── billing-app/
```

One possible organization is:

- `customer-contracts`: DTOs, event schemas, interfaces, or exchanged data types.
- `customer-domain`: logic and value objects belonging to the customer domain.
- `customer-persistence`: storage adapter, depending on database frameworks/drivers.
- `order-app`: use cases and interfaces for the order application.
- `billing-app`: use cases and interfaces for the billing application.

Not every project needs five modules like this. Split only when responsibilities and lifecycles of the parts differ clearly enough. If `customer-contracts` contains only one DTO and has no need for independent reuse, creating a separate module may not yet be necessary.

### 7.1. Contracts Should Not Contain Implementation Details

A contract module should generally avoid depending on web frameworks, ORMs, or specific SDKs if consumers do not need them. DTOs can use standard Java types; interfaces can describe behaviors that adapters implement. This keeps consumers from being forced to pull an entire implementation framework onto their compile classpath.

### 7.2. Do Not Share Database Entities by Default

Database entities usually reflect a single application's schema and mappings. If two applications share an entity just to exchange data, schema changes can cause cascading effects. Consider creating stable DTOs/contracts for communication and keeping entities in the module that owns persistence.

Share entities only when modules genuinely belong to the same bounded context and accept the same schema change lifecycle. If two applications have separate data ownership, separate contracts generally reduce coupling.

### 7.3. Avoid Unnecessary Framework Dependencies

If a library only contains value objects or pure algorithms, do not add a Spring Boot starter, Servlet API, or ORM just because the first application uses them. Framework dependencies make the library heavier and restrict where it can be used.

If the library genuinely needs framework integration, you can separate core and adapter:

```mermaid
flowchart TD
    C["validation-core"] --> S["validation-spring-adapter"]
    C --> A["order-app"]
    S --> A
```

Consumers that only need the core do not have to pull in the Spring adapter. Applications using Spring can add the adapter separately.

## 8. Controlling the Library's Public API

Once a module is used by multiple applications, its public API becomes a contract between producer and consumers. API changes can impact multiple repositories or pipelines.

### 8.1. Keep the Public API Small

Make public only the classes, methods, and types that consumers need. Internal helpers should be package-private or placed in non-exported packages. A small API makes the library easier to maintain and reduces the compatibility surface that must be preserved.

### 8.2. Prefer Stable Data Types

The public API should avoid exposing implementation classes or unnecessary framework details. For instance, returning `List<Customer>` is usually more flexible than returning a specific collection implementation. Interfaces and immutable value objects help consumers rely less on how the library is implemented internally.

### 8.3. Compatible Changes

The following changes commonly risk breaking consumers:

- Removing or renaming a public class/method.
- Changing parameter types or return types.
- Reducing the visibility of an API.
- Changing semantics or exception contracts.
- Upgrading a public dependency to an incompatible version.
- Changing serialization formats or DTO/event schemas.

When major changes are needed, consider deprecating the old API first, providing a migration path, or releasing a new major version according to versioning policy.

### 8.4. Semantic Versioning

If the library is released independently, Semantic Versioning is a useful convention:

- **MAJOR:** incompatible changes.
- **MINOR:** backward-compatible feature additions.
- **PATCH:** backward-compatible bug fixes.

SemVer is only meaningful when the team clearly defines the public API and adheres to the rules. Changing behavior or public dependencies can break consumers even if Java method signatures remain unchanged.

## 9. Library Testing and Application Integration Testing

Splitting out a module enables isolated testing, but it does not eliminate the need to test how the library is used inside applications.

### 9.1. Unit Tests in the Library

The library should test the rules and behaviors it owns. For example, `Money` needs tests for:

- Rejecting null amount/currency if the contract disallows them.
- Comparing or computing currency amounts according to defined rules.
- Handling rounding/scale properly if the library owns that logic.
- Not depending on machine locale/timezone.

Library tests run inside the library module without booting the entire application.

### 9.2. Consumer Tests

Applications need to test how they use the library: data mapping, API calls, error handling, or framework integration. These tests verify that the contract and implementation work together properly in a real context.

### 9.3. Contract Tests When There Are Multiple Consumers

If multiple applications depend on the same API or schema, contract tests can verify that the producer still satisfies consumer expectations. When the library changes, the pipeline can run relevant consumer tests or compatibility checks before publishing a new version.

### 9.4. Do Not Leak Test Dependencies to Consumers

In Gradle, the library's JUnit dependency should be in `testImplementation`; in Maven, use scope `test`. Consumers do not need to receive the library's test framework simply because they depend on its runtime JAR.

## 10. Versioning and Publishing Shared Libraries

In a Gradle multi-project build, project dependencies allow modules to consume outputs directly within the same build. When a library is used by multiple repositories or released independently, its artifact needs to be published to a repository so consumers can resolve it by coordinates/version.

### 10.1. When to Use a Project Dependency?

Use a project dependency when:

- Modules belong to the same build and usually change together.
- You need to build/test the entire system within one task graph.
- You want Gradle to automatically order prerequisites across modules.
- Versions of the library and consumers are managed together.

### 10.2. When to Use a Published Dependency?

Use a published artifact when:

- Consumers live in other repositories.
- The library has its own release lifecycle.
- Different teams need to choose versions independently.
- You want to reuse pre-built/tested artifacts rather than source projects.
- You need release history and compatibility control.

Example published dependency:

```groovy
dependencies {
    implementation 'com.example.shop:shared-library:1.2.0'
}
```

Maven:

```xml
<dependency>
    <groupId>com.example.shop</groupId>
    <artifactId>shared-library</artifactId>
    <version>1.2.0</version>
</dependency>
```

### 10.3. Publishing from Gradle

The Gradle Maven Publish plugin can publish JARs and metadata:

```groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.example.shop'
version = '1.2.0'

publishing {
    publications {
        library(MavenPublication) {
            from components.java
        }
    }
    repositories {
        maven {
            name = 'internal'
            url = uri(layout.buildDirectory.dir('repo'))
        }
    }
}
```

This example uses `build/repo` to illustrate a local target repository; production repositories are typically internal URLs and require securely supplied credentials. Do not put tokens/passwords into committed build scripts.

### 10.4. Publishing from Maven

Maven can install artifacts into the local repository with:

```bash
./mvnw install
```

And publish to a configured remote repository with:

```bash
./mvnw deploy
```

`install` only makes the artifact available in the local Maven repository on the current machine. `deploy` pushes the artifact to the remote repository according to distribution management and credentials configuration. These are two different actions.

### 10.5. Consumers Should Upgrade Versions Deliberately

Do not let every application automatically pull the latest version of a library in production. Consumers should declare explicit versions or use a BOM/platform/central dependency management. When upgrading versions, review release notes, compatibility, and the dependency graph, and run consumer tests.

## 11. Avoiding Unnecessary Transitive Dependencies

A shared library can cause consumers to receive extra transitive dependencies. An internal dependency should not become public simply because the build script declared the wrong configuration or scope.

### 11.1. Gradle: API vs. Implementation

If the library's public signatures use types from another dependency, use `api` when consumers need those types on their compile classpath. If the dependency is used only internally, use `implementation`. Inspect using:

```bash
./gradlew :order-app:dependencies --configuration compileClasspath
./gradlew :order-app:dependencies --configuration runtimeClasspath
```

Compare compile and runtime classpaths to see which dependencies are visible to the consumer at each stage.

### 11.2. Maven: Scope and Dependency Management

Maven scopes such as `compile`, `provided`, `runtime`, and `test` determine where dependencies appear on classpaths and how they propagate transitively. Dependency management governs default versions/scopes without adding artifacts to the graph on its own.

Inspect with:

```bash
./mvnw -pl order-app dependency:tree
```

If a consumer receives an unnecessary library, trace the branch pulling it in and fix the scope or module design where the dependency is owned. Do not add exclusions in the consumer merely to mask a dependency leak that can be fixed at the producer.

### 11.3. Avoid Depending on Consumer Implementations

If the shared library needs to invoke a service provided by the application, declare an appropriate interface or callback and let the application pass in the implementation. Do not add a dependency from the library back to the application just to access that class.

Example contract:

```java
package com.example.shop.contract;

public interface CustomerLookup {
    CustomerSummary findById(String customerId);
}
```

The application can implement it:

```java
package com.example.shop.order;

import com.example.shop.contract.CustomerLookup;
import com.example.shop.contract.CustomerSummary;

public class OrderCustomerLookup implements CustomerLookup {
    @Override
    public CustomerSummary findById(String customerId) {
        // Look up the customer via a service/repository in the order application.
        return null;
    }
}
```

This example only illustrates dependency direction; a real implementation must return results or handle not-found cases according to the contract. The module containing the interface does not need to know `OrderCustomerLookup` exists.

## 12. When a Shared Library Becomes a Bottleneck

An overly large shared module can become a "god module": every application depends on it, every change affects numerous consumers, and frequent releases carry high risk.

Warning signs:

- The module contains many unrelated features.
- A small change forces all applications to bump versions.
- The dependency graph includes many frameworks and drivers that consumers do not need.
- The public API changes frequently.
- Applications use completely different parts yet must receive the same large artifact.
- It is unclear which team owns the module or who approves changes.

How to address it:

1. Split by responsibility and bounded context, not class by class.
2. Create small contract modules when multiple consumers only need APIs/data types.
3. Push adapters/framework integrations into separate modules.
4. Shrink the public API and make internal helpers package-private.
5. Manage versioning and compatibility by consumer group.
6. Define owners, release policies, and deprecation workflows.

Do not split modules too granularly. Every module added to the build adds configuration, tests, dependency resolution, and maintenance overhead. Seek meaningful, stable boundaries rather than turning every package into its own project.

## 13. Related Architectural Choices

### 13.1. Shared Library or Shared Service?

A Java library is embedded into the application via the classpath. Each application has a copy of the dependency in its artifact/runtime. If you need to share state or a centralized process over the network, an independent service may be needed instead of a library.

| Shared library | Shared service |
|---|---|
| Runs inside the consumer's process | Runs independently over a network/separate process |
| Consumers upgrade version to receive changes | Consumers call a stable endpoint/protocol |
| No network latency for internal calls | Has latency, timeouts, retries, and network failures |
| Can create compile/runtime dependency coupling | Coupling shifts to API/protocol and operations |
| Suits embeddable logic/contracts | Suits capabilities requiring centralization or shared state |

Do not create a service just to avoid a module dependency, and do not embed a library if actual requirements demand a centralized processing point.

### 13.2. Monorepo or Separate Repository?

A library can live in the same monorepo as applications or be published from a separate repository. A monorepo is convenient for synchronized changes and project dependencies. Separate repositories establish clearer release boundaries but require publishing, versioning, and consumer update workflows.

You can start with a multi-project build when teams need to develop together, then move to published artifacts when the library gains independent consumers and lifecycles. You do not need to split repositories simply because you split modules.

### 13.3. Java Modules (JPMS) and Build Modules

A Gradle/Maven project module is a build unit. The Java Platform Module System (JPMS) with `module-info.java` is a language/runtime-level module mechanism. The two concepts are related but not identical.

A Gradle subproject might not declare `module-info.java`; a JAR can be an automatic module or a classpath artifact. When a project uses JPMS, you additionally manage `requires`, `exports`, and the module path. Extracting a shared library at the build level still requires a clear dependency direction whether JPMS is used or not.

## 14. Process for Extracting a Library from an Existing Application

Suppose `order-app` currently contains `Money`, `CurrencyRules`, and `CustomerCode`, and `billing-app` wants to use these classes. You can follow these steps:

### Step 1: Identify What Is Genuinely Shared

Find classes needed by multiple consumers and check what they depend on. If `Money` only uses the Java standard library, it is easy to extract. If `CustomerCode` depends on a Spring repository or database entity in `order-app`, extract an abstraction or redefine the contract first.

### Step 2: Define the Public API

Select the classes, constructors, methods, and types consumers need. Keep internal helpers package-private. Define nullability, exceptions, mutability, and semantics so consumers understand the contract.

### Step 3: Create the New Module

Add `shared-library` to Gradle settings or the Maven aggregator. Move the code and tests belonging to the library's responsibility. Update packages if needed, while considering compatibility with code already using the old packages.

### Step 4: Eliminate Reverse Dependencies

Check imports and build files. If the library still depends on `order-app`, determine which parts need independent interfaces/contracts or which parts should remain in the application. Do not keep reverse dependencies just to avoid redesigning the API.

### Step 5: Declare Consumer Dependencies

Add `implementation project(':shared-library')` in Gradle or the dependency coordinates in Maven. Delete the old source copy so two implementations do not coexist.

### Step 6: Verify Compilation and the Dependency Graph

Build the library alone, then build each consumer. Inspect compile/runtime classpaths to ensure the library does not pull in unnecessary dependencies. Verify that the task/project graph has no cycles.

### Step 7: Run Tests in Both Producer and Consumers

Run the library's unit tests and the applications' integration/consumer tests. If the API changed, update consumers in the same change or publish a compatible version.

### Step 8: Decide on the Release Lifecycle

If the module is only used within the same build, a project dependency may suffice. If consumers are independent, publish the artifact and establish versioning, repositories, release notes, and compatibility policies.

## 15. Example Dependency Graph Before and After Extraction

Before extraction:

```mermaid
flowchart TD
    B["billing-app"] --> O["order-app"]
    O --> D["order database / web stack"]
```

`billing-app` is forced to depend on the application module along with its dependencies.

After extraction:

```mermaid
flowchart TD
    S["shared-library"] --> O["order-app"]
    S --> B["billing-app"]
    O --> OD["order infrastructure"]
    B --> BD["billing infrastructure"]
```

Both applications use the library, while application-specific infrastructure stays with each application. The build can compile the library first, then build each consumer according to the dependency graph.

## 16. Common Mistakes When Splitting Modules

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Gradle reports circular dependency | Library and app depend back on each other | Move abstractions to an independent module, remove reverse edge |
| Maven reactor cannot order modules | Module dependencies form a cycle | Review `<dependencies>` between modules |
| Consumer cannot compile types in library API | Gradle internal dependency needs `api`, or Maven scope/metadata is unsuitable | Check public signatures and compile classpath |
| Consumer misses classes at runtime | Dependency declared with wrong scope/configuration or artifact lacks runtime dependencies | Check runtime classpath and publication metadata |
| Consumer pulls in unnecessary frameworks | Library exposes implementation dependencies as API or module includes too much integration | Switch to `implementation`, extract adapters |
| Two copies of a class coexist | Old source not deleted or dependency points to an old version | Remove source copy and inspect dependency tree |
| Building child module alone fails | Missing project dependency in reactor or artifact not installed/published | Use `-am`, project dependencies, or proper publish/install workflow |
| Small change forces many applications to bump versions | Public API or shared module is too broad | Narrow API, split responsibilities, manage compatibility |

## 17. Useful Commands When Working with Shared Libraries

Gradle:

```bash
# View projects in the build
./gradlew projects

# Build the library
./gradlew :shared-library:build

# Build consumer and prerequisites
./gradlew :order-app:build

# View consumer's compile classpath
./gradlew :order-app:dependencies --configuration compileClasspath

# View consumer's runtime classpath
./gradlew :order-app:dependencies --configuration runtimeClasspath

# See why a dependency appears
./gradlew :order-app:dependencyInsight \\
    --dependency shared-library \\
    --configuration runtimeClasspath
```

Maven:

```bash
# Build the entire reactor
./mvnw clean verify

# Build order-app along with modules it depends on
./mvnw -pl order-app -am verify

# View consumer's dependency tree
./mvnw -pl order-app dependency:tree

# Install the library to the local repository if needed outside the reactor
./mvnw -pl shared-library install
```

These commands assume the example module names and build structure. In a real project, use the declared Gradle project paths or Maven module paths.

## 18. Principles for Maintaining a Shared Library Long-Term

- Keep dependency direction flowing from applications to the library, with no reverse dependencies.
- Group shared code by clear responsibilities and contracts.
- Keep the public API small and stable.
- Use `api` in Gradle only when a dependency actually appears in the public API; prefer `implementation` for internal dependencies.
- Choose appropriate Maven scopes and manage versions centrally via parent/BOM when needed.
- Separate the core library from framework adapters if consumers have different needs.
- Test the library independently and test how consumers integrate it.
- Use project dependencies within a shared build; use published artifacts when consumers have independent lifecycles.
- Pin versions and write release notes so consumers upgrade intentionally.
- Monitor the dependency graph to catch cycles, dependency leaks, and oversized modules.
- Define owners and a deprecation/compatibility policy for the library.

Extracting a shared library from the application that uses it is about designing a boundary with clear responsibilities. The library should hold reusable APIs and logic without needing to know which application calls it; applications depend on the library to use that capability while retaining their own UI, persistence, configuration, and deployment details. In Gradle, project dependencies and `api`/`implementation` express this relationship in a multi-project build; in Maven, aggregators, reactor dependencies, and artifact coordinates guide builds in the same direction. When the dependency graph is unidirectional, the API is controlled, and versions are managed deliberately, modules can be built, tested, and released more independently while still reusing shared functionality.
