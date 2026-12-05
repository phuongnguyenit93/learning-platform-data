# save, insert, and Cassandra's Upsert Semantics

## Learning Objectives

After this lesson, you will be able to:

- Explain why both `INSERT` and `UPDATE` in Apache Cassandra have **upsert semantics**, and why `repository.save(…)` must not be understood as an RDBMS `INSERT` with a unique constraint.
- Distinguish the responsibilities of `CassandraRepository`, `CassandraTemplate`, the Java Driver, and CQL when writing an entity.
- Analyze the impact of **primary keys**, **write timestamps**, **per-cell last-write-wins**, `null`, TTL, tombstones, and partial writes.
- Use CQL `IF NOT EXISTS`, `IF EXISTS`, or `IF <condition>` when business logic requires conditional updates; understand the cost and limits of lightweight transactions (LWT).
- Build write operations that are safe against retries, ambiguous timeouts, out-of-order events, key changes, and data replication across multiple query tables.
- Verify insert/upsert behavior using CQL examples, Spring Data repositories, `CassandraTemplate`, and realistic test scenarios.

This lesson belongs to the **Repository** chapter of **SPRING_DATA_CASSANDRA**: accessing Apache Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL. Cassandra is a distributed database with **query-driven** table design involving partition keys, clustering columns, consistency levels, paging, and resource limits. When performing `save` operations, it is essential to understand these principles because Spring Data only helps construct and send statements; it does not turn Cassandra into an RDBMS with ACID transactions and JPA-style entity management.

> **Foundational Principle:** In Cassandra, an ordinary mutation is identified by **the primary key and the written columns**. Both `INSERT` and `UPDATE` can create data if it does not exist yet, while overwriting the corresponding column values if the key already exists. If you need "create only if not exists" behavior, you must use a conditional write mechanism such as `IF NOT EXISTS` and check the result.

## 1. Forming the Right Mental Model of Cassandra Writes

Consider an ordering application that needs to look up order details by ID. CQL table:

~~~sql
CREATE TABLE orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    created_at timestamp,
    status text,
    total_amount decimal,
    revision bigint
);
~~~

`order_id` is the **partition key** of this table. Each `order_id` value identifies one row in `orders_by_id`.

Suppose the table initially has no orders. Run:

~~~sql
INSERT INTO orders_by_id (
    order_id,
    customer_id,
    status,
    total_amount,
    revision
)
VALUES (
    11111111-1111-4111-8111-111111111111,
    22222222-2222-4222-8222-222222222222,
    'CREATED',
    150000.00,
    1
);
~~~

The result is one row. Next, run another statement with the **same primary key**:

~~~sql
INSERT INTO orders_by_id (
    order_id, status, total_amount, revision
)
VALUES (
    11111111-1111-4111-8111-111111111111,
    'PAID',
    150000.00,
    2
);
~~~

Cassandra **does not throw a duplicate primary key error** the way a relational SQL table typically does on `INSERT`. The new statement writes the specified columns onto the row with that key. If write timestamps cause the newer mutation to win, the result is `status = PAID` and `revision = 2`. The `customer_id` column, not listed in the second `INSERT`, is not deleted merely because it was omitted from the column list.

This is upsert behavior: **update if the row/cell already exists, insert if it does not**. Cassandra does not perform a prior read step to branch on existence.

### 1.1. Both INSERT and UPDATE Can Upsert

On the same table, the statement:

~~~sql
UPDATE orders_by_id
SET status = 'SHIPPED',
    revision = 3
WHERE order_id = 11111111-1111-4111-8111-111111111111;
~~~

updates the row by key. If an `order_id` did not previously exist, an ordinary `UPDATE ... WHERE order_id = ...` statement can also create new data for that key, provided the statement is valid CQL and has no condition preventing the write.

Therefore:

| Statement | Key Does Not Exist | Key Already Exists | Checks Existence by Default? |
| --- | --- | --- | --- |
| `INSERT INTO ... VALUES ...` | Writes new data | Writes the specified column values | No |
| `UPDATE ... SET ... WHERE full_primary_key = ...` | Can create a new row/cell | Updates the specified columns | No |
| `INSERT ... IF NOT EXISTS` | Writes only if condition holds | Does not apply mutation if row already exists | Yes, via LWT |
| `UPDATE ... IF EXISTS` | Does not apply if row does not exist | Updates if check finds row | Yes, via LWT |
| `UPDATE ... IF status = 'CREATED'` | Does not create via unconditional upsert | Updates only if current value meets condition | Yes, via LWT |

Conditional statements must target the **exact primary key**, at a higher coordination/consensus cost than regular writes. Conditions do not turn operations across multiple tables and partitions into a general RDBMS transaction.

### 1.2. Upsert Is Not "Overwrite the Entire Object"

Distinguish carefully:

- **Columns sent in the mutation:** can receive a new write timestamp and value.
- **Columns not sent:** generally keep their current state, though the actual outcome still depends on other mutations, TTL, and deletes that occurred.
- **Columns sent as `null`:** can correspond to a delete/tombstone operation, depending on the CQL statement and binding mechanism.
- **A Cassandra row:** a collection of cells affected by timestamps/tombstones, unlike a managed entity with unified state flushed inside a JPA transaction.

When an application calls `repository.save(entity)`, do not assume Spring Data always generates a single `UPDATE status = ?` statement to modify only the status field. The set of columns written depends on entity metadata and the operation used by Spring Data. If you only want to update a few columns and leave the rest untouched, use an **explicit** `UPDATE`/query and verify the CQL emitted.

## 2. What Does CassandraRepository.save(…) Actually Promise?

Example entity:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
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

    @Column("revision")
    private Long revision;

    public OrderById() {
    }

    // Appropriate constructors, getters, and setters...
}
~~~

Repository:

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderByIdRepository
        extends CassandraRepository<OrderById, UUID> {
}
~~~

A service can save the entity:

~~~java
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final OrderByIdRepository repository;

    public OrderService(OrderByIdRepository repository) {
        this.repository = repository;
    }

    public OrderById save(OrderById order) {
        return repository.save(order);
    }
}
~~~

`CassandraRepository` provides a familiar save/read interface that translates mapping metadata into CQL operations. Key points when calling `save`:

1. **The primary key addresses the row.** Two entities with the same `orderId` target the same row in this table.
2. **`save` does not imply a uniqueness check.** Do not expect a second `save` call with the same ID to throw a duplicate key error by default.
3. **`save` does not open a JPA transaction.** An entity read and modified in Java will not flush automatically without calling a write operation.
4. **Do not infer exact CQL from the method name alone.** How Spring Data chooses INSERT/UPDATE and write options depends on version, entity state, and the repository/operations class. Still, the corresponding unconditional CQL statement retains upsert semantics.
5. **`save` only operates on the entity's mapped table.** If the same order also lives in `orders_by_customer_month`, this repository will not automatically update that read model.

### 2.1. How Does It Differ from JPA's save?

| Aspect | Spring Data JPA on RDBMS | Spring Data Cassandra |
| --- | --- | --- |
| `save` / entity lifecycle | Can manage managed/detached state in a persistence context | No persistence context or JPA-style dirty checking |
| INSERT with duplicate primary key | Usually violates unique/PK constraint | Regular CQL `INSERT` is an upsert |
| Multi-table writes | Can reside inside a DB transaction with proper rollback | No default multi-table ACID transaction |
| Modifying object after read | May flush on commit if managed | Requires an explicit write call |
| Changing primary key | Usually restricted/requires special ORM handling | Row address changes; old row does not vanish automatically |
| Querying by arbitrary field | SQL/indexes/joins depending on schema and execution plan | Must design partition/clustering/indexes around access patterns |
| Conflict resolution | Isolation/locking/versioning depending on RDBMS | Per-cell write timestamp; LWT if CAS is needed |

Common pitfall:

~~~java
OrderById order = repository.findById(orderId).orElseThrow();
order.setStatus("PAID");

// Modifying the Java object alone does not guarantee Cassandra received the mutation.
// You must execute repository.save(order) or an explicit UPDATE.
~~~

Do not treat Cassandra entities as Hibernate managed entities.

### 2.2. Does Checking Existence Before save Protect You?

A common pattern:

~~~java
if (!repository.existsById(orderId)) {
    repository.save(newOrder);
}
~~~

This is a **check-then-act** pattern with a race condition:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Cassandra

    A->>C: SELECT/existsById(orderId)
    B->>C: SELECT/existsById(orderId)
    C-->>A: Row not found
    C-->>B: Row not found
    A->>C: save(order A)
    B->>C: save(order B)
    Note over C: Both can write to the same key
~~~

Both clients read "does not exist" and then both write. They do not mutually exclude each other. A higher consistency level may improve replica reads, but it does not turn two separate steps into an atomic compare-and-set operation.

If the business requirement is **only one request may create an order with that ID**, use `INSERT ... IF NOT EXISTS` or an appropriate coordination mechanism and check the LWT result.

## 3. Using CassandraTemplate.insert and update When You Need Explicit Operation Selection

`CassandraTemplate` lets you work closer to the CQL layer than repositories. The Spring Data API typically provides:

~~~java
// cassandraTemplate is injected into the service via constructor.
OrderById inserted = cassandraTemplate.insert(order);
OrderById updated  = cassandraTemplate.update(order);
~~~

The method names separate **INSERT** and **UPDATE** operations within the Spring Data layer. However, do not carry RDBMS meanings over to Cassandra:

- `insert(entity)` generates an operation with CQL `INSERT` semantics; on a duplicate primary key without an LWT condition, Cassandra can still overwrite cells.
- `update(entity)` generates an operation with CQL `UPDATE` semantics; for a non-existent key, an ordinary UPDATE can still create a row/cell.
- Neither method guarantees "create-only" or "update-only" without an **existence condition**.
- Depending on the Spring Data version, write options such as TTL, timestamp, consistency, conditional insert, and update can be set via options/builders or CQL. Always check the API of your exact version.

Decision table:

| Goal | Suitable Approach | What to Verify |
| --- | --- | --- |
| Save snapshot by ID; overwriting same ID is acceptable | `repository.save(entity)` | Which fields are written, null/TTL, and retry policy |
| Need to express INSERT in the persistence layer | `cassandraTemplate.insert(entity)` | Still upserts by default without a condition |
| Change only `status` or a few columns | CQL `UPDATE ... SET ... WHERE full key` | Do not accidentally write nulls to other columns |
| Create only if ID does not exist | `INSERT ... IF NOT EXISTS` | Must read `[applied]` result and handle conflicts |
| Update if present and in the right state | `UPDATE ... IF status = ...` | LWT cost, retries, and failure outcomes |
| Increment counter | `UPDATE counter = counter + delta` | Do not use regular save; retries are not idempotent |

### 3.1. Example: Updating One Column with CqlSession

When precise mutation control is needed:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

public class OrderStatusWriter {

    private final CqlSession session;
    private final PreparedStatement updateStatus;

    public OrderStatusWriter(CqlSession session) {
        this.session = session;
        this.updateStatus = session.prepare(
            "UPDATE orders_by_id SET status = ? WHERE order_id = ?");
    }

    public void updateStatus(UUID orderId, String status) {
        BoundStatement statement = updateStatus.bind(status, orderId);
        session.execute(statement);
    }
}
~~~

This example assumes a Spring Boot-managed `CqlSession` is injected into the adapter. It uses a **prepared statement** to avoid manually concatenating parameters into CQL and can be reused across requests. In `orders_by_id`, `WHERE order_id = ?` is a complete condition covering both the partition key and primary key.

**Limitation:** This UPDATE still creates a row/cell for a non-existent `order_id`, and it does not validate business state transitions. If you need "update only an existing order currently in CREATED", you must use `IF EXISTS` / `IF status = 'CREATED'` and inspect the LWT result.

## 4. CQL INSERT/UPDATE Writes by Cell and Write Timestamp

In Cassandra, a row can consist of multiple cells. For ordinary competing mutations, each cell has a **write timestamp** used for conflict resolution. The prevailing rule is **last-write-wins by timestamp**, not "whichever request arrived later by application wall-clock" or "whichever transaction committed later" as one might assume from an RDBMS.

Example of two clients updating the same `status`:

~~~text
Client A: status = PAID      timestamp = T1
Client B: status = CANCELLED timestamp = T2

If T2 > T1, the winning state for the cell is CANCELLED,
even if request A is observed completing later than request B.
~~~

An easily missed detail: conflict resolution happens **per cell**, not necessarily per whole object/row version:

~~~text
Mutation A, timestamp T1: status = PAID, total_amount = 100
Mutation B, timestamp T2: status = CANCELLED
Mutation C, timestamp T3: total_amount = 110
~~~

A read of the row can return `status = CANCELLED` and `total_amount = 110`, combining values from multiple mutations. Cassandra does not automatically enforce a business-consistent "entity snapshot" when different writers update different columns at different times.

### 4.1. Write Timestamp Does Not Equal Business Revision

Suppose a system has a `revision` field:

~~~sql
UPDATE orders_by_id
SET status = 'PAID',
    revision = 8
WHERE order_id = ?;
~~~

If a worker later receives an old revision 7 event and runs:

~~~sql
UPDATE orders_by_id
SET status = 'CREATED',
    revision = 7
WHERE order_id = ?;
~~~

afterward, the older mutation can receive a newer write timestamp and **roll the application state backward** to revision 7. Cassandra does not inherently know that business version 8 > 7 should win.

The solution depends on requirements:

- Use a **single writer per key** with ordering guarantees, replay/recovery mechanisms, and operational controls during topology changes.
- Use **LWT comparing revision/status** on a single row when CAS is required and the cost is acceptable.
- Use an event/snapshot model with idempotency and explicit version-handling rules.
- Monitor and reconcile when multiple read models or asynchronous projectors exist.

Merely adding a `revision` column and continuing unconditional `save` calls **does not** solve race conditions.

### 4.2. Setting TIMESTAMP Manually: Power with Responsibility

CQL allows specifying a write timestamp, for example:

~~~sql
UPDATE orders_by_id
USING TIMESTAMP 1795000000000000
SET status = 'PAID'
WHERE order_id = 11111111-1111-4111-8111-111111111111;
~~~

The `TIMESTAMP` value in `USING TIMESTAMP` is in **microseconds** since the Unix epoch, unlike the CQL `timestamp` column type stored at millisecond resolution. These are two different concepts despite sharing a name.

Using arbitrary client-supplied timestamps can create hard-to-debug conflicts:

- Clock skew across writers.
- An old retry carrying a larger timestamp than a newer update.
- A future write timestamp blocking valid updates until the clock catches up.
- Equal timestamps follow internal tie-breaking rules, which do not replace business ordering.

Only choose custom timestamps when your architecture strictly defines timestamp generation ownership, writer partitioning, and recovery mechanisms. For business logic needing conditional updates, LWT/coordination is usually easier to prove correct than relying on timestamps invented by each client.

## 5. Nulls, Omitted Columns, and Tombstones During save

Suppose a Java entity:

~~~java
OrderById patch = new OrderById();
patch.setOrderId(orderId);
patch.setStatus("PAID");

// customerId, createdAt, totalAmount, and revision are not set.
repository.save(patch);
~~~

This is a very error-prone pattern. Depending on Spring Data's mapping path and write strategy, `null` properties may be included in CQL, omitted, or represented differently. If the mutation actually writes `null` to a Cassandra column, Cassandra can create a **tombstone** representing cell deletion. If the field is omitted, the old state may remain.

**Never assume that "saving a new object containing only the field to edit" equals a PATCH.** If you want to update only `status`, use `UPDATE ... SET status = ?` or an explicit update API targeting only that column.

### 5.1. Three Meanings to Distinguish

| State | Intended Meaning | Risk |
| --- | --- | --- |
| Field not sent in mutation | Leave corresponding cell unchanged | Mapping path may not behave as you expect |
| Field sent as `null` | Delete/mark cell as having no value | Generates tombstones; may wipe existing data |
| Field sent as `UNSET` (if binding path supports it) | Do not touch that cell | Not the same as null; requires understanding driver API and version |

In Java Driver operations using prepared/bound statements, Cassandra Java Driver 4.x distinguishes **set**, **null**, and **unset** states. Spring Data repositories apply their own mapping rules, so verify the generated statement in your actual version.

### 5.2. Tombstones Are Not Immediate Errors, Yet Must Be Controlled

Deleting cells, deleting rows, and TTL expiration in Cassandra can generate **tombstones**. Tombstones tell replicas that deleted data must not resurrect during synchronization. If an application continually writes nulls, deletes/reinserts, or sets improper TTLs, tombstone accumulation can cause:

- Slow reads from scanning through many deletion markers.
- Higher compaction and repair overhead.
- Increased system load on large partitions or multi-row range scans.
- Unpredictable tail latency and memory pressure.

Do not implement "create fresh" by deleting the old row and reinserting it on every save; this produces extra mutations/tombstones and still provides no transactional semantics.

## 6. TTL: Upserts Can Shift Expiration Times

Cassandra supports TTL (time-to-live) on mutations/cells. Example:

~~~sql
INSERT INTO order_drafts_by_id (
    draft_id, customer_id, status
)
VALUES (
    33333333-3333-4333-8333-333333333333,
    22222222-2222-4222-8222-222222222222,
    'DRAFT'
)
USING TTL 3600;
~~~

Assuming `order_drafts_by_id` has been created with matching columns and `draft_id` as its primary key, the written data has a one-hour lifetime under the applied TTL. After expiration, the value is treated as non-existent and physical cleanup occurs later via Cassandra's mechanisms.

### 6.1. Retries Do Not Always Preserve TTL

A first request sets a 3,600-second TTL. If the client times out even though the server wrote it, and the client retries a minute later with the same `USING TTL 3600`, the new mutation can **refresh the expiration time** of the written cells. Thus:

- Writing the same key and values twice is not necessarily side-effect-free with respect to TTL.
- Retries can extend the actual retention period.
- You must define the retention contract: expire relative to initial creation, or expire relative to the latest update?

If business rules require **expiring at a fixed point in time**, store the business expiration timestamp and design a way to derive TTL or enforce expiration checks, instead of assuming retries with a fixed TTL are always idempotent.

### 6.2. TTL Is Not "Delete Across All Read Models"

