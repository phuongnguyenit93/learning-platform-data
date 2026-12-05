# Quality Gate for Dependency Cycles

## 1. CI Contract: Keep Module Dependency Cycles Out of Main

Suppose the `orders` module calls `inventory` to check stock availability. A developer adds a listener in `inventory` that directly consumes `orders`'s Java event. The project still **compiles**, and unit tests may pass green, yet the dependency graph has become:

```text
orders ──────> inventory
   ^              │
   └──────────────┘
```

This is a **dependency cycle between application modules**. It erases clear dependency direction: changing or extracting `inventory` now affects `orders`, and changing `orders` is constrained in reverse. If both modules also inject each other's beans, Spring context startup cycles can sometimes occur; yet a **compile-time cycle** is already an architectural violation even without bean-creation errors.

In the **CI and quality gates** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`, the requirement is turning the rule **"application modules must not form dependency cycles"** into an automated check running on every pull request and blocking merges on violations. This lesson focuses on:

- Defining nodes and edges of the dependency graph accurately at the **Spring Modulith module** level, without confusing them with Gradle dependency graphs or Spring bean graphs.
- Writing a JUnit test using `ApplicationModules.of(...).verify()`, without booting a heavy Spring context.
- Creating a test **compilable** cycle and verifying the test must turn red.
- Choosing semantically sound ways to break cycles rather than adding rule exceptions.
- Configuring the Gradle task, CI workflow, required check, and proof that the test actually ran.

**Gate contract:** cycle introduced → architecture verification FAILS → CI required check FAILS → merge blocked. Renaming, disabling, or failing to select the test must **never count as PASS**.

### Acceptance Criteria

| ID | Condition | Observable Result |
| --- | --- | --- |
| `CYCLE-01` | `orders → inventory`, no reverse edge | `ApplicationModules.verify()` PASSES |
| `CYCLE-02` | Add `inventory → orders` via a public type | `ApplicationModules.verify()` FAILS |
| `CYCLE-03` | Refactor to remove one dependency direction | Gate returns to PASS |
| `CI-01` | Test renamed/not selected | Gradle task FAILS, never silently 0 tests |
| `CI-02` | Test marked `@Disabled` | CI evidence step FAILS |
| `CI-03` | Cycle test fails | Required status check red, PR blocked |

**Conclusion scope:** PASS confirms architectural constraints recognized by Spring Modulith in source/classpath were verified. It **does not** confirm calculations, database transactions, or external event delivery are valid; those contracts have separate tests.

## 2. Drawing the Graph Right: Module Dependencies Go Beyond Constructor Injection

A **node** in the graph is an application module recognized by Spring Modulith, typically direct subpackages under the root application. An **edge `A → B`** exists whenever code in A uses a type/API defined in B through dependency relationships tracked by the architecture analyzer.

Example:

```text
com.example.shop
├── ShopApplication
├── orders                   [module orders]
│   ├── OrderAcceptanceService
│   ├── OrderAccepted
│   └── package-info.java
└── inventory                [module inventory]
    ├── StockAvailability
    └── internal
        └── InMemoryStockAvailability
```

Valid initial direction:

```mermaid
flowchart LR
    O["orders"] -->|"import inventory.StockAvailability"| I["inventory"]
    I -.->|"no import of orders types"| O
```

Dependency cycles can arise from many kinds of Java references:

| Reference Inside Module A | Can Create Edge A → B? | Remarks |
| --- | --- | --- |
| Constructor parameter is public interface B | Yes | Even if Bean B isn't instantiated yet |
| Method parameter/return type from B | Yes | Requires no Spring DI |
| Class field/annotation using B's type | Possibly | Depends on relationships analyzed |
| Listener accepting B's Java event class | Yes | Importing the event type creates a source dependency |
| `new B.SomeType(...)` | Yes | Direct type/class dependency |
| Passing only `String orderId` | Does not automatically create an edge to `Order`'s module | Primitives/values carry no module type reference |
| HTTP URL to an out-of-JVM service | Not a static Java module edge | Requires a separate integration contract |
| Gradle project dependency | Not identical to an application-module edge | One Gradle project can contain multiple modules |
| Bean cycle in Spring `ApplicationContext` | Different concept | Can happen without a module-model cycle, and vice versa |

**Important:** a cycle does not require two services to call each other at runtime. Simply having `inventory` reference an `orders` type while `orders` already uses `inventory` gives the dependency model a reverse edge.

Longer cycles are also invalid: `orders → inventory → catalog → orders`. Never restrict checks to direct module pairs; a cycle is any closed path across the entire graph.

`@ApplicationModule(allowedDependencies = "inventory")` on `orders` only restricts **targets that `orders` may depend on**. It **does not make a cycle valid**. Even if every individual edge is listed as "allowed", a cyclic graph still violates the acyclic rule.

## 3. Building a Valid Java Example: One-Way `orders → inventory` Only

Examples use Java 17+, Spring Boot, and compatible Spring Modulith. Files below are **lesson samples**, not additions to the current task's repository.

Root application:

```java
// src/main/java/com/example/shop/ShopApplication.java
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

