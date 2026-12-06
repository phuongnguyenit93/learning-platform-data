# Cassandra Batches and Why They Are Not Automatically Bulk-Write Accelerators

## 1. The Question: Is Packing 1,000 Statements into One Batch Faster?

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications learn to access NoSQL models including MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). With Cassandra, design must begin from **partition keys, mutation paths, consistency levels, and load distribution**. The keyword `BATCH` often reminds newcomers of JDBC batching or a bulk-insert accelerator that speeds up writes by bundling statements. That mental model is **generally wrong for Cassandra**.

Suppose a Java service needs to write 1,000 events across 1,000 different customers:

```text
INSERT event WHERE tenant_id='t-1' AND customer_id='c-1'
INSERT event WHERE tenant_id='t-1' AND customer_id='c-2'
...
INSERT event WHERE tenant_id='t-1' AND customer_id='c-1000'
```

Wrapping 1,000 statements in `BEGIN BATCH ... APPLY BATCH` **does not magically turn them into a faster distributed write**. Each partition still has to route mutations to its owning replicas. Worse, a giant batch spanning hundreds of partitions adds batchlog overhead, coordinator pressure, queueing, timeouts, and recovery hazards.

Conversely, two or three mutations targeting the **same partition** that must behave as a grouped mutation can be a valid batch use case. Always identify **the goal of batching** before picking a Java API.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `LOGGED`, `UNLOGGED`, and `COUNTER` batches in CQL.
2. Explain the **batchlog** and the boundaries between **atomicity**, **isolation**, **durability**, and **performance**.
3. Identify partitions from `PRIMARY KEY` rather than confusing partitions with tables, tenants, or query names.
4. Choose among **single-partition batches**, **bounded-concurrency independent async writes**, and **redesigning the data model**.
5. Write Java using DataStax/Apache Cassandra Java Driver 4.x with `PreparedStatement`, `BatchStatement`, and bounded `executeAsync`.
6. Handle timeouts, retries, idempotency, consistency levels, and concurrency/performance testing.
7. Recognize when Cassandra batches must not substitute for cross-store transactions or relational ACID guarantees.

## 2. Recap: Cassandra Stores by Partition, Not as a "Jointly Updated Table"

Cassandra distributes data by **partition key**. In CQL, `PRIMARY KEY` specifies the partition key and clustering columns. Rows sharing the **same partition key value in the same table** belong to one logical partition; distinct partitions map across token ranges and replica sets.

Example:

```sql
CREATE TABLE order_items_by_order (
    tenant_id text,
    order_id uuid,
    line_no int,
    sku text,
    quantity int,
    unit_price_minor bigint,
    PRIMARY KEY ((tenant_id, order_id), line_no)
) WITH CLUSTERING ORDER BY (line_no ASC);
```

Here:

- `(tenant_id, order_id)` is the **composite partition key**.
- `line_no` is the **clustering column**.
- Every line item for the same `(tenant_id, order_id)` in this table sits in one partition.
- Two different `order_id`s belong to two different partitions (barring token collisions, they remain distinct logical partitions).

Contrast:

```sql
CREATE TABLE audit_events_by_customer (
    tenant_id text,
    customer_id text,
    event_id timeuuid,
    payload text,
    PRIMARY KEY ((tenant_id, customer_id), event_id)
) WITH CLUSTERING ORDER BY (event_id DESC);
```

Two different `customer_id`s within the same tenant are **two logical partitions**. Never claim "both belong to tenant t-1, so a batch is single-partition."

### 2.1. Partitions, Replicas, and Coordinators

When the Java Driver sends a write:

1. The driver picks an eligible coordinator using metadata, policies, and topology.
2. The coordinator receives the mutation and coordinates writes to the partition's owning replicas per replication strategy.
3. Replicas persist via internal storage paths, including commit logs/memtables and configured sync policies.
4. The coordinator acknowledges once **consistency level** and processing conditions are met.

A batch spanning many partitions fans out to many replica sets. **One request from Java** does not equal **one physical write to one disk or one replica**.

```mermaid
flowchart LR
    A[Java CQL Driver] --> B[Coordinator]
    B --> C[Partition A: replica set A]
    B --> D[Partition B: replica set B]
    B --> E[Partition C: replica set C]
```

### 2.2. Partition Size Is Also a Design Limit

Cramming all events of a tenant into **one partition** just to enable single-partition batches is not a universal solution. Overly large, row-heavy, or high-write partitions cause hotspots, slow reads/compaction, and erratic latency. Cassandra works best with **partitions bounded around access patterns**, such as time buckets or individual aggregates.

Thus, two independent questions arise:

- **Do multiple mutations truly need the same partition to guard an invariant?**
- **Can the chosen partition handle realistic write rates and data lifecycles?**

## 3. Three Types of CQL Batches to Distinguish

### 3.1. LOGGED Batch

```sql
BEGIN LOGGED BATCH
    INSERT INTO order_items_by_order
        (tenant_id, order_id, line_no, sku, quantity, unit_price_minor)
    VALUES ('t-1', 11111111-1111-1111-1111-111111111111, 1, 'p-42', 2, 125000);

    INSERT INTO order_items_by_order
        (tenant_id, order_id, line_no, sku, quantity, unit_price_minor)
    VALUES ('t-1', 11111111-1111-1111-1111-111111111111, 2, 'p-51', 1, 99000);
APPLY BATCH;
```

**LOGGED** is the default when writing `BEGIN BATCH` under standard CQL semantics. For multi-partition logged batches, Cassandra uses a **batchlog** to support eventual atomicity across the mutation group within its supported failure model. It is **not a permanent business redo log keeping all events forever**.

Some Cassandra optimizations skip unnecessary batchlog writes for single-partition batches since a single partition already provides atomic semantics. Do not assume every `BEGIN LOGGED BATCH` incurs identical batchlog cost across all cases and versions.

### 3.2. UNLOGGED Batch

```sql
BEGIN UNLOGGED BATCH
    INSERT INTO order_items_by_order
        (tenant_id, order_id, line_no, sku, quantity, unit_price_minor)
    VALUES ('t-1', 11111111-1111-1111-1111-111111111111, 3, 'p-68', 1, 78000);

    UPDATE order_items_by_order
    SET quantity = 4
    WHERE tenant_id = 't-1'
      AND order_id = 11111111-1111-1111-1111-111111111111
      AND line_no = 1;
APPLY BATCH;
```

**UNLOGGED** avoids the dedicated batchlog. Therefore, in a **multi-partition unlogged batch**, failures can leave only part of the batch applied. For mutations within **a single partition** under supported Cassandra semantics, partition-level atomicity guarantees still apply. Never extrapolate that guarantee to multiple partitions or treat it like a rolling-back ACID transaction.

**UNLOGGED does not mean "skip the replica commit log."** The batchlog (coordination metadata for logged batches) and each replica's commit log are **two completely different mechanisms**. Using `UNLOGGED` never turns off Cassandra's normal write durability path.

### 3.3. COUNTER Batch

`counter` columns use specialized update mechanics and require their own batch type:

```sql
CREATE TABLE views_by_article (
    tenant_id text,
    article_id text,
    view_count counter,
    PRIMARY KEY ((tenant_id), article_id)
);

BEGIN COUNTER BATCH
    UPDATE views_by_article
    SET view_count = view_count + 1
    WHERE tenant_id = 't-1' AND article_id = 'a-42';

    UPDATE views_by_article
    SET view_count = view_count + 1
    WHERE tenant_id = 't-1' AND article_id = 'a-51';
APPLY BATCH;
```

Counter mutations are **not idempotent**: if a timeout leaves the outcome unknown and the client retries, the counter can increment twice. Counter batches cannot arbitrarily mix counter and non-counter statements. Check limits, contention, and counter semantics in your running version; it is not a general-purpose ACID `UPDATE ... SET x = x + 1`.

### 3.4. Quick Comparison Table

