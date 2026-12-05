# Handling Demo Modules, Fixtures, and Test Packages

> **Chapter:** Build Verification  
> **Scope:** `SPRING_MODULITH_VERIFICATION_TESTING` — verifying architectural boundaries of a Spring Modulith application using `ApplicationModules` and inter-module dependency rules; combining `@ApplicationModuleTest`, event, database, and integration testing, and CI quality gates.

## 1. Problem: A Demo Package Can Distort the Module Model

Suppose a Spring Boot project has two business application modules, `orders` and `inventory`. To demonstrate functionality, the team adds `com.example.shop.demo` inside `src/main/java`, places a few sample runner classes there, and imports `inventory.internal.StockJpaRepository` directly. When running `ApplicationModules.verify()`, the architectural verification test reports a violation — even though the author considered those classes merely “demo”.

Conversely, another team puts all experimental code into `src/test/java` yet accidentally places fixtures in a package closely resembling a production module; unit tests, `@ApplicationModuleTest`, or structural checks behave differently than expected. Saying “it is just test code” does not resolve package, classpath, and module scoping concerns.

After this lesson, you will be able to:

1. Distinguish **application module**, **Java package**, **build module**, and **source set** — four concepts frequently conflated when organizing demos/fixtures.
2. Explain why a `demo` or `testsupport` package in `src/main/java` can be treated as a real module under Spring Modulith's default conventions.
3. Decide where to place demo code, object fixtures, `@TestConfiguration`, SQL data, and shared test helpers without leaking dependencies into the production application.
4. Organize `@ApplicationModuleTest`, event tests, and database/integration tests by the module they verify.
5. Check whether `ApplicationModules.of(...).verify()` covers the right business modules, without missing production code or mistakenly validating demo code.
6. Turn these decisions into repeatable checks in Maven/Gradle and CI.

**Core principle:** Never decide whether a class belongs to production architecture solely from words like “demo”, “fixture”, “mock”, or “test” in the package name. Evaluate **source set location, classpath, package, and module rules** together.

## 2. Four Organizational Layers That Are Not Synonymous

| Concept | Example | Meaning for Verification |
| --- | --- | --- |
| **Java package** | `com.example.shop.inventory.internal` | Namespace holding Java types; Java visibility and dependencies use packages/classes |
| **Spring Modulith application module** | `inventory` | Architectural boundary discovered by `ApplicationModules` per configured packages/rules |
| **Build module/subproject** | Maven `shop-app`, Gradle `:shop-app` | Build and dependency unit; does not automatically match an application module |
| **Build source set** | `src/main/java`, `src/test/java`, `src/testFixtures/java` | Determines which set compiles the class, which artifact includes it, and which classpath carries it |

With Spring Modulith's standard module detection convention, **direct** subpackages beneath the application root package can become application modules:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/                 # business application module
├── inventory/              # business application module
├── demo/                   # may be detected as a third module
└── testsupport/            # may also be detected as another module
```

If the project expects only `orders` and `inventory`, the `demo` and `testsupport` packages in the **main source set** are a warning sign to review, not something you can safely ignore based on their names.

```mermaid
flowchart TD
    A["A new Java class"] --> B{"Which source set does the class belong to?"}
    B -->|"main"| C["Present in production code/build artifact"]
    B -->|"test / testFixtures"| D["Serves only build/test per classpath config"]
    C --> E{"Is the package within ApplicationModules scope?"}
    E -->|"Yes"| F["Must obey module boundaries and policy"]
    E -->|"No"| G["Review scan starting point; do not assume it was verified"]
    D --> H["Check fixture scope and how runner imports classes"]
    H --> I["Prevent production from depending on test-only code"]
