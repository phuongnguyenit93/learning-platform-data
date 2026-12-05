# Choosing a Repository or Aggregate as the State Source in Spring Modulith Testing

## 1. The Problem: Which State Proves the System Finished Processing?

In a Spring Modulith application, the `payments` module may publish a `PaymentCaptured` event, while the `orders` module handles it and updates the order to `PAID`. The listener may run after commit or asynchronously. Therefore, successfully publishing an event **does not guarantee** that the new state has been written and is readable.

Spring Modulith provides `Scenario` in the `org.springframework.modulith.test` package to test such flows. After `publish(...)` or `stimulate(...)` triggers a behavior, `andWaitForStateChange(...)` repeatedly reads a value from a state reader function until the success condition is met or a timeout occurs.

The design decision that determines test quality is **choosing the state source**: reading only a single value from a repository, or reloading the entire aggregate to verify business rules? This is the subject of the *State change* chapter in the `SPRING_MODULITH_VERIFICATION_TESTING` module. This skill complements `@ApplicationModuleTest`, event and database testing, and connects with architectural boundary verification and CI quality gates.

After this lesson, you will be able to:

- Distinguish the **state observation source** from the component performing the state change.
- Choose a lightweight repository query or an aggregate based on the verification goal.
- Write a `Supplier` that reads fresh state on each poll and a `Predicate` that accurately identifies the target state.
- Avoid reading stale entities due to persistence context, transactions, or retained references.
- Respect module boundaries when organizing tests, and add architectural verification checks in CI.

## 2. The `Supplier` Is the State Source of `Scenario`

The following example illustrates the general structure; event names and domain components are hypothetical examples:

```java
scenario.publish(new PaymentCaptured(orderId))
        .andWaitForStateChange(
                () -> stateReader.read(orderId),
                state -> isExpectedState(state))
        .andVerify(state -> assertExpectedState(state));
```

Where:

1. `publish(...)` is the **stimulus**: the cause that may lead to a change.
2. `() -> stateReader.read(orderId)` is the `Supplier<S>`: the **state source** re-invoked as needed, which may be a repository method, a query service, or an aggregate load operation.
3. `Predicate<? super S>` is the **completion condition**: it must express the exact state being awaited.
4. `andVerify(...)` is the **final assertion** on the result that satisfied the condition.

```mermaid
flowchart LR
    A["Scenario: publish event / call service"] --> B["Module processes and persists changes"]
    A --> C["Supplier: read state"]
    B -. "commit / update data" .-> D[("Data Source")]
    C --> D
    D --> E{"Predicate true?"}
    E -->|"Not yet"| C
    E -->|"Yes"| F["andVerify: assertion"]
    E -->|"Timeout expires"| G["Test fails"]
```

**Important distinction:** a repository and an aggregate are not necessarily two different ways of storing data. A repository is typically the port for **loading an aggregate** from storage. In this lesson, "choosing a repository or an aggregate" primarily means choosing the **granularity of the observed result and verification condition**:

- **Repository/projection:** directly retrieves a single attribute or status DTO using a dedicated query, such as `Optional<OrderStatus>`.
- **Aggregate:** loads **a fresh version** of the aggregate and evaluates business rules on that object, such as `Optional<Order>`.

Do not interpret "aggregate as state source" as keeping a Java entity reference from before publishing the event and re-reading that same object. With persistence technologies like JPA, a retained object can be a stale snapshot even after the database has changed.

## 3. Criteria for Choosing a State Source

| Test scenario | Preferred source | Reason |
| --- | --- | --- |
| Need to wait for a `processed` flag, `PAID` enum status, or completion timestamp. | Repository/projection query returning only the field to check. | Simple, minimal data, easy to write a clear predicate. |
| Need to prove *multiple properties belonging to the same aggregate* satisfy a domain invariant. | Reload a fresh aggregate on each read and inspect the required properties. | Properties are observed in a single load, expressing domain rules. |
| The externally visible result of a module is an asynchronously updated read model. | Query service or repository of that read model. | Verifies the exact outcome that consumers actually read. |
| Testing a cross-module flow from a consumer perspective. | A query API **publicly owned by the module**. | Avoids coupling tests to another module's internal repositories or entities. |
| Only need to confirm that an event was published. | `Scenario`'s **event** waiting and verification mechanism. | Reading a repository or aggregate does not directly prove an event was published. |
| State lives only in a temporary, unmanaged Java object that is not safely shared. | Design a stable observation port before writing the state test. | A retained object does not guarantee reflection of the system's true state. |

