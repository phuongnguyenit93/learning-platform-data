# IF NOT EXISTS, IF EXISTS, and Conditions on Current Values in Spring Data Cassandra

## 1. When a Write Operation Must Check Prior State

An order application runs multiple Spring Boot instances. Two concurrent requests submit a command to **create the same order ID**. Both requests might call `existsById(orderId)`, see no data yet, and then each call `save(...)`. The final outcome can be one write **overwriting** the other, because Cassandra normally uses **upsert** semantics.

Another issue arises when a payment worker and a cancellation worker both read `state = CREATED`. If both use an unconditional `UPDATE`, Cassandra can acknowledge both mutations without knowing that the business rule **forbids cancelling a paid order**.

To solve these problems, Apache Cassandra supports **conditional writes** via CQL clauses:

- `INSERT ... IF NOT EXISTS`: inserts a row only when it does not exist at the target key.
- `UPDATE ... IF EXISTS`: updates a row only if the row exists.
- `DELETE ... IF EXISTS`: deletes only if the row exists.
- `UPDATE ... IF state = ?` or `IF version = ?`: applies the mutation only if the current value satisfies the condition.

These conditional writes execute through **lightweight transactions (LWT)**, based on Paxos. They serve local business invariants that **timestamps/last-write-wins** and **regular read–write consistency levels** do not protect on their own.

This lesson belongs to the **LWT and Optimistic Locking** chapter in the **SPRING_DATA_CASSANDRA** module. You will use Spring Data Cassandra repositories, `@Query`, `CassandraTemplate`, and `CqlSession`, while connecting back to query-driven table design, partition keys, consistency, paging, and performance control for distributed databases.

**Learning objectives:**

1. Write the three CQL condition groups: `IF NOT EXISTS`, `IF EXISTS`, and conditions on current values.
2. Distinguish **condition applied**, **condition not met**, and **no valid result due to error**.
3. Choose the right condition to protect **create-only**, **update-only**, **state transitions**, or **version-based optimistic locking**.
4. Read the `[applied]` flag via Java driver 4.x and handle it at the service/HTTP layer.
5. Understand LWT limitations regarding topology, cost, retries, idempotency, and operations across multiple tables/partitions.
6. Test two-writer contention against a real Cassandra instance.

## 2. Preparing a Suitable Table for the Examples

We build an order API whose primary query is **lookup by `order_id`**. Table:

~~~sql
-- app_ks is an existing test keyspace with appropriate replication.
CREATE TABLE app_ks.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    state text,
    version bigint,
    total_cents bigint,
    last_command_id uuid,
    updated_at timestamp
);
~~~

| Column | Role | Notes |
| --- | --- | --- |
| `order_id` | Partition key, also the full primary key | Each order ID locates a single row |
| `customer_id` | Regular column | Customer owning the order |
| `state` | Regular column | `CREATED`, `PAID`, `CANCELLED` |
| `version` | Regular column | Logical version number to detect stale updates |
| `total_cents` | Regular column | Amount in the smallest currency unit |
| `last_command_id` | Regular column | Supports reconciling an already-applied command |
| `updated_at` | Regular column | Business timestamp; **does not** replace version |

**Why choose a simple key?** All subsequent conditional statements act on **a single row identified by `order_id`**. This lets learners clearly see the CAS check boundary without confusing it with searching by `state` or `customer_id` cluster-wide.

When using a table with a compound key, you must locate the row/partition according to the corresponding CQL rules; do not assume `IF EXISTS` can find any arbitrary row using only a regular column.

## 3. Regular INSERT and UPDATE Have No Existence Constraints

Cassandra typically interprets `INSERT` and `UPDATE` with **upsert** semantics, unlike many RDBMSs:

~~~sql
-- If a row with the same order_id already exists, written values can replace old columns.
INSERT INTO app_ks.orders_by_id
    (order_id, customer_id, state, version, total_cents)
VALUES (?, ?, 'CREATED', 1, ?);

-- If the row does not exist yet, a regular UPDATE can also create the row.
UPDATE app_ks.orders_by_id
SET state = 'PAID'
WHERE order_id = ?;
~~~

This fact matters when the application needs **"create only"** or **"modify only if it already exists."** A `save(...)` returning an entity does not mean Cassandra checked that "this row did not exist."

### 3.1. Why Is existsById Followed by save Unsafe?

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant C as Cassandra
    participant B as Request B
    A->>C: SELECT by order_id
    C-->>A: Not found
    B->>C: SELECT by order_id
    C-->>B: Not found
    A->>C: Unconditional INSERT
    C-->>A: Success
    B->>C: Unconditional INSERT
    C-->>B: Success
    Note over C: Two checks do not atomically constrain the write
~~~

Even if both read and write use `LOCAL_QUORUM` and an appropriate replication factor, they remain **separate operations**. Between `existsById` and `save`, another writer can write. This is a **check-then-act** bug.

**Fix when create-only is required:** use **a conditional insert** `IF NOT EXISTS` so Cassandra decides at write time.

## 4. INSERT ... IF NOT EXISTS: Creating When Absent

### 4.1. Syntax and Bind Parameters

~~~sql
INSERT INTO app_ks.orders_by_id
    (order_id, customer_id, state, version,
     total_cents, last_command_id, updated_at)
