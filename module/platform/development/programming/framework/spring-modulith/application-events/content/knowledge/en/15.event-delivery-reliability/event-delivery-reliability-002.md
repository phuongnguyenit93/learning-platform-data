# At-least-once: Delivering Events At Least Once in Spring Modulith

## 1. The Problem: An Event Can Be Redelivered After Processing

In a **Spring Modulith** architecture, the `orders` module publishes an `OrderConfirmed` event when an order is confirmed. The `loyalty` module credits points, and `notifications` sends notifications. Modules communicate via **application events** to reduce direct calls and preserve business boundaries.

A problem arises when a listener processes an event, but the application fails to record completion in time. For example:

1. The order confirmation transaction commits.
2. The `loyalty` listener receives `OrderConfirmed` and successfully credits 100 points.
3. The process stops abruptly before the system marks the publication as completed.
4. When the application recovers and replays the publication, `loyalty` receives **the same event again**.

If the listener credits another 100 points, the customer receives 200 points even though the business only confirmed one order. However, if you eliminate replay out of fear of duplicate processing, an error occurring **before** the crediting step can cause the work to be lost.

**At-least-once delivery** prioritizes **not missing accepted work** by allowing redelivery when there is no proof of completion. The unavoidable consequence is that consumers must tolerate **duplicate delivery**.

Lesson objectives: understand the conditions for a Spring Modulith flow to achieve at-least-once; identify when events can be lost or duplicated; implement idempotent listeners; combine Event Publication Registry, retries, testing, and observability.

## 2. Comparing At-Most-Once, At-Least-Once, and Exactly-Once

| Model | Expected guarantee | When processing outcome is uncertain | Trade-off |
|---|---|---|---|
| **At-most-once** | Deliver at most once; events may be lost | Do not retry | No duplicates from retries, but risk of missed work |
| **At-least-once** | Attempt to deliver at least once until completion is confirmed | Retry or replay | May deliver duplicates; requires idempotency |
| **Exactly-once** | Effect is observed exactly once within a **defined guarantee scope** | Requires coordinated state/transaction mechanisms | Complex; not obtained automatically just by enabling retries |

The phrase “at least once” must come with **conditions**: the message must be durably recorded, have an incomplete-work recovery mechanism, not be purged by retention, and the consumer must eventually be able to accept it. If a permanent data error goes unaddressed, the system cannot promise the work will eventually succeed.

In particular, distinguish between:

- **Delivery:** the listener is triggered / receives the message.
- **Processing:** the listener executes its logic.
- **Business effect:** the actual business change occurs (crediting points, sending an email, recording a transaction).

At-least-once does **not** mean “at least once successful” under all conditions, and does not mean “the business effect occurs only once”. With idempotent consumers and an appropriate transactional data store, you can achieve **effectively-once business effects** for specific operations even when the event is delivered multiple times.

## 3. Spring Application Events Are Not a Durable Queue by Default

`ApplicationEventPublisher.publishEvent(event)` publishes an event to Spring’s dispatcher **within the current process**. Without an Event Publication Registry or suitable durable storage, that call does not persist the event across restarts and does not establish a reliable retry pipeline.

Different listener styles yield different behaviors:

| Listener | Timing | Reliability characteristics |
|---|---|---|
| `@EventListener` | Synchronous by default during event dispatch | Exceptions can propagate to the publisher; if the publisher rolls back, the listener may have already caused non-rollbackable side effects |
| `@TransactionalEventListener(phase = AFTER_COMMIT)` | After publisher transaction commits | Does not run on transaction rollback; does not provide persistence or a new DB transaction on its own |
| `@ApplicationModuleListener` | After commit, asynchronous, with a new transaction | Separates listener business processing from source transaction; integrates with registry when configured |

**`@ApplicationModuleListener` does not guarantee durable at-least-once on its own.** The annotation specifies **when and where** the listener runs. To recover work after an application crash, you must have publication persistence and a configured, operational resubmission flow.

Similarly, `@TransactionalEventListener` does not run by default if the event is published **outside an active transaction**. If the publisher forgets the transaction, you may see a “published” log with no after-commit callback executed.

