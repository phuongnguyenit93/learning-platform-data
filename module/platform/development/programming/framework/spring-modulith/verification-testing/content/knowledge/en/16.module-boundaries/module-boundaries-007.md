# Checking for Cycles with verify() Before Behavioral Tests

A Spring Boot application can **compile**, boot `ApplicationContext` cleanly, and pass many unit tests while still containing **dependency cycles between application modules**. For instance, `orders` directly calls an `inventory` API, while `inventory` listens to an event whose type is published by `orders`. Each individual link looks reasonable; combined into a graph, they form an `orders → inventory → orders` cycle.

Spring Modulith helps detect this problem with the `ApplicationModules` model and its `verify()` check. In a multi-layered testing strategy, you should **verify structural validity of the module graph before treating broader behavioral tests as proof of completion**. If the architecture already contains a cycle, a green `@ApplicationModuleTest` suite still cannot make that cycle valid.

This lesson belongs to the **Module boundaries** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. The focus is verifying Spring Modulith application boundaries with `ApplicationModules` and dependency rules, then practicing `@ApplicationModuleTest`, event, database, and integration testing, paired with a **CI quality gate** to catch invalid dependencies and regressions early.

## 1. Learning Objectives

After this lesson, you can:

1. Identify a **module dependency cycle** and distinguish it from call recursion, circular bean injection, or build-project cycles.
2. Draw dependency directions accurately based on **module containing code using type → module owning type**.
3. Use `ApplicationModules.of(ShopApplication.class).verify()` as a **fail-fast architecture test**.
4. Explain why structural verification should give a clear result **before drawing conclusions from behavioral tests**, even though JUnit does not guarantee test method ordering.
5. Analyze cycles even when both sides use valid **public APIs** or event contracts.
6. Redesign dependencies to break cycles without opening `internal` packages or widening `allowedDependencies` indiscriminately.
7. Write producer and consumer tests with `@ApplicationModuleTest`, `PublishedEvents`, and concrete assertions.
8. Add transaction, database, idempotency, and system tests when runtime contracts require them.
9. Configure a **CI architecture gate** that blocks merges before bigger risks are masked by green behavioral tests.
10. Record evidence accurately by scope: **structure PASS** differs from **behavior PASS** and **integration PASS**.

## 2. What Is a Dependency Cycle?

A dependency is depicted by an arrow:

```text
Module A ---> Module B

Read as: code in A references a type/API owned by B.
```

A **dependency cycle** occurs when there is a directed path from a module back to itself through one or more other modules:

```text
A -> B -> A

A -> B -> C -> A
```

Ignoring arrow direction or merely counting involved modules easily leads to wrong conclusions. In particular, a **runtime event flow** from A to B does not necessarily create a type dependency A → B.

### 2.1. Why Are Cycles Dangerous in a Modular Monolith?

A cycle makes modules hard to evolve independently:

- Changing A's contract can force edits in B, which in turn bounce back onto A.
- Extracting a module into an independent service later becomes harder.
- Testing B tends to pull in A while A pulls in B, eroding `@ApplicationModuleTest` benefits.
- Business ownership blurs: it becomes unclear who produces and who decides outcomes.
- Teams tend to pile up intermediary APIs and mocks to "make tests pass" without reducing true coupling.
- Graphs become hard to reason about when transitive cycles like A → B → C → A appear.

**Not implied:** a call cycle between methods inside the same module is not what this rule flags. Here we are talking about **cycles between application modules detected by Spring Modulith**.

### 2.2. Direct Cycles and Transitive Cycles

```mermaid
flowchart LR
    subgraph Direct["Direct cycle"]
        A1["orders"] --> B1["inventory"]
        B1 --> A1
    end
    subgraph Transitive["Transitive cycle"]
        A2["orders"] --> B2["pricing"]
        B2 --> C2["discounts"]
        C2 --> A2
    end
```

In both cases, **a directed path leads back to the starting module**. Even if every API is declared `public`, the graph remains cyclic.

## 3. Distinguishing Four Easily Confused Kinds of Cycles

| Cycle Type | Participating Elements | Example | Required Evidence |
|---|---|---|---|
| **Application module dependency cycle** | Modules and type dependencies | `orders → inventory → orders` | `ApplicationModules.verify()` |
| **Spring bean dependency cycle** | Bean/constructor injection | `OrderService` injects `InventoryService` and vice versa | Spring context bootstrap; bean graph analysis |
| **Runtime call cycle** | Runtime method/event chain | Handler A triggers handler B and B calls back into A | Behavioral tests, traces, recursion/loop controls |
| **Build/module cycle** | Maven/Gradle modules or JPMS requires | Project `orders` depends on `inventory` and vice versa | Build system/compiler/module tooling |

The four types can relate yet **are not equivalent**.

### 3.1. Architecture Has a Cycle While Spring Context Still Boots

Suppose `orders.OrderSubmission` injects `inventory.ReservationQuery`. Conversely, `inventory.internal.OnOrderSubmitted` imports only the **event type** `orders.events.OrderSubmitted` without injecting the `OrderSubmission` bean.

Module graph:

```text
orders -> inventory
inventory -> orders
```

Yet the bean graph may have no two beans constructor-injecting each other. Spring can boot normally; `ApplicationModules.verify()` must still report a module cycle if the model detects the modules properly.

### 3.2. Bean Cycles Are Not Always Module Cycles

Two beans in the **same** application module package can inject each other and fail Spring startup without forming a cycle between **two distinct application modules**. Module architecture tests and Spring context tests protect separate risks.

### 3.3. Runtime Event Loops May Not Appear in Simple Type Graphs

A listener may re-emit the same event based on configuration or data, causing an infinite loop. Even when the module graph is valid, runtime loops still require behavioral/integration tests and runtime observation.

**Conclusion:** start with `verify()` to protect **module boundaries**, then use behavioral and integration tests to protect runtime behavior. Never use one test kind to infer all cycle types have been checked.

## 4. Running Example: orders and inventory

Suppose a retail Spring Boot application has:

- `orders`: accepts order requests.
- `inventory`: records inventory check/reservation requests.
- `notifications`: may notify about orders, though not directly needed in the cycle snippet.

