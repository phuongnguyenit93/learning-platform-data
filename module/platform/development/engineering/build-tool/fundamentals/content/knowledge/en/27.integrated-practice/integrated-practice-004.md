# Separating Library and Application Modules to Verify Boundaries

As a Java project grows, putting all source code, configuration, dependencies, and entry points in a single module can cause business logic, external communication, and deployment configuration to depend on one another crosswise. A change in the application can prevent the library from building independently; the library might accidentally depend on frameworks or configurations that exist only in the application.

Separating a **library module** and an **application module** is a way to define and verify responsibility boundaries. The library provides reusable APIs and logic. The application uses those APIs, orchestrates workflows, and connects to the runtime environment. Dependencies should flow in one direction: **the application depends on the library; the library does not depend on the application**.

Separating modules is not just moving files into two directories. The boundary is meaningful only when the build graph, dependencies, packages/APIs, tests, and artifacts all reflect the same architecture. This lesson builds a small Java example, implements it with Gradle and Maven, and then checks whether the two modules are genuinely independent.

## 1. Goals and Expected Outcomes

We will build a simple system consisting of:

- **pricing-library:** contains APIs and pricing calculation rules. This module has no `main` method, does not know how to launch the application, and does not depend on the application module.
- **storefront-app:** contains the entry point, request orchestration, configuration, and user-facing interface. This module depends on `pricing-library`.

~~~mermaid
flowchart LR
    APP["storefront-app<br/>Application, entry point, orchestration"] --> LIB["pricing-library<br/>APIs and pricing logic"]
    JDK["Java platform"] --> APP
    JDK --> LIB
~~~

After the exercise, you should be able to prove:

1. Both modules have separate source sets and outputs.
2. The library builds and tests without needing the application.
3. The application declares a dependency on the library via the build tool.
4. The library does not import packages or depend on artifacts of the application.
5. The library's public API is sufficient for the application to use without accessing internal implementation.
6. The library's unit tests focus on the library contract; integration/startup tests belong to the application.
7. The build tool produces separate artifacts for each module.
8. Changes in the application do not force the library to depend back on it.

## 2. Distinguishing Build Modules, Java Packages, and JPMS

The term "module" can refer to three different concepts.

| Concept | Scope | Example |
|---|---|---|
| Build tool module | Build unit with separate sources, dependencies, and tasks | Gradle subproject or Maven reactor module |
| Java package | Class namespace grouping | `com.acme.pricing.api` |
| JPMS module | Module at the Java Platform Module System level, with a module descriptor | `module com.acme.pricing` in `module-info.java` |

In this lesson, we first separate modules at the build tool level. Each module has its own source directories, dependencies, and artifacts. That does not automatically create a JPMS module. A multi-module build can still use the traditional classpath. If you want to restrict exported packages at the JVM level using JPMS, `module-info.java` can be added after the build boundaries are clear.

### 2.1. Why Not Just Create Two Packages?

If you only create two packages inside the same module, they are still normally compiled, tested, and packaged together. The build tool cannot independently build the library without processing the application part; module-level dependencies are also unexpressed.

Two separate build modules allow:

- running library tests independently;
- declaring directional dependencies;
- producing a separate library artifact;
- reusing the library in another application;
- applying separate versioning or publishing when needed;
- detecting dependency cycles in the build graph.

Packages remain important for controlling APIs inside each module. Module boundaries and package boundaries complement each other.

### 2.2. Splitting Directories Alone Does Not Split Modules

A directory named `pricing-library` does not become a module if the build tool does not declare it in the project/module graph. Conversely, a module declared in Gradle settings or a Maven parent POM that still contains mixed packages lacks a clear responsibility boundary.

Verify directory structure, build configuration, dependency graph, source code, and artifacts together.

## 3. Designing Responsibilities Before Moving Code

Before creating modules, decide which parts belong to the library and which parts belong to the application.

### 3.1. Responsibilities of the Library

The library should own:

- data types and APIs needed by consumers;
- reusable business rules;
- validation tied to the business contract;
- algorithms or service logic independent of entry points;
- abstractions/ports needed to decouple logic from infrastructure;
- unit tests for public behavior and internal rules.

The library should avoid:

- `main` methods or application startup logic;
- reading environment variables directly to decide system-wide configuration;
- depending on controllers, UI, HTTP routes, or application frameworks;
- accessing a specific database if that is the responsibility of an application adapter;
- depending on application deployment configuration files;
- referencing classes in application packages.

A library can depend on third-party libraries if that is a reasonable part of its API or implementation. However, dependencies must be chosen intentionally and should not drag in the entire application framework.

### 3.2. Responsibilities of the Application

The application should own:

- the `main` method or entry point;
- runtime configuration and dependency injection;
- controllers, CLI, HTTP endpoints, or UI;
- adapters connecting databases, message brokers, and external services;
- orchestration across use cases;
- logging, metrics, and deployment configuration;
- integration tests verifying components are wired together.

The application depends on the library through a stable API. If the library needs to invoke behavior provided by the application, define an interface/port on the library side and let the application implement that interface. Do not create a reverse dependency just so the library can call an application class directly.

### 3.3. Dependency Direction Rule

~~~text
Application
    |
    v
Library API
    |
    v