VALUES (?, ?, 'CREATED', 1, ?, ?, ?)
IF NOT EXISTS;
~~~

If the row at `order_id` does not exist yet, Cassandra can apply the mutation and return a conditional result containing the flag:

~~~text
 [applied]
-----------
 True
~~~

If the row already exists, the operation **does not replace** that row and returns:

~~~text
 [applied] | ... existing values depending on server result ...
-----------+--------------------------------------------------
 False     | ...
~~~

**Do not** write logic that depends on every current column definitely being present in the result when `false`. The core, stable piece of information to decide whether creation happened is **`[applied]`**; auxiliary columns must be verified against the actual API/metadata.

### 4.2. Two Requests with the Same ID

Suppose A and B both want to create `order_id = X` with different `total_cents`. Two `INSERT ... IF NOT EXISTS` commands compete on the same key. Assuming the LWT operation completes validly, **both cannot be applied as two independent creations**: one command can be applied, while the other receives `false`.

~~~mermaid
flowchart TD
    A[Request to create order with order_id X] --> B[INSERT IF NOT EXISTS]
    B --> C{Result?}
    C -->|applied = true| D[Created new order]
    C -->|applied = false| E[Row already exists at key X]
    C -->|timeout or error| F[Outcome unknown / error]
    E --> G[Cross-check command ID if idempotency is needed]
~~~

The `IF NOT EXISTS` condition protects **row uniqueness by primary key**. It does not automatically enforce:

- Only one order per customer across the entire keyspace.
- An email never appearing in another table.
- A duplicate-intent command using **two different order IDs**.
- Writing to a timeline table and a search table in a single global ACID transaction.

If you want uniqueness by **email or username**, you must design a table/key serving that exact invariant and apply CAS at the appropriate key.

### 4.3. Recreating After TTL or DELETE

`IF NOT EXISTS` checks existence **against the current data state that Cassandra evaluates during the conditional operation**. If a row was deleted or expired via TTL and is no longer considered present, a new creation can be accepted.

Therefore, **"does not currently exist" differs from "was never allocated."** If an order ID or reservation must remain permanently unique, establish a retention/tombstone policy and a durable identifier table; do not rely on a TTL-expiring row to protect an ID for life.

## 5. UPDATE ... IF EXISTS: Modifying Only Existing Rows

A common business requirement:

> "If the order already exists, update its status; if it does not exist, do not create a new row."

CQL statement:

~~~sql
UPDATE app_ks.orders_by_id
SET state = ?, updated_at = ?
WHERE order_id = ?
IF EXISTS;
~~~

| Scenario | `[applied]` | Meaning |
| --- | --- | --- |
| Row exists and mutation completes | `true` | Update-only operation was applied |
| No row at the target key | `false` | No new row was created |
| Cassandra timeout or insufficient replicas | No valid flag | No certain conclusion about the outcome |

`UPDATE ... IF EXISTS` is especially useful for avoiding **accidental upserts**. However, it **does not** tell you whether the state is `CREATED` or `CANCELLED`, nor does it check version.

**Dangerous example:**

~~~sql
UPDATE app_ks.orders_by_id
SET state = 'PAID'
WHERE order_id = ?
IF EXISTS;
~~~

If the order **is currently `CANCELLED`** but still exists, the command can be applied. For the rule "only pay orders that are still CREATED," an **existence** condition is insufficient. You need `IF state = 'CREATED'` or the corresponding version/state check.

## 6. DELETE ... IF EXISTS: Deleting with an Existence Check

If an API needs to know whether a row existed before deletion, you can use:

~~~sql
DELETE FROM app_ks.orders_by_id
WHERE order_id = ?
IF EXISTS;
~~~

An `[applied] = true` result means the conditional delete was applied. `false` means the existence condition was not met. For an **idempotent** delete API where "deleting an already-absent row" still counts as success, LWT may not be needed:

~~~sql
-- Unconditional delete: can be designed as idempotent at the API layer.
DELETE FROM app_ks.orders_by_id
WHERE order_id = ?;
~~~

**Trade-off:** `DELETE IF EXISTS` pays consensus overhead to know "whether it existed." If the API only needs to guarantee that after the operation the row is no longer visible under the contract, it is usually best not to pay LWT cost just to distinguish an unnecessary case.

Deletes in Cassandra involve **tombstones**. `IF EXISTS` does not eliminate tombstones and does not make compaction or repair free. If the data serves an event log/audit trail, carefully review retention before deleting.

## 7. Conditions on Current Values: IF state = ?

Instead of merely asking whether the row exists, the application can ask:

> "Is the order **still in CREATED** at the moment Cassandra decides the mutation?"

~~~sql
UPDATE app_ks.orders_by_id
SET state = 'PAID', updated_at = ?
WHERE order_id = ?
IF state = 'CREATED';
~~~

If another writer already transitioned the state to `CANCELLED` before the condition was decided, the mutation transitioning to `PAID` is not applied and `[applied] = false`.

~~~mermaid
sequenceDiagram
    participant A as Payment
    participant DB as Cassandra LWT
    participant B as Cancellation
    A->>DB: IF state=CREATED SET state=PAID
    B->>DB: IF state=CREATED SET state=CANCELLED
    DB-->>A: One request may get applied=true
    DB-->>B: The other request may get applied=false
~~~

The exact outcome depends on which request wins consensus. **Do not assume A always wins** merely because the diagram places A on the left.