| Criterion | LOGGED | UNLOGGED | COUNTER |
|---|---|---|---|
| Primary purpose | Coordinate mutation group via batchlog when needed | Group mutations without batchlog | Group counter updates |
| Batchlog for multi-partition | Yes, per logged-batch mechanism | No | Counter-specific handling; not a regular logged batch |
| On multi-partition failure | Replays to achieve eventual atomicity under valid conditions | Partial application possible | Does not guarantee exactly-once |
| Cross-partition isolation? | **No** | **No** | **No** |
| Lower latency / faster than separate commands? | **Not by default**; often slower | **Not by default** | **Not by default** |
| Used for counters? | Never mix counters with non-counters | Do not substitute for counter batches | Yes |
| Risks to check | Batchlog overhead, oversized batches, timeouts | Partial application, coordinator hotspots | Retries double-counting, counter semantics |

## 4. Atomicity Is Not Isolation or an ACID Transaction

This is the most common source of confusion when seeing the word "atomic" in Cassandra docs.

### 4.1. Eventual Atomicity of Logged Batches

When a logged batch contains multiple mutations, the batchlog enables Cassandra to **replay missing mutations** if a node or coordinator fails, within supported recovery bounds. The aim is that all mutations in the batch eventually apply consistently.

However, that **does not mean concurrent readers see strictly all-before or all-after across different partitions**. Individual mutations apply to their respective replicas/partitions at different instants.

Example:

```text
T1  LOGGED BATCH containing write A to partition P1 and write B to P2.
T2  Coordinator/replicas begin applying the batch.
T3  Reader reads P1 and observes A.
T4  Another reader reads P2 and does not yet see B.
T5  Remaining writes complete/replay via supported recovery.
```

This illustrates the **lack of cross-partition isolation**, not a fixed execution trace. Read/write consistency levels, repairs, and network failures further shape what readers observe.

### 4.2. Single-Partition Batching Has a Narrower Scope

When all mutations hit the same partition, Cassandra provides **partition-scoped** atomicity/isolation for supported batches. That is a solid reason to group line items of an Order into one partition and update them in a short batch.

Still:

- Never treat mutations across **two different tables** as "one partition" just because they share `tenant_id` or `order_id`.
- Never treat "single-partition atomicity" as a serializable transaction enforcing invariants across multiple aggregates.
- Never assume multi-row batches deliver snapshot isolation to all concurrent queries, paging, or replicas.
- If a check like "create only if absent" is needed, evaluate **LWT/conditional updates** and their limits rather than using a plain batch.

### 4.3. BATCH Does Not Guarantee Relational Rollback

RDBMS transactions invoke BEGIN/COMMIT/ROLLBACK, isolation levels, and constraints. Cassandra `BEGIN BATCH ... APPLY BATCH` **does not provide the same semantics**. Specifically:

- There is no application-driven `ROLLBACK BATCH` undoing mutations already visible across partitions.
- Logged batches do not let Java code "roll back half a transaction" upon hitting a business error later in code.
- They provide no cross-partition isolation and cannot enforce arbitrary multi-partition invariants like serializable transactions.
- They do not extend transactions into Redis caches, MongoDB documents, or Neo4j graphs.

**Explicitly identify the invariant you need to protect**, rather than treating "atomic" as a blanket promise.

## 5. What Is the Batchlog and Why Does It Add Overhead?

To see why batches are not faster by default, trace a **multi-partition logged batch**.

```mermaid
flowchart TD
    A[Java sends LOGGED BATCH] --> B[Coordinator receives mutation group]
    B --> C[Coordinates saving batchlog on eligible nodes]
    C --> D[Dispatches P1 mutation to P1 replicas]
    C --> E[Dispatches P2 mutation to P2 replicas]
    C --> F[Dispatches P3 mutation to P3 replicas]
    D --> G[Tracks completion status]
    E --> G
    F --> G
    G --> H[Clears batchlog once eligible]
    C -. coordinator fails .-> I[Batchlog replays pending mutations]
```

This conceptual diagram does not specify exact RPCs or ACK timing for every Cassandra version. The **batchlog** lets Cassandra recover and replay logged-batch mutations per operational rules; it **differs from**:

- **Commit log:** per-replica log protecting writes before memtables flush to SSTables.
- **Hints / hinted handoff:** mechanism forwarding missed writes to temporarily unavailable replicas under supported rules.
- **CDC / outbox:** ways systems stream changes to downstream business consumers.
- **Backups / PITR:** independent recovery mechanisms against data loss or accidental deletes.

### 5.1. Adding a Batchlog Does Not Reduce Mutation Count

A batch spanning 200 partitions still hits 200 logical partitions and all their replicas. A logged batch actually adds steps:

1. Parsing/packaging the statement list into a batch.
2. Coordinating batchlog persistence for multi-partition batches.
3. Distributing mutations to each target replica set.
4. Tracking completion and cleaning up the batchlog.
5. Handling replay, timeouts, and side effects on failures.

This is **extra overhead paid for batch semantics**, not a mechanism to "buffer 200 INSERTs and flush once to one disk."

### 5.2. Durability Still Depends on Consistency Level

How many replicas must ACK a write is governed by the configured **consistency level** (e.g., `ONE`, `LOCAL_QUORUM`, `QUORUM`) per topology. The batchlog does not override replica acknowledgment requirements, and coordinator acceptance does not mean every replica immediately holds identical state.

On timeouts, distinguish:

- **Client missed the response:** mutations may be partially applied, fully applied, or still replaying.
- **Server returned consistency failure:** you cannot assume zero replicas received mutations.
- **Logged batch awaiting replay:** missing changes may still materialize after the client logged an error.
- **UNLOGGED multi-partition batch:** lacks the logged batchlog to replay missing parts.

Therefore, after a batch timeout, **never blindly re-submit the whole batch containing non-idempotent mutations** expecting guaranteed safe completion.

## 6. Why Can Multi-Partition Batching Be Slower?

Developers coming from JDBC are used to:

```java
// JDBC mindset example, NOT a Cassandra API pattern:
preparedStatement.addBatch();
preparedStatement.executeBatch();
```

In an RDBMS, the server can fold inserts into one transaction or optimize local SQL execution. **Cassandra is partitioned across distributed nodes**: a batch never turns thousands of partitions into one local physical disk write on a single node.

### 6.1. Main Sources of Cost

| Cost source | Multi-partition batch | Controlled independent writes |
|---|---|---|
| Coordinator | One coordinator orchestrates huge fan-out | Token-aware driver spreads load across proper coordinators |
| Batchlog | LOGGED batches add batchlog write and cleanup work | No batchlog needed for independent writes |
| Network | One initial request still fans out many internal RPCs | Separate requests pipelined/concurrent across connections |
| Tail latency | Whole batch waits on the slowest partition/replica | Individual writes can be observed/retried separately |
| Backpressure | One giant batch spikes load at the coordinator | Concurrency caps smooth out load |
| Error handling | Timeouts obscure which mutations applied | Per-write operation IDs and granular tracking |
| Memory | Large batches consume heap for payloads and state | Small bounded streaming windows |

**Sending fewer round trips from Java does not mean higher cluster throughput.** Latency might look low on a toy setup, yet CPU, RPC fan-out, batchlog writes, and skew degrade throughput and p99 latency as partition counts grow.

### 6.2. When Can Batches Be Useful?

- **Mutation groups needing Cassandra batch atomicity** that are small and strictly bounded.
- **Multiple statements in the same partition**, when a business action writes several rows of one aggregate together.
- **Specific grouped-mutation use cases** whose trade-offs were verified on a real cluster.

Avoid batches merely because:

- You have 100,000 rows to import.
- `BATCH` shares a name with JDBC batching.
- You want to "cut request counts to Cassandra" across unrelated partitions.
- You want strongly isolated multi-partition transactions.
- The Java client lacks proper queueing, concurrency, and rate limiting.

### 6.3. "Bigger BATCH Means Faster" Is an Anti-Pattern

Suppose 100,000 events need ingesting across distinct customer partitions. Packing them into one logged batch can:

- Dump a massive payload onto one request and one coordinator.
- Trigger size warnings or rejections against configured thresholds.
- Let one slow replica stall the entire batch.
- Inflate retry cost with no visibility into what already applied.
- Spike batchlog, commit log, memtable, GC, and network pressure.

