# Using named interfaces to guide developers

In a Spring Modulith application, developers often face three questions before writing code: **which module owns the capability I need?**, **which types from that module am I allowed to use?**, and **how do I know if I just introduced an invalid dependency?** `@NamedInterface` turns those answers into **named architectural contracts** that can be documented right in source code and verified automatically.

This lesson belongs to the **Named interfaces** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track. The goal is using named interfaces not only to "allow imports" but also to **guide newcomers and codebase maintainers**: choosing discoverable API names, providing valid/invalid examples, identifying owners, scoping consumer permissions with `allowedDependencies`, and maintaining `ApplicationModules.verify()`, `@ApplicationModuleTest`, event tests, database/integration tests, and CI quality gates to prevent invalid dependencies or regressions.

> **Core message:** a named interface is an **architecturally exposed API surface**, not a runtime security mechanism, not Java's `module-info.java`, and does not automatically create Spring beans. Its guiding value emerges when **clear names + readable contracts + valid usage examples + automated verification** work together.

## 1. Developers need an "API map" instead of guessing from folders

Suppose an e-commerce project has an `inventory` application module owning stock. Three teams need different capabilities:

- The **`order`** team needs to reserve stock before confirming an order.
- The **`storefront`** team only needs to display estimated availability.
- The **`shipping`** team needs to react when a stock reservation succeeds.

If the `inventory` module exposes `StockRepository`, `StockEntity`, `InventoryService`, and dozens of `public` helpers without stating clear boundaries, a newcomer may pick whichever class is easiest to call rather than the right contract. As a result, `order` reads/writes `inventory`'s database, `storefront` relies on internal transactions, or `shipping` synchronously invokes an operation designed as an event.

A good "API map" should present three distinct entry points:

| Consumer need | Exposed API | Recommended action |
| --- | --- | --- |
| Request reserving a stock quantity | `inventory::reservations` | Call `InventoryReservations`, receive `ReservationResult` |
| Read availability | `inventory::availability` | Call `StockAvailability`; never access repositories directly |
| React to stock having been reserved | `inventory::events` | Listen for `StockReserved` and handle asynchronously when appropriate |
| Change database mapping or allocation algorithm | **Internal part of `inventory`** | Modify inside the owning module; never expose to other modules |

The names `reservations`, `availability`, and `events` are **design decisions based on business capabilities**, not keywords mandated by Spring Modulith. Another project might use `pricing`, `billing`, or `fulfillment`.

## 2. Named interfaces and package structure create living documentation

Suppose the `@SpringBootApplication` class is `com.example.store.StoreApplication`. Under default application module detection, direct subpackages `inventory`, `order`, `storefront`, and `shipping` are modules.

```text
com.example.store
├── StoreApplication.java
├── inventory/                         ← application module: inventory
│   ├── reservations/
│   │   ├── package-info.java         ← @NamedInterface("reservations")
│   │   ├── InventoryReservations.java
│   │   └── ReservationResult.java
│   ├── availability/
│   │   ├── package-info.java         ← @NamedInterface("availability")
│   │   └── StockAvailability.java
│   ├── events/
│   │   ├── package-info.java         ← @NamedInterface("events")
│   │   └── StockReserved.java
│   └── internal/
│       ├── StockEntity.java
│       ├── StockRepository.java
│       ├── ReservationService.java
│       └── AvailabilityService.java
├── order/
│   ├── package-info.java             ← uses only inventory::reservations
│   └── OrderPlacementService.java
├── storefront/
│   ├── package-info.java             ← uses only inventory::availability
│   └── StockDisplayService.java
└── shipping/
    ├── package-info.java             ← uses only inventory::events
    └── ReservationListener.java
```

In a **closed application module**, public types in the root package can belong to the default API (*unnamed interface*), whereas unexposed subpackages are internal. Therefore, types inside `inventory.internal` **do not automatically become module APIs** merely because they are declared `public` to satisfy a framework.

Each `package-info.java` serves as a single place holding **developer-facing guidance** alongside the annotation defining **boundaries for static analysis tools**. When code, JavaDoc, and verification sit side by side, documentation is far less likely to drift from reality than a manually updated static diagram.

## 3. Writing `package-info.java` as a contract usage guide

### Write API: `inventory::reservations`

Create `src/main/java/com/example/store/inventory/reservations/package-info.java`:

```java
/**
 * Entry point for requesting stock reservations for other application modules.
 *
 * <p>Intended consumers: order and flows that genuinely need to reserve stock.
 * Use InventoryReservations instead of StockRepository.
 *
 * <p>reserve(...) mutates state; callers must handle rejection outcomes
 * and release reserved stock if order creation fails.
 *
 * <p>Does not expose JPA entities, repositories, or allocation algorithms.
 */
@org.springframework.modulith.NamedInterface("reservations")
package com.example.store.inventory.reservations;
```

Contract types:

```java
// InventoryReservations.java
package com.example.store.inventory.reservations;

/** Write API: request a stock reservation. */
public interface InventoryReservations {

    /**
     * Attempt to reserve quantity units of sku.
     *
     * @throws IllegalArgumentException if sku is blank or quantity is non-positive
     */
    ReservationResult reserve(String sku, int quantity);
}
```

```java
// ReservationResult.java
package com.example.store.inventory.reservations;

import java.util.UUID;

/** Contract outcome; does not contain StockEntity. */
public record ReservationResult(
        boolean accepted,
        UUID reservationId,
        String reasonCode
) {}
```

In a real system, explicitly define `ReservationResult`'s invariants: for example, when `accepted` is `true`, `reservationId` must be present; when rejected, `reasonCode` must hold a valid value. Enforce these invariants in the constructor or producer tests rather than only mentioning them in documentation.

The name `reservations` and its JavaDoc tell developers this is a **state-mutating operation**, not a stock-level read API. `@NamedInterface` itself does not execute transactions or handle concurrency; those behaviors must be protected by implementations and tests.

### Read API: `inventory::availability`

Create `src/main/java/com/example/store/inventory/availability/package-info.java`:

```java
/**
 * Read-only availability API for user interfaces.
 *
 * <p>Used for informational display; read data does not replace calling
 * reserve(...) with concurrency checks when placing an order.
 */
@org.springframework.modulith.NamedInterface("availability")
package com.example.store.inventory.availability;
```

```java
// StockAvailability.java
package com.example.store.inventory.availability;

/** Read-only API; does not reserve or deduct stock quantities. */
public interface StockAvailability {
    int availableToPromise(String sku);
}
```

This is a separate API because its consumers and semantics differ from `reservations`. A UI page showing "5 items left" **must not be treated as** a guarantee that reservation will succeed; when creating an order, `order` must still invoke `reserve` with consistency checks.

### Event API: `inventory::events`

Create `src/main/java/com/example/store/inventory/events/package-info.java`:

```java
/**
 * Business events exposed by inventory to other modules.
 *
 * <p>Events reflect that a stock reservation has occurred; consumers
 * must handle duplicates, delays, or errors per integration policy.
 */
@org.springframework.modulith.NamedInterface("events")
package com.example.store.inventory.events;
```

```java
// StockReserved.java
package com.example.store.inventory.events;

import java.time.Instant;
import java.util.UUID;

public record StockReserved(
        UUID reservationId,
        String sku,
        int quantity,
        Instant occurredAt
) {}
```

`StockReserved` is an **event data type**; the annotation on the package does not emit events, create event listeners, or guarantee post-commit delivery. The owning module needs event-publishing code plus tests for transaction lifecycle, listeners, and retry/idempotency policies.

### Why is JavaDoc an essential component?

An annotation only knows the name `reservations`; it does not explain whether the method is idempotent, whether `reservationId` is required, or whether events can be redelivered. Developers need **behavioral contracts** alongside structural contracts.

JavaDoc is helpful when it answers: **what it is for, who should use it, data limits, side effects, how errors are reported, and which internal classes to avoid**. There is no need to re-describe repository internals—those are exactly what the named interface hides.

## 4. `allowedDependencies` clarifies guidance for each consuming module

The providing side describes **which API parts are exposed** with `@NamedInterface`. The consuming side describes **which parts it is permitted to use** with `@ApplicationModule(allowedDependencies = ...)`.

In `src/main/java/com/example/store/order/package-info.java`:

```java
/**
 * Order may only request stock reservations via the reservations API.
 * Do not query or update StockRepository directly.
 */
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::reservations"
)
package com.example.store.order;
```

In `src/main/java/com/example/store/storefront/package-info.java`:

```java
/**
 * Storefront only reads availability; it must not reserve stock.
 */
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::availability"
)
package com.example.store.storefront;
```

In `src/main/java/com/example/store/shipping/package-info.java`:

```java
/**
 * Shipping references only exposed inventory events.
 */
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::events"
)
package com.example.store.shipping;
```

An expected permissions table helps newcomers decide before importing:

| Type in `inventory` module | `order` | `storefront` | `shipping` |
| --- | :---: | :---: | :---: |
| `InventoryReservations` | ✅ | ❌ | ❌ |
| `ReservationResult` | ✅ | ❌ | ❌ |
| `StockAvailability` | ❌ | ✅ | ❌ |
| `StockReserved` | ❌ | ❌ | ✅ |
| `internal.StockRepository` | ❌ | ❌ | ❌ |
| `internal.StockEntity` | ❌ | ❌ | ❌ |

The table assumes `inventory` is a **closed module**, the API packages are properly annotated, and the three consuming modules declare `allowedDependencies` as above. If a module needs two API groups, it can declare an array:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "inventory::availability",
        "inventory::events"
    }
)
package com.example.store.reporting;
```

The `reporting` example solely illustrates **multi-named-interface syntax**; using it in a real project requires an actual `reporting` module, valid business needs, and matching tests.

**Point to explain during onboarding:** `inventory::reservations` does not make the entire `inventory` module public. A type can belong to `inventory::events` and still be unusable by `order` because `order` only permits `reservations`.

## 5. "Happy path" examples: call contracts, not implementations

On `order`'s side:

```java
// src/main/java/com/example/store/order/OrderPlacementService.java
package com.example.store.order;

import com.example.store.inventory.reservations.InventoryReservations;
import com.example.store.inventory.reservations.ReservationResult;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacementService {

    private final InventoryReservations inventory;

    public OrderPlacementService(InventoryReservations inventory) {
        this.inventory = inventory;
    }

    public ReservationResult requestStockForOrder(
            String sku, int quantity) {
        return inventory.reserve(sku, quantity);
    }
}
```

Consuming code sees only `InventoryReservations` and `ReservationResult`. The implementation in `inventory.internal` can switch JPA implementations or reservation algorithms without `order` changing imports. In real order-creation flows, handle releasing reservations if subsequent steps fail and test transaction/compensation rules.

On `storefront`'s side:

```java
// src/main/java/com/example/store/storefront/StockDisplayService.java
package com.example.store.storefront;

import com.example.store.inventory.availability.StockAvailability;
import org.springframework.stereotype.Service;

@Service
public class StockDisplayService {

    private final StockAvailability availability;

    public StockDisplayService(StockAvailability availability) {
        this.availability = availability;
    }

    public boolean showAsAvailable(String sku) {
        return availability.availableToPromise(sku) > 0;
    }
}
```

On `shipping`'s side:

```java
// src/main/java/com/example/store/shipping/ReservationListener.java
package com.example.store.shipping;

import com.example.store.inventory.events.StockReserved;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ReservationListener {

    @ApplicationModuleListener
    void on(StockReserved event) {
        // Consume the exposed event by event.reservationId().
        // Real systems need idempotency, retries, and timing tests.
    }
}
```

The first two Spring bean examples assume `inventory` provides interface implementations for DI. The listener example assumes an appropriate event publisher exists; `@NamedInterface` does not configure event emission or populate database records.

```mermaid
flowchart LR
    subgraph PROVIDER["inventory — closed module"]
        A["availability: StockAvailability"]
        R["reservations: InventoryReservations + ReservationResult"]
        E["events: StockReserved"]
        I["internal: services + StockRepository + StockEntity"]
        I --> R
        I --> A
        I --> E
    end
    O["order"] -->|"inventory::reservations"| R
    F["storefront"] -->|"inventory::availability"| A
    S["shipping"] -->|"inventory::events"| E
    O -.->|"invalid"| I
    F -.->|"invalid"| R
