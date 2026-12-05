# INSERT, UPDATE, and DELETE Queries with Cassandra Semantics

## 1. Why Must Write `@Query` Methods Be Understood Differently from Relational SQL?

In **Spring Data Cassandra**, a repository can declare explicit CQL with `@Query` for `SELECT` and data-modification statements. `INSERT`, `UPDATE`, and `DELETE` look familiar to SQL developers, yet **Apache Cassandra does not execute them with full relational database semantics**:

- `INSERT` typically behaves as an **upsert**: it writes by known primary key without raising an error by default when the key already exists.
- `UPDATE` also typically behaves as an **upsert**: it updates the specified columns and can create a row if the key does not exist yet.
- `DELETE` writes a deletion marker (*tombstone*) so replicas converge on the deleted state; it does not immediately erase physical bytes across every node.
- Every statement must obey the **partition key, clustering columns, and supported CQL restrictions**; you cannot arbitrarily run `UPDATE ... WHERE status = ...` or `DELETE ... WHERE total_amount > ...`.
- Standard writes do not enforce "update only if still in the old state" or "insert only if absent." To enforce concurrency conditions, Cassandra provides **lightweight transactions (LWT)** where appropriate.
- Writing to one table does not automatically update other denormalized tables. Consistency levels and `@Query` do not replace synchronization across multiple read models.

`@Query` helps **express CQL statements at the repository layer**, while write correctness and distributed performance are governed by schema, keys, consistency, retries, and business rules.

```mermaid
flowchart TD
    A["Application service"] --> B["Repository interface"]
    B --> C["@Modifying + @Query CQL"]
    C --> D["Spring Data Cassandra"]
    D --> E["Java Driver / CqlSession"]
    E --> F["Cassandra replicas"]
    A --> G["Business rules<br/>idempotency, retry, multiple read models"]
```

In this lesson, `@Query` declares **explicit CQL**, while `@Modifying` marks methods executing **non-SELECT** operations. Import the exact annotations from Spring Data Cassandra and check support in your Spring Data version rather than copying JPA or Spring Data JDBC annotations.

## 2. Preparing the Schema Around Application Access Paths

Suppose an order management API needs direct lookups by `orderId` as well as updates to status, notes, and selected attributes:

```sql
-- Single-node local example; do not use this replication setting in production.
CREATE KEYSPACE IF NOT EXISTS shop_demo
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS shop_demo.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    created_at timestamp,
    status text,
    total_amount decimal,
    note text,
    tags set<text>,
    attributes map<text, text>
);
```

Here, `order_id` is the **entire primary key** and also the partition key. Thus, writes and deletes targeting a single order can locate the row directly with `WHERE order_id = ?`.

For a screen listing a customer's orders on a given day, a second read table may be needed:

```sql
CREATE TABLE IF NOT EXISTS shop_demo.orders_by_customer_day (
    customer_id uuid,
    day_bucket date,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY ((customer_id, day_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

In the second table, the partition key is `(customer_id, day_bucket)` and the two clustering columns are `(created_at, order_id)`. Updating a specific row requires the **full key**; if a service knows only `order_id`, it cannot update the row in the second table without the remaining key values.

> **Note:** `SimpleStrategy` with replication factor 1 is for local labs only. Multi-node/multi-datacenter clusters require a topology-aware replication strategy, typically `NetworkTopologyStrategy`. Replication strategy is not controlled by `@Query`.

## 3. `@Query` and `@Modifying` in Spring Data Cassandra

### 3.1. Sample Entity and Repository

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderById {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("customer_id")
    private UUID customerId;

    @Column("created_at")
    private Instant createdAt;

    @Column("status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    @Column("note")
    private String note;

    @Column("tags")
    private Set<String> tags;

    @Column("attributes")
    private Map<String, String> attributes;

    protected OrderById() {
    }

    // Add constructor, getters/setters, or constructor mapping
    // suitable for your Spring Data Cassandra version.
}
```

A repository declaring **both default CRUD and explicit CQL**:

```java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Modifying;
import org.springframework.data.cassandra.repository.Query;

public interface OrderByIdRepository
        extends CassandraRepository<OrderById, UUID> {

    @Modifying
    @Query("""
        INSERT INTO orders_by_id
            (order_id, customer_id, status, total_amount)
        VALUES (?0, ?1, ?2, ?3)
        """)
    void insertExplicit(UUID orderId, UUID customerId,
                        String status, BigDecimal amount);

    @Modifying
    @Query("""
        UPDATE orders_by_id
        SET status = ?1
        WHERE order_id = ?0
        """)
    void setStatus(UUID orderId, String status);

    @Modifying
    @Query("DELETE FROM orders_by_id WHERE order_id = ?0")
    void deleteExplicit(UUID orderId);

    @Modifying
    @Query("DELETE note FROM orders_by_id WHERE order_id = ?0")
    void clearNote(UUID orderId);
}
```

Key characteristics:

1. `@Query` contains **fixed CQL** with positional parameters `?0`, `?1`, ...; Spring Data binds the method arguments.
2. `@Modifying` indicates a **data-modifying** method rather than an entity-returning `SELECT` query.
3. A `void` return type is a straightforward choice for ordinary writes when you only need to submit the request **without returning row contents**.
4. Names such as `orders_by_id`, `order_id`, and `status` in CQL are **real CQL table/column names**, not Java field names.
5. These write operations **do not create schemas**, open cross-table ACID transactions, or automatically validate business preconditions.

For plain `INSERT`/`DELETE` operations, `repository.save(entity)` or `repository.deleteById(id)` can be simpler. `@Query` is useful when you need to express explicit CQL syntax, a partial write, or a specialized write path not captured by default CRUD methods.

### 3.2. Return-Type Boundaries

In Cassandra, an unconditional write does not return a modified row count like JDBC's `UPDATE` count. A row may not have existed before the `UPDATE`, yet the statement succeeds and creates the new cell values.

Never write business logic assuming:

```text
rowsUpdated == 1  => order existed previously
rowsUpdated == 0  => order did not exist
```

That is not CQL's default contract. If you need to know **whether a condition applied**, use LWT syntax and inspect `[applied]` via an API with an explicit contract, such as `CqlSession`.

### 3.3. Why Parameter Binding Matters

Never concatenate HTTP request data into a CQL string:

```java
// Design flaw: do not embed user input into CQL.
String cql = "UPDATE orders_by_id SET status = '" + status
    + "' WHERE order_id = " + orderId;
```

Beyond injection risks and escaping bugs, varying inline literals multiply **distinct query shapes**, increasing statement preparation and cache pressure. Use `@Query` with fixed bind markers so Spring Data converts Java types properly to CQL types.

Bind markers replace **values**, not table/column names or arbitrary `SET` syntax. For client-requested column names, maintain an allowlist of updatable fields rather than concatenating field names.

## 4. `INSERT`: Adding a Row or Upserting?

### 4.1. Initial Write

Example CQL:

```sql
INSERT INTO shop_demo.orders_by_id
    (order_id, customer_id, created_at, status, total_amount)
VALUES (
    11111111-1111-4111-8111-111111111111,
    22222222-2222-4222-8222-222222222222,
    '2026-11-25T08:00:00Z',
    'PENDING',
    199000.00
);
```

For a new row, `INSERT` writes the specified columns. Cassandra **requires the full primary key**; `orders_by_id` needs only `order_id`, while tables with composite keys require all key columns.

### 4.2. Writing the Same Key: No Default Duplicate-Key Exception

If you execute next:

```sql
INSERT INTO shop_demo.orders_by_id (order_id, status)
VALUES (11111111-1111-4111-8111-111111111111, 'PAID');
```

This is an **upsert on the same key**. `status` is newly written and becomes `PAID` under Cassandra's conflict resolution rules; columns **omitted** from the `INSERT` are not wiped out just because they were absent from the statement.

This differs from relational SQL databases, where a duplicate primary-key `INSERT` usually fails. It also differs from a full-row `REPLACE`. Do not put words like "createNew" in a method/service name and assume the repository enforces uniqueness.

### 4.3. When Do You Need `INSERT ... IF NOT EXISTS`?

If business rules require that an ID be **created only once**, Cassandra supports a conditional insert:

```sql
INSERT INTO shop_demo.orders_by_id
    (order_id, customer_id, status)
VALUES (
    11111111-1111-4111-8111-111111111111,
    22222222-2222-4222-8222-222222222222,
    'PENDING'
)
IF NOT EXISTS;
```

`IF NOT EXISTS` executes a **lightweight transaction (LWT)** to coordinate the check across replicas. It carries different latency and cost characteristics from normal writes.

