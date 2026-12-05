# Update and Assignment, Increment, Decrement, or Collection Modifications

## 1. Why Understanding `UPDATE` Matters When Working with `CassandraTemplate`

In **Spring Data Cassandra**, write operations are not limited to saving an entire entity via a repository. Many use cases need to modify **only a few columns**: changing an order's status, adding a tag, updating one entry in a map, or incrementing a view counter. `CassandraTemplate` provides a data access API tied to entity metadata and query builders; when an operation requires specialized CQL syntax, the application can use `CqlSession` or `CqlTemplate` with parameterized statements.

Unlike relational databases, Cassandra has characteristics you must grasp before updating data:

- A normal `UPDATE` is an **upsert**: if the row does not exist yet, the operation can create a row with the written columns; it does not automatically guarantee "modify only an existing row."
- **Partition keys and clustering columns cannot be modified like regular columns.** To move a row to another key, you must write a row under the new key and handle the old row.
- Conflicting values are typically resolved by **write timestamp** and Cassandra reconciliation rules, not by a cross-table ACID transaction.
- Syntax and semantics differ across **assignments**, **counters**, **sets**, **maps**, and **lists**. In particular, incrementing/decrementing a counter is not an absolute assignment and is not safe under unconditional retries.
- Consistency level, paging, and **query-driven partition key** design still govern performance. `CassandraTemplate` does not make a key-less query efficient.

The goal of this lesson is to know how to **choose the right update operation for each column type**, decide when to use `CassandraTemplate` versus direct CQL, and design retries, conditions, and tests suited for a distributed system.

## 2. Data Example and CQL Tables

Suppose an order management API needs to update status, amount, tags, and metadata:

```sql
-- This keyspace is only for illustrating a single Cassandra node in practice.
CREATE KEYSPACE IF NOT EXISTS shop_demo
WITH replication = {
  'class': 'SimpleStrategy',
  'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS shop_demo.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    status text,
    total_amount decimal,
    note text,
    tags set<text>,
    attributes map<text, text>,
    audit_messages list<text>
);
```

The `orders_by_id` table serves lookups by `order_id`: one `order_id` identifies one partition. The columns `status`, `total_amount`, `note`, `tags`, `attributes`, and `audit_messages` are **regular columns** that can be updated without changing the key.

To illustrate counters, we need **a separate table**:

```sql
CREATE TABLE IF NOT EXISTS shop_demo.order_counters_by_id (
    order_id uuid PRIMARY KEY,
    view_count counter,
    retry_count counter
);
```

Counter columns **cannot be freely mixed with regular non-primary-key columns** in the same table. Therefore, do not add `view_count counter` directly to `orders_by_id`, which already has `status text`, `tags set<text>`, and `total_amount decimal`.

From here, distinguish the update branches:

```mermaid
flowchart TD
    A["Update request"] --> B{"Which column type?"}
    B -->|Regular value| C["SET column = value"]
    B -->|Counter| D["SET counter = counter + or - N"]
    B -->|Set/Map/List| E["Corresponding collection operation"]
    C --> F["CassandraTemplate Update DSL or CQL"]
    D --> G["Counter CQL on dedicated counter table"]
    E --> H["Collection CQL / version-supported API"]
    F --> I["Verify keys, conditions, retries, readback"]
    G --> I
    H --> I
```

**Note:** `SimpleStrategy` and replication factor 1 in this example are only for local practice; in production, select replication matching your topology, typically `NetworkTopologyStrategy` across real datacenters.

## 3. Updating Regular Values with `SET` Assignments

### 3.1. CQL to Update One or More Columns

```sql
UPDATE shop_demo.orders_by_id
SET status = 'PAID',
    note = 'Payment received'
WHERE order_id = 11111111-1111-4111-8111-111111111111;
```

The `WHERE` clause contains the table's full primary key—here `order_id`. For tables with composite keys, modifying columns of **one specific row** must specify all required key components. Do not attempt an update by customer ID if the table is partitioned by order ID.

Example assigning a monetary amount:

```sql
UPDATE shop_demo.orders_by_id
SET total_amount = 199000.00
WHERE order_id = 11111111-1111-4111-8111-111111111111;
```

