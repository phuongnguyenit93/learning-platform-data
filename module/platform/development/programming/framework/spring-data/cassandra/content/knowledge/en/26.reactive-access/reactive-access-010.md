# LWT, Batches, and Atomicity Scope in Reactive Chains with Spring Data Cassandra

## 1. Is a Mono chain a transaction?

A Spring Boot service using **Spring Data Cassandra** receives an order payment command. A developer writes a reactive chain:

~~~java
return orderService.markPaid(orderId)
    .then(eventService.appendPaidEvent(orderId))
    .then(notificationService.notifyCustomer(orderId));
~~~

The three operations are **sequenced in a reactive chain**, yet that **does not** cause Cassandra to commit or roll back all three together. If the first step writes successfully and the second fails, the order status may be `PAID` while the events table has no `OrderPaid` row. If the user closes their browser mid-flight and the subscription cancels, previously sent operations **are not automatically undone** either.

This is the misconception addressed in the **Reactive Access** chapter of the **SPRING_DATA_CASSANDRA** module: **Reactor orchestrates asynchronous flows; CQL/LWT/batches define data guarantees inside Cassandra.** A fluent chain never expands the database's atomicity boundary.

In this lesson, we distinguish:

- **`Mono`/`Flux` and subscriptions:** when queries execute, how steps chain, and how errors flow.
- **Lightweight transactions (LWT):** conditional mutations evaluated against current state, returning `[applied]`.
- **CQL batches:** grouping mutations under specific batch semantics; **not equivalent to multi-partition ACID transactions**.
- **Multi-step workflows:** multiple CQL statements, tables, events, and notifications—requiring idempotency, retries, and reconciliation.
- **Atomicity, isolation, ordering, durability, consistency:** distinct properties that cannot be inferred merely from reactive API names.

**Learning objectives:**

1. Build a reactive gateway bridging Cassandra Java Driver 4.x and Reactor without blocking I/O threads.
2. Read LWT's `AsyncResultSet.wasApplied()` rather than treating `Mono` completion alone as mutation success.
3. Compare `LOGGED`, `UNLOGGED`, and conditional batches across partitions, atomicity, isolation, and cost.
4. Understand why `flatMap`, `then`, `concatMap`, `zip`, or `@Transactional` do not turn multiple CQL requests into a Cassandra transaction.
5. Properly handle timeouts, cancellation, resubscription, retries, command IDs, denormalized tables, and projection eventual consistency.
6. Test concurrent writers, mid-chain failures, and cancellation behavior on real Cassandra environments.

## 2. First: what does "atomic" mean here?

The following concepts are often conflated:

| Concept | Question to answer | Example |
| --- | --- | --- |
| **Atomicity** | Within what scope does a set of mutations succeed/fail as one unit? | An eligible batch guarantees atomicity within the scope Cassandra supports |
| **Isolation** | Can another request observe partial intermediate state? | Multi-partition batches do not provide SQL-style read isolation |
| **Conditional atomicity / CAS** | Write only if current data matches a precondition? | `UPDATE ... IF version = ?` |
| **Ordering** | Which step starts after which? | `then(...)` starts the next step after the prior publisher finishes |
| **Durability / acknowledgment** | How many replicas acknowledged per the requested threshold? | `LOCAL_QUORUM` write |
| **Eventual consistency** | Do replicas or projection tables converge asynchronously after writing? | A list table may lag behind the primary state table |

Saying "I used `concatMap` so all writes are atomic" confuses **Java-side ordering** with **database atomicity**. Similarly, a `LOGGED BATCH` applies mutations per Cassandra's batchlog rules; it **does not lock out concurrent application reads**.

### 2.1. Four distinct boundaries

~~~mermaid
flowchart TB
    A[HTTP request / Reactive subscription] --> B[Mono or Flux chain]
    B --> C[CQL statement 1]
    B --> D[CQL statement 2]
    C --> E[Target partition / replicas]
    D --> F[Target partition / replicas]
    G[LWT or BATCH] -. Guarantees within valid CQL scope .-> E
    G -. Does not auto-extend across all side effects .-> F
~~~

Four boundaries exist:

1. **A single CQL statement** executed by Cassandra under that statement's guarantees.
2. **A conditional mutation / LWT** decided against a condition on an eligible key.
3. **A CQL batch** grouping mutations processed under logged, unlogged, or conditional rules.
4. **A reactive workflow** spanning multiple statements, databases, or external APIs; Reactor creates no overarching transaction.

During design, explicitly document **where each business invariant lives** before picking LWT or batches.

## 3. Schema: two tables and two query paths

Suppose a service has two access patterns: look up order state by ID and read an order's event history:

~~~sql
-- Keyspace app_ks must be pre-created with topology-appropriate replication.
CREATE TABLE app_ks.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    state text,
    version bigint,
    last_command_id uuid,
    updated_at timestamp
);

CREATE TABLE app_ks.order_events_by_order (
    order_id uuid,
    event_no bigint,
    event_id uuid,
    event_type text,
    occurred_at timestamp,
    payload text,
    PRIMARY KEY ((order_id), event_no)
) WITH CLUSTERING ORDER BY (event_no ASC);
~~~

| Table | Partition key | Clustering key | Read path |
| --- | --- | --- | --- |
| `orders_by_id` | `order_id` | None | `SELECT ... WHERE order_id = ?` |
| `order_events_by_order` | `order_id` | `event_no` | `WHERE order_id = ? AND event_no >= ?` |

Both tables share `order_id`, yet they remain **two separate tables with independent data, partitions, and mutations**. Never assume they update together automatically just because their partition keys share the same type and value.

A timeline query following clustering order:

~~~sql
SELECT event_no, event_id, event_type, occurred_at
FROM app_ks.order_events_by_order
WHERE order_id = ? AND event_no >= ?
LIMIT 100;
~~~

**Query-first design remains foundational:** LWTs, batches, and Reactor cannot turn a missing-partition-key query into an efficient read or allow arbitrary `ORDER BY` on regular columns.

## 4. ReactiveCassandraRepository for standard CRUD

Spring Data Cassandra provides reactive repositories for entity-mapped reads and writes. Example:

~~~java
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderRow {
    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("state")
    private String state;

    @Column("version")
    private Long version;

    @Column("last_command_id")
    private UUID lastCommandId;

    @Column("updated_at")
    private Instant updatedAt;

    protected OrderRow() {}

    public UUID getOrderId() { return orderId; }
    public String getState() { return state; }
    public Long getVersion() { return version; }
    public UUID getLastCommandId() { return lastCommandId; }
    public Instant getUpdatedAt() { return updatedAt; }
}
~~~

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;

