# Adding insert, update, delete and Executing a Batch

A business request sometimes must modify **multiple rows within the same partition**: adding a new order line, updating an existing line's quantity, and deleting an unneeded line. Sending three separate `INSERT`, `UPDATE`, and `DELETE` statements makes three driver calls and leaves a window where readers may observe partially updated data.

**Cassandra batching** lets you **collect mutations** (`INSERT`, `UPDATE`, `DELETE`) into **one `BATCH` command**, then send it to Apache Cassandra for execution. In **Spring Data Cassandra**, you typically call `CassandraTemplate.batchOps()`, then `insert(...)`, `update(...)`, `delete(...)` in sequence, and finish with **`execute()`**. When fine-grained CQL control is needed, the Java driver provides `BatchStatement` and `BatchStatementBuilder`.

**Key fact before writing code:** Cassandra batching is **not** a general-purpose bulk data accelerator and **not** a multi-partition SQL transaction with full isolation/rollback. Batching is especially sensible when mutations belong to **one partition** or when a **small number of cross-partition mutations** genuinely require *logged batch* atomicity. Using batches to pack thousands of random INSERTs across many partitions usually makes the system **slower**.

This lesson belongs to the **Batch** chapter of the **SPRING_DATA_CASSANDRA** module. The content connects to entity mapping, repositories, `CassandraTemplate`, CQL, partition keys, consistency, paging, and distributed data store operations. Java examples reference **Spring Data Cassandra 4.5.x**, **Apache Cassandra Java driver 4.19**, and Java 17.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **adding mutations to a batch** from **sending the batch for execution**.
2. Write `BEGIN BATCH ... INSERT ... UPDATE ... DELETE ... APPLY BATCH` in CQL.
3. Build and run batches via `CassandraTemplate.batchOps()`/`CassandraBatchOperations`.
4. Properly use `insert(...)`, `update(...)`, `delete(...)`, and `execute()` with entity mapping.
5. Create a `BatchStatement` with the Java driver, add bound `BoundStatement`s, and call `session.execute(batch)`.
6. Choose **LOGGED**, **UNLOGGED**, or **COUNTER** batches in appropriate situations.
7. Explain **atomicity**, **partition-scoped isolation**, the batchlog, and limits when spanning multiple partitions.
8. Recognize the effects of **shared write timestamps**, TTLs, tombstones, LWT, `@Version`, and retries.
9. Inspect `WriteResult`, identify errors, and write integration tests verifying post-batch data.
10. Decide when **not to use batches**: many independent partitions, large imports, or operations better sent asynchronously and individually.

## 2. A Batch Is a Group of Mutations, Not a SELECT List

In CQL, a batch contains **write** statements:

```sql
BEGIN BATCH
    INSERT INTO ... ;
    UPDATE ... ;
    DELETE FROM ... ;
APPLY BATCH;
```

Inside `BEGIN BATCH`, you can place valid `INSERT`, `UPDATE`, and `DELETE` statements. It **cannot** contain `SELECT`, `CREATE TABLE`, `ALTER TABLE`, or nested batches.

| Operation | Allowed in a Batch? | Notes |
|---|---|---|
| `INSERT` | **Yes** | Cassandra INSERT is normally an upsert unless conditional clauses apply |
| `UPDATE` | **Yes** | Must supply keys per CQL; cannot arbitrarily update an entire table |
| `DELETE` | **Yes** | Writes tombstones for deleted keys/columns |
| `SELECT` | **No** | Read data **before/after** the batch using separate queries |
| `TRUNCATE`, `CREATE INDEX` | **No** | Administrative/schema commands are not DML inside batches |
| `COUNTER UPDATE` | **Yes, but in a dedicated COUNTER batch** | Do not mix counters with regular mutations |
| `INSERT IF NOT EXISTS`/`UPDATE IF ...` | **Has dedicated conditional batch constraints** | Do not extrapolate from regular batches; see LWT section |

### 2.1. A Batch Does Not Execute When Adding Statements

In Spring Data:

```java
CassandraBatchOperations batch = template.batchOps();

batch.insert(newLine);
batch.update(existingLine);
batch.delete(removedLine);

// execute() not called yet: mutations have only been added to the batch.
WriteResult result = batch.execute(); // Only here is the batch sent.
```

The `insert`, `update`, and `delete` calls here **build the batch**; they do not mean the three statements executed immediately as each method was invoked.

This differs from:

```java
template.insert(newLine);
template.update(existingLine);
template.delete(removedLine);
```

The three statements above are **three independent write operations**, each with its own execution/exception lifecycle. They are not bundled into a batch merely by sitting in one Java method or under `@Transactional`.

### 2.2. Processing Flow Diagram

```mermaid
flowchart TD
    A["Application receives command"] --> B["Validate partition key and business rules"]
    B --> C["CassandraBatchOperations = template.batchOps()"]
    C --> D["insert(new entity)"]
    D --> E["update(existing entity)"]
    E --> F["delete(entity to remove)"]
    F --> G["execute()"]
    G --> H["Java driver sends BATCH to Cassandra"]
    H --> I["Mutations routed by partition and batch type"]
    I --> J["WriteResult / error / timeout"]
    J --> K["Verification read or return response"]
```

There is no `SELECT` step **inside the BATCH** in this diagram. If a business condition must be checked before writing, the application can read beforehand, yet **reading first and running a regular batch does not automatically lock data into a transaction**; use LWT/CAS when invariants demand it.

## 3. Lab Design: All Mutations Belong to One Partition

We use the `order_lines_by_order` table, serving the query "list all line items of an order". The partition key is **`order_id`**; each line item has clustering key **`line_id`**.

### 3.1. Creating the Keyspace and Table

Run only in a lab environment; **never use RF=1 in multi-node/datacenter production**:

```sql
CREATE KEYSPACE IF NOT EXISTS sdc_batch_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS sdc_batch_lab.order_lines_by_order (
    order_id uuid,
    line_id uuid,
    sku text,
    quantity int,
    line_status text,
    PRIMARY KEY ((order_id), line_id)
);
```

Inspect schema:

```sql
DESCRIBE TABLE sdc_batch_lab.order_lines_by_order;
```

Breakdown:

- `order_id` is the **partition key**. Every line belonging to the same order lives in the same **logical partition**.
- `line_id` is the **clustering column**, distinguishing each line within the partition.
- `sku`, `quantity`, and `line_status` are regular data columns.
- A mutation writing/deleting a line must identify **both `order_id` and `line_id`**.
- Operations in the sample batch all share the **same `order_id`**, avoiding fan-out across multiple partitions.

### 3.2. Seeding Two Existing Rows

Use the same `order_id` in both statements:

```sql
INSERT INTO sdc_batch_lab.order_lines_by_order
(order_id, line_id, sku, quantity, line_status)
VALUES (
    11111111-1111-1111-1111-111111111111,
    00000000-0000-0000-0000-000000000001,
    'SKU-A', 1, 'CREATED'
);

INSERT INTO sdc_batch_lab.order_lines_by_order
(order_id, line_id, sku, quantity, line_status)
VALUES (
    11111111-1111-1111-1111-111111111111,
    00000000-0000-0000-0000-000000000002,
    'SKU-B', 2, 'CREATED'
);
```

Verify:

```sql
SELECT order_id, line_id, sku, quantity, line_status
FROM sdc_batch_lab.order_lines_by_order
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

Expected: **two rows**, `SKU-A` and `SKU-B`, assuming no prior runs on the same UUID. In the lab, use a fresh keyspace or a different order UUID on each run to avoid interference from earlier mutations.

### 3.3. Business Requirement for the Batch

In **one request**:

1. **INSERT** new line `SKU-C` with `line_id ...0003`.
2. **UPDATE** quantity of `SKU-A` from `1` to `4`, and status to `RESERVED`.
3. **DELETE** line `SKU-B` with `line_id ...0002`.

All three mutations affect the partition with `order_id = 1111...`.

| Before Batch | Operation | After Successful Batch |
|---|---|---|
| `SKU-A, quantity=1, CREATED` | `UPDATE` | `SKU-A, quantity=4, RESERVED` |
| `SKU-B, quantity=2, CREATED` | `DELETE` | No live `SKU-B` row remains |
| No `SKU-C` | `INSERT` | `SKU-C, quantity=1, CREATED` |

This scenario is **ideal for learning** partition-level atomicity/isolation without spanning multiple partitions or requiring multi-table distributed transactions.

## 4. CQL Execution: BEGIN BATCH and APPLY BATCH

### 4.1. A Logged Batch Containing All Three Operations

```sql
BEGIN BATCH

    INSERT INTO sdc_batch_lab.order_lines_by_order
    (order_id, line_id, sku, quantity, line_status)
    VALUES (
        11111111-1111-1111-1111-111111111111,
        00000000-0000-0000-0000-000000000003,
        'SKU-C', 1, 'CREATED'
    );

    UPDATE sdc_batch_lab.order_lines_by_order
    SET quantity = 4,
        line_status = 'RESERVED'
    WHERE order_id = 11111111-1111-1111-1111-111111111111
      AND line_id = 00000000-0000-0000-0000-000000000001;

    DELETE FROM sdc_batch_lab.order_lines_by_order
    WHERE order_id = 11111111-1111-1111-1111-111111111111
      AND line_id = 00000000-0000-0000-0000-000000000002;

APPLY BATCH;
```

**`BEGIN BATCH` defaults to LOGGED**, yet because all three mutations use the same partition, Cassandra can optimize away the batchlog as a single-partition unlogged operation. The query still retains appropriate atomicity/isolation semantics **within that partition**.

Semicolons `;` inside terminate each mutation. **`APPLY BATCH;`** ends and triggers execution of the whole group. Never place `SELECT` inside.

### 4.2. Reading the Result After the Batch

```sql
SELECT order_id, line_id, sku, quantity, line_status
FROM sdc_batch_lab.order_lines_by_order
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

Expected in the lab:

| `line_id` | `sku` | `quantity` | `line_status` |
|---|---|---:|---|
| `...0001` | `SKU-A` | 4 | `RESERVED` |
| `...0003` | `SKU-C` | 1 | `CREATED` |

`SKU-B` is no longer returned because `DELETE` wrote a tombstone for that row. **A tombstone does not mean bytes immediately vanish from SSTables**; compaction reclaims space once safe.

### 4.3. Using UNLOGGED Within the Same Partition

The same group of mutations can be written as:

```sql
BEGIN UNLOGGED BATCH
    INSERT INTO sdc_batch_lab.order_lines_by_order
    (order_id, line_id, sku, quantity, line_status)
    VALUES (
        11111111-1111-1111-1111-111111111111,
        00000000-0000-0000-0000-000000000004,
        'SKU-D', 1, 'CREATED'
    );

    UPDATE sdc_batch_lab.order_lines_by_order
    SET quantity = 5
    WHERE order_id = 11111111-1111-1111-1111-111111111111
      AND line_id = 00000000-0000-0000-0000-000000000001;

APPLY BATCH;
```

This is also a **single-partition batch** because both mutations point to the same `order_id`. Single-partition unlogged batches are the pattern recommended by Cassandra documentation when grouping mutations is needed.

**Do not conclude "UNLOGGED is always safe and faster than LOGGED"** for multiple partitions: a multi-partition unlogged batch can **apply only partially** on failure.

### 4.4. Does CQL Execute Sequentially in Written Order?

No. Cassandra batches are not designed like:

```text
Step 1 INSERT finishes and is readable
Step 2 UPDATE relies on the just-inserted value
Step 3 DELETE relies on the UPDATE result
```

Mutations in a batch typically share the **same write timestamp** (unless you assign valid per-statement explicit timestamps). If two statements write the **same cell** with the same timestamp, Cassandra uses tie-breaking, **not statement order**, for conflict resolution.

Example to avoid:

```sql
BEGIN BATCH
    UPDATE sdc_batch_lab.order_lines_by_order
    SET line_status = 'PENDING'
    WHERE order_id = 11111111-1111-1111-1111-111111111111
      AND line_id = 00000000-0000-0000-0000-000000000001;

    UPDATE sdc_batch_lab.order_lines_by_order
    SET line_status = 'PAID'
    WHERE order_id = 11111111-1111-1111-1111-111111111111
      AND line_id = 00000000-0000-0000-0000-000000000001;
APPLY BATCH;
```

There is **no guarantee** the final value is `PAID` simply because the `PAID` line appears second. If only one final state is needed, send **one mutation**. If conditional state transitions are required, use LWT/CAS and do not turn batches into a workflow engine.

## 5. Understanding Logged, Unlogged, and Counter Batches Properly

### 5.1. Comparing the Three Types

| Batch Type | Mechanism | Suitable For | Avoid For |
|---|---|---|---|
| **LOGGED** | Uses batchlog to aid atomicity across multiple partitions | **A few** mutations across different tables/partitions that must eventually all apply | Packing thousands of cross-partition rows just for throughput |
| **UNLOGGED** | No batchlog; reduces some overhead | Grouping mutations in the **same partition**, controlled operations | Multi-partition writes needing atomicity guarantees |
| **COUNTER** | Dedicated batch for counter mutations | Increment/decrement operations on CQL `counter` columns | Mixing counters with regular `INSERT/UPDATE`; assuming idempotency |

In **Spring Data Cassandra 4.5**, `template.batchOps()` creates a **LOGGED batch** by default; you can choose the type via `template.batchOps(DefaultBatchType.UNLOGGED)`. The Java driver correspondingly uses `BatchStatement.builder(DefaultBatchType.LOGGED/UNLOGGED/COUNTER)`.

### 5.2. What Does Atomicity Mean?

For a **logged batch** containing mutations across multiple partitions, the batchlog helps Cassandra ensure that **eventually all mutations are applied or none are applied** under its protocol, even if a node fails during the write.

**However**, atomicity does not equate to:

- A **SQL rollback** that the application can invoke on a post-commit business error.
- RDBMS-level **isolation** across multiple partitions.
- Guaranteeing the client always receives a deterministic result on timeout.
- A simultaneous atomic transaction spanning PostgreSQL, Kafka, HTTP APIs, or payment gateways.
- Automatic data locking to prevent stale updates or enforce arbitrary business rules.

A logged batch that has already started can **continue replaying/completing after the client times out**. Never treat a timeout as "the batch definitely made no changes".

### 5.3. Isolation Is Only Clear Within the Same Partition

With a **single-partition batch**, Cassandra handles mutations within that partition as a group having **atomicity and isolation** per batch semantics.

With a **multi-partition logged batch**, readers elsewhere can see partitions that updated first while other partitions have not finished updating yet. The batchlog guarantees eventual completion; it **does not create a simultaneous snapshot across all partitions**.

```mermaid
flowchart LR
    A["BATCH: partition A + partition B"] --> L["LOGGED batchlog"]
    L --> P1["Partition A mutation"]
    L --> P2["Partition B mutation"]
    P1 --> R["Reader may already see A changed"]
    P2 --> S["B may not yet be visible simultaneously"]
    R --> F["Eventually: batch completes per LOGGED semantics"]
    S --> F
```

Therefore, if the business rule says "there must never be a moment where a reader sees A without B" across **two partitions**, a logged batch is **insufficient**. Design the data model/workflow or a different transaction system matching that invariant.

### 5.4. Single-Partition Batches Are Usually Already Optimized

Cassandra documentation notes that a logged batch touching only one partition can be executed as an unlogged batch, avoiding unnecessary batchlog work. Thus **do not blindly switch every batch to UNLOGGED** before knowing which partitions are actually touched.

