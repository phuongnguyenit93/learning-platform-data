# Updating Denormalized Tables and Constraints to Verify

## 1. One Order, Two Query Patterns, Two Tables

In **Apache Cassandra**, data models are typically designed **around queries**, rather than normalizing first and joining across screens with `JOIN`. Suppose a Spring Boot application exposes:

- `GET /orders/{orderId}`: fetch order details by ID.
- `GET /customers/{customerId}/orders?day=...`: list a customer's orders on a given day, newest first.

A common design uses **two denormalized tables**:

~~~text
orders_by_id                   -> lookup by order_id
orders_by_customer_day         -> list by customer_id + order_day
~~~

Whenever creating an order or transitioning its status, the application must account for updating **both tables**. Using just two `repository.save(...)` calls risks the first succeeding while the second fails. Learners might think wrapping both inside `BEGIN BATCH ... APPLY BATCH` creates an ACID transaction like a relational database. **That is a misunderstanding of Cassandra batches.**

A logged batch uses the **batchlog** to help ensure mutations in the batch eventually execute upon failures and system recovery. However, it **does not provide atomic snapshots/transaction isolation across multiple partitions**. Two APIs reading from the two tables can observe different states for a window of time, and timeouts still leave the client needing reconciliation.

This lesson belongs to the **Batch** chapter of the **SPRING_DATA_CASSANDRA** module, connecting entity mapping, repositories, `CassandraTemplate`, Java driver/CQL, partition keys, consistency, paging, and distributed performance.

**Learning objectives:**

1. Structure two tables serving two access patterns, and designate the **source of truth**.
2. Distinguish logged, unlogged, and counter batches.
3. Explain the **batchlog, eventual atomicity, isolation boundaries**, and scenarios where skewed data is visible.
4. Write batches with CQL and Java driver 4.x using prepared statements.
5. Know when to use **LWT/CAS** instead of assuming batches protect versions/business conditions automatically.
6. Verify full primary keys, TTLs, timestamps, idempotency, retries, consistency, batch size, and reconciliation workflows.

## 2. Sample Schema Serving Each Query Path

### 2.1. Source Table: orders_by_id

~~~sql
-- app_ks must be created beforehand with an appropriate replication strategy.
CREATE TABLE app_ks.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    order_day date,
    created_at timestamp,
    state text,
    version bigint,
    updated_at timestamp
);
~~~

Query:

~~~sql
SELECT order_id, customer_id, order_day, created_at,
       state, version, updated_at
FROM app_ks.orders_by_id
WHERE order_id = ?;
~~~

### 2.2. Read Table: orders_by_customer_day