Cassandra provides batch-size warning and failure thresholds—for example `batch_size_warn_threshold_in_kb` and `batch_size_fail_threshold_in_kb` in applicable versions. **Never hardcode "5 KB / 50 KB limits" as universal across every deployment**; verify settings, behavior, and versions against your actual cluster.

## 7. Choosing a Strategy by Partition and Invariant

A quick decision table:

| Requirement | Preferred option to evaluate | Why? |
|---|---|---|
| Writing 3 line items in the **same Order partition** | Small single-partition batch or matching mutation | One logical aggregate, tight operation scope |
| Writing 10,000 events across **10,000 customer partitions** | Prepared statements + bounded-concurrency async writes | Distributes load across replicas; avoids batchlog/coordinator hotspots |
| Two partitions should eventually both apply after transient failure | Small LOGGED batch if semantics suffice | Batchlog aids eventual atomicity, though without isolation |
| Readers must observe two partitions change at the exact same instant | **Cannot be solved by Cassandra batch alone** | No cross-partition isolation |
| Recording view counters | Counter updates/batches when appropriate | Non-idempotent; never wrap arbitrarily in regular/logged batches |
| "Deduct stock only if available" | Conditional update/LWT or suitable source, not bare BATCH | Invariant requires contention check |
| Writing events and updating Redis, MongoDB, Neo4j | Command/outbox/workflow + idempotent consumers | Cassandra batch never spans multiple datastores |
| Bulk importing files | Bulk loading/data pipelines per tool/version | Needs partitioning, streaming, pacing, and monitoring |

### 7.1. Group by **Partition Key**, Not Table Name

Wrong:

```text
1000 INSERTs into the same audit_events_by_customer table
-> "Same table, so one batch will be fast."
```

Right:

```text
Inspect PRIMARY KEY ((tenant_id, customer_id), event_id).
Different customer_id -> different logical partition.
Bounded-concurrency independent writes usually fit better
when eventual atomicity across all 1,000 events is unnecessary.
```

Sharing a keyspace or datacenter **never makes rows share a partition**. Even two tables with identical partition key columns and values are **two distinct logical partitions**, so they do not automatically qualify for single-partition batch semantics.

### 7.2. Data Models Must Follow Queries

If the app frequently reads all line items for an order, partitioning by `(tenant_id, order_id)` makes clear sense. If it queries events by customer and time window, partitioning by `(tenant_id, customer_id, day_bucket)` prevents unbounded partition growth.

Never alter a partition key just to "squeeze all writes into one batch"; it also governs load balancing, partition sizing, queries, clustering, and retention/TTL. Changing a partition key means **a schema change and data migration**, not a Java flag.

## 8. CQL Examples: Valid Scopes and Anti-Patterns

### 8.1. Small Single-Partition Batch

Using `order_items_by_order` from Section 2:

```sql
BEGIN UNLOGGED BATCH
    INSERT INTO order_items_by_order
      (tenant_id, order_id, line_no, sku, quantity, unit_price_minor)
    VALUES
      ('t-1', 11111111-1111-1111-1111-111111111111, 1, 'p-42', 2, 125000);

    INSERT INTO order_items_by_order
      (tenant_id, order_id, line_no, sku, quantity, unit_price_minor)
    VALUES
      ('t-1', 11111111-1111-1111-1111-111111111111, 2, 'p-51', 1, 99000);
APPLY BATCH;
```

Both rows share partition key `('t-1', 11111111-...)`. This is a legitimate candidate for batching multiple line items of one order after checking partition sizes and your Cassandra version's semantics.

**Do not infer from this snippet that it also creates an Order header in another table or settles payment.** It affects only the line-items partition.

### 8.2. Anti-Pattern: Large Multi-Partition Logged Batch

```sql
-- ANTI-PATTERN: never use LOGGED BATCH just to bulk-load
-- thousands of unrelated customers.
BEGIN LOGGED BATCH
    INSERT INTO audit_events_by_customer
      (tenant_id, customer_id, event_id, payload)
    VALUES ('t-1', 'c-1', now(), 'event-A');

    INSERT INTO audit_events_by_customer
      (tenant_id, customer_id, event_id, payload)
    VALUES ('t-1', 'c-2', now(), 'event-B');

    INSERT INTO audit_events_by_customer
      (tenant_id, customer_id, event_id, payload)
    VALUES ('t-1', 'c-3', now(), 'event-C');
APPLY BATCH;
```

Only three customers are shown for readability; what to avoid is **scaling this pattern to hundreds or thousands of customers merely to "group writes."** For independent events, separate prepared INSERTs with bounded concurrency distribute and observe far better.

### 8.3. Never Use Multi-Partition UNLOGGED Promising All-or-Nothing

```sql
-- DO NOT use this if both partitions must recover together on failure.
BEGIN UNLOGGED BATCH
    INSERT INTO audit_events_by_customer
      (tenant_id, customer_id, event_id, payload)
    VALUES ('t-1', 'c-1', now(), 'x');

    INSERT INTO audit_events_by_customer
      (tenant_id, customer_id, event_id, payload)
    VALUES ('t-1', 'c-2', now(), 'y');
APPLY BATCH;
```

If a failure occurs after dispatching one partition's mutation and before finishing the second, **there is no batchlog** providing eventual atomicity like a logged batch. If partial completion is acceptable because events are independent, there is no reason to wrap them in a big unlogged batch anyway.

### 8.4. Multi-Table Batches Do Not Create One Shared Partition

Suppose you have:

```sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id uuid,
    customer_id text,
    state text,
    PRIMARY KEY ((tenant_id, order_id))
);

CREATE TABLE order_state_by_customer (
    tenant_id text,
    customer_id text,
    order_id uuid,
    state text,
    PRIMARY KEY ((tenant_id, customer_id), order_id)
);
```

A batch writing to both tables targets **two logical partitions across two tables**. It can maintain two denormalized views with logged-batch eventual atomicity, yet **does not form a serializable transaction**, prevent stale reads, or replace outbox/reconciliation.

Be especially cautious when state changes rapidly: a delayed older batch can revert a materialized/read view to stale state unless timestamp/version/ordering rules are engineered carefully.

## 9. Java Driver 4.x: Deliberate Small Batches

Examples use Java Driver 4.x under `com.datastax.oss.driver.api.core` and Java 17+. Exact Maven coordinates may carry DataStax or Apache Cassandra Java Driver naming by version; check your project dependencies.

A `CqlSession` is managed as a **long-lived** application component (or framework bean), never opened per row or per HTTP request. The driver maintains connection pools, token/replica metadata, and topology-aware routing.

### 9.1. Prepare Statements Once, Bind Per Row

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

PreparedStatement insertItem = session.prepare("""
    INSERT INTO order_items_by_order
        (tenant_id, order_id, line_no, sku, quantity, unit_price_minor)
    VALUES (?, ?, ?, ?, ?, ?)
    """);
```

Here, `session` is an active `CqlSession` connected to the target keyspace with the table already created. Prepared statements should be cached/reused; **never call `prepare` inside a 100,000-row loop** right before batching.

### 9.2. Short Single-Partition UNLOGGED Batch

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.util.List;
import java.util.UUID;

record NewOrderLine(
    int lineNo, String sku, int quantity, long unitPriceMinor
) {}

final class OrderItemBatchWriter {
    private final CqlSession session;
    private final PreparedStatement insertItem;

    OrderItemBatchWriter(CqlSession session) {
        this.session = session;
        this.insertItem = session.prepare("""
            INSERT INTO order_items_by_order
                (tenant_id, order_id, line_no,
                 sku, quantity, unit_price_minor)
            VALUES (?, ?, ?, ?, ?, ?)
            """);
    }

    void writeOrderItems(
            String tenantId, UUID orderId, List<NewOrderLine> lines) {
        if (lines.isEmpty() || lines.size() > 50) {
            throw new IllegalArgumentException(
                "Order must contain 1..50 lines");
        }

        var builder = BatchStatement.builder(DefaultBatchType.UNLOGGED)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

        for (NewOrderLine line : lines) {
            if (line.lineNo() < 1 || line.quantity() < 1) {
                throw new IllegalArgumentException("Invalid order line");
            }
            BoundStatement write = insertItem.bind(
                tenantId,
                orderId,
                line.lineNo(),
                line.sku(),
                line.quantity(),
                line.unitPriceMinor());
            builder.addStatement(write);
        }

        BatchStatement batch = builder.build();
        session.execute(batch);
    }
}
```

