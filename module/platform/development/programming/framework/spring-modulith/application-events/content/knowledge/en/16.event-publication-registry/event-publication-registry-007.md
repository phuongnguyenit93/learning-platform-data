# Publication Repository in the Spring Modulith Event Publication Registry

## 1. Why Does a Publication Need a Repository?

In a **SPRING_MODULITH_APPLICATION_EVENTS** application, the `order` module can emit `OrderPlaced` when an order is recorded. The `inventory` and `notification` modules react via post-commit listeners to reserve stock and send an acknowledgment notification, respectively. Communicating with application events prevents the publisher from directly depending on receiving modules' implementations while preserving business boundaries.

However, if listeners run asynchronously, a gap exists between **the order-creation transaction committing** and **consumers finishing processing**. A server may restart in this window, a consumer's database may fail, or a listener may finish business work yet infrastructure fails to record the outcome. An event existing only in memory leaves no trace of what work still needs recovery.

Spring Modulith's **Event Publication Registry** solves part of this problem by tracking **publications to each eligible transactional listener**. The **publication repository** is the storage component serving the registry: persisting publication data, querying incomplete publications, and recording completion according to the configured implementation.

This lesson belongs to the **Publication Registry** chapter, topic **Publication Repository**. The goal is to understand **the data and transaction boundaries of the repository**, not just annotation names. After this lesson, you will be able to:

1. Distinguish events, publications, the registry, and the publication repository.
2. Explain why one event can correspond to multiple publication records.
3. Describe the lifecycle of recording publications, source commit, listener completion, and recovery.
4. Select, configure, and verify a storage backend suitable for your Spring Modulith version.
5. Analyze atomicity, schema, serialization, idempotency, retention, and operating publication data.
6. Design tests proving the repository persists data durably and supports safe reprocessing.

## 2. Five Entities That Must Be Distinguished

| Entity | Definition | Example |
| --- | --- | --- |
| **Application event** | A business fact that occurred, emitted by the publisher | `OrderPlaced(eventId, orderId, occurredAt)` |
| **Listener** | Component receiving the event and executing its own responsibility | `ReserveStockWhenOrderPlaced.on(...)` |
| **Event publication** | Delivery of **one event to one target listener** needing tracking | Publication of `OrderPlaced` to `inventory` listener |
| **Event Publication Registry** | Infrastructure component tracking, completing, and managing recorded publications | Registry knows which publications remain incomplete |
| **Publication repository** | Storage adapter enabling the registry to write, query, and update publication state | JDBC/JPA or equivalent backend configured by the application |

**An easy mistake:** `OrderRepository` stores business **orders**; the publication repository stores infrastructure **event-delivery progress**. They do not share the same responsibility, do not need to share entities, and `inventory` must never query publication registry tables directly as a substitute for reservation business data.

Example:

```text
OrderPlaced(eventId=E1, orderId=O42)
    |
    +--> Publication P1: target = inventory.OrderPlacedListener
    |
    +--> Publication P2: target = notification.OrderPlacedListener
```

If `inventory` succeeds while `notification` fails, **P1 can complete while P2 remains incomplete**. A single `processed=true` flag placed directly on event E1 cannot represent the independent states of two listeners.

## 3. Where Does the Repository Fit in the Architecture?

```mermaid
flowchart TB
    O["Order module: publishEvent(OrderPlaced)"] --> M["Spring event infrastructure"]
    M --> R["Event Publication Registry"]
    R <--> PR["Publication repository"]
    PR <--> DS[("Persistent store")]
    M --> I["Inventory transactional listener"]
    M --> N["Notification transactional listener"]
    I --> R
    N --> R
```

The arrows to the registry represent **publication recording and tracking**, not that listeners must manually call a repository API inside business code. In standard Spring Modulith usage, the infrastructure layer records completion when a tracked listener executes successfully under the corresponding mechanism.

### 3.1. Infrastructure Manages the Repository; Modules Own Business Logic

Division of responsibilities:

- `order` decides **when** an order is recorded and what data the event carries.
- `inventory` decides whether stock can be reserved and protects the reservation transaction.
- `notification` decides how notifications are sent and prevents duplicate sends.
- Spring Modulith registry/repository keeps the trail of **publications to listeners**.
- Operations observes incomplete publications and decides safe recovery mechanisms.

Never turn `PublicationRepository` into a public API for modules to arbitrarily read/write business state. Manual edits to publications in the database can mask real bugs or cause consumers to be skipped permanently.

### 3.2. The Repository Does Not Turn Events Into a Message Broker

A publication row in a database **does not mean** you have Kafka, RabbitMQ, or a message queue with consumer groups, partitions, and separate acknowledgements. Spring Modulith application events can still run between modules **inside one JVM**. The repository supports tracking and recovering infrastructure-supported listeners; when events must be sent to brokers or external systems, you still need an explicit design for externalization, outbox, and acknowledgement boundaries.

## 4. What Must a Publication Record Represent?

There is no single SQL schema for every repository. Conceptually, however, a publication needs enough data to answer: **which event, for which listener, when was it published, and has it completed?**