`total_amount` is `decimal`, so Java typically uses `BigDecimal` to avoid floating-point representation errors. Assigning a single column **does not require reading the entire entity** just to persist one changed field.

### 3.2. Entity Used in Examples

```java
import java.math.BigDecimal;
import java.util.List;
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

    @Column("audit_messages")
    private List<String> auditMessages;

    // Add constructor, getters/setters, or constructor mapping
    // compatible with your project's Spring Data Cassandra version.
}
```

The update below does not depend on `OrderById` having every column populated: it only modifies `status` for the row with the known key.

### 3.3. `CassandraTemplate` with `Query` and `Update`

Spring Data Cassandra provides `org.springframework.data.cassandra.core.query.Query`, `Criteria`, and `Update` to express certain updates using entity mapping.

```java
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;
import org.springframework.data.cassandra.core.query.Update;
import org.springframework.stereotype.Service;

@Service
public class OrderStatusWriter {

    private final CassandraTemplate template;

    public OrderStatusWriter(CassandraTemplate template) {
        this.template = template;
    }

    public void markPaid(UUID orderId) {
        Query query = Query.query(
            Criteria.where("orderId").is(orderId)
        );

        Update update = Update.empty()
            .set("status", "PAID");

        template.update(query, update, OrderById.class);
    }
}
```

With `@PrimaryKey("order_id")`, the condition on the **Java property name** `orderId` is translated by the mapping layer into the corresponding CQL column. The predicate targets only the identifier and therefore has a narrow access path. Depending on the Spring Data Cassandra version, verify exact `Update` method signatures and the return type of `template.update(...)` against your version's API reference. This snippet demonstrates the **concept of mapped partial updates** and does not replace integration tests against real Cassandra.

When you only want to change a couple of columns, an explicit `Update` operation is usually clearer than loading a partial entity and calling `save(entity)`. If an entity has missing fields, `save` may produce more changes than intended depending on mapping write strategies.

### 3.4. `SET` vs. `IF`

An `UPDATE ... SET status = 'PAID'` statement **does not check** the prior status. If two processes update the status concurrently, the order in which requests arrive at the API does not necessarily match the timestamp order Cassandra uses to determine the final value.

When business rules require transitioning **only from `PENDING` to `PAID`**, consider a **lightweight transaction (LWT)**:

```sql
UPDATE shop_demo.orders_by_id
SET status = 'PAID'
WHERE order_id = 11111111-1111-4111-8111-111111111111
IF status = 'PENDING';
```

The conditional update result includes `[applied]` indicating whether the operation took effect. LWT carries higher consensus/latency overhead than normal writes; do not apply it unconditionally to every column. If you must verify the row existed beforehand, define an explicit condition instead of assuming every `UPDATE` checks existence automatically.

## 4. Counters: Increment and Decrement Are Not Assignments

### 4.1. Characteristics of the `counter` Column

A counter in Cassandra is designed for **counts incremented or decremented by deltas**, unlike regular `int` or `bigint` columns. CQL statements do not assign an absolute value to an active counter:

```sql
-- Increment view count by 1.
UPDATE shop_demo.order_counters_by_id
SET view_count = view_count + 1
WHERE order_id = 11111111-1111-4111-8111-111111111111;

-- Decrement by 2.
UPDATE shop_demo.order_counters_by_id
SET view_count = view_count - 2
WHERE order_id = 11111111-1111-4111-8111-111111111111;
```

With a counter table, when you need the current value:

```sql
SELECT view_count, retry_count
FROM shop_demo.order_counters_by_id
WHERE order_id = 11111111-1111-4111-8111-111111111111;
```

Comparison:

| Operation | Regular `bigint` Column | `counter` Column |
| --- | --- | --- |
| Direct assignment `= 100` | Allowed if type matches | **Do not use** `SET counter = 100` |
| `counter = counter + 1` | Not a general arithmetic update for regular columns | Valid for counters |
| `counter = counter - 1` | Not a general arithmetic update for regular columns | Valid for counters |
| `INSERT` value | Can `INSERT` regular columns | Counters are updated via dedicated `UPDATE` |
| `TTL` on values | Supported depending on column/statement | **Cannot apply TTL to counters** |
| LWT `IF ...` | Applicable where supported | Do not use counter operations in conditional updates |

