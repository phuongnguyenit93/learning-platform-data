# Running `ApplicationModules.verify()` in Tests or Builds

## 1. Goal: Making Architecture Verification Part of the Development Workflow

Splitting a Spring Boot application into business packages is the first step toward creating **application modules**. However, that structure can still be broken by a new constructor injecting another module's repository, a reverse reference forming a dependency cycle, or a change exceeding `allowedDependencies`.

With Spring Modulith, `ApplicationModules.verify()` checks architectural rules on the module model. The most practical and maintainable way to use it is to **place the `verify()` call inside a JUnit test**, so the build tool runs it alongside other tests. When a violation occurs, `verify()` throws an exception; if the exception is allowed to propagate, JUnit marks the test as failed and Maven/Gradle fails the build.

```mermaid
flowchart LR
    DEV["Code change"] --> TEST["JUnit: modules.verify()"]
    TEST -->|"No violations"| PASS["Architecture test passes"]
    TEST -->|"Violations found"| FAIL["Architecture test fails"]
    PASS --> BUILD["Maven / Gradle continues build"]
    FAIL --> BLOCK["Build / CI fails"]
```

This lesson belongs to the **ApplicationModules.verify** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`. The ultimate goal is to place module boundary verification alongside `@ApplicationModuleTest`, event testing, database testing, integration testing, and **CI quality gates**, thereby catching both invalid dependencies and regressions early.

After this lesson, you will:

- Write and run a JUnit test using `ApplicationModules.of(...).verify()`.
- Configure the required dependencies and test runner in Maven/Gradle.
- Understand the difference between the **build command `mvn verify`** and the **Java method `modules.verify()`**.
- Run the architecture test on its own or as part of the full test suite.
- Add the test to CI, verify it is actually discovered/executed, and read failure signals.
- Combine module, event, database, and integration tests after fixing architectural issues.

## 2. Preparing the Application and Module Boundaries

Suppose the Spring Boot project has this structure:

```text
shop/
├── pom.xml                         # or build.gradle(.kts)
└── src/
    ├── main/java/com/acme/shop/
    │   ├── ShopApplication.java
    │   ├── catalog/
    │   │   ├── ProductCatalog.java
    │   │   └── internal/
    │   │       └── ProductJpaRepository.java
    │   ├── ordering/
    │   │   ├── OrderService.java
    │   │   └── package-info.java
    │   └── payment/
    │       └── PaymentFacade.java
    └── test/java/com/acme/shop/
        └── ModuleArchitectureTests.java
```

The application class resides in the root package:

```java
// src/main/java/com/acme/shop/ShopApplication.java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

With default detection, direct subpackages of `com.acme.shop` correspond to the `catalog`, `ordering`, and `payment` application modules. Types placed directly in each module's root package belong to the default API; types in subpackages such as `catalog.internal.ProductJpaRepository` are treated as internal if not published via a named interface.

**Prerequisites:** the project must compile Java code, include a Spring Modulith version compatible with its Spring Boot version, and have JUnit Jupiter to run tests. Module detection can be customized, though in this lesson we use the default structure and a clearly defined root application class.

## 3. Writing a JUnit Test Calling `verify()`

