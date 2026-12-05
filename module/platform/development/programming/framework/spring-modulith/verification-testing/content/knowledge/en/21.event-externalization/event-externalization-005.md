# Publication registry and externalization state

When a Spring Modulith application sends events to Kafka, RabbitMQ, or an out-of-process transport, a critical operational question arises: **if the database already recorded the order, yet the broker temporarily could not receive the event, how do you know work still remains to be sent and reprocessed in a controlled way?**

Spring Modulith's **Event Publication Registry** helps track **publications** tied to registered events and processing targets. With an appropriate persistence mechanism, the registry distinguishes completed publications from pending ones and forms the basis for failure recovery. For **event externalization**, this is especially important because business state in the database and message-sending state to the broker do not automatically live in the same distributed transaction.

This lesson belongs to the **Externalization** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` module. The module trains architectural boundary verification via `ApplicationModules` and dependency rules, `@ApplicationModuleTest` practice, event, database, and integration testing, combined with CI quality gates to prevent invalid dependencies and regressions. In this lesson, we explore **how the registry stores and completes publications, which states to monitor, what happens on errors/crashes, how to retry safely, and how to test actual behavior**.

> **Terminology scope:** "registered," "pending," "in progress," "completed," and "retryable" in the diagrams below are **conceptual states of the publication lifecycle**. Actual enum names, fields, persisted states, or manipulation APIs vary by Spring Modulith version and repository type. Do not treat these diagrams as fixed library table or enum specifications.

## 1. Distinguishing events, publications, and messages

Suppose the `orders` module publishes:

```java
events.publishEvent(new OrderConfirmed(...));
```

From that call, distinguish at least four entities:

1. **Domain/application event:** the `OrderConfirmed` object expressing a business fact.
2. **Event publication:** a task to publish an event to a **specific listener or publication target** recognized by the infrastructure; the registry manages this task's lifecycle.
3. **Broker message:** the serialized representation sent to an external destination.
4. **Consumer processing:** the receiving side reading and applying the message.

```mermaid
flowchart LR
    D["orders: OrderConfirmed"] --> R["Publication registry<br/>records publication"]
    R --> X["Externalization adapter"]
    X --> B["Kafka / AMQP / JMS"]
    B --> C["Out-of-JVM consumer"]
    R -.->|"manages publication"| X
```

**Do not equate success milestones:**

| Milestone | What can it prove? | What does it NOT prove? |
| --- | --- | --- |
| `publishEvent(...)` called | Event entered the publishing mechanism inside Spring context | Event was persisted or broker received it |
| Publication durably persisted | A publication record managed by the registry exists | Broker received the message |
| Publication marked complete | Publication target was deemed successful by framework/adapter per configured condition | Out-of-application consumer finished business processing |
| Broker acknowledged message | Transport accepted the message per producer/adapter semantics | Consumer committed side effects |
| Consumer processed and committed | Consumer finished work within its own transaction | Message will never be delivered again |

Thus, **publication complete** is typically a milestone for **publishing to the target**, not confirmation that every downstream effect across the entire system is done. For externalization, verify when the adapter considers a send successful: callback, broker acknowledgement, or another specific condition.

## 2. One event can have multiple publications

One `OrderConfirmed` can be:

- Consumed by a `notifications` listener inside the same application to send email;
- Consumed by a `reporting` listener to update an internal read model;
- Sent by an externalization adapter to Kafka topic `orders.confirmed.v1`.

```mermaid
flowchart TD
    E["OrderConfirmed<br/>eventId = E-1"]
    E --> P1["Publication: notifications"]
    E --> P2["Publication: reporting"]
    E --> P3["Publication: Kafka externalization"]
    P1 --> S1["Completed"]
    P2 --> S2["Completed"]
    P3 --> S3["Incomplete: broker outage"]
```

Conceptually, **one source event can correspond to multiple publication tasks**, and outcomes across targets need not match. If `notifications` succeeds while Kafka fails, you must not mark "the entire event done" just because one listener finished.

How many publications the registry actually records depends on the listener/externalization target types supported by Spring Modulith per configuration and version. **Do not assume every `@EventListener` or every `publishEvent` call gets its own persisted record**, especially if using plain Spring events without enabling the appropriate registry component.

Good business tracking keys combine **event identity**, **target identity**, and **publication identity**. The domain event's `eventId` is not necessarily the internal record ID used by the registry to manage a publication.

## 3. Conceptual publication lifecycle diagram

```mermaid
flowchart TD
    A["Domain event published<br/>inside appropriate transaction"]
    B["Publication registered<br/>and saved if persistence enabled"]
    C["Dispatch time reached<br/>per configured mechanism"]
    D{"Delivery to target succeeded?"}
    E["Mark publication completed"]
    F["Publication remains incomplete<br/>or error recorded"]
    G["Recovery / resubmit<br/>per policy"]
    A --> B --> C --> D
    D -->|Yes| E
    D -->|No| F
    F --> G --> C
