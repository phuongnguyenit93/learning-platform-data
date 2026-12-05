# Isolating the Event Publication Registry in Spring Modulith Testing

## 1. Why Does the Registry Cause Module Tests to Affect Each Other?

Spring Modulith can use the **Event Publication Registry** to record application event publications that need to be tracked for their corresponding listeners. When configured with durable storage, publication records can **outlive a single test method, a Spring `ApplicationContext`, or an application run**.

This is an important feature for event-flow reliability, but it is also a source of **state leakage between tests**.

Imagine test A publishes `PaymentCaptured`. The `orders` listener intentionally throws an exception to test failure handling; a publication remains **incomplete** in the registry. Test B restarts the application against the same database to test a different order. If the configuration includes a mechanism to reprocess outstanding publications, the event from A may be processed while B is running.

When that happens, B may:

- Receive extra events it did not create.
- Observe unexpected records or side effects.
- Hit unique constraint or lock errors caused by the old publication.
- Pass falsely if it only counts total events or orders.
- Time out randomly because listeners, executors, or the database are busy processing work from the previous test.

**Isolating the event publication registry** ensures that each scenario knows **which publications belong to it, which listener targets must handle them, what the publication state is before and after the stimulus, and when cleanup or intentional replay happens**.

This lesson belongs to the *Test isolation* chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` unit. The unit covers verifying application boundaries with `ApplicationModules` and dependency rules, practicing `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates to prevent invalid dependencies and regressions.

After this lesson, you will be able to:

1. Distinguish **published event**, **registry-tracked publication**, **completed listener**, and **observable business state**.
2. Identify the storage scope and lifecycle of the registry in module/integration tests.
3. Use correlation IDs and listener targets to isolate publications belonging to the right scenario.
4. Design fixtures, transactions, and test probes capable of verifying incomplete/completed states without test-order dependency.
5. Test failures, restarts, resubmission/replay, and idempotency in an intentionally isolated environment.
6. Combine registry testing with `Scenario`, public query APIs, `ApplicationModules.verify()`, and CI.

## 2. What Does the Registry Track?

An application event can have **multiple listeners**. When Spring Modulith's registry mechanism is enabled and a listener is eligible for tracking, the system needs to know whether the event publication to **each listener/target** has been handled successfully.

Distinguish these four concepts:

| Concept | Evidence | Do Not Infer |
| --- | --- | --- |
| **Published event** | `ApplicationEventPublisher.publishEvent(event)` was called; in tests, events can be captured with `PublishedEvents`. | That listeners have finished or state has committed. |
| **Registered publication** | The registry stores publication info per event/target and associated transaction. | That all targets have received or completed it. |
| **Publication completed** | The registry marks or records target completion according to the current mechanism and configuration. | That all downstreams, brokers, projections, and read replicas have converged. |
| **Business state visible** | Public query APIs return the expected post-processing state/invariant. | That the registry has no incomplete publications left or that the event cannot be replayed. |

Terms like *incomplete*, *outstanding*, *completed*, and how records are stored/retained/deleted can vary by Spring Modulith version and registry provider. Therefore, tests should check the **observable contract** and retention configuration rather than assuming every provider has identical tables, columns, or status enum sets.

### 2.1. One Event Can Create Multiple Publications

For example, the `payments` module publishes `PaymentCaptured`, and two different modules receive it:

```mermaid
flowchart LR
    E["PaymentCaptured(eventId = E1)"] --> R["Event Publication Registry"]
    R --> P1["Target orders listener"]
    R --> P2["Target analytics listener"]
    P1 --> O["orders: PAID"]
    P2 --> A["analytics: payment projection"]
    P1 --> C1["Publication orders completed"]
    P2 --> C2["Publication analytics completed / still pending"]
```

If `orders` finishes processing while `analytics` fails, **you must not conclude the entire event was fully processed just because the order is `PAID`**. A registry test must specify *which target* is being verified, instead of merely asking "is there a record for this event?"

Typically, observable identity can be thought of as:

```text
Business correlation:
    eventId / transactionId / orderId

Publication target:
    listener identifier or target identifier

Publication lifecycle:
    registered -> processing -> completed
                    |
                    +-> incomplete if completion is not confirmed
                          -> may be resubmitted per configuration
```

The diagram above is a **conceptual model**, not a fixed public state machine for every implementation. For instance, one provider may retain completed publications for auditing, while another provider or retention policy may delete them after completion.

### 2.2. The Registry Does Not Automatically Make Events Exactly-Once

The registry helps track and support reprocessing of incomplete publications. However, it **does not eliminate** the possibility of a listener receiving the same event multiple times, especially if a handler committed business data and then failed before marking the publication completed.

Therefore:

- Publication tracking is **delivery/processing reliability infrastructure**.
- Idempotency and unique constraints protect **business side effects**.
- Tests must verify both if the contract requires "never write twice."

A test that only sees the publication completed can miss a duplicate receipt; a test that only sees `PAID` can miss a publication that is still pending.

## 3. Transaction Boundaries Determine What Lives in the Registry

With a properly tracked listener and a durable registry, a flow can be visualized as follows:

```mermaid
sequenceDiagram
    participant Test as Scenario / service
    participant Tx as Publisher transaction
    participant Reg as Registry persistence
    participant L as Listener
    participant DB as Business database
    participant Read as Read API

    Test->>Tx: Publish PaymentCaptured
    Tx->>Reg: Record publication for matching targets
    Tx->>Tx: COMMIT publisher
    Tx-->>L: Dispatch after commit
    L->>DB: Update order in separate transaction
    L->>DB: COMMIT business state
    L->>Reg: Mark publication completed
    Test->>Read: Poll by orderId
    Read->>DB: SELECT fresh snapshot
    DB-->>Read: PAID
```

This is a **conceptual illustrative flow**, not a guarantee of exact ordering across all registry operations in every version, listener type, and transaction manager. What matters is that publications are recorded/completed within **intentional transaction boundaries**, and tests do not confuse when a publication is recorded with when business state becomes visible.

### 3.1. What If the Publisher Rolls Back?

When an event is published inside a transaction that later rolls back, a `@TransactionalEventListener(phase = AFTER_COMMIT)` listener generally **does not run**. With a transactionally integrated registry, the associated publication written inside the rolled-back transaction also does not become a committed durable publication along that path.

Do not write a test expecting an incomplete publication after a publishing transaction never committed, unless you are deliberately testing an out-of-transaction tracking mechanism with a different contract.

### 3.2. What If the Listener Finishes Writing but Has Not Marked Completion?

A critical failure window:

1. The listener receives the event.
2. The listener writes business data and the write transaction **commits successfully**.
3. An error occurs before or during the completion-marking step.
4. The registry still shows the publication as incomplete.
5. Resubmission/restart may deliver the **same event** to the listener again.

This is a scenario requiring **idempotency** at the domain or persistence level. Seeing the order as `PAID` is not enough to declare the publication completed; conversely, seeing an incomplete publication does not prove the business transaction failed to commit.

### 3.3. Why `@Transactional` on a Test Easily Breaks Assumptions

With `@Transactional` on a test method, Spring Test normally rolls back the method's transaction when it ends. If the test publishes an event inside that transaction without committing, after-commit listeners may not be invoked and durable publications may not appear.

If the fixture calls `saveAndFlush(...)` while the transaction stays open, a listener on another thread may also fail to see the input data. Design **real committed transactions**, especially for tests that observe registry persistence or restarts.

## 4. Isolation Layers That Must Be Managed Together

| Layer | Can It Be Shared Across Tests? | How to Isolate |
| --- | --- | --- |
| **Spring `ApplicationContext`** | Yes, due to TestContext caching. | Immutable test config, reset bean state where appropriate, `@DirtiesContext` when needed. |
| **Registry storage** | Yes, if sharing the same database/schema/provider. | Distinct event keys, dedicated namespaces/schemas/containers, or intentional cleanup. |
| **Business database** | Yes, even across different contexts. | Fixtures with distinct business IDs, explicit transaction commits, post-processing cleanup. |
| **Async executors/listener tasks** | Yes, tasks may outlive a test. | Completion signals; never clean data while handlers are still running. |
| **Resubmission schedulers/startup policies** | Yes, can re-run old publications. | Enable/disable explicitly per goal, isolate environment, do not share data from other tests. |
| **External brokers/read models** | Yes, if integration tests share connections. | Dedicated consumer groups/topics or containers; reset by scope. |
| **Public API and dependency graph** | Yes, module tests may load unintended beans. | Choose `@ApplicationModuleTest` scope and verify with `ApplicationModules.verify()`. |

**`@DirtiesContext` does not wipe committed registry tables.** Likewise, Testcontainers provides real databases/brokers, but **does not reset per test method** if a container is reused. Manage storage lifecycles separately from Spring context lifecycles.

### 4.1. Classic Mistake: Different Contexts, Still Sharing a Registry

```text
Test A: ApplicationContext A ──> DataSource ──┐
                                              ├──> Shared Registry DB
Test B: ApplicationContext B ──> DataSource ──┘

A leaves an incomplete publication for event E1.
B starts a fresh context, but the DB still contains E1.
B's resubmission may process E1 unexpectedly.
```

To isolate B, you must address **E1's data and the resubmission policy**, not merely restart the beans.

## 5. Every Scenario Needs Its Own Correlation ID and Exact Target

In an event-driven test, generate at least one **immutable ID** for the stimulus:

```java
import java.util.UUID;

UUID eventId = UUID.randomUUID();
UUID orderId = UUID.randomUUID();
String transactionId = "CAPTURE-" + eventId;
```

In the business event, carry enough correlation data to match accurately:

```java
// File: com/example/shop/payments/events/PaymentCaptured.java
package com.example.shop.payments.events;

import java.util.UUID;

public record PaymentCaptured(
        UUID eventId,
        UUID orderId,
        String transactionId) {}
```

There are two layers of identity:

- **Business correlation:** `eventId` identifies the logical event, `orderId` identifies the aggregate, and `transactionId` supports business idempotency.
- **Listener target:** distinguishes the publication to `orders` from the publication to `analytics`, even when both belong to the same event.

