# Re-Read, Recompute, and Retry on Conflict

## Learning Objectives

In Spring Data Cassandra, a conditional update such as `UPDATE ... IF version = ?` can fail **even when Cassandra has no network error**. This is a normal outcome when another process modified the data first. A common design mistake is retrying the old write statement without reading the new state, or treating all failures identically.

This lesson belongs to the **LWT and Optimistic Locking** chapter of the `SPRING_DATA_CASSANDRA` module. It focuses on the handling loop when multiple requests contend on shared state: **read current version → compute changes from that version → conditional write → if conflict, re-read, recompute, and retry within limits**. Access via repositories, `CassandraTemplate`, `CqlTemplate`, and CQL must still respect partition key design, consistency, paging, and distributed performance control.

After this lesson, you will be able to:

- Explain why merely reading and writing at `QUORUM` does not protect a **read-modify-write** operation.
- Understand LWT with `IF`, `[applied]`/`wasApplied()` results, and the role of data versions.
- Implement the **re-read → recompute → conditional write** loop correctly without resubmitting values computed from a stale snapshot.
- Distinguish **version conflicts**, **unmet business preconditions**, **timeouts with unknown outcomes**, and **non-retryable errors**.
- Design attempt limits, deadlines, backoff, jitter, idempotency, and hot-spot controls.
- Write prepared CQL using Spring-managed `CqlSession`, and evaluate `@Version` per your Spring Data version.
- Test concurrent writers, deleted rows, missing versions, multi-datacenter consistency, and multi-table failures.

## 1. Why Can Read-Modify-Write Lose Updates?

Suppose product `SKU-001` has **5 units in stock**. Two concurrent requests want to reserve inventory:

- Request A reserves 2 units.
- Request B reserves 3 units.

If each request reads, computes, and writes back **without checking version**, the timeline can be:

```text
Time ------------------------------------------------------------->

Request A                 Cassandra                 Request B
   |                         |                         |
   |--- SELECT remaining --->|<--- SELECT remaining ---|
   |<------ 5 --------------|-------------- 5 -------->|
   |                         |                         |
   |  computes: 5 - 2 = 3    |        computes: 5 - 3 = 2
   |                         |                         |
   |--- UPDATE remaining=3 ->|<-- UPDATE remaining=2 ---|
   |                         |                         |
   |     write succeeds      |        write succeeds   |
```

The final value could be 3 or 2 depending on Cassandra's timestamps/conflict rules. Meanwhile, both requests may report reservation success. Correct business behavior must deduct **5 units total**, leaving `remaining = 0`.

This is a **lost update / read-modify-write race**. Selecting `LOCAL_QUORUM` for both `SELECT` and `UPDATE` changes how many replicas must respond; it **does not** merge two separate statements into one atomic operation.

| Mechanism | Question It Solves |
| --- | --- |
| Consistency level, e.g., `ONE`, `LOCAL_QUORUM`, `QUORUM` | How many replicas must respond given topology and replication? |
| LWT `UPDATE ... IF ...` | Should the change apply **if the condition on current state holds**? |
| Version/optimistic locking | Is the snapshot the client read still valid to update? |
| Business-level idempotency | Will resending a reservation intent reserve inventory a second time? |

Quorum, CAS, and idempotency complement each other, but **do not replace each other**.

## 2. CQL Table with Version as a Guard Condition

The example uses a small table with each SKU as a partition:

```sql
CREATE TABLE stock_by_sku (
    sku text PRIMARY KEY,
    remaining int,
    version bigint,
    updated_at timestamp
);
```

Meaning:

- `sku`: partition key and inventory state identifier.
- `remaining`: remaining reservable quantity.
- `version`: business version incremented after **every accepted change**.
- `updated_at`: business timestamp, **not** a substitute for version.

Initialize a row using conditional CQL:

```sql
INSERT INTO stock_by_sku (sku, remaining, version, updated_at)
VALUES ('SKU-001', 5, 10, '2026-11-25T09:00:00Z')
IF NOT EXISTS;
```

The LWT result includes `[applied]`: only when true may you conclude the creation applied. When false, the application must read or decide how to handle the existing row.

**Query-driven design:** the example uses a single key to focus on CAS. In a multi-tenant system, the key typically needs a tenant or namespace to isolate products. Every CAS must locate the right partition; never let two tenants modify the same `sku` due to omitting tenant from the key.

## 3. Conditional Update: IF version = ?

Suppose a client reads:

```text
sku       = SKU-001
remaining = 5
version   = 10
```

Request A reserves 2 units and computes:

```text
newRemaining = 5 - 2 = 3
newVersion   = 10 + 1 = 11
```

Instead of an unconditional write, A sends:

```sql
UPDATE stock_by_sku
SET remaining = 3,
    version = 11,
    updated_at = '2026-11-25T09:01:00Z'
WHERE sku = 'SKU-001'
IF version = 10;
```

Semantically, this requests: **update only if the current version is still 10**. Cassandra uses LWT/Paxos to decide the conditional operation within its supported scope.

