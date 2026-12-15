# Organizing Source Files, Resources, and Test Code

> Scope: organizing a modern Java project running on JDK 27. The examples follow common Maven and Gradle source conventions; the structure can be adjusted via build configuration when a project has clear needs.

## 1. Why Separate Source Code, Resources, and Test Code?

A Java program typically consists of three groups of inputs with distinct lifecycles:

- **Source code** consists of `.java` files compiled into bytecode. They describe the application's types, behaviors, and entry points.
- **Resources** are data read by the application or library at runtime, such as default configurations, content templates, localized messages, schemas, SQL files, and service metadata.
- **Test code** verifies the behavior of the source code. Tests may require separate data, separate libraries, and a different execution setup from the production application.

Separating these three groups lets build tools know what gets compiled, what gets packaged, and what exists only in the test environment. As a result, the release JAR does not accidentally include test fixtures or test-only dependencies; production resources are bundled into the artifact; and tests can run reproducibly on developer machines as well as in CI.

## 2. Standard Directory Structure for a Java Project

Both Maven and Gradle support the following common directory convention:

```text
order-service/
├── pom.xml                         # or build.gradle.kts
├── README.md
├── .gitignore
├── src/
│   ├── main/
│   │   ├── java/
│   │   │   ├── module-info.java    # only present when using a named module
│   │   │   └── com/acme/orders/
│   │   │       ├── OrderApplication.java
│   │   │       ├── api/
│   │   │       ├── domain/
│   │   │       ├── application/
│   │   │       └── infrastructure/
│   │   └── resources/
│   │       ├── application.properties
│   │       ├── config/
│   │       ├── templates/
│   │       └── META-INF/
│   └── test/
│       ├── java/
│       │   └── com/acme/orders/
│       │       ├── domain/
│       │       └── application/
│       └── resources/
│           └── fixtures/
└── target/                         # created by Maven during build
```

With Gradle, the default output directory is usually `build/` instead of `target/`. You do not need to pre-create unused directories; build tools process the source directories that exist.

| Path | Contents | Included in production artifact? |
| --- | --- | --- |
| `src/main/java` | Java code of the application or library | Yes, after compilation |
| `src/main/resources` | Resources needed when the application runs | Yes, copied into output/JAR |
| `src/test/java` | Test classes | No |
| `src/test/resources` | Fixtures and resources used only for tests | No |
| `target/` or `build/` | Bytecode, processed resources, reports, and generated artifacts | Build output, not source to edit manually |

Maven calls this the *Standard Directory Layout*. Gradle's Java Plugin uses two default source sets, `main` and `test`, with their corresponding Java and resources directories. If you need a different layout, declare it explicitly in the POM or Gradle source sets so all build machines use the same rules. (See official documentation in the References section.)

## 3. Organizing Packages and Java Files

### 3.1. Directory Paths Must Match Packages

A file declaring the package:

```java
package com.acme.orders.domain;

public final class Order {
    // ...
}
```

should reside at:

```text
src/main/java/com/acme/orders/domain/Order.java
```

Package names are lowercase, using the organization's reversed domain name or a stable namespace controlled by the team. Avoid placing application classes in the default package because classes in named packages cannot import classes from the default package and it becomes difficult to manage as the project grows.

For public top-level types, the filename should match the type name, e.g., `Order.java` for `public class Order`. Package-private types or small helper types may be placed in the same file when they are genuinely tightly coupled to the main type; avoid grouping multiple independent components into one file merely to reduce the file count.

### 3.2. Choosing Package Boundaries by Responsibility

Packages are organizational and access boundaries at the source code level. Common partitioning strategies include:

- **By technical layer:** `api`, `application`, `domain`, `infrastructure`. This suits projects with clear responsibility layers where the team needs uniform dependency rules.
- **By feature/business capability:** `orders`, `customers`, `payments`, where each area contains its related API, processing, and persistence components. This keeps changes for a feature localized close together.
- **Combining both:** partition by feature at the top level, then separate technical layers inside each feature once the amount of code is large enough.

Example feature-based structure:

```text
com/acme/shop/
├── orders/
│   ├── api/
│   ├── application/
│   ├── domain/
│   └── infrastructure/
├── customers/
│   ├── api/
│   ├── application/
│   └── domain/
└── payments/
    ├── application/
    └── domain/
```

