# Retrieving WriteResult and Checking Whether an Operation Was Applied

In **Spring Data Cassandra**, an `INSERT`, `UPDATE`, or `DELETE` does not carry the same semantics as "insert/update/delete exactly one record" in many relational database systems. Cassandra commonly performs **upserts**: writing with the same primary key can overwrite existing data; `UPDATE` can create data if the key does not exist; and `DELETE` emits a delete mutation even when the target row never existed.

When an application needs to know **whether a write condition was satisfied**—such as "create the order only if it does not already exist" or "update the order only if its version is still 3"—Spring Data Cassandra provides the **`WriteResult`** type, its subclass **`EntityWriteResult<T>`**, and the **`wasApplied()`** method. This mechanism is particularly useful when using **lightweight transactions (LWT)** with CQL `IF NOT EXISTS`, `IF EXISTS`, or `IF column = value`.

The single most important point of this lesson: **`wasApplied() == true` on an unconditional write does not prove a row was newly created, its content changed, or an old row previously existed**. With Cassandra Driver 4.x, `wasApplied()` defaults to `true` for **unconditional** statements. Only when a query actually includes a CQL condition does this value reflect whether the condition passed or failed.

This lesson belongs to the **CassandraTemplate** chapter of **SPRING_DATA_CASSANDRA**. Examples focus on the synchronous API of Spring Data Cassandra 4.5.x and Apache Cassandra with CQL LWT support; when using another Spring Boot/Spring Data version, check the JavaDocs for your deployed version.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the return value of `CassandraTemplate.insert(entity)` from `insert(entity, InsertOptions)`.
2. Identify when you receive `WriteResult`, `EntityWriteResult<T>`, `boolean`, or the entity itself.
3. Use `InsertOptions`, `UpdateOptions`, and `DeleteOptions` to enable CQL conditions.
4. Use `wasApplied()` to interpret **conditional** results accurately and avoid false conclusions on normal writes.
5. Read `getRows()`, `getExecutionInfo()`, and `getEntity()` for their intended purposes.
6. Design handling branches for **applied / condition not met / error or unknown outcome**.
7. Understand LWT overhead, retry risks, and how to verify outcomes in a distributed environment.

## 2. What Is WriteResult and Where Does It Come From?

`WriteResult` lives in package:

```java
import org.springframework.data.cassandra.core.WriteResult;
```

According to the Spring Data Cassandra 4.5 API, the key methods are:

| Method | Return Value | Meaning |
|---|---|---|
| `wasApplied()` | `boolean` | Applied status returned by the driver/CQL; decisive for **conditional mutations** |
| `getRows()` | `List<Row>` | Information rows returned from the write result, especially useful when an LWT condition fails |
| `getExecutionInfo()` | `List<ExecutionInfo>` | Execution metadata from the Java driver for observability/troubleshooting |
| `WriteResult.of(ResultSet)` | `WriteResult` | Wraps a Java driver `ResultSet` into Spring Data's write result type |

`EntityWriteResult<T>` **extends** `WriteResult` and adds:

```java
T getEntity();
```

`getEntity()` is the entity object associated with the write operation (the object passed through mapping), **not a guarantee that Spring Data just ran a SELECT to reload the latest row from Cassandra**. When an `IF NOT EXISTS` condition fails, do not use `getEntity()` to infer what data is currently stored on the server.

### 2.1. Not Every Overload Returns WriteResult

In Spring Data Cassandra 4.5's `CassandraOperations` API:

| Call | Return Type | When to Use |
|---|---|---|
| `insert(entity)` | `T` | Write entity with default semantics; no `wasApplied()` to inspect |
| `insert(entity, InsertOptions)` | `EntityWriteResult<T>` | Need options, conditional insert, or write metadata |
| `update(entity)` | `T` | Write entity fields with default semantics |
| `update(entity, UpdateOptions)` | `EntityWriteResult<T>` | Conditional update, TTL/consistency, or metadata |
| `delete(entity)` | `void` | Delete entity with default semantics |
| `delete(entity, DeleteOptions)` | `WriteResult` | Conditional delete or need metadata |
| `update(Query, Update, Class<?>)` | `boolean` | Update via `Query`/`Update`; reflects statement applied status |
| `delete(Query, Class<?>)` | `boolean` | Delete via `Query`; reflects statement applied status |
| `execute(Statement<?>)` | Driver `ResultSet` | When running prepared/CQL statements and handling results directly |

Therefore, the following code has the **wrong return type**:

```java
// WRONG: insert(entity) returns the entity, not WriteResult.
WriteResult result = template.insert(order);
```

To obtain detailed results, choose the overload accepting options:

```java
EntityWriteResult<OrderStatus> result =
    template.insert(order, InsertOptions.empty());
```

However, `InsertOptions.empty()` **does not enable any condition**. If you want to check "create only if not already present," you must explicitly enable `IF NOT EXISTS`. That is the difference between **having result metadata** and **enforcing a business precondition**.