```

To read the diagram accurately, separate two layers:

**Business layer:** `OrderConfirmed` represents the fact that the order was confirmed.

**Publication layer:** "Kafka publication record is incomplete" is the *delivery-of-publication* state for that fact; it does not mean the order reverted to unconfirmed.

### States to observe

| Conceptual state | Interpretation | Appropriate governance action |
| --- | --- | --- |
| **Registered** | Publication has been identified/registered | Ensure data can be durably persisted if required |
| **Pending / incomplete** | No completion confirmation yet | Check publication age, cause, and send eligibility |
| **In progress** | Adapter/worker is currently processing | Monitor timeouts, concurrency, processing locks |
| **Completed** | Target was deemed processed successfully | Do not resubmit unconditionally |
| **Failed / retryable** | Previous attempt failed, needs follow-up policy | Classify error, backoff, dead-letter, or intervene |

These labels **do not guarantee a 1-to-1 match with actual enum/column names**. An implementation may express completion solely via a `completion date`, while failed publications remain stored as incomplete. When writing queries/metrics or dashboards, cross-check the exact schema/API of the persistence module in use.

## 4. Example context: orders and external analytics

The illustrative application has two application modules:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderConfirmed.java
│   └── internal
│       ├── ConfirmOrderService.java
│       └── OrderRepository.java
└── inventory
    ├── StockLookup.java
    └── internal
        └── StockRepository.java
```

The `orders` module is responsible for persisting order state and does not directly know about Kafka clients or analytics services. Upon confirmation, it publishes `OrderConfirmed`. A configured externalization adapter sends the integration event to the broker.

```mermaid
flowchart LR
    O["orders<br/>DB transaction"] --> E["OrderConfirmed"]
    E --> R["Publication Registry"]
    R --> X["Externalization adapter"]
    X --> B["Broker<br/>orders.confirmed.v1"]
    B --> A["Analytics consumer"]
```

In this architecture, **orders** still owns the event semantics and order state; **registry** manages registered publications; **adapter** understands the transport; **consumer** handles its own business logic. That is the separation of responsibilities to protect with tests.

## 5. Creating events with enough info for safe retries

An integration event needs a stable identifier, not newly minted on every broker send:

```java
// com/example/shop/orders/OrderConfirmed.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;
import org.springframework.modulith.events.Externalized;

@Externalized("orders.confirmed.v1")
public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        String customerReference,
        Instant occurredAt
) {}
```

`@Externalized` expresses the intent to select this event for external delivery when the right adapter and selection policy are enabled. The destination name in the example **does not automatically create a broker topic**, nor does it automatically guarantee `orderId` becomes the Kafka message key.

**Roles of the two IDs:**

- `orderId` identifies the aggregate. One order can emit multiple valid events across its lifecycle.
- `eventId` identifies a specific business event. If resending **the same event** due to a broker outage or crash, `eventId` must remain unchanged.

If a user submits the "confirm order" command twice due to an HTTP retry, the domain layer needs an idempotency rule so it does not produce two distinct `OrderConfirmed` events for the same state transition. The registry **does not solve business command idempotency by itself**.

## 6. Publishing events inside a business transaction

Service example:

```java
// com/example/shop/orders/internal/ConfirmOrderService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderConfirmed;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class ConfirmOrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    ConfirmOrderService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    UUID confirm(UUID orderId, String customerReference) {
        // Must validate state transition, idempotency, and real DB write.
        orders.markConfirmed(orderId);

        UUID eventId = UUID.randomUUID();
        events.publishEvent(new OrderConfirmed(
                eventId, orderId, customerReference, Instant.now(clock)
        ));

        return eventId;
    }
}
```

This code only illustrates **the transaction boundary and event publication point**. `OrderRepository` and the `Clock` bean need real project implementations/configurations; `markConfirmed(...)` must handle current state and only publish events matching true business facts. An example with `@Transactional` is **not enough** to prove the publication record is persisted in the same transaction or that the broker only receives the event after commit.

In a real system, inspect the Spring transaction manager, listener types, externalization adapter, and registry repository configuration. Answer accurately: **which transaction writes the publication, does it roll back with the order, and what triggers post-commit dispatch?**

## 7. Conditions for the registry to provide durable value

Do not infer that "Spring Modulith on the classpath" equals having a durable outbox. A system seeking recovery capability must examine:

1. **Event publication registry** integrated with the publishing/listener mechanism the project uses.
2. **Persistence implementation** matching the database or store and Spring Modulith version.
3. **Schema/migration** for publication storage and access permissions.
4. **Transaction semantics** so business data and publication intent do not leave undesired loss windows.
5. **Recovery/resubmission** enabled and operated under an explicit policy.
6. **Metrics/logging** to observe failed or backlogged publications.

Persistence modules supported by Spring Modulith may rely on JDBC, JPA, or other stores depending on the version. Artifact selection, auto-configuration, and DDL must match the **actual Spring Boot/Spring Modulith version**. Do not copy a "enable registry" config from another release and assume every publication is protected.

### In-memory registry vs. persistent registry