| Conceptual Attribute | Purpose | Note |
| --- | --- | --- |
| `publicationId` | Identifies the publication record | Distinct from business `eventId`; generation varies by implementation |
| `eventPayload` | Event data or recoverable representation | Must serialize/deserialize compatibly |
| `eventType` or type hint | Determines event type on recovery | May depend on Java class/package names |
| `targetListener` | Identifies target listener to process | Affects replay and class/method refactoring |
| `publicationDate` | Timestamp when publication was recorded | Not necessarily identical to domain `occurredAt` |
| `completionDate` or completion status | Indicates publication was recorded as successful | Marking/deletion varies by implementation and retention |
| Error/attempt info, **if present** | Aids diagnostics and retries | Not all backends store the same metadata |

**Logical illustrative data**, not an official entity/DDL:

```json
[
  {
    "publicationId": "P1",
    "eventType": "OrderPlaced",
    "eventId": "E1",
    "targetListener": "inventory.OrderPlacedListener",
    "publicationDate": "2026-11-25T08:00:00Z",
    "completionDate": "2026-11-25T08:00:02Z"
  },
  {
    "publicationId": "P2",
    "eventType": "OrderPlaced",
    "eventId": "E1",
    "targetListener": "notification.OrderPlacedListener",
    "publicationDate": "2026-11-25T08:00:00Z",
    "completionDate": null
  }
]
```

`P1` and `P2` can share payload E1 while having different **target listeners**. When observing the registry, `completionDate=null` is an illustration of "incomplete"; some repositories store status differently or move/delete completed publications, so always read the exact model of the version in use.

### `occurredAt` Differs from `publicationDate` and `completionDate`

- `occurredAt`: when the business fact happened, determined by the publisher in the event.
- `publicationDate`: when infrastructure recorded the delivery task for the listener.
- `completionDate`: when infrastructure recorded successful processing of that publication.
- `receivedAt`/`processedAt`: consumer telemetry; not necessarily repository fields.

Never treat `completionDate` as when the order was placed, or use `occurredAt` to infer the completion order of listeners. Async listeners can execute late or be retried multiple times.

## 5. Storage Lifecycle of a Publication

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Order module
    participant DB as Database transaction A
    participant R as Publication repository
    participant I as Inventory listener
    C->>O: placeOrder()
    O->>DB: Save Order(PENDING_STOCK)
    O->>O: publishEvent(OrderPlaced)
    O->>R: Record publications for eligible listeners
    alt Source transaction rolls back
        DB-->>O: Rollback A
        Note over R: Must not be treated as a committed business publication
    else Source transaction commits
        DB-->>O: Commit A
        O-->>C: Return orderId
        O-->>I: Trigger listener after commit
        I->>I: Transaction B: reserve stock
        alt Listener succeeds
            I-->>R: Record completion
        else Listener fails
            Note over R: Publication still needs tracking/recovery
        end
    end
```

The diagram expresses **the atomicity intent and execution flow**. How publications are written, when targets are registered, completion, and recovery depend on the Spring Modulith version and store type. Specifically, with a store not sharing a transaction manager/database with the source data, you cannot assume **saving order + saving publication** form one atomic commit.

### 5.1. Three States to Distinguish

| Phase | Meaning | What Can Happen |
| --- | --- | --- |
| Publication recorded in source transaction | Infrastructure knows work must be delivered to a listener | Source transaction can still roll back |
| Source transaction committed and listener incomplete | Source business data committed; consumer work unfinished | Needs monitoring, retry, or recovery |
| Listener finished and repository recorded success | Target publication marked handled per registry semantics | External side effects may still have their own lifecycle |

**Safety rule:** Recoverability depends on **persisting publications at the right transaction boundary**, not just having a table full of rows.

## 6. Atomicity Between Source Business Logic and Publication Repository

Suppose `order` creates an order in transaction A and then emits `OrderPlaced`. To avoid **an order committing without its publication trail** or vice versa, the design must clarify the degree of atomicity between:

1. The publisher's business mutation.
2. Recording the corresponding publications to listeners eligible for post-commit execution.

### 6.1. When One Local Transaction Can Protect Both

With a relational database and a properly configured transaction manager, persisting publications via a transaction-aware adapter into **the same resource** can participate in the source transaction:

```text
Transaction A:
  INSERT order(id=O42, status=PENDING_STOCK)
  INSERT tracked_publication(event=E1, target=inventory)    [conceptual]
  INSERT tracked_publication(event=E1, target=notification) [conceptual]
  COMMIT A
