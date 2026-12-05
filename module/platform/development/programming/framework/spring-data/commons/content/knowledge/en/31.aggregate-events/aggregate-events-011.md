# Boundaries Between Local Event Publication and an Outbox or External Broker

## 1. Three distinct responsibilities to separate

In the **Aggregate Events** chapter of the **SPRING_DATA_COMMONS** module, an aggregate can record events when executing business behavior. Compatible repository infrastructure can collect those events and pass them into Spring's application event mechanism.

However, the following three responsibilities carry different guarantees:

1. **In-process event publication:** forwarding events to listener infrastructure within the running process.
2. **Durably persisting send intent:** writing a record so that after a failure or restart the system still knows what must be sent.
3. **Delivery via a broker:** sending messages to external infrastructure and having consumers process them under a delivery contract.

A `publishEvent(...)` call does not complete all three responsibilities by itself. Similarly, adding `@DomainEvents` to an aggregate does not turn a repository into a durable message broker producer.

For example, when an order is approved, the system might need to:

- Notify a local component inside the application.
- Persist `APPROVED` status to the database.
- Ensure the shipping system eventually receives an integration message.

Each requirement needs a clear boundary of responsibility. The hard part is not calling a send API, but handling what happens when the database, process, network, or consumer fails.

## 2. What does local event publication provide?

Spring Data Commons provides abstractions such as `@DomainEvents`, `@AfterDomainEventPublication`, and `AbstractAggregateRoot` to coordinate aggregate events with supported repository calls.

High-level flow:

~~~text
Business behavior
    → aggregate registers event
    → supported repository call
    → application event publisher
    → in-application listeners
~~~

The pending event list on an aggregate is normally in-memory data. It is not automatically an event table, an outbox, or a queue that survives process termination.

### 2.1. Local means the application context boundary

Application events are routed to listeners within the relevant application infrastructure. If three instances of the same service are running, do not assume an event published on instance A automatically reaches listeners on B and C.

To communicate across processes, you need a mechanism beyond local publication—such as a broker, network communication, or a shared data source with a corresponding reader process.

### 2.2. Synchronous vs. asynchronous does not determine durability

In a standard synchronous multicaster configuration, listeners run on the publishing thread. An executor or asynchronous listener configuration can change that.

Moving a listener to asynchronous execution does not automatically create a durable queue. If the task lives only in memory and the process stops, the application can lose unfinished work.

Conversely, a synchronous listener can persist data durably if it joins the right transaction and storage engine. Durability comes from persistence and recovery mechanisms, not merely from which thread runs the code.

### 2.3. Clearing events is not broker acknowledgment

`@AfterDomainEventPublication` is typically used to clear the event list after publication. This callback does not mean:

- The business transaction definitely committed.
- A broker stored the message with required durability.
- Consumers finished processing.
- An external side effect, such as sending mail or charging a card, happened only once.

Do not use "the event list is empty" as evidence of external delivery.

## 3. Database transactions do not automatically span network calls

Suppose a service both updates an order and sends a message:

~~~text
update order
send message
commit database
~~~

If the broker receives the message and the database rolls back afterward, consumers may observe an event for a change that was never committed.

Reversing the order also leaves a gap:

~~~text
update order
commit database
send message
~~~

If the process crashes after commit but before sending, the data changed yet no corresponding message was delivered.

| Sequence | Failure point | Possible consequence |
|---|---|---|
| Send before commit | Database rolls back after broker received | Message describes a change that does not exist in committed data |
| Send after commit | Process stops before sending | Change committed yet message was never sent |
| Send and get a timeout error | Unknown whether broker received it | Retries can produce duplicate messages |
| Broker received, progress not marked yet | Process stops | Relay may resend the exact same message |

A local JPA or JDBC transaction does not automatically make a call to an arbitrary broker part of the same commit decision.

A broker may have its own transactions and deduplication mechanisms within its own scope. Do not extrapolate those guarantees into automatic atomicity across your application database, broker, and all external systems.

## 4. AFTER_COMMIT selects timing, without creating durable work

`@TransactionalEventListener` lets you bind processing to a transaction phase. With `AFTER_COMMIT`, the listener is scheduled based on the successful commit of a matching transaction.

This helps avoid reacting as if a change committed when the transaction rolled back. Yet a gap remains:

~~~text
Database commit succeeds
    → process stops
    → listener has not sent the message yet
~~~

Without having saved a durable send task, after restart there may be no data left indicating that send is needed.

Key points to understand:

- A transactional listener needs a matching transaction; fallback without a transaction is a separate configuration option.
- Errors in a post-commit listener cannot roll back an already committed transaction.
- This annotation alone provides no durable retry queue.
- If a post-commit listener must write to the database, design an appropriate transaction for that write.

A post-commit callback can wake up a relay to reduce latency, while the reliable source of work must remain the persisted data. If the wakeup signal is lost, the relay must still have a way to discover the work.

## 5. Transactional outbox puts send intent in the same local transaction

The outbox pattern stores the business change and the outbound record in the same transaction on a data store supporting that boundary:

~~~text
BEGIN
    update order
    insert outbox record
COMMIT
~~~

When the transaction commits, both business state and send intent exist. When the transaction rolls back, neither becomes committed data.

A separate relay reads committed outbox records and sends them to the broker.

~~~mermaid
flowchart LR
    A["Application service"] --> B["Local transaction"]
    B --> C["Aggregate data"]
    B --> D["Outbox"]
    D --> E["Relay: read and retry"]
    E --> F["Broker"]
    F --> G["Consumer"]
    G --> H["Receiving-side data or side effects"]
~~~

An outbox solves durably persisting **send intent together with business changes**. The relay and consumers still have their own failure boundaries.

### 5.1. Conditions for atomicity

Not every write to two places automatically becomes an atomic outbox.

For instance, updating an order in database A and writing a record named outbox into database B using a separate transaction can still leave only one side succeeding.

Verify explicitly:

- Whether both writes actually share the same transaction.
- Whether they use the same transaction manager and properly managed resources.
- Whether an outbox write failure rolls back the business transaction per contract.
- Whether any business mutation path bypasses writing to the outbox.

## 6. Dividing responsibilities across aggregate, outbox, and broker

| Component | Primary responsibility | What not to assume automatically |
|---|---|---|
| Aggregate | Enforce business rules, determine an accepted fact or behavior | Knows how to retry broker connections |
| Application service | Orchestrate transactions and required data persistence | Local transaction controls all external systems |
| Local publisher/listener | Propagate signals inside the app per configuration | Durable across process crashes |
| Outbox | Persist message contents and publishing progress per design | Consumers have definitely processed it |
| Relay | Send, mark progress, retry, coordinate multiple workers | Can prevent all duplicates via a single send |
| Broker | Route and store/deliver messages per configuration and protocol | All business side effects completed |
| Consumer | Validate contract, process, deduplicate, acknowledge per rules | Receives only one unique copy |

An internal business event in the model can be translated into a stable integration message for external systems. You do not have to expose internal aggregate classes verbatim.

## 7. JPA example: writing the outbox explicitly in a service

The example below demonstrates an atomic write path in a single database using Spring Data JPA and Jakarta Persistence. Java with `record` support is required; place each public type in its own file.

The example assumes the application already has a datasource, entity/repository scanning, a `Clock` bean, and an `ObjectMapper` configured for the types used, including `Instant`.

This is an explicit outbox write pattern. It does not depend on a post-commit listener to create send intent.

### 7.1. Business fact and integration payload

~~~java
import java.time.Instant;
import java.util.UUID;

public record OrderApproved(
        UUID eventId,
        UUID orderId,
        Instant occurredAt) {
}
~~~

~~~java
import java.time.Instant;
import java.util.UUID;

public record OrderApprovedV1(
        UUID orderId,
        Instant approvedAt) {
}
~~~

`OrderApproved` is the business result in this example. `OrderApprovedV1` is the payload data of integration contract version 1. Metadata such as event ID and event type will be stored alongside the payload in the outbox.

### 7.2. Business entity

~~~java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "sales_order")
public class SalesOrder {

    @Id
    private UUID id;

    @Version
    private Long version;

    private String status;

    protected SalesOrder() {
    }

    public SalesOrder(UUID id) {
        this.id = Objects.requireNonNull(id, "id");
        this.status = "DRAFT";
    }

    public OrderApproved approve(Instant occurredAt) {
        Objects.requireNonNull(occurredAt, "occurredAt");

        if (!"DRAFT".equals(status)) {
            throw new IllegalStateException(
                    "Only a draft order can be approved");
        }

        status = "APPROVED";

        return new OrderApproved(
                UUID.randomUUID(), id, occurredAt);
    }
}
~~~

Here `approve(...)` returns the fact to the service. The class does not also register a separate `@DomainEvents` publication path. This keeps it clear which outbox write belongs to the transaction.