An in-memory registry can help track state within a process lifetime, yet **cannot recover across process crashes**. A persistent mechanism is required for post-restart recovery, and even when persistent, it still requires an actually functioning **resubmission workflow**.

### Same transaction or two transactions?

If the order and the publication record sit inside the **same database transaction**, scenarios like "DB committed without sending intent" can be tightly controlled. If each side uses a different store or transaction manager, never assume atomic commits between them.

**Do not equate** Event Publication Registry with any arbitrary transactional outbox/CDC solution: they share overlapping goals around tracking and recovery, yet details of persistence timing, adapters, completion, and replay must be explicitly verified.

## 8. Timeline of a successful publication

A desired flow can be described as follows:

```text
T0  Begin DB transaction
T1  Update Order -> CONFIRMED
T2  Publish OrderConfirmed into Spring event infrastructure
T3  Registry records publication for externalization target
T4  Commit DB transaction successfully
T5  Externalization adapter dispatches event
T6  Broker acknowledges send per adapter semantics
T7  Registry considers publication complete and records completion
T8  Consumer receives, checks eventId, and applies side effect
```

This is an **illustrative design timeline**, not a rigid execution schedule for every adapter. Steps T3, T5, and T7 depend on Spring Modulith implementation/configuration; the consumer can start processing right after broker ack, even before the producer finishes updating the registry.

**Major benefit:** if a publication remains incomplete after an error, operations has a place to observe **unconfirmed sending work**, instead of looking at a log line saying `publishEvent(...)` ran and guessing whether the broker received it.

## 9. Timeline when a transaction rolls back

Suppose `orders.markConfirmed(...)` updates the DB, the service publishes the event, and then the transaction rolls back due to an exception:

```text
T0  Begin transaction
T1  Update order
T2  Publish event
T3  Exception / rollback
T4  No committed Order CONFIRMED exists
```

With a proper design for an "order confirmed" event, **there must be no success message on the broker** describing a rolled-back state.

Points to check via integration tests:

- Does publication intent roll back correspondingly if sharing the transaction and store?
- Does the externalizer send only after commit per the configured mechanism?
- Is there a plain `@EventListener` or code calling the broker directly **before commit**?
- Is any transaction manager failing to cover the actual write operation?

**Seeing `@Transactional` in source code is not enough.** For example, a publication sent immediately via a direct producer before commit can still create a broker message even when the DB rolls back.

## 10. Failure-point analysis table

| Failure point | DB business state | Broker | Publication state to inspect | Risk |
| --- | --- | --- | --- | --- |
| Before DB commit | Uncommitted/rolled back | Should have no success event | Intent must obey transaction | "False fact" on broker |
| After commit, before dispatch | Committed | Not yet received | Incomplete if intent durably persisted | Event loss if no recovery |
| When calling broker, broker rejects | Committed | Not successfully received | Incomplete/error per adapter | Backlogged publications |
| Broker received, producer loses connection before ack | Committed | **Uncertain** if received | May remain incomplete | Resend causes duplicates |
| Broker acks, app crashes before marking complete | Committed | Received | May remain incomplete | Resubmit creates duplicate messages |
| Publication complete, consumer not running | Committed | Received | Complete at producer | Consumer backlog, not producer registry bug |
| Consumer applies side effect then crashes before ack | Committed | Received | May be complete | Consumer redelivery, requires idempotency |

When an incident happens, identify **which row you are in** instead of lumping every bug under "event lost." A system where the broker received the message while the producer is uncertain **differs** from one where the broker definitely rejected it and the publication has not been sent.

## 11. What does Completed mean for externalization?

One of the most dangerous misconceptions is:

> "The registry says completed, so the analytics system has updated its data."

This **does not follow**. For externalization, completion usually relates to **publication handling on the publisher/adapter side**, not end-to-end business processing in an out-of-JVM consumer.

```mermaid
flowchart LR
    P["Publisher"] -->|"send"| B["Broker"]
    B -->|"deliver"| C["Analytics consumer"]
    B -.->|"transport ack"| P
    C -.->|"business ack? not automatic"| P
```

A consumer may take minutes or hours to drain a backlog after the broker accepts the message. The producer's registry can still mark the publication complete while consumer lag is high.

**If business logic needs confirmation that the consumer actually processed the event**, design a separate **cross-system acknowledgement or completion event** with timeouts, correlation IDs, and workflow state. Never rely on Event Publication Registry completion as a business acknowledgement.

Similarly, when an adapter uses asynchronous sends, verify **exactly when the adapter marks completion**; do not equate "calling send did not throw an exception" with "broker acked."

## 12. Distinguishing incomplete, retryable, and permanently failed

In practice, **incomplete** only indicates a publication has not yet been acknowledged as complete. Causes vary widely:

- Temporary broker outage or timeout — can be retried.
- Invalid credentials config — immediate repeated retries do not help.
- Missing destination or insufficient ACL — infrastructure fix needed.
- Serializer fails on invalid data — code/payload fix may be needed.
- Schema registry rejects schema — contract/version coordination needed.
- Process crashed before completion — recovery needed via publication record.

