# Wiring `verify()` and Module Tests into CI

> **Chapter:** Practice Project  
> **Learning Module:** `SPRING_MODULITH_VERIFICATION_TESTING` — verifying Spring Modulith architectural boundaries with `ApplicationModules` and module dependency rules; practicing `@ApplicationModuleTest`, events, database/integration tests, and CI quality gates to block invalid dependencies and regressions.

## 1. Problem Statement: A Pull Request with Broken Architecture or Events Must Be Blocked

The `shop` application has three modules: `inventory` exposes a stock-lookup API, `orders` uses that API to place orders and publish `OrderPlaced`, and `billing` consumes the event. The team has two JUnit tests that pass on laptops yet are not wired into the pipeline. A pull request can accidentally import `inventory.internal` into `orders`, or delete the event-publish statement, while CI still reports success because it only runs compile.

**Practice goal:** turn two independent checks into a **required CI gate**:

1. **Structural verification:** `ApplicationModules.of(ShopApplication.class).verify()` must FAIL when module boundaries, cycles, or dependency constraints are violated.
2. **Module behavior:** `@ApplicationModuleTest` invokes the real service, and `PublishedEvents` verifies `OrderPlaced` is published with the exact payload. The check must FAIL when code omits publishing or mis-maps the event.

| Change in PR | Compile | Architecture Verify | Module Event Test | CI Outcome |
| --- | --- | --- | --- | --- |
| Rename local variable, contract unchanged | PASS | PASS | PASS | Eligible to merge after other checks |
| `orders` references `inventory.internal` | May PASS | **FAIL** | May PASS | **Block merge** |
| Add `inventory → orders`, creating a cycle | May PASS | **FAIL** | Unrelated | **Block merge** |
| `OrderManagement` omits event publish | PASS | May PASS | **FAIL** | **Block merge** |
| Publish `OrderPlaced` with wrong `orderId` | PASS | May PASS | **FAIL** | **Block merge** |
| Runner does not execute JUnit tests | PASS | Not executed | Not executed | **Block merge due to missing gate evidence** |

**Completion evidence** is not just a single `BUILD SUCCESS` line. Learners must submit: the two JUnit test sources, corresponding run commands, CI workflow, report of executed test counts, one negative architecture probe, and one negative event probe that turn **the required job itself** red.

**Limitation:** This lesson implements CI verification, not a full-featured sales system rebuild. The module behavior example skips a database to avoid duplicating the Testcontainers lesson; if production modules have persistence, add a database integration suite in its proper job rather than treating event tests as proof of DB commits.

## 2. Small Source Layout Giving Both Gates Concrete Targets

Keep entry point `ShopApplication` at `com.example.shop`, with direct subpackages as application modules:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── inventory/
│   ├── StockAvailability.java
│   └── internal/FixedStockAvailability.java
├── orders/
│   ├── package-info.java
│   ├── PlaceOrderCommand.java
│   ├── OrderPlaced.java
│   └── OrderManagement.java
└── billing/
    ├── package-info.java
    └── internal/OrderPlacedListener.java

src/test/java/com/example/shop/
├── ModuleArchitectureTest.java
└── orders/OrdersModuleEventTest.java
```

**Static** dependency diagram:

```mermaid
flowchart LR
    B["billing"] -->|"public OrderPlaced"| O["orders"]
    O -->|"public StockAvailability"| I["inventory"]
```

When `orders` publishes an event, data flows from `orders` to `billing` at runtime; yet the Java type dependency remains `billing → orders` because the consumer imports `OrderPlaced`. Never confuse **event flow direction** with **dependency direction** when interpreting `verify()` errors.

### 2.1. Root Application and Public Inventory Contract

`src/main/java/com/example/shop/ShopApplication.java`:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

`src/main/java/com/example/shop/inventory/StockAvailability.java`:

```java
package com.example.shop.inventory;

public interface StockAvailability {
    boolean hasStock(String sku, int quantity);
}
```

`src/main/java/com/example/shop/inventory/internal/FixedStockAvailability.java`:

```java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.StockAvailability;
import org.springframework.stereotype.Component;

@Component
public class FixedStockAvailability implements StockAvailability {

    @Override
    public boolean hasStock(String sku, int quantity) {
        return "SKU-001".equals(sku)
                && quantity > 0 && quantity <= 10;
    }
}
```

`StockAvailability` lives in the root `inventory` package and is a public module API. `FixedStockAvailability` is a Java `public class`, yet because it sits in `inventory.internal`, other modules **must not reference it**. This distinction must be enforced by the structural gate.

### 2.2. `orders` Command, Event, and Service

`src/main/java/com/example/shop/orders/PlaceOrderCommand.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record PlaceOrderCommand(
        UUID orderId, String sku, int quantity
) {
    public PlaceOrderCommand {
        if (orderId == null || sku == null || sku.isBlank()
                || quantity <= 0) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }
    }
}
```

`src/main/java/com/example/shop/orders/OrderPlaced.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(
        UUID eventId, UUID orderId, String sku, int quantity
) {}
```

`src/main/java/com/example/shop/orders/OrderManagement.java`:

```java
package com.example.shop.orders;