`@Modifying @Query` is not the most convenient default for observing full LWT results: how Spring Data handles return types varies by version and must be verified. If your use case branches on `[applied]`, use a CQL execution path with a clear return contract, such as `CqlSession` or a matching template API.

### 4.4. Generating Keys Before Writing for Safer Retries

```java
UUID orderId = UUID.randomUUID();

// Reuse the same orderId when retrying the same business request.
repository.insertExplicit(
    orderId, customerId, "PENDING", new BigDecimal("199000.00")
);
```

If you generate a **new UUID on every retry after a timeout**, the system can accidentally create two orders from a single user action. Define a stable ID or idempotency key at the service layer instead of relying on `@Query` alone.

## 5. `UPDATE`: Column Assignment, Partial Updates, and Upsert

### 5.1. Only Specified Columns Are Updated

Example:

```sql
UPDATE shop_demo.orders_by_id
SET status = 'SHIPPED',
    note = 'Handed over to carrier'
WHERE order_id = 11111111-1111-4111-8111-111111111111;
```

Both `status` and `note` are written. Other columns are not touched simply because they are absent from `SET`. That is why a partial `UPDATE` often suits HTTP `PATCH` better than loading a partial entity and calling `save`.

In the sample repository:

```java
repository.setStatus(orderId, "SHIPPED");
```

The system knows the exact lookup path by `order_id`; it never needs to search all orders by a non-key column.

### 5.2. `UPDATE` Usually Does Not Require the Row to Exist

A statement like:

```sql
UPDATE shop_demo.orders_by_id
SET status = 'PAID'
WHERE order_id = 33333333-3333-4333-8333-333333333333;
```

can create a row carrying `order_id` and `status`, even if no `INSERT` ever ran for that ID. Columns like `customer_id` or `total_amount` will remain absent. Therefore, distinguish clearly between:

- **Allowed upsert:** e.g., recording final state from an authoritative event stream.
- **Modify-existing only:** requires conditional checks or a source of truth to prevent orphan rows.

Reading first and then issuing `UPDATE` **does not eliminate race conditions**: another request can still modify or delete the row in between.

### 5.3. You Cannot `UPDATE` a Primary Key

For `orders_by_id`, you cannot run:

```sql
-- Invalid: order_id is a primary key.
UPDATE shop_demo.orders_by_id
SET order_id = 44444444-4444-4444-8444-444444444444
WHERE order_id = 11111111-1111-4111-8111-111111111111;
```

To change a key, you must insert a row under the new key, migrate related data, and clean up the old row. In `orders_by_customer_day`, changing `day_bucket`, `created_at`, or `order_id` in the key likewise changes storage placement, not a regular `SET`.

### 5.4. `UPDATE ... IF`: Conditional State Transitions

If an order may transition from `PENDING` to `PAID` only while its current status is `PENDING`:

```sql
UPDATE shop_demo.orders_by_id
SET status = 'PAID'
WHERE order_id = 11111111-1111-4111-8111-111111111111
IF status = 'PENDING';
```

Cassandra returns `[applied]`. If the condition evaluates to false, do not treat it as a connection failure; treat it as a business outcome to handle. When existence checks are needed, CQL also supports `IF EXISTS` on appropriate mutations.

Example executing a conditional write via the Java Driver:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import org.springframework.stereotype.Repository;

@Repository
public class OrderConditionalWriter {

    private final CqlSession session;
    private final PreparedStatement markPaid;

    public OrderConditionalWriter(CqlSession session) {
        this.session = session;
        this.markPaid = session.prepare("""
            UPDATE shop_demo.orders_by_id
            SET status = ?
            WHERE order_id = ?
            IF status = ?
            """);
    }