Thus, monitoring should distinguish **transient errors** from **errors needing intervention**. Do not infinitely resubmit at high frequency a payload that permanently fails serialization.

| Category | Example | Handling approach |
| --- | --- | --- |
| Transient | Broker unavailable, network timeout | Retry with backoff/jitter, rate limit |
| Configuration | Wrong destination, missing permissions | Alert and fix configuration/ACL |
| Contract | Payload fails serialization or schema mismatch | Fix mapper/schema, manage poison publication |
| Duplicate/unknown ack | Producer uncertain whether broker received | Retry tolerating duplicates, idempotent consumer |
| Operational backlog | Consumer has not read though broker received | Monitor consumer lag, do not blindly resubmit on producer |

In systems with dedicated error states, actual names and state transition methods must be read from the framework version in use. For implementations storing only incomplete state, **error classification may live in application logs/metrics** rather than a separate status column.

## 13. Recovery and resubmission: having records is not enough

A persistent registry keeps a trail of publications, yet do not confuse **"an incomplete record exists"** with **"automatic infinite retries until success."**

A recovery design must answer:

1. **Who scans incomplete publications?** A scheduled recovery job, framework-supported resubmission mechanism, or operator action?
2. **When does it run?** On startup, on a schedule, after infra incidents, or when triggered by an operator?
3. **What criteria trigger a retry?** Incomplete publication, recoverable error, publication age?
4. **How are concurrent duplicate retries across instances prevented?** Claiming/locking/concurrency mechanisms must fit.
5. **Are retry limits and backoff enforced?** Avoid overwhelming a recovering broker.
6. **Is there alerting when a publication grows too old?** Prevent forgotten backlogs.
7. **Who handles poison events?** Code fix, authorized data repair, replay, or intervention under an approved runbook.

Spring Modulith provides Event Publication Registry APIs and resubmission/recovery capabilities, yet **specific methods, configuration modules, and automatic mechanisms depend on version**. This lesson does not invent a fixed method name or a hypothetical "enable retry" property to copy into production. When implementing, verify version docs and test restarts.

## 14. Warning: retries do not turn a distributed transaction into exactly-once

Classic scenario:

```text
Publisher sends OrderConfirmed(eventId = E)
Broker stores message E and returns ack
Publisher crashes before registry marks complete
Restart: publication E is still incomplete
Recovery resends E
Broker may hold two messages with the same eventId = E
```

This is not necessarily a system bug; it is a normal condition when designing **at-least-once** delivery. What you need is:

- **Stable event ID** across resends.
- **Idempotent consumers**: never duplicate business side effects.
- **Monitoring for retries and duplicates** for diagnostics.
- **Retention/replay rules** matching business requirements.

Never claim end-to-end exactly-once merely because you use Event Publication Registry, Kafka, or `@Externalized`. Concrete guarantees emerge only when examining **producer transaction, broker delivery, consumer transaction, and duplicate handling together**.

## 15. Idempotent consumers with event IDs

Suppose analytics tracks total confirmed orders. If it receives `OrderConfirmed(eventId=E)` twice, the consumer must apply the effect **once**.

A common design records processed events:

```sql
-- Illustrative schema belonging to the CONSUMER service, not
-- Spring Modulith's Event Publication Registry schema.
CREATE TABLE processed_event (
    event_id VARCHAR(36) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
```

Consumer transaction pseudocode:

```text
BEGIN TRANSACTION
    INSERT processed_event(eventId)
    IF eventId already exists (unique conflict):
        skip already-applied side effect
    ELSE:
        update analytics projection
COMMIT
ACK MESSAGE
```

In practice, **recording processed state and updating the projection must belong to the same transaction**, or an equivalent idempotency strategy. If you mark processed first and the update fails, retries may wrongly skip it. If the update succeeds without committing the marker, retries may double-count.

`orderId` alone is not enough as a deduplication key for every event: an order can have `OrderConfirmed`, `OrderCancelled`, and other valid events. `eventId` or `(eventType, eventId)` chosen per contract is far more accurate.

## 16. Publication identity and processing keys

One event may go to multiple targets, or emit in multiple contract versions during migration. This establishes two rules:

**Rule 1 — consumer deduplicates by business event:** the receiver must know whether a message represents a business fact already applied.

**Rule 2 — registry tracks per publication:** the publisher must distinguish sending event E to target A (completed) from sending E to target B (still incomplete).

```text
Business event:
  eventId = E

Publications:
  (E, target = kafka.orders.confirmed.v1) -> completed
  (E, target = internal.notifications)    -> incomplete
```

This is an illustrative representation, **not a literal schema or target ID required by Spring Modulith**. For event externalization across multiple transports/versions, check how the framework identifies publication targets; **never manually edit persisted columns/keys** outside official adapters.

Especially when deploying multiple replicas, recovery must prevent replicas from unintentionally resubmitting the same publication concurrently. Regardless of locking, leases, or framework mechanisms, consumers still need idempotency because duplicates can arise from network ambiguity.