import java.util.UUID;
import com.example.shop.inventory.StockAvailability;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderManagement {

    private final StockAvailability stock;
    private final ApplicationEventPublisher publisher;

    public OrderManagement(
            StockAvailability stock,
            ApplicationEventPublisher publisher) {
        this.stock = stock;
        this.publisher = publisher;
    }

    public OrderPlaced place(PlaceOrderCommand command) {
        if (!stock.hasStock(command.sku(), command.quantity())) {
            throw new IllegalStateException("OUT_OF_STOCK");
        }

        OrderPlaced event = new OrderPlaced(
                UUID.randomUUID(), command.orderId(),
                command.sku(), command.quantity());
        publisher.publishEvent(event);
        return event;
    }
}
```

In this demo, `OrderManagement` does not write to a database. Thus `OrdersModuleEventTest` tests only event behavior — needing no H2, Docker, or SQL fixtures. If a real project has a JDBC repository in `orders`, configure an appropriate test database when booting the module scope rather than dropping production collaborators to stay green.

### 2.3. `billing` Consumer and Module Dependency Whitelists

`src/main/java/com/example/shop/billing/internal/OrderPlacedListener.java`:

```java
package com.example.shop.billing.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class OrderPlacedListener {

    @EventListener
    public void on(OrderPlaced event) {
        // Demo consumer type dependency, no DB side effects yet.
    }
}
```

So the structural gate also blocks a **non-cyclic** dependency such as `billing → inventory`, define whitelist policies:

`src/main/java/com/example/shop/orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory")
package com.example.shop.orders;
```

`src/main/java/com/example/shop/billing/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders")
package com.example.shop.billing;
```

Thus `orders` may depend only on `inventory`'s exposed APIs; `billing` may depend only on `orders`' exposed APIs. Keep `internal` packages genuinely unexposed — never open an entire `internal` package with `@NamedInterface` just to stop architectural tests from FAILing.

## 3. Architectural JUnit: `verify()` Must Fail the Build When Source Drifts from Boundaries

`src/test/java/com/example/shop/ModuleArchitectureTest.java`:

```java
package com.example.shop;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void expectedThreeModulesAreDiscovered() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        assertTrue(modules.getModuleByName("inventory").isPresent());
        assertTrue(modules.getModuleByName("orders").isPresent());
        assertTrue(modules.getModuleByName("billing").isPresent());

        AtomicInteger count = new AtomicInteger();
        modules.forEach(module -> count.incrementAndGet());
        assertEquals(3, count.get());
    }

    @Test
    void architecturalDependenciesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

**Two distinct invariants:**

- `expectedThreeModulesAreDiscovered` verifies the expected model: exactly three modules; if an unplanned `reports` module appears, it requires review even if its dependencies are valid.
- `architecturalDependenciesAreValid` runs `verify()`: checks cycles, API exposure, and `allowedDependencies` whitelists per configuration. An import into `inventory.internal` or a `billing → inventory` edge must make this test FAIL.

No `@SpringBootTest`, database, or container is needed for the structural test. It analyzes bytecode/package/module models, so it runs fast and pinpoints root causes accurately.

**Never write `assertThrows(...verify())` in main-branch tests.** The required gate expects valid source with **zero** violations, so invoke `verify()` directly in JUnit. To prove the detector works, edit source on a test branch, verify the standard test turns red, and revert.

### 3.1. A CI Failure Must Reflect the Right Cause

The following still compiles in Java:

```java
// Used only as a negative probe, then deleted.
package com.example.shop.orders;

import com.example.shop.inventory.internal.FixedStockAvailability;

class ForbiddenInventoryImplementation {
    private FixedStockAvailability implementation;
}
```

The field type creates a real dependency into `inventory.internal`, not merely an unused import. `ModuleArchitectureTest.architecturalDependenciesAreValid` must FAIL with the corresponding violation. If the job fails only due to a syntax error or missing dependency, that **does not** prove the architectural gate works.

## 4. Module JUnit: `@ApplicationModuleTest` and `PublishedEvents` Protect the Event Contract

A PR can keep all dependencies valid while deleting `publisher.publishEvent(event)` or substituting another UUID for `event.orderId`. In that case `ApplicationModules.verify()` can still PASS. **The module event test** must enforce a concrete runtime requirement: when stock suffices, the service actually emits `OrderPlaced` with the request's ID, SKU, and quantity; when out of stock, it emits no event.

### 4.1. Boot Only the Target Module, Stub Only the Public API

