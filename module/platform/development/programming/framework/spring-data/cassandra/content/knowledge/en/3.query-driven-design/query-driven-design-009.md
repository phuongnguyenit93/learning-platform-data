# Synchronizing Data Copies Across Multiple Tables

## Learning Objectives

After this lesson, you will be able to:

- Explain why a business entity is often stored across multiple Cassandra tables and distinguish **query-serving copies** from **Cassandra cluster replicas**.
- Design write paths when the same data appears in multiple tables, identifying the source-of-truth table and acceptable synchronization lag.
- Analyze partial failures, duplicate writes, out-of-order events, and concurrent updates; apply **idempotency**, **revisions**, and properly scoped conditional writes.
- Choose between synchronous writes, CQL batches, and asynchronous event-driven updates; understand the limits of consistency levels, lightweight transactions (LWT), and materialized views.
- Build reconciliation, recovery, sync-lag observability, and data verification during schema evolution.

This lesson belongs to **SPRING_DATA_CASSANDRA**: using Spring Data Cassandra to access Apache Cassandra via entity mappings, repositories, `CassandraTemplate`, and CQL. Because Cassandra is a distributed database designed around query paths, maintaining multiple representations of the same data is a core responsibility at the application layer.

## 1. Why are there multiple copies of data?

Suppose a sales application needs two screens:

1. View order details given `order_id`.
2. View the 20 most recent orders of a customer in a month.

In a relational database, a single `orders` table can support many queries via indexes and table joins. With Cassandra, a table should be designed for a specific set of **defined access patterns**, particularly partition key choice and clustering order. The two requirements above typically lead to two tables:

- `orders_by_id`: locates a single order by `order_id`.
- `orders_by_customer_month`: reads a list by `(customer_id, month_bucket)` and creation order.

Both tables contain fields such as status and total amount for **the same order**. When order status changes from `NEW` to `PAID`, both read paths must be updated according to the chosen business policy.

### 1.1. Two concepts very easily confused

| Concept | Who creates and maintains it? | Purpose | Meaning of consistency |
| --- | --- | --- | --- |
| **Cassandra replica** | Cassandra distributes and replicates data per replication factor | Fault tolerance, distributed storage, serving reads/writes | Consistency level governs how many replicas must respond to one operation |
| **Logical copies across tables** | Schema designer and application | Serve different queries, usually with denormalized data | Not automatically consistent merely by using `QUORUM` or `LOCAL_QUORUM` |

Repair or read-repair mechanisms in Cassandra target consistency across replicas of stored data. They **do not** reconcile the `status` field between `orders_by_id` and `orders_by_customer_month`.

## 2. Example design: two tables and one source of truth

### 2.1. CQL schema

~~~sql
CREATE TABLE orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    created_at timestamp,
    month_bucket text,
    status text,
    amount decimal,
    revision bigint
);