## 3. When Does Cassandra Return [applied]?

Consider a simple table:

```sql
CREATE KEYSPACE IF NOT EXISTS sdc_write_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS sdc_write_lab.order_status_by_id (
    order_id uuid PRIMARY KEY,
    status text,
    version int,
    updated_at timestamp
);
```

`SimpleStrategy` with replication factor 1 here is **only for a single-node lab**. In multi-datacenter production, configure proper replication strategy, consistency, and LWT operations.

`order_id` is the sole partition key. Every read/write example using this key has a targeted access path; no `ALLOW FILTERING` is required. `status` and `version` are regular columns.

### 3.1. Normal Write: Unconditional

```sql
INSERT INTO sdc_write_lab.order_status_by_id (
    order_id, status, version, updated_at
) VALUES (
    11111111-1111-1111-1111-111111111111,
    'CREATED', 1, '2026-11-25T10:00:00Z'
);
```

If run again with the same primary key and `status = 'PAID'`, Cassandra does not create a second row. It performs a mutation/upsert on the same key.

An `UPDATE` without `IF` can also apply to a key that does not exist yet:

```sql
UPDATE sdc_write_lab.order_status_by_id
SET status = 'CREATED', version = 1
WHERE order_id = 22222222-2222-2222-2222-222222222222;
```

Even without a prior row, Cassandra creates new data in that partition. Likewise, deleting a non-existent key is not an error by default. Thus, **a successful normal write does not mean "an existing row was updated or deleted."**

### 3.2. Conditional Write: LWT and [applied]

```sql
INSERT INTO sdc_write_lab.order_status_by_id (
    order_id, status, version
) VALUES (
    33333333-3333-4333-8333-333333333333,
    'CREATED', 1
) IF NOT EXISTS;
```

When `cqlsh` executes this statement:

- If no row with that `order_id` **exists yet**, the result returns `[applied] = true` and the mutation is applied.
- If a row **already exists**, the result returns `[applied] = false`; Cassandra rejects the conditional write and may return current column values in the CQL result set.

Running the same `INSERT ... IF NOT EXISTS` again yields `[applied] = false` once the first call created the row and no delete intervened.

Comparison:

| Statement | `wasApplied()` | What Can Be Concluded |
|---|---|---|
| `INSERT ...` without `IF` | Normally `true` | Not rejected by LWT; **does not tell whether a row existed before** |
| `UPDATE ...` without `IF` | Normally `true` | Mutation processed on write path; **does not tell whether old values differed** |
| `DELETE ...` without `IF` | Normally `true` | Does not prove a row existed beforehand |
| `INSERT ... IF NOT EXISTS` | `true` | Non-existence condition passed; write was accepted |
| `INSERT ... IF NOT EXISTS` | `false` | Condition failed; no row was created by this write |
| `UPDATE ... IF EXISTS` | `true` | Row existed and condition was satisfied |
| `UPDATE ... IF version = 3` | `false` | Version precondition failed; conditional mutation was not applied |

**Do not treat `wasApplied()` as a check for global freshness or absolute durability across every replica.** It reflects the operation response under the chosen consistency/protocol, not a cluster-wide point-in-time snapshot.

### 3.3. Outcome Branching Flow

```mermaid
flowchart TD
    A["Send CassandraTemplate command"] --> B{"Normal response received?"}
    B -->|"No: timeout/exception"| C["State may be unknown<br/>handle safe retry/reconciliation"]
    B -->|Yes| D{"Does statement have IF condition?"}
    D -->|No| E["wasApplied usually true<br/>do not infer row previously existed"]
    D -->|Yes| F{"wasApplied()?"}
    F -->|true| G["Condition accepted"]
    F -->|false| H["Conflict / precondition not met"]
    H --> I["Return 409/412 or re-read to determine state"]
```

A network error or timeout **is not equivalent** to `wasApplied() == false`. Upon timeout, the server may have completed the operation while the response was lost in transit; recovery or reconciliation logic is required.

## 4. Mapping the Table to a Java Entity

Example `OrderStatus.java`:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("order_status_by_id")
public class OrderStatus {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("status")
    private String status;

    @Column("version")
    private Integer version;

    @Column("updated_at")
    private Instant updatedAt;

    public OrderStatus() {
    }

    public OrderStatus(UUID orderId, String status,
                       Integer version, Instant updatedAt) {
        this.orderId = orderId;
        this.status = status;
        this.version = version;
        this.updatedAt = updatedAt;
    }

    public UUID getOrderId() {
        return orderId;
    }