If a real domain model also registers local events, assign outbox creation responsibility clearly so you do not accidentally write two integration records for the same fact via two independent paths.

### 7.3. Outbox record

~~~java
public enum OutboxStatus {
    PENDING,
    PUBLISHED
}
~~~

~~~java
import java.time.Instant;
import java.util.UUID;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Lob;
import jakarta.persistence.Table;

@Entity
@Table(name = "outbox_message")
public class OutboxMessage {

    @Id
    private UUID eventId;

    @Column(nullable = false)
    private String aggregateId;

    @Column(nullable = false)
    private String eventType;

    @Column(nullable = false)
    private int schemaVersion;

    @Column(nullable = false)
    private Instant occurredAt;

    @Lob
    @Column(nullable = false)
    private String payloadJson;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OutboxStatus status;

    protected OutboxMessage() {
    }

    public OutboxMessage(
            UUID eventId,
            String aggregateId,
            String eventType,
            int schemaVersion,
            Instant occurredAt,
            String payloadJson) {

        this.eventId = eventId;
        this.aggregateId = aggregateId;
        this.eventType = eventType;
        this.schemaVersion = schemaVersion;
        this.occurredAt = occurredAt;
        this.payloadJson = payloadJson;
        this.status = OutboxStatus.PENDING;
    }
}
~~~

This entity illustrates only the minimal contents of an outbox write. Columns for claiming, leasing, attempt counts, retry schedule, and failure status are added per the relay design; no complete relay is shown in this Java snippet.

The `eventId` key identifies the message. It does not by itself prevent a command from being re-executed and generating a new event ID; command idempotency is a separate contract.

### 7.4. Repositories and service

~~~java
import java.util.UUID;

import org.springframework.data.jpa.repository.JpaRepository;

public interface SalesOrderRepository
        extends JpaRepository<SalesOrder, UUID> {
}
~~~

~~~java
import java.util.UUID;

import org.springframework.data.jpa.repository.JpaRepository;

public interface OutboxMessageRepository
        extends JpaRepository<OutboxMessage, UUID> {
}
~~~

~~~java
import java.time.Clock;
import java.util.UUID;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ApproveOrderService {

    private final SalesOrderRepository orders;
    private final OutboxMessageRepository outbox;
    private final ObjectMapper objectMapper;
    private final Clock clock;

    public ApproveOrderService(
            SalesOrderRepository orders,
            OutboxMessageRepository outbox,
            ObjectMapper objectMapper,
            Clock clock) {

        this.orders = orders;
        this.outbox = outbox;
        this.objectMapper = objectMapper;
        this.clock = clock;
    }

    @Transactional
    public UUID approve(UUID orderId) {
        SalesOrder order = orders.findById(orderId)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Order not found"));

        OrderApproved fact = order.approve(clock.instant());

        String payload = encode(new OrderApprovedV1(
                fact.orderId(), fact.occurredAt()));

        orders.save(order);

        outbox.save(new OutboxMessage(
                fact.eventId(),
                fact.orderId().toString(),
                "order.approved",
                1,
                fact.occurredAt(),
                payload));

        return fact.eventId();
    }

    private String encode(OrderApprovedV1 payload) {
        try {
            return objectMapper.writeValueAsString(payload);
        } catch (JsonProcessingException exception) {
            throw new IllegalStateException(
                    "Cannot encode integration event", exception);
        }
    }
}
~~~

Both repositories in this example must participate in the same transaction manager and database. The service method must be invoked in a way that actually activates Spring transactions.

Serialization errors are turned into runtime exceptions instead of being swallowed and committing the order status without a payload. Data write errors must also be handled according to the chosen rollback rules.

Two `save` calls do not commit two separate transactions when they join this outer transaction. `flush`, if used to surface errors early, also does not substitute for commit.

With a managed JPA entity, dirty checking can persist changes without calling `save` again. The essence of the pattern is that business changes and the outbox record share the same transaction, not the count of repository calls.

## 8. Can local events be used to write the outbox?

Yes, if the local event path is designed so that writing the outbox still participates in the exact same business transaction.

Examples of required conditions:

- The transaction is opened at the application service.
- The aggregate passes through a repository call that genuinely supports publication.
- The outbox-writing listener executes at a point where it can still join that transaction.
- The listener uses the same appropriate transactional resource.
- An outbox write error fails the transaction per contract.

A synchronous listener under transaction control, or a `BEFORE_COMMIT` listener with appropriate configuration, can serve as the place to organize this write. Verify the actual execution flow—especially when custom repositories, async listeners, or multiple transaction managers are involved.