Partitions must be identified by **table and partition key**, not merely whether rows share a business field like `customer_id`. Two different tables with the same `order_id` value **do not mean one partition of one table**.

## 6. Spring Data Cassandra: Mapping a Composite Primary Key

To call `batch.insert(entity).update(entity).delete(entity)`, you need an entity mapping matching the `order_lines_by_order` table.

### 6.1. OrderLineKey.java

```java
import java.io.Serializable;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class OrderLineKey implements Serializable {

    @PrimaryKeyColumn(
        name = "order_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID orderId;

    @PrimaryKeyColumn(
        name = "line_id", ordinal = 1,
        type = PrimaryKeyType.CLUSTERED
    )
    private UUID lineId;

    public OrderLineKey() {
    }

    public OrderLineKey(UUID orderId, UUID lineId) {
        this.orderId = orderId;
        this.lineId = lineId;
    }

    public UUID getOrderId() {
        return orderId;
    }

    public void setOrderId(UUID orderId) {
        this.orderId = orderId;
    }

    public UUID getLineId() {
        return lineId;
    }

    public void setLineId(UUID lineId) {
        this.lineId = lineId;
    }

    @Override
    public boolean equals(Object value) {
        if (this == value) return true;
        if (!(value instanceof OrderLineKey other)) return false;

        return Objects.equals(orderId, other.orderId)
            && Objects.equals(lineId, other.lineId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orderId, lineId);
    }
}
```

`@PrimaryKeyClass` groups both key columns. `order_id` is the **partition key**, and `line_id` is the **clustering key**. They are not two independent partition keys.

### 6.2. OrderLine.java

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("order_lines_by_order")
public class OrderLine {

    @PrimaryKey
    private OrderLineKey key;

    @Column("sku")
    private String sku;

    @Column("quantity")
    private Integer quantity;

    @Column("line_status")
    private String lineStatus;

    public OrderLine() {
    }

    public OrderLine(
        OrderLineKey key, String sku,
        Integer quantity, String lineStatus
    ) {
        this.key = key;
        this.sku = sku;
        this.quantity = quantity;
        this.lineStatus = lineStatus;
    }

    public OrderLineKey getKey() {
        return key;
    }

    public void setKey(OrderLineKey key) {
        this.key = key;
    }

    public String getSku() {
        return sku;
    }

    public void setSku(String sku) {
        this.sku = sku;
    }

    public Integer getQuantity() {
        return quantity;
    }

    public void setQuantity(Integer quantity) {
        this.quantity = quantity;
    }

    public String getLineStatus() {
        return lineStatus;
    }

    public void setLineStatus(String lineStatus) {
        this.lineStatus = lineStatus;
    }
}
```

Assume Spring Boot/`CqlSession` connects to keyspace **`sdc_batch_lab`**. `@Table("order_lines_by_order")` only selects the table name; it does not alter schemas in production.

### 6.3. Notes on Entity Update and Delete

- `batch.insert(entity)` generates an INSERT mutation from mapping; in CQL this is typically an **upsert**, not "create-if-absent".
- `batch.update(entity)` may write multiple mapped columns, **not just the single Java field you modified**. If you only want to change `quantity`, use targeted prepared CQL (Section 9).
- `batch.delete(entity)` deletes by the **primary key** inside the entity; a valid `OrderLineKey` must be present.
- Never pass an entity missing keys or a **partial projection** loaded without all columns into an update unless null handling has been verified.
- Never pass an entity with `@Version` expecting the batch to preserve optimistic locking; Spring Data limits optimistic locking to **single-entity operations**.

## 7. CassandraTemplate.batchOps(): Adding INSERT, UPDATE, DELETE Then Calling execute

This is the path closest to the task.

### 7.1. Complete Service

```java
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraBatchOperations;
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.WriteResult;
import org.springframework.stereotype.Service;

@Service
public class OrderLineBatchService {

    private final CassandraTemplate template;

    public OrderLineBatchService(CassandraTemplate template) {
        this.template = template;
    }

    public WriteResult applyChanges(UUID orderId) {
        // UUIDs used purely as illustrative line IDs.
        UUID lineA = UUID.fromString(
            "00000000-0000-0000-0000-000000000001"
        );
        UUID lineB = UUID.fromString(
            "00000000-0000-0000-0000-000000000002"
        );
        UUID lineC = UUID.fromString(
            "00000000-0000-0000-0000-000000000003"
        );

        OrderLine newLine = new OrderLine(
            new OrderLineKey(orderId, lineC),
            "SKU-C", 1, "CREATED"
        );

        OrderLine changedLine = new OrderLine(
            new OrderLineKey(orderId, lineA),
            "SKU-A", 4, "RESERVED"
        );

        // For DELETE, the full primary key is required.
        OrderLine removedLine = new OrderLine();
        removedLine.setKey(new OrderLineKey(orderId, lineB));

        CassandraBatchOperations batch = template.batchOps();

        batch.insert(newLine);
        batch.update(changedLine);
        batch.delete(removedLine);

        // Call execute() only once.
        return batch.execute();
    }
}
```

Explanation:

1. `template.batchOps()` creates **a new batch builder/state**, defaulting to **LOGGED**.
2. `insert(newLine)` **adds** an INSERT for line C.
3. `update(changedLine)` **adds** an UPDATE/mapped write for line A.
4. `delete(removedLine)` **adds** a DELETE for line B by key.
5. `execute()` **executes** the batch and returns `WriteResult`.
6. All keys share the same `orderId`, so the mutations touch **one partition**.

**Do not call `execute()` three times** and never reuse a `CassandraBatchOperations` after execution. The 4.5 API explicitly states **each batch instance can only be executed once**.

### 7.2. Chained Style

`CassandraBatchOperations` returns itself when adding operations. Thus you can write concisely:

```java
WriteResult result = template.batchOps()
    .insert(newLine)
    .update(changedLine)
    .delete(removedLine)
    .execute();
```

Keep context in mind: the three variables `newLine`/`changedLine`/`removedLine` must be initialized and share the same partition as in Section 7.1.

**Distinguish from Java driver:** `CassandraBatchOperations` is a **stateful accumulator** unusable after `execute`; Java driver 4.x `BatchStatement` is **immutable**, with setters returning a new object. Do not confuse the two APIs.

### 7.3. Using Lists of Entities

Multiple entities can be added via varargs or `Iterable`:

```java
CassandraBatchOperations batch = template.batchOps();

batch.insert(line1, line2);
batch.update(line3, line4);
batch.delete(line5);

WriteResult result = batch.execute();
```

**Do not create huge batches** just because the API accepts `Iterable<?>`. Control mutation count, partition count, serialized batch size, and SLAs; for thousands of entities across multiple partitions, evaluate independent/async execution.

### 7.4. Never Share One Batch Instance Across Requests

What not to do:

```java
// DO NOT DO THIS: batch builder holds state for a single execution.
@Service
public class UnsafeService {
    private final CassandraBatchOperations sharedBatch;

    public UnsafeService(CassandraTemplate template) {
        this.sharedBatch = template.batchOps();
    }
}
```

With a shared instance, concurrent requests could mix statements into one batch or call `execute` on an already-executed object. Create a **new batch inside each method call**, while `CassandraTemplate`/`CqlSession` are shared application-scoped beans.

## 8. Choosing the Batch Type in Spring Data Cassandra

### 8.1. Default LOGGED

```java
CassandraBatchOperations batch = template.batchOps();
```

Per Spring Data Cassandra 4.5 Javadoc, `batchOps()` creates a **LOGGED** batch. Use the default when logged semantics are required and mutation types have been evaluated.

### 8.2. Choosing UNLOGGED for Same-Partition Writes

```java
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;

import org.springframework.data.cassandra.core.CassandraBatchOperations;
import org.springframework.data.cassandra.core.WriteResult;