    public boolean markPaidIfPending(UUID orderId) {
        return session.execute(
            markPaid.bind("PAID", orderId, "PENDING")
        ).wasApplied();
    }
}
```

`ResultSet.wasApplied()` is the Java Driver's way to check whether a conditional operation succeeded. The snippet assumes the application injects a Spring-managed **shared session**; never construct a new `CqlSession` per request. LWT does not provide arbitrary ACID transactions across multiple denormalized tables.

## 6. `DELETE`: Row Deletion, Column Deletion, and Tombstones

### 6.1. Deleting One Row by Full Key

```sql
DELETE FROM shop_demo.orders_by_id
WHERE order_id = 11111111-1111-4111-8111-111111111111;
```

In the repository:

```java
repository.deleteExplicit(orderId);
```

The statement must scope the delete using keys supported by Cassandra. You cannot expect `DELETE FROM orders_by_id WHERE status = 'CANCELLED'` to work natively just because a `status` column exists.

### 6.2. Deleting a Single Column Instead of the Entire Row

```sql
DELETE note
FROM shop_demo.orders_by_id
WHERE order_id = 11111111-1111-4111-8111-111111111111;
```

Other columns such as `status` and `total_amount` remain intact. Unlike `DELETE FROM table`, this targets only `note`. When an API only needs to clear a note, never delete and recreate the entire order.

### 6.3. Tombstones and Distributed Behavior

Cassandra uses **tombstones** to represent deletions across a distributed cluster. Tombstones tell replicas that data was deleted, preventing stale values from resurrecting when an out-of-sync replica rejoins.

Consequences:

- A successful `DELETE` response **does not mean** data bytes were immediately reclaimed from disk on all replicas.
- Tombstones are purged according to compaction lifecycles and data-safety rules.
- Frequent row/column deletions can increase read and compaction overhead and raise tail latency, especially on large partitions.
- Plan repair, retention, and `gc_grace_seconds`/version-appropriate mechanisms carefully; never slash tombstone grace windows recklessly just to "delete faster."
- When deleting for security or compliance, account for replicas, backups, reclamation timelines, and downstream systems rather than relying on a single `DELETE` statement.

### 6.4. Deleting a Row, a Column, or an Entire Partition?

For `orders_by_customer_day`:

```sql
-- Delete one row by full primary key.
DELETE FROM shop_demo.orders_by_customer_day
WHERE customer_id = 22222222-2222-4222-8222-222222222222
  AND day_bucket = '2026-11-25'
  AND created_at = '2026-11-25T08:00:00Z'
  AND order_id = 11111111-1111-4111-8111-111111111111;

-- Delete the entire partition for a customer on this day.
DELETE FROM shop_demo.orders_by_customer_day
WHERE customer_id = 22222222-2222-4222-8222-222222222222
  AND day_bucket = '2026-11-25';
```

These two CQL statements differ **dramatically in blast radius**. The first deletes one row; the second deletes **every row in the partition**. Never hide this distinction behind a vague repository method name like `deleteOrders(...)`. On large datasets, partition-wide deletes require careful review of tombstones, retention, and permissions.

## 7. Counters, Collections, and TTL: `@Query` Must Respect Column Types

### 7.1. Counters Are Additions/Subtractions, Not Standard `SET`

```sql
CREATE TABLE IF NOT EXISTS shop_demo.order_metrics_by_id (
    order_id uuid PRIMARY KEY,
    view_count counter
);

UPDATE shop_demo.order_metrics_by_id
SET view_count = view_count + 1
WHERE order_id = 11111111-1111-4111-8111-111111111111;
```

**Do not mix counter columns with regular non-primary-key columns** in the same table. Counters are incremented or decremented rather than assigned directly like `SET view_count = 100`. Counters also do not support TTLs or LWT conditions like regular columns.

Incrementing `view_count + 1` is **not idempotent**: if the server applies the update but the response is lost, a retry adds another increment. Even when declared via `@Modifying @Query`, counter semantics remain non-idempotent and require a matching retry policy.

### 7.2. Sets and Maps Allow Partial Updates

With `tags set<text>` and `attributes map<text,text>` in `orders_by_id`:

```sql
-- Add tag.
UPDATE shop_demo.orders_by_id
SET tags = tags + {'vip'}
WHERE order_id = 11111111-1111-4111-8111-111111111111;

-- Remove tag from set.
UPDATE shop_demo.orders_by_id
SET tags = tags - {'old'}
WHERE order_id = 11111111-1111-4111-8111-111111111111;

-- Set a single map entry.
UPDATE shop_demo.orders_by_id
SET attributes['channel'] = 'mobile'
WHERE order_id = 11111111-1111-4111-8111-111111111111;