```

**Scan scope warning:** `ApplicationModules` relies on classes analyzable within the configured discovery scope. Whether test/fixture classes present on the test runtime classpath are included can be affected by version and importer configuration. Never assume every `src/test/java` file is included in the production model, nor assume every test class is automatically excluded from analysis. Verify via module discovery results and intentional test cases.

## 3. Demo Code: Choose Placement by Real Purpose

The word “demo” can describe three different kinds of code:

| What Is the Demo Used For? | Organization to Consider | Why |
| --- | --- | --- |
| Examples for lessons or docs, **not** shipped in releases | Test source set, separate example, or standalone sample project | Avoids bloating business modules and production artifacts |
| Initializing data / simulating input for **testing** | `src/test/java`, `src/test/resources`, or test fixtures source set | Dependencies stay in test scope; lifecycle is easy to control |
| Real demo functionality deployed and run inside the application | Treat as an intentional production component with explicit API/module | Must still obey dependency rules like every other module |

### 3.1. Anti-Pattern: A `demo` Package Directly Inside the Main Package

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
├── inventory/
└── demo/
    └── DemoOrderRunner.java
```

Under default module discovery structure, `demo` can be treated as an independent application module. If `DemoOrderRunner` calls `inventory.internal.StockJpaRepository`, `verify()` can accurately report a violation. That is not a “false positive” merely because the developer intended that class for demonstrations.

In particular, annotating a `@Component` with `@Profile("demo")` **does not automatically make the class disappear from static dependency analysis**. Spring profiles control whether a bean is activated in the Spring context; compiled code and import relationships still exist.

### 3.2. Approach A: Demo Strictly for Testing

If the class only constructs sample input or exercises a scenario, move it to the test source set:

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── orders/
│   └── inventory/
└── test/java/com/example/shop/
    └── orders/
        ├── OrderModuleTest.java
        └── OrderEventFixtures.java
```

Test-only classes are not packaged into production artifacts under standard Java/Maven/Gradle configuration. Production `src/main/java` must also have no dependency on them.

### 3.3. Approach B: Separating Samples into a Dedicated Project

If you need a runnable standalone demo application, create a separate build module or sample repository (e.g., `shop-demo-app`). The demo app can use the **public API** of the main application and maintain its own bootstrap and tests. This separates teaching needs from the production application's module model.

Note: creating a separate Gradle/Maven subproject **does not automatically** guarantee `ApplicationModules.of(...)` ignores demo code. That also depends on package organization and the verification project's classpath. Evaluate both.

### 3.4. Approach C: Demo Is Truly a Production Feature

If `demo` is a shipped component in the application, treat it as a real architectural module:

- Design its API and dependency direction without directly referencing `internal` packages of other modules.
- Specify which modules it may use, such as via `@ApplicationModule(allowedDependencies = ...)` when appropriate.
- Verify it with `ApplicationModules.verify()` like other business modules.
- Add behavioral tests for demo flows that can run in real environments.

**Do not** pick an unexamined scan exclusion just to turn the structural test green. If you want to change module discovery scope, the decision must be intentional and match your Spring Modulith API/configuration.

## 4. What Is a Fixture and Why Must It Sit in the Right Place?

A **fixture** is the data, objects, configuration, or resources needed to create a repeatable test state. A fixture is **not** automatically an application module.

| Fixture Type | Example | Typical Location |
| --- | --- | --- |
| Object factory / test data builder | `OrderEventFixtures.placed()` | `src/test/java` inside the module under test |
| Spring test bean / stub | `@TestConfiguration` providing a fake `StockQuery` | `src/test/java`, imported intentionally |
| SQL / JSON / message payload | `orders/placed-order.json`, `orders/seed.sql` | `src/test/resources` |
| Schema/migration for testing | Test migrations or DB initialization | Test resources / separately configured migration mechanism |
| Data shared across multiple build subprojects | `OrderFixtureFactory` used by multiple tests | Test fixtures source set / **test-scoped** artifact with clear sharing policy |
| Test containers, databases, brokers | Testcontainers or test infrastructure | Test runtime; resource lifecycle managed by test/build |

Good fixtures should:

1. Provide clear, minimal default values sufficient for the test case.
2. Create data **per test** or use immutable state, avoiding global mutable state altered by other tests.
3. Use fixed identifiers when that makes assertions readable; generate fresh IDs when the test checks uniqueness.
4. Not rely on test execution order or another “setup test” having run earlier.
5. Not require access to another module's `internal` package unless it is a controlled testing decision that does not alter production APIs.

## 5. Event Fixture Example: Living Alongside the Owning Module's Tests

Suppose the `orders` module publishes the following event at `src/main/java/com/example/shop/orders/OrderPlaced.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId, String sku, int quantity) {
}
```

Create a **test-only** fixture at `src/test/java/com/example/shop/orders/OrderEventFixtures.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