If choosing this approach, require or enforce an active transaction rather than silently running without one.

Never use an initial outbox write inside `AFTER_COMMIT` as a way to achieve atomicity with a previously committed change. Those two writes no longer belong to the same commit decision.

Between writing directly in the service and writing via a listener, choose one clear place responsible for producing integration messages for each contract. Local events can help decouple components, but should never obscure transaction boundaries.

## 9. The relay is a recoverable processing loop

The relay reads the outbox and sends messages to the broker. A conceptual processing loop:

~~~text
1. Select and claim a batch of due records.
2. Complete the claim transaction per the chosen strategy.
3. Send each message with a stable eventId.
4. Wait for acknowledgment per client/broker contract.
5. Record sent progress, or schedule a retry.
6. Recover expired claims when a worker fails.
~~~

### 9.1. Claiming must prevent contention by design

With multiple relays, querying "find all PENDING" and updating afterward does not prevent two workers from reading the same batch of records.

Implementation options include appropriate locking, conditional updates, optimistic locking, or time-bounded leases. The choice depends on the store and ordering requirements.

There is no single claim SQL query usable verbatim across every database. Verify locking behavior, isolation levels, indexes, and scalability in your actual system.

### 9.2. Do not hold long database transactions waiting on the network without a clear reason

A common design uses a short claim, sends outside the claim transaction, and records results in another transaction. This reduces lock hold times, while requiring handling for workers losing leases or crashing mid-step.

When using leases, progress updates should check claim ownership properly so a stale worker cannot overwrite results from a worker that took over. Leases also do not eliminate every duplicate send when a worker runs slowly.

### 9.3. Do not mark completion before appropriate acknowledgment

If the relay marks `PUBLISHED` before sending, a process crash in between can drop the message permanently.

Conversely, sending successfully and marking progress afterward preserves retryability, while accepting the risk of resending if the process crashes right after sending.

What "acknowledgment" means depends on the client and broker: an API call returning, a future completing, and a durable persistence confirmation may be distinct milestones. Design around the exact milestone required by the contract.

## 10. An outbox can still produce duplicate messages

A typical scenario:

~~~text
Relay sends event E.
Broker acknowledges receiving E.
Relay stops before recording PUBLISHED.
Another relay reads the record again and sends E a second time.
~~~

You cannot eliminate this gap merely by reading the outbox in a different order. You need a duplicate-handling contract or a transactional mechanism spanning the participating components.

In common outbox-with-retry implementations, design for the same event potentially being delivered multiple times. The goal is never losing committed send intent and being able to resume once infrastructure recovers.

This also depends on operations: relays must keep running, failing records must be observable, unsent data must not be purged prematurely, and contract mismatches must have a remediation path.

`PUBLISHED` should be defined as a concrete milestone—such as broker acknowledgment under the configured producer settings. It does not mean every consumer has finished business side effects.

## 11. Consumers need idempotency at their own boundary

A consumer must not rely blindly on believing producers will never send duplicates.

A common approach is recording processed message markers—also called an inbox or processed-message table—with a unique key on consumer and event ID.

Logical flow when side effects live in the consumer's database:

~~~text
BEGIN consumer transaction
    attempt to record unprocessed marker (consumerName, eventId)
    if event already processed successfully: skip business mutation
    if new event: update business data
COMMIT
ACK message per receiving protocol
~~~

The processed marker and business updates must be coordinated atomically. Do not record "processed" and commit separately before executing business logic, because a subsequent failure can cause future redeliveries to be wrongly skipped.

If the consumer commits successfully but crashes before ACKing and receives the message again, the processed marker prevents applying the same database change a second time.

### 11.1. Duplicate checks must handle concurrency

A "query if event exists, then insert if absent" pattern has a race condition when two workers receive the same event concurrently. You need a unique constraint or an appropriate atomic operation with proper transactional conflict handling.

Handling unique constraint violations also depends on the database and framework; never assume you can catch arbitrary exceptions and keep using the transaction as if nothing happened.

### 11.2. External side effects still have separate failure boundaries

If a consumer sends emails, calls a payment provider, or updates another database, the local inbox transaction does not automatically wrap those calls.

You may need idempotency keys on the target system, a consumer-side outbox, compensating workflows, or reconciliation per business contract.

"Idempotent consumer" must be stated with respect to concrete side effects. Do not just add an inbox table and claim every action outside the database happens once.

