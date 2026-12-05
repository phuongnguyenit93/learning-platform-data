# Write Atomicity and Isolation of Visibility

When a **Spring Data Cassandra** application has to modify multiple values at once, it is tempting to think: "Putting all `INSERT`, `UPDATE`, and `DELETE` statements into a `BATCH` gives me a transaction." That assumption is dangerous, especially in a distributed system storing data across multiple **partitions**, on multiple **replicas**, with reads using varying **consistency levels**.

Cassandra separates two distinct concepts:

- **Write atomicity**: a group of mutations is executed under a guarantee unit matching the batch type; for a **LOGGED batch** spanning multiple partitions, the focus is that **mutations will eventually be completed via the batchlog**, not that everyone observes them simultaneously at one instant.
- **Isolation of visibility**: whether a read can see **part** of a batch. Cassandra guarantees isolation for batch mutations **belonging to the same partition**; it does **not** provide snapshot isolation **across multiple partitions** merely because `BEGIN BATCH` is used.

This is part of the **Batch** chapter in the **SPRING_DATA_CASSANDRA** module: accessing Apache Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL; designing tables around queries, and understanding partition keys, consistency, and paging to work properly with a distributed model.

This lesson uses the same order dataset to prove **one partition differs from two partitions**, contrasts `LOGGED`/`UNLOGGED`, and walks through Spring Data Cassandra and Java Driver code. Java APIs target **Spring Data Cassandra 4.5.x**, **Java driver 4.19**, and Java 17 as baselines. CQL semantics focus on Cassandra 4.x/5.0; newer transaction features or vendor extensions must not be assumed to belong to standard `BATCH`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Accurately explain **atomicity**, **isolation**, **consistency**, and **durability** — four related yet non-identical concepts.
2. Distinguish a **single-partition batch** from a **multi-partition batch** based on each table's **actual primary key**.
3. Predict what a reader can observe while a **LOGGED batch spanning two partitions is being applied**.
4. Describe why Cassandra uses a **batchlog** and why the batchlog does not create **multi-partition isolation**.
5. Explain when an **UNLOGGED batch** is still appropriate and when it risks **partial application**.
6. Use CQL `BEGIN BATCH ... APPLY BATCH` to construct partition-accurate examples.
7. Send batches via `CassandraTemplate.batchOps()` and Java Driver's `BatchStatement`, without confusing `execute()` with adding mutations.
8. Recognize the limits of **`@Version`**, **LWT**, **write timestamps**, **TTL**, and **retries** with batches.
9. Design tests for **final state** and **visibility scope**, understanding the limits of stress tests.
10. Choose an alternative read model or transaction/workflow when business logic requires **consistent reads across multiple partitions**.

## 2. Four Concepts Commonly Conflated

| Concept | Question It Answers | With Cassandra BATCH |
|---|---|---|
| **Atomicity** | Under what guarantee unit are a group of mutations completed together? | Within one partition there is an atomic guarantee; multi-partition LOGGED uses the batchlog to drive eventual completion |
| **Isolation** | Can a reader see a **partial** result of the write group? | Isolated **within the same partition**; no cross-partition snapshot isolation |
| **Consistency level** | How many replicas must respond or participate to achieve a consistency level? | `ONE`, `LOCAL_QUORUM`, etc. do not expand `BATCH` isolation scope |
| **Durability** | How is data written/recorded and recovered by storage? | Involves commit log, replicas, batchlog, failure recovery; does not mean "readers everywhere immediately see the data" |

### 2.1. "Atomic" Has Two Easily Confused Meanings

In Cassandra documentation, a **LOGGED multi-partition batch** is often described as **atomic** in the sense that:

> If part of a logged batch's mutations are executed, the batchlog mechanism ensures the remaining parts are eventually executed as well.

This is an **eventual completion** guarantee assuming the cluster can recover/continue processing. It does **not** mean all partitions change state at **one exact shared instant** like a single ACID snapshot that readers can observe across all tables.

Therefore, in design discussions, state clearly:

- **Atomic within one partition**: a reader querying that partition does not see half of the same batch.
- **Atomic completion of a multi-partition LOGGED batch**: the server has a mechanism to complete missing mutations.
- **No cross-partition isolation**: a reader querying partitions individually can observe an out-of-sync intermediate state.

This distinction aligns with both Apache Cassandra's CQL documentation and Spring Data's `CassandraBatchOperations` Javadoc. Never use a blanket phrase like "batches are always all-or-nothing" to summarize all transactional properties.

### 2.2. "Isolation" Also Has a Scope

Suppose a table has partition `order_id = X` containing three order lines. A batch modifies all three lines. **A single query reading partition X** is protected from seeing a partial intermediate combination produced by that batch.

However, if the application executes:

```text
SELECT line A ... ;    // First read
... batch is applied in between ...
SELECT line B ... ;    // Second read
```

the two reads **do not form a read transaction** and can observe data from two different points in time. Isolation here does **not** span a sequence of multiple `SELECT` statements in the application.

### 2.3. Scope Diagram

```mermaid
flowchart TD
    B["BATCH with three mutations"] --> P{"Same table-partition?"}
    P -->|"Yes"| S["Single partition"]
    S --> V["Atomicity + isolation within partition"]
    P -->|"No"| M["Multiple table-partitions"]
    M --> T{"Batch type?"}
    T -->|"LOGGED"| L["Batchlog aids eventual completion"]
    T -->|"UNLOGGED"| U["No batchlog; may apply partially on failure"]
    L --> N["No cross-partition isolation"]
    U --> N
```

**Table-partition** means a partition **within one specific table**. Two tables sharing the same `order_id` value cannot be assumed to be the same partition just because the UUID matches.

## 3. The Partition Key Defines the Isolation Boundary

Cassandra organizes data by:

- **Partition key**: determines logical partition and token placement.
- **Clustering columns**: sort and identify rows **inside the partition**.
- **Regular columns**: row values; they do not alter the partition.
- **Replication**: one partition may have copies on multiple nodes; those are **multiple replicas of the same partition**, not different partitions.

### 3.1. One Partition with Multiple Rows

Example table:

```sql
CREATE TABLE order_lines_by_order (
    order_id uuid,
    line_id uuid,
    sku text,
    quantity int,
    line_status text,
    PRIMARY KEY ((order_id), line_id)
);
```

Here:

- `order_id` is the partition key.
- `line_id` is the clustering column.
- Three rows with the same `order_id` and different `line_id` values still reside in **one partition**.
- A `BATCH` modifying these three rows is isolated **within that order's partition**.

### 3.2. Two Partitions in the Same Table

If two rows have `order_id = X` and `order_id = Y`, they are **two different partitions**, even in the same `order_lines_by_order` table.

A batch modifying X and Y must not be called a single-partition batch. Guarantees must be evaluated by `LOGGED` or `UNLOGGED` type, with no cross-partition isolation.

### 3.3. Two Tables Do Not Form One Partition Either

Suppose:

```text
orders_by_id:
  PRIMARY KEY (order_id)

orders_by_customer_month:
  PRIMARY KEY ((customer_id, order_month), created_at, order_id)
```

An operation updating `orders_by_id` and an operation updating `orders_by_customer_month` mutate **two separate table-partitions**, even though both describe the **same order**. This is very common in Cassandra because systems typically **denormalize into multiple read tables** per access pattern.

### 3.4. Consistency Is Not a Partition Key

A client can read at `LOCAL_QUORUM` on partition X, then read at `LOCAL_QUORUM` on partition Y. **The two SELECT statements still do not share a snapshot.** Choosing a higher consistency helps each individual read meet replica requirements, but does not create a transaction across two partitions.

## 4. Preparing Keyspace and Practice Data

