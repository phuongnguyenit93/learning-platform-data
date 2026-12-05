# @TransactionalEventListener and Post-Commit Execution Timing

An `OrderConfirmed` event can be published while the application service is still executing its transaction. If a listener sends an email at that exact moment, the customer may receive a confirmation email while the transaction subsequently rolls back.

`@TransactionalEventListener` lets you bind event handling to a specific phase of a transaction. With `AFTER_COMMIT`, the listener is invoked only after the transaction it participated in has committed successfully. This is a tool for controlling **execution timing**, not a durable message queue.

This lesson belongs to the **Aggregate Events** chapter of the **SPRING_DATA_COMMONS** module. It connects aggregate-root events with repositories, CRUD, and Spring's transaction infrastructure, while clarifying which guarantees depend on the store, transaction manager, and how the application orchestrates the use case.

## 1. Why is publishing an event not enough?

Consider an order confirmation use case:

```text
Begin transaction
    Load order
    order.confirm(...)
    repository.save(order)
    Publish OrderConfirmed
    Perform another write operation
    Write operation fails
Rollback
```

If a regular `@EventListener` sends an email as soon as the event is published, the email may already have left the system before the final write fails.

There are three distinct milestones:

| Milestone | What happened | What cannot yet be inferred |
| --- | --- | --- |
| Aggregate records the event | The model accepted a transition in memory | Data has committed |
| Event is published | Event infrastructure received the publication call | Transaction will succeed |
| Transaction commits successfully | Changes committed per the transactional resource's contract | External systems received the notification |

A post-commit listener fits when a reaction only makes sense if data has committed. It cannot fix a flawed domain model, replace aggregate invariants, or add transactions to a store lacking supporting configuration.

### 1.1. Domain events are still created in business behavior

An aggregate can do the following:

```java
public void confirm(Instant now) {
    checkConfirmationRules();
    status = Status.CONFIRMED;
    registerEvent(new OrderConfirmed(
            UUID.randomUUID(), id, now
    ));
}
```

This is an illustrative snippet inside a root extending `AbstractAggregateRoot`; `checkConfirmationRules`, `status`, and `id` belong to the application model.

Choosing `AFTER_COMMIT` is a consumer-side decision. Do not move the entire `confirm` behavior into a post-commit listener. Confirmation rules and state transitions must still happen on the business execution path before saving.

## 2. How does Spring Data Commons connect to Spring transactions?

Two groups of APIs hold separate responsibilities:

| API | Belongs to | Role |
| --- | --- | --- |
| `@DomainEvents` | Spring Data Commons | Supplies the aggregate's events |
| `@AfterDomainEventPublication` | Spring Data Commons | Clears events after publication |
| `AbstractAggregateRoot` | Spring Data Commons | Supports recording and managing transient events |
| `ApplicationEventPublisher` | Spring Framework | Publishes application events |
| `@EventListener` | Spring Framework | Registers a regular application listener |
| `@TransactionalEventListener` | Spring Framework | Registers handling bound to a transaction phase |

`@TransactionalEventListener` is not a Spring Data–only annotation. It can also receive events published directly via `ApplicationEventPublisher`.

With aggregate events, a typical flow is:

```text
Behavior on aggregate
        |
        v
Pending event list
        |
        v
Supported repository call through Spring Data proxy
        |
        v
ApplicationEventPublisher
        |
        v
Register handling with currently active transaction
        |
        v
Execute in selected phase
```

Both the aggregate's event list and the transaction callback registration are in-memory state. Neither automatically becomes a durable event log.

### 2.1. Publication and list cleanup can happen before commit

After publishing events, Spring Data can invoke the method annotated with `@AfterDomainEventPublication` to clear the list on the aggregate. Meanwhile, the transactional listener has already registered to wait for transaction completion.

Therefore:

- An empty list does not mean the transaction committed.
- Clearing the list does not cancel the callback already registered for the event.
- A rollback may prevent the `AFTER_COMMIT` listener from running, even though the event-clearing callback already ran.
- Do not use the pending list inside an aggregate as a retry mechanism after process termination.

### 2.2. Repositories do not decide a listener's phase

A repository can provide the publication point, while each listener picks its phase via its annotation. One event can be received by multiple listeners in different phases.

If a transaction needs to wrap both business changes and publication, the application service should establish an explicit boundary. Do not assume a repository method's own transaction always spans every interceptor or every event-publishing snippet in the application.

## 3. Phases of @TransactionalEventListener

The annotation belongs to package:

```java
org.springframework.transaction.event.TransactionalEventListener
```

Phases are declared using `TransactionPhase`:

| Phase | Execution timing | Practical interpretation |
| --- | --- | --- |
| `BEFORE_COMMIT` | Before the transaction commits | Can still affect the commit if handling fails under transaction rules |
| `AFTER_COMMIT` | After commit succeeds | Does not run for a rolled-back transaction |
| `AFTER_ROLLBACK` | After rollback | Observe or handle failed-transaction situations |
| `AFTER_COMPLETION` | After completion, covering commit and rollback | Does not distinguish success merely from the listener being called |

`AFTER_COMMIT` is the default phase of `@TransactionalEventListener`. Writing the phase explicitly often makes intent clear immediately:

```java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
```

### 3.1. BEFORE_COMMIT is still not durable success

A `BEFORE_COMMIT` listener may finish successfully yet the subsequent commit step still fails—for example due to conflicts or resource errors.

Therefore, do not trigger an irreversible external side effect and treat completion of a pre-commit listener as proof the transaction is guaranteed to succeed.

If the listener writes extra data that must be atomic with the main data, it must genuinely participate in the current transaction and use a resource capable of joining that transaction. The pre-commit phase does not create atomicity across multiple databases on its own.

### 3.2. AFTER_COMMIT does not mean after returning the HTTP response

In typical imperative flows, a transactional listener without `@Async` runs on the thread completing the transaction. The service proxy may still be finishing its call while the post-commit listener executes.

Consequently, a slow listener can increase request latency. These milestones are not identical:

```text
Database commit succeeds
Post-commit listener executes
Service call returns
HTTP response finishes sending
```

`AFTER_COMMIT` binds only to the transaction milestone. It does not guarantee the HTTP response has been sent or the user has seen the result.

### 3.3. Callback details to distinguish

In Spring's transaction synchronization mechanism, `AFTER_COMMIT` listeners execute along the post-completion chain after a transaction finishes successfully. Do not equate it 1-to-1 with writing a custom `TransactionSynchronization.afterCommit()` callback and assume every exception-handling detail is identical.

At the application design level, the critical conclusion is: when this listener runs, the source transaction's commit has already succeeded; a new error cannot roll back an already committed transaction.

## 4. Minimal listener example

An immutable event can be declared as:

```java
import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {
}
```

`occurredAt` is when the business action was recorded, and does not automatically become the commit timestamp.

