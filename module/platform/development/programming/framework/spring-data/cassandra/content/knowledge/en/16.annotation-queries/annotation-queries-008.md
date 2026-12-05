# IF EXISTS, IF NOT EXISTS, and Conditional Results in Spring Data Cassandra

## 1. The Business Problem: Read-Then-Write Cannot Prevent Races

Suppose an order service runs across multiple Spring Boot instances. Two nearly simultaneous requests try to **create the same order**:

1. Request A asks: "Does an order with this ID exist yet?" and gets "no."
2. Request B also asks and gets "no."
3. A writes the order; B also writes, potentially overwriting columns of the row A just created.

This is a classic `check-then-act` **race condition**. Whether the application uses `CassandraRepository`, `CassandraTemplate`, or `CqlTemplate`, calling `existsById(...)` before `save(...)` **does not make the two operations atomic**.

**Apache Cassandra** provides **conditional write** statements:

- `INSERT ... IF NOT EXISTS`: creates the row only if the absence condition is met.
- `UPDATE ... IF EXISTS`: updates only if the row currently exists.
- `DELETE ... IF EXISTS`: deletes only if the row currently exists.
- `UPDATE ... IF version = ?` or `IF state = ?`: mutates only if the stored value still matches the expected value.

These operations use **lightweight transactions (LWT)** backed by Paxos consensus within the conditional row/partition scope—not arbitrary relational SQL transactions.

Within the **`@Query` Queries** chapter of the **SPRING_DATA_CASSANDRA** module, this lesson focuses on **condition semantics and reading conditional outcomes**: when a mutation is actually applied, when a condition fails, when a query errors out, and how to propagate those outcomes up to the service/API layer.

After this lesson, you should be able to:

1. Write and explain `IF EXISTS`, `IF NOT EXISTS`, and value-comparison conditions on a row.
2. Distinguish **`[applied] = true`**, **`[applied] = false`**, empty reads, and **exceptions**.
3. Declare conditional CQL with `@Query`/modifying mechanisms, while understanding why a `void` repository method is insufficient when business logic needs the conditional result.
4. Use Java Driver 4.x `CqlSession` and `ResultSet.wasApplied()` to retrieve LWT outcomes unambiguously.
5. Design concurrency handling, consistency, retries, idempotency, performance, and real-Cassandra tests.

## 2. Test Schema and Row Identification

To scope examples to **one row in one partition**, use an orders table:

~~~sql
-- Keyspace app_ks must be created beforehand with cluster-appropriate replication.
CREATE TABLE app_ks.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    state text,
    version int,
    total_cents bigint,
    updated_at timestamp
);
~~~

| Column | Role | Meaning |
| --- | --- | --- |
| `order_id` | **Primary key and partition key** | Row identifier; sufficient to route to a single partition |
| `customer_id` | Regular column | Owner of the order |
| `state` | Regular column | E.g., `CREATED`, `PAID`, `CANCELLED` |
| `version` | Regular column | Version number for optimistic concurrency |
| `total_cents` | Regular column | Monetary amount in smallest unit, avoiding floating-point money types |
| `updated_at` | Regular column | Business update timestamp |

This example uses a single `order_id uuid` **partition key** to keep CAS results easy to follow. If a schema has a composite partition key and clustering columns, you must still supply **all required primary key components** and obey conditional DML limits in your Cassandra version; never treat `IF` as permission to update across arbitrary partitions.

**Remember:** `IF EXISTS` checks the existence of **the row at the target key**. It does not search rows by a regular column, nor does it check whether "an order for the same customer already exists in another table."

## 3. How Do Conditional Writes Differ from Standard Writes?

With unconditional CQL:

~~~sql
INSERT INTO app_ks.orders_by_id
    (order_id, customer_id, state, version, total_cents)
VALUES (?, ?, ?, ?, ?);
~~~

In Cassandra, `INSERT` normally has **upsert** semantics: on an existing key, the written columns update the existing row via last-write-wins/timestamps. Do not treat it like an RDBMS `INSERT` that throws a duplicate primary-key error.

The conditional counterpart:

~~~sql
INSERT INTO app_ks.orders_by_id
    (order_id, customer_id, state, version, total_cents)
VALUES (?, ?, ?, ?, ?)
IF NOT EXISTS;
~~~

The condition gives the operation the semantics **"create only if no row exists at this key yet."** Cassandra returns a **conditional result** so the client knows whether the condition held.