We will use a dedicated keyspace/table for examples. Run these in `cqlsh` on a **Cassandra test cluster**, never in production.

### 4.1. Keyspace for a Single-Node Lab

```sql
CREATE KEYSPACE IF NOT EXISTS sdc_batch_visibility_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS sdc_batch_visibility_lab.order_lines_by_order (
    order_id uuid,
    line_id uuid,
    sku text,
    quantity int,
    line_status text,
    PRIMARY KEY ((order_id), line_id)
);
```

`SimpleStrategy` with replication factor 1 is only to simplify the lab. A production cluster normally uses `NetworkTopologyStrategy`, topology-appropriate RF, and consistency; **batch isolation guarantees do not mean RF=1 is safe**.

### 4.2. Seed Three Rows for the Same Order

```sql
INSERT INTO sdc_batch_visibility_lab.order_lines_by_order
(order_id, line_id, sku, quantity, line_status)
VALUES (
    11111111-1111-1111-1111-111111111111,
    00000000-0000-0000-0000-000000000001,
    'SKU-A', 1, 'PENDING'
);

INSERT INTO sdc_batch_visibility_lab.order_lines_by_order
(order_id, line_id, sku, quantity, line_status)
VALUES (
    11111111-1111-1111-1111-111111111111,
    00000000-0000-0000-0000-000000000002,
    'SKU-B', 2, 'PENDING'
);

INSERT INTO sdc_batch_visibility_lab.order_lines_by_order
(order_id, line_id, sku, quantity, line_status)
VALUES (
    11111111-1111-1111-1111-111111111111,
    00000000-0000-0000-0000-000000000003,
    'SKU-C', 3, 'PENDING'
);
```

Verify:

```sql
SELECT order_id, line_id, sku, quantity, line_status
FROM sdc_batch_visibility_lab.order_lines_by_order
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

Assuming no other mutations on the same UUIDs, this query returns **three PENDING rows** with quantities 1, 2, and 3 respectively. Cassandra orders by clustering column `line_id`, not by the execution order of INSERTs.

### 4.3. Keep the Partition Key Constant in This Exercise

The examples below always use the same `order_id` and vary `line_id`. If you change `order_id` in **one** UPDATE/DELETE statement, the example immediately becomes a **multi-partition batch**; single-partition isolation conclusions no longer hold.

## 5. CQL: Single-Partition Batch and What a Reader Observes

### 5.1. Updating Three Rows in One Batch

Suppose all lines of the order must move to `RESERVED` with updated quantities:

```sql
BEGIN UNLOGGED BATCH

    UPDATE sdc_batch_visibility_lab.order_lines_by_order
    SET quantity = 4,
        line_status = 'RESERVED'
    WHERE order_id = 11111111-1111-1111-1111-111111111111
      AND line_id = 00000000-0000-0000-0000-000000000001;

    UPDATE sdc_batch_visibility_lab.order_lines_by_order
    SET quantity = 5,
        line_status = 'RESERVED'
    WHERE order_id = 11111111-1111-1111-1111-111111111111
      AND line_id = 00000000-0000-0000-0000-000000000002;

    UPDATE sdc_batch_visibility_lab.order_lines_by_order
    SET quantity = 6,
        line_status = 'RESERVED'
    WHERE order_id = 11111111-1111-1111-1111-111111111111
      AND line_id = 00000000-0000-0000-0000-000000000003;

APPLY BATCH;
```

This is **a batch affecting only one table-partition**. `UNLOGGED` is chosen deliberately: no distributed batchlog is needed when mutations belong to the same partition, and partition-level atomicity/isolation still applies.

### 5.2. One Query Reading the Entire Partition

```sql
SELECT line_id, sku, quantity, line_status
FROM sdc_batch_visibility_lab.order_lines_by_order
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

If a reader runs **one SELECT on the same partition** while the batch is being applied, single-partition isolation means the reader must not see a **partial combination caused purely by this batch being halfway applied**, such as:

```text
SKU-A: RESERVED, quantity=4
SKU-B: PENDING,  quantity=2
SKU-C: PENDING,  quantity=3
```

The reader may observe either the **before** version or the **after** version of the mutation group, depending on read timing and replica state per the query's consistency. That is the scope of the guarantee; not every read on every node sees the new version instantaneously.

**To be precise:** we are considering a query reading the **same partition** and assuming no other concurrent writer touches those cells. If there are competing independent mutations, expiring TTLs, or values shadowed by LWW, observed states may differ from the idealized before/after table; do not blame every difference on an isolation failure.

### 5.3. Two Allowed States in an Uncontended Example

| Before Batch Applied | After Batch Applied |
|---|---|
| `SKU-A: PENDING, 1` | `SKU-A: RESERVED, 4` |
| `SKU-B: PENDING, 2` | `SKU-B: RESERVED, 5` |
| `SKU-C: PENDING, 3` | `SKU-C: RESERVED, 6` |

There is no "intermediate state of the batch itself" for a single conforming partition read. This is **different** from an application performing multiple reads across requests.

### 5.4. Two Separate SELECTs Can Still Observe Two Points in Time

Example:

```text
T1: SELECT line A -> PENDING
T2: Writer executes batch and completes
T3: SELECT line B -> RESERVED
```

This is **not a violation** of single-partition isolation because T1 and T3 are **two separate reads** at two different moments. Cassandra does not merge them into one snapshot transaction merely because they run in the same HTTP request.

If the business needs to display a consistent list of order lines at **one logical observation point**, prefer reading the **whole partition with a single appropriate query**, rather than N calls to `findById(lineId)` stitched together in Java.

### 5.5. Reading Another Partition Is Outside This Guarantee

When a batch updates `order_id = X`, a reader of `order_id = Y` reads a different partition. Isolation on X implies no temporal/snapshot relationship between X and Y, even if `ORDER BY` or CQL statement order makes them look consecutive.

## 6. LOGGED vs. UNLOGGED: What Actually Changes?

| Type | Single Table-Partition | Multiple Table-Partitions | Visibility |
|---|---|---|---|
| **LOGGED** | Has atomicity and isolation; Cassandra may optimize internally to unlogged | **Batchlog** aids eventual completion of unapplied mutations | No multi-partition isolation |
| **UNLOGGED** | Has partition-scoped atomicity/isolation | **No** batchlog; on error may apply only partially | No multi-partition isolation |
| **COUNTER** | Dedicated to counter mutations, special semantics | Has specific constraints and retry/overcount risks | Do not use like a regular batch or cluster-wide transaction |

### 6.1. What Does a LOGGED Batch Do?

Cassandra writes required metadata to the **distributed batchlog**, then dispatches mutations to the respective replicas. If a failure occurs midway, the batchlog helps replay missing mutations. Thus LOGGED batches are used when **a small number of writes across multiple table-partitions** genuinely need group eventual-completion guarantees.

However, the batchlog does not:

- Place rows from multiple tables into the same partition.
- Create a **shared commit/snapshot point** for all readers.
- Allow the application to **ROLLBACK** a completed batch.
- Guarantee that a timed-out request has definitely not been applied.
- Turn read-before-write operations into ACID transactions.

### 6.2. Single-Partition LOGGED Is Optimized

CQL documentation notes that a LOGGED batch touching only one partition can be converted internally by the server to **UNLOGGED**. The goal is avoiding unnecessary batchlog overhead when the partition itself already provides atomicity/isolation.

That does **not** mean `UNLOGGED` across **multiple partitions** gets single-partition guarantees. The dividing line remains the **actual set of partitions** touched by the batch.

### 6.3. Multi-Partition UNLOGGED Can Partially Apply

Suppose an UNLOGGED batch contains:

```text
Mutation A -> partition X
Mutation B -> partition Y
Mutation C -> partition Z
```

The coordinator dispatches A and B, then hits an error before C is written. Because there is **no batchlog**, Cassandra provides no group-completion guarantee like a multi-partition LOGGED batch. The outcome after failure can be **new A and B, stale C**.

**Do not treat UNLOGGED as "LOGGED but faster with identical guarantees".** It fits same-partition batches or cases where the application tolerates/handles partial failure of independent mutations.

### 6.4. Atomicity Differs From "User Receives HTTP 200"

A LOGGED batch may be accepted by the coordinator, then the response is lost and the client times out. Mutations may still be applied via the batchlog. "Receiving an HTTP response" is a **client-side observation milestone**, not the definition of storage atomicity.

## 7. Multi-Partition Scenario: Two Read Tables for the Same Order

In Cassandra, an order might be written to:

1. `orders_by_id` — lookup by ID.
2. `orders_by_customer_month` — customer order history by month.

The two tables have **different partition keys**, so a logged batch updating both **has no cross-table isolation**.

### 7.1. Creating Both Tables

```sql
CREATE TABLE IF NOT EXISTS sdc_batch_visibility_lab.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    status text
);

CREATE TABLE IF NOT EXISTS sdc_batch_visibility_lab.orders_by_customer_month (
    customer_id uuid,
    order_month text,
    created_at timestamp,
    order_id uuid,
    status text,
    PRIMARY KEY (
        (customer_id, order_month),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

The second schema targets the query:

```sql
SELECT created_at, order_id, status
FROM sdc_batch_visibility_lab.orders_by_customer_month
WHERE customer_id = 22222222-2222-2222-2222-222222222222
  AND order_month = '2026-11';
```

This read path specifies the full composite partition key; `ALLOW FILTERING` is not needed.

### 7.2. Seed CREATED State in Both Tables

```sql
INSERT INTO sdc_batch_visibility_lab.orders_by_id
(order_id, customer_id, status)
VALUES (
    99999999-9999-9999-9999-999999999999,
    22222222-2222-2222-2222-222222222222,
    'CREATED'
);

INSERT INTO sdc_batch_visibility_lab.orders_by_customer_month
(customer_id, order_month, created_at, order_id, status)
VALUES (
    22222222-2222-2222-2222-222222222222,
    '2026-11',
    '2026-11-25T08:00:00Z',
    99999999-9999-9999-9999-999999999999,
    'CREATED'
);
```

We now have one order with **two copies for reading via two access patterns**. Keeping the read models in sync is the application's responsibility.

### 7.3. LOGGED Batch Updating Both

```sql
BEGIN BATCH

    UPDATE sdc_batch_visibility_lab.orders_by_id
    SET status = 'PAID'
    WHERE order_id = 99999999-9999-9999-9999-999999999999;

    UPDATE sdc_batch_visibility_lab.orders_by_customer_month
    SET status = 'PAID'
    WHERE customer_id = 22222222-2222-2222-2222-222222222222
      AND order_month = '2026-11'
      AND created_at = '2026-11-25T08:00:00Z'
      AND order_id = 99999999-9999-9999-9999-999999999999;

APPLY BATCH;
```

Both mutations can be backed by the batchlog so they eventually both apply, yet a reader can observe **different** statuses across the two tables during processing or replica propagation.

### 7.4. What Observations Can Occur?

| Illustrative Moment | `orders_by_id` | `orders_by_customer_month` |
|---|---|---|
| Before batch progresses | `CREATED` | `CREATED` |
| Applying / converging | **`PAID`** | **`CREATED`** |
| After mutations complete and relevant replicas converge | `PAID` | `PAID` |

The reverse can also happen — the history table showing `PAID` before the ID table — because replica arrival order and protocol do not create a cluster-wide snapshot.

This is the **guarantee and limit** to understand: a logged batch helps **complete** mutations; it **does not simultaneously isolate** changes across two tables for every reader.

### 7.5. Sequence Illustration

```mermaid
sequenceDiagram
    participant W as Writer
    participant C as Coordinator + batchlog
    participant P as Partition orders_by_id
    participant H as Partition orders_by_customer_month
    participant R as Reader
    W->>C: LOGGED BATCH(update P, update H)
    C->>P: Send PAID mutation
    P-->>C: Ack P
    R->>P: SELECT by order_id
    P-->>R: PAID
    R->>H: SELECT by customer/month
    H-->>R: CREATED (H mutation not arrived yet)
    C->>H: Send/replay PAID mutation
    H-->>C: Ack H
    C-->>W: Batch completes per required consistency
    Note over R: Two SELECTs have no multi-partition snapshot
```

The order above only shows **one possibility**, not an assertion that Cassandra always sends P before H. Depending on consistency and replicas, ACK timings vary. Even after a batch reports success, reads at weak consistency or hitting unsynchronized replicas must still be interpreted under consistency semantics.

### 7.6. Two SELECTs Share No Joint Atomicity

Suppose the frontend issues:

```text
GET /orders/{id}              -> reads orders_by_id
GET /customers/{id}/orders    -> reads orders_by_customer_month
```

You cannot rely on `BEGIN BATCH` to promise both endpoints return the same version/status at every instant. If business logic demands that, you need an appropriate **application mechanism or transactional model**, not simply adding `LOGGED` to the batch.

## 8. Distinguishing Single-Partition Reads from Multi-Partition Reads

### 8.1. One Query Is Not All Queries

A single `SELECT` reading all order lines for `order_id=X` can observe a partition state applied under single-partition batch isolation.

However, two consecutive queries (`SELECT line A` then `SELECT line B`), even on the same partition, can fall before and after a batch. They do **not** share a snapshot simply because they execute in the same service method.

### 8.2. Entity Mapping Does Not Create a Snapshot

Spring Data Cassandra maps results into Java objects. `CassandraRepository.findById` or `CassandraTemplate.select` does not "open a transaction" on Cassandra like an RDBMS merely because a Spring method sits in a repository.

Example:

```java
OrderLine a = repository.findById(keyA).orElseThrow();
OrderLine b = repository.findById(keyB).orElseThrow();
```

Two calls are two operations. If another batch completes **between them**, Java code can hold two entities from two different observation points.

If you need the state of order lines at a single partition observation, querying the whole partition via one `SELECT` by `order_id` is a better fit. Even then, this is **not** an immutable snapshot for subsequent reads.

### 8.3. Paging Does Not Create a Long-Lived Snapshot

A paginated query via `Slice`/`CassandraPageRequest` or driver paging state can span multiple network requests and points in time. Cassandra's paging state is essentially a continuation cursor, **not a transaction snapshot freezing data**.

If mutations occur between page 1 and page 2, page contents can shift, duplicate, or miss rows depending on the data and query. Single-partition batch isolation for one partition read **must not** be extrapolated into "an entire multi-page sequence is an ACID snapshot".

### 8.4. Consistent Replicas Are Not Instant Cluster-Wide Consistency

Cassandra uses replicas and consistency levels. With weak read consistency, even after a write is acknowledged at its write consistency, a reader hitting another replica may not see the new data yet; this is a **replica visibility** issue distinct from a batch being partially applied on the **same partition**.

When debugging, therefore, separate:

1. Is the query reading the **same partition**?
2. Were the writes in the **same batch**?
3. Was the read **one SELECT** or multiple SELECT/paging requests?
4. What is the consistency level of each read and write?
5. Are competing writers or TTL/tombstones affecting the result?

## 9. Within One Partition: Effects of INSERT, UPDATE, DELETE

Isolation guarantees do not apply solely to three `UPDATE`s. One batch can:

- **INSERT** a new line.
- **UPDATE** an existing line.
- **DELETE** another line.

### 9.1. Three-Mutation Batch on the Same Partition

Suppose you have lines `SKU-A`, `SKU-B`, `SKU-C` in `order_id=1111...`. We run:

```sql
BEGIN UNLOGGED BATCH

    INSERT INTO sdc_batch_visibility_lab.order_lines_by_order
    (order_id, line_id, sku, quantity, line_status)
    VALUES (
        11111111-1111-1111-1111-111111111111,
        00000000-0000-0000-0000-000000000004,
        'SKU-D', 1, 'RESERVED'
    );

    UPDATE sdc_batch_visibility_lab.order_lines_by_order
    SET quantity = 8
    WHERE order_id = 11111111-1111-1111-1111-111111111111
      AND line_id = 00000000-0000-0000-0000-000000000001;

    DELETE FROM sdc_batch_visibility_lab.order_lines_by_order
    WHERE order_id = 11111111-1111-1111-1111-111111111111
      AND line_id = 00000000-0000-0000-0000-000000000003;