Library implementation
~~~

In simple examples, API and implementation can reside in the same library module. If deeper separation is needed, a separate API module and a separate implementation module can be created, though there is no need to add modules without a reason.

A useful principle:

- the library does not know the application exists;
- the application knows the library through its public API;
- both can use the Java platform and chosen foundational dependencies;
- shared dependencies must be placed at the proper layer, avoiding a `common` module without clear boundaries.

## 4. Business Example: Order Price Calculation

The application receives a pricing request, constructs input data, and calls the library. The library computes subtotal, discount, and total, then returns the result. The application displays the result.

### 4.1. Library API

The library provides three public types:

- `PriceRequest`: input data;
- `PriceQuote`: calculation result;
- `PriceCalculator`: API performing the price calculation.

~~~java
package com.acme.pricing.api;

import java.math.BigDecimal;
import java.util.Objects;

public record PriceRequest(
        BigDecimal unitPrice,
        int quantity,
        BigDecimal discountRate) {

    public PriceRequest {
        Objects.requireNonNull(unitPrice, "unitPrice");
        Objects.requireNonNull(discountRate, "discountRate");
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException("unitPrice must not be negative");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (discountRate.signum() < 0
                || discountRate.compareTo(BigDecimal.ONE) > 0) {
            throw new IllegalArgumentException("discountRate must be between 0 and 1");
        }
    }
}
~~~

~~~java
package com.acme.pricing.api;

import java.math.BigDecimal;

public record PriceQuote(
        BigDecimal subtotal,
        BigDecimal discount,
        BigDecimal total) {
}
~~~

~~~java
package com.acme.pricing.api;

import java.math.BigDecimal;
import java.math.RoundingMode;

public final class PriceCalculator {

    public PriceQuote calculate(PriceRequest request) {
        BigDecimal subtotal = request.unitPrice()
                .multiply(BigDecimal.valueOf(request.quantity()))
                .setScale(2, RoundingMode.HALF_UP);
        BigDecimal discount = subtotal
                .multiply(request.discountRate())
                .setScale(2, RoundingMode.HALF_UP);
        BigDecimal total = subtotal.subtract(discount);
        return new PriceQuote(subtotal, discount, total);
    }
}
~~~

These classes know nothing about HTTP, console, databases, or frameworks. The library simply takes inputs and returns results. The application does not need to know how rounding algorithms are implemented.

### 4.2. Application Entry Point

~~~java
package com.acme.storefront;

import com.acme.pricing.api.PriceCalculator;
import com.acme.pricing.api.PriceQuote;
import com.acme.pricing.api.PriceRequest;

import java.math.BigDecimal;

public final class Main {

    public static void main(String[] args) {
        PriceCalculator calculator = new PriceCalculator();
        PriceRequest request = new PriceRequest(
                new BigDecimal("25.00"),
                4,
                new BigDecimal("0.10"));
        PriceQuote quote = calculator.calculate(request);
        System.out.println("Subtotal: " + quote.subtotal());
        System.out.println("Discount: " + quote.discount());
        System.out.println("Total: " + quote.total());
    }
}
~~~

The application imports the library's public API. The library does not import `com.acme.storefront`. This is the dependency direction to preserve.

### 4.3. Organizing API and Implementation

The example uses a simple `PriceCalculator` class to focus on module boundaries. In larger projects, packages can be separated:

~~~text
pricing-library
└── com.acme.pricing
    ├── api
    │   ├── PriceRequest
    │   ├── PriceQuote
    │   └── PriceCalculator
    └── internal
        └── RoundingPolicy
~~~

Classes in `internal` should not be considered part of the consumer contract. Package-private visibility can be used when classes needing access reside in the same package, or implementations can remain public when frameworks/extension points genuinely require it. Do not make every class public just so the application can access it.

## 5. Target Directory Structure

After splitting, the structure can look like:

~~~text
storefront/
├── settings.gradle.kts
├── build.gradle.kts
├── gradle.properties
├── pricing-library/
│   ├── build.gradle.kts
│   └── src/
│       ├── main/java/com/acme/pricing/api/
│       │   ├── PriceRequest.java
│       │   ├── PriceQuote.java
│       │   └── PriceCalculator.java
│       └── test/java/com/acme/pricing/api/
│           └── PriceCalculatorTest.java
└── storefront-app/
    ├── build.gradle.kts
    └── src/
        ├── main/java/com/acme/storefront/
        │   └── Main.java
        └── test/java/com/acme/storefront/
            └── ApplicationFlowTest.java
~~~

Each module has its own source set. The library's test directory verifies library behavior; the application's test directory verifies orchestration and integration with the library. If using Maven, the structure is similar except each module has a `pom.xml` and subdirectories are declared in the parent aggregator.

## 6. Gradle: Declaring a Multi-Project Build

A Gradle multi-project build uses the settings file to define the root project and subprojects.

### 6.1. settings.gradle.kts

~~~kotlin
rootProject.name = "storefront"

include("pricing-library")
include("storefront-app")
~~~

The two names in `include` correspond to two subprojects. By default, Gradle maps them to directories of the same name at the root. `projectDir` can be customized if the repository structure differs.

### 6.2. Root build.gradle.kts