### 7.1. When IF state Is Not Enough

A statement checking only `state = CREATED` may **miss** changes to other columns while the state stays unchanged. For example, one staff member updates the shipping address while another worker reads the stale copy and updates the total amount; both still see `state = CREATED`.

If the business logic must detect **any modification across a set of fields**, use a logical `version` number or a multi-value condition supported by CQL. `IF state = ?` is better suited for simple **state transitions**.

## 8. IF version = ?: Explicit Optimistic Locking

A common way to prevent **lost updates** is optimistic concurrency control:

1. Read the row and remember `version = N`.
2. Build the desired update mutation with `newVersion = N + 1`.
3. Send a conditional update with `IF version = N`.
4. If `true`: the command was applied. If `false`: the data changed or no longer satisfies the condition.

Sample data:

~~~text
order_id = ...
state = CREATED
version = 7
total_cents = 125000
~~~

Conditional update:

~~~sql
UPDATE app_ks.orders_by_id
SET state = ?, version = ?, updated_at = ?
WHERE order_id = ?
IF version = ?;
~~~

Illustrative bound values:

~~~text
state           = "PAID"
new_version     = 8
updated_at      = "2026-11-25T09:00:00Z"
order_id        = order UUID
expectedVersion = 7
~~~

Two writers both expecting version 7 **cannot both succeed as two independent CAS operations on the same version-7 state**, assuming no out-of-band write breaks the rule. The losing writer must re-read and decide whether to retry against the fresh data rather than falling back to an unconditional write.

### 8.1. Why Does version Differ from a Timestamp?

- `version` is a **logical sequence number** managed by the application/update workflow.
- `updated_at` is a **business timestamp**, which can collide at the same instant or suffer clock skew.
- **Cassandra's write timestamp** governs cell reconciliation; it does not replace an `IF version` check.

Two requests can carry the same millisecond timestamp or skewed clocks; the version guard still clearly expresses "write only if the stored copy is still the one I read."

### 8.2. Rules to Make the Version Guard Meaningful

1. Initialize `version` immediately when creating the row, e.g. 1.
2. Every code path **modifying protected fields** must check and increment the version consistently.
3. Do not let an unconditional `repository.save(...)` accidentally bypass the CAS policy.
4. Never reset/reuse version numbers while the row already exists.
5. Define how legacy rows with `version = null` are migrated; do not assume null equals 0.
6. If delete-and-recreate with the same ID can happen, consider the **ABA problem**: version and state can repeat in a new lifecycle of the aggregate; enforce lifecycle/epoch rules or immutable IDs if that risk matters.
7. Guard against **integer overflow** using appropriate numeric types and policies.

### 8.3. Combining state and version

For a payment command, you can check **both**:

~~~sql
UPDATE app_ks.orders_by_id
SET state = 'PAID', version = ?, updated_at = ?
WHERE order_id = ?
IF version = ? AND state = 'CREATED';
~~~

This states clearly: the data has not changed since it was read **and** the state still allows payment. Verify condition syntax against your target CQL version. When the condition is not met, the server may return current values for inspection, though the service should still rely on `[applied]` and re-read when the exact reason is needed.

## 9. Comparing Four Common Conditions

| CQL Condition | What Does It Check? | Suitable Use Case | When Is It Insufficient? |
| --- | --- | --- | --- |
| `INSERT IF NOT EXISTS` | Row at key does not exist yet | Create-only, reservation by key | Need to check state in another row/table |
| `UPDATE IF EXISTS` | Row at key currently exists | Update-only, avoid upsert | State machine/version concurrency |
| `DELETE IF EXISTS` | Row at key currently exists | API needs to distinguish deleting existing data | Simple idempotent delete not needing existence info |
| `UPDATE IF state = ?` | Current state value matches | Conditional state transition | Other fields change while state stays the same |
| `UPDATE IF version = ?` | Logical version matches | Optimistic locking | Another code path bypasses version |
| `UPDATE IF version = ? AND state = ?` | Version and state both match | Critical update rules | Invariant spans multiple partitions/tables |

**The right choice is not necessarily the most complex condition.** Each extra condition should stem from a clearly articulated business invariant.

## 10. LWT and the [applied] Flag: Three Outcomes to Keep Separate

A conditional write returns a special result set with an `[applied]` column. Distinguish:

~~~mermaid
flowchart TD
    A[Execute conditional mutation] --> B{Valid result received?}
    B -->|Yes| C{applied?}
    C -->|true| D[APPLIED: condition satisfied]
    C -->|false| E[NOT_APPLIED: condition not satisfied]
    B -->|No| F[ERROR or unknown outcome]
    E --> G[Determine reason based on statement type]
    F --> H[Classify error; do not infer false]
~~~

| Result | Meaning at the CQL Layer | Application Action |
| --- | --- | --- |
| `[applied] = true` | Cassandra applied the conditional mutation | Return success per the use case |
| `[applied] = false` | Conditional operation completed, but condition was not met | Already exists / not found / stale version / conflict depending on statement |
| `ReadTimeout`, `WriteTimeout`, `Unavailable`, or other errors | No successful conditional result to interpret | Classify, log, and handle unknown state; do not report a false `false` |

An exception caused by **invalid schema**, **insufficient permissions**, or **invalid parameters** must be recognized as a configuration/input error. A timeout can leave an **uncertain outcome**; do not treat all exceptions as having the same root cause.

