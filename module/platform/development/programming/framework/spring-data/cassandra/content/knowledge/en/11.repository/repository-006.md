# Reading and Writing Multiple Entities: Operation Lifecycle and Guarantee Scope

In **Spring Data Cassandra**, operations such as `saveAll(...)`, `findAllById(...)`, and `deleteAll(...)` allow processing multiple entities through a repository. Their syntax looks similar to Spring Data methods for relational databases, yet how **Apache Cassandra** executes, distributes, and acknowledges data differs substantially.

A repository call receiving 100 entities **does not automatically create a 100-row ACID transaction**. Those rows can belong to different partitions and reside on different replica sets. When a connection drops, a coordinator times out, or an application restarts mid-flight, some operations may have already succeeded before the error occurred. When reading multiple entities, never assume all rows are captured at the same point in time, returned in input order, or globally sortable.

This lesson belongs to the **Repository** chapter and focuses on three questions:

1. How does the **multi-entity read, write, and delete** lifecycle unfold in Spring Data Cassandra?
2. What do repositories and CQL **actually guarantee**, especially regarding ordering, batches, atomicity, consistency, and partial failures?
3. How should you design APIs, data models, paging, and retry handling to run safely on a distributed system?

The material applies to the repository layer, `CassandraTemplate`, and related CQL operations. Method names and execution optimizations may vary across Spring Data Cassandra / Java Driver versions; therefore, rely on **API contracts, emitted CQL, and integration tests** rather than assuming one Java call equals a transaction.

## 1. From One Entity to a Collection of Entities: The Nature Changes

Consider a multi-tenant commerce application. Each order has `tenant_id`, `order_id`, `customer_id`, `status`, and a creation timestamp.

To look up orders by ID, one candidate table:

```sql
CREATE TABLE IF NOT EXISTS orders_ks.orders_by_id (
    tenant_id uuid,
    order_id uuid,
    customer_id uuid,
    status text,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
```

Here, **`(tenant_id, order_id)` is the composite partition key**. Two orders with different IDs generally belong to two distinct logical partitions and may be mapped by Cassandra to different replica sets.

To list a customer's newest orders by month, we usually maintain another read model:

```sql
CREATE TABLE IF NOT EXISTS orders_ks.orders_by_customer_month (
    tenant_id uuid,
    customer_id uuid,
    bucket_month text,
    created_at timestamp,
    order_id uuid,
    status text,
    PRIMARY KEY (
        (tenant_id, customer_id, bucket_month),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id DESC
);
```

Multiple rows for the same customer in one month reside in the **same partition** in the second table. The two tables serve **two different read patterns** and require a data synchronization strategy if both represent the same order.

### A Single Call with Multiple Entities Can Touch Many Partitions

```mermaid
flowchart TB
    A["Service: save multiple OrderById"]
    R["Spring Data Cassandra repository"]
    D["Cassandra Java Driver"]
    P1["Partition tenant A + order 1"]
    P2["Partition tenant A + order 2"]
    P3["Partition tenant B + order 3"]
    A --> R --> D
    D --> P1
    D --> P2
    D --> P3
```

The diagram illustrates the **logical data path**; it does not assert that `saveAll` necessarily issues three separate requests, executes in parallel, or uses a CQL `BATCH`. Exact execution strategy depends on version and implementation. What is certain is that **each partition has its own placement and replica conditions**.

## 2. Identifying Multi-Entity APIs

A basic repository:

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderRepository
        extends CassandraRepository<OrderById, OrderKey> {
}
```

Common APIs in the Spring Data CRUD family:

| API | Logical Purpose | What Not to Assume |
| --- | --- | --- |
| `save(entity)` | Save one entity by key | Not "insert only"; may correspond to upsert |
| `saveAll(entities)` | Request saving the supplied entities | Not by default a transaction or a monolithic CQL batch |
| `findById(id)` | Read one entity by key | Does not lock the row for subsequent updates |
| `findAllById(ids)` | Read entities matching the given IDs | Does not guarantee input ordering or a point-in-time snapshot |
| `findAll()` | Read all entities in the repository | Not a safe large-list query or paginated by default |
| `delete(entity)` / `deleteById(id)` | Delete by entity/ID | Deletes in Cassandra can generate tombstones |
| `deleteAll(entities)` | Delete the specified entities | Does not mean simultaneous deletion of all or rollback on error |
| `deleteAll()` | Delete all entities per implementation semantics | Very risky in scope and load; do not use for arbitrary cleanup |

`deleteAllById(...)` and variants returning `List`/`Iterable` or supporting reactive types may differ across the **Spring Data interface family and version** in use. When writing real code, check the API signatures in your project dependencies.

**Distinguish the meaning of "All":** `saveAll` means *all elements of the input collection*, whereas `findAll` means *all entities in the repository*. They represent very different workloads.

## 3. Entity and Primary Key for the Repository Example

The example below uses immutable mapping to emphasize that Cassandra row identity lives in the key, independent of element position in a `List`.

```java
import java.io.Serializable;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public final class OrderKey implements Serializable {

    @PrimaryKeyColumn(
        name = "tenant_id",
        ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private final UUID tenantId;

    @PrimaryKeyColumn(
        name = "order_id",
        ordinal = 1,
        type = PrimaryKeyType.PARTITIONED
    )
    private final UUID orderId;

    @PersistenceCreator
    public OrderKey(UUID tenantId, UUID orderId) {
        this.tenantId = Objects.requireNonNull(tenantId);
        this.orderId = Objects.requireNonNull(orderId);
    }

    public UUID getTenantId() { return tenantId; }
    public UUID getOrderId() { return orderId; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof OrderKey that)) return false;
        return tenantId.equals(that.tenantId)
            && orderId.equals(that.orderId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, orderId);
    }
}
```

Entity:

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public final class OrderById {

    @PrimaryKey
    private final OrderKey key;

    @Column("customer_id")
    private final UUID customerId;

    @Column("status")
    private final String status;

    @Column("created_at")
    private final Instant createdAt;

    @PersistenceCreator
    public OrderById(
        OrderKey key,
        UUID customerId,
        String status,
        Instant createdAt
    ) {
        this.key = Objects.requireNonNull(key);
        this.customerId = Objects.requireNonNull(customerId);
        this.status = Objects.requireNonNull(status);
        this.createdAt = Objects.requireNonNull(createdAt);
    }

    public OrderKey getKey() { return key; }
    public UUID getCustomerId() { return customerId; }
    public String getStatus() { return status; }
    public Instant getCreatedAt() { return createdAt; }

    public OrderById withStatus(String newStatus) {
        return new OrderById(key, customerId, newStatus, createdAt);
    }
}
```

