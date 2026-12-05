# Roadmap from Module Discovery to Regression Testing

A Spring Boot application may already be organized into packages like `orders`, `inventory`, and `payments`, yet those parts do not necessarily have sound architectural boundaries. Package names do not guarantee a module depends only on public APIs, avoids dependency cycles, or refrains from reading internal data of another module directly. Conversely, even when `ApplicationModules.verify()` reports success, business logic can still emit wrong events, update databases with broken transactions, or regress after a small change.

Therefore, adopting **Spring Modulith Verification Testing** should be treated as a **continuous verification roadmap**, not a one-off task of adding an annotation and stopping. We move from **module discovery**, **defining and tightening contracts**, **architectural verification**, **module-level behavioral testing**, **event/data/integration testing**, to **enforcing evidence in the CI quality gate**.

This lesson belongs to the **Introduction** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. The goal is to build skills in protecting boundaries with `ApplicationModules` and dependency rules, practicing `@ApplicationModuleTest`, testing events, databases, and integrations, and preventing invalid dependencies and regressions with repeatable checks on every commit.

## 1. What Will You Be Able to Do After This Lesson?

You will be able to:

1. Build a module map starting from the Spring Boot application's root package, and **verify whether that map accurately reflects business ownership**.
2. Classify valid dependencies, dependencies reaching into internal parts, and cyclic dependencies.
3. Declare public APIs, `@NamedInterface`, and `@ApplicationModule(allowedDependencies = ...)` when they accurately express design intent.
4. Write architectural tests using `ApplicationModules.of(...).verify()` and read results without confusing them with business tests.
5. Choose `@ApplicationModuleTest`, `PublishedEvents`, and suitable bootstrap modes to test each module's use cases.
6. Write dedicated tests for consumers, transactions, databases, idempotency, and cross-module flows.
7. Design a **regression suite + CI quality gate** capable of turning red whenever a change introduces an invalid dependency or breaks a stabilized contract.
8. Write a verification conclusion grounded in **real evidence and explicit scope** rather than simply saying "all tests are green."

## 2. The Big Picture: Which Stages Make Up the Roadmap?

```mermaid
flowchart TD
    S0["0. Define scope & risks"] --> S1["1. Discover application modules"]
    S1 --> S2["2. Define APIs, ownership & dependencies"]
    S2 --> S3["3. Verify architecture with verify()"]
    S3 --> Q{"Architecture passes?"}
    Q -->|No| FIX["Triage violations and refactor"]
    FIX --> S3
    Q -->|Yes| S4["4. Unit & @ApplicationModuleTest"]
    S4 --> S5["5. Event, DB, transaction & integration tests"]
    S5 --> S6["6. System/API regression tests"]
    S6 --> S7["7. CI quality gate & evidence traceability"]
    S7 --> CHANGE["Next change / pull request"]
    CHANGE --> S3
```

This is a **sensible priority order**, not a rigid waterfall. For example, during consumer testing you may discover a cyclic dependency and need to revisit design. Once CI is in place, every pull request repeats the required checks.

| Stage | Minimum verifiable output | Sign you should not proceed yet |
|---|---|---|
| 0. Scope definition | List of modules and critical risks to protect | Unclear which use cases are central |
| 1. Discovery | Module map detected from code, reconciled with reality | Business package omitted or misdetected |
| 2. Contracts | Clear public APIs, internal packages, dependency policies, and event contracts | Two modules access each other's repositories unintentionally |
| 3. Architecture | `ApplicationModules.verify()` passes for intended structure | Unresolved dependency cycles or internal imports |
| 4. Module behavior | Module tests with concrete assertions for happy paths and errors | Only checking that context starts |
| 5. Integration | Consumers, transactions, and data verified per risk | Only producer tests exist while claiming full processing |
| 6. System | Key API flows yield observable outcomes | Real endpoint/mapping never tested |
| 7. CI regression | Mandatory checks run on target commit with no unplanned skips | Green pipeline because critical tests did not execute |

## 3. Running Practice Context

Suppose an e-commerce system is built with Spring Boot covering three responsibilities:

- `orders`: accepts order requests;
- `inventory`: receives stock reservation requests;
- `payments`: handles payments, not yet participating in the initial sample flow.

A new application may still have services, controllers, and repositories in shared packages. The goal of the early stage is reorganizing by business domain:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderSubmission.java
│   ├── OrderController.java
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderSubmitted.java
│   └── internal
│       └── OrderRepository.java
├── inventory
│   ├── package-info.java
│   ├── ReservationStatus.java
│   └── internal
│       ├── ReservationRecorder.java
│       └── StockRepository.java
└── payments
    ├── PaymentFacade.java
    └── internal
        └── PaymentRepository.java