### 10.1. False Does Not Mean 404

- `INSERT IF NOT EXISTS` returns false → usually **row already exists**; may return 409 or idempotent replay.
- `UPDATE IF EXISTS` returns false → usually **row not found**; may return 404.
- `UPDATE IF version = ?` returns false → **conflict/stale state** or row deleted; usually 409, sometimes requires re-reading.
- `DELETE IF EXISTS` returns false → row already absent; an idempotent delete API can still return 204.

Do not write a single `if (!applied) return 404;` handler shared across all CAS types.

### 10.2. Current Columns Returned When False

Some conditional queries return additional **currently stored values** when the condition is not met. However:

- The set of returned columns varies by statement and Cassandra version.
- It may not include every entity column.
- A null value in the result **does not always mean the entire row does not exist**.
- Observed values can change right after the LWT finishes if another writer is active.

If the service needs to distinguish the detailed reason for a conflict, perform a **controlled lookup after a false result** and accept that the data may have changed again; avoid treating a false result as an indefinitely immutable snapshot.

## 11. Java Driver 4.x: ResultSet.wasApplied()

When the business logic needs to know definitively whether the condition was applied, the Java driver provides **`ResultSet.wasApplied()`**.

### 11.1. A Gateway Preparing Statements Once

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class OrderCasGateway {
    private final CqlSession session;
    private final PreparedStatement createIfAbsent;
    private final PreparedStatement updateIfVersion;
    private final PreparedStatement updateIfPresent;

    public OrderCasGateway(CqlSession session) {
        this.session = Objects.requireNonNull(session);
        this.createIfAbsent = session.prepare(
            "INSERT INTO app_ks.orders_by_id " +
            "(order_id, customer_id, state, version, " +
            " total_cents, last_command_id, updated_at) " +
            "VALUES (?, ?, 'CREATED', 1, ?, ?, ?) " +
            "IF NOT EXISTS"
        );
        this.updateIfVersion = session.prepare(
            "UPDATE app_ks.orders_by_id " +
            "SET state = ?, version = ?, " +
            "last_command_id = ?, updated_at = ? " +
            "WHERE order_id = ? " +
            "IF version = ? AND state = ?"
        );
        this.updateIfPresent = session.prepare(
            "UPDATE app_ks.orders_by_id " +
            "SET updated_at = ? WHERE order_id = ? IF EXISTS"
        );
    }

    public boolean create(
            UUID orderId, UUID customerId, long cents,
            UUID commandId, Instant now) {
        ResultSet result = session.execute(
            createIfAbsent.bind(orderId, customerId, cents,
                                commandId, now)
        );
        return result.wasApplied();
    }

    public boolean payIfUnchanged(
            UUID orderId, long expectedVersion,
            UUID commandId, Instant now) {
        if (expectedVersion == Long.MAX_VALUE) {
            throw new IllegalArgumentException("Version overflow");
        }
        ResultSet result = session.execute(
            updateIfVersion.bind(
                "PAID", expectedVersion + 1,
                commandId, now, orderId,
                expectedVersion, "CREATED")
        );
        return result.wasApplied();
    }

    public boolean touchIfPresent(UUID orderId, Instant now) {
        ResultSet result = session.execute(
            updateIfPresent.bind(now, orderId)
        );
        return result.wasApplied();
    }
}
~~~

This code illustrates **Java driver 4.x**, assuming `app_ks` already exists and using an application-managed `CqlSession`. Parameters must be validated at the service or gateway per the contract; `null`/UNSET handling for each type should be deliberate rather than passing blindly for Cassandra to guess.

**Key points:**

1. `PreparedStatement` is a fixed template that can be reused for the lifetime of the same `CqlSession`.
2. Each request creates a new `BoundStatement` via `bind(...)`, avoiding value mix-ups across threads.
3. Never concatenate UUID or state values from HTTP requests directly into CQL.
4. `wasApplied()` is meaningful for **conditional writes**; do not use it to infer modified row counts on a regular `UPDATE`.
5. If `session.execute(...)` throws an exception, the method **does not return false**; the caller receives the error and handles it per policy.
6. Returning true does not mean an operation on a **second denormalized table** also succeeded.

### 11.2. Reading Additional Current Values

When an LWT fails, you may need extra information about the stored version:

~~~java
ResultSet result = session.execute(boundConditionalUpdate);

if (result.wasApplied()) {
    return TransitionResult.applied();
}

// If the exact reason is needed, re-read via SELECT by primary key.
return TransitionResult.conflict();
~~~

`TransitionResult` is an application-defined result type. The example intentionally avoids blindly calling `result.one().getLong("version")`, because columns returned on `false` do not always match a complete entity projection.

If you re-read to explain a conflict, understand that it is **a fresh query** and may observe different values due to concurrent writes. Do not use error/diagnostic details as a substitute CAS condition.

## 12. Spring Data Cassandra: @Query, @Modifying, and Return Type Limits

A repository with entity mapping remains very useful for **reading rows by key**:

~~~java
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderRow {
    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("state")
    private String state;

    @Column("version")
    private Long version;

    @Column("updated_at")
    private Instant updatedAt;

    protected OrderRow() {}

    public UUID getOrderId() { return orderId; }
    public String getState() { return state; }
    public Long getVersion() { return version; }
    public Instant getUpdatedAt() { return updatedAt; }
}
~~~

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderRepository
        extends CassandraRepository<OrderRow, UUID> {
    // Inherited findById(...) and repository operations.
}
~~~