With immutable types, `withStatus(...)` produces a new object while preserving the primary key. Changing a Java reference **writes nothing to Cassandra** until a repository/template save operation runs. Binding constructor parameters requires appropriate parameter name metadata (e.g., compiling with `-parameters`) and schema-aligned mapping.

The illustrative classes may need entity equals/hashCode conventions, domain validation, and Spring Data configuration matching your project version. For production tables, do not enable automatic schema creation on every application startup; DDL should be managed separately.

## 4. Lifecycle of `saveAll(...)`

Example where a service needs to save three orders:

```java
List<OrderById> orders = List.of(
    new OrderById(
        new OrderKey(tenantId, orderId1),
        customerId, "NEW", createdAt1
    ),
    new OrderById(
        new OrderKey(tenantId, orderId2),
        customerId, "NEW", createdAt2
    ),
    new OrderById(
        new OrderKey(tenantId, orderId3),
        customerId, "NEW", createdAt3
    )
);

Iterable<OrderById> saved = repository.saveAll(orders);
```

This illustrates the CRUD contract. Depending on version, the return type may be more specific than `Iterable`; using the general interface avoids tying the example to one implementation.

Conceptual lifecycle:

1. **The application prepares the entity collection** and ensures each entity has a valid primary key.
2. **The repository receives the input collection**, using mapping/converters to extract corresponding columns and values.
3. **Spring Data/driver executes the write operations** according to the current implementation and request options.
4. **The coordinator processes mutations** across involved partitions/replicas under each request's consistency level.
5. **The repository returns results or throws an exception** depending on executed operations and API behavior.
6. **The application records business state**, handling retries or reconciliation when outcomes are ambiguous.

```mermaid
sequenceDiagram
    participant S as Service
    participant R as Repository
    participant D as Driver/Coordinator
    participant C as Cassandra replicas
    S->>R: saveAll(orders)
    R->>D: Write operations per implementation
    D->>C: Forward mutations to replicas
    C-->>D: Acknowledgments per CL
    D-->>R: Result or exception
    R-->>S: Result or exception
```

**What must NOT be inferred from `saveAll`:**

- No guarantee that *all entities succeed or fail together*.
- No guarantee of a single CQL `BEGIN BATCH ... APPLY BATCH`.
- No guarantee of parallel execution or input-order execution.
- No guarantee of write completion order.
- No guarantee of immediate read-after-write visibility from another DC, especially when the app uses `LOCAL_QUORUM` in each DC.
- No isolation, rollback, or conflict detection of a multi-row SQL transaction.

If the application must know how many entities actually persisted after a failure, never read an exception and assume "0 succeeded". Design **reconciliation over stable keys** and track business requests with identifiers.

### Upsert: Saving Multiple Entities Is Not Insert-Only

In Cassandra, writing with an existing primary key generally carries **upsert** semantics per operation behavior. Consequently:

```java
repository.save(new OrderById(
    existingKey, customerId, "PAID", createdAt
));
```

can update the corresponding columns on the existing row. The call does not guarantee "create if not exists, throw an error if it already exists".

To enforce `IF NOT EXISTS` or an old-state condition, you need **LWT/CAS** via an API/version-supported path, or another concurrency-control workflow.

Conditional CQL example:

```sql
INSERT INTO orders_ks.orders_by_id (
    tenant_id, order_id, customer_id, status, created_at
) VALUES (
    11111111-1111-1111-1111-111111111111,
    22222222-2222-2222-2222-222222222222,
    33333333-3333-3333-3333-333333333333,
    'NEW',
    '2026-11-25T03:00:00Z'
) IF NOT EXISTS;
```

This is **one** conditional mutation with its own scope and cost; it does not mean `saveAll` automatically turns into multiple LWTs or a single transaction spanning orders.

## 5. `findAllById(...)`: Reading Multiple Keys Without a Shared Snapshot

Example:

```java
List<OrderKey> keys = List.of(
    new OrderKey(tenantId, orderId1),
    new OrderKey(tenantId, orderId2),
    new OrderKey(tenantId, orderId3)
);

Iterable<OrderById> found = repository.findAllById(keys);
```

Accurate expectations:

- The repository retrieves entities whose IDs match the key collection.
- Non-existent keys may simply **produce no entity** in the result; missing results are not automatically a database error.
- Never assume the returned order matches the exact order of `keys`.
- Never assume all rows were read at the same logical instant.
- The method name does not guarantee a single network round trip or an optimal `IN` query.

