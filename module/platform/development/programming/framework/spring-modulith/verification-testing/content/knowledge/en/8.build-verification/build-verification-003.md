# Running `verify()` in Gradle or Maven

> **Chapter:** Build Verification  
> **Training Module:** `SPRING_MODULITH_VERIFICATION_TESTING` — building skills to verify Spring Modulith application boundaries, from dependency rules with `ApplicationModules` to module, event, database, integration testing, and CI quality gates.

## 1. Objectives and Real-World Scenario

After this lesson, you will be able to:

1. Integrate `ApplicationModules.verify()` into the build lifecycle via a JUnit Jupiter test.
2. Perform the minimal Maven and Gradle configuration so the architectural test is discovered and executed.
3. Distinguish `mvn verify` and `gradle check` from the `ApplicationModules.verify()` method.
4. Run the full suite, run the architectural test alone, and locate failure reports.
5. Troubleshoot cases where the build is green yet the architectural test did not run.
6. Integrate architectural verification into CI, coordinating with `@ApplicationModuleTest` and event, database, and integration tests.

**Scenario:** An order management application has two modules: `orders` and `inventory`. By design, `orders` may only use the public API of `inventory`; it must not import `inventory.internal.StockJpaRepository`. The Java compiler may still accept importing a `public` type, but the team wants every build to automatically catch module-boundary violations.

## 2. Understanding “verify” at Three Levels

The word `verify` appears at multiple layers, with different roles:

| Name | Belongs To | Meaning |
| --- | --- | --- |
| `ApplicationModules.verify()` | Spring Modulith | Verifies architectural invariants, such as module cycles and invalid dependencies |
| `mvn verify` | Maven lifecycle | Executes phases up to `verify`, including `test` and any plugins bound to those phases |
| `gradle check` | Gradle lifecycle (Java plugin) | Executes verification tasks wired to `check`, typically including `test` |

Gradle **does not provide a built-in `verify` command specific to Spring Modulith by default**. Maven `verify` also **does not invoke Spring Modulith on its own**. Both only catch architectural errors when you place a call to `ApplicationModules.verify()` inside a test actually executed by the build.

```mermaid
flowchart TD
    S["Code of orders, inventory"] --> C["Compile"]
    C --> B["Maven Surefire / Gradle Test task"]
    B --> J["JUnit Jupiter: ModuleArchitectureTest"]
    J --> V["ApplicationModules.verify()"]
    V -->|"No violations"| P["Test PASS → build continues"]
    V -->|"Violations found"| F["Test FAIL → build fails"]
```

An architectural test checks the application's dependency structure; it does not need to run an HTTP server, load a Spring ApplicationContext, create a database schema, or connect to a broker.

## 3. Preparing a Spring Modulith Example

Suppose a Spring Boot application has this package structure:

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

In the default module detection configuration, `orders` and `inventory` are application modules located directly under the root package `com.example.shop`. APIs are typically published in each module's root package; `internal` is an implementation area that other modules should not access directly. Projects can customize module detection and named interfaces, so confirm the actual scope when running.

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
    @DisplayName("No application module boundary violations")
    void verifiesArchitecture() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This is a **JUnit Jupiter test**; `@Test` must be imported from `org.junit.jupiter.api.Test`. If `verify()` detects a violation and throws an error, JUnit records the test as failed. You do not need to add `assertTrue(...)` just for JUnit to observe failures.

`@Tag("architecture")` allows selective group execution when needed. The tag does not cause the test to be skipped during full runs. Place the test under `src/test/java` and end its name with `Test` to match common test discovery conventions.

**Scope requirement:** `ShopApplication.class` must serve as the starting point covering the modules to verify. If the passed class lives in too narrow a package, the build can PASS without verifying modules outside that scope.

## 4. Running with Maven

### 4.1. Dependencies for the Architectural Test

In a Spring Boot application using Maven, typical test dependencies are configured as:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

This example assumes the Maven project already has compatible dependency management for Spring Boot and Spring Modulith. If not, declare the **Spring Modulith BOM/version compatible with your Spring Boot version** in your project's dependency management configuration. Avoid manually mixing arbitrary versions of JUnit Platform, Jupiter, Spring Boot, and Spring Modulith.