public interface ReactiveOrderRepository
        extends ReactiveCassandraRepository<OrderRow, UUID> {
}
~~~

In compatible versions, the repository provides `Mono<OrderRow> findById(UUID)`, `Mono<OrderRow> save(OrderRow)`, and other reactive methods.

Keep distinct:

- `Mono<OrderRow>` **does not mean** Cassandra checked a version condition.
- Standard `save(...)` typically acts as an **upsert**.
- A field named `version` **does not automatically** enable LWT. Some Spring Data Cassandra versions support optimistic locking via `@Version`, but you must verify exact contracts for new vs. existing entities, return types, and exceptions in your version.
- Reactive repositories do not combine multiple `save`, `delete`, and `findById` calls into one distributed transaction.

When the core requirement is **exact CAS outcomes** or **explicit CQL batch semantics**, add a gateway built on the async Java Driver wrapped in Reactor.

## 5. Java Driver 4.x + Reactor: building a subscription-driven Mono

Cassandra Java Driver 4.x provides `CqlSession.executeAsync(...)`, returning `CompletionStage<AsyncResultSet>`. Reactor adapts it into a `Mono` without calling `get()` or `join()`.

Example LWT creating an order if absent:

~~~sql
INSERT INTO app_ks.orders_by_id
    (order_id, customer_id, state, version, last_command_id, updated_at)
VALUES (?, ?, 'CREATED', 1, ?, ?)
IF NOT EXISTS;
~~~

Gateway:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;
import reactor.core.publisher.Mono;

public final class ReactiveOrderCasGateway {
    private final CqlSession session;
    private final PreparedStatement createIfAbsent;
    private final PreparedStatement payIfVersion;

    public ReactiveOrderCasGateway(CqlSession session) {
        this.session = Objects.requireNonNull(session);
        this.createIfAbsent = session.prepare(
            "INSERT INTO app_ks.orders_by_id " +
            "(order_id, customer_id, state, version, " +
            "last_command_id, updated_at) " +
            "VALUES (?, ?, 'CREATED', 1, ?, ?) IF NOT EXISTS"
        );
        this.payIfVersion = session.prepare(
            "UPDATE app_ks.orders_by_id " +
            "SET state = 'PAID', version = ?, " +
            "last_command_id = ?, updated_at = ? " +
            "WHERE order_id = ? " +
            "IF version = ? AND state = 'CREATED'"
        );
    }

    public Mono<Boolean> createIfAbsent(
            UUID orderId, UUID customerId,
            UUID commandId, Instant now) {
        return Mono.defer(() -> {
            BoundStatement bound = createIfAbsent.bind(
                    orderId, customerId, commandId, now)
                .setConsistencyLevel(
                    DefaultConsistencyLevel.LOCAL_QUORUM)
                .setSerialConsistencyLevel(
                    DefaultConsistencyLevel.LOCAL_SERIAL);

            return Mono.fromCompletionStage(
                    () -> session.executeAsync(bound))
                .map(AsyncResultSet::wasApplied);
        });
    }

    public Mono<Boolean> payIfUnchanged(
            UUID orderId, long expectedVersion,
            UUID commandId, Instant now) {
        return Mono.defer(() -> {
            if (expectedVersion == Long.MAX_VALUE) {
                return Mono.error(new IllegalArgumentException(
                    "Version overflow"));
            }
            BoundStatement bound = payIfVersion.bind(
                    expectedVersion + 1, commandId, now,
                    orderId, expectedVersion)
                .setConsistencyLevel(
                    DefaultConsistencyLevel.LOCAL_QUORUM)
                .setSerialConsistencyLevel(
                    DefaultConsistencyLevel.LOCAL_SERIAL);

            return Mono.fromCompletionStage(
                    () -> session.executeAsync(bound))
                .map(AsyncResultSet::wasApplied);
        });
    }
}
~~~

**Accurate breakdown:**

1. `CqlSession` and `PreparedStatement` are **long-lived**, typically Spring beans; never create/close sessions per request.
2. `Mono.defer(...)` postpones **binding the statement and sending the request** until subscription.
3. `Mono.fromCompletionStage(...)` receives async results without blocking threads via `Future.get()`.
4. `AsyncResultSet.wasApplied()` separates **LWT applied** from **condition unmet**.
5. `setConsistencyLevel(...)` and `setSerialConsistencyLevel(...)` configure regular and serial CL for the statement; illustrative defaults **must be evaluated against your topology**, especially multi-DC.
6. If `executeAsync(...)` fails or times out, the publisher emits **`onError`**, never returning `false`.

**Assumptions:** code uses Reactor supporting `Mono.fromCompletionStage(Supplier)`, Java Driver 4.x, pre-created schema, and properly configured session/driver. Verify exact APIs against your project's Spring Boot, Spring Data Cassandra, and Reactor versions.

### 5.1. One subscription equals one execution

~~~java
Mono<Boolean> operation =
    gateway.createIfAbsent(orderId, customerId, commandId, now);

// Each new subscribe can send a new conditional write.
// Conceptual example; avoid manual subscribe() inside services:
~~~

`Mono` above is a **cold publisher** because of `defer`. On **retry**, **repeat**, or **two independent subscribers**, the logic can run multiple times. A second LWT returning `false` does not prove the first failed; the first attempt may have created the row while its response was lost.

Never call `subscribe()` inside a service for "background execution" and immediately return `Mono.just(success)`: that drops error/cancellation propagation and detaches HTTP responses from Cassandra outcomes.

## 6. LWT outcomes: true, false, and onError are three distinct branches

For `INSERT ... IF NOT EXISTS`:

| Publisher signal | CQL result | Usable business meaning |
| --- | --- | --- |
| `onNext(true)` then `onComplete` | `[applied] = true` | Row created |
| `onNext(false)` then `onComplete` | `[applied] = false` | Row already existed; may need to separate conflict from idempotent replay |
| `onError(timeout)` | No valid outcome flag | Write state may be unknown |
| `onError(invalid query)` | Schema/CQL error | Code/deployment bug, not contention |
| Subscription cancelled | Consumer stopped waiting | Does not prove request did not commit |

When returning `Mono<Boolean>`, **`false` is still an emitted value**—it **is not `Mono.empty()`**.

**Wrong:**