Public API of the `inventory` module:

```java
// src/main/java/com/example/shop/inventory/StockAvailability.java
package com.example.shop.inventory;

public interface StockAvailability {
    boolean available(String sku);
}
```

Implementation inside `inventory.internal`:

```java
// src/main/java/com/example/shop/inventory/internal/
// InMemoryStockAvailability.java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.StockAvailability;
import java.util.Set;
import org.springframework.stereotype.Service;

@Service
class InMemoryStockAvailability implements StockAvailability {

    private final Set<String> availableSkus =
        Set.of("SKU-1", "SKU-2");

    @Override
    public boolean available(String sku) {
        return sku != null
            && availableSkus.contains(sku);
    }
}
```

Public domain event of `orders`:

```java
// src/main/java/com/example/shop/orders/OrderAccepted.java
package com.example.shop.orders;

public record OrderAccepted(String orderId, String sku) {
}
```

The `orders` service imports only `inventory`'s API:

```java
// src/main/java/com/example/shop/orders/
// OrderAcceptanceService.java
package com.example.shop.orders;

import com.example.shop.inventory.StockAvailability;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderAcceptanceService {

    private final StockAvailability inventory;
    private final ApplicationEventPublisher events;

    public OrderAcceptanceService(
            StockAvailability inventory,
            ApplicationEventPublisher events) {
        this.inventory = inventory;
        this.events = events;
    }

    public boolean accept(String orderId, String sku) {
        if (orderId == null || orderId.isBlank()
                || sku == null || sku.isBlank()) {
            throw new IllegalArgumentException(
                "Invalid order identity or SKU");
        }

        if (!inventory.available(sku)) {
            return false;
        }

        events.publishEvent(new OrderAccepted(orderId, sku));
        return true;
    }
}
```

Declare the caller module may only depend on `inventory`:

```java
// src/main/java/com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.orders;
```

**Current graph:**

```text
orders ── StockAvailability ──> inventory
inventory ── internal implementation ──> (no orders)
```

What the sample service promises: valid and in-stock SKUs emit `OrderAccepted` within the Spring context; out-of-stock SKUs return `false` without publishing events. This is **not a complete production ordering system**: there are no transactions, atomic stock reservations, database commits, idempotency, or brokers yet. This lesson checks **package/module dependency graph cycles**, not those runtime guarantees.

### Warning About `internal`

`InMemoryStockAvailability` does not become a public module API merely because it has `@Service`. It is a package-private implementation under `inventory.internal`. `orders` imports only `inventory.StockAvailability`, respecting module boundaries.

## 4. JUnit Quality Gate: Pure-Architecture `ApplicationModules.verify()`

Write a test class in the root package, **without** `@SpringBootTest` or `@ApplicationModuleTest`.

```java
// src/test/java/com/example/shop/ModuleCycleTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleCycleTest {

    @Test
    void applicationModulesMustRemainAcyclic() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` is the architectural check provided by Spring Modulith. It inspects the graph and dependency boundary rules, including **dependency cycles** as recognized by the library. Besides cycles, it can turn red on public/internal or `allowedDependencies` violations—all architectural bugs to fix, never excuses to drop the test.

To ensure a "cycle" diagnosis is accurate when the test fails, read the reported dependency details rather than assuming from a generic `AssertionError` line.