APPLY BATCH;
```

After the batch succeeds, in the partition:

- Line D appears.
- Line A has quantity 8 if this mutation wins competing writes.
- Line C is no longer a live row.
- Line B remains unchanged.

**Guarantee scope:** mutations of the batch in the partition are not exposed half-applied to a single partition read. It does not turn them into a **conditional workflow**: if SKU-A already had its quantity changed by another service, a regular batch still follows write timestamp rules.

### 9.2. DELETE Creates a Tombstone

`DELETE` does not guarantee immediate physical removal. It writes a **tombstone**, and data is safely reclaimed via compaction/repair. Single-partition isolation concerns **logically observed values**; it does not mean disk usage drops right after the batch succeeds.

### 9.3. INSERT Is Usually an Upsert

An `INSERT` on an existing primary key can overwrite regular columns instead of throwing a "duplicate key" error like an RDBMS. Batch atomicity **does not** imply `IF NOT EXISTS`. If you need to prevent duplicates or invalid state updates, use conditional mutations/LWT or business-level idempotency.

## 10. Spring Data Java Example: Batch and Visibility Boundaries

In Spring Data Cassandra 4.5, `CassandraTemplate.batchOps()` returns `CassandraBatchOperations`. Methods `insert`/`update`/`delete` **enqueue statements**, while **`execute()` executes the batch**.

### 10.1. Mapping a Composite Primary Key

`OrderLineKey.java`:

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
        name = "order_id",
        ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID orderId;

    @PrimaryKeyColumn(
        name = "line_id",
        ordinal = 1,
        type = PrimaryKeyType.CLUSTERED
    )
    private UUID lineId;

    public OrderLineKey() {}

    public OrderLineKey(UUID orderId, UUID lineId) {
        this.orderId = orderId;
        this.lineId = lineId;
    }

    public UUID getOrderId() { return orderId; }
    public void setOrderId(UUID value) { orderId = value; }

    public UUID getLineId() { return lineId; }
    public void setLineId(UUID value) { lineId = value; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof OrderLineKey key)) return false;
        return Objects.equals(orderId, key.orderId)
            && Objects.equals(lineId, key.lineId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orderId, lineId);
    }
}
```

With `PRIMARY KEY ((order_id), line_id)`, `orderId` is the **partition key** and `lineId` is the **clustering key**. Do not mistake `lineId` for a second partition key.

### 10.2. OrderLine.java Entity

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

    public OrderLine() {}

    public OrderLine(
        OrderLineKey key,
        String sku,
        Integer quantity,
        String lineStatus
    ) {
        this.key = key;
        this.sku = sku;
        this.quantity = quantity;
        this.lineStatus = lineStatus;
    }

    public OrderLineKey getKey() { return key; }
    public void setKey(OrderLineKey value) { key = value; }

    public String getSku() { return sku; }
    public void setSku(String value) { sku = value; }

    public Integer getQuantity() { return quantity; }
    public void setQuantity(Integer value) { quantity = value; }

    public String getLineStatus() { return lineStatus; }
    public void setLineStatus(String value) { lineStatus = value; }
}
```

Assume Spring Boot/`CqlSession` already configures the default keyspace `sdc_batch_visibility_lab`. `@Table` only specifies the table name; it does not create the keyspace or guarantee schema migration.

### 10.3. Service Creating a Single-Partition Batch

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import org.springframework.data.cassandra.core.CassandraBatchOperations;
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.WriteResult;
import org.springframework.stereotype.Service;

@Service
public class OrderLineCommandService {

    private final CassandraTemplate template;

    public OrderLineCommandService(CassandraTemplate template) {
        this.template = template;
    }

    public WriteResult applyLineChanges(
        UUID orderId, UUID newLineId, UUID updateLineId, UUID deleteLineId
    ) {
        if (orderId == null || newLineId == null ||
            updateLineId == null || deleteLineId == null) {
            throw new IllegalArgumentException("Invalid primary key");
        }

        // All entities carry the same orderId.
        OrderLine created = new OrderLine(
            new OrderLineKey(orderId, newLineId),
            "SKU-NEW", 1, "RESERVED"
        );

        OrderLine changed = new OrderLine(
            new OrderLineKey(orderId, updateLineId),
            "SKU-A", 8, "RESERVED"
        );

        OrderLine removed = new OrderLine();
        removed.setKey(new OrderLineKey(orderId, deleteLineId));

        CassandraBatchOperations batch =
            template.batchOps(DefaultBatchType.UNLOGGED);

        batch.insert(created);
        batch.update(changed);
        batch.delete(removed);

        return batch.execute();
    }
}
```

**Contract explanation:**

1. The code intentionally uses the **same `orderId`** across all three entities. That is the requirement placing the exercise within one partition.
2. `template.batchOps(DefaultBatchType.UNLOGGED)` is appropriate **because** all three mutations share a partition — not because UNLOGGED is always fast/atomic on all data.
3. The `insert`/`update`/`delete` calls only **accumulate** statements into one batch.
4. `execute()` runs the batch. A `CassandraBatchOperations` instance may only be **executed once**.
5. `WriteResult` reflects statement outcome; `wasApplied()` on an **unconditional batch** is typically true and does **not** prove rows were new or uncontended.
6. An entity update may write **multiple mapped fields**, not just the one field you changed. If you need a targeted single-column UPDATE, use prepared CQL `SET quantity = ?` as shown next.

**Never share a `CassandraBatchOperations` instance across requests.** Create a fresh batch per method invocation.

### 10.4. Java Reader Querying One Partition

A template query by `order_id`:

```java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

public class OrderLineReader {

    private final CassandraTemplate template;

    public OrderLineReader(CassandraTemplate template) {
        this.template = template;
    }

    public List<OrderLine> getAllLines(UUID orderId) {
        Query query = Query.query(
            Criteria.where("order_id").is(orderId)
        );
        return template.select(query, OrderLine.class);
    }
}
```

This method generates **one CQL SELECT by partition key** and maps the rows. When testing same-partition batch isolation, this read shape is better than three separate `findById` calls.

**However:** if a partition is very large, `template.select` returning a `List` can materialize many rows; paging, clustering ranges, and response limits still matter. Multiple network pages/queries do not create a long-lived immutable snapshot.

## 11. Java Driver BatchStatement and Keeping the Same Partition

Java Driver 4.x `BatchStatement` lets you group `BoundStatement`s. You can use it beneath Spring Data when custom CQL is needed.