```

If transaction A rolls back, both the order data and publications written **inside that transaction** must roll back. If A commits, corresponding publications have a durable trail for recovery even if the application process stops before listeners run.

This is a design requirement for **same-transaction atomicity**; it is not a promise that every repository type and Spring Modulith configuration guarantees it automatically. In multi-database, multi-transaction-manager environments, or with an independent publication store, verify the atomicity mechanism or choose a pattern like a transactional outbox suited to system constraints.

### 6.2. Failure Windows Without Atomicity

| Unsafe Ordering | Dangerous Outcome |
| --- | --- |
| Commit order first, write publication after | Crash between steps leaves **order existing with no publication** to recover |
| Write publication to independent store first, commit order after | If order rolls back while publication remains, consumer may receive **an event for an uncommitted business action** |
| Dispatch to in-memory executor before commit | Task may run early; on crash, unstored work is lost |
| Listener updates database then marks completion separately | Crash between steps leaves publication incomplete and listener gets invoked again |

The final scenario cannot be eliminated merely by writing the publication inside A: consumer transaction B and marking completion can still be two separate steps. That is why listeners must be **idempotent**.

### 6.3. Do Not Assume Every Event Is Stored by the Repository

Having Spring's `ApplicationEventPublisher` and an `@EventListener` does not mean every publish call creates a publication record. Under the registry mechanism, tracked items are **publications for supported listeners**, typically transactional listeners. Events with only a plain synchronous `@EventListener` or emitted outside an appropriate transaction context may not receive the same persistence guarantees.

If business rules forbid losing tasks on crash, determine **which listeners the registry tracks**, then test publication counts and actual commit/rollback behavior. Never infer durability from class names or annotations alone.

## 7. Implementation Choices for the Publication Repository

Spring Modulith provides modules/starters to integrate the Event Publication Registry with various storage options depending on release version. In typical Spring Boot applications using relational databases, two primary options are **JDBC** and **JPA**.

| Criterion | JDBC-Based Repository | JPA-Based Repository |
| --- | --- | --- |
| Access mechanism | SQL/JDBC via infrastructure | JPA mapping/persistence |
| Best suited when | App uses JDBC and wants publication storage close to SQL | App already uses JPA and a compatible transaction manager |
| Source transaction | Must share resource and proper transaction manager for atomicity | Must verify publication and business write truly share a transaction |
| Schema | Needs exact DDL/indexes required by adapter version | Needs schema matching adapter mapping/DDL |
| Tuning & ops | Monitor row count, queries/indexes, connection pool | Also monitor flushes, mappings, and entity manager behavior |
| Backend portability | Stored data is not automatically compatible with another adapter | Migration must consider schema and incomplete publications |

Other stores may be supported depending on version, yet do not assume they share the exact transaction semantics of JDBC/JPA. Pick a **backend documented for your exact version** and verify atomicity/recovery in the real architecture.

### 7.1. Example JDBC Starter Declaration

For a Maven project managing Spring Modulith versions appropriately:

```xml
<!-- Example: check starter compatibility with your Spring Modulith version. -->
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-jdbc</artifactId>
</dependency>
```

This is a **dependency illustration**, not a complete configuration. The app also needs a datasource, driver, transaction manager, compatible schema, migrations, and matching Spring Boot/Spring Modulith versions. Do not add multiple repository starters simultaneously "just in case": understand how auto-configuration selects a backend and avoid competing beans.

### 7.2. Example JPA Starter Declaration

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-jpa</artifactId>
</dependency>
```

With JPA, verify the entity manager / transaction manager and schema initialization mechanism. Just because an app **already uses Spring Data JPA for business entities** does not guarantee a JPA publication repository is active or that the storage already has the necessary tables/collections.

**Version note:** Starter/API names and schema-initialization options can change between releases; before deploying to production, check the documentation and real dependencies of your running version. Avoid copying configuration properties unsupported by your version.

## 8. Schema and Migration: Treat the Repository as Critical Infrastructure Data

The publication repository holds **operational state with indirect business significance**: an incomplete publication represents work that may still need to execute. Therefore schema changes or table drops cannot be treated like a disposable cache.

### 8.1. An Illustrative Schema for Mental Modeling

```sql
-- THIS IS NOT OFFICIAL SPRING MODULITH DDL.
-- Used only to understand the minimal data needed by a publication.
CREATE TABLE illustrative_event_publication (
    publication_id   VARCHAR(36) PRIMARY KEY,
    event_type       VARCHAR(300) NOT NULL,
    serialized_event TEXT NOT NULL,
    target_listener  VARCHAR(400) NOT NULL,
    published_at     TIMESTAMP WITH TIME ZONE NOT NULL,
    completed_at     TIMESTAMP WITH TIME ZONE NULL
);

CREATE INDEX idx_example_publication_incomplete
    ON illustrative_event_publication (completed_at, published_at);
```

Do not run this DDL in place of the library's migrations: **actual table names, columns, data types, indexes, completed retention/deletion rules, and target listener identification must come from the deployed adapter/version**. With JPA/JDBC, use Flyway or Liquibase migrations (if used by the project) to manage schemas consistently across environments, rather than letting production drift via unreviewed library defaults.

### 8.2. Rules for Schema Governance

- **Do not delete incomplete data during deploy.** These records may represent unfinished work needing recovery after a fix.
- **Do not blindly alter serialized event data types.** Old publications may need to be deserialized by the new application version.
- **Do not change listener identifiers while forgetting old publications.** If the adapter stores identifiers based on class/method/target, refactoring can orphan recovery targets.
- **Optimize observation queries:** filtering incomplete publications and ordering by registration time is common, though exact indexes depend on real SQL.
- **Separate retention:** completed data can have its own retention/deletion mechanism; incomplete data needs an investigation and recovery policy before cleanup.
- **Coordinated backups:** back up both publication data and related business data to avoid inconsistent restore states.

### 8.3. Migration Checklist Before Upgrading Versions