final class OrderEventFixtures {

    private OrderEventFixtures() {
    }

    static OrderPlaced placed() {
        return new OrderPlaced(
                UUID.fromString("11111111-1111-1111-1111-111111111111"),
                "SKU-001",
                2
        );
    }
}
```

And a simple JUnit test at `src/test/java/com/example/shop/orders/OrderEventFixtureTest.java`:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class OrderEventFixtureTest {

    @Test
    void createsConsistentEventData() {
        OrderPlaced event = OrderEventFixtures.placed();

        assertEquals("SKU-001", event.sku());
        assertEquals(2, event.quantity());
    }
}
```

In this example:

- `OrderPlaced` is production code and can serve as an event contract validly used by other modules.
- `OrderEventFixtures` resides in the test source set, not the production API.
- `OrderEventFixtureTest` only checks fixture data; it is **not yet** verification that a real service published the event or a listener received it.

When writing Spring Modulith event tests, you can use fixtures to prepare payloads and then verify events are actually published and processed with the appropriate test utilities. When events are processed asynchronously, use suitable await/synchronization mechanisms and avoid relying on fixed `Thread.sleep` calls.

### 5.1. Who Should Own a Fixture?

If the business logic and event contract belong to `orders`, prefer placing fixtures in `orders`'s test package. One giant shared test folder like `com.example.shop.testing` easily becomes a hub of dependencies on every module and blurs data ownership boundaries.

When multiple modules need order data, you can extract a **test contract fixtures** set consumed strictly via test dependencies. Never turn an internal repository implementation or internal entity into a production API merely to share test data.

## 6. `@TestConfiguration` and `@ApplicationModuleTest`: Supporting Module Tests Without Exposing Internals

A module test sometimes needs to replace an external collaborator with a stub—for example, `orders` uses the `inventory.StockQuery` API without wanting to start the inventory database.

Create a test-only configuration at `src/test/java/com/example/shop/orders/OrderTestConfig.java`:

```java
package com.example.shop.orders;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

import com.example.shop.inventory.StockQuery;

@TestConfiguration(proxyBeanMethods = false)
class OrderTestConfig {

    @Bean
    @Primary
    StockQuery stockQuery() {
        return (sku, quantity) -> true;
    }
}
```

Here `StockQuery` is a production interface with `boolean available(String sku, int quantity)`. The module test can then import the test configuration:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;

import com.example.shop.inventory.StockQuery;

@ApplicationModuleTest
@Import(OrderTestConfig.class)
class OrderModuleTest {

    @Autowired
    StockQuery stockQuery;

    @Test
    void usesTestOnlyCollaborator() {
        assertTrue(stockQuery.available("SKU-001", 2));
    }
}
```

This test demonstrates providing a fake bean at test runtime and confirming the module context can consume it. It **does not** prove `OrderService` itself processes orders correctly; to do that, invoke real business behavior and assert outcomes or published events.

Key points to remember:

- `@TestConfiguration` exists only to support the test environment and should never be placed in `src/main/java` to work around dependency issues.
- `@Import(OrderTestConfig.class)` makes test bean usage explicit; avoid a global configuration accidentally scanned into every test.
- `@ApplicationModuleTest` scopes Spring context initialization to the module under test. Place the test class in the `orders` module package so bootstrap scoping works cleanly.
- When using `@MockitoBean` or the mocking tools of your Spring Boot version, the principle remains a test-only collaborator without altering production module contracts.
- Real database testing requires dedicated database/test infrastructure configuration; a stub `StockQuery` cannot prove JPA repositories or transactions work properly.

## 7. Can a Test Package Differ from the Production Package?

A test class does not strictly have to share the exact package of the class under test, yet **package placement affects how `@ApplicationModuleTest` locates the module**.

Suppose the target module is `orders`:

```text
src/test/java/com/example/shop/
├── orders/
│   ├── OrderModuleTest.java             # easy to determine orders scope
│   └── testdata/OrderEventFixtures.java
└── testing/
    └── OrderModuleTest.java             # easily causes module scope confusion
