# Verifying Event Order When Required by the Contract

## Learning Objectives

In the **Event assertions** chapter of the **Spring Modulith Verification & Testing** module, besides verifying that an event was published and how many times, we sometimes need to verify **the order of events**. This lesson connects to the goals of verifying architectural boundaries, module behavior, and building CI quality gates to prevent communication contract regressions.

After this lesson, you can:

- Recognize when event publishing order is a **business contract worth testing**.
- Distinguish **order of `publishEvent` calls**, **order in which events are captured**, **order in which listeners start**, and **order in which side effects complete**.
- Filter events by type and correlation key with `PublishedEvents` in an `@ApplicationModuleTest`, then verify the sequence using AssertJ.
- Choose `containsExactly` or `containsSubsequence` based on how strict the requirement is.
- Write tests that fail when events are out of order, missing, or published repeatedly.
- Recognize the limitations when flows involve `@Async`, `@TransactionalEventListener`, multiple transactions, or message brokers.

## 1. When Does Event Order Actually Matter?

Suppose the `orders` module receives an order, reserves inventory, and then confirms the order. It publishes progress events:

1. `VALIDATED`: the order has passed validation.
2. `STOCK_RESERVED`: inventory has been reserved.
3. `CONFIRMED`: the order has been confirmed.

If the module's contract specifies that **within a synchronous execution, `CONFIRMED` may only be published after `STOCK_RESERVED`**, the test must guard both presence and order.

A typical bug:

```text
Correct order: VALIDATED → STOCK_RESERVED → CONFIRMED
Faulty order:  VALIDATED → CONFIRMED → STOCK_RESERVED
```

Both flows publish three events, so a count check `hasSize(3)` cannot tell them apart. Order verification catches the bug.

However, **not every event system needs ordering guarantees**. If two events are independent, such as `AuditLogged` and `MetricsUpdated`, you may only need to verify that both appear. Writing ordering tests for events with no ordering requirement makes the test suite brittle against refactoring that does not break business logic.

| Contract type | What to verify | What not to assume |
| --- | --- | --- |
| Success event emitted | Event exists, correct payload | Position of the event in the overall stream |
| One operation publishes one event | Count equals 1, correlation key matches | Ordering relative to unrelated events |
| One workflow emits multiple prescribed states | State sequence of the **same aggregate** | Global ordering across different orders |
| Independent asynchronous listeners | Final outcomes and data constraints | Completion order based on publish order |

## 2. Distinguishing Four Types of Order

Saying "event A before event B" is not precise enough without specifying **before at which stage**:

| Order | Meaning | Example verification |
| --- | --- | --- |
| **Publish order** | Business code calls `publishEvent(A)` before `publishEvent(B)` | Testing synchronous service and observed event sequence |
| **Observation order** | The test capturer sees A before B | Iterating the sequence returned by `PublishedEvents` under suitable conditions |
| **Listener invocation order** | Listener method A is invoked before listener B | Testing coordinator/listeners and event multicaster setup |
| **Completion order** | Side effect of A finishes before side effect of B | Integration test with transactions, durable state, and synchronization/wait mechanisms |

The first two orders can align when the publisher emits **sequentially on a single synchronous thread**. However, you must not infer from this that asynchronous listeners finished in the same order.

```mermaid
sequenceDiagram
    participant Service as OrderWorkflowService
    participant Spring as ApplicationEventPublisher
    participant Capture as PublishedEvents
    participant Listener as @Async listener

    Service->>Spring: publishEvent(VALIDATED)
    Spring-->>Capture: captured VALIDATED
    Spring-->>Listener: dispatches VALIDATED
    Service->>Spring: publishEvent(STOCK_RESERVED)
    Spring-->>Capture: captured STOCK_RESERVED
    Spring-->>Listener: dispatches STOCK_RESERVED
    Service->>Spring: publishEvent(CONFIRMED)
    Spring-->>Capture: captured CONFIRMED
    Spring-->>Listener: dispatches CONFIRMED
    Note over Listener: Completion order may differ from publish order
```