## 17. Ordering: "completed" says nothing about business event order

For example, the same order has two events:

```text
E1 = OrderConfirmed(orderId=O)
E2 = OrderCancelled(orderId=O)
```

If `E1` stalls in the registry and `E2` sends successfully, the consumer might see **cancel before confirm**, followed by retrying E1. Relying solely on publication completion times can corrupt the read model.

Options depending on business needs:

- Set the Kafka message key by `orderId` so events for the same order enter the same partition **when all events go to a matching topic/partitioning scheme**.
- Add **aggregate sequence/version** so consumers detect stale/out-of-order events.
- Design a consumer state machine that handles out-of-order transitions safely.
- When strict ordering is required, verify whether dispatch/retry mechanisms preserve the needed order.

**A registry tracking publication completion does not automatically guarantee total ordering.** An event resent after failure can arrive after newer events already received by the broker. Choosing an event key or topic also does not prove ordering across two different topics.

## 18. Comparison with transactional outbox

Many engineering teams loosely call every solution storing outbound messages an "outbox." Distinguish them architecturally:

| Criterion | Event Publication Registry | Traditional transactional outbox |
| --- | --- | --- |
| Managed entity | Publications to listeners/targets recognized by the event infrastructure | Message/outbox records designed by the application |
| Event source | Spring application events and matching integration | Business transaction writing outbox records |
| Transport mechanism | Configured listeners/externalization adapters | Poller/CDC/adapter chosen by design |
| Completion state | Per publication target semantics | Per dispatcher/outbox implementation semantics |
| Replay capability | Per registry and storage API/recovery | Per outbox processor/CDC policy |
| Limitation | Not automatically a consumer business acknowledgement | Not automatically a consumer business acknowledgement |

Both approaches can achieve **some overlapping goals**: avoiding lost sending intent after commit and supporting reprocessing. Yet they should not be treated as identical under all conditions. If audit logs, CDC, cross-database transactions, or specialized throughput are needed, evaluate each implementation's fit.

## 19. A registry record is not necessarily a new event

When operators see many incomplete publications, do not conclude the domain keeps emitting new business events. It may be **the same publication** being retried repeatedly.

Conversely, when a user clicks "place order" three times and the service creates three `OrderConfirmed` events with distinct `eventId`s, the registry can store three completely valid publications per its input; the registry does not decide whether those three actions were duplicate business commands.

Therefore, observability should maintain two distinct metric groups:

1. **Business event metrics:** confirmed order count, unique `eventId` count, order statuses.
2. **Publication metrics:** incomplete count per target, dispatch/retry attempts, publication age, completion rate, and adapter errors.

This prevents confusing "retries resending an old event" with "brand-new orders being created."

## 20. Designing metrics and dashboards for publication states

Signals worth monitoring:

| Metric/observation point | Question answered | Notes |
| --- | --- | --- |
| Incomplete publication count | How many publication tasks remain incomplete? | Split by target/event type |
| Oldest incomplete age | How long has the oldest publication been waiting? | Often more sensitive than raw counts |
| Publication completion rate | How many publications completed in the observation window? | Distinguish new inflow from backlog draining |
| Retry attempt count | Is a retry storm occurring? | Classify by target/error type |
| Serialization failures | Is there a permanent payload/schema error? | Do not retry blindly |
| Broker publish latency/errors | What transport errors is the adapter seeing? | Track ack semantics |
| Consumer lag/DLQ | Message is on the broker, is the consumer lagging/failing? | Consumer-side metric, does not replace registry |

Example quality objective:

```text
Incomplete publications stay below approved operational threshold.
Oldest incomplete age exceeds threshold -> alert.
Retry failures rising -> classify network/ACL/schema.
High consumer lag while producer publications complete -> investigate consumer.
```

Do not hardcode one universal threshold for every project. Analytics may tolerate minutes of delay, whereas fulfillment guarantees may demand tighter SLOs. Thresholds must reflect **business contracts and infrastructure capacity**.

## 21. Do not rely on guessed table names or SQL

A registry implementation may store fields such as event, target, publication timestamp, completion, or other states. However, **actual schemas vary across persistence modules and versions**.

The following example describes **conceptual data to observe**, **not DDL or SQL applicable to Spring Modulith**:

```text
publication_id
business_event_id
target_identifier
published_at
completed_at / completion_state
last_error_context (if recorded by app/infra)
```

Do not write `SELECT * FROM event_publication WHERE status='FAILED'` without verifying whether the real table exists and has a `status` column. Use **official persistence APIs and schemas for the exact version**, or build dashboards from published telemetry.

In particular, **never manually edit registry records to mark them complete** just to make a dashboard green. That can cause unsent publications to be treated as handled, losing the recovery path.

## 22. Verifying module boundaries separately from the registry

Event externalization and the registry are infrastructure concerns. They **do not replace** verifying dependency rules among Java application modules.