The layout below will be used for **the valid refactored version**:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderSubmission.java
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderSubmitted.java
│   └── internal
│       └── OrderRepository.java           # hypothetical, unimplemented
├── inventory
│   ├── package-info.java
│   ├── ReservationStatus.java
│   └── internal
│       ├── ReservationProjection.java
│       └── OnOrderSubmitted.java
└── notifications
    ├── package-info.java
    └── internal
        └── OnOrderSubmitted.java           # optional
```

The **intentionally cyclic** code in the next section is **error-illustration code for practice**, not meant to coexist with the valid final structure.

### 4.1. ShopApplication in the Root Package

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

Under **default** module detection, direct subpackages of the root package are typically treated as application modules. If a project uses custom detection or module naming, **verify the actual detected model** before drawing conclusions.

## 5. Creating an Intentional Cycle: Both Directions Have Reasons

Initially, a developer wants `orders` to know immediately whether stock allows accepting an order. They create a public API in `inventory`:

```java
package com.acme.shop.inventory;

import java.util.UUID;

public interface ReservationQuery {
    boolean canAccept(UUID productId, int quantity);
}
```

Then `orders` uses it:

```java
package com.acme.shop.orders;

import com.acme.shop.inventory.ReservationQuery;
import java.util.UUID;

// Fragment intentionally illustrating the orders -> inventory edge.
class OrderEligibilityCheck {

    private final ReservationQuery inventory;

    OrderEligibilityCheck(ReservationQuery inventory) {
        this.inventory = inventory;
    }

    boolean canPlace(UUID productId, int quantity) {
        return inventory.canAccept(productId, quantity);
    }
}
```

At this point we have edge **`orders → inventory`**. That edge is not necessarily wrong if the API is public, policy allows it, and no reverse dependency exists yet.

### 5.1. Inventory Begins Handling Events from orders

Later, inventory adds a listener:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.orders.events.OrderSubmitted;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OnOrderSubmitted {

    @EventListener
    void on(OrderSubmitted event) {
        // Inventory business handling goes here.
    }
}
```

The listener imports `orders.events.OrderSubmitted`, adding edge **`inventory → orders`** in Java type dependencies.

### 5.2. Combined Graph

```mermaid
flowchart LR
    Orders["orders"] -->|"ReservationQuery"| Inventory["inventory"]
    Inventory -->|"OrderSubmitted"| Orders
```

This is a **cycle**. Notably:

- `ReservationQuery` may be a valid public API of inventory.
- `OrderSubmitted` may be a valid published named interface of orders.
- Both dependencies compile.
- Spring may still build the context if there is no constructor-injection bean cycle.

**Yet valid public APIs on individual edges do not make a module cycle valid.** `verify()` must be run to detect this structure before the team treats behavioral tests as sufficient proof.

## 6. Do Not Fix Cycles by Merely Opening allowedDependencies

A team might try declaring both sides:

```java
// orders/package-info.java (INTENTIONALLY WRONG structurally)
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.acme.shop.orders;
```

```java
// inventory/package-info.java (INTENTIONALLY WRONG structurally)
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.inventory;
```

These two annotations may put **individual edges** on their respective allowlists. Yet `orders → inventory → orders` remains a cycle.

### 6.1. Fake Fixes

- Making every class `public` and letting both sides import freely.
- Adding both modules to each other's `allowedDependencies`.
- Putting `@NamedInterface` on implementation packages to hide internal-access errors.
- Using `@MockBean`/`@MockitoBean` on cyclic collaborators so tests boot.
- Switching `@ApplicationModuleTest` to `ALL_DEPENDENCIES`.
- Deleting the architecture test from CI so the suite stops turning red.

None of these **changes the directed type dependency graph**, and some weaken boundaries further. You must refactor responsibilities and communication direction, not just tweak metadata or test setup.

## 7. Verifying Cycles with ApplicationModules.verify()

Place the architecture test in the root package, e.g., `com.acme.shop`:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleGraphIsAcyclicAndBoundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.of(ShopApplication.class)` builds the application module model from the app. `verify()` checks architectural rules supported by Spring Modulith, typically including:

1. No **module dependency cycles**.
2. Modules do not use **internal** APIs of other modules.
3. Checked relationships obey `@ApplicationModule(allowedDependencies = ...)` where declared.
4. Additional rules applied per active configuration/libraries.

For the intentionally cyclic code in Section 5, **expect the architecture test to fail**, regardless of whether JUnit behavioral tests for `OrderEligibilityCheck` pass.

### 7.1. No Need to Boot the Whole Application to Check the Graph

Architecture tests using `ApplicationModules` analyze the module/code model. They do not need to call `SpringApplication.run(...)` to prove inter-module relationships.

That makes them ideal as a **fast, early-failing check** in builds and CI.

### 7.2. Green verify() Does Not Guarantee Detection Scope Was Right

If `ShopApplication` is in the wrong package or the project customizes module detection, the constructed model may omit modules you expected. In that case, a green result needs scope verification.

For example, add a module discovery test:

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
        assertThat(modules.getModuleByName("notifications")).isPresent();
    }
}
```

This example assumes all three packages exist in source and are detected under default names. If notifications has not been created yet or the team uses custom module names, **adjust assertions to match reality**.

### 7.3. Do Not Check Just File Names or One Import

An unused Java `import` may not exist as a meaningful type reference in compiled code. To create an intentional negative test, add a real field, constructor parameter, method signature, or call referencing a type in another module.

**Do not judge architecture merely by counting `import` lines.** What matters is the dependency `ApplicationModules` actually analyzes.

## 8. What Does "Verify Before Behavioral Tests" Properly Mean?

The lesson title emphasizes an **order of evidence**, not a mandate that every JUnit method run sequentially.

```mermaid
flowchart TD
    CHANGE["Code change / pull request"] --> DISCOVERY["Detect expected modules"]
    DISCOVERY --> VERIFY["ApplicationModules.verify()"]
    VERIFY --> CHOICE{"Module graph passes?"}
    CHOICE -->|No| REFACTOR["Analyze cycle and fix dependency"]
    REFACTOR --> VERIFY
    CHOICE -->|Yes| MODULE["Unit + @ApplicationModuleTest"]
    MODULE --> EVENT["Producer/consumer event tests"]
    EVENT --> DB["DB/transaction/integration tests"]
    DB --> SYS["Selected system/API regression"]
    SYS --> GATE["Quality gate on latest commit"]
```