For example, while a request reads three keys:

```text
t0: Service calls findAllById(k1, k2, k3)
t1: k1 is read with status = NEW
t2: Another service updates k2 to PAID
t3: k2 is read with status = PAID
t4: k3 is read with status = NEW
```

The result set can reflect **multiple points in time**. Cassandra does not provide multi-partition snapshot isolation through a collection CRUD call.

### Re-Mapping Results by ID When Client Ordering Is Needed

Suppose an API must return items in the input ID order. Build a map by key:

```java
Map<OrderKey, OrderById> foundByKey = new HashMap<>();

for (OrderById order : repository.findAllById(keys)) {
    foundByKey.put(order.getKey(), order);
}

List<OrderById> ordered = keys.stream()
    .map(foundByKey::get)
    .filter(Objects::nonNull)
    .toList();
```

This snippet assumes `Map`, `HashMap`, `List`, `Objects` are imported and modern Java is used. It **does not turn reads into a snapshot**; it only reorders retrieved objects by requested ID. If the API needs to distinguish missing keys, retain the key list and explicit `FOUND`/`NOT_FOUND` status instead of silently dropping them.

Do not pass a list of millions of IDs to `findAllById` expecting the system to distribute it sensibly. Chunk requests with bounds, measure latency/load, and consider a different table design if the true requirement is **listing by customer, status, or time**.

## 6. `findAll()` and Why It Should Not Serve as the Primary List API

`findAll()` looks convenient at first glance:

```java
Iterable<OrderById> allOrders = repository.findAll();
```

Yet on `orders_by_id`, there is no partition key predicate to scope it. In a multi-tenant environment with millions of records, a "read everything" operation can be prohibitively expensive or violate endpoint latency SLAs.

Distinguish clearly:

| Need | Better Approach |
| --- | --- |
| Read one order by key | `findById(key)` |
| Read a small known set of IDs | `findAllById(keys)` with clear bounds |
| View a customer's 20 newest orders in a month | `orders_by_customer_month` table and partition-key query |
| View orders by status/day | Read model keyed by status/day |
| Multi-year order totals analytics | Dedicated aggregate/analytics dataset |
| High-volume data export | Controlled export/scan pipeline with paging and rate limits |

`count()` on a large Cassandra dataset must likewise not be treated as a free O(1) count. If the UI needs frequently updated record totals, design a read model/counter/aggregation with clear accuracy and update policies.

### Partition-Scoped Queries Beat Read-All

Example:

```sql
SELECT created_at, order_id, status
FROM orders_ks.orders_by_customer_month
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND customer_id = 33333333-3333-3333-3333-333333333333
  AND bucket_month = '2026-11'
LIMIT 20;
```

Cassandra can route straight to the right partition and exploit the `created_at DESC, order_id DESC` clustering order. To load more, use paging state or a cursor designed for that exact query. `LIMIT 20` alone does not implement "page 2".

## 7. `deleteAll(entities)`: Multi-Row Deletes and Tombstones

Example deleting a specific set of orders:

```java
List<OrderById> candidates = List.of(order1, order2);

repository.deleteAll(candidates);
```

Distinguish **deleting a passed-in collection** from wiping the entire repository with the zero-argument `deleteAll()`.

In Cassandra, `DELETE` generally writes deletion markers (tombstones) so replicas converge under the distributed model. Data is not necessarily purged physically right away; compaction, repair, and grace periods govern tombstone lifecycles.

From a multi-entity delete call, never infer:

- All rows disappear immediately on every replica/DC.
- Deletes roll back atomically if one operation fails.
- Re-running deletes is always cost-free.
- Deleting a large set can run safely inside a single transaction.

For historical retention workflows, evaluate TTL or appropriate retention policies **during table design**. Note that TTL also creates expiration boundaries tied to tombstones/compaction; it is not a zero-cost way to process unbounded data.

### Concurrent Deletes and Writes Can Compete

For instance: Worker A deletes an old order while Worker B writes a new status for the same key. The outcome depends on timestamps, mutation types, retry logic, and distributed execution order. Repositories do not resolve business conflicts automatically. If data must be preserved or deleted conditionally, apply appropriate domain and technical policies.

## 8. Distinguishing `saveAll` from CQL `BATCH`

Both concepts are often loosely called "batching", but they must not be conflated:

1. **Repository bulk API:** `saveAll(entities)` represents a Java-level collection of objects to persist.
2. **CQL batch statement:** `BEGIN [UNLOGGED] BATCH ... APPLY BATCH` groups CQL mutations into a single request under Cassandra's batch mechanics.

**Calling `saveAll` is not proof that the framework emits a CQL BATCH.** Execution can vary by version/implementation. To know for sure, inspect the actual statements in integration tests or check the API/implementation of your pinned dependency version.

### Example CQL Batch Within the Same Partition

In `orders_by_customer_month`, two orders for the same customer and month share the same composite partition key. You can express a small batch:

```sql
BEGIN UNLOGGED BATCH
  INSERT INTO orders_ks.orders_by_customer_month (
      tenant_id, customer_id, bucket_month,
      created_at, order_id, status
  ) VALUES (
      11111111-1111-1111-1111-111111111111,
      33333333-3333-3333-3333-333333333333,
      '2026-11',
      '2026-11-25T03:00:00Z',
      22222222-2222-2222-2222-222222222222,
      'NEW'
  );
  INSERT INTO orders_ks.orders_by_customer_month (
      tenant_id, customer_id, bucket_month,
      created_at, order_id, status
  ) VALUES (
      11111111-1111-1111-1111-111111111111,
      33333333-3333-3333-3333-333333333333,
      '2026-11',
      '2026-11-25T03:02:00Z',
      44444444-4444-4444-4444-444444444444,
      'NEW'
  );
APPLY BATCH;
```