Distinguish **incrementing a counter** from **computing a new business value**. Cassandra does not support `SET total_amount = total_amount + 10` on a regular `decimal` column using counter mechanics. When updating monetary amounts under strict rules, choose an appropriate write design (events, assignments from a source of truth, LWT where applicable, or a transactional datastore)—do not casually switch to counters.

### 4.2. Retries and Non-Idempotency of Counters

Counter increments are **not idempotent**. If an increment-by-1 request is applied by the server but the response is lost, a client retry can increment the counter to 2. This scenario is critical in distributed systems:

```text
Client       Cassandra
  |   UPDATE views = views + 1  |
  |---------------------------->|
  |        Added 1              |
  |        response lost        X
  |   retry + 1                 |
  |---------------------------->|
  |        May add another 1    |
```

Therefore:

- Do not equate a counter `UPDATE` with an idempotent write merely because it targets the same key.
- Do not retry infinitely or blindly after a timeout without assessing double-counting risk.
- For metrics/analytics where small margins of error are acceptable, counters can fit well; for account balances, inventory limits, or strict accounting, evaluate other mechanisms.
- A counter does not automatically provide multi-table ACID transactions or deduplication of a single event.
- Do not use counters as a blanket substitute for every domain addition/subtraction.

### 4.3. Using `CassandraTemplate` or the Driver for Counter Updates?

For specialized syntax like counter increments/decrements, **explicit CQL** helps readers verify exact behavior. You can place this inside a Spring-managed adapter using the **auto-configured `CqlSession`** instead of creating a new session per call:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import org.springframework.stereotype.Repository;

@Repository
public class OrderCounterWriter {

    private final CqlSession session;
    private final PreparedStatement addView;

    public OrderCounterWriter(CqlSession session) {
        this.session = session;
        this.addView = session.prepare(
            "UPDATE shop_demo.order_counters_by_id " +
            "SET view_count = view_count + ? " +
            "WHERE order_id = ?"
        );
    }

    public void addViews(UUID orderId, long delta) {
        if (delta <= 0) {
            throw new IllegalArgumentException("delta must be positive");
        }
        session.execute(addView.bind(delta, orderId));
    }
}
```

This snippet demonstrates **counter CQL and prepared statements**, not that `CassandraTemplate` cannot be used for counters. When your Spring Data Cassandra version provides `Update.increment(...)` or `decrement(...)`, you can use it via the mapping API and verify the actual CQL generated in that version. Most importantly, do not confuse `counter` with arithmetic on regular columns, and **control retries**.

## 5. Collections in Cassandra: Set, Map, and List

CQL collections typically map to Java `Set`, `Map`, and `List`. Cassandra supports partial collection updates, though their semantics and costs differ.

| CQL Type | Example | Common Operations | Primary Risk |
| --- | --- | --- | --- |
| `set<text>` | Order tags | Add/remove elements | Tombstones on removal, unbounded set growth |
| `map<text,text>` | Order attributes | Set key, merge small map, delete key | Unbounded keys, full map replacement |
| `list<text>` | Short message list | Append/prepend, remove values | Ordering, index updates, concurrency, and cost |

**Collections should not store unbounded history.** If an order accumulates tens of thousands of events/audit messages, use a separate table such as `order_events_by_order` with a time clustering column. Every collection element must still be stored, updated, and read within the partition; large collections inflate memory, network traffic, and tombstones.

### 5.1. Set: Adding and Removing Elements

```sql
-- Add a tag (set union).
UPDATE shop_demo.orders_by_id
SET tags = tags + {'vip'}
WHERE order_id = 11111111-1111-4111-8111-111111111111;

-- Remove a tag (set difference).
UPDATE shop_demo.orders_by_id
SET tags = tags - {'obsolete'}
WHERE order_id = 11111111-1111-4111-8111-111111111111;

