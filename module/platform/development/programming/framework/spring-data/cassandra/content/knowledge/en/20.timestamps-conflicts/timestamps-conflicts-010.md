# When to Use LWT or Event Models Instead of Relying on Timestamps in Spring Data Cassandra

## 1. The Problem: Both Writes Succeed, Yet the Final State Is Wrong

Suppose a Spring Boot application uses **Spring Data Cassandra** to store orders. Two services both read an order in status `CREATED`:

- The payment service wants to transition it to `PAID`.
- The cancellation service wants to transition it to `CANCELLED`.

Both writes can be acknowledged as successful by Cassandra. In the final state, however, the system retains only a single `state` value due to conflict reconciliation. Relying solely on timestamps allows one operation to **overwrite the valid business decision** of the other.

Three questions must be separated:

1. **When multiple versions of a column exist, which replica value wins?** Cassandra uses timestamps and value reconciliation rules.
2. **How do we reject an update if the state has already changed?** You need an appropriate atomic condition check, typically a **lightweight transaction (LWT)** with `IF`.
3. **How do we know every event that ever occurred, even after the current state is replaced?** You need an **event model** or change log with an independent storage design.

This lesson belongs to the **Timestamps and Conflicts** chapter of the `SPRING_DATA_CASSANDRA` module. Its concepts tie directly into entity mapping, repositories, `CassandraTemplate`, CQL queries, query-driven table design, partition keys, consistency, paging, and performance in a distributed data store.

After this lesson, you will be able to:

1. Explain how Cassandra's **last-write-wins (LWW)** operates on **mutation/cell timestamps**, rather than simply whichever request arrived last.
2. Identify scenarios where **`QUORUM` or `LOCAL_QUORUM` does not prevent lost updates**.
3. Write and interpret results of `INSERT ... IF NOT EXISTS`, `UPDATE ... IF version = ?`, and `IF state = ?`.
4. Distinguish **current state**, **event logs**, **projections**, **idempotency**, and **sequences**.
5. Choose among unconditional writes, LWT, event logs, or combinations based on business invariants.
6. Test contention, timeouts, retries, and clock skew without making overblown guarantees.

## 2. What Is a Timestamp in Cassandra?

### 2.1. Mutation Timestamps Are Not Business Timestamp Columns

Cassandra maintains **write timestamps** to reconcile data versions. For regular columns, this timestamp attaches to the **cell/mutation**, typically measured in **microseconds since Unix epoch**.

Distinguish three concepts:

| Value | Example | Purpose |
| --- | --- | --- |
| **Internal write timestamp** | A microsecond number used to reconcile mutations | Determines which version wins on conflict |
| **CQL `timestamp` column** | `occurred_at timestamp` or `updated_at timestamp` | Stores a business-meaningful instant at millisecond precision |
| **Time client receives HTTP response** | Time gateway returns 200 | Measures latency and application observation order; does not decide LWW |

Example:

~~~sql
CREATE TABLE app_ks.orders_by_id (
    order_id uuid PRIMARY KEY,
    state text,
    version bigint,
    updated_at timestamp
);
~~~

`updated_at` is **an application-managed data column**. If the application writes `updated_at = '2026-11-25T09:00:00Z'`, that value **does not automatically become the internal write timestamp** used to reconcile `state`. The two concepts are related only if the application explicitly configures or assigns write timestamps under a specific policy.

### 2.2. Cassandra Reconciles by Timestamp, Not Arrival Order

Suppose the same row/cell `state` receives two mutations:

~~~text
Mutation A: state = PAID,       write timestamp = 1_800_000_000_000_100
Mutation B: state = CANCELLED,  write timestamp = 1_800_000_000_000_050

Request B may arrive at the coordinator after A,
yet A still has the larger timestamp and takes precedence during reconciliation.
~~~

Hence, the phrase "last-write-wins" is easily misunderstood. In Cassandra, a more helpful mental model is **"the version whose timestamp wins under reconciliation rules prevails,"** not **"the last Java request in wall-clock time wins."**

When versions share equal timestamps, Cassandra applies **deterministic conflict resolution rules** for values and tombstones depending on data type and version. Never rely on such tie-breakers to enforce business priority like "payment is more important than cancellation."

### 2.3. Where Can Timestamps Originate?

Depending on configuration and Cassandra/Java driver versions, write timestamps can be supplied by a **client-side timestamp generator** or assigned by Cassandra when the client omits an explicit timestamp. CQL also supports `USING TIMESTAMP` for eligible regular writes.

~~~sql
-- Illustrating timestamp control on a regular mutation.
-- The unit of USING TIMESTAMP is microseconds.
UPDATE app_ks.orders_by_id
USING TIMESTAMP 1800000000000100
SET state = 'PAID'
WHERE order_id = 11111111-1111-4111-8111-111111111111;

-- Even when executed afterward, a lower timestamp will not win.
UPDATE app_ks.orders_by_id
USING TIMESTAMP 1800000000000050
SET state = 'CANCELLED'
WHERE order_id = 11111111-1111-4111-8111-111111111111;
~~~

This is a **test-environment demonstration**, not a pattern to copy into production APIs. A write timestamp far in the future can make subsequent normal writes **unable to replace the old value** until newer timestamps surpass it.

**Never use `USING TIMESTAMP` as a substitute for LWT.** Combining it with conditional statements faces syntax/version restrictions; even on unconditional writes, manual timestamps still cannot verify business invariants.