1. List incomplete publications by listener and event type.
2. Compare the current schema against the new adapter's requirements.
3. Test deserializing old payloads with the new version in staging.
4. Verify old target listeners are still recognized or have a transition plan.
5. Verify completion and recovery do not cause duplicate side effects.
6. Only then execute migrations/cleanups with a rollback plan.

When switching storage from JDBC to JPA or another backend, never assume swapping dependencies automatically moves old publication data to the new store. Plan a data migration or drain outstanding publications before switching.

## 9. Serialization: How Does the Repository Restore the Right Event?

To replay a publication, the infrastructure must restore **the right payload and Java type** for the target listener. Just because a serializer worked at write time **does not guarantee** a newer application version can read every old publication.

Example public contract from the `order` module:

```java
// com/example/shop/order/OrderPlaced.java
package com.example.shop.order;

import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        List<Line> lines
) {
    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
        lines = List.copyOf(Objects.requireNonNull(lines, "lines"));
    }

    public record Line(UUID skuId, int quantity) {
        public Line {
            Objects.requireNonNull(skuId, "skuId");
            if (quantity <= 0) {
                throw new IllegalArgumentException("quantity must be positive");
            }
        }
    }
}
```

Event identifiers and `Instant` carry stable semantics. `Line` is a record, keeping JPA `Order`/`OrderLine` entities out of other modules. `List.copyOf` protects the snapshot structure, and consumers can map this data into internal DTOs.

*Illustrative* JSON representation:

```json
{
  "eventId": "bd074a21-08d8-45a1-baa1-3948ac7b229a",
  "orderId": "4a8e8fa7-aad5-4f62-ac2e-c46a0dd17625",
  "occurredAt": "2026-11-25T08:00:00Z",
  "lines": [
    { "skuId": "b6c86fe8-f299-4170-96f4-4cfba1a8437f", "quantity": 2 }
  ]
}
```

This payload **is not a guarantee** that the default repository produces this exact JSON; serialization format and accompanying metadata depend on the adapter/serializer. If using Jackson, ensure `java.time.Instant` is supported and avoid accidentally shifting from ISO offset strings to an inconsistent numeric format.

### 9.1. Contract Changes Can Break Stored Publications

| Change | Recovery Risk | Prevention |
| --- | --- | --- |
| Renaming package or `OrderPlaced` class | Old type metadata may fail to resolve | Test type aliases/serialization and migrations |
| Adding a component to a Java record | Constructor/deserializer may require the new field | Consider defaults, compatibility, or a new event version |
| Changing `orderId` from `UUID` to another type | Old payload fails to deserialize cleanly | Explicit versioning strategy |
| Renaming `lines` or nested record | Old JSON fields/structure no longer match | Compatibility tests with old payloads |
| Changing `occurredAt` meaning to processing time | Data reads fine but is semantically wrong | Keep semantics immutable; add a new field if needed |
| Putting a JPA entity with lazy relations in event | Serialization failure or out-of-transaction access | Include only snapshots/value objects |

For Java records, "adding an optional field in JSON" is not automatically compatible with **the Java constructor/API**. Consider producers, consumers, and old publications the repository will use on replay.

## 10. What Does the Repository Do When a Listener Completes or Fails?

At an abstract level, the registry needs two capabilities:

1. **Record completion** for a publication to one listener when the callback is deemed successful.
2. **Retain unfinished/incomplete markers** when the callback has not finished or reported an error, enabling lookup and recovery.

```mermaid
stateDiagram-v2
    [*] --> RECORDED: Publication durably written
    RECORDED --> INCOMPLETE: Waiting or listener failed
    INCOMPLETE --> COMPLETED: Listener succeeds and repository records
    INCOMPLETE --> INCOMPLETE: Retry unsuccessful
    COMPLETED --> ARCHIVED: Retention/cleanup if enabled
```

**These labels are a conceptual state machine**, not official persisted enums/statuses of Spring Modulith. Some backends represent completion via a completion timestamp, move records, or delete when eligible. What must be understood is that completion status attaches to **each listener's publication**, not a single flag across the whole event.

### 10.1. Returning Normally from a Callback Can Create "False Success"

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        reservationService.reserveOnce(event.orderId(), event.lines());
    } catch (RuntimeException failure) {
        log.error("Cannot reserve stock", failure);
        // Swallows error; callback still returns normally.
    }
}
```

This is an **illustrative anti-pattern**; `reservationService` and `log` are assumed beans/variables. If the listener swallows the exception, infrastructure may mark the publication completed while the business transaction failed to achieve the right outcome. The repository's status cannot detect a silent business side-effect failure on its own.

### 10.2. Failures Occurring *After* the Consumer Commits

```text
1. Inventory receives publication P1.
2. Transaction B reserving stock commits Reservation(O42).
3. Application crashes before repository writes completion(P1).
4. Repository still sees P1 as incomplete.
5. Recover P1 -> listener is invoked again.
```

There is no way for a separate registry transaction alone to deduce with certainty that the side effect in B ran exactly once. If reprocessing deducts stock a second time, the business logic breaks. Therefore **the repository keeps work from being forgotten, while consumer idempotency keeps side effects from being duplicated**.

## 11. Designing Safe Consumers When the Repository Replays Publications

An event-receiving module must treat processing the same publication multiple times as a normal possibility, even with durable storage. Choose idempotency keys based on **the side effect to protect**:

| Consumer Task | Usable Deduplication Key | Invariant Protected |
| --- | --- | --- |
| Record processed event | `(consumerId, eventId)` | One consumer does not apply the same event twice |
| Initial inventory hold | `(orderId, reservationPurpose)` | One order never gets two reservations for the same purpose |
| Send acknowledgment email | `(orderId, notificationType)` | One notification request does not produce unwanted duplicate sends |
| Create payment charge | Provider-supported idempotency key | Retries do not create a second charge |
| Handle aggregate version updates | `(aggregateId, aggregateVersion)` and state | Never apply an older event over newer state |

`eventId` and `publicationId` differ. One event going to two listeners creates two publications; using `eventId` alone in a **shared deduplication table across all listeners** could make listener B think it already processed E1 just because listener A finished. Hence deduplication keys usually need **consumer identity** or a business key inside the receiving module's own data.

### 11.1. An Illustrative `reserveOnce` Service

```java
// Pseudocode application service in inventory.internal.
@Service
class StockReservationService {
    private final ReservationRepository reservations;
    private final StockAllocator allocator;