Listener:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class OrderAfterCommitListener {

    private static final Logger log =
            LoggerFactory.getLogger(OrderAfterCommitListener.class);

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderConfirmed event) {
        log.info("Committed order: orderId={}, eventId={}",
                event.orderId(), event.eventId());
    }
}
```

Prerequisites:

1. The listener is a Spring-managed bean discovered by the event listener infrastructure.
2. The event is published through appropriate Spring infrastructure.
3. At publication time, a suitable transaction is active to register the callback, unless fallback is explicitly enabled.
4. That transaction commits successfully.

Logging in the example only helps observe timing. It is not proof that an email or integration message was durably delivered.

## 5. Transaction boundaries and the no-transaction case

### 5.1. Place transactions at the application service

With a `PurchaseOrder` model having `confirm` behavior and aggregate event recording, the service can orchestrate as follows:

```java
import java.time.Clock;
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ConfirmOrderService {

    private final PurchaseOrderRepository orders;
    private final Clock clock;

    public ConfirmOrderService(PurchaseOrderRepository orders, Clock clock) {
        this.orders = orders;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        PurchaseOrder order = orders.findById(orderId)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Order not found: " + orderId
                ));

        order.confirm(clock.instant());
        orders.save(order);
    }
}
```

`PurchaseOrderRepository` is the model's repository, while `PurchaseOrder` mapping, the `Clock` bean, and the transaction manager must be configured for the project's store. The example focuses on orchestration boundaries without redeclaring the entire entity.

With a repository path supporting aggregate events, publication occurs within the scope of this use case. If publishing an event manually via `ApplicationEventPublisher`, also place that call inside the transaction the listener must bind to.

Do not let Spring Data publish the aggregate's event while also manually calling `publishEvent` for the same event in the service without a clear reason. Two publication calls can cause duplicate processing.

### 5.2. Annotations work only when calls go through proper infrastructure

In common transactional proxy mode, annotating a method with `@Transactional` is insufficient if it is called directly from another method on the same instance in a way that bypasses the proxy.

Example to review:

```java
public void process(UUID orderId) {
    this.confirm(orderId);
}

@Transactional
public void confirm(UUID orderId) {
    // Expects a transaction to open, but self-invocation may bypass the proxy.
}
```

If no outer transaction wraps the call, the listener may fail to register for a phase and be skipped under default configuration.

Also check cases where the service was instantiated manually with `new`, the wrong transaction manager is used, or publication happens after the transactional service call already returned. An annotation on a method does not extend the transaction to code executing after that call returns.

### 5.3. `fallbackExecution` does not fabricate a commit

By default, when no suitable transaction is active, `@TransactionalEventListener` does not execute the listener.

You can explicitly declare:

```java
@TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT,
        fallbackExecution = true
)
public void on(OrderConfirmed event) {
    // When no transaction is active, this is fallback execution at publication time.
}
```

With `fallbackExecution = true`, if there is no transaction to bind to, the listener can run immediately on the fallback path. In that case, there is no commit to wait for.

| Transaction at publication | Fallback | Behavior for AFTER_COMMIT listener |
| --- | --- | --- |
| Suitable transaction present, then commits | `false` or `true` | Runs after commit |
| Suitable transaction present, then rolls back | `false` or `true` | Does not run in AFTER_COMMIT phase |
| No suitable transaction | `false` | Skips listener |
| No suitable transaction | `true` | Runs fallback immediately, no post-commit guarantee |

Do not enable fallback just to make a listener show up without investigating why the transaction is missing. If business behavior strictly requires running only after commit, fallback alters the very contract you intended to keep.

### 5.4. Which transaction does the listener bind to?

In the imperative model, registration binds to the currently active transaction at publication time, not based on entity name or event contents.

| Orchestration style | Meaning to understand |
| --- | --- |
| `REQUIRED` joins an outer transaction | Listener waits for the outcome of the physical transaction it joined |
| A `REQUIRES_NEW` service publishes the event | Listener binds to that new transaction |
| Outer transaction rolls back after the inner new transaction committed | Cannot undo the inner transaction's commit or post-commit reactions |
| `NESTED` uses savepoints when supported | Do not assume ending a nested scope equals an independent physical commit |

If multiple transaction boundaries must be distinguished, represent them explicitly in the service design. Do not assume every listener with the same phase name waits for one global commit.

## 6. Writing data from a post-commit listener

### 6.1. Why simply calling a repository can be misleading

After commit, some transactional resources may remain bound to the thread during cleanup and callback phases. Still being able to read data or seeing a persistence context does not prove the old transaction can commit again.

Therefore, if an `AFTER_COMMIT` listener needs to write new data, do not rely on a default `REQUIRED` propagation and assume the write becomes part of the transaction that just finished.

For an independent post-commit write task, a common option is calling another bean with a `@Transactional(propagation = REQUIRES_NEW)` method.

### 6.2. JDBC example with a new transaction

Suppose the project uses JDBC and has an observation table for confirmations:

```sql
create table order_confirmation_audit (
    event_id varchar(36) primary key,
    order_id varchar(36) not null
);
```

This table only illustrates an independent supplemental write task. If the audit record is a mandatory requirement that must be atomic with the order change, put it into the primary transaction or a suitable durable storage design from the start.

Writer:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ConfirmationAuditWriter {

    private final JdbcTemplate jdbc;

    public ConfirmationAuditWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void record(OrderConfirmed event) {
        jdbc.update("""
                insert into order_confirmation_audit(event_id, order_id)
                values (?, ?)
                """,
                event.eventId().toString(),
                event.orderId().toString());
    }
}
```