~~~java
return gateway.createIfAbsent(orderId, customerId, commandId, now)
    .filter(Boolean::booleanValue)
    .switchIfEmpty(Mono.error(
        new IllegalStateException("Database returned no result")));
~~~

This erases the "condition unmet" meaning by turning `false` into empty and then into a bogus technical error.

**Better direction:**

~~~java
return gateway.createIfAbsent(orderId, customerId, commandId, now)
    .map(applied -> applied
        ? CreateOrderOutcome.CREATED
        : CreateOrderOutcome.ALREADY_EXISTS);
~~~

`CreateOrderOutcome` is a service-defined business enum. For timeouts, use a dedicated error branch and reconciliation policy—never `onErrorReturn(false)`.

### 6.1. Do not rely on row counts/columns like a SELECT

Conditional mutations carry an `[applied]` flag. In Java Driver 4.x, `AsyncResultSet.wasApplied()` directly exposes this semantic. Extra columns returned when a condition fails can vary by CQL/version; never assume `currentPage().iterator().next()` always acts like a full entity containing `version`, `state`, and `customer_id`.

To explain a conflict to a client, **re-read** the current row by partition key; remember the readback is a separate operation and might see a newer state written by another writer.

## 7. LWT does not rely on a client-side read-then-write chain

Reactive anti-pattern:

~~~java
return repository.findById(orderId)
    .flatMap(order -> {
        if (!"CREATED".equals(order.getState())) {
            return Mono.error(new IllegalStateException("Not creatable"));
        }
        // Despite the Java check, this save can still overwrite
        // an update just committed by another instance.
        return repository.save(order);
    });
~~~

The flaw is not `flatMap`, it is the **gap between the read and the write**. Another request can mutate state right after the service checks it.

A CQL statement enforcing the condition inside Cassandra:

~~~sql
UPDATE app_ks.orders_by_id
SET state = 'PAID', version = ?, updated_at = ?
WHERE order_id = ?
IF version = ? AND state = 'CREATED';
~~~

This is **CAS / optimistic concurrency**. LWT incurs extra Paxos overhead, yet enforces "pay only if status and version still match" on the target row.

**Note:** some Spring Data Cassandra versions support `@Version` optimistic locking on entities. When using it, verify that the write path executes conditional writes properly, which exception it emits, and how reactive repositories behave. Never assume a field named `version` or a `Mono<OrderRow>` automatically grants CAS.

## 8. What is a CQL batch and how does it differ from LWT?

CQL `BATCH` groups multiple mutations into one batch statement. Example inserting two events in **the same `order_id` partition**:

~~~sql
BEGIN BATCH
    INSERT INTO app_ks.order_events_by_order
        (order_id, event_no, event_id, event_type, occurred_at)
    VALUES (?, ?, ?, 'OrderCreated', ?);

    INSERT INTO app_ks.order_events_by_order
        (order_id, event_no, event_id, event_type, occurred_at)
    VALUES (?, ?, ?, 'PaymentRequested', ?);
APPLY BATCH;
~~~

A batch does not automatically check "insert only if event does not exist"; regular `INSERT`s inside still have **upsert** semantics on matching keys. **LWT** adds an `IF` decision evaluated against existing data.

| Property | Regular write | Unconditional batch | Conditional write / LWT |
| --- | --- | --- | --- |
| Checks `IF version = ?` at commit | No | Not inherently | **Yes** |
| Explicitly groups multiple mutations | No | **Yes** | Conditional batches allowed within CQL rules |
| Uses extra Paxos for CAS | No | Not merely by being a batch | **Yes** |
| RDBMS-style multi-table/partition ACID isolation | No | **No** | **No** |
| Can hit timeouts with unknown outcomes | Yes | Yes | Yes |
| Guarantees HTTP/email side effects | No | No | No |

**Do not** use batches as a general throughput trick for thousands of mutations across many partitions. In Cassandra, distributed unconditional writes perform well when sent individually with bounded concurrency; batches should stem from a **specific atomicity requirement**, especially within a single partition.

## 9. LOGGED, UNLOGGED, and COUNTER batches

### 9.1. LOGGED batch

`BEGIN LOGGED BATCH` (or default logged batch depending on syntax/version) uses a **batchlog** to ensure multi-partition batch mutations are eventually applied within Cassandra's supported guarantees. If the coordinator fails mid-batch, the batchlog **replays** the remaining mutations.

~~~sql
BEGIN LOGGED BATCH
    INSERT INTO app_ks.orders_by_id
        (order_id, state, version)
    VALUES (?, 'CREATED', 1);

    INSERT INTO app_ks.order_events_by_order
        (order_id, event_no, event_id, event_type)
    VALUES (?, 1, ?, 'OrderCreated');
APPLY BATCH;
~~~

This example touches **two tables/partitions**. A logged batch provides Cassandra batch atomicity, yet **does not provide isolation**: another reader can observe the mutation in one table before the mutation in the other becomes visible. No transactional snapshot blocks concurrent reads across tables.

Essential points:

- The batchlog is a **batch mutation recovery mechanism**, not a distributed transaction lock spanning all tables.
- "Atomic" must not be interpreted as "every read at every CL and DC sees all mutations simultaneously."
- On client timeout, the batch may still be applying or scheduled for replay. **Never assume it did not commit** solely from a timeout.
- Multi-partition batches and batchlogs add network, CPU, and latency overhead; never use them for general bulk imports.

### 9.2. UNLOGGED batch

`BEGIN UNLOGGED BATCH` skips the batchlog for multi-partition recovery.

~~~sql
BEGIN UNLOGGED BATCH
    INSERT INTO app_ks.order_events_by_order
        (order_id, event_no, event_id, event_type)
    VALUES (?, 1, ?, 'OrderCreated');

    INSERT INTO app_ks.order_events_by_order
        (order_id, event_no, event_id, event_type)
    VALUES (?, 2, ?, 'PaymentRequested');
APPLY BATCH;
~~~

Both mutations share the same `order_id`—the same **logical partition of the same table**; this is an appropriate case for a single-partition batch. Conversely, **multi-partition UNLOGGED batches lack the all-or-none recovery guarantee of logged batches**.

Within a single partition, Cassandra provides stronger atomicity/visibility rules for batches, yet you still must not infer multi-read/multi-write RDBMS transactions with full isolation and rollback.

### 9.3. COUNTER batch

Counters have a dedicated batch type and syntax:

~~~sql
BEGIN COUNTER BATCH
    UPDATE app_ks.counter_table
    SET total = total + 1
    WHERE id = ?;