```

For tests using `@ApplicationModuleTest`, place the test in the target module's package or an appropriate subpackage, matching how Spring Modulith resolves the module from the test's location. Placing the test outside the module package may prevent locating the target module or test the wrong scope.

Conversely, an architectural test using:

```java
ApplicationModules.of(ShopApplication.class).verify();
```

does not rely on the **test class's** package to pick its starting point; `ShopApplication.class` itself determines scope. The two kinds of tests may require different placement.

Avoid creating a new experimental package at `src/main/java/com/example/shop/testing` just to hold classes used by tests. Move them to the test source set or a test-support project with clear dependency scope.

## 8. Using Gradle Test Fixtures or Maven Test Artifacts When Sharing Is Needed

When a fixture must be shared across multiple **build subprojects**, duplicating it across places causes data drift. However, moving it into the production API is not the right solution either. Choose a **test-only dependency** mechanism.

### 8.1. Gradle `java-test-fixtures`

In the project owning the fixture, Gradle's `java-test-fixtures` plugin provides the `src/testFixtures/java` source set and a way to declare dependencies for test fixtures. Illustrative example:

```groovy
plugins {
    id 'java-library'
    id 'java-test-fixtures'
}
```

In the project consuming fixtures from `:orders-domain`:

```groovy
dependencies {
    testImplementation(testFixtures(project(':orders-domain')))
}
```

Fixtures are consumed via `testImplementation`, not production `implementation`. This separates dependency types directly in the build script.

**Check carefully:** how `java-test-fixtures` publishes and shares `testFixturesApi`/`testFixturesImplementation` dependencies; not every class in test fixtures should become a shared test API. Also check the architectural test's test runtime classpath when adding a new fixtures artifact, avoiding unintentionally expanding the set of analyzed classes.

### 8.2. Maven Test Artifacts

In multi-module Maven, one option is producing an artifact containing the owning module's test classes via `test-jar` and letting other modules depend on it with **`test` scope** when appropriate. This is opt-in configuration, not activated automatically by `src/test/java`.

Example **dependency pattern** in the fixture-consuming project (adjust coordinates and version to your actual reactor):

```xml
<dependency>
    <groupId>com.example.shop</groupId>
    <artifactId>orders-domain</artifactId>
    <version>${project.version}</version>
    <type>test-jar</type>
    <scope>test</scope>