| State at Key | Standard `INSERT` | `INSERT ... IF NOT EXISTS` |
| --- | --- | --- |
| No row exists | Writes data | Writes data; `[applied] = true` if successful |
| Row already exists | Upserts/overwrites written columns | Does not overwrite with new values; `[applied] = false` |
| Request timeout or insufficient replicas | Write state may be uncertain | Conditional state may be uncertain; **never infer `false`** |

**Never equate** a `false` condition result with "Cassandra failed to execute the CQL." `[applied] = false` is a **valid business result** of a protocol-successful statement.

## 4. `INSERT ... IF NOT EXISTS`: Unique Creation by Key

### 4.1. CQL and Expected Result

~~~sql
INSERT INTO app_ks.orders_by_id
    (order_id, customer_id, state, version, total_cents)
VALUES (
    11111111-1111-4111-8111-111111111111,
    22222222-2222-4222-8222-222222222222,
    'CREATED',
    1,
    125000
)
IF NOT EXISTS;
~~~

The first time, if no row exists, Cassandra returns a result containing the applied flag:

~~~text
 [applied]
-----------
 True
~~~

When called again with the same `order_id` once the row exists, the result typically looks like:

~~~text
 [applied] | ... existing columns if returned by server ...
-----------+------------------------------------------------
 False     | ...
~~~

This output is illustrative. **Which extra columns appear when a condition fails varies by statement type and Cassandra/driver version**; do not write code assuming every column will always be present. The stable contract is the **`[applied]` flag**.

In particular, if the first attempt succeeded on Cassandra but the client lost the response, a retried `IF NOT EXISTS` returns **false**. That does not prove the first request failed; compare a **request ID** or stored attributes to distinguish "my earlier attempt created it" from "another request created it."

### 4.2. Scope of "Uniqueness"

`INSERT ... IF NOT EXISTS` protects **that specific row/partition identity**. In `orders_by_id`, it stops two writers from creating conflicting payloads under **the same `order_id`**.

It **does not automatically guarantee**:

- That each customer has only one order across the entire cluster.
- That each email appears only once when email is not the primary key of the table being written.
- That two different tables are updated simultaneously.
- That a condition checked in partition A simultaneously guards a mutation in partition B.

To enforce uniqueness on another business attribute, design a **lookup/reservation table keyed by that attribute** and coordinate updates to other tables via a controlled workflow.

## 5. `UPDATE ... IF EXISTS`: Preventing Accidental Row Creation

In Cassandra, an ordinary `UPDATE` can create a row at a previously nonexistent key:

~~~sql
UPDATE app_ks.orders_by_id
SET state = 'PAID'
WHERE order_id = 11111111-1111-4111-8111-111111111111;
~~~

For an API meant to "update only an existing order," upsert behavior can corrupt business state. Add `IF EXISTS`:

~~~sql
UPDATE app_ks.orders_by_id
SET state = ?, updated_at = ?
WHERE order_id = ?
IF EXISTS;
~~~

| State | Conditional Result |
| --- | --- |
| Row exists and mutation completes | `[applied] = true` |
| Row does not exist when condition is evaluated | `[applied] = false` |
| Insufficient replicas reachable, timeout, permission/schema error | **Exception or uncertain state**, never `false` |

**Crucial limitation:** `IF EXISTS` checks **existence only**; it does not verify that a transition `CREATED → PAID` is valid. If the row exists with state `CANCELLED`, the query above can still update it to `PAID`.

When the current state is a business precondition, use a **value comparison** such as `IF state = 'CREATED'`, or the version/compare-and-set pattern in section 7.

## 6. `DELETE ... IF EXISTS`: Conditional Deletion Results

If business logic needs to know whether a delete actually removed an existing row, use:

~~~sql
DELETE FROM app_ks.orders_by_id
WHERE order_id = ?
IF EXISTS;
~~~

Outcomes:

- `[applied] = true`: the existence condition held and the conditional delete was accepted.
- `[applied] = false`: at evaluation time, no row existed at that key per operation semantics.
- **Exception/timeout**: you cannot infer from a network error whether the deletion occurred.

Not every delete API needs an LWT. For a client-facing **idempotent** `DELETE` API (where deleting an absent row is still treated as success), a normal `DELETE` can be simpler and cheaper. Use `IF EXISTS` when **"whether it existed beforehand" is genuinely part of the API contract**.

Note: Cassandra uses **tombstones** for deletes. Adding `IF EXISTS` does not make deletes free, eliminate tombstones, or replace TTL/compaction tuning and query-driven schema design.