### Why Not Boot a Spring Context?

```java
// UNNECESSARY for this architecture gate:
@SpringBootTest
class ModuleCycleTest {
    // ...
}
```

The real test above needs only the class/package model and the JUnit runner. It starts no DataSource, Kafka, web server, or producer beans. That makes the gate easy to place in an **early, fast lane** of CI.

### A Separate Module Behavior Test When Needed

In `orders`, verify behavior with `@ApplicationModuleTest`, mocking only the **cross-module** collaborator:

```java
// src/test/java/com/example/shop/orders/
// OrderAcceptanceModuleTest.java
package com.example.shop.orders;

import com.example.shop.inventory.StockAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;

@ApplicationModuleTest
class OrderAcceptanceModuleTest {

    @Autowired
    OrderAcceptanceService orders;

    @MockitoBean
    StockAvailability inventory;

    @Test
    void acceptedOrderPublishesEvent(PublishedEvents events) {
        given(inventory.available("SKU-1")).willReturn(true);

        assertThat(orders.accept("ORD-1", "SKU-1")).isTrue();

        assertThat(events.ofType(OrderAccepted.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId()).isEqualTo("ORD-1");
                assertThat(event.sku()).isEqualTo("SKU-1");
            });
    }

    @Test
    void unavailableSkuDoesNotPublish(PublishedEvents events) {
        given(inventory.available("SKU-X")).willReturn(false);

        assertThat(orders.accept("ORD-2", "SKU-X"))
            .isFalse();

        assertThat(events.ofType(OrderAccepted.class))
            .isEmpty();
    }
}
```

`@MockitoBean` requires Spring Framework 6.2+ with compatible Spring Boot/Spring Modulith; older stacks may need `@MockBean`. **Module behavior tests do not replace `ModuleCycleTest`**: Mockito can make the caller pass even when a cycle exists in another class. Conversely, an acyclic graph does not yet prove event payloads are right.

## 5. Negative Drill: Intentionally Creating a Compilable Cycle

To prove the gate has teeth, run this on a **temporary non-merge branch**. Keep the `orders → inventory` code from section 3, and add the following class under `src/main/java`:

```java
// COUNTER-EXAMPLE — ADD ONLY ON TEST BRANCH.
// src/main/java/com/example/shop/inventory/internal/
// BadOrderDependency.java
package com.example.shop.inventory.internal;

import com.example.shop.orders.OrderAccepted;

final class BadOrderDependency {

    boolean shouldAudit(OrderAccepted event) {
        return event != null
            && !event.orderId().isBlank();
    }
}
```

In Java, this class uses an accessible `public record`. It injects no beans and doesn't need Spring to instantiate it. Yet it introduces a **static dependency from `inventory` to `orders`**, while `orders` already imports `inventory.StockAvailability`.

```mermaid
flowchart LR
    O["orders"] -->|"StockAvailability"| I["inventory"]
    I -->|"OrderAccepted"| O
```

Run **in the demo project containing the sample code**:

```bash
# Direct test run before adding a dedicated Gradle task.
./gradlew --no-daemon test \
  --tests com.example.shop.ModuleCycleTest
```

Record these outcomes:

1. **Java compiles successfully** in this example because the import is legal Java.
2. JUnit `ModuleCycleTest` actually executes, not skipped.
3. `ApplicationModules.verify()` **FAILS** reporting the closed `orders ↔ inventory` dependency loop.
4. The Gradle test task returns a non-zero exit code.
5. Delete/revert `BadOrderDependency` → re-run → PASSES.

Do not narrow `ApplicationModules.of(ShopApplication.class)` to a smaller root package to "fix" the error; do not add `@Disabled`, use `-x test`, or drop the class from test selection.

### Why Is This a Good Negative Architecture Test?

- **Does not rely on Spring bean wiring:** detects cycles even before runtime errors happen.
- **No confusion with compile errors:** code is valid Java.
- **No confusion with allowlist errors:** even though `orders` may depend on `inventory`, the reverse edge forms a loop.
- **Clean path back to PASS:** revert the class referencing `OrderAccepted`.
- **Runs ahead of all Testcontainers/database integrations.**

### What If It Fails for Another Reason?