-- Replace the entire set with the provided values.
UPDATE shop_demo.orders_by_id
SET tags = {'vip', 'paid'}
WHERE order_id = 11111111-1111-4111-8111-111111111111;
```

`tags + {'vip'}` has **element-addition** semantics per set properties, not string concatenation or full replacement. Adding an element that already exists usually leaves the set size unchanged, though the operation still writes at the storage layer and does not replace business conditional checks. **Replacing the entire set** can wipe out changes just added by a concurrent request if uncoordinated.

### 5.2. Map: Setting a Key, Merging Entries, and Deleting a Key

```sql
-- Set a single entry without rewriting the whole map.
UPDATE shop_demo.orders_by_id
SET attributes['channel'] = 'mobile'
WHERE order_id = 11111111-1111-4111-8111-111111111111;

-- Add/update multiple key-value pairs.
UPDATE shop_demo.orders_by_id
SET attributes = attributes + {'source': 'campaign-a'}
WHERE order_id = 11111111-1111-4111-8111-111111111111;

-- Delete an individual entry by key.
DELETE attributes['source']
FROM shop_demo.orders_by_id
WHERE order_id = 11111111-1111-4111-8111-111111111111;
```

These are operations on a **non-frozen** map. With `frozen<map<...>>`, Cassandra treats the collection as a monolithic value: you cannot perform element-level updates like on a non-frozen map and must replace the entire value per frozen type rules.

For very large maps or continuously changing keys, consider modeling **each attribute as a row** in a dedicated table. That yields better bounded queries and updates instead of letting one collection grow endlessly.

### 5.3. List: Append, Prepend, Remove Elements, and Index Access

```sql
-- Append an element to the end of the list.
UPDATE shop_demo.orders_by_id
SET audit_messages = audit_messages + ['Order confirmed']
WHERE order_id = 11111111-1111-4111-8111-111111111111;

-- Prepend to the beginning of the list.
UPDATE shop_demo.orders_by_id
SET audit_messages = ['Priority inspection'] + audit_messages
WHERE order_id = 11111111-1111-4111-8111-111111111111;

-- Remove elements matching a value.
UPDATE shop_demo.orders_by_id
SET audit_messages = audit_messages - ['Old notice']
WHERE order_id = 11111111-1111-4111-8111-111111111111;
```

Some Cassandra versions support updating or deleting list elements by **index**, but that is not a "cheap, stable random-access array operation" like in Java memory. The engine may need to read list state to resolve element positions, and concurrent writes can shift index interpretations. **Do not use a list column as a substitute for a continuously growing audit log table**, especially when strict ordering, paging, or millions of events are involved.

Comparing the alternative for order history:

```sql
CREATE TABLE IF NOT EXISTS shop_demo.order_events_by_order (
    order_id uuid,
    created_at timestamp,
    event_id uuid,
    message text,
    PRIMARY KEY ((order_id), created_at, event_id)
) WITH CLUSTERING ORDER BY (created_at DESC, event_id ASC);
```

Here, each event is **one row**, clustered by time. The API can fetch `LIMIT 20` newest events and continue with paging state. You must still monitor the size of the `order_id` partition and introduce time bucketing if an order's history grows excessively large.

## 6. Updating via `CassandraTemplate`: Recognizing API Scope

For **regular column assignment** updates, `Query` + `Update` stays close to Spring Data mapping:

```java
Query query = Query.query(Criteria.where("orderId").is(orderId));

Update update = Update.empty()
    .set("status", "SHIPPED")
    .set("note", "Handed over to carrier");

