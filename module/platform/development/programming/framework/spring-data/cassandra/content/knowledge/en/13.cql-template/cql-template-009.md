# Executing Update Statements and Reading Conditional Results with CqlTemplate

When working with **Spring Data Cassandra**, an update method can have two completely different meanings: **writing new values by key** or **writing only when current data satisfies a condition**. In Apache Cassandra, the second kind typically uses CQL `UPDATE ... IF ...` and the **lightweight transaction (LWT)** mechanism. Without reading conditional results properly, an application might report “update succeeded” while Cassandra actually rejected the mutation because the data's state changed.

This lesson belongs to the **CQL and CqlTemplate** chapter of the **SPRING_DATA_CASSANDRA** module. We will move from CQL syntax to `CqlTemplate.execute(...)`, `queryForResultSet(...)`, `ResultSet.wasApplied()`, parameter binding, write contention handling, and consistency/performance trade-offs. `CassandraRepository` and `CassandraTemplate` remain useful for entity mapping, whereas `CqlTemplate` fits when lower-level control over CQL statements and conditional results is required.

Examples use Java, imperative Spring Data Cassandra, and Java driver 4.x. Cross-check API signatures against your project's version if using a different Spring Data branch.

## 1. Distinguishing Regular Updates from Conditional Updates

Consider an order system with states `PENDING` (awaiting payment), `PAID` (paid), and `CANCELLED` (cancelled). The following table looks up a single order by `order_id`:

```sql
-- Assume the commerce keyspace already exists.
CREATE TABLE commerce.orders_by_id (
    order_id uuid PRIMARY KEY,
    status text,
    version int,
    total_amount decimal,
    updated_at timestamp
);

INSERT INTO commerce.orders_by_id (
    order_id, status, version, total_amount, updated_at
) VALUES (
    11111111-1111-1111-1111-111111111111,
    'PENDING',
    3,
    250000.00,
    '2026-11-25T09:00:00Z'
);
```

The primary key `order_id` is also a **single-column partition key**, so a statement with `WHERE order_id = ...` routes directly to the appropriate replicas.

### 1.1. Regular UPDATE

```sql
UPDATE commerce.orders_by_id
SET status = 'PAID'
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

For a regular UPDATE:

- Cassandra writes the mutation for the specified key; **the row is not required to already exist**. UPDATE can create new data for a previously unseen key.
- There is no check on the prior state. If a cancellation flow just wrote `CANCELLED`, the new mutation can overwrite it with `PAID` under Cassandra's timestamp reconciliation rules.
- The result has no “affected row count” like `UPDATE ...` in many RDBMSs.
- You must not conclude “an existing order transitioned state” merely because the driver raised no error.

### 1.2. Conditional UPDATE

```sql
UPDATE commerce.orders_by_id
SET status = 'PAID'
WHERE order_id = 11111111-1111-1111-1111-111111111111
IF status = 'PENDING';
```

Cassandra applies the mutation only if the **current status** satisfies `status = 'PENDING'`. CQL with `IF` runs an LWT backed by Paxos and carries higher cost than regular writes.

| Scenario | Value Before Check | Condition `IF status = 'PENDING'` | Outcome |
| --- | --- | --- | --- |
| Order awaiting payment | `PENDING` | True | `[applied] = true`; updates to `PAID`. |
| Cancelled order | `CANCELLED` | False | `[applied] = false`; update **not applied**. |
| Already paid order | `PAID` | False | `[applied] = false`; do not misinterpret as a network error. |
| No row at that key | Does not exist | Condition unsatisfied | Typically returns `[applied] = false`; does not create a row via this command. |

Key point to remember: `IF` is a **condition evaluated inside Cassandra when applying the mutation**, not a Java `if` statement executed before sending CQL.

```mermaid
flowchart TD
    A["Client sends UPDATE ... IF status = PENDING"] --> B["Coordinator orchestrates LWT"]
    B --> C{"Current status is PENDING?"}
    C -->|"Yes"| D["Write status PAID"]
    D --> E["Result: applied = true"]
    C -->|"No"| F["Do not write requested mutation"]
    F --> G["Result: applied = false"]