Replace the observing listener from section 4 with a listener calling the writer:

```java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class OrderAfterCommitListener {

    private final ConfirmationAuditWriter writer;

    public OrderAfterCommitListener(ConfirmationAuditWriter writer) {
        this.writer = writer;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderConfirmed event) {
        writer.record(event);
    }
}
```

The example assumes `JdbcTemplate` and the transaction manager manage the same `DataSource`; this choice is specific to JDBC. If the project has multiple transaction managers, specify the appropriate manager in the annotation rather than relying on an unclear default.

The crucial point is that `writer.record` goes through a different bean/proxy. Putting `REQUIRES_NEW` on a method and calling it via `this.record(...)` may fail to open a new transaction in proxy mode.

### 6.3. Two transactions have two independent outcomes

```text
T1: save order ---------- commit succeeds
                              |
                              v
T2: write new audit ----- independent commit or rollback
```

If T2 fails, the order committed in T1 remains persisted. This is the consequence of a two-transaction design, not a rollback bug to "fix" by throwing a louder exception.

The primary key `event_id` prevents inserting two rows with the same ID, yet the example does not implement a full duplicate-handling policy. If the same event is delivered again, the insert statement may fail due to a constraint violation. To treat duplicates as already processed, design the write operation and conflict handling properly for the store; do not just catch the exception and continue a transaction already marked rollback-only.

When opening a new transaction while outer transaction resources have not finished cleaning up, the application may require an extra connection. Account for connection pool sizing and concurrent load when choosing this pattern.

## 7. Errors, latency, and asynchronous execution

### 7.1. Post-commit failures do not revert committed data

Consider the sequence:

```text
Order commit succeeds
Invoke AFTER_COMMIT listener
Notification sending service fails
```

The outcome is that the order is durably confirmed while the supplemental reaction remains incomplete.

Do not describe this situation as the entire use case rolling back. Nor should you assume every exception from a post-commit listener propagates unaltered back to the HTTP caller. With standard post-completion callback paths, errors may be logged by the infrastructure rather than failing the business call in the expected way; configuration and runtime behavior should be verified in your project.

The application must decide explicitly:

- Can a failed reaction be ignored?
- Is there a pending state or job record for reprocessing?
- Who monitors errors and retries?
- When the client retries the command, could side effects repeat?

### 7.2. `@Async` changes where work runs, without adding durability

You can combine:

```java
@Async
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void on(OrderConfirmed event) {
    // Runs on configured executor.
}
```

The application must configure async support and an appropriate executor. In this usage, scheduling the listener is bound to the post-commit phase, while the work itself executes on another thread.

Consequences:

- The transaction bound to the source thread does not automatically propagate to the async thread.
- Security context, tenant context, or MDC requires a dedicated propagation strategy when needed.
- With an async method returning `void`, errors are typically handled via the async error handler rather than thrown back to the event publisher.
- Process termination or task rejection by the executor can still lose work without durable storage.

Do not pass a managed entity to an async listener and assume lazy associations remain accessible. Use deliberate payloads and separate transactions for operations that need them.

### 7.3. Listener ordering is not a durable workflow