The demo must start from a `ModuleCycleTest` PASS baseline. If it already fails initially due to another cycle, fix the baseline graph before drawing conclusions from this mutation. Never read just class names in a stack trace and label it "cycle" if `verify()` actually reported an internal API violation.

## 6. Breaking Cycles Properly: Pick One Direction Instead of Masking the Rule

Never solve a dependency cycle by marking both directions as "allowed". **Acyclicity** is a graph-wide property, distinct from whether each individual edge appears in `allowedDependencies`.

There are two strategies with different business semantics.

### Option A — Keep Synchronous `orders → inventory` Calls

If business rules require `orders` to **check stock immediately** before accepting an order, keep `StockAvailability` in `inventory`. Remove `inventory`'s import of `orders.OrderAccepted` and pass needed data via `inventory`'s own API if additional operations are truly needed.

Example expanding inventory's API:

```java
// src/main/java/com/example/shop/inventory/StockReservations.java
package com.example.shop.inventory;

public interface StockReservations {

    /**
     * Business command: reserve by orderId and SKU.
     * May require separate idempotency/transactions in production.
     */
    boolean reserve(String orderId, String sku);
}
```

`orders` calls `StockReservations.reserve(...)`; `inventory.internal`'s implementation acts on `String orderId`, **without importing any Java type from `orders`**. The graph stays one-way: `orders → inventory`.

**Trade-off:** synchronous calls introduce temporal/availability coupling, which can be a valid business requirement. If `reserve` has side effects, contracts for idempotency, concurrency, and transactions are required; the architecture gate doesn't test those automatically.

### Option B — When `inventory` Truly Reacts to `orders` Events

If `inventory` is designed as a consumer of `OrderRequested`, you can pick the reverse compile-time direction: **`inventory → orders`**, with `orders` importing no inventory types. `orders` publishes an event from its API:

```java
// src/main/java/com/example/shop/orders/OrderRequested.java
package com.example.shop.orders;

public record OrderRequested(
    String orderId, String sku) {
}
```

```java
// src/main/java/com/example/shop/orders/OrderRequestService.java
package com.example.shop.orders;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderRequestService {

    private final ApplicationEventPublisher events;

    public OrderRequestService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void request(String orderId, String sku) {
        if (orderId == null || orderId.isBlank()
                || sku == null || sku.isBlank()) {
            throw new IllegalArgumentException();
        }
        events.publishEvent(new OrderRequested(orderId, sku));
    }
}
```

`inventory` listens to that public Java event:

```java
// src/main/java/com/example/shop/inventory/internal/
// OrderRequestListener.java
package com.example.shop.inventory.internal;

import com.example.shop.orders.OrderRequested;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderRequestListener {

    @EventListener
    void on(OrderRequested event) {
        // Delegate to internal inventory policy/port.
        // Never import OrderAcceptanceService to call back.
    }
}
```

**To truly reverse the graph, you must also remove `OrderAcceptanceService → StockAvailability` from Option A**, rather than keeping both services side-by-side and expecting events to break the cycle automatically. In Design B, `orders` no longer imports inventory APIs; `inventory` imports `orders.OrderRequested` and the graph points strictly `inventory → orders`. Metadata in `orders/package-info.java` should also drop the no-longer-needed `inventory` permission to avoid widening future dependency allowance.

**Important trade-off:** `OrderRequestService.request(...)` only publishes a request; **it does not confirm stock was reserved**. `@EventListener` illustrates in-JVM handling; if you need post-commit, async, durability, or retries, pick `@ApplicationModuleListener`/transactional event publication per your version and test transactions/recovery separately. Never swap synchronous calls for events while implicitly keeping the promise "stock was verified before returning the response".

### When Is a Third Orchestrating Module Needed?

If `orders` and `inventory` **both need coordination without importing each other**, orchestration can move into a higher-level `checkout` module:

```text
        checkout
        /      \
       v        v
    orders   inventory
```

`checkout` depends on the public APIs of both; `orders` and `inventory` have no dependency on each other. This fits when the workflow truly has a new owner, though you shouldn't invent a third module merely to hide a cycle: define transaction boundaries, state transitions, and orchestration ownership explicitly.

### Selection Rule