APPLY BATCH;
~~~

This is a **conceptual CQL template**; `counter_table` must follow CQL counter table rules (no mixing arbitrary regular columns). Never use counter batches to substitute for logged/unlogged batches of non-counter columns. Counters also have strict retry/idempotency limitations and cannot imply "exactly once" when clients time out.

## 10. Partition scope is a critical design boundary

A common misconception:

~~~text
orders_by_id:            partition key = order_id X
order_events_by_order:   partition key = order_id X
~~~

The two key values are **equal**, yet they belong to **two different tables**. Never claim "same order ID so any conditional batch across both tables must be a single-partition LWT." Conditional CQL enforces strict **partition and statement** constraints verified by Cassandra.

Core principles:

1. A batch with **all mutations in one partition of one table** is the easiest to reason about.
2. Multi-partition **LOGGED** batches offer batchlog recovery atomicity, yet **no SQL isolation** and carry extra overhead.
3. Multi-partition **UNLOGGED** batches lack logged-batch recovery atomicity.
4. **Conditional batches** must obey CQL/LWT restrictions, specifically requiring conditions/mutations to target **the same partition per your Cassandra version's rules**; never treat them as arbitrary multi-partition CAS transactions.
5. **External effects** like HTTP requests, message brokers, and emails cannot live inside a CQL batch.

**Design rule:** if your requirements demand an `IF` on a row in table A while keeping table B, queue C, and email D atomic together, treat it as a **distributed workflow**, not something solvable with a batch.

## 11. Conditional batches: preconditions governing a group of mutations

Where supported, a conditional batch can apply one or more `IF` conditions across mutations in **an eligible single partition**. This example models two steps of a workflow inside the **same `order_steps_by_order` table**, illustrating state validation before mutating a group of rows:

~~~sql
CREATE TABLE app_ks.order_steps_by_order (
    order_id uuid,
    step_no int,
    state text,
    version bigint,
    PRIMARY KEY ((order_id), step_no)
);
~~~

Template expressing intent:

~~~sql
BEGIN BATCH
    UPDATE app_ks.order_steps_by_order
    SET state = 'DONE', version = 2
    WHERE order_id = ? AND step_no = 1
    IF version = 1;

    UPDATE app_ks.order_steps_by_order
    SET state = 'READY', version = 2
    WHERE order_id = ? AND step_no = 2
    IF version = 1;
APPLY BATCH;
~~~

**Test this in a compatible Cassandra environment.** Both `order_id` markers must bind **the exact same value**, and both rows must already have `version = 1`. Verify conditional-batch syntax and support in your **target Cassandra version**; if the server rejects a CQL combination, never "fix" it by scattering mutations across partitions or dropping conditions.

The point of a valid conditional batch is **putting the preconditions and mutation group into one CQL decision**, rather than writing:

~~~java
// Not equivalent to atomic CAS:
return checkVersion(orderId)
    .flatMap(valid -> valid
        ? updateFirstStep(orderId).then(updateSecondStep(orderId))
        : Mono.empty());
~~~

In that reactive snippet, the steps remain **two independent requests**. Another writer can change state right after `checkVersion` or between the two updates.

### 11.1. [applied] on a conditional batch

With a valid conditional batch, the client must inspect **the batch's conditional outcome**; if any condition fails, the conditional mutation group does not apply per Cassandra semantics.

Use `wasApplied()` when the driver returns an LWT result. Never treat `Mono<Void>` completing without throwing an exception as proof the conditions succeeded. Conversely, `false` is a **conflict/conditional result**, not a timeout.

Verify CQL configuration, partition constraints, mixing conditional/regular statements, and returned metadata on your **exact Cassandra version**. Never assume conditional-batch examples behave identically across every version.

## 12. Building batches via Java Driver and wrapping in Mono

Java Driver 4.x supports `BatchStatement` with prepared `BoundStatement`s. Example batching **two events in one partition**:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.util.UUID;
import reactor.core.publisher.Mono;

public final class ReactiveEventBatchGateway {
    private final CqlSession session;
    private final PreparedStatement insertEvent;

    public ReactiveEventBatchGateway(CqlSession session) {
        this.session = session;
        this.insertEvent = session.prepare(
            "INSERT INTO app_ks.order_events_by_order " +
            "(order_id, event_no, event_id, event_type) " +
            "VALUES (?, ?, ?, ?)"
        );
    }

    public Mono<Void> appendInitialEvents(
            UUID orderId, UUID createdEventId,
            UUID requestedEventId) {
        return Mono.defer(() -> {
            BatchStatement batch = BatchStatement
                .builder(DefaultBatchType.UNLOGGED)
                .addStatement(insertEvent.bind(
                    orderId, 1L, createdEventId, "OrderCreated"))
                .addStatement(insertEvent.bind(
                    orderId, 2L, requestedEventId, "PaymentRequested"))
                .setConsistencyLevel(
                    DefaultConsistencyLevel.LOCAL_QUORUM)
                .build();

            return Mono.fromCompletionStage(
                    () -> session.executeAsync(batch))
                .then();
        });
    }
}
~~~

Here, **both mutations belong to the same table and same `order_id` partition**. The batch has no `IF`, so this snippet **does not prevent overwriting `event_no=1/2`** on retry or when another writer uses the same keys.

**Technical notes:**

- `BatchStatement.builder(DefaultBatchType.UNLOGGED)` is a Java Driver 4.x API; verify against your version.
- `Mono.defer(...)` ensures each subscription builds a fresh batch without sharing bound statements across requests.
- `Mono.fromCompletionStage(() -> session.executeAsync(batch))` executes asynchronously.
- `then()` discards the result payload and returns `Mono<Void>`, **appropriate only when no business `[applied]` flag is needed**.
- Unconditional batches have no false CAS flag to branch on; for **conditional batches**, never discard the result with `then()` without checking `wasApplied()`.
- Event IDs must be **deterministic per command** if idempotent retries are required; generating fresh UUIDs per subscription causes duplicates under different keys.

**Note:** batches send one combined statement, yet **are not faster than individual async writes** across all workloads. Measure latency and contention before optimizing.

## 13. A two-step Mono is not equivalent to a CQL batch

Compare three patterns:

~~~java
// A: Two independent requests executed sequentially.
return gateway.updateOrder(orderId)
    .then(gateway.insertEvent(orderId));

// B: Two independent requests that may start side by side.
return Mono.when(
    gateway.updateOrder(orderId),
    gateway.insertEvent(orderId)
);