~~~sql
CREATE TABLE app_ks.orders_by_customer_day (
    customer_id uuid,
    order_day date,
    created_at timestamp,
    order_id uuid,
    state text,
    version bigint,
    updated_at timestamp,
    PRIMARY KEY (
        (customer_id, order_day),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
~~~

Query:

~~~sql
SELECT order_id, created_at, state, version
FROM app_ks.orders_by_customer_day
WHERE customer_id = ? AND order_day = ?
LIMIT 20;
~~~

| Attribute | Lookup-by-ID Table | List Table |
| --- | --- | --- |
| `order_id` | Primary key | Second clustering column |
| `customer_id` | Data column | Partition key component |
| `order_day` | Data column | Partition key component |
| `created_at` | Data column | First clustering column |
| `state` | Business value | Copy for list screen |
| `version` | Business version | Version for projection checks |
| `updated_at` | Update timestamp | Timestamp for cross-checking |

In the list table, `(customer_id, order_day)` is the **composite partition key**; rows within a partition are sorted by `(created_at DESC, order_id ASC)`. `order_id` disambiguates two orders created at the exact same instant.

### 2.3. The Source of Truth Must Be Clearly Designated

In this example, assume **`orders_by_id` is the source of truth** for order state, while `orders_by_customer_day` is a **read model** that can be rebuilt/resynchronized.

Consequences:

- Whether an order can transition from `CREATED` to `PAID` must be decided at the **source of truth**.
- The list table can **lag temporarily**, requiring monitoring and reconciliation.
- Never take a stale copy from the list table and write it back into the ID table without version checks.
- Keep the committed `customer_id`, `order_day`, and `created_at` to locate the exact row in the read model.

If an event log is chosen as the source of truth, the commit contract differs. Never treat both tables as independent sources of truth while expecting a batch to resolve every disagreement.

## 3. Same Order ID Does Not Mean Same Partition Across Two Tables

~~~mermaid
flowchart LR
    A[OrderCreated command] --> B[orders_by_id: partition key order_id]
    A --> C[orders_by_customer_day: partition key customer_id + day]
    B --> D[ID table replica group]
    C --> E[List table replica group]
    D -. May differ .- E
~~~

Both tables have **two distinct partition spaces**, even though both contain the same `order_id`. A batch writing the ID row and the customer/day row is a **multi-table/multi-partition workload**. Never extrapolate guarantees that hold only within **one partition of one table** to both tables here.

Questions to revisit whenever designing a batch:

1. Which **partition** does each statement actually touch?
2. Do we need atomicity **for mutation recovery** or **simultaneous snapshot visibility for readers**?
3. Are **unique IDs / optimistic locking** required?
4. How long can the read model lag before violating SLAs?
5. If a request times out, how do we distinguish **committed**, **uncommitted**, and **unknown**?

## 4. Three Forms of CQL Batch

Cassandra batches group `INSERT`, `UPDATE`, and `DELETE` writes. They **do not group multiple SELECTs into a transaction snapshot**, nor do they support JOINs or relational SQL-style rollbacks.

| Batch Type | Syntax | Purpose | Warning |
| --- | --- | --- | --- |
| **Logged** | `BEGIN BATCH` | Batchlog helps replay mutations after failures per Cassandra mechanics | No multi-partition isolation |
| **Unlogged** | `BEGIN UNLOGGED BATCH` | Groups scoped operations; typically useful within one partition | No batchlog to recover the whole multi-partition mutation set |
| **Counter** | `BEGIN COUNTER BATCH` | Valid counter statements | Never mix with regular writes; increment retries can double-count |

**Logged batches** are normally expressed as `BEGIN BATCH`: logged is the **default**. Do not add an explicit `LOGGED` keyword if your active CQL version does not define that syntax.

### 4.1. BATCH Is Not a Default Throughput Booster

If a job needs to write 100,000 rows across 100,000 partitions, stuffing them into one huge batch does not make Cassandra faster. Multi-partition batches can also:

- Increase network/batchlog overhead.
- Force one coordinator to buffer and distribute far too many mutations.
- Create hotspots and inflate tail latency (P95/P99).
- Trigger oversized-batch warnings or rejection thresholds.

For independent bulk ingestion, **prepared statements and async requests with controlled concurrency/rate limits** are usually far better than giant batches.

## 5. Logged Batch Example Creating an Order in Both Tables

~~~sql
BEGIN BATCH
    INSERT INTO app_ks.orders_by_id (
        order_id, customer_id, order_day, created_at,
        state, version, updated_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?);

    INSERT INTO app_ks.orders_by_customer_day (
        customer_id, order_day, created_at, order_id,
        state, version, updated_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?);
APPLY BATCH;
~~~

Both statements **must use identical business data**, even though bind parameter order differs:

| Invariant | What to Verify |
| --- | --- |
| ID | Same `order_id` in both INSERTs |
| Owner | `customer_id` not bound to the wrong customer |
| Day | `order_day` computed using one consistent timezone/rule |
| Time key | `created_at` strictly identical after millisecond normalization |
| State | Same business-accepted status |
| Version | Same committed version; never incremented independently per table |
| Updated timestamp | Same matching business timestamp |

**A batch does not validate these invariants for the application.** If one statement writes `customer_id=A` and the other writes `customer_id=B`, CQL is valid and the batch still executes despite corrupted business data.

### 5.1. No Uniqueness Constraint Here

Two plain Cassandra `INSERT`s can **upsert** if keys already exist. A logged batch **does not turn INSERT into create-only**. Two commands sharing `order_id` with different payloads can overwrite or reconcile by timestamp rather than automatically throwing a duplicate-key error like some RDBMS engines.

If uniqueness by `order_id` is required, you must use **CAS `IF NOT EXISTS` or an equivalent command arbitration mechanism**, and handle read-model synchronization separately.

## 6. The Batchlog and What Eventual Atomicity Means

With a logged batch, Cassandra uses the **batchlog** to help execute all mutations when part of the process fails, subject to Cassandra's recovery guarantees and assumptions.

~~~mermaid
sequenceDiagram
    participant App as Spring service
    participant Coord as Coordinator
    participant Log as Batchlog replicas
    participant P1 as ID table replica group
    participant P2 as List table replica group
    App->>Coord: BEGIN BATCH
    Coord->>Log: Write batchlog
    Coord->>P1: Mutation 1
    Coord->>P2: Mutation 2
    P1-->>Coord: Response per CL
    Note over P1,P2: One mutation may become visible before the other
    P2-->>Coord: Response per CL
    Coord-->>App: Success once execution/CL met
    Note over Log: Cleanup/replay per batchlog process
~~~

**Accurate meaning:** a logged batch provides a mechanism increasing the likelihood that **the whole mutation set eventually executes**, unlike a multi-partition unlogged request that can leave one mutation missing after failure.

**Never infer:**

1. Both tables change state at the **exact same instant for every reader**.
2. There is **isolation or serializability** across multiple partitions.
3. The system has a **rollback** command to restore prior business state.
4. There are **foreign keys, unique constraints, or optimistic locking**.
5. Two competing batches are serialized by business version.
6. The client knows for sure "nothing was written" on timeout.

### 6.1. Eventual Atomicity Differs From Atomic Visibility

~~~text
T0: Both tables state = CREATED
T1: Logged batch updating to PAID is sent
T2: orders_by_id starts returning PAID
T3: orders_by_customer_day still temporarily shows CREATED
T4: List table mutation applies / becomes visible
T5: Both tables converge on PAID absent competing writers
~~~

A reader executing `SELECT` at T2 and T3 sees **half of the new business outcome**. That is not necessarily a lost batchlog bug; it is the **atomic visibility boundary** in a distributed system.

**Accurate phrasing:** "logged batches support atomicity of mutations upon completion/recovery" rather than "every read across both tables observes an atomic transaction snapshot".

### 6.2. Limits of the Recovery Promise

The batchlog does not replace monitoring, repair, backups, or reconciliation. If a cluster suffers a major failure beyond durability assumptions and has not finished recovering, the application cannot promise an arbitrary convergence deadline. Distinguish **Cassandra's mechanism guarantees** from the **system's real-world SLA**.

## 7. Unlogged Batches: Know the Scope and Risks

~~~sql
BEGIN UNLOGGED BATCH
    UPDATE app_ks.orders_by_id
    SET state = 'PAID'
    WHERE order_id = ?;

    UPDATE app_ks.orders_by_customer_day
    SET state = 'PAID'
    WHERE customer_id = ? AND order_day = ?
      AND created_at = ? AND order_id = ?;
APPLY BATCH;
~~~

With a **multi-partition unlogged batch**, there is no batchlog to help **recover the whole mutation group** when part of the flow fails. Some statements may apply while others do not; the application must track, retry, and reconcile itself.

An unlogged batch fits better when mutations share **one partition** and match the semantics of your Cassandra version. Never apply the "single partition" label to two different tables just because they share a business ID.

### 7.1. Never Use Unlogged Batches to Dodge Logged Costs While Keeping the Same Contract

Switching `BEGIN BATCH` to `BEGIN UNLOGGED BATCH` changes **recovery semantics**, not just performance. The backend team must explicitly confirm the workflow tolerates partial failures.

## 8. Counter Batches Have Their Own Rules

~~~sql
CREATE TABLE app_ks.order_counts_by_customer (
    customer_id uuid PRIMARY KEY,
    total_orders counter
);
~~~

~~~sql
BEGIN COUNTER BATCH
    UPDATE app_ks.order_counts_by_customer
    SET total_orders = total_orders + 1
    WHERE customer_id = ?;
APPLY BATCH;
~~~

Never mix counter updates with regular INSERT/UPDATEs in one batch. **Counter increments are not idempotent like value assignments**: retrying after a timeout can add twice if the first attempt already applied.

If the business requires accurately counting created orders **once per command**, consider an event/command source of truth with deduplication and an appropriate aggregation model, rather than treating counter batches as transactions protecting command uniqueness.

## 9. Spring Data Cassandra and Choosing a Batch API

**Spring Data Cassandra** provides entity mapping, `CassandraRepository`, and `CassandraTemplate`. Those APIs are convenient for key-based queries/CRUD. However:

- Two `repository.save(...)` calls **do not automatically form a Cassandra batch**.
- `@Transactional` with RDBMS/JPA semantics **does not create a multi-partition ACID transaction** for Cassandra.
- Different Spring Data Cassandra versions expose different batch/operations APIs. Always **verify your exact version** before relying on them as a semantic guarantee.
- Java driver 4.x via `CqlSession` lets you explicitly declare `DefaultBatchType.LOGGED` and `BoundStatement`s inside a `BatchStatement`.

Next, we use the **Java driver** for the explicit batch call, while Spring Data repositories/templates can still serve entity-based read paths.

## 10. Java Driver 4.x: Batches With Prepared Statements

Example gateway holding a shared `CqlSession`, preparing both CQL statements once:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.time.Instant;
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.Objects;
import java.util.UUID;

public final class OrderBatchGateway {
    private final CqlSession session;
    private final PreparedStatement byId;
    private final PreparedStatement byCustomerDay;

    public OrderBatchGateway(CqlSession session) {
        this.session = Objects.requireNonNull(session);
        this.byId = session.prepare(
            "INSERT INTO app_ks.orders_by_id " +
            "(order_id, customer_id, order_day, created_at, " +
            "state, version, updated_at) " +
            "VALUES (?, ?, ?, ?, ?, ?, ?)"
        );
        this.byCustomerDay = session.prepare(
            "INSERT INTO app_ks.orders_by_customer_day " +
            "(customer_id, order_day, created_at, order_id, " +
            "state, version, updated_at) " +
            "VALUES (?, ?, ?, ?, ?, ?, ?)"
        );
    }

    public void createInBothTables(
            UUID orderId, UUID customerId,
            LocalDate orderDay, Instant createdAt) {
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(customerId);
        Objects.requireNonNull(orderDay);
        Objects.requireNonNull(createdAt);

        Instant at = createdAt.truncatedTo(ChronoUnit.MILLIS);

        BatchStatement batch =
            BatchStatement.builder(DefaultBatchType.LOGGED)
                .addStatement(byId.bind(
                    orderId, customerId, orderDay, at,
                    "CREATED", 1L, at))
                .addStatement(byCustomerDay.bind(
                    customerId, orderDay, at, orderId,
                    "CREATED", 1L, at))
                .setConsistencyLevel(
                    DefaultConsistencyLevel.LOCAL_QUORUM)
                .build();

        session.execute(batch);
    }
}
~~~

**Assumptions:** Java driver 4.x, `app_ks` exists, cluster replication supports `LOCAL_QUORUM`, and Spring manages `CqlSession`. Adjust CL to match real topology (a single-node environment does not fit real RF=3/quorum).

Explanation:

1. Both `PreparedStatement`s are prepared **once** on the shared `CqlSession`.
2. Each request creates fresh bound statements; never share bound values across threads.
3. `created_at` is truncated to **milliseconds** because CQL `timestamp` has millisecond precision; avoids key mismatches when reading/deleting rows in the list table later.
4. Both statements use identical order ID, customer, day, createdAt, state, and version.
5. CL is configured on the **batch statement**, which does not grant cross-table isolation.
6. `session.execute(batch)` succeeding means the batch request was acknowledged per Cassandra's contract; it does **not** mean ID uniqueness was checked.
7. On timeout, never conclude both tables contain no data.

**Never close `CqlSession` inside the method.** Its lifecycle belongs to the application/Spring context, not a single batch.

## 11. Updating State in Both Tables: Full Keys Are Mandatory

When an order transitions `CREATED → PAID`, we may need to update `state` on both rows:

~~~sql
BEGIN BATCH
    UPDATE app_ks.orders_by_id
    SET state = 'PAID', version = 2, updated_at = ?
    WHERE order_id = ?;

    UPDATE app_ks.orders_by_customer_day
    SET state = 'PAID', version = 2, updated_at = ?
    WHERE customer_id = ? AND order_day = ?
      AND created_at = ? AND order_id = ?;
APPLY BATCH;
~~~

The second statement needs **all four components** of the primary key. If `created_at` differs from the original by even one millisecond, or `order_day` is computed under another timezone, Cassandra can **upsert a brand-new row at a different key** without raising any foreign-key error.

### 11.1. Data Checklist Before Sending a Batch

| Constraint | What to Verify |
| --- | --- |
| `order_id` | Same committed ID; not mixed up with another request |
| `customer_id` | Exact owner from the source of truth |
| `order_day` | Same day/timezone calculation rule used at creation |
| `created_at` | Normalized value from creation time, not a fresh `Instant.now()` |
| `state` | Same business-approved state |
| `version` | Same new version; never incremented independently per table |
| `updated_at` | Same business timestamp for cross-checking |
| TTL | Matches each table/column's retention policy |

A logged batch **can cleanly apply two mutations containing inconsistent data**. It does not validate relationships between them.

### 11.2. Two `SET version=2` Statements Are Not Optimistic Locking

If two writers both read `version=1`, they can concurrently send:

~~~text
Writer A: state=PAID,      version=2
Writer B: state=CANCELLED, version=2
~~~

Without an `IF` condition, Cassandra can acknowledge both; competing cells reconcile by **write timestamp**. The `version` column is merely **data**, not automatic compare-and-set.

**Quorum does not automatically prevent lost updates.** It governs replica response counts, not a business check like "version is still 1".

## 12. Batches and LWT: Critical Constraints

**Lightweight transactions (LWT)** using `IF NOT EXISTS`, `IF EXISTS`, or `IF version = ?` let Cassandra execute conditional writes on located data. However, conditional batches have **limits on partitions and statement types**. Never build a batch with `IF` on the ID table plus arbitrary mutations on the list table and call it a **multi-partition conditional transaction**.

Example intent **that must not be applied verbatim**:

~~~sql
-- DO NOT copy as a valid conditional multi-partition batch.
BEGIN BATCH
    UPDATE app_ks.orders_by_id
    SET state = 'PAID', version = 2
    WHERE order_id = ?
    IF version = 1;

    UPDATE app_ks.orders_by_customer_day
    SET state = 'PAID', version = 2
    WHERE customer_id = ? AND order_day = ?
      AND created_at = ? AND order_id = ?;
APPLY BATCH;
~~~

**Instead, separate the commit boundary:**

1. Use LWT on the **source of truth `orders_by_id`**.
2. Consider the business command accepted **only when `[applied] = true`**.
3. Sync the read model from the committed state/version using a retryable workflow.
4. If `[applied] = false`, treat as a conflict/condition failure per contract; do not modify the list table as if the command succeeded.
5. On timeout/Unavailable, **never infer false**; reconcile whether the decision committed.

CAS CQL on the ID table:

~~~sql
UPDATE app_ks.orders_by_id
SET state = ?, version = ?, updated_at = ?
WHERE order_id = ?
IF version = ? AND state = ?;
~~~

| Outcome | What the Application Should Do |
| --- | --- |
| `[applied] = true` | Command accepted; proceed with handoff to read model |
| `[applied] = false` | Check stale version/state, return conflict, or re-read |
| Timeout/exception | Classify error; outcome may be unknown, needs idempotency/reconciliation |

Java driver 4.x provides `ResultSet.wasApplied()` to read conditional write results. With `@Query`/`@Modifying` in Spring Data Cassandra, verify your version and **never infer from a `void` method return that the condition applied**.

## 13. Designing Projectors and Durable Handoff

If business state is decided in `orders_by_id` via LWT, how do we ensure the `orders_by_customer_day` read model eventually receives the new status?

~~~mermaid
flowchart TD
    A[API: PayOrder command] --> B[CAS on source of truth]
    B --> C{applied?}
    C -->|No| D[Conflict / do not project]
    C -->|Yes| E[Durable handoff / committed event]
    E --> F[Retryable projector]
    F --> G[orders_by_customer_day]
    G --> H[Checkpoint + metrics]
    H --> I[Reconciler detects errors or lag]
~~~

This is **application architecture you must build**, not an automatic feature of `BEGIN BATCH`.

A common failure:

~~~text
T1: CAS orders_by_id -> applied = true
T2: Service sends message to projector -> timeout
T3: Service restarts
T4: orders_by_customer_day never receives the update
~~~

Once T1 succeeds, the application **must not logically roll back by claiming the command never happened** simply because T2 lost its response. There must be a durable trail to recover unfinished work.

### 13.1. Practical Options

**Event stream as source of truth:** each command is arbitrated by an appropriate append/sequence/idempotency mechanism; read models derive from committed events. An event and a state snapshot are two separate steps, so clearly establish **the business commit point in the event stream**.

**Snapshot as source of truth:** use CAS on `orders_by_id`, then trigger a retryable handoff/projection workflow paired with a reconciler anchored to the source of truth.

**Outbox or CDC:** use when your infrastructure/Cassandra version and topology support a **durable** change-capture mechanism. Never claim "having an outbox is atomic" if the outbox record and business decision sit in **two independent partitions** without matching transactional guarantees.

**Workflow/saga:** needed when one command modifies multiple partitions or multiple systems. Each step has explicit state, retry/idempotency, and a reconciliation/recovery path. Never assume ACID rollback across the entire workflow.

### 13.2. Event IDs and Versions

For instance, a projector might receive:

~~~text
OrderStateChanged(orderId = X, version = 4, state = PAID)
OrderStateChanged(orderId = X, version = 3, state = CREATED)
~~~

If version 3 arrives **after** version 4, an unconditional `UPDATE state = 'CREATED'` on the read model can **regress state**, especially if retries generate fresher write timestamps. Hence the projector needs:

1. **Stable event ID or command ID** to detect duplicate processing.
2. `version` or sequence tied to the committed decision.
3. **Conditional event application rules** or single-writer per aggregate so older versions never overwrite newer ones.
4. Checkpoints/inboxes and recovery mechanisms when the service crashes between applying and saving its checkpoint.
5. Ability to rebuild projections from the source of truth without re-triggering external side effects.

Never assume Cassandra automatically treats `version` as "higher version wins" just because the column exists in the table.

## 14. Changing Grouping Keys: Requires INSERT New Key and DELETE Old Key

In `orders_by_customer_day`:

- `customer_id`, `order_day` form the partition key.
- `created_at`, `order_id` form the clustering key.

**Primary keys are immutable.** If a business rule changes `customer_id` or the grouping day, `UPDATE SET order_day = ?` cannot "move" the row to a new partition.

Logical workflow:

1. Know the **full old key** of the row in the read model.
2. Insert the new row under the new key using committed data from the source of truth.
3. Delete the old row by its full key.
4. Design retries, idempotency, tombstones, and reconciliation for the window where both old and new rows may appear.

Example:

~~~sql
BEGIN BATCH
    INSERT INTO app_ks.orders_by_customer_day (
        customer_id, order_day, created_at, order_id,
        state, version, updated_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?);

    DELETE FROM app_ks.orders_by_customer_day
    WHERE customer_id = ? AND order_day = ?
      AND created_at = ? AND order_id = ?;
APPLY BATCH;
~~~

This batch can touch **two partitions**. A logged batch has mutation replay mechanics, **not atomic visibility of the move operation** for a reader querying both partitions.

### 14.1. Risks to Test

- **Wrong old key:** DELETE misses the row; duplicate appears in the list.
- **Wrong new key:** order vanishes from the target list despite existing in the source of truth.
- **Different timestamp precision:** `created_at` was truncated to milliseconds at creation, yet update code passes nanoseconds.
- **Retries:** an old delayed request deletes a row already moved elsewhere.
- **Tombstones:** DELETE writes a deletion marker; frequent re-grouping causes read amplification.
- **Concurrent updates:** moving from a stale version can copy outdated state into the new partition.

To mitigate risk, treat read-model locating metadata as **committed immutable values** and let the reconciler repair discrepancies. If grouping keys change frequently, reconsider the query table design.

## 15. TTL and Tombstones: Never Copy Retention Mechanically

An application might retain `orders_by_id` long-term while keeping the lookup list for only 90 days. TTL policies must **be specified per table or per cell type**.

~~~sql
BEGIN BATCH
    INSERT INTO app_ks.orders_by_id (
        order_id, customer_id, order_day, created_at,
        state, version, updated_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?);

    INSERT INTO app_ks.orders_by_customer_day (
        customer_id, order_day, created_at, order_id,
        state, version, updated_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?)
    USING TTL 7776000;
APPLY BATCH;
~~~

`7776000` seconds equals 90 days at 24 hours/day. This is a **policy example**, not a rule that every product should expire read models after 90 days.

| TTL Constraint | What to Verify |
| --- | --- |
| Detail table must not auto-expire | Never accidentally apply the list table's TTL to the ID table |
| List table has separate retention | Data disappears per policy, not prematurely |
| Updating state after INSERT | Rewriting a cell can alter its TTL per statement/default TTL |
| KEEP/UNSET fields | Without a mutation, existing TTL is not refreshed |
| NULL/DELETE fields | Can create tombstones rather than being "ignored" |
| `default_time_to_live` | Newly written data inherits table default TTL if `USING TTL` is omitted |
| Moving partitions | Deleting the old key creates tombstones |

**Common trap:** rewriting the same `state = PAID` via a new UPDATE **does not preserve the old TTL**. Write timestamps and TTLs can change even when SELECT still returns `PAID`. A batch retry can also extend expiration if the statement/driver emits a new mutation with TTL.

### 15.1. Tombstones Are Not Eliminated by Batches

Deleted rows or expired TTL cells generate deletion markers per Cassandra mechanics. Batches do not make tombstones vanish. On large partitions, scanning many tombstones spikes latency, CPU, disk I/O, or warnings.

Never lower `gc_grace_seconds` recklessly to cope with frequent moves. Evaluate repair schedules, topology, and tombstone cleanup policies for your **actual Cassandra version** to avoid zombie-data resurrection.

## 16. Batch Size and Real-World Performance

A large multi-partition batch can force the coordinator to process too many mutations while consuming batchlog and network bandwidth. Never judge a batch solely by CQL statement count: **payload size, partition count, replica count, data types, and cluster load** all affect performance.

| Case | Approach |
| --- | --- |
| Two small mutations for one command genuinely needing the batchlog | Consider a small logged batch; test failure behavior |
| Multiple rows in the **same partition** | Consider appropriate grouping; verify isolation by version |
| Hundreds of thousands of rows in independent partitions | Bounded async requests/queues, not one giant batch |
| Multiple LWTs contending on one hot partition | Reduce contention / single-writer design, not larger batches |
| Writing counters alongside regular state | Separate mutations; never mix in one batch |

Cassandra enforces oversized-batch warn/fail thresholds depending on version/config. **Never assume one fixed limit for every cluster**, and never treat the warn threshold as an optimization target ("just stay under the limit and it's optimal").

**Metrics to monitor:**

1. P50/P95/P99 write latency by batch type and partition count.
2. Bytes, statement count, and partition count per batch.
3. Large-batch warnings/failures.
4. Coordinator CPU/network, batchlog pending/replay metrics per environment.
5. Timeouts/Unavailable counts, retry rates, and request queue depth.
6. Hot partitions, tombstone/read amplification, and projection lag.
7. Row mismatch count between the ID table and the list table.

## 17. Consistency Level Does Not Create Isolation Across Two Tables

A batch's CL sets replica acknowledgment conditions per Cassandra semantics; a logged batch adds batchlog/replay mechanics. **Those two mechanisms do not combine into multi-table snapshot isolation.**

Suppose RF=3 in one datacenter, writing at `LOCAL_QUORUM` and reading at `LOCAL_QUORUM`. Even though this pair helps read-after-write **for a single acknowledged mutation on the same replica set without competing writers**, the two queries:

~~~sql
SELECT state FROM app_ks.orders_by_id
WHERE order_id = ?;

SELECT state FROM app_ks.orders_by_customer_day
WHERE customer_id = ? AND order_day = ?
  AND created_at = ? AND order_id = ?;
~~~

remain **two separate queries**. They can interleave at different moments of an in-flight batch. Never promise they always return matching versions at every instant.

### 17.1. Multi-Datacenter

Writing at `LOCAL_QUORUM` in DC A and reading at `LOCAL_QUORUM` in DC B **does not automatically produce quorum overlap across DCs**. Data may still be replicating to DC B. A logged batch does not convert local consistency into global consistency.

If the business requires instantaneous visibility after failover, design cross-DC routing, consistency, SLAs, and recovery explicitly; do not just wrap writes in `BEGIN BATCH`.

## 18. Timeouts, Retries, and Idempotency of a Batch

A batch timeout gives the client no certainty about final state:

~~~text
Application -> Cassandra: logged batch
Cassandra: batchlog or some mutations may already be written
Application: timeout, no success received
Application: must treat outcome as uncertain at that moment
~~~

**Never** automatically assume "Cassandra rolled everything back" or unconditionally rerun all mutations from a stale snapshot.

| Mutation Type | What Risk Does Retrying Carry? |
| --- | --- |
| `SET state = 'PAID'` | Retry timestamp can overwrite a newer state |
| `INSERT` same key/value | Upsert/timestamp still alters metadata |
| `INSERT ... USING TTL` | Retrying can extend expiration |
| `DELETE` | Tombstone/timestamp races with re-inserts |
| Counter increment | Can increment twice |
| Sending external email / payment | Can trigger duplicate side effects |

Never set `setIdempotent(true)` merely so the driver retries more often. **Idempotency must be proven for the entire batch** under real timestamps, TTLs, contention, and side effects.

### 18.1. Post-Timeout Procedure

1. Re-read the **source of truth** by primary key at an appropriate CL.
2. Check `requestId`, `version`, or event ID if stored by the system.
3. Determine whether the previous command was accepted or rejected.
4. If the command committed, **recover the read model** to the committed version.
5. If uncommitted, you may resend the command **guarded** against current business state.
6. If still undetermined, return pending/unknown status with a reconciliation workflow instead of reporting definite success or failure.

A random ID generated **per retry** cannot prevent duplicate commands. You need a `requestId` stable across retries and a sufficiently durable result store.

## 19. Reconciliation: Detecting and Repairing Skewed Copies

Given source of truth `orders_by_id` and read model `orders_by_customer_day`, the reconciler must detect:

- **Missing** list rows relative to committed orders.
- **Orphaned** list rows at old keys after re-grouping.
- Mismatched `state`, `version`, or `updated_at`.
- Misplaced `customer_id`/`order_day`/`created_at`.
- Rows expired by TTL per policy vs. missing unexpectedly.

~~~mermaid
flowchart TD
    A[Receive orderId to verify] --> B[Read orders_by_id]
    B --> C{Source row still exists?}
    C -->|Yes| D[Build full list-table key]
    C -->|No| E[Check retention / delete workflow]
    D --> F[Read orders_by_customer_day by full key]
    F --> G{Version and fields match?}
    G -->|Yes| H[No repair needed]
    G -->|No| I[Re-project with appropriate guard]
    I --> J[Record result/metrics]
    E --> J
~~~

**Never scan the entire cluster with `repository.findAll()` and compare two lists on the heap.** That approach is extremely expensive, provides no global snapshot, and scales poorly.

A practical reconciler should:

1. Have a **source of IDs to check** (event log, CDC, command ledger, or daily buckets).
2. Read per key using the proper access pattern.
3. Bound concurrency, page size, rate, and total records.
4. Compare versions; never let stale events overwrite newer projections.
5. Use retries/idempotency and report mismatch counts.
6. Tolerate a **reasonable lag window** to avoid constantly "repairing" normal in-flight writes.

### 19.1. Reconciliation Does Not Have an Atomic Snapshot Either

Even when the reconciler reads both tables cleanly, a writer can update data between the two reads. Repairs therefore need version guards, single-writer discipline, or idempotency rules. Never treat freshly read copies as immutable.

## 20. Integration Testing: Proving Every Constraint

Mocking repositories verifies that a service calls expected methods, yet **cannot prove batchlog, replica, concurrency, or real performance behavior**. Labs need an appropriate Cassandra test cluster.

### 20.1. Happy-Path Test

Abbreviated JUnit 5 example assuming `session` is injected from a test fixture and the keyspace and both tables exist:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

@Test
void loggedBatchWritesBothTables() {
    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();
    LocalDate day = LocalDate.of(2026, 11, 25);
    Instant createdAt = Instant.parse("2026-11-25T09:30:00Z");

    new OrderBatchGateway(session).createInBothTables(
        orderId, customerId, day, createdAt);

    PreparedStatement selectId = session.prepare(
        "SELECT state, version FROM app_ks.orders_by_id " +
        "WHERE order_id = ?"
    );
    Row source = session.execute(selectId.bind(orderId)).one();
    assertNotNull(source);
    assertEquals("CREATED", source.getString("state"));
    assertEquals(1L, source.getLong("version"));

    PreparedStatement selectList = session.prepare(
        "SELECT state, version " +
        "FROM app_ks.orders_by_customer_day " +
        "WHERE customer_id = ? AND order_day = ? " +
        "AND created_at = ? AND order_id = ?"
    );
    Row projection = session.execute(
        selectList.bind(customerId, day, createdAt, orderId)).one();
    assertNotNull(projection);
    assertEquals("CREATED", projection.getString("state"));
    assertEquals(1L, projection.getLong("version"));
}
~~~

**Note:** fixtures must provide real Cassandra, a driver session, valid replication/CL, test cleanup, and matching imports. A passing test proves expected data **after the request finishes**; it **does not prove every reader during the request observes both tables simultaneously**.

### 20.2. Verification Matrix

| Scenario | Action | Expected Behavior or Question to Answer |
| --- | --- | --- |
| Create order via logged batch | Write both tables | Matching order ID, state, version |
| Mapper binds wrong customer/day | Different data across tables | Test must catch it; batch won't auto-reject |
| Wrong `created_at` precision | Query key off by milliseconds | Detects lost row / duplicate upsert |
| Two creates with same ID | Two regular batches | Understand upsert risk; no automatic uniqueness |
| Two writers updating state | Concurrent batches | No optimistic locking without CAS |
| Source CAS true | Project new version | List table converges accurately |
| Source CAS false | Do not project rejected command | Never write invalid state |
| Logged batch timeout | Lost response | Uncertain client outcome; needs reconciliation |
| Multi-partition unlogged interrupted | Fault injection in lab | Cannot rely on batchlog to replay |
| `order_day` changes | INSERT new key + DELETE old key | Monitor transient duplicates/missing rows |
| Separate TTL for list table | Update after INSERT | Check expiration per policy |
| Counter retry | Double increment | Never assume idempotent |
| Large batch | Bounded load test | Watch warnings, latency, coordinator load |
| Multi-DC | Local write/read across two DCs | Do not assume instant read visibility |
| Projector gets stale event | Version 3 arrives after version 4 | Never regress read model |
| Reconciler reruns | Read model missing or skewed | Idempotent repair, no extra side effects |

### 20.3. Fault Injection and Topology

To observe replay when coordinators/replicas fail:

1. Use only a **dedicated lab cluster** with enough nodes for RF and CL.
2. Record Cassandra/driver versions, replication strategy, node topology, and timeout configs.
3. Inject controlled faults and observe state before/after recovery.
4. Distinguish **batchlog replay** from the **application's reconciler**.
5. Never conclude "permanently lost" from a single immediate SELECT.
6. Never extrapolate from one passing test that no other failure modes exist.

**Never run node failures, stress tests, or network partitions in production to practice this lesson.**

## 21. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Batching makes both tables change instantaneously." | Logged batches do not create multi-partition atomic visibility |
| "Logged batch equals a SQL transaction." | Batchlog/replay differs from RDBMS isolation/rollback |
| "Two tables with same order ID share a partition." | Each table has its own partition key and storage scope |
| "Unlogged batches replay like logged ones." | Unlogged batches have no batchlog |
| "Large batches always speed up bulk imports." | Coordinator/batchlog can become a bottleneck |
| "Batches automatically prevent duplicate IDs." | Regular INSERTs still upsert |
| "Writing version=2 gives optimistic locking." | Must check `IF version = ?` or an equivalent guard |
| "You can use IF for arbitrary multi-partition CAS." | Conditional batches/LWT have partition and syntax constraints |
| "QUORUM ensures both tables share a snapshot." | Replica consistency is not multi-table isolation |
| "Batch timeout means nothing was written." | Some or all mutations may already have executed |
| "Retrying a batch is always idempotent." | TTLs/counters/timestamps/side effects may be non-idempotent |
| "UPDATing the list table by order ID is enough." | Requires full partition and clustering keys |
| "Changing order_day with UPDATE moves the partition." | Primary keys are immutable; requires insert/delete and reconciliation |
| "TTLs of both copies must be equal." | Retention depends on each table/cell's policy |
| "Logged batches automatically push events to message brokers." | Requires separate handoff/outbox/CDC/workflow |
| "Calling findAll on both tables reconciles well." | Can scan unboundedly and provides no global snapshot |

## 22. Capstone Exercise

**Assignment:** build a Spring Data Cassandra application supporting lookup by order ID and listing orders by customer/day, while safely handling creation, payment, and reconciliation.

Steps:

1. Create both tables from Section 2 and document the source of truth / read model.
2. Write an order using two separate INSERTs, then write a logged batch and compare their goals.
3. Build `OrderBatchGateway` with two prepared statements and `DefaultBatchType.LOGGED`.
4. Verify `customer_id`, `order_day`, `created_at`, and `order_id` match across both tables.
5. Insert multiple orders for the same customer/day; verify clustering order and `LIMIT 20`.
6. Intentionally bind the wrong customer in one statement in a test environment; prove the batch does not catch business mistakes.
7. Execute two competing state-update batches; observe lost-update risk.
8. Write source-of-truth CAS using `IF version = ? AND state = ?`; project only applied commands.
9. Simulate projection failure after CAS returns true; design retry/idempotency and reconciliation.
10. Move a list row to a new day partition; observe tombstones and the transient visibility window.
11. Test different retention/TTLs across the two tables.
12. Simulate batch timeout in the lab; never guess "rolled back".
13. Measure batch size, P95/P99 latency, coordinator warnings, and projection lag.
14. Design a key-based reconciler with page/rate limits and version guards.
15. Document a clear contract stating **what Cassandra batch protects versus what the application must protect itself**.

**Completion criteria:** the learner distinguishes logged/unlogged/counter batches and **eventual atomicity vs. isolation**, updates data accurately across two schemas, handles CAS/idempotency properly, and builds verification/recovery for a denormalized read model.

## 23. Self-Check Questions

1. Why can a single entity appear in multiple Cassandra tables?
2. Which two query paths do the two tables in this lesson serve?
3. Why are two rows with the same order ID in different tables not considered the same partition?
4. Is `BEGIN BATCH` logged by default? What role does the batchlog play?
5. How does eventual atomicity differ from atomic visibility?
6. Does a logged batch create RDBMS-style multi-partition isolation/rollback?
7. When can an unlogged batch fit? What is its multi-partition limitation?
8. What operations is a counter batch for, and why shouldn't increments be retried arbitrarily?
9. Why can large batches reduce throughput?
10. Do two INSERTs in a logged batch enforce `order_id` uniqueness?
11. Which key columns are mandatory when updating `orders_by_customer_day`?
12. What happens if `created_at` used in UPDATE differs from the original timestamp?
13. Is writing version 2 to both tables optimistic locking? Why or why not?
14. Why can't you freely expand `IF version` into an arbitrary multi-partition conditional batch?
15. If source-of-truth CAS succeeds yet the projection has not updated, how should the API interpret it?
16. When a projector receives a stale-version event after a newer version, what constraint is required?
17. What operations are required to change `order_day` on a list row?
18. Must the TTLs of the ID table and list table be identical?
19. How far might a timed-out logged batch have progressed?
20. Why shouldn't `setIdempotent(true)` be set before idempotency is proven?
21. Does `LOCAL_QUORUM` on both queries create an atomic cross-table snapshot?
22. Why shouldn't a reconciler scan `findAll()` across the entire cluster?
23. Which metrics help detect oversized batches or lagging projections?
24. Does a happy-path test prove recovery from all node failures?
25. In a real design, which table/event is the **source of truth** and how are the remaining tables recovered?

**Remember:** Cassandra batches group mutations. **Logged batches have the batchlog to help recover the whole mutation group**, yet **offer no atomic visibility, isolation, uniqueness constraints, or arbitrary multi-partition CAS**. With denormalized tables, you must **bind all keys and shared data accurately, designate a source of truth, control versions/TTLs/timestamps, and design idempotency and reconciliation**. Use small batches only when justified, measure on a test cluster, and never treat `BEGIN BATCH` as a substitute for distributed business transactions.