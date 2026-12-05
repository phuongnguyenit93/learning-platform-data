# Reading State Through a Module's Public API in Spring Modulith

## 1. Why Must the State Read Source Respect Module Boundaries?

In a Spring Modulith application, each application module owns its business logic and data. For example, the `orders` module publishes an `OrderPlaced` event, and the `inventory` module processes it to reserve stock. Once the listener finishes, the record inside `inventory` transitions from `PENDING` to `RESERVED`.

An integration test could inject `inventory.internal.ReservationRepository` and call `findByOrderId(...)` to check whether the data changed. While sometimes convenient, if the test is written from the perspective of **another module**, accessing an internal repository blurs architectural boundaries. It also couples the test to `inventory`'s private storage layout: changing a JPA entity, table name, or repository can break the consumer's test even when the business contract has not changed.

The solution is **reading state through a public API exposed by the owning module**, such as `ReservationQueries.findByOrderId(orderId)` returning a DTO containing only the necessary data. The test scenario observes the exact state that a legitimate consumer is permitted to read.

This topic belongs to the *State change* chapter of `SPRING_MODULITH_VERIFICATION_TESTING`: building skills with `@ApplicationModuleTest`, event testing, database testing, and integration testing; while verifying boundaries with `ApplicationModules` and inter-module dependency rules to form a CI quality gate.

**After this lesson, you will be able to:**

- Distinguish a module's public API from implementations and repositories in its `internal` package.
- Design query interfaces and state DTOs expressive enough to represent domain outcomes.
- Write `Scenario.andWaitForStateChange(...)` to observe state through a public API after an event.
- Explain why correlation IDs, accurate predicates, commits, transaction visibility, and timeouts are essential.
- Use `@NamedInterface` and `allowedDependencies` to control the dependency surface.
- Identify tests that pass yet violate architecture or inspect the wrong module's state.

## 2. What Does a Module Expose and What Does It Keep Internal?

Consider the structure of an e-commerce application:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderPlaced.java
│   └── internal
│       └── OrderRepository.java
└── inventory
    ├── package-info.java
    ├── ReservationQueries.java
    ├── ReservationSnapshot.java
    ├── ReservationStatus.java
    └── internal
        ├── ReservationQueriesAdapter.java
        ├── ReservationRepository.java
        ├── Reservation.java
        └── OrderPlacedListener.java
```

This is an **illustrative structure**, not a mandatory layout for every Spring Modulith project. Under default package-based module detection, types in a **module's root package** generally belong to the module's public API; subpackages are considered internal components unless explicitly exposed via a named interface.

| Component | Owner | Should a consumer module depend on it directly? |
| --- | --- | --- |
| `ReservationQueries` in `inventory` | `inventory` module | Yes, if the contract allows it. |
| `ReservationSnapshot`/`ReservationStatus` in the API | `inventory` module | Yes, if they are public contract types. |
| `inventory.internal.ReservationRepository` | `inventory` module | No; it is an implementation detail. |
| `inventory.internal.Reservation` (JPA entity) | `inventory` module | No; do not use as a cross-module API. |
| `orders.events.OrderPlaced` intentionally exposed | `orders` module | Yes, if the receiving module is permitted to depend on it. |
| `OrderPlacedListener` in `inventory.internal` | `inventory` module | No; consumers send events, never call listeners directly. |

**A public API does not have to be a REST API.** In Spring Modulith, it can be an in-process Java interface, an event class/record, a query service, or a named interface. A REST controller may call the public query API, but HTTP is not a prerequisite for an API to be considered public between modules.

### 2.1. Dependency Rules for Event Contracts

If `orders.events` is a subpackage used for event contracts, you can declare a named interface:

```java
// File: com/example/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

In `inventory`'s root package, an illustrative configuration for permitted dependencies:

```java
// File: com/example/shop/inventory/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events")
package com.example.shop.inventory;
```

The value `orders::events` denotes the named interface `events` of the module named `orders`; substitute the actual module and interface names. If `inventory` needs other APIs from `orders`, explicitly expose and allow them in the dependency design. Never open up all dependencies just to make a single test run.

**Note on dependency direction:** `inventory` may know `orders`'s public event; `orders` has no reason to import `inventory.internal.ReservationRepository` to force reservation state. The receiving module decides how to update its own state.

## 3. Designing a Public Query API That Exposes Only Needed State

Assume stock reservation has one status per `orderId`:

- `PENDING`: request received, processing not yet finished.
- `RESERVED`: requested quantity successfully reserved.
- `REJECTED`: processing finished with a rejection reason.

