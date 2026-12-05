# Updating Multiple Denormalized Tables and Handling Drift

In Apache Cassandra, data is typically **intentionally duplicated across multiple tables to serve different query patterns**. An order may appear simultaneously in an order-ID lookup table, a customer order listing table, and a status-tracking table. This design ensures each query reads the right partition, while introducing an important responsibility for a Spring Data Cassandra application: **a business state change must propagate to all related projections, even when part of the write flow fails**.

This lesson belongs to the **Application Design** chapter of **SPRING_DATA_CASSANDRA**. The focus is combining query-driven table design with entity mapping, repositories, `CassandraTemplate`/CQL driver, consistency levels, batches, retries, drift detection, and repair. Strategies are presented around the guarantees Cassandra actually provides, without assuming multi-partition ACID transactions like relational databases.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Identify which table holds canonical state and which tables act as query-serving projections.
2. Design partition keys, clustering keys, and buckets for denormalized tables.
3. Build create/update/delete flows for projections, including cases where a query key changes.
4. Distinguish **logged batches**, **unlogged batches**, consistency levels, and **lightweight transactions (LWT)**; choose the right scope for each.
5. Design safely replayable write operations tolerant of timeouts, duplicate events, and out-of-order delivery.
6. Detect, measure, and repair data drift using load-bounded reconciliation.
7. Verify both business outcomes and constraints around performance, tombstones, and hot partitions.

## 2. Why Multi-Table Updates Are a Distinct Problem in Cassandra

Cassandra organizes data by **partition key** and optimizes reads/writes when queries specify the target partition. Instead of relying on multi-table `JOIN`s, applications maintain multiple representations of the same entity.

For example, an ordering system needs three queries:

| Business Query | Serving Table | Primary Access Key |
|---|---|---|
| View order details from `order_id` | `orders_by_id` | `order_id` |
| List a customer's orders, newest first | `orders_by_customer` | `customer_id`, then `created_at` |
| List orders by status on an order creation day | `orders_by_status_day` | `status` and `day`, then `created_at` |

When order `O-123` transitions from `PAID` to `SHIPPED`, the system may need to:

- Write the new status to `orders_by_id`.
- Update the `status` attribute in `orders_by_customer`.
- Delete the row in the `PAID` partition of `orders_by_status_day`.
- Insert a row into the `SHIPPED` partition of `orders_by_status_day`.

These operations can span **multiple partitions**. If the application or network fails mid-flow, users might see `SHIPPED` on the details screen while the order still appears in the `PAID` list.

This is **drift across projections** (projection drift), distinct from replicas within *a single partition* converging. Cassandra's consistency levels and replica repair do not automatically know that rows in different tables must reflect the same order.

### A Useful Mental Model

`orders_by_id` is the **canonical source** in this example. The other two tables are **projections** that can be rebuilt from canonical data and required metadata. This role assignment is an application design decision, not something Cassandra infers from table names.

~~~mermaid
flowchart TD
    A["Order change command"] --> B["Write canonical state: orders_by_id"]
    B --> C["Update orders_by_customer"]
    B --> D["Delete old status row"]
    B --> E["Insert new status row"]
    C --> F["Verify / reconcile"]
    D --> F
    E --> F
    B --> F
    F -->|Drift detected| G["Replay projection repair"]
~~~

With a single canonical record, the application must **explicitly define how projections sync and recover**. If all three tables could independently mutate business state, conflict resolution becomes far harder.

## 3. Design Query-Driven Tables Before Writing Code

The example uses the three CQL tables below. Column names are illustrative conventions; when deploying, also specify keyspace, replication factor, record volume, and real traffic characteristics.

~~~sql
CREATE TABLE orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    created_at timestamp,
    status text,
    total_amount decimal,
    updated_at timestamp,
    version bigint
);