template.update(query, update, OrderById.class);
```

For specialized collection operations, the exact `Update` DSL syntax may vary by Spring Data Cassandra version. **Check the API for your running version** rather than assuming Spring Data MongoDB or Spring Data JPA DSL conventions carry over verbatim to Cassandra. If you need `tags + ...`, `attributes['key'] = ...`, or counters not cleanly expressed in your current DSL, use prepared CQL via `CqlSession`/`CqlTemplate` inside a persistence adapter.

Example updating a set via the Java Driver without concatenating input into a CQL string:

```java
import java.util.Set;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class OrderTagUpdater {

    private final CqlSession session;
    private final PreparedStatement addTag;

    public OrderTagUpdater(CqlSession session) {
        this.session = session;
        this.addTag = session.prepare(
            "UPDATE shop_demo.orders_by_id " +
            "SET tags = tags + ? WHERE order_id = ?"
        );
    }

    public void add(UUID orderId, String tag) {
        if (tag == null || tag.isBlank()) {
            throw new IllegalArgumentException("invalid tag");
        }
        session.execute(addTag.bind(Set.of(tag), orderId));
    }
}
```

Prepared statements bind dynamic values safely into CQL, avoiding concatenating user input into column names, literals, or syntax. In production, enforce **operation authorization**, bound collection sizes, and monitor error rates rather than relying solely on query execution succeeding.

### Full-Entity Update vs. Individual Column Update

| Write Approach | Advantage | Caution Needed |
| --- | --- | --- |
| `repository.save(entity)` or `template.update(entity)` per version API | Natural when the entity already holds complete state | May affect more columns than intended; check null handling and mapping |
| `template.update(Query, Update, EntityClass)` | Specifies exact columns to assign under key conditions | Query path must still be valid for the Cassandra primary key |
| Prepared CQL via `CqlSession`/`CqlTemplate` | Directly expresses counters, collections, TTL, LWT, and CQL options | You own column names, bound types, result mapping, and access policies |

**Do not create a new `CqlSession` for every write.** Use the Spring Boot-configured session bean or a shared lifecycle-managed session. HTTP controllers should not write CQL directly; a persistence service/adapter is the right place to enforce boundaries.

## 7. TTL, Assigning `null`, and Tombstones

### 7.1. TTL Scoped to the Written Values

For regular columns, Cassandra can set a time-to-live on updated values:

```sql
UPDATE shop_demo.orders_by_id
USING TTL 3600
SET note = 'Temporary note'
WHERE order_id = 11111111-1111-4111-8111-111111111111;
```

In this example, `note` expires after roughly one hour on the server. It does not cause **all columns** in the row to expire. Never apply this TTL syntax to counters. Retention design must account for tombstones, compaction, expiration times, and other read tables for the same business entity.

### 7.2. `SET column = null` Is Not the Same as Omitting the Column

```sql
-- Logically clear the note column value.
UPDATE shop_demo.orders_by_id
SET note = null
WHERE order_id = 11111111-1111-4111-8111-111111111111;

-- Or delete the note column specifically.
DELETE note
FROM shop_demo.orders_by_id
WHERE order_id = 11111111-1111-4111-8111-111111111111;
```

Deleting or setting `null` can generate **tombstones**. **Omitting `note` in an `UPDATE SET status = ...` statement** is different from explicitly setting `note = null`. Therefore, if a PATCH API intends to edit only `status`, use a partial update to avoid unintentionally altering other columns by mapping a sparsely populated object.

With collections, removing elements or replacing an entire collection also impacts tombstones and read cost; a collection undergoing continuous growth and deletions is often a sign to model rows in a dedicated table instead of stuffing data into one column.

## 8. Conditional Writes and Consistency Across Multi-Table Updates

### 8.1. Upserts and Existence Checks

A normal `UPDATE` can create a new row if the primary key does not yet exist:

```sql
UPDATE shop_demo.orders_by_id
SET status = 'PAID'
WHERE order_id = 22222222-2222-4222-8222-222222222222;
```

This may be desirable in a **key-idempotent** event-driven system, but inappropriate if business logic requires verifying that the order was already created before updating. In that case, design explicit conditions, a canonical source of truth, or an existence confirmation step. Reading first and writing second **does not guarantee concurrency safety**.

### 8.2. Denormalization Requires Service-Level Coordination

If the same order lives in both `orders_by_id` and `orders_by_customer_day`, changing status from `PENDING` to `PAID` requires updating **both read models** or running an asynchronous sync flow tolerant of lag:

```text
OrderStatusService
  -> validate request and idempotency
  -> update orders_by_id
  -> update orders_by_customer_day
  -> retry/reconcile on partial write failures
  -> expose appropriate status/freshness to the API