Design an immutable DTO to return the result:

```java
// File: com/example/shop/inventory/ReservationStatus.java
package com.example.shop.inventory;

public enum ReservationStatus {
    PENDING, RESERVED, REJECTED
}
```

```java
// File: com/example/shop/inventory/ReservationSnapshot.java
package com.example.shop.inventory;

import java.util.UUID;

public record ReservationSnapshot(
        UUID orderId,
        String sku,
        int requestedQuantity,
        int reservedQuantity,
        ReservationStatus status,
        String reason) {

    public boolean reservationCompleted() {
        return status == ReservationStatus.RESERVED
                && reservedQuantity == requestedQuantity;
    }
}
```

```java
// File: com/example/shop/inventory/ReservationQueries.java
package com.example.shop.inventory;

import java.util.Optional;
import java.util.UUID;

public interface ReservationQueries {
    Optional<ReservationSnapshot> findByOrderId(UUID orderId);
}
```

`Optional.empty()` means no reservation exists yet for the queried ID. `Optional.of(snapshot)` means a record exists; it **does not prove** the reservation workflow completed. Returning a `record` prevents callers from arbitrarily mutating module state by modifying fields on a JPA entity.

A well-designed API exposes **enough data to express the contract**, without leaking storage concerns such as JPA-managed entities, `EntityManager`, transactions, or table names. The `reason` field here is illustrative domain information; if an application holds sensitive data, the DTO should restrict fields strictly to consumer needs.

### 3.1. Adapter Implementation Lives Inside the Data-Owning Module

An example implementation using Spring Data JPA:

```java
// File: com/example/shop/inventory/internal/ReservationQueriesAdapter.java
package com.example.shop.inventory.internal;

import java.util.Optional;
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.inventory.ReservationQueries;
import com.example.shop.inventory.ReservationSnapshot;

@Service
class ReservationQueriesAdapter implements ReservationQueries {

    private final ReservationRepository repository;

    ReservationQueriesAdapter(ReservationRepository repository) {
        this.repository = repository;
    }

    @Override
    @Transactional(readOnly = true)
    public Optional<ReservationSnapshot> findByOrderId(UUID orderId) {
        return repository.findByOrderId(orderId)
                .map(reservation -> new ReservationSnapshot(
                        reservation.getOrderId(),
                        reservation.getSku(),
                        reservation.getRequestedQuantity(),
                        reservation.getReservedQuantity(),
                        reservation.getStatus(),
                        reservation.getReason()));
    }
}
```

`ReservationRepository` and the aggregate getters are merely illustrative application contracts; they are **not** auto-generated by Spring Modulith. The adapter translates internal data into API types. It can use JPA, JDBC, MongoDB, or query a read model depending on requirements.

In a system with many lazy associations, design a query/projection to fetch all needed fields within an appropriate read transaction. For large datasets, avoid loading an entire JPA entity graph just to inspect a status enum.

**Architectural point:** `ReservationQueries` belongs to the public API; `ReservationQueriesAdapter` and the repository remain in the internal package. Consumers know only the interface and DTO, allowing the owning module to change its persistence mechanism without changing the state-reading contract.

## 4. From Event to Observable State via the API

Suppose the `orders` module publishes an event after creating an order:

```java
// File: com/example/shop/orders/events/OrderPlaced.java
package com.example.shop.orders.events;

import java.util.UUID;

public record OrderPlaced(UUID orderId, String sku, int quantity) {}
```

A listener in `inventory` receives the event, invokes an application service, and transitions the reservation to `RESERVED`. The handler and service live inside the `inventory` module, executing inside an appropriate write transaction. There is no need to grant `orders` access to the inventory repository.

```mermaid
flowchart LR
    A["orders: publishes OrderPlaced"] --> B["inventory: event listener"]
    B --> C["inventory.internal: update service"]
    C --> D[("Reservation DB")]
    E["Consumer / module test"] --> F["inventory.ReservationQueries"]
    F --> D
    F --> G{"status is RESERVED\nand quantity matched?"}
    G -->|"Yes"| H["Expectation met"]
    G -->|"Not yet"| F
```

When event handling can be asynchronous, the event is published before the state becomes observable. If the listener uses `@TransactionalEventListener(phase = AFTER_COMMIT)`, it also depends on the commit of the transaction containing the event. If a worker thread writes its own data, that write transaction must finish before a query on another thread observes `RESERVED`.