## 7. Conditional Comparisons: `IF state = ?` and `IF version = ?`

### 7.1. Blocking Invalid State Transitions

Suppose an order may only be paid if it is still in `CREATED`:

~~~sql
UPDATE app_ks.orders_by_id
SET state = 'PAID', updated_at = ?
WHERE order_id = ?
IF state = 'CREATED';
~~~

Two writers compete:

~~~mermaid
sequenceDiagram
    participant A as Writer A
    participant C as Cassandra / LWT
    participant B as Writer B
    A->>C: IF state = CREATED, SET state = PAID
    B->>C: IF state = CREATED, SET state = CANCELLED
    C-->>A: One operation may return [applied] = true
    C-->>B: The other may return [applied] = false
~~~

When both operations contend on **the same row/partition** and the cluster reaches consensus, at most one writer can succeed against the initial `CREATED` state in that race; the losing writer must handle the **conflict**. Never treat the losing writer as a network glitch or fall back to an unconditional update "to force it through."

### 7.2. Optimistic Concurrency with a Version Column

When an order has multiple mutable fields, adding a `version` column captures the state read by a writer, which may update only if that version is still current.

Suppose a row currently has `version = 7`. The service read version 7 and wants to set `state = 'PAID'`:

~~~sql
UPDATE app_ks.orders_by_id
SET state = ?, version = ?, updated_at = ?
WHERE order_id = ?
IF version = ?;
~~~

Illustrative bind values:

~~~text
state       = "PAID"
newVersion  = 8
updatedAt   = 2026-11-25T09:00:00Z
orderId     = UUID(...)
oldVersion  = 7
~~~

If two writers both read version 7, one can advance it to version 8. The other receives `[applied] = false` and must **re-read and decide** whether to retry its intent against the new version or return a conflict.

**Version is application business data**, not an auto-incrementing row counter managed by Cassandra. Your code must define how versions advance, eliminate unconditional write paths that bypass the guard, and test edge cases:

- Legacy records missing `version` or having `null`.
- Two writers modifying the same field concurrently.
- A writer retrying after a timeout when its first attempt actually applied.
- Any code path calling unconditional `save(...)`, which bypasses the version check.

For complex transition rules, check **both state and version** when domain semantics demand it, ensuring the condition syntax is supported by your Cassandra schema and version.

## 8. LWT Results: `[applied]` Differs from Returned Data

Cassandra returns a **result set for conditional statements**. Its core column is `[applied]`:

| `[applied]` | Meaning | What Should the Service Do? |
| --- | --- | --- |
| `true` | Condition passed; conditional mutation applied | Return success per contract |
| `false` | Condition failed; mutation not applied | Map to already-exists, not-found, or conflict **depending on the statement** |
| No valid result due to timeout/error | Unknown whether condition/mutation occurred | Report technical/indeterminate state and trigger reconciliation |

**Never use a single blanket mapping** `false → 404 Not Found`:

- `false` from `INSERT IF NOT EXISTS` usually means **409 Conflict / already exists**.
- `false` from `UPDATE IF EXISTS` usually means **404 / does not exist**.
- `false` from `UPDATE ... IF version = ?` usually means **409 Conflict / stale version**, or requires re-reading to see if the row was deleted.
- `false` from `DELETE IF EXISTS` may mean **404**, or an idempotent delete success depending on API contract.

**A `[applied] = false` result may include current values** of relevant columns. That is auxiliary context for understanding the conflict, **not a fully mapped Java entity**. Inspect metadata/results in your target version and never assume all columns are always returned.

## 9. Reading Results via Java Driver 4.x: `ResultSet.wasApplied()`

When you need to know whether a condition applied, the clearest path is the Java Driver:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import java.util.UUID;

public final class OrderConditionalWriter {
    private final CqlSession session;
    private final PreparedStatement createIfAbsent;

    public OrderConditionalWriter(CqlSession session) {
        this.session = session;
        this.createIfAbsent = session.prepare(
            "INSERT INTO app_ks.orders_by_id " +
            "(order_id, customer_id, state, version, total_cents) " +
            "VALUES (?, ?, ?, ?, ?) IF NOT EXISTS"
        );
    }

    public boolean create(
            UUID orderId, UUID customerId, long totalCents) {
        BoundStatement bound = createIfAbsent.bind(
            orderId, customerId, "CREATED", 1, totalCents
        );
        ResultSet result = session.execute(bound);
        return result.wasApplied();
    }
}
~~~

Here, `wasApplied()` returns the conditional statement's boolean outcome:

- `true`: row creation was accepted.
- `false`: row already existed, so create-if-absent did not apply.
- If `execute(...)` throws an exception, **there is no valid boolean from which to conclude the condition failed**.

This example uses a **managed, shared `CqlSession`** without closing it per request. `PreparedStatement` is prepared once when the writer initializes, and a fresh `BoundStatement` is created per call. Contact points, local datacenter, authentication, and keyspace settings must match your cluster. The driver syntax targets **4.x**; verify against your project's dependency versions.

### 9.1. Do Not Read the Row Like an Ordinary `SELECT`

For conditional writes, prefer `wasApplied()` instead of assuming:

~~~java
// NOT RECOMMENDED as the sole way to check whether CAS succeeded:
Row row = result.one();
boolean applied = row.getBoolean("[applied]");
~~~

Depending on result handling, metadata, and mapping, the special `[applied]` column may behave differently from a normal CQL column. `ResultSet.wasApplied()` expresses intent cleanly and is less coupled to column representation details. Only read extra columns from `Row` when business logic genuinely needs the current values returned on failure **and you verify those columns exist**.

### 9.2. Use `@Query` for `SELECT`, Driver for CAS Outcomes

Both approaches coexist cleanly in one service:

~~~text
OrderRepository.findById(orderId)  -> read entity via Spring Data
OrderConditionalWriter.create(...) -> CqlSession.execute(...) and wasApplied()
~~~

There is no conflict: repositories are convenient for standard access, while the driver is ideal when you need **exact LWT outcome control**, consistency, serial consistency, and error handling. Both simply must target the same schema and keyspace.

## 10. `@Query` and `@Modifying`: What to Watch Out for in Conditional DML

Spring Data Cassandra lets you declare CQL queries with `@Query`. For **data-modifying CQL**, many Spring Data Cassandra versions also use `@Modifying` to signal that the method is not an ordinary entity-returning query.

Example illustrating **declaring conditional CQL** in a repository:

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Modifying;
import org.springframework.data.cassandra.repository.Query;

public interface OrderRepository
        extends CassandraRepository<OrderRow, UUID> {

    @Modifying
    @Query("UPDATE app_ks.orders_by_id " +
           "SET state = ?0 WHERE order_id = ?1 IF EXISTS")
    void updateStateIfExists(String nextState, UUID orderId);
}
~~~

This snippet intentionally uses **`void` so it makes no assumptions about `[applied]` mapping**. Things to check in your **exact Spring Data Cassandra version**:

1. `@Modifying` annotation, package import, bind-parameter syntax, and supported return types for modifying queries.
2. Whether the framework **actually returns the CAS flag** if a return type other than `void` is declared; never assume a repository `boolean` return always means `[applied]`.
3. Some modifying return types carry different semantics (affected counts, acknowledgments) across technologies/versions; never rely on them for CAS status without proving it.
4. If the application **needs to know whether the row existed**, **whether the update applied**, or needs current column values on failure, prefer an explicit `ResultSet.wasApplied()` path backed by integration tests.

**Never treat a `void` method completing without exception as proof that the condition succeeded.** An LWT can complete cleanly with `[applied] = false`. When business logic must report conflicts to clients, a `void` method provides **insufficient information**.

### 10.1. When Is `@Query` Still Very Useful?

Read repository example:

~~~java
@Query("SELECT order_id, customer_id, state, version, total_cents, updated_at " +
       "FROM app_ks.orders_by_id WHERE order_id = ?0")
Optional<OrderRow> findOrder(UUID orderId);
~~~

`@Query` controls column selection and exact CQL when derived methods fall short. On conditional mutations, it expresses **server-side conditions**; **conditional outcomes** still need explicit handling in the data-access layer rather than relying on the method name alone.

## 11. A Service Returning a Business Outcome Instead of an Ambiguous Boolean

A boolean `true/false` may suffice at the driver level, but real APIs need clear domain outcomes. Example for creating an order:

~~~java
public enum CreateOrderOutcome {
    CREATED,
    ALREADY_EXISTS
}
~~~

Service:

~~~java
import java.util.Objects;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class OrderCreationService {
    private final OrderConditionalWriter writer;

    public OrderCreationService(OrderConditionalWriter writer) {
        this.writer = writer;
    }

    public CreateOrderOutcome create(
            UUID orderId, UUID customerId, long totalCents) {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(customerId, "customerId");
        if (totalCents < 0) {
            throw new IllegalArgumentException("Negative total");
        }

        return writer.create(orderId, customerId, totalCents)
            ? CreateOrderOutcome.CREATED
            : CreateOrderOutcome.ALREADY_EXISTS;
    }
}
~~~