`spring-boot-starter-test` provides the standard JUnit Jupiter infrastructure; `spring-modulith-starter-test` provides Spring Modulith testing support. Having only the `@Test` annotation on the classpath is not enough: runtime requires the **JUnit Jupiter TestEngine**, and Maven must use a plugin capable of executing tests via JUnit Platform.

### 4.2. Maven Surefire Executes Tests in the `test` Phase

Maven Surefire is the default plugin typically used for unit tests in the Maven lifecycle. Projects using the Spring Boot parent usually already have plugin versions managed; if a project manages plugins manually, you must select a Surefire version that supports JUnit Platform and verify the engine is present on the test runtime classpath.

Commands in the directory containing `pom.xml`:

```bash
# Run tests discovered by Surefire
./mvnw test

# Run only the architectural test for fast feedback
./mvnw -Dtest=ModuleArchitectureTest test

# Run Maven lifecycle through the verify phase (including the test phase)
./mvnw -B verify
```

On Windows use `mvnw.cmd`; if there is no Maven Wrapper, use the installed `mvn` command. `-B` enables batch mode, suitable for CI.

When running `./mvnw -B verify`, Maven proceeds through the lifecycle phases up to `verify`. `ModuleArchitectureTest` is run by Surefire during the `test` phase; a FAIL result stops the build with a non-zero exit code. Maven's `verify` phase has no built-in knowledge of `orders` or `inventory` packages.

**Class naming convention:** Surefire by default looks for patterns such as `*Test`, `*Tests`, `Test*`, and `*TestCase`. If you accidentally rename it to `ModuleArchitectureIT`, that class might not be run by Surefire under default configuration; `*IT` names are typically reserved for Failsafe in projects configured for integration tests. Read the reports rather than relying solely on the build outcome.

### 4.3. How Surefire and Failsafe Differ

| Plugin | Typical Tests | Associated Phases | Place in Testing Strategy |
| --- | --- | --- | --- |
| Maven Surefire | `*Test` | `test` | Fast unit tests and architectural tests |
| Maven Failsafe, when configured in the project | `*IT`, `*ITCase` | `integration-test`, `verify` | Integration tests requiring resources, databases, or external systems |

`mvn verify` **does not automatically run integration tests** if the project has not configured Failsafe or another mechanism to execute them. Conversely, an architectural test following the `*Test` convention will be run by Surefire even with `mvn test`, provided standard configuration has not been altered.

### 4.4. Reading Maven Reports

After running, check the standard directory:

```text
target/surefire-reports/
├── TEST-com.example.shop.ModuleArchitectureTest.xml
└── com.example.shop.ModuleArchitectureTest.txt
```

Report names and locations depend on plugin configuration, but there must be evidence that **the architectural test was discovered and executed**. On failure, the JUnit/Surefire report shows the test, stack trace, and architectural error details.

If the build succeeds yet `ModuleArchitectureTest` is absent from the reports, re-check the class name, source set, JUnit engine, test filters, and skip flags.

## 5. Running with Gradle

### 5.1. Declaring Dependencies and the Test Engine

Example `build.gradle` using Groovy DSL for a Spring Boot application with compatible dependency version management:

```groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

If the configuration does not inherit Spring Boot's or Spring Modulith BOM's version management, add the appropriate BOM/versions. For Gradle Kotlin DSL projects, the syntax differs; the principle remains that the test runtime includes the Jupiter engine and the `Test` task calls `useJUnitPlatform()`.

The Java plugin's `test` task compiles tests, runs tests, and records results. The `check` lifecycle task normally depends on `test`, and `build` depends on assembly and verification tasks, unless the project has customized the task graph.

### 5.2. Key Gradle Commands

```bash
# Run all tests discovered by the test task
./gradlew test

# Run only the architectural test
./gradlew test --tests 'com.example.shop.ModuleArchitectureTest'

# Run verification tasks attached to check (typically includes test)
./gradlew check