## 3. Diagnosing Timestamps with `WRITETIME` Without Confusing It with History

In `cqlsh`, you can inspect a regular column's write timestamp with `WRITETIME`:

~~~sql
SELECT order_id, state, WRITETIME(state), updated_at
FROM app_ks.orders_by_id
WHERE order_id = 11111111-1111-4111-8111-111111111111;
~~~

This helps inspect the timestamp stored alongside `state`. It **does not maintain a history of old versions**; once a value is replaced, Cassandra does not expose a list of "previous states" through `WRITETIME`.

Points to remember:

- `WRITETIME(state)` applies to column types/conditions supported by Cassandra; do not generalize it to all structures or primary keys.
- The returned value is the timestamp of **the currently observed cell**, not a request ID or business version.
- For unset columns, the result can be null; with TTL/deletes, tombstones appear and read behavior differs.
- Timestamps do not tell you **who wrote**, **why they wrote**, or **whether the client actually received a success response**.

To audit meaningful changes, **design a dedicated audit/event log** rather than expecting Cassandra's timestamp metadata to do it for you.

## 4. Lost Updates When Two Writers Modify the Same Row

Consider two read-modify-write operations:

~~~mermaid
sequenceDiagram
    participant A as Payment
    participant DB as Cassandra
    participant B as Cancellation
    A->>DB: SELECT state by order_id
    DB-->>A: CREATED
    B->>DB: SELECT state by order_id
    DB-->>B: CREATED
    A->>DB: UPDATE state=PAID (unconditional)
    DB-->>A: Write success
    B->>DB: UPDATE state=CANCELLED (unconditional)
    DB-->>B: Write success
    Note over DB: Final value reconciled by write timestamp
~~~

If business rules dictate that a paid order **cannot be cancelled by an ordinary request**, ending up with `CANCELLED` is wrong even though both CQL requests were valid. A frequent mistake is trying to fix this by raising both reads and writes to `LOCAL_QUORUM`.

Quorum controls **how many replicas acknowledge and respond**, yet **does not turn two separate `SELECT` + unconditional `UPDATE` steps into an atomic compare-and-set**. Both writers can still read the same initial state, and both writes succeed.

### 4.1. Why Is Fixing This with Timestamps Unreliable?

Someone might suggest: "The later action should win; just supply a newer timestamp." This fails to enforce the invariant properly:

1. A timestamp does not prove the prior state was still `CREATED`.
2. Multiple clients can have **clock skew**; a larger timestamp does not mean a more valid decision.
3. A retry after a timeout can generate a newer timestamp and overwrite a successful mutation from another writer.
4. At the cell level, different fields of the same row can be written with **different timestamps**, producing a state combination that never existed as a single business update.
5. Future timestamps or tombstones can interfere with many subsequent writes.

**The solution requires a condition checked at commit time**, not just a numeric timestamp.

## 5. Distinguishing Consistency, LWT, and Event Logs

| Mechanism | Question it answers | What it **does not** guarantee on its own |
| --- | --- | --- |
| **Regular consistency** like `ONE`, `LOCAL_QUORUM` | How many replicas must respond before the request finishes? | Does not stop lost updates from two read-write racers |
| **Timestamp / LWW** | Which cell version takes precedence under conflicting mutations? | Does not understand state transition rules or retain history |
| **LWT / CAS** via `IF` | Should the mutation apply if a condition on data still holds? | Does not provide an audit trail or arbitrary cross-partition ACID transactions |
| **Event log / event sourcing** | Which business events have been recorded? | Does not automatically ensure causal order, request uniqueness, or contention-free writes |
| **Projection / read model** | Which read table serves queries efficiently? | Does not stay atomically synchronized with the event log automatically |

A system often needs **multiple mechanisms together**. For example:

- Use **LWT** to reject an invalid `PAID -> CANCELLED` transition.
- Use an **event log** to record `OrderPaid` and `CancellationRejected` events for auditing.
- Use a **dedicated query table** to render the timeline by `order_id`.
- Use appropriate **consistency levels** when reading/writing each table.

The key is identifying **invariants** and the **source of truth** before choosing tools.

## 6. When Are Unconditional Writes and Timestamps Enough?

Not every write needs LWT. Regular writes make sense when:

- The data is **telemetry** or latest sensor readings, where timestamp-based replacement is acceptable.
- Each key is owned by **a single logical writer**, and the application prevents competing versions.
- Rewriting the same value is harmless, and there are no **state transitions** to validate.
- Recovering every historical version for auditing is unnecessary.
- The dataset satisfies your planned stale-read, retry/idempotency, and consistency requirements.

Example latest-sensor-state table:

~~~sql
CREATE TABLE app_ks.sensor_latest_by_id (
    sensor_id uuid PRIMARY KEY,
    measured_at timestamp,
    temperature_c decimal
);
~~~

Write query:

~~~sql
UPDATE app_ks.sensor_latest_by_id
SET measured_at = ?, temperature_c = ?
WHERE sensor_id = ?;
~~~

If multiple devices/workers can deliver samples **out of order**, never assume LWW automatically means "sample with the largest `measured_at`." The mutation timestamp and the `measured_at` column are **two different values**. When you truly need to keep the sample with the latest measurement time, design time-ordered queries, explicit comparison logic, or an event/sample model.

For telemetry, many systems store **append-only time-ordered samples** alongside a separate latest-state table. That pattern is much more flexible if history queries are ever needed.

