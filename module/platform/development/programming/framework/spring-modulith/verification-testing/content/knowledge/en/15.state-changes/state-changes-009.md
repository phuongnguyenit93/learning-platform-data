# Avoiding Direct Internal Field Access for Assertions in Spring Modulith

## 1. The Problem: Right Data, Wrong Boundary

Suppose the `payments` module publishes a `PaymentCaptured` event, and the `orders` module receives it and updates the order from `AWAITING_PAYMENT` to `PAID`. When writing a test, it can be tempting to access a field like `OrderEntity.paymentStatus` or `orders.internal.OrderRepository` and assert that the value changed in the database.

This approach may return the right result in one version of the application, yet it creates a **dependency on internal representation**. When the `orders` module changes its entity structure, splits tables, switches to another aggregate, or changes persistence mechanisms while preserving its public contract, tests in other modules break unnecessarily. Worse, reading a field from a Java entity loaded before the event ran can yield misleading conclusions because **in-memory object state is not guaranteed to be committed state**.

In the *State change* chapter of `SPRING_MODULITH_VERIFICATION_TESTING`, the goal is to verify behavioral outcomes via `@ApplicationModuleTest`, events, databases, and integration, while using `ApplicationModules` and dependency rules to preserve architectural quality in CI.

**Core principle:** a test at a **module boundary** should assert **business outcomes observable through a permitted API**, rather than directly inspecting private fields/state or repositories belonging to another module's implementation.

After this lesson, you will be able to:

- Distinguish assertions about **business contracts** from assertions about **implementation details**.
- Explain why accessing private fields, using reflection, or importing `internal` packages is unsuitable for cross-module contract tests.
- Design public query APIs/DTOs and domain methods to verify the exact expected state.
- Write `Scenario.andWaitForStateChange(...)` with a clear read source and predicate.
- Identify when internal inspection is permitted in a module's own unit tests versus when black-box boundaries must be kept.
- Combine behavioral testing with `ApplicationModules.verify()` and CI quality gates.

## 2. What Is an "Internal Field" and Why Should It Be Avoided?

In this context, *internal fields* include state representations that the owning module has never publicly committed to exposing:

- `private` or package-private fields of an aggregate/entity, such as `OrderJpaEntity.statusCode`.
- Getters or methods on classes placed inside an `orders.internal` package, even if the method carries a `public` modifier.
- Repositories, `EntityManager`, SQL tables, or column names belonging solely to the module's implementation.
- Mutable listener fields or caches, such as `listener.lastProcessedOrderId`, when not part of a formal business contract.
- Internal data extracted via `ReflectionTestUtils.getField(...)` or Java Reflection.

Not every Java API marked `public` constitutes the **public API of an application module**. In Spring Modulith's package-based organization, types in a module's root package normally form the API surface, while types in subpackages are internal by default unless intentionally exposed via a named interface.

| Target read by test | What the assertion actually proves | Limitations |
| --- | --- | --- |
| `order.statusCode` via reflection | One internal field currently holds a specific value. | Fragile across refactors; may read a stale entity; bypasses the contract. |
| `orders.internal.OrderRepository.findById(id)` from another module | Data in internal persistence meets a condition. | Crosses module boundary; does not guarantee public queries reflect it. |
| `orders.OrderQueries.paymentOf(id)` | Consumer is permitted to read a status DTO. | Must check business conditions on the DTO, not just `isPresent`. |
| `OrderPaymentView.completedSuccessfully()` | Payment completion contract is satisfied. | Requires a method accurately capturing domain invariants. |
| Mock listener received `on(event)` | A handler was invoked. | Does not prove database committed or new state is observable. |

**Not all internal checks are strictly forbidden.** Unit tests placed *inside the owning module itself* may inspect aggregates, entities, and repositories to catch algorithmic or mapping bugs. What must be avoided is treating those details as the **assertion contract for tests outside the module**, especially in cross-module event-driven flows.