```

The example focuses on **organizing and verifying modules**. The `OrderSubmission` code later only emits an event on valid input and **does not persist orders to a database yet**. Hence the event is named `OrderSubmitted`, not evidence of a committed order. The in-memory reservation recording likewise only illustrates consumer reaction, **not a production inventory management solution**.

Stating limitations explicitly is part of verification: tests must never claim to prove more than the code actually performs.

## 4. Stage 0 — Choose Scope and Identify Risks

Before adding libraries or annotations, answer four questions:

1. **Which modules carry business meaning?** For instance `orders`, `inventory`, `payments`.
2. **Which module owns which data and rules?** Inventory decides stock reservation ability; orders owns request status; payments owns transactions.
3. **Which boundaries are easiest to breach?** For instance `orders` importing `inventory.internal.StockRepository`.
4. **Which regressions impact users most?** Receiving an event twice deducting stock twice, or HTTP returning success before reaching the promised state.

You do not need to test every risk to the same depth. Pure calculation modules need no ceremonial database tests; transaction-heavy modules must have matching commit/rollback and concurrency evidence.

Example initial priority table:

| ID | Risk | Impact | Planned evidence |
|---|---|---|---|
| R-01 | `orders` uses `inventory`'s internal repository | Inventory changes break ordering | Architecture verification |
| R-02 | `inventory` depends back on `orders` outside contract | Module graph forms cycles or violates policy | `verify()` and dependency direction review |
| R-03 | `OrderSubmitted` carries wrong quantity | Consumer reserves wrong amount | Producer module test |
| R-04 | Consumer processes duplicate event | Duplicate reservations or overselling | Consumer + DB integration test |
| R-05 | Incorrect commit/rollback | Inconsistent order data | Transaction integration test |
| R-06 | Endpoint fails to reach consumer | User receives wrong response | System/API test |

**Stage exit criterion:** every critical risk has a planned verification type, not just "test later."

## 5. Stage 1 — Discover Application Modules

### 5.1. Identify the Root Package

With **default** detection, Spring Modulith typically treats direct subpackages of the application's root package as application modules. Example entry point:

```java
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

In Section 3's structure, `orders`, `inventory`, and `payments` are candidate modules. Spring Modulith provides mechanisms to customize module detection; if a project uses them, inspect the **actual model** rather than mechanically inferring from folder names.

### 5.2. Inspect the Model from Source Instead of Eyeballing Packages

The `ApplicationModules` API belongs to `org.springframework.modulith.core`. An initial check can look like:

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDiscoveryTests {

    @Test
    void discoversExpectedModules() {
        ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

        assertThat(modules.getModuleByName("orders")).isPresent();
        assertThat(modules.getModuleByName("inventory")).isPresent();
        assertThat(modules.getModuleByName("payments")).isPresent();
    }
}
```

`getModuleByName(...)` verifies that a module with the expected name exists in the constructed model. When applying it, check module query APIs against your project's Spring Modulith version; if the team renames modules or uses custom detection, update the test to reflect that configuration.

**Do not substitute a directory tree snapshot for module discovery.** Package layout is a good starting input, yet **the model the tool actually detects** is what `verify()` checks.

### 5.3. Read Dependencies as a Directed Graph

Suppose `orders.OrderSubmission` calls a public API of `inventory`, yielding **`orders -> inventory`**. If `inventory`'s listener references an event exposed by `orders`, we get **`inventory -> orders`** in source code. Combining both edges can create a cycle.

Dependency **does not equal** runtime data flow: the producer may emit events in direction `orders -> inventory`, while the consumer's type dependency goes in direction `inventory -> orders::events`.

**Stage exit criterion:** you know exactly which modules the tool detects, identify key dependencies, and flag edges needing review.

## 6. Stage 2 — Design APIs and Dependency Policies

### 6.1. Keep Public Surfaces Small and Internals Explicit

Under default configuration, types in an application module's root package form its baseline public API; subpackages such as `inventory.internal` are internal unless explicitly exposed.

For instance, `inventory` wants outsiders to query reservation status without exposing its repository:

```java
package com.acme.shop.inventory;

import java.util.UUID;

public interface ReservationStatus {
    boolean recorded(UUID orderId);
}
```

An implementation can live in `inventory.internal` and change independently. What matters is that consumers rely on **API semantics**, unaware of repository classes, database schemas, or caching strategies.

Java's `public` modifier and an **application module's public API** are not synonymous. A `public` type in `inventory.internal` can still be treated as an internal detail by Spring Modulith.

### 6.2. Expose Event Interfaces with @NamedInterface

To allow `inventory` to consume events from `orders.events` without accessing other internal parts, create `orders/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

Define the event:

```java
package com.acme.shop.orders.events;

import java.util.UUID;

public record OrderSubmitted(
        UUID orderId,
        UUID productId,
        int quantity
) {}
```

An event contract must state the meaning of its data explicitly:

| Field or property | Commitment to clarify |
|---|---|
| `orderId` | Request identifier, usable as an idempotency key in a once-per-order submission model |
| `productId` | Product identifier, not an internal producer JPA entity |
| `quantity` | Requested quantity; validation rules and agreed units |
| `OrderSubmitted` name | Order request was accepted under the illustrative use case's conditions |
| Publish timing | Inside or outside which transaction does the producer publish? |
| Duplicate / error handling | Can the consumer receive the event again, and how will it react? |

If the system supports multiple line items per order, this example's three-field contract is insufficient. Evolve the schema to fit your business domain rather than treating a minimal example as a universal data standard.

### 6.3. Restrict Dependencies with @ApplicationModule

In `inventory/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.inventory;
```

This declaration states the intent: `inventory` depends only on `orders`'s `events` named interface within policy-checked modules. It does not permit `inventory` to call `orders.internal.OrderRepository`, nor does it allow dependencies on `payments`.

When code uses a public API yet still triggers an `allowedDependencies` violation, do not immediately widen the list to silence the error. Determine:

- Is calling that API genuinely the source module's responsibility?
- Would a dependency cycle form?
- Could coordination move to a more suitable place?
- Would events fit better if the business allows asynchronous outcomes?

**Stage exit criterion:** each module has clear responsibilities, exposed APIs are narrow, and key dependencies have valid directions and rationale.

## 7. Stage 3 — Set Up Architectural Verification

### 7.1. Short Test That Must Run Mandatorily

Create an architecture test in the root package:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void enforcesModuleRules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.of(ShopApplication.class)` builds the module model from the application; `verify()` checks the architectural rules supported by Spring Modulith, typically:

- modules have no **cyclic dependencies**;
- no access to types in **internal APIs** of other modules;
- no violations of **allowed dependency lists**.

This test uses JUnit without needing to call a use case or start `SpringApplication.run(...)` to verify dependency relationships. It is an **architecture test**, distinct from a unit test checking a single method's output.

### 7.2. Interpreting Failures by Root Cause

| Verification signal | Meaning | Priority fix direction |
|---|---|---|
| `inventory` references `orders.internal.*` | Pierces internal implementation | Replace with proper public contract / named interface |
| `orders -> inventory -> orders` | Module dependency cycle | Review ownership, orchestration point, and communication mode |
| `inventory` depends on `payments` while allowing only `orders::events` | Dependency outside policy | Verify business need; fix direction or contract |
| Expected module missing | Incorrect detection scope | Check root package and module detection config |
| `verify()` green while logic fails | Missing behavioral evidence | Add module/integration tests |

**Avoid the "open all packages" fix:** moving every repository into the root package so tests pass weakens boundaries. Architecture tests should steer teams toward valid APIs rather than exposing internal details.

### 7.3. Confirm the Gate Truly Catches Violations

On an experimental branch, create an intentional dependency from `inventory` to a `public` type in `orders.internal`, such as placing that type in a constructor parameter. This matters: **an unused import may not exist as a dependency in compiled code**.

Expectations:

1. Code still compiles under Java rules.
2. Architecture test fails with a boundary or dependency-policy violation.
3. Remove the bad dependency and replace it with a valid API.
4. Architecture test returns to passing.

Such an experiment proves **the test is truly sensitive to the faults it is assigned to catch**, rather than merely existing by name in the project.

**Stage exit criterion:** the module model is detected accurately and architecture tests have zero unresolved violations.

## 8. Stage 4 — Test Behavior Within Module Scope

### 8.1. Why Is verify() Not Enough?

`verify()` does not know on its own:

- that `quantity = 0` must be rejected;
- that the event must carry the right `productId` and `quantity`;
- whether a Spring bean injected into a use case exists in the test context;
- whether a consumer updates data properly after receiving the event.

Therefore, after protecting structure, we move to **behavioral contracts**.

### 8.2. Illustrative orders Producer and Event

Create `orders/OrderSubmission.java`:

```java
package com.acme.shop.orders;

import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderSubmission {

    private final ApplicationEventPublisher events;

    public OrderSubmission(ApplicationEventPublisher events) {
        this.events = events;
    }

    public UUID submit(UUID productId, int quantity) {
        if (productId == null || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order item");
        }

        UUID orderId = UUID.randomUUID();
        events.publishEvent(
            new OrderSubmitted(orderId, productId, quantity)
        );
        return orderId;
    }
}
```

This is a minimal use case **without order persistence**. Thus producer tests conclude only about input validation and `OrderSubmitted` publication, not transactions or databases.

### 8.3. Testing the Producer with @ApplicationModuleTest + PublishedEvents

Place the test under `com.acme.shop.orders`:

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderSubmissionModuleTests {

    @Autowired OrderSubmission orders;

    @Test
    void publishesCorrectOrderSubmitted(PublishedEvents events) {
        UUID productId = UUID.randomUUID();

        UUID orderId = orders.submit(productId, 3);

        assertThat(events.ofType(OrderSubmitted.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId()).isEqualTo(orderId);
                assertThat(event.productId()).isEqualTo(productId);
                assertThat(event.quantity()).isEqualTo(3);
            });
    }

    @Test
    void rejectsInvalidQuantityWithoutEvent(PublishedEvents events) {
        assertThatThrownBy(
            () -> orders.submit(UUID.randomUUID(), 0)
        ).isInstanceOf(IllegalArgumentException.class);

        assertThat(events.ofType(OrderSubmitted.class)).isEmpty();
    }
}
```