```

Calling `CassandraTemplate.update(...)` on table A **does not automatically find and update** table B. LWT can guard specific conditions on one write path, but does not turn separate read models into a cross-table ACID transaction. Nor is a Cassandra batch a general solution for multi-table business transactions, and large cross-partition batches add coordination overhead.

### 8.3. Consistency Level Does Not Replace Business Preconditions

With proper replication, `LOCAL_QUORUM` typically provides stronger consistency across local DC replicas than `LOCAL_ONE`, yet it **does not prevent a stale write from overwriting a newer state** if the application lacks ordering or conditional checks. Likewise, raising consistency on table A does not guarantee table B is already synchronized.

For critical workflows, determine:

1. Which component is the source of truth for state?
2. Are LWT and state-transition preconditions required?
3. If a write times out, how are retries kept idempotent?
4. If only one read model was updated, how is drift detected and repaired?
5. How much synchronization lag can the API tolerate?

## 9. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Updating a row with an incomplete key | Cassandra rejects the query or invalid access path | Supply the full primary key per schema |
| Trying to `SET` a partition key column | Cannot modify row keys via `UPDATE` | Write a row with the new key and handle the old row |
| Assuming `UPDATE` always requires an existing row | Can create incomplete/orphan rows | Explicitly choose upsert vs. conditional update |
| Using `SET amount = amount + 1` on regular `decimal` | Not a valid counter increment | Redesign computation or use counters where appropriate |
| Mixing `counter` with regular non-key columns | Invalid schema | Separate into a dedicated counter table |
| Retrying counter increments on timeout | Can double-count | Define business-appropriate retry policy or idempotent event source |
| Using an ever-growing map/list/set as a history table | High memory, network, and tombstone overhead | Model each event as a row with a clustering key |
| Replacing an entire set when only adding one tag | Can lose tags from concurrent requests | Use element-addition operations when appropriate |
| Updating lists by index with multiple writers | Non-deterministic ordering outcomes | Move to a timestamp/ID-clustered event table |
| Treating a column TTL as a whole-row TTL | Other columns remain alive | Design retention per column and per table |
| Passing `null` when intending to leave a column untouched | Tombstones and lost prior values | Perform partial updates targeting only intended columns |
| Using LWT on every `UPDATE` | Unnecessary latency and coordination cost | Reserve LWT for genuine race/conditional invariants |
| Assuming repository/template keeps multiple tables synced | Read models return inconsistent state | Coordinate retries, idempotency, and reconciliation in the service |
| Increasing timeouts instead of fixing CQL | Masks bottlenecks and overloads the cluster | Measure partitions, tombstones, request rates, and p95/p99 |

## 10. Testing Plan for an Update Feature

### 10.1. Testing CQL and Schema

On a Cassandra instance dedicated to integration tests, prepare the tables, then verify:

```sql
-- Seed a row before testing update operations.
INSERT INTO shop_demo.orders_by_id
  (order_id, customer_id, status, tags, attributes)
VALUES (
  11111111-1111-4111-8111-111111111111,
  33333333-3333-4333-8333-333333333333,
  'PENDING',
  {'new'},
  {'channel': 'web'}
);

-- Assign a regular column.
UPDATE shop_demo.orders_by_id
SET status = 'PAID'
WHERE order_id = 11111111-1111-4111-8111-111111111111;

-- Add a tag and update a map entry.
UPDATE shop_demo.orders_by_id
SET tags = tags + {'vip'},
    attributes['channel'] = 'mobile'
WHERE order_id = 11111111-1111-4111-8111-111111111111;