CREATE TABLE orders_by_customer (
    customer_id uuid,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    version bigint,
    PRIMARY KEY ((customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);

CREATE TABLE orders_by_status_day (
    status text,
    day date,
    created_at timestamp,
    order_id uuid,
    customer_id uuid,
    total_amount decimal,
    version bigint,
    PRIMARY KEY ((status, day), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
~~~

### Meaning of the Keys

- `orders_by_id`: one partition per `order_id`, suited when the order ID is known.
- `orders_by_customer`: partitioned by `customer_id`, ordered inside by creation time. Adding `order_id` disambiguates two orders sharing the same `created_at`.
- `orders_by_status_day`: partitioned by `(status, day)`; `day` is **the order creation date under a consistent timezone rule**. When `status` changes, the partition location changes. This table answers "orders with status X created on day Y," **not** "orders that transitioned to status X on day Y."

Example corresponding queries:

~~~sql
SELECT * FROM orders_by_id
WHERE order_id = ?;

SELECT * FROM orders_by_customer
WHERE customer_id = ?
LIMIT 30;

SELECT * FROM orders_by_status_day
WHERE status = ? AND day = ?
LIMIT 50;
~~~

These queries specify full partition keys; no `ALLOW FILTERING` is needed to find orders by the designed criteria.

**Note on large and hot partitions:** `orders_by_customer` can produce huge partitions for customers with millions of orders. Likewise, `(status, day)` can become a hot partition on high-volume days. In such cases, use finer time buckets or add a `shard` to the partition key, such as `((status, day, shard), created_at, order_id)`, while accepting that queries must read and merge across shards. Choose bucket sizes based on measured record counts, data size, throughput, and latency bounds—never a universal constant.

**Do not add tables merely to keep an extra copy.** Every auxiliary table adds write amplification, storage footprint, tombstones, reconciliation work, and schema-migration overhead. Create a table only if it serves a clearly valuable query pattern.

## 4. Establish Invariants and Consistency Contracts

Before coding, write down the **business invariant**:

> For every `order_id` existing in the canonical table, the customer projection and status projection must eventually reflect the same status and version; only one valid status entry is retained per the query design.

The word **"eventually"** here is intentional. In a distributed system, there may be a window where projections lag behind canonical data. The read contract must state who tolerates that lag and who must read from the canonical table.

Suggested role split:

| Decision | Rule |
|---|---|
| Canonical data source | `orders_by_id` is the authority confirming business state |
| Stable identifier | `order_id` never changes; retried create requests preserve the same ID/idempotency key |
| Business clock | `version` increments on each accepted state transition |
| Metadata for repairs | Preserve `created_at`, `customer_id`, `day`, and old/new status in events or change history as needed |
| Reads requiring just-confirmed state | Prefer the canonical table with an appropriate consistency level |
| List/summary reads | Read projections and accept the documented lag |
| Projection sync failures | Record for retry and reconciliation; never silently treat as synced |

Cassandra uses per-cell timestamps to resolve concurrent writes via *last-write-wins* (outside supported conditional mechanisms). **Merely adding a `version` column does not make Cassandra block an older version write from overwriting a newer one.** To rely on versions, the application must check versions during writes, serialize processing per order, or rebuild from the canonical source on drift.

## 5. Approaches to Implementing Multi-Table Updates

There are three main patterns; they can be combined depending on SLAs and complexity.

### 5.1. Synchronous Multi-Table Writes Within the Same Request

The request writes the canonical table, then writes each projection, returning success only after the required operations are acknowledged.

**Advantage:** straightforward to reason about; once a request succeeds, tables are generally updated on that write path.

**Limitation:** if the canonical write succeeds but a projection write fails or the client times out, the system is left out of sync. A timed-out request does not prove writes failed: one or more writes may have been accepted by Cassandra.

Suitable when projection count is small, traffic is moderate, **safe retries + reconciliation** exist, and the added write latency fits the SLA.

### 5.2. Write Canonical Source, Update Projections Asynchronously

Typical flow:

1. Confirm the transition on the canonical table.
2. Emit a durable signal of the change (such as via properly operated CDC or a guaranteed event-publishing mechanism).
3. Consumers receive events and update projections by `order_id` and `version`.
4. Retry on transient failures; route unprocessable events to an error/reconciliation channel.

~~~mermaid
sequenceDiagram
    participant API as Order API
    participant C as Canonical table
    participant S as Change stream
    participant P as Projection worker
    participant V as Query tables
    API->>C: Write canonical state
    C-->>API: Write acknowledged
    C-->>S: Durable change signal
    S->>P: Deliver event (may duplicate)
    P->>V: Upsert / delete projection
    P-->>S: Ack after processing
    Note over P,V: Retries, ordering control, and reconciliation
~~~

**Critical detail:** calling a message broker **after** writing Cassandra and assuming both steps form "one transaction" leaves a gap if the process crashes between steps. When using an outbox or CDC, verify the solution's exact guarantees: where events live, durability, ordering, replay semantics, duplicates, backlog, and crash recovery. Never assume a separate outbox table in Cassandra automatically shares an ACID transaction with the canonical table.

This pattern fits when **eventual consistency** is acceptable and API latency must be decoupled from multi-table update cost.

### 5.3. Using CQL Batches for a Bounded Group of Mutations

CQL offers `LOGGED BATCH` and `UNLOGGED BATCH`. A **logged batch** uses a batch log so mutations in the batch are eventually applied together assuming the cluster can recover; it **does not provide read isolation** and does not turn multiple partitions into a relational transaction with business-level rollback.

~~~sql
BEGIN LOGGED BATCH
    UPDATE orders_by_customer
    SET status = ?, version = ?
    WHERE customer_id = ? AND created_at = ? AND order_id = ?;

    DELETE FROM orders_by_status_day
    WHERE status = ? AND day = ? AND created_at = ? AND order_id = ?;

    INSERT INTO orders_by_status_day (
        status, day, created_at, order_id, customer_id, total_amount, version
    ) VALUES (?, ?, ?, ?, ?, ?, ?);
APPLY BATCH;
~~~

This CQL snippet illustrates **grouping projection mutations** on a status transition; placeholders must be bound in matching order. There is no guarantee that concurrent readers never observe an intermediate state.

| Mechanism | Notable Guarantee | What Not to Infer |
|---|---|---|
| Individual writes at `LOCAL_QUORUM` | Each write is acknowledged by required replicas in the local DC | Not atomic/synchronized across tables |
| `LOGGED BATCH` | Batch log supports mutation-set atomicity in the sense of **eventually all applied** | No isolation, business rollback, or cross-partition read-modify-write transactions |
| `UNLOGGED BATCH` | Sends grouped mutations without a batch log | Lacks logged batch atomicity guarantees; do not use to "fix" drift |
| LWT with `IF` | Condition checked via consensus within supported scope/operation | Does not automatically protect projections in other partitions |

Keep batches **small and intentional**, measuring latency and affected partition count. Large multi-partition batches overload coordinators and the batch log; **batches are not a general bulk-insert optimization**. For independent multi-partition writes, separate concurrency-controlled writes are usually more efficient. When all mutations target the same partition appropriately, performance and atomicity characteristics differ from cross-partition batches, though Cassandra's bounds still apply.

## 6. Implementing with Spring Data Cassandra

### 6.1. Canonical Source Mapping and Repository

Spring Data Cassandra simplifies entity mapping and primary-key access. With modern Java, immutable entities can be declared as records if your Spring Data version supports record mapping.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public record OrderById(
    @PrimaryKey("order_id") UUID orderId,
    @Column("customer_id") UUID customerId,
    @Column("created_at") Instant createdAt,
    @Column("status") String status,
    @Column("total_amount") BigDecimal totalAmount,
    @Column("updated_at") Instant updatedAt,
    @Column("version") long version
) {}
~~~

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderByIdRepository
        extends CassandraRepository<OrderById, UUID> {
}
~~~

The application can read current state via `repository.findById(orderId)`. Note the distinction: `repository.save(entity)` is a standard write/upsert; it **does not automatically run `IF NOT EXISTS` or check versions**. Where duplicate creation or stale overwrites must be prevented, use conditional CQL or appropriate concurrency controls.

Both projection tables have composite primary keys; you can create entities with `@PrimaryKeyClass`, `@PrimaryKeyColumn`, and dedicated repositories. The example below focuses on the mutation flow so the keys each query must supply remain explicit, using the DataStax Java Driver `CqlSession` managed by Spring. For custom CQL, you can also use `CqlTemplate`/`CassandraTemplate` where those APIs fit.

### 6.2. Projection Writer with Explicit Keys

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.time.LocalDate;

public final class OrderProjectionWriter {
    private final CqlSession session;
    private final PreparedStatement upsertCustomer;
    private final PreparedStatement upsertStatus;
    private final PreparedStatement deleteOldStatus;

    public OrderProjectionWriter(CqlSession session) {
        this.session = session;
        this.upsertCustomer = session.prepare("""
            INSERT INTO orders_by_customer
                (customer_id, created_at, order_id, status,
                 total_amount, version)
            VALUES (?, ?, ?, ?, ?, ?)
            """);
        this.upsertStatus = session.prepare("""
            INSERT INTO orders_by_status_day
                (status, day, created_at, order_id,
                 customer_id, total_amount, version)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """);
        this.deleteOldStatus = session.prepare("""
            DELETE FROM orders_by_status_day
            WHERE status = ? AND day = ?
              AND created_at = ? AND order_id = ?
            """);
    }

    public void upsertCurrent(OrderById order, LocalDate day) {
        session.execute(upsertCustomer.bind(
            order.customerId(), order.createdAt(), order.orderId(),
            order.status(), order.totalAmount(), order.version()));

        session.execute(upsertStatus.bind(
            order.status(), day, order.createdAt(), order.orderId(),
            order.customerId(), order.totalAmount(), order.version()));
    }

    public void removeOldStatus(
            OrderById order, LocalDate day, String oldStatus) {
        session.execute(deleteOldStatus.bind(
            oldStatus, day, order.createdAt(), order.orderId()));
    }
}
~~~

The sample code uses **prepared statements** to bind parameters rather than concatenating dynamic strings into CQL. `day` must be derived consistently from `created_at`; timezone conversion rules must never vary across replays.

This is a **basic writer**: it does not yet handle stale versions, retries, ordering, or reconciliation. If called directly inside a consumer receiving out-of-order events, an older `INSERT` could overwrite newer data; therefore only call `upsertCurrent` after satisfying the ordering/version contract in the next section. `CqlSession` should be Spring-managed; never open a new session per request.

### 6.3. Conditional State Transition on the Canonical Table

Suppose an order currently has `version = 7` and status `PAID`. To move to `SHIPPED`, the application first validates the condition on **the canonical table**:

~~~sql
UPDATE orders_by_id
SET status = 'SHIPPED',
    updated_at = ?,
    version = 8
WHERE order_id = ?
IF version = 7;
~~~

With conditional CQL, the driver reports whether the update applied:

~~~java
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

// Applied to an order already read and checked against transition rules.
SimpleStatement statement = SimpleStatement.newInstance(
    """
    UPDATE orders_by_id
    SET status = ?, updated_at = ?, version = ?
    WHERE order_id = ?
    IF version = ?
    """,
    "SHIPPED", changedAt, 8L, orderId, 7L
);

ResultSet result = session.execute(statement);
if (!result.wasApplied()) {
    // Concurrent change occurred: reload canonical row, re-check request,
    // decide whether to retry with the new version or report conflict.
    throw new ConcurrentModificationException(
        "Order version was changed by another writer");
}
~~~

`IF version = 7` is an LWT example on `order_id`. Previous state must still be validated per business rules (for instance, disallowing `CANCELLED` → `SHIPPED`); checking version numbers alone does not capture all transition rules.

Once the LWT succeeds, the application schedules a projection sync task containing **`order_id`, `oldStatus`, `newStatus`, `version`, `created_at`**, and related keys. Never assume that because the LWT on `orders_by_id` succeeded, projection tables are already updated. LWTs also add cost and latency, so reserve them for constraints genuinely needing contention control rather than every write.

### 6.4. A Status Change Is a *Row Move*, Not Just a Single-Column Update

In `orders_by_status_day`, `status` is part of the partition key. Cassandra does not allow changing a row's partition key with `UPDATE`. Treat this operation as:

1. Confirm the transition on the canonical source.
2. Write/update the new details in `orders_by_customer`.
3. **Delete the old key** `(PAID, day, created_at, order_id)`.
4. **Insert the new key** `(SHIPPED, day, created_at, order_id)`.
5. Record completion or continue repairing drift.

Without `oldStatus` or `day`, the synchronizer cannot know for sure which key to delete. Therefore, change events must carry old keys or the system must retain a reliable way to look up the prior location. Scanning the entire table just to guess the old status indicates insufficient metadata in the design.

**Deletes in Cassandra create tombstones.** When statuses change frequently, tombstone counts in status-keyed tables can grow large, hurting reads and compaction. If a record moves across partitions too often, reconsider the query pattern, projection granularity, or history strategy.

### 6.5. Idempotent Order Creation

When creating an order, client requests should carry a **stable request identifier**. You can pre-assign `order_id` and run CQL:

~~~sql
INSERT INTO orders_by_id (
    order_id, customer_id, created_at, status,
    total_amount, updated_at, version
) VALUES (?, ?, ?, 'CREATED', ?, ?, 1)
IF NOT EXISTS;
~~~

If `IF NOT EXISTS` is not applied, **do not immediately treat it as a system failure**: the request may have already succeeded and the client is retrying. Inspect the existing order to distinguish a matching idempotent retry from an identifier collision, then resynchronize projections from **the latest canonical state**. Never let a stale `CREATED` payload overwrite a `SHIPPED` state that occurred after initial creation.

A timeout after `IF NOT EXISTS` leaves an **indeterminate outcome** from the client's perspective. Safely read/check the canonical table by the same `order_id` and reconcile; never mint a new `order_id` for the same business action just because the prior request timed out.

## 7. Designing Retries and True Idempotency

### 7.1. Failure Classification

| Scenario | What Is Known | Appropriate Handling |
|---|---|---|
| Canonical write fails before confirmation | Cannot conclude canonical state if failure was a timeout | Read canonical source; conditionally retry with same request ID |
| Canonical write succeeds, projection fails | Canonical source is newer than projections | Enqueue order for repair; retry projection updates |
| Worker crashes after projection write before ack | Projection may already be accurate | Re-run idempotent update, verifying version |
| Event delivered twice | Duplicates are normal in at-least-once delivery | Same keys, same version, no duplicate side effects |
| Version 8 event arrives before version 7 | Stale replay could overwrite if upserted unconditionally | Serialize by `order_id`, or use version-guarded writes and reconcile |
| New row inserted, old row not yet deleted | Order appears in two status lists | Reconcile against canonical, delete stale location, re-verify |

### 7.2. Three Layers of Protection During Retries

**Layer 1 — Stable keys.** Reuse `order_id` and clustering keys like `created_at` on every write. If each retry generates a fresh timestamp in the key, Cassandra creates extra rows instead of updating the same row.

**Layer 2 — Identifiable, versioned events.** Every change carries `event_id` or `(order_id, version)` sufficient to identify the processing attempt. Store `oldStatus`, `newStatus`, and projection keys so deletes/inserts can be reconstructed.

**Layer 3 — Prevent backward overwrites.** Serialize updates per `order_id`, or apply conditional version guards on projections with conflict-driven reconciliation. If event v7 arrives after v8, never unconditionally upsert v7. Incrementing a version field in the payload without enforcing a guard **is not enough**.

Cassandra is not a globally ordered queue across partitions. If ordered processing is required, partition the event stream by `order_id`, use a single processor/logical lock per order, and define retry and consumer-rebalance rules. Even with ordering guarantees, reconciliation remains necessary for operational faults and historical backfills.

### 7.3. Avoid Non-Idempotent Increments for Projection Updates

Operations like "increment shipping-orders count by 1" cannot be retried blindly without deduplication. Likewise, relative updates, counters, and external side effects like emails or payments need dedicated idempotency contracts. For per-order projections, **writing current state by deterministic keys** recovers much more easily than additive deltas.

If aggregate totals are required, consider an independent aggregation pipeline with deduplication or recomputation from a deterministic source; never assume Cassandra counters solve multi-table atomicity.

## 8. How Much Does Consistency Level Solve?

In Cassandra, consistency level specifies how many replicas must respond for a **single data operation** to succeed. For instance, with replication factor 3 in one datacenter, `LOCAL_QUORUM` typically requires a majority of replicas in that DC. The right level depends on topology, replication factor, availability SLAs, and read/write paths.

Suppose the API executes:

1. Write `orders_by_id` at `LOCAL_QUORUM` → acknowledged.
2. Write `orders_by_customer` at `LOCAL_QUORUM` → acknowledged.
3. Write `orders_by_status_day` → times out.

There is no valid inference from the first two `LOCAL_QUORUM` acks that the third table is up to date. Raising all three operations to `ALL` does not give them a shared transaction either; it only changes replica acknowledgment requirements **per operation** and reduces availability when a replica fails.

On read paths requiring immediate visibility of just-applied changes:

- Read **the canonical table**, using a consistency level matching the write path and desired locality.
- Do not force detail views to depend on asynchronously updated projections.
- For status lists, state projection lag SLAs clearly or provide UX handling for lag.
- If a client encounters a timeout, verify current state instead of assuming "no write happened."

**LWT and serial consistency:** `IF` statements use consensus with both regular consistency and serial consistency (such as `LOCAL_SERIAL` where appropriate). It enforces conditions within Cassandra's supported LWT scope; it does not create atomicity across external projections.

## 9. Detecting Drift Before It Becomes a User-Facing Bug

Drift can stem from application bugs, stopped consumers, dropped retries, undeleted stale rows, schema changes, app version rollouts, or data imports. Systems should have **two detection paths**.

### 9.1. Online Detection

When a sync operation fails, record at minimum:

- `order_id`, expected `version`, and target projection type.
- `oldStatus`, `newStatus`, `day`, `created_at`, and keys to delete/insert.
- Error code, retry count, recorded timestamp, and next attempt time.
- Correlation ID linking API request logs with worker logs.

Repair tasks must live in durable storage or be reconstructible from streams/canonical state. Merely logging "projection failed" and moving on will not guarantee data repair.

### 9.2. Periodic Reconciliation

Reconciliation compares canonical state and projections across a controlled set of keys:

~~~text
For each order_id to verify:
  1. Read orders_by_id: customer_id, created_at, status, version.
  2. Compute day and expected projection keys.
  3. Read exact row in orders_by_customer by key.
  4. Read exact row in orders_by_status_day at expected status.
  5. Check attributes + version and signs of stale status rows.
  6. If missing/mismatched: schedule reconciliation from latest canonical.
  7. Verify post-repair or reschedule if concurrent writes occurred.
~~~

Example after an incident:

| Table | Observed Value | Assessment |
|---|---|---|
| `orders_by_id` | `SHIPPED`, version 8 | Canonical source |
| `orders_by_customer` | `PAID`, version 7 | Stale |
| `orders_by_status_day` at key `(PAID, day, ...)` | Row still exists | Old row not deleted |
| `orders_by_status_day` at key `(SHIPPED, day, ...)` | Row missing | New row not inserted |

The reconciler must update `orders_by_customer` to canonical data, delete the `PAID` row, insert the `SHIPPED` row, and perform final verification. If the order advances to version 9 during repair, converge on the newest state rather than pinning version 8 at all costs.

**Sources of keys to reconcile:** never scan production with a partitionless query or `ALLOW FILTERING` for convenience. Use change streams, failed-request lists, time buckets, throttled/paged token-range scans, or offline snapshot jobs. Full-dataset scans need load budgets, checkpoints, coverage tracking, and resume support.

### 9.3. The Challenge of Finding Leftover Rows

From the canonical table, you can compute the order's **correct target location** in projections. However, finding every stale row lingering in other status partitions requires knowing old keys or having a supporting index/reconciliation design. Seeing `SHIPPED` in the canonical row does not prove the `PAID` row vanished unless you inspect the old location.

Options include:

- Carrying `oldStatus` and old keys in state-transition events.
- Retaining enough transition history to reconstruct keys needing cleanup.
- With small status enums and known buckets, probing candidate locations inside a strictly bounded reconciliation job.
- Periodically reverse-checking from projections back to canonical state to catch "orphaned" rows.

Choose based on status cardinality, traffic volume, and cross-partition read cost.

## 10. A Safer Reconciliation Algorithm

A reconciliation job **must never assume it is the sole writer**. It can run concurrently with state-transition APIs or other workers. The algorithm must handle moving targets.

~~~text
reconcile(order_id):
  canonical = readCanonical(order_id)
  if canonical missing:
      route to deletion/tombstone policy; do not guess
  targetKey = deriveProjectionKeys(canonical)

  existing = inspectKnownProjectionKeys(order_id, canonical)
  if existing already matches target + version:
      record success
      return

  coordinatePerOrderOrUseVersionGuard(order_id)
  canonicalAgain = readCanonical(order_id)
  if canonicalAgain differs from canonical:
      reschedule using the newer canonical
      return

  repairCustomerProjection(canonicalAgain)
  removeKnownObsoleteStatusKeys(order_id)
  upsertCurrentStatusProjection(canonicalAgain)

  verifyOrRescheduleIfConcurrentChange()
~~~

This is **contract-level pseudocode**, not runnable production code. `coordinatePerOrderOrUseVersionGuard` must have a concrete implementation, such as single-owner routing by `order_id` or version-conditional projection updates. Without it, two workers reading canonical state at different instants can interleave and write backward.

The goal is **converging to the latest canonical state**, not forcing every historical event onto live tables blindly.

## 11. Deletions, TTLs, and Data Lifecycle

Cassandra writes tombstones on `DELETE`. If canonical data is deleted before retaining projection-location details, repair jobs lose the ability to find secondary rows that must be cleaned up.

A sound deletion contract could be:

1. Establish a deleted/cancelled state on the canonical record (or durable deletion record) and emit a marker containing all projection keys.
2. Delete or invalidate projections with retry support.
3. Verify no secondary rows remain visible per contract.
4. Only after retention and recovery conditions are satisfied, purge canonical/deletion markers.

With `TTL`, tables configured with different TTLs expire at different times and can create "configuration-induced drift." Explicitly decide whether that behavior is acceptable. Account for `gc_grace_seconds`, replica repair, tombstones, and preventing resurrected data if a replica lags long enough. Never assign short TTLs to metadata needed to recover projections after a prolonged outage.

## 12. Performance When Updating Multiple Projections

Operation latency is not just the canonical table's latency. If a synchronous request writes three tables and deletes a row, total cost includes extra command round-trips, touched partitions, retries, batch logs (if used), and concurrency throttling.

### Common Risks

| Risk | Symptom | Mitigation |
|---|---|---|
| Hot partition by status/day | Latency spikes on high-volume days | Appropriate sharding/bucketing, trading off read fan-out |
| Oversized customer partition | Slow paging, reading excessive data | Time-bucket if queries permit |
| Oversized cross-partition batch | Coordinator/batch-log saturation, timeouts | Keep batches small for real invariants; cap partition count |
| Replaying stale data | Status regresses, lower projection versions | Coordinate by `order_id`, version guards, reconcile |
| Tombstone accumulation | Slow reads, tombstone warnings | Limit row moves across partitions, review compaction/TTL |
| Synchronized retry storms | Load spikes after transient faults | Exponential backoff, jitter, retry and concurrency caps |
| Consumer backlog | Lists show stale status for extended periods | Monitor lag, scale processing cleanly |

For long lists, use Cassandra/driver **paging state** and row limits. Never use relational-style `OFFSET`, and never assume `Page` total counts are free. Each projection should have explicit budgets for partitions read, partition size, and p95/p99 latency.

### Metrics Worth Tracking

- `projection_lag_seconds`: time from canonical update until the projection reaches that version.
- `projection_write_failures_total` and `projection_retries_total`, broken down by table and error type.
- `reconciliation_mismatch_total`, `reconciliation_repair_total`, `reconciliation_backlog`.
- Consumer duplicate/out-of-order rates and dead-letter queue depth if used.
- CQL p95/p99 latency, timeouts, tombstone scans, partition sizes, and compaction backlog.
- Percentage of orders whose projections trail canonical version past an SLA threshold.

A realistic SLO might state: "99.9% of order changes reflect in projections within 30 seconds"—**only after measuring and validating capacity**. Latency SLOs must pair with tracking orders that fail to converge.

## 13. Testing Difficult Scenarios

Beyond unit testing mappers and key derivation, run integration tests against a Cassandra version matching production, using fault injection or realistic writer/consumer simulation. These cases matter more than happy-path checks:

| Case | Scenario | Expected Outcome |
|---|---|---|
| Duplicate create | Same `order_id` submitted twice | No two business orders; no extra projection rows |
| Mid-flow failure | Canonical write succeeds, status table fails | Canonical accurate; repair task scheduled; projections eventually converge |
| Indeterminate timeout | Client loses response after write | Re-read state before deciding retry; never generate a new ID |
| Duplicate event | Consumer receives v8 twice | No duplicate side effects; projection stays at v8 |
| Out-of-order | Consumer receives v8 then v7 | Projection never regresses to v7 |
| Concurrent updates | Two requests both start from version 7 | Only valid request applies per LWT/consensus rules |
| Partition move | `PAID → SHIPPED` | `PAID` row removed and `SHIPPED` row present |
| Worker crash during repair | Crashes between projection delete and insert | Reconciler safely re-runs and converges |
| Update during reconcile | Canonical advances to v9 while repairing v8 | Job detects/coordinates and never finishes with v8 |
| High load | Many orders on same status/day | Within partition/latency targets; retries throttled |
| Delete/TTL | Canonical or projection expires | Follows lifecycle policy without orphaned data |

When testing **logged batches**, also verify that concurrent readers can observe intermediate states. Never run a test checking that all rows exist afterward and conclude the batch provides isolation.

In multi-DC deployments, add tests for network partitions, cross-DC read/write routing, and differences between `LOCAL_QUORUM`, `QUORUM`, and `LOCAL_ONE` under real topology.

## 14. Common Design Mistakes

**"Wrapping three repository calls in `@Transactional` is enough."** Spring Data Cassandra does not turn three cross-partition mutations into a JDBC-style ACID transaction. Transaction annotations in app code do not replace checking actual transaction support and Cassandra/driver guarantees.

**"Put everything in one logged batch and data can never drift."** Logged batches do not provide isolation, eliminate indeterminate timeouts, enforce business rules, or prevent duplicate/out-of-order overwrites.

**"Set every operation to `ALL` for absolute consistency."** `ALL` only changes replica acknowledgment requirements per operation; it does not make multiple tables atomic.

**"Any table can be the source of truth."** If one place writes `CANCELLED` and another writes `SHIPPED` without arbitration rules, reconciliation cannot know which value wins. You need a single write authority or explicit conflict resolution.

**"With a `version` column, every upsert is safe."** A version column helps diagnostics and checks; preventing backward writes requires enforced conditional writes or ordering, not merely storing a number.

**"Reconcile will find every old row from each canonical record."** That only holds with sufficient old-key metadata or an appropriate reverse-scan strategy. When partition keys change, design how old locations are found and deleted upfront.

**"Missing items in a list must be a Cassandra consistency bug."** First distinguish single-table replica lag from unsynced projections across tables. Those two failure modes require different fixes.

## 15. Design Workflow in Real Projects

When adding a new query pattern to a Spring Data Cassandra application, walk through these questions:

1. **Which query must be fast?** Define `WHERE` predicates, ordering, page size, and expected row count.
2. **Which projections are required?** Build schemas with sound partition keys; estimate partition sizes/hot spots.
3. **What is the canonical table?** Define the authority for business state, identity, and transition rules.
4. **Do projection primary keys change?** If so, explicitly specify delete-old, insert-new, and old-key metadata.
5. **What lag is acceptable?** Choose synchronous writes or stream-based sync, and document behavior during lag.
6. **What happens when a step fails?** Pick durable retry storage, idempotency keys, version/order guards, and reconciliation.
7. **Does a batch actually solve a real requirement?** If used, bound partition count, batch size, and verified guarantees.
8. **How are errors detected and repaired?** Design lag/mismatch metrics, backfills, checkpoints, and recovery plans.
9. **Have concurrency and replay faults been tested?** Test timeouts, duplicates, out-of-order events, old-row deletes, multi-DC, and high load.
10. **What when query needs evolve?** Plan backfilling a new projection table from canonical state, controlled reader cutover, and cleanup.

## 16. Applied Exercise

A delivery platform uses the three tables from the example. Order `X` has a fixed `order_id`, `created_at` on `2026-11-25` UTC, `status = PREPARING`, and `version = 12`. A transition request to `DELIVERING` at version 13 updates the canonical table successfully. The worker updates the customer table and inserts the `DELIVERING` row, then times out while deleting the `PREPARING` row.

**Answer on your own:**

1. Can we conclude the `PREPARING` row was definitely not deleted? Why?
2. If we re-issue the delete with the exact old keys, what is the effect of replaying it?
3. If the order already advanced to `DELIVERED` version 14 by the time of the retry, what must the worker check before rewriting projections?
4. What metadata must be retained so reconciliation knows the exact locations to delete?
5. Why wouldn't switching all writes to `LOCAL_QUORUM` or wrapping them in a large logged batch solve this?

**Solution direction:** Timeouts are indeterminate outcomes; verify/read back or replay an idempotent operation. Deleting by exact key is safe to replay, but a worker carrying version 13 data must never overwrite version 14 backward. You need `order_id`, `created_at`, `day`, old/new status, version, and projection keys. Consistency levels and batches do not enforce anti-regression rules or establish canonical business truth.

---

## Key Takeaways

Denormalized design in Cassandra delivers fast queries because **each table serves a specific access pattern**, at the cost of making the application own synchronization across representations. With Spring Data Cassandra, repositories and templates simplify data access; **convergence, idempotency, ordering control, and reconciliation remain application design responsibilities**. With a clear canonical source, stable keys, sufficient metadata, recovery paths, and lag observability, a system can safely update multiple tables even without cross-partition ACID transactions.

**Further reading:** Apache Cassandra documentation on CQL `BATCH`, consistency levels, lightweight transactions, and tombstones/repair; Spring Data Cassandra documentation on entity mapping, repositories, `CassandraTemplate`, and `CqlTemplate`. When applying in production, verify against your **exact Cassandra, Java Driver, and Spring Data Cassandra versions** as APIs and capabilities evolve across releases.