    StockReservationService(ReservationRepository reservations,
                            StockAllocator allocator) {
        this.reservations = reservations;
        this.allocator = allocator;
    }

    @Transactional
    public void reserveOnce(UUID orderId, List<ReservationLine> lines) {
        var purpose = ReservationPurpose.INITIAL_HOLD;

        if (reservations.existsByOrderIdAndPurpose(orderId, purpose)) {
            return;
        }

        StockReservation reservation =
                allocator.reserve(orderId, purpose, lines);
        reservations.save(reservation);
    }
}
```

`ReservationRepository`, `StockAllocator`, `ReservationLine`, and `StockReservation` are illustrative application types. This snippet **is not yet sufficient** against concurrent replay because two transactions can both observe `exists... == false`. In practice you need:

1. A unique constraint on the valid business key.
2. A transaction protecting both the reservation and stock-quantity updates.
3. Locking or conditional updates to avoid overselling inventory.
4. On unique conflicts, re-read the committed result and verify it actually corresponds to the original request.
5. If old payload and current data conflict, handle it as a business incident rather than swallowing the exception.

On the listener side, simply translate `order`'s public event data into internal DTOs:

```java
@Component
class ReserveStockWhenOrderPlaced {
    private final StockReservationService reservations;

    ReserveStockWhenOrderPlaced(StockReservationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        var lines = event.lines().stream()
                .map(line -> new ReservationLine(
                        line.skuId(), line.quantity()))
                .toList();
        reservations.reserveOnce(event.orderId(), lines);
    }
}
```

`@ApplicationModuleListener` in standard Spring Modulith usage denotes asynchronous post-commit processing in the listener's own transaction. This does not eliminate the need for durable writes and idempotency in the service.

### 11.2. Do Not Retry Permanent Business Errors Infinitely

If `inventory` lacks sufficient stock, that may be a **valid business outcome**: persist `REJECTED_OUT_OF_STOCK`, emit via a valid outcome flow, and let the listener finish successfully. Throwing a generic exception and replaying the publication forever may keep the system from ever making progress.

Distinguish clearly:

- **Technical failure:** database timeout, connection drop, transient glitch; usually suitable for retry after controlling root causes.
- **Business rejection:** out of stock, limit exceeded, domain-invalid request; requires an outcome state or compensating event, not infinite retries.
- **Poison publication:** old payload cannot deserialize or contract is incompatible; needs investigation/migration rather than ad-hoc edits to production data.

Recording incomplete publications in the repository **does not automatically decide the right business policy** for every failure type.

## 12. Core Data Operations and API Boundaries

Logically, the publication repository must support these operations:

| Logical Operation | When Needed | What Must Be Protected |
| --- | --- | --- |
| `record(event, target)` | Publisher emits an event with tracked listeners | Share source transaction if atomicity is required |
| `findIncomplete(...)` | Operations/recovery tasks seek unfinished publications | Do not miss entries or misread completed as incomplete |
| `markCompleted(publicationId)` | Listener is deemed successful | Mark only the exact target listener and publication |
| `listCompleted(...)` if store supports | Controlled auditing or cleanup | Retention, query performance, and private data |
| `delete/expire(...)` per store policy | Long-term storage management | Never blindly delete unfinished work |

**Method names in the table are pseudocode**, not mandatory `EventPublicationRepository` API signatures. Spring Modulith provides different repository/registry abstractions and implementations by version. The application layer should prefer **Spring Modulith's publicly supported publication-management contracts**, without calling persistence implementations directly or manually editing SQL status unless a verified operational procedure requires it.

### 12.1. Why Consumers Should Not Mark Publications Manually

Suppose `inventory` manually calls `markCompleted` right when starting:

```text
1. Registry saves publication P1 to be delivered to inventory.
2. Inventory marks P1 completed.
3. Application crashes before inventory commits reservation.
4. P1 no longer appears in the unfinished list.
```

Marking too early creates "false success" and can lose recoverable tasks. Instead, infrastructure/registry records completion **after the listener is determined successful per configured semantics**. For out-of-transaction work, redesign responsibilities (e.g., the listener writes a durable outbox entry and actual sending runs in a separate lifecycle).

### 12.2. Repository and Operational API Are Not the Same Thing

An operator API to "retry incomplete publications" is not simply looping `SELECT` and invoking every callback sequentially. It must ensure:

- Selecting the right target listener and right payload/event type.
- Not starting multiple workers competing for the same publication if infrastructure lacks coordination.
- Checking idempotency and side effects before replay.
- Classifying permanent errors for investigation instead of endless auto-retries.
- Not altering source timestamps/IDs merely to mark a new attempt.

Resubmission/republication capabilities and query APIs vary by release; never build a custom wrapper calling listeners directly and then claim publications are completed in the registry.

## 13. Multiple Instances and Concurrency: What Must the Repository Protect?

When multiple instances share a database, this can happen:

```text
Instance A: finds incomplete publication P1
Instance B: also finds incomplete publication P1
Instance A: executes inventory listener for P1
Instance B: executes inventory listener for P1
```

Not every incomplete record implies an automatic **anti-duplicate lease/lock**. Claiming/locking and resubmission mechanisms must be verified for your implementation/version. Even with distributed locks, failures can still occur between side-effect commit and completion, so consumers must remain idempotent.

### Design Measures

1. **Single recovery coordinator or distributed coordination** when running multiple instances, if default support is insufficient.
2. **Concurrency limits** aligned with connection pools, executors, and consumer resources.
3. **Unique constraints + transactions** on business data protecting concurrent executions.
4. **Logs/tracing** distinguishing publication ID, consumer, event ID, and attempts.
5. **Concurrency tests** rather than testing only two sequential calls.

A well-stored publication repository tells **which work remains open**, yet the repository's mere existence does not replace coordinators, transactions, and business keys.

## 14. Security, Personal Data, and Retention

Payloads stored for recovery can outlive **the HTTP request lifecycle**. Thus event contents can become stored data in infrastructure separate from source business tables.

### 14.1. Minimal Payloads

Never dump raw JPA entities or full buyer profiles into events when listeners only need `orderId`, SKU, and quantity. Avoid passwords, access tokens, card numbers, or unnecessary sensitive personal data. An incomplete publication can remain stored for a long time and be inspected during debugging.

### 14.2. Access Control

- Apply least-privilege read/write permissions on publications for both applications and operations personnel.
- Never allow consumers to mutate registry records or another module's tables.
- Apply encryption in transit and at rest per system security requirements.
- Limit payload logging when personal data is present; prefer event ID, aggregate ID, and error codes.
- Audit all recovery, retention, and impactful data-deletion actions.

### 14.3. Conditional Retention

Stores may keep completed publications for auditing or purge them after a period. Distinguish:

| Data Category | Recommended Handling |
| --- | --- |
| Completed publications | Can purge per retention after checking audit/reconciliation needs |
| Valid incomplete publications | Continue monitoring, recover, or fix root cause |
| Incomplete with schema/data errors | Quarantine/investigate under control; never delete to tidy dashboards |
| Publications of deprecated events | Purge/transform only after verifying consumers no longer need replay |

**Old age does not automatically mean "safe to delete."** An old publication might still represent customer-owed work, such as issuing a refund request or finalizing order state.

## 15. Operating the Repository: Knowing Which Publications Are Stuck

A repository is practically useful only when operations can answer:

1. How many incomplete publications exist?
2. Which listener is building a large backlog?
3. How long has the oldest publication been waiting?
4. What error categories do recent failures belong to?
5. Might the previous attempt's side effect have already succeeded?
6. After fixing the error, who is authorized and by what mechanism to recover safely?

### 15.1. Metrics Worth Observing

| Metric or Signal | Purpose | Alert |
| --- | --- | --- |
| Incomplete publications per listener | Spot lagging receiving modules | Sustained upward trend |
| Age of oldest incomplete publication | Spot long-stuck events | Exceeds recovery SLA |
| New publication rate vs. completion rate | Measure load capacity | Input consistently exceeds output |
| Retry / processing failure count | Classify system errors | Sudden spike or constant repeats |
| Publication-to-completion latency | Track end-to-end completion duration | Sustained high percentiles |
| Connection pool/locks/DB latency | Assess repository bottlenecks | Pool exhaustion, lock waits, timeouts |
| Overdue `PENDING_STOCK` orders | Cross-check **business state** | Publications may be done yet workflow is stuck |

Exact metric names are decided by the application/infrastructure; do not assume table labels are automatic Spring Modulith metrics. Do not use `eventId` or `publicationId` as metric tags with huge cardinality; they belong in **logs and traces**.

### 15.2. Structured Log Example

```text
eventType=OrderPlaced
eventId=bd074a21-08d8-45a1-baa1-3948ac7b229a
aggregateId=4a8e8fa7-aad5-4f62-ac2e-c46a0dd17625
publicationId=P1
targetListener=inventory.ReserveStockWhenOrderPlaced
outcome=RETRYABLE_FAILURE
cause=DATABASE_TIMEOUT
publicationState=INCOMPLETE
```

These fields are **an illustrative telemetry format**, not mandatory repository fields. In particular, "incomplete" status must come from real data or verified observation APIs; never log a guessed value and treat it as database truth.

### 15.3. Runbook for Handling Incomplete Publications

```mermaid
flowchart TD
    A["Detect incomplete publication backlog"] --> B["Identify event, target, age, and error"]
    B --> C{"Could side effect have succeeded?"}
    C -->|Yes or unclear| D["Reconcile business data and idempotency key"]
    C -->|No| E["Classify error / fix root cause"]
    D --> E
    E --> F{"Safe to retry?"}
    F -->|Yes| G["Recover via version-appropriate API/mechanism"]
    F -->|No| H["Investigate, plan migration, or controlled manual handling"]
    G --> I["Verify completion and business outcome"]
    H --> I