After A succeeds, the state is:

```text
remaining = 3
version   = 11
```

Request B, which also previously read `(5, 10)`, wants to reserve 3 and tries to send:

```sql
UPDATE stock_by_sku
SET remaining = 2,
    version = 11
WHERE sku = 'SKU-001'
IF version = 10;
```

B now receives **`[applied]=false`**, because the current version is no longer 10. This is a **data conflict outcome**, not a connection error.

### Do Not Ignore [applied]

| Outcome | Do We Know Whether the Statement Applied? | Next Step |
| --- | --- | --- |
| `[applied]=true` | Yes, the conditional change was accepted. | Complete the write step and handle business outcome. |
| `[applied]=false` | Yes, **this CAS attempt** was not applied. | Re-read, recompute, and potentially retry. |
| Timeout / no response | **Uncertain** whether the statement applied. | Check idempotency/outcome; do not retry blindly. |
| Schema error, missing permissions, bad bind type | Invalid query. | Fix the bug; do not call it an optimistic conflict. |

An `[applied]=false` response on a conditional statement may carry some current values depending on syntax and version. **Do not assume the response is a complete entity snapshot.** In this illustrative flow, the simplest and clearest approach is to SELECT the columns needed for the calculation again.

## 4. The Right Loop: Re-Read → Recompute → Retry

If B merely resends the old CQL:

```sql
-- Wrong: snapshot remaining=5, version=10 is stale.
UPDATE stock_by_sku
SET remaining = 2, version = 11
WHERE sku = 'SKU-001'
IF version = 10;
```

the condition keeps failing. Yet **only changing** `IF version=11` while keeping `remaining=2` is even more dangerous:

```sql
-- Business bug: changed version in IF without recomputing remaining.
UPDATE stock_by_sku
SET remaining = 2, version = 12
WHERE sku = 'SKU-001'
IF version = 11;
```

B wants to reserve 3 units, and after A there are 3 left. The correct result must be **0**, not 2. The handling loop needs three steps:

1. **Re-read:** `remaining=3, version=11`.
2. **Recompute:** `3-3=0` and `11+1=12`.
3. **Retry:** CAS `IF version=11` with the newly computed values.

```sql
UPDATE stock_by_sku
SET remaining = 0,
    version = 12
WHERE sku = 'SKU-001'
IF version = 11;
```

Assuming no new writer intervenes and the CAS applies, both independent reservations complete accurately:

```text
Initial: remaining=5, version=10
A reserves 2 -> remaining=3, version=11 -> applied=true
B re-reads (3,11), reserves 3
             -> remaining=0, version=12 -> applied=true
```

### When Re-Reading Shows Insufficient Stock

If B wanted **4** instead of 3, after A reserved 2 then `remaining=3`. B must **return OUT_OF_STOCK**, never try to "bump version until it succeeds."

**Retrying does not mean succeeding at all costs.** The new state may make the business condition invalid.

### Decision Diagram

```mermaid
flowchart TD
    A["Receive request with SKU and quantity"] --> B["Read latest snapshot by key"]
    B --> C{"Row and data valid?"}
    C -- "No" --> X["NOT_FOUND or data error"]
    C -- "Yes" --> D{"remaining >= quantity?"}
    D -- "No" --> O["OUT_OF_STOCK"]
    D -- "Yes" --> E["Compute newRemaining/newVersion<br/>from newly read snapshot"]
    E --> F["UPDATE ... IF version = oldVersion"]
    F --> G{"Deterministic result?"}
    G -- "Timeout" --> U["Outcome unknown;<br/>check idempotency"]
    G -- "Yes" --> H{"wasApplied()?"}
    H -- "true" --> S["Write succeeded"]
    H -- "false" --> R{"Retry budget left?"}
    R -- "Yes" --> B
    R -- "No" --> L["CONFLICT_RETRY_EXHAUSTED"]
```

**The `applied=false` branch is fundamentally different from the timeout branch**: one confirms the condition was not applied, while the other leaves the outcome unknown.

## 5. Recompute Means Re-Evaluating Business Rules

"Recomputing" is not simply incrementing `version`. It means **re-checking all preconditions** of the intent against the new snapshot.

| Problem | What to Re-Read | What to Recompute / Re-Check |
| --- | --- | --- |
| Reserve stock | `remaining`, `version`, SKU status | Enough stock? SKU still active? New quantity? |
| Apply promo code | Quota, used count, version | Limit exceeded? Code still valid? |
| Change order status | Status and version | Is the state transition still legal? |
| Edit user profile | Relevant fields and version | Merge or report conflict when other fields changed? |
| API rate quota | Quota, time window, version | Is the request still allowed to proceed? |

Example:

```text
Initial: order.status=PENDING, version=7
A confirms payment -> PAID, version=8
B wants to cancel, having read PENDING/v7

B's CAS hits a conflict.
B re-reads and sees PAID/v8.

Business rules might:
  - allow PAID -> CANCELLATION_REQUESTED;
  - reject direct cancellation;
  - or require a refund workflow.

B must not force status=CANCELLED
just because the new version is 8.
```