// C: One pre-built CQL batch request.
return gateway.executeCqlBatch(orderId);
~~~

This is structural pseudocode assuming gateway methods exist. The differences:

| Approach | Client orchestration | Data guarantees |
| --- | --- | --- |
| A: `then` | Step B subscribes after A completes | Does not roll back A if B fails |
| B: `Mono.when` | Sources may run concurrently | Not atomic; if one fails, the other may already have written |
| C: single CQL batch | One batch sent to Cassandra | Batch semantics by type and scope; no multi-partition isolation |

**When A emits `onComplete`:** the first operation already finished per publisher semantics—it is not an "open transaction" shared with step B. **When B fails:** there is no automatic reactive rollback for A.

### 13.1. zip is not a transactional lock

~~~java
Mono.zip(
    orderRepository.findById(orderId),
    inventoryRepository.findById(itemId)
).flatMap(tuple -> validateAndWrite(tuple));
~~~

`Mono.zip` joins two async results **without providing snapshot isolation** between the two reads. Either record can be modified by another writer immediately afterward. To protect order placement against inventory, enforce invariants on the proper key, LWT on the source of truth, or a reservation workflow—never rely on `zip`.

### 13.2. concatMap only orders within one subscription

~~~java
return Flux.fromIterable(commands)
    .concatMap(command -> gateway.handle(command))
    .then();
~~~

`concatMap` preserves processing order within **this single `Flux` subscription**, avoiding parallel commands from one source. However, two application instances or two separate subscriptions **can still race** on the same partition.

If global ordering per order is required, use a **single-writer aggregate routing mechanism** or **CAS/versioning**, never treating `concatMap` as a cluster-wide lock.

## 14. Reactive transaction abstractions do not create Cassandra transactions

In the Spring ecosystem, `@Transactional` and `TransactionalOperator` only apply when a **compatible transaction manager** and transactional resource manager exist. Cassandra does not offer standard relational multi-table/multi-partition ACID transactions.

Never assume:

~~~java
@Transactional
public Mono<Void> pay(UUID orderId) {
    return updateOrder(orderId)
        .then(appendEvent(orderId))
        .then(sendEmail(orderId));
}
~~~

automatically rolls back all three steps together. No transaction manager puts an email inside a Cassandra commit, and Spring Data Cassandra reactive operations do not participate in a general Cassandra transaction.

**Sound assessment checklist:**

1. Which step can be expressed as **one conditional CQL statement** on an appropriate key?
2. Which mutations truly belong in **one valid CQL batch**, and with which semantics?
3. Which steps fall **outside the atomic boundary**? Design retries, idempotency, and reconciliation.
4. Does your Spring stack explicitly support an applicable transaction mechanism? If not, **never claim multi-step rollback** just because of an annotation.

## 15. Distinguishing "error result" from "partial write"

A reactive chain can fail at multiple points:

~~~text
payWithCas(...)
    |
    +-- applied = false  -> business conflict
    |
    +-- applied = true   -> continue to appendEvent(...)
                                 |
                                 +-- success -> workflow complete
                                 |
                                 +-- timeout/error -> event state unknown,
                                                     prior CAS already applied
~~~

This illustrates a workflow of **two separate statements**, not a conditional batch.

Simple implementation:

~~~java
public Mono<PaymentOutcome> pay(
        UUID orderId, long expectedVersion,
        UUID commandId, Instant now) {
    return casGateway.payIfUnchanged(
            orderId, expectedVersion, commandId, now)
        .flatMap(applied -> {
            if (!applied) {
                return Mono.just(PaymentOutcome.CONFLICT);
            }
            return eventGateway.appendPaidEvent(
                    orderId, commandId, now)
                .thenReturn(PaymentOutcome.ACCEPTED);
        });
}
~~~

This assumes `PaymentOutcome`, `casGateway`, and `eventGateway` exist, with a stable event/command ID. **If `appendPaidEvent` fails**, the method emits `onError` while **the order state may already be `PAID`**. Never collapse all failures into `FAILED_NO_CHANGES`, because that misrepresents reality.

**This is why you must separate:**

- **Committed source of truth:** where the real business decision happens.
- **Downstream projections/events:** follow-up updates that may lag or fail.
- **Client-facing outcome:** never report "nothing happened" just because the final step failed.

## 16. Designing the source of truth and recovery workflows

### 16.1. Snapshot as source of truth

If `orders_by_id` is the source of truth:

1. LWT updates version/state in the primary table.
2. After `[applied] = true`, emit a **durable sync handoff** for timeline tables or external systems.
3. If secondary table writes fail, a **reconciliation worker** or outbox/handoff retries them.
4. Every downstream step must be idempotent by `commandId`/`eventId`.

A `flatMap` chaining two commands does not create a **durable handoff**. If the process dies right after the LWT, reactive code never dispatches the second command; your design must detect and recover from this.

### 16.2. Event stream as source of truth

Under event sourcing, an **ordered event log with safe append mechanics** serves as the command commit point. Snapshots and lookup tables are projections rebuilt from events.

~~~mermaid
flowchart LR
    A[Command with stable ID] --> B[Validate state/version]
    B --> C[Commit event via safe CAS/sequence]
    C --> D[Event stream: source of truth]
    D --> E[Projector orders_by_id]
    D --> F[Projector timeline/search]
    E --> G[Snapshot read API may lag]
~~~

However:

- Plain `INSERT` into an event table does not enforce **sequence ordering** or business validation.
- Reading `MAX(event_no) + 1` then writing unconditionally has race conditions.
- `IF NOT EXISTS` on `(order_id, event_no)` protects **that sequence slot**, not global event ID uniqueness across all slots.
- Projectors must handle duplicates, replays, and accurate checkpointing.
- Read-after-write on projections can still lag even if snapshot reads use `LOCAL_QUORUM`.

**Takeaway:** event sourcing is an architecture with a defined source of truth and commit protocol, not just renaming a batch table.

## 17. Timeouts and retries: state may be indeterminate

When calling:

~~~java
return Mono.fromCompletionStage(
    () -> session.executeAsync(conditionalStatement));
~~~

a timeout can occur **after the request reached Cassandra**, or even after consensus/writes partially ran. Thus:

~~~java
// WRONG: converts every error into applied=false.
return gateway.payIfUnchanged(...)
    .onErrorReturn(false);
~~~

This corrupts outcome classification. `false` means Cassandra **evaluated the condition and reported it unmet**, whereas a timeout gives no such proof.

