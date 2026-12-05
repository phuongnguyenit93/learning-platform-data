# Purpose of CQL BATCH and Guarantee Boundaries

In **Apache Cassandra**, the keyword `BATCH` easily leads developers familiar with SQL to think of a transaction that groups multiple statements, runs faster, and can roll back when an error occurs. That understanding is **not true** for all cases. **CQL BATCH** groups `INSERT`, `UPDATE`, and `DELETE` operations to execute in a single request, providing certain atomicity guarantees depending on the **batch type** and **partition scope**, but it is **not a general-purpose SQL transaction** with rollback and cross-partition isolation.

When working with **Spring Data Cassandra**, you can write entities via repositories, `CassandraTemplate`, or `CqlSession` with prepared statements. Regardless of which API you go through, Cassandra's principles remain the same: the **partition key locates data**, the **consistency level (CL)** controls replica acknowledgments, and **CQL BATCH** solves a different problem. Choosing the wrong batch type can slow down the system, trigger oversized-batch warnings, or cause the application to mistakenly assume that read model tables were updated simultaneously with transaction isolation.

This lesson belongs to the **Batch** chapter of the **SPRING_DATA_CASSANDRA** module. We will analyze the purpose and boundaries of `LOGGED`, `UNLOGGED`, and `COUNTER` batches; how the batchlog helps complete mutations; the difference between **atomicity**, **isolation**, **durability**, and **consistency**; the performance impact of cross-partition batches; CQL, Java Driver 4, and Spring Data Cassandra integration examples; and finally testing, error handling, and a pre-production checklist.

> **Important principle:** **BATCH is not a default bulk-insert accelerator.** It primarily serves groups of mutations that have a business relationship or require writing within the same partition. In particular, **a logged batch across multiple partitions is atomic under Cassandra's execution/recovery mechanism, but has no general-purpose isolation and no SQL-style rollback**.

## 1. Before Using BATCH: Grasp Four Questions

Whenever you are about to group several CQL statements into `BEGIN BATCH`, answer these questions:

1. **Do the mutations actually share a partition?** Having the same `tenant_id` value is not enough when the partition key consists of multiple columns or when the operations span **two different tables**.
2. **What property do you need?** Do you only want to reduce round trips? Do you want changes in the same partition to be processed as a single unit? Or do you want to ensure all multi-partition mutations are **eventually** applied after a successful write?
3. **If an error occurs midway, what should the application do?** Are unknown outcomes, replays, reconciliation, and duplicate side effects acceptable?
4. **What are the write load and batch size?** A batch spanning thousands of distinct partitions can put heavy pressure on the coordinator, batchlog, network, and replicas.

If you cannot answer these yet, **do not add `BEGIN BATCH` just to replace a `save(...)` loop**.

### Placing BATCH in the Right Layer

```mermaid
flowchart TD
    A["Business requirement"]
    B["Entity mapping / Repository / CassandraTemplate"]
    C["CQL statements and partition key"]
    D{"Need BATCH?"}
    E["Direct key-based read/write"]
    F["Same-partition BATCH"]
    G["Multi-partition logged batch, if specifically required"]
    H["Cassandra replicas, consistency, and recovery"]
    A --> B --> C --> D
    D -->|No| E --> H
    D -->|Yes, single partition| F --> H
    D -->|Yes, multiple partitions| G --> H
```

`BATCH` does not replace schema design or query routing. An `UPDATE` without a valid primary key is still invalid inside a batch; a table poorly designed for the read pattern remains slow even when written via a batch.

## 2. The Real Purpose of CQL BATCH

In Cassandra, a `BATCH` is a group of **data modification statements (DML)**:

```sql
BEGIN BATCH
    INSERT INTO ...;
    UPDATE ...;
    DELETE ...;
APPLY BATCH;
```

This is only a **syntax skeleton**, not a complete CQL snippet because `...` is an illustrative placeholder.

Three main goal categories:

- **Grouping mutations on the same partition:** Can benefit from partition-scoped atomicity/isolation and reduce communication round trips for certain operations.
- **Grouping multi-partition mutations with a logged batch:** Cassandra uses a **batchlog** mechanism to help ensure mutations are eventually applied under appropriate success/recovery conditions.
- **Defining a mutation processing unit:** Serves a related write request, but **does not create a SQL transaction contract** or guarantee that results become visible simultaneously across all partitions.

Goals that are **not** the default role of BATCH:

- Bulk loading massive datasets faster than independent prepared statements with bounded concurrency.
- Executing a `SELECT`, checking a condition, and deciding mutations like an arbitrary read–write transaction.
- Rolling back all mutations if one statement has executed and another statement times out.
- Providing isolation across multiple tables/partitions.
- Replacing idempotency for payments, invoicing, or message publishing.
- Turning rows from different partitions into a single shared partition.

## 3. Two Illustrative Tables and What Partition Means

To avoid confusing "same business object" with "same partition", we use the following tables.

### 3.1. Multiple Line Items in the Same Order Partition

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.order_items_by_order (
    tenant_id uuid,
    order_id uuid,
    line_no int,
    sku text,
    quantity int,
    unit_price decimal,
    PRIMARY KEY ((tenant_id, order_id), line_no)
) WITH CLUSTERING ORDER BY (line_no ASC);
```

Breakdown:

| Component | Column(s) | Role |
| --- | --- | --- |
| Composite partition key | `tenant_id`, `order_id` | Each pair locates an order's partition |
| Clustering column | `line_no` | Distinguishes line items within the partition |
| Regular columns | `sku`, `quantity`, `unit_price` | Data for each line item |

Two rows with the same `tenant_id` and `order_id`, but different `line_no`, belong to the **same partition in the same table**.

### 3.2. Order Lookup Table by ID

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.orders_by_id (
    tenant_id uuid,
    order_id uuid,
    customer_id uuid,
    status text,
    total_amount decimal,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
```

The `(tenant_id, order_id)` pair here is also the partition key, **but it belongs to a different table**. Even when the key values match `order_items_by_order`, these are still **two partitions belonging to two different tables** in terms of storage/isolation handling.