~~~kotlin
allprojects {
    group = "com.acme"
    version = "1.0.0"
    repositories {
        mavenCentral()
    }
}

subprojects {
    tasks.withType<JavaCompile>().configureEach {
        options.release = 17
        options.encoding = "UTF-8"
    }
}
~~~

The root build file sets shared `group`/`version` and repositories. Java release 17 is an illustrative choice; use a target matching the project's support contract.

Java toolchains can be configured per module or via shared convention plugins. If needing to control the actual JDK compiler, explicitly declare the toolchain in the build script of modules with the Java plugin:

~~~kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

Java release and toolchain solve two different problems: toolchain selects the JDK; release restricts the target API/bytecode.

### 6.3. pricing-library/build.gradle.kts

~~~kotlin
plugins {
    id("java-library")
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
}

tasks.test {
    useJUnitPlatform()
}
~~~

The `java-library` plugin fits modules providing APIs to other modules. It adds `api` and `implementation` configurations to control dependencies exposed on the consumer's compile classpath.

In this example, the library uses only the Java platform, so it needs no external production dependencies. JUnit is only in `testImplementation` and does not enter the library's runtime API.

### 6.4. storefront-app/build.gradle.kts

~~~kotlin
plugins {
    application
}

dependencies {
    implementation(project(":pricing-library"))
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
}

application {
    mainClass = "com.acme.storefront.Main"
}

tasks.test {
    useJUnitPlatform()
}
~~~

The key point is that the application declares a project dependency on `pricing-library`. Gradle places the dependency onto the appropriate compile/runtime classpaths and sets up task dependencies so the library is built before the application needs its output.

Do not add a reverse dependency from `pricing-library` to `storefront-app`. Doing so inverts the architectural boundary and can create a cycle in the build graph.

### 6.5. Running Gradle Tasks

List projects:

~~~bash
./gradlew projects
~~~

Test only the library:

~~~bash
./gradlew :pricing-library:test
~~~

Test the application:

~~~bash
./gradlew :storefront-app:test
~~~

Build everything:

~~~bash
./gradlew clean build
~~~

Run the application:

~~~bash
./gradlew :storefront-app:run
~~~

View the application's runtime dependencies:

~~~bash
./gradlew :storefront-app:dependencies --configuration runtimeClasspath
~~~

Commands with a leading colon are full task paths in a multi-project build. Using task paths clarifies exactly which module is being tested.

## 7. Gradle: Understanding api vs. implementation

When using the `java-library` plugin, choose dependency configurations based on whether a dependency appears in the library's public API.

| Configuration | Meaning |
|---|---|
| api | Dependency required on consumer compile classpath because the library's public API uses types from that dependency |
| implementation | Dependency used only for library implementation, no need to expose to consumer compile classpath |
| compileOnly | Needed at compile time but excluded from runtime under standard configurations |
| runtimeOnly | Needed only at runtime |
| testImplementation | Used only for the module's test compile/runtime |

For example, if `PriceCalculator` accepts/returns a type from an external library and consumers must reference that type, the dependency may need to be in `api`. If the library uses that library internally and the public API uses only its own or Java types, `implementation` is usually more suitable.

### 7.1. Why Should Not Everything Be Declared as api?

Declaring too many dependencies as `api` bloats the consumer's compile classpath and turns implementation details into part of the contract. When the library swaps implementations, consumers can become coupled to dependencies they do not need to know about.

Only expose a dependency when the public API genuinely requires consumers to see those types.

### 7.2. Why Does the Application Use implementation for Project Dependencies?

The application is a consumer of the library. If the application does not provide a public API reused by other modules, project dependencies are typically declared as `implementation`.

If the application has a public API used by another module and those API types directly contain library types, then consider `api`. The decision is based on the consumer module's public contract, not merely whether the dependency is called in code.

## 8. Maven: Creating a Parent Aggregator and Two Modules

A Maven multi-module build uses a POM with `pom` packaging to list modules in the reactor.

### 8.1. Maven Directory Structure

~~~text
storefront/
├── pom.xml
├── pricing-library/
│   ├── pom.xml
│   └── src/
│       ├── main/java/com/acme/pricing/api/
│       └── test/java/com/acme/pricing/api/
└── storefront-app/
    ├── pom.xml
    └── src/
        ├── main/java/com/acme/storefront/
        └── test/java/com/acme/storefront/
~~~