### 11.1. Preparing Statements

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
    private final PreparedStatement insert;
    private final PreparedStatement update;
    private final PreparedStatement delete;

    public OrderLineDriverBatch(CqlSession session) {
        this.session = session;

        insert = session.prepare("""
            INSERT INTO sdc_batch_visibility_lab.order_lines_by_order
            (order_id, line_id, sku, quantity, line_status)
            VALUES (?, ?, ?, ?, ?)
            """);

        update = session.prepare("""
            UPDATE sdc_batch_visibility_lab.order_lines_by_order
            SET quantity = ?
            WHERE order_id = ? AND line_id = ?
            """);

        delete = session.prepare("""
            DELETE FROM sdc_batch_visibility_lab.order_lines_by_order
            WHERE order_id = ? AND line_id = ?
            """);
    }

    public ResultSet run(
        UUID orderId, UUID lineToInsert,
        UUID lineToUpdate, UUID lineToDelete
    ) {
        BoundStatement insertBound = insert.bind(
            orderId, lineToInsert, "SKU-NEW", 1, "RESERVED"
        );

        BoundStatement updateBound = update.bind(
            8, orderId, lineToUpdate
        );

        BoundStatement deleteBound = delete.bind(
            orderId, lineToDelete
        );

        BatchStatement batch = BatchStatement.builder(
                DefaultBatchType.UNLOGGED
            )
            .addStatement(insertBound)
            .addStatement(updateBound)
            .addStatement(deleteBound)
            .build();

        return session.execute(batch);
    }
}
```

All three statements are bound with **one `orderId`**. This is the easiest partitioning control to audit at the driver layer. Java Driver **does not enforce** a business invariant that every UUID must match; that responsibility belongs to the batch-building code.

### 11.2. LOGGED Batch in the Driver

To create a logged batch:

```java
BatchStatement logged = BatchStatement.builder(DefaultBatchType.LOGGED)
    .addStatement(insertBound)
    .addStatement(updateBound)
    .build();
```

`insertBound`/`updateBound` in this example are `BoundStatement`s prepared in the same method/block. The batch type only changes logging semantics; if they share a partition, Cassandra can optimize LOGGED to UNLOGGED. If they target different partitions, the batchlog is used as designed.

### 11.3. Immutable Batch Statement

Java Driver's built-in `BatchStatement` is **immutable**. Setters return a **new object**:

```java
BatchStatement batch = BatchStatement.newInstance(
    DefaultBatchType.UNLOGGED, insertBound, updateBound
);

// CORRECT: keep the new statement.
batch = batch.setIdempotent(true);
```

Do not discard the return value, and **never** mark idempotent if the underlying operations are non-idempotent (especially counters or external side effects). The batch builder is mutable during construction; do not share builders across threads.

### 11.4. Batch Statement Does Not Create a Transaction for Multiple SELECTs

`session.execute(batch)` sends a **write batch**. Calling `session.execute(selectA)` and `session.execute(selectB)` right afterward still performs **two independent reads**. The driver has no open "transaction context" holding a snapshot across all tables.

## 12. Consistency Level Does Not Expand Batch Isolation

A common misconception is "if I set `LOCAL_QUORUM` on both the batch and the two SELECTs, I definitely get a multi-table transaction." That is false.

### 12.1. Two Independent Dimensions

- **Write consistency**: which replica acknowledgment condition the coordinator needs to confirm a write.
- **Read consistency**: how many replica responses a reader needs to complete a read.
- **Batch isolation**: scope within which a read observes atomic mutations **inside a partition**.
- **Batchlog**: mechanism aiding eventual completion for LOGGED multi-partition batches.

Changing the consistency level **does not create a shared commit snapshot** across two partitions.

### 12.2. Configuring in Java Driver

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BatchStatement;

BatchStatement withConsistency = batch
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

session.execute(withConsistency);
```

This example assumes `batch` and `session` already exist and the cluster has an appropriate topology/replication factor. With RF=1 in the lab, this snippet only demonstrates the API, **not** a production operations recommendation.

### 12.3. Read-After-Write Still Depends on Replicas

A batch completing at write consistency still does not mean every replica in the cluster immediately returns the new value. Reads at weak consistency can hit an unsynchronized replica. Design a consistency strategy aligned with business requirements.

**Still:** regardless of consistency tuning, **multi-partition isolation never emerges**. Do not conflate the two when analyzing incidents.

## 13. LWT and @Version: Different From Batch Atomicity

### 13.1. Regular Batches Do Not Enforce Business Conditions

Two services both read status `CREATED`, then send mutations `status=PAID` and `status=CANCELLED`:

- A regular `BEGIN BATCH` does not check the current `status`.
- Both writes can be accepted.
- Cassandra resolves competing values by **write timestamp**, not by a rule like "do not cancel after payment".

If a stale request must be rejected, you need **compare-and-set**:

```sql
UPDATE sdc_batch_visibility_lab.orders_by_id
SET status = 'PAID'
WHERE order_id = 99999999-9999-9999-9999-999999999999
IF status = 'CREATED';
```

This is an **LWT** using `IF`. It differs from a LOGGED batch: **batchlog serves eventual completion**, whereas **LWT enforces a condition at write time**.

### 13.2. Conditional Batches Have Constraints

Cassandra supports conditional mutations/batches using LWT within CQL constraints. Do not assume you can attach `IF` arbitrarily to statements across multiple tables/partitions to get a distributed transaction.

For supported conditional batch forms, conditions normally must target the **same partition, same table** per server rules. Verify your schema/CQL version and write real integration tests before relying on that CAS behavior.

### 13.3. Spring Data @Version Does Not Support Batches

According to Spring Data Cassandra documentation, optimistic locking via **`@Version`** is supported only for **single-entity operations**, **not batch operations**.

Therefore:

```java
// DO NOT assume the framework automatically performs per-entity CAS:
template.batchOps()
    .update(versionedEntityA)
    .update(versionedEntityB)
    .execute();
```

cannot replace `repository.save(versionedEntity)` with versioning/CAS under the appropriate contract.

If an invariant concerns **one order aggregate**, consider CAS on a single row/version and update other read models via an idempotent/reconcilable flow. Do not treat regular batches as optimistic locking.

### 13.4. Do Not Arbitrarily Use Custom Write Timestamps With LWT

Cassandra does not let clients set arbitrary `USING TIMESTAMP` on conditional mutations. If an application uses custom timestamps with regular batches, **do not copy that exact mechanism to LWT**; follow the conditional protocol's timestamp semantics.

## 14. Timestamps and Statement Order Are Not Isolation

### 14.1. BATCH Does Not Guarantee Textual Execution Order

Example:

```sql
BEGIN BATCH

    UPDATE sdc_batch_visibility_lab.order_lines_by_order
    SET line_status = 'CREATED'
    WHERE order_id = 11111111-1111-1111-1111-111111111111
      AND line_id = 00000000-0000-0000-0000-000000000001;

    UPDATE sdc_batch_visibility_lab.order_lines_by_order
    SET line_status = 'PAID'
    WHERE order_id = 11111111-1111-1111-1111-111111111111
      AND line_id = 00000000-0000-0000-0000-000000000001;

APPLY BATCH;
```

You cannot claim `PAID` wins simply because the second statement appears later. Cassandra may apply a **shared write timestamp** to mutations in the batch. When two mutations write **the same cell with the same timestamp**, tie-breaking, tombstone, and byte comparison rules decide the resolved value.

If you want `line_status=PAID` as the final value, **send one clear UPDATE**. If you want conditional state transitions, use **LWT/version checks** instead of relying on statement ordering.

### 14.2. Write Timestamp Differs From Timestamp Column

- `USING TIMESTAMP 1700000000000100`: write timestamp in **microseconds** since Unix epoch.
- Column `created_at timestamp`: business timestamp value, represented in **milliseconds** since epoch.
- `TTL 60`: time-to-live in seconds for a written value.

