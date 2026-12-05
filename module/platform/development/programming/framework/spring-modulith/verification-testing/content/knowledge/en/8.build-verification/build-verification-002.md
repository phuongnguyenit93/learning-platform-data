# Integrating `ApplicationModules.verify()` into JUnit Platform

> **Chapter:** Build Verification  
> **Learning Module:** `SPRING_MODULITH_VERIFICATION_TESTING` — verifying Spring Modulith architectural boundaries with `ApplicationModules`, combining module, event, database, and integration testing, and turning results into a CI quality gate.

## 1. Outcomes to Achieve

After this lesson, you will be able to:

1. Distinguish **JUnit Platform**, **JUnit Jupiter**, and the build tool executing the tests.
2. Turn a call to `ApplicationModules.of(...).verify()` into a **JUnit Jupiter test** that is discovered and executed automatically.
3. Configure test dependencies, the test engine, file location, and Maven/Gradle settings properly.
4. Run the architectural test standalone or alongside the full test suite; inspect reports when architecture rules are violated.
5. Use `@Tag` and controlled test filtering to support development workflows and CI.
6. Position the architectural test appropriately relative to `@ApplicationModuleTest` and behavioral, event, database, and integration tests.

**Running Scenario:** A Spring Boot project has `orders` and `inventory` application modules. The development team wants every pull request to fail automatically if `orders` references `inventory` internals, even when Java still compiles successfully.

## 2. How Is `verify()` Executed by JUnit Platform?

Spring Modulith provides the `ApplicationModules` API to discover application modules from compiled application source code and verify their dependency rules. The `verify()` method can throw an error when a module cycle, invalid access to an internal package, or violation of a declared dependency policy occurs.

**JUnit Platform** is the infrastructure for discovering and executing tests based on **TestEngines**. **JUnit Jupiter** provides the `@Test`, `@Tag`, `@DisplayName` API and the Jupiter TestEngine. Maven Surefire and Gradle `test` are the tools that invoke that testing infrastructure during the build.

```mermaid
flowchart TD
    A["Maven Surefire / Gradle test / IDE"] --> B["JUnit Platform Launcher"]
    B --> C["JUnit Jupiter TestEngine"]
    C --> D["@Test: ModuleArchitectureTest"]
    D --> E["ApplicationModules.of(ShopApplication.class)"]
    E --> F["verify() checks module boundaries"]
    F -->|"No violations"| G["JUnit PASS → build continues"]
    F -->|"Reports architectural error"| H["JUnit FAIL → build fails"]
```

Key takeaway: JUnit does not need a special assertion to know that the architecture is broken. If `verify()` completes normally, the test PASSES; if `verify()` throws an error due to a violation, JUnit Jupiter marks the test as FAILED and the build tool receives a failure status.

| Component | Specific Role |
| --- | --- |
| `ApplicationModules.of(ShopApplication.class)` | Defines the module model starting from the application package |
| `ApplicationModules.verify()` | Executes the architectural verification check and throws an error on violation |
| `@Test` from `org.junit.jupiter.api.Test` | Marks the method as a JUnit Jupiter test |
| JUnit Jupiter TestEngine | Discovers, executes, and returns test results to JUnit Platform |
| Maven Surefire / Gradle `test` | Brings JUnit results into the build lifecycle, generating reports and exit codes |
| CI quality gate | Blocks integrating changes when the test job does not succeed |

Additional distinction: Spring Modulith's `verify()` and Maven's `verify` **phase** share the same name but serve different purposes. Running `mvn verify` can execute the architectural test because Maven runs through the `test` phase; it is not a direct invocation of the `ApplicationModules.verify()` API.

## 3. Preparing the Project Structure for JUnit

Suppose the main Spring Boot class is in `com.example.shop`, sharing the root package with the modules:

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── orders/
│   │   ├── OrderService.java
│   │   └── internal/OrderRepository.java
│   └── inventory/
│       ├── StockQuery.java
│       └── internal/StockJpaRepository.java
└── test/java/com/example/shop/
    └── ModuleArchitectureTest.java