```

This diagram is part of **API selection guidance**. Whenever packages, named interface names, or consumption permissions change, update both the representation and verification checks to avoid stale documentation.

## 6. An API discovery workflow for newcomers

When assigned a feature, a developer can follow this **decision flow**:

1. **Ask the business question:** do I want to mutate state, read data, or react to an event that already occurred?
2. **Find the owning module:** for inventory, it is `inventory`, not `order` or `shipping`.
3. **Read the `package-info.java` of exposed APIs:** pick `reservations`, `availability`, or `events` based on their descriptions.
4. **Read the public contract types:** check parameters, return types, errors, side effects, and transaction notes.
5. **Check your module's `allowedDependencies`:** if the needed API is not yet allowed, evaluate the design request before adding it.
6. **Import only types from the right API:** never dip into `internal` packages just to reach a capability faster.
7. **Run architecture and behavioral tests:** check boundary compliance first, then test functionality, transactions, and events matching the change.

A small decision table for onboarding docs:

| If the goal is… | Choose… | Avoid… |
| --- | --- | --- |
| Reserve 3 items for an order in progress | `InventoryReservations.reserve(...)` | Calling `StockRepository.save(...)` from `order` |
| Show "in stock" on a product page | `StockAvailability.availableToPromise(...)` | Calling `reserve(...)` just to check availability |
| Start delivery after stock is reserved | `StockReserved` event type if the flow accepts events | Reading internal entities or calling an unnecessary write API |
| Change stock storage strategy | Code inside `inventory.internal` | Exposing repositories into a named interface |

Named interfaces **do not make decisions for humans**; they make needs and dependency permissions explicit so they can be evaluated during code review.

## 7. Using architectural failures as guided feedback

Set up a JUnit test so developers receive immediate feedback when creating an invalid dependency:

```java
// src/test/java/com/example/store/ModulithArchitectureTest.java
package com.example.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void allModulesUseOnlyPublishedContracts() {
        ApplicationModules.of(StoreApplication.class).verify();
    }
}
```

`verify()` analyzes **the entire application module model** discovered from `StoreApplication`, not limited to modules mentioned in the method name. Among its core rules, it checks dependencies from other modules on unexposed parts of closed modules, `allowedDependencies` restrictions, and dependency cycles.

This test **does not need to boot the full Spring ApplicationContext or query a database** just to check structure. To run, the project needs Spring Modulith core, suitable JUnit dependencies, and a valid application layout.

### Matrix of "right path / wrong path" tests

| Scenario | Expectation | Guidance for the developer |
| --- | --- | --- |
| `order` uses `InventoryReservations` | **PASS** if remaining parts are valid | Selected the right capability and permission |
| `storefront` uses `StockAvailability` | **PASS** if remaining parts are valid | Read API matches screen requirements |
| `shipping` uses `StockReserved` | **PASS** if remaining parts are valid | Consumes the right event type |
| `storefront` uses `InventoryReservations` | **FAIL** | That API is exposed yet outside `storefront`'s `allowedDependencies` |
| `order` uses a `public` type in `inventory.internal` | **FAIL** | Must use the `reservations` contract, not implementations |
| `shipping` uses `StockAvailability` | **FAIL** | If read capability is truly needed, re-evaluate `shipping`'s permissions |
| Remove `@NamedInterface("events")` while `shipping` still references the event | **FAIL** | Event type is no longer in the closed module's exposed API |
| Move a `public` repository into `inventory.reservations` | May **PASS** | Structural checks cannot judge on their own that a repository is a poor API choice |

These outcomes are **illustrative expectations**, not execution logs from the current repository. When constructing failure scenarios, adding a single unused `import` line might not create a bytecode dependency recognized by the tool. Test with an actual field, parameter, signature, or call, then **restore the code after testing**.

To test internal dependency failures, use a simulated type `public` enough for Java to compile; if the class is package-private, `javac` rejects it before the Spring Modulith test runs. Distinguishing **Java access errors** from **module boundary errors** makes guidance feedback accurate.

### Avoid "fixing for a green test" in the wrong way

When a test reports `storefront` is using `InventoryReservations`, do not immediately:

- Switch all of `inventory` to an open module.
- Move repositories from `internal` into an exposed package.
- Delete `allowedDependencies` or open wildcards just to clear the error.
- Remove `ApplicationModules.verify()` from the test suite.

Ask **whether `storefront` really needs to read or reserve stock**. If it only needs display data, switch to `availability`; if a genuinely new ordering capability exists, evaluate responsibility and dependency permissions in design review.

## 8. JavaDoc and architectural docs should guide decisions, not just list types

A list of `public class` names is not enough to guide developers. For each named interface, agree on a standard set of information:

| Information to provide | Example for `inventory::reservations` |
| --- | --- |
| **Purpose** | Request stock reservation before confirming an order |
| **Owner** | Team responsible for the `inventory` module |
| **Intended users** | `order` and similar business flows |
| **Primary contract** | `InventoryReservations.reserve(...)` |
| **Public data types** | `ReservationResult` |
| **Side effects** | May mutate stock state |
| **Errors and exceptions** | Invalid SKU/quantity; insufficient stock; rejection handling |
| **Consistency** | Concurrent update and transaction rules |
| **What not to do** | Call `StockRepository` or modify `StockEntity` from another module |
| **Verification** | Architecture, module, database, and integration tests |

Names and JavaDoc should be clear enough for newcomers to **know what to use without reading the implementation**. However, descriptions must match real behavior: if `reserve` is not idempotent, never write "safe to retry" just because that sounds desirable.

Some projects also generate module and dependency diagrams from Spring Modulith so developers can inspect graphs visually. You can use the documentation tooling in your Spring Modulith version, yet **auto-generated docs do not replace semantic explanations** in JavaDoc and tests. When changing an API, update descriptions, diagrams, and relevant tests together.

## 9. Guiding how to propose a new named interface

When a developer cannot find a needed API, do not assume the answer is `import inventory.internal.*`. A new API proposal should have solid justification:

1. **Concrete need:** which module needs what data or behavior, in which business flow?
2. **Right owner:** does the data/capability belong to `inventory` or another module?
3. **Reuse options:** can `inventory::availability` be safely extended with a read operation, or is a separate API group needed?
4. **Responsibility-based name:** e.g., `inventory::restocking` only when a restocking capability has clear consumers.
5. **Minimal type set:** only necessary interfaces/DTOs/events; never expose entities/repositories/adapters.
6. **Narrow consumption permissions:** update `allowedDependencies` only on modules with genuine need.
7. **Testing guarantees:** structural, producer/consumer, database/event, and CI checks sufficient to detect bad dependencies or broken contracts.

Example: `storefront` wants to know the expected restock date. Do not expose `StockEntity.getNextInboundShipment()` or `InboundShipmentRepository`. A better API would be a read operation `estimatedRestockDate(String sku)` and a public DTO/value type inside `inventory::availability`, **if** business rules allow exposing that information. When a contract has distinct consumers and lifecycle, consider splitting out a dedicated named interface.

**A named interface does not create a per-class allowlist.** Public types placed inside a marked package can widen the API surface beyond intent. Code review must inspect new types—especially public helper classes, internal exceptions, and DTOs returning entities.

## 10. Backing guidance with behavioral tests

A new developer can follow the exact right dependency direction while the implementation is still broken. `ApplicationModules.verify()` does not confirm whether `reserve(...)` works properly, whether listeners receive events, or whether stock stays consistent under concurrent transactions.

Supporting test layers:

| Test layer | Question for developers | Example |
| --- | --- | --- |
| **Architecture tests** | Am I going through the right exposed API? | `order` uses `inventory::reservations`, not `internal` |
| **`@ApplicationModuleTest`** | Does the module boot and provide the contract bean? | `InventoryReservations` is Spring-injected |
| **Contract/unit tests** | Do inputs and outputs match promises? | Negative quantity is rejected; sufficient stock reserves cleanly |
| **Database/integration tests** | Are persistence and transactions accurate? | Never over-reserve stock under contention |
| **Event tests** | Are events emitted with the right payload and handled properly? | `StockReserved` contains valid `reservationId` and `quantity` |
| **Cross-module integration** | Does the consuming module coordinate with the real provider? | `order` receives reservation results and handles compensation when needed |
| **CI quality gate** | Did a change break boundaries or introduce regressions? | Failing mandatory tests block merges |

Example `@ApplicationModuleTest` checking the contract bean from the providing module's side:

```java
// src/test/java/com/example/store/inventory/InventoryModuleTest.java
package com.example.store.inventory;