If the same order lives in three tables, setting a TTL on one table does not force the other two tables to expire simultaneously. TTLs and tombstones belong to the written data. Denormalized tables need clear lifecycle policies, especially when one table retains history longer than another.

## 7. Create-Only: INSERT IF NOT EXISTS

When business rules require **an ID to be created only once**, CQL supports conditions:

~~~sql
INSERT INTO orders_by_id (
    order_id,
    customer_id,
    status,
    total_amount,
    revision
)
VALUES (?, ?, 'CREATED', ?, 1)
IF NOT EXISTS;
~~~

Cassandra executes conditional statements using **lightweight transactions (LWT)**. This is a compare-and-set mechanism using consensus within the supported scope, and is more expensive than regular writes.

With Java Driver 4.x:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

public class CreateOrderWriter {

    private final CqlSession session;
    private final PreparedStatement createOnce;

    public CreateOrderWriter(CqlSession session) {
        this.session = session;
        this.createOnce = session.prepare(
            "INSERT INTO orders_by_id " +
            "(order_id, customer_id, status, total_amount, revision) " +
            "VALUES (?, ?, 'CREATED', ?, 1) IF NOT EXISTS");
    }

    public boolean create(
            UUID orderId,
            UUID customerId,
            BigDecimal amount) {

        BoundStatement statement =
            createOnce.bind(orderId, customerId, amount);

        ResultSet result = session.execute(statement);
        return result.wasApplied();
    }
}
~~~

Meaning:

- Result `true`: the condition held and the mutation was applied.
- Result `false`: the condition did not hold at check time; the row already existed, so it was not overwritten with the new content.
- Timeout/error while waiting for a response: **you cannot be sure whether the server applied it or not**. You must check state by key or safely retry according to the create command contract.
- If two requests attempt to create with the same ID, LWT prevents both from succeeding on the **same primary key**. It does not automatically enforce another uniqueness constraint located in a separate table/partition.

`ResultSet.wasApplied()` corresponds to the virtual `[applied]` column CQL returns for conditional statements. Applications must not treat "no exception from `session.execute`" as proof of creation; a valid `IF NOT EXISTS` statement can return `[applied] = false`.

### 7.1. What If the ID Exists but the Payload Differs?

Suppose request A creates an order with `amount = 100`, and request B uses the same `orderId` with `amount = 200`. When B gets `wasApplied() == false`, there are at least two business possibilities:

1. B is a valid retry of the same request, with a payload matching the stored data.
2. B attempts to reuse an already claimed ID for a different request with a different payload.

Do not assume both cases are "idempotent success". Read or look up a **business request ID / idempotency key** and compare the business identifier/payload according to defined rules. If the same ID has different content, return a meaningful conflict rather than silently overwriting.

### 7.2. LWT Is Not a Transaction Across the Entire Processing Flow

Creating an order row with `INSERT IF NOT EXISTS` only guarantees the condition **for the targeted row/partition**. It does not simultaneously guarantee:

- Sending a notification/email exactly once.
- Updating `orders_by_customer_month` atomically with rollback.
- Deducting inventory in another partition in an ACID transaction with order creation.
- Publishing an event to a broker exactly once in all scenarios.

For multi-step workflows, you need business idempotency, durable event mechanisms, retries, outbox/sync, or reconciliation depending on design. LWT is just one tool within that overall picture.

## 8. Conditional Updates: UPDATE IF ...

Order statuses may require a transition workflow:

~~~text
CREATED -> PAID -> SHIPPED -> COMPLETED
     \-> CANCELLED (if business rules permit)
~~~

An unconditional upsert can easily cause invalid state transitions, such as an old retry writing `CREATED` after the order is already `PAID`. Use CAS:

~~~sql
UPDATE orders_by_id
SET status = 'PAID',
    revision = 2
WHERE order_id = ?
IF status = 'CREATED' AND revision = 1;
~~~

Within the same row, Cassandra checks the condition and applies the update via LWT if satisfied. When not satisfied, the result contains `[applied] = false`, optionally along with current values depending on the query.

Java Driver example:

~~~java
PreparedStatement payIfCreated = session.prepare(
    "UPDATE orders_by_id " +
    "SET status = 'PAID', revision = 2 " +
    "WHERE order_id = ? " +
    "IF status = 'CREATED' AND revision = 1");

boolean applied = session.execute(
    payIfCreated.bind(orderId)
).wasApplied();

if (!applied) {
    // Read the latest state and decide:
    // already PAID by an earlier retry, currently CANCELLED,
    // or invalid state for this transition.
}
~~~

**Do not handle `applied = false` simply by retrying in an infinite loop.** Another client may have already transitioned the state legitimately; the application must return an appropriate outcome or execute the next workflow step per business rules.

### 8.1. IF EXISTS Does Not Replace IF status = ...

~~~sql
UPDATE orders_by_id
SET status = 'PAID'
WHERE order_id = ?
IF EXISTS;
~~~

This statement only prevents accidentally creating a non-existent row. It **does not** prevent transitioning from `CANCELLED` to `PAID` if the row already exists. When you need to assert a specific state, use CAS comparing the status/revision columns or another coordination mechanism.

### 8.2. LWT Serial Consistency Differs from Regular Consistency

The Java Driver/Cassandra distinguishes:

- **Regular consistency level:** e.g., `LOCAL_ONE`, `LOCAL_QUORUM` for ordinary reads/writes.
- **Serial consistency level:** e.g., `SERIAL` or `LOCAL_SERIAL`, used for the consensus coordination phase of conditional LWT mutations.

Do not set `SERIAL` in place of `LOCAL_QUORUM` for all ordinary `INSERT` operations. When LWT runs across multiple data centers, you must understand DC scope, fault tolerance, and business consistency requirements. LWT incurs higher round-trip/latency costs, so reserve it for write paths that truly need conditions rather than enabling it everywhere "just to be safe".

## 9. Retries, Timeouts, and Idempotency

In a distributed system, a client can experience a timeout even though the mutation was applied by some replicas or a quorum. Basic scenario:

~~~mermaid
sequenceDiagram
    participant API as Order API
    participant D as Cassandra Driver
    participant C as Cassandra Cluster

    API->>D: INSERT order O
    D->>C: Send mutation
    C-->>D: Write succeeds but response is lost
    D-->>API: Timeout / unknown outcome
    API->>D: Retry INSERT order O
    D->>C: Subsequent mutation
    C-->>D: Success
    D-->>API: Result
~~~

If both requests have the same primary key and the same values, upsert can make the **final value** match what was intended. However, not every Cassandra operation is business-idempotent:

| Operation Type | How Safe Is Retrying? |
| --- | --- |
| `INSERT` with same key, same columns, no TTL or external side effects | Often close to idempotent for final values, though write timestamps and concurrent interactions still matter |
| `UPDATE ... SET status = 'PAID'` | Often idempotent for status when there are no competing writers, though it can overwrite newer changes |
| `INSERT ... USING TTL 3600` | Retries can extend the expiration timestamp |
| `UPDATE counter = counter + 1` | **Not idempotent**; retries can increment twice |
| `UPDATE list_col = list_col + [...]` | Some list mutations are not idempotent; retries can duplicate elements |
| `INSERT IF NOT EXISTS` | Condition prevents duplicate row creation; timeouts still require verifying outcomes and distinguishing retries from conflicts |
| `UPDATE ... IF revision = n` | Suitable for revision-based coordination, but must handle CAS failures and ambiguous outcomes |

### 9.1. Driver Idempotency Differs from Business Idempotency

Java Driver 4.x has an `idempotent` flag on statements, affecting whether the driver may retry or speculatively execute according to policy. Marking a write statement as idempotent **does not automatically make it idempotent**.

For example, only mark statements whose semantics are clearly established:

~~~java
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement readById = SimpleStatement.builder(
        "SELECT order_id, status FROM orders_by_id WHERE order_id = ?")
    .addPositionalValue(orderId)
    .setIdempotent(true)
    .build();
~~~

This is a key-based read query; retrying it normally produces no write side effects. Conversely, do not enable `setIdempotent(true)` across the board for counters, list appends, competing state transitions, or writes with side effects.

### 9.2. Designing Create Requests with an Idempotency Key

Suppose an API receives:

~~~json
{
  "requestId": "req-9b1d",
  "orderId": "11111111-1111-4111-8111-111111111111",
  "customerId": "22222222-2222-4222-8222-222222222222",
  "totalAmount": "150000.00"
}
~~~

Recommended contract:

1. The client sends a stable `requestId` when retrying the same command.
2. The server associates this request with `orderId`/payload and decides how to perform a conditional write or persist processing state.
3. If the same request and payload were already processed, return the known result.
4. If the same `requestId` arrives with a different payload, return a conflict.
5. If the outcome is "unknown" due to a timeout, look up the recorded/coordinated state before retrying external side effects.
6. Maintain a reconciliation process for cases where the Cassandra write succeeded but event publishing/read-model synchronization failed.

No single Spring Data repository annotation provides a complete idempotency contract for an entire API.

## 10. Save and Primary Keys: Changing the Key Means a Different Row

Suppose the system also needs the query "latest orders of a customer in a month":