A registry provider may generate its own **internal publication ID**, which does not necessarily match `eventId`. Do not write assertions confusing them as the same ID. Application-designed correlation IDs help filter publications for the right scenario; how event payloads and targets are queried depends on the actual API/provider.

### 5.1. A Trap When Counting Registry Rows

The following assertion is unreliable when a registry is shared:

```java
assertThat(probe.countIncomplete()).isEqualTo(1);
```

If an earlier test left a publication behind, the overall count no longer reflects the current event. Furthermore, a single event with multiple listeners can legitimately produce multiple publications.

Better:

```java
assertThat(probe.forEventAndTarget(eventId, targetIdentifier))
        .satisfies(records -> {
            // Check publications for the right event and right listener.
            // May need to cross-check status against retention policy.
        });
```

Here `probe` and `forEventAndTarget(...)` are **illustrative test-support APIs**, not methods guaranteed to exist on Spring Modulith's registry. To use this for real, implement a probe matching your configured provider.

### 5.2. A Replay Test Scenario Intentionally Reuses IDs

The distinct-ID rule applies **across independent scenarios**. Within a single scenario verifying idempotency, replaying the **same `eventId`/`transactionId`** is intentional. State the goal explicitly:

```text
Scenario A: eventId = E1; orderId = O1
Scenario B: eventId = E2; orderId = O2
Scenario replay:
    attempt 1: eventId = E3; orderId = O3
    attempt 2: eventId = E3; orderId = O3  (intentionally repeated)
```

Do not change `eventId` between two replay attempts and call it a duplicate test.

## 6. Choosing a Registry Isolation Strategy by Test Level

| Test Type | Goal | Appropriate Registry Setup |
| --- | --- | --- |
| **Domain unit test** | Verify `Order.markPaid(...)` and invariants. | No registry needed; pure Java objects. |
| **Producer publication test** | Right event type/payload is emitted. | `PublishedEvents` is usually sufficient; persistence registry not necessarily needed. |
| **Consumer module test** | Listener reacts and state changes properly. | `Scenario` + public read API; registry only needed if that is the contract under test. |
| **Registry persistence integration test** | Publications are stored and marked completed/incomplete per mechanism. | Enable real registry provider with an isolatable database/schema. |
| **Resubmission/restart test** | Incomplete publications survive restarts and are reprocessed. | Two context/app phases, **preserving registry data across restart**, isolated from other tests. |
| **E2E via broker** | Events reach downstreams and state converges. | Registry with real/container broker, dedicated IDs/namespaces. |

**Do not force every `@ApplicationModuleTest` to boot real registry persistence.** A module test focused on verifying post-event state may not need registry internals. Conversely, if the requirement is publication durability across errors/restarts, an in-memory fake storing events is insufficient.

### 6.1. `PublishedEvents` Is Not the Publication Registry

`PublishedEvents` in Spring Modulith tests helps observe **application events published during a test**, whereas the Event Publication Registry tracks **publications/lifecycles of eligible listeners** when enabled. Example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.PublishedEvents;

@Test
void producerPublishesTheEvent(PublishedEvents events) {
    // Invoke the use case that actually publishes PaymentCaptured.
    paymentApplicationService.capturePayment(orderId, transactionId);

    assertThat(events.ofType(PaymentCaptured.class)
            .matching(PaymentCaptured::orderId, orderId))
            .isNotEmpty();
}
```

This is a **test snippet**: `paymentApplicationService`, `orderId`, and `transactionId` must be supplied by fixtures/setup, and the test must be bootstrapped with a compatible test configuration to inject `PublishedEvents`. It verifies producer publication; it **does not** prove listeners completed or that the registry has no incomplete publications left.

Separate registry tests when you need to verify tracking and resubmission.

## 7. Designing a Test Probe for the Registry: Bounded and Provider-Accurate Observation

Do not force `orders`'s business public API to expose registry tables or infrastructure entities. A **test-only adapter** can inspect the registry for the chosen provider to support integration tests without becoming a production dependency between modules.

Example test-support contract:

```java
// These types live in the test source set, not Spring Modulith API.
import java.util.List;
import java.util.UUID;

enum PublicationLifecycle {
    INCOMPLETE,
    COMPLETED
}

record PublicationObservation(
        UUID eventId,
        String targetIdentifier,
        PublicationLifecycle lifecycle) {}

interface PublicationProbe {
    List<PublicationObservation> forEvent(UUID eventId);

    default List<PublicationObservation> forEventAndTarget(
            UUID eventId, String target) {
        return forEvent(eventId).stream()
                .filter(p -> p.targetIdentifier().equals(target))
                .toList();
    }
}
```

This is a **test observation model**, without claiming Spring Modulith ships a matching enum or interface. The adapter must map data according to the registry backend and **retention policy**. If the provider deletes completed publications, `COMPLETED` may leave no row for the probe to read: the test must pick another completion signal or check that **no outstanding records remain** after a synchronization point proves the handler finished.

A good test-support design should be:

1. **Read-only** for ordinary queries; never mutate the registry inside predicates.
2. Filtered by both `eventId` **and** target when checking one listener.
3. Free from hard dependencies on internal table/column names unless explicitly testing that persistence adapter.
4. Able to distinguish "publication not found" from "publication completed and deleted."
5. Capable of supplying failure evidence: event, target, timestamps/status, without leaking sensitive data.
6. Implemented within test infrastructure with appropriate access, without violating business module ownership.

### 7.1. Do Not Check Completion Immediately with a Single Query

If listeners and the registry operate asynchronously, even after business state turns `PAID`, the completion-marking step may still be in flight. An immediate assertion:

```java
assertThat(probe.forEvent(eventId))
        .allMatch(p -> p.lifecycle() == PublicationLifecycle.COMPLETED);