Statement order in a batch is not `created_at` order, not HTTP arrival order, and not a reliable event sequence.

### 14.3. TTL and Tombstones Do Not Change Visibility Guarantees

A batch with `DELETE` creates a tombstone. Another mutation on the same row with a higher timestamp can win; expiring TTLs can also make columns vanish later. If reads show unexpected data, inspect **timestamps, TTL, delete markers, and contention** before concluding the batch broke isolation.

## 15. Timeouts, Failure Recovery, and "Unknown Outcome"

### 15.1. Scenarios to Distinguish

| Scenario | What Can Be Asserted | What Must Not Be Inferred |
|---|---|---|
| CQL batch rejected for syntax/schema before execution | Request has an error to fix | Do not simply tweak retry policy without fixing the bug |
| Single-partition batch completes | Applied under partition atomicity/isolation | Does not guarantee no other writer ran or all replicas immediately show new state |
| LOGGED multi-partition batch accepted then client times out | May still be applying/replaying | **Do not** assume all mutations definitely did not happen |
| UNLOGGED multi-partition batch fails midway | Only some mutations may have been written | Do not assume all-or-nothing |
| Unconditional batch has `wasApplied() == true` | Statements accepted under unconditional semantics | Does not prove each row existed beforehand or each value won LWW |
| LWT/conditional mutation returns `[applied]=false` | Condition not met for that operation | Do not confuse with an ambiguous timeout |

### 15.2. Why Does Timeout Not Equal Rollback?

The client can time out after the coordinator already processed mutations or stored the batchlog. When the network recovers, a logged batch can replay and complete. Hence the following code is unsafe:

```java
try {
    session.execute(batch);
} catch (Exception ex) {
    // WRONG: cannot claim none of the mutations occurred.
    retryForever(batch);
}
```

This is an **illustrative anti-pattern**, not complete Java. Production handling needs error classification, **operation IDs**, idempotency checks, and reconciliation by primary key.

### 15.3. Retries Can Cause Unintended Side Effects

A mutation like `SET status = 'PAID'` can be designed to be value-idempotent, yet:

- Retrying with a fresh timestamp can alter LWW results under competing writers.
- Retrying `INSERT/UPDATE USING TTL` can shift expiration deadlines.
- `DELETE` and `INSERT` on the same key can race on tombstones/write timestamps.
- **Counter increments** are not idempotent: retries can double-increment.
- Emails, payments, and Kafka messages outside Cassandra are **not** included in the Cassandra batch.

Therefore, idempotency must be evaluated for the **entire business command**, not just a `BatchStatement`.

### 15.4. LOGGED Batch Provides No Application Rollback

Once a batch is applied, there is no global `rollback()` API to simultaneously revert all partitions like a SQL transaction. You need **compensating mutations**, reconciliation, or another transactional workflow; compensating mutations themselves can encounter contention and failures.

## 16. Designing Around Required Visibility Consistency

Not every API needs cross-partition isolation. Define the **invariant** clearly.

### 16.1. Scenario A — Shopping Cart: Multiple Lines in One Order Partition

Requirement: "A read of order X's cart must not show half of a three-line update."

Suitable approach:

- Place lines with the same `order_id` in one partition.
- Use a single-partition batch for multiple rows updated as one unit.
- Read with a single `SELECT ... WHERE order_id = ?`.
- Use separate LWT if there is also a requirement to "update only if version hasn't changed".

This is the textbook use of **single-partition isolation**.

### 16.2. Scenario B — Two Read Models Tolerating Brief Skew

Requirement: "`orders_by_id` and `orders_by_customer_month` must eventually match in status; brief display skew is acceptable."

You can consider a **small LOGGED batch** when group eventual completion is truly needed, or update read models via an idempotent workflow with reconciliation. Measure costs, prepare retries, and accept **no cross-table isolation**.

### 16.3. Scenario C — Two Accounts Requiring Instant Consistent Transfer

Requirement: "Never observe account A debited without B credited; must check sufficient funds and preserve total balance."

**Regular Cassandra `BEGIN BATCH` does not fully satisfy this**:

- Two accounts are typically two partitions.
- A LOGGED batch can eventually complete, yet readers can see one side change first.
- Batches lack SQL-transaction read-before-write/constraint checking.
- Raising to `LOCAL_QUORUM` does not solve either issue.

For financial ledgers, choose a transactional ledger/transactional database or appropriate transaction technology, with explicit invariant tests and operational architecture. Never use regular batches as ACID money transfers.

### 16.4. Scenario D — Event Streaming, Immutable Logs

If each event has its own ID and is written independently into bucketed partitions, mutations **do not need shared atomicity**. Prefer **bounded async prepared writes** over giant LOGGED batches.

### 16.5. Selection Matrix

| Visibility Requirement | Good Starting Approach |
|---|---|
| Multiple mutations in same partition; reader must not see intermediate state | Single-partition batch, read by partition |
| Updating multiple columns in a single row | A single `INSERT/UPDATE` usually suffices |
| Few multi-partition mutations needing eventual completion, no shared snapshot | Small LOGGED batch or idempotent workflow |
| Many independent partitions, throughput priority | Separate async/prepared writes with controlled concurrency |
| Blocking stale writers when entity changed | LWT/`@Version` on single entity, not regular batches |
| Cross-partition snapshot/transaction with financial invariants | Appropriate transaction model/store; not `BATCH` alone |
| Eventually consistent analytics dashboards | Read models, version markers, or designed reconciliation |

## 17. Performance and Guardrails: Atomicity Is Not Free

### 17.1. Why Are Multi-Partition LOGGED Batches Expensive?

Cassandra must write the batchlog and dispatch mutations to multiple token ranges/replicas. Adding a layer for eventual completion increases latency, network I/O, disk/memory usage, and failure-handling overhead.

Even when each mutation is only a few lines of Java, a batch touching **many partitions** causes heavy fan-out. A LOGGED batch of thousands of independent writes usually performs worse than separate prepared statements executed asynchronously under proper load limits.

### 17.2. Batch Size Is Not Just Statement Count

When evaluating a batch, measure:

- **Distinct table-partitions** touched by the batch.
- **Serialized bytes** of mutations.
- **Statement count** and size of each row/collection.
- Number of replicas/datacenters involved.
- Batch type `LOGGED` vs `UNLOGGED`.
- P95/P99 write latency, timeouts/retries, batchlog replay.
- Contention when many batches modify the **same partition**.

Guardrail settings like `batch_size_warn_threshold`, `batch_size_fail_threshold`, and `unlogged_batch_across_partitions_warn_threshold` can warn/reject wide batches. **Never raise thresholds solely to silence warnings** if the underlying issue is multi-partition design.

### 17.3. Do Not Blindly Bundle Every Save Into a Batch

`repository.saveAll(entities)` is not a guarantee that "all entities run in one Cassandra BATCH" just because the API accepts a collection. If you need CQL batch semantics, use `CassandraBatchOperations` or `BatchStatement` and verify partition count and batch type.

Conversely, do not turn independent saves into a logged batch when shared atomicity is not needed.

## 18. Verification in the Application: What Kind of Test Proves What?

### 18.1. Final-State Test on Real Cassandra

A simple test:

1. Seed three `OrderLine`s under the same `order_id`.
2. Call `OrderLineCommandService.applyLineChanges(...)`.
3. Read with one query by `order_id`.
4. Assert inserted/updated/deleted lines match expectations.
5. Verify no mutations occurred outside the target partition.

This test verifies **mapping, CQL batch execution, and final data**. It **does not automatically prove** isolation under crashes, retries, or concurrent readers.