### 17.1. retryWhen can execute mutations multiple times

~~~java
// Illustrates the pitfall only; do not copy verbatim for all writes.
return gateway.createIfAbsent(orderId, customerId, commandId, now)
    .retryWhen(Retry.backoff(3, Duration.ofMillis(100)));
~~~

Because the source is a cold publisher, `retryWhen` **re-subscribes** and may re-send the same mutation. If the first `INSERT IF NOT EXISTS` succeeded while the response was lost, the retry returns `[applied] = false`—which does not mean the command failed.

For unconditional batches, retries can **replay mutations** or interact subtly with timestamps, TTLs, and counters. For event appends, retrying with a new event ID or sequence creates **business duplicates**.

A **safer policy** checks:

1. Which errors merit retry (timeouts, unavailable, or config bugs)?
2. Is the mutation **idempotent** across multiple executions?
3. Could a prior attempt have applied despite a lost response?
4. Do you have a `commandId` and durable record for **reconciliation**?
5. What are max attempts, backoff, and jitter, and will retries worsen hot partitions?

Never attach unbounded `retryWhen` to critical LWTs or batches just "to see it succeed."

## 18. Cancellation: cancelling a subscriber is not a rollback

Suppose an HTTP client disconnects and Reactor receives `cancel`:

~~~text
T0: client subscribes to /pay
T1: driver sends UPDATE ... IF version = 7 to Cassandra
T2: client closes connection, subscription cancels
T3: Cassandra may still process or already commit the LWT
T4: application no longer has a consumer to receive applied=true
~~~

Cancellation stops consumer demand, and some APIs may attempt to cancel local futures. It **does not guarantee Cassandra cancels a request already at the coordinator** and **never rolls back a committed mutation**.

### 18.1. Consequence of wrong doOnCancel

~~~java
// WRONG if session is the application-wide shared bean.
return gateway.payIfUnchanged(...)
    .doOnCancel(() -> sharedCqlSession.close());
~~~

One cancelled request must never close a resource shared by thousands of other requests. `CqlSession` is managed by Spring at the application lifecycle level, not per subscription.

If a critical workflow must **finish even if the HTTP client disappears**, move it to a **durably persisted command/job** rather than calling bare `subscribe()` and hoping the current process finishes it.

### 18.2. Cancellation between two steps

If an LWT commits and the subscription cancels **before the event-append step**, Reactor does not compensate the LWT. Workflows can miss secondary steps without any exception reaching an HTTP handler.

For critical invariants, persist **intent for follow-up work** appropriately with recovery workers; never depend on HTTP clients staying connected until every step completes.

## 19. flatMap concurrency, backpressure, and LWT contention

A `Flux` processing multiple commands:

~~~java
return Flux.fromIterable(commands)
    .flatMap(command -> gateway.process(command))
    .then();
~~~

`flatMap` allows **multiple operations in flight simultaneously**. If `commands` contains multiple updates for **the same `orderId`**, LWTs contend on the same partition, driving up `[applied] = false`, latency, and timeouts.

Options:

~~~java
// Preserves order within one Flux subscription.
return Flux.fromIterable(commands)
    .concatMap(command -> gateway.process(command))
    .then();
~~~

or:

~~~java
// Caps parallelism for independent commands.
int maxConcurrency = 8;
return Flux.fromIterable(commands)
    .flatMap(command -> gateway.process(command),
             maxConcurrency)
    .then();
~~~

**Important limit:** `concatMap` serializes **only one stream**; it does not prevent other instances or consumers from mutating the same partition. To enforce per-aggregate ordering across instances, use key-based routing/single-writer partitioning or CAS/versioning.

Reactive **backpressure** bounds consumer demand and memory, yet does not replace capping in-flight CQL requests, cluster load, and retry policies. Measure p95/p99 latency, in-flight requests, CAS conflicts, and partition load to tune concurrency.

## 20. Paging and LWT do not replace each other

In Cassandra, **LWT** is conditional writing; **paging** is incremental multi-row reading. Two distinct concerns:

~~~sql
SELECT event_no, event_id, event_type
FROM app_ks.order_events_by_order
WHERE order_id = ? AND event_no >= ?
LIMIT 100;
~~~

A `Flux<OrderEvent>` from a reactive repository/driver can emit many rows, yet:

- `take(10)` stops the consumer after 10 items **without rewriting** CQL to `LIMIT 10`.
- Cassandra/the driver may already have fetched or prefetched the first page before cancel.
- `page size` governs each fetch batch, **not total `LIMIT`**.
- `Paging state` must match the exact query shape, bind values, and auth context.
- Never load full history into a `List` just to slice pages in the JVM.

When the API knows the row cap upfront, prefer **narrow projections and server-side `LIMIT`** on valid partition/clustering ranges. For long-lived streams, bound demand, page fetches, cancellation, and scanned rows.

## 21. A reactive workflow with state reconciliation

Consider a payment request with a fixed command ID:

~~~text
requestId / commandId = C
orderId = X
expectedVersion = 7
~~~

A design can expose explicit outcomes:

~~~java
public enum PaymentOutcome {
    APPLIED,
    REPLAYED,
    CONFLICT,
    PENDING_RECONCILIATION
}
~~~

**Intent**:

~~~mermaid
flowchart TD
    A[Receive command C for order X] --> B[LWT IF version=7 AND state=CREATED]
    B --> C{Result?}
    C -->|true| D[Decision committed at source of truth]
    C -->|false| E[Read and check command ID]
    C -->|timeout| F[Do not claim uncommitted]
    D --> G[Persist/guarantee handoff for projections/events]
    E --> H{Same command already processed?}
    H -->|Yes| I[REPLAYED]
    H -->|No| J[CONFLICT]
    F --> K[Reconcile via command ID/version]
    G --> L[Complete or PENDING per workflow]
~~~

**Never** implement that diagram as "CAS true -> call message broker" and claim atomicity. The handoff needs durable guarantees; without them, explicitly document eventual inconsistency and event-loss risks and design recovery.

### 21.1. last_command_id has clear limits

A `last_command_id` column on a snapshot verifies only the single latest command; a few subsequent mutations overwrite it. To deduplicate commands over longer windows, maintain an **idempotency ledger / event log** storing outcomes by command ID with explicit retention and read rules.

When splitting ledger and snapshot across multiple tables, the atomicity/handoff problem returns. Never assume adding an ID table gives multi-partition transactions; designate which table is the authoritative commit point for accepting commands.