</dependency>
```

The providing project must configure `test-jar` packaging appropriately. This approach increases coupling across test modules; when fixtures grow large or have unclear dependencies, an independent test-support module with a small API can be easier to maintain.

### 8.3. The Most Important Boundary

Permitted dependency paths in a standard build are:

```text
production code  ──X──> test fixtures
test code         ─────> production API
test code         ─────> test fixtures (test scope)
```

Never add a test fixtures dependency to production `implementation` just so the compiler sees `FixtureFactory`. If production code “needs a fixture to run”, you likely need to separate configuration data, seed data, or a proper runtime abstraction.

## 9. SQL/JSON Data and Experimental Integration Resources

Not every fixture is a Java class. Database and event tests often need resources:

```text
src/test/resources/
├── orders/
│   ├── order-placed.json
│   └── orders-seed.sql
└── application-test.yml
```

Principles to follow:

1. **Separate test data from production initialization data.** Seed SQL containing dummy records must not run automatically when the application starts in production.
2. **Define data lifecycles:** each test/group must know when data is created, rolled back, or cleaned up; avoid tests relying on data left behind by earlier tests.
3. **Prefer minimal, deterministic data:** records capturing clear edge cases, not giant opaque database snapshots.
4. **Test with the right technology:** if behavior depends on transactions, isolation levels, or constraints of a real database, use an appropriate database/Testcontainer rather than defaulting to an in-memory database with different semantics.
5. **Separate connection configuration:** use CI environment configuration and secrets; never commit credentials into test resources.
6. **Report infrastructure failures separately:** an unavailable DB is an integration test failure, not automatically a boundary error from `ApplicationModules.verify()`.

For events, JSON fixtures help test serialization contracts, whereas `@ApplicationModuleTest` or integration tests prove listeners handle real scenarios. These test types complement rather than replace one another.

## 10. Architectural Test: Keeping the Production Module Set as Expected

Create `src/test/java/com/example/shop/ModuleArchitectureTest.java`:

```java
package com.example.shop;

import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.stream.StreamSupport;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

@Tag("architecture")
class ModuleArchitectureTest {

    @Test
    void verifiesExpectedApplicationModules() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        long discovered = StreamSupport
                .stream(modules.spliterator(), false)
                .count();

        assertTrue(discovered >= 2,
                "Expected at least orders and inventory modules");

        modules.verify();
    }
}
```

`ApplicationModules` can be iterated as a collection of modules; checking count `>= 2`, for instance, helps catch cases where a wrong root package produces an almost empty model. **Limitation:** having any two modules does not mean the right `orders` and `inventory` modules were found. In real projects, add identity checks for key modules using version-appropriate lookup APIs and test with intentional violations.

If the team discovers extra `demo` or `testsupport` entries in the module list, classify them:

- Is it genuinely a production feature?
- Is it in the main source set or a test-only source set?
- Is it recognized by Spring Modulith via convention or custom configuration?
- Are the dependencies it introduces valid under module API policy?

Do not simply raise or lower the asserted number to mask discrepancies. Adjust packages, source sets, or module detection transparently, then re-run structural verification.

### 10.1. When Demo Validly Exists in Production

If `demo` is a real module, you can define its dependency policy via appropriate package metadata. For example, allowing the demo module to rely only on the APIs of `orders` and `inventory`:

```java
@ApplicationModule(allowedDependencies = {"orders", "inventory"})
package com.example.shop.demo;

import org.springframework.modulith.ApplicationModule;
```

This rule **does not** permit arbitrary references into `orders.internal` or `inventory.internal`: `allowedDependencies` restricts target modules, while published APIs/named interfaces determine which types may be used. Only apply this example when `demo` is an approved production module.

### 10.2. Do Not Turn Fixture Packages into Public Module APIs

When `inventory.internal` is flagged as a violation, do not rush to add `@NamedInterface` covering the entire internal folder so tests/demos can access it. That can turn JPA details, transactions, or internal wiring into long-lived system APIs.

If a test needs internal data setup, consider test-only fixtures, a dedicated business-level API contract, or controlled state setup through the module's own repository inside scoped tests. Production policy should not be relaxed merely for test convenience.

## 11. Maven/Gradle and CI: Do Not Let Fixtures Create a “False Green” Gate

Moving demos/fixtures to the test source set can cause old tests to stop running if packages or class names change. After reorganizing, verify both **test discovery** and **module discovery**.

### 11.1. Commands to Run

With Maven Wrapper and Surefire supporting JUnit Platform:

```bash
# Explicitly run the architectural test.
./mvnw -Dtest=ModuleArchitectureTest test

# Run all tests in the configured lifecycle.
./mvnw -B verify
```

With Gradle using `useJUnitPlatform()`:

```bash
# Run the architectural test by class name.
./gradlew test --tests 'com.example.shop.ModuleArchitectureTest'