CREATE TABLE orders_by_customer_month (
    customer_id uuid,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    status text,
    amount decimal,
    revision bigint,
    PRIMARY KEY ((customer_id, month_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
~~~

`orders_by_id` uses `order_id` as its partition key. In the second table, the partition key comprises `customer_id` and `month_bucket`; `created_at` and `order_id` are clustering columns. `month_bucket` can be a string like `2026-11` derived consistently from order creation time in UTC; bucket naming and width must be determined from real traffic.

Corresponding queries:

~~~sql
SELECT order_id, customer_id, status, amount, revision
FROM orders_by_id
WHERE order_id = ?;

SELECT order_id, created_at, status, amount, revision
FROM orders_by_customer_month
WHERE customer_id = ? AND month_bucket = ?
LIMIT 20;
~~~

This design reads the right partition without `ALLOW FILTERING`. If a customer places a huge number of orders in one month, smaller buckets or controlled sharding may be needed. Lists spanning multiple buckets must have their reads and sorting orchestrated by the application.

### 2.2. Defining invariants before writing

In this example, choose `orders_by_id` as the **source of truth** for order state; `orders_by_customer_month` is a **read model** built from that data.

| Decision | Example convention |
| --- | --- |
| Unique identifier | `order_id` is immutable after creation |
| Read model key | `customer_id`, `month_bucket`, `created_at`, `order_id` remain immutable during the order lifecycle |
| Updatable fields | `status`, `amount`, `revision` |
| Source of truth | `orders_by_id` |
| List read policy | Tolerates brief lag and exposes `revision` for diagnostics when needed |
| Change ordering | Each order carries a monotonically increasing `revision`; new events must carry this value |

These are **application conventions**, not built-in cross-table synchronization features of Cassandra. If business rules mandate that both screens reflect the exact same state instantaneously, re-evaluate the consistency contract, read path, or storage engine; raising consistency levels cannot fabricate multi-table transactions.

## 3. What happens when writing to two tables?

An initial implementation might issue two sequential writes:

~~~text
Receive order create/update request
  -> write orders_by_id
  -> write orders_by_customer_month
  -> return response
~~~

This can work when everything is healthy, but two write statements do not implicitly form a rollback-capable transaction.

| Scenario | Observable state | Required action |
| --- | --- | --- |
| Both commands succeed | Both read paths updated | Log result and monitor latency |
| Source table write succeeds, read model write fails | Order detail is fresh, list is stale | Have durable retry and reconciliation mechanisms |
| Write command times out | Uncertain whether server applied the mutation | Treat outcome as **unknown**, retry idempotently or verify state |
| Client write succeeded but response was lost | Client may resend the same request | Deduplicate via request ID/revision |
| Older status event arrives after newer status | Read model risks regressing state | Compare revision before accepting updates |
| Deleted/changed key in one table, forgotten in the other | Stale data lingers on the other read path | Plan deletes/moves carefully and reconcile |

A naive retry like "rewrite the old value after a few seconds" can even **overwrite newer data**. Cassandra resolves cell conflicts by write timestamp rather than understanding that `status=PAID` is business-newer than `status=NEW`. Therefore, retry safety must be explicitly designed.

## 4. Three common synchronization strategies

### 4.1. Synchronous dual writes in the request flow

The application executes the write statements before returning a response to the caller:

~~~mermaid
flowchart TD
    A["API: create/update order"] --> B["Write orders_by_id"]
    B --> C["Write orders_by_customer_month"]
    C --> D["Return response"]
    B --> E["Error or timeout: record and handle uncertainty"]
    C --> E
    E --> F["Idempotent retry and reconciliation"]
~~~

**Pros:** simple, easy to observe at request scope, no extra queue needed at small scale. **Limits:** API latency increases with table count, partial failures can still occur, and the process can crash before recording pending retry work. Returning success only when both commands respond OK **does not** close gaps left by prior crashes or ambiguous timeouts.

If choosing this approach, maintain a **durably persisted pending-sync record** or a reliable reconciliation scan. In-memory retries do not survive process restarts.

### 4.2. CQL batch when mutations truly must be grouped

Example of a logged batch writing both order representations:

~~~sql
BEGIN LOGGED BATCH
    INSERT INTO orders_by_id
        (order_id, customer_id, created_at, month_bucket,
         status, amount, revision)
    VALUES (?, ?, ?, ?, ?, ?, ?);

    INSERT INTO orders_by_customer_month
        (customer_id, month_bucket, created_at, order_id,
         status, amount, revision)
    VALUES (?, ?, ?, ?, ?, ?, ?);
APPLY BATCH;
~~~

A **logged batch** uses a batchlog to help ensure batch mutations are eventually applied even if nodes fail mid-execution. However, mutations across multiple partitions/tables **are not guaranteed to become visible simultaneously** to all queries. Batches lack general RDBMS ACID rollback and isolation; timeouts still require careful handling.

Do not use batches as a default trick to speed up bulk writes. Multi-partition batches incur overhead and can concentrate load on the coordinator. **Unlogged batches** do not guarantee completion across multiple partitions either; they mainly fit operations targeting the same appropriate partition scope. For ongoing business synchronization across multiple read models, batches do not replace ordering control, retries, and reconciliation.

### 4.3. Asynchronous synchronization via events

With multiple read models, you can decouple business update commands from read-model projection pipelines:

~~~mermaid
flowchart TD
    A["API / business command"] --> B["Write authoritative state to orders_by_id"]
    B --> C["Durable change source: reliable CDC / event log"]
    C --> D["Consumer partitioned by order_id"]
    D --> E{"Revision already applied?"}
    E -->|"Newer"| F["Conditionally update read model"]
    E -->|"Already applied or older"| G["Safely skip"]
    F --> H["Record progress"]
    F --> I["Error: retry, DLQ, reconciliation"]
    I --> D
~~~

Read models may trail the source of truth briefly. In return, the system can actively retry, build additional tables, and scale workers by business key.

The hardest part is **ensuring no events are lost between writing the source and emitting the event**. Writing to Cassandra and then calling `publish()` directly leaves a gap: the process can crash before publishing. Choose a recoverable change source, such as properly deployed and operated CDC, a durable event log acting as source of truth, or persistent job tracking paired with reconciliation. An *outbox* pattern must examine actual guarantees of the outbox store: simply adding an `outbox` table and calling `save()` twice does **not** magically create an atomic commit between two Cassandra tables.

Consumers usually must tolerate **at-least-once delivery**: the same event can be redelivered multiple times. Queues partitioned by `order_id` help preserve per-key order, yet you still must handle retries, rebalances, and late older events.

### 4.4. Comparing options

| Approach | Best suited when | Main trade-off |
| --- | --- | --- |
| Direct dual writes to both tables | Few tables, moderate load, near-immediate read expectations with reconciliation | API depends on multiple writes; must handle partial failures |
| Logged batch | Grouping a small set of logically related mutations with understood overhead | Eventual atomicity for the batch, but no SQL-style isolation/rollback |
| Events/CDC and projectors | Multiple read models, need independent recovery and scaling | Accepts eventual consistency; requires operating event log, consumers, retries |
| Keep only source of truth, assemble on read | Rare queries, avoiding extra table maintenance | Pays multiple reads/joins in app; not all queries are feasible |

Base the decision on concrete display-lag requirements, write throughput, number of read models, operational overhead, and drift-resolution strategy.

## 5. Idempotency: reapplying any number of times yields the right result

**Idempotency** means reprocessing the same operation introduces no unintended business side effects. This is critical when clients retry after timeouts or consumers redeliver events.

### 5.1. Using stable keys and values

Rewriting a full snapshot `(order_id, status, amount, revision)` at the exact same key is usually much easier to make idempotent than incremental additive updates. Example:

~~~sql
-- Value-setting mutation; must add revision/order checks under contention.
UPDATE orders_by_customer_month
SET status = ?, amount = ?, revision = ?
WHERE customer_id = ?
  AND month_bucket = ?
  AND created_at = ?
  AND order_id = ?;
~~~

Conversely, actions like "add 10 points," "send email," or "deduct inventory" can trigger duplicate effects. They need dedicated business-level idempotency keys and deduplication per side effect. Never assume a plain `UPDATE` prevents out-of-order events on its own.

### 5.2. Conditional writes on the source table

If an order may only be created once, LWT can stop two requests from claiming the same `order_id`:

~~~sql
INSERT INTO orders_by_id
    (order_id, customer_id, created_at, month_bucket,
     status, amount, revision)
VALUES (?, ?, ?, ?, 'NEW', ?, 1)
IF NOT EXISTS;
~~~

When transitioning status from revision 1 to 2:

~~~sql
UPDATE orders_by_id
SET status = 'PAID', revision = 2
WHERE order_id = ?
IF revision = 1;
~~~

The application must inspect the `[applied]` flag in the CQL result. If `false`, the operation may have already succeeded earlier or lost to a concurrent update; read current state and decide the response per business logic. LWT uses consensus, costs more than standard writes, and **protects conditions only on the data touched by that statement**. An LWT on `orders_by_id` does not create an atomic transaction with the read model.

In systems generating a `revision` per mutation, ensure revision increments and source status updates are coordinated safely. You cannot use `revision = revision + 1` as a generic atomic increment on regular columns across arbitrary writes; use CAS, serialized coordination, or an ordered event source.

### 5.3. Projector guarding against duplicate and out-of-order events

Suppose a view is currently at `revision=4`:

- Receives event `revision=4` again: skip, already applied.
- Receives event `revision=3`: skip, stale state.
- Receives full snapshot `revision=5`: apply if the conditional update still matches the prior revision.
- Receives an incremental delta event for `revision=6` before `revision=5`: do **not** apply immediately if revision 5's changes are missing; wait or replay in order.

With full snapshots, the projector can perform a compare-and-set conditional write on **one row of the read model**:

~~~sql
UPDATE orders_by_customer_month
SET status = ?, amount = ?, revision = ?
WHERE customer_id = ?
  AND month_bucket = ?
  AND created_at = ?
  AND order_id = ?
IF revision = ?;
~~~

The final parameter is the revision the projector just observed. If not applied, re-read the row, compare revisions, and decide whether to skip or retry. When the view row **does not exist yet**, use a dedicated initialization path with `INSERT ... IF NOT EXISTS` and handle contention outcomes. Never assume `UPDATE ... IF revision = ?` creates a missing row.

Example using the Java Driver inside a Spring Data Cassandra app, omitting imports and operational error handling:

~~~java
@Component
public class OrderViewProjector {
    private final CqlSession session;
    private final PreparedStatement guardedUpdate;

    public OrderViewProjector(CqlSession session) {
        this.session = session;
        this.guardedUpdate = session.prepare(
            "UPDATE orders_by_customer_month " +
            "SET status = ?, amount = ?, revision = ? " +
            "WHERE customer_id = ? AND month_bucket = ? " +
            "AND created_at = ? AND order_id = ? " +
            "IF revision = ?"
        );
    }

    public boolean updateExistingView(
            UUID customerId,
            String monthBucket,
            Instant createdAt,
            UUID orderId,
            String status,
            BigDecimal amount,
            long nextRevision,
            long observedRevision) {

        BoundStatement statement = guardedUpdate.bind(
            status, amount, nextRevision,
            customerId, monthBucket, createdAt, orderId,
            observedRevision
        );
        Row result = session.execute(statement).one();
        return result != null && result.getBoolean("[applied]");
    }
}
~~~

This method illustrates **CAS for an existing row**. A complete projector must also distinguish missing views, older values, ambiguous timeouts, and bounded retries. Even when processing one stream per key to preserve ordering, still check revisions to guard against replays and consumer topology shifts.

> **Note:** Cassandra resolves write conflicts via cell-level timestamps. Merely storing a `revision` column while still calling unconditional `save()` cannot prevent an older retry from overwriting newer data. Guard with LWT, a guaranteed single-writer-per-key design, or an equivalent coordination mechanism.

## 6. What roles do entity mapping, repositories, and CassandraTemplate play?

Spring Data Cassandra operates on **each physical representation** of data. It does not automatically manage relationships between two tables like JPA cascading in an ORM.

### 6.1. One entity per table

~~~java
@Table("orders_by_id")
public class OrderById {
    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("customer_id")
    private UUID customerId;

    @Column("status")
    private String status;

    @Column("revision")
    private Long revision;

    // Remaining fields, constructors, getters, setters...
}

@PrimaryKeyClass
public class OrderByCustomerMonthKey implements Serializable {
    @PrimaryKeyColumn(name = "customer_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID customerId;

    @PrimaryKeyColumn(name = "month_bucket", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private String monthBucket;

    @PrimaryKeyColumn(name = "created_at", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private Instant createdAt;

    @PrimaryKeyColumn(name = "order_id", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.ASCENDING)
    private UUID orderId;

    // Constructors, getters, setters, equals(), hashCode()...
}

@Table("orders_by_customer_month")
public class OrderByCustomerMonth {
    @PrimaryKey
    private OrderByCustomerMonthKey key;

    @Column("status")
    private String status;

    @Column("amount")
    private BigDecimal amount;

    @Column("revision")
    private Long revision;

    // Constructors, getters, setters...
}
~~~

These classes are condensed to focus on the model; composite key classes must implement `equals()`/`hashCode()` covering all key components. Entities and CQL schemas must be verified to match upon deployment.

Repositories for each table can be declared as:

~~~java
public interface OrderByIdRepository
        extends CassandraRepository<OrderById, UUID> {
}

public interface OrderByCustomerMonthRepository
        extends CassandraRepository<OrderByCustomerMonth,
                                    OrderByCustomerMonthKey> {
}
~~~

Example selecting from the read model with `CassandraTemplate`:

~~~java
Query query = Query.query(Criteria.where("customer_id").is(customerId))
    .and(Criteria.where("month_bucket").is(monthBucket))
    .limit(20);

List<OrderByCustomerMonth> recentOrders =
    cassandraTemplate.select(query, OrderByCustomerMonth.class);
~~~

Repositories and templates construct and execute statements against their mapped table. Calling `orderByIdRepository.save(order)` does **not** automatically update `orders_by_customer_month`. For CAS logic needing `[applied]` as shown above, use the Java Driver / explicit CQL or the appropriate Spring Data Cassandra API depending on your version.

## 7. Replica consistency differs from read-model synchronization

In a cluster with an appropriate replication factor, `LOCAL_QUORUM` requires reads/writes to obtain responses from a majority of replicas in the local datacenter. This impacts availability, latency, and guarantees when reading **the same logical data**, yet does not force two application tables to update at the exact same instant.

Example:

1. Write `status=PAID` to `orders_by_id` at `LOCAL_QUORUM`, receive success.
2. Consumer has not yet processed the status-change event.
3. Read `orders_by_customer_month` at `LOCAL_QUORUM`, still sees `NEW`.

This is not necessarily a replica bug or consistency-level error. The view simply has not received the corresponding mutation yet. Distinguish:

- **Replica consistency:** with what quorum guarantee are replicas of the same table/partition read or written?
- **Projection consistency:** up to which business revision has the read model reflected events?
- **Business consistency:** does the system allow reading two divergent representations within a bounded delay?

If an API requires "read-your-writes" for a critical action, read directly from the source table, return the fresh snapshot from the command response, or wait until the projection reaches the required revision with an explicit timeout. Waiting on a projection only gives guarantees when you verify the revision applied and validate outcomes; never assume `Thread.sleep()` suffices.

Cassandra materialized views (when supported and enabled in a given version/environment) are also not a default drop-in replacement for application synchronization logic: consider key-design restrictions, query limits, consistency, operational costs, and platform support. Never assume a materialized view solves every read path or business invariant.

## 8. Deletes, key changes, and replay effects

### 8.1. Deletes must be part of the synchronization contract

For instance, physically deleting an order requires acting on both addresses:

~~~sql
DELETE FROM orders_by_id
WHERE order_id = ?;

DELETE FROM orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?
  AND created_at = ?
  AND order_id = ?;
~~~

If only the source table is deleted, the stale row remains in the list. If an older order-creation event is replayed after deletion, the projector might **recreate** the view row. One strategy uses a logical `DELETED` state with increasing revisions and performs physical cleanup only after sufficient time/conditions; consumers must skip older-revision events.

In Cassandra, deletes and TTLs create tombstones. Heavy deletions, uneven TTLs, or oversized partitions increase read and compaction overhead. Never treat "delete then re-insert" as a free operation; establish retention policies, cleanup rules, and tombstone monitoring.

### 8.2. Key fields must remain stable

If `customer_id`, `month_bucket`, or `created_at` changes, the row in the read-model table belongs under a **different primary key**. Writing the new row does not automatically delete the old row. Therefore:

1. Prefer keeping fields used in keys immutable.
2. If business rules require moving them, know **the old key** to delete/invalidate and **the new key** to insert.
3. Design migration events carrying old key, new key, and revision.
4. Handle retries to avoid duplicate side effects and reconcile orphaned rows.

## 9. Reconciliation is part of the design, not firefighting

Even with an event log and retries, you still need a mechanism to catch read models drifting from the source of truth: software bugs, dropped events, data restores, backfills, or manual ops can introduce discrepancies.

### 9.1. Scoped, rate-limited reconciliation

A reconciliation workflow can:

1. Identify a set of `order_id`s by time window, bucket, or event log to verify. Avoid full-table scans during peak hours.
2. Read the source snapshot and read-model row by **full key**; compare existence, `revision`, `status`, `amount`, and expected partition keys.
3. If the view is missing or holds a lower revision, enqueue a rebuild task from the latest source snapshot.
4. If the view contains an invalid row, apply safe logical-delete/cleanup rules; never blindly delete while the source is mid-transition.
5. Record mismatch counts, repaired counts, retries, and exceptions needing investigation.

Do not rely on table-wide `COUNT(*)` as a standing reconciliation method at scale. Cassandra is not optimized for arbitrary distributed scans/counts; use checkpoints, range-scannable key lists, and rate-limited background jobs instead.

### 9.2. Metrics to observe

| Metric | Operational meaning |
| --- | --- |
| Projection lag p95/p99 | Time from source change until the read model applies the revision |
| Queued event count and oldest event age | Identifies stuck consumers, backlogs, or loss of catch-up capacity |
| Retries, timeouts, and DLQ | Separates transient failures from data/code bugs needing action |
| Revision mismatches, missing/orphan views | Actual divergence rate across representations |
| LWT contention, latency | Cost and contention level of conditional updates |
| Partition size, tombstones, read latency | Performance risks on query-serving tables |

Set clear targets, such as "99% of read models update within the product-approved lag bound," and alert against those targets rather than counting successful writes alone.

## 10. Schema changes and adding a new read model

Suppose you want to add an "orders by status per store" screen backed by `orders_by_store_status_day`. You cannot simply create the table and expect historical data to appear on its own.

A safe rollout process includes:

1. **Define queries and keys** of the new table; estimate rows per partition and load distribution.
2. **Create the new schema** without switching primary read traffic yet.
3. **Establish the change stream for new data**: projector or write path responsible for updating the new table, with replay and checkpointing.
4. **Backfill historical data** from the source of truth via a rate-limited pipeline. Distinguish older snapshots from live changes arriving during backfill.
5. **Reconcile and catch up revisions**; prevent stale snapshots from overwriting newer events.
6. **Gradually shift read traffic** once completeness, latency, and error rates are measured.
7. **Monitor and retire legacy paths** after an appropriate transition window.

When multiple tables duplicate `status`, adding an enum value or changing state-transition rules also affects every projector and client reading them. Event data contracts and versioning are part of schema changes.

## 11. Practice scenario: failure between two operations

Suppose order `O-123` has snapshots in both tables at `revision=7`, status `NEW`. The service receives a transition command to `PAID` and updates the source table to `revision=8`, but the projector times out.

**Design requirement:** the detail screen must return `PAID`; the list screen is allowed to show `NEW` within a bounded delay, yet must eventually show `PAID` at revision 8.

Recommended flow:

1. The source update path ensures the transition command is accepted at most once in business terms, assigning `revision=8`.
2. The durable change mechanism persists or can reconstruct the revision 8 snapshot. If publishing fails, replay or reconciliation covers the gap.
3. The consumer receives snapshot revision 8. If the view is at revision 7, conditionally update to 8; on timeout, re-check current state before retrying.
4. When the same revision 8 event arrives again, the consumer sees the view is already at revision 8 and skips it.
5. If a delayed revision 6 event arrives, the consumer skips it so view state never regresses to 6.
6. A reconciliation job detects orders with missing/stale views and repairs them from source snapshots if the event stream dropped an update.

### Tests worth running

| Test case | Expected result |
| --- | --- |
| Same command sent twice | No duplicate business side effect; final revision is accurate |
| Source write succeeds, projector paused | View lags within bounds, then catches up once projector resumes |
| Consumer receives `8, 8, 7` | View stays at revision 8 |
| Two consumers process same revision concurrently | CAS or key-based coordination prevents bad writes; CAS failure handled cleanly |
| Timeout after server already applied write | Retry neither regresses data nor causes duplicate side effects |
| Logical delete at revision 9, then replay revision 8 | View does not resurrect the order |
| Backfill revision 5 while view is already at revision 9 | Historical snapshot does not overwrite newer version |

## 12. Mistakes to avoid

| Misconception | Correct understanding |
| --- | --- |
| "Cassandra has replication, so two tables sync automatically." | Inter-node replication differs from maintaining two read models. |
| "`LOCAL_QUORUM` guarantees reading every table shows the same state." | It applies per replica set of the data read/written; it does not synchronize across tables. |
| "Two `repository.save()` calls inside `@Transactional` roll back together." | Spring Data Cassandra does not turn them into JPA-style multi-table ACID transactions. |
| "Logged batches update all tables at the exact same instant." | Logged batches help eventual atomic application but provide no general isolation/rollback. |
| "Retrying until success is enough." | Stale retries can overwrite newer state; account for revisions, idempotency, and ordering. |
| "Adding a revision column removes race conditions automatically." | Must enforce conditional compare-and-set or proper serialized processing. |
| "Publishing an event right after save guarantees no lost events." | A crash gap exists between the two steps; need durability, replay, and reconciliation. |
| "`ALLOW FILTERING` substitutes for query-driven tables." | Optimize access paths via partitioning/clustering and measure performance. |
| "Deleting the source makes other copies vanish." | Each read model needs explicit delete rules and replay protection against stale events. |

## 13. Knowledge self-check

**Question 1.** Why can `orders_by_customer_month` still show `NEW` after `orders_by_id` wrote `PAID` at `LOCAL_QUORUM`?

*Hint:* The two tables are two separate logical representations. Consistency levels do not run projectors for the application.

**Question 2.** A client times out after an order-creation command. On retry, what risk does the system face and how should it defend against it?

*Hint:* The server may have already completed the write. Use request identifiers, conditional writes, and safely replayable operations.

**Question 3.** Why is storing `revision` while always calling unconditional `save()` still dangerous?

*Hint:* Cassandra does not compare business revisions on its own; a late mutation with a newer timestamp can overwrite newer state.

**Question 4.** Can `BEGIN LOGGED BATCH` completely replace event logs and reconciliation in a multi-read-model system?

*Hint:* Batches have specific guarantees and costs; they do not provide multi-table isolation, event ordering, or long-term read-model recovery workflows.

**Question 5.** When an order's `month_bucket` changes, why is simply saving a new row wrong?

*Hint:* It is part of the primary key. The old row remains at the old key, so valid move/delete handling and retries are needed.

## Conclusion

Replicating data across multiple tables is a direct consequence of query-driven Cassandra design. Spring Data Cassandra assists with entity mapping, repositories, `CassandraTemplate`, and CQL execution, yet **the application must still design the consistency contract across read models**. A reliable solution knows where the source of truth lives, uses stable query keys, detects and replays changes, guards against retries and out-of-order updates via revisions and conditional operations, and continuously monitors lag and reconciles data. Those choices matter far more than trying to cram writes for every table into a single Java method.