**Keep one clear direction and re-run `ApplicationModules.verify()`.** If business semantics force bidirectional communication, redistribute responsibilities rather than modifying tests to allow loops.

## 7. Dedicated Gradle Task: Fast Cycle Gate That Fails on Zero Tests

A quality gate is hard to sustain if developers must run an entire long DB/Kafka suite just to catch cycles. In a **Groovy DSL** Gradle project using the Java plugin/Spring Boot, create a dedicated task targeting `ModuleCycleTest`:

```groovy
// build.gradle — add to the project containing ShopApplication.

tasks.register('moduleCycleTest', Test) {
    group = 'verification'
    description =
        'Fail the build on Spring Modulith dependency cycles'

    dependsOn tasks.named('testClasses')

    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform()

    filter {
        includeTestsMatching(
            'com.example.shop.ModuleCycleTest')
        failOnNoMatchingTests = true
    }

    reports {
        junitXml.required = true
        html.required = true
    }
}

tasks.named('check') {
    dependsOn tasks.named('moduleCycleTest')
}
```

Run in the demo project:

```bash
./gradlew --no-daemon moduleCycleTest
```

When the test is selected properly, Gradle runs `ApplicationModules.of(...).verify()` **without** bootstrapping a full application context. The task still compiles tests and builds the classpath, yet never spins up Testcontainers/Kafka just to analyze the graph.

### Distinguishing Gradle Task Outcomes

| Task Outcome | Acceptable? | Reason |
| --- | --- | --- |
| `SUCCESS`, report shows executed non-skipped test | Yes | Evidence `verify()` ran |
| `FAILED` due to cycle | No | Gate policy working properly |
| `FAILED` due to filter mismatch | No | `failOnNoMatchingTests=true` blocks "0 tests" |
| `SKIPPED` due to `enabled=false` or `onlyIf` | No | Verification never ran |
| Report shows only `skipped=1` from `@Disabled` | No | Task can look green even while check is disabled |
| `UP-TO-DATE`/`FROM-CACHE` | Conditional | Acceptable only if cache inputs/results are valid and report/evidence exists |
| `FAILED` due to compile/dependency error | No | Block merge; classify cause rather than labeling it a cycle |

**Never mix cycle verification and Spring-context module tests into the same class.** Doing so keeps the architecture gate fast, failures easy to classify, and CI able to run it before heavy integration tests.

### Should the Default Test Suite Still Re-Run `ModuleCycleTest`?

You can let default `test` run this class too; cost is typically small. If your organization chooses to run it exclusively via `moduleCycleTest`, ensure workflows and `check` always depend on that task alongside an independent required check. Never exclude the test from every lane just to shave a few seconds.

## 8. GitHub Actions Required Gate: Never Let Cycles Slip Past

Sample workflow with two jobs: architecture runs first, module/integration runs afterward. Use a required job named **Dependency cycle gate** to protect pull requests.

```yaml
# Example: .github/workflows/modulith-cycles.yml
name: Modulith dependency cycle gate

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  dependency-cycle:
    name: Dependency cycle gate
    runs-on: ubuntu-latest
    timeout-minutes: 15

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - uses: gradle/actions/setup-gradle@v4

      - name: Verify module graph
        run: >
          ./gradlew --no-daemon --console=plain
          moduleCycleTest

      - name: Assert a cycle test really executed
        shell: bash
        run: |
          report="build/test-results/moduleCycleTest/TEST-com.example.shop.ModuleCycleTest.xml"
          test -s "$report"
          grep -Eq 'tests="[1-9][0-9]*"' "$report"
          grep -q 'skipped="0"' "$report"

      - name: Publish failure evidence
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: modulith-cycle-test-report
          path: |
            build/test-results/moduleCycleTest/
            build/reports/tests/moduleCycleTest/
          if-no-files-found: warn
          retention-days: 7

  module-tests:
    name: Modulith behavior tests
    needs: dependency-cycle
    runs-on: ubuntu-latest
    timeout-minutes: 40

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - uses: gradle/actions/setup-gradle@v4

      - name: Run JUnit/module tests
        run: ./gradlew --no-daemon --console=plain test
```

### Why Is This Job a Genuine Gate?