A practical rule is: **choose the smallest source that still completely proves the business requirement**. If you only wait for `status = PAID`, querying a single status is usually enough; if completion requires both `paymentReference` and `paidAt`, you must verify those fields as well. Choose the source based on the **success condition**, not a preference for repositories or objects.

### 3.1. Questions to Ask Before Writing Code

- **Who owns the data?** Does the repository belong to the module under test or another module?
- **Which condition indicates completion?** Does a record exist, does a status hold the target value, or does the full invariant hold?
- **Does the data change between reads?** Asynchronous listeners, post-commit read model updates, or transactional visibility?
- **Where should you read to reflect real behavior?** The source table, a public query API, or a consumer projection?
- **Is each read safe?** Is the query side-effect-free, free of stale entities, and lightweight enough for polling?

## 4. Background Scenario: `PaymentCaptured` Updates an Order

Assume the `orders` module has an `Order` aggregate with a `UUID` ID and an `OrderStatus` enum with `AWAITING_PAYMENT` and `PAID`. The `payments` module publishes a `PaymentCaptured(orderId)` event, and the `orders` module receives the event, updates the order, and commits. The classes below illustrate the contract and are not generated automatically by Spring Modulith:

```java
public enum OrderStatus {
    AWAITING_PAYMENT, PAID
}

public record PaymentCaptured(UUID orderId, String paymentReference) {}

// Abbreviated: real entity/aggregate has its own mappings and business logic.
public class Order {
    private UUID id;
    private OrderStatus status;
    private String paymentReference;

    public OrderStatus getStatus() { return status; }
    public String getPaymentReference() { return paymentReference; }
    public boolean isPaid() {
        return status == OrderStatus.PAID
                && paymentReference != null
                && !paymentReference.isBlank();
    }
}
```

With Spring Data JPA, a repository in the **`orders` module itself** can provide both kinds of reads:

```java
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

interface OrderRepository extends JpaRepository<Order, UUID> {

    // Returns status only; entity/property names must match the project's JPA mapping.
    @Query("select o.status from Order o where o.id = :id")
    Optional<OrderStatus> findStatusById(@Param("id") UUID id);

    // findById(UUID) is inherited from JpaRepository: returns Optional<Order>.
}
```

`@Query` is merely an illustration if the project uses JPA; with JDBC, MongoDB, or another adapter, a repository can still expose an equivalent query API. A module is not forced to use JPA. The common requirement is that **each invocation of `Supplier` re-reads the persisted state**.

## 5. Approach A — Choosing a Repository to Wait for a Simple State

When the requirement is *the order has transitioned to `PAID`*, the `findStatusById(...)` read expresses exactly what needs to be verified at low cost.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class OrderStateFromRepositoryTests {

    @Autowired OrderRepository orders;
    @Autowired OrderFixture fixture;

    @Test
    void paymentMakesOrderPaid(Scenario scenario) {
        // Project-provided fixture; must write and commit the initial state.
        UUID orderId = fixture.createAwaitingPaymentAndCommit();

        assertThat(orders.findStatusById(orderId))
                .contains(OrderStatus.AWAITING_PAYMENT);

        scenario.publish(new PaymentCaptured(orderId, "PAY-001"))
                .andWaitForStateChange(
                        () -> orders.findStatusById(orderId),
                        state -> state.filter(s -> s == OrderStatus.PAID)
                                .isPresent())
                .andVerify(state ->
                        assertThat(state).contains(OrderStatus.PAID));
    }
}
```

Here `OrderFixture` is a **hypothetical test fixture**, not part of the framework. The project needs to implement it in a way compatible with test transactions so that initial data is committed before the event is published. The listener handling `PaymentCaptured` must also be present in the `@ApplicationModuleTest` application context.

Why is an explicit `Predicate` needed? The value returned by `findStatusById` is `Optional<OrderStatus>`. Right before payment, the value is already `Optional.of(AWAITING_PAYMENT)`. The overload taking only a `Supplier` treats a present `Optional` as satisfied, causing the assertion to run too early. Here, the predicate becomes `true` only when the **content** is `PAID`.

**A repository is suitable when:** the state is small, can be queried consistently, and is clearly defined in the module's contract. For a read model outside the module, inject a **public query service** instead of an internal repository.

## 6. Approach B — Choosing an Aggregate to Verify Business Invariants

Suppose `PAID` is only valid when a payment reference is also present. If the test only waits for the `PAID` enum, a bug that omits `paymentReference` could slip through. In that case, loading a fresh aggregate on each observation and checking the invariant is more appropriate.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class OrderStateFromAggregateTests {

    @Autowired OrderRepository orders;
    @Autowired OrderFixture fixture;

    @Test
    void paymentCompletesOrderAggregate(Scenario scenario) {
        UUID orderId = fixture.createAwaitingPaymentAndCommit();

        scenario.publish(new PaymentCaptured(orderId, "PAY-002"))
                .andWaitForStateChange(
                        () -> orders.findById(orderId),
                        candidate -> candidate.filter(Order::isPaid).isPresent())
                .andVerify(candidate -> {
                    Order current = candidate.orElseThrow();
                    assertThat(current.getStatus()).isEqualTo(OrderStatus.PAID);
                    assertThat(current.getPaymentReference()).isEqualTo("PAY-002");
                });
    }
}
```