For conditional CQL, Spring Data Cassandra may allow declaring `@Query` and modifying query mechanisms depending on the library line:

~~~java
import org.springframework.data.cassandra.repository.Modifying;
import org.springframework.data.cassandra.repository.Query;

// Declared inside a repository compatible with your library version.
@Modifying
@Query("UPDATE app_ks.orders_by_id " +
       "SET state = ?0 WHERE order_id = ?1 IF EXISTS")
void updateExistingState(String state, UUID orderId);
~~~

**This is an example of expressing the CQL statement, not an API guaranteed to return the CAS flag.** When a method returns `void`, the caller receives no indication of whether the condition was applied. Furthermore, a `boolean` return type on a modifying query method **does not automatically mean `[applied]`**; supported contracts depend on the Spring Data Cassandra version.

Verify **annotation support**, **parameter syntax**, **return types**, and **runtime behavior** on the exact version you are running. If the business logic must know the true/false outcome of an LWT, a **custom repository fragment/gateway using `CqlSession` and `wasApplied()`** is an explicit, easily testable choice.

### 12.1. Can You Use @Version?

Some Spring Data Cassandra lines support optimistic locking for entities annotated with **`@Version`** under framework-specific rules. However:

- Check against your **exact Spring Data Cassandra version**.
- Distinguish a framework-recognized `@Version` from an ordinary field named `version`.
- Verify `save(...)` paths, new vs. existing entity state, initial version values, and exceptions thrown on optimistic locking failure.
- Do not mix write paths that **bypass the version mechanism** with CAS write paths and expect the version to protect all data.
- Write two-writer integration tests to prove actual behavior; do not rely solely on the annotation appearing in code.

The CQL gateway example in this lesson **manages the version manually** so learners clearly see the `IF version = ?` condition. In real applications, you may choose the framework-supported `@Version` mechanism **or** a dedicated gateway, but establish a single concurrency-management authority to avoid unsynchronized version increments.

## 13. Regular Consistency and Serial Consistency in LWT

LWT has a different cost profile than regular writes because it requires **Paxos consensus**. In Java driver 4.x, two consistency levels serve distinct roles:

| Type | Examples | Purpose |
| --- | --- | --- |
| **Regular consistency** | `LOCAL_QUORUM`, `QUORUM` | Replica response requirement during the statement's normal read/write phase |
| **Serial consistency** | `LOCAL_SERIAL`, `SERIAL` | Consensus scope for the conditional operation |

Example:

~~~java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

BoundStatement conditional = updateIfVersion
    .bind("PAID", expectedVersion + 1,
          commandId, now, orderId,
          expectedVersion, "CREATED")
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

ResultSet result = session.execute(conditional);
boolean applied = result.wasApplied();
~~~

This example assumes `updateIfVersion`, `session`, and the corresponding bound values are already in scope. **Do not treat `LOCAL_QUORUM + LOCAL_SERIAL` as a universal default for every cluster**: in multi-DC setups, `LOCAL_SERIAL` restricts consensus scope locally per system rules. If the business logic needs strong cross-DC semantics, design topology, CL, routing, and failover together.

**Regular quorum does not replace CAS.** Even when a read/write CL pair has quorum overlap, two writers can still both read stale state and perform unconditional writes. The `IF` clause is where Cassandra checks contention via LWT—not merely raising the replica acknowledgment count on an `UPDATE`.

### 13.1. LWT Is Not a Global Relational Transaction

LWT does not automatically provide a multi-table/multi-partition ACID transaction with RDBMS-style isolation. An `INSERT IF NOT EXISTS` on a username reservation table does not automatically make profile creation in another partition atomic.

When multiple tables are involved, use **workflows with idempotency and reconciliation**, or designate a single source of truth and build projections for other query tables.

## 14. Handling Conflicts: False Does Not Mean Auto-Retry

Suppose two workers both read `version = 7`:

~~~text
T0: Order has state=CREATED, version=7
T1: A prepares IF version=7 -> PAID, version=8
T2: B prepares IF version=7 -> CANCELLED, version=8
T3: A gets [applied]=true
T4: B gets [applied]=false
~~~

When B receives false, there are at least two strategies:

**Strategy 1 — Return a conflict:** B returns a business error / HTTP 409 so the client reloads the fresh state and decides. Suitable when the action requires user confirmation.

**Strategy 2 — Re-read and re-evaluate the command:** B loads the new state/version and checks if the cancellation request is still valid. If the order is already `PAID`, it may need to **reject the cancellation**; if the prior change does not affect the request, B can build a new command using the new expected version.

**Mistake to avoid:**

~~~java
while (!gateway.payIfUnchanged(orderId, version, commandId, now)) {
    version++;  // Wrong: guessing increments without reading/checking actual state.
}
~~~

This loop can run forever and destroys the purpose of checking state. Retrying is not "trying to win a race at all costs"; it must respect business invariants and load limits.

## 15. Retrying After Timeouts Requires Idempotency, Not Just CAS

A timeout creates a difficult scenario:

~~~text
Client -> Cassandra: INSERT IF NOT EXISTS, order_id = X, command_id = C
Cassandra: may have already decided/applied the mutation
Client: lost response or timed out
Client retries same command C
Cassandra: returns [applied] = false because row X already exists
~~~

A `false` on the retry **does not prove the first request failed**. Either command C itself created the row, or another writer created it first. That is why the sample table includes `last_command_id`.

### 15.1. Reconciling via Command ID

When `INSERT IF NOT EXISTS` returns false:

1. Re-read the row by `order_id` using an appropriate CL.
2. Compare `last_command_id` with the current request's `commandId`.
3. If they match and the payload does not conflict, you can treat it as an **idempotent replay** per contract.
4. If they differ, you can return a **conflict**.
5. If the re-read fails or remains uncertain, do not arbitrarily declare creation succeeded or failed.

**This is a simplified model:** a single `last_command_id` column stores only **the last command**, so across multiple sequential operations it does not replace an **idempotency ledger** storing outcomes of multiple requests. For critical business flows, design a command/outcome table keyed by stable IDs with an explicit retention policy.

### 15.2. When a Timeout Occurs on UPDATE IF version

Suppose the first `IF version=7` succeeded, but the response was lost. Retrying the exact same command with expected version 7 may return false because the version is now 8.

Do not treat false as "the command never succeeded"; reconcile using the command ID or another durable source of truth. One approach uses **version and command ID** to tell who changed the state; for multiple consecutive commands, retain the corresponding history/deduplication mechanism.

## 16. Using Results at the Service and HTTP API Layers

Do not return an ambiguous bare boolean from every endpoint. A service can define:

~~~java
public enum CreateOrderOutcome {
    CREATED,
    ALREADY_EXISTS,
    REPLAYED
}

public enum TransitionOutcome {
    APPLIED,
    CONFLICT
}
~~~

These enums represent only **business outcomes with a valid response**. Timeout/Unavailable errors must go through a dedicated exception/unknown-state path rather than returning a fake `CONFLICT`.

A possible HTTP convention:

| Use Case | CAS Result | Suggested HTTP Response |
| --- | --- | --- |
| Create order via `IF NOT EXISTS` | true | `201 Created` |
| Create order with same ID by another request | false | `409 Conflict` |
| Retry create order, reconciliation sees same command | false, but already processed | Return idempotent result per contract |
| Update-only via `IF EXISTS` | true | `200 OK` or `204 No Content` |
| Update-only when row is absent | false | `404 Not Found` |
| State transition via `IF state/version` | true | `200 OK` or `204 No Content` |
| State transition on modified row | false | `409 Conflict` or response asking to reload |
| Idempotent delete via `DELETE IF EXISTS` | false due to absence | May return `204 No Content` per API design |
| LWT timeout or cluster unavailable | No valid `[applied]` flag | Technical error / unknown-state response; do not fabricate 404/409 |

This is an **application convention**, not an HTTP status generated by Cassandra. Do not overuse HTTP 409 for all database errors: topology, mapping, authentication, and invalid query errors need separate diagnosis.

## 17. LWT Does Not Automatically Handle Denormalization and Multiple Partitions

Cassandra applications frequently write the same entity into multiple query tables:

~~~text
orders_by_id
orders_by_customer_day
orders_by_state_day
~~~

An `INSERT IF NOT EXISTS` in `orders_by_id` only protects the condition of **the target row/table**. It does not make writes to two other tables atomic with the first operation.

~~~mermaid
flowchart TD
    A[CAS create orders_by_id] --> B{applied?}
    B -->|true| C[Write orders_by_customer_day]
    B -->|false| D[Conflict or replay]
    C --> E{Secondary table write succeeded?}
    E -->|Yes| F[Complete workflow]
    E -->|No or timeout| G[Retry/reconcile secondary table]
~~~

If creating the primary row succeeds while updating the secondary table fails, you need a **durable handoff** or a workflow that can re-run without corrupting data.

Do not assume **CQL BATCH** turns arbitrary cross-partition mutation groups into transactions with relational-SQL isolation/serializability. Batches have their own atomicity semantics and limits; conditional batches/LWT carry extra partition and version constraints. Before using them, verify your DDL, Cassandra-accepted CQL, and performance characteristics.

If the business logic requires complex coordination across multiple objects, consider an **event log + projection** pattern, single-writer per aggregate, or an appropriate workflow/saga, rather than stretching one `IF EXISTS` into a promise that "the whole system is synchronized."

## 18. Performance: Paxos Cost and Partition Contention

LWT offers condition protection but requires more replica communication phases than regular writes. Therefore:

- LWT tail latency can be higher than unconditional writes.
- A hot partition with many concurrent CAS writers can cause contention.
- Continuous retries after false/timeout can amplify load and keep contention high.
- LWT does not replace **proper partition keys, avoiding scans, projections, or paging**.
- Prepared statements reduce CQL preparation overhead, but **do not eliminate Paxos consensus cost**.

| Need | Initial Choice |
| --- | --- |
| Write sensor readings by unique key, policy permits overwrite | Regular write; LWT not necessarily needed |
| Create only one reservation per item code | `IF NOT EXISTS` |
| Update entity only when it already exists | `IF EXISTS` if existence status is truly needed |
| Allow only valid state transitions | `IF state = ?` or `IF version = ?` |
| Update two tables in different partitions as one workflow | CAS at source of truth + retry/reconciliation |
| Store full event history and support replay | Dedicated event log / event sourcing |