    public void setOrderId(UUID orderId) {
        this.orderId = orderId;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public Integer getVersion() {
        return version;
    }

    public void setVersion(Integer version) {
        this.version = version;
    }

    public Instant getUpdatedAt() {
        return updatedAt;
    }

    public void setUpdatedAt(Instant updatedAt) {
        this.updatedAt = updatedAt;
    }
}
```

This assumes `CqlSession`/Spring Boot is configured with default keyspace `sdc_write_lab`. If the application uses a different keyspace, configure the session/mapping or select the keyspace properly; `@Table("order_status_by_id")` does not create the keyspace automatically.

**Note:** the `version` field here is an **application-managed regular column**, not automatic optimistic locking. Only when the write statement **actually includes `IF version = oldVersion`** does Cassandra check the version.

## 5. INSERT IF NOT EXISTS: Creating a Row Only If Absent

### 5.1. Enabling the Condition with InsertOptions

Spring Data Cassandra 4.5 provides the builder:

```java
InsertOptions.builder()
    .withIfNotExists()
    .build();
```

Complete service example:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.EntityWriteResult;
import org.springframework.data.cassandra.core.InsertOptions;
import org.springframework.stereotype.Service;

@Service
public class OrderCreateService {

    private final CassandraTemplate template;

    public OrderCreateService(CassandraTemplate template) {
        this.template = template;
    }

    public boolean createIfAbsent(UUID orderId) {
        OrderStatus entity = new OrderStatus(
            orderId, "CREATED", 1, Instant.now()
        );

        InsertOptions options = InsertOptions.builder()
            .withIfNotExists()
            .build();

        EntityWriteResult<OrderStatus> result =
            template.insert(entity, options);

        return result.wasApplied();
    }
}
```

When calling `createIfAbsent(id)` twice consecutively without concurrent deletes or writes:

- First call: `true` if the row did not exist.
- Second call: `false` because the row already exists.

The condition enforces **create-if-absent** at the Cassandra layer. Calling plain `template.insert(entity)` has no `IF NOT EXISTS` and can upsert an existing row. Distinguish the two carefully.

### 5.2. Classifying Outcomes at the API Layer

An HTTP service might define:

| Result | Common Business Handling |
|---|---|
| `wasApplied() == true` | Created successfully; return `201 Created` if appropriate |
| `wasApplied() == false` | Key already exists per condition; consider `409 Conflict` |
| Timeout or other exception | Cannot conclude via `wasApplied`; log with correlation ID and reconcile |

**If the API uses an idempotency key:** `wasApplied() == false` on a retry may mean **this very request already created the data before the client timed out**, not necessarily a conflict with another request. Design dedicated retry/idempotency handling to distinguish them instead of blindly returning `409`.

LWT checks conditions for the targeted key, yet **does not create a SQL-style multi-table/multi-partition transaction**. If order creation also writes `orders_by_customer`, statistics tables, and publishes events, the application still needs idempotency, retries, and reconciliation.

## 6. UPDATE IF EXISTS: Updating Only Existing Rows

### 6.1. Enabling the Existence Condition

`UpdateOptions` provides `withIfExists()`:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.EntityWriteResult;
import org.springframework.data.cassandra.core.UpdateOptions;

public class OrderExistenceUpdater {

    private final CassandraTemplate template;

    public OrderExistenceUpdater(CassandraTemplate template) {
        this.template = template;
    }