`Order::isPaid` is an illustrative domain method. It states the **business rule** instead of forcing the test to know every representation detail. `andVerify` still checks the key properties to provide clear failure messages if a regression occurs.

This is the **right** way to use an aggregate:

```java
// Good: each time Supplier runs, it reloads the aggregate from the repository.
() -> orders.findById(orderId)
```

This is an approach that easily leads to misleading results:

```java
// Avoid: an entity fetched before the event may remain a stale snapshot.
Order cachedOrder = orders.findById(orderId).orElseThrow();

scenario.publish(new PaymentCaptured(orderId, "PAY-003"))
        .andWaitForStateChange(
                cachedOrder::isPaid,
                isPaid -> isPaid);
```

`cachedOrder` does not automatically become fresh data just because a listener in another transaction updated the database. Depending on the persistence context, this read may **fail to see** changes or accidentally pass when the test shares a mutable object with production code. Both make tests unreliable.

**An aggregate is suitable when:** the target state involves multiple fields or invariants, you want to observe domain logic on a consistent aggregate snapshot, and reloading the data has acceptable cost. If the aggregate contains lazy collections or a very large entity graph, consider a query projection containing all required fields instead of loading everything.

## 7. Approach C — Using a Query Service or Read Model Across Module Boundaries

In a modular architecture, tests should distinguish two perspectives:

- **Testing inside the `orders` module:** you may inject `OrderRepository` to prepare fixtures and observe the module's own persistence, provided the test resides within the module's scope.
- **Testing from another module:** do not inject `orders.internal.OrderRepository` just to read state. Use a public query API or named interface intentionally exposed by the `orders` module.

Suppose `orders` exposes a DTO:

```java
public record OrderPaymentView(UUID orderId, OrderStatus status,
                               String paymentReference) {

    public boolean complete() {
        return status == OrderStatus.PAID
                && paymentReference != null
                && !paymentReference.isBlank();
    }
}

public interface OrderQueries {
    Optional<OrderPaymentView> paymentViewOf(UUID orderId);
}
```

A consumer module's scenario can observe through that API:

```java
scenario.publish(new PaymentCaptured(orderId, "PAY-004"))
        .andWaitForStateChange(
                () -> orderQueries.paymentViewOf(orderId),
                view -> view.filter(OrderPaymentView::complete).isPresent())
        .andVerify(view -> assertThat(view).isPresent());
```

This example only runs when `OrderQueries`, the event contract, and the necessary modules are included in the test context according to the `@ApplicationModuleTest` configuration; `@ApplicationModuleTest` does not automatically bootstrap every related module by default. Therefore, choose an appropriate bootstrap mode/dependency setting or use a broader integration test for cross-module flows.

A read model may lag behind the source table due to an asynchronous update pipeline. If the guaranteed behavior is *consumers see `PAID`*, observing the read model measures the right contract. If the requirement is *the order write transaction succeeded*, querying the primary storage layer may reflect the state sooner. The two measurements answer **two different questions**.

## 8. Avoiding Stale State Reads: Transactions, JPA, and Observability

Invoking `Supplier` multiple times does not guarantee each read sees fresh data. Common sources of confusion include:

| Issue | Symptom | Resolution |
| --- | --- | --- |
| Holding an `Order` reference before publishing the event. | Predicate keeps reading `AWAITING_PAYMENT` even though DB updated. | Reload the aggregate inside the supplier; do not cache fixture entities. |
| First-level persistence context holds a stale entity. | Calling `findById` again still returns the same managed entity with old state. | Inspect transaction boundaries; ensure each observation uses committed state and a clean persistence context, or read an independent projection. |
| Test holds a long-running transaction with snapshot isolation. | Reads do not see commits from the listener. | Avoid wrapping the whole test in a snapshot-holding transaction when waiting for async state; commit fixtures before the scenario. |
| Listener uses `@TransactionalEventListener(AFTER_COMMIT)`. | Event does not trigger updates as expected. | Ensure the event-publishing flow actually commits; check stimulus and listener transactions. |
| Query goes through a cache or read replica. | State arrives late or never updates within the timeout. | Understand the read source and cache/replication invalidation; pick an observation matching the contract. |
| Aggregate has lazy properties/collections. | Predicate accesses data outside a transaction and throws a lazy initialization exception. | Read a projection with needed fields, fetch eagerly as needed, or structure a properly transactional query method. |