SELECT status, tags, attributes
FROM shop_demo.orders_by_id
WHERE order_id = 11111111-1111-4111-8111-111111111111;
```

Expected: `status` is `PAID`; the set contains `new` and `vip`; the map has `channel = mobile`. Also test tag removal, map entry deletion, and full collection replacement in the test environment to observe exact behavior.

### 10.2. Testing Spring Data Mapping

When using `CassandraTemplate.update(Query, Update, OrderById.class)`:

1. Inject the same `CassandraTemplate` setup used by the production application.
2. Confirm the query maps `orderId` to CQL `order_id`.
3. Execute the partial update and read back via repository or `CassandraTemplate`, ensuring **only the specified columns** changed.
4. Run a test with a non-existent key to observe **upsert** behavior and cross-check against business rules.
5. Test conditional status transitions using CQL `IF`, verifying `[applied] = false` when the status has already changed.

If using the Java Driver for collections/counters, integration tests **must run through the actual `CqlSession` configured with the same codecs, auth, and consistency as the application**, rather than mocking CQL calls alone.

### 10.3. Testing Concurrency and Failure Modes

| Scenario | What to Observe |
| --- | --- |
| Two requests assign different `status` values concurrently | Final value, timestamps, business preconditions |
| One request adds a tag while another replaces the full set | Are updates lost? |
| Retrying a counter increment after timeout | Does double-counting occur? |
| Table A write succeeds while Table B fails | Do retries/reconciliation recover consistency? |
| Large collections with frequent deletions | Tombstones, partition size, p95/p99 latency |
| Partial replica disconnect | Do consistency level and timeouts meet requirements? |

With Cassandra, pure mock-based unit tests cannot replace verifying real CQL behavior—especially for counters, collections, LWT, and conflict resolution.

## 11. Practice Exercises

**Exercise 1 – Partial assignment:** Table `customers_by_id` has `customer_id uuid PRIMARY KEY`, `name text`, `phone text`. Write a `CassandraTemplate` query updating only `phone` by `customerId`. Why should you avoid loading an entity missing `name` and calling `save` when you only mean to update the phone number?

**Exercise 2 – Counters:** Build a table counting article opens by `article_id`, adding increment-by-1 and decrement-by-1 operations. Explain why you do not use `INSERT count = 0`, do not mix `counter` with `title text`, and why retrying on timeout can increment twice.

**Exercise 3 – Set and map:** An order has `tags set<text>` and `attributes map<text,text>`. Write CQL to add `priority` to `tags`, remove `old`, set `attributes['channel']='app'`, and delete `attributes['campaign']`. Compare this with replacing the entire set/map in one write.

**Exercise 4 – Audit log:** A system wants to keep appending events to a `list<text>` column until it reaches several million elements. Analyze the problems with collection size, reads, concurrency, and tombstones; design an alternative event table keyed by `((order_id), created_at, event_id)`.

**Exercise 5 – Conditional status:** Allow `PENDING -> PAID` only if the current status is `PENDING`. Write CQL with `IF`, check the `[applied]` result, identify retry scenarios, and describe how to update a second read-model table when the operation succeeds.

**Exercise 6 – TTL:** Set a one-hour TTL on `note` while keeping `status` long-lived. Explain why TTL applies to the written values, why deletions/TTL can produce tombstones, and what happens if a client repeatedly rewrites `note` with a fresh TTL.

### Self-Check

1. Why can a Cassandra `UPDATE` create a row when the key does not exist yet?
2. When is `CassandraTemplate.update(Query, Update, EntityClass)` more helpful than `save(entity)`?
3. How do counters differ from regular `bigint` columns in operations, retries, and TTL?
4. When does `SET tags = tags + {'x'}` differ from `SET tags = {'x'}`?
5. How does `DELETE attributes['k']` differ from clearing the entire map?
6. Why are index-based list updates unsuitable for large histories with multiple writers?
7. When is LWT `IF` needed, and does it guarantee multi-table transactions?
8. Does consistency level keep two denormalized tables in the exact same state?
9. Why is setting `null` different from omitting a column in an `UPDATE` statement?
10. Which metrics should be monitored when updating large collections causes p99 latency spikes?

## Conclusion

**`CassandraTemplate`** provides entity- and query-aware updates in Spring Data Cassandra; **CQL** provides type-specific mutation operations: regular column assignments, counter increments/decrements, set additions/removals, map entry edits, and list operations. Choosing the right operation is not only about avoiding syntax errors, but about controlling **upserts, idempotency, tombstones, concurrency, TTL, and retry safety** in a distributed system. For every update, define the exact primary key, data bounds, and business preconditions; prefer partial updates when modifying only a few columns, isolate counters in dedicated tables, and avoid unbounded collections. When updating multiple read models, the service remains responsible for synchronization, reconciliation, and communicating data freshness; no single `template.update(...)` call provides ACID transactions across Cassandra tables.