`@ApplicationModuleTest` builds a Spring TestContext focused on the module; `PublishedEvents` observes events detected during test execution. Assertions check **event count and payload**, not merely that an event exists.

### 8.4. Choose Bootstrap Mode Intentionally

| Bootstrap mode | Module scope in test | Choose when |
|---|---|---|
| `STANDALONE` (default) | Module under test | Testing logic and producer without needing beans from other business modules |
| `DIRECT_DEPENDENCIES` | Module plus direct dependency modules | Wanting real collaborators from allowed direct dependency modules |
| `ALL_DEPENDENCIES` | Module plus transitive dependencies | Tests needing multiple valid dependency layers |

Example syntax:

```java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES
)
class OrdersWithDependencyTests {
    // Add tests matching the contracts to verify.
}
```

If `STANDALONE` misses a bean, do not jump to "architecture is broken." The module may validly depend on an external API while the test context excludes the providing module. Supply a test double or switch to an appropriate mode for your goal. Conversely, a cleanly starting context **does not prove architecture is valid**; you still need `verify()`.

**Stage exit criterion:** key use cases have both valid and invalid test cases with clear assertions; reports confirm tests actually ran.

## 9. Stage 5 — Test Consumers and Event Contracts

### 9.1. Published Differs from Handled and Committed

```mermaid
flowchart LR
    PUB["Event published"] --> HANDLED["Consumer processed"]
    HANDLED --> COMMIT["Outcome committed properly"]
```

These are three states that **cannot be automatically inferred from one another**:

1. `PublishedEvents` verifies the **producer emitted** the right event type/payload.
2. Consumer tests confirm **downstream handling logic** produced the right outcome.
3. Database/transaction integration tests prove **persisted results** meet requirements after commit.

An `orders` module test in `STANDALONE` may not contain `inventory`'s listener; a passing producer test is not proof that the consumer finished.

### 9.2. Minimal Consumer for Practice

To clarify test scope, create an API in `inventory/ReservationStatus.java`:

```java
package com.acme.shop.inventory;

import java.util.UUID;

public interface ReservationStatus {
    int quantityFor(UUID orderId);
}
```

Create an in-memory implementation and listener in `inventory/internal/ReservationRecorder.java`:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.ReservationStatus;
import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class ReservationRecorder implements ReservationStatus {

    private final ConcurrentHashMap<UUID, Integer> requests =
        new ConcurrentHashMap<>();

    @EventListener
    void on(OrderSubmitted event) {
        requests.putIfAbsent(event.orderId(), event.quantity());
    }

    @Override
    public int quantityFor(UUID orderId) {
        return requests.getOrDefault(orderId, 0);
    }
}
```

`ReservationRecorder` only records requests in JVM memory. `putIfAbsent` illustrates not overwriting an existing `orderId` entry; it **does not prove durable idempotency**, does not update real inventory counts, and has no transaction mechanics.

### 9.3. Module Test for the Consumer

Place the test under `com.acme.shop.inventory`:

```java
package com.acme.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;

import com.acme.shop.orders.events.OrderSubmitted;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class InventoryModuleTests {

    @Autowired ApplicationEventPublisher publisher;
    @Autowired ReservationStatus status;

    @Test
    void recordsReceivedEvent() {
        UUID orderId = UUID.randomUUID();

        publisher.publishEvent(
            new OrderSubmitted(orderId, UUID.randomUUID(), 2)
        );

        assertThat(status.quantityFor(orderId)).isEqualTo(2);
    }
}
```

With `@EventListener` and Spring's default synchronous event multicaster, asserting immediately after `publishEvent(...)` observes the update in `ConcurrentHashMap`. If the flow switches to async listeners or a different multicaster configuration, adjust waiting/observation accordingly.

This test checks **how the consumer reacts when receiving a concrete event**, without invoking `orders.OrderSubmission`. That is a major advantage of module-boundary testing: producer and consumer can build independent evidence for both sides of the contract.

### 9.4. When Switching to @ApplicationModuleListener

Spring Modulith supports `@ApplicationModuleListener` for transactional and asynchronous module event handling. When using post-commit listeners, the producer needs an active transaction and tests must observe **final outcomes** instead of asserting immediately after publishing.

Spring Modulith Test's `Scenario` can express stimulus and waiting for events/state rather than using `Thread.sleep(...)`. Example **illustrative snippet**, assuming domain types and listeners already exist:

```java
@Autowired Scenario scenario;
@Autowired ApplicationEventPublisher publisher;