Key observations:

- **All line items share the exact `(tenantId, orderId)`**, keeping the batch inside one logical partition of one table.
- `DefaultBatchType.UNLOGGED` is a deliberate choice leveraging single-partition semantics—not chosen assuming it is always faster.
- `LOCAL_QUORUM` fits only when replication strategy, datacenters, and business contracts allow; it is not a blind universal default.
- The 50-line cap is an **example domain rule**, not a fixed Cassandra limit. Measure actual **batch bytes**, field counts, contention, and partition sizes.
- Before writing, verify tenant authorization, `lineNo` uniqueness within the command, currency/pricing rules, and business invariants.
- This code does not protect against duplicate HTTP commands after client timeouts: re-inserting the same primary key converges on row values, yet timestamps, versions, or external effects can still be impacted.

**Never swap `UNLOGGED` for `LOGGED` "just to be safer" without examining mutation scope.** Evaluate both against partition keys, failures, and business semantics.

### 9.3. Small Logged Batch for Two-Partition Eventual Atomicity

If an application genuinely needs two cross-partition mutations grouped for eventual atomicity **without requiring strong isolation**, you can evaluate:

```java
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;

BatchStatement batch = BatchStatement
    .builder(DefaultBatchType.LOGGED)
    .addStatement(insertA)
    .addStatement(insertB)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .build();

session.execute(batch);
```

`insertA` and `insertB` are properly keyed `BoundStatement`s allowed by CQL. **This only illustrates the API**—never build arbitrary statements and fire multi-partition batches without evaluating cluster impact.

Do not make logged batches a **habit across every flow**. If a batch touches a thousand partitions, what business value does the batchlog provide? Without a clear answer, bounded independent writes are usually better.

### 9.4. BatchStatement Is Not a Java Transaction Context

A driver Batch is **a single CQL statement** bundling bound/simple statements. It differs completely from MongoDB `ClientSession` transactions or JDBC connection transactions:

- You cannot open a session transaction where Java executes A, reads results, runs conditional B, and calls `commit/rollback` like an RDBMS.
- You cannot interleave arbitrary Java logic "between two mutations."
- It never spans two Cassandra clusters or Redis/MongoDB/Neo4j.
- It does not automatically resolve business concurrency conflicts or duplicate events.

Conditional expressions inside CQL must obey Cassandra's conditional update/LWT rules rather than acting as distributed serializable locks across arbitrary partitions.

## 10. Java: Writing Across Many Partitions with Bounded Async Writes

When events are **independent** and need no shared group atomicity, a much better pattern than huge logged batches is:

1. Prepare the statement once.
2. Bind each event with its partition key.
3. Dispatch asynchronous requests with **bounded concurrency**.
4. Track outcomes per individual write.
5. Retry selectively based on error type and mutation idempotency.

### 10.1. Small-Window Example

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.UUID;

record AuditEvent(
    String tenantId,
    String customerId,
    UUID eventId,
    String payload
) {}

final class AsyncAuditWriter {
    private final CqlSession session;
    private final PreparedStatement insertEvent;

    AsyncAuditWriter(CqlSession session) {
        this.session = session;
        this.insertEvent = session.prepare("""
            INSERT INTO audit_events_by_customer
                (tenant_id, customer_id, event_id, payload)
            VALUES (?, ?, ?, ?)
            """);
    }

    void writeAll(List<AuditEvent> events) {
        final int concurrency = 32; // Illustrative; must be benchmarked.

        for (int offset = 0; offset < events.size(); offset += concurrency) {
            int end = Math.min(offset + concurrency, events.size());
            List<CompletableFuture<AsyncResultSet>> pending =
                new ArrayList<>();

            for (int i = offset; i < end; i++) {
                AuditEvent e = events.get(i);
                BoundStatement bound = insertEvent.bind(
                        e.tenantId(), e.customerId(),
                        e.eventId(), e.payload())
                    .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM);

                CompletionStage<AsyncResultSet> submitted =
                    session.executeAsync(bound);
                pending.add(submitted.toCompletableFuture());
            }

            CompletableFuture.allOf(
                pending.toArray(CompletableFuture[]::new)
            ).join();
        }
    }
}
```

Written for Java 17+, this demonstrates **bounded in-flight operations** in windows. Understand its limitations:

- Each window sends up to 32 requests and **waits for the entire window to finish** before starting the next; this is not a throughput-optimal scheduler. Production writers use semaphores or reactive pipelines to refill slots immediately as individual writes complete.
- `join()` throws `CompletionException` on failure. Production code must inspect each event's future, record outcomes, and retry per **event ID** instead of failing or logging blindly at the window level.
- Never close `CqlSession` before async requests finish; the session is long-lived.
- Concurrency 32 is not "universally optimal"; tune against latency, in-flight limits, driver pool caps, and topology.
- Large datasets must be **streamed/chunked** rather than loading millions of `AuditEvent`s into one JVM `List`.
- `eventId` must be generated and preserved stably **before retries**. In the sample table, `event_id` is `timeuuid`, so real IDs must be valid TimeUUIDs; binding a random UUID v4 into a `timeuuid` column fails.

### 10.2. Generating the Right Type of TimeUUID

When a partition uses `event_id timeuuid`, generate IDs with matching semantics. DataStax/Apache Cassandra Drivers provide utilities or accepted generators for UUID version 1.

**Never assume `UUID.randomUUID()` is a TimeUUID**: that Java method returns UUID version 4, which differs from CQL `timeuuid`. If UUID-based time ordering is unnecessary, consider a plain `uuid` column paired with a timestamp clustering column rather than hand-rolling non-standard TimeUUIDs.

In tutorials, Cassandra's `now()` can populate a standalone statement, yet **avoid using `now()` to mint a fresh event ID on every client retry** when deduplication/idempotency is required. For deduplicated events, generate one stable ID at the authoritative producer and reuse it across retries.

### 10.3. Why Does Async Beat Huge Logged Batches for Independent Writes?

Asynchronous individual requests let the driver:

- Route each write straight to coordinators matching partition/token metadata.
- Keep pipelines busy without bottlenecking everything through one coordinator.
- Identify exact failed events and retry each by stable identity.
- Apply **backpressure** and throttle concurrency as latency/errors climb.
- Avoid logged-batch batchlog overhead when eventual atomicity across unrelated events is unneeded.

Still, async **is not automatically faster in all cases**. Unbounded async floods saturate queues, trigger OOMs, overload replicas, and cause cascading timeouts. Aim for **sustainable throughput with controlled tail latency and low errors**, not the maximum number of open futures.

## 11. Do Not Mix Batches and Async APIs Uncontrollably

You can send a **small batch** via `session.executeAsync(batch)` when you genuinely want batch semantics without blocking a Java thread. However:

- Being async in Java **does not convert** a batch into independent per-mutation futures.
- Multi-partition logged batches still pay batchlog and coordinator costs.
- Firing thousands of concurrent batches overwhelms clusters just like thousands of individual writes.
- Timeouts on async batches still carry unknown-outcome and retry-safety risks.

Pick **data boundaries and semantics first**, then choose sync vs. async execution.

## 12. Conditional Writes and LWT: Batches Do Not Replace Contention Checks

A common requirement: "Create the order only if it does not yet exist, assigning an initial state." Wrapping plain `INSERT`s in a logged batch **does not enforce "not yet exists."**

### 12.1. Simple Conditional Insert

```sql
INSERT INTO orders_by_id
    (tenant_id, order_id, customer_id, state)