# Run tests/checks wired into the lifecycle.
./gradlew check
```

In projects with multiple Maven/Gradle subprojects, adjust commands/project scope to ensure the project containing the test executes. `mvn verify` does not invoke integration tests automatically without a matching plugin, and `gradle check` does not invoke a test fixtures or integration suite task unless wired into the task graph.

### 11.2. What Evidence Should the CI Pipeline Collect?

| Gate | Evidence to Inspect |
| --- | --- |
| Production compilation | `src/main/java` has no dependencies on test-only classes |
| Architectural test discovery | JUnit report lists `ModuleArchitectureTest`, executed test count > 0, not skipped |
| Application module discovery | Model contains expected production modules; negative violations are caught |
| Architectural policy | `verify()` FAILS when `orders` bypasses `inventory` API, PASSES after fixing |
| Module behavior | `@ApplicationModuleTest` runs for protected modules |
| Event/DB/integration | Matching tests and infrastructure exist if business logic uses events, persistence, or external services |
| CI required check | Any failing mandatory gate prevents the PR from meeting merge conditions |

A minimal GitHub Actions workflow for Maven can use two steps:

```yaml
name: Modulith verification

on:
  pull_request:

jobs:
  verification:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - name: Check module boundaries
        run: ./mvnw -B -Dtest=ModuleArchitectureTest test
      - name: Run full test suite
        run: ./mvnw -B verify
      - name: Upload reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: surefire-reports
          path: '**/target/surefire-reports/**'
          if-no-files-found: warn