`src/test/java/com/example/shop/orders/OrdersModuleEventTest.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.UUID;
import com.example.shop.inventory.StockAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
@Import(OrdersModuleEventTest.InventoryStub.class)
class OrdersModuleEventTest {

    @TestConfiguration(proxyBeanMethods = false)
    static class InventoryStub {

        @Bean
        StockAvailability stockForOrdersModuleTest() {
            return (sku, quantity) ->
                    "SKU-001".equals(sku) && quantity <= 10;
        }
    }

    @Autowired
    OrderManagement orders;

    @Test
    void publishesExpectedOrderPlaced(PublishedEvents published) {
        UUID orderId = UUID.randomUUID();
        PlaceOrderCommand command =
                new PlaceOrderCommand(orderId, "SKU-001", 2);

        OrderPlaced returned = orders.place(command);

        assertThat(returned.orderId()).isEqualTo(orderId);
        assertThat(returned.sku()).isEqualTo("SKU-001");
        assertThat(returned.quantity()).isEqualTo(2);
        assertThat(returned.eventId()).isNotNull();

        assertThat(published.ofType(OrderPlaced.class))
                .anySatisfy(event -> {
                    assertThat(event.eventId())
                            .isEqualTo(returned.eventId());
                    assertThat(event.orderId()).isEqualTo(orderId);
                    assertThat(event.sku()).isEqualTo("SKU-001");
                    assertThat(event.quantity()).isEqualTo(2);
                });
    }

    @Test
    void outOfStockPublishesNoOrderPlaced(
            PublishedEvents published) {
        UUID orderId = UUID.randomUUID();
        PlaceOrderCommand command =
                new PlaceOrderCommand(orderId, "SKU-OUT", 1);

        IllegalStateException failure = assertThrows(
                IllegalStateException.class,
                () -> orders.place(command));

        assertThat(failure.getMessage())
                .isEqualTo("OUT_OF_STOCK");
        assertThat(published.ofType(OrderPlaced.class)).isEmpty();
    }
}
```

**Verifiable evidence:**

- The `orders` production service executes inside Spring's module context, not as a manually constructed object fixture.
- The cross-module stub is supplied via **public `inventory.StockAvailability`**, never importing `inventory.internal.FixedStockAvailability`.
- `PublishedEvents` observes the event published by Spring from the real service.
- The second test protects **emitting no event on the error path**, an invariant often missed when testing only happy paths.

### 4.2. Never Let CI Go Green on a Test Asserting Only Self-Created Fixtures

Anti-pattern:

```java
@Test
void weakEventTest() {
    OrderPlaced expected = new OrderPlaced(
            UUID.randomUUID(), UUID.randomUUID(), "SKU-001", 2);
    assertThat(expected.sku()).isEqualTo("SKU-001");
}
```

This test can PASS even if production never publishes anything. `OrdersModuleEventTest` must invoke `orders.place(command)` and assert against `PublishedEvents`, rather than constructing a record and comparing it with itself.

### 4.3. Appropriate Assertion Strength

`anySatisfy(...)` proves **at least one** matching event; it does not yet prove **exactly one** event. If the business contract forbids duplicates, add an event-count assertion matching your Spring Modulith version's `PublishedEvents` API or an independent counting recorder.

In the example above, `PublishedEvents` is injected per test method; do not share a `static List<OrderPlaced>` as a recorder, avoiding test-order dependence when CI runs suites in parallel.

### 4.4. When the Module Service Has a Database

When `OrderManagement` later gains `JdbcOrderRepository` and transactions:

- `@ApplicationModuleTest` may require a DataSource/Flyway/Testcontainers to boot the module's production repository.
- `PublishedEvents` still only proves the event **was published**, not that the database committed or the `billing` consumer processed it.
- Add a real-engine database integration test to CI; never replace the repository with a no-op and claim SQL was tested.
- If listeners run after-commit/async, write tests respecting transaction lifecycles and wait conditionally on effects rather than using arbitrary `Thread.sleep(...)`.

**Scope lock:** `ModuleArchitectureTest` checks static boundaries; `OrdersModuleEventTest` checks runtime module event behavior; database/integration tests form the next layer once use cases actually touch a DB.

## 5. Maven Surefire: How to Ensure Both Tests Are Actually Discovered

### 5.1. Place Tests in `src/test/java` with Discoverable Names

```text
src/test/java/
  com/example/shop/ModuleArchitectureTest.java
  com/example/shop/orders/OrdersModuleEventTest.java
```

With standard Maven Surefire/JUnit Platform conventions, these `*Test` names are discovered. A file named `OrdersModuleEventSpec.java` may be skipped by Surefire unless configured explicitly; never assume **compiling** means it ran.

In `pom.xml`, include Spring Modulith core/test and Boot JUnit dependencies under a compatible BOM. Example relevant dependencies:

```xml
<!-- Dependencies fragment, not a full pom.xml -->
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-core</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

Pick **BOM/plugin-management compatible** Spring Boot, Modulith, and Surefire versions rather than hardcoding random artifact versions just to silence resolution errors.

### 5.2. Reject a Project with Zero Executed Tests Reporting Green

If using Spring Boot parent to manage Surefire, enable a minimal guard:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <configuration>
                <failIfNoTests>true</failIfNoTests>
            </configuration>
        </plugin>
    </plugins>
</build>
```