### 18.2. Illustrative JUnit 5 Integration Test

Assuming Spring Boot, a test Cassandra instance, and the schema from Section 4 exist:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class OrderLineBatchVisibilityIT {

    @Autowired
    private org.springframework.data.cassandra.core.CassandraTemplate template;

    @Autowired
    private OrderLineCommandService service;

    @Test
    void batchShouldApplyAllThreeChangesWithinOnePartition() {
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
        UUID d = UUID.fromString(
            "00000000-0000-0000-0000-000000000004"
        );

        template.insert(new OrderLine(
            new OrderLineKey(orderId, a), "SKU-A", 1, "PENDING"
        ));
        template.insert(new OrderLine(
            new OrderLineKey(orderId, b), "SKU-B", 2, "PENDING"
        ));
        template.insert(new OrderLine(
            new OrderLineKey(orderId, c), "SKU-C", 3, "PENDING"
        ));

        service.applyLineChanges(orderId, d, a, c);

        var query = org.springframework.data.cassandra.core.query.Query.query(
            org.springframework.data.cassandra.core.query.Criteria
                .where("order_id").is(orderId)
        );

        var lines = template.select(query, OrderLine.class);

        assertThat(lines).hasSize(3); // A, B, D
        assertThat(lines)
            .extracting(line -> line.getKey().getLineId())
            .containsExactlyInAnyOrder(a, b, d);

        var lineA = lines.stream()
            .filter(line -> line.getKey().getLineId().equals(a))
            .findFirst()
            .orElseThrow();

        assertThat(lineA.getQuantity()).isEqualTo(8);
    }
}
```

**Preconditions:** This test runs only when `sdc_batch_visibility_lab` and its table are created, Spring Boot points to the right keyspace, and no other writer shares `orderId`. `@SpringBootTest` itself **does not start a Cassandra server**; use Testcontainers or a dedicated test cluster when needed.

### 18.3. Concurrent Visibility Tests Must Check Read Scope

An experiment can run a writer batch on **one partition** while a reader continuously executes **one query reading the whole partition**. Each read result is classified as:

- **Before batch**: all fields in old state.
- **After batch**: all fields touched by batch in new state.
- **Mixed state**: requires investigating data, other writers, queries/paging, and test harness limits.

With **single-partition isolation**, the experiment checks that no "mixed" state arises solely from the batch. Still, concurrency tests **cannot exhaustively prove** a distributed guarantee, as timing may miss contention windows. Treat the server contract as authoritative and test to catch regressions or implementation bugs.

### 18.4. Multi-Partition Visibility Tests Should Not Expect Guaranteed Skew Every Run

If you run a logged batch across two tables and a reader tries to catch `PAID/CREATED`, the test **may never hit the skew window** on a small machine/lab. That **does not prove cross-partition isolation**; it only means the intermediate window was not observed.

To study failures/timeouts, use fault injection or simulate network/node failures in a controlled test cluster. Never stop production nodes just to "prove batchlog behavior".

### 18.5. Multiple SELECTs Are Not One Snapshot

A test reading line A, pausing, executing the batch, and reading line B can intentionally observe two different versions. This **does not** refute single-partition isolation, because the two reads occurred at different times.

When writing assertions, specify clearly: "**one partition SELECT**" vs "**a sequence of SELECTs across requests**".

## 19. Diagnostic Checklist When Users Report "Batch Partially Written"

| Symptom | Explanation to Check | Initial Action |
|---|---|---|
| Two tables show different statuses during LOGGED batch | **No multi-partition isolation** | Define read SLA and read-model synchronization |
| Multi-partition UNLOGGED batch writes only some rows on failure | **No batchlog** for eventual completion | Use unlogged only for same-partition or accept business repair |
| Reader sees old line A, new line B | Possibly **two SELECTs** at different moments | Read full partition in one query if scope snapshot is needed |
| `LOCAL_QUORUM` still shows mismatch across two tables | Consistency does not create multi-partition snapshot | Fix data modeling/workflow, not just raise CL |
| Batch reports success yet one cell did not change | LWW/timestamp or wrong key in mutation | Check CQL, `WRITETIME`, and contention |
| Same cell updated twice in a batch | Timestamp tie, not line order | Send one mutation or appropriate CAS |
| DELETE followed by SELECT hides row yet disk usage stays high | Tombstones/compaction | Check TTL, gc grace, and SSTables |
| Client timed out; re-reading shows mutation applied | Server continued applying/replaying | Idempotency and reconciliation; do not assume rollback |
| Added `@Version` yet batch did not block stale write | Optimistic locking does not support batches | Use single-entity CAS or properly scoped conditional CQL |
| Large batch is slow and logs warnings | Too many partitions/bytes, overloaded coordinator/batchlog | Split by query, bounded async writes |
| Batch across two tables with "same order_id" lacks isolation | They are two table-partitions | Check each table's PK instead of comparing UUIDs |
| Partial entity update produces nulls/tombstones | Mapper wrote unintended columns | Use targeted prepared UPDATEs and test |

### 19.1. Investigation Workflow

1. Capture the **actual CQL** or entities/statements added to the batch.
2. From the **actual schema**, count the **table-partitions** touched by the batch.
3. Identify batch type `LOGGED`/`UNLOGGED`/`COUNTER`.
4. Check whether the read path uses **one SELECT** or multiple SELECT/HTTP requests.
5. Compare read/write consistency and replica status.
6. Classify the error: invalid query, timeout, unavailable, LWT not applied.
7. Inspect write timestamps, TTL, tombstones, and concurrent writers.
8. Check batchlog/compaction/repair and unhealthy nodes.
9. If business logic demands multi-partition snapshots, change the **design**, not just configuration.

## 20. Practice Exercises

### Exercise 1 — Identifying Partition Scope

Given schema:

```sql
PRIMARY KEY ((order_id), line_id)
```

Batch A updates lines 1, 2, 3 of the same `order_id`; Batch B updates line 1 of `order_id=X` and line 2 of `order_id=Y`.

**Question:** Which batch belongs to a single partition?

**Answer:** A is single-partition; B is two partitions. `line_id` is only a clustering key.

### Exercise 2 — Reading Once vs. Reading Twice

A writer updates three rows in the same partition inside one batch. Reader R1 runs **one SELECT** reading the whole partition; Reader R2 runs `SELECT` for line A, pauses briefly, then runs `SELECT` for line B.

**Question:** Which reader falls under the isolation guarantee of **one partition observation**?

**Answer:** R1. R2 performs two reads at two points in time and can hold two different states without violating single-partition isolation.

### Exercise 3 — Predicting Multi-Partition LOGGED Behavior

A logged batch updates `orders_by_id` and `orders_by_customer_month` from `CREATED` to `PAID`.

**Question:** While the batch is in flight, can a reader read table 1 as `PAID` while table 2 is `CREATED`?

**Answer:** Yes. The batchlog assists eventual completion; it does not guarantee a simultaneous multi-partition snapshot.

### Exercise 4 — UNLOGGED With Mid-Flight Failure

An unlogged batch writes to 10 partitions. The coordinator loses connectivity when only some mutations have been sent/written.

**Question:** Can only a subset appear?

**Answer:** Yes. There is no batchlog ensuring all remaining mutations complete.

### Exercise 5 — Does Consistency Expand Isolation?

An application sets read/write `LOCAL_QUORUM`, still using two table-partitions. Can two SELECTs be considered isolated like a transaction?

**Answer:** No. Consistency and batch isolation are two separate dimensions.

### Exercise 6 — LWT and Versions

A row currently has `status='CREATED'`, and two requests both want to update conditionally on status.

**Task:** Write `UPDATE ... IF status='CREATED'`. Explain why a regular batch cannot block stale writers and why Spring Data `@Version` only supports the appropriate single-entity path.

### Exercise 7 — Equal Timestamps

A batch has two `UPDATE`s to the same cell, with equal timestamps, values `alpha` and `zulu`.

**Question:** Can we assume the second statement written wins?

**Answer:** No. Cassandra uses tie-breaking and LWW, not CQL line order.

### Exercise 8 — Timeouts and Retries

A client sends a two-partition LOGGED batch and times out, while the server may still complete it via the batchlog.

**Task:** Propose a retry contract with `operationId`/idempotency and primary-key reconciliation. Explain why you cannot return "rollback succeeded" solely from a timeout.

### Exercise 9 — Orders and Two Read Tables

Propose a table model so the UI always fetches both status and order lines via **one partition query** if invariants allow. If `orders_by_id` and `orders_by_customer_month` are still required, explain how to handle read-model lag, version markers, or reconciliation.

### Exercise 10 — Concurrency Experiment

Write a test with a writer running a 3-mutation batch and a reader continuously reading one partition. Why does observing no intermediate state in the test **not prove** system-wide isolation? What changes if the reader uses **two SELECTs**?

### Exercise 11 — Choosing a Write Strategy

A job imports 100,000 events into independent partitions. Should it use one giant logged batch to "make sure all succeed together"?

**Answer:** Usually no. Consider bounded async prepared writes with per-event idempotency and retries instead of an oversized multi-partition logged batch.

### Exercise 12 — Verifying Same Partition in Java

In `OrderLineCommandService`, a refactor accidentally assigns `newLine.key.orderId = otherOrderId`.

**Question:** What changes?

**Answer:** The batch becomes multi-partition. `UNLOGGED` no longer ensures eventual completion of all mutations on failure, and there is no isolation across the two partitions.

## 21. Self-Check Questions

1. **Do atomicity and isolation mean the same thing?** No. One concerns mutation completion, the other what readers observe.
2. **What is the isolation scope unit of a CQL batch?** Mutations **belonging to the same partition**.
3. **Can a single-partition batch contain multiple clustering rows?** Yes.
4. **Do two tables with the same order ID automatically share one partition?** No.
5. **What does a multi-partition LOGGED batch guarantee?** The batchlog helps eventual completion of the mutation group, not a multi-partition isolated snapshot.
6. **Does a multi-partition LOGGED batch provide SQL ACID isolation?** No.
7. **Can a multi-partition UNLOGGED batch apply only partially on error?** Yes.
8. **Can a single-partition UNLOGGED batch have atomicity/isolation?** Yes, under partition-scoped guarantees.
9. **Can a single-partition LOGGED batch be optimized like UNLOGGED?** Yes.
10. **Do two consecutive SELECTs on the same partition automatically share a snapshot?** No.
11. **Does paging state freeze a snapshot across multiple pages?** No.
12. **Does `LOCAL_QUORUM` automatically add multi-partition isolation?** No.
13. **Can a Cassandra BATCH contain a SELECT?** No.
14. **Is `@Version` optimistic locking automatically supported for Spring Data batches?** No.
15. **How does LWT differ from LOGGED batch?** LWT checks a CAS condition; LOGGED batch uses the batchlog for eventual completion.
16. **Does UPDATE statement order inside a batch decide the winner when timestamps match?** No.
17. **Does `WriteResult.wasApplied()` on a nonconditional batch confirm each row was newly inserted/modified?** No.
18. **Does a timeout definitely mean the batch was not applied?** No.
19. **Why are multi-partition logged batches usually expensive?** Batchlog overhead and fan-out across token ranges/replicas.
20. **Can one partition SELECT guarantee an entire sequence of HTTP requests shares one snapshot?** No.
21. **Is a write group spanning Cassandra and Kafka protected by a Cassandra BATCH?** No.
22. **When should you prefer async prepared writes?** When many independent mutations target different partitions.
23. **Why must you count distinct table-partitions?** Because partitions define isolation boundaries and drive fan-out/cost.
24. **If you must preserve an invariant between two financial accounts, is BATCH alone enough?** No; an appropriate transaction/workflow is required.
25. **What should a good test suite distinguish?** Final state, single-partition reads, multiple SELECTs, multi-partition writes, and failure/timeout cases.

## 22. Summary

- **Batch atomicity does not equal cross-partition isolation.** Cassandra guarantees isolation for batch mutations **within one partition**, and does not provide a simultaneous snapshot across all partitions.
- **Single-partition batches** are well suited for grouping multiple mutations of the same order/aggregate and reading back via a single partition SELECT.
- **Multi-partition LOGGED batches** use the batchlog so mutations **eventually complete**, yet readers can see partition A updated while partition B is stale during application/convergence.
- **Multi-partition UNLOGGED batches** lack a batchlog, so on error they may **write only partially**. Do not choose UNLOGGED merely because it looks faster.
- **Two SELECTs, multiple HTTP requests, or multiple pages** are not combined into a snapshot transaction by a batch.
- **Consistency level** tunes replica requirements; it **does not** alter isolation scope. **LWT/`@Version`** handle version/condition checks and cannot be replaced by a regular LOGGED batch.
- **Statement order does not establish business ordering** when mutations touch the same cell/timestamp; understand LWW, tombstones, and TTL.
- **Timeouts do not prove rollback.** Use idempotency, operation IDs, reconciliation, and proper retry design.
- When the business requires **multi-partition transactions with snapshots and strong invariants**, change the data model/transaction layer rather than just wrapping CQL mutations in a batch.

## References

1. [Apache Cassandra — CQL Data Manipulation: BATCH](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): partition isolation, LOGGED/UNLOGGED/COUNTER, timestamps, and limits compared to SQL transactions.
2. [Apache Cassandra — CQL Single File Reference](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/cql_singlefile.html): `BEGIN BATCH`, `APPLY BATCH` syntax, eventual completion, and timestamp ties.
3. [Spring Data Cassandra 4.5 — CassandraBatchOperations JavaDoc](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/CassandraBatchOperations.html): definitions of atomicity, isolation, one-shot batches, `execute`, `insert`/`update`/`delete`.
4. [Spring Data Cassandra 4.5 — CassandraOperations JavaDoc](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/CassandraOperations.html): `batchOps()`, `batchOps(BatchType)`.
5. [Spring Data Cassandra — Persisting Entities](https://docs.spring.io/spring-data/cassandra/reference/4.5/cassandra/template.html): batch operations, optimistic locking supported only for single entities.
6. [Apache Cassandra Java Driver 4.19 — Batch Statements](https://apache.github.io/cassandra-java-driver/4.19.0/core/statements/batch/): `BatchStatement`, `DefaultBatchType`, immutable statements, and prepared batches.
7. [Apache Cassandra Java Driver 4.19 — WriteType](https://apache.github.io/cassandra-java-driver/4.19.0/api/com/datastax/oss/driver/api/core/servererrors/DefaultWriteType.html): `SIMPLE`/`BATCH`/`UNLOGGED_BATCH`/`BATCH_LOG` and atomicity distinctions.
8. [Apache Cassandra Java Driver 4.19 — Consistency](https://apache.github.io/cassandra-java-driver/4.19.0/core/consistency/): read/write consistency vs. serial consistency.
9. [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/): partition keys, clustering columns, and access-pattern-driven tables.
10. [Apache Cassandra — Configuration](https://cassandra.apache.org/doc/stable/cassandra/managing/configuration/cass_yaml_file.html): batch size thresholds/guardrails.
11. [Spring Data Cassandra — Repositories](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/repositories.html): repository CRUD, mapping, and paging/visibility limits.