# Standard build lifecycle (typically includes check)
./gradlew build
```

On Windows use `gradlew.bat`. `./gradlew check` only verifies Spring Modulith boundaries when the `test` task (or a test task wired into `check`) actually executes `ModuleArchitectureTest`.

Gradle may display `UP-TO-DATE` or `FROM-CACHE` for a task when cached outputs can be validly reused. This is not inherently an error; however, when diagnosing a “tests didn't run” issue, you can re-run with `./gradlew test --rerun-tasks` and inspect the report. You do not need to force re-runs on every build if your project's caching policy and task inputs work properly.

### 5.3. Gradle Reports

With the Java plugin, common locations are:

```text
build/test-results/test/
└── TEST-com.example.shop.ModuleArchitectureTest.xml

build/reports/tests/test/
└── index.html
```

Open the HTML or XML report to see which test classes ran, the test count, failure count, and exception details. Do not treat `BUILD SUCCESSFUL` as sufficient proof if the command uses filters or skips required tests.

## 6. Running Architectural Checks Separately While Preserving the Full Test Suite

On a developer machine, you sometimes want to run architectural tests first for quick feedback. In CI, however, all required tests must still be executed.

### 6.1. Filtering by Class

Maven:

```bash
./mvnw -Dtest=ModuleArchitectureTest test
```

Gradle:

```bash
./gradlew test --tests 'com.example.shop.ModuleArchitectureTest'
```

Class-filtering commands only run the selected test, useful for quickly fixing a violation. That command does not prove that the rest of the unit/integration tests pass.

### 6.2. Filtering by JUnit Tag

Because the test class in section 3 has `@Tag("architecture")`, Maven Surefire supports group filtering via:

```bash
./mvnw -Dgroups=architecture test
```

For Gradle, you can declare a dedicated task:

```groovy
tasks.register('architectureTest', Test) {
    description = 'Runs JUnit tests tagged architecture'
    group = 'verification'

    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform {
        includeTags 'architecture'
    }
}
```

Then run:

```bash
./gradlew architectureTest
```

The new task uses the same test classes from the `test` source set but selects only the `architecture` tag. It is an **additional** task; if you want `check` to require it, wire a task dependency or invoke it explicitly in CI. When all architectural tests are already part of the regular `test` task, it is **not strictly necessary** to add a separate task because `check` already executes them via `test`.

**Avoid mistakes:** do not add `includeTags 'architecture'` to the default configuration of the `test` task if doing so accidentally excludes all other unit tests. Whenever using filters, always check the executed test count; a successful run with **0 tests** does not prove architectural compliance.

## 7. Testing a Violation to Verify the Quality Gate

Suppose `inventory` has a repository that is Java-public yet located in an implementation package:

```java
package com.example.shop.inventory.internal;

public interface StockJpaRepository {
    boolean existsBySku(String sku);
}
```

In `orders`, intentionally reference that internal type:

```java
package com.example.shop.orders;

import com.example.shop.inventory.internal.StockJpaRepository;

class OrderService {
    private final StockJpaRepository stockRepository;

    OrderService(StockJpaRepository stockRepository) {
        this.stockRepository = stockRepository;
    }
}
```

Unrelated application components are intentionally omitted from this example; the goal is to create an `orders → inventory.internal` dependency edge. The code may compile if the target type meets Java access rules. However, `inventory`'s module API under Spring Modulith conventions does not expose `internal` by default, so the architectural test is expected to FAIL.

Run one of these commands:

```bash
./mvnw -Dtest=ModuleArchitectureTest test
# Or:
./gradlew test --tests 'com.example.shop.ModuleArchitectureTest'
```

Inspect the exception and dependency path reported by Spring Modulith. Error message formats depend on the version, so focus on the **source module, target module, and referenced type** rather than matching a fixed message string.

Fix the boundary by having `inventory` publish a business contract:

```java
package com.example.shop.inventory;

public interface StockQuery {
    boolean available(String sku, int quantity);
}
```

Place the `StockQuery` implementation in `inventory.internal`, while `orders` uses only `com.example.shop.inventory.StockQuery`. Then re-run the architectural test and all related tests.

The FAIL → fix → PASS check is more meaningful than an initial green run alone, because it confirms the violation detection path from source code through Spring Modulith and JUnit to Maven/Gradle.

## 8. Configuring Dependency Policy for Early Build Detection

Beyond controlling internal package access and checking module cycles, Spring Modulith supports declaring allowed module dependencies. In `com.example.shop.orders.package-info.java`:

```java
@ApplicationModule(allowedDependencies = "inventory")
package com.example.shop.orders;