## 22. Testing with StepVerifier: verifying reactive signals

At the unit-test level, verify how the service maps outcomes:

~~~java
import static org.mockito.Mockito.*;
import java.time.Instant;
import java.util.UUID;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void createReturnsConflictWhenConditionNotApplied() {
    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();
    UUID commandId = UUID.randomUUID();
    Instant now = Instant.parse("2026-11-25T09:00:00Z");

    when(casGateway.createIfAbsent(
        orderId, customerId, commandId, now))
        .thenReturn(Mono.just(false));

    StepVerifier.create(service.create(
            orderId, customerId, commandId, now))
        .expectNext(CreateOrderOutcome.ALREADY_EXISTS)
        .verifyComplete();
}
~~~

This assumes JUnit 5, Mockito, `service`, and `casGateway` are configured in the test fixture. It proves **service-level `false` -> conflict mapping**, not that Paxos and CQL queries work in Cassandra.

Another failure test:

~~~java
@Test
void timeoutIsNotRewrittenAsConditionFalse() {
    Mono<Boolean> failed = Mono.error(
        new RuntimeException("Simulated driver timeout"));

    StepVerifier.create(failed)
        .expectErrorMatches(error ->
            error.getMessage().contains("timeout"))
        .verify();
}
~~~

In real tests, use representative driver exceptions or dedicated mocks; never catch every `RuntimeException` and treat it as "not written."

### 22.1. Testing cold publishers: subscribe triggers execution

~~~java
@Test
void deferDoesNotExecuteUntilSubscription() {
    AtomicInteger calls = new AtomicInteger();

    Mono<String> lazy = Mono.defer(() -> {
        calls.incrementAndGet();
        return Mono.just("ok");
    });

    assertEquals(0, calls.get());

    StepVerifier.create(lazy)
        .expectNext("ok")
        .verifyComplete();

    assertEquals(1, calls.get());
}
~~~

This requires JUnit assertions, `AtomicInteger`, and Reactor `Mono`/`StepVerifier` imports. With a real driver, creating `PreparedStatement`s in constructors happens before subscription, while **`executeAsync` inside `Mono.defer`** starts only on subscription.

## 23. Integration testing with Cassandra: proving real boundaries

Integration tests must run against a test Cassandra instance with matching topology/schema, e.g., via **Testcontainers** or a managed test cluster. Scenarios to cover:

| Scenario | What to prove |
| --- | --- |
| Two reactive subscribers creating the same `order_id` with `IF NOT EXISTS` | Exactly one receives `wasApplied() = true` absent external interference |
| Two writers with the same expected version | Only one conditional write succeeds against the guarded state |
| `Mono.just(false)` | Service never turns `false` into empty or timeout |
| LWT timeout | Never reports conflict automatically; enters indeterminate-state policy |
| Two mutations in the same partition via batch | Batch outcome/guarantees verified per batch type |
| Two-partition logged batch | Never assume isolation; observe intermediate state and measure overhead |
| Multi-partition unlogged batch | Never claim logged-batch recovery atomicity |
| Same-partition conditional batch | Verify valid CQL, conditions, and `wasApplied()` |
| Reactive chain of two independent statements | Step 1 remains committed after step 2 fails |
| Cancel before response | Never infer Cassandra rolled back from cancel |
| Retry after timeout | Stable command ID; no business duplicates |
| `flatMap` with multiple commands on same key | Measure contention, latency, and conflict rate |
| Two DCs with `LOCAL_SERIAL` | Verify consensus scope and read CL against topology |
| Timeline paging | Full partition key, bounded rows, and valid page handling |

### 23.1. Testing failure between two steps

1. Insert `orders_by_id` row in state `CREATED`, version 7.
2. Run LWT transitioning to `PAID`, version 8, receiving `[applied] = true`.
3. In the test gateway, force `appendPaidEvent` to return `Mono.error(...)` **before sending CQL**.
4. Verify the reactive workflow emits `onError`, **yet `orders_by_id` remains `PAID`**.
5. Re-subscribe with the **same fixed command ID**. When CAS returns `false`, reconcile command ID and state instead of claiming payment failed.
6. Trigger a simulated reconciliation step to write the missing event without emitting duplicate business events.

This test clearly proves **`then`/`flatMap` provide no workflow-wide rollback**.

### 23.2. Testing conditional batches

1. Create step 1 and step 2 rows **in the same `order_id` partition** with version 1.
2. Execute a conditional batch valid for the lab's Cassandra version.
3. Verify `wasApplied() == true` when all conditions hold.
4. Bump one row's version and re-run; verify `false` and that state did not change as in a successful conditional batch.
5. Intentionally split mutations across partitions in test and record the actual CQL error/constraint—**never "fix" it by removing `IF`**.

Tests must align with your **running Cassandra version and protocol**, since conditional batch syntax and constraints vary; never rely on mocks to prove atomicity.

### 23.3. Testing bounded retries and cancellation

- Use `StepVerifier.withVirtualTime(...)` for delay/backoff logic where appropriate; it does not simulate Paxos or replicas.
- When injecting post-dispatch failures, run strictly on test clusters and document the failure stage.
- Never rely on one passing test to claim "partial writes are impossible" in all topologies.
- Never run network-partition, fault-injection, or stress tests against production.
- Capture CL, serial CL, RF, node count, Cassandra/driver versions, and failure timings when interpreting results.

## 24. Operations: metrics to monitor

| Metric | Question |
| --- | --- |
| LWT p50/p95/p99 latency | Does CAS fit API SLAs? |
| `[applied] = false` ratio | Are commands contending heavily or retrying wrongly? |
| Timeouts / Unavailable | Can replicas/topology satisfy CL and serial CL? |
| Batch size (statements/bytes/partitions) | Are multi-partition batches growing too large? |
| Batchlog / replay signals | Are node failures or logged-batch recovery piling up? |
| Concurrent requests / in-flight statements | Is Reactor firing too many simultaneous mutations? |
| Retry rate and command dedup | Is an error causing a retry or duplicate storm? |
| Projection lag | Are secondary tables keeping up with the source of truth? |
| Cancellations and disconnects | Which operations were active when clients disconnected? |
| Hot partitions / tombstones | Is data layout causing read/write amplification? |
| Cross-DC latency / failover | Does local LWT still match business visibility requirements? |

These metrics beat a generic claim that "Reactor is fast so batches are fast." In Cassandra, **partition modeling and data access paths** still drive most of the cost.