```

By default, Spring Modulith recognizes direct subpackages of the application package, such as `orders` and `inventory`, as application modules. Types in a module's root package are typically the published API; types in the `internal` subpackage are not part of the module's public API by default. Module discovery mechanisms and interface definitions can be configured differently per project.

Place `ModuleArchitectureTest.java` under the **test source set** `src/test/java`, not in `src/main/java`. The `*Test` naming convention matches the standard test discovery patterns of Maven Surefire and Gradle. The test's package location does not determine the architectural scan scope; the `ShopApplication.class` argument is the critical starting point.

### 3.1. Maven: Which Dependencies Are Needed?

For a Spring Boot project using Spring Modulith–compatible dependency management, add the following test dependencies to `pom.xml`:

```xml
<dependencies>
    <!-- JUnit Jupiter and Spring Boot testing tools -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <!-- Spring Modulith test support and module verification API -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Typically `spring-boot-starter-test` provides JUnit Jupiter and the engine; `spring-modulith-starter-test` provides Spring Modulith testing infrastructure. When a project does not use an appropriate parent/BOM, corresponding dependency management or versions must be declared. You should let Spring Boot and Spring Modulith manage compatible testing library versions rather than manually mixing multiple JUnit Platform/Jupiter versions.

For Maven, the **Surefire** plugin runs unit tests in the `test` phase. Modern Spring Boot projects usually already have appropriate plugin configuration. Manually configured Maven projects must use a Surefire version that supports JUnit Platform and verify that the Jupiter TestEngine is on the test runtime classpath; do not simply add the JUnit API and assume tests will run automatically.

### 3.2. Gradle: Enabling JUnit Platform

Example with `build.gradle` using Groovy DSL and appropriate dependency management:

```groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

`useJUnitPlatform()` instructs the `Test` task to run through JUnit Platform. This is especially important when a Gradle project has custom configuration or was upgraded from an older test runner. If using Gradle Kotlin DSL, the syntax differs, though the meaning is the same.

## 4. Writing an Architectural Test with JUnit Jupiter

Create `src/test/java/com/example/shop/ModuleArchitectureTest.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

@Tag("architecture")
class ModuleArchitectureTest {

    @Test
    @DisplayName("Application modules comply with architectural rules")
    void verifiesModuleBoundaries() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        modules.verify();
    }
}
```

Explanation:

- `@Test` is the **JUnit Jupiter** annotation (`org.junit.jupiter.api.Test`), not JUnit 4's `org.junit.Test`.
- `@DisplayName` sets a human-readable name in test results.
- `@Tag("architecture")` labels the test so it can be selectively executed by group; the tag does not cause the test to be skipped on its own.
- `ApplicationModules.of(ShopApplication.class)` derives the module scope from the root package represented by `ShopApplication`.
- `verify()` checks architectural invariants; there is no need to call `assertTrue` or `assertDoesNotThrow` just for JUnit to observe pass/fail.

JUnit Jupiter allows test classes and test methods to have package-private visibility as in the example. You can use `public`, but it is not required.

**Do not annotate this architectural test with `@SpringBootTest` or `@ApplicationModuleTest` just to run `verify()`.** It is a check on module structure and does not need to start a Spring ApplicationContext, open database connections, or publish real events. This keeps the test suitable for fast checks in every build.

If the application's bootstrap class sits in the wrong package relative to the modules to check, you must adjust the starting point of `ApplicationModules.of(...)` or the module detection configuration; otherwise, a green result might merely reflect an incomplete scan scope.

## 5. Running Tests in IDE, Maven, and Gradle

### 5.1. Running in the IDE

In IntelliJ IDEA or an IDE supporting JUnit Jupiter, run the `ModuleArchitectureTest` class or the `verifiesModuleBoundaries` method directly. If the IDE reports no tests found, verify that `src/test/java` is marked as a test source root and that the JUnit Jupiter engine is on the classpath.

### 5.2. Maven

```bash
# Run tests in the test phase, including the architectural test
./mvnw test

# Run only the architectural test class
./mvnw -Dtest=ModuleArchitectureTest test