CassandraBatchOperations batch =
    template.batchOps(DefaultBatchType.UNLOGGED);

batch.insert(newLine);
batch.update(changedLine);
batch.delete(removedLine);

WriteResult result = batch.execute();
```

This snippet should only be used after **verifying all three statements target the same partition**. `UNLOGGED` is not a safe switch to "speed up all INSERTs across the system".

### 8.3. Adding Driver Statements to a Spring Batch

Since Spring Data Cassandra 4.4, the interface includes `addStatement(...)`/`addStatements(...)` accepting driver `BatchableStatement<?>`.

```java
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

PreparedStatement p = session.prepare("""
    UPDATE sdc_batch_lab.order_lines_by_order
    SET quantity = ?
    WHERE order_id = ? AND line_id = ?
    """);

BoundStatement quantityUpdate = p.bind(4, orderId, lineA);

WriteResult result = template.batchOps(DefaultBatchType.UNLOGGED)
    .addStatement(quantityUpdate)
    .execute();
```

Here `session` is the Spring-configured `CqlSession`, and `orderId` and `lineA` are known UUIDs. This example introduces **statement API mixing capability**; use it only when explicit CQL control is genuinely needed. If you run through `CassandraTemplate` yet bind against a `CqlSession` from a different cluster/keyspace, the batch may miss its intended target; session configuration must be consistent.

### 8.4. Batch QueryOptions and Timestamp

`CassandraBatchOperations` also provides:

```java
batch.withQueryOptions(options);
batch.withTimestamp(writeTimestampMicros);
```

Where:

- `withQueryOptions(QueryOptions)` configures statement options (e.g., consistency) at the batch level as supported by the API.
- `withTimestamp(long)` sets the **write timestamp in microseconds since epoch** for the batch; **not TTL**.
- Mutations sharing the same timestamp on the **same cell** can hit tie-break resolution.
- Never assign arbitrarily large future timestamps, which can shadow later writes.

If you want a specific TTL for one INSERT:

```java
import org.springframework.data.cassandra.core.InsertOptions;

batch.insert(
    newLine,
    InsertOptions.builder().ttl(600).build()
);
```

`ttl(600)` is **600 seconds** for values written by that INSERT mutation; completely different from batch `withTimestamp(long)`. Do not mistake `withTimestamp(600)` for a ten-minute TTL.

## 9. Java Driver 4.19: BatchStatement and PreparedStatement

When you need exact CQL control — e.g., updating **only one column** instead of an entire entity — the Java driver is a great option.

### 9.1. Preparing Three Separate CQL Statements

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

public class OrderLineDriverBatch {

    private final CqlSession session;
    private final PreparedStatement insertLine;
    private final PreparedStatement updateQuantity;
    private final PreparedStatement deleteLine;

    public OrderLineDriverBatch(CqlSession session) {
        this.session = session;

        this.insertLine = session.prepare("""
            INSERT INTO sdc_batch_lab.order_lines_by_order
            (order_id, line_id, sku, quantity, line_status)
            VALUES (?, ?, ?, ?, ?)
            """);

        this.updateQuantity = session.prepare("""
            UPDATE sdc_batch_lab.order_lines_by_order
            SET quantity = ?, line_status = ?
            WHERE order_id = ? AND line_id = ?
            """);

        this.deleteLine = session.prepare("""
            DELETE FROM sdc_batch_lab.order_lines_by_order
            WHERE order_id = ? AND line_id = ?
            """);
    }

    public ResultSet executeThreeChanges(
        UUID orderId, UUID lineA, UUID lineB, UUID lineC
    ) {
        BoundStatement insert = insertLine.bind(
            orderId, lineC, "SKU-C", 1, "CREATED"
        );

        BoundStatement update = updateQuantity.bind(
            4, "RESERVED", orderId, lineA
        );

        BoundStatement delete = deleteLine.bind(
            orderId, lineB
        );

        BatchStatement batch =
            BatchStatement.builder(DefaultBatchType.UNLOGGED)
                .addStatement(insert)
                .addStatement(update)
                .addStatement(delete)
                .build();

        return session.execute(batch);
    }
}
```

Key points:

- Each `PreparedStatement` holds **fixed CQL** with bind markers.
- `BoundStatement` carries **values for a single request**.
- `BatchStatement.builder(...)` adds the three mutations in turn, then calls `build()`.
- `session.execute(batch)` executes **one batch statement**, not three `session.execute(...)` calls.
- With `DefaultBatchType.UNLOGGED`, the code is appropriate when **all three mutations share a partition**.
- `PreparedStatement`s are reusable across requests; **never share mutable builders** across requests.
- Never create a new `CqlSession` per batch; reuse the configured session bean/connection pool.

### 9.2. Quick Creation via BatchStatement.newInstance(...)

```java
BatchStatement batch = BatchStatement.newInstance(
    DefaultBatchType.LOGGED,
    insert,
    update,
    delete
);

session.execute(batch);
```

This continues using the three `BoundStatement` variables from Section 9.1. `newInstance` is just an alternate way to construct a batch; `builder` is handy when adding statements conditionally or from a validated collection.

### 9.3. BatchStatement Is Immutable

Do not ignore setter return values:

```java
BatchStatement batch = BatchStatement.newInstance(
    DefaultBatchType.UNLOGGED, insert, update, delete
);

// Wrong: returns a new BatchStatement that is discarded.
batch.setIdempotent(true);

// Correct: capture the new object.
batch = batch.setIdempotent(true);
```

**Important:** mark idempotent only when the **business mutation is genuinely idempotent**, not simply to let the driver retry faster. For example, counter increments or operations with external side effects are not idempotent.

### 9.4. Size Limits Are Not Optimization Targets

The Java driver has a technical statement limit per `BatchStatement` (API docs state a maximum of **65,536**). **Never treat that as a recommended mutation count for a batch**: Cassandra can warn on or reject oversized batches at far lower byte thresholds.

Do not do this:

```java
// DO NOT DO THIS: packing hundreds of thousands of cross-partition records.
BatchStatementBuilder huge =
    BatchStatement.builder(DefaultBatchType.LOGGED);

for (OrderLine line : millionsOfLines) {
    huge.addStatement(prepareInsert.bind(/* values */));
}
```

The snippet above is an **incomplete** conceptual example: actually running it would require `prepareInsert`/`millionsOfLines`. The key takeaway is that the **65,536-statement** cap does not make packing thousands of partitions a valid solution.

## 10. Choosing Execution Style: Batch vs. Many Asynchronous Writes?

### 10.1. Independent Mutations Across Different Partitions

Suppose you import 10,000 orders, each with a different `order_id`, and **no business requirement forces all of them to succeed together**. Packing them into one huge logged batch will:

- Pressure the batchlog and coordinator.
- Route mutations across many token ranges/replicas.
- Increase serialization/network overhead.
- Hit batch size warnings/failures.
- Make per-record error tracking and retries harder.

A better choice is **separate prepared statements**, dispatched with bounded concurrency and per-record or small-group retry/idempotency management. You can use `CqlSession.executeAsync(...)` or an appropriate ingestion pipeline — **no BATCH needed**.

### 10.2. Same Partition

For three order-line changes belonging to one order, a batch makes clear sense:

- Fewer round trips than issuing each statement separately.
- Mutations within one partition have **atomicity/isolation** per Cassandra semantics.
- An unlogged batch can be used appropriately/optimally.
- Final state can be tested with one query by partition key.

**Not every same-partition update needs a batch.** An `UPDATE` modifying multiple columns of **one row** is already a single appropriate mutation. Whenever a requirement can be expressed in one CQL statement, do not force it into a batch.

### 10.3. Multiple Partitions That Must Eventually Coexist

For example, maintaining:

```text
orders_by_id
orders_by_customer_month
```