## 7. What Is LWT and Which Conflicts Does It Solve?

A **lightweight transaction (LWT)** in Cassandra executes a **conditional write** using Paxos consensus within the relevant data/partition scope. The condition is evaluated server-side during the operation, instead of the application performing a separate `SELECT` followed by an `UPDATE`.

Common patterns:

~~~sql
-- Create row only if the key does not exist yet.
INSERT INTO app_ks.orders_by_id (order_id, state, version)
VALUES (?, 'CREATED', 1)
IF NOT EXISTS;

-- Update only if the row exists.
UPDATE app_ks.orders_by_id
SET state = 'PAID'
WHERE order_id = ?
IF EXISTS;

-- Transition state only if the prior state still matches.
UPDATE app_ks.orders_by_id
SET state = 'PAID'
WHERE order_id = ?
IF state = 'CREATED';

-- Optimistic concurrency: update only if version has not changed.
UPDATE app_ks.orders_by_id
SET state = ?, version = ?, updated_at = ?
WHERE order_id = ?
IF version = ?;
~~~

**`IF EXISTS` is not enough to guard a state machine:** it only verifies the row exists, not that the current state is eligible for the transition. Whenever business rules require checking prior state, use `IF state = ?`, `IF version = ?`, or combined conditions supported by your Cassandra version.

### 7.1. The `[applied]` Result Is Not an Error Code

A conditional write returns a result containing an `[applied]` flag:

~~~text
 [applied]
-----------
 True
~~~

If the condition is not satisfied:

~~~text
 [applied] | ... current row values if returned by Cassandra ...
-----------+---------------------------------------------------
 False     | ...
~~~

**Distinguish three outcomes:**

| Result | Interpretation |
| --- | --- |
| `[applied] = true` | Condition held and conditional mutation was accepted |
| `[applied] = false` | Condition **did not hold**; mutation was not applied |
| Timeout, unavailable, driver/schema error | No valid conditional outcome; request status may be **unknown** |

Never catch an exception and return `false`. `false` is a **meaningful business outcome**, distinct from infrastructure errors or lost responses after the mutation may already have taken place.

## 8. LWT with Versioning: A Sound Choice to Prevent Lost Updates

Suppose `orders_by_id` stores:

~~~text
order_id = ...
state = CREATED
version = 7
~~~

Two workers both read `version = 7`:

~~~mermaid
sequenceDiagram
    participant A as Writer A
    participant DB as Cassandra
    participant B as Writer B
    A->>DB: Read version=7
    B->>DB: Read version=7
    DB-->>A: CREATED, 7
    DB-->>B: CREATED, 7
    A->>DB: SET state=PAID, version=8 IF version=7
    DB-->>A: [applied] = true
    B->>DB: SET state=CANCELLED, version=8 IF version=7
    DB-->>B: [applied] = false
~~~

This illustrates A winning the race. If B wins first, the two outcomes swap. What matters is that **both cannot be applied** against the same expected version on a properly guarded state.

### 8.1. Using Versions Properly

1. When creating a row, **explicitly initialize `version`**, e.g., to `1`.
2. On read, capture `expectedVersion` in the request/command.
3. On write, update relevant fields and increment `version` in the **same conditional mutation**.
4. If `[applied] = false`, never fall back to an unconditional write; re-read, evaluate whether the business command is still valid, or return a conflict.
5. Ensure **every code path modifying guarded fields** respects the version guard. One unconditional `repository.save(entity)` can break the LWT contract.
6. For legacy rows missing `version`, plan a migration/compatibility strategy rather than assuming `null` equals `0` across all app versions.

**Version is an application-managed logical sequence**, not a write timestamp. Checking version expresses "the state is still the snapshot I read" rather than "this client had a faster clock."

## 9. Java Driver 4.x: Reading CAS Outcomes Accurately

When you need to read `[applied]` and configure statement options, using the Java driver's `CqlSession` directly is clear and explicit:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import java.time.Instant;
import java.util.UUID;

public final class OrderTransitionGateway {
    private final CqlSession session;
    private final PreparedStatement changeState;

    public OrderTransitionGateway(CqlSession session) {
        this.session = session;
        this.changeState = session.prepare(
            "UPDATE app_ks.orders_by_id " +
            "SET state = ?, version = ?, updated_at = ? " +
            "WHERE order_id = ? " +
            "IF version = ? AND state = ?"
        );
    }

    public boolean payIfUnchanged(
            UUID orderId, long expectedVersion, Instant updatedAt) {
        BoundStatement statement = changeState.bind(
                "PAID", expectedVersion + 1, updatedAt,
                orderId, expectedVersion, "CREATED")
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

        ResultSet result = session.execute(statement);
        return result.wasApplied();
    }
}
~~~

Given a Spring-configured `CqlSession`, this class prepares the CQL template **once** and binds a new `BoundStatement` per write. `wasApplied()` returns a boolean for the condition, **without automatically explaining why it failed**. A `false` result could mean a different version, a different state, or a missing row; if exact diagnostics are required, the service must read the current row under an appropriate consistency policy.

Things to verify before production:

- The example uses **Java driver 4.x** and `IF version = ? AND state = ?`; verify against your **running Cassandra version**.
- `LOCAL_QUORUM` is the **regular consistency**, while `LOCAL_SERIAL` is the **serial consistency** for LWT; choose based on topology, especially across multiple datacenters.
- Check `expectedVersion + 1` for overflow if entities have extraordinarily long lifecycles; never decrement or reuse version numbers arbitrarily.
- `Instant` is a business timestamp; never substitute it for `version` in CAS decisions.
- Never close `CqlSession` after each request or spin up a new session per call.
- If `session.execute(...)` throws an exception, **never treat the outcome as `false`**; handle the uncertain state explicitly.

### 9.1. Do Not Misunderstand Repository `@Query` / `@Modifying`

Spring Data Cassandra supports repositories and `@Query` CQL declarations. You may see:

~~~java
@Modifying
@Query("UPDATE app_ks.orders_by_id " +
       "SET state = ?0 WHERE order_id = ?1 IF EXISTS")
void updateIfPresent(String state, UUID orderId);
~~~

This is merely a **declaration snippet**; place it in a repository with version-appropriate annotations and imports. Returning `void` **does not tell you whether `[applied]` was true or false**. If code must detect contention, never infer from "the method didn't throw" that the condition applied.

Support for `@Modifying`, return types, and conditional query result mapping can vary across Spring Data Cassandra releases. Whenever explicit CAS outcome handling is required, use a gateway built on `ResultSet.wasApplied()` and write integration tests. Standard `CassandraRepository.save(...)` **does not automatically generate CAS simply because an entity has a `version` field**.

## 10. When Is LWT Insufficient or Unsuitable?

LWT protects **local invariants on the conditionally checked data**, yet does not solve every problem:

| Requirement | Is LWT enough? | Explanation |
| --- | --- | --- |
| Prevent two writers from creating the same `order_id` | **Usually yes**, via `INSERT ... IF NOT EXISTS` | Target key is where uniqueness is checked |
| Transition `CREATED -> PAID` only if state still matches | **Usually yes**, via `IF state = ?` | CAS on the addressed row |
| Prevent overwriting a snapshot with a newer version | **Possible**, via `IF version = ?` | Every writer must obey the guard |
| Know every historical state change | **No** | Overwritten snapshots retain no history |
| Audit rejected commands, who requested them, and why | **Not automatically** | Needs a separate event/audit log |
| Atomically update state and a timeline table in another partition | **Not automatically** | Requires workflow/outbox/reconciliation |
| Ingest millions of independent sensor readings at max throughput | **Usually unnecessary** | Paxos adds disproportionate cost |
| Guarantee all replicas/reads in every DC see changes immediately | **Not automatically** | Still depends on CL, replicas, topology, and read paths |

LWT involves **more coordination phases across replicas** than regular writes, adding round-trips and risking contention when many writers hit the same partition. Measure P95/P99 latency, `[applied] = false` rates, timeouts, and load capacity before placing LWT on high-traffic write paths.

### 10.1. `SERIAL` and `LOCAL_SERIAL` Are Not Just Speed Knobs

LWT uses **serial consistency** to scope consensus across your topology. In multi-DC deployments, `LOCAL_SERIAL` and `SERIAL` have different scopes; never casually pick local consensus and assume all geographic regions reach consensus instantaneously.

Likewise, **regular consistency** on writes and subsequent reads must match visibility requirements. No combination of CLs replaces proper state-machine design and concurrent-writer handling.

## 11. When Should You Store Events Instead of Only Updating State?

An **event model** becomes essential when the business asks not only:

> "What is the current state?"

but also:

> "What happened, in what order, who requested it, and why is the current state what it is?"

Order example:

~~~text
OrderCreated          (orderId, customerId, occurredAt)
PaymentAuthorized     (orderId, paymentId, occurredAt)
OrderPaid             (orderId, paymentId, occurredAt)
CancellationRequested (orderId, requestId, occurredAt)
CancellationRejected  (orderId, reason, occurredAt)
~~~

If you only store `state = PAID`, the application cannot reconstruct intermediate events from `WRITETIME(state)`. An intentional **event log** enables:

- **Auditing** and root-cause investigation.
- **Replaying** to rebuild projections when read logic evolves.
- **Integrating** with downstream systems without polling a snapshot column constantly.
- Distinguishing **requested commands** (`CancellationRequested`) from **accepted outcomes** (`CancellationRejected` or `OrderCancelled`).
- Historical analytics, compliance checks, and anomaly detection.

**Event sourcing** goes further: **the event stream is the source of truth**, and current-state tables are projections derived from the stream. Simply adding an `audit_log` table does not automatically mean a system implements true event sourcing.

## 12. Query-Driven Event Table Design

A common access pattern is **reading an order's event history in sequence order**. You can design:

~~~sql
CREATE TABLE app_ks.order_events_by_order (
    order_id uuid,
    sequence_no bigint,
    event_id uuid,
    event_type text,
    occurred_at timestamp,
    payload text,
    PRIMARY KEY ((order_id), sequence_no)
) WITH CLUSTERING ORDER BY (sequence_no ASC);
~~~

| Column | Role | Notes |
| --- | --- | --- |
| `order_id` | Partition key | All events for one order reside in the same partition |
| `sequence_no` | Clustering key | Supports reading in application-assigned logical order |
| `event_id` | Event identifier | Supports correlation/idempotency; **not enforced as a global unique key by this table** |
| `event_type` | Event kind | Name with clear schema and versioning |
| `occurred_at` | Business timestamp | Does not guarantee commit order on its own |
| `payload` | Event body | Consider size, schema versioning, and sensitive data |