For example, if `orders` calls `inventory.StockLookup`, there is a type edge `orders → inventory`. If `inventory` accepts `orders.OrderConfirmed` in a listener, it creates `inventory → orders`. Simultaneously externalizing the event to a broker **does not erase that Java cycle**.

An architecture test:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void boundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks rules such as no cycles, no access to other modules' internals, and compliance with `allowedDependencies` when declared. Yet it **does not prove persistent registry, broker ack, completion, or idempotent consumers work**.

Conversely, a passing broker integration test does not prove the module graph is cycle-free. Both verification layers must coexist.

## 23. Testing published events with `@ApplicationModuleTest`

First verify that business logic actually publishes `OrderConfirmed`:

```java
// src/test/java/com/example/shop/orders/internal/OrdersEventsTests.java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;
import com.example.shop.orders.OrderConfirmed;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrdersEventsTests {

    @Autowired
    ConfirmOrderService service;

    @Test
    void confirmingOrderPublishesEvent(PublishedEvents events) {
        UUID orderId = UUID.randomUUID();

        service.confirm(orderId, "C-001");

        assertThat(events.ofType(OrderConfirmed.class)).hasSize(1);
    }
}
```

This is a **test template requiring a repository, fixture data, and an appropriate `Clock` bean**. In a real project, you must provide `OrderRepository` and order states permitting confirmation; do not treat this snippet as a standalone runnable project.

`PublishedEvents` confirms **the Spring application event was published**, not that:

- The registry durably persisted the publication.
- The broker received the message.
- The publication was marked complete.
- The external consumer committed data.

With only this test and no registry/broker tests, **crash recovery** remains an unproven assumption.

## 24. What should registry integration tests observe?

When using a persistence adapter for the registry in application tests, include these cases:

| Test case | Goal |
| --- | --- |
| Event inside committed transaction | Publication is recorded per configured semantics |
| Transaction rollback | No publication of an uncommitted business fact is erroneously sent |
| Broker unavailable after commit | Publication remains incomplete/observable in chosen persistence |
| Broker recovers and resubmission runs | Publication is re-dispatched, completion state updates per adapter |
| Crash after broker ack before mark complete | Duplicates possible; consumer handles safely |
| Target A succeeds, target B fails | Registry does not wrongly merge target states |
| Payload serialization fails | Publication does not silently complete |
| Full application restart | Publication records needing recovery still exist |

**Tests must run against the real chosen persistence implementation**, not solely an in-memory fake, if the goal is proving durability across restarts. Use Testcontainers database/broker and recreate the `ApplicationContext` at the appropriate test step.

To inspect state, use publication-reading APIs or persistence queries **documented for the version and adapter**, rather than inventing a fixed SQL schema. When a test needs to force a send failure, temporarily stop the broker or configure a controlled test adapter to throw an error.

## 25. Step-by-step integration test scenario

Example "broker down then recovers" case:

```text
Given:
  orders DB and registry persistence are running
  Spring Modulith externalization adapter is enabled
  test broker is configured with orders.confirmed.v1

When:
  1. Stop/block the broker.
  2. Confirm an order and commit the DB.

Then:
  3. Order has committed CONFIRMED state.
  4. Publication to externalization target remains incomplete.
  5. No evidence that the broker successfully received the message.

When:
  6. Restore the broker.
  7. Trigger recovery/resubmission per configured mechanism.

Then:
  8. Broker receives OrderConfirmed with the original eventId.
  9. Publication is considered complete per adapter semantics.
 10. Consumer can handle one or multiple deliveries safely.
```

**Do not assume step 7 happens automatically** when the broker comes back up. The scenario must specify which resubmission job/hook/API is active and verify a real resend actually occurs. Never use fixed sleeps as proof; wait on conditions with finite timeouts.

### Warning on testing "broker did not receive"

Merely seeing that a test consumer **has not read a message** does not prove the broker never received it. Consumer group/offset might be wrong or the message may still be queued. Tests should observe publication outcomes, producer errors, and appropriate broker/consumer state to avoid false conclusions.

## 26. Testing duplicates and mid-step crashes

Critical scenario:

```text
1. Publisher sends event E.
2. Broker acks event E.
3. Block/simulate mark-complete step or crash publisher.
4. Restart publisher.
5. Recovery resends event E.
6. Consumer receives E a second time.
7. Projection is updated only once.
```

A strong end-to-end test checks both **`eventId` preserved** and **business side effects not duplicated**.

It is not easy to simulate an exact "crash right after ack" on every adapter. Without supported hooks, split into:

- Producer/registry recovery test with controllable errors.
- Consumer idempotency test by intentionally sending two messages with the same `eventId`.
- Integration test observing DB and broker during retries.

It is important to **state test limitations honestly**; never write "exactly-once verified" when only testing a crash-free happy path.

## 27. Frequently overlooked configuration and operational mistakes

### 27.1. Registry enabled without durable persistence

The application sees publications while running yet loses state after restart. Check the storage module, migrations, and transactions—not merely whether a registry bean exists.

### 27.2. Persistence enabled without running recovery