```

can be wrong or even **pass on an empty list**. Use a waiting condition and verify the existence/info of the target according to the retention policy. When the provider does not retain completed records, combine proof that the handler finished with the absence of outstanding publications.

## 8. Fixture Transactions: Publications Are Only Worth Checking After Proper Commit

A helper dedicated to integration tests can publish an event **inside a new committed transaction** to ensure after-commit semantics are triggered:

```java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

final class CommittedEventDriver {
    private final ApplicationEventPublisher publisher;
    private final TransactionTemplate transactions;

    CommittedEventDriver(
            ApplicationEventPublisher publisher,
            PlatformTransactionManager transactionManager) {
        this.publisher = publisher;
        this.transactions = new TransactionTemplate(transactionManager);
        this.transactions.setPropagationBehavior(
                TransactionDefinition.PROPAGATION_REQUIRES_NEW);
    }

    void publishAndCommit(Object event) {
        transactions.executeWithoutResult(status ->
                publisher.publishEvent(event));
    }
}
```

This is an **illustrative test-support** class that must be registered in the test context via `@TestConfiguration`/`@Import` or another valid mechanism. `TransactionTemplate` with `REQUIRES_NEW` starts an independent transaction; when the callback succeeds, commit occurs before the helper returns.

**Crucial limitation:** this helper only verifies its own publication; it **does not** prove the real production use case publishes the event at the right time. For end-to-end tests, invoke the real application service inside a transaction and inspect the registry/events/state afterward.

If the system uses multiple transaction managers or stores the registry in a different DataSource, choose the right manager and understand commit synchronization capabilities. Do not assume a single transaction manager atomically coordinates multiple databases or an external broker.

### 8.1. Do Not Use Test Rollback to Pretend the Registry Is Cleaned

A `@Transactional` test may roll back the test-managed transaction when it finishes, but:

- A `REQUIRES_NEW` fixture may have already committed independently.
- Async listeners may use their own transactions.
- Registry publications committed in other transactions may still exist.
- External brokers or processes are not rolled back alongside the test database transaction.

Therefore, a registry isolation strategy must account for **separate commits and listener side effects**, instead of relying on an overall rollback.

## 9. Module Test Example: Isolating the Scenario's Own Event and State

This test belongs to the `orders` module, receives `payments`'s public event, and verifies order status through an API. In a real project, `OrderFixture` must create a fresh order and commit before the event is processed.

Illustrative domain types:

```java
// File: com/example/shop/orders/OrderStatus.java
package com.example.shop.orders;

public enum OrderStatus {
    AWAITING_PAYMENT, PAID, PAYMENT_FAILED
}
```

```java
// File: com/example/shop/orders/OrderQueries.java
package com.example.shop.orders;

import java.util.Optional;
import java.util.UUID;

public interface OrderQueries {
    Optional<OrderStatus> statusOf(UUID orderId);
}
```

```java
// File: com/example/shop/orders/OrderFixture.java
package com.example.shop.orders;

import java.util.UUID;

public interface OrderFixture {
    UUID createAwaitingPaymentAndCommit();
}
```

A test using `Scenario`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class IsolatedPaymentEventTests {

    @Autowired OrderFixture fixture;
    @Autowired OrderQueries orders;

    @Test
    void processesOnlyThisScenariosOrder(Scenario scenario) {
        UUID orderId = fixture.createAwaitingPaymentAndCommit();
        UUID eventId = UUID.randomUUID();
        String transactionId = "CAPTURE-" + eventId;

        assertThat(orders.statusOf(orderId))
                .contains(OrderStatus.AWAITING_PAYMENT);

        scenario.publish(new PaymentCaptured(
                        eventId, orderId, transactionId))
                .andWaitAtMost(Duration.ofSeconds(8))
                .forStateChange(
                        () -> orders.statusOf(orderId),
                        value -> value.filter(s ->
                                s == OrderStatus.PAID).isPresent())
                .andVerify(value ->
                        assertThat(value).contains(OrderStatus.PAID));
    }
}
```

`PaymentCaptured` is the public record declared in Section 5 and must be imported from the proper package. `OrderFixture` is a **project-implemented** test helper that can be supplied to the context via test configuration. The listener, repository, and query adapter must be bootstrapped in the module test.

This test protects the **state contract**; it does not by itself prove the registry holds a completed record. To test the registry:

- Enable the appropriate registry implementation in the integration test context.
- Ensure the listener is eligible for publication tracking.
- Attach a distinct `eventId` to the stimulus and record the listener target.
- Use a test probe/provider API to verify publications belonging to the test, respecting the retention policy.
- Use a separate test for failure/resubmission, without mixing uncontrolled automatic retries into happy-path state tests.