    public boolean updateIfPresent(UUID orderId) {
        OrderStatus entity = new OrderStatus(
            orderId, "PAID", 2, Instant.now()
        );

        UpdateOptions options = UpdateOptions.builder()
            .withIfExists()
            .build();

        EntityWriteResult<OrderStatus> result =
            template.update(entity, options);

        return result.wasApplied();
    }
}
```

Meaning:

- `true`: `IF EXISTS` passed and the mutation was applied.
- `false`: the target row did not exist per the CQL condition, so the update was rejected.
- **Without `IF EXISTS`:** `UPDATE` can create a new row at that key under upsert semantics. `wasApplied()` will not distinguish "row already existed" from "new row created."

`IF EXISTS` **does not prevent lost updates**. If two requests both read `status = CREATED` and concurrently write different statuses, both satisfy "row exists" and the later timestamp overwrites the earlier write. To prevent concurrent update conflicts, condition on current values such as `IF version = ?`.

### 6.2. Versioned UPDATE: Compare-and-Set

Suppose a row has `version = 1`, and two tasks attempt to modify it concurrently:

```sql
UPDATE sdc_write_lab.order_status_by_id
SET status = 'PAID',
    version = 2,
    updated_at = '2026-11-25T10:10:00Z'
WHERE order_id = 11111111-1111-1111-1111-111111111111
IF version = 1;
```

One task satisfies the condition and succeeds; the second task, checking the stale version after the first mutation completes, receives `[applied] = false` (assuming no other write reverted the version). This detects **stale writes** on the same row.

In Spring Data Cassandra 4.5, `UpdateOptions` offers `ifCondition(CriteriaDefinition)`. Example:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.EntityWriteResult;
import org.springframework.data.cassandra.core.UpdateOptions;
import org.springframework.data.cassandra.core.query.Criteria;

public class OrderVersionUpdater {

    private final CassandraTemplate template;

    public OrderVersionUpdater(CassandraTemplate template) {
        this.template = template;
    }

    public boolean changeStatus(
        UUID orderId, int expectedVersion, String nextStatus
    ) {
        OrderStatus next = new OrderStatus(
            orderId,
            nextStatus,
            expectedVersion + 1,
            Instant.now()
        );

        UpdateOptions options = UpdateOptions.builder()
            .ifCondition(Criteria.where("version").is(expectedVersion))
            .build();

        EntityWriteResult<OrderStatus> result =
            template.update(next, options);

        return result.wasApplied();
    }
}
```

When `version = expectedVersion` is false, no mutation is applied. When true, Cassandra writes `version = expectedVersion + 1` along with the mapped entity fields. Make sure incrementing the version and updating the status happen inside **the same conditional mutation**.

**Important:** this example assumes `version` is always initialized at row creation and every valid write path obeys the version-increment rule. Unconditional writes elsewhere can bypass and break CAS invariants.

### 6.3. Distinguishing IF EXISTS from IF version = ...

| Condition | Checks | Does Not Guarantee |
|---|---|---|
| `IF EXISTS` | Row currently exists per condition | No other writer modified values since the app read it |
| `IF version = 1` | Current `version` equals 1 | Business invariants outside this row, or side effects in other tables |
| No `IF` | Checks no precondition | Row previously existed or values actually changed |

A service may return `409 Conflict` when CAS fails and let the client re-read current state before retrying. For payments or sensitive workflows, define explicit conflict handling instead of blindly overwriting data to "force a retry to succeed."

## 7. DELETE IF EXISTS: Do Not Confuse with Normal Delete

`CassandraTemplate.delete(entity)` returns `void`; you cannot call `wasApplied()` on it. To obtain a `WriteResult` and check preconditions, use the overload taking `DeleteOptions`:

```java
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.DeleteOptions;
import org.springframework.data.cassandra.core.WriteResult;

public class OrderDeleteService {

    private final CassandraTemplate template;

    public OrderDeleteService(CassandraTemplate template) {
        this.template = template;
    }

    public boolean deleteIfPresent(OrderStatus entity) {
        DeleteOptions options = DeleteOptions.builder()
            .withIfExists()
            .build();

        WriteResult result = template.delete(entity, options);

        return result.wasApplied();
    }
}
```

- `true`: existence condition passed and deletion was applied.
- `false`: condition not met; conditional delete did not apply.
- `template.delete(entity, DeleteOptions.empty())` still returns `WriteResult`, yet is an **unconditional** delete; `wasApplied()` is normally `true` even if the row never existed.

To avoid deleting a newer version accidentally, use `DeleteOptions.builder().ifCondition(Criteria.where("version").is(expectedVersion))` per the matching API; do not rely solely on `IF EXISTS` when optimistic concurrency control is intended.

Cassandra writes deletion markers (**tombstones**) and resolves deletions via distributed compaction, so `wasApplied() == true` does not mean physical bytes immediately disappear from every SSTable.

## 8. getRows(), getExecutionInfo(), and getEntity(): Reading the Right Information

### 8.1. getRows() When LWT Is Not Applied

When an `INSERT ... IF NOT EXISTS` is rejected, CQL may return a row containing `[applied] = false` along with the existing values. `WriteResult.getRows()` gives access to the row list returned by the driver:

```java
EntityWriteResult<OrderStatus> result =
    template.insert(order, InsertOptions.builder()
        .withIfNotExists()
        .build());

if (!result.wasApplied()) {
    // Inspect metadata rows / current values returned by the server.
    int rowCount = result.getRows().size();

    // Do not assume every CQL statement/version returns all entity columns.
    // If latest state is needed for business decisions,
    // re-read by primary key at the appropriate consistency level.
}
```

**Do not assume** `getRows().get(0)` always holds a complete entity with `status`, `version`, and `updated_at` in a fixed column order. Returned row shape varies by conditional statement type and server version; inspect column definitions if processing deeply.

When a normal unconditional mutation succeeds, `getRows()` typically carries no written row data. It does not substitute for a `SELECT` or dedicated readback.

### 8.2. getExecutionInfo() for Observability

`getExecutionInfo()` exposes Java driver execution metadata, useful for investigating coordinators, server warnings, query/paging info, and driver details.

```java
WriteResult result = template.delete(
    entity, DeleteOptions.builder().withIfExists().build()
);

int executionInfoCount = result.getExecutionInfo().size();
boolean applied = result.wasApplied();
```

`ExecutionInfo` is not proof that "every replica permanently persisted this value." To check conditional acceptance, inspect `wasApplied()`; to verify stored data after a write, issue an explicit read query at the appropriate consistency level.

When logging in production, never dump sensitive CQL values, secrets, or row payloads just to debug LWTs. Log correlation IDs, operation type, masked/hashed keys per policy, latency, and applied status instead.

### 8.3. getEntity() Is Not a Read-After-Write Result

`EntityWriteResult<T>.getEntity()` returns the entity associated with the operation. It helps keep a reference to input data, but:

- It does not prove the values were **persisted**, especially when `wasApplied() == false`.
- It is not the result of a `SELECT` from the server after mutation.
- It does not reliably reflect server-generated or externally modified fields without reloading.

If an API must return canonical state after a successful CAS, decide explicitly whether a follow-up `SELECT` is needed. In a distributed system, a read-after-write must also consider consistency, TTL, and concurrent writers.

## 9. Getting WriteResult When Using Direct CQL or the Driver

Not every operation maps cleanly to an entity update. For specialized CQL, execute with the Java driver to obtain a `ResultSet` and wrap it into `WriteResult`:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

import org.springframework.data.cassandra.core.WriteResult;

public class ConditionalOrderWriter {