The database accumulates incomplete publications with no scheduled resubmit or operator procedure. Persisting incomplete records only makes **unfinished work visible**; it does not clear the backlog by itself.

### 27.3. Resubmitting everything at once

When the broker recovers, hundreds of thousands of publications pushed simultaneously create a **retry storm**. Design batching, concurrency limits, backoff, and monitoring according to framework/adapter capabilities.

### 27.4. Marking complete too early

If an integration adapter treats starting an async send as success without honoring the desired ack semantics, publications can complete before knowing whether the broker accepted them. Inspect how the adapter integrates callbacks/outcomes.

### 27.5. Manually marking complete to silence alerts

This can prevent unsent publications from ever being retried. Perform administrative overrides only when semantics are understood, with logging/audit and a recovery runbook.

### 27.6. Claiming consumer processed from producer registry

The producer's registry does not read the analytics database. Check consumer lag, dead-letter queues, consumer transactions, and business acknowledgements if needed.

### 27.7. Exposing PII through payloads or error logs

Persistent publication stores may retain event details or representations for resubmission. Classify data, restrict access, apply encryption/retention, and avoid logging full payloads containing sensitive information.

### 27.8. Ignoring event versions during replay

After upgrading a schema from v1 to v2, replaying an old publication may run through a changed mapper/serializer. Test retention, schema compatibility, and version rules for replayed payloads.

## 28. Operational runbook when publications get stuck

When an alert reports oldest incomplete age exceeding threshold:

1. **Isolate target**: Kafka topic, AMQP route, or internal listener?
2. **Check onset time**: new error, growing backlog, or recurring post-deploy?
3. **Classify error**: network, credentials, destination, schema, serializer, or listener code?
4. **Verify business fact**: did the DB commit the matching state? Were there subsequent compensations/cancellations?
5. **Check broker**: could the message have been received while the ack was lost?
6. **Check consumer**: is idempotency ready to tolerate duplicates during retry?
7. **Pick recovery action**: fix config and run controlled resubmission, or handle poison publications per runbook.
8. **Verify effect**: publication completions rise, backlog drops, consumer receives right data, no duplicate side effects.
9. **Record postmortem**: root cause, affected event scope, actions taken, and preventive measures.

If an event represents a past business state that later changed, do not edit its payload during retry to "match current data" without a policy. **Resubmitting the same event** differs from **emitting a new adjustment event**.

## 29. CI quality gate for registry and externalization

A pipeline should combine structural verification with publication reliability:

```text
Pull request
    |
    v
Compile + unit tests
    |
    v
ApplicationModules.verify()
    |-- No cycles?
    |-- No invalid internal API access?
    '-- Valid allowedDependencies?
    |
    v
@ApplicationModuleTest + PublishedEvents
    '-- Business events published properly?
    |
    v
Persistence integration tests
    |-- Publications recorded with transaction?
    '-- Incomplete publications survive restart?
    |
    v
Broker integration tests
    |-- Correct destination/schema/ack?
    '-- Broker outage -> recovery/resubmit?
    |
    v
Consumer integration tests
    |-- Duplicate events produce no duplicate effects?
    '-- Out-of-order/replay handled?
    |
    v
Merge when all required gates PASS
```

Some broker/restart tests are heavier than unit tests; you can organize separate suites in the pipeline, yet **there must be a required execution gate before release**. Do not skip recovery tests simply because "the application context started."

CI must actually execute `ModularityTests` and selected integration tests; avoid `skipTests` or test filters that reduce a quality gate to paperwork.

## 30. Review checklist before deploying registry to production

| Item | Question that must be answered |
| --- | --- |
| **Event identity** | Does the same event keep its `eventId` across retries/replays? |
| **Publication granularity** | Is each target tracked individually so differing outcomes aren't merged? |
| **Persistence** | Which store backs the registry? What are DDL/migrations/retention? |
| **Transaction** | Are business state and publication intent consistent on rollback/crash? |
| **Dispatch** | Under what condition does the adapter send? How is broker ack interpreted? |
| **Completion** | Does completed mean target publication or consumer business completion? |
| **Recovery** | What scans incomplete records? When? Are batching/backoff/concurrency limits set? |
| **Poison publication** | Who intervenes on persistent schema/serializer errors? |
| **Idempotency** | Does the consumer have unique keys/transactions preventing duplicates? |
| **Ordering** | Can late replay corrupt projections if newer events were already processed? |
| **Privacy** | How long does the publication store/log keep sensitive data, and who has access? |
| **Monitoring** | Incomplete count, oldest age, retries, broker errors, consumer lag? |
| **Tests** | Are restart, rollback, broker outage, duplicate, and schema tests present? |
| **CI** | Do architecture, module, and integration gates actually block merge? |

This is a design/operations checklist; exact property names, APIs, tables, and persistence settings must come from **the Spring Modulith version the project uses**, not inferred from the checklist.

## 31. Exercises and answers

### Exercise 1 — Does publishing in JVM mean the registry persisted it?

A service calls `ApplicationEventPublisher.publishEvent(new OrderConfirmed(...))` and unit tests pass, yet the project has not configured a persistent Event Publication Registry.