Place the test at `src/test/java/com/acme/shop/ModuleArchitectureTests.java`:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesApplicationModuleBoundaries() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        modules.verify();
    }
}
```

What each part means:

1. `@Test` lets JUnit Jupiter discover and execute the test method.
2. `ApplicationModules.of(ShopApplication.class)` builds the application module model based on the application.
3. `modules.verify()` checks architectural rules against the newly built model.
4. **No violations detected:** the call completes normally, and the test can pass.
5. **Violations detected:** the method throws an exception. If not swallowed, JUnit marks the test as **failed**.

For this kind of test, **`@SpringBootTest`, `@ApplicationModuleTest`, or starting a database are typically not needed**. We analyze boundaries and compiled Java type relationships rather than running the full application. That keeps the architecture test fast and easy to include in every build.

**Do not write** `assertTrue(modules.verify())` or `if (modules.verify())`. Verification is used by **calling it and letting exceptions signal failure**, not by reading a boolean return value.

### Why Name the Class `*Tests`?

Maven Surefire commonly discovers test classes named according to patterns like `*Test` and `*Tests`; Gradle performs test discovery via JUnit Platform when configured. The name `ModuleArchitectureTests` makes the purpose clear to readers and matches common test discovery conventions.

However, **having the right filename is not enough**: the test runner, dependencies, source sets, and build configuration must actually allow JUnit Jupiter to run. If the build reports success without executing the architecture test, CI will not catch boundary-violating changes.

## 4. Adding Dependencies in Maven

For Spring Boot projects using Maven, JUnit Jupiter typically comes via `spring-boot-starter-test`. Spring Modulith provides a test starter for Modulith tests. Example relevant dependencies in `pom.xml`:

```xml
<dependencies>
    <!-- Spring Boot / JUnit Jupiter test starter -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <!-- Spring Modulith testing utilities -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

The snippet assumes the project **already has proper version management** configured for dependencies. In a real project, use the Spring Modulith BOM or a dependency management setup compatible with Spring Boot; do not arbitrarily mix Boot and Modulith versions. Depending on existing configuration, application dependencies must also be declared in appropriate scopes.

With Maven, run all tests in the `test` phase:

```bash
# macOS / Linux, in the directory containing mvnw
./mvnw test

# Run only the architecture verification test
./mvnw -Dtest=ModuleArchitectureTests test
```

On Windows using Command Prompt or PowerShell, use the corresponding Maven Wrapper:

```powershell
.\mvnw.cmd test
.\mvnw.cmd -Dtest=ModuleArchitectureTests test
```

Running the test in isolation is useful while fixing a boundary violation. Before merging changes, you still need to run the **full test suite** to catch bugs where refactoring affects functionality.

### Is `mvn verify` the Same as `ApplicationModules.verify()`?

**No.** These are two independent concepts despite sharing the word "verify":

| Component | Meaning | What it does |
| --- | --- | --- |
| `ApplicationModules.verify()` | Spring Modulith Java method | Analyzes and verifies module architecture rules |
| `./mvnw verify` | `verify` phase in the Maven lifecycle | Runs preceding build phases, including `test` in the default lifecycle, plus configured plugins |

If `ModuleArchitectureTests` is discovered and run by Maven, `./mvnw verify` will **indirectly execute** `modules.verify()` through the JUnit test. If **no test calls the method** or the test is skipped/undiscovered, running `mvn verify` by itself **does not mean Spring Modulith has verified the architecture**.

Example:

```bash
# Execute Maven phases, including running tests under standard configuration
./mvnw verify
```

In projects with custom build conventions, check plugins and test reports to confirm exactly what ran.

## 5. Adding Dependencies and Test Runner in Gradle

With Gradle Kotlin DSL (`build.gradle.kts`), the relevant parts can be declared as follows:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.modulith:spring-modulith-starter-test")
}

tasks.test {
    useJUnitPlatform()
}
```

The snippet assumes the project has already applied the required Java/Spring Boot plugins and **manages compatible Spring Modulith dependency versions**, such as via a BOM. `useJUnitPlatform()` tells Gradle to execute JUnit Jupiter tests.

For projects using Groovy DSL (`build.gradle`), the corresponding test configuration is:

```groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}

test {
    useJUnitPlatform()
}
```

Execution commands:

```bash
# All tests in the Gradle project
./gradlew test

# Run only the architecture test
./gradlew test --tests "com.acme.shop.ModuleArchitectureTests"

# Run Java plugin verification tasks (including test under standard configuration)
./gradlew check
```

On Windows you can use `.\gradlew.bat test` or `.\gradlew.bat check`. Task names and dependencies can be customized by projects; in multi-module Gradle builds, target the `test` task of the subproject containing `ModuleArchitectureTests`.

**A common pitfall:** Gradle reports `BUILD SUCCESSFUL` while the `test` task is disabled or finds no matching tests. In that case, a green build does not prove `ApplicationModules.verify()` ran.

## 6. Intentionally Introducing a Violation to Prove the Test Works

When setting up a quality gate for the first time, you can verify detection capability with a **temporary experimental change in a working branch**, then revert the experimental change.

For example, `catalog` has a repository in a subpackage:

```java
// com/acme/shop/catalog/internal/ProductJpaRepository.java
package com.acme.shop.catalog.internal;