Timeline read CQL:

~~~sql
SELECT sequence_no, event_id, event_type, occurred_at, payload
FROM app_ks.order_events_by_order
WHERE order_id = ?
  AND sequence_no >= ?
LIMIT 100;
~~~

With a full partition key and valid clustering range, this query aligns with Cassandra's storage layout. However, you must decide **how `sequence_no` is allocated and protected**; computing `sequence_no = MAX(sequence_no) + 1` after a plain `SELECT` **has a race condition**.

### 12.1. Never Use Write Timestamps as `sequence_no`

Write timestamps can collide, drift with client clocks, or reflect command-issue time rather than business completion time. `occurred_at` is useful for display, yet **cannot replace an explicitly managed sequence** when deterministic state ordering is needed.

If you use `timeuuid` or `timestamp` as a clustering key to read a timeline **chronologically**, remember that **chronological time does not equal causal/system-wide order**. Multiple producers with clock skew and retries can cause events to appear "late" relative to already-applied logic.

### 12.2. Unbounded Partition Growth

`order_events_by_order` stores every event for an order in a single partition. That works well when each order has a **bounded number of events**. For aggregates that can accumulate millions of events, you need:

- **Time/sequence buckets** or archiving strategies sized to your scale.
- Explicit sequence management across buckets.
- Paging state and bounded row limits per query.
- Never loading an entire partition into a `List` on every request.

Changing the partition key to bound size must be weighed against **the need to replay the full event stream**.

## 13. Append-Only Requires Stable IDs, Not Just Plain `INSERT`

Cassandra's CQL `INSERT` has **upsert semantics**. Re-writing the same `(order_id, sequence_no)` primary key overwrites the old event by timestamp; calling a table an "event log" **does not automatically make it immutable append-only**.

To protect each event slot:

~~~sql
INSERT INTO app_ks.order_events_by_order
    (order_id, sequence_no, event_id, event_type, occurred_at, payload)
VALUES (?, ?, ?, ?, ?, ?)
IF NOT EXISTS;
~~~

`IF NOT EXISTS` rejects overwriting **the same row key**. Keep in mind:

1. It guards **`(order_id, sequence_no)`**, and does not prevent the same `event_id` from appearing under **two different `sequence_no` values**.
2. If two writers race to append `sequence_no = 8`, one wins and the other must **read/reconcile and decide** whether to retry at the next sequence.
3. If a retry uses a **fresh event ID** or bumps the sequence without checking the business command, the system can record **two equivalent business events**.
4. An LWT only guards the event slot; it **does not automatically know** whether `OrderPaid` is valid when the current state is `CANCELLED`.
5. If **sequence gaps** can occur, readers must define how to handle them instead of silently assuming every integer `1..N` exists.

Reliable append-only logs require combining **sequence allocation rules**, stable **idempotency keys**, and **state validation** before accepting events. One design is a **single writer / command processor per aggregate**; another uses CAS and checkpoints. Both require architectural implementation, not just a Java annotation.

## 14. Event Sourcing: Source of Truth, Projections, and Eventual Consistency

In **event sourcing**, the event stream is the committed record of an aggregate. Current state is derived by **reducing/replaying** events in valid order:

~~~mermaid
flowchart TD
    A[Business command] --> B[Validate against state + version]
    B --> C{Valid command?}
    C -->|No| D[Reject / conflict]
    C -->|Yes| E[Append event with stable ID and sequence]
    E --> F[Event stream - source of truth]
    F --> G[Projector updates order snapshot]
    F --> H[Projector updates timeline/search table]
    G --> I[API reads current state]
    H --> J[API reads history]
~~~

**Core difference from snapshot-only storage:**

- **Snapshot as source of truth:** updates the current-state row directly, using CAS to guard version; events/audits are secondary.
- **Event stream as source of truth:** commits valid events first, and projectors consume events to update snapshots; snapshots can **lag behind** the event stream.

Never simultaneously claim **both the snapshot and the event log are the single source of truth** if writing them is not coordinated by a reliable protocol. Pick where the true business commit occurs.

### 14.1. Projections Must Be Idempotent and Checkpointed

Suppose a projector receives `OrderPaid` twice due to a retry. If it merely sets `state = 'PAID'` with a stable event ID, repeating it may be harmless for some fields; however, if it also **adds to a total, sends an email, or triggers a payout**, running twice causes incorrect effects.

Projectors should record `last_applied_sequence` or an **inbox/deduplication record** under an appropriate key, guarding updates under your chosen consistency model. Storing offsets in a separate table without a recovery protocol can still leave **applied-but-unmarked** or **marked-but-unapplied** gaps.

Design for safe **at-least-once delivery**, rather than assuming networks and consumers deliver everything strictly once.

### 14.2. Read-After-Write on Projections May Require Waiting

After a command appends an event successfully, before the projector catches up, an API reading the snapshot table may still see `state = CREATED`. This is **application-level eventual consistency**, distinct from Cassandra replica consistency levels.

Options:

- Return **accepted/pending** status together with the committed event version.
- Read directly from the event-stream source of truth when business flows must immediately see the just-committed decision.
- Wait until the projection reaches the **committed sequence** within a bounded timeout, then return the result or pending.
- Design the UI to display an in-progress state rather than faking success on a stale snapshot.

Raising read CL from `ONE` to `QUORUM` **does not make the projector run faster** and cannot make data appear in a snapshot before it is written.