## 3. Distinguishing Three Test Levels and Appropriate Assertions

| Level | Goal | Recommended read/assertion |
| --- | --- | --- |
| **Domain unit test** of `orders` | Verify state-transition rules inside the aggregate. | Business methods, getters/domain invariants; may inspect necessary details of the same module. |
| **`@ApplicationModuleTest`** of `orders` | Events, listeners, repository/transactions, and query API work together properly. | Publish events and observe state via public API or a module-owned port. |
| **Cross-module integration test** | Legitimate consumer sees business outcomes after an event/use case. | Public query API, read model, or official interface of the target module; never import `internal` repositories. |

A test class is not bad merely because it uses a repository. Repositories still have roles in **fixtures, adapters, and module-internal tests**. The distinction is **what contract this test protects, which boundary it stands at, and what it is allowed to depend on**.

For example, `orders` may unit-test `Order.markPaid()` directly to verify payment reference handling and status guards. Yet a `shipping` module test should not grab `OrderJpaEntity` and read `statusCode` via reflection just to decide whether shipping can proceed.

## 4. Example Design: From `PaymentCaptured` to `OrderPaymentView`

Assume the following package structure:

```text
com.example.shop
├── ShopApplication.java
├── payments
│   ├── events
│   │   ├── package-info.java
│   │   └── PaymentCaptured.java
│   └── internal
│       └── PaymentService.java
└── orders
    ├── package-info.java
    ├── OrderQueries.java
    ├── OrderPaymentView.java
    ├── OrderStatus.java
    └── internal
        ├── PaymentCapturedListener.java
        ├── OrderPaymentService.java
        ├── OrderRepository.java
        ├── JpaOrderQueries.java
        └── OrderJpaEntity.java
```

This is an illustrative layout, not the only Spring Modulith structure. `orders` depends solely on the exposed `payments.events.PaymentCaptured` contract instead of accessing `payments`'s private database.

### 4.1. Exposing Events via a Named Interface

```java
// File: com/example/shop/payments/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.payments.events;
```

```java
// File: com/example/shop/payments/events/PaymentCaptured.java
package com.example.shop.payments.events;

import java.util.UUID;

public record PaymentCaptured(UUID orderId, String transactionId) {}
```

If the `orders` module is only permitted to depend on this named interface, an illustrative declaration is:

```java
// File: com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "payments::events")
package com.example.shop.orders;
```

The names `payments`, `orders`, and `events` must match the module/interface names discovered by Spring Modulith in the actual application. Not every project needs `allowedDependencies`; when constraints are declared, they explicitly define which contracts the receiving module may use.

### 4.2. Query API Returning a Snapshot Instead of a JPA Entity

The following `public` declarations live in **separate Java files**:

```java
// File: com/example/shop/orders/OrderStatus.java
package com.example.shop.orders;

public enum OrderStatus {
    AWAITING_PAYMENT, PAID, PAYMENT_FAILED
}
```

```java
// File: com/example/shop/orders/OrderPaymentView.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPaymentView(
        UUID orderId,
        OrderStatus status,
        String transactionId,
        Instant paidAt) {

    public boolean completedSuccessfully() {
        return status == OrderStatus.PAID
                && transactionId != null
                && !transactionId.isBlank()
                && paidAt != null;
    }
}
```

```java
// File: com/example/shop/orders/OrderQueries.java
package com.example.shop.orders;

import java.util.Optional;
import java.util.UUID;

public interface OrderQueries {
    Optional<OrderPaymentView> paymentOf(UUID orderId);
}
```

`OrderPaymentView` is an **immutable query DTO**. It represents what external callers are allowed to know without exposing JPA-managed entities, version columns, lazy associations, mutating methods, or internal table status codes.

Important point: assertions may read the *public components of the DTO* such as `status()`, `transactionId()`, `paidAt()`, or invoke `completedSuccessfully()`. That **does not constitute** direct internal field access: the module intentionally promoted those values into its contract.