```

The diagram illustrates the conditional decision. LWT requires multiple coordination rounds and appropriate consistency levels; do not picture it as an in-memory check solely on the coordinator.

## 2. Executing UPDATE with CqlTemplate

`CqlTemplate` lives in package `org.springframework.data.cassandra.core.cql`. It provides APIs to execute CQL, bind parameters, and translate driver errors into Spring's data-access exception hierarchy. `CqlTemplate` **differs from** `CassandraTemplate`:

| API | Commonly Used For |
| --- | --- |
| `CassandraRepository` | CRUD and common queries based on entities and key types. |
| `CassandraTemplate` | Entity-mapping operations, `Query`/`Criteria`, inserts/updates/deletes with options. |
| `CqlTemplate` | Explicit CQL statements, parameter binding, reading `ResultSet` or mapping rows via callbacks. |
| `CqlSession` (Java driver) | Prepared statements, serial consistency, paging state, and low-level statement control. |

All three Spring Data layers run atop the Java driver and remain governed by Cassandra's schema and replication. Using `CqlTemplate` does not make a query missing its partition key efficient.

### 2.1. Calling execute with Bound Parameters

A Spring service receives a `CqlTemplate` bean configured in the `ApplicationContext`:

```java
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.CqlTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderStatusCqlService {

    private final CqlTemplate cqlTemplate;

    public OrderStatusCqlService(CqlTemplate cqlTemplate) {
        this.cqlTemplate = cqlTemplate;
    }

    public void markPaidUnconditionally(UUID orderId) {
        cqlTemplate.execute(
            "UPDATE commerce.orders_by_id " +
            "SET status = ? WHERE order_id = ?",
            "PAID", orderId
        );
    }
}
```

`?` is a **bind marker** for *values*, not a placeholder for table/column names. Spring Data prepares and binds parameters positionally. This avoids concatenating input directly into CQL strings and lets the driver enforce proper data types.

**Do not open and close a new `CqlSession` inside every request.** In a Spring Boot application, the session and template should share the application context lifecycle.

### 2.2. What Does the Boolean from execute Mean?

An overload of `CqlTemplate.execute(...)` returns a `boolean` indicating **whether the statement was applied**. This is especially useful with conditional CQL:

```java
public boolean markPaidIfPending(UUID orderId) {
    return cqlTemplate.execute(
        "UPDATE commerce.orders_by_id " +
        "SET status = ? WHERE order_id = ? IF status = ?",
        "PAID", orderId, "PENDING"
    );
}
```

If the method returns `true`, Cassandra confirmed the condition applied. If it returns `false`, the condition failed and the requested mutation was not applied.

**Warning:** For an `UPDATE` **without `IF`**, a `true` result essentially does not mean “modified an existing row.” The driver's `ResultSet.wasApplied()` also returns `true` for **unconditional** statements because there is no condition to reject. Never use that boolean as a count of modified records.

## 3. Reading [applied] and Current Data

When executing CQL with `IF`, Cassandra returns a conditional result containing the special `[applied]` column. Output typically looks like this in `cqlsh`:

```text
-- When the condition holds:
 [applied]
-----------
      True

-- When the condition fails:
 [applied] | status
-----------+-----------
     False | CANCELLED
```

If not applied, Cassandra may return the **current values of columns involved in the condition** (or extra details depending on the statement). Do not assume every version and every `IF` variant returns the full entity. Inspect `ResultSet` metadata if reading specific values.

### 3.1. Only Needing to Know Whether It Applied

`CqlTemplate.execute(...)` returning `boolean` suffices for straightforward workflows:

```java
import java.util.UUID;

public boolean cancelIfPending(UUID orderId) {
    return cqlTemplate.execute(
        "UPDATE commerce.orders_by_id " +
        "SET status = ? WHERE order_id = ? IF status = ?",
        "CANCELLED", orderId, "PENDING"
    );
}
```

The application must handle **both branches**:

- `true`: the state transition was accepted by Cassandra.
- `false`: the state was no longer as expected; return HTTP 409 Conflict or analyze business rules to decide the next step.

You do not have to throw an exception on `false`; it is usually a **valid business outcome of an unsatisfied condition**, not a network failure.

### 3.2. Using queryForResultSet When Detailed Information Is Needed

If you want to inspect the `ResultSet` to observe `[applied]` and accompanying values, `CqlTemplate` has `queryForResultSet(...)` overloads:

```java
import com.datastax.oss.driver.api.core.cql.ResultSet;
import java.util.UUID;