These two tables have different partitions, even when holding the same order ID. A **small logged batch** can help ensure both mutations eventually apply per Cassandra's atomic semantics. However, during completion:

- A reader on the first table may see new data before a reader on the second table.
- There is no multi-partition isolation like an RDBMS transaction.
- There is no arbitrary application rollback.
- If the batch times out, you must **reconcile**; the server may have accepted it and continued completing it.

If an invariant requires **simultaneous strictly consistent reads across two tables**, redesign the workflow or choose an appropriate transactional store — do not just switch on LOGGED.

### 10.4. Decision Matrix

| Problem | How to Start |
|---|---|
| Insert/update/delete multiple rows in the **same partition** | Small `UNLOGGED` batch or `batchOps()`; test requirements |
| Write multiple columns of the **same row** | One normal `INSERT/UPDATE` |
| Import 100,000 independent rows across **different partitions** | Prepared async writes with bounded concurrency |
| Write two read models needing eventual atomic completion | **Small** LOGGED batch if lack of isolation is acceptable |
| Update status only when version matches | LWT/CAS or `@Version` on single entity |
| Increment counters | Dedicated COUNTER batch if grouping counters is justified |
| Read, evaluate condition, then write | Do not use regular batch as a transaction; use CAS/workflow |
| Need a transaction spanning Cassandra + payment + Kafka | Idempotency, outbox/saga, or suitable transactional system |

## 11. Timestamps: Statements in a Batch Are Not an Ordered Script

### 11.1. Shared Timestamp Across Mutations

CQL `BATCH` defaults to **the same write timestamp across mutations** unless overridden per supported syntax. `CassandraBatchOperations` also exposes `withTimestamp(long)` to set a batch-wide timestamp.

When `INSERT`, `UPDATE`, and `DELETE` touch **three different rows** as in our lab, there is no single-cell contention. However, if they touch the **same column of the same primary key**, equal timestamps cause Cassandra's conflict resolution rules to apply:

- Higher write timestamp wins.
- A tombstone can win over a live value with an equal timestamp.
- Two live values with identical timestamps tie-break deterministically by bytes, **not by statement position in the batch**.

### 11.2. Avoid INSERT Then DELETE on the Same Primary Key in One Batch

```sql
-- Intentionally illustrating an anti-pattern:
BEGIN BATCH
    INSERT INTO sdc_batch_lab.order_lines_by_order
    (order_id, line_id, sku, quantity, line_status)
    VALUES (
        11111111-1111-1111-1111-111111111111,
        00000000-0000-0000-0000-000000000009,
        'SKU-Z', 1, 'CREATED'
    );

    DELETE FROM sdc_batch_lab.order_lines_by_order
    WHERE order_id = 11111111-1111-1111-1111-111111111111
      AND line_id = 00000000-0000-0000-0000-000000000009;
APPLY BATCH;
```

Do not assume "running INSERT then DELETE guarantees the DB records a sequential history"; when both mutations share a timestamp, tombstones and conflict resolution decide the state. When business logic means "delete this row", send **one DELETE**; when it means "replace the row", pick an unambiguous CQL mutation.

### 11.3. Custom Timestamp in Microseconds

```sql
BEGIN BATCH USING TIMESTAMP 1700000000000500

    UPDATE sdc_batch_lab.order_lines_by_order
    SET line_status = 'RESERVED'
    WHERE order_id = 11111111-1111-1111-1111-111111111111
      AND line_id = 00000000-0000-0000-0000-000000000001;

    UPDATE sdc_batch_lab.order_lines_by_order
    SET quantity = 5
    WHERE order_id = 11111111-1111-1111-1111-111111111111
      AND line_id = 00000000-0000-0000-0000-000000000001;

APPLY BATCH;
```

`TIMESTAMP` is a **microsecond write timestamp**, not TTL. This example avoids writing the same column twice. If you use a timestamp that is **too old**, the mutation can be accepted yet lose to existing data with a newer timestamp. Never hardcode a fixed constant in production.

### 11.4. TTL Can Also Be Set Per Mutation

```sql
BEGIN BATCH
    INSERT INTO sdc_batch_lab.order_lines_by_order
    (order_id, line_id, sku, quantity, line_status)
    VALUES (
        11111111-1111-1111-1111-111111111111,
        00000000-0000-0000-0000-000000000010,
        'SKU-TEMP', 1, 'CREATED'
    ) USING TTL 3600;

    UPDATE sdc_batch_lab.order_lines_by_order
    USING TTL 120
    SET line_status = 'RESERVED'
    WHERE order_id = 11111111-1111-1111-1111-111111111111
      AND line_id = 00000000-0000-0000-0000-000000000001;

APPLY BATCH;
```

Understand TTL in terms of **values written by each mutation**, not "the whole table expires after 120 seconds". Reading `TTL(line_status)` and `TTL(quantity)` on line A can show two different TTLs. Expiring TTLs create tombstones and do not immediately reclaim disk space.

## 12. LWT, Conditional Batches, and @Version

### 12.1. Regular Batches Do Not Check "Has Someone Else Edited This?"

An `UPDATE` inside a batch such as:

```sql
UPDATE sdc_batch_lab.order_lines_by_order
SET quantity = 4
WHERE order_id = ... AND line_id = ...;
```

still follows **last-write-wins** semantics without `IF`. Batching does not automatically add optimistic locking. Two clients concurrently sending batches that edit quantities can overwrite each other by timestamp.

### 12.2. @Version Is Not Supported by Spring Data in Batches

According to **Spring Data Cassandra** documentation, **optimistic locking with `@Version` is supported only for single-entity operations, not batch operations**.

Do not write:

```java
// DO NOT assume this automatically enforces
// @Version optimistic locking for each entity.
template.batchOps()
    .update(versionedEntityA)
    .update(versionedEntityB)
    .execute();
```

and expect the framework to emit `IF version = ...` and auto-increment versions for every entity like `repository.save(entity)`.

When business rules require rejecting stale writes:

1. Use the **single-entity CAS** path that supports `@Version`, or
2. Design a **conditional CQL batch** if all Cassandra constraints are satisfied, and explicitly test `[applied]`.
3. Across multiple partitions/tables, do not assume a conditional batch creates an arbitrary transaction.

### 12.3. Conditional Batches Have Their Own Constraints

Cassandra supports certain **conditional batches** using LWT/Paxos, but they are constrained to the **same partition and same table** per semantics/server version. Do not freely mix multiple tables, multiple partitions, or counter mutations expecting cluster-wide CAS.

Simple conditional mutation example:

```sql
UPDATE sdc_batch_lab.order_lines_by_order
SET line_status = 'PAID'
WHERE order_id = 11111111-1111-1111-1111-111111111111
  AND line_id = 00000000-0000-0000-0000-000000000001
IF line_status = 'RESERVED';
```

If `IF` holds, `[applied] = true`; otherwise `[applied] = false`. LWT must be handled as CAS with **dedicated coordination overhead**. In regular batch exercises, practice **without IF** first so you don't conflate two distinct mechanisms.

### 12.4. Do Not Use Custom Timestamps With Conditional Batches

Cassandra forbids **client-supplied `USING TIMESTAMP`** on LWT/conditional mutations. Let the protocol assign appropriate timestamps; never combine `BEGIN BATCH USING TIMESTAMP ...` with an `IF` expecting normal mutation behavior.

## 13. Result of execute(): WriteResult and wasApplied()

### 13.1. Spring Data Returns WriteResult

`CassandraBatchOperations.execute()` returns **`WriteResult`**:

```java
import org.springframework.data.cassandra.core.WriteResult;

WriteResult result = template.batchOps()
    .insert(newLine)
    .update(changedLine)
    .delete(removedLine)
    .execute();

boolean applied = result.wasApplied();
```

**Warning:** on an **unconditional** batch, `wasApplied()` is typically **true** per driver semantics for statements without `IF`. It **does not** prove:

- The `UPDATE`d row existed beforehand.
- The `DELETE`d row existed and was actually removed at that moment.
- The `INSERT`ed row was brand new rather than an upsert.
- A mutation's write timestamp beat all competing values.
- The result formed a consistent snapshot across different tables.

In a regular logged batch, `execute()` completing actually means the command was processed with **Cassandra batch** guarantees, **not** a per-statement status report.

### 13.2. Metadata and Errors

`WriteResult` can provide:

```java
result.getExecutionInfo();
result.getRows();
```

These are CQL batch metadata/results, **not** the list of persisted `OrderLine` entities. To verify business state, run a separate `SELECT` by primary key at an appropriate consistency level.

### 13.3. Using the Java Driver Directly

```java
ResultSet resultSet = session.execute(batch);

boolean applied = resultSet.wasApplied();
```

For batches without `IF`, `wasApplied()` cannot distinguish a "fresh INSERT" from a "no-op UPDATE" in business terms. If a precondition is needed, use appropriate LWT or reconcile against real data.

### 13.4. No Rollback for a Committed Batch

If an application executes a batch and later discovers a violated business rule, Cassandra has no general `rollback(batch)` API to revert prior state across partitions simultaneously. To compensate, you must **issue new compensating mutations** in a controlled workflow; even compensating writes aren't guaranteed to beat concurrent writes from a single command.

## 14. Retries, Timeouts, Idempotency, and Consistency

### 14.1. Timeout Does Not Mean the Batch Failed

A request may:

1. Send the batch to the coordinator.
2. Have some or all mutations processed/recorded.
3. Lose the response on the wire or hit the client deadline.
4. Surface a timeout to the application.

With a logged batch, Cassandra can keep completing it via the batchlog. Therefore **never retry infinitely** or report "definitely not applied" on a timeout.

### 14.2. Per-Mutation Idempotency

| Mutation | When Is It Idempotent? | Retry Risk |
|---|---|---|
| Writing a fixed value to the same key with stable timestamp/conditions | Usually can be designed idempotently | New timestamp may alter LWW ordering; TTL may extend |
| `DELETE` same key under an appropriate policy | Usually safely retryable with controls | Timestamp/tombstone races against new INSERTs |
| `INSERT` same primary key with same data | Cassandra upsert can be retried | Does not guarantee "create exactly once" if side effects exist |
| `counter = counter + 1` | **Not idempotent** | Retries can double-increment |
| Write accompanied by external email/payment/webhook | **Not automatically idempotent** | Side effects repeat without an operation ID |

For critical writes, use **operation IDs**, idempotency keys, and key-based state reconciliation. Idempotency is a business property of the whole operation, not just a Java driver flag.

### 14.3. Consistency Level

Consistency can be set on a batch in the driver:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;

BatchStatement statement = BatchStatement.newInstance(
    DefaultBatchType.UNLOGGED, insert, update, delete
).setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

session.execute(statement);
```

This is only an example when the cluster has an appropriate replication strategy/datacenter layout. On a `SimpleStrategy` RF=1 lab, do not extrapolate `LOCAL_QUORUM` into a production deployment recommendation.

**Consistency level does not add LWT or isolate all partitions.** It defines replica acknowledgment requirements for the operation, whereas batch type and partitioning determine other guarantees.

### 14.4. Catching Errors in the Service

```java
import org.springframework.dao.DataAccessException;

public void runBatchSafely(
    OrderLine newLine,
    OrderLine changedLine,
    OrderLine removedLine
) {
    try {
        template.batchOps()
            .insert(newLine)
            .update(changedLine)
            .delete(removedLine)
            .execute();

    } catch (DataAccessException exception) {
        // Never assume the batch applied nothing.
        // Classify: timeout, unavailable, invalid CQL, mapper...
        // Use operation ID/keys to reconcile and decide retries.
        throw exception;
    }
}
```

This is a method fragment inside a service with `template` injected. Do not collapse all exceptions into `409 Conflict`; a timeout is not a version conflict.

## 15. Batch Size, Partition Count, and Performance Observability

### 15.1. Common Guardrails

Depending on version, Cassandra provides settings like:

| Setting | Default Cited in Cassandra Docs | Meaning |
|---|---|---|
| `batch_size_warn_threshold` | Around **5 KiB** | Warns on **multi-partition** batches with large payloads |
| `batch_size_fail_threshold` | Around **50 KiB** | May reject **multi-partition** batches exceeding the cap |
| `unlogged_batch_across_partitions_warn_threshold` | **10 partitions** | Warns on unlogged batches spanning too many partitions |

These are **reference configuration baselines**, not "every Cassandra caps batches at 50 KiB" or "10 partitions is always safe". Real deployments vary defaults/guardrails by server version/distribution. Inspect `cassandra.yaml` and actual metrics.

A batch of 10 mutations where each carries a large payload can be heavier than 100 mutations updating a few bytes. Measure **bytes and partition count**, not just Java entity count.

### 15.2. Where Do Large Batches Apply Pressure?

- **Coordinator** must receive, parse/serialize, and distribute mutations.
- **Batchlog** adds extra work for multi-partition logged batches.
- **Network** ships mutations to multiple replicas/token ranges.
- **Memtables/SSTables** still process every mutation plus compaction/tombstones.
- **Heap/direct memory** and thread pools absorb load when thousands of statements arrive together.
- **Retries** may repeat a massive chunk of work after a timeout.
- **p95/p99 latency** becomes erratic if one slow batch stalls the entire request.

Never fix an overly wide batch simply by raising warning/failure thresholds. Guardrails exist to flag risky designs; raising limits can destabilize nodes.

### 15.3. Metrics to Monitor

- Request latency p50/p95/p99 of endpoints issuing batches.
- Driver `in-flight` count, timeouts, retries, and connection pool health.
- Logged batchlog pending/replay metrics and batch failure counts.
- Serialized batch size, mutation count, and **distinct partitions**.
- Coordinator/node CPU, network, and disk I/O.
- Tombstone counts/read latency on tables with heavy DELETEs.
- Conflict rate when using LWT outside batches.
- Read-model propagation lag after multi-table logged batches.

Capture selective traces in test environments; never turn tracing on cluster-wide or log sensitive bind values.

## 16. Common Errors

| Symptom | Cause | Fix |
|---|---|---|
| Called INSERT/UPDATE/DELETE yet saw no change | Forgot to call `execute()` | Call `batch.execute()` exactly once |
| `IllegalStateException` on second execute call | A batch instance can only run once | Create a new `template.batchOps()` per operation |
| Requests mix each other's mutations | Shared mutable `CassandraBatchOperations` | Create the batch inside each service call |
| LOGGED batch importing thousands of rows is very slow | Many partitions, batchlog/fan-out | Use prepared async writes with bounded concurrency |
| Switched to UNLOGGED and saw partial results | Multi-partition unlogged lacks atomicity | Use single-partition or small targeted logged batches |
| `[applied] = true` yet UPDATE "did not change" | Nonconditional `wasApplied()` doesn't prove cell won | Check write timestamps/SELECT and concurrency |
| Row inserted then deleted behaves unpredictably | Timestamp tie on the same cell/row | Never send conflicting mutations in the same batch |
| Used `@Version` yet batch still overwrote | Optimistic locking does not support batches | Use single-entity CAS or controlled conditional CQL |
| `DELETE` did not remove expected row | Wrong `order_id`/`line_id` or missing key in mapper | Verify composite primary key and CQL |
| `UPDATE` accidentally overwrote other values | Entity update writes multiple fields | Use prepared UPDATE setting only required columns |
| Counter mixed into regular batch | COUNTER batches have dedicated rules | Separate counter batches; never mix with regular writes |
| `SELECT` inside batch causes syntax error | Batches only accept write DML | Run SELECT before or after outside the batch |
| Batch query fails due to missing partition key | CQL UPDATE/DELETE requires full keys | Fix schema/design and bind complete keys |
| Multi-table/partition LWT rejected | Conditional batches have narrow constraints | Use single-row CAS and workflows |
| Passed `withTimestamp(600)` expecting 10-minute TTL | Confused microsecond timestamp with TTL seconds | Use `InsertOptions.ttl(600)` or CQL `USING TTL 600` |
| Data missing/unexpected after batch | Overwritten by LWW, TTL, tombstones, or concurrent updates | Read by key, check `WRITETIME`/`TTL` |
| Timeout followed by retry corrupted data | Missing idempotency/reconciliation | Add operation IDs, retry policies, and reconciliation |
| Batch fails as oversized | Exceeded warn/fail thresholds or driver caps | Split by partition, switch to async, measure payloads |
| Same UUID across two tables still lacks isolation | Two distinct **table-partitions** | Do not treat multi-table logged batches as isolated transactions |

### 16.1. Ordered Investigation Steps

1. **Check whether `execute()` was called.** Adding statements without executing is a classic bug.
2. **Inspect the real schema**, confirming table, keyspace, and partition/clustering columns.
3. **Count distinct partitions**, not just statement count.
4. **Check batch type**: logged, unlogged, or counter?
5. **Audit entity mappings** for INSERT/UPDATE/DELETE, especially primary keys.
6. **Inspect driver/Spring errors** and classify syntax, timeout, unavailable, or invalid request.
7. **Read data after the batch** using a SELECT with the partition key and sensible consistency.
8. **Check timestamps/TTL/tombstones** if writes completed yet values look unexpected.
9. **Measure batch size, p95/p99, and coordinator load** before tuning configuration.
10. **Add an integration test** reproducing the bug and verifying a fresh batch is created per call.

## 17. Integration Test: Verifying INSERT, UPDATE, DELETE Applied Properly

An integration test running against real Cassandra can prove the core lesson: **all three mutations are sent in one batch**, and the final state matches expectations.

### 17.1. Repository for Verifying Data

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderLineRepository
        extends CassandraRepository<OrderLine, OrderLineKey> {
}
```