This is an **additive configuration snippet**; merge it into the existing `<build><plugins>` rather than adding two adjacent `<build>` blocks. `failIfNoTests` catches a Maven module with zero tests; it **does not** by itself prove both specific classes ran. The JUnit XML verification step in section 7 closes that gap.

### 5.3. Running One Test, Two Tests, and the Full Suite

```bash
# Run structural verification first to report architecture violations clearly.
./mvnw -B -ntp -Dtest=ModuleArchitectureTest test

# Run module behavior, including both success and out-of-stock branches.
./mvnw -B -ntp -Dtest=OrdersModuleEventTest test

# Run all tests wired into the lifecycle and verify goals.
./mvnw -B -ntp verify
```

After each command, inspect Surefire reports in `target/surefire-reports`. `-Dtest=...` requests specific tests; if a class does not exist or is not found, the command must fail under normal Surefire rules. Never pass `-Dsurefire.failIfNoSpecifiedTests=false` to suppress that error.

### 5.4. Do Not Miss Integration Tests Named `*IT`

Maven `verify` does not automatically run `*IT` classes unless Failsafe is configured to execute in the proper phases. When a project adds PostgreSQL/Testcontainers integration tests, pick one clear convention:

- Either keep them under `src/test/java` named `*Test` so Surefire runs them via the active task.
- Or use `*IT` + Maven Failsafe `integration-test`/`verify` executions while making CI check that group's reports as well.

Never "move" database tests to another task and forget to wire it into the required CI gate. For this lesson's two primary classes, Surefire/JUnit Platform as above suffices.

## 6. Gradle Equivalent: Using `check` with the Right Task Graph, Not Just Compile

If your project uses Gradle instead of Maven, pick **one** appropriate pipeline. For a Java/Spring Boot Gradle project with test dependencies, configure JUnit Platform:

```groovy
// build.gradle, merge into existing build configuration.
tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

With the Java plugin, the `check` task normally depends on `test`. You can run checks in order:

```bash
./gradlew --no-daemon test --tests 'com.example.shop.ModuleArchitectureTest'
./gradlew --no-daemon test --tests 'com.example.shop.orders.OrdersModuleEventTest'
./gradlew --no-daemon check
```

**Two mistakes to avoid:**

1. Running `./gradlew classes` or `./gradlew assemble` and treating it as an architectural gate. Artifact-building tasks do not replace JUnit test execution.
2. Creating a custom `integrationTest` task without wiring `check.dependsOn(integrationTest)` or adding a corresponding required CI job. A green `check` would not guarantee integration tests ran.

When configuring a dedicated task for architecture/module tests, set `testClassesDirs`, `classpath`, `useJUnitPlatform()`, and filters accurately, then wire it into `check` and verify each task's report. There is no need to split tasks just to inflate CI job counts on a small suite, since default `test` already runs both classes.

## 7. GitHub Actions: Turning Two Tests into One Required Quality Gate

A solid workflow for this lesson must cover both **execution paths** and **failure paths**:

```mermaid
flowchart TD
    PR["Pull request"] --> COM["Compile and test discovery"]
    COM --> ARCH["ApplicationModules.verify()"]
    ARCH -->|"Dependency/cycle violation"| RED["Required CI job FAIL"]
    ARCH --> MOD["@ApplicationModuleTest + PublishedEvents"]
    MOD -->|"Missing/wrong event"| RED
    MOD --> ALL["Full Maven verify"]
    ALL -->|"Test/lifecycle FAIL"| RED
    ALL --> REPORT["Check JUnit XML: 2 suites executed"]
    REPORT -->|"Missing/skipped"| RED
    REPORT --> GREEN["Required CI job PASS"]
```

### 7.1. Complete Workflow for a Single-Module Maven Project

In **the learner's project**, create `.github/workflows/modulith-gate.yml`:

```yaml
name: modulith-gate

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    timeout-minutes: 25
    steps:
      - name: Check out source
        uses: actions/checkout@v4

      - name: Configure JDK 21
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven

      - name: Verify module boundaries
        run: ./mvnw -B -ntp -Dtest=ModuleArchitectureTest test

      - name: Verify module event contract
        run: ./mvnw -B -ntp -Dtest=OrdersModuleEventTest test

      - name: Run full build verification
        run: ./mvnw -B -ntp verify

      - name: Assert required test suites actually ran
        shell: bash
        run: |
          set -eu
          for suite in \
            com.example.shop.ModuleArchitectureTest \
            com.example.shop.orders.OrdersModuleEventTest; do
            report="target/surefire-reports/TEST-$suite.xml"
            if [ ! -s "$report" ]; then
              echo "::error::Missing JUnit report $report"
              exit 1
            fi
            if ! grep -Eq 'tests="[1-9][0-9]*"' "$report"; then
              echo "::error::No executed tests in $report"
              exit 1
            fi
            for field in failures errors skipped; do
              if ! grep -q "$field=\"0\"" "$report"; then
                echo "::error::Unexpected $field in $report"
                exit 1
              fi
            done
          done