In this lesson, ordering assertions apply to **the sequence of events captured from synchronous publishing code within a test**. To preserve side-effect ordering under parallel execution, the system also needs appropriate persistence/coordination design; an assertion on `PublishedEvents` alone is not enough.

## 3. Setting Up the Spring Modulith Test

Spring Modulith provides `PublishedEvents` in the `org.springframework.modulith.test` package. A test using `@ApplicationModuleTest` can receive this object as a parameter to observe Spring application events published during execution:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderEventOrderTests {

    @Test
    void sample(PublishedEvents events) {
        // Trigger business logic, then query the captured events.
    }
}
```

Required test dependency (Maven):

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

In a project using Spring Boot, manage the appropriate Spring Modulith version via BOM. The examples below use Java 17+, JUnit Jupiter, and AssertJ. Place the test in the package of the application module under verification, such as `com.example.shop.orders`, so `@ApplicationModuleTest` locates the right module.

> An `@ApplicationModuleTest` normally bootstraps the current module in `STANDALONE` mode. If the service depends on beans from other modules, design test fixtures or configure an appropriate bootstrap mode. You do not need to start the entire application just to verify internal module publish order.

## 4. Complete Example: Sequence VALIDATED → STOCK_RESERVED → CONFIRMED

### 4.1. Event Type and Business Stages

Create `OrderStage.java`:

```java
package com.example.shop.orders;