`@Order` can control listener invocation order within the corresponding infrastructure's scope. It does not provide completion order across async tasks, does not create a shared transaction, and does not guarantee a later listener observes durable success from an earlier listener.

If step B must strictly execute only after step A completes durably, model that relationship with explicit orchestration or job state. Do not rely purely on annotation ordering.

## 8. AFTER_COMMIT and the lost-notification window

### 8.1. Successful commit does not guarantee the reaction executes

An event held only in memory faces failure windows:

| When the process stops | Possible state |
| --- | --- |
| Before source transaction commits | Transaction did not reach an application-confirmed commit |
| After commit, before listener completes | Primary data committed, yet reaction may not have occurred |
| After external party receives notification, before send result is recorded | Reprocessing may produce a duplicate |

You cannot close these windows simply by switching `@EventListener` to `@TransactionalEventListener` or adding `@Async`.

If the reaction is an auxiliary notification that can be reconstructed from current data, a simple policy may be acceptable. If the message must reliably be sent, persist the send intent durably.

### 8.2. Transactional outbox saves intent before commit

A common design:

```text
T1:
    Write PurchaseOrder changes
    Write corresponding outbox record
    Commit both in the same effective transaction
                         |
                         v
Relay:
    Read unsent records
    Send message
    Record progress per retry policy
                         |
                         v
Consumer:
    Process with duplicate handling
```

If the outbox is written in the same transaction as the aggregate on a supporting resource, the system has a durable trail to resume sending after process restarts.

You can convert a domain event into an outbox record via synchronous handling inside the source transaction, or via a properly designed and verified pre-commit mechanism. The decisive condition is that writing the outbox genuinely participates in the same transaction as the primary data.

Do not write the outbox record for the first time inside `AFTER_COMMIT` and call it atomic with the order update. Between the order commit and writing the outbox, a failure gap remains.

A post-commit listener can act as a signal waking up the relay to reduce latency, while the relay still needs a way to pick up pending records if the wakeup signal is lost.

### 8.3. Distinguishing two kinds of retries

| Retry type | Question to handle |
| --- | --- |
| Client resends the order-confirmation command | How to return the right result without confirming twice? |
| Relay or consumer reprocesses an event | How to avoid repeating effects of the same event? |

An event ID helps identify a specific occurrence. It does not provide command idempotency by itself and does not automatically make consumers idempotent.

When retrying delivery of the same message, preserve a stable identifier instead of generating a new event ID on each send attempt. If a consumer records a processed marker, saving that marker and updating consumer state must share an appropriate atomic boundary.

Outbox and idempotency help build reliability; never infer a system-wide exactly-once guarantee from event annotations alone.

## 9. Payloads, data stores, and reactive contexts

### 9.1. Payloads should preserve the exact meaning at emission time

A post-commit listener can execute later than publication. If an event holds a reference to a mutable object, data seen by the listener may already have changed.

Consider:

- Using identifiers and immutable value types.
- Creating snapshots for data that must reflect the exact business instant.
- Avoiding holding entire entities merely for field-access convenience.
- Avoiding automatically placing sensitive data in payloads.
- Adding tenant, correlation ID, or version only when there is a clear source and usage contract.

If an event carries only an ID and the listener re-reads the entity, accept that it reads the state as of read time, which may already include changes from another post-event transaction.

An event constructed before commit also does not automatically receive an ID, version, or timestamp generated later by the store. Those metadata fields need an explicit generation and mapping strategy.

### 9.2. After `save` or `flush` is not yet after commit

In JPA, `save`, dirty checking, flush, and transaction commit are distinct milestones. A statement already sent to the database can still belong to a transaction that will roll back.

With other stores, the meaning of a write operation and transaction scope may differ. Spring Data Commons shares the repository abstraction, without imposing a uniform transaction model across all data stores.

Additionally, direct SQL updates, bulk updates, or direct client calls can bypass the aggregate events mechanism. In those cases, there are no events for `@TransactionalEventListener` to magically discover from database changes.