~~~sql
CREATE TABLE orders_by_customer_month (
    customer_id uuid,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY ((customer_id, month_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
~~~

An entity for the second table with a composite key:

~~~java
@PrimaryKeyClass
public class OrderByCustomerMonthKey implements Serializable {

    @PrimaryKeyColumn(
        name = "customer_id",
        ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID customerId;

    @PrimaryKeyColumn(
        name = "month_bucket",
        ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private String monthBucket;

    @PrimaryKeyColumn(
        name = "created_at",
        ordinal = 2,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private Instant createdAt;

    @PrimaryKeyColumn(
        name = "order_id",
        ordinal = 3,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.ASCENDING)
    private UUID orderId;

    // Constructors, getters, setters, equals(), hashCode()...
}

@Table("orders_by_customer_month")
public class OrderByCustomerMonth {

    @PrimaryKey
    private OrderByCustomerMonthKey key;

    @Column("status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    // Constructors, getters, setters...
}
~~~

The snippet omits imports/boilerplate; the key class must implement `equals()`/`hashCode()` across all key components.

### 10.1. Changing a Key Is Not an Ordinary Field Edit

Suppose `monthBucket` changes from `"2026-10"` to `"2026-11"` and you call `save` on an entity with the new key. Cassandra writes to the **new partition**. The row in the October partition is not automatically deleted.

The same applies if `createdAt` is a clustering key and you "adjust" the timestamp: the row at the old key address can still remain.

Design rules:

- Keep fields used as partition/clustering keys immutable after creation.
- If re-addressing is required, you must know both the old and new keys and handle writing the new row, deleting the old row, retries, and controlled tombstones.
- With query-driven tables, key changes must also be synchronized to all related read models.
- Do not call `repository.save` expecting JPA to automatically relocate the old-key row.

### 10.2. One Repository Does Not Update Multiple Tables

~~~java
orderByIdRepository.save(orderById);
~~~

does not automatically invoke:

~~~java
orderByCustomerMonthRepository.save(orderByCustomerMonth);
~~~

Spring Data Cassandra does not maintain foreign keys/relationships between two tables like JPA. If the same order is denormalized across multiple tables, the application needs a write path or projector to update them.

The practical state could be:

~~~text
orders_by_id:              status = PAID
orders_by_customer_month:  status = CREATED  (view is lagging)
~~~

These are **two separate business representations**, not necessarily caused by a lack of consistency among replicas of one table. `LOCAL_QUORUM` does not keep two separate application tables synchronized.

## 11. Do Batches Help Save Multiple Tables Like a Transaction?

Some developers try wrapping multiple statements in a batch:

~~~sql
BEGIN LOGGED BATCH
    INSERT INTO orders_by_id (
        order_id, customer_id, status, revision
    ) VALUES (?, ?, 'CREATED', 1);

    INSERT INTO orders_by_customer_month (
        customer_id, month_bucket, created_at,
        order_id, status
    ) VALUES (?, ?, ?, ?, 'CREATED');
APPLY BATCH;
~~~

CQL batches have their **own scope of guarantees and costs**. A logged batch aims to provide eventual atomic application of the mutations within the batch in Cassandra, yet:

- It does not provide RDBMS transaction-style isolation to concurrent readers.
- It cannot automatically roll back business state when non-Cassandra steps are involved.
- Cross-partition batches can increase latency and coordinator resource usage.
- It does not guarantee the entire lifecycle of read-model synchronization, replay, and event ordering.
- You should never pack thousands of partitions into a batch expecting "fast bulk inserts" as in SQL.

If multiple mutations target the **same partition**, a small batch may fit certain cases, though it still requires evaluation. Across multiple query-driven tables, an event-driven strategy with idempotent projectors, recovery, and reconciliation usually scales and observes better at high volume. The choice depends on consistency requirements and actual topology.

## 12. Consistency Level and Durability of an Upsert

Cassandra uses a keyspace replication factor (RF) and per-request consistency level (CL). They determine how many replicas must be written/read for an operation to succeed, **not as a replacement for LWT**.

Example in a data center with RF = 3:

| CL | Typical Response Requirement | Operational Meaning |
| --- | --- | --- |
| `LOCAL_ONE` | One replica in the local DC | Lower latency/replica requirement; may read stale copies |
| `LOCAL_QUORUM` | Two replicas in the local DC | Overlap between quorum reads and writes when configured properly, trading off latency/availability |
| `ALL` | All three replicas | Sensitive to a single replica failure |

An `INSERT` succeeding at `LOCAL_QUORUM` means enough acknowledgments were received for the requested CL; it does **not** mean "this key could only be created once". An `UPDATE` at a high CL can still overwrite a newer business status if the mutation carries a winning timestamp.

With multi-DC and `LOCAL_QUORUM`, an operation in DC A does not guarantee that every replica in DC B has applied the mutation at the moment the client receives success. When designing cross-DC read-after-write behavior, define clear contracts and verify topology/consistency.

### 12.1. Timeouts Do Not Concretely Determine Outcome

A driver or coordinator timeout does not necessarily mean the operation was not applied. Some replicas may have received the mutation, or the coordinator may have reached enough replicas while the response to the client was lost. The key point is **uncertain acknowledgment state**, so the workflow must know how to handle retries, look up state by key, and avoid triggering duplicate business side effects.

If you use `IF NOT EXISTS` and encounter a timeout, you cannot immediately conclude "the order was not created". If a retry gets `[applied] = false`, the initial request may have already created the row. You must compare requestId/payload to tell whether it is the same operation or a real conflict.

## 13. saveAll, Performance, and Resource Limits

Repositories provide `saveAll(…)` for multiple entities, but do not treat it as synonymous with:

- An ACID transaction across multiple entities.
- An optimal CQL batch across all partitions.
- An immediate "all-or-nothing" guarantee across multiple tables.
- An unbounded bulk-insert solution requiring no rate control.

The internal behavior of `saveAll` and how operations execute must be checked for your **Spring Data Cassandra version**. At the system level, each entity has its own partition key and mutations carry connection/replication overhead, so you must throttle throughput, watch timeouts, and prevent retry storms.

### 13.1. Optimizing a Write Workload for Query Tables

Suppose thousands of order events must be written every second:

1. **Check access patterns.** `orders_by_customer_month` needs a partition key by customer/bucket and clustering by time; avoid one global partition for the entire system.
2. **Keep mutations small.** Do not append unbounded history into huge `list` columns; each event should be a row under an appropriate key.
3. **Use prepared statements for repeated CQL.** Reduces parse/bind work and avoids manual parameter concatenation.
4. **Bound concurrency.** Too many in-flight requests can overwhelm the driver, coordinators, CPU, disk, or compaction.
5. **Measure p95/p99 and errors.** Watch latency, timeouts, unavailable exceptions, retries, tombstones, partition sizes, and cluster load.
6. **Evaluate CL and RF against SLAs.** Raising CL improves acknowledgment guarantees while increasing replica demands.
7. **Use LWT only where needed.** Routing all mutations through unnecessary CAS can significantly increase contention and latency.
8. **Reconcile read models.** When writing to multiple tables or using projectors, monitor sync lag and missing/out-of-version rows.

### 13.2. Hot Writes on the Same Partition

If all requests write to one large partition, a **hot partition** can form even when the cluster has many nodes. Growing the driver connection pool will not distribute data further if the partition key is fixed. Use appropriate bucketing/sharding, balancing write distribution against multi-partition read costs.

### 13.3. Paging in the Read Flow After save

After writing, a screen may need the "20 latest orders":

~~~sql
SELECT order_id, created_at, status
FROM orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?
LIMIT 20;
~~~

This query leverages partition/clustering keys if the schema matches. `LIMIT` caps rows, while Java Driver paging state/page size handles fetching results page by page. Do not use arbitrary SQL offsets when Cassandra is not designed for that pagination style. If the view is updated asynchronously, the list may lag behind order details right after a save.

## 14. Real-World Scenarios to Distinguish

### 14.1. "Create Order Once"

Requirement: an `orderId` may be created only once, and retries of the same request must be safe.

Approach:

- Choose a stable key/business identifier.
- Use `INSERT ... IF NOT EXISTS` when create-only on that row must be enforced.
- Tie a requestId/idempotency key to the payload.
- Inspect `[applied]`, and on timeout verify state before applying downstream effects.
- Emit events/sync read models through a mechanism supporting replay and reconciliation.

### 14.2. "Write Latest Snapshot"

Requirement: ingest state snapshots from an authoritative source where identical duplicates may arrive multiple times.

Approach:

- Upsert by a stable primary key is often suitable.
- If events carry versions, accept only newer snapshots via CAS or proper coordination.
- Prevent old retries with newer timestamps from overwriting a newer snapshot.
- If the source has multiple writers, define explicit conflict rules instead of relying on arrival order.

### 14.3. "Edit One Field"

Requirement: change `status` while keeping `amount` and `customerId` untouched.

Approach:

~~~sql
UPDATE orders_by_id
SET status = ?
WHERE order_id = ?;
~~~

If state transitions must be valid, add `IF status = ?`. Do not construct an entity with only `orderId` and `status` and assume `save` will patch without touching other fields.

### 14.4. "Write Event Log"

Requirement: append multiple events per user and time without overwriting one another.

Approach: use a table partitioned by user/bucket with clustering keys uniquely identifying events. If two events share the same primary key, upsert will cause them to collide. Choose sufficiently distinct keys, such as timestamp combined with a stable `event_id`.

### 14.5. "Count Page Views"

Requirement: increment view count by one per event.

Do not use an upsert setting `old_value + 1` after a `SELECT` as an atomic increment. CQL counters have a dedicated mechanism:

~~~sql
CREATE TABLE views_by_page (
    page_id uuid PRIMARY KEY,
    views counter
);

UPDATE views_by_page
SET views = views + 1
WHERE page_id = ?;
~~~

Counter updates are **not idempotent** on retries. If you need "each event counted exactly once", you need deduplication or aggregation from durable events; do not rely solely on `save` or driver retries.

## 15. Hands-On Verification with CQL

A test environment can use a dedicated keyspace with RF/CL suited to the test topology. The commands below demonstrate behavior; do not run them directly on production data.

### 15.1. Verifying INSERT with the Same Key

~~~sql
CREATE TABLE IF NOT EXISTS upsert_lab (
    id uuid PRIMARY KEY,
    label text,
    counter_value int,
    updated_at timestamp
);

INSERT INTO upsert_lab (id, label, counter_value)
VALUES (
    44444444-4444-4444-8444-444444444444,
    'A',
    10
);

-- Same key, sending only label:
INSERT INTO upsert_lab (id, label)
VALUES (
    44444444-4444-4444-8444-444444444444,
    'B'
);

SELECT * FROM upsert_lab
WHERE id = 44444444-4444-4444-8444-444444444444;
~~~

Expected result: the row has `label = 'B'` and `counter_value = 10`, assuming no competing mutations, TTLs, or deletes intervened. `counter_value` is just a test `int` column name, not the CQL `counter` type.

### 15.2. Verifying UPDATE on a Non-Existent Key

~~~sql
UPDATE upsert_lab
SET label = 'CREATED_BY_UPDATE'
WHERE id = 55555555-5555-4555-8555-555555555555;

SELECT * FROM upsert_lab
WHERE id = 55555555-5555-4555-8555-555555555555;
~~~

Expected result: a row/cell exists with the new label at the previously non-existent ID. This demonstrates that `UPDATE` does not inherently require an existing row.

### 15.3. Verifying IF NOT EXISTS

~~~sql
INSERT INTO upsert_lab (id, label)
VALUES (
    66666666-6666-4666-8666-666666666666,
    'FIRST'
)
IF NOT EXISTS;

INSERT INTO upsert_lab (id, label)
VALUES (
    66666666-6666-4666-8666-666666666666,
    'SECOND'
)
IF NOT EXISTS;

SELECT * FROM upsert_lab
WHERE id = 66666666-6666-4666-8666-666666666666;
~~~

Expected result: the first statement yields `[applied] = true`, the second yields `[applied] = false`, and `label` remains `FIRST` barring outside mutations.

### 15.4. Verifying IF EXISTS and Value-Based IF

~~~sql
UPDATE upsert_lab
SET label = 'SHOULD_NOT_APPLY'
WHERE id = 77777777-7777-4777-8777-777777777777
IF EXISTS;

UPDATE upsert_lab
SET label = 'FINAL'
WHERE id = 66666666-6666-4666-8666-666666666666
IF label = 'FIRST';
~~~

Expected result: the `IF EXISTS` statement for the missing ID returns not applied; the `IF label = 'FIRST'` statement for the earlier ID can be applied, changing it to `FINAL`. If another writer modified `label`, the condition may fail.

### 15.5. Verifying Delete / Tombstones

~~~sql
DELETE label FROM upsert_lab
WHERE id = 66666666-6666-4666-8666-666666666666;

SELECT * FROM upsert_lab
WHERE id = 66666666-6666-4666-8666-666666666666;
~~~

Deleting a cell removes its observable value from the row under normal conditions. Cassandra manages tombstones to prevent stale data from resurrecting from replicas still holding old values. Do not assume the record is physically purged immediately or that `SELECT` will always return the same row count after this operation when other columns still exist.

## 16. Spring Data Cassandra Lab: Choosing the Right Operation

A team builds an order service with these APIs:

- `POST /orders`: create a new order, preventing client retries from creating duplicates.
- `PATCH /orders/{id}/status`: transition status according to rules.
- `GET /orders/{id}`: fast lookup by ID.
- `GET /customers/{id}/orders`: display latest orders by month.

Tables `orders_by_id` and `orders_by_customer_month` are designed as in the examples above.

### 16.1. Step 1 — Identify the Source of Truth

Define `orders_by_id` as the primary state source for order commands; list tables are read models. Create orders using a conditional operation on `order_id` if IDs must be unique.

The creation command can use the `CreateOrderWriter` adapter with CQL `INSERT ... IF NOT EXISTS` as shown in Section 7. On success, return the created snapshot or ID to the client. When receiving `[applied] = false`, check requestId/payload and return either idempotent success or an appropriate conflict.

### 16.2. Step 2 — Conditional Status Transitions

Do not write:

~~~java
OrderById order = repository.findById(orderId).orElseThrow();
order.setStatus("PAID");
repository.save(order);
~~~

as a **CAS guarantee**, because there is a gap between reading and writing. Two requests could both read `CREATED` and then write incompatible states.

Instead use:

~~~sql
UPDATE orders_by_id
SET status = 'PAID',
    revision = 2
WHERE order_id = ?
IF status = 'CREATED' AND revision = 1;
~~~

When `[applied] = false`, handle based on the current state rather than retrying endlessly. With multiple revision stages, use the request's actual revision value and ensure the update condition matches.

### 16.3. Step 3 — Synchronize the Order List

Emit state changes from a source with appropriate durability/replay mechanisms. A worker updates `orders_by_customer_month` using the full key. Since this is a denormalized table, you must prevent older events from overwriting newer state via revisions/CAS/key-ordered coordination and reconciliation.

Do not assume a single `repository.save(orderById)` automatically updates the list table. Likewise, do not rely on the replication factor to synchronize two business tables.

### 16.4. Step 4 — Handle Timeouts and Retries

Suppose the API times out while creating an order. Before retrying external side effects, look up by `order_id`/`requestId` and determine:

- Was it already created by this exact request?
- Does the stored data match the request payload?
- Has the event/read model been emitted, or is there a replay mechanism?
- What response should be returned if another request already claimed the same ID?

Test sending the same request twice; two requests with different payloads and the same ID; two competing status updates; a revision 7 event arriving after revision 8; and timeouts before/after server application.

### 16.5. Step 5 — Measure the Right Metrics

| Metric | Why It Is Useful |
| --- | --- |
| Count of `[applied] = false` on create-only | Detects retries, ID conflicts, or reused idempotency keys |
| CAS failure rate by status/revision | Detects contention and invalid state transition commands |
| Request timeouts, unavailable errors, retries | Separates network/quorum issues from business errors |
| p95/p99 latency of normal writes vs. LWT | Balances correctness against consensus cost |
| Projection lag, count of read models with stale revision | Tracks synchronization quality across tables |
| Partition size, tombstones, compaction, read latency | Reveals schema, null/TTL, and data-overload effects |
| Count of create requests with ambiguous outcome | Validates retry workflows and reconciliation capability |

## 17. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "`repository.save` will fail if the ID already exists." | Unconditional Cassandra writes are upserts; create-only requires a condition and result check |
| "`insert` only creates and `update` only modifies, like relational SQL." | Both CQL `INSERT` and `UPDATE` can upsert |
| "`existsById` followed by `save` is enough for unique creation." | That two-step sequence has a race condition; LWT/coordination is needed if required |
| "`save` only modifies the field I just set." | Mutation scope depends on mapping and statement; PATCH needs an explicit update query |
| "`null` in an entity is definitely ignored." | It may be bound as null/tombstone depending on the write path; must be verified |
| "Writing the same value again is always completely side-effect-free." | Write timestamps, TTL, and concurrent interactions can differ |
| "Incrementing `revision` and calling `save` prevents old retries." | Cassandra does not compare business revisions automatically without a condition |
| "`LOCAL_QUORUM` automatically prevents overwrites." | CL governs replica acknowledgments, not uniqueness or business CAS |
| "Logged batches provide multi-table rollback/isolation like JPA." | Batches have specific guarantees/costs; they do not replace multi-table business transactions |
| "A timeout means the server did not write." | The outcome may be ambiguous; check state or perform idempotent retries |
| "`saveAll` is a transaction or always faster than multiple `save` calls." | Depends on implementation/version and workload; offers no ACID guarantees |
| "Changing the primary key and calling `save` deletes the old row." | It writes to a new key address; the old row must be handled separately |
| "Replication automatically keeps `orders_by_id` and `orders_by_customer_month` in sync." | Physical replicas differ from separate application-designed read models |
| "Use counters with `save` like ordinary integers." | Counters have dedicated update statements and are not retry-idempotent |

## 18. Self-Check Questions

**Question 1.** Why does running `INSERT` twice with the same primary key in Cassandra not automatically report a duplicate key error?

*Hint:* Regular `INSERT` is an upsert, with conflicts resolved per cell/write timestamp; only `IF NOT EXISTS` enforces create-only behavior.

**Question 2.** Does `CassandraTemplate.insert(entity)` automatically guarantee creation only when the key does not exist?

*Hint:* The API name expresses an INSERT operation, yet unconditional CQL INSERT remains an upsert. A condition is required to prevent duplicates.

**Question 3.** Why should "create only once" not be implemented with `existsById` followed by `save`?

*Hint:* Two clients can both observe non-existence and both write, because there is no single shared CAS operation.

**Question 4.** After `repository.save(order)` times out, can you conclude that the order does not exist?

*Hint:* No; the request may have been written while the response was lost. Verify by key/idempotency key.

**Question 5.** If `revision=8` was written successfully, why can a retry of revision 7 roll the data backward?

*Hint:* Business revisions do not automatically participate in conflict resolution; a newer cell write timestamp can win.

**Question 6.** Why can repeatedly writing `null` hurt Cassandra performance?

*Hint:* Delete mutations create tombstones; excessive tombstones increase read and compaction costs.

**Question 7.** When is `IF EXISTS` sufficient, and when do you need `IF status = ...`?

*Hint:* `IF EXISTS` only checks whether the row exists; business state transitions require comparing column values.

**Question 8.** An order appears in two different tables. Does calling `save` on one repository guarantee the other table is immediately synchronized?

*Hint:* No. These are two distinct business representations; a separate synchronization/reconciliation path is needed.

**Question 9.** Why can changing `month_bucket` in a composite key and calling `save` leave an old row behind?

*Hint:* The new key addresses a different partition; Cassandra does not automatically move or delete the row at the old key.

**Question 10.** Why is retrying `UPDATE views = views + 1` dangerous?

*Hint:* Counter updates are not idempotent; a single event can be counted twice.

**Question 11.** If `INSERT ... USING TTL 3600` is executed twice one minute apart, what can differ compared to writing once?

*Hint:* The retry can refresh the expiration timestamp of the written cells.

**Question 12.** Is `[applied] = false` on `INSERT IF NOT EXISTS` always a system error?

*Hint:* No. It indicates the condition was not met; it may be a retry of the same request or an ID conflict, which must be distinguished by business logic.

## Conclusion

`save` and `insert` are convenient Spring Data Cassandra APIs, yet correctness hinges on Apache Cassandra's semantics: **both ordinary `INSERT` and `UPDATE` are upserts**. You must not infer from method names that Cassandra always inserts fresh, forbids duplicate IDs, or provides JPA-style transactions. Mutations are processed by primary key, cell, and write timestamp; `null` values, TTLs, and retries can have major effects on data.

With **SPRING_DATA_CASSANDRA**, use `repository.save` for appropriate snapshot writes, `CassandraTemplate` or explicit CQL when choosing specific columns/conditions, `IF NOT EXISTS` for create-only, and `IF ...` for conditional state transitions. Always account for ambiguous timeouts, idempotency, business revisions, stable partition keys, paging, and read-model synchronization across tables. When these boundaries are properly verified, applications can leverage Cassandra's distributed data model while preserving required business consistency.