```

A real procedure should record who acted, which publications were touched, before/after data, and how many consumers were involved. **Never update completion columns directly with SQL** to "resolve" an incident without proving the business task actually finished; doing so can lose track of unexecuted work.

## 16. Testing the Publication Repository: From Transaction to Crash/Recovery

Good tests must prove both **publication data** and **business behavior**. Unit testing `OrderPlacedListener.on(event)` alone does not prove the repository adapter wrote a publication or that completion markers survive an application restart.

### 16.1. Testing Publication Recording in the Source Transaction

In an integration test with a real datasource, transaction manager, and registry:

1. Start a Spring context with exactly **one repository backend** selected.
2. Invoke the publisher in transaction A, creating a valid `OrderPlaced`.
3. While A is uncommitted, check transaction visibility expectations from an independent connection/transaction if appropriate.
4. Roll back A and verify **no work is treated as committed** for post-commit dispatch.
5. Commit A and verify publications for tracked listeners are durably persisted per the backend.
6. With two listeners, verify status **per target** rather than just total event count.

Do not put `@Transactional` on the test method and expect `AFTER_COMMIT` callbacks by default: Spring Test may roll back at test end. `TransactionTemplate` lets you explicitly control commit/rollback, for example:

```java
// Illustrative snippet showing how to create a real transaction in an integration test.
@Autowired TransactionTemplate transactionTemplate;
@Autowired ApplicationEventPublisher publisher;