If the application needs events for those write paths, you need an explicit publication design or a separate change-tracking mechanism.

### 9.3. Reactive does not rely on thread-bound assumptions

The imperative model typically binds transactions to the current thread. Reactive transactions use pipeline context rather than relying solely on `ThreadLocal`.

In Spring versions supporting reactive transactional events, events need to carry or be published with the transaction context per the corresponding contract. Spring provides `TransactionalEventPublisher` for this need.

Do not take a synchronous JDBC example verbatim and assume it preserves context when switching to reactive repositories. Determine the Spring version, reactive transaction manager, how publication participates in the pipeline, and where errors are handled.

Similarly, tenant or security metadata must be captured from the proper context before constructing the payload; never assume a listener on another thread can read data from the original thread.

## 10. Verifying execution timing

The code snippets in this section are suggestions for hands-on practice. Run them against your project's actual transaction configuration and dependencies; documentation does not substitute for integration tests.

### 10.1. Separate listener tests from aggregate integration tests

There are two distinct questions:

1. When an event is published inside a transaction, does the listener run in the expected phase?
2. When calling a repository in a use case, does Spring Data publish the aggregate's events properly?

You can test the first question via direct publication to observe phases. Afterward, write a test through the application service and repository to verify the full aggregate events path.

Testing direct publication alone does not prove that your application's bulk updates or repository fragments publish events properly.

### 10.2. Use controllable transactions

Illustrative example with `TransactionTemplate` and a synchronous test-only probe:

```java
probe.reset();

transactionTemplate.executeWithoutResult(status -> {
    publisher.publishEvent(event);

    // Transaction is still open.
    assertEquals(0, probe.count());
});

// TransactionTemplate has finished committing and synchronous callbacks.
assertEquals(1, probe.count());
```

In this example, `probe` is a test bean with an `AFTER_COMMIT` listener incrementing a counter, and `publisher` is `ApplicationEventPublisher`. Assertions belong to the project's testing library.

Rollback case:

```java
probe.reset();

transactionTemplate.executeWithoutResult(status -> {
    publisher.publishEvent(event);
    status.setRollbackOnly();
});

assertEquals(0, probe.count());
```

Critical condition: the example requires controlling the physical transaction. If the test already has an outer transaction and the template merely joins it, returning from the template may not correspond to the real commit point.

Therefore, for this kind of test, avoid an unintended outer test transaction, or configure propagation so the observed boundary actually completes.

### 10.3. Beware of tests that roll back by default

An integration test annotated with `@Transactional` is typically configured to roll back after the test finishes. An `AFTER_COMMIT` listener will not run as in a successful commit flow merely because the repository was called inside the test.

Use a test with no outer transaction, control transactions explicitly, or use appropriate test transaction management utilities. If a test genuinely commits data, also ensure test data isolation and cleanup.

If the listener uses `@Async`, assertions immediately after commit may not observe the result yet. Wait conditionally with a bounded timeout based on observable state and fail clearly on timeout, rather than adding a fixed sleep and treating the outcome as guaranteed.

### 10.4. Behavior verification matrix

| Scenario | Result to verify |
| --- | --- |
| Publication inside transaction, then commit | `AFTER_COMMIT` listener executes after commit |
| Publication inside transaction, then rollback | `AFTER_COMMIT` listener does not execute |
| Publication outside transaction, default fallback | Listener is skipped |
| Publication outside transaction, fallback enabled | Listener executes via fallback path |
| Post-commit listener throws an exception | Source transaction remains committed; error observed per actual infrastructure |
| Listener calls `REQUIRES_NEW` writer and succeeds | Additional data commits in its own transaction |
| `REQUIRES_NEW` writer fails | Does not revert committed data from source transaction |
| Writing entity via path bypassing aggregate events | Do not assume the listener will be called automatically |
| Publishing the same event twice | Do not assume Spring deduplicates automatically |
| Process stops after commit | Reliability-critical work recovers from designed durable storage |