# Run lifecycle up to the verify phase (including regular tests)
./mvnw -B verify
```

On Windows use `mvnw.cmd`; if the project has no Maven Wrapper, use `mvn`. Depending on project configuration, Surefire reports are located in `target/surefire-reports/` (XML and text files).

**Note on test naming:** Maven Surefire by default recognizes common patterns like `*Test` and `*Tests`. If you name the class `ModuleArchitectureIT`, a project with default configuration may route that class to Failsafe's integration test group or skip running it with Surefire. Because the goal here is a fast gate, use `ModuleArchitectureTest` and verify that Maven actually runs it.

### 5.3. Gradle

```bash
# Run all unit tests on JUnit Platform
./gradlew test

# Run only one class
./gradlew test --tests 'com.example.shop.ModuleArchitectureTest'

# Run checks attached to Gradle check
./gradlew check
```

On Windows use `gradlew.bat`. Default reports are typically found in `build/test-results/test/` (XML) and `build/reports/tests/test/index.html` (HTML).

Do not conclude that the architectural check ran solely from seeing `BUILD SUCCESSFUL`. Inspect the count of executed tests and look for `ModuleArchitectureTest` in the report, especially right after adding a test engine or test filtering configuration.

## 6. Running the `architecture` Group via JUnit Platform Tags

In a large project, you may want to run architectural tests first for fast feedback, then proceed with the rest of the test suite. `@Tag("architecture")` is metadata provided by JUnit Jupiter and used by build tools for filtering tests.

**Maven Surefire** (with a version supporting JUnit Platform and tag filtering):

```bash
./mvnw -B -Dgroups=architecture test
```

The `groups` parameter is used by Surefire to select tests with the matching tag. This is a filtered run; **it is not equivalent to running the entire test suite**.

**Gradle:** You can create a dedicated task for the architectural test group in `build.gradle`:

```groovy
tasks.register('architectureTest', Test) {
    description = 'Runs only JUnit tests tagged architecture'
    group = 'verification'

    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform {
        includeTags 'architecture'
    }
}
```

Run:

```bash
./gradlew architectureTest
```

The `architectureTest` task uses the same compiled test classes from the `test` source set and filters by tag. This is an **additional** task alongside `test`; it does not automatically replace `test` or guarantee inclusion in `check`. If you want it to be mandatory, configure task dependencies or require it in CI.

| Need | Appropriate Execution Method |
| --- | --- |
| Quick check right after modifying module boundaries | Run `ModuleArchitectureTest` in IDE or filter by class in Maven/Gradle |
| Run a group of architectural tests across multiple packages | `@Tag("architecture")` and build tool filters |
| Check all tests before opening a pull request | `mvn test`, `mvn verify`, or `gradle check`, depending on the project |
| Block pull requests with architectural violations | CI runs the architectural test and fails the job when the test FAILS |

Avoid setting the `architecture` filter as the default configuration for **every** `test` run, as that could unintentionally exclude unit tests and integration tests. Likewise, avoid filters that leave zero tests executed while still treating a successful build as proof of architectural compliance.

## 7. Observing PASS and FAIL Results

### 7.1. PASS Status

When there are no violations:

1. JUnit Jupiter finds `ModuleArchitectureTest`.
2. `verifiesModuleBoundaries()` invokes `ApplicationModules.of(...).verify()`.
3. The test method finishes normally.
4. JUnit marks the test PASS; Maven/Gradle aggregates the result into reports.

### 7.2. Intentionally Introducing an Invalid Dependency

Suppose `orders` imports a `public` type located in `inventory.internal`:

```java
package com.example.shop.orders;

import com.example.shop.inventory.internal.StockJpaRepository;

// A class in orders depends on a persistence detail of inventory.
```

If that class exists and is accessible at the Java level, the code can still compile. However, this dependency crosses `inventory`'s default architectural API. When `verify()` analyzes the module model, it can report a violation; JUnit marks the test as FAILED.

An illustrative example of JUnit output format, **not the verbatim error message of a specific Spring Modulith version**:

```text
ModuleArchitectureTest > verifiesModuleBoundaries() FAILED
  Architecture violation:
  orders -> inventory.internal.StockJpaRepository