This is **an illustration of CQL syntax**, not a recommendation to wrap every write in a batch. A small group of mutations in the same partition behaves very differently from a giant batch spanning hundreds of partitions.

### Logged, Unlogged, and Counter Batches

| Type | Primary Goal | Considerations |
| --- | --- | --- |
| **Logged batch** | Provides a batchlog mechanism to strengthen eventual application guarantees across mutations on coordinator failure | Incurs batchlog overhead; provides no SQL transaction isolation |
| **Unlogged batch** | Groups mutations without standard batchlog coordination | Lacks multi-partition failure atomicity guarantees; still subject to size limits |
| **Counter batch** | Used for eligible counter operations | Counters have distinct semantics and limits; never mix arbitrarily with regular mutations |

Cassandra provides **atomicity in specific batch contexts**, yet that must not be interpreted as **multi-row rollback transactions in the RDBMS sense**. With a logged batch, the batchlog helps ensure mutations eventually execute once accepted by the coordinator; during failures, readers may observe intermediate states and timeouts cannot pinpoint every outcome. Batches do not provide multi-partition snapshot isolation and do not let you arbitrarily update multiple tables as an aggregate transaction.

**Performance rule:** batches are not a substitute for SQL bulk inserts. Grouping many partitions increases coordinator fan-out and network/memory overhead; oversized batches can trigger cluster warnings or rejections. Use batches only with a sound semantic justification, keep them small, and benchmark under realistic workloads.

## 9. Scope of Guarantees: Per Request, Partition, Replica, and Entity Group

To reason about multi-entity operations, always ask "**at what scope** does this guarantee hold?".

| Scope | What Can Be Stated | What Cannot Be Assumed |
| --- | --- | --- |
| **One Java object** | Constructor builds valid in-memory state if validated | Database may not have persisted it yet |
| **One entity saved by primary key** | One mutation processed by coordinator per CQL and CL | No automatic optimistic locking |
| **One partition** | Cassandra organizes data by partition and applies matching mutation/batch semantics | No automatic cross-partition transactions |
| **One request with CL** | Returns success once required replica acks for that CL are met | Every replica/DC already holds the data simultaneously |
| **An entity collection** | Framework attempts to process the passed elements | No default all-or-nothing or shared snapshot |
| **One CQL logged batch** | Batchlog/atomicity guarantees per Cassandra's batch mechanism | No SQL transaction isolation or rollback |
| **A business workflow** | Can add idempotency, outbox/queues, reconciliation, and status tracking | Not managed automatically by the framework |

Cassandra's guarantee scope aligns with actual partition keys. Two entities in the same Java `List` **do not imply** they share a partition. Conversely, two rows in the same partition or across two tables require separate evaluation of semantics and consistency strategies.

## 10. How Does Consistency Level Affect Multi-Entity Reads/Writes?

Suppose a keyspace uses `NetworkTopologyStrategy` with RF = 3 in datacenter `dc_hcm`. For requests in the local DC:

\[
\text{LOCAL\_QUORUM} = \left\lfloor \frac{3}{2} \right\rfloor + 1 = 2
\]

When writing one partition at `LOCAL_QUORUM`, the coordinator requires enough acknowledgments from local replicas per the CL rule. When reading one partition at `LOCAL_QUORUM`, it likewise requires enough responses per that rule.

**However, a batch of 100 entities can span 100 partitions.** Each partition has its own replica group and execution state. There is no "shared quorum across a 100-object List" just because the service called `saveAll` once.

| Scenario | What Can Happen |
| --- | --- |
| DC HCM has RF=3, one replica of a partition fails to respond | `LOCAL_QUORUM` can still succeed with two replicas |
| HCM has only one available replica for a partition | `LOCAL_QUORUM` request typically throws `Unavailable` or lacks acks |
| `LOCAL_QUORUM` write succeeds in HCM, immediately read in HN | DC HN may not have received the new data yet |
| Some partitions satisfy CL while others do not | Multi-entity batch may partially persist/read depending on execution and errors |
| Individual queries succeed | Does not mean all entities in a list/batch have converged at another instant |

Within a single DC, `LOCAL_QUORUM` for both reads and writes ensures overlapping replica sets per partition when RF permits. Still, Cassandra resolves conflicts by timestamp and does not automatically offer linearizable multi-row transactions. Under concurrent writes, stale reads, or cross-DC contention, application-level design remains essential.

### Choosing CL Is a Business Decision

- Notification feeds can tolerate convergence lag.
- Payment states demand stricter rules on idempotency, event ordering, and conflicting-update prevention.
- Aggregate reports can be built asynchronously instead of reading every order at the highest CL.
- Raising CL typically trades off latency/availability; it never turns multi-entity operations into a transaction.

## 11. Partial Failures and Ambiguous Outcomes After Timeouts

Consider an import job for 1,000 orders. The service sends multiple write operations and encounters a timeout near the end.

At least three states must be distinguished:

1. **Confirmed:** the system received successful responses for specific requests.
2. **Errored:** one or more requests failed; never assume all related mutations were rejected.
3. **Unknown:** a connection drop/timeout occurred after the coordinator or replicas performed part of the work; the client lacks a definitive outcome.