Re-reading determines **what the right new decision is**, not how to find an easy version to win with.

## 6. Unapplied Outcome Is Data, Not Necessarily an Exception

Java Driver 4.x provides `ResultSet.wasApplied()` for conditional statements:

```java
ResultSet resultSet = session.execute(boundConditionalUpdate);

if (resultSet.wasApplied()) {
    // LWT was applied.
} else {
    // IF condition failed: re-read and recompute.
}
```

Do not write:

```java
// Wrong because conditional result is ignored:
session.execute(boundConditionalUpdate);
return true;
```

In an HTTP API, returning `409 Conflict` when the retry budget is exhausted is often reasonable. However, do not turn "out of stock" into an infrastructure error, and do not treat a timeout as another form of `409`. The API contract should have machine-readable error codes for each branch.

## 7. Java Implementation with CqlSession and Bounded Retries

The following example uses **Java 17+**, **Java Driver 4.x**, and a Spring-injected `CqlSession`. It focuses on handling conflicts with a **deterministic result**, without automatically retrying timeouts.

### 7.1. Snapshot and Result Types

```java
public record StockSnapshot(int remaining, long version) {
}

public enum ReservationResult {
    RESERVED,
    OUT_OF_STOCK,
    NOT_FOUND,
    CONFLICT_RETRY_EXHAUSTED
}
```

### 7.2. Gateway with Prepared Statements

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

import org.springframework.stereotype.Repository;

@Repository
public final class StockCasGateway {

    private static final int MAX_CONFLICT_ATTEMPTS = 5;

    private final CqlSession session;
    private final PreparedStatement readCurrent;
    private final PreparedStatement conditionalUpdate;

    public StockCasGateway(CqlSession session) {
        this.session = session;
        this.readCurrent = session.prepare("""
            SELECT remaining, version
            FROM stock_by_sku
            WHERE sku = ?
            """);

        this.conditionalUpdate = session.prepare("""
            UPDATE stock_by_sku
            SET remaining = ?, version = ?
            WHERE sku = ?
            IF version = ?
            """);
    }

    public ReservationResult reserve(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException(
                    "sku is required and quantity must be positive");
        }

        for (int attempt = 1;
                attempt <= MAX_CONFLICT_ATTEMPTS; attempt++) {

            StockSnapshot snapshot = readStock(sku);
            if (snapshot == null) {
                return ReservationResult.NOT_FOUND;
            }

            if (snapshot.remaining() < quantity) {
                return ReservationResult.OUT_OF_STOCK;
            }

            int newRemaining =
                    Math.subtractExact(snapshot.remaining(), quantity);
            long newVersion = Math.addExact(snapshot.version(), 1L);

            BoundStatement write = conditionalUpdate.bind(
                    newRemaining,
                    newVersion,
                    sku,
                    snapshot.version()
                )
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
                .setSerialConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_SERIAL);

            ResultSet resultSet = session.execute(write);
            if (resultSet.wasApplied()) {
                return ReservationResult.RESERVED;
            }

            // Conflict: next iteration re-reads state and recomputes.
        }

        return ReservationResult.CONFLICT_RETRY_EXHAUSTED;
    }

    private StockSnapshot readStock(String sku) {
        BoundStatement query = readCurrent.bind(sku)
                .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM);

        Row row = session.execute(query).one();
        if (row == null) {
            return null;
        }
        if (row.isNull("remaining") || row.isNull("version")) {
            throw new IllegalStateException(
                    "Stock row must have remaining and version");
        }

        return new StockSnapshot(
                row.getInt("remaining"),
                row.getLong("version"));
    }
}
```

**Assumptions to verify on deployment:**

- The `stock_by_sku` table is created before the gateway prepares CQL.
- Stock rows are initialized with `remaining >= 0` and a non-null version.
- Every writer modifying stock uses the same version/CAS protocol.
- Choosing `LOCAL_QUORUM + LOCAL_SERIAL` fits the **single coordinated local DC** architecture in this example. It is **not a default recommendation for every multi-DC deployment**.
- Clients handle idempotency when retrying a timed-out business request.

Each iteration creates a `BoundStatement` from fresh parameters while reusing `PreparedStatement` and `CqlSession`. **Never create or close a session per HTTP request.**

### Why Does This Example Not Catch and Retry Every Exception?

An LWT may **have already been applied** before a timeout prevented the client from receiving the response. Catching every exception, re-reading, and deducting again can cause a reservation request to deduct stock **twice**. The gateway above only retries automatically on a deterministic `wasApplied()==false` outcome; uncertain-outcome errors must go through a dedicated idempotency workflow.

## 8. Classifying Outcomes Before Deciding Actions

| Scenario | Do We Know If Write Applied? | Handling |
| --- | --- | --- |
| `wasApplied()==true` | Yes. | Finish write; do not repeat intent. |
| `wasApplied()==false` | Yes, this CAS attempt was **not** applied. | Re-SELECT, re-run business rules, bounded retry. |
| Re-SELECT shows insufficient stock | Observed result on business precondition. | `OUT_OF_STOCK`, no further CAS. |
| SELECT returns no row | Read result at that moment. | `NOT_FOUND` or dedicated creation flow with `IF NOT EXISTS`. |
| Timeout on CAS statement | **Uncertain**. | Verify outcome via operation ID/idempotent design. |
| Schema, permission, or bind type error | Error unrelated to version conflict. | Fix schema/config/code; do not retry blindly. |
| Insufficient replicas for CL | Cannot satisfy consistency requirement. | Return availability error / investigate topology; do not lower CL blindly. |

**Never turn a timeout into `applied=false`.** Conflicts and communication failures have different semantics even though both prevent returning "success" yet.

## 9. Timeouts Can Cause Double Reservations

Suppose A sends:

```text
Read: remaining=5, version=10
CAS:  remaining=3, version=11 IF version=10
```

Cassandra may have applied the LWT while the response was lost. The client receives a timeout. If the application treats the timeout as a conflict:

```text
Timeout
  ↓