### 8.2. Parent pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.acme</groupId>
    <artifactId>storefront-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>
    <modules>
        <module>pricing-library</module>
        <module>storefront-app</module>
    </modules>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.11.4</junit.version>
    </properties>
    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit</groupId>
                <artifactId>junit-bom</artifactId>
                <version>${junit.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>
    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.13.0</version>
                    <configuration>
                        <release>${maven.compiler.release}</release>
                        <encoding>${project.build.sourceEncoding}</encoding>
                    </configuration>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-surefire-plugin</artifactId>
                    <version>3.5.2</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
~~~

This POM acts as both an aggregator (listing modules) and a parent (providing inherited configuration). Both roles can reside in the same POM, though conceptually they differ: the aggregator determines which modules belong to the reactor; the parent provides metadata/configuration to child POMs.

Plugin and JUnit versions in the example are illustrative values that should be pinned and compatibility-checked in real projects.

### 8.3. pricing-library/pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.acme</groupId>
        <artifactId>storefront-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>pricing-library</artifactId>
    <packaging>jar</packaging>
    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The library declares only JUnit in `test` scope. There is no dependency on `storefront-app`.

### 8.4. storefront-app/pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.acme</groupId>
        <artifactId>storefront-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>storefront-app</artifactId>
    <packaging>jar</packaging>
    <dependencies>
        <dependency>
            <groupId>com.acme</groupId>
            <artifactId>pricing-library</artifactId>
            <version>${project.version}</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The dependency on `pricing-library` is declared using Maven coordinates. When both modules are in the same reactor and versions match, Maven builds the library before the application per the dependency graph.

### 8.5. Running the Maven Reactor

Build everything:

~~~bash
./mvnw clean verify
~~~

Build/test only the library:

~~~bash
./mvnw -pl pricing-library verify
~~~

Build the application along with required modules in the reactor:

~~~bash
./mvnw -pl storefront-app -am verify
~~~

View the application's dependency tree:

~~~bash
./mvnw -pl storefront-app dependency:tree
~~~

If selecting the application alone without `-am`, Maven may require the library to already be installed/published into a repository. `-am` instructs Maven to also build modules that the selected project depends on in the current reactor.

## 9. Maven Parent, Aggregator, and Dependency Are Three Different Relationships

A common design mistake is confusing a module inheriting from a parent with a module depending on another module.

| Relationship | Where Declared | Meaning |
|---|---|---|
| Aggregation | `modules` in POM with `pom` packaging | Brings modules into the same reactor build |
| Inheritance | `parent` in child POM | Inherits properties, dependency management, plugin config, and metadata |
| Dependency | `dependencies` in child POM | Uses another module/dependency's artifact |

In the example:

- the aggregator parent includes `pricing-library` and `storefront-app`;
- both modules inherit `storefront-parent`;
- `storefront-app` depends on `pricing-library`;
- `pricing-library` does not depend on `storefront-app`.

Two modules inheriting the same parent does not mean they depend on each other at runtime.

## 10. Verifying Dependency Direction

After configuring, do not rely solely on directory names. Inspect the build tool's dependency graph.

### 10.1. Checking in Gradle

~~~bash
./gradlew projects
./gradlew :storefront-app:dependencies --configuration runtimeClasspath
./gradlew :pricing-library:dependencies --configuration runtimeClasspath
~~~

In the graph, `pricing-library` must appear as a dependency of `storefront-app`. The library must not have a reverse project dependency back to `storefront-app`. If the application or frameworks belonging solely to the app appear inside the library, inspect dependency declarations and source imports.

### 10.2. Checking in Maven

~~~bash
./mvnw -pl storefront-app dependency:tree
./mvnw -pl pricing-library dependency:tree
./mvnw -pl storefront-app help:effective-pom
~~~

The dependency tree shows resolved dependencies per module. The effective POM helps check dependency/plugin configurations after inheritance; it does not replace the dependency tree.

### 10.3. Dependency Cycles

If the library depends on the app and the app depends on the library, the two modules have a dependency cycle. The build tool may report a scheduling/reactor build error or be unable to determine a valid build order.

Even if a cycle is dodged by placing shared classes into a third module, re-examine dependency direction. A reusable library should not need a specific application to function.

## 11. Verifying via Source Imports and Packages

The dependency graph is the first layer of verification. Source code must also reflect the boundary.

### 11.1. The Library Does Not Import the Application

Search for imports with application packages inside library sources. Examples:

~~~java
import com.acme.storefront.Main;
import com.acme.storefront.config.ApplicationSettings;
~~~

If such imports appear in the library, responsibilities may be placed in the wrong layer. The library should not know command names or HTTP routes, deployment configurations, controller/UI models, startup classes, or specific database adapters of the application.

### 11.2. The Application Uses Only the Public API

The application should import packages designed as the API:

~~~java
import com.acme.pricing.api.PriceCalculator;
import com.acme.pricing.api.PriceRequest;
import com.acme.pricing.api.PriceQuote;
~~~

Avoid importing internal packages or implementation classes just to bypass an incomplete API. If the application needs a legitimate capability that the library does not yet provide, design an explicit API instead of arbitrarily widening access.

### 11.3. Public Does Not Mean Supported Public API

In Java, public classes on the classpath are normally accessible to consumers. However, the team still needs to define which packages/classes constitute the supported contract.

You can place APIs in clearly named packages like `api`, keep implementations package-private where possible, omit exporting internal packages if using JPMS, document stable vs. internal APIs, and check public API changes across releases.

Package names are merely a convention; the compiler does not automatically forbid consumers from importing internal packages if classes are public and the module does not apply JPMS.

## 12. Verifying via Unit Tests and Integration Tests

Tests must also reflect module boundaries.

### 12.1. Unit Tests Belong to the Library

Library tests verify `PriceRequest` validation, subtotal calculation rules, discount calculation, rounding rules, edge cases, and `PriceQuote` invariants.

~~~java
package com.acme.pricing.api;

import org.junit.jupiter.api.Test;
import java.math.BigDecimal;
import static org.junit.jupiter.api.Assertions.assertEquals;

class PriceCalculatorTest {

    @Test
    void calculatesDiscountedTotal() {
        PriceCalculator calculator = new PriceCalculator();
        PriceRequest request = new PriceRequest(
                new BigDecimal("25.00"),
                4,
                new BigDecimal("0.10"));
        PriceQuote quote = calculator.calculate(request);
        assertEquals(new BigDecimal("100.00"), quote.subtotal());
        assertEquals(new BigDecimal("10.00"), quote.discount());
        assertEquals(new BigDecimal("90.00"), quote.total());
    }
}
~~~

This test resides in `pricing-library`. It does not need to launch an application, web server, or database.

### 12.2. Tests Belonging to the Application

Application tests verify orchestration, such as the application receiving inputs and calling the library properly. If the app has an HTTP adapter, controller/endpoint tests verify mapping and status codes. If the app connects to a database, integration tests verify adapters and persistence configuration.

Do not place all integration tests into the library just because the library holds business logic. The library should not need to boot application infrastructure to test its algorithms.

### 12.3. Contract Tests Between Two Modules

Application tests can confirm the application uses the public API as expected: creating/receiving public types, mapping inputs/outputs, handling exceptions/error contracts, and not depending on internal implementations. Do not duplicate all library unit tests inside the application.

### 12.4. Running Tests Independently

Gradle:

~~~bash
./gradlew :pricing-library:test
~~~

Maven:

~~~bash
./mvnw -pl pricing-library test
~~~

If library tests can only run after the application has been built, that is a sign of a hidden dependency or a test setup violating boundaries.

## 13. Automated Boundary Checking with ArchUnit

The build-tool-level dependency graph proves which module declares a dependency on which module. ArchUnit can add dependency checks at the bytecode/package level.

Example rule placed in application tests, where the classpath contains both application and library:

~~~java
package com.acme.storefront;

import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.lang.ArchRule;
import org.junit.jupiter.api.Test;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

class ModuleBoundaryTest {

    @Test
    void pricingMustNotDependOnStorefront() {
        JavaClasses classes = new ClassFileImporter()
                .importPackages("com.acme");
        ArchRule rule = noClasses()
                .that().resideInAPackage("com.acme.pricing..")
                .should().dependOnClassesThat()
                .resideInAPackage("com.acme.storefront..");
        rule.check(classes);
    }
}
~~~

This rule checks that classes in the `pricing` package have no bytecode dependencies on the `storefront` package. It helps catch class-level imports/dependencies.

### 13.1. Adding the ArchUnit Dependency for Tests

Gradle:

~~~kotlin
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:1.3.0")
}
~~~