Meaning:

- If the module graph is broken, fix boundaries **before concluding** that green behavioral tests prove the system meets requirements.
- You can run architecture tests **before expensive tests** to fail fast.
- Independent jobs can run **in parallel** to optimize CI; what matters is **merges require every mandatory gate to pass**.
- Never rely on execution order of `@Test` methods within a class or across JUnit classes. Runners may execute and order tests differently by default.

### 8.1. Why Prioritize the Architecture Gate?

A dependency cycle can exist while a use case temporarily appears to work. If a team runs multi-minute integration tests before noticing an easily detectable structural violation, they waste time and risk blaming the wrong layer.

An early architecture gate helps:

1. Catch dependency mistakes right after code changes.
2. Pinpoint that the issue is **module design**, not databases or event runtime.
3. Avoid wide test costs when architecture has already failed.
4. Preserve modular boundaries over time.

Still, once `verify()` passes, **never stop there**. Behavior, transactions, and data correctness still require dedicated evidence.

## 9. Reading and Resolving a Cycle Report

When `verify()` fails, do not jump straight to tweaking annotations. Reconstruct the graph accurately.

### 9.1. Investigation Questions

- Which module is the **source** of each edge?
- Which module contains the **target type**?
- Is the target type a public module API or named interface?
- Which constructor/field/method/annotation/event type creates the edge?
- Does a **reverse path** already exist from target module back to source module?
- Which edge was added most recently?
- If one edge is removed, which business responsibility needs a new communication path?

### 9.2. Example Investigation Table

| Edge | Source of Type Dependency | What to Revisit |
|---|---|---|
| `orders → inventory` | `OrderEligibilityCheck` uses `ReservationQuery` | Must orders ask inventory synchronously right now? |
| `inventory → orders` | `OnOrderSubmitted` uses `OrderSubmitted` | Should inventory consume an event published by orders? |
| Cycle `orders → inventory → orders` | Combined edges | Can we pick a single communication direction or an orchestrating place? |

If both edges carry business value, the answer **is not necessarily deleting a feature**. We adjust ownership, interaction timing, or contract placement to break the module cycle.

### 9.3. Three Outcomes to Distinguish

| Outcome | Correct Interpretation | Next Action |
|---|---|---|
| `verify()` red due to cycle | Model contains dependency cycle | Fix the graph before accepting the architecture |
| `verify()` red due to internal access | Module reaches into another module's implementation | Design an appropriate public API/named interface |
| `verify()` green | Checked architectural rules currently pass | Run behavioral/event/database tests matching risks |

Never let "the build is green" substitute for knowing **which failure class was checked by which test**.

## 10. How to Break a Cycle: Pick the Domain-Aligned Contract Direction

There is no single cycle-breaking recipe for all systems. In Section 5's scenario, examine the true requirements.

### 10.1. Case A: orders Needs an Immediate Answer from inventory

If the rule is "confirm an order only once stock has been reserved," a synchronous API call **can** be the right choice.

Then we may keep `orders → inventory` through a public API, while ensuring inventory **does not depend on orders types** in the reverse direction. For example:

- Inventory provides a synchronous API returning reservation outcome.
- Orders calls that API and decides whether to accept the request.
- Inventory does not import orders's `OrderSubmitted` to perform the same side effect redundantly.
- Side reactions can move to another module or contract depending on ownership.

Graph:

```mermaid
flowchart LR
    Orders["orders"] --> Inventory["inventory public API"]
    Notifications["notifications"] --> Events["orders::events"]
```

**Note:** pushing auxiliary events to notifications does not automatically solve every use case. If inventory legitimately needs an event later for a separate domain concern, evaluate whether that contract really needs a reverse type dependency or should be redesigned.

### 10.2. Case B: orders Only Announces the Request Was Accepted

If waiting for inventory before responding is unnecessary, drop the `orders → inventory` edge and simply publish `OrderSubmitted`. Inventory receives the event with dependency `inventory → orders::events`.

```mermaid
flowchart LR
    Inventory["inventory"] --> Events["orders::events"]
    Orders["orders"] -.->|"publishes its own contract"| Events
```

The graph no longer has an `orders → inventory` edge, so no cycle forms between these two modules.

Business consequence: inventory may process later. Orders's API must not claim "stock is reserved" simply because the producer published the event.

### 10.3. Case C: Multi-Step Coordination with Feedback

If the process involves accept order → reserve stock → authorize payment → confirm order across multiple states and replies, consider an **orchestrating process module** with clear responsibility rather than letting every module call every other.

A workflow/orchestrator module can depend on public APIs in one clean direction and track progress state. However, if modules import orchestrator types to report outcomes, a new cycle can arise. Design contracts, event owners, and dependency directions **globally**, rather than merely adding a newly named module.

### 10.4. Case D: Neutral Contracts

In some architectures, stable event/value contracts can reside in a **separate contract module** so multiple modules depend one-way. This helps when ownership and bounded contexts align.

However, avoid turning `shared` or `contracts` into a home for every domain entity, repository, and service: that creates heavy coupling even if the module graph looks less cyclic.

## 11. Valid Design After Refactoring: orders's Event Contract

This section implements **Case B** (orders publishes, inventory handles). Do not mix Section 5's cyclic fragments into production code.

### 11.1. Exposing the Named Event Interface

Create `orders/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

File `orders/events/OrderSubmitted.java`:

```java
package com.acme.shop.orders.events;

import java.util.UUID;

public record OrderSubmitted(
    UUID orderId,
    UUID productId,
    int quantity
) {}
```

`OrderSubmitted` is the **event contract**. In the demo, it signifies a request passed input validation and was published, **not** that the order was persisted or stock was reserved.

### 11.2. Inventory Is Restricted to orders::events

File `inventory/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.inventory;
```

This metadata constrains inventory's dependency to orders's named interface `events`. It grants no permission for inventory to call `orders.internal.OrderRepository` or `orders.OrderSubmission`.

If `notifications` also consumes the event, `notifications/package-info.java` can look similar:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.notifications;
```