This example assumes `OrderConditionalWriter` is registered as a Spring bean (via `@Bean` or `@Component`), the session is Spring-managed, and the table exists. `ALREADY_EXISTS` only means the conditional insert **did not apply** because a row was already present; to check whether that existing row belongs to the same client request, store and verify a request/idempotency key.

Never write:

~~~java
try {
    return writer.create(orderId, customerId, totalCents);
} catch (Exception ex) {
    return false; // WRONG: turns every network/schema/timeout error into a conflict.
}
~~~

Technical failures must be surfaced separately. Especially after a timeout, the mutation **may already have happened**; return an indeterminate status or trigger reconciliation rather than claiming "not created."

## 12. Serial Consistency and Regular Consistency in LWTs

LWTs run **Paxos consensus**, so distinguish two consistency settings:

| Aspect | Role |
| --- | --- |
| **Regular consistency level** | Replica acknowledgment requirement for the normal read/write phase |
| **Serial consistency level** | Consensus scope for the LWT Paxos phase; typically `SERIAL` or `LOCAL_SERIAL` depending on cluster/version |

Java Driver 4.x example with a conditional `BoundStatement`:

~~~java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

BoundStatement statement = createIfAbsent
    .bind(orderId, customerId, "CREATED", 1, totalCents)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

ResultSet result = session.execute(statement);
boolean applied = result.wasApplied();
~~~

This is a **syntax illustration**, not a universal default for every deployment. Choosing between `LOCAL_SERIAL` and `SERIAL` depends on topology, datacenters, and consistency requirements; in multi-DC clusters, never assume local consensus equals global cluster-wide consensus. Consult documentation and operational guidelines for your **actual Cassandra/driver version** to pick compatible levels.

**LWTs are not free**: compared to normal writes, they require extra replica round-trips, increasing latency and contention on hot partitions. Never convert every write into an LWT just because CQL has `IF`.

### 12.1. Why Not Use LWTs to Replace Every Transaction?

LWTs shine when business logic needs a **conditional decision on a specific row/partition**. They do not turn Cassandra into an RDBMS:

- No `JOIN`s or arbitrary multi-table/multi-partition ACID transactions.
- No automatic synchronization across denormalized tables when one row is conditionally written.
- No replacement for workflows/sagas/reconciliation across partitions.
- No elimination of timeouts, idempotency handling, or indeterminate states.

In distributed storage, apply LWTs **selectively** to invariants that truly require compare-and-set.

## 13. Preventing Race Conditions and Maintaining Idempotency on Retries

### 13.1. Three Distinct Outcomes of a Request

Suppose a client sends `INSERT ... IF NOT EXISTS`:

~~~mermaid
flowchart TD
    A[Execute conditional INSERT] --> B{Valid response received?}
    B -->|Yes| C{wasApplied?}
    C -->|true| D[CREATED]
    C -->|false| E[ALREADY_EXISTS or needs reconciliation]
    B -->|No: timeout/Unavailable| F[UNKNOWN / technical error]
    F --> G[Read/reconcile and retry per policy]
~~~

The **UNKNOWN** branch is critical in real systems: when a client times out, the operation may not have run, may be in flight, or may have succeeded on some replicas. Never map an exception class straight to a domain outcome without checking operation semantics and reconciliation state.

### 13.2. Idempotency Keys When the Same Request Is Retried

Suppose an API gateway retries an order-creation request after a timeout. The first attempt created the order, but the response was lost; the retry gets `[applied] = false`. Returning 409 immediately could mislead the client into thinking another request conflicted.

A sound design stores a client-supplied **`request_id`** or idempotency key alongside the row:

~~~sql
-- Example extended schema for idempotency:
-- orders_by_id includes a request_id uuid column.
INSERT INTO app_ks.orders_by_id
    (order_id, request_id, customer_id, state, version, total_cents)
VALUES (?, ?, ?, 'CREATED', 1, ?)
IF NOT EXISTS;
~~~

On receiving `false`, the service can read the stored row and check `request_id`:

- Same `request_id` and matching payload: return an **idempotent replay** response per contract.
- Different `request_id` or conflicting payload: return conflict.
- Re-read fails or state is unclear: do not claim success blindly.

**Important:** the reconciliation read depends on consistency, concurrent mutations/deletes/TTLs, and retaining idempotency keys long enough. This is an **application-level protocol**, not an automatic feature of `IF NOT EXISTS`.