-- Delete a single map entry.
DELETE attributes['channel'] FROM shop_demo.orders_by_id
WHERE order_id = 11111111-1111-4111-8111-111111111111;
```

These collections are **non-frozen**, allowing partial element operations in CQL. For `frozen<map<...>>` or other frozen types, treat the value as an atomic unit according to frozen-type rules; do not assume entry-level updates work as above.

Adding/removing items in very large collections can generate many tombstones and unpredictable read/write costs. Do not store unbounded append-only history in a `list` or `set`; a dedicated table with an appropriate partition key and clustering columns is usually far better.

When specialized collection syntax needs fine-grained binding or request options, `CqlSession` and prepared statements can be clearer than cramming everything into a repository method. Do not assume `@Query` removes any CQL constraints.

### 7.3. TTL on Updated Values

```sql
UPDATE shop_demo.orders_by_id
USING TTL 3600
SET note = 'Temporary note'
WHERE order_id = 11111111-1111-4111-8111-111111111111;
```

The value of `note` is written with a TTL of roughly one hour. That setting **does not expire all other columns of the row after one hour**. Cell-level TTLs must be coordinated with retention, tombstones, and read expectations. Never apply TTL to counter columns.

In supported CQL statements, TTL can be bound via a marker to keep the query shape fixed, but the application must **bound valid TTL values** instead of accepting arbitrary inputs from clients.

## 8. Timestamps, Last-Write-Wins, and Idempotency

Cassandra resolves many concurrent writes using cell **timestamps** and conflict-resolution rules. This is not the same as guaranteeing "whichever HTTP request arrived first always wins."

Suppose two workers update `status` concurrently:

```text
Worker A: status = PAID
Worker B: status = CANCELLED
```

Without explicit business conditions, the final value depends on write timestamps and conflict rules—not controller log order. Setting `LOCAL_QUORUM` also **does not replace** state-transition control.

### 8.1. Do Not Set Write Timestamps Arbitrarily

CQL offers `USING TIMESTAMP` for supported mutations, but manual timestamps can produce hard-to-diagnose states—especially with multiple writers, clock skew, or retries. A write carrying an older timestamp than an existing cell will not become the visible value.

Never use artificial timestamps as a trick to "force an update to win" in critical workflows without understanding write rules and tombstone retention. LWTs and special operations also impose restrictions on explicit timestamps.

### 8.2. Retry Comparison Table

| Operation | Safe to Blindly Retry? | What to Consider |
| --- | --- | --- |
| Setting `status = 'PAID'` by fixed key | Idempotent for the **target value**, yet does not guarantee business ordering | TTLs, timestamps, concurrency, other read models |
| `INSERT` with same ID and same data | Repeatable upsert effect | ID generation rules, write timestamps, dependencies |
| `INSERT` generating a new UUID per retry | **No** | Can create duplicate business rows |
| `counter = counter + 1` | **No** | Can double-count |
| Appending to a `list` | **Not by default** | Can append duplicate elements |
| `DELETE` by fixed key | Repeatable for deletion intent | Replica sync, timestamps, business impact |
| LWT `IF status = ...` | Must handle condition outcome and timeouts | Never equate a timeout with `applied=false` |

A client-side timeout does not prove the server **did not write**. Critical workflows need idempotency keys, stable primary keys, retry budgets, and reconciliation jobs.

## 9. Updating Multiple Query-Driven Tables: Service Orchestration

Suppose an order lives in two tables:

- `orders_by_id` for lookup by ID.
- `orders_by_customer_day` for listing a customer's newest orders.

Changing status `PENDING → PAID` may require writing **both tables**:

```text
OrderStatusService
  1. Validate permissions and allowed state transition
  2. Resolve orderId, customerId, dayBucket, createdAt
  3. Write status to the source of truth using conditional rules
  4. Propagate status to the orders_by_customer_day read model
  5. Track/retry/reconcile if propagation fails
  6. Return result with a clear data-freshness contract