## 25. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Chaining three `Mono`s with `then` forms a transaction." | Only orders subscriptions; **never rolls back** earlier steps |
| "`zip` reads two records in one snapshot." | Two separate requests can observe non-simultaneous states |
| "`concatMap` locks every writer in the cluster." | Serializes only one subscription; never locks other instances |
| "`@Transactional` rolls back emails and Cassandra." | Requires compatible transaction managers/resources; no workflow-wide ACID |
| "Logged batch equals a multi-table SQL transaction with isolation." | Has Cassandra batchlog atomicity, **no SQL multi-partition isolation** |
| "Multi-partition unlogged batches are also protected by batchlog." | **No** |
| "Batches always increase throughput." | Multi-partition batches add overhead; not a general bulk-write tool |
| "Using `IF` in a batch lets you check two arbitrary partitions." | Conditional batches obey partition, CQL, and version restrictions |
| "`Mono<Void>` completing means CAS `[applied] = true`." | Discarding the result drops the CAS flag; read `wasApplied()` |
| "LWT returning `false` is an exception." | It is a valid conditional result |
| "Timeout means nothing was written." | Mutations or batches may already have applied or be replaying |
| "`retryWhen` has no side effects because reactive is lazy." | Re-subscribing can re-execute mutations |
| "Cancelling an HTTP request rolls back sent statements." | Cancellation is not a Cassandra rollback |
| "Matching order IDs in two tables form one atomic partition." | Two tables still have separate data, partitions, and mutations |
| "LWT on the primary table auto-syncs denormalized tables." | Requires workflows, outboxes, or reconciliation |
| "Page size 100 equals `LIMIT 100`." | Page size sizes each fetch; `LIMIT` caps total rows |

## 26. Capstone exercise

**Prompt:** build a reactive `POST /orders/{orderId}/pay` endpoint. The system runs multiple Spring Boot instances; `orders_by_id` is the source of truth, and `order_events_by_order` serves the timeline.

**Implementation requirements:**

1. Create the two-table schema using query-first partition keys as in Section 3.
2. Initialize state `CREATED`, version 1; assign a fixed command ID per request.
3. Build `ReactiveOrderCasGateway` using `CqlSession.executeAsync(...)`, `Mono.defer(...)`, and `AsyncResultSet.wasApplied()`.
4. Implement `payIfUnchanged` with `IF version = ? AND state = 'CREATED'`.
5. Separate CAS `true`, `false`, and `onError` at the service layer.
6. Build `ReactiveEventBatchGateway` batching two sample events within **the same partition**.
7. Compare a single-partition batch against two independent statements chained with `then`; explain atomicity and ordering differences.
8. Experiment with a **multi-partition** logged batch in the lab; analyze isolation limits and batchlog cost without calling it an SQL transaction.
9. Across **two different tables**, designate one source of truth and design a reconciliation worker for secondary-step failures.
10. Race two concurrent writers with the same expected version; verify only one CAS applies against initial state.
11. Simulate a post-dispatch timeout; retry with the same command ID and reconcile state without mistaking `false` for initial command failure.
12. Test HTTP cancellation; explain why it does not roll back and when background jobs must persist state.
13. Use `flatMap(..., concurrency)` to cap in-flight statements; compare against `concatMap` and cross-instance contention.
14. Verify event reads carry full partition keys, clustering restrictions, `LIMIT`, and valid paging.
15. Use `StepVerifier` for service signals and real Cassandra integration tests for LWTs/batches.
16. Record latency, conflict rate, timeouts, batch size, partition counts, and projection lag.

**Pass criteria:** you can articulate the exact boundary between a **Reactor chain**, **conditional CQL/LWT**, **CQL batches**, and **multi-system workflows**—never claiming atomicity without basis, never hiding `onError`, never retrying blindly, and providing recovery when secondary tables lag.

## 27. Self-check questions

1. Why does `Mono.then(...)` not roll back an earlier step when a later step fails?
2. In Java Driver 4.x, which method indicates whether an LWT applied on an async result?
3. How does `onNext(false)` differ from `Mono.empty()` and `onError(timeout)`?
4. Why is `Mono.defer(...)` helpful when creating CQL requests per subscription?
5. What can happen when the same cold `Mono` is subscribed to twice?
6. When is `IF version = ?` necessary even when reads and writes use quorum?
7. How does a `LOGGED` batch differ from an `UNLOGGED` batch regarding the batchlog and multi-partition recovery?
8. Does a multi-partition logged batch provide SQL-style transaction isolation?
9. Why is a single-partition batch generally better suited than a thousand-partition batch for throughput?
10. What partition and syntax restrictions govern conditional batches?
11. Do two tables sharing the same `order_id` automatically count as one partition for cross-table CAS?
12. Does `Mono.when(...)` protect two concurrent mutations from partial writes?
13. Does `Mono.zip(...)` create a consistent snapshot across two reads?
14. Does `concatMap` stop another service instance from updating the same order?
15. Why shouldn't you use `onErrorReturn(false)` for LWTs?
16. If an initial request committed but its response was lost, what can `retryWhen` return?
17. Across how many attempts must an idempotency key be issued and kept stable?
18. Why is HTTP cancellation not a Cassandra rollback?
19. If primary state is `PAID` while appending the event failed, what mechanism does the system need?
20. How does event sourcing differ from using a snapshot table as the source of truth?
21. Why does `take(10)` on a `Flux` not mean Cassandra read strictly 10 rows?
22. When does `@Transactional` apply, and why must you never assume reactive Cassandra offers multi-partition relational transactions?
23. What can `StepVerifier` unit tests prove, and what can they not prove about Paxos/batches?
24. Which metrics expose oversized batches or LWT contention on hot partitions?
25. What must a reactive workflow do so it still finishes when a client disconnects right after the primary commit succeeds?

**Remember:** **Reactive chains govern async orchestration and consumption order; they never create transactions.** **LWTs** enforce conditional decisions via CAS/Paxos and require reading `[applied]`. **CQL batches** carry atomicity semantics bounded by batch type, partition, and Cassandra version; multi-partition logged batches **offer no SQL isolation**, and conditional batches are constrained by key/partition rules. Whenever workflows span multiple statements, tables, or systems, designate a **source of truth**, enforce **command IDs/idempotency**, account for **indeterminate outcomes after timeouts/cancellations**, and build **recovery/reconciliation**. In Spring Data Cassandra, sound engineering still rests on partition keys, consistency, paging, and distributed performance monitoring.