1. `moduleCycleTest` runs before the heavy lane. Cycle fails → job fails → `module-tests` with `needs` does not execute in the example workflow.
2. No `continue-on-error: true` on architecture tests.
3. Gradle filter enforces finding `ModuleCycleTest`.
4. The evidence step requires JUnit XML present, `tests>0`, `skipped=0` to catch disabled tests.
5. XML/HTML reports upload even when Gradle fails.
6. No `paths:` filter that could let edits to `package-info.java`, build scripts, or module sources skip triggering the gate.
7. `actions/checkout@v4`, `setup-java@v4`, and `setup-gradle@v4` are illustrative; organizations may pin full commit SHAs per supply-chain policy.

**Limitation of the grep step:** it fits the **single-class** JUnit XML format in this demo and standard Gradle report layouts. With multiple classes/methods or custom reports, use a reliable XML parser aggregating counts instead of grep, ensuring `failures/errors=0` if separated from Gradle failure handling. This workflow relies on Gradle's exit code to fail when JUnit tests fail.

### One More Step Outside YAML: Branch Protection

The repository owner must mark **Dependency cycle gate** as a **required status check** in branch rulesets/protection for protected branches. With only workflow YAML and no required check, PRs can still be merged while tests are red depending on repository permissions and policy.

Never use `if: false`, `@Disabled`, or `-x moduleCycleTest` to "fix" the build. To test performance, measure compilation and verification separately; never lower architectural checks.

## 9. Verifying the Gate's Own Quality via Controlled Experiments

Before trusting CI to block dependency cycles, run **negative drills** on a test pull request and then revert. Do not edit real files of this assignment for testing; this is a practice guide for the demo project.

| Experiment | Intentional Change | Mandatory Evidence |
| --- | --- | --- |
| **Green baseline** | No `orders ↔ inventory` loop | `ModuleCycleTest` PASSES, report shows executed test |
| **Direct cycle** | Add `BadOrderDependency` from section 5 | Compile PASSES, `verify()` FAILS, required check red |
| **Long cycle** | Add edge forming `orders → inventory → catalog → orders` in 3-module demo | `verify()` FAILS, identifies loop path |
| **Valid refactor** | Remove reverse import; keep one direction | `verify()` PASSES again |
| **Test renamed** | Rename `ModuleCycleTest` without updating filter | Gradle FAILS on no match |
| **Test disabled** | Add `@Disabled` to `applicationModulesMustRemainAcyclic` | XML shows skipped, evidence step FAILS |
| **Task disabled** | Temporarily set `enabled=false` on `moduleCycleTest` | No execution evidence; CI FAILS |
| **Behavior changed without graph change** | E.g., `accept(...)` returns wrong boolean | Cycle gate may PASS; behavior test must catch it |
| **Slow infrastructure** | DB/Kafka integration takes long | Cycle gate still runs independently; never skipped for slowness |

### When a Cycle Is Reported, in What Order Should You Read the Error?

1. Verify **the `ModuleCycleTest` test actually ran**.
2. Read the failure detailing which application modules participate in the cycle; trace the loop.
3. For each edge, identify **which type/import/method/annotation** creates the dependency.
4. Distinguish a **true cycle** from other public/internal/allowed-dependency errors in `verify()`.
5. Identify the owner of the misplaced responsibility. Which module needs the API, and which should only react to an event?
6. Choose to keep one dependency direction, reverse it semantically, or extract orchestration.
7. Re-run the architecture gate; then run relevant `@ApplicationModuleTest`/integration tests to prove **behavior wasn't broken during refactoring**.

### Wrong Reactions When the Gate Turns Red

- **"Increase retries to 3."** Static cycles don't vanish by re-running the same source.
- **"Run `-x test` to go faster."** Build success does not prove architecture was verified.
- **"Edit `allowedDependencies` to permit both directions."** Doesn't eliminate the cycle.
- **"Move the class to another package so the verifier misses it."** Hides the issue and breaks ownership; only move when package/module placement is genuinely right.
- **"Mocking the bean in `@ApplicationModuleTest` fixes it."** Mocks may resolve behavior-test context wiring, yet never erase the compile-time edge.
- **"Convert every call into an event."** If the producer still imports consumer types, or the consumer takes an event while the producer still calls the consumer directly, the graph remains cyclic.