## 15. Combining LWT with an Event Log Still Leaves a Dual-Write Problem

A tempting implementation:

~~~text
1. UPDATE orders_by_id ... IF version = 7        -> [applied] = true
2. INSERT order_events_by_order (...)           -> fails / times out
3. API reports status...
~~~

**Step 1's LWT does not make Step 2 atomic with it.** After Step 1, the snapshot changed while the timeline lacks the event. Flipping the order to write the event first can likewise leave a saved event whose state transition failed.

~~~mermaid
flowchart LR
    A[CAS state row] --> B{Applied?}
    B -->|Yes| C[Append event row]
    B -->|No| D[Conflict]
    C --> E{Append succeeded?}
    E -->|Yes| F[Workflow complete]
    E -->|Unknown / error| G[Needs durable retry/reconciliation]
~~~

Options to weigh **explicitly**:

1. **One single source of truth:** accept the event stream via a safe append/sequence mechanism, and treat the state table as a rebuildable projection. Guard state transitions during event commit, not only in projectors.
2. **Snapshot as source of truth + durable outbox/handoff:** record the intent to emit an event under a reconcilable/retryable protocol. In Cassandra, check carefully what data can share the **same partition/mutation** and your version's conditional batch limits.
3. **Workflow/saga with reconciliation:** when two tables live in different partitions or separate systems, accept distinct steps and build detection/recovery for intermediate states.
4. **Simplify the requirement:** if only technical auditing is needed, build an audit pipeline with clearly documented reliability guarantees rather than calling it an event-sourced source of truth.

**Never assume CQL `BATCH` gives multi-table/multi-partition ACID transactions.** Cassandra batches have specific atomicity and performance rules, yet do not offer RDBMS-style **cross-partition isolation/serializability** or automatically resolve business races across replicas.

## 16. Deciding by Requirement: Timestamps, LWT, or Events?

| Business requirement | Suitable starting mechanism | Additional design required |
| --- | --- | --- |
| Need only latest sensor value; newer write may replace old | Regular write + clear timestamp policy | Late data, clock skew, idempotent retries |
| Order must not be overwritten after another writer updates it | LWT `IF version = ?` | All write paths honor version; conflict handling |
| Only allow `CREATED -> PAID` | LWT `IF state = ?` or combined guard | State machine and contention tests |
| Unique username per tenant | Keyed reservation table + `IF NOT EXISTS` | Username normalization, profile workflow |
| View full order change history | Event log/audit with event IDs | Retention, integrity, timeline queries |
| Replay to rebuild read tables | Event sourcing | Sequences, projectors, versioned schemas, checkpoints |
| Update state and emit events to external systems | Event sourcing or outbox/workflow | Durable handoff, retries, dedup, reconciliation |
| Strict ordering across many changes to one account | Single-writer per aggregate or CAS + sequence | Hot partitions, throughput, availability |
| Query "latest orders by customer" | Query-driven table + clustering key | Denormalization sync and paging |

**Choose by invariants, not syntax preference:**

- If you **need neither conditional overwrites nor history**, timestamps/LWW may suffice.
- If you must **reject a decision based on stale state**, use LWT or an equivalent arbitration mechanism.
- If you need **history/rebuilds**, build a proper event log.
- If you need **both**, explicitly design commit boundaries and reconciliation rather than just dropping two `INSERT`s into a service method.

## 17. Timeouts, Retries, and Idempotency in Both Models

### 17.1. "Did Not Receive Success" Does Not Mean "Nothing Was Written"

A `WriteTimeout` can occur after some replicas applied a mutation or after an LWT outcome was decided while the response failed to reach the client in time. Never write:

~~~java
try {
    gateway.payIfUnchanged(orderId, version, now);
} catch (Exception ex) {
    // WRONG: cannot conclude CAS did not happen.
    return "NOT_APPLIED";
}
~~~

A better approach **distinguishes applied, conflict, and unknown**:

~~~java
public enum TransitionOutcome {
    APPLIED,
    CONFLICT,
    UNKNOWN
}
~~~

This enum expresses an **application contract**, not a blanket mapping of every driver exception. In practice, classify errors clearly: an invalid CQL schema error is definitely not a timeout-style "unknown"; auth/validation errors must be fixed or surfaced appropriately.

### 17.2. Command Idempotency

A `PayOrder` request should carry a **stable `requestId`** across retries. If the first attempt succeeded while the client lost the response, retrying `IF version = 7` returns false because the version is now 8.

Without a request ID or durable outcome trace, the server cannot tell whether:

- This exact request already applied earlier.
- Another request applied a competing change.
- The order validly moved to another state via a different event.

Solutions include **idempotency records**, event IDs, correlation IDs, or processed-command fields/records. Choose a **stable unique key**, retention window, and consistent read/write reconciliation; an in-memory map on one instance fails across multiple instances.

### 17.3. Event Retries Must Not Generate Random New Events

When a client retries a command, if the server calls `UUID.randomUUID()` for the event every time without checking the request ID, the event log can end up with **two `OrderPaid` events for the same intent**. Giving events their own primary keys does not solve idempotency.

**Decide when the event ID is assigned and keep it fixed across attempts.** For `sequence_no`-based logs, also guard sequence allocation. Retrying after a timeout should prioritize **reconciling the prior event/command**, not blindly appending a new row.

## 18. Spring Data Cassandra and Tooling Boundaries