To verify committed data, read through an appropriate independent access boundary. Seeing the same object in the persistence context is insufficient to prove durable state.

## 11. Diagnosing common misconceptions

| Symptom | Cause to check | Action to take |
| --- | --- | --- |
| Listener never runs | No transaction at publication, default fallback disabled | Check service boundaries and transactional proxies |
| `@Transactional` present yet no callback | Self-invocation, manually instantiated bean, or wrong manager | Check actual call path and manager configuration |
| Test calls save but post-commit listener does not run | Test transaction rolled back or has not ended | Trigger an actual commit in the test |
| Requests remain slow | Post-commit listener still runs synchronously | Measure execution time; switch to async or durable worker if needed |
| Listener writes data yet expected persistence fails | Relied on resources of the completed transaction | Open an intentional new transaction via proper proxy |
| Listener fails yet order still exists | Failure happened after commit | Monitor errors and reprocess; do not expect old transaction rollback |
| Enabling fallback causes listener to run outside transaction | That is the purpose of fallback | Enable only if non-transactional execution is acceptable |
| Emails or messages get lost | Publication/callback exists only in memory | Persist processing intent durably and design retries |
| Consumer processes twice | Duplicate publication or delivery retries | Preserve event ID and design idempotency |
| Async cannot read tenant or lazy fields | Context not propagated or entity detached from session | Use deliberate payloads and explicit context |

When diagnosing, record the event ID, aggregate ID, and publication/commit/handler milestones. Never log full sensitive payloads or credentials solely to prove a listener ran.

## 12. Choosing the handling approach by requirement

| Requirement | Design direction |
| --- | --- |
| Enforce invariants when confirming an order | Check inside aggregate behavior and use case before commit |
| Write data atomically with the order | Join source transaction on a supporting resource |
| Observe a committed transaction | `AFTER_COMMIT` listener |
| Independent supplemental write after commit | `AFTER_COMMIT` calling a suitable new transaction |
| Reduce latency on the request thread | Choose async or workers per requirements; handle durability separately |
| Must guarantee outbound message delivery | Persist intent durably, such as an outbox, with retries and idempotency |
| Track rollbacks | `AFTER_ROLLBACK`; do not interpret as a successful business event |

Not every reaction belongs in a listener. A mandatory processing chain with strict result dependencies can be orchestrated directly inside a service or an appropriate workflow.

## 13. Practice exercise

1. Create an order confirmation use case with a suitable repository and a transaction wrapping the service.
2. Record `OrderConfirmed` from the aggregate; add an `AFTER_COMMIT` listener that only logs the event ID.
3. Observe the difference between a successful commit and a rollback after publication.
4. Publish outside a transaction to compare `fallbackExecution = false` and `true`.
5. Add a `REQUIRES_NEW` writer; cause an error inside the writer and verify that the committed order state remains intact.
6. Describe what happens if the process stops after commit but before the listener; propose where to store pending work.
7. Verify whether a custom repository write path still publishes aggregate events.

Answer three questions for every reaction: **which milestone does it run after, which data is affected by a failure, and who is responsible for retrying?**

## 14. Key takeaways

- `@TransactionalEventListener` binds handling to a transaction lifecycle; `AFTER_COMMIT` is the default phase.
- Publication must occur inside a suitable transaction if you want to uphold the post-commit contract.
- `fallbackExecution = true` allows execution outside a transaction; it does not create a new commit guarantee.
- Regular post-commit listeners still run synchronously and can add latency.
- Writing data post-commit requires an appropriate transaction boundary; `REQUIRES_NEW` via another bean is a common option.
- Post-commit exceptions cannot roll back an already succeeded source transaction.
- Async execution, listener ordering, and an aggregate's event list do not substitute for durable storage.
- When delivery is mandatory, design an outbox or equivalent mechanism along with retries, error tracking, and idempotency.
- Final behavior must always be verified against the repository method, store, transaction manager, and actual application context.