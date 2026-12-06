# Limitations of in-memory event delivery

A service updates an order to `APPROVED`, commits successfully, and uses a Spring event to request creating a dispatch slip. On a developer machine, the listener always runs. When redeploying the application right at that moment, the order is approved yet no dispatch slip appears. The database did not lose the order; the follow-up processing intent existed only in process memory with no recovery mechanism.

Spring application events suit communication between beans inside an application. They decouple the source of an event from interested components, yet decoupling listeners does not by itself create a durable queue, a processing acknowledgment protocol, or a post-restart replay mechanism.

This lesson places that limitation inside a Spring Data JPA application: the relationship between entity updates, event publication, commits, and side effects. Examples use Java 17+, Spring Framework 6.2, Spring Data JPA 3.5, and JPA with thread-bound transaction managers. Additional mechanisms like durable retries or an outbox must be designed separately; do not infer them from listener annotations.

## 1. Distinguish publishing, handling, and business completion

There are at least four independent milestones:

| Milestone | What happened | What cannot yet be inferred |
| --- | --- | --- |
| Create event object | An object representing the event exists | Anywhere received or persisted it |
| Call `publishEvent()` | Hands the event to Spring's publishing infrastructure | Event was durably saved or side effects finished |
| Listener starts running | A component began processing | Processing succeeded, committed, or can resume after restart |
| Side effect completes | A specific task reached its outcome | Every other listener also succeeded or will never duplicate |

The `ApplicationEventPublisher` API describes publishing as handing off to a multicaster; the contract itself does not dictate synchronous, asynchronous, or immediate execution. You must know the application's actual configuration. [Spring Framework: ApplicationEventPublisher](https://docs.spring.io/spring-framework/docs/6.2.5/javadoc-api/org/springframework/context/ApplicationEventPublisher.html)

Under typical default application context settings, listeners receive events synchronously on the publishing thread. However, `@Async`, a custom multicaster, or transaction-phase listeners alter execution timing. Never write business contracts based on the method name `publishEvent()` while ignoring these factors.

A clearer way to state the requirement is: "After an order is approved, the system must create a dispatch slip, even if an instance stops mid-way." That requirement is far stronger than "the method called the publisher."

## 2. Where do the limits of in-memory delivery lie?

### 2.1. Process and application context scope