## 4. Event vs. Publication: One Event, Multiple Targets

Suppose there is an event:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

Two modules listen to it. The Spring Modulith Event Publication Registry, when configured with a persistent store, tracks **publications directed at each transactional listener**, not just a single shared “event sent” flag.

```mermaid
flowchart TD
    E["OrderConfirmed<br/>eventId = e-123"] --> R["Event Publication Registry"]
    R --> P1["Publication 1<br/>notifications"]
    R --> P2["Publication 2<br/>loyalty"]
    P1 --> C["Completed"]
    P2 --> F["Failed / incomplete"]
    F --> RR["Redeliver to loyalty"]
    RR --> P2
```

IDs in the diagram are illustrative. Meaning:

- **`eventId`** belongs to the business contract; it stays the same across redeliveries of the *same event*.
- **Publication identifier** belongs to the registry; it identifies delivering one event to one target listener.
- **Listener target** separates the work of `notifications` from `loyalty`.
- When `notifications` completes but `loyalty` fails, recovery can target only `loyalty`’s incomplete publication rather than replaying the entire order confirmation command.

Tracking per listener preserves module independence. However, it also means a consumer cannot rely on **another listener** having succeeded to assume it does not need to process.

## 5. Standard Flow: Business Commit, Publication Write, and Listener Processing

Example using a local transactional DB and in-app listeners:

```mermaid
sequenceDiagram
    autonumber
    actor Client
    participant O as orders
    participant DB as Database
    participant R as Publication Registry
    participant L as loyalty listener

    Client->>O: confirm(orderId)
    Note over O,DB: Transaction T1
    O->>DB: Save CONFIRMED order
    O->>R: Record publication for listener
    O->>DB: Commit T1
    alt T1 commits
        DB-->>L: Trigger AFTER_COMMIT
        Note over L: Independent Transaction T2
        L->>L: Credit points + deduplicate
        L-->>R: Complete publication
    else T1 rolls back
        DB-->>O: Roll back data and publication
        Note over L: No AFTER_COMMIT processing
    end
```

The diagram shows **causal relationships**, not asserting that all operations run synchronously or in absolute wall-clock lockstep. With `@ApplicationModuleListener`, the listener typically runs on a different thread after T1 commits.

The key is **writing business data and writing the publication within the same transaction T1**. That way, if T1 rolls back, neither the order nor a pending publication remains. If T1 commits and the application dies before the listener runs, the durable publication can still be found for recovery.

Ensure the persistence starter, transaction manager, publication schema, and compatible serializer are configured. Do not assume these steps are guaranteed if the registry is in-memory only or not participating in the same transaction.

## 6. Publisher Example: Publishing a Stable Business Event

The `orders` module owns state transitions and event IDs:

```java
package com.example.shop.orders;

import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderConfirmationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderConfirmationService(OrderRepository orders,
                                    ApplicationEventPublisher events,
                                    Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();

        if (order.isConfirmed()) {
            return; // Do not create a new event for a repeated confirmation command.
        }

        order.confirm();
        orders.save(order);

        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(), orderId, clock.instant()));
    }
}
```

`OrderRepository` and `Order` are illustrative domain types; a `Clock` bean, transaction manager, and appropriate concurrency locking are required. When two requests confirm the same order concurrently, checking `isConfirmed()` alone is not enough to prevent two events; you need **optimistic locking**, a unique business constraint, or another concurrency control mechanism.

**Two different types of duplicates:**

1. **Duplicate business event:** two independent transactions both emit `OrderConfirmed` with two different `eventId`s due to a race condition. Business decision must be protected at the publisher.
2. **Duplicate delivery:** the same `OrderConfirmed(eventId=E1)` is resent to the listener because the outcome was uncertain. Idempotency is needed at the consumer.

Do not use duplicate-delivery guards to mask publisher bugs that create two technically valid but business-incorrect events.

## 7. Failure Windows That Cause Event Loss or Duplicates

Consider the points where the system can fail:

| Failure timing | With durable registry, atomic T1, and recovery | Remaining risk |
|---|---|---|
| Before T1 commits | Order data and publication roll back together | No accepted event to recover |
| After T1 commits, before listener starts | Publication persists, recoverable | Work delayed until recovery runs |
| Listener starts, hasn’t written changes yet | Publication is incomplete, retriable | May be invoked multiple times |
| Listener updates DB but transaction T2 rolls back | Local changes roll back; publication stays incomplete | Retries must tolerate repeated errors |
| Side effect occurred, before marking publication completed | Recovery may redeliver | **Risk of duplicate effect** if consumer is not idempotent |
| Publication marked completed and then restart | No need to retry completed publication | Must trust the listener’s guarantee scope and completion mode |

Two most critical windows:

- **Failure after source commit but before callback:** explains why durable publication storage and recovery are needed.
- **Failure after side effect but before ACK/completion:** explains why **retries must be paired with idempotency**.

Timing or code line placement alone cannot eliminate both windows in all cases. What we do is manage state durably and design duplicate-safe processing.

## 8. Setting Up the Event Publication Registry with the Right Scope

Spring Modulith provides persistence integrations for the Event Publication Registry, such as JDBC or JPA. For JDBC, an illustrative dependency in the Spring Modulith ecosystem:

```groovy
dependencies {
    implementation "org.springframework.modulith:spring-modulith-starter-jdbc"
    // Add a database driver and configure DataSource /
    // transaction manager per your Spring Boot project.
}
```

The example dependency **does not replace** database connection setup, schema initialization/migration, or version requirements. When using JPA, choose the appropriate JPA starter; the persistence choice must match your infrastructure and Spring Modulith version.

To ensure data can be recovered across restarts, verify:

1. The registry stores records in **durable storage**, not in-memory only.
2. Publications for transactional listeners are registered inside the source transaction.
3. The backend has the proper schema and reliable deployment/migration.
4. Payloads can be **serialized and deserialized** after application version upgrades.
5. There is an **incomplete publication recovery process**, not just storing and forgetting.
6. Instances are coordinated to avoid uncontrolled concurrent retries.

Not every plain `@EventListener` is tracked by the registry. The registry focuses on publications for eligible transactional listeners; verify your listener types and actual configuration.

## 9. The Registry Tracks State but Does Not Retry Infinitely by Itself

In newer Spring Modulith versions, publications can have explicit statuses such as `PUBLISHED`, `PROCESSING`, `COMPLETED`, `FAILED`, and `RESUBMITTED`; additional statuses depend on the version. In older versions, observation may focus on **incomplete** records and completion timestamps.

A common rule to remember: **an incomplete publication does not guarantee no side effect has occurred**. A listener can finish its work, yet the application dies before the registry records completion.

Spring Modulith provides APIs to query and replay incomplete publications; the exact APIs and error policies vary by version. There is an option to recover outstanding publications on startup:

```properties
# Enable only after evaluating retry, idempotency, and multi-instance behavior.
spring.modulith.events.republish-outstanding-events-on-restart=true
```

This is an **option**, not a promise that all work will self-heal under every circumstance. With multiple running instances, one instance may actively be processing a publication that another instance sees as outstanding. You need locking, selective retries, and appropriate rate limits.

Distinguish between **automatic in-listener retry**, **publication resubmission from the registry**, and **operational recovery jobs**. They can coexist, but enabling all mechanisms without bounds can trigger a retry storm during prolonged downstream outages.

## 10. Idempotent Consumer: The Key to At-Least-Once

**Idempotency** means processing the same request again produces **a business effect equivalent to once**. For example, `loyalty` credits points only once for a given `OrderConfirmed`, even if the publication is delivered two or three times.

A simple tracking model is an inbox/processed events table:

```sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(120) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMP WITH TIME ZONE NOT NULL
        DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

This DDL illustrates a database supporting `UUID` and `TIMESTAMP WITH TIME ZONE` types; adjust syntax for other database engines.

The `(consumer_name, event_id)` key distinguishes **the same event processed independently by two consumers**. If you only use `event_id` globally, `notifications` succeeding could mistakenly block `loyalty`.

With PostgreSQL, claiming idempotency can be done atomically:

```sql
INSERT INTO processed_event (consumer_name, event_id)
VALUES (:consumerName, :eventId)
ON CONFLICT (consumer_name, event_id) DO NOTHING;
```

After executing the SQL, check **the number of inserted rows**: `1` means first time; `0` means the event was already claimed by this consumer. Keep the insert and business update **in the same local transaction**; if business logic fails, the transaction rolls back the processed marker as well, allowing retries to proceed.

## 11. Example: Safe Spring Modulith Point-Crediting Listener

The listener in module `loyalty` receives `orders`’ public event:

```java
package com.example.shop.loyalty;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderLoyaltyListener {

    private final LoyaltyCreditService credits;

    OrderLoyaltyListener(LoyaltyCreditService credits) {
        this.credits = credits;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        credits.creditOnce(event);
    }
}
```

The service handles idempotency and point crediting within **the same transaction T2**:

```java
package com.example.shop.loyalty;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class LoyaltyCreditService {

    private final ProcessedEventStore processed;
    private final LoyaltyPointRepository points;

    LoyaltyCreditService(ProcessedEventStore processed,
                        LoyaltyPointRepository points) {
        this.processed = processed;
        this.points = points;
    }

    @Transactional // REQUIRED: participates in @ApplicationModuleListener's T2
    public void creditOnce(OrderConfirmed event) {

        boolean first = processed.tryInsert(
                "loyalty:OrderConfirmed", event.eventId());

        if (!first) {
            return; // Same consumer already processed this eventId.
        }

        points.creditForConfirmedOrder(event.orderId());
    }
}
```

`ProcessedEventStore.tryInsert(...)` is an illustrative API implementable with `INSERT ... ON CONFLICT DO NOTHING` above. `LoyaltyPointRepository` is a hypothetical business repository. A real implementation must enforce a **unique constraint**, uniform transactions, and concurrency handling across parallel listeners.

This works when both the point update and the processed marker are inside **a single DB transaction T2**:

- If `creditForConfirmedOrder(...)` succeeds and T2 commits: the processed marker and points coexist.
- If `creditForConfirmedOrder(...)` throws an unchecked exception: T2 rolls back **both**, permitting retries.
- If the event is redelivered after T2 commits: `tryInsert(...)` inserts no new row, so the listener skips and does not credit points a second time.

Point values still must follow correct business rules (e.g., snapshotted in the event instead of querying current state). Idempotency only prevents repetition; it **does not fix wrong crediting logic**.

## 12. External Side Effects Beyond the DB Are Harder: Email and HTTP

Suppose `notifications` sends emails via an external service. Two naive ordering approaches for marking processed are error-prone:

| Order | If application crashes between the two steps | Consequence |
|---|---|---|
| **Mark processed first → send email** | Crashes after committing marker but before sending | Email may be **permanently lost** because retries assume it is done |
| **Send email first → mark processed** | Crashes after sending but before saving marker | Email may be **sent twice** |

The listener’s DB transaction **cannot roll back an already sent email**. To mitigate risks:

- Use a provider API that supports an **idempotency key** (e.g., `eventId` plus notification type), if available and if the provider retains keys for an adequate window.
- Store a **notification job/outbox** in the local transaction, then have a worker send emails with explicit state and retries; still guard against duplicates at the provider or via reconciliation.
- Define an acceptable business policy: a duplicate confirmation email is less severe than a duplicate charge, though still annoying.
- Track states like “send requested”, “accepted by service”, and “completed”, rather than collapsing them into one generic flag.

**At-least-once at the event delivery level does not automatically provide exactly-once for external APIs.** End-to-end reliability must be evaluated at the **final effect**.

## 13. Retries: Transient Errors, Permanent Errors, and Safety Limits

Not every exception should be retried the same way.

| Error category | Example | Recommended behavior |
|---|---|---|
| Transient | Timeouts, recoverable deadlocks, downstream overload | Retry with backoff and limits on attempts/concurrency |
| Infrastructure outage | DB or broker down | Keep publication durable, retry when infrastructure recovers |
| Incompatible payload/schema | Cannot deserialize old event | Fix serializer, migrate, or route to manual handling |
| Permanent business violation | Invalid reference ID, unacceptable state | Do not retry indefinitely; alert, reconcile, or abandon safely |
| Duplicate already-processed event | `eventId` already in consumer inbox | Return success, do not repeat side effects |

A recovery policy should specify:

1. **Who triggers retries?** Scheduler, startup recovery, or operator.
2. **What is retried?** The failed publication for a specific listener, not re-issuing the business command that would create duplicates.
3. **When?** Exponential backoff, jitter, age thresholds, or maintenance windows.
4. **How many times?** Cap attempts; route persistent failures to investigation rather than infinite loops.
5. **Can it run concurrently?** In-flight limits, coordination across instances, and consumer unique constraints.
6. **When is it considered successful?** Only after listener logic completes per contract; never mark completed merely on scheduling.

A resubmitted publication may execute **after** newer events. Therefore, at-least-once does not guarantee **ordering** between events. If a consumer requires ordering, add sequence/version numbers, aggregate locking, or state-based handling.

## 14. At-Least-Once in External Events

When Spring Modulith externalizes events to Kafka, AMQP, JMS, or message channels, two more boundaries appear:

1. **Application → broker:** producer sends, broker accepts the message.
2. **Broker → external consumer:** consumer receives, processes, then ACKs/commits offset.

Each boundary can experience retries and duplicates. A broker ACK **does not prove** the external consumer completed the business work.

```mermaid
flowchart LR
    T["DB transaction: orders"] --> R["Publication Registry / outbox"]
    R --> P["Producer"]
    P --> B[("Broker")]
    B --> C["External consumer"]
    C --> D[("Consumer DB")]
    P -.->|"Resend when ACK unclear"| B
    B -.->|"Redelivery"| C