```mermaid
flowchart TD
    A["Request to process 1,000 entities"]
    B["Write in bounded chunks"]
    C{"Confirmed for each chunk?"}
    D["Record success"]
    E["Record error + chunk needing verification"]
    F["Reconcile reads by stable key"]
    G{"State matches requirement?"}
    H["Complete and save progress"]
    I["Safe retry / route to error handling"]
    A --> B --> C
    C -->|Yes| D --> H
    C -->|No / timeout| E --> F --> G
    G -->|Yes| H
    G -->|No| I
```

The diagram illustrates **application-level workflow design**. It does not imply that repositories persist checkpoints or provide exactly-once delivery automatically.

### Idempotency: The Prerequisite for Controlled Retries

An idempotent operation can be repeated without changing business state beyond the desired result. For example, rewriting the **same values to the same primary key** is usually easier to reason about than incrementing a counter or emitting duplicate events on every retry.

Even so, evaluate all factors:

- Is the primary key generated once and kept stable?
- Are there per-write timestamps, TTLs, or time-dependent state transitions?
- Are there external side effects/triggers that send emails, charge cards, or emit events on each run?
- Can concurrent writes from another process be overwritten by a delayed retry?
- Must multiple read-model tables be updated together?

Never rely on calling `repository.saveAll(orders)` as a duplicate-prevention mechanism. **Idempotency keys** or stable business identifiers and update guards must be defined by your system.

### Reckless Retries Can Make Things Worse

- Unbounded retries pile extra load onto an already slow cluster.
- Retrying non-idempotent requests can duplicate business actions.
- Retrying an old mutation after a newer version has landed can cause conflicts.
- Timeouts can signal disk pressure, network issues, RF/CL mismatches, hot partitions, or oversized payloads; simply raising timeouts will not fix the root cause.

Use retries with **caps, backoff, jitter, observability**, and outcome-verification steps before proceeding.

## 12. Reading/Writing Multiple Read Models of the Same Entity

A single order may appear in two tables:

- `orders_by_id`: lookup details by ID.
- `orders_by_customer_month`: browse customer lists over time.

From a business standpoint this is **one order**, yet Cassandra treats them as rows in separate tables/partitions.

```mermaid
sequenceDiagram
    participant S as OrderService
    participant A as orders_by_id
    participant B as orders_by_customer_month
    S->>A: Write PAID status
    A-->>S: Ack
    S->>B: Update read model
    Note over S,B: If an error occurs here, the two read models can temporarily diverge
    B-->>S: Ack or timeout
```

When writing to two separate tables via repositories, there is no guarantee both writes finish simultaneously or roll back together. Even with a suitable CQL logged batch, there is still no global reader isolation or SQL-style business transaction model.

Design options:

1. **Direct multi-read-model writes with reconciliation:** simple for a small number of tables, provided retries and drift monitoring exist.
2. **Write the primary model then emit events to update read models:** requires handling event delivery, idempotency, ordering, and dead-letter/replay.
3. **Co-locate in the same partition when the problem permits:** can simplify certain writes, but must originate from query patterns and cardinality—never cram everything into one massive partition.
4. **LWT/CAS for conditional state transitions:** handles conflicts within Cassandra's supported scope, yet does not replace cross-table/cross-partition orchestration.

If an application demands a single transaction updating accounts, orders, inventory, and payments with strong isolation, re-evaluate your **architecture and authoritative data store**. Cassandra repositories must not be treated like a relational ORM simply because method names look alike.

## 13. Pagination and Reading Many Entities: Choosing the Right Direction

Large datasets need paging to bound memory, network bandwidth, and cluster load.

### Querying by Access Pattern

Example fetching orders within one customer-month partition:

```sql
SELECT created_at, order_id, status
FROM orders_ks.orders_by_customer_month
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND customer_id = 33333333-3333-3333-3333-333333333333
  AND bucket_month = '2026-11'
LIMIT 20;
```

This table declares `CLUSTERING ORDER BY (created_at DESC, order_id DESC)`. Thus Cassandra reads rows in clustering order within the partition.

**`LIMIT 20` is not "page 1" in an `OFFSET`-based pagination system.** The Cassandra Java Driver supports **paging state** to resume queries; Spring Data Cassandra exposes paging APIs, `Slice`/request abstractions depending on version. When passing paging state to a frontend, bind it to the user, tenant, query, and filters, and never reuse it for a different query.

### Comparing Approaches to Reading Many Records

| Approach | Appropriate When | What to Avoid |
| --- | --- | --- |
| `findAllById(keys)` | You have a small known set of **primary keys** | Substituting for filter/time-range search |
| Partition query with page size | Displaying lists by designed customer/day/month/status | Loading an enormous partition all at once |
| `findAll()` | Small, bounded, controlled admin/test utilities | User-facing endpoints on large datasets |
| Bucket-based batch job | Processing historical data with checkpoints | Unbounded scans without progress tracking |
| Reactive streaming | Pipelines needing backpressure and item-by-item handling | Confusing reactive streams with transactions/atomicity |

Do not materialize a huge entity `List` in memory only to filter and sort in the service when the query can be modeled with an appropriate partition key and clustering order. When reading across multiple buckets, the application must coordinate and merge results in order rather than assuming Cassandra sorts globally.

## 14. Successful Reads Do Not Mean Complete Point-in-Time Data

Even when a repository returns an `Iterable` with no exception:

- `findAllById` omits non-existent IDs.
- Data may currently be updating in another DC and not yet converged in the queried DC.
- Rows may have been deleted or expired via TTL right before the client read.
- A large application batch may split into multiple requests with concurrent writes interleaving between them.
- Querying one partition at an appropriate CL still does not turn a multi-partition set into a snapshot.
- A `findAll()` result on a high-volume workload must never be used as "all orders as of a single point in time".

If business logic requires cutoff reporting, design **cutoff timestamps, event watermarks, aggregate snapshots, or dedicated pipelines** with reconciliation rather than relying on a generic repository call.

## 15. Reactive Repositories: Different Orchestration, Same Cassandra Guarantees

With **Reactive Spring Data Cassandra**, repositories can expose `Publisher`/`Flux`/`Mono` APIs instead of `Iterable` or blocking objects.

Illustrative example with the corresponding interface:

```java
import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;

public interface ReactiveOrderRepository
        extends ReactiveCassandraRepository<OrderById, OrderKey> {
}
```

A write stream:

```java
Flux<OrderById> source = Flux.fromIterable(orders);

Flux<OrderById> saved = reactiveOrderRepository.saveAll(source);
```

This snippet uses Reactor `Flux` and requires compatible reactive dependencies. Keep in mind:

- A reactive pipeline generally **does not execute** until subscribed per reactive semantics; declaring `saved` does not mean writes have occurred.
- Backpressure and concurrency must be explicitly bounded; never unleash tens of thousands of unthrottled writes.
- Stream completion reflects completion per the publisher/operation contract; it does not provide an all-or-nothing transaction.
- If the stream cancels or errors out, some operations may already have been sent to the cluster.
- Switching from a blocking repository to reactive does not change partition keys, CL, or replica convergence.

If an import must guarantee completion, track progress/checkpoints on publisher completion alongside retry and reconciliation strategies. Never abuse `.subscribe()` inside a service and immediately return HTTP success as if all mutations finished.

## 16. Controlling Batch Sizes and System Load

In Cassandra, optimizing multi-entity operations is usually a problem of **request count, concurrency level, and partition distribution** rather than cramming every write into one CQL batch.

Parameters to measure:

| Parameter | Risk if Uncontrolled |
| --- | --- |
| Entities per import chunk | Service memory, payload size, and driver/coordinator overload |
| Average payload size per mutation | A small row count can still be huge in bytes |
| Distinct partitions in a group | Fan-out and imbalance across replicas/coordinators |
| Concurrency / in-flight requests | Timeouts, growing queues, CPU/network pressure |
| Consistency level | Trade-off between latency, availability, and replica acks |
| Read-model tables written per event | Write amplification and multi-place reconciliation |
| TTL/tombstones | Compaction impact and read latency degradation |
| P95/P99 and retry counts | Signals bottlenecks or recurring failures |

### Application-Level Chunking

This is **workflow-level Java pseudocode** for high-volume imports, avoiding any implication that `saveAll` chunks automatically:

```java
for (List<OrderById> chunk : partitionIntoChunks(orders, 100)) {
    try {
        repository.saveAll(chunk);
        recordChunkCompleted(chunk);
    } catch (RuntimeException ex) {
        markChunkForReconciliation(chunk, ex);
    }
}
```

`partitionIntoChunks`, `recordChunkCompleted`, and `markChunkForReconciliation` are **undefined** domain helpers in this illustration. The value `100` is purely an example to convey the idea, **not a universal Cassandra batch size recommendation**. Chunk size, concurrency, timeouts, checkpoints, and retry policies must be measured and tuned on real data.

**Checkpoint warning:** an application-level "chunk completed" marker is only meaningful if the `saveAll` contract and progress persistence mechanism are verified. If an exception occurs, never assume every entity in the chunk failed; reconcile by key/operation ID.

## 17. Difference Between Transaction Annotations and Cassandra Guarantees

A service method may carry an annotation:

```java
@Transactional
public void importOrders(List<OrderById> orders) {
    repository.saveAll(orders);
}
```

However, **`@Transactional` does not automatically create multi-partition ACID transactions in Cassandra**. Actual effect depends on the configured transaction manager and datastore support. You cannot copy a JPA pattern and assume Cassandra supports multi-row commit/rollback like PostgreSQL.

Without a compatible transaction manager, the code may lack expected transactional behavior or fail configuration. Where other transactional or conditional operations are supported, **their exact scope and preconditions must be verified separately**.

### When Is LWT Appropriate?

**Lightweight transactions (LWT)** use Paxos/CAS to support conditional updates such as `IF NOT EXISTS` or `UPDATE ... IF status = 'NEW'` within Cassandra's supported scope and limits. LWT is more expensive than ordinary writes and is not applied by default to every element of `saveAll`.

If the requirement is "transition an order from NEW to PAID only if its current status is still NEW", you need a **conditional mutation** and must inspect the applied result. If the requirement is "either all 100 orders transition to PAID together, or none change", that is a **different requirement** and cannot be solved simply by running 100 independent LWTs in a loop.

## 18. Lifecycle of a Controllable Import Job

Design imports with explicit states:

| State | Meaning |
| --- | --- |
| `RECEIVED` | Request accepted with a stable operation/import ID |
| `VALIDATED` | Primary keys, tenant scope, and payload validated |
| `PROCESSING` | Writing in bounded chunks |
| `RECONCILING` | Errors or timeouts occurred; ambiguous keys must be verified |
| `COMPLETED` | Business completion criteria verified |
| `FAILED` | Cannot complete under policy; requires remediation or manual intervention |