A clean contract exposes only the fields consumers genuinely need. If column names, intermediate statuses, or sensitive details are unnecessary, do not add them to the DTO solely to serve tests.

## 5. Implementing the Adapter Inside the Owning Module

`OrderQueries` can be implemented by an adapter in `orders.internal`. Example with JPA:

```java
// File: com/example/shop/orders/internal/JpaOrderQueries.java
package com.example.shop.orders.internal;

import java.util.Optional;
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import com.example.shop.orders.OrderQueries;
import com.example.shop.orders.OrderPaymentView;

@Service
class JpaOrderQueries implements OrderQueries {

    private final OrderRepository repository;

    JpaOrderQueries(OrderRepository repository) {
        this.repository = repository;
    }

    @Override
    @Transactional(readOnly = true)
    public Optional<OrderPaymentView> paymentOf(UUID orderId) {
        return repository.findById(orderId).map(order ->
                new OrderPaymentView(
                        order.getId(),
                        order.getStatus(),
                        order.getTransactionId(),
                        order.getPaidAt()));
    }
}
```

`OrderRepository` and `OrderJpaEntity` are **hypothetical domain/persistence components** implemented by the application. The adapter is allowed to know them because it resides inside the `orders` module; consumers see only the interface and DTO.

This is the proper place to:

- Translate internal enums/value objects into contract values.
- Keep JPA mappings, schemas, and transaction mechanics inside the module.
- Return a state snapshot containing enough fields for business predicates.
- Pick a lightweight query projection when loading the full entity is unnecessary.

If a test touches the entity directly instead of `OrderQueries`, mapping bugs inside `JpaOrderQueries` can slip past. Testing through the public API catches state-reading bugs as well, not just state-writing bugs.

### 5.1. Why Can Asserting on an Internal Getter Still Be Wrong?

The snippet below does not access a `private` field directly, yet still depends on the target module's implementation:

```java
// Anti-pattern if this test belongs to ANOTHER module:
OrderJpaEntity entity = internalRepository.findById(orderId).orElseThrow();
assertThat(entity.getStatus()).isEqualTo(OrderStatus.PAID);
```

`getStatus()` may be `public`, yet `OrderJpaEntity` still lives in `orders.internal`. Java visibility modifiers do not erase Spring Modulith's module boundaries. Thus, "replacing a `field` with a getter" is **not enough** for a valid contract test.

## 6. Common Assertion Anti-Patterns

### 6.1. Using Reflection to Extract Private Fields

```java
import org.springframework.test.util.ReflectionTestUtils;

// Unsuitable for cross-module contract testing.
Object rawStatus = ReflectionTestUtils.getField(orderEntity, "statusCode");
assertThat(rawStatus).isEqualTo("PAID");
```

There are three weaknesses: the test depends on a field name, bypasses the module's API, and may read a stale object. If the module refactors `String statusCode` into an enum or value object while keeping `OrderQueries` unchanged, the test breaks over an irrelevant internal detail.

Specifically, reflection can **evade** static dependency checks because class/field names are resolved from strings at runtime. Do not rely on `ApplicationModules.verify()` to catch all reflection usage; code review and test conventions remain necessary.

### 6.2. Reading Another Module's Internal Repository

```java
// Anti-pattern in a test placed outside the orders module.
import com.example.shop.orders.internal.OrderRepository;

@Autowired OrderRepository orders;

assertThat(orders.findById(orderId)).isPresent();
```

Beyond violating module boundaries, the test only confirms *the record exists*. It does not prove `PAID` or a valid transaction ID. If a test needs a repository to prepare internal fixtures, keep it inside the owning module's tests or use a dedicated helper authorized by design.

### 6.3. Reading State from Mutable Listener Variables

```java
// Anti-pattern: this is not a committed state source.
assertThat(listener.getLastProcessedOrderId()).isEqualTo(orderId);
```