A new consumer depending on `orders::events` does not force `orders` to import that consumer.

### 11.3. Events Do Not Automatically Eliminate All Cycles

If orders later begins consuming an event published by inventory:

```text
inventory -> orders::events
orders    -> inventory::events
```

then a cycle **can reappear**. Both sides being named interfaces grants no exemption from the module cycle rule.

## 12. Valid Producer: OrderSubmission Depends Nothing on inventory

File `orders/OrderSubmission.java`:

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

        events.publishEvent(new OrderSubmitted(
            orderId, productId, quantity
        ));

        return orderId;
    }
}
```

In this way:

- `OrderSubmission` imports an event type owned by **the orders module itself**.
- `ApplicationEventPublisher` is a Spring Framework API.
- There is no type dependency from orders to inventory.
- Inventory can change its listener implementation without forcing changes in orders.

**Explicit limit:** this demo use case has no database, transaction, reservation, or payment. Hence `submit(...)` proves only that the request was validated and the event published; the returned ID is not proof of durable state.

## 13. Valid Consumer: inventory Uses the Named Interface

To expose an observable outcome for tests, inventory publishes a read API:

```java
package com.acme.shop.inventory;

import java.util.UUID;

public interface ReservationStatus {
    boolean received(UUID orderId);
}
```

In-memory implementation in `inventory/internal/ReservationProjection.java`:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.ReservationStatus;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

@Component
class ReservationProjection implements ReservationStatus {

    private final Set<UUID> receivedOrderIds =
        ConcurrentHashMap.newKeySet();

    void record(UUID orderId) {
        receivedOrderIds.add(orderId);
    }

    @Override
    public boolean received(UUID orderId) {
        return receivedOrderIds.contains(orderId);
    }
}
```

Listener in `inventory/internal/OnOrderSubmitted.java`:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.orders.events.OrderSubmitted;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OnOrderSubmitted {

    private final ReservationProjection projection;

    OnOrderSubmitted(ReservationProjection projection) {
        this.projection = projection;
    }

    @EventListener
    void on(OrderSubmitted event) {
        projection.record(event.orderId());
    }
}
```

Actual dependencies:

- `inventory.internal.OnOrderSubmitted` uses `orders.events.OrderSubmitted`.
- Since `orders.events` is exposed via `@NamedInterface("events")` and inventory declares `allowedDependencies = "orders::events"`, this edge is intentional.
- Inventory neither injects `orders.OrderSubmission` nor reads orders's repository.

`ReservationProjection` **only records IDs in the JVM**. It does not manage stock counts, create durable reservations, or guarantee idempotency across restarts. Those require database tests and dedicated production design.

## 14. Re-Running verify and Checking the Graph After Refactoring

The architecture test remains unchanged:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleGraphIsAcyclicAndBoundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Now the main graph has only:

```text
inventory -> orders::events

# No type dependency orders -> inventory remains.
```

Expect `verify()` to succeed **assuming no other architectural violations exist in the application**.

### 14.1. Verifying Module Model Scope

In addition to `verify()`, confirm both `orders` and `inventory` are detected:

```java
@Test
void expectedModulesAreDiscovered() {
    ApplicationModules modules =
        ApplicationModules.of(ShopApplication.class);

    assertThat(modules.getModuleByName("orders")).isPresent();
    assertThat(modules.getModuleByName("inventory")).isPresent();
}
```

The snippet above is a **test fragment** belonging inside a JUnit class importing `ApplicationModules`, `assertThat`, and `@Test`; you can use `ModuleDiscoveryTests` from Section 7.2.

If the module model does not reflect the intended parts, fix detection configuration before trusting a passing result.

### 14.2. Prevent a New Cycle from Sneaking Back In Later

When a developer proposes having orders call `inventory.ReservationStatus` to read the projection, evaluate:

- Is that call truly required in the current use case?
- Does `orders → inventory` form a cycle with `inventory → orders::events`?
- Could an external module orchestrate status queries instead?
- Should the relevant status live on an API in the process-owning module?
- If a reply is needed, where should the event/type contract live to stay acyclic?

**Never** add a public API and assume the dependency direction is fine; re-run `verify()` over the full graph.

## 15. After verify: How Unit Tests and @ApplicationModuleTest Differ

`verify()` answers: **Is the dependency graph valid?**

Behavioral tests answer: **Does the module do the right thing?**

| Verification Kind | Needs Spring Context? | Evidence |
|---|---|---|
| `ApplicationModules.verify()` | No full context boot needed | Module relationships, public/internal APIs, dependency policy |
| JUnit/Mockito unit test | Usually no | Single-class logic with simulated collaborators |
| `@ApplicationModuleTest` | Yes, scoped to module | Bean wiring and behavior of module under test |
| Event producer test | Can use `PublishedEvents` | Count/type/payload of published events |
| Consumer module test | Appropriate consumer context | Listener reaction to input event |
| Database/transaction integration | Appropriate data infrastructure | Commits, constraints, idempotency, and final data |
| System/API test | App and relevant components | End-to-end user flows |

Both kinds may be written in JUnit, yet **they ask different verification questions**. Never treat "all JUnit tests pass" as proof that cycles were checked if the suite lacks a properly scoped architecture test.

## 16. Producer Module Tests Once the Graph Is Valid

File `orders/OrderSubmissionModuleTests.java`:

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
    void publishesCorrectEvent(PublishedEvents events) {
        UUID productId = UUID.randomUUID();

        UUID orderId = orders.submit(productId, 2);

        assertThat(events.ofType(OrderSubmitted.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId()).isEqualTo(orderId);
                assertThat(event.productId()).isEqualTo(productId);
                assertThat(event.quantity()).isEqualTo(2);
            });
    }

    @Test
    void rejectsInvalidQuantityWithoutEvent(
            PublishedEvents events) {

        assertThatThrownBy(() ->
            orders.submit(UUID.randomUUID(), 0)
        ).isInstanceOf(IllegalArgumentException.class)
         .hasMessage("Invalid order item");

        assertThat(events.ofType(OrderSubmitted.class)).isEmpty();
    }

    @Test
    void rejectsNullProductWithoutEvent(
            PublishedEvents events) {

        assertThatThrownBy(() -> orders.submit(null, 1))
            .isInstanceOf(IllegalArgumentException.class);

        assertThat(events.ofType(OrderSubmitted.class)).isEmpty();
    }
}
```