@Test
void publicationFollowsSourceCommit() {
    OrderPlaced event = testOrderPlaced();

    transactionTemplate.executeWithoutResult(status -> {
        publisher.publishEvent(event);
        // Let the source transaction complete normally after the lambda.
    });

    // Check publication/side effect using version-appropriate repository
    // or observation API from an independent transaction.
}
```

`testOrderPlaced()` is a project-defined fixture. This snippet **only shows transaction test structure**; running it requires beans, imports, a contract-compliant publisher, and concrete assertions. If a listener runs fast, the publication may already be marked completed before the first check; therefore, to test "incomplete" status, use a test listener that **intentionally fails or pauses under control**, rather than reading an empty unfinished list and concluding "the registry isn't writing."

### 16.2. Testing Transaction Rollback

```java
@Test
void rollbackDoesNotProduceCommittedAfterCommitWork() {
    OrderPlaced event = testOrderPlaced();

    transactionTemplate.executeWithoutResult(status -> {
        publisher.publishEvent(event);
        status.setRollbackOnly();
    });

    // Verify AFTER_COMMIT listener did not execute work for rolled-back source.
    // Check publication state per active backend configuration.
}
```

When publications and source data share a transaction, publication writes must follow rollback. If a test reveals publication records from a rolled-back transaction still exist, inspect the transaction manager, store, or how the publisher emits events.

### 16.3. Testing Technical Errors and Completion

Create a controllable failing transactional listener, e.g., throwing an exception on the first attempt after transaction A commits. Verify:

| Scenario | Expectation |
| --- | --- |
| A commits, listener fails before writing business data | Incomplete publication exists for recovery if tracked by registry |
| A commits, listener succeeds | Target publication is recorded completed per repository policy |
| Two listeners on same event, one fails | Publication status is differentiated per target |
| Replay after error is fixed | Accurate business outcome and publication completes |
| Side effect commits, recording completion fails | Replay does not duplicate the business side effect |
| Consumer re-runs concurrently | Unique constraints/locking preserve invariants |
| Old event payload still in repository | New app version deserializes and routes properly |
| Listener method/class renamed | Recovery of old publications verified or migration exists |

Do not assume "retries run automatically every N seconds." Republication/scheduling config and management APIs depend on the Spring Modulith version; integration tests should exercise the actually supported mechanism rather than writing a custom retry loop that distorts registry semantics.

### 16.4. Testing Asynchronous Processing and Durable Data

With `@ApplicationModuleListener`, wait on a bounded business condition instead of fixed `Thread.sleep(...)`:

```java
// Example with Awaitility, if the project has this dependency.
await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
            assertThat(reservationQueries.countByOrderId(orderId))
                    .isEqualTo(1));