The listener may have set a field upon entry while its database transaction rolled back. The variable could also be overwritten by a concurrent event. Contract tests should read outcomes from a stable query API rather than inspecting transient diagnostic fields on a bean.

### 6.4. Retaining an Entity From Before the Event Was Processed

```java
OrderJpaEntity cached = repository.findById(orderId).orElseThrow();

scenario.publish(new PaymentCaptured(orderId, "TX-410"))
        .andWaitForStateChange(
                () -> cached.getStatus(),
                status -> status == OrderStatus.PAID);
```

Even in an internal test within the same module, this supplier keeps reading the same in-memory entity. When the listener runs on another thread/transaction and commits, `cached` does not refresh automatically. When waiting for async state, the supplier must re-read committed state through an appropriate port.

### 6.5. Asserting Only That the DTO Exists

```java
// Insufficient: Optional.of(AWAITING_PAYMENT) also satisfies isPresent().
snapshot -> snapshot.isPresent()

// Better: snapshot reflects completed payment business semantics.
snapshot -> snapshot.filter(OrderPaymentView::completedSuccessfully)
                    .isPresent()
```

`andVerify(...)` is the final assertion and **cannot fix a predicate that exited too early**. Wait for the exact business state rather than merely waiting for a record to appear.

## 7. Proper Testing with `Scenario.andWaitForStateChange(...)`

Suppose a listener inside `orders` receives `PaymentCaptured` and updates state. A test for the `orders` module can publish the event and observe state via `OrderQueries`, avoiding reliance on `OrderJpaEntity` or persistence field names.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class OrderPaymentContractTests {

    @Autowired OrderQueries queries;
    @Autowired OrderFixture fixture;

    @Test
    void capturedPaymentIsVisibleThroughPublicApi(Scenario scenario) {
        UUID id = fixture.createAwaitingPaymentAndCommit();

        assertThat(queries.paymentOf(id))
                .get()
                .extracting(OrderPaymentView::status)
                .isEqualTo(OrderStatus.AWAITING_PAYMENT);

        scenario.publish(new PaymentCaptured(id, "TX-411"))
                .andWaitAtMost(Duration.ofSeconds(5))
                .forStateChange(
                        () -> queries.paymentOf(id),
                        value -> value.filter(
                                OrderPaymentView::completedSuccessfully)
                                      .isPresent())
                .andVerify(value -> {
                    OrderPaymentView current = value.orElseThrow();

                    assertThat(current.orderId()).isEqualTo(id);
                    assertThat(current.status()).isEqualTo(OrderStatus.PAID);
                    assertThat(current.transactionId()).isEqualTo("TX-411");
                    assertThat(current.paidAt()).isNotNull();
                });
    }
}
```

This example relies on hypothetical contract types:

- `OrderFixture` is a project helper; `createAwaitingPaymentAndCommit()` must genuinely create and commit the initial state.
- `PaymentCaptured` is an event contract declared in `payments`'s public package.
- `OrderQueries` is a public API belonging to the `orders` module.
- The event listener, repository, and transaction infrastructure must be present in the test context. `@ApplicationModuleTest` does not automatically start every other module.
- `Duration.ofSeconds(5)` is only an illustrative deadline; pick a threshold matching your application and CI environment.

**What is protected?** The test runs from event to the `PAID` domain outcome, verifying the public query API's mapping, `orderId` correlation, and key values. Internal entity/schema changes that preserve the contract will not force test updates merely because a field was renamed.

### 7.1. Step-by-Step State Assertion Flow

```mermaid
flowchart TD
    A["Fixture commits: AWAITING_PAYMENT"] --> B["Scenario.publish(PaymentCaptured)"]
    B --> C["orders listener processes and commits"]
    B --> D["OrderQueries.paymentOf(orderId)"]
    C --> E[("orders persistence")]
    D --> E
    E --> F{"Snapshot.completedSuccessfully()?"}
    F -->|"false, time left"| D
    F -->|"true"| G["andVerify public DTO fields"]
    F -->|"timeout expires"| H["Test fails"]