In practice, the *event contract* and the *query contract* can belong to two different modules. Tests must respect the real dependency direction. For a listener inside `inventory`, a **consumer event** contract test typically lives in the `inventory` module and triggers by publishing `OrderPlaced`; an end-to-end test may start from `orders`'s public ordering API and observe `inventory`'s public API.

## 5. `@ApplicationModuleTest` Reading State Through the Public API

The sample below illustrates a test for the `inventory` module. An assumed fixture prepares a `PENDING` reservation and commits before the scenario runs. Types such as `ReservationFixture`, `OrderPlaced`, `ReservationQueries`, and `ReservationSnapshot` were introduced earlier or are project-provided components; import them from their actual packages.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class ReservationStatePublicApiTests {

    @Autowired ReservationQueries reservationQueries;
    @Autowired ReservationFixture fixture;

    @Test
    void orderPlacedEventuallyReservesStock(Scenario scenario) {
        UUID orderId = fixture.createPendingAndCommit("SKU-42", 2);

        assertThat(reservationQueries.findByOrderId(orderId))
                .get()
                .extracting(ReservationSnapshot::status)
                .isEqualTo(ReservationStatus.PENDING);

        scenario.publish(new OrderPlaced(orderId, "SKU-42", 2))
                .andWaitAtMost(Duration.ofSeconds(5))
                .forStateChange(
                        () -> reservationQueries.findByOrderId(orderId),
                        snapshot -> snapshot
                                .filter(ReservationSnapshot::reservationCompleted)
                                .isPresent())
                .andVerify(snapshot -> {
                    ReservationSnapshot value = snapshot.orElseThrow();
                    assertThat(value.orderId()).isEqualTo(orderId);
                    assertThat(value.sku()).isEqualTo("SKU-42");
                    assertThat(value.status())
                            .isEqualTo(ReservationStatus.RESERVED);
                    assertThat(value.reservedQuantity()).isEqualTo(2);
                });
    }
}
```

`ReservationFixture` is an **application-built test helper**. `createPendingAndCommit(...)` must actually commit the initial state, not merely call `saveAndFlush(...)` inside an open test transaction. When a listener reads the record in another transaction, uncommitted data may be unavailable.

Execution sequence:

1. Fixture creates a `PENDING` reservation with a unique `orderId` and commits, then the test verifies the starting point via the API.
2. `Scenario.publish(...)` triggers the event. The listener in `inventory` must be present in the test context with proper transaction/async mechanics.
3. `Supplier` calls `reservationQueries.findByOrderId(orderId)` on each observation, receiving a fresh DTO snapshot.
4. The predicate returns `true` only when `reservationCompleted()` holds—meaning status is `RESERVED` **and** reserved quantity matches requested quantity.
5. `andVerify(...)` receives the satisfied snapshot to assert related fields.
6. If the timeout expires before the predicate becomes true, the test fails; investigate the listener, transaction, read source, or predicate.

**Why read the public API even inside a test belonging to the owning module?** It simultaneously protects the consumer-facing contract, catching adapter or query-mapping bugs even when the internal repository wrote correctly. A smaller unit test can inspect the domain aggregate directly; the two test levels serve different goals.

### 5.1. Watch Out for the Default Wait Condition

An example prone to stopping too early:

```java
scenario.publish(new OrderPlaced(orderId, "SKU-42", 2))
        .andWaitForStateChange(
                () -> reservationQueries.findByOrderId(orderId))
        .andVerify(snapshot ->
                assertThat(snapshot.orElseThrow().status())
                        .isEqualTo(ReservationStatus.RESERVED));
```

If the query returns `Optional.of(PENDING)` right at the start, the supplier-only overload treats a **populated** `Optional` as meeting the success condition. The assertion runs immediately and fails, because it cannot take over the job of waiting. Only an explicit predicate like `snapshot -> snapshot.filter(ReservationSnapshot::reservationCompleted).isPresent()` expresses the true target state.

### 5.2. If State Does Not Exist Yet When the Event Is Published

Not every application pre-creates a `PENDING` record. Some listeners create the reservation only upon receiving the event; beforehand, the query returns `Optional.empty()`. The example predicate still works:

```java
scenario.publish(new OrderPlaced(orderId, "SKU-99", 1))
        .andWaitForStateChange(
                () -> reservationQueries.findByOrderId(orderId),
                snapshot -> snapshot.filter(
                        s -> s.status() == ReservationStatus.RESERVED
                                && s.reservedQuantity() == 1)
                        .isPresent())
        .andVerify(snapshot -> assertThat(snapshot).isPresent());