### 9.1. Why Might `@ApplicationModuleTest` Not See the Registry?

A module test only bootstraps the module scope and infrastructure permitted by the test configuration. If the test lacks registry persistence dependencies/configuration, it can verify listeners and state but **cannot** verify registry durability.

Conversely, when the goal is persistent registry storage surviving restarts, an integration test with **a real registry provider + real database** is more appropriate. Do not indiscriminately expand `@ApplicationModuleTest` to all modules just to get an infrastructure bean; design tests by responsibility.

## 10. Writing Controlled Incomplete-Publication Tests

To prove that the registry retains an incomplete publication when a listener fails, you need a **repeatable** failure path:

1. Use an isolated registry database/schema/namespace.
2. Generate a fresh event ID and verify a baseline with no matching publication.
3. Trigger a listener capable of **deliberately failing** after the publication is registered and before completion.
4. Wait for the **failure signal or incomplete status** via a reliable synchronization point; do not read immediately after `publishEvent(...)` and conclude.
5. Confirm the incomplete publication for the **exact event and listener**.
6. Ensure automatic retries/startup resubmission do not alter state before assertions finish, or configure the test to control retries explicitly.
7. Clean up / restore configuration only after related background work has stopped.

Example test specification (pseudocode, not a built-in Spring Modulith API):

```text
eventId = new random UUID
orderId = fresh committed order
target = orders payment listener identifier

assert publicationProbe.forEventAndTarget(eventId, target) is empty

testDriver.enableOneShotFailure(eventId, target)
committedPublisher.publishAndCommit(
    PaymentCaptured(eventId, orderId, transactionId))

await until listener failure is observed OR the registry reports
    a stable incomplete publication for eventId + target

assert exactly the expected publication for this event + target
assert order/payment side effects satisfy the rollback contract

disable automatic retry during this assertion, or synchronize it explicitly
release failure injection and clean up only after work is quiescent
```

**Why not provide fixed SQL statements?** Tables/columns, serialized event payloads, completion records, and registry management APIs depend on implementation/version. A `DELETE FROM ...` written for a JDBC provider cannot be assumed to work for JPA or other providers. A test probe should wrap the chosen provider in a way the test infrastructure controls.

### 10.1. A Failing Listener Must Fail at the Right Place

If you intentionally throw an exception **before the publication is written/committed**, there is no guarantee the registry has an incomplete publication. If you throw inside a listener not covered by tracking, the registry may also record nothing. If a listener fails but the framework catches/swallows the exception, the test must understand the completion criteria of the version in use.

Document the **failure point** explicitly and observe at least two independent signals: the event was published along a valid transaction path, and the listener target actually went through the failure path.

## 11. Completed Publications: Retention Is Part of the Test Contract

Not every test is allowed to assert "there is a completed row." Retention or removal of completed publications is governed by the provider and the project's cleanup policy.

| Case | More Reliable Assertion |
| --- | --- |
| Provider retains queryable completed publications. | Wait for the specific target to be marked completed per provider/API. |
| Provider deletes or purges completed publications. | Wait for the listener to finish and verify no incomplete publication remains for the event-target; do not confuse "not found" with "never published." |
| Event has two listeners. | Inspect the status of each target separately. |
| Handler updates state, but completion marking lags. | Wait for registry completion via a separate condition; `PAID` state alone is not enough. |
| Listener forwards to an async downstream. | Publication completion does not prove downstream updated; test downstream state separately. |

When you need proof that an event "was registered" and the registry does not retain completed publications, combine a registration-phase observation hook/test instrumentation with outcome assertions, or use a test provider/policy supporting auditing. Do not make the absence of a row the sole proof that the entire lifecycle succeeded.

### 11.1. Predicates Must Not Cause Side Effects

In `Scenario.andWaitForStateChange(...)` or a registry awaiter, the supplier must be **read-only**. Never call `resubmitIncompletePublications()`, `delete(...)`, or `publishEvent(...)` inside a predicate, as it may be invoked repeatedly, causing duplicate events and mutating the very system under test.

## 12. Resubmission/Restart Tests: Intentionally Preserving State Across Two Phases

The subtlety: a normal isolated test wants **no registry data retained** between test A and test B; however, a **restart recovery** test **intentionally preserves registry data across two startups**. This is not a contradiction; these are two distinct scopes:

- **Between independent integration tests:** registry data must be separated or cleaned.
- **Between two phases of the same recovery test:** the incomplete publication must persist inside a **database dedicated to that test**.

A two-phase flow:

```mermaid
sequenceDiagram
    participant T as Recovery test
    participant C1 as App context phase 1
    participant R as Isolated registry DB
    participant C2 as App context phase 2
    participant B as Business DB

    T->>C1: Start with controlled failing listener
    C1->>R: Commit incomplete publication E9/target T1
    T->>R: Verify E9/T1 incomplete
    T->>C1: Stop context; do not delete registry
    T->>C2: Start new context on same registry DB
    C2->>R: Resubmit E9 per recovery config
    C2->>B: Listener handles idempotently
    C2->>R: Mark completion per provider policy
    T->>B: Verify side effect happened exactly once
    T->>R: Verify no incomplete E9/T1 remains
    T->>C2: Stop and clean up isolated environment
```