## 12. Ordering must be scoped explicitly

Types of ordering frequently confused:

- Code order in which local events are registered.
- Order in which business transactions commit.
- Order in which the relay reads the outbox.
- Order in which the broker stores or delivers messages on a stream.
- Order in which consumers finish processing.

They are not automatically identical.

For example, two relay workers can claim two events of the same order and finish sending them in reverse order. Parallel consumers can also finish a later event before an earlier one.

If business logic requires per-aggregate ordering, design a combination of:

- Aggregate identifier as an appropriate partitioning key.
- Meaningful sequence numbers or versions per aggregate.
- Claiming logic that does not break required ordering.
- Consumer detection of out-of-order, duplicate, or missing sequence events.

Timestamps can collide due to resolution limits. Auto-increment IDs assigned before commit also do not prove global commit order. Never rely on those two signals alone as proof of every causal ordering relationship.

An outbox does not have to guarantee global ordering across all aggregates. Require only the ordering scope the business genuinely needs.

## 13. Integration contracts should be decoupled from persistence entities

Messages sent outside the application should have a well-defined envelope and payload, for example:

~~~json
{
  "eventId": "ab14b20c-8186-4e7b-b100-30fba68cce2c",
  "eventType": "order.approved",
  "schemaVersion": 1,
  "aggregateId": "b3fb4fd0-69d7-4d08-a214-1bfbc9ad471a",
  "occurredAt": "2026-03-10T09:30:00Z",
  "data": {
    "orderId": "b3fb4fd0-69d7-4d08-a214-1bfbc9ad471a",
    "approvedAt": "2026-03-10T09:30:00Z"
  }
}
~~~

In the JPA example, metadata columns and `payloadJson` store the data the relay needs to construct such an envelope.

Never serialize a mutable JPA entity along with all its relationships directly simply because it happens to be on hand:

- The entity may hold proxies or lazy associations inaccessible when sending.
- The persistence model can evolve independently of the integration contract.
- Relationships can bloat payloads or introduce reference cycles.
- Unnecessary internal data may leak externally.

Capturing the required payload when writing the outbox also prevents the relay from loading newer state later and accidentally sending contents from a different change.

Schema versions need compatibility rules, consumer support, and migration processes when changing field types or meanings. Internal Java class names should not serve as the sole contract between two systems.

## 14. Polling and CDC are two ways to move outbox records to a broker

### 14.1. Polling relay

The application or a worker queries due records and sends them. This gives direct control over retries and progress using the application's model, while requiring proper indexes, claiming, and polling intervals.

Do not load the entire outbox table with an unbounded query on every pass. Use appropriately sized batches, clear selection predicates, and deterministic ordering.

### 14.2. CDC relay

A change data capture pipeline can read committed outbox changes via a supported database mechanism and forward them to the broker.

CDC does not eliminate contract design, offset tracking, duplicate handling, lag monitoring, or retention management. Account for initial snapshots, restarts, and operational status updates on outbox rows to avoid emitting unintended change events.

### 14.3. CDC on business tables vs. CDC on an outbox

Watching a `status` column change from `DRAFT` to `APPROVED` on a business table does not automatically reveal full business intent, reason, or event context.

An outbox lets the application write explicit integration messages at behavioral boundaries. CDC can serve as the transport for those messages; it is not always the place to reverse-engineer business meaning from raw table columns.

## 15. Limits of the shared abstraction and store-specific capabilities

Spring Data Commons does not provide a uniform outbox or broker across all data store types.

| Environment | What to verify |
|---|---|
| Spring Data JPA | Do the business entity and outbox share the same transaction manager, database, and commit boundary? |
| Spring Data JDBC | Do writes participate in the same transaction and respect aggregate boundaries? |
| Spring Data MongoDB | Do the deployment topology and operations support the required atomic boundary? |
| Spring Data R2DBC | Are writes inside the same reactive transaction and actually executed in the pipeline? |
| Two different stores | Is there a coordination mechanism guaranteeing atomicity, or is a different design required? |

Do not copy a JPA example verbatim to another store while keeping all transaction claims unchanged.

In reactive flows, constructing a publisher does not mean writes have executed. Transaction context and subscription are part of the design that must be verified.

Repositories, derived queries, pagination, and sorting help implement outbox reads, yet they do not by themselves solve concurrent claiming, delivery durability, or idempotency.

Projections can retrieve fields the relay needs. A projection is only a read shape; it is not a lock granting exclusive ownership to process a record.