```

**What this workflow makes explicit:**

1. Both JUnit classes have **dedicated steps**, so architectural failures are never mixed up with event behavior failures.
2. `./mvnw verify` runs the full test lifecycle configured in the POM, not only the two listed tests.
3. The final step requires JUnit XML reports for **each mandatory class** to exist, contain a non-zero test count, and report zero failures/errors/skipped.
4. Any `run` exiting non-zero fails the job; never use `continue-on-error` or `|| true`.

The example uses Maven Surefire's standard XML format, where the root test suite carries attributes `tests`, `failures`, `errors`, and `skipped`. If your Surefire/reporter version emits a different format, adapt the check using an XML parser and verify against an actual report — **never drop suite-presence verification**. For multi-module Maven builds, point report paths to the submodule containing the tests rather than assuming every XML sits under root `target/`.

### 7.2. Why Not Run a Single `mvn package -DskipTests` Step?

`compile` and `package` can succeed even when code:

- References a `public` type inside `inventory.internal`.
- Contains a cycle at the application module level.
- No longer calls `publisher.publishEvent(event)`.

Because the Java compiler cannot replace Spring Modulith verification or behavioral assertions, CI jobs must execute real JUnit tests. Never bypass a required check using `-DskipTests` or `-x test`.

### 7.3. Configuring Branch Protection

In branch protection/rulesets, mark status check **`modulith-gate / verify`** (the exact displayed workflow/job name in your repository) as *required* before merging. Do not merely add the YAML file and assume PRs are blocked: users with merge privileges can bypass it unless policy enforces the check.

When an organization uses merge queues/merge groups, add the corresponding triggers so required statuses are always generated for the commit being merged; never configure required checks on only select branches while leaving other PRs unprotected.

### 7.4. Choosing GitHub Actions Versions and Runner Environments

The action versions above are readable examples; in systems with security policies, pin actions to approved revisions and keep them updated per organizational standards. The runner must have Java 21 and be able to invoke the Maven Wrapper. If `./mvnw` lacks the executable bit on Linux, commit the executable permission **once** rather than modifying the workflow to skip tests.

If module tests still call a real database/broker, the runner must also provide that infrastructure. In the current mini project, the module event test uses a `StockAvailability` stub and does not require Docker.

### 7.5. Test Reports Are Artifacts That Can Contain Sensitive Data

JUnit XML can contain exception messages, assertion diffs, and captured logs. Use only synthetic fixtures and never print real tokens/PII into failure messages. When uploading XMLs as artifacts for review, audit access permissions, retention, and redaction requirements; never blindly upload the entire `target/` directory assuming everything is safe.

## 8. Negative Probes: Proving CI Turns **Red for the Right Reason**

Do not just screenshot a green job. On a **temporary branch**, run the three probes below, changing one thing at a time and reverting immediately after observing the result.

### 8.1. Probe A — Accessing `inventory.internal`

Create the `ForbiddenInventoryImplementation` class shown in section 3 inside production `orders`. Run:

```bash
./mvnw -B -ntp -Dtest=ModuleArchitectureTest test
```

**Expected:** Java compiles, while `architecturalDependenciesAreValid` FAILs due to the reference `orders → inventory.internal.FixedStockAvailability`. On a pull request, `Verify module boundaries` must turn red and block the entire job.

Do not add only an unused `import`: the compiler may omit it as a bytecode dependency. Use an actual field type or code reference.

### 8.2. Probe B — Non-Cyclic Dependency Outside the Whitelist

Temporarily create a class in `billing.internal` referencing `inventory.StockAvailability`:

```java
package com.example.shop.billing.internal;

import com.example.shop.inventory.StockAvailability;