### 18.1. Repositories and `CassandraTemplate` for CRUD Paths

Snapshot entity:

~~~java
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderSnapshot {
    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("state")
    private String state;

    @Column("version")
    private Long version;

    @Column("updated_at")
    private Instant updatedAt;

    protected OrderSnapshot() {}

    public OrderSnapshot(UUID orderId, String state,
                         Long version, Instant updatedAt) {
        this.orderId = orderId;
        this.state = state;
        this.version = version;
        this.updatedAt = updatedAt;
    }

    public UUID getOrderId() { return orderId; }
    public String getState() { return state; }
    public Long getVersion() { return version; }
    public Instant getUpdatedAt() { return updatedAt; }
}
~~~

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderSnapshotRepository
        extends CassandraRepository<OrderSnapshot, UUID> {
}
~~~

`repository.findById(orderId)` is convenient for reading snapshots, and `CassandraTemplate` handles entity operations. However, **`repository.save(snapshot)` does not automatically run CAS version checks** merely because the entity has a `version` field. When business rules require version protection, use a verified conditional write path.

### 18.2. `CqlSession` for Operations Requiring CAS Outcomes

Within the same service, you can combine:

~~~text
OrderSnapshotRepository.findById(...)      -> read current state
OrderTransitionGateway.payIfUnchanged(...) -> LWT and wasApplied()
EventRepository / CassandraTemplate        -> access events/projections per schema
~~~

Ensure components use the **right keyspace and session**. With multiple sessions, use `@Qualifier`; never prepare a statement on session A and accidentally execute it on session B. Let the Spring context manage `CqlSession` lifecycle rather than opening/closing connections per request.

### 18.3. Event Logs Need Immutable Mapping and Versioned Schemas

When mapping events as entities:

- Event/sequence keys **must never change** once written.
- `event_type` and `payload` need schema versions or backward-compatible parsing.
- If payload formats evolve, older consumers need compatibility paths or migrations.
- Never use `repository.save(existingEvent)` to "rewrite history" unless your domain explicitly permits mutating event logs; corrections normally append a **compensating event**.
- Never let automatic TTL expiration destroy replayability of a source of truth without an explicit retention/archival plan.

**An event log is a long-lived data contract**, not just a Java entity with many fields.

## 19. Testing: Proving Timestamps Do Not Replace CAS

### 19.1. Environment Setup

Use a **test** Cassandra cluster with `app_ks` configured with an appropriate replication factor and datacenter. Create both `orders_by_id` and `order_events_by_order` as shown above. Never test node failures or inject clock skew in production.

### 19.2. Write-Timestamp Conflict Test

1. Write `state = PAID` at a chosen write timestamp.
2. Write `state = CANCELLED` with a **lower timestamp** to the same column.
3. Read back `state` and `WRITETIME(state)`.
4. Observe that **request order alone does not determine the final value**.
5. Run the test on a fresh record; do not reuse keys polluted by future timestamps from earlier runs.

### 19.3. Testing Two Writers Sharing the Same Expected Version

Suppose a row has `state = CREATED`, `version = 7`. Synchronize two workers so both send `expectedVersion = 7`:

~~~text
Writer A: IF version = 7 AND state = CREATED -> PAID, version = 8
Writer B: IF version = 7 AND state = CREATED -> CANCELLED, version = 8

Expected:
  One winner receives [applied] = true;
  the other writer receives [applied] = false;
  final state/version reflects the applied outcome.
~~~

This test must run against real Cassandra to exercise CAS/Paxos. A mock repository returning a boolean cannot prove **mutual exclusion of conditional writes**.

### 19.4. Application Outcome Test Cases

| Case | Action | Expected |
| --- | --- | --- |
| Conditional insert when key is absent | `INSERT IF NOT EXISTS` | `[applied] = true` |
| Conditional insert when key already exists | Re-send with same key | `false`; does not upsert new content |
| LWT valid state transition | `IF state = 'CREATED'` | `true` |
| LWT stale state transition | `IF version = 7` after version became 8 | `false`; no overwrite |
| Regular write to same column | Send mutations with higher/lower timestamps | Observed value follows timestamp reconciliation |
| LWT hits timeout | Disrupt response in lab | **Never** mapped automatically to a definite conflict |
| Duplicate event ID / sequence | `INSERT ... IF NOT EXISTS` | Only one row per primary key is accepted |
| Command retry with stable request ID | Send same intent twice | Does not produce two business effects |
| Projector re-processes an event | Replay same event | Does not double-add or double-send side effects |
| Event appended, projector hasn't run yet | Read snapshot | May lag; API handles per contract |

### 19.5. Timeout and Recovery Test

A hard but crucial scenario: the gateway commits `OrderPaid` and the client loses connection before receiving the response. After reconnecting:

1. **Do not automatically treat** the initial command as failed.
2. Read state/events by stable ID at an appropriate CL.
3. Reconcile `requestId`/`eventId` and version.
4. If already processed, return an **idempotent replay**; if not, re-execute under guarded-write rules.
5. If still indeterminate, return an appropriate **pending/unknown** status with a follow-up check mechanism.

This must be tested via controlled integration/fault-injection tests; unit tests on Java methods alone cannot prove it.

## 20. Performance and Operations: Do Not Turn Every Write into LWT

Metrics to monitor:

| Metric / Signal | Why it matters |
| --- | --- |
| P50/P95/P99 latency of regular writes and LWT | Measures real Paxos cost and contention |
| CAS `[applied] = false` rate | Reflects contention or stale expected versions |
| `WriteTimeout`, `Unavailable`, retry rate | Tracks confirmation/recovery health and unknown outcomes |
| Hot partitions, concurrent writers per key | Many LWTs on the same key create bottlenecks |
| Clock sync / timestamp anomalies | Detects future timestamps and abnormal conflicts |
| Events per aggregate/partition | Keeps partition size and replay cost bounded |
| Projector lag (sequence/age) | Measures read-model staleness relative to source of truth |
| Duplicate or skipped events | Validates idempotency and checkpoints |
| Tombstones / TTL / compaction | Prevents read amplification and accidental loss of replayable data |
| Multi-DC latency and failover | Prevents assuming cross-region guarantees from local CL |

**Four operational principles:**

1. Use LWT only when **a business invariant requires CAS**; uncontended telemetry rarely needs it.
2. When auditing/replaying is required, design **event retention and sequencing** from day one; Cassandra TTL is not an archival mechanism.
3. When reading timelines, pick partition and clustering keys to match the access pattern and use `LIMIT`/paging; never run `SELECT *` on unbounded event sets.
4. Measure **realistic system load**. Prepared statements optimize query preparation overhead, but do not make Paxos rounds or event reconciliation free.

## 21. Capstone Lab: Matching the Mechanism to the Requirement

**Context:** an application exposes APIs to create orders, pay, cancel orders, and view timelines, with multiple Spring Boot instances accessing Cassandra concurrently.

**Tasks:**

1. Create the `orders_by_id` schema with `state`, `version`, and `updated_at`.
2. Write an unconditional `UPDATE` and observe a lost update with two concurrent writers.
3. Try two mutations with different `USING TIMESTAMP` values; compare `WRITETIME(state)` with `updated_at`.
4. Write `INSERT IF NOT EXISTS` for row creation; test two writers creating the same `order_id`.
5. Write `UPDATE ... IF version = ? AND state = ?` to allow payment only when state is `CREATED`.
6. Use the Java driver and `ResultSet.wasApplied()`; distinguish `APPLIED`, `CONFLICT`, and errors/`UNKNOWN`.
7. Verify how an unconditional `repository.save(...)` can bypass version guards; write a code-review rule for it.
8. Create `order_events_by_order` and define event type, event ID, `sequence_no`, and serialization version.
9. Have two writers race to append the same sequence. Explain why `IF NOT EXISTS` guards only the event key, not the state machine itself.
10. Build a simple projector constructing `OrderSnapshot` from the event sequence; replay one event and verify no duplicate side effects occur.
11. Simulate CAS succeeding while appending the event fails. Propose a source of truth and reconciliation workflow without claiming two tables are atomic.
12. Add timeout retries with a stable `requestId`; verify no duplicate business outcomes occur.
13. Measure latency, CAS conflict rate, event counts, CQL page counts, and projection lag.

**Passing criteria:** the learner can explain and demonstrate that **timestamps handle version reconciliation**, **LWT handles conditional checks**, and **event logs handle history/replay**. When combining them, the design must explicitly specify **commit boundaries, idempotency, sequencing, source of truth, and failure recovery**.

## 22. Self-Check Questions

1. How does Cassandra's internal write timestamp differ from an `updated_at timestamp` column?
2. Why can a request sent **later** still fail to beat an earlier mutation?
3. Does `WRITETIME(state)` reveal the history of previous states? Why or why not?
4. If both writers use `LOCAL_QUORUM`, why can lost updates still happen?
5. When are unconditional LWW writes acceptable?
6. Is `IF EXISTS` enough to guard a `CREATED -> PAID` state transition?
7. What problem does `IF version = ?` solve that write timestamps cannot?
8. How does `[applied] = false` differ from a `WriteTimeout` exception?
9. How does LWT serial consistency differ from regular consistency?
10. Why is LWT typically more expensive than an unconditional write?
11. How does event sourcing differ from simply adding an audit table?
12. Why don't `occurred_at` or `timeuuid` automatically guarantee causal event order?
13. Which key does `INSERT IF NOT EXISTS` on an event table protect, and what does it **not** protect regarding `event_id`?
14. Why does `sequence_no = MAX + 1` via read-then-unconditional-write have a race condition?
15. Why must projectors support idempotency when re-reading events?
16. When an event has committed but the snapshot has not updated yet, does raising snapshot read CL make the data appear immediately?
17. If writing a snapshot via CAS succeeds and appending an event in another table fails, can you claim both writes are atomic?
18. Why do retries after timeouts require a stable request ID / event ID?
19. When an aggregate accumulates millions of events, how must partition keys and paging change?
20. Given three requirements — recording latest temperature, preventing cancellation of paid orders, and reconstructing payment history — which mechanism do you pick for each and why?

**Remember:** **timestamps/LWW let Cassandra reconcile cell versions, yet do not understand business conditions or preserve history**. Whenever you must protect state transitions or prevent lost updates, use **LWT with `IF version`/`IF state`** or an equivalent arbiter. Whenever you need auditing, replay, and multiple read models, design an **event log / event sourcing** pipeline with stable IDs, sequences, projectors, and idempotency. In Spring Data Cassandra, these mechanisms must always pair with **proper partition keys, explicit consistency, bounded paging, timeout handling, and distributed data recovery procedures**.