Use the **actual resubmission mechanism configured by the project**; do not assume startup of every application always resubmits pending publications. If the application uses a scheduler or operational endpoint for reprocessing, the recovery test must invoke or trigger that exact path.

### 12.1. Risks in Restart Tests

- Spring TestContext cache may keep old beans/DataSources; a restart test must manage real context lifecycles.
- Registry data may be wiped by a cleanup script between phase 1 and phase 2.
- The listener might process immediately in phase 2 before the test installs probes/observers.
- If a dedicated container is destroyed after phase 1, durable publications vanish too.
- If phase 2 runs against a database shared with other tests, replay can collide with foreign data.
- If the listener already committed business state in phase 1 and failed only at completion, phase 2 must preserve **idempotency**.

A reliable recovery test should use a dedicated database/schema/container for that test, allowing state to survive restart **within the same scenario**, and then tear down the entire test environment upon completion.

## 13. Registry Cleanup: Right Scope, Right Time

A dangerous anti-pattern is running this in every integration test:

```sql
-- Anti-pattern if multiple tests or services share the registry:
DELETE FROM some_event_publication_table;
```

This is *illustrative bad SQL*, not a real table name. If tests run in parallel or a resubmission worker is active, deleting all publications can destroy evidence, cause races, or break other tests' work.

An ordered, safe cleanup strategy:

1. **Establish ownership:** does this database/schema/tenant/namespace belong exclusively to this test?
2. **Stop further work:** halt new stimuli and synchronize related handlers/retry workers.
3. **Wait for quiescence:** ensure no tasks can still access the scenario's publications within the cleanup scope.
4. **Clean by scope:** by event ID/target if the provider/API allows; or destroy the test's **dedicated** schema/container.
5. **Clean business side effects:** orders, receipts, ledgers, outboxes/read models respecting data relationships.
6. **Verify post-conditions:** scenario data can no longer interfere; if uncertain, keep the isolated environment for diagnosis instead of blindly deleting.
7. **Log cleanup failures:** do not silently ignore pending-publication issues.

### 13.1. Isolation Options

| Option | Pros | Limitations |
| --- | --- | --- |
| Distinct event ID + target-filtered probe | Low overhead; easy to run many tests on a shared DB. | Does not prevent old resubmissions or shared side effects by itself. |
| Selective cleanup | Works well when provider allows it and tasks have stopped. | Requires understanding backend and lifecycle; race-prone if run too early. |
| Dedicated schema/database per test class | Stronger durable registry separation; great for recovery tests. | Requires separate migrations/transaction manager/schema config. |
| Dedicated Testcontainers | Tests the real provider in an isolated environment. | Container startup cost; must manage context cache. |
| Fake/in-memory test registry | Fast, easy to unit-test basic behavior. | Does not prove durability, restarts, or SQL constraints. |
| `@DirtiesContext` | Refreshes bean graph when context is polluted. | Does not wipe durable registry data in an external database. |

### 13.2. `@Sql` Does Not Decide Whether a Publication Is Completed

`@Sql` can set up/clean up DB state in an isolated test environment, but you must know the script's transaction mode and listener lifecycle. A script running at `AFTER_TEST_METHOD` can delete data **before async/retry workers actually finish**, if the test lacks a synchronization point.

Therefore, do not attach a registry-wide `TRUNCATE` script to every method just to make tests pass quickly. When a thorough reset is needed, use a dedicated environment and stop workers before resetting.

## 14. Isolating Parallel Tests

When JUnit runs in parallel, two tests sharing a registry database can contend over:

- Event publications for listeners with the same target.
- Unique constraints or sequences in the registry backend.
- DataSource connection pools and locks.
- Startup resubmission jobs scanning all outstanding publications.
- Global cleanup scripts deleting records belonging to another test.
- Shared fake listeners or application caches in a reused context.

**Generating distinct `eventId` values alone is not enough** if a worker resubmits **all** outstanding publications in the same database. Data with completely different IDs can still be processed unexpectedly when a global listener runs.

Practical strategies:

1. Partition registry provider storage by schema/database/container when tests control resubmission.
2. For read/tracking-only tests, distinct IDs and selective cleanup can work if no background worker scans cross-test.
3. Run tests sequentially if they touch the same scheduler/global registry and cannot be isolated.
4. Include correlation IDs in events, listener logs, and test reports for tracing.
5. Ensure business data is isolated: order IDs, payment references, SKUs/ledger keys must all be distinct.
6. Never configure different CI jobs to share one registry database containing live data or another suite's data.

A test that passes sequentially but fails in parallel is a signal to check **shared resources**, not to blindly raise timeouts.

## 15. Registry State Differs from Business State

A test showing a completed registry record **does not** automatically prove the order is `PAID` if the listener merely enqueued work onto another queue. Similarly, `PAID` does not prove the publication was marked completed. Both read sources must be checked according to the actual goal.