With JPA, `EntityManager` maintains a first-level persistence context. If a test method is wrapped in `@Transactional` from start to finish, `findById(...)` may return an already-managed entity instead of querying the listener's new commit. The specific fix depends on the transaction manager, propagation, and how fixtures work; do not try to fix this by merely increasing the timeout.

Additionally, avoid calling `entityManager.clear()` or `refresh(...)` arbitrarily inside the supplier if it interferes with the test transaction, drops unflushed changes, or affects other assertions. Design a **state reader** that genuinely observes committed state—most simply a repository projection or a dedicated read service with explicit transactions.

### 8.1. Rules for a Good `Supplier`

```java
// Pure read, clear identifier, safe to invoke repeatedly.
() -> orders.findStatusById(orderId)

// Bad: mutating state inside the polled operation.
() -> {
    orders.markAsPaid(orderId); // side effect, writes on every poll!
    return orders.findStatusById(orderId);
}
```

A good supplier has these properties: read-only; publishes no additional events; sends no HTTP commands; consistently uses the same business key; does not depend on mutable test variables; has a query cost proportional to poll frequency; and observes committed state.

## 9. Predicates Must Express **State Reached**, Not **State Exists**

Many queries return a valid value right from the start: count `0`, `Optional.of(AWAITING_PAYMENT)`, an `Order` in pending status, or a DTO with `complete = false`. If you call `andWaitForStateChange(supplier)` without defining a predicate, the default success condition may be broader than intended—for example, a populated `Optional` or non-`null` object is treated as already present.

| Read type | Reliable completion condition |
| --- | --- |
| `Optional<OrderStatus>` | `v -> v.filter(s -> s == OrderStatus.PAID).isPresent()` |
| `Optional<Order>` | `v -> v.filter(Order::isPaid).isPresent()` |
| `Optional<OrderPaymentView>` | `v -> v.filter(OrderPaymentView::complete).isPresent()` |
| `long processedCount` | `count -> count >= expectedCount` |
| `boolean committed` | `committed -> committed` |

In particular, `andVerify(...)` **does not replace** the predicate: the verification callback runs after waiting has already decided the condition is satisfied, and it will not turn a wrong wait condition into a proper wait. Put the business condition into the `Predicate`, and use `andVerify` for clear, detailed failure assertions.

### 9.1. When You Do Not Need to Wait on the Full Aggregate

If the rule is simply `status == PAID`, a scalar query typically:

- avoids loading extra aggregate collections or relationships;
- is less prone to lazy-loading issues when callbacks run outside transactions;
- makes pass/fail conditions explicit and simplifies CI diagnostics.

Conversely, if "paid" entails multiple conditions, checking only the enum can produce a **false positive**. In that case, use the aggregate or a projection containing every field needed for the invariant. A smaller query is pointless if it misses what needs to be guaranteed.

## 10. Timeouts, Test Data, and CI Stability

`Scenario`'s repeated reads require a bounded wait duration. Spring Modulith supports configuring the scenario timeout; for example, you can use `andWaitAtMost(...)` followed by `forStateChange(...)`:

```java
import java.time.Duration;

scenario.publish(new PaymentCaptured(orderId, "PAY-005"))
        .andWaitAtMost(Duration.ofSeconds(5))
        .forStateChange(
                () -> orders.findStatusById(orderId),
                state -> state.filter(s -> s == OrderStatus.PAID)
                        .isPresent())
        .andVerify(state -> assertThat(state).contains(OrderStatus.PAID));
```

The `5`-second duration here is illustrative; the right threshold depends on listener speed, commits, adapters, and the CI environment. Do not use `Thread.sleep(...)` as a substitute, since it adds a fixed delay while still failing to guarantee the state is reached on slow machines.

For stable tests:

1. Generate a distinct ID per scenario to avoid reading records from another run.
2. Commit the fixture in the starting state, then assert that exact starting state.
3. Publish the event or invoke the business API along the production execution path.
4. Wait for a specific state via an appropriate repository, aggregate, or query service.
5. Set a bounded timeout; on failure, log the event ID, aggregate ID, and last observed state value.
6. Clean up test data afterward using a mechanism compatible with async transactions; do not assume test rollback also undoes listener commits.

