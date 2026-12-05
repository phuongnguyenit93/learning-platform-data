# Wiring verify into the Build Once the Module Model Stabilizes

In the **Refactoring an existing app** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**, a decisive step when migrating a legacy Spring Boot application to Spring Modulith is turning **module boundary verification** into a mandatory build gate. Once packages are organized, public APIs are defined, and dependency rules are agreed upon, `ApplicationModules.verify()` must run automatically on every change. If boundaries are breached, the build and CI quality gate must fail before code can be merged.

The goal is not just adding a single test method: you must pick **when the model is stable enough**, hook the test cleanly into the build lifecycle, prove the test actually executes, govern legacy exceptions, and pair verification with `@ApplicationModuleTest`, event tests, DB tests, and integration tests to prevent behavioral regressions. Examples use Java 17+, JUnit Jupiter, Spring Boot 3.x, and Spring Modulith; package names assume `com.example.shop` with `orders` and `inventory` modules.

## 1. Define criteria for a "stable module model"

**Stable** does not mean the architecture can never change again. It means the team has agreed clearly enough on boundaries so that every violation is a reliable signal rather than noise from temporary package splits.

| Entry criterion | Questions you must answer | Evidence to keep in the PR |
| --- | --- | --- |
| Module detection root | Which package holds the Spring Boot application class? Which packages are recognized as application modules? | Reviewed package tree and model inspection output |
| Business ownership | Who owns orders, inventory, data, and transactions? | Module diagram and core use cases |
| Public APIs | Which types and contracts may other modules call? | List of public façades, events, and interfaces |
| Allowed dependencies | May `orders` depend on `inventory` or other modules? | `allowedDependencies` rules and rationale |
| Sync/async communication | When to call APIs vs. publish/consume events? | Event, transaction, and error contracts |
| Unresolved legacy debt | What cycles, internal accesses, or shared DB links still exist? | Architectural debt log with owners |
| Canonical behavior scenarios | Which outcomes must survive refactoring? | Acceptance tests for critical paths |

Simple example:

~~~text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java         # Public API of orders module
│   └── internal
│       └── OrderJpaRepository.java
└── inventory
    ├── StockAvailability.java   # Public API of inventory module
    └── internal
        └── StockJpaRepository.java
~~~

In the default package model, direct packages under root are detected as application modules; sub-packages like `inventory.internal` are implementation details unless exposed via a named interface. Never assume "any `public` Java class is module API": API scope in Spring Modulith depends on package placement and module configuration.

**Preconditions to enable a mandatory gate:** the model has been reviewed, no violation is treated as "temporarily accepted without a plan," and the ruleset is identical between developer machines and CI. If legitimate legacy violations still await migration, use a time-boxed observation phase before making the gate blocking; never weaken rules just to get a green build.

## 2. Turn architectural rules into an executable test contract

Spring Modulith constructs an application modules model from the application root and analyzes inter-module dependencies. Structural verification catches cases such as **dependency cycles** or **references bypassing published APIs**, while enforcing any declared dependency restrictions.

| Rule | Example violation | Proper fix |
| --- | --- | --- |
| Avoid dependency cycles | `orders → inventory → orders` | Split API/ownership or use events with clear dependency direction |
| Use only another module's API | `orders` depends on `inventory.internal.StockJpaRepository` | Use façade/interface published by `inventory` |
| Respect `allowedDependencies` | `orders` directly calls an unlisted module | Adjust design or update rules after architecture review |
| Never inflate APIs arbitrarily | Move all of `internal` to module root to pass tests | Expose only genuinely required contracts |

Key point: `verify()` checks **relationships observable at the Java structural level**; it does not verify database isolation, whether events execute after commit, or whether a use case's business outcome is accurate. Hence, maintain separate behavioral regression tests.

Create an architecture test class in the root package:

~~~java
// src/test/java/com/example/shop/ModuleArchitectureTests.java
package com.example.shop;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    @Tag("architecture")
    void preservesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This is a **JUnit Jupiter test**, so the build fails whenever verification throws an error—provided the test task is configured and genuinely executes this class. The test does not need to start a full Spring application context; architectural analysis runs against `ShopApplication`'s module model. Adjust package layout and `ShopApplication` name to your real application.