VALUES (
    't-1',
    22222222-2222-2222-2222-222222222222,
    'c-42',
    'CREATED'
)
IF NOT EXISTS;
```

`IF NOT EXISTS` executes a **lightweight transaction (LWT)** via Cassandra's conditional CAS protocol. It returns an `[applied]` flag telling the caller whether this write won. LWT **incurs coordination overhead** and is never a "make writes faster" option.

In Java:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.UUID;

final class ConditionalOrderWriter {
    private final CqlSession session;
    private final PreparedStatement createOnce;

    ConditionalOrderWriter(CqlSession session) {
        this.session = session;
        this.createOnce = session.prepare("""
            INSERT INTO orders_by_id
                (tenant_id, order_id, customer_id, state)
            VALUES (?, ?, ?, ?) IF NOT EXISTS
            """);
    }

    boolean create(
            String tenantId, UUID orderId, String customerId) {
        ResultSet result = session.execute(createOnce.bind(
            tenantId, orderId, customerId, "CREATED"));
        Row first = result.one();
        if (first == null) {
            throw new IllegalStateException("Missing LWT result");
        }
        return first.getBoolean("[applied]");
    }
}
```

If `false`, inspect/reconcile the existing record: it could be a **duplicate retry** or a **business conflict**. On timeout, never assume the conditional insert did not apply.

### 12.2. Conditional BATCH Has Strict Limits, Not Cluster-Wide CAS

Some Cassandra versions allow **conditional batches** under tight constraints—generally requiring all conditions and mutations to reside within one partition. Never assume sticking `IF NOT EXISTS` onto an arbitrary multi-table/multi-partition `BEGIN BATCH` gives a cluster-wide serializable transaction.

Verify for your exact server/driver version:

- Which CQL statements permit conditions.
- Which rows/conditions must share one partition.
- Whether conditional and unconditional statements may mix.
- How `[applied]` results behave.
- How serial consistency and regular consistency levels interact.

If an invariant spans **multiple partitions** needing strong isolation, revise the aggregate/partition key or place authority in a store with matching transaction support.

### 12.3. Same Table, Different Partitions Lack Global Uniqueness

Suppose an email may belong to at most one account per tenant. `users_by_id` partitioned by user ID **cannot enforce unique emails**. A batch updating user A alongside a self-managed lookup row in an email partition does not create a global unique constraint if concurrency, reads, and timeouts are unhandled.

Solutions include an email-partitioned ownership table guarded by LWT within scope, an idempotent allocation workflow, or an authoritative store enforcing uniqueness natively. Choose based on throughput, consistency, and operations.

## 13. Timestamps, TTL, Tombstones, and Statement Ordering in Batches

Cassandra resolves cell conflicts using timestamps and engine reconciliation rules—never simply "whichever line appears lower in the batch always wins."

### 13.1. Do Not Rely on Statement Order Inside a Batch Like SQL

Dangerous example:

```sql
BEGIN UNLOGGED BATCH
    UPDATE order_items_by_order
    SET quantity = 2
    WHERE tenant_id = 't-1'
      AND order_id = 11111111-1111-1111-1111-111111111111
      AND line_no = 1;

    UPDATE order_items_by_order
    SET quantity = 3
    WHERE tenant_id = 't-1'
      AND order_id = 11111111-1111-1111-1111-111111111111
      AND line_no = 1;
APPLY BATCH;
```

Never build business logic assuming "the second UPDATE definitely applies later and dictates the final value." Cassandra uses **cell timestamps**, reconciliation logic, and version-specific batch scheduling. Mutating the same cell multiple times with identical timestamps yields unpredictable winners unless versioned.

**Rule:** Never mutate the exact same cell multiple times with conflicting values inside one batch. Compute the final value in Java first, then emit **one consistent mutation** with a clear key and timestamp.

### 13.2. Client-Side Timestamps Do Not Create Reliable Business Ordering

CQL supports `USING TIMESTAMP` within permitted boundaries. Cassandra timestamps serve cell-level conflict resolution; they do **not** represent:

- A batch-wide transaction commit instant.
- Monotonically increasing business event sequences.
- A skew-free cluster clock.
- Batch-wide rollback capability.

If multiple Java instances derive timestamps from local wall clocks, **clock skew** can make stale writes look newer. For event-driven projections, use owner-assigned sequence/revisions checked prior to applying rather than treating default timestamps as global cross-system versions.

### 13.3. TTLs in Batches

Cassandra accepts TTLs on writes via CQL syntax:

```sql
INSERT INTO audit_events_by_customer
    (tenant_id, customer_id, event_id, payload)
VALUES (?, ?, ?, ?)
USING TTL 604800;
```

`604800` seconds equals **7 days**, shown for event retention. Statements carrying distinct TTLs expire independently even when bundled in the same batch. A batch **does not create a "shared TTL" or unified lifecycle** across partitions.

TTLs and deletes create deletion markers/tombstones in Cassandra. Watch out for:

- Stale data resurrecting if recovery/repair/tombstone retention are mismanaged.
- Replaying a write after timeout with a relative TTL **unintentionally extending expiration**.
- Treating a batchlog as permanent storage to "replay TTL-expired events."
- Compaction and tombstone pressure degrading performance when bulk-writing short-TTL records.

### 13.4. Mutation Idempotency Must Be Proven

| Mutation | Safe to retry on unknown outcome? | Notes |
|---|---|---|
| `INSERT` with same primary key and fixed fields/values | Usually converges to identical final values | Evaluate timestamps, TTLs, indexes/projections, side effects |
| `UPDATE col = fixedValue` on stable key | Potentially end-state idempotent without concurrent writers | Late stale writes can overwrite newer values by timestamp |
| `DELETE` on same key | Usually shares deletion intent | Evaluate tombstones, ordering, and key lifecycle |
| Counter `SET count = count + 1` | **No** | Retries can double-increment |
| Mutation generating fresh ID via `now()` per retry | **No** | Two attempts create two distinct rows/events |
| Writing plus external email/payment | **Never idempotent merely because INSERT is idempotent** | Needs an external-effect operation ID |

The driver allows flagging statements as **idempotent** to guide retry and speculative-execution policies. That flag **never turns a non-idempotent mutation into an idempotent one**. Mis-flagging a COUNTER update corrupts counts on retries.

## 14. Timeouts, Batch Failures, and "Unknown" States

A Java application may encounter:

- Client-side timeout while the coordinator is still executing mutations.
- Cassandra write timeout when replica ACKs fall short of consistency level.
- Batchlog written while some mutations remain pending and may replay later.
- Network partitions or coordinator crashes mid-flight.
- Invalid CQL, schema mismatches, authorization errors, or exceeded batch-size limits.

Never collapse all errors into a single "nothing was written" response.

### 14.1. Timeline of a Multi-Partition LOGGED Batch

```text
T1  Java sends LOGGED batch with mutations A(P1), B(P2).
T2  Cassandra persists batchlog per supported mechanism.
T3  A applies, B has not completed yet.
T4  Java times out without a final decision.
T5  Batchlog replay completes B when eligible.
T6  Java retries the whole batch with new IDs/values -> duplicates possible.
```

Behavior at T6 is especially hazardous if each attempt computes `event_id = now()` or counter deltas. **The batchlog aims to eventually apply the mutation group; it never deduplicates a fresh business request carrying different IDs.**

### 14.2. Retry Policy by Error Type

| Error / signal | Interpretation | Handling |
|---|---|---|
| Invalid CQL / type / schema | Code or config defect | Fix statement; never retry indefinitely |
| Permission error | Missing read/write ACLs | Fix grants; never blindly retry |
| Batch too large / warning | Batch exceeds healthy scale | Shrink scope/partition count; do not blindly raise thresholds |
| Write timeout | Outcome unknown | Query by operation ID / reconcile; retry only if idempotent |
| Write failure / unavailable | Replicas/write path cannot satisfy CL | Classify infra failure, observe, apply bounded retry carefully |
| LWT `[applied] = false` | Condition lost | Re-read data and compare intent |
| Counter timeout | May already have incremented | Never retry blindly; use event ledger if accuracy required |
| Driver overloaded / in-flight full | Client or cluster saturated | Apply backpressure, cut concurrency, diagnose bottleneck |
| Connection reset | Server may already have processed mutation | Idempotency and reconciliation before issuing new actions |