## 16. Observability and retention are part of recoverability

An unsent outbox has no recovery value if no worker keeps reading it or failures go unnoticed.

Useful metrics:

- Pending record count and age of the oldest waiting record.
- Attempt counts, next retry timestamps, and error categories.
- Expired or reclaimed lease counts.
- Latency from outbox write to broker acknowledgment.
- Schema errors, quarantined messages, and consumer lag.

Events that cannot be processed after repeated attempts need a clear workflow: quarantine, investigate, fix root cause, replay, or handle per business rules. Raising max retries infinitely does not fix a contract-violating payload.

Retention policies must distinguish unsent records, sent records, and data needed for replay. Deleting unprocessed records solely because an arbitrary time window elapsed can break recovery goals.

Event IDs and correlation IDs enable tracing across services, relays, brokers, and consumers. Do not dump full sensitive payloads into every log line just to connect steps.

## 17. Choosing mechanisms based on real requirements

| Requirement | Suitable direction to consider |
|---|---|
| Notify a local in-process component | Application events with clear error handling and listener timing |
| Update additional data in the same database, committed together | Execute in the same transaction, directly or via a controlled listener |
| Process only after commit, accepting work loss on process crash | Post-commit listener may suffice under that accepted contract |
| Committed changes must leave recoverable outbound work | Outbox or equivalent store-appropriate durable job mechanism |
| Cross-process communication | Broker or out-of-process transport with required durability contracts |
| Consumer may receive the same event again | Idempotency and coordinating ACKs with side effects |
| Rebuild state from the full event stream | Consider an event store / event sourcing design; an outbox alone is not a full historical log |

Outboxes and brokers usually complement each other. An outbox holds intent at the application's commit boundary; a broker handles external delivery according to its configuration.

Not every local event needs to go to a broker. Nor must every successfully sent event stay in the outbox table forever. Design around purpose, durability, and committed retention SLAs.

## 18. Scenarios to verify

The scenarios below are test design criteria, not executed test reports or endorsements of a specific broker system:

| Scenario | What to observe |
|---|---|
| Business transaction commits | New state and corresponding outbox record both exist |
| Outbox write fails | Business change rolls back per contract |
| Business transaction rolls back | Relay sees no committed outbox record for that change |
| Broker is unavailable | Outbox preserves work and relay retries per policy |
| Process stops before sending | Work remains discoverable after restart |
| Broker receives yet relay crashes before marking progress | Can resend with same event ID; consumer does not duplicate protected side effects |
| Multiple relays run concurrently | Claiming and progress updates respect designed ownership |
| Consumer commits yet fails before ACK | Redelivery is processed idempotently |
| Consumer fails between writing inbox and updating business data | Receiving transaction leaves no false success marker |
| Events arrive out of order | Consumer applies sequence rules or handles late arrivals per contract |
| Schema unsupported by consumer | Observable, quarantined, and handled rather than silently ignored |
| Local listener lacks a matching transaction | Do not assume outbox was written atomically |

Unit tests with mock publishers can prove code calls a method. They do not prove atomic commits, broker durability, or recovery after a process crash.

When verifying transactions, use a real persistence path. When verifying delivery, simulate or inject failures at send, acknowledgment, and progress-marking boundaries rather than testing only the happy path.

## 19. Self-check questions

**Why does `@DomainEvents` not guarantee messages reach a broker?**

Because the annotation participates in aggregate publication inside the application; it does not durably persist send jobs or configure brokers and consumers.

**Why can sending inside `AFTER_COMMIT` still lose work?**

The process can crash after commit but before sending, while no durable job record exists for recovery.

**What does an outbox make atomic?**

Within the designed transaction boundary, it makes the business change and send intent commit or roll back together. It does not automatically cover processing across all consumers.

**Why is deduplication still required?**

A relay or consumer can fail after a step succeeds yet before progress or ACK is recorded, causing the same event to be resent or redelivered.

**Can an outbox record be created from a local listener?**

Yes, if that write genuinely joins the exact transaction being protected, at the right timing and with proper rollback rules. Do not assume every listener satisfies these conditions.

**Does an outbox replace a broker?**

Not by itself. It stores send intent and progress; a broker performs out-of-process delivery under its own contract.

**What determines whether to use local events or a durable pipeline?**

Requirements around process boundaries, acceptable work loss, crash recovery, consistency, and side effects to protect. Those boundaries must be expressed using concrete commit and acknowledgment milestones, rather than annotation or technology names alone.