class ForbiddenDirectInventoryQuery {
    private StockAvailability stock;
}
```

`billing → inventory` does not itself create a cycle in `billing → orders → inventory`, yet `billing/package-info.java` allows only `orders`. `verify()` must FAIL per the whitelist. If the test still PASSes, check whether `allowedDependencies` is on the right `package-info` and whether the source class sits inside the expected module.

### 8.3. Probe C — Omitting Publication While Architecture Remains Valid

In `OrderManagement.place`, temporarily remove:

```java
publisher.publishEvent(event);
```

**Expected:** `ModuleArchitectureTest` can still PASS because the static dependency graph is unchanged. `OrdersModuleEventTest.publishesExpectedOrderPlaced` must FAIL because `PublishedEvents` observes no matching event. The `Verify module event contract` step turns red.

Another variant: construct the event with a new `UUID.randomUUID()` in the `orderId` slot. `PublishedEvents` still sees an `OrderPlaced`, yet field assertions FAIL. That is why tests must assert **payload**, not merely "event present."

### 8.4. Reading Negative Probes via a Matrix

| Source State | Structural Test | Module Behavior Test | CI Required Job |
| --- | --- | --- | --- |
| Valid code | PASS | PASS | PASS if full suite also green |
| `orders → inventory.internal` | **FAIL** | May PASS | **FAIL** |
| `billing → inventory` outside whitelist | **FAIL** | May PASS | **FAIL** |
| Omit event publish | May PASS | **FAIL** | **FAIL** |
| Neither test class discovered | No evidence | No evidence | **FAIL** on test-selection / report check |

**Probe acceptance criteria:** you must know which test FAILed, why, that CI exited non-zero, and that the violating code was reverted. An unrelated error (such as a missing Maven dependency or Java syntax error) does not prove the architecture/event gates work.

### 8.5. Never Alter Standard Tests to Expect PASS on Broken Source

Never rewrite `ModuleArchitectureTest` to `assertThrows(...verify())` or `OrdersModuleEventTest` to `assertThat(published...).isEmpty()` on the main branch just to claim negative tests "passed." In a real quality gate, **broken source must make standard tests FAIL**. Negative probes use temporary branches or commits that are reverted, without flipping the pass/fail meaning of standard tests.

## 9. When Database/Integration Tests Exist: Wiring Them into CI Without Masking the Two Core Gates

A real application may add `orders.internal.JdbcOrderStore`, `placed_orders`, `billing_receipts`, and after-commit event handlers. The two tests in sections 3–4 must stay, yet they **do not** fully verify transactions or SQL.

### 9.1. Three CI Tiers Must Have Clear Names

| Tier | Representative Test | Required Runtime | Risks Caught |
| --- | --- | --- | --- |
| Structural | `ModuleArchitectureTest` | No Spring context/DB needed | Module cycles, non-public APIs, whitelists |
| Module | `OrdersModuleEventTest` | Module context + public port stub | Missing/wrong `OrderPlaced` |
| Database/integration | `ShopDatabasePostgresTest` if present in project | PostgreSQL Testcontainers/Flyway | SQL, constraints, rollbacks, listener side effects |

Do not import `PostgresTestConfig` into structural tests. It only slows them down and turns Docker errors into noise when checking module boundaries.

### 9.2. If Using Maven Failsafe for `*IT`

When moving DB tests to `*IT`, configure Failsafe to run `integration-test`/`verify` and inspect `target/failsafe-reports`. Rely on `./mvnw verify` **only after** confirming the task graph executes DB integration tests; having the test class in source is not enough.

With Gradle, if you have a separate `integrationTest` task:

```groovy
// Merge once the project declares an integrationTest task.
tasks.named('check') {
    dependsOn tasks.named('integrationTest')
}
```

The snippet above does not create the `integrationTest` task automatically. If none exists yet, configure its source set, JUnit Platform, test runtime classpath, and reports first — or keep DB tests in the standard `test` task.

### 9.3. CI with Testcontainers

Runners for integration tests need Docker or a supported container runtime, permissions to pull PostgreSQL images, and `@ServiceConnection`/DataSource configured to target the container. Missing a container runtime must make the DB required gate **FAIL loudly**, never silently falling back to H2 while still labeling PostgreSQL integration PASS.

Never shirk that responsibility by mocking all repositories inside `@SpringBootTest` and claiming SQL/commits were verified. When tests require a real database, keep a dedicated suite with mandatory reporting and status checks.

### 9.4. Parallel CI and Test Data

Test execution order in CI is never a contract. Each scenario uses unique IDs, avoids mutable shared static fixtures, and avoids whole-table `DELETE` cleanup across parallel tests. With `@ApplicationModuleTest`, Spring context caches and singleton test stubs may be reused; prefer stateless stubs like `InventoryStub` in this lesson.

When event processing is asynchronous, replace "receipt exists immediately" assertions with bounded conditional waits by `eventId` and proper cleanup, rather than fixed `Thread.sleep(2000)` guesses.

**Scope conclusion:** CI only has meaning when each gate's name and evidence remain distinct. `verify()`, `PublishedEvents`, and DB integration are three complementary layers — none fully replaces the other two.

## 10. Diagnosing Red CI, False-Green CI, and Local–Runner Differences

When CI fails, classify **which step ran and failed** rather than reflexively tweaking data or loosening architecture. A `verify()` failure demands a completely different fix than a Spring module context missing a bean or a report missing tests.

### 10.1. Investigation Table by Failure Stage

| Step | Symptom | Check First | Proper Fix |
| --- | --- | --- | --- |
| Compile | `cannot find symbol` for `OrderPlaced` | Did package/public API change? | Fix imports properly; do not expose `internal` |
| Structural | `orders → inventory.internal` violation | Which class holds the real reference? | Use public `StockAvailability` |
| Structural | `orders ↔ billing` cycle | Does `orders` inject concrete consumer? | Remove reverse dependency; use event contract |
| Structural | `billing → inventory` outside whitelist | `billing/package-info.java` | Remove direct dependency; do not widen `allowedDependencies` carelessly |
| Model count | Fourth module appears | Unintended direct subpackage? | Review model; update policy if change is valid |
| Module bootstrap | `No qualifying bean of type StockAvailability` | Standalone scope excludes `inventory` | Import test stub via public interface |
| Module bootstrap | Two `StockAvailability` beans | Booting dependent modules + test stub? | Adjust bootstrap/replacement per version |
| Event test | Missing `OrderPlaced` | Is `publishEvent` called? | Fix production event path; do not assert self-built fixtures |
| Event test | Wrong `orderId`/quantity | How does service map from command? | Fix mapping; keep independent expected values |
| Maven runner | `No tests were executed` | Class named `*Test`? JUnit/Surefire discovery? | Fix naming, plugin config, source sets |
| Gradle runner | Task `NO-SOURCE`/`SKIPPED` | Does `check` wire `test`/custom task? | Fix task graph/filters |
| GHA runner | `./mvnw: Permission denied` | Wrapper executable bit on Linux? | Commit executable permission; never skip commands |
| XML gate | Missing `TEST-...xml` | Did test class run? Report path right? | Fix report path after confirming executed tests |
| Testcontainers | Cannot find Docker | Does runner have container runtime? | Provide runtime or appropriate runner; no H2 fallback |

### 10.2. Prioritizing the "First Failure at the Right Layer"

A three-step workflow pinpoints the failing layer:

```text
Verify module boundaries          FAIL
Verify module event contract      NOT RUN
Run full build verification       NOT RUN