```

Adapt Java, commands, and test report paths to your project. The full suite may re-run the architectural test; this is acceptable when prioritizing clarity. If you move fixture/integration tests into a separate job, wire appropriate job dependencies or required checks. Never use `-DskipTests`, `-x test`, `continue-on-error: true`, or error-swallowing settings on quality gates.

## 12. Symptom-Based Diagnosis: Broken Because of Demo, Fixture, or Verification?

| Symptom | Possibility to Check | Resolution |
| --- | --- | --- |
| `verify()` reports `demo` module has invalid dependency | Demo package in `src/main/java` treated as production module | Reclassify demo; move to test/example project or fix as real module |
| `@Profile("demo")` present yet architectural error persists | Profiles only control runtime beans, not class imports | Fix dependency or reorganize source set/module |
| After moving fixture, `OrderModuleTest` cannot locate module | Test placed outside `orders` package or wrong bootstrap scope | Place `@ApplicationModuleTest` in target module and check configuration |
| Fixture class ends up in main JAR | Fixture placed in `src/main/java` or wrong dependency scope | Move to `src/test/java`/`testFixtures`, keep out of production packaging |
| Production code can import fixture | Fixture mistakenly added to `implementation`/compile scope | Switch to test-only dependency; remove production imports |
| Unit tests PASS yet `verify()` FAILS | Unrelated fixtures/tests still run while static dependency is wrong | Read dependency violation; do not disable architectural test |
| `verify()` PASSES despite invalid demo/internal access | Incomplete scan model, unexecuted test, or widened policy | Verify classpath, root package, APIs, and negative test |
| `@ApplicationModuleTest` FAILS due to missing bean | Test context needs collaborator or proper bootstrap | Use test-only stub/`@TestConfiguration`; do not widen production API |
| DB integration test fails after moving seed SQL | Wrong resource path, data lifecycle, or migration | Fix test resource/config; do not treat as architectural violation |
| CI green yet `ModuleArchitectureTest` absent from reports | Test skipped, misfiltered, or wrong build project | Run test explicitly, check Surefire/Gradle discovery |
| Shared test fixtures pull in excessive dependencies | Test artifact shared without control | Extract minimal fixture API, keep dependencies in test scope |

**Diagnostic rule:** identify what kind of code a class is and where it is imported **before** renaming packages or tweaking `ApplicationModules` configuration. A test bootstrap failure is not necessarily an architectural violation; nor does an architectural violation vanish merely because unit tests PASS.

## 13. Hands-On Exercise: Three Contrasting Cases

**Context:** Spring Boot application `com.example.shop.ShopApplication` has two business modules `orders` and `inventory`. Project uses Maven or Gradle matching its current setup.

### Case A — Demo Located in Main Source Set

1. Create `src/main/java/com/example/shop/demo/DemoOrderRunner.java`.
2. Have that class reference a `public` type in `inventory.internal`, ensuring Java compiles.
3. Run `ModuleArchitectureTest` and record which modules/dependencies `verify()` detects.
4. Classify the demo: if strictly for testing, move it to the test source set or a separate sample project; if meant for release, redesign it as a production module with valid APIs.
5. Re-run the architectural test and confirm results align with the design decision.

**Expectation:** do not dismiss an architectural error as a “false positive” simply because the package is named `demo`; fix the production code scope properly.

### Case B — Fixture Placed in the Wrong Package/Source Set

1. Create fixture `OrderEventFixtures` in `src/main/java/com/example/shop/testsupport`.
2. Inspect its presence in the production artifact and how it affects the discovered module model.
3. Move the fixture to `src/test/java/com/example/shop/orders` and update imports in tests.
4. Run `OrderEventFixtureTest` and `@ApplicationModuleTest` inside the `orders` package.
5. Confirm production code has no direct dependency on the fixture and test resources are not mispackaged.

**Expectation:** fixtures continue supporting tests without becoming a production contract or unintended module.

### Case C — CI Proves Both Layers of Discovery

1. Explicitly run `ModuleArchitectureTest`; inspect reports to confirm execution with zero skips.
2. Check that `ApplicationModules` covers at least the expected business modules.
3. Intentionally add an import from `orders` to a `public` type in `inventory.internal`.
4. Confirm compile PASSES yet `verify()` FAILS, failing the build and CI job.
5. Remove the invalid dependency and switch `orders` to the valid `inventory.StockQuery` API; re-run structural and behavioral tests.
6. Confirm the CI job PASSES and required checks blocked merging on the violating attempt.

### Acceptance Checklist

- [ ] Clearly distinguish application module, Java package, build module, and source set.
- [ ] Experimental demo code is not misplaced into production architecture.
- [ ] Fixtures/event payloads/test SQL are organized by owning module and test lifecycle.
- [ ] `@ApplicationModuleTest` resides in the verified module's package and uses intentional test-only collaborators.
- [ ] Production `src/main/java` does not depend on test fixtures via compile/implementation scope.
- [ ] `ApplicationModules.of(...)` discovers the right production modules; the JUnit test genuinely executes.
- [ ] Have a negative case where compile PASSES yet architectural verification FAILS and CI captures it.
- [ ] After fixing, the structural test and related unit/module/event/DB/integration tests PASS.

## 14. Self-Assessment Questions

1. Why can `com.example.shop.demo` placed in `src/main/java` be recognized as an application module, even if intended solely for demonstrations?
2. Why is `@Profile("demo")` insufficient to exclude a dependency from static architectural verification?
3. What is the difference between a Gradle build subproject `:demo` and a Spring Modulith module `demo`?
4. Where should `OrderEventFixtures` be placed if it only serves tests for the `orders` module?
5. When an `@ApplicationModuleTest` needs to stub `StockQuery`, why is a `@TestConfiguration` in the test source set better than adding a fake bean to production?
6. Why must a Maven `test-jar` or Gradle `java-test-fixtures` still be consumed strictly in test scope?
7. If `ModuleArchitectureTest` PASSES yet you spot an unexpected `testsupport` package in the module list, what should you verify?
8. How do you prove that both JUnit executed the test and Spring Modulith checked the right business modules?
9. Does passing structural verification suffice to prove event listener tests and database transactions are correct? Why or why not?

**Takeaway:** Demos, fixtures, and experimental packages must be placed according to **intended purpose and build scope**, not their names. Production demos must obey module boundaries; test-only fixtures must remain in test scope without becoming production APIs. After any package reorganization, confirm `ApplicationModules.verify()` actually executes, discovers the right modules, and propagates failures to the CI quality gate.
