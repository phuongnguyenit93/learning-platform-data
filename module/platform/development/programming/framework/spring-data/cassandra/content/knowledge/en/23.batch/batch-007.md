# Batch Timestamps and Visibility Ordering of Changes

In **Apache Cassandra**, a `BATCH` statement groups multiple `INSERT`, `UPDATE`, or `DELETE` commands into one request. It is **not a loop executing statements one after another**, nor is it **a SQL transaction with global isolation**. Two essential facts stand out:

- When individual mutations do not specify their own write timestamps, **all mutations in a batch share a single write timestamp by default**.
- Cassandra guarantees **isolation within a single partition**, whereas **a multi-partition logged batch does not guarantee readers observe all changes at the exact same instant**.

Consequence: two `UPDATE`s writing to the same cell inside one batch **do not take precedence based on their position in the CQL text**. Identical write timestamps trigger *last-write-wins* (LWW) conflict resolution with tie-breaking rules. Across multiple partitions, changes can become visible at different times, even though a logged batch provides batchlog-based atomicity.

This lesson belongs to the **Batch** chapter of the **SPRING_DATA_CASSANDRA** module: accessing Apache Cassandra via entity mapping, repositories, `CassandraTemplate`, `CqlTemplate`, and CQL queries. We tie the topic of timestamps to partition keys, consistency, paging, retries, idempotency, and performance in a distributed data store.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the **batch write timestamp** (microseconds, LWW metadata) from a **CQL `timestamp` column** (milliseconds, business data).
2. Accurately explain why statement order inside `BEGIN BATCH` is **not a guaranteed execution/overwrite order**.
3. Distinguish **LOGGED**, **UNLOGGED**, and **COUNTER** batches and partition-scoped atomicity/isolation limits.
4. Use `USING TIMESTAMP`, `CassandraBatchOperations.withTimestamp(long)`, and Java Driver `BatchStatement`.
5. Read `WRITETIME()` to inspect metadata and design integration tests free of false assumptions.
6. Choose a **clustering-key event history** model instead of treating batches as ordered logs.

> **Rule:** CQL BATCH is a mutation-grouping mechanism with specific guarantees, not a multi-step sequential workflow.

## 2. Design Tables Before Writing Batches

Consider a sales application where an order has multiple lines. Table for reading by order:

~~~sql
CREATE TABLE order_lines_by_order (
    tenant_id uuid,
    order_id uuid,
    line_id uuid,
    sku text,
    quantity int,
    note text,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id, order_id), line_id)
);
~~~

| Column | Role | Meaning |
|---|---|---|
| `tenant_id` | Partition key 1 | Tenant |
| `order_id` | Partition key 2 | Order |
| `line_id` | Clustering key | Line within the order |
| `sku`, `quantity`, `note` | Regular columns | Content to store |
| `updated_at` | CQL `timestamp` column | Business timestamp, **not write timestamp metadata** |

Two rows with the same `tenant_id` and `order_id`, and different `line_id`, belong to **one partition**. Two different `order_id`s belong to two different partitions even within the same tenant.

~~~text
Partition P1 = (tenant A, order X)
    line L1
    line L2
    line L3

Partition P2 = (tenant A, order Y)
    line L4
    line L5
~~~

Valid read path:

~~~sql
SELECT line_id, sku, quantity, note, updated_at
FROM order_lines_by_order
WHERE tenant_id = ? AND order_id = ?;
~~~

Another table for reading order status:

~~~sql
CREATE TABLE orders_by_id (
    tenant_id uuid,
    order_id uuid,
    customer_id uuid,
    status text,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

`orders_by_id` and `order_lines_by_order` have **separate physical storage paths**. Do not infer a multi-table transaction with SQL-like isolation merely because both keys contain `tenant_id/order_id`.

## 3. Four Concepts That Must Be Distinguished

| Concept | Question | Answer in Cassandra |
|---|---|---|
| Batch | Which mutations are sent together? | A group of DML statements in one request |
| Write timestamp | Which cell version wins? | Compares microsecond metadata and LWW rules |
| Atomicity | Does a logged batch ensure eventual completion of the mutation set? | Yes via the batchlog, within batch feature boundaries |
| Isolation | Can readers observe partial changes? | Single partition is isolated; multiple partitions **have no shared snapshot** |

**Atomicity and isolation are not synonymous.** A multi-partition logged batch can have guaranteed completion via the batchlog without having a cluster-wide atomic observation instant across partitions. During an interval, a reader can see the first partition updated while the second partition does not reflect that change yet.

~~~mermaid
flowchart TD
    A[Client sends LOGGED BATCH] --> B[Coordinator and batchlog]
    B --> C[Mutation to partition P1]
    B --> D[Mutation to partition P2]
    C --> E[Reader on P1 may see new state]
    D --> F[Reader on P2 may still see old state]
    E --> G[Mutations complete and converge]
    F --> G
~~~

This diagram illustrates **one possible scenario**, not a claim that every batch exposes intermediate state. Consistency, topology, and read timing affect actual observation.

### 3.1. Within One Partition

When mutations belong to **one partition**, Cassandra provides partition-scoped atomicity and isolation. Readers should not receive a snapshot showing only part of the mutations from the **same-partition batch** applied.

### 3.2. Across Multiple Partitions

With a multi-partition logged batch, the batchlog mechanism helps guarantee mutation completion, **not** cross-partition isolation. With a multi-partition unlogged batch, if a mid-flight failure occurs, some mutations may have applied while the rest did not.

## 4. Default Timestamp of Mutations Inside a BATCH

According to Apache Cassandra CQL documentation, if no per-operation timestamp is specified, operations within a batch are applied with the **same timestamp**. This timestamp can be generated per driver/server policy or explicitly set at the batch level.

~~~sql
BEGIN BATCH
    UPDATE order_lines_by_order
    SET quantity = 2
    WHERE tenant_id = ? AND order_id = ? AND line_id = ?;

    UPDATE order_lines_by_order
    SET note = 'packed'
    WHERE tenant_id = ? AND order_id = ? AND line_id = ?;
APPLY BATCH;
~~~

If both updates target the **same row, two different columns**, with no competing writers, they normally create `quantity` and `note` cells with the **same write timestamp**.

Sharing a timestamp does **not** mean `quantity` applied before `note`, or that readers on another partition observe them simultaneously.

### 4.1. Timestamp Column Differs From Write Timestamp

~~~sql
BEGIN BATCH USING TIMESTAMP 1795597200123000
    UPDATE order_lines_by_order
    SET quantity = 2,
        updated_at = '2026-11-25T09:00:00.123+00:00'
    WHERE tenant_id = ? AND order_id = ? AND line_id = ?;
APPLY BATCH;
~~~

- `1795597200123000`: mutation **write timestamp**, microseconds since Unix epoch.
- `2026-11-25T09:00:00.123+00:00`: **value of column `updated_at`**, stored in milliseconds as a CQL `timestamp`.
- `WRITETIME(updated_at)`: microsecond metadata of the `updated_at` cell, **not the column value**.

The two values can align to the same instant if intentionally chosen, yet Cassandra **never reads `updated_at` to determine the write timestamp**.

### 4.2. Converting Java Time with the Right Units

~~~java
import java.time.Instant;

public final class WriteTimestamp {
    private WriteTimestamp() {}

    public static long toEpochMicros(Instant value) {
        if (value.getNano() % 1_000 != 0) {
            throw new IllegalArgumentException(
                    "Instant must have microsecond precision");
        }
        return Math.addExact(
                Math.multiplyExact(
                        value.getEpochSecond(), 1_000_000L),
                value.getNano() / 1_000L);
    }
}
~~~

~~~text
2026-11-25T09:00:00.123Z
= 1,795,597,200,123 milliseconds
= 1,795,597,200,123,000 microseconds
~~~

**Never pass `Instant.toEpochMilli()` directly into `USING TIMESTAMP`.** Passing `1795597200123` instead of `1795597200123000` makes Cassandra treat it as a **very old** timestamp, so an apparently new mutation can lose to existing records.

Do not let untrusted clients supply future timestamps: an oversized write timestamp can shadow valid subsequent mutations on the same cell.

## 5. Batch-Level Shared USING TIMESTAMP

CQL allows choosing a timestamp at **`BEGIN BATCH`**:

~~~sql
BEGIN BATCH USING TIMESTAMP 1795597200123000
    UPDATE order_lines_by_order
    SET quantity = 2
    WHERE tenant_id = ? AND order_id = ? AND line_id = ?;

    UPDATE order_lines_by_order
    SET note = 'packed'
    WHERE tenant_id = ? AND order_id = ? AND line_id = ?;
APPLY BATCH;
~~~

Both mutations use the shared timestamp in this example. **Do not add per-statement timestamps** on inner statements when using batch-level `USING TIMESTAMP`.

~~~sql
-- INCORRECT EXAMPLE: do not mix both timestamping forms.
BEGIN BATCH USING TIMESTAMP 1795597200123000
    UPDATE order_lines_by_order
    USING TIMESTAMP 1795597200123001
    SET quantity = 2
    WHERE tenant_id = ? AND order_id = ? AND line_id = ?;
APPLY BATCH;
~~~

Pick **one policy**: either a shared timestamp for the whole batch, **or** per-statement timestamps on individual DML statements when supported by CQL/server and needed by the problem.

## 6. Two UPDATEs to the Same Cell: No "Later Line Wins" Ordering

Consider:
 
~~~sql
BEGIN BATCH
    UPDATE order_lines_by_order
    SET note = 'PACKED'
    WHERE tenant_id = ? AND order_id = ? AND line_id = ?;

    UPDATE order_lines_by_order
    SET note = 'SHIPPED'
    WHERE tenant_id = ? AND order_id = ? AND line_id = ?;
APPLY BATCH;
~~~

Readers accustomed to SQL may think the second statement definitely overwrites the first. In Cassandra, however, without explicit per-statement timestamps, **both mutations share the batch's timestamp**. Same cell, same timestamp causes a **timestamp tie**; Cassandra reconciles via internal rules, not by which statement appears lower in the file.

| Mutation A | Mutation B | Conclusion |
|---|---|---|
| `note='PACKED'`, t=100 | `note='SHIPPED'`, t=200 | B's timestamp is higher; B can win |
| `note='PACKED'`, t=200 | `note='SHIPPED'`, t=100 | A can win even if B arrived/executed later |
| `note='PACKED'`, t=200 | `note='SHIPPED'`, t=200 | Timestamp tie; **no precedence from batch position** |
| Live cell t=200 | Tombstone t=200 | Tie-breaking rules favor deletion markers on equal timestamps |

**Never build business workflows on live-value tie-breaking.** While reconciliation rules ensure replicas converge, they do not mean "business order defined by CQL lines".

### 6.1. If Only the Final State Is Needed, Use One Mutation

~~~sql
UPDATE order_lines_by_order
SET quantity = 2, note = 'SHIPPED'
WHERE tenant_id = ? AND order_id = ? AND line_id = ?;
~~~

No need to batch two commands on the same key/row when both values fit in one `UPDATE`.

### 6.2. If Both PACKED and SHIPPED Must Be Kept, Use an Event Log

Store **two distinct event rows**, each with a stable `event_id` and a business timestamp column. Avoid using one `note` cell as a change log by writing to it multiple times in a batch.

## 7. Per-Statement Timestamps and Practical Meaning

In CQL versions that support it, you can specify **different timestamps on individual mutations** **without declaring a batch-level timestamp**:

~~~sql
BEGIN BATCH
    UPDATE order_lines_by_order
    USING TIMESTAMP 1795597200123000
    SET note = 'PACKED'
    WHERE tenant_id = ? AND order_id = ? AND line_id = ?;

    UPDATE order_lines_by_order
    USING TIMESTAMP 1795597200123001
    SET note = 'SHIPPED'
    WHERE tenant_id = ? AND order_id = ? AND line_id = ?;
APPLY BATCH;
~~~

If both mutations target the same cell, timestamp `...3001` is higher so that mutation wins under LWW (assuming no newer write exists). Still, **those are not two conditionally executed sequential steps**: a batch creates no `SELECT` checkpoint between the two mutations.

**Recommendation:** use explicit per-statement timestamps only when there is a clear reconciliation protocol. To control state transitions, use CAS/`IF` or business versioning, and store history as append-only rows.

## 8. LOGGED BATCH: Atomicity Guarantee and Visibility Limits

`BEGIN BATCH` defaults to **LOGGED**. Cassandra uses the **batchlog** to help complete the batch's mutations after a mid-flight failure. It is **not** an ordered commit log that consumers can tail like a queue.

~~~sql
BEGIN BATCH
    UPDATE orders_by_id
    SET status = 'PAID'
    WHERE tenant_id = ? AND order_id = ?;

    UPDATE order_lines_by_order
    SET note = 'paid'
    WHERE tenant_id = ? AND order_id = ? AND line_id = ?;
APPLY BATCH;
~~~

Two different physical tables can be read at different moments. A reader seeing `orders_by_id.status='PAID'` does not mean readers simultaneously see `order_lines_by_order.note='paid'`. A logged batch **does not provide cross-table snapshots/isolation**.

A logged batch targeting only one partition can be internally optimized by Cassandra as an unlogged batch because same-partition atomicity/isolation already suffices. Never use LOGGED as a trick to "force statement ordering".

### 8.1. Avoid Overusing Multi-Partition Logged Batches

Multi-partition logged batches only make sense when atomicity guarantees are genuinely needed for a **small number of mutations**. They incur extra batchlog, coordinator, and network costs. For bulk ingestion across tens of thousands of partitions, **bounded-concurrency prepared/asynchronous writes** usually fit far better than giant batches.

## 9. UNLOGGED BATCH and Partial Writes

~~~sql
BEGIN UNLOGGED BATCH
    UPDATE orders_by_id SET status = 'PAID'
    WHERE tenant_id = ? AND order_id = ?;

    UPDATE orders_by_id SET status = 'PAID'
    WHERE tenant_id = ? AND order_id = ?;
APPLY BATCH;
~~~

If the two `(tenant_id, order_id)` pairs differ, the batch touches **two partitions**. On failure, a multi-partition unlogged batch **can apply only partially**.

| Batch Type | Atomicity | Isolation |
|---|---|---|
| LOGGED, single partition | Yes | Yes within the partition |
| UNLOGGED, single partition | Yes via same-partition mutation mechanics | Yes within the partition |
| LOGGED, multiple partitions | Yes via batchlog mechanism | **No cross-partition isolation** |
| UNLOGGED, multiple partitions | **No cross-partition atomicity guarantee** | No cross-partition isolation |

CQL statement count does not equal partition count. One thousand statements into the same `(tenant,order)` might be **one partition yet an oversized batch**; three statements into three different orders are **three partitions**. Both payload bytes and partition boundaries matter.

## 10. COUNTER Batch: Avoid Blind Retries

Counters have dedicated semantics:

~~~sql
CREATE TABLE order_metrics_by_day (
    tenant_id uuid,
    metric_day date,
    paid_orders counter,
    PRIMARY KEY ((tenant_id, metric_day))
);
~~~

~~~sql
BEGIN COUNTER BATCH
    UPDATE order_metrics_by_day
    SET paid_orders = paid_orders + 1
    WHERE tenant_id = ? AND metric_day = ?;
APPLY BATCH;
~~~

Counter updates are **not idempotent**: retrying after a timeout when the first request already applied can increment the counter again. Never mix counter mutations into regular data batches; never use custom write timestamps as a CAS mechanism for counters.

If you need an "exact-once" count of paid orders, design event IDs, deduplication, and reconcilable aggregation rather than inferring exactly-once delivery from `BEGIN COUNTER BATCH`.

## 11. Java Driver 4: BatchStatement and setQueryTimestamp

Java Driver provides `BatchStatement` to group bound statements. Example of **two rows in the same partition**:

~~~java
package example.orders;

import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class OrderLineBatchDao {
    private final CqlSession session;
    private final PreparedStatement insert;

    public OrderLineBatchDao(CqlSession session) {
        this.session = session;
        this.insert = session.prepare(
                "INSERT INTO order_lines_by_order " +
                "(tenant_id, order_id, line_id, sku, quantity, note) " +
                "VALUES (?, ?, ?, ?, ?, ?)");
    }

    public void insertTwoLines(
            UUID tenantId, UUID orderId,
            UUID lineA, UUID lineB, long timestampMicros) {

        BoundStatement first = insert.bind(
                tenantId, orderId, lineA, "SKU-A", 2, "packed");
        BoundStatement second = insert.bind(
                tenantId, orderId, lineB, "SKU-B", 1, "packed");

        BatchStatement batch =
                BatchStatement.builder(DefaultBatchType.LOGGED)
                        .addStatement(first)
                        .addStatement(second)
                        .setQueryTimestamp(timestampMicros)
                        .build();

        session.execute(batch);
    }
}
~~~

The two `BoundStatement`s apply to **two distinct rows**, avoiding same-cell/timestamp-tie conflicts between the two statements. `setQueryTimestamp(timestampMicros)` sets a **shared batch-level write timestamp**; it does not populate the `updated_at` column.

If `setQueryTimestamp` is omitted, the effective timestamp is determined by the version/config timestamp generator of the driver/server. Never assume it is "always the coordinator's clock" or "always the app's `Instant.now()`".

A `BatchStatement` should only contain statements that genuinely belong together; never use batches to hide partition design flaws or collapse multi-step conditional flows into one call.

## 12. Spring Data: CassandraBatchOperations.withTimestamp()

Spring Data Cassandra provides `CassandraOperations.batchOps()` and `CassandraBatchOperations`. The `withTimestamp(long)` API applies a **shared timestamp to the whole batch**.

~~~java
package example.orders;

import org.springframework.data.cassandra.core.CassandraBatchOperations;
import org.springframework.data.cassandra.core.CassandraOperations;

public final class OrderLineBulkWriter {
    private final CassandraOperations operations;

    public OrderLineBulkWriter(CassandraOperations operations) {
        this.operations = operations;
    }

    public void write(OrderLine a, OrderLine b, long micros) {
        CassandraBatchOperations batch = operations.batchOps();

        batch.withTimestamp(micros)
                .insert(a, b)
                .execute();
    }
}
~~~

`CassandraBatchOperations` uses logged batches by default in modern versions; an instance **cannot be re-executed once executed**. The timestamp applies at batch level, and statement order is not an execution-order guarantee.

### 12.1. @Version Does Not Automatically Protect Batches

If an entity has `@Version`, **Spring Data Cassandra supports optimistic locking via LWT for single-entity operations**, **not automatic optimistic locking inside `CassandraBatchOperations`**.

~~~java
// Single-entity operations can be protected by Spring Data via @Version.
repository.save(order);

// DO NOT assume two entities in a batch automatically get
// IF version = expectedVersion.
operations.batchOps()
        .update(orderA, orderB)
        .execute();
~~~

If CAS is required, use single-entity `save` along the supported path or write CQL `IF version = ?` explicitly and inspect results. Never treat regular batches as multi-entity optimistic-locked transactions.

### 12.2. CqlTemplate/CqlOperations for Direct CQL

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.CqlOperations;

public void updateNotes(
        CqlOperations cql, long timestampMicros,
        UUID tenantId, UUID orderId, UUID lineA, UUID lineB) {

    cql.execute(
            "BEGIN BATCH USING TIMESTAMP ? " +
            "UPDATE order_lines_by_order SET note = ? " +
            "WHERE tenant_id = ? AND order_id = ? AND line_id = ?; " +
            "UPDATE order_lines_by_order SET note = ? " +
            "WHERE tenant_id = ? AND order_id = ? AND line_id = ?; " +
            "APPLY BATCH;",
            timestampMicros,
            "packed", tenantId, orderId, lineA,
            "packed", tenantId, orderId, lineB);
}
~~~

This CQL has **nine bind markers**: one shared timestamp and **two groups of four values** (note, tenant, order, line). `CqlTemplate` does not inspect `@Version` annotations to rewrite raw CQL, nor does it grant cross-partition isolation just by being invoked from Spring.

## 13. Entity Mapping for Running Spring Data Batches

Composite key class:

~~~java
package example.orders;

import java.io.Serializable;
import java.util.Objects;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class OrderLineKey implements Serializable {
    private static final long serialVersionUID = 1L;

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "order_id", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private UUID orderId;

    @PrimaryKeyColumn(name = "line_id", ordinal = 2,
            type = PrimaryKeyType.CLUSTERED)
    private UUID lineId;

    public OrderLineKey() {}

    public OrderLineKey(UUID tenantId, UUID orderId, UUID lineId) {
        this.tenantId = tenantId;
        this.orderId = orderId;
        this.lineId = lineId;
    }

    public UUID getTenantId() { return tenantId; }
    public void setTenantId(UUID value) { tenantId = value; }
    public UUID getOrderId() { return orderId; }
    public void setOrderId(UUID value) { orderId = value; }
    public UUID getLineId() { return lineId; }
    public void setLineId(UUID value) { lineId = value; }

    @Override
    public boolean equals(Object candidate) {
        if (this == candidate) return true;
        if (!(candidate instanceof OrderLineKey)) return false;
        OrderLineKey other = (OrderLineKey) candidate;
        return Objects.equals(tenantId, other.tenantId)
                && Objects.equals(orderId, other.orderId)
                && Objects.equals(lineId, other.lineId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, orderId, lineId);
    }
}
~~~

`ordinal=0,1,2` are numbered **contiguously across the full primary key**; `PrimaryKeyType` belongs to package `core.cql`.

Entity:

~~~java
package example.orders;

import java.time.Instant;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("order_lines_by_order")
public class OrderLine {
    @PrimaryKey
    private OrderLineKey id;

    @Column("sku")
    private String sku;

    @Column("quantity")
    private Integer quantity;

    @Column("note")
    private String note;

    @Column("updated_at")
    private Instant updatedAt;

    public OrderLine() {}

    public OrderLine(OrderLineKey id, String sku,
            Integer quantity, String note, Instant updatedAt) {
        this.id = id;
        this.sku = sku;
        this.quantity = quantity;
        this.note = note;
        this.updatedAt = updatedAt;
    }

    public OrderLineKey getId() { return id; }
    public void setId(OrderLineKey value) { id = value; }
    public String getSku() { return sku; }
    public void setSku(String value) { sku = value; }
    public Integer getQuantity() { return quantity; }
    public void setQuantity(Integer value) { quantity = value; }
    public String getNote() { return note; }
    public void setNote(String value) { note = value; }
    public Instant getUpdatedAt() { return updatedAt; }
    public void setUpdatedAt(Instant value) { updatedAt = value; }
}
~~~

The two `public` classes must reside in **two separate Java files**. `Instant` maps to a CQL `timestamp` column (milliseconds); `withTimestamp(long)` accepts a **microsecond** write timestamp. Never populate `updatedAt` with the batch write timestamp unless that is an intentional business requirement.

Point-read repository:

~~~java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderLineRepository
        extends CassandraRepository<OrderLine, OrderLineKey> {
}
~~~

To read multiple lines of an order, query with the full partition key `tenant_id` and `order_id`. `@Version`, batches, and paging do not alter this key-modeling requirement.

## 14. WRITETIME(): Verifying Exact Written Metadata

Reading cells recently updated by a batch:

~~~sql
SELECT line_id, quantity, note, updated_at,
       WRITETIME(quantity) AS quantity_us,
       WRITETIME(note) AS note_us,
       WRITETIME(updated_at) AS updated_at_us
FROM order_lines_by_order
WHERE tenant_id = ? AND order_id = ?;
~~~

| Field | Type / Meaning |
|---|---|
| `quantity` | `int` data |
| `quantity_us` | Microsecond metadata of the `quantity` cell |
| `note` | `text` data |
| `note_us` | Microsecond metadata of the `note` cell |
| `updated_at` | CQL `timestamp` data, read as Java `Instant` |
| `updated_at_us` | Microsecond metadata of the `updated_at` cell |

After a batch with timestamp `T`, if both `quantity` and `note` were written with no overwrites, `WRITETIME(quantity)=WRITETIME(note)=T`. If another writer updates `note` at timestamp `T+1`, the `note` cell has `WRITETIME=T+1` while the `quantity` cell remains `T`.

**Limitations:** `WRITETIME` applies to supported regular CQL cells, not arbitrary queries on primary keys/counters. It also does not provide a full history of overwritten mutations.

### 14.1. Controlled Comparison Experiment

1. Create a brand-new test partition.
2. Write two **different cells** in one batch with `USING TIMESTAMP T`.
3. Query `WRITETIME()` for each cell and compare against `T`.
4. Write one of the cells at `T+1` in a separate request.
5. Re-read: the updated cell's metadata changes, while the untouched cell stays unchanged rather than changing just because they share a Java entity.
6. Never write a test asserting that the later statement in the same batch always wins on equal timestamps.

## 15. Conditional Batches and LWT Are a Different Mechanism

CQL with `IF` uses a **lightweight transaction (LWT)**. Example:

~~~sql
UPDATE orders_by_id
SET status = 'PAID'
WHERE tenant_id = ? AND order_id = ?
IF status = 'NEW';
~~~

The driver returns a result with an `[applied]` column; `false` means the condition failed, whereas a timeout can happen **after the mutation applied and the response was lost**, so a timeout must not be treated as false.

Cassandra supports **conditional CQL batches** with strict server-version constraints on tables/partitions and statements. Do not infer from that capability that `CassandraBatchOperations` automatically handles `@Version` optimistic locking. Also **never combine** arbitrary client-supplied write timestamps with LWT conditional statements.

If the business flow is `NEW → PAID → SHIPPED`, do not put two `UPDATE status` statements into one batch expecting Cassandra to verify `PAID` first. Use CAS/sequencing or an acknowledged workflow; write separate event rows to keep history.

## 16. Event Order Belongs in the Key, Not the Batch Timestamp

If an API needs "the 50 latest events for an order/day", design an event table:

~~~sql
CREATE TABLE order_events_by_day (
    tenant_id uuid,
    order_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY (
        (tenant_id, order_id, event_day),
        occurred_at, event_id
    )
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
~~~

~~~sql
SELECT occurred_at, event_id, event_type, payload
FROM order_events_by_day
WHERE tenant_id = ?
  AND order_id = ?
  AND event_day = ?
LIMIT 50;
~~~

Within **each partition**, results are ordered by **clustering `occurred_at DESC, event_id ASC`**, not by batch `INSERT` order or `event_type` cell write timestamps.

`event_id` acts as a tie-breaker when two events share the exact same timestamp. If strict global business ordering across multiple partitions is needed, build dedicated sequencing/coordination logic rather than using batch write timestamps as a global sequence.

### 16.1. Pagination Does Not Depend on Batch Order

With Spring Data Cassandra, you can read using `Slice<T>` and `CassandraPageRequest`:

~~~java
Slice<OrderEvent> first = repository.findInDay(
        tenantId, orderId, day,
        CassandraPageRequest.first(50));

if (first.hasNext()) {
    Slice<OrderEvent> second = repository.findInDay(
            tenantId, orderId, day,
            first.nextPageable());
}
~~~

This is an **illustrative API usage snippet**: `OrderEvent` and the repository method must be defined for the event table. Paging state is a continuation cursor for the **same query and bind values**, not an immutable snapshot across multiple HTTP requests.

## 17. Consistency Does Not Create Cross-Partition Snapshots

`LOCAL_ONE`, `LOCAL_QUORUM`, and other consistency levels specify replica acknowledgment counts per keyspace replication; they **do not turn a multi-partition logged batch into a globally isolated transaction**.

- Reader A at `LOCAL_ONE` and Reader B at `LOCAL_QUORUM` can observe data at different times.
- `LOCAL_SERIAL`/`SERIAL` is serial consistency for **LWT**, not a setting to "enforce statement order" for regular batches.
- The batchlog helps complete mutations of a logged batch; it does not create a distributed barrier causing every reader to see the new state simultaneously.
- Data between two projection tables can lag or be read at different points in time.

If a reliable source of truth is required, protect the aggregate with CAS/versioning, emit events with stable IDs, update read models idempotently, and track reconciliation/projection-lag metrics.

## 18. TTL, Tombstones, and Batch Costs

A batch can include `DELETE`, or an `UPDATE` setting `null` on a regular column; these operations create **tombstones** carrying write timestamp metadata. On equal timestamps, tombstones take precedence over live cells under conflict resolution rules.

~~~sql
-- DO NOT use as two ordered steps.
BEGIN BATCH USING TIMESTAMP 1795597200123000
    UPDATE order_lines_by_order
    SET note = 'packed'
    WHERE tenant_id = ? AND order_id = ? AND line_id = ?;

    DELETE note FROM order_lines_by_order
    WHERE tenant_id = ? AND order_id = ? AND line_id = ?;
APPLY BATCH;
~~~

If you simply want to delete `note`, write **one `DELETE note` statement** instead of trying to "write then delete" in a batch.

TTL handles data expiration, not ordering between DML statements. When TTLs expire, tombstones and compaction can make subsequent reads costly. A batch deleting thousands of rows does not guarantee immediate disk reclamation.

Monitor p95/p99, partition sizes, tombstones scanned, compaction, repairs, and batch sizes. Oversized batches on hot partitions can spike latency even from a single request.

## 19. Retries, Timeouts, and Idempotency

When `execute(batch)` times out, you cannot assume the batch **has not applied**. The coordinator may already have sent mutations, or the batchlog may be completing missing ones.

| Mutation Type | Is Retry Safe? |
|---|---|
| `INSERT` with same key and stable payload | Usually designable as idempotent; watch concurrent writers |
| Generating a new write timestamp per retry | Can overwrite a logically newer mutation |
| Counter increment | **Not idempotent**; can double-increment |
| List append | Can append duplicates |
| Inserting an event with a new ID each attempt | Can create duplicate event rows |
| LWT timeout | Uncertain whether the condition applied |
| Multi-partition unlogged batch failure | May require reconciling partial writes |

A sound strategy uses **stable command/event IDs**, fixed payloads, stable timestamps when policy requires, bounded retries/backoff, and key-based reconciliation. Never call `setIdempotent(true)` on every batch just because they contain normal `UPDATE`s; evaluate each mutation individually.

## 20. Integration Tests Proving Shared Timestamps

A unit test mocking `CassandraBatchOperations` only proves the service called `withTimestamp`; it does not prove Cassandra actually applied the same metadata. Use a provisioned Cassandra test instance with dedicated schema and fixtures.

### 20.1. JUnit/Java Driver Verifying Two Rows in One Partition

~~~java
package example.orders;

import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class BatchTimestampIntegrationTest {
    @Autowired CqlSession session;

    @Test
    void sameBatchTimestampForTwoRows() {
        UUID tenant = UUID.randomUUID();
        UUID order = UUID.randomUUID();
        UUID line1 = UUID.randomUUID();
        UUID line2 = UUID.randomUUID();
        long micros = 1795597200123456L;

        PreparedStatement insert = session.prepare(
                "INSERT INTO order_lines_by_order " +
                "(tenant_id, order_id, line_id, sku, quantity, note) " +
                "VALUES (?, ?, ?, ?, ?, ?)");

        BatchStatement batch =
                BatchStatement.builder(DefaultBatchType.LOGGED)
                        .addStatement(insert.bind(
                                tenant, order, line1, "SKU-A", 2, "packed"))
                        .addStatement(insert.bind(
                                tenant, order, line2, "SKU-B", 1, "packed"))
                        .setQueryTimestamp(micros)
                        .build();
        session.execute(batch);

        PreparedStatement select = session.prepare(
                "SELECT line_id, quantity, note, " +
                "WRITETIME(quantity) AS quantity_us, " +
                "WRITETIME(note) AS note_us " +
                "FROM order_lines_by_order " +
                "WHERE tenant_id = ? AND order_id = ?");

        List<Row> rows =
                session.execute(select.bind(tenant, order)).all();
        assertEquals(2, rows.size());

        for (Row row : rows) {
            assertEquals(micros, row.getLong("quantity_us"));
            assertEquals(micros, row.getLong("note_us"));
            assertEquals("packed", row.getString("note"));
        }
    }
}
~~~

This test uses **one partition** and two distinct rows, avoiding same-cell contention. Random UUIDs isolate fixtures. **This test has not been executed in STEP 4**; projects must supply a Cassandra test environment, keyspace, schema, and appropriate consistency config.

### 20.2. Testing a Higher Write Timestamp

~~~sql
UPDATE order_lines_by_order
USING TIMESTAMP 1795597200123000
SET quantity = 1
WHERE tenant_id = ? AND order_id = ? AND line_id = ?;

UPDATE order_lines_by_order
USING TIMESTAMP 1795597200123001
SET quantity = 2
WHERE tenant_id = ? AND order_id = ? AND line_id = ?;

SELECT quantity, WRITETIME(quantity)
FROM order_lines_by_order
WHERE tenant_id = ? AND order_id = ? AND line_id = ?;
~~~

With a fresh fixture and no competing writers, expected output is `quantity=2`, `WRITETIME(quantity)=1795597200123001`. These are **two separate requests**; they do not demonstrate intra-batch ordering.

### 20.3. Avoid Writing Misleading Tests About Partial Visibility

For multi-partition logged batches, documentation confirms **there is no cross-partition isolation**, yet a small integration test may *never* catch an intermediate state because the test runs too fast. **Not observing it** does not mean **guaranteed nonexistence**.

To verify under failure, use controlled fault injection/chaos testing, monitor mutations/ACKs, and issue concurrent reads; never test in production and never draw isolation conclusions from a single clean run.

### 20.4. Additional Test Matrix

| Test | What to Verify |
|---|---|
| Same batch, two different cells | Timestamp metadata applied as expected |
| Same cell, equal timestamps | Never assert "later statement wins" |
| Different per-statement timestamps | LWW rules apply, not statement position |
| Multi-table batch | Do not assume a cross-table snapshot |
| Multi-partition unlogged with failure | Partial writes can occur |
| Counter batch retry | Not idempotent |
| Batch with DELETE/TTL | Tombstone scans/retention |
| `@Version` inside `batchOps()` | No automatic optimistic locking |
| Huge batch / hot partition | Batch warnings, p99, timeouts |
| Cursor paging under concurrent writers | No automatic frozen snapshot |

## 21. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking the later statement in a batch wins | Fails on timestamp tie | Write once/cell, or use CAS/event log |
| Treating `updated_at` as write order | Confusing business data with metadata | Use `WRITETIME` to inspect, versioning when needed |
| Passing `toEpochMilli()` to `USING TIMESTAMP` | Off by 1,000x in units | Convert to microseconds |
| Mixing batch-level and statement-level timestamps | Invalid CQL | Pick one timestamping approach |
| Thinking multi-partition logged has snapshots | Readers can observe partial state | Authoritative aggregate and projections |
| Thinking multi-partition unlogged is always atomic | Partial writes possible | Do not use when that guarantee is needed |
| Treating counter batch as exactly-once | Retries double-count | Deduplication/reconciliation |
| Building batches across thousands of partitions | Overloaded coordinator/batchlog | Async writes with bounded concurrency |
| Using `@Version` in a batch expecting CAS | Stale updates are not blocked automatically | Single-entity LWT or conditional CQL |
| Using batches as event logs | Business ordering lost | Append-only rows keyed by clustering columns |
| Raising consistency to force joint visibility | Does not create global transactions | Understand replication/isolation and design read models |
| Querying `WRITETIME(primary key)` arbitrarily | Not a valid CQL capability | Query metadata on regular columns |
| Retrying batches with arbitrary new timestamps | Can overwrite newer data | Idempotency keys and retry policies |
| Setting `LIMIT 50` thinking only 50 cells are scanned | Tombstones still cost I/O | Monitor storage and schema |

## 22. Practice Exercises

### Exercise A — Analyzing Timestamps

~~~sql
BEGIN BATCH USING TIMESTAMP 1795597200123000
    UPDATE order_lines_by_order
    SET quantity = 3
    WHERE tenant_id = ? AND order_id = ? AND line_id = ?;

    UPDATE order_lines_by_order
    SET note = 'ready'
    WHERE tenant_id = ? AND order_id = ? AND line_id = ?;
APPLY BATCH;
~~~

If both commands target the same row yet two different columns, what are `WRITETIME(quantity)` and `WRITETIME(note)` after the batch succeeds with no other writers? Why?

### Exercise B — Same Cell, Same Timestamp

~~~sql
BEGIN BATCH
    UPDATE order_lines_by_order SET note = 'PACKED'
    WHERE tenant_id = ? AND order_id = ? AND line_id = ?;

    UPDATE order_lines_by_order SET note = 'SHIPPED'
    WHERE tenant_id = ? AND order_id = ? AND line_id = ?;
APPLY BATCH;
~~~

Why can't we claim `SHIPPED` is guaranteed to win? Propose **one UPDATE for the final state** or **two event rows** if history is needed.

### Exercise C — Partition Boundaries

Same tenant, three orders `O1/O2/O3`. If a batch writes all three orders, is that one or three partitions? What do logged and unlogged guarantee? Can a reader see new O1 and stale O2 at the same time? If an error occurs midway, how should command IDs handle it?

### Exercise D — Spring API

~~~java
long micros = WriteTimestamp.toEpochMicros(
        Instant.parse("2026-11-25T09:00:00.123Z"));

operations.batchOps()
        .withTimestamp(micros)
        .insert(firstLine, secondLine)
        .execute();
~~~

What is the value of `micros`? Is `updatedAt` automatically set to that instant? Why can't `CassandraBatchOperations` be reused after `execute()`?

### Exercise E — Proper Historical Ordering

Design `order_events_by_day` holding `PACKED`, `SHIPPED`, `DELIVERED` events. Use `(tenant_id,order_id,event_day)` as the partition key and `occurred_at`/`event_id` as clustering columns. Write a query for the 50 latest events and explain why results follow **clustering order**, not batch write timestamps.

### Self-Check Questions

1. When individual timestamps are not specified, which timestamp do mutations in the same batch carry?
2. Is a CQL `timestamp` column mutation metadata?
3. Why shouldn't you assume "the last UPDATE in a batch wins"?
4. Does `withTimestamp(long)` expect milliseconds or microseconds?
5. Can both batch-level and statement-level `USING TIMESTAMP` be set together?
6. Does a multi-partition logged batch have global isolation?
7. What can happen when a multi-partition unlogged batch fails?
8. Is a counter batch idempotent on retry?
9. Does `@Version` automatically protect `CassandraBatchOperations.update(a,b)`?
10. Does `LOCAL_QUORUM` create a cross-table snapshot?
11. Can `WRITETIME(note)` read the entire change history?
12. Why should history be stored by event key rather than batch order?

**Answers:** (1) the same single timestamp; (2) no; (3) timestamp ties/LWW; (4) microseconds; (5) no; (6) no; (7) partial writes; (8) no; (9) no; (10) no; (11) no; (12) batches do not guarantee event ordering.

## 23. Pre-Release Checklist

- [ ] Know **which partition each statement touches** and whether a batch is truly needed.
- [ ] Distinguished LOGGED, UNLOGGED, COUNTER, and atomicity/isolation boundaries.
- [ ] Do not rely on statement order inside a batch to decide the final value.
- [ ] Do not write two conflicting payloads for the same cell/timestamp.
- [ ] If using batch-level `USING TIMESTAMP`, understand every mutation gets identical metadata.
- [ ] Do not mix batch timestamps with per-statement timestamps.
- [ ] Confirmed **microsecond** units for `withTimestamp(long)` and Java Driver.
- [ ] Separated `updated_at`/CQL `timestamp` columns from write timestamps.
- [ ] Do not let untrusted clients choose arbitrary future write timestamps.
- [ ] Do not treat multi-partition logged batches as SQL transactions with global isolation.
- [ ] Do not use multi-partition unlogged batches when cross-partition atomicity is needed.
- [ ] Do not use counter batches for exactly-once counting without deduplication.
- [ ] Do not assume `@Version` automatically gives optimistic locking in `CassandraBatchOperations`.
- [ ] Use CAS/LWT if business conditions must be checked.
- [ ] Have stable command/event IDs, backoff, and a clear retry policy.
- [ ] Do not use giant batches for bulk ingestion or cleanup.
- [ ] For event history, partition/clustering keys reflect the desired query order.
- [ ] Page properly with `Slice`/`nextPageable` and never reuse cursors across different queries.
- [ ] Measured batch size, p95/p99, hot partitions, tombstone scans, and compaction.
- [ ] Have integration tests verifying `WRITETIME`, error/timestamp behavior, and partition scope.
- [ ] Article examples require a dedicated Content QA/CI pass before production use.

## 24. Summary

**Batch timestamps** serve **cell/tombstone conflict resolution**; **CQL `timestamp`** columns store point-in-time data. **Shared timestamps do not create statement ordering.** **Single-partition batches** have partition-scoped atomicity/isolation; **multi-partition logged batches** have batchlog-based atomicity without cross-partition isolation. `CassandraBatchOperations.withTimestamp` does not replace CAS, `@Version`, sound schemas, or query-driven event logs.

## References

- [Apache Cassandra — CQL Data Manipulation and BATCH](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html).
- [Apache Cassandra — CQL Language Specification](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/cql_singlefile.html).
- [Spring Data Cassandra — CassandraBatchOperations API](https://docs.spring.io/spring-data/cassandra/reference/4.5/api/java/org/springframework/data/cassandra/core/CassandraBatchOperations.html).
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html).
- [Spring Data Cassandra — CQL Template](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html).
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/index.html).
- [Apache Cassandra Java Driver 4 — Batch Statements](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/statements/batch/).
- [Apache Cassandra Java Driver 4 — Query Timestamps](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/query_timestamps/).