This test verifies:

- `OrderSubmission` is an active bean in the orders module.
- A valid input creates exactly **one** event with the expected payload.
- Invalid inputs are rejected and **do not** emit `OrderSubmitted`.

### 16.1. Why Doesn't the Producer Test Need inventory?

Because after refactoring, the producer **does not depend on inventory**. The test's target is orders's **event-publishing** behavior, not downstream handling.

`@ApplicationModuleTest` defaults to `STANDALONE`, focusing on the module under test. Inventory consumers need not be in this context; the listener not running does not deprive the producer test of evidence for its goal.

### 16.2. Do Not Over-Claim Beyond Scope

A passing producer test does **not** prove:

- Inventory received the event.
- A reservation was saved.
- Events are reprocessed after failure.
- The producer committed a transaction.
- The database contains an order.
- All production configuration is valid.

Record only what assertions actually observe.

## 17. Consumer Module Test: Verifying Reactions Independently

File `inventory/InventoryModuleTests.java`:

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
    void recordsOrderSubmittedEvent() {
        UUID orderId = UUID.randomUUID();

        publisher.publishEvent(new OrderSubmitted(
            orderId, UUID.randomUUID(), 2
        ));

        assertThat(status.received(orderId)).isTrue();
    }
}
```

This test emits a **contract event** directly as input and observes inventory's outcome. There is no need to call producer `OrderSubmission.submit(...)` to prove the consumer handles matching event types.

In the example using `@EventListener` and Spring's default synchronous event multicaster, the projection can be checked right after publishing. If the listener is async or after-commit, waiting mechanisms and transaction tests must change.

### 17.1. Producer and Consumer Evidence Complement Each Other

```mermaid
flowchart LR
    P["Producer test:<br/>PublishedEvents"] --> Contract["OrderSubmitted<br/>event contract"]
    Contract --> C["Consumer test:<br/>ReservationStatus"]
    C --> D["DB test if needed:<br/>post-commit state"]
```

- **Published:** producer emits the right event.
- **Handled:** consumer handles the incoming event properly.
- **Committed:** data is persisted accurately after the transaction.

The three levels of evidence cannot substitute for one another. Specifically, if a project uses an in-memory projection as in the demo, consumer tests prove only **in-JVM logic**, not persistence.

## 18. BootstrapMode Cannot Fix a Cycle

`@ApplicationModuleTest` provides these modes:

| Mode | Modules Loaded in Test | When Suitable |
|---|---|---|
| `STANDALONE` (default) | Module under test | Testing internal behavior and producer/consumer contracts |
| `DIRECT_DEPENDENCIES` | Module under test and direct dependencies | When real beans from valid dependency modules are needed |
| `ALL_DEPENDENCIES` | Module under test and transitive dependencies | When collaborating across multiple valid dependency tiers |

Example:

```java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES
)
class InventoryWithDeclaredDependenciesTests {
    // Write collaboration tests when real beans from dependencies are needed.
}
```

**Essential takeaway:** the mode determines Spring TestContext scope. It **does not** alter compiled dependencies in production code. If the `orders → inventory → orders` graph has a cycle, choosing `ALL_DEPENDENCIES` or mocking beans will not make `verify()` pass legitimately.

### 18.1. A Missing Bean Does Not Mean There Is a Cycle

In `STANDALONE`, a module may lack a bean from a valid dependency. That is a **test fixture/bean wiring** issue, not automatically a module dependency cycle.

Resolution path:

1. Verify relationships with `verify()`.
2. Identify which module owns the bean.
3. Choose a mock/fake external collaborator if testing logic alone.
4. Pick a wider mode if testing collaboration with real beans.
5. If real beans need databases/properties, configure matching integration tests.

Never use widening context scope as a substitute for architectural verification.

## 19. Event-Based Refactoring Still Requires Transaction Tests

In production, `orders` typically saves an order or changes state before inventory reacts. Then the event must have clear **timing semantics**.

Fragment illustrating a transactional producer:

```java
@Service
class PersistedOrderSubmission {

    private final OrderRepository repository;
    private final ApplicationEventPublisher events;

