# Choosing a Database

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events help Spring Modulith modules communicate via events and reduce direct coupling. When reliable event delivery is required, the application must also persist publication state so it knows which listeners have processed an event, which remain unfinished, and which events need to be redelivered. Therefore, the database choice directly affects consistency, recoverability, and operational cost of event storage.

The most important decision is choosing where to store publications so it aligns with the transaction writing business data. Only afterward should you optimize for throughput, data types, queryability, and operational capabilities.

## 1. Identifying the Exact Data to Store

Two concepts are frequently mentioned together but serve different goals:

- **Spring Modulith's Event Publication Registry** tracks delivery of an application event to each listener. The registry stores pending publications and completion status so the application can detect, observe, and recover incomplete publications.
- **Transactional Outbox** is an architectural pattern that persists the intent to send a message into the database in the same transaction as business data changes. A relay process or Change Data Capture (CDC) mechanism reads the outbox and forwards messages to a broker or external system.

The Event Publication Registry supports event delivery among listeners within a Spring Modulith application. It can act as durable storage for application event processing. However, the registry is not an event store for event sourcing, nor does it automatically turn sending messages to an external broker into an atomic distributed transaction.

Before choosing a database, clarify the exact flow requiring protection:

| Need | Data to store | Key decision question |
|---|---|---|
| Deliver application events to in-app listeners | Publications, receiving listeners, timestamps, and processing status | Which registry implementation is supported by the Spring Modulith version in use? |
| Forward messages to a broker or external service | Outbox records, payloads, relay status, and retry info | Can outbox records be written in the same transaction as business data? |
| Store business history to rebuild state | Event log with its own model and retention policy | Does the application genuinely need event sourcing? |

Do not replace the Event Publication Registry with a custom outbox table if the real requirement is simply tracking listener publications. Conversely, if you need to guarantee outbound messaging intent to an external system, explicitly design an outbox and relay for that flow.

## 2. Prefer a Database Inside the Same Transaction Boundary

If a business operation both updates data and publishes an application event, the publication storage mechanism should join the same local transaction as the business change whenever the chosen architecture and implementation support it.

For example, when confirming an order, the application updates order status and emits **OrderConfirmed**. If the order change commits while the publication is not saved because the two operations use two independent databases, the system can end up with a confirmed order that has no record to recover event delivery.

When business data and publications commit together in one transaction, the result is atomic at that database boundary:

- Transaction commits: both business changes and publications exist together.
- Transaction rolls back: both business changes and publications belonging to that transaction roll back.
- After commit, listeners can process publications synchronously or asynchronously as configured.
- When a listener completes successfully, the registry updates completion status. If processing fails, the incomplete publication can be observed and resent per recovery policy.

This depends on both operations genuinely sharing the same transaction manager and the same transactional resource. Simply sharing a database name or host server is not enough to guarantee atomicity.

If business data lives in one database while the registry or outbox lives in another, two regular transactions cannot automatically commit or roll back as a single unit. In that case, choose an explicit solution:

1. Place the outbox in the database owning the business data and use a relay or CDC to forward messages.
2. Accept eventual consistency and design appropriate reconciliation and compensation mechanisms.
3. Use distributed transactions only when infrastructure, drivers, and business requirements truly demand it, while accepting the operational complexity.

For most modular systems, the first option is easier to control and recover.

## 3. Evaluation Criteria

### 3.1. Transaction Support and Concurrency

Check whether the database satisfies these characteristics:

- Writing business data and publications in the same transaction.
- Providing transaction isolation compatible with how listeners and recovery processes read and update publications.
- Supporting multiple application instances processing concurrently without losing state or mishandling conflicts.
- Providing appropriate locking, conditional updates, or coordination for pending records.
- Recovering after an application process stops abruptly between receiving an event and recording completion.

Do not pick a database solely for raw single-thread write speed. For a publication registry, commit correctness, state updates, and concurrency handling usually matter more than an isolated insert benchmark.

### 3.2. Write, Read, and Backlog Volume

A publication registry typically exhibits several core access patterns: inserting publications when events are emitted, marking completion after listener processing, querying incomplete publications for recovery, and deleting expired records.

Estimate:

- Application events published per second and average listeners per event.
- Listener success rate, retry counts, and backlog size when a downstream system fails.
- Retention period for completed publications.
- Number of application instances reading or updating state concurrently.
- Payload size and table growth rate.

An event with multiple listeners can create multiple publication records. Capacity must therefore be sized by listener deliveries, not merely by emitted events.

### 3.3. Data Types and Queryability

Payloads are usually serialized for storage and reconstructed into events during recovery. The database must store payloads reliably, preserve necessary content, and support querying publications by status, listener, or timestamp.

If using JSON, check JSON storage support, size limits, character encoding, and query capabilities if needed. Avoid choosing a database solely for rich JSON features if the application rarely queries inside payloads.

Prefer small, structurally stable event payloads containing only what listeners need. Usually, pass identifiers along with immutable business attributes rather than serializing entire ORM entities, lazy-loading objects, or large object graphs.