Re-reads remaining=3, version=11
  ↓
No operation ID to recognize the old request
  ↓
Deducts 2 again
  ↓
CAS leaves remaining=1, version=12
```

Thus, **one intent to reserve 2 units deducted 4**. This is a business-layer bug, not a bug in individual CAS version comparisons.

After a timeout, several possibilities exist:

- CAS was not applied.
- CAS was applied, but the response was lost.
- The decision may still be completing while the client lacks info.

To handle this properly, the system must have a **way to determine whether the business intent already executed** or a protocol making retries of the same intent idempotent. Reading the new `remaining/version` alone **is not enough** to distinguish "Request A succeeded" from "another request deducted a similar quantity."

## 10. Idempotency Keys and Operation Ledgers

A reservation API can require a stable `operationId`:

```text
POST /reservations
Idempotency-Key: 0b6f2d13-5e2f-4c46-9641-8d3896b1f4ba

Body:
{
  "sku": "SKU-001",
  "quantity": 2
}
```

The client must send **the same operation ID** when retrying the same intent. If each retry generates a new ID, the backend cannot easily distinguish retries from independent reservation requests.

### Storing Only last_operation_id Is Not Enough

```text
Request A succeeds -> last_operation_id=A
Request B succeeds -> last_operation_id=B
Client A retries later:
  last_operation_id is already B
  cannot tell whether A ever succeeded
```

A durable design needs a **ledger of processed operation IDs**, their states/outcomes, and a protocol tying state updates to execution markers. Because Cassandra does not provide arbitrary ACID transactions across partitions, writing an operation record in one partition and CAS-updating stock in another partition **does not automatically form an atomic transaction**.

| Approach | Strengths | Limitations |
| --- | --- | --- |
| Create operation record via `IF NOT EXISTS` | Detects replayed IDs. | Does not automatically commit stock changes in another partition simultaneously. |
| Coordinate operation marker and state within a single consistent CAS scope | Enables tighter result-recording protocols. | Requires key design, hot-partition care, and version-scoped LWT limits. |
| `PENDING/APPLIED/FAILED` state machine with reconciliation | Supports partial failures and crash recovery. | Increases complexity; requires workers/monitoring. |
| Dedicated reservation service | Centralizes contention coordination. | Adds failover, queueing, and bottleneck management layers. |

**Do not promise exactly-once** merely from two CQL statements at strong consistency levels; analyze every failure and retry path in the workflow.

## 11. Retry Budget: Knowing When to Stop

An unbounded `while(true)` loop with LWT on a hot partition can cause:

- Excessive Paxos rounds and coordination traffic.
- Herds of requests reading the same version, colliding, and retrying together.
- Long latencies exceeding HTTP deadlines.
- Wasted CPU, connections, and threads for requests that will ultimately be rejected.

Bound multiple dimensions simultaneously:

1. **CAS attempt count:** e.g., 3–5 attempts per request depending on workload.
2. **Deadline:** stop retrying when the time budget is nearly exhausted.
3. **Backoff and jitter:** avoid all requests retrying at the exact same instant.
4. **Rate limits / contending-key controls:** prevent traffic storms on the same partition.

Illustrative policy example (**illustrative only**, not fixed recommended parameters):

```text
Max attempts = 4
Max elapsed  = 800 ms
After conflict:
  retry 2: random 15..35 ms
  retry 3: random 35..80 ms
  retry 4: random 80..160 ms

Budget exhausted:
  return CONFLICT_RETRY_EXHAUSTED