Tests run: 1, Failures: 1
BUILD FAILURE
```

Actual messages and exception types may vary by Spring Modulith version. Read the information about the dependency source, target module, and violated rule rather than relying on a fixed error string.

### 7.3. Fixing the Error and Re-running

Have `inventory` publish a business interface in its root package:

```java
package com.example.shop.inventory;

public interface StockQuery {
    boolean available(String sku, int quantity);
}
```

`inventory.internal` implements `StockQuery`, while `orders` references only `com.example.shop.inventory.StockQuery`. After removing the direct dependency on `StockJpaRepository`, re-run the architectural test and related behavioral tests.

Do not fix “to green” by changing repository visibility or exposing `internal` details in the public API without evaluating design boundaries. A green build is only meaningful when the dependency policy still accurately reflects each module's responsibilities.

## 8. Diagnosing When JUnit Platform Does Not Run as Expected

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| `No tests found` or zero tests executed | Test in wrong source set, file/class name does not match filter; test is excluded | Place file under `src/test/java`, check `*Test` naming and active filters |
| IDE recognizes `@Test` but Maven/Gradle does not run it | JUnit Jupiter TestEngine or JUnit Platform integration is misconfigured | Check `spring-boot-starter-test`, Surefire Platform support, Gradle `useJUnitPlatform()` |
| Code mistakenly uses `org.junit.Test` | Mixing JUnit 4 and JUnit Jupiter | Import `org.junit.jupiter.api.Test`, check appropriate engine |
| Test runs but does not catch expected violation | `ApplicationModules.of(...)` does not cover the module or dependency type is outside analysis scope | Check root package, module structure, detection configuration, and test an intentional violation |
| Filtering leaves zero test cases | Missing `architecture` tag or class filter mismatch | Verify `@Tag`, fully qualified class name, and executed test count in reports |
| Test FAILS after adding an import to `*.internal` | Dependency crosses the module's API boundary | Create/use a contract in the target module's API, remove references to implementation details |
| Local PASSES but CI still FAILS | Differences in Java, dependencies, packages, or tool versions; other tests failing | Compare commands, Java/toolchain, and test reports across both environments |
| CI is green even when tests might fail | `-DskipTests`, `-x test`, class exclusions, or skipped job | Ensure tests are actually executed and the job is a required check |

**Useful diagnostic technique:** intentionally introduce an invalid dependency in a test branch, run the exact CI command, verify that the test fails, and then revert/fix the code. This verifies both architectural detection capability and the failure propagation path from JUnit to CI.

## 9. Placing into the CI Pipeline as a Quality Gate

A `@Test` only prevents regressions when a FAIL result translates into a build FAIL status and that job is required before merging.

Example GitHub Actions workflow for a Maven Wrapper project (adjust Java version to match your project):

```yaml
name: Module architecture and tests

on:
  pull_request:
  push:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - name: Run JUnit tests and build verification
        run: ./mvnw -B verify
```

In this pipeline, if Maven Surefire executes `ModuleArchitectureTest`, an error from `ApplicationModules.verify()` will fail the build step. Configure branch protection/required checks accordingly so a PR cannot be merged when the job fails.

With Gradle, an equivalent step can run `./gradlew check` when the `test` task uses JUnit Platform. When defining a separate `architectureTest` task, you can run `./gradlew architectureTest check` if you want both test sets explicitly displayed and executed. Confirm that the job does not skip tests and does not use configuration that allows continuing despite command failure.

### 9.1. Verification Layering in a Pipeline

```mermaid
flowchart LR
    C["Compile"] --> A["Architectural test: verify()"]
    A --> U["Unit tests"]
    U --> M["Module tests: @ApplicationModuleTest"]
    M --> I["Event, DB, integration tests"]
    I --> Q["Quality gate / merge"]