Maven:

~~~xml
<dependency>
    <groupId>com.tngtech.archunit</groupId>
    <artifactId>archunit-junit5</artifactId>
    <version>1.3.0</version>
    <scope>test</scope>
</dependency>
~~~

Place the dependency in the module containing the architecture tests. Versions are illustrative; pin a version compatible with the project's JUnit and Java target.

### 13.2. Limitations of Package Rules

The rule above only sees classes that `ClassFileImporter` can import. If application classes are not on the test classpath, the rule cannot detect dependencies on those classes because they are not imported.

To verify properly, place architecture tests in a module that can see both modules, import the appropriate packages, ensure the test runtime classpath contains both library and application outputs, and also inspect the build tool's dependency graph as a separate control layer.

ArchUnit does not replace the Gradle/Maven dependency graph. The two tools check two different levels.

### 13.3. Checking Internal Packages

~~~java
@Test
void applicationUsesOnlyPublicPricingApi() {
    JavaClasses classes = new ClassFileImporter()
            .importPackages("com.acme");
    ArchRule rule = noClasses()
            .that().resideInAPackage("com.acme.storefront..")
            .should().dependOnClassesThat()
            .resideInAPackage("com.acme.pricing.internal..");
    rule.check(classes);
}
~~~

If a module has no `internal` package, the rule can be added when needed. Avoid writing rules so broad that every package refactor forces test edits even though the contract has not changed.

## 14. JPMS: Tightening Boundaries at the Java Platform Module System Level

Once build modules are cleanly separated, JPMS can be considered to control package exports/imports at the Java runtime level.

In `pricing-library`:

~~~java
module com.acme.pricing {
    exports com.acme.pricing.api;
}
~~~

In `storefront-app`:

~~~java
module com.acme.storefront {
    requires com.acme.pricing;
}
~~~

The library's module descriptor exports only the API package. Internal packages are not exported for access by other modules under standard module rules.

### 14.1. JPMS Does Not Auto-Generate from Gradle/Maven Subprojects

Including a project in Gradle or listing a module in a Maven POM does not automatically create `module-info.java`. A build module is a build-tool concept; a JPMS module is a Java runtime/compiler concept.

You can have a multi-project build where every artifact still runs on the classpath. Conversely, a JAR with `module-info.java` can still be built as a single module in Gradle/Maven.

### 14.2. When Should JPMS Be Used?

JPMS is useful when needing to restrict exported packages, declare explicit module dependencies, reduce unnecessary reflective access, develop libraries with clear public APIs/internal implementations, and run in environments supporting the module path.

It can complicate test/framework configuration if frameworks use reflection or need packages opened. Do not add JPMS just to have `module-info.java` without identifying the benefit.