public boolean cancelWithResultSet(UUID orderId) {
    ResultSet result = cqlTemplate.queryForResultSet(
        "UPDATE commerce.orders_by_id " +
        "SET status = ? WHERE order_id = ? IF status = ?",
        "CANCELLED", orderId, "PENDING"
    );

    return result.wasApplied();
}
```

`ResultSet.wasApplied()` is the Java driver method to read the applied flag **without manually parsing `"[applied]"`**. If you need details to inspect after a failed CAS:

```java
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

ResultSet result = cqlTemplate.queryForResultSet(
    "UPDATE commerce.orders_by_id " +
    "SET status = ? WHERE order_id = ? IF status = ?",
    "PAID", orderId, "PENDING"
);

if (!result.wasApplied()) {
    Row failureRow = result.one();
    // Inspect columns actually present in failureRow, if any.
    // Do not assume the entire OrderEntity is returned.
}
```

When handling current state, verify the exact CQL contract and returned columns; re-issue a `SELECT` at an appropriate consistency level if business rules require it. Re-selecting after a failed CAS **does not lock the data**, as another writer may still update it.

### 3.3. Why Is There No Update Count?

In JDBC / relational SQL, many `executeUpdate()` APIs return the number of affected rows. Cassandra does not maintain rows with RDBMS transaction and existence checks; unconditional CQL `UPDATE` can upsert. Therefore:

- Do not interpret `true` as “updated exactly 1 row.”
- Do not interpret `false` as “ID not found”—it may simply be a different state than expected.
- Do not expect a CQL `UPDATE`'s `ResultSet` to contain a full copy of the written object.

If an API must distinguish `NOT_FOUND` from `STATE_CONFLICT`, design dedicated business logic and read workflows, accounting for races between re-reads and concurrent mutations.

## 4. Comparing Three Forms of IF Conditions

Cassandra supports several useful conditions:

### 4.1. IF EXISTS — Update Only an Existing Row

```sql
UPDATE commerce.orders_by_id
SET status = 'PAID'
WHERE order_id = 11111111-1111-1111-1111-111111111111
IF EXISTS;
```

If the row does not exist, `[applied] = false`. This differs from regular UPDATE which can upsert. **`IF EXISTS` does not check business state**: a `CANCELLED` row could still be changed to `PAID` unless additional conditions are included.

### 4.2. IF status = ... — Check Expected State

```sql
UPDATE commerce.orders_by_id
SET status = 'PAID'
WHERE order_id = 11111111-1111-1111-1111-111111111111
IF status = 'PENDING';
```

This suits simple state machines: allow a state transition only when the prior state matches expectations. If multiple conditions are needed, use compound `IF` expressions per your Cassandra version's syntax.

### 4.3. INSERT ... IF NOT EXISTS — Create Only When Key Is Absent

```sql
INSERT INTO commerce.orders_by_id (
    order_id, status, version, total_amount
) VALUES (
    11111111-1111-1111-1111-111111111111,
    'PENDING', 1, 250000.00
) IF NOT EXISTS;
```

This is a **conditional insert** for non-duplicate creation requirements. `IF NOT EXISTS` differs from `UPDATE ... IF EXISTS`; they express different business rules. In both cases, read `[applied]`.

**Do not use** `SELECT` to check existence followed by `INSERT`/`UPDATE` as an atomicity mechanism: between the two commands, another client can modify the data.

## 5. Optimistic Concurrency with a Version Column

Suppose an order has `status` and `version`. A client reads `version = 3` and then wants to transition status and increment version to 4:

```sql
UPDATE commerce.orders_by_id
SET status = 'PAID',
    version = 4
WHERE order_id = 11111111-1111-1111-1111-111111111111
IF version = 3;
```

This is a form of **compare-and-set (CAS)**: update only if the current version still equals the expected value. Among concurrent requests based on version 3, at most one can win and advance the version to 4 if every writer follows this protocol.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant C as Cassandra
    A->>C: SELECT version = 3
    B->>C: SELECT version = 3
    A->>C: UPDATE status=PAID, version=4 IF version=3
    C-->>A: applied=true
    B->>C: UPDATE status=CANCELLED, version=4 IF version=3
    C-->>B: applied=false
    Note over B: Re-read and decide per business rules
```

Service example:

```java
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.CqlTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderVersionService {

    private final CqlTemplate cqlTemplate;

    public OrderVersionService(CqlTemplate cqlTemplate) {
        this.cqlTemplate = cqlTemplate;
    }

    public boolean changeStatus(UUID orderId,
                                String nextStatus,
                                int expectedVersion) {
        if (expectedVersion == Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Version overflow");
        }

        return cqlTemplate.execute(
            "UPDATE commerce.orders_by_id " +
            "SET status = ?, version = ? " +
            "WHERE order_id = ? IF version = ?",
            nextStatus, expectedVersion + 1,
            orderId, expectedVersion
        );
    }
}
```

**Important rules:**

1. Version is a **business value**; the application computes the incremented value after verifying the condition.
2. Do not use `SET version = version + 1` as with counters; this is a regular `int` column and Cassandra does not support arbitrary arithmetic on regular numeric columns.
3. Every writer capable of affecting the state must follow the same update strategy. If one code path issues an unconditional `UPDATE ...` writing version or status, it can break protocol correctness.
4. Do not equate LWT with multi-partition ACID transactions. CAS focuses on data conditions within Cassandra's supported scope.

### 5.1. Check Both Status and Version?

You can require both version and status:

```sql
UPDATE commerce.orders_by_id
SET status = 'PAID', version = 4
WHERE order_id = 11111111-1111-1111-1111-111111111111
IF version = 3 AND status = 'PENDING';
```

Both conditions express concrete business constraints: the version must match and the status must permit the transition. In code, handle `false` from CAS: re-read current state, return a conflict, or retry if business rules permit.

**Never blindly retry every conflict.** For example, a command to mark an order paid that failed because the order was cancelled must not “retry by dropping the condition,” as that violates the state machine.

## 6. Consistency, Serial Consistency, and LWT Cost

Cassandra has multiple consistency tiers. For regular UPDATEs, a consistency level like `LOCAL_QUORUM` specifies how many replicas in the local DC must acknowledge the mutation. With LWT, there is also **serial consistency** governing the Paxos phase used to check and reach consensus on the condition.

| Setting | Role | Example |
| --- | --- | --- |
| Regular consistency | Replicas required to acknowledge the corresponding read/write phase of the request. | `LOCAL_QUORUM` |
| Serial consistency | Serial coordination level in LWT; determines consensus scope for the condition. | `SERIAL` or `LOCAL_SERIAL` |
| Replication factor | Partition replicas across topology/keyspace. | RF = 3 in `dc1` |
| Driver timeout | Client/driver wait limit. | Policy per service SLA |

`LOCAL_SERIAL` is often worth considering when traffic and consistency requirements stay within one DC, but should not replace `SERIAL` by default in multi-DC setups needing cross-region guarantees. Design consistency scope around real requirements and topology.

Example configured on a **Java driver 4.x** statement and executed via `CqlTemplate`:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import java.util.UUID;

UUID orderId = UUID.fromString(
    "11111111-1111-1111-1111-111111111111");

SimpleStatement conditionalUpdate = SimpleStatement.builder(
        "UPDATE commerce.orders_by_id " +
        "SET status = ? WHERE order_id = ? IF status = ?")
    .addPositionalValues("PAID", orderId, "PENDING")
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL)
    .build();

boolean applied = cqlTemplate.execute(conditionalUpdate);
```

This illustrates distinguishing **regular consistency** from **serial consistency**. In real projects, define a consistent policy at the driver/application layer rather than altering it ad hoc per use case without understanding topology.

### Why Are LWTs Expensive?

An UPDATE with `IF` uses Paxos, requiring extra round-trips between the coordinator and participating replicas. Compared to regular UPDATEs, LWTs typically bring:

- Higher latency and network traffic.
- Contention when multiple writers try to update the same partition concurrently.
- Risk of timeouts and ambiguous state if the client disconnects before receiving a response.
- A need to monitor `applied=false` rates, CAS latency, and business conflicts.

**Use LWT only when concurrency conditions genuinely require it.** If the business accepts last-write-wins, idempotent writes, or separate event logs, consider other models. Never turn every UPDATE into an LWT just to “feel safer.”

## 7. Timeouts, Retries, and Uncertain Outcomes

A tricky case: the client sends `UPDATE ... IF ...`, Cassandra completes it, but the response is lost on the network. The client sees a timeout.

Two outcomes must be distinguished:

- `applied = false` **received from Cassandra**: the condition was not satisfied, and the mutation was not applied.
- **Timeout or dropped connection**: the client **cannot be certain** whether the condition applied. Never assume `false`.

```mermaid
flowchart TD
    A["Send conditional UPDATE"] --> B{"Response received?"}
    B -->|"Yes"| C{"wasApplied()?"}
    C -->|"true"| D["Mutation accepted"]
    C -->|"false"| E["Condition not met"]
    B -->|"Timeout/network loss"| U["Uncertain outcome"]
    U --> R["Read/reconcile per business rules"]
    R --> P["Decide controlled retry/compensation"]