Spring application events target communication between beans inside the same application context. They do not automatically broadcast across the network to all running instances. [Spring Framework: ApplicationContext event capabilities](https://docs.spring.io/spring/reference/6.2/core/beans/context-introduction.html)

Suppose the application has three instances A, B, and C. A request is handled by A and A calls the publisher. That does not make listeners on B or C receive the same event. A context hierarchy or extra distribution mechanism inside an application is separate configuration and does not turn application events into an inter-process messaging system.

Multiple listeners in the same context are also not a consumer group taking turns pulling one message. All matching listeners can be invoked together. If two listeners perform the same side effect, there is no default mechanism picking exactly one to run on behalf of the group.

### 2.2. No automatic store of pending work

An object on the heap, a callback waiting for a transaction to end, or a task sitting in an executor queue can all be lost when the process stops. They are not automatically reloaded from the database when the application starts up.

A clean restart also does not make the framework scan modified entities and recreate previously published events. To recover by scanning business data, you need criteria identifying missing work and an explicitly designed compensation mechanism.

### 2.3. No durable per-listener acknowledgment

Ordinary application events do not create a record like "dispatch listener has not yet processed event E." Nor do they persist attempt counts, retry schedules, or failure reasons so another instance can resume.

This does not mean a listener can run at most once. Publishers can re-emit, requests can be retried, and retry code can invoke side effects multiple times. What is missing is a durable delivery and recovery contract, not a universal guarantee on execution count.

## 3. JPA transactions do not automatically cover all side effects

### 3.1. Ordinary synchronous listeners

A synchronous `@EventListener` can run directly inside the publisher's transaction context when a transaction exists. This helps if the listener performs database work that must join the same unit of work.

However, external side effects such as sending HTTP requests or emails usually do not roll back with JPA. The following sequence can still occur:

```text
Đổi entity trong transaction
        |
        v
Phát event -> listener gửi HTTP thành công
        |
        v
Commit database thất bại
        |
        v
Database rollback, hệ thống ngoài đã nhận yêu cầu
```

Running synchronously makes the caller wait and may propagate certain errors, yet does not give two resources shared atomicity. Moving a side effect into a listener is insufficient to prevent "already sent while data failed to commit."

### 3.2. Transaction-bound listeners

`@TransactionalEventListener` binds handling to a transaction phase, defaulting to `AFTER_COMMIT`. Other phases include `BEFORE_COMMIT`, `AFTER_ROLLBACK`, and `AFTER_COMPLETION`. Without a transaction, the listener is skipped by default; `fallbackExecution = true` changes that condition. [Spring Framework: Transaction-bound Events](https://docs.spring.io/spring-framework/reference/6.2/data-access/transaction/event.html)

| Approach | What it helps with | Remaining limits |
| --- | --- | --- |
| Synchronous `@EventListener` | Coordinates logic in the call flow | May run before commit; external resources do not roll back |
| `BEFORE_COMMIT` | Performs work before the transaction finishes | Commit can still fail afterward |
| `AFTER_COMMIT` | Starts only after successful commit | Gap exists after commit finishes before work completes |
| `AFTER_ROLLBACK` | Reacts to rolled-back transactions | Reaction remains in memory and can fail |
| `@Async` combined with listener | Moves work onto an executor | No durable storage, retries, or publisher transaction |

Enabling fallback is not a retry mechanism. It allows execution when a transaction is absent, while also changing the meaning of "run only after commit." If the design requires a real transaction, find why the transaction is missing instead of enabling fallback just to make tests pass.

### 3.3. AFTER_COMMIT solves timing, not durability

```text
T0: Thay đổi đơn hàng
T1: Đăng ký xử lý sự kiện theo transaction
T2: Database commit thành công
T3: Listener AFTER_COMMIT bắt đầu
T4: Hệ thống ngoài hoàn thành tác dụng phụ
```

If the process stops after T2 yet before T3, the order remains approved without the side effect. If it stops after the external system processes yet before the application records the outcome, completion status can become uncertain.

Switching from a pre-commit listener to `AFTER_COMMIT` eliminates one kind of timing bug, yet leaves the post-commit recovery problem. The two issues must be addressed separately.

## 4. Example of an order-approval flow using in-memory events

The example illustrates boundaries, not a reliable delivery mechanism for mandatory tasks. Public types belong to package `com.example.order`, each placed in its corresponding Java file.

### 4.1. Entity and event snapshot

```java
package com.example.order;

public enum OrderStatus {
    DRAFT,
    APPROVED
}
```

```java
package com.example.order;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String customerCode;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal total;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Version
    private long version;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String customerCode, BigDecimal total) {
        this.customerCode = customerCode;
        this.total = total;
        this.status = OrderStatus.DRAFT;
    }

    public void approve() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Đơn hàng không còn ở trạng thái DRAFT");
        }
        status = OrderStatus.APPROVED;
    }

    public Long getId() { return id; }
    public String getCustomerCode() { return customerCode; }
    public BigDecimal getTotal() { return total; }
    public OrderStatus getStatus() { return status; }
}
```

```java
package com.example.order;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderApproved(
    UUID eventId,
    Long orderId,
    String customerCode,
    BigDecimal total,
    Instant occurredAt
) {
}
```

The event carries value data describing the state at publication time rather than retaining the managed entity. Entities can be mutated further, detached, or hold lazy associations inaccessible when listeners run late or on another thread. Snapshots do not add durability by themselves, yet they make the data contract clearer.

`eventId` identifies a specific event. `orderId` identifies the business object. The two keys do not replace each other: one order can have multiple distinct events, and one event can be retried for delivery multiple times.

### 4.2. Service modifying the entity and publishing the event

```java
package com.example.order;

import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository extends JpaRepository<PurchaseOrder, Long> {
}
```

```java
package com.example.order;

import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderTimeConfiguration {

    @Bean
    Clock orderClock() {
        return Clock.systemUTC();
    }
}
```

```java
package com.example.order;

import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository repository;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderService(OrderRepository repository,
                        ApplicationEventPublisher publisher,
                        Clock clock) {
        this.repository = repository;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public void approve(long orderId) {
        PurchaseOrder order = repository.findById(orderId).orElseThrow();
        order.approve();

        publisher.publishEvent(new OrderApproved(
            UUID.randomUUID(),
            order.getId(),
            order.getCustomerCode(),
            order.getTotal(),
            clock.instant()
        ));
    }
}
```

Callers must invoke the service bean through its proxy so the transaction applies per standard configuration. The entity is managed and modified inside the same transaction. There is no need to add `save()` solely for dirty checking to detect an already-managed entity in this example.

At the moment `publishEvent()` runs, `approve()`'s transaction has not necessarily committed. Even calling `flush()` before publishing does not turn changes into a completed commit: flush sends SQL to synchronize state, while the transaction can still roll back.

### 4.3. Post-commit listener and practice adapter

```java
package com.example.order;

public interface DispatchGateway {
    void requestDispatch(OrderApproved event);
}
```

```java
package com.example.order;

import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class DispatchListener {

    private final DispatchGateway gateway;

    public DispatchListener(DispatchGateway gateway) {
        this.gateway = gateway;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onApproved(OrderApproved event) {
        gateway.requestDispatch(event);
    }
}
```

To test without connecting a real shipping system, you can use the following adapter. It only records calls in memory, creates no real dispatch slip, and has no recovery mechanism:

```java
package com.example.order;

import java.util.List;
import java.util.concurrent.ConcurrentLinkedQueue;
import org.springframework.stereotype.Component;

@Component
public class RecordingDispatchGateway implements DispatchGateway {

    private final ConcurrentLinkedQueue<OrderApproved> received =
        new ConcurrentLinkedQueue<>();

    @Override
    public void requestDispatch(OrderApproved event) {
        received.add(event);
    }

    public List<OrderApproved> receivedEvents() {
        return List.copyOf(received);
    }
}
```

After a service call commits, you can verify the adapter received the event with the matching `orderId`. Replacing the adapter with a real HTTP client exposes the same listener to timeouts, uncertain outcomes, and side effects that JPA cannot roll back.

The example deliberately does not persist a pending-work record. If the process stops after commit yet before calling the gateway, no data exists in the example for a restart to re-deliver that event.

## 5. Errors are observed differently depending on listener type

### 5.1. Ordinary synchronous listeners

In a synchronous configuration without custom error handling, an exception from a regular listener can escape back into the publishing path and interrupt calling subsequent listeners. If a runtime exception continues escaping the transactional method, default rollback rules can apply.

If the application catches exceptions or configures a different error handler, behavior changes. Never treat "the publisher returned normally" as standalone proof that all listeners achieved their business goals under all configurations.

An earlier listener may already have sent a request to an external system before a later listener throws. JPA rollback cannot undo the already-sent request. Listener ordering does not create a distributed transaction across side effects.

### 5.2. AFTER_COMMIT listeners

When a listener runs in this phase, the business commit is already finished. A failure sending the dispatch slip does not automatically revert the order back to `DRAFT`.

You should also not expect all post-commit errors to return to the caller the same way errors from an ordinary synchronous `@EventListener` do. Spring describes the `AFTER_COMMIT` phase of transactional event listeners as part of the `AFTER_COMPLETION` chain; exceptions in completion callbacks are handled by the corresponding mechanism, typically logged rather than propagated like pre-commit callbacks. [Spring Framework: TransactionPhase](https://docs.spring.io/spring-framework/docs/6.2.12/javadoc-api/org/springframework/transaction/event/TransactionPhase.html), [TransactionSynchronization](https://docs.spring.io/spring-framework/docs/6.2.0/javadoc-api/org/springframework/transaction/support/TransactionSynchronization.html)

API contracts for clients should rely on durable states controlled by the system. "Order approved" and "dispatch slip created" should be distinct outcomes if they do not reside within the same atomic unit of work.

### 5.3. Writing to the database from a post-commit listener

In the post-commit phase, old transaction resources may still be reachable, yet new changes do not automatically receive another commit. Spring warns explicitly about this case in the `@TransactionalEventListener` contract. [Spring Framework: TransactionalEventListener](https://docs.spring.io/spring-framework/docs/6.2.12/javadoc-api/org/springframework/transaction/event/TransactionalEventListener.html)

If the listener needs to write a separate database state, invoke another bean with a new transaction as appropriate, such as a public method with `@Transactional(propagation = REQUIRES_NEW)`. That gives the write operation its own commit boundary.

However, opening a new transaction only when the listener starts still leaves a gap after the initial commit before the new transaction is created. This is not how to make in-memory events durable. If a work record must exist alongside the order, write it inside the original transaction.

## 6. @Async changes the execution thread, not creating a durable queue

You can replace the synchronous listener in the example with an `@Async` listener if the application enables async and configures an executor. Do not register both versions simultaneously for the same side effect unless you intend to run it twice.

Example handler method for the asynchronous version:

```java
@Async("dispatchExecutor")
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void onApproved(OrderApproved event) {
    gateway.requestDispatch(event);
}
```

`@Async` belongs to `org.springframework.scheduling.annotation.Async`; infrastructure needs `@EnableAsync` and a correspondingly named executor. Those settings are execution prerequisites, not a mechanism persisting tasks to the database.

When executing on another thread, the publisher's thread-bound transaction is not propagated automatically. If database access is needed, the listener must establish its own appropriate boundary. Other thread-locals such as identity or logging contexts also need explicit propagation policies; never rely on them accidentally lingering on a thread pool.

Exceptions in asynchronous listeners are not propagated back to the caller like synchronous calls. Configure appropriate error observation, yet logging errors still does not provide durable retries. [Spring Framework: asynchronous event listeners](https://docs.spring.io/spring/reference/6.2/core/beans/context-introduction.html)

Furthermore, since Spring Framework 6.1, transaction-synchronized listeners are not arbitrarily handed off in their entire transaction-synchronization lifecycle to an executor by the multicaster; the target listener method itself can still use its own async mechanism. Therefore, do not assume adding an executor to the multicaster makes every transactional listener execute asynchronously in the same way. [Spring Framework: TransactionalApplicationListener](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/transaction/event/TransactionalApplicationListener.html)

### 6.1. Executor limits remain unchanged

- Tasks accepted into a heap queue can be lost on abrupt process termination.
- A full queue can reject tasks per executor policy; never assume rejected tasks were saved for retry.
- Slow listeners can grow the queue and consume memory if unbounded.
- Multiple workers can complete events out of publish order.
- Graceful shutdown can grant tasks extra time, yet does not cover crashes or forced kills.

`@Async` fits decoupling execution duration from the calling thread when those limits are acceptable or covered by an additional recovery mechanism. It is not an automatic replacement for a persistent queue.

## 7. Spring Data domain events have the exact same delivery limits

`@DomainEvents` lets an aggregate provide events for Spring Data to publish when supported repository methods are invoked. `@AfterDomainEventPublication` enables actions such as clearing the event list after publishing. These events are dispatched through the application events infrastructure; the annotations do not create a durable message store. [Spring Data JPA: Publishing Events from Aggregate Roots](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/core-domain-events.html)

Distinguish "published from the aggregate" from "durably processed by every receiver." A transaction-bound listener may only have registered to await commit; an async listener may only have been scheduled. Clearing the list on the aggregate is not an acknowledgment from the delivery system.

The trigger path also matters. Dirty checking automatically updating a managed entity does not mean repository domain-event publication mechanisms were invoked. Conversely, calling the repository again can re-emit events if the list or business code recreates them. Never use these annotations to infer an exactly-once delivery guarantee.

Whether publishing manually from a service or using domain events from an aggregate, the same question must be answered: if the process stops right after commit, what information survives to resume the work?

## 8. Failure windows to map out before choosing a mechanism

| Failure timing | State that can remain | Self-recovers with in-memory events? |
| --- | --- | --- |
| Before commit | Transaction may roll back | Side effects should not be emitted for uncommitted changes |
| After commit, before listener | Order approved, no dispatch slip created | Without a pending record, no automatic awareness to re-deliver |
| After async enqueue, before worker | Order approved, task sits on heap | Restart does not restore this queue |
| External system processed, response lost | Side effect may have occurred, caller unaware | Cannot infer from timeout that it was not processed |
| One listener succeeds, another fails | Partial work completed | No shared transaction undoing all parties |
| Request or job retried | May trigger additional executions | No default business deduplication |

This table also explains why "retry on error" is not a complete design. Retries must know which work needs retrying, preserve that information across restarts, and handle cases where the previous attempt already produced the side effect without returning confirmation.

Do not label a mechanism "exactly once" simply because a test calls the publisher once and a mock receives it once. That test does not cover crashes, timeouts, request retries, or duplicate publication paths.

## 9. When work must be recoverable

### 9.1. Persist intent in the same transaction as business data

If creating a dispatch slip is mandatory, one design approach is writing processing intent to the database inside the order-approval transaction. That record can be a pending job row or an outbox event, depending on the system's contract.

```text
Transaction duyệt đơn
    |
    +-- UPDATE purchase_order -> APPROVED
    |
    +-- INSERT công việc chờ / outbox event
    |
    v
Commit cả hai hoặc rollback cả hai
    |
    v
Worker/relay đọc công việc đã commit
    |
    v
Gửi sang hệ thống ngoài
    |
    v
Ghi nhận kết quả, thử lại khi phù hợp
```

The essential property is that workers can find the work again after a restart. An in-memory listener can act as a wake-up signal to prompt the worker quickly, yet a mechanism scanning pending persisted data must remain in case that signal is lost.

Do not write the pending record only inside an `AFTER_COMMIT` listener and treat it as atomic with the order. The window between order commit and listener write still exists. For both parts to coexist atomically, they must be written in the same initial transaction or use an equivalent proven coordination mechanism.

### 9.2. A durable broker does not automatically unite two independent writes

Sending a message to a broker and committing JPA are two operations across two resources. Sending before commit risks releasing messages even if the database rolls back. Sending after commit leaves a window where the process can stop before sending.

A persistent broker helps the message-transport side, yet does not atomically join the order write with message publication. Design that coordination explicitly, such as persisting an outbox in the database and relaying it, rather than simply replacing a listener call with a broker call.

### 9.3. Durable storage still requires handling duplicates

A relay may send successfully and stop before marking the record sent. Upon recovery, it can resend. Therefore, receivers need an idempotency policy appropriate to the side effect.

Components of such a policy can include:

- Keeping the event ID constant across retry attempts for the same event.
- A key distinguishing individual consumers when one event has multiple independent handlers.
- Unique constraints or durably persisted processing states.
- Atomic commits of business changes and processed markers when residing in the same database.
- External system idempotency keys when operating over HTTP or other resources.

An in-memory `Set<UUID>` only prevents duplicates within that set's lifetime and still needs proper concurrency handling. It does not substitute for durable processed markers when survival across restarts is required.

`eventId` in the example is generated when approval happens. When retrying delivery of the same event, preserve that ID. If every retry generates a new UUID, receivers cannot deduplicate by the original event ID. If clients retry the whole business command, command-level idempotency via keys or states is also required.

### 9.4. Do not use listener ordering as a durable workflow

`@Order` can describe listener execution order within supported scopes. It does not create a progress log for a workflow, does not preserve order across instances, and does not guarantee completion order when multiple tasks run in parallel.

If step B may only start after step A is durably confirmed, express states and transition conditions explicitly. A chain of multiple dependent listeners linked only by in-memory ordering is hard to recover after mid-way failures.

## 10. Choosing guarantees for concrete requirements

| Need | Suitable approach | What must be accepted or added |
| --- | --- | --- |
| Internal notifications that can be recomputed, e.g., local cache refresh | Application events | Notifications may be lost; must have canonical data source to recompute |
| Database logic that must succeed together with the use case | Direct calls or synchronous listener in the right transaction | Does not cover external resources; manage order and errors |
| Secondary tasks that can be skipped on crash | Post-commit listener, possibly async | Document limits and observe errors |
| Work that must resume after restart | Durable job record or stored event | Worker, processing states, retries, and idempotency |
| Distribution across multiple processes or services | Appropriate inter-process delivery infrastructure | Coordinate with JPA transactions, schemas, and receiver contracts |

Recomputation-based recovery must also be verified. "We can scan APPROVED orders lacking dispatch slips" works only if there is a reliable way to determine whether a slip was created, without missing intermediate states or creating duplicates when external systems respond slowly.

Not every notification needs an outbox. However, when a step is business-mandatory, lacking a recovery mechanism must be a visible conscious decision, not an accidental side effect of using a convenient annotation.

## 11. Practicing testing timing and delivery limits

### 11.1. Testing commit and rollback with real transactions

Testing `AFTER_COMMIT` must actually cross a commit. A test marked `@Transactional` that automatically rolls back at test end can keep the listener from running even though the service works when invoked by normal requests.

The example below uses `TransactionTemplate` to control boundaries explicitly. It uses the example's in-memory recording adapter without adding `@Async`. The test class has no `@Transactional` on the class or methods.

```java
package com.example.order;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
class OrderEventBoundaryTest {

    @Autowired OrderRepository repository;
    @Autowired OrderService service;
    @Autowired RecordingDispatchGateway gateway;
    @Autowired PlatformTransactionManager transactionManager;

    private TransactionTemplate tx() {
        return new TransactionTemplate(transactionManager);
    }

    private Long createDraft() {
        return tx().execute(status -> repository.saveAndFlush(
            new PurchaseOrder("customer-17", new BigDecimal("150.00"))
        ).getId());
    }

    private List<OrderApproved> eventsFor(Long orderId) {
        return gateway.receivedEvents().stream()
            .filter(event -> event.orderId().equals(orderId))
            .toList();
    }

    @Test
    void dispatchRunsAfterCommit() {
        Long orderId = createDraft();

        tx().executeWithoutResult(status -> {
            service.approve(orderId);
            assertThat(eventsFor(orderId)).isEmpty();
        });

        assertThat(eventsFor(orderId)).hasSize(1);
        OrderStatus savedStatus = tx().execute(status ->
            repository.findById(orderId).orElseThrow().getStatus());
        assertThat(savedStatus).isEqualTo(OrderStatus.APPROVED);
    }

    @Test
    void rollbackDoesNotDispatch() {
        Long orderId = createDraft();

        tx().executeWithoutResult(status -> {
            service.approve(orderId);
            status.setRollbackOnly();
        });

        assertThat(eventsFor(orderId)).isEmpty();
        OrderStatus savedStatus = tx().execute(status ->
            repository.findById(orderId).orElseThrow().getStatus());
        assertThat(savedStatus).isEqualTo(OrderStatus.DRAFT);
    }
}
```

The example needs a working Spring Boot app configured with a JPA datasource and the beans above. Fixtures must be managed, cleaned up, or run against a recreated test database per project practices. Filtering by `orderId` prevents events from other cases from skewing assertions.

These two cases demonstrate execution timing and rollback outcomes in the example's synchronous setup. They do not prove events are durably stored or immune to loss on crash.

### 11.2. Adding deliberate failure scenarios

| Scenario | What to verify |
| --- | --- |
| Published outside transaction, fallback off | Transactional listener skips handling |
| Gateway throws after commit | Order remains committed; error observed on configured channel |
| Regular listener throws during sync publish | Propagation, rollback, and other-listener behavior per actual config |
| Async executor rejects task | Task is not treated as persisted for retry |
| Gateway times out after executing side effect | Retries do not duplicate side effects per idempotency contract |
| Restart while work remains | Durable-storage design finds work again; in-memory design has no source to replay |
| Two deliveries with same event ID | Consumer achieves the same business outcome per duplicate-handling policy |

To test async, use conditional waiting with clear timeouts such as latches or appropriate assertion-waiting utilities. Do not assert immediately after `publishEvent()` and conclude a listener did not run, and do not rely on arbitrary sleeps as trustworthy evidence.

Crashes require an integration test or controlled drill. Throwing an exception inside a listener is not equivalent to the process stopping after commit. When testing recovery, prove that a new process can locate pending data and process it per contract, not merely that startup succeeds.

### 11.3. Testing data, not just mock calls

A mock receiving an event proves a corresponding call happened in the test case. It does not prove the database committed, external systems finished, or processing markers were stored. For mandatory tasks, assertions must cover business state and work state at the right transaction boundary.

If using an outbox, verify rollback leaves no outbox event for a canceled change and commit preserves both business data and processing intent. If using an idempotent consumer, verify deduplication records and business outcomes cannot diverge after a mid-way failure.

## 12. Operational observability and self-check questions

Distinguish metrics or logs for publishing, processing start, success, and failure. Attach `eventId`, aggregate keys, and handler names to trace specific cases. Never apply the same "sent" label to both creating an event object and external confirmation of completion.

Logs and counters aid diagnosis, yet do not automatically become a replayable work list. If reprocessing is required, you need a durable data source workers understand and can query. For in-memory queues, tracking queue depth and task-rejection errors exposes pressure without eliminating restart limits.

Answer these questions to check your design:

1. Does `publishEvent()` returning prove the dispatch slip was created? Which configurations affect the answer?
2. Why can a pre-commit listener produce side effects even if JPA rolls back afterward?
3. Which failure window remains when switching to `AFTER_COMMIT`?
4. Why does `@Async` not make tasks survive a restart?
5. Does an instance publishing an application event cause other instances to receive it?
6. Why is clearing the `@DomainEvents` list not a delivery acknowledgment from all consumers?
7. How does writing an outbox record inside a post-commit listener differ from writing in the original transaction?
8. Why can a durable relay still deliver the same event multiple times?
9. Across what scope must an event ID stay stable, and what different problem does a command ID solve?
10. What must a test with an auto-rolling-back transaction change in order to test post-commit listeners?

A clear design must state which work can be lost, which work must recover, what data survives a crash, and how duplicate deliveries are handled. In-memory events are a mechanism for decoupling components inside an application; stronger delivery guarantees must be built and verified separately.