    PersistedOrderSubmission(
            OrderRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public UUID submit(UUID productId, int quantity) {
        Order order = Order.create(productId, quantity);

        repository.save(order);

        events.publishEvent(new OrderSubmitted(
            order.id(), productId, quantity
        ));

        return order.id();
    }
}
```

**This is a fragment, not a standalone compilable class:** `Order`, `OrderRepository`, imports, and JPA infrastructure must be implemented for a real project.

### 19.1. @EventListener and After-Commit Listeners Differ

| Mechanism | Typical Semantics | Risks to Test |
|---|---|---|
| `@EventListener` with default synchronous multicaster | Invoked when `publishEvent` runs | Side effects may happen before commit; listener exceptions affect call chain |
| `@TransactionalEventListener(AFTER_COMMIT)` | Reacts after associated transaction commits | May not run as expected if producer lacks a transaction; test rollbacks |
| `@ApplicationModuleListener` | Modulith listener pattern for transactional, typically async after-commit handling | Waiting for processing, recovery, and idempotency per configuration |

When switching to after-commit/async mechanisms, **a green PublishedEvents producer test is not enough**. You must test the path across real commits, listeners, and final data.

### 19.2. Never Assume Events Automatically Guarantee Exactly-Once

Spring Modulith's event publication registry can help track incomplete publications when configured appropriately, yet retry mechanisms always introduce the possibility that a consumer **receives duplicates or executes side effects repeatedly**.

When side effects matter, use idempotency keys, database constraints, or equivalent mechanisms, and test failures/concurrency. Never treat a listener annotation as proof of "executes once only."

## 20. Testing Database and Idempotency After Breaking the Cycle

Suppose inventory saves real reservations. An `OrderSubmitted` event may be processed multiple times during retries or replays.

Illustrative table:

```sql
CREATE TABLE inventory_reservation (
    reservation_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    product_id UUID NOT NULL,
    quantity INTEGER NOT NULL,
    status VARCHAR(30) NOT NULL,
    CONSTRAINT uq_reservation_order UNIQUE (order_id)
);
```

This schema assumes **one reservation per order**. If orders contain multiple line items, keys must distinguish lines or individual requests. Do not copy this illustrative schema into production when domain rules differ.

### 20.1. Critical Tests Must Assert the Right Outcomes

| Risk | Required Test | Meaningful Assertion |
|---|---|---|
| Duplicate event | Consumer/database integration | One durable side effect per idempotency key |
| Race between two consumers | Concurrency test | Never creates two conflicting reservations |
| Producer rollback | Transaction/event integration | No reservation when event should not process |
| Consumer failure after producer commit | Recovery/retry integration | Outcome completes per policy without loss or duplication |
| Bad migration | Schema/repository integration | Constraints and mappings work properly |
| Wrong event payload | Producer + consumer contracts | ID/quantity understood and handled accurately |

**Testcontainers** can supply PostgreSQL or matching databases for integration tests, yet starting a container alone is insufficient. Tests must trigger behavior and observe state **after transactions**.

### 20.2. @Transactional Tests Can Hide What Needs Proving

In Spring Test, tests marked `@Transactional` typically run inside an outer transaction rolled back on completion. If a listener needs `AFTER_COMMIT`, the test may fail to reach the production trigger point.

To prove after-commit behavior:

- Clarify producer and test transactions.
- Drive the production path across a real commit.
- Wait on an observable condition for the listener if asynchronous.
- Read data outside uncommitted transactions.
- Include rollback and duplicate-delivery cases.

### 20.3. Scenario and Waiting for Asynchronous Outcomes

Spring Modulith Test's `Scenario` helps express triggering an action and waiting for specific events or states. A **directional** example with hypothetical domain classes:

```java
@Autowired Scenario scenario;
@Autowired OrderSubmission orders;

@Test
void observesReservationResult() {
    UUID productId = UUID.randomUUID();

    scenario
        .stimulate(() -> orders.submit(productId, 2))
        .andWaitForEventOfType(ReservationRecorded.class)
        .toArriveAndVerify(event ->
            assertThat(event.productId()).isEqualTo(productId));
}
```

This is **not a copy-paste runnable test**: you must define `ReservationRecorded`, the result-emitting listener, transaction setup, and API matching your Spring Modulith version. It illustrates the principle of **conditional waiting**, rather than using fixed `Thread.sleep(...)` calls and guessing the consumer finished.

Even when an outcome event arrives, if the business needs proof of **database commit**, assert persisted data state post-commit as well.

## 21. Tricky Case: Cycles When Two Modules Exchange Reply Events

A common mistake is thinking: "We replaced all direct calls with events, so cycles are impossible."

Suppose:

- Inventory receives `orders::events.OrderSubmitted`.
- Orders receives `inventory::events.StockReserved`.

When each listener references the other module's event type, the type dependency graph is:

```mermaid
flowchart LR
    Inventory["inventory"] -->|"OrderSubmitted"| Orders["orders"]
    Orders -->|"StockReserved"| Inventory
```

This is still a cycle between **application modules**, even though runtime uses events.

### 21.1. Ask Design Questions Before Refactoring

- Does orders truly need to **import** the reply event?
- Which module owns the ordering workflow and final status?
- Would a dedicated orchestrator module establish clear one-way dependencies?
- Should event/value contracts live in a neutral, stable contract module?
- Which transactions and states must be managed independently?
- Does the updated module graph still align with bounded contexts?

**There is no rule that "all events must live in a shared module."** Moving contracts to a neutral place carries ownership trade-offs; use it when it genuinely improves architecture, not just to turn the analyzer green.

### 21.2. Re-Check Everything After Picking an Approach

When redesigning bidirectional events:

1. Draw the new type dependency graph.
2. Identify public APIs and named interfaces for every edge.
3. Run `ApplicationModules.verify()` to check for cycles.
4. Write producer and consumer tests for the new contracts.
5. Add transaction/DB integration tests if final state spans multiple steps.
6. Add a CI regression test to prevent cycles from returning.

## 22. Creating a Negative Test for verify()

To **prove the architecture gate works**, do not rely on seeing the test pass once.

### 22.1. Red–Green Workflow

1. On a test branch, keep the valid `inventory → orders::events` setup.
2. Add a type reference from `orders` to public API `inventory.ReservationStatus`.
3. If `orders` has `allowedDependencies`, temporarily adjust policy on that test branch only so the **cycle** error can be observed independently of an allowlist error.
4. Run `ModuleArchitectureTests`: expect failure due to `orders → inventory → orders`.
5. Read the violation report to see which edges form the cycle.
6. Remove the reverse dependency, keeping only event producer and consumer.
7. Re-run `verify()`: expect pass assuming no other violations exist.
8. Save the test result as evidence that the quality gate is sensitive to module cycles.

Step 3 never means loosening policies on the main branch. It solely **isolates causes** when specifically testing that cycle detection works rather than hitting an allowlist failure first.

### 22.2. Avoid Broken Negative Tests Using Unused Imports

For example, a class containing only:

```java
import com.acme.shop.inventory.ReservationStatus;
```

without using that type may not emit a dependency strong enough for the analyzer to detect. Add a real field/constructor/method in a compiled class so the check is meaningful.

### 22.3. Why Never Leave Violating Code on the Main Branch?

Leaving intentionally broken classes in production forces the architecture gate permanently red. The right practice is **temporary negative testing to verify the detector**, then reverting and keeping the gate green. Never turn negative test violations into permanent fixtures in production sources.

## 23. CI Quality Gate: Architecture First, Behavior Second

In CI, you can isolate a fast job or step to run architecture verification before expensive integration tests.

```mermaid
flowchart TD
    PR["Pull request / commit"] --> ARCH["Job A: module discovery + verify()"]
    ARCH --> PASS{"Architecture PASS?"}
    PASS -->|No| FIX["Block merge, fix cycle/API"]
    PASS -->|Yes| MODULE["Job B: unit + @ApplicationModuleTest"]
    MODULE --> EVENT["Job C: event, DB, transaction integration"]
    EVENT --> SYS["Selected system/API tests"]
    SYS --> GATE{"All required checks pass?"}
    GATE -->|Yes| REVIEW["Eligible for review/merge"]
    GATE -->|No| FIX
```

**Key point:** this is **quality-gate ordering**, not a rule forcing all JUnit methods into sequential order. Jobs can run in parallel if the team wants speed, provided **merges are blocked whenever required architecture or behavioral/integration gates fail**.

### 23.1. Example Commands with Maven Wrapper

Assuming `ModuleArchitectureTests` is configured as a JUnit 5 test run by Maven Surefire:

```bash
# Check architecture first in a dedicated CI step.
./mvnw -Dtest=ModuleArchitectureTests test

# Run the full suite per configured phases/plugins.
./mvnw verify
```

Notes:

- `-Dtest=...` selects tests according to plugin configuration; verify actual class/package names.
- `verify` does not automatically guarantee all integration tests ran if the project splits profiles, Failsafe, or tasks.
- The pipeline needs matching JDK, Docker/Testcontainers, and test resources.
- Never delete or skip `ModuleArchitectureTests` just to get a pipeline green.

### 23.2. Corresponding Gradle Commands

Example when the `test` task is configured:

```bash
# Run the specific architecture test.
./gradlew test --tests "com.acme.shop.ModuleArchitectureTests"

# Suite assigned to the test task.
./gradlew test
```

If the project defines separate tasks such as `integrationTest`, CI must run those tasks per team policy. Never treat green `test` as proof that all tests ran.

### 23.3. Pipeline Fragment Illustrating Gate Logic

```yaml
# Snippet illustrating the CI concept, not a complete workflow.
jobs:
  architecture:
    steps:
      - run: ./mvnw -Dtest=ModuleArchitectureTests test