```

This is a **logical organization** order to provide fast feedback; real pipelines may group or parallelize tests. Each layer answers a different question:

| Test Type | Question |
| --- | --- |
| JUnit `@Test` calling `verify()` | Do application modules violate static dependency rules? |
| Unit test | Do business functions or services behave correctly for target inputs? |
| `@ApplicationModuleTest` | Does a module function properly with its Spring context and related components? |
| Event testing | Are events published and processed properly across business scenarios? |
| Database/integration testing | Do transactions, repositories, connections, and collaborating systems work properly? |

`@ApplicationModuleTest` can also run with JUnit Jupiter, though it uses Spring's test infrastructure to initialize an appropriate context for the module. The architectural test with `verify()` does not need that. JUnit Platform is the **common execution layer**: it can accept both kinds of tests and send results back to the same build reporting system.

Note that `verify()` does not replace dynamic testing: reflection, HTTP, message brokers, transaction errors, or runtime event handling cannot be guaranteed solely through static dependency checks in code.

## 10. Hands-On Exercise with PASS/FAIL Criteria

**Goal:** Create a JUnit Platform gate for `orders` and `inventory`; prove the gate rejects an invalid dependency and then accepts the fixed code.

### Task A — Verify JUnit Platform

1. Identify the root package containing the Spring Boot application class.
2. Add test dependencies and configure Maven Surefire/Gradle `useJUnitPlatform()` if the project lacks them.
3. Create `ModuleArchitectureTest` with `@Test`, `@Tag("architecture")`, and `ApplicationModules.of(...).verify()`.
4. Run the test individually from the IDE and build tool. Check **executed test count = at least 1**, rather than just looking at the build succeeded line.

**Expected result:** the test is discovered, executed, and recorded in reports by JUnit Platform/Jupiter.

### Task B — Prove Violation Detection

1. Create a `public` type in `inventory.internal`, then have a class in `orders` use that type.
2. Re-run `ModuleArchitectureTest`.
3. Confirm the test FAILS due to boundary violation. Identify the source module, target module, and referenced type.
4. Remove the direct dependency, replace it with `StockQuery` in the `inventory` API, and re-run.

**Expected result:** FAILS before the fix, PASSES after the fix; no edits needed inside `ModuleArchitectureTest`.

### Task C — Grouped Execution and CI

1. Run the full test suite.
2. Run the class individually and run by the `architecture` tag. Compare executed test counts for each command.
3. Add the test execution step to the pull request pipeline.
4. On a test branch containing a violation, confirm CI reports FAIL; after fixing, confirm PASS. There is no need to merge the test branch.

**Expected result:** the build tool and CI accurately reflect JUnit's results, without being hidden by filters or skips.

### Acceptance Checklist

- [ ] `ModuleArchitectureTest` uses `org.junit.jupiter.api.Test` and properly invokes `ApplicationModules.verify()`.
- [ ] Maven/Gradle and IDE discover the same architectural test.
- [ ] The file resides in the proper test source set, and the root application class covers the modules to verify.
- [ ] There is evidence of FAIL when intentionally referencing a module's `internal` package.
- [ ] After fixing via a valid API, the architectural test PASSES and related behavioral tests do not regress.
- [ ] Confirmed that running by tag does not accidentally replace the full test suite.
- [ ] CI captures test failures and the job is used as a quality gate for pull requests.

## 11. Self-Assessment Questions

1. How do JUnit Platform and JUnit Jupiter TestEngine differ in responsibility?
2. Why does calling `ApplicationModules.verify()` inside a `@Test` method still produce a valid test even without an explicit assertion?
3. Why should `ModuleArchitectureTest` be placed in `src/test/java` and named `*Test`?
4. When Gradle does not run any Jupiter tests, which configuration do you check first?
5. Does a command running only the `architecture` tag prove that all unit tests and integration tests PASS? Why or why not?
6. What does `@ApplicationModuleTest` address that a `verify()` test does not?
7. How do you prove that CI genuinely blocks a pull request with module dependency violations, rather than just showing green?

**Takeaway:** Integrating `ApplicationModules.verify()` into JUnit Jupiter turns architectural rules into a check that can be automatically discovered, executed, and reported within JUnit Platform. When Maven/Gradle executes the right test engine and CI treats test failures as build failures, invalid dependencies are caught before entering the main branch; module, event, database, and integration tests continue safeguarding runtime behavior.