## 11. Diagnosing Failures by State Source

| Symptom | Questions to investigate | How to fix |
| --- | --- | --- |
| Test stops too early and reports not yet `PAID`. | Does the supplier return an `Optional`/aggregate that already exists from the start? | Use a predicate checking the target value, not merely non-null/present. |
| Test times out even though DB is already `PAID`. | Is there entity caching, a snapshot-holding transaction, or a wrong ID query? | Observe via an independent query projection; check persistence context and transaction boundaries. |
| Test passes even though `paymentReference` is missing. | Did the predicate only check the enum and ignore the invariant? | Observe the aggregate or a DTO with all required fields; assert the invariant. |
| Module test has no listener. | Does the listener live in another module or does the bootstrap omit the dependency? | Adjust integration scope and module test context. |
| CI passes intermittently. | Reused test IDs, uncommitted state, or unstable timing? | Independent fixtures, consistent transactions, reasonable timeouts. |
| Test must import an `.internal` package from another module. | Does the state source cross a public API boundary? | Read through a public API or named interface of the owning module. |

When a state-reading issue is suspected, inspect in parallel: (a) the committed state in storage, (b) the actual value returned by the supplier, and (c) when the listener completes. These three observations distinguish business bugs, transaction issues, and state-source flaws.

## 12. Combining with Architectural Boundary Verification

Choosing the right state source is part of behavioral testing. With Spring Modulith, verification also includes **inter-module dependency rules**. A `Scenario` test can pass even if code imports another module's internal implementation; therefore, independent architectural checks are essential:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTests {

    @Test
    void moduleDependenciesFollowTheRules() {
        ApplicationModules.of(MyApplication.class).verify();
    }
}
```

In real code, replace `MyApplication.class` with your Spring Boot application class. Use declarations like `@ApplicationModule(allowedDependencies = ...)` or `@NamedInterface` when restricting allowed APIs. Together:

- `ApplicationModules.verify()` checks structure, dependency relationships, and boundaries between modules.
- `@ApplicationModuleTest` with `Scenario.andWaitForStateChange(...)` checks observable state changes after behavior/events.
- The pull-request quality gate runs both test suites; timeouts, failed assertions, and dependency violations must fail CI.

For a Gradle project with JUnit tests configured under the `test` task, `./gradlew test` can be placed in CI. Ensuring the database/test infrastructure is ready and all integration tests are picked up by the task is the responsibility of the project configuration.

## 13. Practice Exercises

**Exercise 1 – Choosing a repository:** write a test that publishes `PaymentCaptured` and reads `findStatusById(orderId)` using `Scenario`; the predicate should succeed only when the status equals `PAID`. Explain why `Optional::isPresent` must not be used.

**Exercise 2 – Choosing an aggregate:** extend the payment rule so `PAID` is only valid when `paymentReference` is non-blank. Write a test that loads `Order` on each poll and checks `Order::isPaid`. Introduce a simulated bug that updates only the enum without writing the reference to verify that the new test catches the regression.

**Exercise 3 – Cross-module observation:** switch state reading to `OrderQueries.paymentViewOf(...)` exposed publicly from the `orders` module. Verify that tests still respect `allowedDependencies` and do not import the `orders` module's internal repository from another module's tests.

**Exercise 4 – Stale state:** try fetching `Order` once before publishing the event and using a method reference as the supplier. Analyze why the wait may fail to observe new data. Replace it with reloading from the repository or reading a committed projection, and re-verify the result.

**Completion criteria:** you can justify why you chose a repository/projection or an aggregate, the supplier has no side effects, the predicate matches the domain state, reads avoid stale data, and CI includes both behavioral tests and architectural verification.

## 14. Summary and References

"Choosing a repository or aggregate as the state source" is fundamentally a question of **observation semantics**. A repository/projection fits when you only need a small, specific state. An aggregate fits when you need to verify invariants or multiple related properties. In both cases, you must read sufficiently fresh data, ensure transactions observe commits, and write predicates that mark **state reached**, not merely **record exists**. When a flow crosses module boundaries, prefer public query contracts over internal implementations.

References:

- [Spring Modulith Reference – Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, events, and state changes.
- [Spring Modulith Javadoc – `Scenario`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html): `Scenario` API contract.
- [Spring Modulith Reference – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules` and dependency verification.
- [Spring Data JPA Reference](https://docs.spring.io/spring-data/jpa/reference/): repositories, JPA queries, and data access mechanisms for designing state reads.