import org.springframework.modulith.ApplicationModule;
```

Then, a dependency from `orders` to another module outside the list will cause `verify()` to report a violation. `allowedDependencies` expresses architectural policy; Maven and Gradle simply execute that check.

If you want to expose an interface inside a subpackage, Spring Modulith also lets you define `@NamedInterface` and reference it as `inventory::interface-name`. Only expose APIs intentionally. Do not move a repository class to the root package merely to turn the architectural test green if module responsibilities still require hiding persistence details.

## 9. Integrating Build Verification into CI

Minimum requirement: CI must execute the test task containing `ModuleArchitectureTest`, treat non-zero exit codes as job failures, and configure that job as a required check before merging.

### 9.1. GitHub Actions Example with Maven

```yaml
name: Verify application modules

on:
  pull_request:
  push:
    branches: [main]

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - name: Verify architecture and tests
        run: ./mvnw -B verify
```

This is an example for a project with Maven Wrapper; adapt the Java version, caching, and build options to your real setup. Maven executes Surefire tests in the `test` phase before reaching `verify`; if the architectural test FAILS, the job must FAIL.

### 9.2. Equivalent Command for Gradle

In a project with Gradle Wrapper where the `test` task uses JUnit Platform, the main step can be:

```yaml
- name: Verify architecture and tests
  run: ./gradlew --no-daemon check
```

With Gradle's Java plugin, the `check` task normally depends on `test`. If the project defines a separate test task not wired into `check`, you must invoke that task explicitly or configure the proper dependency; otherwise, CI could stay green while omitting the test.

### 9.3. How to Verify the Gate Is Effective

1. Run the exact CI command locally and check that `ModuleArchitectureTest` appears in the report.
2. Introduce an intentional dependency violation on a test branch.
3. Run the CI command and confirm **test FAILS, process exit code is non-zero**.
4. Fix the dependency and confirm the architectural test and all required tests PASS.
5. Enable required checks/branch protection so a failed job status prevents merging the pull request.

Do not merge the broken test branch. Do not allow configurations that ignore build step failures when the step serves as a quality gate.

## 10. When the Build Is Green Yet Architecture Is Still Broken

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| Maven reports `BUILD SUCCESS` without `ModuleArchitectureTest` results | Class name does not match Surefire, test is excluded, or engine is incompatible | Check `target/surefire-reports`, source set, Surefire, and Jupiter TestEngine |
| Gradle reports `BUILD SUCCESSFUL` with 0 tests | `test` task lacks `useJUnitPlatform()`, test filter excludes everything, or task is skipped | Check reports, task list, filters, and JUnit Platform configuration |
| `-DskipTests` or `-Dmaven.test.skip=true` is present | Maven skips running tests; depending on flag, may skip compiling tests too | Remove skip flags in the gate job and confirm the test appears in reports |
| `-x test` is present in the Gradle command | The `test` task is excluded from the execution graph | Run `check` without excluding tests and inspect reports |
| Test PASSES despite an intentional dependency on `internal` | `ApplicationModules.of(...)` does not scan the module properly, or policy is customized | Check root package, module detection, named interfaces, and actual dependencies |
| CI runs only the `architecture` group | Other behavioral tests are skipped | Add a job/task executing all required tests |
| Running `mvn verify` misses integration tests | Failsafe or equivalent integration test execution is not configured | Identify the plugin/task for integration tests and check its separate reports |
| In multi-module Maven/Gradle projects, only one project has reports | Build command does not cover the project containing the architectural test | Check selected reactor/subproject and test class location |

### 10.1. Special Note for Multi-Module Build Projects

Spring Modulith application modules and Maven/Gradle build modules are **two different concepts**. Spring Modulith usually treats packages inside an application as architectural modules; Maven/Gradle can split a project into multiple artifacts or subprojects. A test in project A does not automatically run when you only build project B.

Example commands to target a project for diagnosis:

```bash
# Maven: select the reactor module containing the test (replace app-module with actual name)
./mvnw -pl app-module -am test