There is no single package layout that fits every system. Use names reflecting real business concepts or responsibilities; keep classes that frequently change together close together; and avoid generic packages like `misc`, `common`, or `utils` holding everything without an obvious home. A `common` package should exist only when there is a stable set of shared concepts with clear ownership and a well-defined API.

### 3.3. Keeping Dependency Boundaries Understandable

In a layered application, code orchestrating use cases typically depends on the domain model and required abstractions. Storage, HTTP, or framework details should be kept at the edges. For instance, the domain should not need to import a web controller merely to express a pricing rule.

Boundaries can be enforced via package conventions, automated architecture checks, or the Java Platform Module System (JPMS) when the system requires runtime module boundaries. Do not create packages or modules merely to mirror every physical folder; every boundary should carry meaning in terms of responsibility, dependencies, or deployment.

## 4. Multi-Module Projects and the Java Platform Module System

From a build perspective, a **multi-project/multi-module build** is a group of projects managed together under a shared build root. Each build module typically has its own configuration and artifact. Example:

```text
shop-platform/
├── pom.xml                 # parent POM
├── shop-domain/
│   ├── pom.xml
│   └── src/main/java/
├── shop-application/
│   ├── pom.xml
│   └── src/main/java/
└── shop-web/
    ├── pom.xml
    └── src/main/java/
```

A Gradle multi-project build has a similar structure with `settings.gradle.kts` at the root and subprojects beneath. Each module should represent a unit with clearly describable responsibilities, dependencies, and testing strategies. Avoid splitting modules too finely, which makes configuration, versioning, and cross-module changes expensive.

Be careful to distinguish a build tool module from a **JPMS named module**. The two concepts can work together, but they are not synonymous: a Maven module does not automatically become a JPMS module. A Java named module has a module descriptor `module-info.java`, declaring dependencies with `requires`, public APIs with `exports`, and services with `uses`/`provides`.

Minimal descriptor example:

```java
module com.acme.orders {
    requires java.net.http;

    exports com.acme.orders.api;
}
```

When built into a modular JAR, the descriptor is compiled into `module-info.class` at the root of the JAR. When run on the module path, the runtime resolves dependencies by module name and enforces JPMS encapsulation rules. A JAR without a module descriptor can still run on the class path; it does not become an explicit module simply by sitting in a directory named `module`.

Use JPMS when the system needs explicit dependency declarations, restricted package accessibility, or module-based service provisioning. For small applications or libraries without those requirements, a clean package structure with a build-tool-managed class path may already suffice. If using JPMS, carefully inspect `exports`, `opens`, and resource access; do not open entire packages to reflection without a reason.

## 5. Placing and Reading Resources

### 5.1. Production Resources

Place static data needed by the application in `src/main/resources`. Example:

```text
src/main/resources/
├── application.properties
├── config/
│   └── default-policy.json
├── templates/
│   └── order-confirmation.html
├── i18n/
│   ├── messages.properties
│   └── messages_vi.properties
└── META-INF/
    └── services/
        └── com.acme.orders.spi.PaymentProvider
```

Build tools copy resource contents into the source set's output and place them in the JAR following the matching path structure. Thus, `config/default-policy.json` is looked up by the resource name `config/default-policy.json`, not by an absolute path into the project directory.

Use `META-INF/services/<fully-qualified-interface-name>` to configure `ServiceLoader` providers when deploying via the service provider mechanism on the class path. With named modules, declare providers in `module-info.java` using `provides ... with ...` and declare usage sites with `uses` when needed. Do not create service configuration files arbitrarily; choose the declaration matching your packaging and deployment model.

### 5.2. Reading Resources via Class Loader APIs

A resource packaged inside a JAR does not necessarily exist as a standalone file on the file system. Therefore, avoid combining `user.dir` with a relative path and using `FileInputStream` to read default application resources. That approach depends on the working directory and may work on a developer machine while failing when the application is run from a JAR.

You can use `Class.getResourceAsStream` to read a resource associated with a class:

```java
package com.acme.orders;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

public final class DefaultSettings {
    private DefaultSettings() {
    }

    public static Properties load() throws IOException {
        var properties = new Properties();

        try (InputStream input =
                     DefaultSettings.class.getResourceAsStream(
                             "/application.properties")) {
            if (input == null) {
                throw new IllegalStateException(
                        "Missing application.properties");
            }

            try (var reader = new InputStreamReader(
                    input, StandardCharsets.UTF_8)) {
                properties.load(reader);
            }
        }

        return properties;
    }
}
```

Two path rules to remember:

- With `SomeClass.class.getResourceAsStream("/config/app.json")`, the leading `/` indicates a path from the resource root.
- With `SomeClass.class.getResourceAsStream("app.json")`, the path is resolved relative to that class's package.
- With `SomeClass.class.getClassLoader().getResourceAsStream("config/app.json")`, the resource name has no leading `/` and is resolved from the class loader root.

If a resource is not found, these APIs can return `null`; check and throw a contextual error rather than letting a null failure surface far from where the data was read. Use try-with-resources to close streams. The example above uses `Properties.load(Reader)` with UTF-8 to handle Unicode content; the `Properties.load(InputStream)` overload has its own encoding rules and should not be used interchangeably without care for UTF-8 files.

In a named module, resources in packages are subject to JPMS encapsulation rules. `Class.getResourceAsStream` may not be able to access non-class resources in packages not opened to the calling module. Place resources in an appropriate location or declare minimally scoped `opens` when truly necessary. The Java SE 27 documentation for `Class`, `ClassLoader`, and `Module` is the authoritative source for these rules.

### 5.3. Separating Default Configuration from Environment Configuration

Packaged resources are suited for non-sensitive defaults, schemas, and templates. Values that vary by deployment environment—such as service URLs, connection limits, feature flags, or credentials—should be provided through runtime configuration mechanisms, environment variables, or a secret management system.

Do not commit passwords, tokens, private keys, or production data into `src/main/resources`. Files packaged inside a JAR can be read by anyone receiving the artifact. If configuration must differ across local, test, staging, and production, define the configuration sources and precedence order clearly; avoid building a separate JAR per environment when the same artifact can be configured at runtime.

Do not use resource filtering to substitute secrets into artifacts. If the build has a filtering step, apply it only to non-sensitive placeholders and inspect the final contents inside the JAR.

## 6. Organizing Test Code and Test Fixtures

### 6.1. Placing Tests Close to Production Code Structure

Java tests live in `src/test/java`; test-only resources live in `src/test/resources`. An easy-to-navigate convention is mirroring the production code's package hierarchy in tests:

```text
src/
├── main/
│   ├── java/com/acme/orders/domain/PriceCalculator.java
│   └── resources/config/default-policy.json
└── test/
    ├── java/com/acme/orders/domain/PriceCalculatorTest.java
    └── resources/fixtures/prices.json
```

Tests are compiled with the test classpath, which includes production outputs and test dependencies. Test resources are also placed on the test runtime classpath. They should not be placed in `src/main/resources`, because doing so could leak test-specific data into the release artifact.

### 6.2. Writing Behavior-Focused Tests

Test class names typically combine the component name with the `Test` suffix; method names state the condition and expected outcome. Example using JUnit Jupiter:

```java
package com.acme.orders.domain;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class PriceCalculatorTest {
    @Test
    void appliesDiscountToEligibleOrder() {
        var calculator = new PriceCalculator();

        var total = calculator.totalAfterDiscount(
                100, 10);

        assertEquals(90, total);
    }
}
```

The example only illustrates test organization; in real applications, monetary types should use an exact decimal representation such as `BigDecimal` along with business-defined scale/rounding rules.

A good test verifies observable behavior with clear inputs and expected outcomes. Avoid asserting on private details or internal call order unless that is part of the component's contract. When using parameterized tests, similar data cases can be grouped into a single test with multiple inputs to reduce duplication while preserving descriptive case names.

### 6.3. Using Fixtures and Temporary Directories Properly

Shared sample data for tests can be placed in `src/test/resources/fixtures`. Read fixtures via the class loader similarly to production resources, anchored to the test class:

```java
try (var input = PriceCalculatorTest.class
        .getResourceAsStream("/fixtures/prices.json")) {
    if (input == null) {
        throw new IllegalStateException("Missing test fixture");
    }
    // Parse and assert the fixture content.
}
```

Data created by a test during execution should be written to a temporary directory provided by the test framework, such as JUnit Jupiter's `@TempDir`. Do not write test files into the repository working directory or use an absolute path tied to a personal machine. Each test should prepare its own data and clean up necessary resources without depending on execution order or leftover state from previous tests.

For large fixtures, sensitive data, or scenario-driven data, consider factories/builders or data generators instead of storing many hard-to-sync JSON/CSV copies. Fixtures should be small, descriptively named, and contain only the fields needed for the test scenario.

### 6.4. Distinguishing Testing Levels

| Test Type | Objective | Example |
| --- | --- | --- |
| Unit test | Verify a class or a business rule in a small scope | Calculating order totals, checking validation |
| Integration test | Verify interaction between multiple real components | Repository with a test database, HTTP client with a test server |
| Contract test | Verify the communication contract between consumer and provider | Schema, status codes, and API payloads |
| End-to-end test | Verify critical flows through the system close to deployment setup | Creating an order from API to persistence and verifying the result |

You do not need to turn every test into an end-to-end test. Unit tests should be fast and reliable; integration tests require explicitly managed external resources; end-to-end tests should focus on high-value flows because their cost and environmental sensitivity are typically higher.

If integration tests need a different classpath, dependencies, or lifecycle from unit tests, separate them into a distinct source set/task. Gradle supports declaring additional source sets and corresponding test tasks. With Maven, configure the appropriate testing plugins to separate unit and integration phases; do not assume an arbitrary directory will be run automatically by the build tool.

## 7. Letting Build Tools Manage Source Sets and Artifacts

### 7.1. Maven

Maven recognizes standard directories without extra configuration. Builds are typically run via the repository's Maven Wrapper so the team and CI use the same Maven version:

```bash
./mvnw test
./mvnw package
```

On Windows, use `mvnw.cmd`. The `test` goal runs tests configured for the test phase; `package` proceeds to package the artifact. The target Java version should be declared consistently in the compiler configuration, for example setting `maven.compiler.release` to `27`, and CI must use a matching JDK/toolchain.

### 7.2. Gradle

The Java Plugin defines the `main` and `test` source sets along with the corresponding compilation and resource processing tasks. You can run:

```bash
./gradlew test
./gradlew build
```