### 3.4. Operations and Data Lifecycle

The chosen database must align with existing operational capabilities:

- Backup, restore, and point-in-time recovery.
- Schema migrations managed alongside the application lifecycle.
- Metrics, logs, and alerts for connections, transactions, locks, storage capacity, and slow queries.
- Access controls allowing the application to read or update only the required tables.
- Clear retention and cleanup policies for completed publications.
- Capacity scaling when backlogs grow or downstream services stay unavailable for extended periods.

When restoring from backups, treat business data and publication state as a coupled set. Restoring them to two different points in time can cause missed or duplicated events.

## 4. Comparing Common Options

| Database | Suitable when | What to check |
|---|---|---|
| PostgreSQL | Primary business data is already in PostgreSQL; relational transactions, flexible indexes, and JSON payload storage are needed | Choose column types and indexes for actual queries; monitor locks, vacuum, storage, and cleanup duration |
| MySQL or MariaDB with InnoDB | System already runs on MySQL/MariaDB and wants publications inside existing transactions | Ensure tables use a transactional engine; inspect isolation, row locks, indexes, and concurrent write load |
| SQL Server or Oracle | Organization has standardized on this relational platform with matching operational capability | Check drivers, transaction manager, payload column types, migrations, and deployment limits |
| MongoDB | Primary business data is stored in MongoDB and the registry implementation is compatible with your Spring Modulith version | Requires proper transaction support, deployment topology supporting transactions, and shared session/transaction boundaries |
| SQLite | Local development, experimentation, or single-process low-write applications | Do not use by default for multi-instance deployments or high concurrent write loads in production |

### PostgreSQL

PostgreSQL is a strong fit when the system already uses PostgreSQL for business data. Relational transactions keep business changes and publications within the same transaction boundary. JSON types can help if payloads are stored as documents, but avoid turning payloads into a dumping ground for all queryable domain data.

Create and maintain indexes based on the queries executed by the registry. For fast-growing tables, monitor table size, index bloat, cleanup runs, and query time for incomplete publications.

### MySQL and MariaDB

If the application already uses MySQL or MariaDB with InnoDB, staying on the existing database is usually sensible. Confirm that all involved tables use a transactional storage engine and appropriate transaction settings.

As publication volume grows, monitor row locks, long-running transactions, deadlocks, and cleanup queries. Avoid running one massive transaction to delete large volumes of completed publications, as that can interfere with active write traffic.

### SQL Server and Oracle

These are suitable choices when they are already the organization's operated data platform. Prioritize compatibility across the Spring Modulith implementation, JDBC driver, transaction manager, and payload storage types. Vendor-specific features can help optimize performance, but keep them bounded inside controlled configuration and migrations so upgrades stay predictable.

### MongoDB

MongoDB can fit when the domain already uses MongoDB and the application can place data writes and publications inside supported transactions. Verify deployment topology, transaction configuration, drivers, and the registry implementation for your exact version.

If business data lives in MongoDB while publications live in an independent relational database, succeeding in the first database does not guarantee the second commits too. The dual-write problem still exists and requires a relay, CDC, or reconciliation design.

### Technologies Not to Treat as Direct Database Replacements

Redis and message brokers like Kafka or RabbitMQ excel at caching, message transport, or storing messages under their own semantics. However, they do not automatically form an atomic transaction with an independent business database. Sending a message successfully followed by a business transaction rollback, or committing the business transaction while message sending fails, are both failure modes that must be handled.

When using a broker as the message destination, record outbound intent in an outbox within the same transaction as business data, then have a relay or CDC forward data to the broker. Consumers still need to handle duplicate messages safely.

## 5. Choosing by Architectural Context

You can follow this decision order:

1. **Domain uses a relational database:** prefer the JDBC implementation supported by your Spring Modulith version and store publications in the same database and transaction boundary as business data.
2. **Domain uses MongoDB:** consider the MongoDB-compatible registry implementation if your version and deployment topology support the required transactions.
3. **Need to send events to a broker:** place an outbox in the database owning the business changes, then use a relay or CDC to forward messages. Spring Modulith's registry and a broker-facing outbox can serve two distinct legs.
4. **Modules use multiple databases:** identify which module owns the source data and where event-emitting intent can be recorded atomically. Avoid creating an extra database just to separate publication tables if doing so breaks transaction boundaries without clear operational gain.
5. **High throughput:** measure workload and tune indexes, batched cleanup, retention, connection pools, and queries before migrating to another store.

When comparing two databases, use the exact same workload: identical event rate, listener count, payloads, instance count, and retry rate. Measure commit latency, state-update latency, time to query incomplete publications, lock contention, and storage growth rate. A benchmark measuring only raw inserts does not reflect production behavior.

## 6. Designing Payloads for Long-Term Storage

A good database cannot compensate for brittle payloads. Stored events can outlive a single application release. Therefore:

- Use immutable event DTOs or records; never store ORM entities or session-bound objects directly.
- Include a stable event identifier if deduplication is needed at listeners or consumers.
- Put only the data listeners truly need in the payload; if fresh state is required, listeners can fetch it by ID from the owning module.
- Have a compatibility strategy when renaming classes, packages, fields, or data types.
- Consider adding an event schema version if payloads may persist across deployments.
- Never place secrets, credentials, or unnecessary sensitive data inside payloads.
- Maintain readability of old publications for as long as they remain eligible for recovery.

Example of a compact event carrying enough data for a listener to identify its work:

```java
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt,
    int schemaVersion
) {}
```

Example of a publisher updating domain state and emitting an event in the same business flow:

```java
@Service
class ConfirmOrder {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    ConfirmOrder(OrderRepository orders, ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.confirm();

        events.publishEvent(new OrderConfirmed(
            UUID.randomUUID(),
            orderId,
            Instant.now(),
            1
        ));
    }
}
```

The snippet illustrates business boundaries and event publishing. For durable recovery, the application must still configure a compatible Event Publication Registry and ensure the registry participates in the right transaction boundary. Simply calling **publishEvent** does not automatically guarantee durable event storage.

## 7. Indexing, Retention, and Recovery

For either the registry or a custom outbox, operational queries usually target incomplete publications, publications by listener, and old records awaiting cleanup. Indexes must reflect those queries.

A custom outbox might include attributes such as event identifier, event type, payload, creation timestamp, sent timestamp, attempt count, and last error. This is only an illustrative model for a custom outbox; do not arbitrarily add columns or alter internal schemas managed by Spring Modulith.

Operational principles:

- Set separate retention policies for completed versus incomplete publications.
- Never delete failing publications just to save space; distinguish transient errors, data errors, and configuration errors.
- Limit cleanup batch sizes to avoid long transactions and extended locks.
- Monitor the age of incomplete publications, not just their count.
- Maintain controlled resubmission or manual remediation workflows for persistently failing publications.
- Verify payload compatibility before deploying new application versions.
- Test recovery after stopping the application at different points in the processing lifecycle.

A listener may execute more than once. For example, a listener may perform a side effect, then crash before the registry records completion; during recovery, the same publication may be redelivered. Thus, listeners must be idempotent: repeated processing of the same event must not produce unintended business side effects. For database side effects, record processed events using a unique key inside the same transaction as business updates. For external APIs, pass an idempotency key if supported by the target service.

## 8. Storage and Recovery Flow Diagram

```mermaid
flowchart TD
    A[Business operation] --> B[Transaction updates data]
    B --> C[Publish application event]
    C --> D[Event Publication Registry records publication]
    D --> E{Transaction commits?}
    E -- No --> F[Roll back data and publication]
    E -- Yes --> G[Listener processes event]
    G --> H{Processing succeeds?}
    H -- Yes --> I[Mark publication completed]
    H -- No --> J[Keep publication incomplete]
    J --> K[Observe and resubmit per policy]
    K --> G
```

The diagram illustrates the conceptual flow when the registry participates in the appropriate transaction. Listener execution timing and whether listeners run synchronously or asynchronously depend on application configuration. For a custom outbox sending to a broker, replace the listener in the diagram with a relay/CDC and broker delivery state; downstream consumers still need to support duplicate handling.

## 9. Observability and Pre-Production Testing

The chosen database is only truly suitable when the operations team can spot stuck publications and recover safely. Monitor at a minimum:

| Metric | Meaning |
|---|---|
| Incomplete publication count | Detects growing backlogs |
| Age of oldest publication | Detects stalled listeners or prolonged failures |
| Resubmission rate and count | Distinguishes transient failures from recurring failures |
| Processing time per listener | Identifies slow listeners or downstream bottlenecks |
| Failure rate by event type/listener | Isolates data or logic errors |
| Table and index size | Forecasts storage and cleanup capacity needs |
| Lock waits, deadlocks, and commit latency | Detects when the database becomes a bottleneck |

Before going to production, test these scenarios: business transaction rollback; application stop after commit; listener throwing exceptions; multiple active instances; old payloads read by a new version; publication redelivery; temporary database disconnect; and cleanup running under system load.

Do not log entire payloads just for observability. Use event ID, listener ID, correlation ID, event type, and processing timestamps to link logs, traces, and metrics without exposing business data.

## 10. Conclusion on Database Selection

With Spring Modulith Application Events, start with the database that owns your business data and verify the registry implementation compatible with your application's Spring Modulith version. If publications can be written in the same transaction as business changes, that is usually the simplest and most reliable option.

Consider a separate database only for concrete operational or load reasons, and explicitly design dual-write handling and recovery when doing so. If the goal is forwarding messages to a broker, place a transactional outbox in the database owning the source data and use a relay or CDC. Whether choosing PostgreSQL, MySQL, SQL Server, Oracle, or MongoDB, the system still needs version-compatible payloads, idempotent listeners, controlled retention, and metrics for incomplete publications.