| Event/Registry Observation | Business State Observation | Interpretation |
| --- | --- | --- |
| Expected published event | State still `AWAITING_PAYMENT` | Producer passed; consumer may not have processed yet. |
| Registry incomplete | State still `AWAITING_PAYMENT` | Listener may have failed before commit or not run yet. |
| Registry incomplete | State `PAID` | Business commit likely happened, but completion was not recorded; idempotency needed on replay. |
| Registry completed | State `PAID` | Listener/outcome likely succeeded, still cross-check ID/invariants. |
| Registry completed | Read model still stale | Projection may lag or completion only covers one step. |
| No publication record | State `PAID` | Completed record may have been purged, event untracked, or state changed via another path. |

Note: if there are **multiple listeners** for one event, registry status must be read per target; do not apply conclusions from the `orders` listener to the `analytics` listener.

### 15.1. Test Business State via Public API, Not Registry Tables

To prove final business state, read from the API of the module that owns the data:

```java
scenario.publish(event)
        .andWaitForStateChange(
                () -> orderQueries.statusOf(orderId),
                status -> status.filter(s ->
                        s == OrderStatus.PAID).isPresent())
        .andVerify(status ->
                assertThat(status).contains(OrderStatus.PAID));
```

This `Scenario` pattern requires variables/beans provided by the fixture/test. The registry probe serves only test infrastructure, not as a path to access consumer business state.

## 16. Modulith Boundaries When Testing the Registry

Two kinds of dependencies must remain separated:

- **Business module dependency:** `orders` is allowed to use the `payments.events` contract, without importing `payments.internal.PaymentRepository`.
- **Test infrastructure dependency:** registry probes/drivers may know about the persistence provider in test/integration source sets, without turning registry tables into a production public API of a business module.

If an event contract resides in a sub-package, it can be exposed via a named interface:

```java
// File: com/example/shop/payments/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.payments.events;
```

A receiving module can restrict its dependencies:

```java
// File: com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "payments::events")
package com.example.shop.orders;
```

Example configurations must match actual module and named interface names in the application. Do not widen production dependencies just so a test can access a registry implementation.