import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductJpaRepository
        extends JpaRepository<ProductEntity, Long> {
}
```

Suppose `ProductEntity` is in the same `catalog.internal` package, and `ordering` is temporarily edited to:

```java
// com/acme/shop/ordering/OrderService.java
package com.acme.shop.ordering;

import com.acme.shop.catalog.internal.ProductJpaRepository;

public class OrderService {

    private final ProductJpaRepository products;

    public OrderService(ProductJpaRepository products) {
        this.products = products;
    }
}
```

Spring Modulith will detect that `ordering` directly depends on a type in an **unpublished** subpackage of `catalog`. If the architecture test runs properly, `modules.verify()` must fail due to a module boundary violation.

Another test is creating a dependency cycle `ordering → payment → ordering` using valid Java type references. Even if all target types are `public` and in published APIs, a cycle at the application module level is still a violation detectable by `verify()`.

After confirming the test **genuinely failed**, revert the experimental change and re-run to obtain a passing result. Never leave an intentional violation in the main branch.

### Signals to Observe

| Situation | Expected outcome | Action needed |
| --- | --- | --- |
| No architectural violations | `ModuleArchitectureTests` passed | Proceed to run behavioral tests |
| Reference into internal package | `ModuleArchitectureTests` failed | Replace with public API / named interface |
| Inter-module cycle present | `ModuleArchitectureTests` failed | Fix dependency direction or module responsibilities |
| Exceeds `allowedDependencies` | `ModuleArchitectureTests` failed | Review communication direction and contracts |
| Intentional violation added yet build stays green | Verification goal not met | Inspect test discovery, plugins, module configuration, and skipped tests |

Exact error messages and how multiple violations are grouped can vary between Spring Modulith versions, so do not hardcode an error string to decide pass/fail.

## 7. Never Let `verify()` Exceptions Be Swallowed

A **correct test** simply calls `verify()`:

```java
@Test
void architectureIsValid() {
    ApplicationModules.of(ShopApplication.class).verify();
}
```

A **dangerous test** catches and ignores the exception:

```java
@Test
void incorrectlyHidesArchitectureFailure() {
    try {
        ApplicationModules.of(ShopApplication.class).verify();
    } catch (RuntimeException error) {
        System.err.println(error.getMessage());
        // Wrong: only logs, neither rethrows nor fails the test.
    }
}
```

In the wrong example, an exception matched by the `catch` block gets swallowed, making JUnit see the test method finish normally. The build job could report green even though verification detected a violation.

Do not wrap the real application's test with `assertThrows`: that assertion is only suitable for **intentionally invalid** fixtures, because it expects an exception. When used in the real application's quality gate, `assertThrows` inverts the expected result and turns broken architecture into a passing test.

## 8. Ensuring JUnit Actually Executed `verify()`

Code that looks right at a glance or seeing `BUILD SUCCESS` is not enough. Check **execution evidence**:

1. **Test class and method names:** class resides in the test source set, method has JUnit Jupiter's `@Test`.
2. **Test runner:** Maven Surefire or Gradle's test task is configured to discover JUnit Jupiter.
3. **Test results:** reports record `ModuleArchitectureTests` and the counts of executed, failed, or skipped tests.
4. **Build flags:** no `skipTests`, `-x test`, disabled test tasks, or filters excluding the test.
5. **Root application class:** `ShopApplication.class` must define the exact module scope to verify.

Where reports are commonly found after execution:

| Tool | Common report location | Purpose |
| --- | --- | --- |
| Maven Surefire | `target/surefire-reports/` | Check that the JUnit test ran and failed at the `verify()` call |
| Gradle test task | `build/test-results/test/` | Test result XML files |
| Gradle HTML report | `build/reports/tests/test/index.html` | Visually inspect passed/failed/skipped tests |
| CI | Job logs and test report artifacts | Allow reviewers to check pull request quality |

These locations are **common default conventions** and can change in customized builds. In particular, in multi-project Gradle builds, reports typically reside in the `build/` directory of the subproject running the test.

### Common Causes of "Green Build Yet `verify` Never Ran"

- `ModuleArchitectureTests` was not added or executed properly.
- Missing JUnit Platform configuration prevents Jupiter tests from being discovered.
- Build command ran with `-DskipTests` or `-x test`.
- A profile or test filter ran only a different test set.
- The module containing the test was not part of the build executed by CI.
- The `verify()` call was caught by `try/catch` and the exception was not rethrown.

When in doubt, **run `ModuleArchitectureTests` on its own** and check the test report before concluding the workflow protects architecture.

## 9. Adding the Test to CI: Pull Request Quality Gate

An example GitHub Actions workflow using Maven Wrapper (`.github/workflows/architecture.yml`):

```yaml
name: Architecture and tests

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
          cache: maven

      - name: Run Maven verification lifecycle
        run: ./mvnw -B verify