@Test
void awaitsReservationResult() {
    UUID orderId = UUID.randomUUID();

    scenario
        .stimulate(() -> publisher.publishEvent(
            new OrderAccepted(orderId)
        ))
        .andWaitForEventOfType(StockReserved.class)
        .matching(StockReserved::orderId, orderId)
        .toArriveAndVerify(result ->
            assertThat(result.orderId()).isEqualTo(orderId));
}
```

This snippet is **not a copy-paste standalone test**: `OrderAccepted`, `StockReserved`, listeners, and transaction setup must be implemented; APIs must match your project's Spring Modulith version. Its purpose is illustrating **condition-based waiting** instead of fixed sleeps.

**Stage exit criterion:** both producer tests and consumer tests assert contract behavior; conclusions involving async or post-commit processing are backed by matching tests.

## 10. Stage 5 (Continued) — Databases, Transactions, and Consistency

### 10.1. Why Add Another Verification Layer?

Spring Modulith organizes module boundaries inside a modular monolith, yet **does not automatically split databases**. Modules can share a `DataSource`, transaction manager, or schema. Mocked repositories and `ConcurrentHashMap` cannot reflect:

- database constraints and migrations;
- rollback/commit behavior when a consumer fails;
- concurrency when two orders contend for the same stock;
- event reprocessing after restarts;
- idempotency enforced by unique constraints or durable business keys.

A Mockito test asserting "the producer called `repository.save(...)` once" proves only **the mock invocation**, not that SQL actually committed cleanly.

### 10.2. Minimum Risk-Driven Data Test Matrix

| Risk | Test to add | What to observe |
|---|---|---|
| Missing or wrong persisted fields | Repository integration test | Read-back row matches schema and data |
| Duplicate reservations | Constraint/idempotency integration test | Two calls with same key create one durable effect |
| Mid-flow transaction failure | Transaction integration test | Rollback or compensation leaves valid state |
| Two orders update shared stock | Concurrency integration test | No overselling under chosen isolation/locking |
| Producer commits while consumer fails | Event/transaction integration test | Publication tracking, retries/compensation match config |
| Bad migration | Database bootstrap test | Schema created/migrated cleanly; basic CRUD passes |

Testcontainers can provide PostgreSQL/MySQL or matching infrastructure far closer to production than mocks or in-memory substitutes. Yet **having Testcontainers is not enough** if tests fail to assert transactions, constraints, and the states needing proof.

### 10.3. Be Careful with Test Transactions

In Spring Test, a test method annotated with `@Transactional` typically wraps execution in a transaction rolled back afterward. Listeners executing post-commit or in separate transactions may not see uncommitted data as you expect. Therefore:

1. Identify where the producer's transaction starts and commits.
2. Identify which phase and transaction the consumer runs in.
3. Exercise the real business path.
4. Read state back after relevant transactions finish.
5. Test failure and duplicate-delivery cases against committed data.

A test concluding "committed properly" must observe post-commit state rather than reading an entity still sitting inside an uncommitted test persistence context.

**Stage exit criterion:** major data risks have integration tests against infrastructure and transaction models matching production goals; remaining limits are documented.

## 11. Stage 6 — System Testing Through APIs

Module tests check individual pieces yet do not verify controllers, request mappings, security filters, or all modules collaborating inside one context.

When the application exposes an ordering endpoint, add system tests using `@SpringBootTest` and `MockMvc`. Example controller:

```java
package com.acme.shop.orders;

import java.util.UUID;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {

    private final OrderSubmission orders;

    public OrderController(OrderSubmission orders) {
        this.orders = orders;
    }

    @PostMapping("/orders")
    public UUID submit(
            @RequestParam UUID productId,
            @RequestParam int quantity) {
        return orders.submit(productId, quantity);
    }
}
```

An HTTP-flow system test can look like:

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.acme.shop.inventory.ReservationStatus;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderFlowSystemTests {

    @Autowired MockMvc mvc;
    @Autowired ReservationStatus reservations;

    @Test
    void requestReachesInventoryListener() throws Exception {
        UUID productId = UUID.randomUUID();

        String response = mvc.perform(
                post("/orders")
                    .param("productId", productId.toString())
                    .param("quantity", "2"))
            .andExpect(status().isOk())
            .andReturn()
            .getResponse()
            .getContentAsString();

        UUID orderId = UUID.fromString(
            response.replace("\"", "").trim()
        );

        assertThat(reservations.quantityFor(orderId))
            .isEqualTo(2);
    }
}
```

This example assumes default Spring MVC/JSON config, no security blocking requests, and synchronous listener execution. It exercises the flow inside **Spring's MockMvc servlet environment**, without opening real network sockets or proving production database commits.

If using a Spring Boot version that reorganizes auto-config/test API packages, verify matching imports; the example illustrates test intent without locking to one specific release.

When product guarantees require real HTTP or deployed infrastructure, add broader system/end-to-end tests such as `@SpringBootTest(webEnvironment = RANDOM_PORT)` with an HTTP client, database, and broker.