# Gradle: select the subproject containing the test (replace app-module with actual name)
./gradlew :app-module:test
```

For multi-project builds, verify the test runtime classpath, scanned packages, and which module owns test execution. If you want a quality gate spanning the entire application, ensure the check sees the full architectural scope and that the CI job runs the project containing that test.

## 11. Combining Architectural Tests with Behavioral Testing

`ApplicationModules.verify()` checks static dependency relationships recognized by Spring Modulith; it cannot prove that a payment flow is accurate, a listener processes events successfully, or a transaction rolls back as expected.

| Testing Layer | Typical Tools | What It Protects |
| --- | --- | --- |
| Architecture | JUnit `@Test` + `ApplicationModules.verify()` | Cycles, module API access, dependency policies |
| Business logic | Unit tests | Input, output, error, and edge-case scenarios |
| Module context | `@ApplicationModuleTest` | Initializing Spring context for a module and collaborators within test scope |
| Events | Event publishing/handling tests, Modulith test support | Event payloads, listeners, execution timing, and failure branches |
| Database | Integration tests with an appropriate database | Repositories, transactions, migrations, data constraints |
| End-to-end integration | Integration/end-to-end tests | HTTP, security, serialization, external system integration |

A common CI strategy runs fast architectural tests within the unit test suite and proceeds with module/integration tests. You can split them into parallel jobs for faster feedback, provided **every required job must conclude with success** if those failure types should block merging.

```mermaid
flowchart LR
    C["Commit / PR"] --> A["Maven test or Gradle test: architecture + unit"]
    A --> M["Module tests / event tests"]
    M --> I["DB / integration tests"]
    I --> Q["Required checks PASS"]
```

## 12. Hands-On Exercise: Two Build Tools, One Architectural Rule

**Context:** A team shares the same `orders` and `inventory` code in a Spring Boot project; depending on the project, it uses Maven **or** Gradle. There is no need to implement both build systems simultaneously in one project.

**Part A — Setup**

1. Place `ShopApplication` in the appropriate root package and create two modules: `orders` and `inventory`.
2. Add test dependencies and configure JUnit Platform according to your build tool.
3. Create `ModuleArchitectureTest` as in section 3 and run the command targeting that single class.
4. Check the report to confirm at least one test executed.

**Part B — Introduce a Violation and Confirm Failure**

1. Have a class in `orders` directly use `inventory.internal.StockJpaRepository` in a Java-valid way.
2. Run `./mvnw test` **or** `./gradlew test`.
3. Record the failing test and the illegal dependency reported.
4. Fix the caller to use `StockQuery` in `inventory`'s API; re-run and confirm PASS.

**Part C — Verify Build Lifecycle**

1. Run `./mvnw -B verify` **or** `./gradlew check`.
2. Confirm the architectural test appears in the report and is not skipped or excluded.
3. Put the exact command into the pull request CI job.
4. Prove that a broken test branch makes the job FAIL and the fixed branch makes the job PASS.

### Acceptance Criteria

- [ ] `ModuleArchitectureTest` is discovered by JUnit Jupiter in the test source set.
- [ ] There is evidence from Maven/Gradle reports showing the test executed.
- [ ] An invalid dependency into an `internal` package fails the build even when the Java compiler allows it.
- [ ] Fixing via a valid module API makes the architectural test PASS.
- [ ] Full build commands do not accidentally skip required unit/integration tests.
- [ ] CI uses the project's proper build command and blocks merge when the test job fails.

## 13. Self-Check

1. Why is `mvn verify` not equivalent to `ApplicationModules.verify()`?
2. If you run `./gradlew check` without enabling `useJUnitPlatform()`, what problem can occur?
3. Why is the name `ModuleArchitectureTest` more appropriate than `ModuleArchitectureIT` for an architectural test run by Maven Surefire when Failsafe is not configured?
4. What is the difference between `./mvnw -Dtest=ModuleArchitectureTest test` and `./mvnw verify`?
5. What conditions can make a CI job green without actually verifying the architecture?
6. When a project has both Maven/Gradle subprojects and Spring Modulith application modules, why must you clearly identify the scope of each?
7. Why is an architectural test PASS not sufficient to conclude that event handlers, repositories, and the database behave correctly?

**Takeaway:** Spring Modulith provides `ApplicationModules.verify()` to check architectural rules. Maven and Gradle bring this check into the build process via a properly discovered and executed JUnit test. Only when FAIL results propagate to the build and become a required CI check are module boundaries continuously protected across changes.