```

If using reactive/nonblocking execution, do not block the event loop with `Thread.sleep`. Use scheduling mechanisms appropriate to your architecture. Even in synchronous code, enforce strict time bounds.

## 12. Serial Consistency and Regular Consistency

The Java Driver allows configuring both on a conditional statement:

```java
BoundStatement write = conditionalUpdate
        .bind(newRemaining, newVersion, sku, observedVersion)
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        .setSerialConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_SERIAL);
```

**Regular CL** (like `QUORUM`, `LOCAL_QUORUM`) governs replica response thresholds for reads/writes; **serial CL** (like `SERIAL`, `LOCAL_SERIAL`) governs the LWT/Paxos phase. Using `LOCAL_QUORUM` on an `UPDATE` **without `IF`** does not turn it into CAS.

### Multi-Datacenter Considerations

Two local quorums in different DCs do not necessarily intersect. When strong cross-region coordination order is required, choose serial consistency and client routing designed and verified for your topology/version. **Never arbitrarily mix `SERIAL` and `LOCAL_SERIAL` across writers on the same state** and claim cluster-wide serialization.

An `applied=false` result cannot be "fixed" by lowering consistency levels; the condition is still false, while weaker response thresholds can break the consistency contract your application needs.

## 13. Every Writer Must Follow the Same Version Protocol

The CAS gateway above is safe only under assumptions **about every writer modifying the state**. Consider a legacy service or ops script still writing:

```sql
-- Anti-pattern: regular write ignoring version.
UPDATE stock_by_sku
SET remaining = 100
WHERE sku = 'SKU-001';
```

If the script updates `remaining` **without incrementing version**, a gateway that previously read `version=11` can continue running `IF version=11` as if the snapshot had not changed. Version checks then no longer represent all business state changes.

Deployment rules:

1. Enumerate **every** write path touching protected state: REST, background jobs, imports, admin tools, migrations, retries, and legacy services.
2. Require every relevant write path to use the same state-protection strategy or a proven compatible protocol.
3. Never allow one flow to use CAS while another runs regular `UPDATE` on the same protected data.
4. Keep `version` initialization consistent.
5. Test contention **across multiple services**, not just two calls to the same method.

### Why Is Optimistic Locking a System-Wide Convention?

Optimistic locking is not "a feature automatically turned on for a `version` column." It is a **protocol**: every relevant change must check the matching snapshot and advance the version properly.

Violating the protocol causes silent bugs: each individual CAS still returns `applied=true` for its stated condition, yet that condition no longer reflects true business state.

## 14. Repositories and @Version in Spring Data Cassandra

Spring Data Cassandra maps entities via `@Table` and `@PrimaryKey`. Versions supporting optimistic locking can use `@Version` to manage revisions when saving entities via matching API paths.

Illustrative entity:

```java
import org.springframework.data.annotation.Version;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("stock_by_sku")
public class Stock {

    @PrimaryKey
    private String sku;

    @Column("remaining")
    private Integer remaining;

    @Version
    @Column("version")
    private Long version;

    // Constructors, getters/setters per project conventions.
}
```

Repository:

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface StockRepository
        extends CassandraRepository<Stock, String> {
}
```

**Verify your version:** exact capabilities and behavior of `@Version` depend on the Spring Data Cassandra version, repository/template write path, new-entity initialization, generated CQL conditions, and conflict exception types. Never assume simply naming a property `version` enables CAS; nor assume every `save(entity)` is an LWT without proper configuration.

### Service Must Re-Read the Entity After a Conflict

Broken pattern:

```java
// Wrong: keeps the same conflicted object.
Stock stock = repository.findById(sku).orElseThrow();
stock.setRemaining(stock.getRemaining() - quantity);

while (true) {
    try {
        repository.save(stock);
        break;
    } catch (OptimisticLockingFailureException ex) {
        // Did not reload: keeps saving the stale snapshot!
    }
}
```

This is an anti-pattern. It combines an infinite loop with keeping `remaining/version` from the stale snapshot.

A better pseudocode direction:

```java
// Pseudocode: valid only after confirming repository optimistic locking
// on your target version.
for (int attempt = 0; attempt < MAX_ATTEMPTS; attempt++) {
    Stock fresh = repository.findById(sku).orElseThrow();
    if (fresh.getRemaining() < quantity) {
        return OUT_OF_STOCK;
    }

    fresh.setRemaining(fresh.getRemaining() - quantity);

    try {
        repository.save(fresh);
        return RESERVED;
    } catch (OptimisticLockingFailureException conflict) {
        // Next iteration must call findById() and recompute.
    }
}
return CONFLICT_RETRY_EXHAUSTED;
```

This pseudocode omits imports/enums, timeout policies, and idempotency to highlight the **mandatory re-read step**. In real projects, confirm the exact optimistic-locking exception type, distinguish it from timeouts, and avoid catching every `RuntimeException` as a conflict.

### When to Choose Prepared CQL Instead of @Version?

| Need | Better Fit |
| --- | --- |
| Versioned entity CRUD with confirmed framework support | Repository/`CassandraTemplate` with optimistic locking. |
| Custom conditions like `IF status = 'PENDING'` or custom guards | Explicit conditional CQL via appropriate driver/template. |
| Per-request control over regular/serial consistency | `CqlSession` with explicit statement options. |
| Clear `[applied]` inspection preserving result shape | Prepared CQL reading `wasApplied()`. |
| Updating a few specific columns without saving a partial entity | Targeted `UPDATE` statement with full keys and conditions. |