On Windows, use `gradlew.bat`. With the Kotlin DSL, you can declare the JDK toolchain as follows:

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}
```

Configuring a toolchain ensures the build requests an appropriate JDK rather than implicitly relying on the first JDK found in `PATH`. Also check CI, IDE, and test-running task configurations to avoid compiling with one JDK and executing with another.

Gradle allows creating additional source sets when needed, such as for integration tests or benchmark code. Each source set has its own Java sources, resources, compile classpath, and runtime classpath. Create extra source sets only when there is a real difference in dependencies or lifecycle; otherwise, the simple `main`/`test` convention is easier to maintain.

### 7.3. Generated Source Code

Some projects use annotation processors or generators to produce Java source files. Outputs should be placed in a generated-sources directory managed by the build tool, such as under `target/generated-sources` or `build/generated`, and registered with the corresponding source set.

Do not manually edit auto-generated files, as the next build may overwrite them. Edit the schema, template, annotations, or generator input configuration instead. Commit generated sources only when explicitly required by the project's release process or reproducibility requirements.

## 8. Packaging and Verifying Resources in JARs

When building an artifact, compiled classes and production resources are placed inside the JAR. You can inspect archive contents with JDK 27:

```bash
jar --list --file target/order-service.jar
```

With Gradle, replace the path with the JAR located in `build/libs`. Verify that:

- Required production classes and resources are present.
- Test classes and test fixtures have not leaked into the production JAR.
- No secret files, logs, personal machine data, or extraneous build outputs are included.
- Resource paths inside the JAR match the names the source code looks up.

If the artifact is a modular JAR, you can use `jar --describe-module --file path/to/app.jar` to verify the module descriptor is recognized. A modular JAR is placed on the module path; if placed on the class path, it is treated as a non-modular JAR. Choosing class path or module path must be consistent with how the application is built and launched.

## 9. Running a Standalone Java File During Experimentation

Modern JDKs support source-file mode, for example:

```bash
java HelloWorld.java
```

The launcher compiles the source file in memory and runs the class declared in the file. This mode is useful for small examples, API experiments, exercises, or short utilities that do not need a full build structure. When the program grows into an application with multiple classes, resources, dependencies, or tests, move to a project with explicit source sets and build configuration. Source-file mode does not replace the dependency, testing, and packaging workflow of Maven/Gradle.

## 10. Applied Example: Order Management Service

A team building an order management service could organize it as follows:

1. `Order`, `OrderLine`, and total-calculation rules reside in the domain package under `src/main/java`.
2. The order-creation use case resides in the application package and coordinates the domain with required ports.
3. HTTP and persistence adapters reside in the infrastructure package or corresponding modules.
4. `application.properties` contains non-sensitive defaults; database endpoints and secrets are supplied from the deployment environment.
5. Tests for total-calculation rules reside in the matching test package. JSON fixtures used to test import/export reside in `src/test/resources/fixtures`.
6. Repository integration tests run against an isolated test database instance, then close resources upon completion.
7. CI runs tests, packages the JAR, inspects artifact contents, and runs smoke tests on the exact declared JDK 27.

When adding a payment feature, the team can create a `payments` package or module if the business boundary and dependencies are sufficiently independent. Do not split out a module just because a few more classes are added; examine data ownership, public APIs, dependencies, and deployment needs first.

## 11. Project Structure Review Checklist

- [ ] Production code, production resources, test code, and test fixtures reside in the appropriate source sets.
- [ ] Directory paths match packages; packages are clearly named and avoid the default package.
- [ ] Filenames of public top-level types match the type names.
- [ ] Packages reflect features or responsibilities; dependencies between areas have clear directions.
- [ ] Maven/Gradle use consistent directory conventions or explicitly declared custom source sets.
- [ ] Resources are read via class/module/class loader rather than assuming they are files in the working directory.
- [ ] UTF-8 resources are read using APIs that specify the proper encoding.
- [ ] Secrets and environment-specific configurations are not packaged into artifacts.
- [ ] Tests have isolated data, are independent of execution order, and do not write to personal machine directories.
- [ ] Unit, integration, contract, and end-to-end tests are categorized according to cost and purpose.
- [ ] Generated sources are managed by the build tool and are not edited manually.
- [ ] Builds and tests use a consistent JDK 27 toolchain.
- [ ] JARs are inspected to confirm required resources are present and test fixtures/secrets are excluded.
- [ ] If using JPMS, module descriptors, `exports`, `opens`, `requires`, and service declarations reflect the intended boundaries.

## 12. Official Documentation Sources

- [Maven: Introduction to the Standard Directory Layout](https://maven.apache.org/guides/introduction/introduction-to-the-standard-directory-layout.html) — default source, resource, test, and output directories recognized by Maven.
- [Maven: Getting Started Guide](https://maven.apache.org/guides/getting-started/index) — Maven project structure and initialization.
- [Gradle: The Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html) — source sets, default directories, compile/resource/test tasks, and custom configuration.
- [Gradle: Building Java & JVM Projects](https://docs.gradle.org/current/userguide/building_java_projects.html) — organizing source sets and multi-part Java projects.
- [Java SE 27 API: Class](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Class.html) — `getResourceAsStream` and resource naming rules by package/module.
- [Java SE 27 API: ClassLoader](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ClassLoader.html) — resource paths, class loaders, and resource lookup mechanisms.
- [Java SE 27 Tool Specifications: javac](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — source path, class path, module path, and module source path.
- [Java SE 27 Tool Specifications: jar](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jar.html) — creating, listing, and describing JARs/modules.
- [JUnit 6 User Guide](https://docs.junit.org/6.1.0/user-guide/) — JUnit Platform, Jupiter programming model, and modern test organization.

When choosing Maven, Gradle, or JUnit versions for a project, verify the compatibility matrix against JDK 27 and pin versions in the build/wrapper configuration. Directory structure is a long-lived convention; plugin and library versions should be updated according to each tool's support lifecycle.