```

Retrying the exact same CAS can return `false` **because the first attempt actually succeeded and changed the status/version**. For example, `IF version=3`: the first attempt succeeds and sets version to 4; the retry fails because version is no longer 3. Thus, “the retry returned false” does not prove the first attempt never applied.

Useful practices:

1. Enforce clear retry limits; never retry infinitely on conflicts.
2. For operations with side effects outside Cassandra (payments, emails), use idempotency keys or a dedicated protocol so effects do not run twice.
3. Track error categories: `false` from `IF` differs from timeouts/unavailable errors, syntax errors, or missing permissions.
4. When state is uncertain, re-read with appropriate consistency and reconcile version/status/idempotency markers before deciding.
5. Never alter condition semantics during retries—for example, dropping `IF` just to force the request “to finish.”

Cassandra does not automatically synchronize transactions between data updates and external systems; design orchestration/outbox or fault-tolerant workflows accordingly.

## 8. When to Use CqlTemplate vs. CassandraTemplate?

`CqlTemplate` fits explicit CQL statements and driver results. `CassandraTemplate` is more convenient when working with entity mapping:

| Scenario | Suitable Approach |
| --- | --- |
| Read one entity by full primary key | `CassandraRepository.findById` or `CassandraTemplate.selectOneById`. |
| Update selected columns by partition key and check `IF` | `CqlTemplate.execute(...)`, or `ResultSet` when extra details are needed. |
| Map data between DTOs/entities and tables | `CassandraTemplate` with metadata/converters. |
| Fine-grained tuning of consistency, timestamps, statement options | `CqlTemplate` with driver `Statement` or managed `CqlSession` directly. |
| Query many rows in a partition, paging | Partition/clustering query with appropriate paging APIs. |

A single service can use both `CassandraRepository` and `CqlTemplate` where each has a clear purpose. However, never create separate sessions for those abstractions. Settings for `spring.cassandra.local-datacenter`, credentials, TLS, and keyspace must match the actual schema.

## 9. Common Mistakes with Conditional Updates

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Treating `execute() == true` as “updated 1 row” | Regular UPDATE provides no JDBC update count. | Only use `applied` to evaluate conditional CQL. |
| Ignoring `[applied]` after `UPDATE ... IF` | LWT can reject a mutation without throwing an error. | Check `boolean` return or `ResultSet.wasApplied()`. |
| Treating `applied=false` as a network error | It usually means the condition was not satisfied. | Return conflict / coordinate per business state. |
| Treating timeout as `applied=false` | Response could be lost after the mutation applied. | Reconcile state and build safe retries. |
| Running `SELECT` then regular UPDATE to avoid races | Two requests are not atomic; race conditions remain. | Use `IF` CAS/LWT when genuinely required. |
| Omitting partition key from `WHERE` | Cassandra cannot route the mutation properly. | Provide the full primary key per CQL rules. |
| Trying to change partition key in `SET` | Primary key defines row identity and data placement. | Write under the new key and clean up old data via workflow. |
| Incrementing version with arithmetic on a regular `int` column | CQL does not allow arbitrary arithmetic on regular numeric columns like SQL RDBMSs. | Compute the new version on the client and use `IF version = old`. |
| Running LWT for every high-volume update | Paxos adds latency and resource overhead. | Use CAS only on paths requiring conditional updates; benchmark load. |
| Displaying current values from IF result without checking columns | Returned columns vary by condition and statement. | Inspect metadata; re-SELECT if a full DTO is needed. |

## 10. Integration Testing

CAS correctness cannot be verified solely by reading Java code. An integration test can:

1. Create keyspace/table on a version-compatible test Cassandra instance with suitable RF and topology.
2. Insert an order with `PENDING, version=3`.
3. Call `markPaidIfPending(id)`; verify `true` is returned and status becomes `PAID`.
4. Call again with condition `PENDING`; verify `false` is returned and no second state transition occurs.
5. Run two concurrent writers both using `expectedVersion=3`; verify **two CAS operations cannot both win** on the same version.
6. Simulate timeouts/retries or disconnects; verify reconciliation workflows do not duplicate business side effects.
7. Measure regular UPDATE vs. LWT latency, conflict rates, and impact of consistency/serial consistency levels.
8. Verify `MODIFY` permissions, TLS, local datacenter, timeouts, and that CQL logs do not leak sensitive data.

Simple test example with `CqlTemplate` (requires real test Cassandra):

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderConditionalUpdateIT {

    private CqlTemplate cqlTemplate; // Injected from Spring test context.

    @Test
    void onlyAppliesWhenExpectedStatusMatches() {
        UUID id = UUID.randomUUID();
        cqlTemplate.execute(
            "INSERT INTO commerce.orders_by_id (order_id, status, version) " +
            "VALUES (?, ?, ?)", id, "PENDING", 3);

        boolean first = cqlTemplate.execute(
            "UPDATE commerce.orders_by_id SET status = ? " +
            "WHERE order_id = ? IF status = ?",
            "PAID", id, "PENDING");

        boolean second = cqlTemplate.execute(
            "UPDATE commerce.orders_by_id SET status = ? " +
            "WHERE order_id = ? IF status = ?",
            "CANCELLED", id, "PENDING");

        assertTrue(first);
        assertFalse(second);
    }
}
```