### 13.3. Retrying `UPDATE IF version`

When a version CAS fails, do **not** blindly retry forever with the stale `expectedVersion`. Instead:

1. Re-read the current version and data if business rules allow.
2. Verify the user's command is still valid against the new state.
3. Submit a new mutation with the updated expected version, or return a conflict to the caller.
4. Cap retry attempts and monitor contention rates.

Never "force it to succeed" with an unconditional `UPDATE`, as that defeats the CAS guard completely.

## 14. Partition Key Constraints and Denormalized Tables

In Cassandra, data is often **logically duplicated across multiple query-driven tables**, for instance:

~~~text
orders_by_id
orders_by_customer_day
order_state_by_customer
~~~

An `INSERT IF NOT EXISTS` on `orders_by_id` protects only the condition on **that table's row**. It does not update the remaining tables atomically or eliminate transient skew across them.

When needed:

- Write the primary record using a conditional insert.
- Only when **`[applied] = true`**, propagate writes to secondary read tables.
- If a secondary write fails, record state for retry or reconciliation.
- If the initial conditional write timed out, reconcile before re-running the whole workflow.

This is a **multi-step workflow**, not a multi-table transaction inside a single `@Query`. Clarify which invariants are enforced in Cassandra via LWTs, which are handled by idempotency/sagas, and what propagation lag is acceptable.

### 14.1. Example: Reserving a Username per Tenant

If usernames must be unique **within a tenant**, key a reservation table by tenant and username:

~~~sql
CREATE TABLE app_ks.username_reservations (
    tenant_id uuid,
    username text,
    owner_id uuid,
    request_id uuid,
    PRIMARY KEY ((tenant_id, username))
);
~~~

~~~sql
INSERT INTO app_ks.username_reservations
    (tenant_id, username, owner_id, request_id)
VALUES (?, ?, ?, ?)
IF NOT EXISTS;
~~~

Each `(tenant_id, username)` forms a partition key, so the LWT protects reservations **for that exact key pair**. Normalize `username` **before hashing/keying** (casing, Unicode normalization, whitespace) so all instances follow identical rules.

Even so, reserving the username and creating the user profile in another table remain **two separate steps**; the system must handle profile creation failure, reservation release, and reconciliation.

## 15. Performance and Intentional Use of LWTs

### 15.1. When Does an LWT Make Sense?

| Need | Is LWT Appropriate? | Reason |
| --- | --- | --- |
| Create-once by key without overwriting | **Likely yes (`IF NOT EXISTS`)** | Prevents two writers from overwriting conflicting payloads |
| Transition state only from allowed prior state | **Likely yes (`IF state = ?`)** | Enforces valid state transitions |
| Optimistic concurrency across writers on one row | **Likely yes (`IF version = ?`)** | Detects stale updates |
| High-volume telemetry writes accepting upserts | **Usually no** | Normal writes are simpler and much cheaper |
| Reading a page of event history | **No** | This is a `SELECT`/paging concern, not a conditional write |
| Atomic updates across multiple partitions/tables | **Insufficient** | Requires sagas/workflows or a different store |

### 15.2. Hot Partitions and Contention

When many LWT requests contend on **the same partition**, latency rises and `[applied] = false` rates spike. Do not default to aggressive retries with tiny backoffs, which amplify congestion.

Track metrics such as:

- Applied vs. rejected ratio.
- Percentile latency of LWTs, timeouts, and insufficient-replica errors.
- Retry frequency and per-key contention levels.
- Node/topology health, replication, and configured serial consistency.
- Partition sizes, tombstones, and concurrent read/write load on the same data.

Preparing LWT statements avoids repeated statement preparation, yet **does not remove Paxos overhead**. Design around partition keys and benchmark before putting LWTs on high-throughput write paths.

## 16. Testing Conditional Outcomes and Concurrency

### 16.1. An `INSERT IF NOT EXISTS` Integration Test

Assume a connected `CqlSession` against the target keyspace with `orders_by_id` created:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