**Stage exit criterion:** high-risk user flows are tested from entry point to **observable outcome state**, not merely asserting HTTP status 200.

## 12. Stage 7 — Bringing All Checks into the CI Quality Gate

An architecture test delivers long-term protection only when re-run **every time dependencies can change**. Likewise, consumer tests prevent regressions only if CI runs them alongside related business tests.

### 12.1. Suggested Pipeline Layering

```mermaid
flowchart TD
    PR["Pull request / commit"] --> FAST["Compile + unit tests"]
    PR --> ARCH["Architecture discovery & verify()"]
    FAST --> MOD["Module tests"]
    MOD --> DB["Event, database, transaction tests"]
    DB --> SYS["Selected system/API tests"]
    ARCH --> GATE{"Required checks pass?"}
    SYS --> GATE
    GATE -->|Yes| REVIEW["Eligible for review and merge"]
    GATE -->|No| RED["Turn red, triage, and fix"]
```

Independent jobs can run in parallel; the order above expresses **expanding verification scope**, not a requirement to run strictly sequentially.

| CI group | What to run | How to catch a "false green" gate |
|---|---|---|
| Compile/unit | Compilation, logic tests with assertions | Inspect reports, test counts, and skips |
| Module discovery/architecture | `ApplicationModules.verify()` and expected module checks | Inject a controlled violation on a test branch |
| Module behavior | `@ApplicationModuleTest` for producers/consumers | Check whether payloads and negative cases are asserted |
| DB/event integration | Transactions, constraints, retries, idempotency | Verify real DB/container/config and no skipped tests |
| System/API | Critical HTTP flows | Check both response and final outcome state |
| Merge gate | Required checks bound to latest commit | Confirm failing jobs actually block merge |

### 12.2. Execution Commands Depend on Project Configuration

Examples when projects use wrappers:

```bash
# Maven: tests configured in the test phase
./mvnw test

# Maven: phases up through verify, including configured test plugins
./mvnw verify

# Gradle: configured test task
./gradlew test
```

Do not assume `./mvnw verify` or `./gradlew test` runs every integration test. Maven may use Failsafe or profiles; Gradle may use `integrationTest` or custom tasks. CI must invoke **the exact configured phases/tasks** and provision Docker/Testcontainers, databases, migrations, and test secrets when needed.

A green pipeline where architecture tests were excluded or database tests were skipped **provides insufficient evidence** for the team's quality gate commitments.

### 12.3. When a Pull Request Breaches a Boundary

Suppose a PR adds:

```java
// Assumption: this type is Java-public yet belongs to an internal API.
import com.acme.shop.orders.internal.OrderRepository;
```

If production code inside `inventory` holds an **actual type reference** to `OrderRepository`, architectural verification must flag the boundary violation. Business tests may stay green, especially when repositories are mocked or APIs did not change.

Expected workflow:

1. CI fails on the architecture gate.
2. The author identifies source module, target module, and referenced type.
3. The team replaces the internal dependency with a valid API/named interface or redesigns ownership.
4. Architecture and related module/system tests pass again.
5. The PR is eligible for merge only after required checks run on the latest revision.

This is how **architectural rules become regression tests**: drift introduced during refactoring is stopped before entering the main branch.

## 13. Designing a Sustainable Regression Test Suite

A regression suite is not about maximizing raw test count; it is evidence **protecting the contracts most likely to break during changes**.

### 13.1. Contract → Test Traceability Matrix

| ID | Contract | Test to maintain | Expected failure when contract breaks |
|---|---|---|---|
| ARCH-01 | No dependencies into other modules' internals | `ArchitectureVerificationTests` | Invalid import/dependency edge turns test red |
| ARCH-02 | No cycles and no `allowedDependencies` violations | Same architecture test | Adding disallowed edge turns test red |
| ORD-01 | `OrderSubmission` rejects invalid quantities | `OrderSubmissionModuleTests` | Removing validation turns test red |
| ORD-02 | `OrderSubmitted` has valid payload/event count | Producer module test + `PublishedEvents` | Wrong ID/quantity or duplicate emission turns test red |
| INV-01 | Inventory records requests properly | Consumer module test | Removing listener or wrong handling turns test red |
| INV-02 | Duplicate delivery causes no wrong durable effect | Consumer DB integration test | Duplicate reservation turns test red |
| TX-01 | Commit/rollback respects contract | Transaction integration test | Partial write turns test red |
| API-01 | Ordering HTTP triggers required flow | System/API test | Mapping/wiring/consumer bug turns test red |
| CI-01 | Mandatory checks run on PRs | CI reports + branch protection | Unexpected failure/skip blocks merge or flags clearly |

This is a **proposed** matrix, not a report of tests executed in a real project. When adopting it, replace entries with actual test names, revisions, and CI outcomes.

### 13.2. Prioritizing High-Regression-Value Tests

Prioritize tests that:

- catch violations that previously occurred;
- verify APIs/events consumed by many modules;
- cover error states and idempotency, not just happy paths;
- isolate data and avoid execution-order dependencies;
- provide clear names, assertions, and failure messages for rapid diagnosis;
- finish within runtimes suited to CI cadence.

There is no need to write hundreds of system tests for every quantity check. Unit tests cover small calculation branches, module tests verify contracts, and system tests focus on high-value flows.

### 13.3. Controlling Flaky Tests

Common sources of instability:

- Async tests using `Thread.sleep(...)` with guessed delays.
- Multiple tests sharing one database without fixture isolation.
- In-memory singleton state retaining entries from earlier tests.
- Tests relying on method execution order or hardcoded IDs.
- CI failing to ensure containers/databases are ready.
- A test reading state before the consumer's transaction commits.

The fix is **explicit condition-based waiting**, isolated per-case data, intentional isolation/cleanup, and suitable test infrastructure. `Scenario` helps await asynchronous events or states conditionally; it does not replace assertions on committed data.

## 14. Rolling Out the Roadmap in an Existing Monolith

For multi-year-old codebases, expecting every module to pass on day one is rarely realistic. Roll it out in waves, while **never labeling unverified parts as verified**.

### Wave A — Discover and Document Current State

Discover modules by package; compare against business ownership and identify dependency cycles, internal imports, and shared packages. Record existing violations and risk levels. Resist widening `allowedDependencies` to permit everything just to get a green build.

### Wave B — Quarantine One Critical Business Path

Pick the `orders -> OrderSubmitted -> inventory` flow. Clarify APIs, event contracts, and data owned by each module. Fix direct invalid dependencies along this path first, ensuring architecture is verified within a slice the team truly controls.

### Wave C — Build Tests Around Stabilized Contracts

Add producer module tests, consumer module tests, and database integration tests where applicable. Write negative tests for invalid input, duplicate delivery, rollbacks, and missing data. Aim to produce evidence for every listed risk.

### Wave D — Enforce in CI and Expand

Turn on the architecture gate for committed rules; run mandatory module/integration tests. If legacy violations remain, maintain a clear remediation plan and controls ensuring **zero new violations appear**. Temporary technical exceptions must carry an owner, rationale, and review date—never an open-ended "allow everything."

Once the first flow has solid evidence, continue with `payments` or other critical modules. Incremental adoption works far better than a big-bang refactor without protective tests.

## 15. Common Reasoning Errors

### "Modules are detected, so architecture is already right"

No. Discovery only shows **which modules the tool sees**. You must still inspect dependency relationships, public APIs, internal packages, and verified rules.

### "The application starts, so module boundaries are valid"

No. Spring dependency injection can instantiate beans even when code references `public` types inside another module's internal package. A cleanly booting `ApplicationContext` and `ApplicationModules.verify()` produce two different kinds of evidence.

### "`verify()` is green, so all business logic is tested"

No. Structural verification does not execute ordering use cases or verify transaction data. Behavioral and integration tests are required.

### "`PublishedEvents` saw an event, so the consumer definitely finished"

No. It proves the producer emitted the event within the observed scope. The consumer may not be loaded, may not have run yet, or may have failed. Check consumer side effects and commit state when needed.

### "Switching a listener to async requires no test changes"

False. When a listener runs post-commit or asynchronously, assertions right after `publishEvent(...)` may read too early; add condition-based waiting and appropriate transaction checks.

### "Putting all tests in the test folder means CI protects us"

No. CI might skip tests, run unit tests only, omit the integration phase, or report results from an older revision. Always inspect test reports, required checks, and commit revisions.

### "Every module must have the exact same test count"

No. Verification depth depends on risk. A pure calculation module differs from an inventory module handling concurrency and event retries; never chase ceremonial test counts.

## 16. Hands-on Exercise: Building a Path from Discovery to Regression Gate

**Context:** build a small Spring Boot app with `orders`, `inventory`, and `payments`. Complete the seven stages below, producing evidence at each stage.

### Part A — Discover and Describe Modules

1. Create `ShopApplication` in `com.acme.shop` with packages per Section 3.
2. Write `ModuleDiscoveryTests` confirming the three expected modules are detected.
3. Draw the dependency graph, clearly showing **arrows from type consumer to type owner**.
4. List one public API and one internal detail for each module.

### Part B — Design Contracts

1. Expose `orders::events` with `@NamedInterface("events")`.
2. Define `OrderSubmitted` and the semantics of its three fields.
3. Restrict `inventory` with `allowedDependencies = "orders::events"`.
4. Explain why `inventory` must not call `orders.internal.OrderRepository` and why runtime event flow differs from type dependency direction.

### Part C — Verify Architecture

1. Add `ArchitectureVerificationTests` running `ApplicationModules.of(ShopApplication.class).verify()`.
2. Try adding a compilable internal type reference and observe the architecture test failing.
3. Remove the bad dependency, re-run, and confirm the test passes.
4. Create an intentional dependency cycle if the demo structure allows, observe the failure, and explain how to resolve it.