import com.example.store.inventory.reservations.InventoryReservations;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class InventoryModuleTest {

    @Autowired
    InventoryReservations reservations;

    @Test
    void providesReservationContract() {
        assertThat(reservations).isNotNull();
    }
}
```

This illustrative test assumes `inventory` has a bean implementing `InventoryReservations`; a datasource/test double and appropriate Spring Modulith test dependencies may be needed to boot the module. It verifies **contract wiring**, not quantity rules, transactions, or architecture.

For event contracts, check emitted events using Spring Test/Spring Modulith event testing tools and verify listeners handle duplicates or delays properly. The `events` named interface only exposes types; event interaction quality requires tests for emission timing, transactions, idempotency, and integration failures.

## 11. CI quality gate: turning guidance into unskippable rules

Good documentation can be forgotten; an architecture test running in CI produces **mandatory feedback** whenever code breaks the rules.

Example running the JUnit suite with Gradle:

```bash
./gradlew test
```

Or with Maven:

```bash
mvn test
```

If the project separates integration tests from unit tests, CI must run the matching task/plugin; a single `test` command does not automatically guarantee all integration tests ran. Crucially, the pipeline must **genuinely fail** when mandatory architecture or behavioral tests fail.

A checklist for pull requests:

- [ ] I identified the **owning application module** for the capability instead of directly using internal classes of another module.
- [ ] New imports reference only types in an **exposed named interface or default API** within `allowedDependencies` scope.
- [ ] If I added/renamed a named interface, I updated `package-info.java`, JavaDoc, consuming modules, and architecture tests.
- [ ] If I added a public type to an API package, I reviewed the exposed surface and excluded unnecessary entities, repositories, and adapters.
- [ ] Public signatures do not leak `.internal.` types via generics, parameters, return values, exceptions, or event payloads.
- [ ] I ran `ApplicationModules.verify()` along with `@ApplicationModuleTest`, event, and database/integration tests relevant to the change.
- [ ] I did not widen dependency permissions, turn modules open, or delete tests just to silence warnings without clarifying business needs.

For team collaboration, reviewers can ask: **"Why does the consuming module need this additional named interface?"** and **"If we replace the repository in the owning module, will consuming code still work?"**. Those two questions uncover overly tight designs even when current tests PASS.

## 12. Practice exercise: onboarding a new developer

### Context

You are responsible for onboarding. A colleague is assigned a feature to **display stock in `storefront`**. They notice `inventory.internal.StockRepository` and plan to import it directly because the repository already exists. You must guide them to the right API and protect the decision with tests.

### Tasks

1. **Draw the module map:** describe responsibilities of `inventory`, `storefront`, `order`, and `shipping`; identify who owns stock data.
2. **Name three APIs:** create packages `inventory.availability`, `inventory.reservations`, and `inventory.events`; annotate each with its matching `@NamedInterface`.
3. **Write docs close to code:** each `package-info.java` must state purpose, intended users, side effects, and internal parts not to use.
4. **Keep contracts clean:** define `StockAvailability`, `InventoryReservations`, `ReservationResult`, and `StockReserved`; keep entities and repositories out of public signatures.
5. **Restrict consumers:** allow `storefront` only `inventory::availability`, `order` only `inventory::reservations`, and `shipping` only `inventory::events`.
6. **Write valid code:** create `StockDisplayService` injecting only `StockAvailability`; do not import `inventory.internal`.
7. **Set up the architecture test:** write `ApplicationModules.of(StoreApplication.class).verify()`; verify the architecture is valid.
8. **Create controlled violations:** have `storefront` genuinely depend on a simulated `public` type in `inventory.internal`, then try using `InventoryReservations`; explain why the two errors differ.
9. **Restore and test behavior:** remove violating code, add `@ApplicationModuleTest`, event/database tests, and appropriate integration tests; re-run the suite.
10. **Enforce the CI quality gate:** require the architecture test to PASS on pull request reviews, and update the checklist whenever exposing a new API.

### Guiding answers

**Why should `storefront` use `inventory::availability`?** Because it only needs to **read availability for display**, without needing reservation operations or data mutation rights.

**Why is `@NamedInterface("reservations")` alone insufficient for `storefront` to call `InventoryReservations`?** Because the consuming module also declares `allowedDependencies = "inventory::availability"`, explicitly restricting its dependency permissions.

**Why is a `public` repository in the `internal` package still not a valid entry point?** Because `public` is only Java visibility; in a closed module, unexposed subpackages do not belong to the architectural API.

**What if a developer needs data not yet present in the API?** Clarify the requirement and ask the owning module to add a suitable contract/DTO; never expose entities or repositories to bypass design.

**If `verify()` PASSES, does that guarantee the storefront page displays accurate stock?** No. Behavioral and database/integration tests are needed; `verify()` checks dependency structure, not accurate values or transactions.

### Completion criteria

Learners can look at the name and JavaDoc of a named interface to **choose the right API without reading repositories**, explain why an internal import is wrong, write `allowedDependencies` for consuming modules, observe `ApplicationModules.verify()` catch invalid dependencies, and wire checks into CI.

## 13. Takeaways

**A named interface becomes a developer-guidance tool when it clearly describes an exposed capability paired with dependency rules.** Name interfaces by business responsibility, write JavaDoc in `package-info.java`, expose minimal contract types, keep entities/repositories/implementations internal, restrict each consuming module with `allowedDependencies`, and use **`ApplicationModules.verify()`** as automated feedback. Combine **`@ApplicationModuleTest`**, event, database, and integration tests to protect behavior, then enforce all required conditions in the **CI quality gate**. Architectural documentation then becomes more than passive reading: it steers newcomers onto the right path and makes invalid dependencies hard to slip past code review.

### References

- [Spring Modulith Reference — Application Modules and Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