@Test
void insertIfNotExistsReportsAppliedFlag() {
    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();
    PreparedStatement insert = session.prepare(
        "INSERT INTO app_ks.orders_by_id " +
        "(order_id, customer_id, state, version, total_cents) " +
        "VALUES (?, ?, ?, ?, ?) IF NOT EXISTS"
    );

    ResultSet first = session.execute(insert.bind(
        orderId, customerId, "CREATED", 1, 1000L
    ));
    assertTrue(first.wasApplied());

    ResultSet second = session.execute(insert.bind(
        orderId, customerId, "CREATED", 1, 9999L
    ));
    assertFalse(second.wasApplied());

    // Verify the second call did not overwrite the initial total.
    PreparedStatement select = session.prepare(
        "SELECT total_cents FROM app_ks.orders_by_id " +
        "WHERE order_id = ?"
    );
    long stored = session.execute(select.bind(orderId))
        .one().getLong("total_cents");
    assertEquals(1000L, stored);
}
~~~

This test uses bound parameters for both `INSERT` and `SELECT`, never concatenating inputs into CQL. Maintain clear fixtures, session setup, and test data cleanup.

### 16.2. Recommended Test Matrix

| Scenario | Statement | Expected Outcome |
| --- | --- | --- |
| ID absent | `INSERT IF NOT EXISTS` | `wasApplied() == true` |
| ID already exists | `INSERT IF NOT EXISTS` | `false`, existing data preserved |
| Row exists | `UPDATE ... IF EXISTS` | `true` |
| Row absent | `UPDATE ... IF EXISTS` | `false`, no phantom row created |
| Row exists | `DELETE ... IF EXISTS` | `true` |
| Row absent | `DELETE ... IF EXISTS` | `false` |
| Current version matches | `UPDATE ... IF version = ?` | `true`, version increments per app rules |
| Stale version | `UPDATE ... IF version = ?` | `false`, newer data untouched |
| Two writers with same expected version | Two competing LWTs on one row | Only the writer meeting the condition at decision time applies |
| Timeout/Unavailable | Any LWT | Exception thrown, **never** converted to `[applied] = false` |
| Legacy row missing version | `UPDATE ... IF version = ?` | Handled per defined migration/version-init rule |
| High contention | Burst of requests to same key | Measure latency and `false` rate without unbounded retries |

### 16.3. Testing Concurrent Writers

A concurrency test can spawn two threads/service instances that both read `version = 1` and then **synchronize start time** for both mutations:

~~~text
T0: Order has version = 1, state = CREATED
T1: Writer A and B both prepare IF version = 1
T2: A attempts version = 2, state = PAID
T3: B attempts version = 2, state = CANCELLED
T4: Both execute concurrently
Expected: one mutation applies;
          the other is rejected because the condition changed.
Verify: final state/version matches the winning writer.
~~~

Run this test against **real Cassandra** targeting the same partition with no external interference. Mock repositories cannot test cluster Paxos or routing; they only test how the service branches on `true`/`false`.

### 16.4. API-Layer Testing

| Business Action | LWT Outcome | Suggested API Response |
| --- | --- | --- |
| Create order | `true` | `201 Created` |
| Create order | `false` because ID is taken | `409 Conflict`, or idempotent replay if same request |
| Update requiring existing row | `false` because row is missing | `404 Not Found` |
| Versioned update | `false` due to stale version | `409 Conflict` / ask client to reload |
| Idempotent delete | `false` because row is absent | Often `204 No Content` depending on contract |
| Cassandra timeout or unavailable | No valid `[applied]` flag | Technical/unknown-state error, typically 5xx or policy response |

These are **suggested API conventions**, not HTTP statuses mandated by Cassandra. Never log full request payloads containing sensitive data when tracing LWTs; log correlation IDs and essential metadata.

## 17. Common Mistakes

| Misconception / Wrong Practice | Consequence | Correct Understanding |
| --- | --- | --- |
| "Normal `INSERT` fails if the key exists." | Accidental overwrites via upsert | Use `IF NOT EXISTS` when create-only semantics are needed |
| "`existsById` followed by `save` is atomic." | Concurrent requests both pass the check | Use LWTs when invariants require CAS |
| "`UPDATE IF EXISTS` enforces valid state transitions." | Can modify rows in forbidden states | Use `IF state = ?` or a version guard |
| "`[applied] = false` means the query errored." | Misclassifies business conflicts as infrastructure errors | It is a **conditional outcome**, not an exception |
| "Every `false` means 404." | Broken API contracts | Interpret `false` based on the specific CQL statement |
| "A `void` method returning normally means the condition passed." | Hides rejected CAS operations | Read the conditional result explicitly whenever needed |
| "Returning `boolean` from `@Modifying` always means `[applied]`." | Misinterprets framework return contracts | Verify in your version, or use `ResultSet.wasApplied()` |
| "A timeout proves the mutation never ran." | Faulty retries causing hard-to-reconcile states | Handle indeterminate states and idempotency |
| "An LWT protects every table/partition in a workflow." | Denormalized tables can drift temporarily | Design sagas and reconciliation |
| "`LOCAL_SERIAL` and `SERIAL` are always equivalent." | Misjudges consistency in multi-DC clusters | Choose based on topology and requirements |
| "LWTs make all writes faster." | Adds Paxos round-trips and contention | Use selectively and benchmark performance |
| "Checking version in one code path is enough." | Unconditional writes elsewhere break the guard | Protect every update path touching the row |