```

The test has two layers of conditions:

1. **Wait predicate:** `completedSuccessfully()` decides when the state has been reached.
2. **Result assertions:** `status()`, `transactionId()`, and `paidAt()` provide clear diagnostic failures if the contract is violated.

Both operate strictly on **public-API DTOs**, with zero coupling to JPA entities.

### 7.2. When the Target State Is More Complex Than One Enum

Waiting solely for `status == PAID` can yield a false positive if business rules require a transaction ID and payment timestamp. The `completedSuccessfully()` predicate encapsulates the condition:

```java
public boolean completedSuccessfully() {
    return status == OrderStatus.PAID
            && transactionId != null
            && !transactionId.isBlank()
            && paidAt != null;
}
```

Not every application must expose this helper method on the DTO. Tests can write the predicate against public fields if that matches the consumer contract. However, a semantically named method prevents duplicating rules across multiple consumers; when invariants evolve, update the API and tests together with the contract.

Note: a DTO method can only evaluate data contained in the snapshot. If business rules require invariants that cannot be surfaced in the DTO, design an appropriate higher-level API or add internal domain tests instead of forcing consumers to read private fields.

## 8. Internal Testing: What Is It Allowed to Know?

Distinguish these two examples.

**Aggregate unit test inside the `orders` module:**

```java
@Test
void markPaidSetsDomainState() {
    Order order = Order.awaitingPayment(orderId);

    order.markPaid("TX-412", clock.instant());

    assertThat(order.isPaid()).isTrue();
    assertThat(order.paymentReference()).isEqualTo("TX-412");
}
```

`Order`, `markPaid(...)`, and `paymentReference()` are illustrative domain APIs. A test inside the same module can check implementation details when needed to catch domain bugs; yet it should still favor **behavior and invariants** over reflecting into private fields. Renaming an internal field should not break domain tests when behavior is unchanged.

**Module contract test from outside `orders`:**

```java
OrderPaymentView view = queries.paymentOf(orderId).orElseThrow();