public enum OrderStage {
    VALIDATED,
    STOCK_RESERVED,
    CONFIRMED
}
```

Create `OrderStageChanged.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderStageChanged(UUID orderId, OrderStage stage) {
}
```

Using the same event class allows us to verify the entire stage sequence with `ofType(OrderStageChanged.class)`. `orderId` is the **correlation key**: we only compare the stage order of the same order.

### 4.2. Service Publishing Events Sequentially

Create `OrderWorkflowService.java`:

```java
package com.example.shop.orders;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderWorkflowService {

    private final ApplicationEventPublisher publisher;

    public OrderWorkflowService(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    public void process(UUID orderId) {
        // Simulate three sequential successful business steps.
        publisher.publishEvent(
                new OrderStageChanged(orderId, OrderStage.VALIDATED));

        publisher.publishEvent(
                new OrderStageChanged(orderId, OrderStage.STOCK_RESERVED));

        publisher.publishEvent(
                new OrderStageChanged(orderId, OrderStage.CONFIRMED));
    }
}
```

This example isolates the event mechanism; in a real application, each event must be published **after the business step it describes actually completes** (order validation, inventory reservation, confirmation). The sample code does not integrate a database and does not represent production transactions or inventory guarantees.

### 4.3. Testing Order with PublishedEvents and containsExactly

Create `src/test/java/com/example/shop/orders/OrderWorkflowEventOrderTests.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderWorkflowEventOrderTests {

    @Autowired
    OrderWorkflowService workflowService;

    @Test
    void publishesOrderStagesInRequiredOrder(PublishedEvents events) {
        // Given
        UUID orderId = UUID.randomUUID();

        // When
        workflowService.process(orderId);

        // Then: only inspect events belonging to the order under verification.
        var stagesForOrder = events.ofType(OrderStageChanged.class)
                .matching(event -> orderId.equals(event.orderId()));

        assertThat(stagesForOrder)
                .extracting(OrderStageChanged::stage)
                .containsExactly(
                        OrderStage.VALIDATED,
                        OrderStage.STOCK_RESERVED,
                        OrderStage.CONFIRMED);
    }
}
```

Reading the assertion step by step:

1. `events.ofType(OrderStageChanged.class)` retrieves events of the target type.
2. `matching(event -> orderId.equals(event.orderId()))` keeps events for one order without mixing multiple aggregates.
3. `extracting(OrderStageChanged::stage)` transforms the event sequence into a sequence of `OrderStage` values.
4. `containsExactly(…)` verifies **the exact three elements, exact values, and exact order**.

With a sequential, synchronous publishing flow like this example, this test verifies the **observed** order in the test. Ordering observability should be verified against your project's framework version and event multicaster if the application changes its dispatch model; when events are published concurrently, do not assume a guaranteed global order.

### 4.4. What Makes the Test Fail?

Try intentionally swapping the last two calls in `process(…)`:

```java
publisher.publishEvent(
        new OrderStageChanged(orderId, OrderStage.VALIDATED));
publisher.publishEvent(
        new OrderStageChanged(orderId, OrderStage.CONFIRMED));      // Wrong order.
publisher.publishEvent(
        new OrderStageChanged(orderId, OrderStage.STOCK_RESERVED));
```

When running the test, AssertJ compares:

```text
Expected: [VALIDATED, STOCK_RESERVED, CONFIRMED]
Actual:   [VALIDATED, CONFIRMED, STOCK_RESERVED]
```

The test fails even though `hasSize(3)` would still pass. With `containsExactly`, omitting `STOCK_RESERVED` or publishing `CONFIRMED` twice also fails the test because the expected count and sequence no longer match.

## 5. Choosing containsExactly, containsSequence, or containsSubsequence?

Not every contract requires the observed sequence to match strictly element-for-element. With AssertJ, these assertions carry different meanings:

| Assertion | Meaning | Appropriate contract |
| --- | --- | --- |
| `containsExactly(A, B, C)` | Sequence contains only A, B, C in that exact order | Must emit exactly three stages, no extras/missing/duplicates |
| `containsSequence(A, B)` | A and B appear **contiguously**, in order | Two milestones must appear adjacent in the sequence |
| `containsSubsequence(A, C)` | A appears before C, allowing elements in between | Only need to guarantee a before/after relationship |
| `containsExactlyInAnyOrder(A, B, C)` | Exact elements but ignores order | Do not use when order is part of the contract |

The following example only requires `VALIDATED` to appear before `CONFIRMED`; it does not forbid intermediate steps:

```java
var stages = events.ofType(OrderStageChanged.class)
        .matching(event -> orderId.equals(event.orderId()));

assertThat(stages)
        .extracting(OrderStageChanged::stage)
        .containsSubsequence(
                OrderStage.VALIDATED,
                OrderStage.CONFIRMED);
```

If the contract also requires **only one confirmation**, add a count assertion for `CONFIRMED`, or use `containsExactly` when the entire sequence is prescribed.

Conversely, `containsExactlyInAnyOrder` is only appropriate when there is no ordering constraint: a refactor that reverses the sequence would still pass. Choose the assertion based on **contract semantics**, not on how easily the test passes.

## 6. Avoiding Cross-Order Sequence Mixing

Suppose the service processes two orders A and B in the same test:

```java
UUID orderA = UUID.randomUUID();
UUID orderB = UUID.randomUUID();

workflowService.process(orderA);
workflowService.process(orderB);

var allStages = events.ofType(OrderStageChanged.class);
var stagesA = allStages.matching(
        event -> orderA.equals(event.orderId()));
var stagesB = allStages.matching(
        event -> orderB.equals(event.orderId()));

assertThat(allStages).hasSize(6);
assertThat(stagesA)
        .extracting(OrderStageChanged::stage)
        .containsExactly(
                OrderStage.VALIDATED,
                OrderStage.STOCK_RESERVED,
                OrderStage.CONFIRMED);
assertThat(stagesB)
        .extracting(OrderStageChanged::stage)
        .containsExactly(
                OrderStage.VALIDATED,
                OrderStage.STOCK_RESERVED,
                OrderStage.CONFIRMED);
```

This snippet illustrates the body of a test method that already has `workflowService` and `events`. We require the order of **each order**, while also verifying a total of six events of that type.

When two orders are processed concurrently, event ordering can interleave:

```text
A: VALIDATED
B: VALIDATED
B: STOCK_RESERVED
A: STOCK_RESERVED
A: CONFIRMED
B: CONFIRMED
```

The relative order between A and B may change, yet the sequence for **each ID** still satisfies the contract. Therefore, avoid asserting a global order across independent transactions unless the entire system truly guarantees it.

## 7. What If the Contract Spans Multiple Event Types?

Sometimes ordering is defined across **different event classes**, such as `StockReserved` having to be published before `OrderConfirmed`.

Separate checks:

```java
assertThat(events.ofType(StockReserved.class)).hasSize(1);
assertThat(events.ofType(OrderConfirmed.class)).hasSize(1);
```

only prove that both events are present. They **do not prove `StockReserved` occurred before `OrderConfirmed`**. Ordering information is lost when split into two separate collections.

There are two ways to structure the test depending on application design:

1. **Use a shared progress event** like `OrderStageChanged` with `stage` when all milestones actually represent a single domain state sequence. Then `ofType` and `containsExactly` can verify the sequence directly.
2. **Use an ordered sequence recorder in tests** to collect multiple event types sharing a correlation key. For example, create a listener observing both `StockReserved` and `OrderConfirmed`, record labels into a dedicated list when running synchronously, and then assert `containsExactly("RESERVED", "CONFIRMED")`.

With the second approach, the recorder must be registered within the right application context scope and reset for each test. If listeners execute on an asynchronous executor, this list only reflects the order in which callbacks **executed**, not necessarily the order of publish calls. Never assume two independent `ofType` calls can be combined to infer cross-type ordering.

### 7.1. Illustrating a Cross-Type Order Recorder

The concise example below uses a synchronous listener in the test that receives events sharing an `OrderMilestone` interface:

```java
interface OrderMilestone {
    UUID orderId();
}

record StockReserved(UUID orderId) implements OrderMilestone {}
record OrderConfirmed(UUID orderId) implements OrderMilestone {}

final class MilestoneRecorder {

    private final List<OrderMilestone> observed =
            new CopyOnWriteArrayList<>();

    @EventListener
    void on(OrderMilestone event) {
        observed.add(event);
    }

    List<String> stagesFor(UUID orderId) {
        return observed.stream()
                .filter(e -> orderId.equals(e.orderId()))
                .map(e -> e instanceof StockReserved
                        ? "RESERVED" : "CONFIRMED")
                .toList();
    }
}
```

Imports for this example: `java.util.UUID`, `java.util.List`, `java.util.concurrent.CopyOnWriteArrayList`, and `org.springframework.context.event.EventListener`. The recorder must be configured as a Spring bean in the test, for example via `@TestConfiguration` and `@Import`. If both publisher and listener are synchronous, after invoking the business operation:

```java
assertThat(milestoneRecorder.stagesFor(orderId))
        .containsExactly("RESERVED", "CONFIRMED");
```

In this example, `milestoneRecorder` is an injected test bean, and the business method must be called before the assertion. This organization is useful when the domain already has two independent event types and you do not want to alter the event contract just to make testing easier.

In an application with multiple listeners or nested publishing inside listeners, inspect the actual callback order of `ApplicationEventMulticaster`. Do not infer from the recorded list that other listeners performed their business logic in the same order.

## 8. Limitations with @Async, AFTER_COMMIT, and Broker Delivery

### 8.1. @Async: Published First Does Not Mean Finished First

Suppose a service publishes `StockReserved` and then `OrderConfirmed`, but both are consumed by asynchronous listeners. The listener handling `OrderConfirmed` may finish earlier than the listener handling `StockReserved` due to thread scheduling or database access latency.

Therefore:

- `PublishedEvents` can help verify the order **events are observed** on the publishing side in a deterministic flow.
- It does not guarantee the **completion order** of `@Async` listeners.
- `@Order` on listeners only controls listener invocation order within mechanisms that support ordering; it does not turn asynchronous processing into a guaranteed sequential chain of side effects.

If side effects truly must be processed sequentially, design serialization by `orderId`, transactions, or an appropriate orchestration mechanism. Depending on architecture, you may need a single consumer per key, a state machine, or partition-based ordering guarantees in the broker.

### 8.2. @TransactionalEventListener: Commit Timing Matters

With `@TransactionalEventListener(phase = AFTER_COMMIT)`, the listener reacts after the event-publishing transaction commits. A `@Transactional` test that automatically rolls back at the end may not trigger `AFTER_COMMIT` listeners the way production does.

Therefore, to verify post-commit outcomes:

- Clearly define the transaction containing the business action and its commit boundary.
- Use Spring Modulith's `Scenario` or integration tests with proper wait conditions to verify post-commit events/side effects.
- Verify durable data via repositories or the database if the contract involves actual persisted state.

`Scenario` provides utilities to wait for asynchronous events and states; however, **waiting for both events to arrive** still does not automatically prove they were processed in the right order. When completion order is required, assertions must rely on a durable trace with a correlation key that explicitly records the sequence produced by the consumer.

### 8.3. Brokers and Distributed Systems

An in-JVM publish order does not automatically guarantee messages arrive at consumers via a broker in that same order. Common factors involved include:

| Factor | Why it can affect order |
| --- | --- |
| Multiple producers or multiple instances | Requests can publish concurrently |
| Multiple partitions | No global ordering across partitions |
| Retries, redelivery, or rebalancing | Consumers may see messages again or process them out of order |
| Multiple listeners and executors | Callbacks can run and finish at different times |
| Transactions and outbox | Write, commit, and relay timing can differ from API call order |

When the contract genuinely depends on processing order outside the JVM, encode ordering conditions into infrastructure design and corresponding integration tests. `PublishedEvents` is only one verification layer on the application side.

## 9. Techniques for Writing Reliable Ordering Assertions

### 9.1. Filter by Correlation Key Before Comparing

For events with an `orderId`, filter with `matching` first. Do not take all `OrderStageChanged` events and compare order across multiple independent orders. That produces brittle, hard-to-diagnose tests.

### 9.2. Compare Content Rather Than Relying on Reference Identity

Do not use `==` to compare `UUID`, `String`, or objects inside predicates. Use `expectedOrderId.equals(event.orderId())`. For enums like `OrderStage`, `==` or AssertJ enum assertions are appropriate.

### 9.3. Combine Count Checks and Order Checks

`containsExactly` is a strong assertion: it checks the count, elements, and order of the **filtered sequence**. If the contract also forbids **events of the same type for other IDs**, check the count on `events.ofType(OrderStageChanged.class)` before filtering.

### 9.4. Avoid Thread.sleep to "Stabilize" Results

Waiting for a fixed duration with `Thread.sleep(…)` does not turn parallel processing into sequential execution. Tests may pass on a fast machine and fail on CI. When observing asynchronous side effects, use conditional waiting with timeouts (such as `Scenario`) and assert actual state.

### 9.5. Do Not Enforce Order Unless the Contract Specifies It

If two independent events are published from different modules, verify each event's type, count, and payload. Adding a `containsExactly` assertion for an uncommitted order makes refactoring harder for the team even when business behavior remains correct.

## 10. Common Troubleshooting Table

| Symptom | Common cause | How to fix |
| --- | --- | --- |
| `hasSize(3)` passes despite wrong order | Only checking count | Use `extracting(…::stage).containsExactly(…)` |
| Order test fails when processing two orders concurrently | Comparing global order without filtering `orderId` | Verify each aggregate separately |
| `containsExactlyInAnyOrder` passes even when sequence is reversed | Assertion intentionally ignores order | Use `containsExactly` or `containsSubsequence` |
| Test fails because of unrelated extra events | Comparing the whole stream when contract only requires key milestones | Filter events or use partial ordering assertions |
| Publish test passes but listener processes out of order | Listener is asynchronous or runs after commit | Test side effects and design ordering at the processing layer |
| Test depends on JUnit execution order | Splitting steps of one flow across multiple test methods | Put the entire stimulus and assertions in one independent test |
| Used `@Order` and assumed end-to-end ordering | `@Order` does not guarantee completion in async/distributed environments | Verify the actual processing mechanism |
| Test checks types A and B separately, then concludes A before B | Two existence assertions carry no ordering information | Record a shared timeline or use a shared progress event |

## 11. Hands-on Exercise

Perform the following steps with `OrderWorkflowService`:

1. **Standard sequence:** run `publishesOrderStagesInRequiredOrder` and confirm the order `VALIDATED → STOCK_RESERVED → CONFIRMED`.
2. **Swap order:** swap the last two `publishEvent` calls. Compare `hasSize(3)` versus `containsExactly(…)`; revert after the intentional test failure.
3. **Missing and duplicate:** omit publishing `STOCK_RESERVED`, then try publishing `CONFIRMED` twice. Ensure the ordering test fails in both cases.
4. **Two interleaved orders:** write a flow processing two `orderId` values and assert order separately per order; do not enforce an unrequested global order.
5. **Partial ordering contract:** change the assertion to only require `VALIDATED` before `CONFIRMED`. Explain the difference between `containsSubsequence` and `containsExactly`.
6. **Listener integration:** if the project has `@Async` or `AFTER_COMMIT`, design an additional test observing side effects by `orderId`. Only conclude completion order when actual outcomes prove it.

**Completion criteria:** tests accurately catch swapped, missing, and duplicate milestones; unrelated events do not break tests if the contract does not require ordering for them. Learners can state **the order of which events, for which aggregate, and at which processing stage**.

## 12. Knowledge Check

**Question 1.** A flow emits `VALIDATED`, `STOCK_RESERVED`, and `CONFIRMED`, but swaps the last two milestones. Does `hasSize(3)` catch it?

**Answer:** No. You need an ordering assertion such as `containsExactly(VALIDATED, STOCK_RESERVED, CONFIRMED)` on the filtered stage sequence.

**Question 2.** Why filter by `orderId` before checking order in a test with multiple orders?

**Answer:** Because internal ordering per order may be a contract, while global ordering across independent orders is usually not guaranteed.

**Question 3.** What does `containsSubsequence(VALIDATED, CONFIRMED)` guarantee, and what does it not guarantee?

**Answer:** It guarantees that at least one `VALIDATED` appears before a `CONFIRMED` in order within the observed set; it does not forbid intermediate milestones and does not guarantee exact occurrence counts for each milestone.

**Question 4.** `PublishedEvents` shows `StockReserved` before `OrderConfirmed`. Does this prove two `@Async` listeners completed in the same order?

**Answer:** No. Publish/observation order and listener completion order are two different contracts.

**Question 5.** Does `ApplicationModules.verify()` replace event order verification tests?

**Answer:** No. `ApplicationModules.verify()` checks architectural boundaries and dependency relationships between modules. `@ApplicationModuleTest` with event assertions protects event-publishing behavior at runtime. Both test types can serve together as CI quality gates.

## Conclusion

When ordering is part of the business contract, define **the expected sequence per correlation key**, trigger the action in `@ApplicationModuleTest`, select events with `PublishedEvents.ofType(…)` and `matching(…)`, and compare the sequence using `extracting(…)` with `containsExactly(…)` or `containsSubsequence(…)`. Only apply ordering conclusions to the scope the test actually observes and the system guarantees. For asynchronous listeners, post-commit processing, or message brokers, add dedicated integration tests and ordering rules. Combining these behavior tests with `ApplicationModules.verify()` lets CI detect both architectural boundary violations and event contract regressions.

## References

- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Javadoc — PublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html)
- [Javadoc — PublishedEvents.TypedPublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.TypedPublishedEvents.html)
- [AssertJ Core — Iterable assertions](https://assertj.github.io/doc/#assertj-core-group-assertions)