    private final CqlSession session;
    private final PreparedStatement insertIfAbsent;

    public ConditionalOrderWriter(CqlSession session) {
        this.session = session;
        this.insertIfAbsent = session.prepare("""
            INSERT INTO sdc_write_lab.order_status_by_id
                (order_id, status, version)
            VALUES (?, ?, ?) IF NOT EXISTS
            """);
    }

    public boolean create(UUID orderId, String status) {
        ResultSet raw = session.execute(
            insertIfAbsent.bind(orderId, status, 1)
        );

        WriteResult result = WriteResult.of(raw);
        return result.wasApplied();
    }
}
```

This pattern works well when you need explicit control over CQL, bind markers, and conditional clauses. **Prepared statements** prevent concatenating user input into CQL strings while reusing statement metadata on the driver.

If you already have `CassandraTemplate`, you can call `template.execute(Statement<?>)` to get a `ResultSet`, though that **does not add preconditions automatically**. For `wasApplied()` to reflect a business precondition, the CQL must include `IF ...`.

In Spring Boot, `CqlSession` is configured and lifecycle-managed by the framework. Never create a new `CqlSession` per request just to inspect `wasApplied()`.

## 10. LWT Enforces Conditions Properly, with Trade-offs

Cassandra LWTs provide compare-and-set semantics via a consensus protocol (commonly described as Paxos-based), adding replica coordination rounds before accepting a conditional write. Consequently, LWTs have **higher latency and coordination cost than regular writes**.

| Scenario | Consider LWT? | Reason |
|---|---|---|
| Creating a unique key without overwriting | Yes: `INSERT IF NOT EXISTS` | Concurrent requests racing for the same key need a clear winner |
| Version-guarded state transition | Yes: `IF version = expected` | Detects stale writes on the same row |
| Event/log writes with pre-unique IDs and app-level idempotency | Probably not | Standard writes are much cheaper |
| Extremely high-throughput bulk updates per second | Evaluate carefully | LWT raises latency and contention |
| Transactions across multiple partitions/tables | Insufficient | Single-mutation LWT does not replace multi-table transactions |

### 10.1. Consistency Level and Serial Consistency

A Cassandra write has a **regular consistency level** such as `LOCAL_QUORUM`. Conditional mutations also involve **serial consistency** (`SERIAL` or `LOCAL_SERIAL` in valid topologies). Spring Data's `InsertOptions`, `UpdateOptions`, and `DeleteOptions` builders support configuring the corresponding consistency options.

Never copy `LOCAL_SERIAL` blindly into every environment. Understand your replication strategy, local datacenter, replica counts, and failure behavior when a datacenter or replica goes down. Consistency settings affect availability and latency for both LWTs and subsequent reads.

### 10.2. Contention on the Same Partition Key

If many requests continuously issue LWTs against the same `order_id`, key contention increases retries, latency, and timeouts. Cassandra distributes partitions by token, yet a **hot partition or hot row** does not gain infinite throughput simply by adding nodes.

Use LWTs only for essential invariants, measure p95/p99 latency and rejection rates, and reconsider your domain architecture if contention spikes.

### 10.3. Do Not Assume Every LWT Is Idempotent

A conditional CAS behaves differently when **re-executed**. For example:

1. Client sends `INSERT ... IF NOT EXISTS`; server applies it, but the response is lost.
2. Client retries the exact same statement.
3. Server returns `[applied] = false` because the row now exists.

Receiving `false` on the second attempt does not prove the first attempt **failed**. Thus, if an API promises "retrying returns the same result," use an idempotency key / operation ID and verify stored state rather than relying solely on the final `wasApplied()`.

Similarly, `UPDATE ... IF version = 1` succeeds once and bumps `version` to `2`; a retry sees `false`. Distinguish a genuine conflict from another client versus an operation that already completed prior to timeout.

## 11. Designing Proper Error Flows for Applications

### 11.1. Three States to Handle

Distinguish clearly:

- **APPLIED:** server responded `wasApplied() == true` for a conditional mutation.
- **NOT_APPLIED:** server responded `wasApplied() == false`, meaning the condition failed.
- **UNKNOWN/ERROR:** command hit a timeout, connection loss, or other exception before receiving a definitive outcome; the mutation may or may not have applied.

Do not collapse all outcomes into `boolean false`. Doing so causes unsafe retries, misleading errors, and duplicate side effects.

Code illustrating explicit outcome branches:

```java
import org.springframework.dao.DataAccessException;
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.EntityWriteResult;
import org.springframework.data.cassandra.core.InsertOptions;

public class OrderOutcomeService {