assertThat(view.completedSuccessfully()).isTrue();
assertThat(view.transactionId()).isEqualTo("TX-412");
```

The second test only needs to see what `orders` promised. It has no need to know `OrderJpaEntity` or how statuses map to database columns. If the test resides in a consumer module, importing `OrderQueries` must also be allowed by the dependency direction. In architectures where consumers cannot depend directly on `orders`, place the contract test at an integration scope or inside a module authorized to use the API.

### 8.1. When Is Direct Repository/DB Inspection Necessary?

It is sometimes necessary within **tests of the owning module itself**:

- Verifying JPA mappings, unique constraints, and migrations.
- Verifying transaction rollbacks or persistence-layer concurrency.
- Verifying that a query adapter builds the right DTO for edge-case data.
- Verifying cleanup, fixtures, and indexes/queries for technical operations.

These are **white-box persistence tests**, distinct from cross-module contracts. Never turn a private DB test into a production dependency path between two modules. Nor should private field names serve as the sole proof of business completion.

## 9. Reading Accurate State After Transactions and Async Events

Avoiding internal field access solves only the **architectural issue**. Tests must still read accurate state after the listener commits.

Situations to guard against:

| Risk | Symptom | Approach |
| --- | --- | --- |
| Listener runs `@Async`. | Immediate assertion after publish sees initial state. | Use `Scenario.andWaitForStateChange(...)` with an explicit predicate. |
| Listener uses `AFTER_COMMIT`. | Event hasn't triggered handler because originating transaction hasn't committed. | Place stimulus inside a transaction that actually commits. |
| Fixture only called `saveAndFlush`, without commit. | Listener on another thread cannot see the record. | Prepare committed initial state before publishing the event. |
| Reader retains stale JPA entity. | Database is `PAID` yet supplier keeps seeing old state. | Query fresh snapshot/projection via the read API. |
| Read transaction holds old snapshot. | Repeated queries keep returning initial value. | Inspect isolation/transaction boundaries; avoid holding a long transaction across the wait. |
| Read model or replica updates slowly. | Public API reflects state later than primary DB. | Wait for consumer-visible state and pick timeout per contract. |
| Predicate only checks `isPresent()`. | Test exits before state is reached. | Check target condition `completedSuccessfully()`. |

A public query adapter usually uses a short read transaction to build the DTO. If a test is wrapped in a long-running transaction and calls the reader inside the same persistence context/snapshot, `@Transactional(readOnly = true)` joins the active transaction by default. When a fresh read transaction is required, design the adapter or test boundary with appropriate propagation and verify against the real database; do not blindly sprinkle `REQUIRES_NEW` on every query.

### 9.1. Diagnosing by Evidence, Not Reflection

When a test times out, check:

1. Do `orderId` and the published event type match the listener?
2. Was the listener bootstrapped in `@ApplicationModuleTest`?
3. Did the listener's transaction commit or roll back?
4. Does the public query return `Optional.empty()`, old state, or a `PAID` DTO missing fields?
5. Does the primary DB already hold new data while the adapter misses it, or did the writer fail to update?
6. Does the predicate enforce a wrong invariant or wait for an unreachable state?
7. Is the timeout sufficient for legitimate latency in the CI environment?

Log `orderId`, last state from the query API, and commit timestamps, without reading private fields via reflection to investigate. When deep persistence diagnosis is needed, do it in internal module tests or proper observability tools rather than leaking implementation access into cross-module contract tests.

## 10. Structural Verification with `ApplicationModules.verify()`

A passing state test does not guarantee code respects boundaries. Spring Modulith enables verifying structure and dependencies:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void respectsApplicationModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is a hypothetical Spring Boot application class. With `@NamedInterface("events")` and `@ApplicationModule(allowedDependencies = ...)`, verification catches dependencies from other modules reaching unexposed or disallowed packages/APIs.

However:

- `verify()` analyzes the dependency structure discovered by Spring Modulith; it does not automatically validate whether assertions are business-meaningful.
- String-based/reflection field access may not appear as a static dependency visible to architecture checks.
- Accessing a repository from **the owning module itself** may be architecturally valid yet still unsuitable when testing the public contract.

Therefore, **behavioral testing**, **structural verification**, package conventions, and **code review** complement one another; none completely replaces the others.

## 11. CI Quality Gate to Prevent Behavioral and Boundary Regressions

An effective quality gate protects all three aspects:

1. **Valid module graph:** run tests using `ApplicationModules.of(...).verify()` to check dependencies.
2. **Valid state contracts:** run `@ApplicationModuleTest` with `Scenario` and predicates on public query APIs; timeouts or failed assertions must fail the test.
3. **Valid persistence/integration:** run tests requiring databases, transactions, async executors, read models, or brokers at the appropriate scope.

For a Gradle project with JUnit tests configured in the `test` task, for example:

```bash
./gradlew test
```

If the project has a separate task or test suite for integration tests, CI must run that task too. Do not assume all integration tests live inside `test`.

Criteria to avoid flaky tests:

- Fixtures create data with unique IDs and committed initial state.
- Listeners and required dependencies are present in the test context.
- Suppliers read state via a stable API capable of observing fresh commits.
- Predicates carry domain meaning, and timeouts are finite and evidence-based.
- Assertions verify exact correlation IDs and related fields to prevent cross-test false passes.
- Failure reports retain final state and correlation ID without exposing sensitive payment details.
- Reviewers can confirm consumer tests **never import `internal` packages or read private fields via reflection**.

```mermaid
flowchart TD
    A["Pull request"] --> B["ApplicationModules.verify()"]
    B -->|"PASS"| C["Contract test: Scenario + public query"]
    C -->|"PASS"| D["Integration/persistence tests"]
    D -->|"PASS"| E["Quality gate passes"]
    B -->|"FAIL"| F["Dependency violation"]
    C -->|"FAIL"| G["Broken state / API contract"]
    D -->|"FAIL"| H["Write / read / transaction failure"]