## 3. Harden APIs and dependency rules before locking the build

Suppose `orders` is allowed to ask `inventory` about reservation capacity without knowing how `inventory` accesses the database. Publish the contract in `inventory`'s API package:

~~~java
// src/main/java/com/example/shop/inventory/StockAvailability.java
package com.example.shop.inventory;

public interface StockAvailability {
    boolean canReserve(String sku, int quantity);
}
~~~

`orders` consumes that contract via constructor injection:

~~~java
// src/main/java/com/example/shop/orders/OrderReservationService.java
package com.example.shop.orders;

import com.example.shop.inventory.StockAvailability;
import org.springframework.stereotype.Service;

@Service
public class OrderReservationService {

    private final StockAvailability availability;

    public OrderReservationService(StockAvailability availability) {
        this.availability = availability;
    }

    public boolean reserveAllowed(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        return availability.canReserve(sku, quantity);
    }
}
~~~

Assume `inventory` registers a bean implementing `StockAvailability`. If the team decides `orders` may only depend on `inventory`, declare the boundary in `src/main/java/com/example/shop/orders/package-info.java`:

~~~java
@ApplicationModule(allowedDependencies = "inventory")
package com.example.shop.orders;

import org.springframework.modulith.ApplicationModule;
~~~

`allowedDependencies` restricts which **target modules** may be referenced; it **does not** expose types inside `inventory.internal`. To intentionally expose a sub-package to other modules, Spring Modulith provides **named interfaces**:

~~~java
// src/main/java/com/example/shop/inventory/spi/package-info.java
@NamedInterface("reservation")
package com.example.shop.inventory.spi;

import org.springframework.modulith.NamedInterface;
~~~

When public types live in `inventory.spi` and the team wants `orders` restricted strictly to that named interface, declare `@ApplicationModule(allowedDependencies = "inventory::reservation")` in `orders/package-info.java`. This is an **alternative** to declaring `"inventory"` above, useful when multiple interfaces/API groups must limit visibility precisely; avoid placing two conflicting declarations on the same package. Keep public APIs small, stable, and independent of underlying repository types.

## 4. Ensure JUnit and test dependencies are present in the project

The test in section 2 only runs if the test framework, engine, and Spring Modulith test dependency are on the test classpath. With **Gradle Groovy DSL** and Spring Boot dependency management configured, you can use:

~~~groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
~~~

This example assumes the project already imports the **Spring Modulith BOM** or equivalent version management. If not, configure version management consistent with your Spring Boot version rather than letting the build guess dependency versions. Next, verify the JUnit test class name and that the test engine discovers the method:

~~~text
ModuleArchitectureTests
  preservesModuleBoundaries()
~~~

A syntactically valid test skipped due to a wrong package, a JUnit 4 runner, or test filters is a **toothless gate**. Never accept `BUILD SUCCESSFUL` as sufficient proof without inspecting the test name, executed test count, and verification outcome in reports.

With Maven, declare the matching test dependency and confirm Surefire supports JUnit Jupiter:

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

Classes ending in `Tests` are matched by modern Maven Surefire's default naming patterns. In a standard Maven build, `mvn -B verify` runs the test phase before the verify phase. If your project customizes includes/excludes or profiles, verify `ModuleArchitectureTests` is never skipped. Do not rely on developers remembering a separate manual command.

## 5. Hook `verify` into Gradle's `check` lifecycle

Two valid setups exist. **Simple option**: place `ModuleArchitectureTests` in the `test` source set, run JUnit Platform, and let `check` (from the Java plugin) depend on `test`. Minimal configuration:

~~~groovy
tasks.named('test', Test) {
    useJUnitPlatform()
}

// With the Java plugin: check already depends on test by default.
// CI runs: ./gradlew clean check
~~~

For large suites, you can register a **dedicated task** so architecture checks run fast and report independently. Use JUnit tags to avoid executing the same test twice:

~~~groovy
// build.gradle in the project containing ShopApplication
tasks.named('test', Test) {
    useJUnitPlatform {
        excludeTags 'architecture'
    }
}

tasks.register('architectureTest', Test) {
    group = 'verification'
    description = 'Verify Spring Modulith boundaries'
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform {
        includeTags 'architecture'
    }
}

tasks.named('check') {
    dependsOn tasks.named('architectureTest')
}
~~~

This snippet assumes the **Java plugin** is applied (providing `sourceSets.test`) and `ModuleArchitectureTests` carries `@Tag("architecture")`. With this setup:

- `test` runs regular tests while excluding the `architecture` tag.
- `architectureTest` runs tests tagged `architecture`, sharing compiled test classes from the `test` source set.
- `check` pulls in both regular tests and architecture tests (via the Java plugin's default dependency and `dependsOn`).

You can run `./gradlew architectureTest` to inspect the architecture gate alone, or `./gradlew clean check` for the whole suite. In multi-project Gradle builds, register the task in **the exact subproject containing the app and tests**, e.g., `:shop-app:check`; configuring only the root project without applying to the test subproject will not create the expected gate.

## 6. Integrate into CI and grant the gate merge-blocking authority

Local builds and CI must run **the same command, test set, and ruleset**. Example GitHub Actions job when `gradlew` exists in the repository:

~~~yaml
name: Verify application modules
on: [push, pull_request]

jobs:
  module-verification:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - uses: gradle/actions/setup-gradle@v4
      - name: Build, architecture and regression tests
        run: ./gradlew --no-daemon clean check
~~~

This is an illustrative configuration—it does not imply your real repository uses GitHub Actions, Gradle, or JDK 21. In any CI system, the core requirements are:

1. **Triggers** cover protected branches and PRs.
2. **Tasks** run from the exact project containing the architecture test.
3. Non-zero **exit codes** fail the job, and the job is marked a required status check to block merges.
4. **JUnit/Gradle reports** show `preservesModuleBoundaries` actually executed.
5. Error-suppressing flags like `continue-on-error` or `-x architectureTest` are never enabled in mandatory pipelines.

With Maven, apply the same logic via `mvn -B verify`, verifying Surefire reports and required-check status. Adding a workflow file without marking the status check required can let PRs merge even when CI turns red, depending on repository rules.

## 7. Prove the gate catches violations via a negative control

After setup, perform a **negative control** on a temporary branch (never commit intentional violations to `main`). Pick a `public` type in `com.example.shop.inventory.internal`; add a real reference from `orders` to that type, such as a field of the internal type:

~~~java
// INTENTIONALLY WRONG snippet, only to test the gate and remove afterward
package com.example.shop.orders;

import com.example.shop.inventory.internal.StockJpaRepository;

final class BoundaryCanary {
    private StockJpaRepository forbiddenDependency;
}
~~~

This assumes `StockJpaRepository` has `public` visibility so Java allows the field reference. Declare a real field so the dependency appears in bytecode; **an unused `import` statement** can be stripped by the compiler and is not a reliable test.

Confirm the expected sequence of outcomes:

~~~text
Before injecting violation:
  architectureTest = PASS
  check            = PASS

Inject field depending on inventory.internal:
  architectureTest = FAIL (module boundary violation)
  check            = FAIL
  CI required job  = FAIL (PR blocked)

Remove intentional violation:
  architectureTest = PASS
  check            = PASS
~~~

If the code compiles and tests stay green, trace root causes: wrong root package, `inventory.internal` accidentally exposed, test missed by JUnit tag, task unwired from `check`, or pipeline executing a different subproject. If the field fails to compile, that is Java package-private accessibility—not proof that `ApplicationModules.verify()` caught the boundary breach. Save logs and test names as gate-verification evidence.

Beyond internal access, you can also inject a cycle or a dependency outside `allowedDependencies`. Test one violation at a time to identify which rule blocks the build; remove the canary cleanly afterward.

## 8. Pair with `@ApplicationModuleTest` to protect post-refactoring behavior

An architecture gate proves dependency direction is valid, not that module behavior stays right. After migrating `orders` from an internal repository to `inventory`'s API, verify application contracts at two levels: domain/service tests inside the module, and integration tests for cross-module effects.

Example service in `orders` publishing an event on confirmation under the rule that stock must be reserved first:

~~~java
// src/main/java/com/example/shop/orders/OrderConfirmed.java
package com.example.shop.orders;

import java.util.UUID;

public record OrderConfirmed(UUID orderId) {
}
~~~

~~~java
// src/main/java/com/example/shop/orders/OrderConfirmation.java
package com.example.shop.orders;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderConfirmation {

    private final ApplicationEventPublisher events;

    public OrderConfirmation(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void confirm(UUID id, boolean stockReserved) {
        if (!stockReserved) {
            throw new IllegalStateException("Stock reservation required");
        }
        events.publishEvent(new OrderConfirmed(id));
    }
}
~~~

JUnit `@ApplicationModuleTest` placed in the `orders` module package:

~~~java
// src/test/java/com/example/shop/orders/OrderConfirmationTests.java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.event.ApplicationEvents;
import org.springframework.test.context.event.RecordApplicationEvents;

@ApplicationModuleTest
@RecordApplicationEvents
class OrderConfirmationTests {

    @Autowired
    OrderConfirmation confirmation;

    @Autowired
    ApplicationEvents recordedEvents;

    @Test
    void publishesEventWithMatchingOrderId() {
        UUID orderId = UUID.randomUUID();

        confirmation.confirm(orderId, true);

        assertEquals(1L, recordedEvents.stream(OrderConfirmed.class)
                .filter(event -> orderId.equals(event.orderId()))
                .count());
    }

    @Test
    void rejectsConfirmationWithoutReservation() {
        UUID orderId = UUID.randomUUID();

        assertThrows(IllegalStateException.class,
                () -> confirmation.confirm(orderId, false));
        assertEquals(0L, recordedEvents.stream(OrderConfirmed.class)
                .filter(event -> orderId.equals(event.orderId()))
                .count());
    }
}
~~~

This example verifies **the event is published in the test context**; it does not prove consumers succeed, after-commit delivery, persistence, or idempotency. When real flows write to a database and trigger `@TransactionalEventListener(phase = AFTER_COMMIT)` listeners, add real-commit tests inspecting DB/consumer state. For async flows, await observable conditions with a finite timeout; for rolled-back transactions, verify events cause zero erroneous side effects.

When an `@ApplicationModuleTest` needs directly depended-upon modules, consider `@ApplicationModuleTest(mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES)`. Widen scope only with clear justification; overly broad tests slow down regression suites and hide modules that are not truly independent.

## 9. Handle legacy apps with remaining violations without disabling quality gates

In legacy applications, multiple packages cannot always be split in a single PR. Rather than deleting `verify()` or opening every package as API, follow a transparent roadmap:

| Phase | Architectural state | Control mechanism |
| --- | --- | --- |
| A – Observe | Not yet compliant with approved ruleset | Run verification in an analysis job, tracking errors and owners; not yet merge-blocking |
| B – Fix by slices | Resolve one module/dependency edge at a time | Module tests and regression tests guard each migration step |
| C – Clean in locked scope | All in-scope boundaries pass | Enable `verify()` inside `check` and required CI job |
| D – Sustain | Add features or extract new modules | Every PR continues passing the same rules; review API/ruleset diffs |

During phases A–B, any temporary exception requires **an architectural decision, an assignee, and an expiration date**. With named interfaces / `allowedDependencies`, expose only intentional contracts; never widen rules merely to silence warnings. Above all, never claim "module boundaries are protected repo-wide" while the `verify` job is not yet a mandatory check.

During staggered refactoring branches, avoid two pitfalls: teams introducing new violations inside already-cleaned areas, or cleanup PRs breaking untested contracts. Add a "no increase in known violations" check in phase B reviews and finish cleaning before moving to phase C. If automating a partial baseline, use a dedicated, verified reporting/rule mechanism; `ApplicationModules.verify()` itself is a binary pass/fail check, **not an auto-exclusion tool for pre-existing violations**.

## 10. Operate the gate: optimize speed, reliability, and debuggability

Once the required check is active, monitor metrics that preserve trust in verification:

| Operational metric | Anomaly signal | Action |
| --- | --- | --- |
| Test discovery rate | `architectureTest` runs 0 tests | Check tags, packages, JUnit Platform, test classpath |
| Architecture task duration | Jumps sharply across releases | Inspect test task config, CI runner cache, analyzed module count |
| Real violation failure rate | Same error recurs repeatedly | Clarify contracts and improve PR feedback |
| Test flakiness | Re-running same commit flips outcome | Isolate environment, DB, or async causes; never silently skip |
| Bugs escaping despite passing architecture | Broken DB/event/transaction behavior | Add contract and integration tests; do not blame `verify()` |
| Ruleset edits | Violations vanish after config change | Review diffs to `allowedDependencies`/named interfaces independently |

Triage build failures in order: **does it compile → did the architecture test run → which dependency edge failed → how did the module model detect it → did a code or rule change cause it**. Never silence failures by removing `@Tag`, deleting tests, passing `-x architectureTest`, or marking a mandatory merge gate "allow failure."

Preserve JUnit XML reports, Gradle/Maven task logs, commit hashes, JDK/Spring Modulith versions, and negative-control evidence. Intentional module model or ruleset changes must review rules and tests together. A good quality gate produces **readable, reproducible feedback**, not just a generic red icon.

## 11. Checklist for wiring verify into the build and practice exercise

Use this checklist in the architecture-locking PR:

- [ ] Root package and application module list confirmed against the actual Spring Modulith model.
- [ ] Public APIs, named interfaces, and `allowedDependencies` reviewed; no internal implementations exposed to bypass rules.
- [ ] `ModuleArchitectureTests` executes `ApplicationModules.of(ShopApplication.class).verify()`.
- [ ] JUnit Platform and test dependencies configured; reports prove the verification method ran.
- [ ] `check` (or Maven `verify` phase) depends on the architecture test in the right subproject.
- [ ] CI runs the exact same command as local, fails on non-zero exit code, and acts as a required merge check.
- [ ] Negative control creates a **real bytecode reference** to an internal package and turns the gate red; removing it restores green.
- [ ] Regression tests protect module contracts; events, DB, transactions, and post-commit listeners have integration tests where relevant.
- [ ] Zero unresolved violations remain inside the mandatory gate scope; temporary exceptions have owners and deadlines.
- [ ] Tests are neither skipped nor quarantined; build reports display test counts and failure causes.
- [ ] Any module model/ruleset changes are reviewed as architectural diffs with corresponding test updates.

**Practice exercise you can run directly on a sample project:**

1. Place `ShopApplication` in `com.example.shop`, create `orders` and `inventory` modules, expose `StockAvailability`, and restrict `orders` to depend only on `inventory`.
2. Add `ModuleArchitectureTests`, configure Gradle `architectureTest` wired into `check`; run the architecture task alone, then run `clean check` and inspect test names in the report.
3. Inject a `BoundaryCanary` field referencing a public type in `inventory.internal`; confirm `architectureTest` fails **due to a boundary violation** and CI blocks merging. Remove the field and re-verify.
4. Add `OrderConfirmationTests` using `@ApplicationModuleTest`, verifying the event fires when stock is reserved and does not fire when rejected. With a real DB/listener, add matching post-commit tests.
5. Simulate an intentional PR modifying a module API; explain what contract/`allowedDependencies` updates are required and why rule changes must be reviewed rather than merely turning the build green.

**Completion criteria:** learners can state when a module model is stable enough to lock with verification; wire `ApplicationModules.verify()` to run automatically in the build/CI; prove the gate catches violations via a negative control; preserve behavior with module/integration tests; and operate the quality gate without weakening architectural boundaries.