```

You cannot update the second table with `order_id` alone if its primary key also includes `customer_id`, `day_bucket`, and `created_at`. You must have the full key or a lookup/metadata source.

### Do `@Transactional` and Batches Turn Two Writes into ACID?

Do not assume adding `@Transactional` to a service creates a relational **ACID transaction across two Cassandra tables**. Cassandra does not provide JPA/RDBMS transaction semantics; transaction managers, batches, and LWTs each have distinct scopes and limits.

A logged batch provides batch-level atomicity under Cassandra semantics, but offers no relational isolation and is not a general-purpose speedup across partitions. Large multi-partition batches overload coordinators. Understand business requirements and design for idempotency and eventual consistency rather than wrapping multiple `@Query` calls in one method.

## 10. Choosing Repository `@Query`, `CassandraTemplate`, or `CqlSession`

| Need | Usually Suitable Tool | Reason |
| --- | --- | --- |
| `findById`, `save`, `deleteById` by single key | `CassandraRepository` | Built-in CRUD reusing entity mapping |
| Setting a few columns by primary key | `@Modifying @Query` or `CassandraTemplate.update(Query, Update, ...)` | Clearly expresses partial updates |
| Keyed queries with explicit CQL | `@Query` on repository | Keeps read/write paths close to entity interface |
| Complex collection/counter/TTL mutations | `CqlSession`/`CqlTemplate` when repository DSL falls short | Full control over CQL, binding, and options |
| LWT needing `[applied]` for business decisions | `CqlSession` or API with explicit conditional result contract | Avoids guessing from a `void` return type |
| Multi-table coordination and retries | Application service + persistence adapters | Cross-table orchestration does not belong in a single repository |

**No tool lets CQL bypass partition key constraints.** When a table is poorly modeled for a query, swapping `@Query` for raw driver calls will not fix fan-out, hot partitions, or `ALLOW FILTERING`.

Also, Spring Data repositories are framework-generated proxies; inject them via constructors rather than instantiating interfaces or creating a `CqlSession` per HTTP request.

## 11. Common Mistakes When Writing DML `@Query` Methods

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Modifying `@Query` without version-appropriate modifying marker | Infrastructure may handle the query type improperly | Add Spring Data Cassandra `@Modifying` and integration tests |
| Naming a method `insert...` and assuming duplicate IDs fail | Cassandra upserts | Use LWT `IF NOT EXISTS` when uniqueness is truly needed |
| `UPDATE` on a nonexistent ID | Can create sparse rows missing other columns | Decide between upsert vs. existing-row-only policy |
| `WHERE status = ?` on table keyed by `order_id` | Query violates CQL rules | Design a table for that access path or supply the right key |
| Trying to change `order_id` with `SET` | Primary keys cannot be modified that way | Perform controlled migration/copy-and-delete |
| `DELETE` missing clustering keys unintentionally | Can delete an entire partition | Review `WHERE` and distinguish row vs. partition deletes |
| Assuming `DELETE` immediately frees bytes | Tombstones remain until compaction | Manage compaction, repair, and retention properly |
| Auto-retrying counter increments | Double-counting | Classify as non-idempotent and design deduplication |
| Replacing an entire `set` just to add one tag | Risk of dropping concurrent updates | Use element-level collection operations |
| Ignoring `[applied]` after an LWT | May report success when the condition failed | Return conditional status from a supporting API |
| Writing only the lookup table assuming read models sync themselves | Inconsistent API views across screens | Sync/reconcile in the service layer |
| Building CQL strings with HTTP input | Injection, escaping bugs, query-shape explosion | Bind parameters and allowlist identifiers |
| Raising consistency/timeouts to fix missing-key queries | Load and latency remain high | Fix schema, bound partitions, and measure performance |

## 12. Integration Testing All Three Statement Types

Unit tests can verify that a service calls the right repository method, yet **cannot prove CQL validity or how Cassandra handles tombstones and LWTs**. To test `@Modifying @Query` operations reliably, run against a test Cassandra instance with the real schema.

### 12.1. Testing `INSERT` and Upserts

1. Create table `shop_demo.orders_by_id`.
2. Call `repository.insertExplicit(...)` with a fixed UUID.
3. Read back with `findById` and assert field values.
4. Call again with the same `orderId` and a different `status`; verify no second row is created with the same primary key.
5. Check that columns **omitted from the second `INSERT`** are preserved under Cassandra's cell-update semantics.
6. Test `INSERT ... IF NOT EXISTS` via the driver and verify `wasApplied()` returns `false` when the row already exists.

### 12.2. Testing `UPDATE` and Conditional Writes

1. Seed a row with `status = PENDING`.
2. Call `repository.setStatus(orderId, "PAID")` and read back the updated status.
3. Call `UPDATE` on a nonexistent ID; observe upsert behavior and confirm whether it fits the use case.
4. For conditional updates, run `IF status = 'PENDING'` once (succeeds), then run again with the same condition (`[applied] = false`).
5. Run two concurrent writers attempting state transitions to verify the business condition.
6. Test nulls, TTLs, and timestamp overrides if the application uses those options.

### 12.3. Testing `DELETE` and Key Scope

1. Seed two rows in the same partition in `orders_by_customer_day`.
2. Delete **one row** using the full primary key and confirm the remaining row is still readable.
3. Delete **an entire partition** using only the partition key and confirm all rows in that partition are hidden.
4. Delete only `note` in `orders_by_id` and confirm `status` stays intact.
5. Observe concurrent write/delete interactions, consistency, and tombstones in your test environment.

### 12.4. Operational Metrics to Track

| Metric | Purpose |
| --- | --- |
| p50/p95/p99 latency for `INSERT`/`UPDATE`/`DELETE` | Track tail latency |
| Timeouts and retries by operation type | Separate transient failures from double-write risks |
| LWT `[applied]` true/false counts | Monitor business conflicts and contention rates |
| Partitions/rows deleted per request | Detect overly broad deletions |
| Tombstones and compaction pressure | Spot delete/TTL overhead |
| Hot partitions, write throughput, and replica lag | Catch uneven load distribution |
| Drift across read-model tables | Track denormalized data synchronization |

Never log full order payloads, secrets, or CQL with interpolated sensitive data. Log query family names and request/correlation IDs in dedicated tracing/logging systems.

## 13. Hands-on Exercises

**Exercise 1 — `INSERT` vs. SQL INSERT:** Create `orders_by_id` and insert twice with the same `order_id` and different `status` values. Predict the final row and explain why no duplicate-key error occurs by default. Write an `IF NOT EXISTS` statement when creation must happen only once.

**Exercise 2 — Repository DML:** Write three Spring Data Cassandra repository methods for `INSERT`, `UPDATE status`, and `DELETE note` using `@Modifying @Query`. Choose Java parameter types and explain why `?0`, `?1` bind markers are used.

**Exercise 3 — Partial Update and Upsert:** An order has `status`, `note`, and `total_amount`. An API only edits `note`. Compare `@Query("UPDATE ... SET note = ? ...")` against creating a sparse entity and calling `save`; test both an existing ID and a nonexistent ID.

**Exercise 4 — State Transition:** Allow only `PENDING -> PAID`, blocking transitions from `CANCELLED`. Write CQL with `IF status = 'PENDING'`, check `wasApplied()`, and show how the service returns a business error instead of treating `false` as a database failure.

**Exercise 5 — Composite-Key `DELETE`:** On `orders_by_customer_day`, distinguish CQL deleting a single row with `(customer_id, day_bucket, created_at, order_id)` from CQL specifying only `(customer_id, day_bucket)`. Which one deletes all of a customer's orders for a day?

**Exercise 6 — Counters and Retries:** Create a separate counter table to track view counts. Why is `SET view_count = view_count + 1` unsafe to auto-retry after a timeout? Propose an event-ID-based counting approach if duplicates must be avoided.

**Exercise 7 — Multiple Read Models:** Update an order's `status` in both `orders_by_id` and `orders_by_customer_day`; describe write ordering, idempotency, partial-failure handling, and reconciliation. Why do two `@Query` calls in a service not automatically form a relational transaction?

### Self-Check Questions

1. Why does `@Query("INSERT ...")` not guarantee the row did not already exist?
2. Does `@Modifying` provide LWT conditions or ACID transactions?
3. How does `UPDATE ... SET` differ from saving a full entity?
4. Why can an `UPDATE` on a nonexistent ID create a row?
5. How broad can the blast radius be if a `DELETE` omits clustering columns?
6. What purpose do tombstones serve across distributed replicas?
7. When do you need `IF NOT EXISTS` or `IF status = ...`?
8. Why should you not infer `[applied]` from a `void` method's return behavior?
9. What retry risks apply to counter increments and collection appends?
10. Does consistency level replace synchronizing two denormalized tables?

## Conclusion

With **Spring Data Cassandra**, `@Query` lets you write explicit `INSERT`, `UPDATE`, and `DELETE` CQL, while `@Modifying` lets the repository infrastructure recognize write operations through the appropriate API. However, SQL-like keywords do not imply relational semantics: `INSERT` and `UPDATE` normally **upsert by primary key**, `DELETE` writes **tombstones**, and `IF` conditions execute **LWTs** when concurrency control is needed. Always distinguish row vs. partition deletion, regular vs. counter/collection columns, retry idempotency, and synchronization across query-driven tables. A repository only executes its declared write path; the **application service** remains responsible for business invariants, authorization, conditional updates, retries, reconciliation, and the API's consistency contract.