```

This is an illustrative example: choose the Java version, action versions, and build commands appropriate for your real project. `./mvnw -B verify` runs tests in the Maven lifecycle if not skipped and if the test runner is properly configured. Because `ModuleArchitectureTests` calls `ApplicationModules.verify()`, architectural violations fail the test and the job.

If the project uses Gradle, the equivalent build step is typically:

```yaml
- name: Run Gradle tests and checks
  run: ./gradlew check
```

This step is only suitable when the Gradle project configures the `check` task to depend on the necessary test and verification tasks.

**A quality gate only genuinely blocks merges** when the corresponding job is configured as a **required status check** in branch protection rules. A workflow that exists but does not trigger on pull requests, or a job not required to pass, does not guarantee regression prevention.

### Should Architecture Tests Run Separately or With the Full Test Suite?

Both approaches are reasonable:

- **Same test suite:** let `ModuleArchitectureTests` run inside `mvn test`/`mvn verify` or `gradlew test`/`gradlew check`. This is simple and usually sufficient.
- **Separate fast-feedback job:** run `ModuleArchitectureTests` first, then run full `@ApplicationModuleTest`, event tests, database tests, and integration tests. If split across jobs, both the architecture job and required quality jobs must be checked by CI on merge.

Never run only an architecture test and treat the application as ready for release; `verify()` verifies **module structure**, not business correctness.

```mermaid
flowchart TD
    PR["Pull request"] --> ARCH["JUnit architecture test: verify()"]
    ARCH -->|"Violation"| RED["Required check failed"]
    ARCH -->|"Pass"| BEHAVIOR["Module / event / DB / integration tests"]
    BEHAVIOR -->|"Failed"| RED
    BEHAVIOR -->|"Pass"| GREEN["Required checks pass"]
    GREEN --> MERGE["Eligible to merge"]