**Question:** Can we assert the event will recover after a process crash?

**Answer:** **No.** Publishing an application event does not automatically mean a durable publication was recorded. Properly configured/tested registry persistence and recovery are required.

### Exercise 2 — One event, two targets

`OrderConfirmed(eventId=E)` is sent to internal notifications and external Kafka. Notifications succeeds while Kafka fails.

**Question:** Can the whole event be called "complete" because notifications finished?

**Answer:** **No.** Publications must be tracked per target. Notifications can complete while the Kafka publication remains incomplete.

### Exercise 3 — Broker ack then crash

Kafka received event E, and the publisher crashed right before the registry recorded completion; after restart, E is resubmitted.

**Question:** Does this prove the framework guarantees exactly-once?

**Answer:** **No.** Duplicate messages are possible. Keep `eventId` stable and use an idempotent consumer to avoid duplicating side effects.

### Exercise 4 — Publication completed yet analytics is empty

The producer's registry shows completed status, the broker still holds the message, yet analytics reports show no new orders.

**Question:** Where should we investigate first?

**Answer:** Check consumer lag, consumer group/offset, deserialization errors, DLQ, and analytics transactions. Producer registry completion is not a consumer business acknowledgement.

### Exercise 5 — Database rollback

A `@Transactional` method publishes `OrderConfirmed`, then rolls back. Integration tests still see the message on the broker.

**Question:** Where is the bug?

**Answer:** The externalization flow may have sent before commit, failed to bind publications to the right transaction, or used a direct publishing path. Check transaction manager, listener phase, registry storage, and adapter; fix so uncommitted business facts are never emitted.

### Exercise 6 — Do incomplete records retry automatically?

A publication record sits in the database for days after the broker recovers; there is no resubmission job.

**Question:** Can we say "the registry automatically guarantees delivery"?

**Answer:** **No.** Storing incomplete records does not imply an automatic retry worker/job exists. Identify the recovery mechanism, schedule, and observe actual completions.

### Exercise 7 — Permanent schema error

An event always throws an exception during serialization; an operator configures retries every few milliseconds.

**Question:** Is this effective?

**Answer:** **No.** This is a poison publication or contract error needing intervention. Rapid retries only spike load/logs; classify the error, fix the schema/mapper, and resubmit in a controlled manner.

### Exercise 8 — Out of order

`OrderConfirmed(E1)` fails to send while `OrderCancelled(E2)` reaches the broker first; later E1 is retried.

**Question:** Does registry completion guarantee analytics processes in the right order?

**Answer:** **No.** Design per-aggregate ordering, sequence/version numbers, or an out-of-order-resilient state machine, along with replay tests.

### Exercise 9 — Identity across retries

On every retry of E1, the mapper generates a new `eventId`.

**Question:** What dangerous impact occurs?

**Answer:** Consumers may treat it as a brand-new event and re-apply business effects. Retries of **the same event** must keep identity stable; idempotency keys must match business semantics.

### Exercise 10 — In-memory registry and production

A test using an in-memory registry passes, and QA declares the app can recover publications across production restarts.

**Question:** Is that conclusion proven?

**Answer:** **Not yet.** You must test with real persistent storage, context/process restarts, transaction rollbacks, and an appropriate resubmission mechanism.

### Exercise 11 — Editing state to clear alerts

A publication has been stuck for two days due to a missing broker ACL. An operator wants to edit the database directly and set it to completed to make the dashboard green.

**Question:** Should they do this?

**Answer:** **No.** That risks skipping an unsent publication. Fix the ACL, confirm retry safety, and recover via supported procedures/APIs; manual intervention must be controlled and audited.

## 32. Summary

**Event Publication Registry** helps an application track registered publications and identify publishing tasks **not yet confirmed complete**. Combined with suitable persistence and recovery mechanisms, the registry supports recovering part of the path from a **committed business transaction** to an **externalization target** without forcing business services to know transport details.

The key is distinguishing **event published in the JVM**, **publication recorded**, **broker accepted**, **publication completed**, and **consumer processed**. A completed publication is **not** a consumer business acknowledgement; an incomplete publication does **not necessarily** prove the broker never received it; and resubmission can produce duplicates. Hence **stable event IDs, idempotent consumers, replay/ordering policies, clear recovery, and observability** are essential.

In `SPRING_MODULITH_VERIFICATION_TESTING`, combine **`ApplicationModules.verify()`** to guard module boundaries, **`@ApplicationModuleTest`/`PublishedEvents`** to test domain events, **persistence/transaction integration tests** for registry state, **broker/restart/retry tests** for externalization, and **CI quality gates** to catch regressions before release.

## References

- [Spring Modulith — Application Events, Event Publication Registry, and Externalization](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework — Application Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html)
- [Spring for Apache Kafka — Reference](https://docs.spring.io/spring-kafka/reference/)
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/)
- [Microservices.io — Transactional Outbox Pattern](https://microservices.io/patterns/data/transactional-outbox.html)