`OrderLineRepository` is used here solely for `save`/`findById` to seed and verify. Do not use repository `saveAll` to test batching: **`saveAll` does not guarantee Cassandra `BATCH`** merely by accepting multiple entities.

### 17.2. Illustrative JUnit 5 Test

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class OrderLineBatchIT {

    @Autowired
    private OrderLineRepository repository;

    @Autowired
    private OrderLineBatchService batchService;

    @Test
    void shouldInsertUpdateAndDeleteWithinOnePartition() {
        UUID orderId = UUID.randomUUID();

        UUID a = UUID.fromString(
            "00000000-0000-0000-0000-000000000001"
        );
        UUID b = UUID.fromString(
            "00000000-0000-0000-0000-000000000002"
        );
        UUID c = UUID.fromString(
            "00000000-0000-0000-0000-000000000003"
        );

        OrderLineKey keyA = new OrderLineKey(orderId, a);
        OrderLineKey keyB = new OrderLineKey(orderId, b);
        OrderLineKey keyC = new OrderLineKey(orderId, c);

        repository.save(new OrderLine(keyA, "SKU-A", 1, "CREATED"));
        repository.save(new OrderLine(keyB, "SKU-B", 2, "CREATED"));

        assertThat(repository.findById(keyA)).isPresent();
        assertThat(repository.findById(keyB)).isPresent();
        assertThat(repository.findById(keyC)).isEmpty();

        batchService.applyChanges(orderId);

        OrderLine changed = repository.findById(keyA).orElseThrow();
        OrderLine created = repository.findById(keyC).orElseThrow();

        assertThat(changed.getQuantity()).isEqualTo(4);
        assertThat(changed.getLineStatus()).isEqualTo("RESERVED");

        assertThat(created.getSku()).isEqualTo("SKU-C");
        assertThat(created.getQuantity()).isEqualTo(1);

        assertThat(repository.findById(keyB)).isEmpty();
    }
}
```

**Run conditions:** Cassandra test cluster running, `sdc_batch_lab`/table already created, Spring Boot pointing to the right keyspace, and no other workload writing to the same partition. `@SpringBootTest` alone does not start a Cassandra server; use Testcontainers or a dedicated cluster in CI.

### 17.3. Testing Error Cases

Also cover:

- **Not calling execute:** verify merely creating the builder makes no DB changes.
- **Calling execute twice:** verify `IllegalStateException` is thrown.
- **Wrong partition key:** verify unintended multi-partition batch updates/deletes are caught by validation/tests.
- **Two conflicting mutations on the same cell:** demonstrate timestamp ties rather than expecting the second statement to win.
- **Timeout error:** use fault injection/isolated test environment to practice reconciliation rather than assuming zero mutations applied.
- **Multi-partition unlogged:** demonstrate it cannot serve as a business transaction; never induce failures in production.

Final-state tests do not prove all distributed failure guarantees; test network/resource conditions appropriately and rely on Cassandra Server's contract.

## 18. Practice Exercises

### Exercise 1 — Writing a Three-Operation CQL Batch

From `order_lines_by_order`, write `BEGIN BATCH ... APPLY BATCH` to:

1. INSERT a new line `SKU-X`.
2. UPDATE `quantity` of `SKU-A`.
3. DELETE `SKU-B`.

All three share the same `order_id`. Afterward, SELECT by `order_id` and explain why this is a **single-partition batch**.

### Exercise 2 — Catching a Missing execute()

```java
CassandraBatchOperations batch = template.batchOps();

batch.insert(newLine);
batch.update(changedLine);
batch.delete(removedLine);

// Method returns without calling execute().
```

**Question:** Were any mutations sent?

**Answer:** No, because `CassandraBatchOperations` only accumulates statements; `batch.execute()` is required.

### Exercise 3 — Choosing LOGGED vs. UNLOGGED

One service adds three lines belonging to the same `order_id`. Another service updates 500 orders with different `order_id`s, each mutation independent.

**Task:** Pick the appropriate batch type / execution strategy for each case.

**Guided Answer:** For the same partition, a small batch (potentially UNLOGGED) fits. For 500 independent partitions, preparing statements and sending async requests with bounded concurrency is usually better than a large logged batch.

### Exercise 4 — Writing CassandraBatchOperations

Write the service:

```java
WriteResult result = template.batchOps()
    .insert(newLine)
    .update(changedLine)
    .delete(removedLine)
    .execute();
```

Explain `result.wasApplied()` on a **nonconditional** batch. Why does it **not** prove the UPDATE wrote a newer value?

### Exercise 5 — Java Driver BatchStatement

Prepare three parameterized CQL statements, bind `orderId`/`lineId`, and use:

```java
BatchStatement.builder(DefaultBatchType.UNLOGGED)
    .addStatement(insert)
    .addStatement(update)
    .addStatement(delete)
    .build();