With a multi-mutation batch, **you cannot deduce which individual mutations finished from an HTTP timeout alone**. If business logic needs exact visibility, every logical command requires a **durable identity** and state reconciliation.

### 14.3. Batches Do Not Replace Idempotency Keys

Suppose an order request carries operation ID `R42`. When re-sent:

1. Bind `R42` to a durable command record and payload fingerprint.
2. Derive deterministic keys per mutation/row; never mint fresh TimeUUIDs on retry.
3. Never repeat external side effects (emails, counters, payments) once handled.
4. On unknown outcomes, read back state at sufficient consistency from the authoritative source.
5. Retain idempotency receipts or durable operation ledgers covering the full retry window.

If `R42` lives only in a volatile Redis cache while business state lives in Cassandra, losing Redis state on failover allows duplicate execution. Align durability and atomicity boundaries carefully.

### 14.4. Avoid the Trap of "Retrying the Whole Batch Because One Row Failed"

An importer sends 500 independent events in a batch and hits a timeout. Re-sending all 500 with new event IDs risks creating 500 duplicates. Re-sending with stable event IDs is safer, yet still requires handling timestamps, TTLs, counters, and partial state.

For independent writes, using **per-operation IDs** and individual outcomes from the start simplifies recovery dramatically—another practical reason not to abuse multi-partition BATCHes.

## 15. Proper Benchmarking: Batch Size, Partitions, and Concurrency

Never trust a benchmark measuring only "how fast Java submitted 1,000 statements." In Cassandra, client dispatch time is a fraction of the cost; measure **server work** and stability under load.

### 15.1. Three Designs to Compare

Suppose you need to write 100,000 events into `audit_events_by_customer`:

| Option | Description | What to verify |
|---|---|---|
| **A — One huge logged batch** | Packing unrelated customer events into one `LOGGED BATCH` | Batchlog overhead, warnings/failures, hot coordinator, p99, timeouts |
| **B — Multi-partition unlogged batches** | Grouping 20–50 partitions per batch | Do fewer round trips offset fan-out? Partial failures and throughput? |
| **C — Independent prepared INSERTs, bounded async** | Concurrency 16/32/64 with stable event IDs | Token-aware distribution, backpressure, throughput, per-write errors |

Numbers like 20–50 and 16/32/64 are **starting test points**, not universal truths. When workloads naturally cluster many events into **one partition**, also evaluate **Option D — small single-partition batches**, avoiding false blanket rules.

### 15.2. Running Controlled Benchmarks

Procedure:

1. **Fix the dataset:** identical payloads, partition counts, rows per partition, and hot-key skew.
2. **Fix the topology:** replication factor, datacenters, node sizing, disks, network, compaction strategy, and consistency level.
3. **Warm up:** exclude initial connection and statement-prepare overhead.
4. **Ramp load gradually:** sweep low-to-high concurrency, holding each step long enough to stabilize.
5. **Measure client metrics:** throughput (rows/s), p50/p95/p99 per logical event, timeout/error/retry rates, in-flight counts.
6. **Measure server metrics:** CPU, heap/GC, disk I/O, commit log, pending compactions, dropped mutations/messages, write latencies, batchlog load.
7. **Inject faults:** slow/unavailable replicas, coordinator restarts, network timeouts, observing retry behavior.
8. **Verify final data state:** exact written keys/rows, zero duplicate logical events, TTLs, and missing records—high throughput with corrupted data is a failure.

### 15.3. Cassandra Batch Size Warnings

Cassandra tracks batch sizes and mis-scoped multi-partition batches using settings typically named:

```text
batch_size_warn_threshold_in_kb
batch_size_fail_threshold_in_kb
```

In authorized environments, server logs and metrics surface alerts for **logged batches spanning too many partitions**, oversized batches, or abnormal coordinator times. Exact config names and behaviors vary across versions/managed platforms, so verify your deployment docs before tuning.

**Never just raise warn/fail thresholds to silence errors.** Warnings flag structural problems. Inspect partitions per batch, statement types, byte sizes, coordinator CPU, and whether cross-partition eventual atomicity is actually needed.

### 15.4. Do Not Optimize the Wrong Metric

Option A cuts driver calls from 1,000 down to 1. Yet comparing "one 5-second batch hitting 1,000 partitions" against Option C's "1,000 requests at 10–30 ms across concurrency 32" is not **5s vs. 30ms**. Measure:

- **Total successful logical events per second**, not batch requests/s.
- **Latency per logical event**, not batch envelope latency.
- **Collateral impact on concurrent workloads**: read p99 and compaction during ingestion.
- **Correctness after faults and retries**, not just ideal happy-path peak speed.

Good designs stay **predictable under skew and failures**, not merely fast when the cluster is idle.

## 16. Boundaries When Combining Cassandra with MongoDB, Redis, and Neo4j

In a polyglot Java architecture, a single business command might:

1. Create an order in **MongoDB**.
2. Append an audit event in **Cassandra**.
3. Invalidate a cache in **Redis**.
4. Build a customer–order relationship in **Neo4j**.

`BEGIN LOGGED BATCH` in Cassandra cannot wrap these four steps into one ACID transaction. Batches have defined semantics **solely inside the Cassandra cluster**.

```mermaid
flowchart LR
    A[HTTP Order command] --> B[MongoDB source of truth]
    B --> C[Transactional Outbox]
    C --> D[Event relay / broker]
    D --> E[Cassandra audit consumer]
    D --> F[Redis invalidation consumer]
    D --> G[Neo4j graph projection]
```

### 16.1. Outbox and Operation-ID Consumers

A common pattern:

- MongoDB transaction commits the order plus an outbox event with a stable event ID.
- A relay publishes events and may **redeliver** after errors.
- The Cassandra consumer embeds that stable event ID in the primary key to avoid duplicate rows on retries.
- The Redis consumer updates/invalidates caches with revision checks so stale events never overwrite newer versions.
- The Neo4j consumer uses constraints/`MERGE`/last-applied revisions to avoid duplicate edges.

Note: repeated Cassandra `INSERT`s on the same key converge on one row, yet **never guarantee non-Cassandra side effects ran once**. If a consumer also sends emails or updates counters, guard those effects separately.

### 16.2. What If Cassandra Is the Authoritative Source?

Suppose a telemetry platform treats Cassandra as its primary event store:

- Define event identities and retention contracts upfront.
- Downstream read-model tables can rebuild from the source stream/log or exports if retained long enough.
- Establish backup/snapshot/restore procedures aligned with RPO/RTO—never treat the batchlog as an "event history."
- If Cassandra restores to an earlier point while Redis/Neo4j hold newer versions, **reconcile downstream** instead of trusting stale projections as authoritative.

**Authoritativeness is a business design choice**, not determined by database brand. Redis can be a cache or ephemeral state store; MongoDB can own orders; Cassandra can own events/telemetry; Neo4j can be a graph source or projection.

### 16.3. What If Multi-Partition Atomicity With Isolation Is Truly Required?

Distinguish two needs:

1. **Both mutations must eventually apply** across transient faults: a small logged batch may suffice if Cassandra's limits fit.
2. **No reader may ever see half-written state, or strong cross-aggregate invariants are required**: Cassandra multi-partition batches **are insufficient**.

For the second case, options include:

- Redesigning aggregates/partitions so invariants fit inside one Cassandra-supported boundary.
- Anchoring invariants in a transactional store/service (such as MongoDB multi-document transactions on supported topologies).
- Using command state machines/sagas (`PENDING/COMMITTED/COMPENSATED`) where intermediate visibility is explicitly modeled.
- Selecting a datastore with native transactional isolation if that invariant sits at the product core.

Never "solve" it by stuffing every row into one giant hot partition or ignoring inconsistent reads.

## 17. Operational Runbook for Oversized Logged Batches or Slow Writes