```

To work toward end-to-end at-least-once:

- Publications from the source transaction are durably persisted via the registry or a suitable **transactional outbox**.
- The producer retries when broker acceptance is unclear, per verified policies and settings.
- The broker persists and handles redelivery/ACK according to its guarantees.
- The external consumer writes outcomes and the processed `eventId` marker **within its own transaction**, or uses corresponding idempotency mechanisms for non-DB side effects.

Some brokers offer transactional/idempotent producer features, but those apply only within the **defined broker/transaction boundary**. Do not extrapolate them to exactly-once across multiple independent databases and HTTP services.

## 15. Observability: How to Know Events Are Still Undelivered

At-least-once requires both **persistence** and **operational monitoring**. If incomplete publications sit in the DB with no one monitoring or resubmitting them, recovery exists only in theory.

A dashboard can track:

| Suggested metric | Purpose | Anomaly signal |
|---|---|---|
| `publication_incomplete_count` by target | Unfinished work items | Rising steadily when downstream fails |
| `publication_failed_count` | Failed publications (when version tracks status) | Prolonged errors needing action |
| `oldest_incomplete_age_seconds` | Age of oldest publication | Exceeds completion SLO |
| `publication_resubmit_attempts` | Retry count | Retry storm or poison message |
| `listener_completion_latency_seconds` | Latency from publish to completion | Spikes after a system change |
| `consumer_duplicate_suppressed_count` | Number of duplicates blocked | Surge after an incident or misconfigured retry |

These are **illustrative metric names**, not a claim that Spring Modulith exports them automatically. You can build them from registry/persistence APIs and Micrometer; avoid putting `eventId` or `orderId` into metric labels due to extreme cardinality.

Logs should include `eventId`, `orderId`, listener target, publication identifier, attempt/correlation ID (if available), status, and exception. Avoid logging full payloads containing sensitive data.

With Spring Modulith versions supporting lifecycle statuses, you can separate in-progress publications from failed ones; older versions may only expose incomplete/completed records. **Do not infer “failing” solely from an incomplete snapshot**: another instance may legitimately still be running the listener.

## 16. Practical Testing for At-Least-Once

A test that only checks `publishEvent(...)` was called is **insufficient** to prove a flow can recover after a restart. You must actively test failure windows:

### A. Successful Commit, Successful Listener

- Create `OrderConfirmed` inside a transaction and let T1 commit.
- Wait for the async listener to process, then verify business effects and publication completion.
- With a completion mode that deletes records, verify via state/observable behavior rather than expecting a completed row to remain.

### B. Source Transaction Rolls Back

- Publish the event then trigger an error so T1 rolls back.
- Verify the order did not commit, no side effects came from `AFTER_COMMIT` listeners, and no durable publication remains for T1.

### C. Listener Fails Then Recovers

- Force `loyalty` to throw an exception on the first attempt.
- Confirm the source transaction still committed and the publication is incomplete/failed.
- Fix the downstream error and trigger resubmission using the version’s API/policy.
- Verify points are finally credited and the publication completes.

### D. Redelivery of the **Same eventId**

- Invoke listener logic a second time with the **same `eventId`**.
- Verify points **do not increase**; the `processed_event` table holds a single record for the consumer/eventId pair.
- Run two executions concurrently to verify the unique constraint, not just an `exists()` check.

### E. Crash After Side Effect, Before Completion

- Simulate T2 committing without marking the publication completed.
- Restart or resubmit in an integration test backed by a durable registry.
- Verify the consumer skips the duplicate based on the processed marker.

After-commit tests usually need a **real transaction commit**. Putting `@Transactional` on a test method with default rollback can prevent `AFTER_COMMIT` listeners from running. Use non-transactional tests or explicitly commit via `TestTransaction`/`TransactionTemplate`. For async execution, await observable conditions with a timeout instead of arbitrary `Thread.sleep`.

## 17. Common Mistakes

| Mistake | Why it is dangerous | How to fix |
|---|---|---|
| “Using `@ApplicationModuleListener` gives at-least-once” | The annotation does not create a durable registry or recovery | Configure persistence, resubmission, and test restarts |
| “Calling `publishEvent` means the DB committed” | Events can be published before commit | Use an `AFTER_COMMIT` transactional listener |
| “No exception means the side effect happened once” | Crash between side effect and completion | Design idempotent consumers |
| “Only `orderId` is needed to prevent duplicates” | One order can produce multiple valid events | Separate business keys from `eventId` |
| “Checking `exists()` then inserting is enough” | Two threads can both see it missing | Unique constraint and local transaction |
| “Saving the marker before calling external API is safe” | Crashes can lose the task | Outbox/job and target API idempotency |
| “Retrying forever will eventually succeed” | Permanent errors never vanish on their own | Classify errors, cap retries, alert/reconcile |
| “Registry completion = external side effect exactly-once” | Completion only reflects listener contract execution | Verify the end-to-end chain |
| “At-least-once preserves strict order” | Retries and async execution can reorder | Aggregate versioning, ordering strategy |

## 18. Design and Operations Checklist

- Clearly defined **guarantee scope**: delivery to in-JVM listener, broker, or processing through external consumer?
- Event represents a **business fact** and is published inside the transaction containing the business decision.
- Durable registry, transactions, and schema are verified; not relying solely on annotations.
- Ability to query incomplete publications, resubmit, and recover after restart.
- Retries of the **same event** preserve `eventId` rather than generating new events by re-running the command.
- Consumer has a unique key on `consumer + eventId` and DB updates share the same transaction.
- For email/HTTP/payment, idempotency keys, outbox, or reconciliation mechanisms exist.
- Retries have backoff, caps, error classification, and multi-instance safety.
- Dashboards monitor backlog age, errors, attempts, and duplicates without leaking sensitive data.
- Tests cover commits, rollbacks, listener failures, restarts, concurrent duplicates, and the post-side-effect/pre-completion window.

**Summary:** At-least-once in Spring Modulith is a **conditional reliability goal**: publications are durably persisted, incomplete work is recovered, and events may be redelivered. To achieve correct business outcomes, you must accept that listeners can receive **the same event multiple times** and design appropriate idempotency. Event Publication Registry, after-commit transactions, retries, monitoring, and failure-window tests form a complete solution; no single mechanism alone guarantees end-to-end exactly-once.

### References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, publication registry, and recovery mechanisms.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener` and `AFTER_COMMIT`.
- [Spring Framework — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html): independent transactions, `REQUIRES_NEW`, and rollbacks.