```

Then call `session.execute(batch)`. Why should `UNLOGGED` only be used when partitions have been verified?

### Exercise 6 — Distinguishing Atomicity From Isolation

A **LOGGED batch** updates two tables `orders_by_id` and `orders_by_customer_month`. A reader queries the first table right as the mutation arrives, then queries the second table.

**Question:** Can it see new data in the first table and stale data in the second table?

**Answer:** Yes. A multi-partition LOGGED batch has eventual atomicity but **no multi-partition isolation** like a SQL transaction.

### Exercise 7 — Order Inside a Batch

A batch writes `line_status='CREATED'` then `line_status='PAID'` on the same cell, both with the same timestamp.

**Question:** Is `PAID` guaranteed to win because it is the second statement? If not, how do you fix it?

**Answer:** No. Send a single final mutation or use appropriate CAS if conditional state transition is required.

### Exercise 8 — @Version in Batches

Two entities carry `@Version`, and you call `template.batchOps().update(a).update(b).execute()`.

**Question:** Does this guarantee per-entity optimistic locking?

**Answer:** No. Spring Data Cassandra only supports optimistic locking on single-entity operations; do not use batches as a multi-entity CAS transaction.

### Exercise 9 — TTL Inside a Batch

Only `SKU-TEMP` must expire after 10 minutes; the remaining lines stay permanently. Write:

```java
batch.insert(
    temporaryLine,
    InsertOptions.builder().ttl(600).build()
);
```

**Question:** Can `withTimestamp(600)` replace `ttl(600)`?

**Answer:** No. `withTimestamp` sets the **microsecond** write timestamp, whereas TTL is the lifetime in seconds of the written values.

### Exercise 10 — Large Batches

Logs warn `batch_size_warn_threshold` when importing 50,000 orders from CSV. Describe the root cause and propose splitting by partition/async writes, concurrency bounds, idempotency, retries, and metrics.

### Exercise 11 — Retries and Timeouts

A client sends a small logged batch to Cassandra and times out before receiving a response. Then the user clicks "Save" again.

**Question:** Can we be sure the first batch didn't run? What measures are required?

**Answer:** Not certain. We need operation IDs/idempotency and reconciliation, rather than blind infinite retries.

### Exercise 12 — Testing by Key

Write an integration test similar to Section 17: seed two lines, execute a three-change batch, verify new/existing lines and the deleted line. Why can't mocking `CassandraTemplate` prove real batch semantics?

**Answer:** Mocks do not run Cassandra Server's CQL execution, batchlog, isolation, or reconciliation; real integration tests against a test cluster are required.

## 19. Self-Check Questions

1. **Which statement types can Cassandra BATCH contain?** `INSERT`, `UPDATE`, `DELETE` (subject to CQL constraints).
2. **Can SELECT appear inside a BATCH?** No.
3. **Which Spring Data method creates a batch?** `CassandraTemplate.batchOps()` or `CassandraOperations.batchOps(...)`.
4. **Which methods add entity mutations?** `insert`, `update`, `delete`.
5. **Which method sends the batch for execution?** `execute()`.
6. **What batch type does `batchOps()` default to?** LOGGED.
7. **Can you execute the same CassandraBatchOperations again after execute()?** No.
8. **How do you choose UNLOGGED in Spring Data?** `template.batchOps(DefaultBatchType.UNLOGGED)`.
9. **Which Java driver APIs build batches?** `BatchStatement.builder(...)` or `newInstance(...)`.
10. **Is Java driver 4.x BatchStatement mutable?** Built-in statements are immutable (setters return new objects); the builder is mutable.
11. **Why is a single-partition batch usually a good fit?** Mutations share a partition, gain partition atomicity/isolation semantics, and can optimize away the batchlog.
12. **Does a multi-partition LOGGED batch have isolation?** Not in the SQL multi-partition transaction sense.
13. **Does multi-partition UNLOGGED guarantee all-or-nothing?** No; failures can leave partial writes applied.
14. **Does a batch replace a transaction spanning Cassandra and a payment system?** No.
15. **Is the second statement in a batch guaranteed to beat the first on the same cell?** No; write timestamps and tie-breaking apply.
16. **Does a batch automatically add optimistic locking for @Version entities?** No.
17. **Can `wasApplied()` on an unconditional batch prove a row was newly created?** No.
18. **Is BATCH the best way to import tens of thousands of independent partitions?** Usually no; async writes with bounded concurrency fit better.
19. **Is `withTimestamp(long)` a TTL?** No, it is a microsecond write timestamp.
20. **Does a DELETE inside a batch immediately remove bytes from SSTables?** No; it writes a tombstone and depends on compaction.
21. **Can counters be mixed with regular mutations?** No; COUNTER batches are separate.
22. **Can a batch time out yet still complete on the server?** Yes.
23. **Which performance limits matter more than Java method call count?** Distinct partition count, payload bytes, replication/coordinator load, and SLAs.
24. **Does using the same orderId in two different tables guarantee one partition?** No; partitions belong to specific tables and keys.
25. **What is the most important test?** Proving INSERT, UPDATE, and DELETE for the exact primary keys ran and readers observe the contracted state.

## 20. Summary

- **Cassandra batches** group **INSERT, UPDATE, DELETE** operations into a single CQL/driver command; they **cannot contain SELECT**.
- With Spring Data Cassandra, use **`template.batchOps()` → `insert(...)` → `update(...)` → `delete(...)` → `execute()`**. Only **`execute()`** sends the batch, and **each instance is single-use**.
- The Java driver provides **`BatchStatement.builder(DefaultBatchType.LOGGED/UNLOGGED)`**, `addStatement(BoundStatement)`, and `session.execute(batch)`.
- A **single-partition** batch is the clearest and best-suited case for partition atomicity/isolation. **Multi-partition LOGGED** batches aid eventual atomic completion without **multi-partition isolation**; **multi-partition UNLOGGED** batches can partially apply on error.
- Batches are not a bulk import tool for arbitrary partitions, do not provide SQL rollback, and do not handle read-before-write races or optimistic locking automatically.
- **Statement order in a batch is not business execution order** when cells/timestamps overlap; avoid conflicting mutations and manage TTLs/tombstones.
- `WriteResult.wasApplied()` on a **nonconditional batch** does not confirm each row was "created/updated per business rules". Re-read by primary key when reconciling, and distinguish conflicts from timeouts.
- For large batches, measure **partition count, bytes, batchlog, p95/p99, and coordinator load**. When mutations span independent partitions, consider **bounded asynchronous prepared writes**.
- Verify via **real Cassandra integration tests**, because mocked unit tests do not prove server atomicity or batch execution behavior.

## References

1. [Spring Data Cassandra 4.5 — CassandraBatchOperations API](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/CassandraBatchOperations.html): `insert`, `update`, `delete`, `addStatement`, `execute`, `withTimestamp`, atomicity/isolation, and lifecycle.
2. [Spring Data Cassandra 4.5 — CassandraOperations API](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/CassandraOperations.html): `batchOps()` defaulting to LOGGED and `batchOps(BatchType)`.
3. [Spring Data Cassandra — Persisting Entities: Batch Operations](https://docs.spring.io/spring-data/cassandra/reference/4.5/cassandra/template.html): template batch support and comparison with CRUD operations.
4. [Spring Data Cassandra — Optimistic Locking](https://docs.spring.io/spring-data/cassandra/reference/4.5/cassandra/template.html): `@Version` limited to single-entity operations, not supported in batches.
5. [Apache Cassandra Java Driver 4.19 — Batch Statements](https://apache.github.io/cassandra-java-driver/4.19.0/core/statements/batch/): `BatchStatement`, `DefaultBatchType`, builders, and statement limits.
6. [Apache Cassandra Java Driver 4.19 — Statements Overview](https://apache.github.io/cassandra-java-driver/4.19.0/core/statements/): immutable statements, query timestamps, idempotence, and consistency.
7. [Apache Cassandra — CQL DML: BATCH](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): logged/unlogged/counter, atomicity/isolation, and timestamp ties.
8. [Apache Cassandra — Configuration](https://cassandra.apache.org/doc/stable/cassandra/managing/configuration/cass_yaml_file.html): `batch_size_warn_threshold`, `batch_size_fail_threshold`, and `unlogged_batch_across_partitions_warn_threshold`.
9. [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/): query-driven table/partition key design and avoiding fan-out.
10. [Spring Data Cassandra 4.5 — WriteResult API](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/WriteResult.html): `wasApplied`, execution info, and write outcomes.
11. [Apache Cassandra Java Driver 4.19 — Prepared Statements](https://apache.github.io/cassandra-java-driver/4.19.0/core/statements/prepared/): safe CQL parameter binding and statement reuse.