Typical incident: after speeding up an importer, cluster p99 spikes alongside batch warnings and retry storms.

### 17.1. Layer-by-Layer Triage

**Step 1 — Inspect the statements.** Is it `BEGIN LOGGED BATCH` or `UNLOGGED`? Are multiple partitions/customers mixed? What are the byte size and row count? Are counters, CAS, or TTLs involved?

**Step 2 — Trace the partition key.** Inspect the table's `PRIMARY KEY` from **authorized schema tools**, never guessing partitions from Java class names. (In this lesson, partition keys are defined in Section 2.)

**Step 3 — Re-check business requirements.** Is eventual atomicity across all writes truly needed? If events are independent, migrate to bounded-concurrency prepared async writes.

**Step 4 — Inspect server health.** Batchlog pressure, request latency, read/write timeouts, CPU, disk I/O, pending compactions, and load skew across coordinators/replicas.

**Step 5 — Throttle the producer.** Shrink batch sizes, eliminate unneeded multi-partition logged batches, enforce backpressure, or shard/group by partition. Never crank up concurrency blindly at the same time.

**Step 6 — Verify errors and deduplication.** Confirm stable event IDs, exact write counts, and that timed-out requests neither rotated IDs nor double-applied counter deltas.

**Step 7 — Verify RPO/RTO.** For critical importers, confirm where unacked records replay from and recovery points under node/replica loss. Batchlogs never replace backups.

### 17.2. Metrics and Logs to Collect

| Observation | Question to answer |
|---|---|
| Requests/s, logical rows/s | Does batching actually raise application throughput? |
| p95/p99 write latency | Are slowest events spiking? |
| Batch size and partition count | Are batches fanning out across hundreds of partitions? |
| Batchlog pending / replay metrics | Is batchlog adding load or replaying incomplete batches? |
| Coordinator CPU/GC and network | Is one coordinator choking on huge batches? |
| Replica commit log / memtable / compaction | Is storage hitting sudden write bursts? |
| Driver in-flight requests and pool pressure | Is the client flooding concurrency? |
| Write timeouts / unavailables / error types | Driven by CL, overload, network, or bad data? |
| Retry counts / duplicate event rates | Are timeouts creating duplicate business actions? |
| Hot partition distribution | Is traffic piling onto a few keys? |

In authorized environments, check driver metrics alongside version-appropriate Cassandra monitoring/tracing tools. **Sampling traces on representative queries** helps expose fan-out and timings, though blanket tracing in production adds heavy overhead. Redact PII, credentials, and sensitive bind values from logs and metrics.

### 17.3. Where to Place Retries and Backpressure?

The Java driver offers timeouts, retries, idempotency flags, and request throttling depending on version. At the service tier, bound importer jobs and internal queues too:

```text
input events
    -> bounded queue
    -> validate + prepare/bind
    -> N in-flight writes (bounded)
    -> classify success / unknown / failure
    -> checkpoint source / durable retry queue with stable IDs
```

A batch import succeeds only when **writes are confirmed per contract**, not merely when futures enter an executor. Never advance source checkpoints past unverified writes without durable recovery.

If ingestion overwhelms Cassandra, slow down the producer or scale cluster capacity after profiling the bottleneck—never wrap independent writes into huge LOGGED BATCHes as a "fix."

## 18. Testing Semantics Properly, Not Just Happy-Path Execution

A test executing `BEGIN BATCH` without throwing an exception **proves nothing** about whether batching is used properly. Test at least three dimensions: **single-partition correctness**, **multi-partition failure semantics**, and **throughput under realistic load**.

### 18.1. Functional and Failure Test Matrix

| Test case | Setup | What to verify |
|---|---|---|
| Two rows, same partition | Small UNLOGGED batch on `order_items_by_order` | Rows persist under single-partition semantics |
| Two rows, different partitions | UNLOGGED batch | Never assume replay/atomicity on partial failure |
| Two rows, different partitions | Small LOGGED batch | Verify eventual atomicity; never promise isolation on concurrent reads |
| 1,000 independent partitions | Large LOGGED batch | Observe batch warnings, coordinator strain, timeouts; reject as default prod pattern |
| Timed-out counter update retried | COUNTER update/batch | Demonstrate double-increment risk |
| Passing UUID v4 into `timeuuid` | Prepared insert | Type mismatch caught; never treat UUID v4 as TimeUUID |
| Sending same stable event twice | Insert with identical primary key | Check final values, TTL/timestamps, and business dedup |
| Same cell updated twice in one batch | Controlled test data | Never rely on last-line-wins; fix design |
| Concurrent LWT `IF NOT EXISTS` | Two requests, same key | At most one returns `[applied] = true` |
| Batch with varying TTLs | Multi-TTL statements | Values expire by individual TTL, not a batch-wide TTL |
| Coordinator crash mid multi-partition logged batch | Fault injection | Observe batchlog recovery where supported; never promise cross-partition read consistency |
| Network timeout after sending batch | Network proxy | Client avoids assuming "not written"; retries preserve event ID |
| Async importer hits in-flight cap | High write load | Producer throttles/queues cleanly; no OOM or retry storms |
| Data skewed to one customer partition | Hot-partition workload | Latency/CPU exposed rather than masked by averages |
| Multi-table writes sharing key values | Two tables | Never infer single-partition semantics from matching key values |

### 18.2. Comparing Options on the Same Workload

With 10,000 events across 10,000 distinct `customer_id`s:

```text
Test A:
  100 LOGGED batches, 100 customer partitions each.

Test B:
  100 UNLOGGED batches, 100 customer partitions each.

Test C:
  10,000 independent INSERTs, max concurrency 32.

Test D:
  10,000 independent INSERTs, max concurrency 64.
```

Measure **successfully persisted logical events per second**, p95/p99 latency, batch warnings, error rates, and coordinator load. For independent events, expect C/D to be **serious primary contenders** rather than assuming A/B win just from fewer Java calls.

Repeat with 10,000 events across **100 partitions, 100 events each**. Partition-grouped batches behave very differently there. Conclusions depend on **partition-key cardinality**, not total row count alone.

### 18.3. Ensuring Async Logic Never Drops Failures

In `AsyncAuditWriter` (Section 10), `CompletableFuture.allOf(...).join()` throws if any future fails. Logging only the first failure and abandoning the window leaves the service ignorant of which events need retrying.

Production code should:

1. Pair each future with its stable `eventId`.
2. Record the exact outcome for each event as its future completes.
3. Classify errors: permanent input/schema, transient, or unknown outcome.
4. Route uncertain/transient events to a durable retry/reconciliation queue.
5. Keep source checkpoints behind unconfirmed or unrecoverable events.

**Never equate** "future completed exceptionally" with "mutation definitely did not reach Cassandra." The same post-timeout ambiguity rules apply.

### 18.4. Integration Testing Requires a Realistic Cluster

Single-node Cassandra works for basic schema/CQL checks, yet cannot simulate:

- Replica/consistency behavior when a node drops.
- Coordinator crash followed by batchlog replay.
- Hot-partition skew across multiple replicas.
- Network partitions, replication lag, and real read consistency.

Testing those properties requires a multi-node Cassandra test cluster with matching replication and safe fault-injection permissions. **Never stop nodes, kill processes, or inject chaos on production** without approved procedures, maintenance windows, and data safeguards.

## 19. Common Misconceptions