```

## 10. When the Architecture Test Fails, How Should You Fix It?

When `ModuleArchitectureTests` turns red, extract the **violating relationship** from the message and trace it to source code. A practical workflow:

1. **Read the error category**: module cycle, internal API access, or dependency outside `allowedDependencies`.
2. **Identify source/target modules and Java types** shown in the report.
3. **Locate the actual reference** in fields, constructors, method signatures, inheritance, or call sites; avoid fixing only an unused import.
4. **Fix the boundary according to business logic**: use a public API, an intentional named interface, extract a contract, or change communication direction to break a cycle.
5. **Re-run the architecture test** to confirm no violations remain.
6. **Run related behavioral tests** to ensure structural changes still work properly.

For example, if `ordering.OrderService` injects `catalog.internal.ProductJpaRepository`, have `catalog` publish `catalog.ProductCatalog` as a business contract, keep the repository implementation inside `catalog`, and have `ordering` use only that public interface. Then the `ordering → catalog` edge can still exist and remain **valid**.

Do not merely loosen `allowedDependencies` or move every internal class into the root package to make the test pass. The fix must address why the two modules became tightly coupled.

## 11. `verify()` Does Not Replace Behavioral and Integration Testing

To avoid confusing "architecture pass = application pass", separate clearly:

| Verification layer | Question to answer | Examples |
| --- | --- | --- |
| Module architecture | Do modules have cycles, internal API accesses, or disallowed dependencies? | `ApplicationModules.of(...).verify()` |
| Module behavior | Are Spring beans and business logic within a single module working properly? | `@ApplicationModuleTest`, unit tests |
| Events | Are events published and handled according to expected scenarios? | Spring Modulith event/scenario testing |
| Database | Are repositories, transactions, mappings, and rollbacks working properly? | Database integration tests |
| Integration | Do HTTP, message brokers, and external services meet contracts? | Integration/contract tests and Testcontainers when appropriate |
| Preventing regressions | Do tests run automatically and are they required to pass on merge? | CI required status checks |

An application **passing `verify()` can still suffer business bugs**: events not published, listeners mishandling events, repositories returning wrong results, or Spring wiring missing a bean. Conversely, integration tests can pass even while source code depends on another module's internal package.

Static verification also does not guarantee catching all dynamic dependencies from HTTP URLs, reflection, message brokers, or shared database tables. Design reviews and integration tests are needed to complement it.

## 12. Self-Check Exercises

**Scenario:** a Maven project has the following test at `src/test/java/com/acme/shop/ModuleArchitectureTests.java`:

```java
@Test
void architectureShouldBeValid() {
    ApplicationModules.of(ShopApplication.class).verify();
}
```

`ordering` declares `@ApplicationModule(allowedDependencies = "catalog")`. A developer adds a constructor parameter of type `payment.PaymentFacade` to `ordering.OrderService`.

**Question 1.** If `payment.PaymentFacade` is a `public` Java type in the `payment` root package, will `verify()` detect a violation?

**Answer:** It can detect and report an `allowedDependencies` violation: source module `ordering` only allows `catalog`, while `payment` is outside that scope. The target type being a public API does not automatically grant dependency permission.

**Question 2.** Does `./mvnw verify` automatically guarantee the architecture was checked just because of the word "verify"?

**Answer:** No. Maven `verify` is a build phase. `ApplicationModules.verify()` only runs when a configured test/tool invokes it and that test is actually executed by Maven.

**Question 3.** How can you run just the architecture test with Maven?

**Answer:** Run `./mvnw -Dtest=ModuleArchitectureTests test`, or `.\mvnw.cmd -Dtest=ModuleArchitectureTests test` on Windows using the Maven Wrapper.

**Question 4.** If CI reports green despite adding an intentional violation, what should you check?

**Answer:** Check whether the test is discovered and executed by JUnit, whether it is skipped or filtered out, whether exceptions are swallowed, whether the module model covers the right scope, and whether the job is actually a required check.

**Question 5.** After changing `OrderService` from depending on `payment` to an appropriate API contract, `verify()` passes. Can `@ApplicationModuleTest` and event/database tests be skipped?

**Answer:** No. `verify()` only checks architecture. Behavioral, Spring bean wiring, event, persistence, and integration tests matching the business change are still needed.

**Question 6.** If `ModuleArchitectureTests` does not run because the test task is disabled yet `./gradlew check` reports success, is architectural quality protected?

**Answer:** No. You must confirm the test actually ran via JUnit reports, fix the test task/source set configuration, and set up a required CI check.

**Takeaway:** Put `ApplicationModules.verify()` into an **automatically discoverable and runnable JUnit test**, then let Maven/Gradle execute it during `test`/`verify`/`check` according to your build configuration. On violations, **the exception from `verify()` must fail the test**; CI must require that job to pass before allowing merges. Combine architecture verification with `@ApplicationModuleTest`, event testing, database testing, and integration testing to both preserve Spring Modulith boundaries and prevent business regressions.