### Part D — Test Producer and Consumer

1. Implement `OrderSubmission.submit(...)` as in Section 8.
2. Write an `@ApplicationModuleTest` for `orders`, using `PublishedEvents` to assert `orderId`, `productId`, and `quantity`.
3. Test quantity 0; assert the exception and zero emitted events.
4. Write a test for `inventory`, emit `OrderSubmitted`, and verify state recorded by the consumer.
5. State explicitly whether tests are in-memory or database-backed; do not infer durable idempotency from `ConcurrentHashMap`.

### Part E — Test Data and Integration

1. If adding JPA/PostgreSQL, write database integration tests with constraints, transactions, and isolated fixtures.
2. Test duplicate event delivery; verify only one durable effect occurs per idempotency key.
3. If the listener runs post-commit, use event/state waiting and inspect post-commit outcomes.
4. Add a system test calling the HTTP endpoint and observing consumer state; distinguish `MockMvc` from HTTP over a real server.

### Part F — Build the Quality Gate

1. Configure CI to run architecture tests and mandatory module/integration/system tests.
2. Confirm reports explicitly list executed count, skipped count, outcomes, and target commit.
3. Introduce an invalid internal dependency on a test branch to confirm the architecture job turns red.
4. Introduce a `quantity` payload regression to confirm the producer test turns red.
5. Restore valid code, re-run required tests, and confirm the gate passes.

### Part G — Write a Verification Conclusion

Write a concise report structured as:

```text
Revision: <commit under evaluation>
Modules: orders, inventory, payments
Discovery: <which modules were detected>
Architecture: <verify PASS/FAIL; which rules were checked>
Module behavior: <producer/consumer tests and key assertions>
Event/DB integration: <environment; processing, commit, idempotency state>
System/API: <flows tested>
CI: <jobs, test count, skipped, required checks>
Remaining limitations: <what remains unproven>
```

This is a **template to populate with real data**, not a pre-run test report.

**Completion criteria:** someone else can read the report, locate the corresponding tests and revision, reproduce verification, observe that invalid dependencies turn the gate red, and see clearly which risks lie outside scope.

## 17. Self-Check Questions

**1. Why verify which modules were detected before treating `verify()` as sufficient?**

Because if expected packages or modules are absent from the model, rules may not apply to the code needing protection. Verification is meaningful only when detection scope is accurate.

**2. Do `@NamedInterface` and `allowedDependencies` do the exact same thing?**

No. `@NamedInterface` exposes part of a target module's API; `allowedDependencies` restricts which dependency directions a source module may create. Both rules complement each other.

**3. Why must an architecture test run on every PR even if it passed in an earlier release?**

Because every added import, constructor parameter, or type reference can create a new dependency edge. Architectural evidence must stay tied to the current revision.

**4. What does `PublishedEvents` prove, and what does it not prove?**

It shows which events were published during the test, allowing assertions on type, payload, and count. It does not prove consumers finished processing or databases committed.

**5. If `@ApplicationModuleTest` in `STANDALONE` lacks a bean, does the module necessarily have broken architecture?**

No. The bean may belong to a valid dependency module omitted from the test context. Choose a test double or suitable bootstrap mode after confirming the dependency contract.

**6. Why test duplicate events on a real database if business rules forbid reserving stock twice?**

Because in-memory structures or mocks do not prove constraints, transactions, concurrency, or survival across restarts. Durable side-effect evidence is required.

**7. Does a passing `MockMvc` system test guarantee everything works in production?**

No. It verifies the Spring MVC pipeline inside the JVM using test-configured components. Networking, brokers, databases, and production infrastructure may need additional testing.

**8. If a pipeline is green yet critical integration tests were skipped, can we conclude the gate protects against regressions?**

Not yet. Confirm required checks actually ran on the right revision and environment; unplanned skipped tests represent an evidence gap.

**9. If module-graph violations already exist in a legacy system, can the roadmap be rolled out incrementally?**

Yes. Document current state, remediate by risk, prevent new violations, and build tests protecting stabilized boundaries. Never call unverified parts fully verified.

## Conclusion

Spring Modulith's **roadmap from module discovery to regression testing** forms a connected chain of evidence: accurately discovering application modules, defining intentional APIs and dependency rules, protecting structure with `ApplicationModules.verify()`, checking internal module contracts with `@ApplicationModuleTest`, extending to event/consumer, database/transaction, and system tests, and automating mandatory checks inside a **CI quality gate**.

The key takeaway is that **each stage has its own question and evidence**. Discovered modules do not mean valid boundaries; green `verify()` does not mean valid business logic; a published event does not mean a committed consumer; and a green pipeline does not mean critical tests ran. Only when all such evidence is tied to the same revision and repeated on every change does a modular monolith gain a practical defense against **invalid dependencies and regressions** over time.