No Java API substitutes for understanding what CQL gets generated.

## 15. CassandraTemplate, CqlTemplate, and CqlSession: Responsibility Boundaries

An application can combine multiple abstractions:

```text
HTTP / Business Service
   |
   +-- SELECT snapshot ------------------------+
   |       Repository / CassandraTemplate      |
   |                                           |
   +-- Compute & validate business rules ------+
   |                                           |
   +-- UPDATE ... IF version ------------------+
   |       CqlTemplate / CqlSession            |
   |                                           |
   +-- If applied=false: re-SELECT ------------+
```

`CassandraTemplate` uses entity mapping metadata; `CqlTemplate` works close to CQL and `RowMapper`; `CqlSession` is the Java Driver API. They can share **Spring-managed connection infrastructure** inside the same application.

When combining multiple APIs, verify:

- Same **keyspace, table, and keys**.
- Same CQL data types, converters, and `version` semantics.
- No other repository path besides `save()` accidentally writes unconditionally and bypasses CAS.
- Deliberately chosen regular/serial CLs.
- Exact bind parameter order.
- Never closing the Spring-injected `CqlSession` after individual requests.

**Sharing a session does not merge `SELECT` and `UPDATE` into a transaction.** The `IF` clause is what enforces the state guard on the write path.

## 16. Absent Records, Deleted Records, and Legacy Data

Not every conflict is simply "version incremented."

### Row Does Not Exist Yet

If `SELECT` returns no row, the service should decide:

- Return `NOT_FOUND`.
- Or initialize via a creation workflow using `INSERT ... IF NOT EXISTS`, when business logic allows.

Never replace every missing-row branch with a regular `UPDATE`. In Cassandra, `UPDATE` has upsert semantics; without a guard condition, it can create incomplete rows on uninitialized keys.

### Row Deleted During Contention

```text
A reads row (remaining=3, version=11)
B deletes row via valid workflow
A sends UPDATE ... IF version=11
```

The application must rely on **the actual LWT result** and handle the vanished row; never assume a stale snapshot allows an update to succeed. When deleting and recreating under the same key, also design safeguards so an old request cannot write into a new generation of the object; lifecycle-spanning versions or a **generation ID** may be needed.

### Null or Missing Version

Legacy/imported data may lack `version`:

```text
remaining = 5
version   = null
```

Do not read via a primitive getter and treat `null` as `0`. The gateway example above **blocks** this case and demands deliberate migration/version initialization. If the application must support gradual data upgrades, design safe transition conditions and test concurrent migration writers.

### Overflow

`version` has type `bigint`, mapped to Java `long`. When incrementing, use `Math.addExact(...)` so it never overflows silently. For ultra-high-volume systems, also plan a version/generation strategy suited to the data lifecycle.

## 17. How TTL and Tombstones Affect Version Validity

Cassandra supports per-cell TTL, logical deletion via tombstones, and physical cleanup via compaction/repair under corresponding rules. If `version` and business data have **different lifetimes**, you can end up with:

```text
remaining still alive
version expired by TTL

or:

row logically expired
tombstones still present in storage
```

If `version` is the CAS guard, never treat TTL expiration of `version` as an insignificant detail. A row with live `remaining` and null `version` leaves the protocol undefined.

Controls:

1. Specify which states may have TTL and **which cells** receive TTL.
2. Never let the guard/version column vanish independently while the data it protects stays alive.
3. Audit the effects of `default_time_to_live` and subsequent updates.
4. Define behavior when a row expires/deletes and is later recreated.
5. Test races between expiration and conditional updates.

Tombstones can also slow queries down. Even when a query specifies the full partition key, **many expired cells in a large partition degrade read and LWT cost**. Do not try to fix this with infinite retries.

## 18. Cross-Partition Invariants Are Not Protected by One CAS

A real reservation operation might involve:

```text
1) Deduct inventory in stock_by_sku.
2) Write reservation_by_id.
3) Write reservation_by_customer.
4) Publish event for payment/shipping.
```

An execution history could be:

```text
CAS stock                      -> applied=true
INSERT reservation_by_id       -> timeout
INSERT reservation_by_customer -> not executed
Send event                     -> unknown if published
```

CAS protects the state of **one key/partition within its supported scope**, but does not turn all remaining steps into an auto-rollback ACID transaction.

For Cassandra query-driven denormalized systems:

- Designate the **source of truth** for reservation state.
- Use a **stable operation ID** across steps.
- Implement a state machine and continuation/reconciliation after partial failures.
- Never report the entire workflow complete when only one CAS step succeeded.
- Design event publishing/retries so downstream consumers do not process duplicates.

Cassandra `BATCH` has its own semantics and **must not** be treated as an RDBMS transaction with cross-partition isolation and arbitrary rollback. Choosing stronger consistency per step does not merge separate steps into a single transaction.

## 19. High Contention and Hot Partitions

Suppose 10,000 users concurrently reserve a very scarce SKU. All 10,000 requests concurrently do:

```text
SELECT the same stock row
CAS the same version
Many requests get applied=false
Re-read
CAS new version
...
```

This is a **hot contention point**. If every request retries aggressively, LWT/Paxos rounds multiply, worsening latency and creating a contention spiral.

| Option | When Helpful | Trade-Off |
| --- | --- | --- |
| Bounded retry + jitter | Moderate short-term contention. | Does not remove the single-partition bottleneck. |
| Rate limits / per-key throttling | Stops request storms on one SKU. | May reject valid requests under overload. |
| Queue / serialized worker per SKU | Business allows queuing. | Requires failover, ordering, and idempotency design. |
| Sharded inventory allocation | Clear quota-splitting rules and enough stock. | Complex total invariant; naive splitting risks overselling. |
| Dedicated reservation service | Multiple steps or side effects need coordination. | Higher operational complexity and cost. |

Never split a shared stock count into independent partitions and let **each shard sell the full initial count**. That breaks the invariant; sharding must come with a strict quota-allocation plan.

### Metrics to Measure

| Metric | Meaning |
| --- | --- |
| `wasApplied=false` rate | Contention level on the version/guard. |
| Average and p95 attempt count | Application-layer retry overhead. |
| LWT p95/p99 latency | Consensus cost and contention impact. |
| `CONFLICT_RETRY_EXHAUSTED` rate | Whether load shedding or redesign is needed. |
| Timeouts with unknown outcome | Idempotency risk and reconciliation workload. |
| Requests with duplicate operation ID | Client retry behavior and deduplication effectiveness. |
| QPS per SKU/partition | Identifies hot keys. |
| Cross-table partial failures | Denormalized state drift risk. |

## 20. Testing Contention: Do Not Just Mock Repositories

Unit tests can verify calculations and retry policies, but cannot prove the server enforces Paxos/consistency as expected. Run **integration tests against your real target Cassandra version** to validate LWT paths, driver behavior, and mappings.

### 20.1. Two CAS Operations on the Same Version

Setup:

```text
remaining=5, version=10
A wants 2
B wants 3
```

Have A and B both read version 10, then both send:

```sql
-- Statement A:
UPDATE stock_by_sku
SET remaining = 3, version = 11
WHERE sku = 'SKU-001'
IF version = 10;

-- Statement B:
UPDATE stock_by_sku
SET remaining = 2, version = 11
WHERE sku = 'SKU-001'
IF version = 10;
```

Expected under a consistent LWT protocol: **both cannot apply on the same initial version**. The request receiving false must re-read and recompute. If A wins first, B proceeds with `remaining=3, version=11`, computes `newRemaining=0`, and CAS-updates version 11.

The final state when both independent intents succeed is `remaining=0, version=12`.

### 20.2. Becoming Out of Stock After Conflict

Setup `remaining=5`; A reserves 2, B wants 4. If A succeeds first, B re-reads 3 and must return `OUT_OF_STOCK`, never writing `remaining=-1`.

### 20.3. Repeated Conflicts

Run many writers contending on the same key. Verify:

- No infinite retry loops.
- Every applied write computes from a fresh snapshot.
- Retry budget/deadline is respected.
- No emails sent, payments charged, or external reservations created before confirming the required step succeeded.

### 20.4. Timeout After CAS Actually Applied

In a fault-injection environment, make the server accept the CAS request while dropping the response before it reaches the client. Verify:

1. The service **does not** classify timeout as `applied=false`.
2. The service does not deduct stock a second time merely because a new version appeared.
3. Operation IDs allow reconciling the outcome of the original intent.
4. The API exposes an appropriate state when the outcome is still uncertain.

### 20.5. Out-of-Protocol Writer

Have a code path perform a regular write without incrementing version, then call the CAS gateway. This test demonstrates **system-wide protocol violation**, rather than expecting higher gateway retries to fix it.

### 20.6. Legacy Data, TTL, and Deletion

Test `version=null`, version overflow, row deleted between SELECT and CAS, TTL expiration, and row recreation under the same ID. Each case must yield a deterministic outcome or fail explicitly.

### 20.7. Multi-DC

If production runs across multiple datacenters, test properly configured regular/serial consistency, cross-DC routing, and inter-region failures. Do not infer multi-DC guarantees from unit tests or single-node Cassandra.

## 21. Common Errors and Remedies