Architecture verification:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithBoundaryTests {

    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is a hypothetical Spring Boot application class. `ApplicationModules.verify()` catches dependencies outside allowed APIs/dependencies; it does not verify that the registry has no pending entries. Conversely, a clean registry does not prove the dependency graph is valid.

## 17. Diagnosing Unstable Registry Tests

| Symptom | Possible Cause | Next Verification Step |
| --- | --- | --- |
| Test B receives A's event. | A left an incomplete publication; B enabled resubmission. | Compare event IDs, registry storage, and startup policies. |
| Event appears in `PublishedEvents` but no registry record exists. | Listener not tracked, provider disabled, tx rolled back, or completed purged. | Check configuration and the exact event/tx path. |
| Registry still incomplete while order is `PAID`. | Completion marking failed/lagged, or another target is unfinished. | Filter by target, verify commits and idempotency. |
| "All completed" test passes on empty list. | `allMatch` predicate returns true on an empty collection. | Assert matching records/results exist before checking predicates. |
| Incomplete test passes then fails randomly. | Automatic retry transitions publication status before assertions. | Control retries or use deterministic synchronization. |
| Old publications still seen after `@DirtiesContext`. | Durable registry in external database was not reset. | Isolate DB/schema or clean up by scope. |
| Restart test cannot find publication. | DB/container wiped between phases; publisher rolled back. | Check storage lifecycle and commit. |
| Handler processing duplicate creates two receipts. | Missing idempotency/unique constraint or race condition. | Test business side effects after replay completion. |
| Test fails in parallel runs. | Shared registry cleanup, schedulers, locks, connection pool. | Isolate provider storage or serialize the test group. |
| Test times out even though registry shows completed. | Stale consumer query/read replica/wrong target or wrong predicate. | Inspect public read API, IDs, isolation, and actual workflow. |

For diagnosis, record test name, `eventId`, `orderId`, target identifier, registration timestamp, listener start/commit/completion times, final registry status, and final business state. Avoid logging sensitive payloads or real payment data in test reports.

### 17.1. Classify the Failure Before Fixing

1. **Publication not recorded:** verify tracking is enabled, listener target is eligible, publisher transaction commits, and provider setup is active.
2. **Publication exists, listener has not run:** check dispatch, async executor, and startup/retry policies.
3. **Listener ran but did not commit:** check business exceptions/transaction rollbacks.
4. **Business committed, registry incomplete:** check completion recording and idempotency on replay.
5. **Registry completed, consumer sees stale state:** check read models, isolation, caches/replicas, and targets.
6. **Test polluted by another test's events:** check registry storage, background workers, and cleanup.
7. **Fails only in CI:** check parallelism, DB scope, timeouts, and container/context lifecycles.

Do not use `Thread.sleep(...)` as a universal fix. You need **state-based wait points or completion signals**, with finite timeouts and failure messages including correlation IDs.

## 18. Quality Gate in CI

An event-driven Spring Modulith test pipeline should be layered:

1. **Architecture verification:** run `ApplicationModules.of(...).verify()` to catch invalid dependencies.
2. **Producer publication tests:** use `PublishedEvents` to check event types/payloads.
3. **Consumer module tests:** use `@ApplicationModuleTest`/`Scenario` to verify events cause the right state changes.
4. **Registry integration tests:** enable real registry, isolated database/schema, and check incomplete/completed behavior per retention policy.
5. **Recovery tests:** a few restart/resubmission scenarios that intentionally preserve registry state across two phases of the same test and verify idempotency.
6. **Isolation checks:** run tests standalone, in the full suite, and in parallel for safe groups; prevent cross-test data/workers.
7. **Failure evidence:** timeouts, wrong state, wrong target publications, or dependency violations must fail CI with diagnostic logs.

Illustrative command for a Gradle project with JUnit tests configured in the `test` task:

```bash
./gradlew test
```

If integration/recovery tests live in separate tasks, CI must run those corresponding tasks too. Do not assume `test` covers restart tests or real DB provider tests.

### 18.1. Pre-Merge Checklist

- [ ] Does the test know which registry provider and retention policy are active?
- [ ] Are event ID, business ID, and listener target clearly defined?
- [ ] Was the baseline checked: no matching pre-existing publications?
- [ ] Did the publisher transaction commit properly when the test needs durable publications?
- [ ] Does the test distinguish **per-target** completion from business state?
- [ ] Are retries/resubmission enabled/disabled per goal with a synchronization point?
- [ ] Is `allMatch` on an empty collection avoided when asserting all publications completed?
- [ ] Does parallel testing avoid purging the entire shared registry?
- [ ] Does cleanup run only after necessary handlers/retry workers have finished?
- [ ] Do restart tests preserve the registry across both phases while staying isolated from other tests?
- [ ] Are listeners idempotent for duplicate delivery?
- [ ] Does CI verify architecture, state, and registry where appropriate?

## 19. Hands-on Exercises

**Exercise A — Publication vs. event capture:** Write a producer test using `PublishedEvents` for `PaymentCaptured`. Then explain why this test does not prove the registry holds incomplete/completed publications. Add target tracking for the test registry provider.

**Exercise B — Multiple listeners:** Create two eligible tracked listeners for the same event type, where one succeeds and the other intentionally fails. Verify publication status **per target**, not just total event count.

**Exercise C — Test polluted by registry:** Run two tests sharing an exercise-isolated database; let the first leave an incomplete publication and the second enable resubmission. Observe the interference, then fix it with dedicated databases/schemas or intentional resubmission control.

**Exercise D — Transaction rollback:** Publish an event inside a rolled-back transaction, comparing the `publishEvent(...)` call against durable registry data and `AFTER_COMMIT` callbacks. Then publish inside a committed transaction and re-check.

**Exercise E — Completion retention:** Change the completed-publication retention policy in a suitable test environment. Write assertions that do not hard-depend on a completed row always remaining, while still proving the listener finished processing.

**Exercise F — Restart recovery:** In a dedicated database, intentionally leave an incomplete publication in phase 1; restart the context/app with an active handler and trigger resubmission via the project's mechanism. Verify the incomplete entry is resolved and business side effects are not duplicated.

**Exercise G — Idempotency under failure between commit and completion:** Simulate a listener that commits successfully while completion marking is interrupted. On replay, use transaction IDs/unique constraints to prevent creating a second receipt or ledger entry.

**Exercise H — Cleanup and parallelism:** Run two registry scenarios against the same provider storage, then attempt a registry-wide cleanup while a listener is still running in an isolated learning environment. Observe the race; fix it with lifecycle synchronization and scoped cleanup or separate databases.

**Exercise I — Architecture + CI:** Run `ApplicationModules.verify()` alongside producer, consumer, and registry tests. Attempt importing another module's `internal` repository on an exercise branch, verify the gate blocks it, then revert.

**Completion criteria:** Learners can explain how the event publication registry is independent of business state, isolate IDs/targets/storage, ensure transaction commits, control retries/restarts/cleanup, handle duplicates idempotently, and maintain architecture quality gates.

## 20. Key Takeaways and References

**The Event Publication Registry is a durable state source in test infrastructure**, not just a transient in-memory collection of events. A trustworthy module test needs to track which event a publication belongs to, which listener target it goes to, whether it is outstanding or completed under provider policy, and whether it might be reprocessed unexpectedly.

An effective approach is: **each scenario has its own correlation IDs, explicit fixture/transaction commits, registry storage isolated at the right scope, side-effect-free readers/probes, cleanup after workers stop, recovery tests preserving state intentionally across restarts, and idempotent listeners**. Combining these checks with `Scenario`, public APIs, `ApplicationModules.verify()`, and CI protects both event reliability and Spring Modulith boundaries.

References:

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event publication, registry, completion, and resubmission.
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `PublishedEvents`, and `Scenario`.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` and public dependency boundaries.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `AFTER_COMMIT` phase, `@TransactionalEventListener`, and rollbacks.
- [Spring Framework — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html): `REQUIRES_NEW` and independent transactions.
- [Spring Framework — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): Spring TestContext cache and lifecycle.
- [Testcontainers for Java](https://java.testcontainers.org/): isolated databases/brokers for registry and recovery testing.