This is an **illustrative assertion skeleton**; to actually run it, configure the Spring test context, inject `CqlTemplate`, and set up a test Cassandra environment. Fresh key values prevent dependencies on records from other tests. Never use `Thread.sleep` to “guess” that an LWT finished: the returned result already reflects mutation application at the request's consistency level.

## 11. Scenario Exercises

**Scenario A — Payment contention:** Two workers both read an order in `PENDING`. Worker A intends to move it to `PAID`, worker B to `CANCELLED`. What happens if both use regular UPDATE? How does it differ when both use `IF status = 'PENDING'`?

**Scenario B — Reading the boolean:** A developer writes `boolean updated = cqlTemplate.execute("UPDATE ...")` and logs “updated 1 row” whenever `updated == true`. Explain why the log can be wrong.

**Scenario C — CAS timeout:** The first call to `UPDATE ... IF version = 5` times out. A retry with the same condition returns `false`, yet the row now has `version = 6`. What can and cannot be concluded? How should reconciliation work?

**Scenario D — Reading results:** A conditional update returns `[applied] = false` along with a few current values. Can you automatically map those into a complete `OrderEntity`?

**Scenario E — Performance:** A table has millions of records, and most updates only refresh a “last viewed” timestamp. Should all UPDATEs be converted to LWT?

**Suggested answers:**

1. Regular UPDATEs do not check current state; outcome depends on mutation ordering/timestamps. With CAS on the same partition, the condition lets only the matching mutation apply; the other worker gets `false` and must handle the conflict.
2. `execute` does not report affected row count; without a condition, `true` does not prove a row existed beforehand.
3. You cannot be sure whether the first attempt succeeded or another writer changed the version; inspect state and workflow traces/idempotency markers rather than blindly retrying.
4. No. Check the actual returned columns, or run a `SELECT` for a complete record.
5. Not by default; LWTs are more expensive. Use them only when concurrency semantics strictly demand conditional updates.

**Remember:** `CqlTemplate` lets you execute parameterized CQL and observe conditional outcomes. For `UPDATE ... IF ...`, always inspect `[applied]` via `execute(...)` or `ResultSet.wasApplied()`. Distinguish **condition failed** from **uncertain timeout**, pick appropriate consistency levels, use version/CAS under contention, and avoid overusing LWTs on high-volume write paths.

### References

- [Spring Data Cassandra — CQL Template API](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html)
- [Spring Data Cassandra — CqlTemplate Java API](https://docs.spring.io/spring-data/cassandra/reference/api/java/org/springframework/data/cassandra/core/cql/CqlTemplate.html)
- [Apache Cassandra — CQL UPDATE and IF Conditions](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/cql_singlefile.html)
- [Java driver — ResultSet.wasApplied()](https://docs.datastax.com/en/latest-java-driver-api/com/datastax/oss/driver/api/core/cql/ResultSet.html)