```

While the supplier returns `Optional.empty()`, the predicate evaluates to `false`; once the listener creates the `RESERVED` record with the right quantity, it becomes `true`. Use this scenario only if the listener itself is responsible for creating the reservation and the test has provisioned the corresponding stock state.

## 6. Why Not Read Another Module's Repository, Entity, or Schema Directly?

An anti-pattern in consumer tests:

```java
// Assume this code is inside a test of the orders module (consumer of inventory).
import com.example.shop.inventory.internal.ReservationRepository;

@Autowired ReservationRepository reservationRepository;

assertThat(reservationRepository.findByOrderId(orderId)).isPresent();
```

There are two problems. First, the code depends on another module's `internal` package, violating Modulith rules. Second, the assertion only proves a reservation **exists**, not that stock was successfully reserved. Worse, if the test fetches a JPA entity before the event and keeps the reference, state can become stale.

A clearer way to express the contract:

```java
@Autowired ReservationQueries reservationQueries;

scenario.publish(new OrderPlaced(orderId, "SKU-42", 2))
        .andWaitForStateChange(
                () -> reservationQueries.findByOrderId(orderId),
                state -> state.filter(ReservationSnapshot::reservationCompleted)
                              .isPresent())
        .andVerify(state ->
                assertThat(state.orElseThrow().status())
                        .isEqualTo(ReservationStatus.RESERVED));
```

The replacement snippet still needs a test context containing the listener. Having an `orders` test import `ReservationQueries` must also be allowed by the actual **dependency direction**. In a pure event-driven architecture, `orders` is not necessarily permitted to depend on `inventory`: in that case, move cross-module observation to an **application-wide integration test** or an orchestrating module with a clear contract, rather than adding an invalid dependency just so a test compiles.

### 6.1. Comparing Read Sources

| Source | Best suited for | Risks / limitations |
| --- | --- | --- |
| Internal repository of **the same module** | Detailed unit/integration tests of the data-owning module. | Tightly coupled to persistence; does not verify what consumers see via the API. |
| Public query API returning a DTO | Contract-based module tests; cross-module integration tests. | Must design a rich enough DTO and handle transactions/read models. |
| Public query API returning `boolean` / enum | Simple state expectations, e.g., `isReserved(orderId)`. | Can miss invariants if only checking a single flag. |
| Module/application HTTP API | Testing out-of-process contracts or the web layer. | Adds network, serialization/auth, and latency; not always needed for in-JVM module tests. |
| Direct DB table access from another module | Only purpose-built tooling/infrastructure, never as a default. | Coupled to schema, crosses ownership, hard to refactor. |
| Cached JPA entity from before publishing event | Should not be used for waiting on async state. | May read the same stale state indefinitely. |

**A public query service does not automatically guarantee isolation or fresh data.** It only defines access boundaries and the contract; the implementation must still read the right source, transaction, and observable state by design.

## 7. Transaction Visibility When Reading Through a Public API

`Supplier` runs repeatedly yet can keep receiving stale state. Common causes include:

- **Fixture uncommitted:** a listener on another thread/transaction cannot see the initial reservation.
- **`AFTER_COMMIT` listener didn't run:** the event-publishing transaction didn't commit or rolled back.
- **Stale persistence context:** repository returns a managed entity loaded prior to the event.
- **Snapshot isolation:** a long-running read transaction misses new writer commits.
- **Cache/replica:** query API reads a read model or replica lagging behind primary.
- **Wrong ID:** event updated order A's reservation, while supplier keeps querying order B.

When you need to ensure each poll has a chance to observe fresh commits, design the reader to use **short read transactions**, without sharing an old persistence context across the entire test. In Spring, a reader bean with `@Transactional(readOnly = true)` usually works when no outer test transaction is active; if a long-running read transaction exists, re-evaluate propagation and isolation.

Example of an isolated read transaction when genuinely required:

```java
@Transactional(
        readOnly = true,
        propagation = Propagation.REQUIRES_NEW)