| Misconception | Why is it wrong? | How to fix it? |
|---|---|---|
| "Cassandra BATCH is like JDBC batch for fast bulk inserts" | BATCH expresses grouped-mutation semantics; multi-partition adds fan-out and batchlog | Use prepared async writes with backpressure for independent events |
| "One big LOGGED BATCH is cheaper than thousands of INSERTs" | One coordinator manages massive fan-out and batchlog overhead | Benchmark rows/s, p99, errors, and server load |
| "UNLOGGED means no disk commit log writes" | Only skips batchlog; replica commit logs stay active | Distinguish batchlog from replica commit logs |
| "LOGGED guarantees readers never see half-applied batches" | Multi-partition batch atomicity **is not isolation** | Design read models/workflows if unified state visibility is required |
| "Same tenant means same partition" | Partitions depend on every partition key component in the **same table** | Inspect `PRIMARY KEY` and exact key tuples |
| "Two tables with identical partition keys count as one partition" | Logical partitions are scoped per table | Keep multi-table mutations distinct from single-partition mutations |
| "Failed batch means zero writes happened" | Timeouts/coordinator crashes can leave partial writes or active replays | Stable IDs, outcome checks, safe retries |
| "Retrying a counter batch is safe because batches are atomic" | Counter deltas are non-idempotent | Never retry blindly; use event ledger/dedup if precision matters |
| "Statements in a batch execute strictly top-to-bottom" | Cassandra uses cell timestamps and internal scheduling | Never update the same cell with multiple values in one batch |
| "Putting IF NOT EXISTS in any batch makes it ACID" | Conditional batches/LWTs are restricted by partition and statement rules | Enforce conditions against the right authoritative boundary |
| "Putting all events in one partition makes batching fast" | Creates massive hot partitions hurting reads and compaction | Bound partitions around access patterns |
| "Raising batch_size_warn_threshold solves warnings" | Hides symptoms instead of fixing coordinator/partition design | Shrink batches or switch to independent async writes |
| "Async writes scale throughput infinitely" | Unbounded concurrency causes overload, timeouts, and OOMs | Bounded concurrency and adaptive throttling |
| "Opening a CqlSession per row spreads load" | Connection/metadata handshakes destroy performance | Reuse a lifecycle-managed singleton CqlSession |
| "UUID.randomUUID() works for any timeuuid column" | UUID v4 differs from time-based UUID v1 required by `timeuuid` | Use proper TimeUUID generation or change schema to `uuid` |
| "Batchlog is a backup/PITR" | Batchlog is temporary mutation-recovery state | Maintain dedicated snapshots, backups, and restore drills |
| "BATCH covers Redis, MongoDB, and Neo4j" | Cassandra BATCH is strictly intra-Cassandra | Use outbox/sagas/idempotent consumers or suitable datastores |

## 20. Hands-On Exercises

### Exercise 1 — Classifying Partitions from PRIMARY KEY

Given:

```sql
CREATE TABLE messages_by_room (
    tenant_id text,
    room_id text,
    day_bucket date,
    message_id timeuuid,
    sender_id text,
    body text,
    PRIMARY KEY (
        (tenant_id, room_id, day_bucket),
        message_id
    )
) WITH CLUSTERING ORDER BY (message_id DESC);
```

Answer:

1. Do two messages in the same tenant/room on **different days** share a partition?
2. Do three messages in the same tenant/room/day with distinct `message_id`s share a partition?
3. When writing 5 messages in one room/day at once, when is a small single-partition batch useful?
4. When importing 10,000 messages across 10,000 room/day partitions, why can a large LOGGED BATCH cause issues?
5. If a room receives millions of messages per day, is `day_bucket` alone enough to prevent a hot partition? What should you measure?

### Exercise 2 — Choosing Among LOGGED, UNLOGGED, and COUNTER

A service has four tasks:

```text
A. Write 3 line items into order_items_by_order for the same order_id.
B. Write 3 independent events for 3 different customer_ids.
C. Write 2 denormalized views across 2 partitions, accepting eventual
   atomicity without needing concurrent read isolation.
D. Increment 2 article counters; commands may time out.
```

For each case:

1. Pick one: single-partition batch, independent async writes, small logged batch, or counter operation/batch.
2. Explain its overhead and real atomicity/isolation guarantees.
3. Describe behavior when Java times out.
4. Design operation IDs or reconciliation if duplicate writes are possible.
5. Name one metric to validate the choice.

### Exercise 3 — Java Driver: Single-Partition Batch

Using `order_items_by_order` from Section 2:

1. Initialize and reuse a `CqlSession` for the application lifecycle.
2. Prepare a 6-placeholder `INSERT`.
3. Bind 3 rows sharing the **same tenant_id/order_id** with different `line_no`s.
4. Build an `UNLOGGED` `BatchStatement` with environment-appropriate consistency level.
5. Test persisted rows, enforcing line-item caps and batch byte limits.
6. Add a fourth statement with a different `order_id`; explain why the batch just became multi-partition.

### Exercise 4 — Java Driver: Async Importer

Design an importer for 100,000 events:

- Each event carries a stable event ID, partition key, payload, and source offset.
- Initial concurrency is 16 and configurable.
- Never exceed in-flight limits or load the entire dataset into JVM RAM.
- Provide a durable retry queue or source replay path.

Write pseudocode for:

1. Preparing the statement.
2. Binding events and calling `executeAsync`.
3. Collecting results mapped by event ID.
4. Backpressure when pending requests approach limits.
5. Safe retries after network timeouts.
6. Advancing source checkpoints only after events are handled per contract.

### Exercise 5 — LOGGED Batch Under Coordinator Failure

A logged batch writes A to partition P1 and B to P2. At client timeout, A is visible on a replica while B is not yet observed.

1. Can you conclude B was definitely not processed?
2. What recovery goal does a logged batch serve when part of the batch has not completed?
3. Why can't the client treat A and B as a cross-partition snapshot-isolated transaction?
4. What hazard arises if every retry generates a new ID for B?
5. Design a fault-injection test and final-state assertions without overpromising under permanent hardware loss.

### Exercise 6 — Choosing Tools Across Stores

An e-commerce architecture uses:

```text
MongoDB: Primary orders and outbox
Redis: Display inventory cache
Cassandra: Audit events
Neo4j: Customer–order graph
```

Explain how to:

1. Show why `BEGIN LOGGED BATCH` in Cassandra does not span the other three stores.
2. Emit outbox events from the authoritative source.
3. Prevent the Cassandra consumer from duplicating events on broker redelivery.
4. Prevent stale events from overwriting newer versions in Redis/Neo4j projections.
5. Recover when MongoDB commits while Redis, Cassandra, and Neo4j are temporarily down.

### Self-Check Questions

1. How is a Cassandra partition key determined from `PRIMARY KEY`?
2. Why can one 1,000-statement batch create higher load than 1,000 independent async writes?
3. What purpose does the batchlog serve in a `LOGGED` batch?
4. How does a batchlog differ from a replica commit log?
5. Does `UNLOGGED` turn off replica commit logging?
6. What are the benefits and risks of single-partition batches?
7. Why does a LOGGED multi-partition batch provide no cross-partition isolation?
8. When do you need LWT instead of a regular batch?
9. Why are counter updates non-idempotent after timeouts?
10. Do Cassandra timestamps guarantee the last statement in a batch wins?
11. Why do rows in two different tables not share one partition even with identical key values?
12. What happens if you pass a UUID version 4 into a CQL `timeuuid` column?
13. How do backpressure and bounded concurrency protect an async importer?
14. Does a failed `CompletionStage` prove the row was never written?
15. How can TTLs and retries interact when a command is re-sent late?
16. When does a small cross-partition logged batch make sense, and what must you watch on concurrent reads?
17. Why is raising batch size thresholds rarely the right fix for warnings or write timeouts?
18. Can a Cassandra batch roll back writes already sent to MongoDB, Redis, or Neo4j?

**Key takeaway:** Cassandra's CQL `BATCH` **is not automatically a bulk-insert speed optimization**. `LOGGED` batches use a batchlog to aid **eventual atomicity** across a mutation group within supported semantics, yet **provide no cross-partition isolation**. `UNLOGGED` skips the batchlog and fits select **single-partition** cases; using it across partitions forfeits logged-batch guarantees. `COUNTER` batches carry specialized semantics and are especially dangerous to retry after timeouts. For large volumes of independent events spanning many partitions, benchmark **prepared INSERTs + backpressure-bounded async writes** instead of funneling everything into one coordinator. Always start from partition keys and business invariants, keep event IDs stable, test real failures, measure throughput in **logical rows**, and remember Cassandra batches are neither ACID transactions nor cross-store transactions spanning MongoDB, Redis, Cassandra, and Neo4j.