=> Start with ApplicationModules.verify().

Verify module boundaries          PASS
Verify module event contract      FAIL
Run full build verification       NOT RUN

=> Start with @ApplicationModuleTest,
   StockAvailability stub, and PublishedEvents assertions.

Verify module boundaries          PASS
Verify module event contract      PASS
Run full build verification       FAIL

=> Check other tests/lifecycle phases in the build,
   such as database/integration or packaging.
```

If the report check FAILs even though all three preceding steps PASSed, you may be using a different XML path/filename or a reporter emitting different attributes than assumed. Inspect **the actual generated report filenames**, test counts, and skipped counts; update the check to match the real format rather than turning off report-presence checks.

### 10.3. Where Can False-Green CI Come From?

Common mistakes allowing a repository "with tests" to pass CI unchecked:

- CI runs only `compile`/`assemble` without a test runner.
- Maven passes `-DskipTests` or Surefire `<skipTests>true</skipTests>` in an active profile.
- Gradle passes `-x test` or sets `test.enabled = false`.
- A test is `@Disabled`, excluded by filter/tag, or outside the job's source set.
- A custom `integrationTest` task is not wired beneath `check`.
- CI sets `continue-on-error: true` or shell `|| true` so red exit codes do not block merges.
- Stale JUnit XML remains in artifacts/cache and the script checks file existence rather than the current run.
- Branch protection does not mark the architecture-checking job as required.

In the proposed workflow, clean checkouts and **running each class explicitly** before checking reports reduce the risk of a "false green" from an omitted suite. In multi-module Maven builds, point paths to each module's own `target/` rather than accidentally checking another module's report.

### 10.4. Environment Differences Are Not a Reason to Drop Gates

If local runs PASS while CI FAILs due to different Java versions, Maven plugin drift, container registries, or timezones, **lock down/align the environment** rather than disabling tests. For architecture tests, check JDK, compiled classes, and BOM/Modulith versions; for module tests, check Spring test configuration and bean scopes. For database tests, check PostgreSQL images/drivers/migrations and Docker runtime.

Tests using a fixed `Clock`, test-local IDs, no order dependencies, and no calls to real external services reproduce reliably in parallel runs. Sensitive data and real secrets must never appear in fixtures or CI failure logs.

### 10.5. When Should You Update Policy Instead of Fixing Imports?

A red architecture test **may** reflect a valid new design decision — for example, the team reviewed adding a `reports` module or a new public named interface. In that case, update the diagram, `package-info` policy, and expected modules **in the same PR**. Never widen `allowedDependencies` indefinitely just because a unit test wants an internal repository; create and go through a proper official API.

## 11. Final Practice Exercises, CI Checklist, and Self-Check Questions

### Exercise A — Confirming the Baseline

1. Lay out the three-module source structure from section 2.
2. Write `ModuleArchitectureTest` with two JUnit methods: confirming exactly three modules and running `verify()`.
3. Write `OrdersModuleEventTest` with `@ApplicationModuleTest` and `PublishedEvents`, covering one happy path and one out-of-stock case.
4. Run each test class individually via Maven `-Dtest=...` or Gradle `--tests`.
5. Record the executed test counts and XML report locations.

**Expected result:** All four JUnit methods across the two clearly named classes PASS; the architecture test needs no Spring context or database.

### Exercise B — Enabling the Required CI Gate

1. Add the `modulith-gate.yml` workflow from section 7 to the Maven project.
2. Keep the three separate steps: `Verify module boundaries`, `Verify module event contract`, and `Run full build verification`.
3. Add the step validating Surefire XMLs for both test classes, verifying test counts > 0 and zero skipped.
4. Open a pull request and confirm the `verify` job runs on the PR commit.
5. Configure `modulith-gate / verify` as a required check per repository policy.

**Expected result:** A PR cannot be merged when the required job has not run or FAILs, even if compilation succeeds.

### Exercise C — Intentionally Violating Architecture

1. On a temporary branch, add a field of type `inventory.internal.FixedStockAvailability` in production `orders`.
2. Push or run equivalent CI.
3. Confirm `ModuleArchitectureTest` FAILs specifically due to the internal package violation.
4. Revert source, re-run, and confirm PASS.
5. Repeat if needed with `billing → inventory` to test the whitelist **without creating a cycle**.

**Expected result:** Concrete evidence of **a red structural job** before reverting the source.

### Exercise D — Intentionally Dropping an Event

1. On another temporary branch, remove `publisher.publishEvent(event)` in `OrderManagement`.
2. Confirm `verify()` can still PASS while `OrdersModuleEventTest` FAILs.
3. Restore publication and confirm both gates PASS.
4. Try substituting a different UUID for `orderId` inside the event to confirm payload assertions also catch the bug.

**Expected result:** Concrete evidence of **a red module behavior job**, not just the dependency gate.

### Exercise E — Checking Full Workflow Without Omitting Tests

1. Run `./mvnw -B -ntp verify` or `./gradlew check` in the real project.
2. Inspect executed counts, skipped counts, and XML report paths.
3. If `*IT`/Testcontainers tests exist, confirm their tasks sit in the required pipeline.
4. Audit build logs and reports for sensitive data before uploading/attaching artifacts.
5. Document the required check name and how to fix cases where a job fails to discover tests.

**Expected result:** Complete reports covering structural, module, and project-required integration tests, with zero failures swallowed by the runner.

### Acceptance Checklist

**Tests and contracts**

- [ ] `ModuleArchitectureTest` invokes `ApplicationModules.of(ShopApplication.class).verify()` directly.
- [ ] `allowedDependencies` rules accurately express `orders → inventory` and `billing → orders` constraints.
- [ ] Tests also verify expected module names/count if the project protects the three-module model.
- [ ] `OrdersModuleEventTest` genuinely invokes `OrderManagement.place(...)`.
- [ ] Inventory stub implements public `StockAvailability`, never importing `inventory.internal`.
- [ ] `PublishedEvents` asserts ID, SKU, and quantity; negative path publishes no event.
- [ ] JUnit methods are not `@Disabled` and never pass using self-constructed fixture assertions.

**CI and build**

- [ ] Maven Surefire/JUnit Platform or Gradle `useJUnitPlatform()` is configured.
- [ ] Both test classes are discovered by the runner with executed counts greater than 0.
- [ ] Workflow runs the structural test, module event test, and full lifecycle/test task.
- [ ] Reports confirm zero failures/errors/skipped for both mandatory suites.
- [ ] Build failures exit non-zero and turn the required status red.
- [ ] Branch protection/rulesets require the `verify` job to PASS before merging.
- [ ] No `-DskipTests`, `-x test`, `ignoreFailures`, `|| true`, or `continue-on-error` weakens the gate.
- [ ] If DB integration tests exist, they are wired into a required workflow or full `verify`/`check`.
- [ ] CI reports/logs leak no sensitive data from fixtures.

**Negative probes**

- [ ] Importing an internal type with a **real field/method reference** turns the structural test FAIL.
- [ ] A non-cyclic dependency outside the whitelist turns `verify()` FAIL.
- [ ] Omitting event publication or mis-mapping payload turns the module test FAIL.
- [ ] After each probe, source is reverted and the full required gate PASSes.
- [ ] Evidence captures failures for the right reason, not merely a generic `BUILD FAILURE` line.

### Self-Check

1. Why does a passing `verify()` still not prove `OrderPlaced` is published?
2. Why does a passing `OrdersModuleEventTest` not prove module boundaries are valid?
3. Which two errors from this lesson can slip past a CI job that only runs `mvn compile`?
4. What causes `billing → inventory` to be forbidden even without creating a module cycle?
5. Why does `@ApplicationModuleTest` for `orders` need a `StockAvailability` stub under standalone scope?
6. Does `PublishedEvents.ofType(...).anySatisfy(...)` prove at least one event or exactly one event?
7. If you rename a test class to `*Spec`, will Surefire necessarily run it?
8. Is `failIfNoTests=true` enough to prove **both specific classes** ran?
9. What evidence does checking `TEST-...xml` add beyond seeing `BUILD SUCCESS`?
10. When a project adds Testcontainers integration tests, which runner and task-graph settings must be reviewed?
11. Why should exit codes of `mvn verify` never be swallowed in CI?
12. Which negative probe proves the architecture job turns red, and which proves the module event job turns red?

**Remember:** Wiring `verify()` and module tests into CI means creating **two independent yet jointly mandatory quality gates**: `ApplicationModules.verify()` prevents invalid dependencies/cycles; `@ApplicationModuleTest` with `PublishedEvents` prevents event-behavior regressions. Only when the runner genuinely discovers, executes, reports, and propagates failures as required statuses — and negative probes prove both gates can turn red — are pull requests truly protected instead of merely housing clean JUnit files in the repository.