## 15. Inspecting Artifacts of Each Module

One goal of separating modules is being able to identify separate artifacts.

### 15.1. Gradle Outputs

~~~text
pricing-library/build/libs/pricing-library-1.0.0.jar
storefront-app/build/libs/storefront-app-1.0.0.jar
~~~

The library JAR contains library classes/resources. The application JAR contains app classes/resources. The application runtime dependency graph includes the library.

List contents:

~~~bash
jar --list --file pricing-library/build/libs/pricing-library-1.0.0.jar
jar --list --file storefront-app/build/libs/storefront-app-1.0.0.jar
~~~

### 15.2. Maven Outputs

~~~text
pricing-library/target/pricing-library-1.0.0.jar
storefront-app/target/storefront-app-1.0.0.jar
~~~

The Maven JAR Plugin creates separate JARs for each module with `jar` packaging. A standard application JAR does not embed the library dependency JAR automatically. If needing to distribute a standalone runnable app, configure an executable/fat JAR or suitable distribution.

### 15.3. Do Not Confuse Dependencies with JAR Contents

The application declaring a dependency on the library does not mean `storefront-app.jar` always contains the library's classes. With thin JARs, the library is a separate JAR on the runtime classpath. Build tools or distribution plugins can bundle dependencies into another package.

Distinguish the compile/runtime dependency graph, the contents of each JAR, and the final distribution delivered to operators.

## 16. Separating Modules While Still Distributing a Complete Application

Keeping the library as a separate artifact does not force end users to manually manage every JAR. Options include:

- publishing the library JAR to a Maven repository for other applications to use;
- creating an application distribution with an app JAR and a `lib` directory;
- creating an executable/fat JAR using an appropriate plugin;
- creating a container image containing the runtime and application artifacts;
- keeping the library internal in the same reactor while still packaging runtime dependencies according to the deployment model.

What matters is keeping source/build boundaries clear, while the distribution format depends on consumer needs.

### 16.1. Versioning

In a monorepo, modules can share a common version as in the example. When a library is released independently, a separate version may be needed so consumers can upgrade without re-releasing the entire application.

If library and application versions are independent, the application declares the library version explicitly; library releases create immutable artifacts; the application tests against the chosen version; dependency updates are reviewed like source changes; deployment records capture actual versions/digests.

Never republish different contents under the same coordinates/version.

## 17. Avoiding Improper Module Separation

### 17.1. Library Depends on Application for Configuration

Bad example: the library imports `ApplicationSettings` or reads an app singleton. This creates a reverse dependency and prevents the library from being used independently.

How to handle:

- pass necessary configuration via constructor/method parameters;
- define an interface/port inside the library if behavior supplied by the consumer is needed;
- have the application create the adapter/implementation and inject it into the library;
- keep deployment configuration in the application.

### 17.2. Dumping Everything into common/shared

Creating a `common` module containing unrelated DTOs, utils, constants, configs, services, and helpers turns the module into a dumping ground. Other modules gradually depend on `common` and boundaries blur.

Only create a shared module when there is a stable group of APIs/capabilities used by multiple consumers. Every component must have a clear owner and purpose.

### 17.3. Library Contains Application Frameworks

If a library pulls in a web framework, persistence provider, or server runtime just because one class uses an annotation, consumers can become coupled to that framework.

Examine whether the annotation/framework type truly belongs to the public contract. Framework adapters can be placed in the application or a separate adapter module, keeping the core library pure Java.

### 17.4. Application Accesses Internal Implementation

If the application imports internal packages, implementation changes can break consumers. Add appropriate APIs or move the orchestration piece into the application.

### 17.5. Using Test Dependencies as Production Dependencies

JUnit, Mockito, Testcontainers, and fixtures should not appear in the production dependency graph of a library/application. Use `testImplementation` in Gradle or `test` scope in Maven.

### 17.6. Over-Splitting Too Many Modules

Every module adds a build boundary, configuration, artifact, and orchestration overhead. If two parts always change together, have no independent consumers, and have no separate contract, separating packages may suffice without needing separate modules.

Split modules when there are clear benefits such as independent build/test, ownership, reuse, dependency direction, or release boundaries.

## 18. Testing Boundaries with Intentional Changes

A good verification method is making small changes and observing which modules need rebuilding.

| Change | Expectation |
|---|---|
| Modify library test | Library tests re-run; application production code needs no changes |
| Modify library implementation while keeping API | Library rebuilds/retests; application may recompile per dependency/task graph, but app source needs no edits |
| Modify library public API | Application consumer may need source/compile updates |
| Modify application main method | Library needs no source or dependency changes |
| Modify app HTTP/database configuration | Library does not need to know about the change |
| Add dependency only for app adapter | Dependency appears only in the application graph |
| Add library test dependency | Test dependency resides only in the library's test configuration |

Build tool incremental behavior may run additional dependent tasks; what matters is that source/dependency direction is not inverted. Do not require that the application never recompiles when the library changes its API or output.

### 18.1. Verifying Independent Build

Gradle:

~~~bash
./gradlew :pricing-library:clean :pricing-library:test
~~~

Maven:

~~~bash
./mvnw -pl pricing-library clean verify
~~~

