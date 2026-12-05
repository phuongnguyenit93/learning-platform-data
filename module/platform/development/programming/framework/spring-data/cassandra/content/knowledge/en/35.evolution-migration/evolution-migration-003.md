# Changing a Primary Key with a New Table and Data Migration Workflow in Spring Data Cassandra

In **Apache Cassandra**, the primary key determines how data is partitioned and ordered across the cluster. Therefore, when a **Spring Data Cassandra** application changes its query patterns, "modifying the primary key of a live table" is not like altering a key in a relational database. Cassandra does not support directly altering an existing primary key structure with `ALTER TABLE`. The standard approach is to **create a new table tailored to the new query, migrate data, switch read/write paths, and remove the old table only after verification**.

This lesson belongs to the **Evolution and Migration** chapter and illustrates changing from keying by `order_id` to partitioning by `customer_id`. It covers query-driven table design, Spring Data Cassandra entity mapping, repositories / `CassandraTemplate` / CQL, partition keys, paging, consistency levels, performance bounds, and a recoverable data migration plan.

## 1. Why Must a New Table Be Created?

### 1.1. The Primary Key Is Part of the Storage Structure

CQL distinguishes:

- **Partition key**: determines the partition and the replicas responsible for storing the data. A partition key can consist of one or more columns.
- **Clustering columns**: determine row placement and ordering **within a partition**.
- **Regular columns**: data that can be updated according to Cassandra rules, but does not locate partitions/rows.

Example:

```sql
CREATE TABLE orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    created_at timestamp,
    status text,
    version bigint
);
```

This table is optimized for:

```sql
SELECT order_id, customer_id, created_at, status, version
FROM orders_by_id
WHERE order_id = ?;
```

When the UI needs to "list the newest orders for a customer," querying by `customer_id` does not match the old partition key. You should not work around this with a full-table scan using `ALLOW FILTERING` or expect adding an index to solve every query pattern well. Design a table around the read requirement:

```sql
CREATE TABLE orders_by_customer (
    customer_id uuid,
    created_at timestamp,
    order_id uuid,
    status text,
    version bigint,
    PRIMARY KEY ((customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

New query:

```sql
SELECT created_at, order_id, status, version
FROM orders_by_customer
WHERE customer_id = ?;
```

`customer_id` is the partition key; `created_at` and `order_id` are clustering columns. You can page in clustering order without scanning the entire cluster. Including `order_id` as a clustering column distinguishes two orders created at the same timestamp.

**Note:** In this example, the new table is a **second query-serving table**; you do not necessarily have to remove the `order_id` lookup table. If the product still needs both query patterns, keeping both tables business-consistent is a standard Cassandra denormalization pattern.

### 1.2. Evaluate the New Partition Before Migration

Choosing `customer_id` as the partition key is only sound if partition sizes remain within operational limits. For a customer with millions of orders, the partition can grow too large, slowing down reads, compaction, and repairs. Consider a **time bucket**:

```sql
CREATE TABLE orders_by_customer_month (
    customer_id uuid,
    year_month text,
    created_at timestamp,
    order_id uuid,
    status text,
    version bigint,
    PRIMARY KEY ((customer_id, year_month), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

In return, the application must know which buckets to read; you cannot expect `WHERE customer_id = ?` alone to scan across all months automatically. For "orders in the last 90 days," querying the three or four relevant buckets and merging results in the service can be far better than an unbounded partition.

During planning, explicitly document:

| Factor | Must Specify |
|---|---|
| New query | Which fields, time range, sort order, and page size? |
| Partition key | Is load distributed evenly? Are there hot customers/tenants? |
| Clustering key | Is it unique and immutable? Does it support the desired read order? |
| Data to store | Are all legacy columns needed, or only a query-serving projection? |
| Delete and TTL rules | Are disappeared/relocated rows reflected in the new table? |
| Migration load | How many rows, how many partitions, I/O budget, and deadline? |

## 2. Designing the Migration with Expand -> Migrate -> Contract

A safe primary key change typically consists of these phases:

| Phase | Data and Application | Gate to Advance |
|---|---|---|
| **Expand** | Create the new table and deploy code that understands both old and new schemas; read path stays on the old table. | Schema agreed across the cluster; old path remains healthy. |
| **Capture changes** | Start recording changes occurring after the migration watermark (CDC, event log, or recoverable dual-write). | Reliable offsets/checkpoints with no missed updates or deletes. |
| **Backfill** | Stream historical data, transform to the new key, and write idempotently. | All segments complete and safely re-runnable. |
| **Catch-up / Verify** | Replay changes accumulated during backfill; compare source and target by business key. | Application-level replication lag within threshold; discrepancies resolved. |
| **Cutover** | Gradually shift reads to the new table; monitor discrepancies, latency, and errors. | Canary and real-world verification pass criteria. |
| **Contract** | Retire the old schema after the required rollback and retention windows. | No callers/workers depend on the old table; backups and recovery plan in place. |

```mermaid
flowchart TD
    A[Create new table and deploy compatible code] --> B[Start capturing all changes]
    B --> C[Backfill historical data by partition/token ranges]
    C --> D[Replay and catch up concurrent changes]
    D --> E[Reconcile data and check lag]
    E --> F{Meets acceptance criteria?}
    F -->|No| G[Fix discrepancies; re-run needed segments]
    G --> D
    F -->|Yes| H[Canary reads on new table]
    H --> I{SLOs and data healthy?}
    I -->|No| J[Revert to old read path if still synced]
    I -->|Yes| K[Shift all reads to new table]
    K --> L[Rollback window ends and remove old path]
```

**Capturing changes before starting the backfill** is crucial: scanning historical data can take hours or days. If you only copy a snapshot and switch reads, writes/updates/deletes occurring during the copy will not automatically appear in full in the new table.

## 3. Mapping Both Structures in Spring Data Cassandra

Do not edit `@PrimaryKey` on the entity currently running in production and deploy it immediately while the new table is still empty. During migration, map the **two tables with two separate entities** and maintain two separate access paths for a controlled rollout.

Example model for the new table using Spring Data Cassandra:

```java
import java.io.Serializable;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.Table;

@PrimaryKeyClass
public class OrderByCustomerKey implements Serializable {
    @PrimaryKeyColumn(
        name = "customer_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID customerId;

    @PrimaryKeyColumn(
        name = "created_at", ordinal = 1,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private Instant createdAt;

    @PrimaryKeyColumn(
        name = "order_id", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.ASCENDING)
    private UUID orderId;

    // Constructors, getters, equals, and hashCode using all three key columns.
}

@Table("orders_by_customer")
public class OrderByCustomer {
    @PrimaryKey
    private OrderByCustomerKey key;

    @Column("status")
    private String status;

    @Column("version")
    private Long version;

    // Constructors, getters, and setters for the mapping framework.
}
```

This snippet shows the core structure; in real usage, complete the constructors, accessors, `equals`/`hashCode` for the composite key, and test the mapping. Annotation/import names must match your Spring Data version.

The new repository can be declared as:

```java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Pageable;

public interface OrderByCustomerRepository
        extends CassandraRepository<OrderByCustomer, OrderByCustomerKey> {
    Slice<OrderByCustomer> findByKeyCustomerId(UUID customerId, Pageable page);
}
```

To fetch subsequent pages, use Cassandra's paging state mechanism via `CassandraPageRequest` / `Slice.nextPageable()` appropriate for your Spring Data Cassandra version; do not simulate arbitrary offsets. Test derived queries using property names like `key.customerId` on your specific repository version. If explicit CQL/CL/paging-state control is needed, declare `@Query` matching the primary key or use `CassandraTemplate` / `CqlSession`.

**Schema management:** place CQL migrations in a versioned schema deployment workflow; wait for schema agreement before sending traffic. In production, never enable automatic `DROP/RECREATE` table modes to alter keys, as that can destroy data. `CREATE TABLE IF NOT EXISTS` only avoids errors if the table already exists; **it does not verify that the existing schema matches the desired definition**.

## 4. Concurrent Write Path: Mechanism to Prevent Lost Changes

### 4.1. Two Common Patterns

**Pattern A — Event/CDC driving asynchronous new-table updates.**

The application writes to the current data source and emits changes through a **durable** channel: a business event log, an appropriate transactional outbox, or Cassandra CDC with a pipeline verified for your version and infrastructure. Consumers project events to the new table with checkpoints, retries, and replay support.

**Pattern B — Reconciled dual-write.**

During a transition window, the service writes to both the old and new tables. This is intuitive, but two write calls **do not form an automatic transaction across two partitions**. A request may succeed on the old table and fail on the new table, or vice versa. Therefore, record state/intent durably enough to recover, rather than merely catching and ignoring errors with `try/catch`.

```mermaid
flowchart LR
    A[API / message] --> B[Canonical write / durable change log]
    B --> C[Old table: orders_by_id]
    B --> D[Checkpointed change stream]
    D --> E[Idempotent projection worker]
    E --> F[New table: orders_by_customer]
    F --> G[Canary reads and reconciliation]
```

Nothing automatically provides *end-to-end exactly-once* guarantees when source and target are independent. The practical design is **at-least-once delivery + idempotent transformations + discrepancy detection**. If using CDC, explicitly verify log retention, ordering guarantees, and disconnect handling in your pipeline; never assume every Cassandra deployment provides a complete ready-made CDC stream out of the box.

### 4.2. Example Writing a Projection from a Stable Event

Suppose `customer_id` and `created_at` are immutable for an order, and the event carries `order_id`, `status`, and `version`:

```java
import java.time.Instant;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import org.springframework.stereotype.Service;

@Service
public class OrderProjectionWriter {
    private final CqlSession session;
    private final PreparedStatement upsert;

    public OrderProjectionWriter(CqlSession session) {
        this.session = session;
        this.upsert = session.prepare(
            "INSERT INTO orders_by_customer " +
            "(customer_id, created_at, order_id, status, version) " +
            "VALUES (?, ?, ?, ?, ?)");
    }

    public void apply(
            UUID customerId, Instant createdAt, UUID orderId,
            String status, long version) {

        session.execute(
            upsert.bind(customerId, createdAt, orderId, status, version)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
                .setIdempotent(true));
    }
}
```

This example is **only safe when retries of the same event keep identical keys and payload**, and when no older event is replayed after a newer event in a way that overwrites state. `version` here is just a data column; Cassandra **does not automatically check** that `version` increases before upserting. When consumers can receive out-of-order events, use one of these mechanisms:

- Guarantee per-`order_id` ordering in the pipeline, controlling replays and applied state.
- Use **application-managed write timestamps** with a monotonic per-key rule, thoroughly testing interactions with tombstones, TTLs, clocks, and tie-breakers; never regenerate different timestamps for the same event.
- Use conditional updates/LWT or an explicit version check if cost and data model allow; do not scatter `IF` clauses everywhere without calculating contention.
- Maintain a source of truth holding the latest state and have workers **reconcile the projection** from it when drift is detected, using a protocol that prevents stale values from overwriting newer ones.

Do not treat `.setIdempotent(true)` as a solution for event ordering. That flag only tells the driver that re-executing the **same statement** is considered safe by the application; it does not provide CAS, transactions, or version checks.

### 4.3. Key Changes, Updates, and Deletes

In the new table, the key consists of `customer_id`, `created_at`, and `order_id`. If an order moves to a different customer or its creation timestamp is corrected, that is a **row relocation**, not a regular column update.

The workflow must specify:

1. Looking up/recording the **full old key** of the projection.
2. Deleting the row at the old key and inserting the row at the new key.
3. Supporting idempotent retries and reconciliation when either operation fails.
4. Blocking old events from recreating the deleted row at the old key using appropriate version/tombstone rules.

```sql
DELETE FROM orders_by_customer
WHERE customer_id = ?
  AND created_at = ?
  AND order_id = ?;

INSERT INTO orders_by_customer
    (customer_id, created_at, order_id, status, version)
VALUES (?, ?, ?, ?, ?);
```

These two statements may touch **two different partitions**; executing them separately or in a small logged batch carries distinct trade-offs and does not provide relational transaction isolation. For business deletes, the pipeline must emit an explicit **delete event** or terminal status. If you only backfill live rows and ignore deletes, rows deleted in the source can linger in the target.

## 5. Historical Backfill Without Overloading Cassandra

### 5.1. Splitting Work by Partition/Token Ranges

Backfilling reads a large volume of data, transforms each row into the new primary key, and writes to the new table. **Do not** run a single `SELECT *` and load the entire table into application memory. Use specialized tools (such as the Spark Cassandra Connector or checkpoint-capable data pipelines) or workers split across **token ranges** with bounded concurrency and paging.

For the source table `orders_by_id` using the standard Murmur3 partitioner, an illustrative range scan:

```sql
SELECT order_id, customer_id, created_at, status, version
FROM orders_by_id
WHERE token(order_id) > ?
  AND token(order_id) <= ?;
```

This is an intentional **token-range scan** for offline migration work. It differs from regular online partition-key API queries and should not serve user-facing screens. Bound token ranges and worker allocation carefully; specifically, the wrap-around interval of the token ring must be split into valid ranges rather than assuming one linear comparison covers every token.

**Checkpointing:** explicitly persist completion status per token range and durable markers owned by the backfill system. Java Driver paging states are opaque, tied to query context, and may not stay compatible long-term across upgrades or topology changes; do not treat them as permanent checkpoints across deployments. If a job aborts mid-range, the easiest correctness guarantee is re-running the **entire range** with idempotent mutations and reasonably sized ranges.

### 5.2. Processing a Token Range via the Java Driver

The following example illustrates **a single sequential worker** without holding all rows in RAM. In production, use a worker pool with backpressure, bounded retries, token-range checkpoints, and load monitoring:

```java
import java.time.Instant;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class OrdersBackfillRange {
    private final CqlSession session;
    private final OrderProjectionWriter projectionWriter;
    private final PreparedStatement scanRange;

    public OrdersBackfillRange(
            CqlSession session, OrderProjectionWriter projectionWriter) {
        this.session = session;
        this.projectionWriter = projectionWriter;
        this.scanRange = session.prepare(
            "SELECT order_id, customer_id, created_at, status, version " +
            "FROM orders_by_id " +
            "WHERE token(order_id) > ? AND token(order_id) <= ?");
    }

    public long migrateRange(long startExclusive, long endInclusive) {
        var statement = scanRange.bind(startExclusive, endInclusive)
            .setPageSize(500);

        AsyncResultSet page = session.executeAsync(statement)
            .toCompletableFuture()
            .join();

        long processed = 0;
        while (true) {
            for (Row row : page.currentPage()) {
                UUID orderId = row.getUuid("order_id");
                UUID customerId = row.getUuid("customer_id");
                Instant createdAt = row.getInstant("created_at");
                String status = row.getString("status");
                Long version = row.isNull("version")
                    ? null : row.getLong("version");

                // Require a policy for records missing new key fields.
                if (customerId == null || createdAt == null ||
                    version == null) {
                    throw new IllegalStateException(
                        "Invalid source row: " + orderId);
                }

                projectionWriter.apply(
                    customerId, createdAt, orderId, status, version);
                processed++;
            }

            if (!page.hasMorePages()) {
                break;
            }
            page = page.fetchNextPage().toCompletableFuture().join();
        }
        return processed;
    }
}
```

**Intentional limitation of the example:** processing each row synchronously is not an optimal throughput model; it simply clarifies multi-page iteration and key transformation. Do not launch unbounded parallel token ranges arbitrarily. If a row fails, route it to **quarantine/dead-letter** or halt and fix data per policy—never skip silently. In production, transient errors must retry with backoff while preserving source data and avoiding overload-induced failures.

### 5.3. Volume and Metrics to Monitor

| Metric | Purpose |
|---|---|
| Completed / total token ranges | Track progress resumable after restarts. |
| Rows scanned, transformed, written | Detect dropped rows caused by mapping/filters. |
| Invalid / quarantined rows | Track records missing new key fields, type mismatches, or rule violations. |
| Read/write p95–p99, timeouts, retries | Check whether backfill impacts primary traffic. |
| Pending compactions, disk I/O, CPU, GC, network | Detect cluster saturation. |
| Change stream lag / offset | Check how close the new table is to catching up with live writes. |
| Mismatch count and mismatch age | Assess data reliability before cutover. |

Throttle backfill speed based on cluster load; reduce concurrency during peak hours. Avoid **large cross-partition batches**: `BATCH` is not a bulk-import tool, and logged batches add batchlog overhead. When writing to many independent partitions, use prepared statements, bounded concurrency, and backpressure unless explicit atomicity is required.

## 6. Data Pitfalls: TTL, Tombstones, Timestamps, and Change Ordering

### 6.1. TTL and Expiring Data

If the old table uses TTL, copying values and writing them fresh **does not automatically preserve the original expiration time**. For example, if a row has 5 minutes left to live while the worker writes to the new table with `USING TTL 86400`, the copy survives an extra day.

For regular columns, Cassandra supports querying metadata such as:

```sql
SELECT order_id, status, TTL(status), WRITETIME(status)
FROM orders_by_id
WHERE order_id = ?;
```

`TTL(status)` indicates the remaining time-to-live of a TTL-bearing value and may return `null` if the column has no TTL; `WRITETIME(status)` returns the column's write timestamp in microseconds when applicable. Do not infer from **one column's** TTL that every column/row shares the same expiration policy; do not apply these functions directly to primary key components. Reading and writing happen at different times, so remaining TTL must be adjusted or replaced with an **immutable business `expireAt` timestamp**.

If strict lifetime preservation is required, design an explicit TTL/tombstone policy and test with records close to expiration; a simple snapshot copy is usually insufficient.

### 6.2. Deletes Can Disappear from Snapshots

A table scan only sees rows currently readable. It **does not show all deletions** that occurred beforehand. If a snapshot is copied and a delete happens during backfill, the target must receive the delete event emitted after the capture watermark. If deletes are missed, reconciliation against the source of truth must detect and remove extra rows in the new table.

In Cassandra, deletes rely on **tombstones** and timestamps to reconcile writes/deletes. Replaying an old upsert with a "newer" timestamp can resurrect deleted data unintentionally. Never force `USING TIMESTAMP` or reorder event history without understanding last-write-wins, clock skew, tombstones, and writer clocks.

### 6.3. Out-of-Order Updates

Suppose an order's history is:

```text
v1: CREATED
v2: PAID
v3: SHIPPED
```

If the consumer processes `v3` and later replays `v1`, and both use default upserts, the projection risks ending up at `CREATED`. Simply having a `version=1` or `version=3` column does not stop this bug unless **write rules enforce version ordering**.

A sound workflow must specify:

- Which state and version the source of truth holds.
- How per-`order_id` event ordering is preserved or recovered.
- Behavior for duplicate events, stale events, missing events, and conflicts.
- How timestamps, TTLs, and deletes are handled during replay.
- How the new table is rebuilt/reconciled if an errant event is applied.

LWT can be considered when sequential conditional updates on **the same partition** are needed, but it carries Paxos overhead and does not span transactions across old table, new table, and broker. For independent projection tables, an ordered event stream, idempotency, and a rebuild mechanism are usually easier to operate than letting every consumer contend via LWT.

## 7. Reconciliation Before Switching Read Paths

Do not simply check `COUNT(*)` on both tables and declare migration complete. The two tables have different primary keys; identical row counts can still **miss one order and include an extra one**. In Cassandra, a full-table `COUNT(*)` on large tables also creates unnecessary load.

Split reconciliation into three layers:

### 7.1. Structural Reconciliation

- The new table exists and schema agreement holds across nodes.
- Data types, partition/clustering keys, clustering order, and Spring Data mappings match the queries.
- Online query plans do not scan the cluster; do not rely on `ALLOW FILTERING` to serve order pages.
- Large customers / hot partitions have bucketing or access limits in place.

### 7.2. Data Reconciliation

For a source set frozen at a watermark or after the change stream catches up:

1. Read each `order_id` from the source in checkpointed segments.
2. Compute the **target key**: `(customer_id, created_at, order_id)`.
3. Query that exact key from the target and compare `status`, `version`, and preserved business fields.
4. Classify discrepancies: present in source but missing in target, present in target but missing in source, payload mismatch, or key mismatch due to customer/timestamp updates.
5. Verify deletes and TTLs per policy, avoiding comparing two snapshots taken at different times as if they were a transactional snapshot.

Example query checking one row in the target:

```sql
SELECT status, version
FROM orders_by_customer
WHERE customer_id = ?
  AND created_at = ?
  AND order_id = ?;
```

Because the target may retain **extra rows** from deletes or key relocations, scanning only the source is insufficient. Add a target scan or sampling job that looks up `order_id` back in the source of truth to detect orphaned rows; for large datasets, use checkpointed segments and load throttling.

### 7.3. Application-Behavior Reconciliation

Canary-read for a small percentage of users and compare answers across both query paths (or verify correctness against business rules when response shapes differ). Compare:

- List of `order_id` values within a defined time window.
- `created_at DESC, order_id ASC` ordering and page boundaries.
- Customers with zero orders: empty result, no cross-partition leakage.
- Orders changing state or deleted mid-migration.
- p95/p99 latency, timeouts, row/partition sizes, and cluster pressure.

Only increase traffic after both data and operational metrics meet defined thresholds. If the new read goal differs from the old query, design an independent verification **oracle** rather than mechanically comparing two APIs with different schemas.

## 8. Cutover, Observability, and Rollback

### 8.1. Feature Flag for the Read Path

The application can maintain both query paths:

```java
public interface OrderQueryService {
    // Old read path by orderId or corresponding legacy projection.
    OrderView findById(java.util.UUID orderId);
    // New read path by customerId using Cassandra paging.
    OrderSlice findRecentByCustomer(java.util.UUID customerId, String cursor);
}
```

This is an **illustrative interface**; `OrderView` and `OrderSlice` are project-defined DTOs. The key point: the new flow must be independently configurable/feature-flagged, instrumented with metrics, and reversible back to the old flow if data falls short.

Canary plan:

1. Read the new table in shadow mode, comparing against the source while still returning results from the stable path.
2. Enable for a small subset of users/tenants; inspect discrepancies and p95/p99.
3. Ramp percentages at pre-defined milestones, keeping the old path updated during the rollback window.
4. Shift 100% of traffic only when change stream lag is low and critical discrepancies are zero.
5. Monitor continuously during the post-cutover observation period.

**Rollback is not just flipping a feature flag:** if you stop updating the old table immediately at cutover, reverting to the old table can lose recent updates. A read-path rollback is only safe while **the old table remains synchronized** or a data-replay plan from the source of truth is ready.

### 8.2. When Can the Old Table Be Dropped?

Execute **Contract** only when:

- All application versions, background jobs, and consumers no longer touch the old schema.
- Reconciliation has remained clean over a sufficiently long observation window.
- Alternative rollback or recovery mechanisms are verified, or the rollback window has officially closed per operational decision.
- Backups, retention, TTLs, audits, and data restoration satisfy system policy.
- Removing old code, old schema, and old data is planned across separate deployments.

`DROP TABLE` is destructive, so it is never part of an automatic "read cutover succeeded" step. Dropping the table must be scheduled and gated independently.

## 9. Mandatory Migration Test Scenarios

| Scenario | Expected Outcome |
|---|---|
| Backfill 0 rows | Worker completes cleanly, no null/token errors, valid checkpoint. |
| Multi-page backfill across many partitions | No dropped or duplicated rows; token ranges safely re-runnable. |
| Two orders with identical `created_at` for one customer | Clustering key `order_id` distinguishes both rows. |
| A customer with a very large partition | Measure paging, latency, memory, and choose appropriate bucketing. |
| New write during backfill | Event/dual-write delivers row to new table; no reliance on stale snapshot. |
| Status update during backfill | Version/event ordering preserves final state; stale snapshot does not overwrite. |
| Delete during backfill | Target does not retain deleted row after catch-up and reconciliation. |
| `customer_id` or `created_at` changes | Deletes old projection key, writes new key, leaves no orphaned row. |
| Duplicate event delivery | Produces identical outcome; cursors and keys stay stable. |
| Out-of-order event delivery | Newer state is not rolled back by older version. |
| Soon-to-expire TTL | Does not extend lifetime beyond data policy. |
| Cassandra node loss/timeout during backfill | Job retries within bounds without corrupting checkpoints; uncertain writes reconciled. |
| Canary and read-path rollback | Data remains accurate; old table stays updated if rollback is planned. |

Integration tests against real Cassandra (e.g., Testcontainers) are ideal for verifying CQL, mappings, paging, TTLs, and idempotent operations; conclusions about load and multi-node clusters require an appropriate cluster topology. Never use a mock repository to claim a migration preserves distributed consistency.

### Checking Consistency Conditions

In an environment with RF=3 in one datacenter, `LOCAL_QUORUM` reads and writes can help increase visibility of recently acknowledged writes. Still, **there is no multi-table transaction** just because both requests use quorum. You must verify business-level synchronization, replayability, idempotency, and timestamp/concurrency rules.

## 10. Common Pitfalls

**"Changing `@PrimaryKey` on the entity makes Cassandra alter the key."** Mapping only tells Spring how to represent the schema. It does not redistribute existing data or rebuild rows into new partitions.

**"`ALTER TABLE` will change the partition key."** Cassandra does not allow altering primary key components this way. A new table and data pipeline are required.

**"Running `SELECT *` then `INSERT` is enough."** The query can be huge, exhaust memory, lack safe checkpoints, and miss concurrent updates/deletes.

**"Dual-writing two tables will succeed or fail together."** Independent writes can partially succeed. Small logged batches offer certain atomicity guarantees for application, yet **do not provide cross-partition isolation** and do not cover brokers or external systems.

**"Having a `version` column automatically blocks old events."** Cassandra does not enforce version ordering unless the write statement explicitly implements that rule.

**"Setting the new TTL equal to the original TTL preserves the expiration date."** TTL counts from the new write; preserving the expiration date requires computing remaining lifetime or storing a business expiry timestamp.

**"Matching row counts means we're done."** Two datasets can have different missing and extra rows while totaling the same count. Verify by key and contents.

**"Right after cutover we can drop the old table."** Doing so destroys the rollback window and can eliminate the reconciliation/recovery source.

## 11. Pre-Production Checklist

- [ ] Fully specified new queries, partition/clustering keys, ordering, and paging.
- [ ] Evaluated partition sizes/hot keys, bucketing, and appropriate consistency levels.
- [ ] Created new table and separate entity/repository/template mappings without breaking old schema.
- [ ] Versioned schema migrations with schema agreement checks and code deployment rollback.
- [ ] Started capturing changes before backfill with durable offsets/checkpoints handling updates and deletes.
- [ ] Backfill uses token ranges, paging, bounded concurrency, and idempotent retries; tracks progress and dead-letter/quarantine.
- [ ] Event ordering, version, and timestamp rules prevent old writes from overwriting newer ones.
- [ ] Clarified TTL/tombstone policies, deletes, and updates to columns forming the new key.
- [ ] Implemented business-key reconciliation (missing rows, extra rows, payload diffs), not just `COUNT(*)`.
- [ ] Canary/shadow reads have dashboards for discrepancies, latency, error rate, migration lag, and halt thresholds.
- [ ] Rollback is genuinely safe because the old path stays synced or a data replay plan exists.
- [ ] Tests cover empty data, multi-page scans, replays, concurrent writes, timeouts, deletes, and TTLs.
- [ ] Old table removal is scheduled only after all callers depart and the recovery window closes.

**Conclusion:** Changing a primary key in **Spring Data Cassandra** is a **data model and access-path migration**, not an in-place annotation or schema edit. The durable approach is **design new query-driven table -> capture changes -> checkpointed backfill -> sync and reconcile -> gradual cutover -> preserve rollback capability -> controlled cleanup of the old table**. Throughout, account for partition keys, consistency levels, paging, idempotency, and operational costs of Cassandra as a distributed database.