### 18.1. Metrics to Measure

1. P50/P95/P99 latency of conditional writes versus regular writes.
2. `[applied] = false` rate per statement type, without mixing business conflicts and timeouts.
3. LWT timeouts, unavailable errors, and retry frequency.
4. Number of concurrent writers on the same partition and hot-partition levels.
5. Replica count / cluster health, DC routing, and serial/regular consistency choices.
6. Number of secondary-table workflow steps awaiting reconciliation.
7. Partition size, tombstones, TTLs, compaction, and read amplification.

Do not claim a CL pair or conditional query is "the fastest" without measuring on real workload and topology.

## 19. Common Mistakes When Using IF

| Bad Practice | Consequence | Fix |
| --- | --- | --- |
| `existsById` then `save` for unique creation | Race condition | `INSERT IF NOT EXISTS` on the proper key |
| `UPDATE IF EXISTS` for conditional state transition | Checks existence only, does not guard transition | `IF state = ?` or `IF version = ?` |
| Treating `[applied] = false` as a Cassandra error | Misleading infrastructure error reports | Interpret according to condition type |
| Treating timeout as `false` | Can report false failure when CAS already applied | Distinguish unknown from condition false |
| Treating a `void` `@Modifying` method as applied=true | Silently misses conflicts | Verify CAS outcome explicitly |
| Assuming a plain field named `version` enables optimistic locking | Unconditional writes break the version guard | Use tested/supported `@Version` API or manual CAS |
| Writer A uses CAS while Writer B still uses `save` | Writer B overwrites protected data | Standardize all write paths |
| Infinite retry loop on version mismatch | High load, may write wrong business state | Re-read, validate command, limit retries |
| Using `USING TIMESTAMP` to enforce check-then-act | Timestamps do not check current state | Use conditional writes |
| Treating `INSERT IF NOT EXISTS` as enterprise-wide uniqueness | Only protects the target key | Design reservation table by business key |
| Assuming LWT on one table commits another table | Denormalized data can drift | Workflow/outbox/reconciliation |
| Assuming `LOCAL_SERIAL` is cluster-wide DC consensus | Wrong condition scope in multi-DC | Design appropriate CL/topology |

## 20. Integration Testing Against Real Cassandra

A unit test with a mocked gateway can verify that the service distinguishes `true` and `false`. However, it **cannot prove** that Paxos prevents two concurrent writers or that the CQL is valid for Cassandra. Integration tests are required.

### 20.1. Testing IF NOT EXISTS Twice

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

@Test
void insertIfNotExistsAppliesOnlyOnce() {
    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();
    UUID commandId = UUID.randomUUID();

    PreparedStatement insert = session.prepare(
        "INSERT INTO app_ks.orders_by_id " +
        "(order_id, customer_id, state, version, total_cents, " +
        " last_command_id) " +
        "VALUES (?, ?, 'CREATED', 1, ?, ?) IF NOT EXISTS"
    );

    boolean first = session.execute(
        insert.bind(orderId, customerId, 1000L, commandId)
    ).wasApplied();

    boolean second = session.execute(
        insert.bind(orderId, customerId, 9000L, UUID.randomUUID())
    ).wasApplied();

    assertTrue(first);
    assertFalse(second);

    PreparedStatement select = session.prepare(
        "SELECT total_cents FROM app_ks.orders_by_id " +
        "WHERE order_id = ?"
    );
    long stored = session.execute(select.bind(orderId))
        .one().getLong("total_cents");
    assertEquals(1000L, stored);
}
~~~

This example uses JUnit 5, with `CqlSession session` created in a test fixture and schema already present. Do not initialize/close a session on every call; use a lab environment and avoid writing test fixtures into production. Random UUIDs reduce test collisions, though tests still need a data cleanup policy.

### 20.2. Testing Optimistic Locking with Two Writers

Prepare a row with `state=CREATED`, `version=7`. Two tasks concurrently invoke a conditional update:

~~~text
Worker A: UPDATE ... SET state=PAID, version=8
          WHERE order_id=X IF version=7 AND state=CREATED
Worker B: UPDATE ... SET state=CANCELLED, version=8
          WHERE order_id=X IF version=7 AND state=CREATED

Expectation (with no other writer breaking the guard):
  exactly one applied=true;
  exactly one applied=false;
  final version=8;
  final state matches the applied mutation.
~~~

Use a barrier so both tasks start together after data setup. Do not assert that **A always wins**, because execution scheduling and coordinators are not determined by task placement order in the test.

### 20.3. Required Scenario Matrix

| Scenario | Query | Expectation |
| --- | --- | --- |
| Create absent row | `INSERT IF NOT EXISTS` | `true` |
| Recreate same ID | `INSERT IF NOT EXISTS` | `false`, existing row not overwritten |
| Update-only when row exists | `UPDATE IF EXISTS` | `true` |
| Update-only when row is absent | `UPDATE IF EXISTS` | `false`, no upsert |
| Delete existing row | `DELETE IF EXISTS` | `true` |
| Delete again | `DELETE IF EXISTS` | `false` |
| State still `CREATED` | `IF state = 'CREATED'` | `true` |
| State already `CANCELLED` | `IF state = 'CREATED'` | `false` |
| Version matches | `IF version = 7` | `true`, version increments |
| Version differs | `IF version = 7` | `false` |
| Two writers on same version | Two conditional updates | Only one applies on the protected state |
| Retry after lost response | Resend same command ID | Reconcile; do not report false as definite failure |
| Driver timeout | Any LWT | Exception; do not turn into condition false |
| Out-of-band unconditional write | `save(...)` or regular CQL update | Test exposes path breaking the version guard |
| Row TTL expired | `INSERT IF NOT EXISTS` | Observe condition per current data state |