If a command selecting only the library still requires application artifacts, check whether sources/test dependencies or build configuration are pulling the application back in.

### 18.2. Verifying Application Needs Library

Gradle:

~~~bash
./gradlew :storefront-app:build
~~~

Maven:

~~~bash
./mvnw -pl storefront-app -am verify
~~~

The application must resolve the library via the declared dependency. If the dependency is missing, the compiler will not find the public API.

### 18.3. Verifying the Library Is Not Polluted by the App

You can temporarily exclude the application in an experimental build, then run library tests. If the library still builds/tests cleanly, this is strong evidence of independence at the build level.

No need to delete the module from the repository; simply invoke the appropriate task/module selection.

## 19. Practical Workflow from a Single-Module Project

If starting from an existing project, split sequentially to reduce risk.

1. **Inventory classes:** classify domain/API, business implementation, entry points, adapters, and configuration.
2. **Define the public API:** choose types that consumers truly need to use.
3. **Create the library build module:** add a Gradle subproject or Maven module.
4. **Move library code:** keep packages stable if possible to minimize import changes.
5. **Move unit tests:** place tests close to the module owning the logic.
6. **Build the library independently:** fix any dependencies or fixtures referencing the application.
7. **Create the application module:** move `main`, adapters, and configuration into this module.
8. **Declare one-way dependency:** application depends on library.
9. **Run application tests:** confirm the public API is sufficient.
10. **Inspect dependency graph:** confirm no cycles or reverse dependencies.
11. **Inspect artifacts:** confirm each module produces separate outputs.
12. **Run full build:** confirm the reactor/project graph is complete.
13. **Test changing each module:** observe affected tasks and sources.
14. **Document boundaries:** state responsibilities, public API, allowed dependencies, module tests, and independent build commands.

Do not move all files in one shot and just fix compile errors afterward. Classifying responsibilities first helps avoid carrying existing dependency cycles straight into the new structure.

## 20. Boundary Verification Checklist

| Question | Required Evidence |
|---|---|
| Does the library build independently? | Task/command selecting only the library succeeds |
| Does the library have its own unit tests? | Test sources reside in the library module |
| Does the app depend on the library? | Gradle dependencies or Maven dependency tree shows it |
| Does the library have any reverse dependency? | Build graph and source imports contain no app references |
| Is the public API clear? | Public packages/types are defined |
| Does the app access internal implementation? | Imports/architecture rules have no violations |
| Are test dependencies packaged into runtime? | Dependency configurations/scopes are accurate |
| Are module artifacts separate? | Separate JAR outputs for library and app |
| Does the app distribution have sufficient runtime dependencies? | Runtime classpath/distribution is verified |
| Are boundaries checked automatically? | Architecture tests or build policies |
| Do app changes force the library to know about the app? | Dependency direction remains unidirectional |
| Can another consumer use the library? | Able to declare the artifact and use the public API |

## 21. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Gradle does not recognize subproject | Missing `include` in settings or wrong `projectDir` | Check `settings.gradle.kts` and directory structure |
| Maven reports library not found | Selected app alone but library is not in repository | Use `-am` in reactor or install/publish library first |
| Library compiles but app cannot see types | Project/artifact dependency undeclared or API not public | Check dependencies and visibility |
| Build cycle between two modules | Bidirectional dependencies declared | Move abstractions to the right layer, remove reverse dependency |
| Library test needs application config | Test fixture or responsibility misplaced | Move needed logic/config into library API or test library independently |
| App imports internal package | Public API insufficient or implementation placed in wrong layer | Design API or move orchestration to app |
| JUnit appears in runtime JAR | Test dependency declared in wrong scope/configuration | Use `testImplementation` or `test` scope |
| Application JAR does not run via `java -jar` | Thin JAR, missing main manifest or external dependencies | Configure launcher/distribution and runtime classpath |
| Maven child does not inherit plugin config | Plugin is only in `pluginManagement` without child activation | Declare plugin in `build/plugins` or parent as intended |
| Library version mismatch | Module uses different version or wrong coordinates | Synchronize version/properties and inspect reactor |
| Architecture test fails to detect dependency | Classes of the other module are not on import/classpath | Place tests where both modules are visible and check build graph separately |

### 21.1. Maven Fails to Resolve Reactor Modules

When running:

~~~bash
./mvnw -pl storefront-app verify
~~~

Maven may look for the library artifact in local/remote repositories if the library module is not selected in the reactor. To build required modules in the same reactor, use:

~~~bash
./mvnw -pl storefront-app -am verify
~~~

The `-am` (also make) option additionally selects projects that the specified project depends on. It does not add unrelated modules.

### 21.2. Gradle Fails to Find Project Dependency

Check project names in settings, project paths, project dependency declarations, multi-project build structure, and task paths.

~~~kotlin
dependencies {
    implementation(project(":pricing-library"))
}
~~~

The project path must match the included name.

### 21.3. Library Contains a main Method

Java does not forbid a library from having a class with a `main` method, but if the goal is a pure API library, entry points usually belong in applications. If consumers need a demo or CLI for the library, consider creating a separate sample/demo module instead of turning the library into an application.

## 22. Scaling: When Is a Third Module Needed?