  behavior:
    needs: architecture
    steps:
      - run: ./mvnw verify
```

The YAML above **is only an illustrative fragment**: a real runnable workflow needs triggers, runners, source checkout, Java toolchain, permissions, caching, and required infrastructure. Also configure **required checks** in branch protection/merge rules.

### 23.4. Avoid "False Green"

A build can pass without guarding module cycles when:

- The architecture test wasn't discovered or was excluded.
- Maven/Gradle skipped running the task containing the test.
- The test was marked `@Disabled`.
- The module model omitted `orders` or `inventory`.
- CI evaluated results from a different commit.
- Merge rules do not require the architecture job to PASS.
- Only unit tests with mocks ran while `verify()` was skipped.

Check **test reports, executed counts, skipped counts, test names, and commit SHA** rather than trusting a `BUILD SUCCESS` line alone.

## 24. Risk → Verification Traceability Matrix

| ID | Contract / Risk | Required Test | On Violation, What Must Turn Red? |
|---|---|---|---|
| ARCH-01 | Graph has no module cycles | `ModuleArchitectureTests` | Adding `orders → inventory` against existing reverse edge |
| ARCH-02 | No internal package access | `verify()` | Reference `inventory.internal.*` from orders |
| ARCH-03 | Only depend on permitted named interfaces | `verify()` + `allowedDependencies` | Inventory uses orders API outside `orders::events` |
| DISC-01 | Expected modules are detected | `ModuleDiscoveryTests` | Missing module or broken module detection |
| ORD-01 | Invalid input rejected | `OrderSubmissionModuleTests` | Quantity = 0 accepted |
| ORD-02 | Event has right type and payload | `PublishedEvents` | Wrong orderId/productId/quantity or duplicate publish |
| INV-01 | Listener handles `OrderSubmitted` | `InventoryModuleTests` | No outcome on `ReservationStatus` |
| INV-02 | Duplicates cause no wrong durable effect | Consumer/database integration | Two reservations or double stock deduction |
| TX-01 | No processing after producer rollback if contract forbids | Transaction/event integration | Side effect appears despite producer rollback |
| SYS-01 | API reports accurate status | System/API test | HTTP reports "reserved" before consumer completes |
| CI-01 | Architecture gate required on current revision | CI reports/required checks | Gate fails/skips unexpectedly yet merge is allowed |

This is a **verification design matrix**, not a report that tests already ran on a live system. When applying it, fill in real test names, revisions, environment, and actual results.

## 25. Common Misconceptions

### "Spring Boot starts cleanly, so there is no module cycle"

False. The Spring bean graph and the application module type graph differ. A module-level dependency cycle can exist without creating circular constructor injection.

### "Unit tests for both modules pass, so the cycle doesn't matter"

False. Unit tests check logic within mocked boundaries. They do not enforce Spring Modulith's no-cycle rule automatically.

### "Both APIs are public, so bidirectional dependency is valid"

False. Public visibility and allowlists are separate conditions; they do not override the module graph's acyclic rule.

### "Using events automatically eliminates cycles"

False. If each module consumes the other's event type, bidirectional type dependencies still exist.

### "Switching to ALL_DEPENDENCIES makes verify() pass"

False. Bootstrap mode chooses which modules load into TestContext; it does not alter source code or production type relationships.

### "Force the JUnit architecture test to run before every behavioral test method"

Unnecessary and unwise to depend on method order. Instead use a **CI stage/required check** or deliberate build task ordering. The goal is failing fast and never accepting behavioral PASS when architecture FAILS.

### "Green verify() is enough to release"

False. `verify()` does not prove events publish properly, consumers commit data cleanly, or retries/idempotency work.

### "Producer test sees the event, so inventory definitely finished"

False. `PublishedEvents` proves the event was emitted in the test. Listeners might be absent, async, or failing; consumer/integration tests are required.

### "A test sending an event twice and reading boolean true proves idempotency"

Insufficient. Two buggy side effects can still leave a boolean `true`. Assert row counts or durable data state changes, including concurrency where critical.

## 26. Hands-On Exercise: Detecting and Breaking a Cycle

**Context:** Spring Boot application with `orders`, `inventory`, and `notifications`. The mission is to build a controlled cycle, prove `verify()` catches it, then refactor and test behavior.

### Part A — Draw the Graph

1. Create `ShopApplication` at `com.acme.shop`.
2. Create public API `inventory.ReservationQuery`.
3. Have `orders.OrderEligibilityCheck` use that API.
4. Create `orders.events.OrderSubmitted` and expose `@NamedInterface("events")`.
5. Create listener `inventory.internal.OnOrderSubmitted` using `OrderSubmitted`.
6. Draw the graph and explain why a cycle exists even though APIs may be public.

### Part B — Architecture Test First

1. Write `ModuleArchitectureTests` calling `ApplicationModules.of(ShopApplication.class).verify()`.
2. Write `ModuleDiscoveryTests` confirming expected modules are detected.
3. Run the architecture test on the intentionally cyclic code; note the violation type and edges involved.
4. Identify why `OrderEligibilityCheck` logic tests can still pass.
5. Do not loosen policies or expose internal repositories just to remove the cycle.

### Part C — Refactor Around Business Needs

1. Choose one explicit assumption: **immediate stock answer needed** or **only request notification needed**.
2. If immediate: keep a one-way public sync API and remove the reverse type dependency from inventory to orders, or design suitable orchestration.
3. If not immediate: drop the direct `orders → inventory` call; use `OrderSubmission` to publish `OrderSubmitted`.
4. Constrain inventory with `allowedDependencies = "orders::events"`.
5. Redraw the graph and run `verify()` until zero cycles or violations remain.

### Part D — Behavioral Testing After verify

1. Write `@ApplicationModuleTest` for orders.
2. Use `PublishedEvents` to assert one `OrderSubmitted` with matching payload.
3. Write a negative test where quantity ≤ 0 must reject and emit no event.
4. Write a test for inventory, publish the input event, and assert `ReservationStatus.received(orderId)`.
5. Document limits of the in-memory projection.
6. Explain why the producer test does not need to load the consumer in `STANDALONE` mode.

### Part E — Transactions and Integration

1. If implementing real persistence, add producer transactions and after-commit event listeners.
2. Use database integration tests with proper commit/rollback boundaries.
3. Test duplicate events and idempotency against durable data.
4. For async listeners, wait on observable conditions/outcome events instead of fixed sleeps.
5. If using Testcontainers, verify schemas/constraints, not merely container startup.

### Part F — CI Quality Gate

1. Create a mandatory architecture CI step/job.
2. Run unit/module tests after architecture PASS or configure independent required checks.
3. Reintroduce the cycle on a test branch; the architecture job must turn red.
4. Break the event payload; the producer module test must turn red.
5. Drop consumer handling; the consumer test must turn red.
6. Revert and verify all checks PASS on the latest revision.
7. Record report: commit, detected module count, test/skipped counts, introduced faults, and remaining limits.

**Completion criteria:** you can present a cyclic dependency graph, prove `verify()` catches it, redesign it into a valid graph satisfying business needs, and avoid confusing architectural results with behavioral or transactional guarantees.

## 27. Review Questions

**1. What is a module dependency cycle?**

A directed path through application modules returning to the starting module, such as `orders → inventory → orders`.

**2. Why can Spring Boot boot even when the module graph has a cycle?**

Because the Spring bean injection graph differs from the application-module type dependency graph; both cycle types can exist independently.

**3. What is the core verification for module cycles?**

`ApplicationModules.of(ShopApplication.class).verify()` against a properly detected module model.

**4. Should you rely on JUnit `@Test` ordering to guarantee architecture tests run first?**

No. Use a deliberate CI gate or fail-fast build task; merges must require the architecture check to PASS.

**5. If both edges use public APIs, is a cycle permitted?**

Not by default. Public APIs and allowlists are separate rules; cycles remain structural violations to resolve.

**6. Does adding `@NamedInterface` to two opposing events always break a cycle?**

No. If both modules still import each other's event types, the type graph remains cyclic.

**7. What changes in our example when dropping direct calls and only publishing events?**

It removes the `orders → inventory` type dependency edge, while inventory continues using `orders::events` to receive events.

**8. Does a green `verify()` prove inventory reserved stock accurately?**

No. Consumer and database/transaction tests are required for runtime behavior.

**9. Why must module discovery be checked?**

Because a `verify()` run on a model missing modules meant to be protected may not reflect the true application scope.

**10. If `@ApplicationModuleTest` STANDALONE lacks a dependency bean, does that prove a cycle?**

No. It may simply be a bootstrap-scope issue. Analyze the type graph separately with `verify()`.

**11. Why is `PublishedEvents` insufficient for after-commit listeners?**

It observes emitted events; it does not prove the producer committed, the listener executed after commit, or consumer data persisted cleanly.

**12. Does a boolean test `received(orderId) == true` after two events prove durable idempotency?**

No. You must assert real effects on the database or business state capable of verifying processing count, including concurrency where needed.

**13. What approach fits when the domain requires an immediate reservation answer?**

A synchronous public API along a valid dependency direction or explicit workflow orchestration may fit better than fire-and-forget events.

**14. Why must CI verify both architecture and behavior?**

Because behavioral tests can pass while the graph is broken, or the graph can hold while logic/events/transactions fail. Each check protects different contracts.

## Conclusion

**Checking for cycles with `verify()` before behavioral tests** means treating the validity of the **module dependency graph** as an independent quality gate confirmed before accepting results from broader test layers. `ApplicationModules.verify()` catches module dependency cycles, internal API access, and relationships violating `allowedDependencies` within the detected model.

After breaking cycles by redesigning responsibilities, public APIs, named interfaces, or communication directions, continue using `@ApplicationModuleTest` and `PublishedEvents` for producers, consumer tests for listeners, database/transaction integration tests for durable state, and **CI required checks** to stop regressions. **Architecture PASS does not mean Behavior PASS; Behavior PASS does not replace Integration PASS.** This chain of evidence keeps modular monolith boundaries crisp as the Spring Boot application grows.