```

## 12. Comparison Scenario: Changing Implementation Without Changing Contract

Suppose order data is initially stored as `status_code VARCHAR` in a single table. After refactoring, the `orders` module moves to a value object and a separate payments table. The two testing styles respond differently:

| Internal change | Test accessing internal field/repository | Test via public query API |
| --- | --- | --- |
| Rename `statusCode` to `paymentState`. | Reflection `getField("statusCode")` fails. | No change needed if `OrderPaymentView` stays unchanged. |
| Change schema from one table to multiple tables. | SQL/ORM consumer test breaks. | Adapter handles mapping; consumer still reads DTO. |
| Migrate from JPA to JDBC. | JPA-coupled consumer test breaks. | API keeps contract; adapter changes. |
| Add intermediate internal status `CAPTURE_CONFIRMED` before `PAID`. | Brittle assertion on intermediate field fails. | Predicate waits for public `PAID` status. |
| Adapter returns wrong `paidAt` even though DB is right. | Repository test may still pass. | Public contract test catches the regression. |

The advantage is not merely fewer test edits—it is that tests fail **precisely when consumers are impacted**. When the public API intentionally changes, consumer tests should be updated alongside the new contract rather than clinging to legacy shapes indefinitely.

## 13. Practice Exercises

**Exercise A — Spotting field-coupled tests:** take a test reading `OrderJpaEntity.statusCode` via `ReflectionTestUtils`. List its hidden couplings to field names, data types, and transactions. Rewrite it to read `OrderQueries.paymentOf(orderId)`.

**Exercise B — Accurate predicates:** create an `AWAITING_PAYMENT` order and publish `PaymentCaptured`. Compare waiting on `Optional::isPresent` versus `OrderPaymentView::completedSuccessfully`; explain why the first can exit early.

**Exercise C — Broken mapping:** intentionally make the adapter return `paidAt = null` even though the entity recorded `PAID`. Confirm a status-only test might pass while a contract test relying on `completedSuccessfully()` fails. Revert the mapping.

**Exercise D — Internal vs. cross-module testing:** write a unit test for `Order.markPaid()` inside the module and an `@ApplicationModuleTest` publishing an event and reading the DTO. Point out each test's responsibility and the bugs each catches.

**Exercise E — Architecture:** experimentally import `orders.internal.OrderRepository` from the `shipping` module; run `ApplicationModules.verify()` and analyze the violation. Switch to an allowed public surface or place a properly scoped application-wide integration test; revert the experimental change.

**Exercise F — Stale state:** fetch the entity once before the event and use a getter inside the supplier. Compare with a query service reading a committed snapshot on each poll, explaining the effects of JPA caching and transaction isolation.

**Completion criteria:** tests at module boundaries never use reflection, private fields, or another module's internal repositories; predicates wait for accurate business outcomes; read sources see commits; and CI verifies both state contracts and module dependencies.

## 14. Summary and References

Avoiding direct internal field access for assertions **does not mean stopping data verification**. It means verifying at the **right abstraction level and ownership boundary**: internal unit tests inspect domain details when needed, while cross-module contract/integration tests read data through official APIs. Combining snapshot DTOs, clear predicates, `Scenario.andWaitForStateChange(...)`, and `ApplicationModules.verify()` protects both domain outcomes and architecture.

References:

- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html): module organization and API surface.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): verifying dependencies, named interfaces, and module rules.
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, and state changes.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): inter-module coordination via events.
- [Spring Framework — Testing Utilities](https://docs.spring.io/spring-framework/reference/testing.html): testing utilities, including reflection helpers and their intended scope.