public Optional<ReservationSnapshot> findByOrderId(UUID orderId) {
    return repository.findByOrderId(orderId).map(this::toSnapshot);
}
```

This is only an **illustrative adapter method body**; import `@Transactional`/`Propagation` and implement mapping in real code. `REQUIRES_NEW` has overhead and is not mandatory in every project. Calling a `@Transactional` method via self-invocation without going through a Spring proxy skips propagation; verify actual transaction boundaries.

Avoid calling `EntityManager.clear()` or `refresh(...)` arbitrarily inside a supplier to force fresh state, as that can drop unflushed test changes. Designing a query DTO that reads committed state is usually easier to control.

## 8. Reliable Wait Conditions for Public State

The API is the **observation source**, while the predicate defines the **business target**. Without the right predicate, even a public API can be misused.

| API return value | Recommended predicate | Reason |
| --- | --- | --- |
| `Optional<ReservationSnapshot>` | `v -> v.filter(ReservationSnapshot::reservationCompleted).isPresent()` | Requires both target status and reserved quantity. |
| `Optional<ReservationStatus>` | `v -> v.filter(s -> s == RESERVED).isPresent()` | Waits for the target status itself, not mere record presence. |
| `boolean isReserved` | `reserved -> reserved` | Valid if the API returns `true` only upon completion. |
| `long reservedCount` | `count -> count >= target` or `== target` | Choose based on minimum vs. exact invariant. |
| `List<ReservationSnapshot>` | `list -> !list.isEmpty() && list.stream().allMatch(ReservationSnapshot::reservationCompleted)` | Prevents `allMatch` from returning `true` on an empty list. |

**Never place inside a predicate** database writes, event publication, HTTP commands, or DTO mutations. It gets evaluated many times while waiting; side effects interfere with the very behavior under test.

### 8.1. Success Target and Terminal Failure Branch

If `REJECTED` is also a terminal state, a test expecting `RESERVED` can wait for either terminal state and let the assertion accept only success:

```java
scenario.publish(new OrderPlaced(orderId, "SKU-42", 2))
        .andWaitForStateChange(
                () -> reservationQueries.findByOrderId(orderId),
                state -> state.filter(s ->
                        s.status() == ReservationStatus.RESERVED
                        || s.status() == ReservationStatus.REJECTED
                ).isPresent())
        .andVerify(state -> {
            ReservationSnapshot value = state.orElseThrow();
            assertThat(value.status()).isEqualTo(ReservationStatus.RESERVED);
            assertThat(value.reservedQuantity()).isEqualTo(2);
        });
```

Upon observing `REJECTED`, the scenario stops and the assertion fails immediately, distinguishing a business inability to reserve stock from a timeout caused by an inactive listener. Use this only if `REJECTED` is genuinely a final state in the scenario; if retries from `REJECTED` to `RESERVED` exist, this condition would stop too early.

## 9. Keeping the Public API Contract Stable and Useful

A cross-module query contract should have these traits:

1. **Stable identifiers:** use explicit business IDs/correlation IDs, never guess the "latest" record.
2. **Persistence-independent return types:** use published DTOs/records/enums; avoid exposing Hibernate proxies or lazy collections to consumers.
3. **Clear state semantics:** distinguish absent, in-progress, succeeded, and failed.
4. **Consistent reads:** if a predicate checks multiple fields, return them in a single snapshot or consistent contract.
5. **Clear access scope:** read APIs expose only needed data; never turn a query API into a state-mutating command.
6. **Acceptable cost:** lightweight projections indexed by business ID; avoid loading huge aggregate graphs on every poll.
7. **Controlled versioning/refactoring:** renaming DTOs/enums or adding states requires assessing impact on consumers and tests.

If the test requirement is "another module actually sees the new state", observe **that module's exact query API**, even if it reads an eventually consistent projection. If you only need to verify the primary aggregate committed inside the owning module, an internal repository test also has value, though it answers a different question.

Specifically, a public API returning `RESERVED` at one instant does not prove state will remain valid forever. When durable invariants matter, add tests for subsequent state transitions and duplicate/rollback handling.

## 10. Module Boundary Verification and Quality Gates

Checking state through a public API is a design convention. To stop invalid dependencies from creeping in during refactors, Spring Modulith lets you verify structure:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTests {

    @Test
    void respectsPublicModuleContracts() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is a hypothetical Spring Boot configuration class. `verify()` checks module dependency relationships against the discovered model; when `@ApplicationModule(allowedDependencies = ...)` and `@NamedInterface` are configured, they clarify permitted dependency boundaries. Behavioral tests only prove data reads right; architecture tests catch invalid package/module imports that happy paths overlook.

A quality gate can be structured as:

```mermaid
flowchart TD
    A["Pull request"] --> B["ApplicationModules.verify()"]
    B -->|"PASS"| C["@ApplicationModuleTest: event → public query state"]
    C -->|"PASS"| D["Integration tests with required database/broker"]
    D -->|"PASS"| E["Quality gate passes"]
    B -->|"FAIL"| F["Block: invalid dependency"]
    C -->|"FAIL"| G["Block: broken listener/query/state"]
    D -->|"FAIL"| H["Block: integration regression"]