### 20.4. Verifying Schema, Consistency, and Errors

Against a lab cluster, also verify:

- Does the query bind **the exact primary key** and keyspace?
- Does the `@Modifying` path actually let you retrieve LWT information? Do not assume from method return types.
- Does `LOCAL_SERIAL` or `SERIAL` have the right scope for the topology?
- Does re-reading after CAS use an appropriate CL to interpret the data?
- Does the API classify Timeout/Unavailable properly instead of mixing them with conflicts?
- Never run fault injection on a production cluster.

## 21. Capstone Exercise: Order Creation, Update, and Cancellation API

**Context:** build an API allowing order creation, status updates, and cancellation across multiple Spring Boot instances sharing Cassandra.

**Implementation requirements:**

1. Create `orders_by_id` per Section 2, initializing version and command ID.
2. Implement `createOrder(...)` using `INSERT IF NOT EXISTS`; distinguish `CREATED` and `ALREADY_EXISTS`.
3. Add idempotency via `commandId`; resend the same request after a simulated timeout and explain the reconciliation logic.
4. Implement `touchExistingOrder(...)` using `UPDATE IF EXISTS`; verify no new row is created.
5. Implement `payOrder(...)` using `IF version = ? AND state = 'CREATED'`; return `APPLIED` or `CONFLICT`.
6. Implement `cancelOrder(...)` with corresponding state rules; do not use regular writes to bypass conflicts.
7. Run two competing writers with the same expected version; verify only one conditional mutation wins.
8. Use `ResultSet.wasApplied()`; do not treat a `void` repository method as proof of applied=true.
9. Expose an HTTP endpoint per action and define statuses 201, 204, 404, 409 alongside infrastructure error categories.
10. Add an `orders_by_customer_day` table for list views; define the workflow when the primary-table CAS succeeds but the secondary-table write fails.
11. Measure latency and conflict rate as concurrent writers increase; design retry/backoff limits.
12. Write a brief explanation: **when `IF EXISTS` alone is enough, when `IF state/version` is required, and why a timeout differs from false**.

**Acceptance criteria:** every critical create/update path expresses **conditions at Cassandra**, the service reads `[applied]` properly, conflicts are not turned into connection errors, timeouts are not turned into `false`, and multi-table workflows have a clear recovery strategy.

## 22. Self-Check Questions

1. Why is `existsById(id)` followed by `save(entity)` unsafe when two requests create the same ID?
2. How does regular Cassandra `INSERT` differ from `INSERT IF NOT EXISTS`?
3. **Which key's** uniqueness does `IF NOT EXISTS` protect? Does it protect an email in another table?
4. What does `UPDATE IF EXISTS` solve that an unconditional `UPDATE` does not?
5. Why can `UPDATE IF EXISTS` still violate a state machine?
6. When is `DELETE IF EXISTS` worth using, and when is a regular idempotent delete sufficient?
7. How does `IF state = 'CREATED'` differ from `IF version = 7` in the scope of conflicts detected?
8. Why must the version be incremented inside the same mutation protected by `IF version`?
9. If a row has no version yet or was deleted and recreated, what scenarios must be considered?
10. When `[applied]` is false, why should you not default to returning HTTP 404?
11. Can a `WriteTimeout` on an LWT prove the mutation did not happen?
12. How does `ResultSet.wasApplied()` differ from reading an entity via `SELECT`?
13. Why is a `@Modifying void` method insufficient for an API that needs to know about optimistic conflicts?
14. Does a Java field named `version` automatically ensure every repository save uses CAS?
15. How does regular consistency differ from LWT serial consistency?
16. Why must `LOCAL_SERIAL` be evaluated carefully in multi-datacenter systems?
17. If a client retries the same command after a timeout and CAS returns false, how do you distinguish a replay from a different command?
18. Why might a single `last_command_id` column not be enough to deduplicate every historical request?
19. Does an LWT on one table guarantee atomic updates to another table in a different partition?
20. Which tests need to run against a real Cassandra instance rather than just mocked repositories?
21. When does Paxos overhead outweigh the value of the condition?
22. Why do prepared statements and `QUORUM` not automatically fix check-then-act race conditions?

**Key takeaway:** `IF NOT EXISTS` checks that **the row does not exist**, `IF EXISTS` checks that **the row exists**, and `IF state/version = ?` checks **current values** to protect state transitions and optimistic locking. **`[applied] = true` means the mutation was applied; `false` means the condition was not met; timeouts/exceptions do not mean `false`**. In Spring Data Cassandra, verify the return types of `@Query`/`@Modifying` or use `CqlSession` and `ResultSet.wasApplied()` to retrieve the flag unambiguously. LWT enforces invariants requiring consensus on suitable keys, but does not replace partition design, consistency, paging, idempotency, multi-table recovery, and performance control in distributed systems.