| Symptom | Possible Cause | Remedy |
| --- | --- | --- |
| CAS repeatedly returns `applied=false` | Code still uses stale version or heavy writer contention. | Re-SELECT, recompute, bound retries, and measure contention. |
| Final row has wrong stock count | Updated IF version while keeping remaining from stale snapshot. | Recompute all `SET` values from the fresh snapshot. |
| Two orders both confirmed when only one unit remained | Unconditional read-modify-write or writer bypassed CAS. | Enforce CAS consistently; audit all write paths. |
| One request deducts stock twice | Timeout treated as conflict; retries lacked idempotency. | Attach operation IDs and reconcile outcomes. |
| `@Version` present yet overwrites occur | Unverified optimistic locking support/path or bypassing writer. | Check actual CQL, Spring Data config, and contention tests. |
| Version has no value | Import/migration/TTL left row with missing metadata. | Reject invalid rows and establish version initialization. |
| Frequent CAS timeouts during flash sales | Hot partition/LWT contention or slow nodes. | Rate limit, backoff, analyze topology/latency. |
| `LOCAL_SERIAL` behaves differently across DCs | Inconsistent serial consistency scope/routing. | Define required guarantees and align configuration. |
| Deleted row "reappears" | Regular upsert, stale data, retries, TTL/tombstones, or key reuse. | Audit full data lifecycle and operation semantics. |
| Stock CAS succeeds yet reservation record missing | Partial failure across multiple partitions. | Workflow and reconciliation; do not promise atomicity beyond CAS scope. |

### Pre-Release Checklist

1. Does the primary key locate **the exact partition** and tenant boundary?
2. Which fields must be read to compute results and validate business rules?
3. Does a version/guard protect **all** relevant mutations?
4. Do all writers agree on the protocol and version increment rules?
5. On `applied=false`, does code **re-read and recompute** instead of retrying stale CQL?
6. On timeout, are operation IDs/idempotency or outcome-verification paths present?
7. Are any side effects executed before confirming CAS success?
8. Do retries enforce attempt limits, deadlines, and backoff/jitter?
9. Do regular and serial consistency match cluster/DC scope?
10. Are there integration tests for contention, partial failures, TTL/deletes, and retries?

## 22. Applied Exercises

**Question 1 — Recompute Quantity.** A and B read `remaining=8, version=3`. A reserves 2 and CAS succeeds; B wants 3 and receives `applied=false`. What values should B send after re-reading?

**Hint:** The new state is `remaining=6, version=4`. B computes `6-3=3`, `newVersion=5`, using `IF version=4`—never `8-3=5` from the stale snapshot.

**Question 2 — Out of Stock.** B wants 4 units; after conflict, re-reading shows only 2 left. Should B keep incrementing version and retrying?

**Hint:** No. That is an `OUT_OF_STOCK` outcome; the business precondition no longer holds.

**Question 3 — Applied False.** Does `wasApplied()==false` mean the server timed out?

**Hint:** No. Cassandra returned a deterministic result that the statement's condition did not apply. Re-read and recompute instead of retrying old CQL verbatim.

**Question 4 — Timeout.** The LWT may have deducted 2 units, but the response was lost. Why is re-reading and deducting 2 again wrong?

**Hint:** It can execute the same intent twice. You need an idempotency key and outcome verification.

**Question 5 — Quorum.** Both `SELECT` and `UPDATE` use `LOCAL_QUORUM`. Why can lost updates still happen?

**Hint:** The read-write pair are two separate operations. Consistency levels do not replace `IF`/CAS.

**Question 6 — @Version.** An entity field is named `version`. Can you assume every `repository.save()` uses LWT?

**Hint:** No. You need proper annotation/version-specific support, verified conditional CQL, and no bypassing writers.

**Question 7 — State Transitions.** After a conflict, the order is already `DELIVERED`, while the request wants `CANCELLED`. Is bumping version enough?

**Hint:** No. Re-run state transition rules; you may need to reject cancellation or start a return/refund workflow.

**Question 8 — Missing Version.** A legacy row has `remaining=5` but `version=null`. Should the gateway assume it is version 0 by default?

**Hint:** No. You need an explicit migration/version initialization process and concurrency tests.

**Question 9 — Multiple Tables.** Stock CAS succeeds, but inserting the reservation record fails. Can you assume the transaction rolled back automatically?

**Hint:** No. You need workflows, idempotency, and cross-table state reconciliation.

**Question 10 — Hot Partitions.** 10,000 requests contend on one SKU. Is raising max retries to 100 guaranteed to help?

**Hint:** No. It can cause LWT storms, higher latency, and worse contention; use retry budgets, rate limits, or alternative coordination.

## Summary

When using **LWT/optimistic locking** in Spring Data Cassandra, `UPDATE ... IF version = ?` returning **`[applied]=false`** is a clear signal that the stale snapshot is no longer valid for that attempt. The right handling is **re-read state → re-validate and recompute conditions/business logic → send a fresh CAS with the new version**, bounded by attempt limits and deadlines. Never change only the version in `IF` while keeping `SET` values computed from stale data.

Equally important is **distinguishing conflicts from timeouts**. A timed-out LWT may already have applied; retrying the same intent without idempotency can trigger duplicate side effects. Quorum controls replica response thresholds, whereas `IF`/LWT protects conditional updates within the appropriate scope. When invariants span multiple partitions, tables, or external services, add workflows and reconciliation.

Design a **unified version protocol across all writers**, use proper partition keys and regular/serial consistency, inspect `wasApplied()`, test concurrency, and monitor hot partitions. Repositories, `CassandraTemplate`, `CqlTemplate`, and `CqlSession` are different access layers; correctness comes from **conditional operations and decisions recomputed on fresh data**, not from the brevity or simplicity of a Java call.