After separating library and application, a need for additional modules may arise:

~~~text
storefront/
├── pricing-library/
├── storefront-app/
├── pricing-persistence-adapter/
└── pricing-test-support/
~~~

Add modules only when there is a distinct responsibility or dependency boundary.

### 22.1. Adapter Module

If the library defines ports/interfaces while the application has multiple ways to implement persistence or external integrations, an adapter can be separated:

~~~text
storefront-app -> pricing-persistence-adapter -> pricing-library
~~~

Exact dependency direction depends on API/port design. A common pattern is core/library declaring interfaces; the adapter depending on core to implement the interfaces; and the application wiring both together.

~~~mermaid
flowchart TD
    APP["storefront-app"] --> CORE["pricing-library<br/>domain + port"]
    ADAPTER["pricing-persistence-adapter"] --> CORE
    APP --> ADAPTER
~~~

Core does not need to know the adapter exists. The application assembles implementations at startup.

### 22.2. Test Support Module

If multiple modules need fixtures or builders used exclusively in tests, a `test-support` module can be created. However, avoid introducing test utilities into the production dependency graph.

Gradle has the Java Test Fixtures plugin to share fixtures for test consumers. Maven can use `test-jar` or a separate `test-support` module depending on structure. Strictly control scopes so test support is not packaged into production artifacts.

### 22.3. Do Not Create a Module Just to Hold One Class

A class can live in a separate package without needing a separate module. A module should have clear enough responsibility, dependency, or build lifecycle boundaries to justify configuration and management overhead.

## 23. Integrated Practice Exercises

### Exercise 1 — Separate Library from Application

Create two modules `pricing-library` and `storefront-app`. Place `PriceRequest`, `PriceQuote`, and `PriceCalculator` in the library; place `Main` in the application. Confirm the app imports APIs from the library.

### Exercise 2 — Build Library Independently

Run tasks/commands selecting only the library. If the build needs the application, find any reverse-referencing dependencies or test fixtures. Fix until the library builds and tests independently.

### Exercise 3 — Verify Dependency Direction

Inspect the Gradle dependency report or Maven dependency tree of both modules. Record dependency direction. Confirm the application depends on the library and the library does not depend on the application.

### Exercise 4 — Separate Tests by Responsibility

Place pricing rule tests into the library. Place application flow tests into the app. Run each group independently and explain why the tests belong to that module.

### Exercise 5 — Restrict API

Create an implementation class in an `internal` package. Try accessing it from the app. Switch the app to use the public API and keep the implementation free from direct consumer dependencies.

### Exercise 6 — Add Architecture Rules

Use ArchUnit in app tests to forbid package `pricing` from depending on package `storefront` and forbid the application from depending on package `pricing.internal`. Run tests and try introducing a violating dependency to observe the rule fail.

### Exercise 7 — Inspect Artifacts

Build both modules. List JAR contents. Identify which classes belong to the library, which classes belong to the app, and how runtime receives the library dependency.

### Exercise 8 — Try Modifying Implementation

Change the discount calculation inside the library while preserving the public API. Run library tests and app tests. Identify which module needed source changes and which module only needed re-verification.

### Exercise 9 — Try Modifying Public API

Change the constructor or signature of `PriceCalculator`. Observe the compile error in the application. Update the consumer to match and note why the public API is the contract between modules.

### Exercise 10 — Try Creating a Dependency Cycle

Temporarily add a dependency from the library to the application. Observe the build graph or compiler/import failure. Remove the reverse dependency and move abstractions to the right place.

### Exercise 11 — Compare Gradle and Maven

Implement the same structure using both build tools. Compare module declarations, project dependencies, task selection, reactor builds, and artifact outputs.

### Exercise 12 — Document Boundaries

Write brief documentation for each module covering responsibilities, public API, allowed dependencies, module tests, and independent build commands. A new developer should understand dependency direction without guessing from directory names.

## 24. Self-Check Questions

1. Why separate library and application into two build modules?
2. How does a build module differ from a Java package and a JPMS module?
3. Which responsibilities should belong to the library and which should belong to the application?
4. Why should dependencies flow from the application to the library?
5. If a library needs to invoke behavior provided by the application, how can a reverse dependency be avoided?
6. What role does the Gradle settings file play in a multi-project build?
7. Why does a library use the `java-library` plugin instead of just the `java` plugin when providing APIs?
8. How does Gradle `api` differ from `implementation`?
9. What are Maven aggregator, parent, and dependency relationships?
10. How do Maven `-pl` and `-am` help build modules?
11. Why does a library need independent unit tests?
12. Which integration tests should reside in the application?
13. Which boundaries can ArchUnit check and what classpath does it need?
14. Why does a build module not automatically become a JPMS module?
15. Why does an application JAR not necessarily contain library classes?
16. When is an adapter or test-support module needed?
17. What signs indicate a module boundary is being violated?
18. How do you prove a library can be used by another application?

Separating library and application has value when the boundary is consistently expressed across the build graph, APIs, source imports, tests, and artifacts. The library holds reusable logic and a stable contract; the application orchestrates and connects to the runtime environment. When the library can be built independently, the application uses only the public API, and architecture checks confirm no reverse dependencies exist, the team has concrete evidence that module boundaries work properly.