Workflow outline:

1. Assign an **import ID** so replaying the request does not accidentally spawn a new business batch.
2. Validate at the boundary: no blank keys, never trust raw client tenant overrides, no unexpected duplicate IDs.
3. Split into sensible chunks, cap concurrency, and set timeouts.
4. Persist required entities/read models per plan.
5. Record confirmed chunks and ambiguous chunks after errors.
6. Reconcile ambiguous keys, perform conditional retries, and emit metrics.
7. Declare `COMPLETED` only when **business criteria** are met.

The progress tracking table may require its own query-driven design and reliability tier. If import status is stored in the same Cassandra cluster, assess how a Cassandra outage simultaneously impacts primary writes and progress tracking; depending on SLAs, a durable queue or independent progress store may be needed.

## 19. Testing: Verify Both APIs and Failure States

Unit testing a service with a mocked repository only proves the code invokes `saveAll`. It **does not prove** how Cassandra executes multiple mutations, nor does it validate consistency or schema.

### Basic Integration Test

On a test keyspace with a matching schema:

```java
OrderById one = new OrderById(
    new OrderKey(tenantId, orderId1),
    customerId, "NEW", createdAt1
);
OrderById two = new OrderById(
    new OrderKey(tenantId, orderId2),
    customerId, "NEW", createdAt2
);

repository.saveAll(List.of(one, two));

Map<OrderKey, OrderById> found = new HashMap<>();
for (OrderById order : repository.findAllById(
        List.of(one.getKey(), two.getKey()))) {
    found.put(order.getKey(), order);
}

assertEquals("NEW", found.get(one.getKey()).getStatus());
assertEquals("NEW", found.get(two.getKey()).getStatus());
```

This snippet shows only the JUnit test body, assuming imports, schema, and repository injection. For Cassandra tests, configure RF/CL appropriately for the topology; a single-node test **does not prove multi-DC fault tolerance**.

### Scenarios to Test

| Category | Scenario | Expectation to Clarify |
| --- | --- | --- |
| Multi-write | Two entities with same key but different status | Deduplication or conflict resolution rules exist |
| Multi-write | One entity missing a primary key | Validation fails before partial writes if required by domain |
| Multi-write | Mid-flight timeout | Do not assume full rollback; verify reconciliation |
| Multi-read | One ID does not exist | Return sufficient info to identify missing IDs |
| Multi-read | Requested IDs out of storage order | Do not rely on `Iterable` order |
| Multi-read | Concurrent writes during reads | Accept or handle absence of snapshot isolation |
| Multi-delete | Delete followed by immediate read | Understand CL and convergence delay |
| Paging | Multiple pages within a partition | Cursor/paging state matches query |
| Multi-DC | Read in another DC right after write | Verify cross-DC consistency expectations |
| Multiple read models | Primary table succeeds, secondary table fails | Retry/reconciliation handles read-model drift |
| High load | Varying concurrency and payload sizes | Measure latency, retries, timeouts, queuing |

If testing failure modes via fault injection or node shutdowns, run them in an **isolated test environment**, never against customer data or unapproved production environments.

### Observing Actual CQL Instead of Guessing from API Names

For your specific implementation, inspect logs/tracing/driver metrics to verify:

- How many requests/batches does `saveAll` issue?
- Do requests use prepared statements, expected CL, and expected timeouts?
- Are multiple partitions mixed into one batch?
- Which CQL queries implement `findAllById`?
- Which mutations does `deleteAll(entities)` emit?
- On error, does the application leave in-flight requests running?

Never enable logging of full sensitive payloads or bound parameters in production just to inspect framework internals. Use test datasets and controlled instrumentation.

## 20. Common Mistakes

| Misconception | Why It Is Wrong | Right Direction |
| --- | --- | --- |
| "`saveAll` is a transaction." | Bulk repository APIs do not guarantee multi-partition all-or-nothing | Design per-operation idempotency and reconciliation |
| "An exception from `saveAll` means zero records were saved." | Some mutations may have succeeded or acks were lost | Verify by key/operation ID |
| "`findAllById` returns items in input list order." | No general ordering contract for multi-ID sets | Reorder by key in the application |
| "`findAllById` reads a point-in-time snapshot." | Multiple partitions may be read alongside concurrent updates | Define explicit freshness/snapshot SLAs |
| "`findAll()` fits unbounded list APIs." | Can scan broadly and exhaust resources | Query-driven tables + paging |
| "CQL `BATCH` always speeds up writes." | Multi-partition batches can add overhead | Batch only with semantic justification and benchmarks |
| "`@Transactional` automatically rolls back all Cassandra writes." | Datastore transaction semantics differ from relational ORMs | Verify transaction manager and real semantics |
| "`LOCAL_QUORUM` guarantees every DC sees data immediately." | Quorum applies only to the local DC | Account for cross-DC replication and lag |
| "Deleting multiple entities immediately purges them physically." | Tombstones and compaction follow their own lifecycles | Retention policies, repair, and monitoring |
| "Reactive stream completion means exactly-once." | Reactive does not eliminate network errors or idempotency needs | Checkpoints, reconciliation, and subscription handling |
| "Updating one read model updates other tables automatically." | Denormalization requires explicit sync flows | Write/update each model with reconciliation |
| "Increasing batch size will fix timeouts." | Can overload coordinators and replicas further | Cap chunk sizes, concurrency, and monitor metrics |

## 21. Practical Exercises

### Exercise 1 — Multi-Key Read