```

In a Gradle project with corresponding tests configured under the `test` task, for instance you can run:

```bash
./gradlew test
```

If integration tests reside in another task, CI must run that task too. `Scenario` timeouts must be finite and grounded in valid latency; never use `Thread.sleep(...)` to guess when data has changed.

A stable test should capture in failure reports: event and aggregate IDs, expected state, last state from the API, handler commit timestamp, and transaction errors if any. When investigating, compare the primary DB against public query output to determine whether the fault is in the writer or the read model.

## 11. Diagnosing When the Public API Fails to Return Expected State

| Symptom | Possible cause | How to fix |
| --- | --- | --- |
| Internal repository wrote `RESERVED`, yet API returns `PENDING`. | Faulty mapper/projection, reader cache, or stale transaction. | Inspect query implementation, snapshot, cache, and commit. |
| Test times out and listener does not appear in logs. | Module bootstrap missing handler; event not dispatched; `AFTER_COMMIT` had no commit. | Check context, event type, and publisher transaction. |
| Test finishes too early on `PENDING`. | Predicate checks `Optional.isPresent()` or non-null. | Wait specifically for `RESERVED` and quantity invariant. |
| Consumer test code imports `inventory.internal`. | Dependency crosses module boundary. | Switch to public API, fix dependency direction, or move test to integration scope. |
| API returns `Optional.empty()` forever. | No record yet, wrong ID, or listener created no state. | Cross-check event order ID, DB, and handler. |
| API returns `REJECTED`, test only waits for `RESERVED`. | Rejection business branch completed. | Inspect `reason` and terminal-state strategy. |
| Test passes locally but fails in CI. | Race, shared fixture IDs, uncommitted transaction, too-low timeout. | Isolate fixtures, measure latency, and verify visibility. |

**Do not "quick-fix" by calling an internal repository directly from a consumer test.** If the goal is verifying the public query contract, bypassing the API blinds the test to adapter or projection bugs. If the goal is testing persistence logic, put an internal test inside the owning module.

## 12. Practice Exercises

**Exercise A — Designing the contract:** identify which fields a consumer needs to confirm a reservation completed. Create `ReservationQueries` and `ReservationSnapshot` in the public package while keeping `ReservationRepository` and the JPA entity inside `internal`.

**Exercise B — Testing via the public API:** create a committed `PENDING` fixture, publish `OrderPlaced` with `Scenario`, wait for `reservationCompleted()` via the query API, and assert `orderId`, SKU, and quantity. Explain why `Optional.isPresent()` is insufficient.

**Exercise C — Breaking the mapper:** on a practice branch, intentionally make the adapter always return `PENDING` even when the DB is `RESERVED`. Confirm the public API test catches the bug while a repository-only test might still pass. Revert the mapper.

**Exercise D — Guarding boundaries:** try letting the `orders` module import `inventory.internal.ReservationRepository`. Run `ApplicationModules.verify()` to observe the error. Fix it using events and public contracts rather than loosening rules just to make a test pass.

**Exercise E — Named interface:** declare `orders::events` and constrain `inventory`'s dependencies with `allowedDependencies`. Check which imports are permitted and which are blocked during module verification.

**Exercise F — Transaction visibility:** using an async listener, create an uncommitted fixture and observe the failure. Then build a properly committed fixture and a reader returning fresh snapshots per poll; compare the outcomes.

**Completion criteria:** state is read through a contract published by the owning module, predicates express the exact expected state, data is committed and observable, tests do not import disallowed internal implementations, and CI catches both behavioral bugs and invalid dependencies.

## 13. Takeaways and References

"Reading state through a module's public API" means **choosing the exact observation surface a legitimate consumer is allowed to use**. A public query interface and DTO preserve boundaries, decouple from persistence, and make tests genuine contract verifications. Combining `Scenario.andWaitForStateChange(...)` with clear predicates, proper transaction visibility, and `ApplicationModules.verify()` protects both business outcomes and Modulith structure.

References:

- [Spring Modulith — Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html): how to organize modules, public APIs, and named interfaces.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): verifying inter-module dependencies and `ApplicationModules.verify()`.
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, and waiting for state changes.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event communication and listeners.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): transaction-bound events and commit phases.