```

`await()` here belongs to Awaitility, not a built-in Spring Modulith API. `reservationQueries` must read **committed database state**, not just a transient Java variable in the listener.

### 16.5. Architecture Tests to Protect Module Boundaries

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void modulesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is an assumed `@SpringBootApplication` class in the root package. `verify()` checks module dependency rules but **does not** prove publication persistence works. Combine architecture tests, transaction tests, recovery tests, and schema compatibility tests.

## 17. Checklist for Selecting and Deploying a Publication Repository

Before putting a repository into production, confirm:

1. **Version:** Spring Boot, Spring Modulith, and starters are compatibly managed; APIs match that version.
2. **Backend:** Exactly one registry persistence implementation (JDBC/JPA or supported equivalent) is selected.
3. **Schema:** Migrations/DDL and indexes match the implementation; startup tested on both clean and upgraded databases.
4. **Transaction:** Does writing publications share the publisher's local transaction when atomicity is required?
5. **Listener targets:** Which listeners does the registry track? Are multiple listeners for one event clearly distinguished?
6. **Serialization:** Can stored payloads still be read after version upgrades? Are old incomplete events tested?
7. **Completion:** Is listener success tied to durable work, not just "dispatched to a thread"?
8. **Retries:** Are unfinished-publication management and resubmission properly configured, and tested with real failures?
9. **Idempotency:** Do consumers have unique business keys/transactions on reprocessing?
10. **Concurrency:** Are multi-instance, executor, connection pool, and concurrent replay behavior controlled?
11. **Observability:** Are incomplete counts/ages, per-target errors, and business metrics monitored?
12. **Retention:** Are completed retention/cleanup, incomplete protection, backups, and access controls in place?
13. **Upgrades:** Is there a plan for old publications when changing packages, event types, listener methods, or storage backends?
14. **Boundary review:** Modules consume public events rather than reading another module's internal repositories or registry tables directly.

## 18. Practice Exercise: From JDBC Repository to Recovery

**Context:** A Spring Modulith application has `order`, `inventory`, and `notification`. `order` saves orders in `PENDING_STOCK` and emits `OrderPlaced` in transaction A. The other two modules use `@ApplicationModuleListener`. The application selects a database-persisted publication repository.

**Tasks:**

1. Draw a diagram connecting `ApplicationEventPublisher`, Event Publication Registry, publication repository, database, both listeners, and transactions A/B.
2. Add a registry persistence backend matching your library version and database. Verify the official schema for that implementation is created via your project's migration/initialization tool.
3. Emit an event when transaction A commits; verify **two publications for two target listeners** can exist, rather than a single global processing flag.
4. Emit an event when transaction A rolls back; explain why no post-commit work should exist for an unpersisted order.
5. Make the `inventory` listener throw a controlled technical error while `notification` succeeds; compare each target's separate publication status.
6. Run the recovery mechanism supported by your Spring Modulith version; fix the error and verify `inventory` completes without causing `notification` to send unwanted extra notifications.
7. Simulate the reservation committing while completion fails to persist; retry and verify only one reservation exists for the business key.
8. Try changing the `OrderPlaced` Java package/class name or listener method on a test branch; analyze why old publications may require compatibility/migration.
9. Simulate a rising incomplete publication count; add alerts for max age, per-listener counts, and connection pool usage.
10. Write an operational runbook for handling an undeserializable "poison" publication, explaining why you must not delete it directly just to clean the table.

### Self-Check Questions

**Question 1.** One event has two listeners. Listener A succeeded, B failed. Can you delete all records for the event?

**Hint:** Do not treat the event as a single shared completion unit. Inspect **per-target publications**, store policies, and B's remaining unfinished obligation.

**Question 2.** With a JDBC publication repository, are all side effects guaranteed to be exactly-once?

**Hint:** No. If a consumer commits and completion is not yet recorded, the same publication can be redelivered. Consumers must be idempotent, and external tasks need deduplication/reconciliation.

**Question 3.** Order database is PostgreSQL, while publications are in a different store with a different transaction manager. Is adding the starter enough to guarantee atomicity?

**Hint:** You cannot assume that. Verify transaction boundaries between both stores and, absent coordination, design an outbox or suitable consistency mechanism.

**Question 4.** A listener is renamed while keeping identical method body. What must be checked before deploy?

**Hint:** Target names/identifiers stored by the repository, old incomplete publications, and migration or replay compatibility with the new version.

**Question 5.** What should you do if incomplete publications drop to 0 yet orders remain stuck in `PENDING_STOCK`?

**Hint:** Reconcile **business outcomes**. Perhaps the listener only logged, swallowed an error, or fulfilled a narrower responsibility; publication completion alone does not prove final business state.

## 19. Remember

- **The publication repository stores the event-delivery trail to each listener**, not business entities and not a message broker.
- Persisting publications requires **clear transaction boundaries**. If atomicity with source data is desired, verify shared resources and the right transaction manager.
- One event can have **multiple independent publications**; `inventory` completing does not mean `notification` also completed.
- **Schema, serialized payloads, and target listener identifiers** are data that must be protected during upgrades or code refactors.
- The registry/repository helps detect incomplete publications, yet **does not guarantee exactly-once side effects**; replay requires consumer idempotency.
- Never delete/edit incomplete data directly to hide errors. You need recovery runbooks, retention, access control, and backlog observability.
- Tests must prove commit/rollback, durable publication storage, listener failure, recovery, duplicate handling, and post-upgrade compatibility.

When you properly understand the publication repository, you can design Spring Modulith modules that exchange application events with reliable processing trails while keeping responsibilities clearly separated between **event-delivery infrastructure** and each module's **business state**.