## 18. Comprehensive Practice Exercise

**Scenario:** an order creation API must prevent overwrites when two requests submit the same `order_id`. A state transition API from `CREATED` to `PAID` must reject updates if the order was already cancelled or modified by another writer.

Steps:

1. Create test table `app_ks.orders_by_id` with `order_id`, `state`, `version`, and sample columns.
2. Write three CQL statements: `INSERT ... IF NOT EXISTS`, `UPDATE ... IF EXISTS`, and `UPDATE ... IF version = ?`.
3. Execute them directly in `cqlsh` to observe `[applied]` when the row is absent and when it exists.
4. Build `OrderConditionalWriter` using a shared `CqlSession` and `PreparedStatement`, binding parameters per call and returning `wasApplied()`.
5. Write a repository `@Query` method to read orders by ID; if testing `@Modifying` for conditional updates, verify its return behavior and **do not treat `void` as proof of condition success**.
6. Return domain outcomes `CREATED`/`ALREADY_EXISTS` or `UPDATED`/`CONFLICT` from the service layer.
7. Submit two creations with the same `order_id` and differing payloads; verify only one record is created.
8. Read `version = 1` and run two concurrent writers with the same expected version; verify no silent lost update occurs.
9. Run `UPDATE IF EXISTS` on a nonexistent row; verify `false` and that no phantom row is created.
10. Simulate a timeout/connection failure in the service layer to confirm exceptions **are never converted into CAS `false`**; describe how to reconcile indeterminate states.
11. Measure conditional write latency vs. normal writes in a test environment without overloading shared clusters or injecting faults into production.
12. If denormalized tables exist, design retry/idempotency/reconciliation steps when the secondary write fails.

**Passing Criteria:** you can clearly distinguish **condition applied**, **condition not met**, and **no valid response due to error**; scope LWTs properly to row/partition level; and define concurrency and retry policies suited to distributed systems.

## 19. Self-Check Questions

1. Why do `existsById` followed by `save` fail to stop two requests from creating the same row?
2. How does `INSERT ... IF NOT EXISTS` differ from a regular `INSERT`?
3. How does `UPDATE ... IF EXISTS` prevent accidental row creation?
4. Why is `UPDATE ... IF EXISTS` insufficient to guard a `CREATED → PAID` transition?
5. How should `[applied] = false` be interpreted for `INSERT IF NOT EXISTS`?
6. When `UPDATE IF version = ?` returns `[applied] = false`, does that prove the row was deleted?
7. Why is `ResultSet.wasApplied()` better than relying on a `void` repository method?
8. `@Query` declares CQL; when running conditional DML, what else must you verify about `@Modifying` and return types?
9. Why does a timeout after `IF NOT EXISTS` not prove the insert failed to happen?
10. When retrying an order creation request, why do you need a request ID or payload comparison?
11. What does a version guard protect, and how can unconditional write paths break it?
12. What roles do `SERIAL` and `LOCAL_SERIAL` play in LWTs, and how do they differ from regular consistency?
13. Why can LWTs increase latency when multiple writers contend on the same partition?
14. Does an LWT on `orders_by_id` atomically update `orders_by_customer_day` as well?
15. To enforce unique usernames per tenant, why should the reservation table be keyed by `(tenant_id, username)`?
16. Which tests require real Cassandra rather than mock repositories?

**Key Takeaway:** `IF NOT EXISTS`, `IF EXISTS`, and `IF column = value` let Cassandra decide whether to apply a mutation using **lightweight transactions**. **`[applied] = true` means applied; `false` means condition not met; timeouts/exceptions are a separate indeterminate state where the operation may or may not have occurred.** With Spring Data Cassandra, use `@Query` for clear CQL, **verify the contract of modifying methods**, and use `CqlSession` with `ResultSet.wasApplied()` whenever exact CAS results are required. LWTs protect specific single-partition invariants—they do not replace query-driven table design, partition keys, consistency tuning, paging, or distributed workflow orchestration.