    public enum CreateOutcome {
        CREATED, ALREADY_EXISTS, UNKNOWN
    }

    private final CassandraTemplate template;

    public OrderOutcomeService(CassandraTemplate template) {
        this.template = template;
    }

    public CreateOutcome tryCreateOrder(OrderStatus order) {
        InsertOptions options = InsertOptions.builder()
            .withIfNotExists()
            .build();

        try {
            EntityWriteResult<OrderStatus> result =
                template.insert(order, options);

            return result.wasApplied()
                ? CreateOutcome.CREATED
                : CreateOutcome.ALREADY_EXISTS;

        } catch (DataAccessException exception) {
            // Illustrates state classification only; classify specific errors.
            // Do not blindly retry when mutation status is unknown.
            return CreateOutcome.UNKNOWN;
        }
    }
}
```

**This snippet only illustrates outcome classification**, not complete error handling: some exceptions are known to be non-executable (e.g., mapping/schema errors) and must not be treated as unknown and retried. In production, classify exceptions, log safely, monitor timeouts, and retry only according to the write's idempotency semantics.

For HTTP write APIs, consider:

| Situation | Suggested HTTP Response |
|---|---|
| Conditional create applied | `201 Created` |
| Key already exists / version mismatch | `409 Conflict` or `412 Precondition Failed` per API contract |
| Network/timeout with unknown outcome | `503 Service Unavailable`/`504 Gateway Timeout` or uncertain processing status with operation ID |
| Request schema/mapping/validation error | Corresponding error; **do not** mislabel as an LWT conflict |

Avoid forcing one HTTP status onto every failure; keep business preconditions and retryability clear.

### 11.2. When Should You Re-Read?

Re-reading is helpful when:

- CAS fails and you need to return the current state to the client.
- You need to distinguish your own retry from another request that created the same ID.
- After a timeout, you reconcile state from a coordinator/replica at suitable consistency.
- You need server-mapped data rather than the input object.

However, re-reading also has a race: another writer may mutate the row **after** your read. If you need stale-write protection, never replace CAS with "`SELECT` followed by an unconditional `UPDATE`"; concurrent updates can interleave between those two statements.

## 12. When Is WriteResult Unnecessary?

Not every CRUD operation needs `wasApplied()`.

- **Intentional upsert writes**, where the same primary key is idempotent given suitable data/timestamps: `template.insert(entity)` or `repository.save(entity)` works fine with an explicit retry policy.
- **Idempotent deletes** aiming for "ensure the row is gone": an unconditional `DELETE` fulfills the intent without checking prior existence.
- **Read-only queries**: use `select`, `selectOneById`, or repository queries; `WriteResult` does not apply.
- **Batch write jobs**: a batch's `WriteResult` does not make arbitrary multi-table mutations act like an isolated SQL transaction.

When business rules truly require "no duplicate creation" or "update only the current version," applied-status APIs express those semantics accurately.

### 12.1. Do Not Confuse WriteResult with Affected Row Count

In JDBC/RDBMS, `UPDATE ... WHERE ...` reports an affected row count. In Cassandra:

- `wasApplied()` reflects **statement/CQL condition status**, not a row count.
- `getRows().size()` is not the count of written rows.
- `getEntity()` is not an updated row count or a post-write server copy.
- `getExecutionInfo()` is not the count of replicas that durably persisted the write.

If business metrics need to count successful state transitions, increment metrics or emit events **only after confirming the LWT applied**, with idempotency to avoid double-counting on retries. Never use the returned row list size as a mutation count.

## 13. Hands-On Verification with cqlsh

To verify behavior independently of Java mapping, run the following steps sequentially in a **lab environment**:

### 13.1. Step 1: Conditional Row Creation

```sql
INSERT INTO sdc_write_lab.order_status_by_id
(order_id, status, version)
VALUES (
    99999999-9999-9999-9999-999999999999,
    'CREATED', 1
) IF NOT EXISTS;
```

**Expected:** `[applied] = true` if the row did not exist.

### 13.2. Step 2: Repeat the Exact Same Command

Run the exact `INSERT ... IF NOT EXISTS` again.

**Expected:** `[applied] = false` because the primary key already has a row. Inspect current data:

```sql
SELECT order_id, status, version
FROM sdc_write_lab.order_status_by_id
WHERE order_id = 99999999-9999-9999-9999-999999999999;
```

### 13.3. Step 3: Update with Matching Version

```sql
UPDATE sdc_write_lab.order_status_by_id
SET status = 'PAID', version = 2
WHERE order_id = 99999999-9999-9999-9999-999999999999
IF version = 1;
```

**Expected:** `[applied] = true`; the row now has `version = 2`.

### 13.4. Step 4: Attempt Update with Stale Version

```sql
UPDATE sdc_write_lab.order_status_by_id
SET status = 'CANCELLED', version = 2
WHERE order_id = 99999999-9999-9999-9999-999999999999
IF version = 1;
```

**Expected:** `[applied] = false`; data remains unchanged because the condition failed.

### 13.5. Step 5: Conditional Delete

```sql
DELETE FROM sdc_write_lab.order_status_by_id
WHERE order_id = 99999999-9999-9999-9999-999999999999
IF EXISTS;
```

**Expected:** `[applied] = true` on the first run; repeating it yields `false` unless a concurrent write recreated the row.

### 13.6. Step 6: Contrast with Unconditional Delete

```sql
DELETE FROM sdc_write_lab.order_status_by_id
WHERE order_id = 99999999-9999-9999-9999-999999999999;
```

An unconditional delete succeeds even when the row is already absent. This shows why `wasApplied()` on a normal write cannot substitute for `IF EXISTS`.

**Note:** if data remains from a previous lab run, Step 1 may return `false`. Never delete real data to match expected output; use a fresh test UUID in your own lab keyspace.

## 14. Performance and Monitoring WriteResult in Production

### 14.1. Measure Both Condition Successes and Failures

Recommended metrics:

| Metric | Meaning |
|---|---|
| `conditional_write_applied_total` | LWT mutations reported as applied |
| `conditional_write_rejected_total` | Mutations returning `wasApplied() == false` |
| `conditional_write_unknown_total` | Timeouts/errors with unknown outcome |
| `conditional_write_latency_ms` | p50/p95/p99 latency of LWTs |
| `conditional_write_contention` | Signals of multiple requests contending on the same key |
| `retry/reconciliation_total` | Count of retries/reconciliations after errors |

These are **suggested application-level metric names**, not a promise that Cassandra or Spring Data emits metrics with those exact names automatically.

### 14.2. Do Not Overuse LWT

LWT adds replica coordination rounds, so adding `IF EXISTS` merely to "check whether a row exists" on every write creates unnecessary load. Ask:

- Which invariant must be protected? Duplicate keys, version conflicts, or just auditing?
- Can a standard **idempotent** write meet business needs?
- Is there frequent contention on the same partition key?
- On timeout, does the system carry an operation ID for reconciliation?
- Are LWT rejections caused by clients repeatedly sending stale state?

Never tweak consistency levels or raise timeouts blindly when facing LWT contention. Measure and inspect access patterns and partition keys first.

### 14.3. Do Not Use Conditional Writes to Compensate for a Poor Data Model

If a request updates an order status by `order_id`, `order_status_by_id` with partition key `order_id` fits naturally. If an application tries to update millions of orders filtered by `status` in one statement, adding `IF EXISTS` will not turn a regular column into a targeted query path. Design dedicated tables/queries and batch jobs separately.

`WriteResult` does not fix Cassandra issues like oversized partitions, wide scans, cursorless paging, TTL/tombstones, or inconsistent read models across denormalized tables.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "`insert(entity)` returns `WriteResult`." | It returns `T`; for detailed results, use `insert(entity, InsertOptions)`. |
| "Having `WriteResult` lets `wasApplied` check whether the row is new." | You must use conditional CQL. Unconditional writes default to applied true. |
| "`UPDATE` succeeding means the old row existed." | Cassandra normally upserts; use `IF EXISTS` if that is an invariant. |
| "`IF EXISTS` prevents lost updates." | It checks existence only; use `IF version = ...` or an equivalent condition to guard versions. |
| "`getEntity()` is the row just persisted on the server." | It is the entity associated with the request, not a default readback. |
| "`getRows().size()` is the number of affected rows." | No. It holds statement response rows (especially when LWT did not apply). |
| "`wasApplied == false` and timeout mean the same thing." | No. False means a condition failed; timeout leaves mutation status unknown. |
| "LWT is a multi-table SQL transaction." | No. A single conditional mutation does not give arbitrary isolation/atomicity across multiple read models. |
| "Retrying `IF NOT EXISTS` and getting false means the first attempt failed." | The first attempt may have succeeded, and the retry observed the existing row. |
| "Use LWT on every INSERT for safety." | LWT has real overhead; reserve it for invariants truly requiring conditional checks. |

## 16. Exercises and Self-Check

### Exercise 1: Classify Return Types

Given these statements:

```java
template.insert(entity);
template.insert(entity, InsertOptions.empty());
template.update(entity, UpdateOptions.empty());
template.delete(entity);
template.delete(entity, DeleteOptions.empty());
```

Identify which calls return `T`, `EntityWriteResult<T>`, `WriteResult`, or `void`.

**Answer:** Respectively `T`, `EntityWriteResult<T>`, `EntityWriteResult<T>`, `void`, and `WriteResult`.

### Exercise 2: Interpreting applied on Normal Writes

`template.insert(entity, InsertOptions.empty())` is called twice with the same primary key; both return `wasApplied() == true`. Can you conclude two distinct rows were created?

**Answer:** No. Cassandra has upsert semantics. One key identifies one logical row; `true` on an unconditional write does not indicate prior existence.

### Exercise 3: Unique Order Creation

Write a service using `InsertOptions.builder().withIfNotExists().build()`. The first call yields `wasApplied() == true`, and the second yields `false`.

**Question:** If the first call timed out even though the server actually persisted the row, how should the second call be handled?

**Hint:** Reconcile by operation ID/idempotency key and re-read by primary key before declaring a conflict.

### Exercise 4: Versioned Updates

A row has `status = 'CREATED'` and `version = 3`. Two concurrent requests both try to change status with `expectedVersion = 3`. Use `UpdateOptions.ifCondition(Criteria.where("version").is(3))` and increment version to 4.

**Guiding answer:** Only the conditional mutation evaluated first succeeds; the other returns `false` unless another write reverted version back to 3.

### Exercise 5: Checking Deletes

With `DeleteOptions.builder().withIfExists().build()`, delete an existing row and then delete it again. Compare `wasApplied()` against an **unconditional** delete.

**Answer:** The first conditional delete returns `true` and the second `false`; an unconditional delete may report `true` even when the row is already absent.

### Exercise 6: Diagnosing Error Branches

An app encounters `WriteTimeoutException` after `INSERT IF NOT EXISTS`. The team wants to treat it as `wasApplied == false` and retry continuously.

**Question:** What is wrong with that?

**Hint:** Without an applied response, the outcome is unknown; uncontrolled retries can misclassify a completed request as a conflict or trigger duplicate side effects. Classify timeouts and reconcile.

### Quick Quiz

1. **Which package contains `WriteResult`?** `org.springframework.data.cassandra.core`.
2. **How do you get `EntityWriteResult<T>` from an INSERT?** `CassandraTemplate.insert(entity, InsertOptions)`.
3. **When does `wasApplied()` check a precondition?** When the CQL actually includes `IF NOT EXISTS`, `IF EXISTS`, or `IF ...`.
4. **Why doesn't `withIfExists()` protect against lost updates?** Because it does not check previously read versions or values.
5. **Is `getEntity()` always a freshly read row from the server?** No.
6. **Does `getRows()` hold the count of modified rows?** No; it holds statement result rows.
7. **How does `false` differ from a timeout?** `false` means the condition failed; a timeout leaves whether the mutation happened unknown.
8. **Does LWT replace good partition key design?** No.
9. **What should be measured when LWTs slow down?** Latency, per-key contention, applied/rejected ratios, timeouts, replication, and consistency.
10. **When is LWT unnecessary?** When business upserts/deletes are idempotent and have no conditional invariant to guard.

## References

- [Spring Data Cassandra 4.5 — CassandraOperations API](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/CassandraOperations.html): `insert`, `update`, `delete` overloads and return types.
- [Spring Data Cassandra 4.5 — WriteResult API](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/WriteResult.html): `wasApplied`, `getRows`, `getExecutionInfo`, and `of(ResultSet)`.
- [Spring Data Cassandra 4.5 — EntityWriteResult API](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/EntityWriteResult.html): `getEntity` and inheritance from `WriteResult`.
- [Spring Data Cassandra 4.5 — InsertOptions Builder](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/InsertOptions.InsertOptionsBuilder.html): `withIfNotExists` and write options.
- [Spring Data Cassandra 4.5 — UpdateOptions Builder](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/UpdateOptions.UpdateOptionsBuilder.html): `withIfExists` and `ifCondition`.
- [Spring Data Cassandra 4.5 — DeleteOptions Builder](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/DeleteOptions.DeleteOptionsBuilder.html): `withIfExists` and delete conditions.
- [Spring Data Cassandra — Persisting Entities](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html): using `CassandraTemplate`, options, and write operations.
- [Java Driver 4.17 — ResultSet.wasApplied](https://docs.datastax.com/en/latest-java-driver-api/com/datastax/oss/driver/api/core/cql/ResultSet.html): semantics for conditional and non-conditional statements.
- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): `INSERT IF NOT EXISTS`, conditional `UPDATE`/`DELETE`, and how Cassandra processes mutations.
- [Apache Cassandra — Lightweight Transactions](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html#lightweight-transactions): `IF` conditions and LWT characteristics.