### 3.3. Read Model Table by Customer and Day

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.orders_by_customer_day (
    tenant_id uuid,
    customer_id uuid,
    bucket_day date,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY (
        (tenant_id, customer_id, bucket_day),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id DESC
);
```

This table is designed for the query "a customer's latest orders on a given day". It **does not share the same partition key** as `orders_by_id`.

> **Mandatory distinction:** Two mutations referencing `order_id = X` or sharing the same `tenant_id` **does not mean** they are in the same partition. You must check both the **table** and the **entire partition key**.

## 4. Three Types of CQL BATCH

Cassandra distinguishes the following important batch types:

| Type | Syntax | Purpose | Notes |
| --- | --- | --- | --- |
| **LOGGED** | `BEGIN BATCH` or `BEGIN LOGGED BATCH` | Supports atomicity for multi-partition mutations using the batchlog | Adds overhead; no cross-partition isolation |
| **UNLOGGED** | `BEGIN UNLOGGED BATCH` | Does not use the batchlog; suitable for grouping same-partition mutations when needed | Multiple partitions can be partially applied on failure |
| **COUNTER** | `BEGIN COUNTER BATCH` | Groups valid counter mutations | Do not mix counter with regular mutations; counter retries require extreme care |

These are three types with distinct rules, **not three "speed tiers" where you just pick the fastest one**.

### What Is the Default BEGIN BATCH?

```sql
BEGIN BATCH
    -- Valid INSERT/UPDATE/DELETE statements.
APPLY BATCH;
```

Without `UNLOGGED` or `COUNTER`, it is a **logged batch**. A logged batch normally uses the **batchlog** to ensure mutation recovery when the coordinator fails under applicable conditions.

Do not equate a small batch with a commit/rollback transaction like in PostgreSQL.

## 5. Same-Partition UNLOGGED BATCH Example

Requirement: add two line items for the **same order**. Use the `order_items_by_order` table:

```sql
BEGIN UNLOGGED BATCH
    INSERT INTO commerce_ks.order_items_by_order (
        tenant_id, order_id, line_no, sku, quantity, unit_price
    ) VALUES (
        11111111-1111-1111-1111-111111111111,
        22222222-2222-2222-2222-222222222222,
        1, 'SKU-A', 2, 125000.00
    );

    INSERT INTO commerce_ks.order_items_by_order (
        tenant_id, order_id, line_no, sku, quantity, unit_price
    ) VALUES (
        11111111-1111-1111-1111-111111111111,
        22222222-2222-2222-2222-222222222222,
        2, 'SKU-B', 1, 75000.00
    );
APPLY BATCH;
```

The two statements have:

```text
Table: order_items_by_order
Partition key: same (tenant_id, order_id)
Clustering keys: line_no = 1 and line_no = 2
```

This is a **single-partition batch** scenario. For regular unconditional mutations within one partition, Cassandra provides partition-scoped atomicity/isolation guarantees according to its storage model. There is no need for a cross-partition batchlog just to group two rows in this same partition.

### What Does "Atomic Within One Partition" Mean?

When mutations are processed as a single unit within the same partition, Cassandra provides partition-level application and visibility guarantees that a multi-partition batch does not have. That **does not grant a cluster-wide transaction**:

- Readers of another partition are not included in the same snapshot.
- Two different tables do not become the same partition just because they share a tenant/order ID.
- You cannot insert a `SELECT` and if/else logic into a batch to build a transaction.
- The request CL remains a separate concern regarding replica failures/timeouts.
- Concurrent writes with timestamps and other mutation semantics still require understanding conflict resolution.

**Do not use an UNLOGGED BATCH to "save batchlog overhead" when mutations actually span multiple partitions and the business logic demands all-or-eventual completion.**

## 6. Multi-Partition LOGGED BATCH: A Tool with Overhead

Suppose a service wants to simultaneously:

1. Update `status` in the order lookup-by-ID table.
2. Insert/update a row in the customer-day read model table.

```sql
BEGIN LOGGED BATCH
    UPDATE commerce_ks.orders_by_id
    SET status = 'PAID'
    WHERE tenant_id = 11111111-1111-1111-1111-111111111111
      AND order_id = 22222222-2222-2222-2222-222222222222;

    INSERT INTO commerce_ks.orders_by_customer_day (
        tenant_id, customer_id, bucket_day,
        created_at, order_id, status, total_amount
    ) VALUES (
        11111111-1111-1111-1111-111111111111,
        33333333-3333-3333-3333-333333333333,
        '2026-11-25',
        '2026-11-25T03:00:00Z',
        22222222-2222-2222-2222-222222222222,
        'PAID', 325000.00
    );
APPLY BATCH;
```

The two statements touch **two different tables/partitions**. A logged batch sets up recovery via the batchlog so that mutations in the batch can be **completed later** if the coordinator fails after the required logging phase.

### How Does the Batchlog Work Conceptually?

```mermaid
sequenceDiagram
    participant App as Spring Service
    participant Coord as Coordinator
    participant Log as Batchlog replicas
    participant P1 as Partition A
    participant P2 as Partition B

    App->>Coord: LOGGED BATCH (A + B)
    Coord->>Log: Write batchlog per Cassandra mechanism
    Log-->>Coord: Required Ack
    Coord->>P1: Apply mutation A
    Coord->>P2: Apply mutation B
    P1-->>Coord: Ack
    P2-->>Coord: Ack
    Coord-->>App: Result per CL/timeout
    Note over Log,P2: When needed, batchlog replays missing mutations
```

This is a **simplified model**, not a specification of the exact number of batchlog replicas or message details for every Cassandra version. Processing, acks, batchlog deletion, and replay depend on version/topology and system state.

### "Atomic" Here Does Not Mean Simultaneous Visibility

In a **multi-partition** logged batch, a reader can observe change A before B is applied/visible. For example:

```text
T1: A (orders_by_id) has updated to PAID
T2: Reader queries A -> sees PAID
T3: Reader queries B (orders_by_customer_day) -> still sees old data
T4: B receives mutation, then becomes visible as PAID
```

This **does not contradict** the eventual completion guarantee of a logged batch, because **batchlog-based atomicity does not equate to cross-partition isolation or linearizable multi-table transactions**.

### What If the Application Receives a Timeout?

**The outcome may be unknown.** Depending on where the timeout occurred, the batchlog may already be stored, one or more mutations may have executed, or the request may not have been accepted under the required conditions. The application must not assume "timeout = Cassandra rolled back both tables".

Recovery design must include **idempotent writes, operation IDs, and reconciliation** if the tables play a critical role.

## 7. Multi-Partition UNLOGGED BATCH: Very Clear Limitations

Cassandra allows expressing an unlogged batch containing multiple partitions in CQL-valid scenarios, for example:

```sql
BEGIN UNLOGGED BATCH
    INSERT INTO commerce_ks.order_items_by_order (
        tenant_id, order_id, line_no, sku, quantity, unit_price
    ) VALUES (
        11111111-1111-1111-1111-111111111111,
        22222222-2222-2222-2222-222222222222,
        1, 'SKU-A', 2, 125000.00
    );

    INSERT INTO commerce_ks.order_items_by_order (
        tenant_id, order_id, line_no, sku, quantity, unit_price
    ) VALUES (
        11111111-1111-1111-1111-111111111111,
        99999999-9999-9999-9999-999999999999,
        1, 'SKU-C', 1, 45000.00
    );
APPLY BATCH;
```

Two different `order_id` values make these **two partitions** of the same table.

If a coordinator/network failure causes the batch to be applied only partially, **a multi-partition unlogged batch has no batchlog to ensure completion of the remaining mutations**. Cassandra's warnings about multi-partition unlogged batches are a signal to investigate the design, not "harmless log spam".

### When Can It Still Be Used?

Only consider it if the application **tolerates partial results**, understands retry/reconciliation, and has a practical reason to group statements. However, if partial results are acceptable and the goal is purely throughput, **independent writes with bounded concurrency** are usually more sensible than an unlogged batch spanning many partitions.

Do not use cross-partition unlogged batches because "a laptop test looked faster". Benchmarks must use representative data, networking, and replica topology.

## 8. Atomicity, Isolation, Durability, Consistency: Four Distinct Concepts

| Concept | Question | How Far Does CQL BATCH Guarantee? |
| --- | --- | --- |
| **Atomicity** | Is the mutation group applied as a unit under the supported mechanism? | Single-partition batches have partition-scoped guarantees; logged multi-partition batches use the batchlog for eventual completion; unlogged multi-partition batches lack equivalent guarantees |
| **Isolation** | Can a reader observe partial results while a batch is executing? | **No isolation across multiple partitions**; same-partition has partition-scoped guarantees |
| **Durability** | Do writes/logs survive applicable failures? | Depends on commit path, batchlog, RF, CL, node/disk, and recovery; no absolute promise for every failure |
| **Consistency (CL)** | How many replicas must respond for a request to succeed? | A request-level policy, **not** equivalent to batch atomicity/isolation |

### Differences from RDBMS Transactions

In a typical SQL transaction:

```sql
BEGIN;
UPDATE orders SET status = 'PAID' WHERE id = 101;
INSERT INTO order_history (...) VALUES (...);
COMMIT;
```

Developers may expect RDBMS transaction-model isolation/rollback. Cassandra **does not provide the same model** simply by replacing `BEGIN; ... COMMIT;` with `BEGIN BATCH; ... APPLY BATCH;`.

**Specifically:** There is no `ROLLBACK BATCH` equivalent to revert every already-visible mutation across different partitions when a business step fails.

### When Is a Logged Batch Truly Useful?

When several multi-partition mutations **need Cassandra to eventually apply them as a group** and the overhead/logged semantics are acceptable, a logged batch can fit. However, if the business requires **there never to be a window where A is new and B is old**, a logged batch is **insufficient**. You must design an authoritative data source, event-synchronized read models, versioning/gating, or an appropriate workflow.

## 9. Does a Batch Execute Statements Sequentially?

Do not think of a batch as a script with a guaranteed sequential execution order for every statement.

Example:

```sql
BEGIN BATCH
    UPDATE commerce_ks.orders_by_id
    SET status = 'PAID'
    WHERE tenant_id = 11111111-1111-1111-1111-111111111111
      AND order_id = 22222222-2222-2222-2222-222222222222;

    UPDATE commerce_ks.orders_by_id
    SET status = 'CANCELLED'
    WHERE tenant_id = 11111111-1111-1111-1111-111111111111
      AND order_id = 22222222-2222-2222-2222-222222222222;
APPLY BATCH;
```

This is a **design to avoid**: two competing writes on the same cell in the same batch. If they share the same timestamp, the outcome can be governed by Cassandra's tie-breaking/conflict resolution rules, not because the `CANCELLED` line appears lower down. If timestamps differ, Cassandra compares timestamps instead.

**Rule:** Each batch should contain unambiguous mutations; do not rely on statement order inside a batch to build a state machine or replace `IF ...`.

### Batches Do Not Allow Intermediate Reads

There is no CQL BATCH command like:

```text
BEGIN BATCH
    SELECT stock ...
    IF stock > 0 THEN UPDATE ...
APPLY BATCH;
```

This block is **invalid pseudocode**, shown only to illustrate what is **not allowed**. To check a condition before updating, evaluate LWT/conditional mutations or another workflow; you cannot stuff a `SELECT` statement into a batch.

## 10. The Batchlog Is Not a General Application Write-Ahead Log

The batchlog serves **logged batch recovery** under Cassandra's mechanism; it is not:

- A message queue to hold all enterprise events.
- An outbox with an arbitrary read/replay API for services.
- A transaction log providing a multi-table snapshot.
- A service guaranteeing exactly-once delivery for emails/payments.
- A replacement for anti-entropy repair between replicas.
- Proof that a timed-out HTTP request definitely failed.
- A data recovery mechanism for every cluster-wide or disk-loss scenario.

If the business needs to publish an event after an order is paid, you must explicitly design **events/outbox/idempotency**. A logged CQL batch does not automatically send events to Kafka or execute side effects outside Cassandra.

## 11. Consistency Level of a Batch

A batch can be sent with a **consistency level**, such as `LOCAL_QUORUM`, according to request options and driver version. CL governs acknowledgment requirements for mutations within the applicable replica scope; it **does not automatically create isolation between partitions in the batch**.

Suppose a keyspace has RF3 in one datacenter:

| CL | Typical Count Requirement | Meaning for a Batch |
| --- | --- | --- |
| `LOCAL_ONE` | 1 local replica for each corresponding mutation | Easier to satisfy when replicas fail, but does not guarantee all replicas have converged |
| `LOCAL_QUORUM` | 2 local replicas when local RF = 3 | Stronger acknowledgment constraint within the DC |
| `ALL` | All replicas of the partition | Sensitive to failed or slow replicas |

For example, a **multi-partition logged batch** with CL `LOCAL_QUORUM` can still be observed like this:

```text
Partition A: already has the new mutation
Partition B: awaiting apply/replay or read does not see the new value yet
```

**CL does not eliminate the lack of cross-partition isolation window.** For read-after-write in another DC, local quorums of two DCs do not automatically intersect; you must evaluate replication and routing.

### What If a Replica Dies Mid-Batch?

Depending on batch type, failure point, batchlog state, CL, timeout, and available replicas, the client may receive:

- Success after sufficient acknowledgments.
- `WriteTimeout`.
- `Unavailable`.
- Transport error.
- Conditional mutation result/failure details.

**Do not infer from the error type that all mutations have rolled back.** Recovery must be based on keys/operations and specific behavior.

## 12. Why BATCH Usually Does Not Make Bulk Inserts Faster

A loop developers often try:

```java
// Pattern likely to produce an oversized batch:
for (OrderEvent event : thousandsOfEvents) {
    batch.addStatement(insert.bind(...));
}
session.execute(batch.build());
```

If `thousandsOfEvents` spans thousands of partitions, one large batch forces a coordinator to process a huge number of mutations for distribution, increasing network fan-out, memory footprint, batchlog size for LOGGED batches, and timeout risk.

**Cassandra is optimized for independent writes distributed by partition key**. A good ingestion strategy is usually:

1. Prepare the statement once.
2. Send many **independent** bound statements, asynchronously when appropriate.
3. **Bound the number of in-flight writes** and control rate/backpressure.
4. Use token-aware routing and a local DC policy.
5. Partition data into properly designed partitions.
6. Retry with bounds and idempotency.
7. Monitor p95/p99, overload, pending requests, and disk.

That way multiple nodes can handle requests in parallel without forcing one coordinator to take a giant batch.

### Large Batches Trigger Warnings and Limits

Cassandra has warning/failure thresholds for batch size (such as configuration groups like `batch_size_warn_threshold_in_kb` and `batch_size_fail_threshold_in_kb`), with values/capabilities varying by version and distribution.

Do not confuse **statement count** with **mutation bytes**: 10 statements with large payloads can be heavier than 100 small statements. Do not declare a universal rule like "50 statements/batch is always safe" without measuring.

### How Many Statements Is Reasonable?

There is no universal number for every system. Every batch should be small, have a **genuine business reason**, and be measured by partition count, bytes, mutation type, CL, cluster topology, and latency SLA. Avoid dynamic batches that grow unboundedly with the number of records returned from an API.

## 13. Counter BATCH: A Specialized Write Path

Counters in Cassandra are not processed like regular columns. An illustrative counter table:

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.views_by_content (
    tenant_id uuid,
    content_id uuid,
    view_count counter,
    PRIMARY KEY ((tenant_id, content_id))
);
```

Incrementing with a counter batch:

```sql
BEGIN COUNTER BATCH
    UPDATE commerce_ks.views_by_content
    SET view_count = view_count + 1
    WHERE tenant_id = 11111111-1111-1111-1111-111111111111
      AND content_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa;

    UPDATE commerce_ks.views_by_content
    SET view_count = view_count + 1
    WHERE tenant_id = 11111111-1111-1111-1111-111111111111
      AND content_id = bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb;
APPLY BATCH;
```

Two different `content_id` values lead to **two different partitions**.

Rules to understand:

- Counter batches only contain valid counter mutations; do not arbitrarily mix regular `INSERT`/`UPDATE` statements.
- A `count = count + 1` operation is **not idempotent**: retrying after a timeout can add twice.
- Do not assume a counter batch provides an atomic transaction across two counters.
- If the business requires exact counts per event ID, design deduplication or an aggregation model from uniquely keyed events rather than relying on unconditional counter retries.
- Counters have specific restrictions around TTL, timestamps, and certain conditional operations depending on version; do not copy policies from regular tables.

### Do You Need a COUNTER BATCH to Increment Only One Counter?

Usually a single `UPDATE ... SET counter = counter + 1` is enough to express the increment. A batch does not give a single mutation any special business guarantee while complicating retry/monitoring.


## 14. Conditional BATCH and LWT: Must Be Distinguished from Regular Batches

When you need a business condition such as "only transition an order from `PENDING` to `PAID` if the current status is still `PENDING`", Cassandra provides a **lightweight transaction (LWT)** with `IF`, not the regular atomicity of `BEGIN BATCH`.

A conditional update:

```sql
UPDATE commerce_ks.orders_by_id
SET status = 'PAID'
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_id = 22222222-2222-2222-2222-222222222222
IF status = 'PENDING';
```

The application must check `[applied]` in the result; a CQL request being syntactically accepted does not mean the `IF` condition evaluated to true.

### Does a BATCH with IF Become a SQL Transaction?

No. Cassandra supports **conditional mutations/batches** within defined scopes/limits, typically tied to applying conditions within the same partition. You cannot freely place multiple conditional writes across different partitions into a batch and expect Paxos to lock the entire system like a relational database transaction.

Specifically:

- LWT uses a **Paxos/serial consistency** mechanism, separate from regular read/write CL.
- `IF` conditions, partition scope, and statement types have CQL constraints depending on version.
- LWT costs more coordination and round trips than ordinary writes.
- **A multi-partition logged batch does not turn into a multi-partition CAS** merely by adding `IF`.
- With multiple read models, an LWT on the primary table does not automatically lock/atomically commit the remaining tables.

### Single-Partition Conditional Update Example

For a conditional status change, **a single `UPDATE ... IF ...` statement** is usually clear enough and avoids unnecessary batching:

```java
PreparedStatement conditional = session.prepare("""
    UPDATE commerce_ks.orders_by_id
    SET status = ?
    WHERE tenant_id = ? AND order_id = ?
    IF status = ?
    """);

BoundStatement statement = conditional.bind(
        "PAID", tenantId, orderId, "PENDING")
    .setConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM
    )
    .setSerialConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_SERIAL
    );

Row result = session.execute(statement).one();
boolean applied = result != null && result.getBoolean("[applied]");

if (!applied) {
    // Handle conflict according to business logic; do not treat as a batch rollback.
}
```

This snippet is **intended inside a service with an appropriate session and imports**. The `LOCAL_SERIAL` policy only illustrates setting serial CL; with writers in multiple datacenters, evaluate Paxos scope, routing, and consistency policies.

## 15. TTL, Timestamp, Tombstone, and Mutation Ordering in BATCH

A batch consists of multiple mutations, and each mutation is still subject to Cassandra's **write timestamp**, **TTL**, null/UNSET, and **tombstone** rules.

### TTL Applies Per Mutation, Not as a "Batch Expiration"

Example:

```sql
BEGIN UNLOGGED BATCH
    INSERT INTO commerce_ks.order_items_by_order (
        tenant_id, order_id, line_no, sku, quantity, unit_price
    ) VALUES (
        11111111-1111-1111-1111-111111111111,
        22222222-2222-2222-2222-222222222222,
        3, 'SKU-TEMP', 1, 9000.00
    ) USING TTL 3600;

    UPDATE commerce_ks.order_items_by_order
    SET quantity = 2
    WHERE tenant_id = 11111111-1111-1111-1111-111111111111
      AND order_id = 22222222-2222-2222-2222-222222222222
      AND line_no = 1;
APPLY BATCH;
```

The new row's TTL applies to the cells written by the first statement per Cassandra semantics. **There is no batch-wide TTL that automatically applies to every statement**, and the update on the second statement does not receive a 3600-second TTL merely for being in the same batch.

### Tombstones Are Not Eliminated by BATCH

A `DELETE` inside a batch still creates deletion markers when needed. Tombstones must follow reconciliation/repair and compaction mechanisms; a logged batch does not immediately delete physical SSTables, nor does it bypass `gc_grace_seconds`.

If an application uses `UPDATE col = null` for many rows due to confusing an absent field with an explicit null, putting those updates into a batch **does not eliminate write amplification or tombstone pressure**.

### Batch Timestamps: Do Not Rely on CQL Line Order

CQL supports controlling timestamps on certain mutations/batches depending on version syntax. When mutations touch the same cell, timestamps and tie-breaking rules determine the winner, **not "last line wins" automatically**.

Principles:

- Do not write two competing values for the same cell inside one batch to act as a state machine.
- Do not treat a batch as a script with guaranteed sequential ordering.
- Do not assign arbitrary explicit timestamps without controlling clock skew/conflict resolution.
- Do not use BATCH to avoid designing optimistic locking/LWT.
- If using TTL, explicitly test whether rewriting the same value refreshes the time-to-live.

### UNSET vs. Null in Prepared Statements Inside a Batch

A bound regular column in the **UNSET** state is ignored in applicable mutations; **null** usually indicates deleting the column. Batching does not change these two semantics. PATCH APIs should preserve **absent/null/value** distinctions from JSON through to bound statements.

## 16. Java Driver 4: Creating a Same-Partition UNLOGGED BATCH

Instead of concatenating CQL strings from user data, use **prepared statements** and bind values. Java Driver 4 provides `BatchStatement` and `DefaultBatchType`.

```java
import java.math.BigDecimal;
import java.util.Objects;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.BatchStatementBuilder;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class OrderItemBatchWriter {

    private final CqlSession session;
    private final PreparedStatement insertItem;

    public OrderItemBatchWriter(CqlSession session) {
        this.session = Objects.requireNonNull(session);
        this.insertItem = session.prepare("""
            INSERT INTO commerce_ks.order_items_by_order (
                tenant_id, order_id, line_no,
                sku, quantity, unit_price
            ) VALUES (?, ?, ?, ?, ?, ?)
            """);
    }

    public void createTwoLines(UUID tenantId, UUID orderId) {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(orderId);

        BatchStatementBuilder builder =
            BatchStatement.builder(DefaultBatchType.UNLOGGED);

        builder.addStatement(insertItem.bind(
            tenantId, orderId, 1,
            "SKU-A", 2, new BigDecimal("125000.00")
        ));

        builder.addStatement(insertItem.bind(
            tenantId, orderId, 2,
            "SKU-B", 1, new BigDecimal("75000.00")
        ));

        BatchStatement batch = builder.build()
            .setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM
            );

        session.execute(batch);
    }
}
```

In this example:

1. Both `BoundStatement` instances target the **same table and same partition key**.
2. Different `line_no` values represent two clustering rows within the partition.
3. `DefaultBatchType.UNLOGGED` avoids unnecessary multi-partition batchlog overhead.
4. `LOCAL_QUORUM` is an illustrative policy; RF and local DC must be properly configured.
5. One `BatchStatementBuilder` is created per request; **do not share a mutable builder across multiple threads**.
6. Do not create a `CqlSession` or re-prepare CQL per HTTP request.
7. The code does not check whether "the order already exists" or "the SKU is valid"; that belongs to separate business logic.

### When an Order Has N Line Items

You can build a batch from a small **validated** list:

```java
BatchStatementBuilder builder =
    BatchStatement.builder(DefaultBatchType.UNLOGGED);

for (OrderItemInput item : items) {
    builder.addStatement(insertItem.bind(
        tenantId,
        orderId,
        item.lineNo(),
        item.sku(),
        item.quantity(),
        item.unitPrice()
    ));
}

session.execute(builder.build());
```

`OrderItemInput` is a project-defined DTO, not a library class. **You must bound** row count, total bytes, and partition size; do not use this loop to stuff a million events into one batch.

### Why Not Pass an Entity Directly Into BatchStatement?

The driver operates on bound CQL statements. Spring Data entity mapping is a separate layer; it does not automatically convert arbitrary entities into a `BatchableStatement` that you can add to a batch via an assumed call. When you need automatic mapping, use the appropriate batch operations for your Spring Data version; when you need full control, bind columns and keys explicitly as shown above.

## 17. Java Driver: LOGGED BATCH Across Two Read Models

Suppose an application has two tables:

- `orders_by_id` — looks up status by `(tenant_id,order_id)`.
- `orders_by_customer_day` — reads orders by customer/day and clustering time.

Different tables mean this is a **multi-partition/cross-table batch**, even when containing the same `order_id`.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class OrderReadModelWriter {

    private final CqlSession session;
    private final PreparedStatement updateStatus;
    private final PreparedStatement insertDaily;

    public OrderReadModelWriter(CqlSession session) {
        this.session = session;

        this.updateStatus = session.prepare("""
            UPDATE commerce_ks.orders_by_id
            SET status = ?
            WHERE tenant_id = ? AND order_id = ?
            """);

        this.insertDaily = session.prepare("""
            INSERT INTO commerce_ks.orders_by_customer_day (
                tenant_id, customer_id, bucket_day,
                created_at, order_id, status, total_amount
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """);
    }

    public void writePaidToBothViews(
            UUID tenantId,
            UUID customerId,
            UUID orderId,
            LocalDate bucketDay,
            Instant createdAt,
            BigDecimal totalAmount) {

        BatchStatement batch =
            BatchStatement.builder(DefaultBatchType.LOGGED)
                .addStatement(updateStatus.bind(
                    "PAID", tenantId, orderId
                ))
                .addStatement(insertDaily.bind(
                    tenantId, customerId, bucketDay,
                    createdAt, orderId, "PAID", totalAmount
                ))
                .build()
                .setConsistencyLevel(
                    DefaultConsistencyLevel.LOCAL_QUORUM
                );

        session.execute(batch);
    }
}
```

This is an example of **how to build a batch**, not a complete payment business solution. It lacks CAS, authorization, operation ID, reconciliation, or handling transitions from a different prior status. The update on `orders_by_id` and insert into `orders_by_customer_day` may become visible at different times.

**Note:** Java Driver date/time codecs and mappings from `LocalDate`/`Instant` must be compatible with the driver version pinned by the project. In CQL, `bucket_day` is `date` and `created_at` is `timestamp`.

### Should You Use a Logged Batch for Every Status Change?

Not necessarily. If the primary read path needs the new status first while the read model table can converge a few seconds later, an event-driven workflow with idempotency/reconciliation may be better than a multi-partition logged batch on the hot path.

## 18. Using Spring Data Cassandra Repository and CassandraTemplate

A repository:

```java
public interface OrderItemRepository
        extends CassandraRepository<OrderItemEntity, OrderItemKey> {
}
```

can write entities via `save(...)` or `saveAll(...)`. However, **do not assume `saveAll(entities)` equals a CQL BATCH with all LOGGED/UNLOGGED guarantees**. How Spring Data executes bulk CRUD depends on the API, version, and driver. Even when framework-level batching exists, you need to know the batch type, partition scope, and effective CL.

### What Options Does CassandraTemplate Have?

`CassandraTemplate` provides entity mapping and CQL operation execution. Some Spring Data Cassandra versions offer batch operations APIs; however, **method names, batch construction, statement limits, and options can vary by release**.

When using batches through the template:

1. Check the `CassandraOperations`/`CassandraTemplate` API for your project's version.
2. Verify whether it supports LOGGED/UNLOGGED/COUNTER as required.
3. Verify the generated CQL, partition keys, and TTL/null binding behavior.
4. Configure CL via supported request options/driver configuration.
5. Test errors, readbacks, and mutation counts on a test Cassandra cluster.
6. Do not assume a `cassandraTemplate.beginTransaction()` call if the framework has no SQL transaction equivalent.

**When batch semantics matter**, `CqlSession` with an explicit `BatchStatement` is often easier to review than an abstraction the team has not verified.

### You Don't Have to Abandon Repositories for Everything

You can use repositories for simple point reads/writes and create a **dedicated writer** using the driver for a mutation group that requires batching. The service still shares the Spring application's session/connection, auth, TLS, DC policy, metrics, and timeout configuration.

## 19. How Does Atomicity Differ from Idempotency?

**Atomicity** describes the guarantee around applying a group of mutations under Cassandra's mechanism. **Idempotency** describes what happens if the same operation is sent **more than once**.

Example:

```text
Operation ID: pay-2026-001
Mutation: SET status = PAID
External DB side effect: ask payment gateway to capture funds
```

If the service calls the payment gateway first, then writes a logged batch to Cassandra and gets a timeout, retrying the **entire workflow** without checking the operation ID can charge twice. BATCH has no transactional relationship with the gateway.

Even when CQL mutations use identical values:

- A retry may attach a new timestamp that alters conflict resolution.
- The TTL of rewritten cells may be refreshed.
- Another writer may have transitioned the status after the previous request.
- Counter increments and side effects outside Cassandra are not idempotent.
- LWT can return not-applied after the previous attempt actually applied.

### Recovery Pattern with an Operation ID

```mermaid
flowchart TD
    A["Send write with stable operation ID"]
    B{"Response"}
    C["Confirmed"]
    D["Clear rejection/conflict"]
    E["Timeout / Unknown outcome"]
    F["Reconcile by key and operation ID"]
    G{"Desired state reached?"}
    H["Complete / idempotent response"]
    I["Conditional retry or mark pending"]
    A --> B
    B -->|Success| C --> H
    B -->|Business/CQL failure| D
    B -->|Unknown| E --> F --> G
    G -->|Yes| H
    G -->|Unknown/No| I
```

This diagram requires the **operation ID to be recorded in a suitable data source** and a reliable reconciliation process; if the system does not store the operation ID, it cannot infer from `status=PAID` alone that the current request caused that change.

## 20. What Happens When a Logged Batch Fails Step by Step?

One **possible** model, not a fixed execution schedule:

```text
T0: Coordinator receives logged batch (mutations A, B)
T1: Batchlog is stored as required
T2: Mutation A is sent to partition A and some replicas acknowledge
T3: Mutation B is delayed because replica B encounters an issue
T4: Client times out or does not receive enough acknowledgments
T5: Batchlog replays/continues applying B as the system recovers
T6: Both A and B gradually become observable per CL policy
```

**A reader at T3 can see A without seeing B yet.** A service at T4 must not assume the data in A was rolled back.

Do not describe a logged batch as **"all-or-nothing visibility at every instant"**. Its strongest promise in the multi-partition case is **batchlog/eventual-application atomicity**, subject to batchlog acceptance/durability assumptions and system recovery capability.

### What If Part of the Batch Fails Due to Schema or Validation?

Syntax errors, type mismatches, null primary keys, conditional constraint violations, or permission errors can cause the batch to be rejected. Do not use a batch to hide **programming or mapping bugs**: validate statements/types/keys and permissions before sending. For failures mid-flight in distributed execution, the outcome may be uncertain; handle each error type appropriately rather than treating all errors alike.

## 21. Differences Between Logged Batch and Application Dual-Write

If two read models are updated via two independent calls:

```text
WRITE A -> success
WRITE B -> failure
```

the application must recover B itself via retries, event logs, an outbox, or reconciliation. With a multi-partition logged batch, Cassandra has the **batchlog** to help eventually apply the mutation group according to its semantics.

However, both approaches still require:

- **Idempotency** for retries after unknown outcomes.
- **Read paths** aware of the possibility that A is new while B is stale.
- **Consistency policy** across replicas/DCs.
- **Monitoring** to detect divergent states.
- **Business compensation** if there are side effects outside Cassandra.
- **Data repair/reconciliation** at the read model layer if wrong data was written, migrations were missed, or out-of-order business updates arrived later.

**A logged batch does not synchronize Kafka, Redis, or Elasticsearch.** Those systems lie outside CQL execution and require separate workflows.

### When Might Event-Driven Be a Better Fit?

When read models can be updated asynchronously, write volume is high, and an authoritative source can emit events reliably, a pipeline with idempotent consumers lets you:

- Reduce synchronous fan-out on the request hot path.
- Handle retries and dead-letter queues explicitly.
- Track lag per projection/read model.
- Backfill/rebuild read models without modifying the primary write transaction.
- Define eventual consistency SLAs per use case.

In return, the system must operate the event pipeline, idempotency, and reconciliation. Neither option is universally better; choose based on atomicity, latency, and operational requirements.

## 22. Multi-Table Batches and Read Consistency Requirements

Some code immediately runs after sending a logged batch:

```java
OrderById order = orderRepository.findById(key).orElseThrow();
List<OrderByCustomerDay> list = dayRepository
    .findByKey_TenantIdAndKey_CustomerIdAndKey_BucketDay(
        tenantId, customerId, day
    );
```

These are two queries to **two different tables/partitions**. Even if the writer used a logged batch and each reader uses `LOCAL_QUORUM`, no **shared two-table snapshot** is provided across the two calls.

If a screen demands strictly synchronized state, the design can:

1. Choose **one authoritative table** for business decisions.
2. Accept that the read model displays slightly later and show a freshness indicator.
3. Use a version/operation ID and only render once the projection reaches the required version.
4. Build event-driven materialization in a pipeline with progress tracking.
5. Avoid using data from an unconverged projection to authorize payments or access permissions.

**Cassandra's consistency level does not create transaction isolation across two independent queries.**

## 23. Batches with Skewed Data and Partitions

A multi-partition batch can touch:

- Many small partitions across many nodes.
- One extremely hot partition with hundreds of mutations.
- A few rows containing large payloads.
- Multiple datacenters with different replication factors.

The cost does not depend solely on CQL statement count, but on:

| Variable | Why It Matters |
| --- | --- |
| **Partition count** | Increases replica set / coordinator fan-out |
| **Table count** | Data/compaction and read models have different lifecycles |
| **Bytes/mutation** | Increases network, memory, and batchlog size |
| **Replica RF/CL** | Determines acknowledgment threshold, impacting latency/failure |
| **Cross-DC traffic** | Can inflate tail latency and enlarge failure surface |
| **Hot partition** | Same replicas bear high load even with few partitions |
| **TTL/tombstones** | Writes/deletes create read and compaction overhead later |
| **Batchlog load** | Large logged batches incur cost on the batchlog path |
| **Retry load** | Mass timeouts easily trigger retry storms |
| **Compaction/disk** | Mutation fan-out increases storage pressure |

Limiting batch size is a **defensive measure**, not a mechanism that automatically optimizes your schema.

## 24. Real-World Scenario: Updating Order Status

A system has:

- `orders_by_id` — authoritative lookup for order status.
- `orders_by_customer_day` — customer/day order history screen.
- Payment gateway — system external to Cassandra.
- Event bus — propagates status changes to other services.

### Option A: One Logged Batch for Both Cassandra Tables

Possible processing path:

1. Payment gateway confirms the operation.
2. Service sends a logged batch updating both tables.
3. On success, service confirms application status.
4. On timeout, service reconciles by operation ID.
5. Event bus still must be published separately, with idempotency.

**Pros:** Cassandra has the batchlog to help eventually apply the two-mutation group once accepted by the batch mechanism. **Limitations:** No isolation across the two tables, no transaction spanning the payment gateway/event bus.

### Option B: Write Authoritative Source Then Update Projection Asynchronously

Possible processing path:

1. Payment gateway confirms the operation.
2. Write authoritative state by key, with CAS/idempotency if needed.
3. Emit event through a reliable mechanism.
4. Consumer updates `orders_by_customer_day`, with retry/dedup.
5. Monitor/reconcile projection lag; UI can show a syncing status.

**Pros:** Hot path can reduce synchronous multi-partition writes and has a clear projection recovery mechanism. **Limitations:** Projection can lag, pipeline is more complex, requires outbox/reliable event emission.

### Option C: Using BATCH Like a SQL Transaction

Mistake:

```text
BEGIN BATCH
  chargePaymentGateway()
  updateCassandra()
  publishKafka()
APPLY BATCH
```

The block above is **INVALID pseudocode**. CQL BATCH only contains Cassandra-supported DML; it cannot call external APIs or roll back an entire workflow. If the business requires cross-system consistency, design a saga/transaction orchestration or an appropriate mechanism.

## 25. Security, Tenant Isolation, and BATCH

One batch can contain multiple partitions with different tenant IDs. **Cassandra BATCH does not automatically restrict data to a single tenant.**

For multi-tenant APIs:

- Derive the tenant from authentication/authorization context; do not trust arbitrary client input.
- Validate that **every** statement has the appropriate partition key/tenant.
- Ensure a batch does not mix data from another tenant due to a bug when building the list.
- Do not accept raw CQL or arbitrary table/column names from users.
- Use prepared statements to bind values; table names must be controlled by code.
- Enforce limits on request size and mutation count/bytes.
- Do not log full batch payloads, customer IDs, payment refs, or sensitive data.
- Run migrations/indexes/schema DDL under an appropriate role, not via runtime batch requests.

**A batch is a group of operations, not an authorization boundary.** One wrong-tenant statement inside a batch can still cause data leakage or corruption if application-layer permissions are not properly enforced.

## 26. Integration Testing for Guarantee Boundaries

Unit tests of a method building `BatchStatement` only verify Java logic. To prove CQL behavior, you need a **Cassandra test cluster** with appropriate schema/RF/topology.

### Test A — Single-Partition UNLOGGED BATCH

1. Create `order_items_by_order` in the test keyspace.
2. Seed or use a fresh `order_id`.
3. Send an unlogged batch adding two `line_no` entries with the **same** `tenant_id, order_id`.
4. Read the entire partition by key.
5. Assert there are two rows, each with the expected SKU/quantity.
6. Test duplicate line numbers or concurrent writes to understand timestamp/overwrite semantics.

**Do not treat happy-path tests as proof for all node failure/isolation scenarios.**

### Test B — Multi-Partition UNLOGGED BATCH

1. Prepare two distinct `order_id` values.
2. Send an unlogged batch targeting two partitions.
3. Verify that Cassandra may warn about multi-partition unlogged batches depending on version.
4. In an isolated fault-injection environment, induce a partial failure condition.
5. Observe the application's recovery path.

**Goal:** Recognize that there is no batchlog to guarantee eventual group completion on failure; do not assert that one specific failure pattern occurs deterministically on every run.

### Test C — Multi-Partition LOGGED BATCH

1. Send a logged batch writing to both defined read models.
2. Verify both mutations when the request succeeds.
3. Check the request's CL and payload/latency.
4. Simulate coordinator/replica failure on the test cluster.
5. Measure observability of partial state between the two partitions if a scenario can be reproduced.
6. Monitor batchlog/replay using version-appropriate observability tools.

**Do not infer from a "success" test that cross-partition isolation exists**; to prove limits, design appropriate fault/visibility tests.

### Test D — Counter Retry

1. Seed a counter or use a fresh key.
2. Increment via `COUNTER BATCH`.
3. Simulate a client-side request timeout.
4. Verify why unconditional retries can double-count.
5. Design an event ID/dedup solution if the business requires exact counts.

### Test E — Conditional Mutation

1. Seed `status=PENDING`.
2. Send `UPDATE ... IF status='PENDING'`.
3. Assert `[applied]=true`.
4. Send again with the same condition.
5. Assert the subsequent attempt is not applied, unless another write altered the state.
6. Verify serial CL/regular CL per policy.

### Test F — Size/Throughput

Create test datasets:

| Scenario | Partition Count | Measurement Target |
| --- | --- | --- |
| 5 items of the same order | 1 | Small single-partition batch |
| 5 items across 5 orders | 5 | Fan-out difference |
| Many async independent writes | N | Throughput with bounded concurrency |
| One large logged batch | N | Batchlog/latency/memory/errors |
| One large mutation | 1 | Bytes, timeout, partition pressure |
| Many short batches with retries | Varies | Fault tolerance and idempotency |

Measure p50/p95/p99, total throughput, coordinator load, batch warnings, pending requests, and resource consumption. Benchmarking against a single-node cluster does not reflect real RF3/multi-DC costs.

## 27. Common Errors and Troubleshooting

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Batch slower than single writes | Fan-out, batchlog, large mutations | Use independent statements with bounded concurrency if batching isn't needed |
| Cassandra warns on multi-partition unlogged batch | No single-partition scope | Inspect full partition key/table; choose a different design |
| Batch exceeds warning/fail size | Too many statements or large payloads | Bound bytes/partition count; do not use batch for bulk loading |
| Client sees new A, stale B after logged batch | No cross-partition isolation | Design authoritative reads/version gating or eventual UI |
| Batch times out yet some rows changed | Unknown outcome, partial visibility | Reconcile by operation ID, idempotent retry |
| Counter retry increments count twice | Counter increments are not idempotent | Avoid blind retries; use dedup/event aggregation |
| Two UPDATEs to same cell in batch give unexpected result | Same timestamp/tie-breaking | Do not rely on statement order; use a single mutation/CAS |
| Repository `saveAll` lacks expected semantics | Confusing convenience API with CQL logged batch | Inspect generated statements and version behavior |
| BATCH fails to keep two read models immediately in sync | No cross-partition isolation | Use versioning, reconciliation, and read-side design |
| `IF` in multi-partition batch rejected | LWT/conditional batch restrictions | Review CQL constraints and scope conditions appropriately |
| Read-after-write in another DC sees stale data | LOCAL_QUORUM does not intersect across DCs | Review routing, replication lag, and global consistency |
| Many tombstones after batch | Binding nulls/DELETEs/heavy TTLs | Fix PATCH semantics, retention, and compaction policy |
| Bulk job overloads coordinator | All mutations crammed into one giant batch | Distribute writes with bounded concurrency/backpressure |
| Batch contains items from another tenant | Missing scope validation while building | Validate all keys/tenants before execution |
| Payment notification sent twice | Workflow retry with side effects | Idempotency keys, outbox/saga, and reconciliation |
| Query with `SELECT` inside batch fails | Batch does not support intermediate reads | Read outside the batch or use LWT for conditions |
| `Unavailable` error despite small batch | Insufficient replicas for CL, not batch size | Check RF/topology/CL/node health |

### Practical Investigation Sequence

1. Check the actual **CQL/BatchStatement type** sent.
2. Note the **distinct partition count**, not just statement count.
3. Inspect each complete partition key and which table it belongs to.
4. Measure **bytes/batch**, timeouts, retries, and batch warnings.
5. Check batchlog/replica health along with the active CL.
6. Check which mutations were observed in each table/partition after the error.
7. Compare against business requirements: atomic eventual apply or simultaneous isolation?
8. Inspect side effects, idempotency, TTL/counters, and competing writes.
9. If needed, replace giant batches with bounded async writes or a different read model architecture.

## 28. Self-Check Exercises

### Exercise 1 — Same Partition or Not?

Two `INSERT` statements into `order_items_by_order` have the same `tenant_id` and `order_id`, and different `line_no`. Do they belong to one partition, and which batch type is worth considering?

<details>
<summary>Suggested Answer</summary>

Yes. The partition key is the composite `(tenant_id, order_id)`; `line_no` is only a clustering column. A small `UNLOGGED BATCH` can be appropriate to group same-partition mutations. You still need to limit size and analyze business requirements.

</details>

### Exercise 2 — Two Tables with the Same Order ID

One mutation into `orders_by_id` and one mutation into `order_items_by_order` share the same `tenant_id` and `order_id`. Can this be considered a single-partition batch?

<details>
<summary>Suggested Answer</summary>

No. Partitions are evaluated per table; two different tables do not form a single shared partition just because key values match. This is a cross-table/multi-partition batch, with corresponding isolation boundaries.

</details>

### Exercise 3 — Does a Logged Batch Have Isolation?

A logged batch updates A and B in two partitions. A reader observes new A but stale B for a brief period. Did Cassandra necessarily violate the logged batch guarantee?

<details>
<summary>Suggested Answer</summary>

No. A logged batch has the batchlog mechanism to help eventually apply the mutation group, but lacks general cross-partition isolation. Readers can observe intermediate states.

</details>

### Exercise 4 — Multi-Partition Unlogged Batch on Failure

An unlogged batch writes to 10 partitions, then the coordinator fails. Can the application assume the entire batch was not written and resend it?

<details>
<summary>Suggested Answer</summary>

No. Some mutations may already have applied, and an unlogged batch has no batchlog to guarantee cross-partition group completion. You must reconcile and retry idempotently, or choose a logged batch/different architecture if the business needs atomic eventual application.

</details>

### Exercise 5 — Batching to Ingest Millions of Rows

An import job puts 1 million rows into one `BEGIN BATCH` and sends it at once. Is this a good default throughput strategy?

<details>
<summary>Suggested Answer</summary>

No. A giant multi-partition batch heavily loads the coordinator/batchlog, memory/network, and replicas. Use independent asynchronous prepared statements with bounded concurrency, rate limiting, and proper partition key design.

</details>

### Exercise 6 — Counters and Retries

A client sends a `COUNTER BATCH` incrementing view counts for two articles, receives a timeout, and retries the exact batch. Are the counters guaranteed to increment only once?

<details>
<summary>Suggested Answer</summary>

No. Counter increments are not idempotent; the first request may have applied partially or fully despite the client timeout. Retrying can double-increment. If exact-once per event is required, use event ID/dedup or reconciled aggregation.

</details>

### Exercise 7 — Statement Order in a Batch

A batch updates the same `status` column twice: first to `PAID`, then to `CANCELLED`. Is the final value guaranteed to be `CANCELLED`?

<details>
<summary>Suggested Answer</summary>

Do not rely on statement position. Cassandra uses timestamps and tie-breaking/conflict semantics. Batch designs should not have competing mutations on the same cell; use one deterministic mutation or LWT.

</details>

### Exercise 8 — Conditional Payment Status

A service needs to "transition to PAID only if still PENDING". Is a logged batch without `IF` sufficient?

<details>
<summary>Suggested Answer</summary>

No. A logged batch does not perform compare-and-set. Use `UPDATE ... IF status = 'PENDING'` or an appropriate concurrency coordination design, check `[applied]`, and choose consistent serial consistency.

</details>

### Exercise 9 — Logged Batch and Payment Gateway

After the gateway captures payment, the service sends a logged batch and times out. Should it call the gateway to capture payment again?

<details>
<summary>Suggested Answer</summary>

Never blindly retry side effects. The Cassandra batch and the payment gateway live in two separate systems. You must use payment/operation idempotency keys and reconcile outcomes before proceeding.

</details>

### Exercise 10 — Sizing a Batch

A batch has 5 statements, each containing a 2 MB payload. The team assumes the batch is definitely small because it only has 5 statements. Is that assessment correct?

<details>
<summary>Suggested Answer</summary>

No. Batch size depends on mutation bytes, not just statement count. Measure payload size, limits, and warnings per Cassandra version; storing large data also requires evaluating appropriate schema/blob storage.

</details>

## 29. Pre-Production Checklist for Using CQL BATCH

- [ ] Documented business requirements: atomicity, isolation, latency, or throughput.
- [ ] Verified **same table and full partition key** when claiming "single partition".
- [ ] Not treating the same tenant/order ID across **two tables** as the same partition.
- [ ] Know which of `LOGGED`, `UNLOGGED`, and `COUNTER` is being used.
- [ ] Understand that `BEGIN BATCH` defaults to LOGGED.
- [ ] Not using BATCH merely to speed up multi-partition bulk ingestion.
- [ ] For same-partition mutations, consider a small UNLOGGED BATCH only if genuinely needed.
- [ ] For multi-partition UNLOGGED BATCH, accept partial-outcome risk or change architecture.
- [ ] For multi-partition LOGGED BATCH, understand batchlog and that **eventual completion differs from isolation**.
- [ ] Do not expect SQL-style rollback on timeout/step failure.
- [ ] Do not use BATCH to combine `SELECT`, if/else logic, or external API calls outside Cassandra.
- [ ] Do not rely on the order of two mutations touching the same cell within a batch.
- [ ] Use LWT/conditional mutations when compare-and-set is required, within valid partition scope.
- [ ] Distinguished regular CL from LWT serial consistency.
- [ ] Have operation ID/idempotency and reconciliation when write outcome is unknown.
- [ ] Do not unconditionally retry counter increments or financial side effects.
- [ ] Enforce limits on **bytes, statement count, and distinct partitions** per batch.
- [ ] Reviewed oversized-batch and multi-partition unlogged warnings for the Cassandra version.
- [ ] Benchmarked against independent prepared statements with bounded concurrency.
- [ ] Configured CL, timeouts, and local datacenter appropriate to RF/topology.
- [ ] Do not expect `LOCAL_QUORUM` in two different DCs to automatically yield global read-after-write.
- [ ] Not using BATCH to patch over incorrect partition keys, clustering schemas, or query paths.
- [ ] Controlled null/UNSET, TTL, timestamps, and tombstones in every mutation.
- [ ] Verified repository `saveAll`/`CassandraTemplate` semantics on the project's version.
- [ ] Have integration tests for same-partition, multi-partition, and fault/timeout cases.
- [ ] Have monitoring for P95/P99, batch size, batchlog, retries, unavailable/timeouts, and coordinator load.
- [ ] Verified tenant authorization for **every statement** in the batch.
- [ ] Designed read model consistency/version gating if the UI must not display divergent data.
- [ ] Do not run fault injection or load-breaking batch benchmarks in production outside approved procedures.

**Conclusion:** **CQL BATCH** is a tool for **grouping mutations** with different guarantees depending on batch type and partition scope. A **single-partition batch** is suitable when a group of changes within the same partition must be processed as one unit; a **multi-partition logged batch** uses the **batchlog** to help complete the mutation group under Cassandra's recovery mechanism, but **does not provide simultaneous isolation or SQL rollback**; a **multi-partition unlogged batch** has no equivalent guarantee on failure; and a **counter batch** requires special care around retries. In **Spring Data Cassandra**, start from the partition key and query-driven design, pick the right CQL semantics, bound batch size, and build idempotency/reconciliation for critical business workflows.