`findAllById` receives three keys `[k1, k2, k3]`. Cassandra only holds `k1` and `k3`; the repository returns two entities in order `[k3, k1]`.

**Question:** Is the result necessarily wrong? What must you do if the API must respond for each ID in the exact requested order?

<details>
<summary>Suggested Answer</summary>

You cannot conclude it is wrong merely because the order differs and a missing ID is absent. Build a map keyed by primary key, then iterate the input list to assemble ordered results; for `k2`, return `NOT_FOUND` status if the API must distinguish missing IDs. Never assume a multi-key snapshot.

</details>

### Exercise 2 — Partial Write

A service receives 100 orders, calls `saveAll`, and hits a timeout. Re-checking shows 60 orders present and 40 absent on the first read.

**Question:** Can you declare the 40 orders were definitely never written?

<details>
<summary>Suggested Answer</summary>

No. Timeouts/network failures and replica consistency leave outcomes ambiguous. You must consider CL, read timing, IDs, written payloads, convergence lag, and in-flight operations. Perform bounded reconciliation and workflow-governed idempotent retries rather than unconditionally replaying everything.

</details>

### Exercise 3 — Choosing CQL Batch

A batch contains 500 mutations spread across 500 partitions. A developer proposes wrapping them in `BEGIN LOGGED BATCH` to "increase throughput".

**Question:** Should this be accepted by default?

<details>
<summary>Suggested Answer</summary>

No. Large multi-partition batches incur coordinator overhead/fan-out and can trigger warnings or overload. Identify a genuine **semantic reason** requiring a batch, keep sizes small, benchmark latency, and evaluate bounded parallel individual writes instead. Logged batches do not become SQL transactions and do not automatically improve throughput.

</details>

### Exercise 4 — Syncing Two Read Tables

An order is updated to `PAID` in `orders_by_id`, but the service crashes before updating `orders_by_customer_month`. The detail screen and list screen display two different statuses.

**Question:** What is the design flaw and how should it be handled?

<details>
<summary>Suggested Answer</summary>

This is read-model divergence caused by two independent writes. Design event-driven synchronization/retries/reconciliation with idempotency, define the authoritative source table/model, and establish acceptable lag bounds. Never assume two `repository.save` calls automatically form a single transaction.

</details>

### Exercise 5 — Calculating LOCAL_QUORUM

A keyspace has RF = 3 in `dc_hcm`. The application executes multiple writes with `LOCAL_QUORUM`.

**Question:** At least how many local replicas must acknowledge each partition, and does that mean the entire 100-entity collection is atomic?

<details>
<summary>Suggested Answer</summary>

`LOCAL_QUORUM = floor(3/2) + 1 = 2` replicas for **each individual partition** targeted by the request. It does not make the 100-entity collection atomic; distinct partitions have independent execution states, and timeouts can leave a subset ambiguous.

</details>

### Exercise 6 — Choosing the Right Read API

The UI wants a customer's 20 latest orders in a month plus a "Load more" button.

**Question:** Should you use `findAll()`, `findAllById(...)`, or a partition-scoped query on `orders_by_customer_month`?

<details>
<summary>Suggested Answer</summary>

Use a query supplying the full partition key on `orders_by_customer_month`, leveraging clustering order and paging state/cursors. `findAll()` risks wide scans, while `findAllById` fits a small known set of IDs rather than a dynamic time-ordered list.

</details>

## 22. Pre-Production Checklist for Multi-Entity Operations

- [ ] Distinguished `saveAll`/`findAllById`/`deleteAll(entities)` from zero-argument `findAll()`/`deleteAll()`.
- [ ] Identified each entity's primary key and whether **entities share or span partitions**.
- [ ] Verified actual emitted CQL and behavior for the Spring Data Cassandra version in use.
- [ ] Avoided assuming `saveAll` is a transaction, a CQL batch, or a single network request.
- [ ] Designed idempotent retries or reconciliation for partial failures and timeouts.
- [ ] Defined missing-ID handling and output ordering rules for `findAllById`.
- [ ] Understood there is no multi-partition snapshot without dedicated design.
- [ ] Selected CL aligned with RF, local DC, consistency needs, and availability targets.
- [ ] Understood when LWT/CAS is required for conditional state transitions.
- [ ] Avoided using `@Transactional` to assume multi-partition Cassandra ACID behavior.
- [ ] Used query-driven tables and paging for large lists, avoiding unbounded `findAll()`.
- [ ] Defined how multiple read models are synchronized and reconciled.
- [ ] Bounded chunk size, concurrency, payload size, timeouts, and retry counts.
- [ ] Accounted for deletes, TTLs, tombstones, and retention policies.
- [ ] For reactive flows, accounted for subscription, cancellation, completion, and backpressure.
- [ ] Added integration tests covering ordering, missing IDs, retries, partial writes, and representative load.
- [ ] Added observability: request counts, timeouts, unavailable errors, P95/P99, queue depth, batch warnings, and reconciliation failure rates.

**Key Takeaway:** Repositories **express** multi-entity operations, whereas Apache Cassandra **executes** mutations and queries according to partitions, replicas, CQL, and consistency levels. `saveAll` is a convenient call that does not guarantee all-or-nothing atomicity; `findAllById` reads a set of keys without providing a shared snapshot; `deleteAll` requires understanding tombstones and partial failures. When building distributed Spring Data Cassandra systems, model data around queries, keep keys stable, bound load, monitor operations, and design retry/reconciliation mechanisms for ambiguous outcomes.