## 10. Checklist, Exercises, and Definition of Done

### Checklist for Pull Requests Modifying Dependencies

- [ ] Identify module owners and dependency graph before/after refactoring.
- [ ] Don't rely on Java compilation alone; run `ApplicationModules.verify()`.
- [ ] Check both two-module cycles and multi-module loops.
- [ ] `orders` imports only `inventory`'s public API when choosing synchronous calls.
- [ ] Never use `catalog.internal`/`inventory.internal` as a cross-module API.
- [ ] `allowedDependencies` is never used as a "cycle exemption".
- [ ] JUnit `ModuleCycleTest` exists without bootstrapping unnecessary Spring contexts.
- [ ] Gradle `moduleCycleTest` selects the right class with `failOnNoMatchingTests=true`.
- [ ] `check` never drops `moduleCycleTest`; CI never uses `-x` or `enabled=false`.
- [ ] JUnit report exists, test count > 0, and skipped = 0.
- [ ] GitHub required check **Dependency cycle gate** is enabled on protected branches.
- [ ] Intentionally created a cycle, observed the red gate, and reverted.
- [ ] After breaking the cycle, ran module behavior/event tests to ensure business logic remains intact.
- [ ] If switching synchronous to asynchronous, reviewed transactions/eventual consistency.
- [ ] Architecture gate was not demoted to nightly-only just because integration suites are slow.
- [ ] Clear owner assigned when CI flags a dependency graph violation.

### Exercise A — Identifying Which Edge Causes a Cycle

Given the graph:

```text
checkout  → orders
checkout  → inventory
inventory → catalog
catalog   → orders
```

**Question:** is there a cycle?  
**Answer:** **No**, because `orders` has no edge leading back to `checkout`, `inventory`, or `catalog`; branches converging onto `orders` remain a DAG without an extra edge. A node having multiple incoming dependencies does not make a cycle by itself.

What if `orders → inventory` is added?  
**Answer:** cycle `orders → inventory → catalog → orders`. `ApplicationModules.verify()` must fail when those edges appear in the verified model.

### Exercise B — Reviewing a Flawed "Optimization" Patch

```groovy
// COUNTER-EXAMPLE
tasks.named('moduleCycleTest') {
    enabled = false
}
```

**Question:** why can `./gradlew check` pass green while still being unsafe?  
**Answer:** the task is disabled; Gradle's dependency graph may still include it, yet verification never executes. Remove this config, preserve the required CI check, and verify JUnit evidence.

### Exercise C — Fixing a Cyclic Event Design

`orders` calls `inventory.StockAvailability` and `inventory` listens to `orders.OrderAccepted`. Choose and explain:

- Keep synchronous calls and remove the reverse event import in `inventory`.
- Drop synchronous calls, let `inventory` react to an event from `orders`, and design an eventual consistency workflow.
- Lift orchestration into a third module if it represents a valid business responsibility.

**Grading requirement:** the post-fix graph must be acyclic; `ModuleCycleTest` PASSES; behavioral tests prove user-visible semantics under the chosen design. Turning JUnit green merely by disabling the verifier does not count as complete.

### Definition of Done

A quality gate for dependency cycles is accepted when:

1. **Clear graph and rules:** all relevant application modules sit inside verification scope.
2. **Automated check:** `ApplicationModules.of(ShopApplication.class).verify()` executes in JUnit.
3. **Negative proof:** adding a cyclic reverse import makes both the test and required CI check FAIL.
4. **Zero silent skips:** renamed tests/`@Disabled`/disabled tasks are all caught.
5. **Architecturally sound fixes:** one dependency direction is removed while still re-verifying behavior.
6. **Early and mandatory CI execution:** never waits until heavy integration suites finish to discover a broken graph.

**Remember:** a dependency cycle is an **architectural defect**, not something curable via mocks, retries, or dropping tests. With Spring Modulith, `ApplicationModules.verify()` acts as the module-graph gate; `@ApplicationModuleTest` protects behavior after refactoring; Gradle/GitHub Actions guarantee the check actually runs and blocks merges. A sound quality gate must **turn red when the graph has cycles, turn green when cycles are eliminated, and never turn falsely green merely because tests were skipped**.
