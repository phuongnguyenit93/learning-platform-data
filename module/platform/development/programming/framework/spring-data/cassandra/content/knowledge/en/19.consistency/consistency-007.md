# Serial Consistency and How It Differs from Regular Consistency Levels

When accessing Apache Cassandra, a statement can carry a **regular consistency level** such as `ONE`, `LOCAL_QUORUM`, or `QUORUM`. However, for **conditional** statements like `INSERT ... IF NOT EXISTS` or `UPDATE ... IF state = 'HELD'`, Cassandra also has a **serial consistency level**, typically `SERIAL` or `LOCAL_SERIAL`. These two groups of options do not replace each other: they address **different phases and consistency goals**.

This is a lesson in the **Consistency** chapter of the **`SPRING_DATA_CASSANDRA`** module. In this module, we use entity mapping, Repositories, `CassandraTemplate`, and CQL to access Cassandra, while also designing query-driven tables, partition keys, paging, and performance for a distributed database. This lesson focuses on **choosing the right serial consistency when using lightweight transactions (LWT)**, checking conditional outcomes, and avoiding the misconception that a high regular consistency level automatically creates a transaction.

**After this lesson, you will be able to:**

1. Distinguish regular consistency from serial consistency in purpose, scope, and when each applies.
2. Understand the relationship among **Paxos/LWT**, `SERIAL`, `LOCAL_SERIAL`, and `ONE`, `LOCAL_QUORUM`, `QUORUM`.
3. Write `INSERT ... IF NOT EXISTS` and `UPDATE ... IF`, then handle the `[applied]` column properly in business logic.
4. Specify **both consistency levels** on a Java Driver 4.x `BoundStatement`.
5. Choose the right scope for **single-datacenter** and **multi-datacenter** systems, recognizing risks of mixing policies.
6. Identify impacts on latency, retries, timeouts, hot partitions, and concurrent updates.
7. Know when Repository/`CassandraTemplate` suffices and when to drop down to `CqlSession` to control LWT responses.

## 1. Two different questions about consistency

Imagine a system with three replicas of the same partition.

**Regular consistency** answers: **"How many replicas must participate in responding for the read/write operation to satisfy its completion condition?"** For instance, in a datacenter with replication factor (RF) 3, `LOCAL_QUORUM` typically requires **2 replicas in that DC** to respond.

**Serial consistency** in the context of LWT answers: **"Which scope of replicas participates in the consensus phase for a conditional operation?"** It concerns whether competing writers agree on a single update decision—not merely how many replicas acknowledge a regular `UPDATE`.

| Question | Regular consistency | Serial consistency |
| --- | --- | --- |
| Primary purpose | Response threshold for normal **reads/writes** and the apply phase of LWT | Consistency level for the **Paxos/conditional transaction phase** |
| Typical values | `ONE`, `LOCAL_ONE`, `QUORUM`, `LOCAL_QUORUM`, `ALL` | `SERIAL`, `LOCAL_SERIAL` |
| When does it matter? | Any query with a specific consistency requirement | LWTs such as `IF NOT EXISTS`, `IF column = value`; certain serial reads per CQL/driver |
| Does it create CAS by itself? | **No** | **No**, requires a conditional statement/appropriate API |
| Guarantees whole cluster is a multi-table transaction? | No | No |
| How to set in Java Driver 4.x | `setConsistencyLevel(...)` | `setSerialConsistencyLevel(...)` |

**Initial takeaway:** `LOCAL_QUORUM` and `LOCAL_SERIAL` **are not direct substitutes**; a conditional statement can be configured with **both**.

## 2. Recap: how Cassandra performs normal writes and reads

Cassandra distributes data by **partition key**. A partition has multiple replicas depending on **replication factor** and topology/keyspace strategy. When a client sends a query:

1. The driver picks a suitable coordinator, preferring token-aware routing when key information is available.
2. The coordinator contacts replicas for the read/write work.
3. The operation completes on the client side when the consistency level requirement is met or a timeout/error occurs.

In a single datacenter with `RF = 3`:

| Consistency level | Meaning in the RF = 3 example |
| --- | --- |
| `ONE` | One replica responds per the operation's consistency rules |
| `LOCAL_ONE` | One replica in the local datacenter |
| `QUORUM` | Quorum of replicas over the total RF of the relevant replication config |
| `LOCAL_QUORUM` | Quorum in the local DC, here **2/3** |
| `ALL` | Every involved replica must respond; more sensitive to outages |

With multi-DC `NetworkTopologyStrategy`, `LOCAL_QUORUM` quorum calculation uses the RF in the **local DC**. `QUORUM` and `LOCAL_QUORUM` have different scopes; do not swap them without evaluating each DC's RF and cross-DC coordination needs.

### Read and write quorum is not CAS

For a partition replicated with RF = 3, the familiar overlap rule `R + W > RF` helps reason about intersection between read quorum and write quorum under suitable assumptions. However:

- Quorum overlap **does not turn a read → compute → write sequence into an atomic conditional operation**.
- Two clients reading the same old value and writing new values can still suffer a **lost update**.
- Last-write-wins by timestamp and replica reconciliation do not equate to a **business update ordering**.

If business logic demands **"write only if the value is still X,"** evaluate **conditional updates/LWT**, rather than merely raising `ONE` to `QUORUM`.

## 3. Illustrative problem: two guests reserving the same slot

Suppose a booking slot may only be granted to one booking at a time. The table is designed around **slot ID** so all competing writers hit the same partition:

```sql
CREATE TABLE IF NOT EXISTS reservations_by_slot (
    slot_id uuid PRIMARY KEY,
    booking_id uuid,
    state text,
    updated_at timestamp
);
```

**Why choose `slot_id` as the partition key?** Because the business question is "has this slot been held?" and all writers for the same slot must target the same contested entity. If each request wrote to a different partition keyed by `booking_id` and ran separate check queries, a per-partition LWT **would not guarantee** only one booking per slot across the whole system.

When two guests attempt to create a reservation concurrently:

```sql
INSERT INTO reservations_by_slot (
    slot_id, booking_id, state, updated_at
) VALUES (?, ?, 'HELD', ?)
IF NOT EXISTS;
```

If both operations share the same `slot_id`, `IF NOT EXISTS` requires Cassandra to reach consensus via LWT so one operation does not silently overwrite the other like a normal upsert.

### What happens if you omit IF NOT EXISTS?

```sql
-- This statement is a regular upsert.
INSERT INTO reservations_by_slot (
    slot_id, booking_id, state, updated_at
) VALUES (?, ?, 'HELD', ?);
```

Both requests can receive success, even though the final stored value reflects only one record via reconciliation/timestamps. That outcome **violates the contract "only one party may hold the slot"** if both clients were told they succeeded.

## 4. Lightweight transactions and Paxos

**Lightweight transaction (LWT)** is Cassandra's mechanism using **Paxos** to support conditional operations, such as:

```sql
-- Insert only if the target row/partition does not yet have data matching the condition:
INSERT ... IF NOT EXISTS;

-- Change state only while it still matches the expected value:
UPDATE ... SET state = 'CONFIRMED' WHERE slot_id = ? IF state = 'HELD';

-- Delete only if the condition allows (per CQL syntax/version):
DELETE ... WHERE slot_id = ? IF state = 'EXPIRED';
```

Conceptually, Paxos lets participants reach an agreed decision under contention instead of applying two independent mutations and letting timestamps pick a winner afterward.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant C as Coordinator
    participant R as Paxos replicas
    A->>C: INSERT slot=42 IF NOT EXISTS
    B->>C: INSERT slot=42 IF NOT EXISTS
    C->>R: Consensus phase (Paxos)
    R-->>C: Decide condition/value
    C-->>A: [applied] = true (example)
    C-->>B: [applied] = false (example)
    Note over C,R: Winning order can be reversed; illustrative only
```

**Note:** this is a conceptual diagram, not a detailed trace of every wire-level round trip. Exact Paxos/optimization details depend on the Cassandra version and protocol implementation; never treat a fixed network round-trip count as constant across all releases.

### LWT is not a general SQL transaction

LWT:

- Does not provide **JOINs**, foreign keys, or multi-table ACID transactions in the RDBMS sense.
- Does not replace partition key design; conditions and data scope must fit **supported partitions/CQL statements**.
- Incurs higher coordination cost than normal writes, especially under heavy contention and across multiple datacenters.
- Can encounter **contention**, timeouts, or failed `IF` conditions; the application must handle all of those outcomes.

Do not turn every `INSERT` in your system into an LWT just to "be more consistent." Reserve LWT for critical **invariants** that normal writes cannot satisfy.

## 5. What do SERIAL and LOCAL_SERIAL decide?

The two common serial consistency values are:

| Value | Paxos/LWT phase scope | When to consider |
| --- | --- | --- |
| **`SERIAL`** | Consensus phase scoped to a **serial quorum across participating replicas per the replication strategy**, not restricted to one local DC | When LWT coordination must span DCs under the replication model and global requirements |
| **`LOCAL_SERIAL`** | Consensus phase **restricted to the local DC** | When controlled writers/business flows operate within the same DC and want to avoid cross-DC consensus cost |

With a **single DC**, the operational difference may be minor because local and global share the same relevant replicas. With **multiple DCs**, the choice is critical:

- `SERIAL` can incur cross-DC coordination and latency.
- `LOCAL_SERIAL` confines the consensus phase to the local DC.
- Two competing requests using **`LOCAL_SERIAL` in two different DCs** must not be assumed to share one global linear order as when all writers participate in a single consensus scope.

**Architectural warning:** if business logic requires a global invariant like "a slot can only be held once" across multiple geographic regions, do not configure `LOCAL_SERIAL` independently in each DC and treat it as a system-wide CAS. Choose the consensus scope and writer partitioning/routing strategy by design.

### Do not infer that LOCAL_SERIAL is a variant of LOCAL_QUORUM

Both names share the `LOCAL` prefix, yet one is **serial consistency for LWT** and the other is **regular consistency**:

```text
LOCAL_SERIAL  -> Paxos/LWT condition scope in the local DC
LOCAL_QUORUM  -> replica response threshold for regular phase / regular read-write
```

An LWT statement can use **`LOCAL_SERIAL` + `LOCAL_QUORUM`**. Setting one of them does not configure both.

## 6. Why does LWT have two consistency levels?

For a CQL statement with `IF`, Cassandra handles the **conditional/Paxos phase** and the **regular write/apply phase** according to its execution protocol. The Java Driver lets you declare both separately:

```java
bound
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);
```

**How to read this:**

1. `setSerialConsistencyLevel(...)` governs the **serial phase** of the lightweight transaction.
2. `setConsistencyLevel(...)` configures **regular consistency** for the statement's apply/read-write activity.
3. Actual values must also align with topology, RF, how the coordinator/driver uses the local DC, and business policies.

Responsibility diagram:

```mermaid
flowchart TD
    A["UPDATE ... IF state = 'HELD'"] --> B["Serial phase / Paxos"]
    B --> C{"Condition accepted?"}
    C -->|"No"| D["[applied] = false"]
    C -->|"Yes"| E["Commit / write data per LWT mechanism"]
    E --> F["Regular consistency: ONE / LOCAL_QUORUM / ..."]
    F --> G["[applied] = true if request completes successfully"]
    H["SERIAL / LOCAL_SERIAL"] --> B
```

This diagram shows **configuration roles**, not a simulation of wire-level Paxos ordering across every version. In practice, a timeout at any stage can leave the client **uncertain of the final outcome**, so `[applied]` should only be trusted upon receiving a successful response.

## 7. Java Driver 4.x example: both serial and regular consistency

This is the clearest way to see the two options side by side. Assume the Spring application already provides a shared `CqlSession` bean.

```java
package example.booking.data;

import java.time.Instant;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

public class SlotReservationGateway {
    private final CqlSession session;
    private final PreparedStatement reserveIfAbsent;

    public SlotReservationGateway(CqlSession session) {
        this.session = session;
        this.reserveIfAbsent = session.prepare("""
            INSERT INTO reservations_by_slot (
                slot_id, booking_id, state, updated_at
            ) VALUES (?, ?, 'HELD', ?)
            IF NOT EXISTS
            """);
    }

    public boolean tryReserve(
            UUID slotId, UUID bookingId, Instant now) {

        BoundStatement request = reserveIfAbsent
                .bind(slotId, bookingId, now)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
                .setSerialConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_SERIAL);

        ResultSet result = session.execute(request);
        Row row = result.one();
        if (row == null) {
            throw new IllegalStateException(
                    "Missing LWT response row");
        }
        return row.getBoolean("[applied]");
    }
}
```

This code assumes the schema exists, CQL permissions are granted, the right keyspace is selected, and `LOCAL_SERIAL` is approved by the deployment design. If **multiple DCs are allowed to accept competing writers for the same slot**, re-evaluate the serial level: use `SERIAL` or route all contention into an appropriate scope before running in production.

### Why not close the session inside the method?

`CqlSession` is a shared resource managing connection pools, metadata, and routing. Do not create/close a session on every `tryReserve` call. `PreparedStatement` is prepared and reused per query shape; `BoundStatement` is created with values and options for **a single operation**.

### PreparedStatement does not turn a query into an LWT

`session.prepare(...)` enables parameter binding and CQL reuse. A statement becomes an LWT because it contains **`IF NOT EXISTS` or `IF ...`**, not because it was prepared and not solely because you called `setSerialConsistencyLevel(...)`.

## 8. Changing state with CAS: UPDATE ... IF

After holding a slot, a worker wants to move `HELD` to `CONFIRMED`. If the record was canceled, expired, or transitioned by another task, the worker must not overwrite it:

```sql
UPDATE reservations_by_slot
SET state = 'CONFIRMED',
    updated_at = ?
WHERE slot_id = ?
IF state = 'HELD' AND booking_id = ?;
```

Including `booking_id` in the condition prevents another booking from accidentally claiming the slot's state transition. In CQL, `IF` conditions apply only according to server syntax, column types, and version constraints; this example uses non-primary-key columns.

Java Driver:

```java
PreparedStatement confirmIfHeld = session.prepare("""
    UPDATE reservations_by_slot
    SET state = 'CONFIRMED', updated_at = ?
    WHERE slot_id = ?
    IF state = 'HELD' AND booking_id = ?
    """);

BoundStatement bound = confirmIfHeld.bind(now, slotId, bookingId)
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

ResultSet outcome = session.execute(bound);
Row response = outcome.one();
boolean applied = response != null
        && response.getBoolean("[applied]");
```

**Handling the result:**

- `applied == true`: the condition was met and the operation was confirmed per request protocol.
- `applied == false`: the condition **was not met**; this does not mean the driver timed out.
- **Exception/timeout**: not equivalent to `false`; the request may have succeeded on the cluster while the client failed to get a definite response.

When a conditional update fails, the response may include **current values** in certain columns to aid diagnostics. Never assume the response always contains the exact same fields/data types for both `[applied] = true` and `false`; rely on the actual contract and result metadata.

## 9. Distinguishing three outcomes: applied, not applied, and uncertain

| Client-side outcome | Meaning | Application action |
| --- | --- | --- |
| `[applied] = true` | Conditional mutation was applied | Proceed with the permitted business step |
| `[applied] = false` | Condition at decision time **was not satisfied** | Report conflict/state changed; re-read if needed; do not treat as network failure |
| Timeout/unknown outcome | Client has no reliable confirmation of final outcome | Read to verify, apply idempotency/reconciliation; do not blindly retry |
| Syntax/schema/type error | Invalid query or mapping | Fix schema/code; immediate retry will not help |
| Overload/contention | Processing tier or partition is experiencing contention/load | Throttle requests, backoff, metrics, review data model |

An API can model this as:

```text
RESERVED           : [applied] = true
ALREADY_RESERVED   : [applied] = false
UNKNOWN_RECONCILE  : client timeout/uncertain outcome
ERROR              : other unrecoverable error
```

**Never write** `catch (Exception e) { return false; }`, because it mixes **losing a condition** with **not knowing the outcome**. A payment/booking system mishandling that distinction can grant a slot twice or send wrong notifications.

### Application-layer idempotency

When a request may be replayed after a timeout:

1. Assign a stable `booking_id` for a reservation intent rather than generating a brand-new UUID when retrying the same business action.
2. After a timeout, read the current state by `slot_id` at an appropriate consistency level.
3. If the stored `booking_id` matches the in-flight intent, return success per the idempotency policy.
4. If the slot belongs to another booking, report a conflict.
5. If still undetermined, send to reconciliation/wait per policy rather than retrying endlessly.

LWT does not automatically enforce end-to-end idempotency or external side effects outside Cassandra such as sending emails, calling payment gateways, or allocating inventory in another system.

## 10. Comparison example: UPDATE without IF vs. UPDATE with IF

Two statements that look similar but have different semantics:

```sql
-- A. Regular write: enforces no condition on prior state.
UPDATE reservations_by_slot
SET state = 'CONFIRMED'
WHERE slot_id = ?;

-- B. LWT: writes only when state is still HELD.
UPDATE reservations_by_slot
SET state = 'CONFIRMED'
WHERE slot_id = ?
IF state = 'HELD';
```

| Criterion | A: Regular UPDATE | B: UPDATE ... IF |
| --- | --- | --- |
| Uses Paxos/serial phase | No | Yes |
| Does `setSerialConsistencyLevel` create CAS? | **No** | Configures the consensus phase scope |
| Has `[applied]` to check the condition? | No conditional applied contract | Yes |
| Coordination cost | Typically lower | Typically higher |
| Automatically guarantees multi-table transactions? | No | No |
| Goal | Write state when old value needs no check | Protect state transitions/invariants |

Even if A uses `ConsistencyLevel.ALL`, it **still does not become B**. Replica response thresholds do not perform atomic compare-and-update.

## 11. SERIAL and LOCAL_SERIAL in single-DC and multi-DC

Suppose a keyspace uses `NetworkTopologyStrategy`:

```sql
CREATE KEYSPACE IF NOT EXISTS booking_demo
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc_east': 3,
    'dc_west': 3
};
```

**Note:** `dc_east` and `dc_west` are only examples. Name DCs **to match your actual cluster topology** and environment replication policy; do not run this DDL in production as a default setup.

### Option A: writers concentrated in one DC

If the application permits competing LWT operations for the same slot only in `dc_east`, you can consider `LOCAL_SERIAL` (serial phase in that DC) and `LOCAL_QUORUM` (regular phase in that DC). Design failover carefully: **never shift writers to another DC and assume the same consensus scope**.

### Option B: competing writers in multiple DCs

If both DCs can receive `IF NOT EXISTS` for the same `slot_id` and the invariant must hold **globally**, independent `LOCAL_SERIAL` in each DC is not a safe default. Consider `SERIAL` per replication/topology or a **single-writer ownership** architecture per slot/tenant. The trade-off is cross-DC round trips and higher latency.

### Decision table

| Requirement | Suggested serial consistency | Additional conditions |
| --- | --- | --- |
| Single-DC cluster | `LOCAL_SERIAL` or `SERIAL` per policy/capabilities | Appropriate RF and regular CL |
| Multi-DC, **only one DC owns writers for each key** | Can use `LOCAL_SERIAL` | Must enforce ownership and safe failover |
| Multi-DC, writers may compete on the same key from multiple DCs | Prefer evaluating `SERIAL`/global consensus design | Test latency, topology, and failures |
| Want minimal latency at all costs while still demanding global CAS | No free option exists | Balance SLAs, consistency, and architecture |
| Normal reads/writes only, no `IF` | Do not use serial level instead of regular CL | Pick `ONE`/`LOCAL_QUORUM`/etc. per requirements |

**Do not arbitrarily mix `SERIAL` and `LOCAL_SERIAL` across writers enforcing the same invariant** without analyzing the full transaction history and Paxos scope. A system may run fine in normal times yet expose bugs during DC failover or concurrent requests.

## 12. Quorum math alone does not explain LWT

For regular operations, some models use `R + W > RF` to reason that read and write replica sets can intersect. However, LWT uses a **consensus protocol** to protect conditions rather than merely counting write acknowledgments.

Example:

```text
RF in one DC = 3
LOCAL_QUORUM = 2 replicas
LOCAL_SERIAL = serial/Paxos scope in the local DC
```

They are not the same:

- `LOCAL_QUORUM` is not the name of the Paxos phase.
- `LOCAL_SERIAL` is not another way of saying "read from two normal replicas."
- `SERIAL` is not a "regular consistency stronger than `ALL`."

Depending on goals, you can configure **regular `LOCAL_QUORUM`** and **serial `LOCAL_SERIAL`** on the **same** conditional statement. This is how the driver and Cassandra separate the two responsibilities.

## 13. Should SERIAL be used for SELECT?

CQL documentation describes **serial consistency** specifically in connection with LWT; in supported read paths, a `SELECT` at `SERIAL`/`LOCAL_SERIAL` can help resolve the state of an in-progress Paxos transaction before returning results.

However:

- This is **not a normal default read mode** for every API.
- Normal `SELECT` queries typically use regular consistency like `ONE`, `LOCAL_ONE`, `LOCAL_QUORUM`, or `QUORUM`.
- Driver APIs/versions determine how serial consistency is specified for reads; do not assume calling `setSerialConsistencyLevel` on just any query makes it a serial read.
- Serial reads can add cost/latency when resolving pending LWT state.

If you need to read back after an LWT to verify an outcome, specify the **read consistency level**, DC scope, and whether pending transactions must be resolved. Never use `SERIAL` system-wide as a "trick to always read the latest."

## 14. Spring Data Cassandra: how do Repository and Template differ?

Spring Data Cassandra provides:

- **Repository** for CRUD, query methods, and `@Query`.
- **`CassandraTemplate`** for entity mapping and operations via `Query`/`Update`/options.
- **`CqlOperations`/`CqlTemplate`** for CQL, bound arguments, and `RowMapper`/callbacks.
- **`CqlSession`** from the Java Driver for direct statement/response handling.

Some Spring Data APIs support conditional operations or consistency options, though the degree to which **serial consistency and LWT results** are surfaced can vary across versions.

### When to stay with Repository?

If a data path is just `findById`, `save`, or fixed queries needing no CAS, Repository is usually clear enough. A `@Query` containing `IF` **does not imply** every repository return type automatically represents the `[applied]` column and full response metadata accurately; verify the version contract.

### When to use CassandraTemplate?

When you need query builders/criteria, entity mapping, or per-operation options supported by Spring Data. For conditional statements, check:

1. Can both **regular CL** and **serial CL** be specified as intended?
2. Does the API clearly return **applied status**?
3. How are timeouts distinguished from conditional failures?
4. Are custom conversions, entity mapping, and query shape compatible?

If an essential capability is missing, a **custom DAO** built on `CqlSession` is a better choice than forcing `save(...)` to act as CAS.

### When to go straight to the Java Driver?

When you need **`setSerialConsistencyLevel`, `setConsistencyLevel`, and `[applied]` explicit in code**, or detailed Paxos exception/metadata handling. You can still reuse **the same Spring `CqlSession` bean** without creating a second connection pool.

## 15. Combined architecture: Repository for reads, Driver for CAS

A service can combine:

```text
ReservationService
    |
    +-- ReservationRepository
    |       findById(slotId)          -> key-based read
    |
    +-- SlotReservationGateway
            CqlSession.prepare(...)
            INSERT ... IF NOT EXISTS  -> CAS to reserve slot
            UPDATE ... IF state = ... -> CAS state transition
```

Benefits:

1. Unconditional CRUD/queries remain concise and maintainable.
2. CAS lives in a dedicated gateway with **explicit consistency, timeout, and retry policies**.
3. The service can clearly represent the three outcomes `APPLIED`/`NOT_APPLIED`/`UNKNOWN`.
4. Both reads and writes follow the `slot_id` partition key.
5. Controllers do not need direct driver APIs or manual serial consistency wiring.

**Warning:** this does not mean it is safe to use a normal repository `save` **to update the exact same row guarded by CAS**. If any writer omits `IF`, the invariant protected by LWT can break. **Every write path touching the same contention rule** must be governed consistently, including backfill jobs, admin tools, retry workers, and failover paths.

## 16. Avoid mixing conditional and unconditional writes

Suppose writer A uses:

```sql
UPDATE reservations_by_slot
SET state = 'CONFIRMED'
WHERE slot_id = ?
IF state = 'HELD';
```

Yet writer B uses:

```sql
UPDATE reservations_by_slot
SET state = 'CANCELLED'
WHERE slot_id = ?;
```

B does not participate in the CAS protocol for the state condition, so the update history **cannot be treated as fully serialized by LWT**. A single correct conditional write cannot force other writers to respect the invariant if they write directly without conditions.

Architectural measures:

- Model critical states as a **state machine** with valid transitions.
- Require **all state changes for a slot** to pass through the same conditionally checked gateway (when invariants demand it).
- Do not allow batch/admin jobs to bypass the gateway without invariant-preserving workflows.
- Verify idempotency for side effects outside Cassandra.
- Test concurrency within the same DC as well as failover/multi-DC scenarios where applicable.

**Mixed-write issues cannot be solved by raising regular CL to ALL.** An unconditional write remains unconditional.

## 17. How much data can LWT lock?

An LWT is not a **general-purpose distributed lock server** making every table in Cassandra atomic.

For example, given two tables serving two query shapes:

```text
reservations_by_slot        (partition key = slot_id)
reservations_by_customer    (partition key = customer_id)
```

If the application:

1. Runs LWT `INSERT ... IF NOT EXISTS` into `reservations_by_slot`.
2. Then performs a normal write into `reservations_by_customer`.

the two steps **do not automatically become a multi-table ACID transaction**. If step 2 fails, you need **retries, outbox/events, reconciliation, or compensation** so both tables eventually become business-consistent.

Likewise, an LWT on **slot A** does not automatically coordinate with an LWT on **slot B** if they are in different partitions. If an invariant requires "one booking cannot hold two slots simultaneously," design ownership/idempotency and business protocols at the appropriate scope rather than relying on a single-row CAS.

### Cassandra BATCH does not replace relational transactions

CQL `BATCH` primarily groups write mutations, with atomicity/semantic limits depending on partition scope and batch type. Never treat multi-partition `BATCH` as a cheap way to turn arbitrary `IF` conditions into global transactions. Identify the exact invariants and consensus boundaries required.

## 18. Serial consistency and latency/availability trade-offs

LWT is usually costlier than normal writes because it coordinates consensus. At low load, the overhead may be acceptable; at high load or across DCs, the cost becomes pronounced:

| Factor | Potential impact |
| --- | --- |
| `SERIAL` across multiple DCs | Can raise latency due to cross-DC consensus |
| `LOCAL_SERIAL` | Can lower cross-DC latency, but narrows guarantee scope |
| Hot partition | Many CAS ops contending on the same key raise contention and tail latency |
| Too many LWTs on every CRUD | Adds coordination overhead even where business logic needs no CAS |
| Slow/down replica | Paxos/regular phase may time out or fail response requirements |
| Unbounded retries | Amplifies load and contention; worsens p99 |
| Paxos state during failures | Client may not know for sure whether the operation finished |

Actual latency depends on more than serial consistency alone: request routing, RF, topology, node capacity, GC/compaction, network, concurrent request count, and contention rate on the same partition all play a role.

### Consistency – latency – availability trade-offs

Choosing `SERIAL`/`LOCAL_SERIAL` is an **architectural decision**. If too few eligible replicas exist to complete consensus, requests fail rather than ignoring the condition and writing anyway. That is part of distributed systems trade-offs, not a Spring Data bug.

If the product genuinely requires global uniqueness across multiple DCs, accept the corresponding cost/complexity or design **writer ownership by region/key**. No combination of consistency levels eliminates all latency and all failure modes.

## 19. LWT timeouts can leave an uncertain outcome

A common mistake is:

```java
try {
    boolean applied = gateway.tryReserve(slotId, bookingId, now);
    if (!applied) {
        return "ALREADY_HELD";
    }
    return "RESERVED";
} catch (RuntimeException ex) {
    // Never conclude with certainty that no write occurred!
    throw ex;
}
```

On timeout, the request may have reached replicas or even been applied while the client failed to receive the response. Therefore:

1. **Never** default to reporting `[applied] = false`.
2. **Never** trigger side effects like provisioning or refunds twice due to a retry.
3. Use a stable `booking_id`, read-after-timeout/reconciliation, and a state machine.
4. Enforce proper backoff policies, retry caps, and circuit breakers.
5. Distinguish timeout, unavailable, overload, and CQL/schema exceptions.

Some driver versions define specific exceptions for **CAS write timeouts/contention**. Before catching by exception class, check your exact Java Driver version. More important than class names is **classifying uncertain outcomes** and recovering according to business rules.

### Can retries be safe?

LWT clarifies conditional updates, yet does not guarantee all retries carry identical meaning. For instance, retrying the same `INSERT ... IF NOT EXISTS` after the first attempt actually applied will return `false`; that could mean **the very same booking owns the slot**, not another customer. To return an idempotent outcome, the application must compare the stored `booking_id` with the original intent.

## 20. Separating business conflicts from infrastructure errors

A clean DAO should represent outcomes explicitly:

```java
public enum ReservationOutcome {
    RESERVED,
    ALREADY_RESERVED,
    UNKNOWN_RECONCILE
}
```

Example mapping in the service:

```text
Driver response [applied]=true
    -> RESERVED

Driver response [applied]=false
    -> ALREADY_RESERVED (after checking owner/idempotency)

Uncertain timeout
    -> UNKNOWN_RECONCILE (read to verify or handle asynchronously)

Non-immediately-recoverable schema / permission / transport error
    -> ERROR per API policy
```

Choose appropriate HTTP semantics (for instance `201 Created` or `200 OK` for idempotent business success; `409 Conflict` when the slot belongs to another owner; `503`/retry advice for controlled outages). Exact HTTP codes depend on the API contract; never equate "driver threw no exception" with `[applied] = true`.

## 21. Managing consistency via configuration and per-statement

In a Spring Boot project, the driver/session can receive **default consistency** and **default serial consistency** via driver config or execution profiles. However, property names and Spring Boot binding support vary across Boot/Driver versions. Thus, the most minimal and explicit pattern is **per-statement**:

```java
BoundStatement lwt = prepared.bind(slotId, bookingId, now)
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);
```

When using an `ExecutionProfile`, verify that the profile actually applies to the statement and its serial level is not overridden elsewhere. Especially with Repository or `CassandraTemplate`, **do not assume every method inherits a specialized LWT profile** just because the project has a global config.

### Configuration checks

- Driver-level logs/metrics to confirm **regular CL** and **serial CL** actually attached to requests.
- Verify the driver's local DC matches topology; `LOCAL_*` depends on the local DC definition.
- Test competing-writer and failover scenarios.
- Check `[applied]` responses, not just HTTP status codes.
- Keep session ownership/closing with the Spring application context.

A misconfigured **default serial level** can silently affect all LWT paths without the application team noticing. Depending on criticality, an LWT gateway should set both values explicitly or use a dedicated, tested execution profile.

## 22. Monitoring and benchmarking LWT

Do not evaluate serial consistency solely by timing a single CQL statement in an idle environment.

| Metric group | What to track |
| --- | --- |
| Latency | p50/p95/p99 of LWT, separate from regular writes |
| Conditional outcome | Ratio of `[applied] = true` / `false` |
| Contention | Multiple CAS ops on the same `slot_id`, retries due to contention |
| Timeouts/unavailable | Paxos/regular-phase errors, count of uncertain outcomes |
| Replication/topology | RF, local DC, inter-DC latency, replica health |
| Request concurrency | In-flight, queueing, hot keys, backpressure |
| Network | Intra-DC/inter-DC RTT if using `SERIAL` |
| Storage | Tombstones, compaction, node CPU and I/O |
| Recovery | Requests requiring reconciliation after timeouts |

### How to benchmark fairly

1. Generate representative data and identify hot/cold partitions.
2. Compare **regular writes** and **LWT** on similar keys, remembering they have **different semantics**, not merely different overhead.
3. For LWT, test both **low contention** and **many writers on the same key**.
4. Compare `SERIAL` and `LOCAL_SERIAL` only when topology/writer models permit, explicitly noting their **different guarantee scopes**.
5. Hold regular CL, RF, payload size, concurrency, and network path constant when isolating the impact of serial CL.
6. Record conflict/unknown-outcome rates, not just successful throughput.

**Never conclude `LOCAL_SERIAL` is "better" than `SERIAL` just because of lower latency** if the invariant requires cross-DC consensus that local configuration cannot satisfy.

## 23. Common misconceptions

| Misconception | Reality |
| --- | --- |
| "`LOCAL_QUORUM` is enough to stop two guests from holding the same slot." | No. Quorum does not enforce `IF NOT EXISTS` or CAS. |
| "`SERIAL` is just a consistency level stronger than `ALL`." | False. Serial level is for Paxos/LWT, separate from regular CL. |
| "Setting `setSerialConsistencyLevel` on a normal UPDATE enables LWT." | False. Valid conditional syntax/operation is required. |
| "`LOCAL_SERIAL` and `LOCAL_QUORUM` are the same setting." | False. One governs the serial phase, the other the regular phase. |
| "`LOCAL_SERIAL` in every DC always protects global uniqueness." | Cannot be assumed; local consensus scope requires writer/ownership policies. |
| "`[applied] = false` means Cassandra hit a network error." | False. An unmet condition is a business outcome, not a transport failure. |
| "A timeout means the write definitely did not happen." | False. The outcome can be uncertain on the client side. |
| "`PreparedStatement` turns a statement into an LWT." | False. LWT comes from `IF`/CAS CQL. |
| "Every write to a row with LWT participates in Paxos." | False. Unconditional writes can bypass the invariant. |
| "LWT guarantees all tables commit together." | False. It is not a multi-partition/multi-table ACID transaction. |
| "Switching from Repository to Template fixes contention." | No. Contention stems from keys and workload, not the API. |
| "Seeing QUORUM means the app always reads an immutable snapshot." | No. A quorum read is not a snapshot/transaction. |

## 24. Lab exercise: proving the difference between regular and serial CL

Practice on a **test keyspace** properly configured for RF/topology. Never run LWT contention tests against production booking data.

### Step 1 — Create the table

```sql
CREATE TABLE IF NOT EXISTS reservations_by_slot (
    slot_id uuid PRIMARY KEY,
    booking_id uuid,
    state text,
    updated_at timestamp
);
```

### Step 2 — Regular write: two writers can both be accepted

Suppose two concurrent requests write the same `slot_id` using:

```sql
INSERT INTO reservations_by_slot (
    slot_id, booking_id, state, updated_at
) VALUES (?, ?, 'HELD', ?);
```

Observe that this is an upsert with no create-if-absent condition. There is no need to test non-deterministic races in production; use integration tests with two concurrent clients to analyze it.

### Step 3 — Use IF NOT EXISTS

Clear the test slot or create a new `slot_id`, then run two requests:

```sql
INSERT INTO reservations_by_slot (
    slot_id, booking_id, state, updated_at
) VALUES (?, ?, 'HELD', ?)
IF NOT EXISTS;
```

Both requests must use the **same slot ID** and **different booking IDs**. When execution succeeds and contention is handled within the same LWT scope, expect one request applied and the other not applied; which wins depends on execution order.

### Step 4 — Specify both consistency levels

```java
BoundStatement request = prepared.bind(slotId, bookingId, now)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);
```

Read `[applied]`. Confirm that `false` is a business conflict, not an exception. On a multi-DC cluster, **never run concurrent writes from two DCs at `LOCAL_SERIAL` and treat that as proof of global uniqueness**.

### Step 5 — Conditional state transition

```sql
UPDATE reservations_by_slot
SET state = 'CONFIRMED'
WHERE slot_id = ?
IF state = 'HELD';
```

Call it twice sequentially. If the first succeeds, the state is no longer `HELD`, so the second gets `[applied] = false` unless another writer changed the state in between.

### Step 6 — Simulate retry/timeout

In a controlled integration test, create a scenario where the client receives no final outcome (for example, an intentional client timeout), then read back by `slot_id` and compare against the stable `booking_id`. The goal is to implement **`UNKNOWN_RECONCILE`** handling rather than prematurely returning "failed" or issuing a new booking.

### Step 7 — Benchmark contention

Compare a group of requests contending on the **same slot** against requests using **distinct slot IDs**, keeping concurrency, RF, and consistency fixed. Measure p95/p99, conditional false rate, timeouts, and request throughput. The results highlight contention costs on a hot partition.

### Step 8 — Verify DC policy

In multi-DC environments, document **writer ownership**: does only one DC handle CAS for a given slot, or can multiple DCs write? Choose `LOCAL_SERIAL` or `SERIAL` accordingly and validate with appropriate failover/latency tests.

## 25. Self-check questions

**Question 1.** Do `LOCAL_QUORUM` and `LOCAL_SERIAL` serve the same function?

<details>
<summary>Suggested answer</summary>

No. `LOCAL_QUORUM` is regular consistency for reads/writes/apply phase; `LOCAL_SERIAL` is serial consistency for the Paxos/LWT phase within the local DC.
</details>

**Question 2.** Does raising an `UPDATE` from `ONE` to `ALL` automatically turn it into CAS?

<details>
<summary>Suggested answer</summary>

No. CAS requires a conditional `IF` operation and LWT. `ALL` only changes the replica response threshold for a regular operation; it does not atomically check the prior value.
</details>

**Question 3.** When do you choose `SERIAL` over `LOCAL_SERIAL`?

<details>
<summary>Suggested answer</summary>

When LWT consensus must span beyond a single DC, especially with competing writers across multiple DCs on the same key. `LOCAL_SERIAL` restricts scope locally and does not automatically protect global invariants.
</details>

**Question 4.** A conditional `UPDATE` returns `[applied] = false`. Is that a Cassandra error?

<details>
<summary>Suggested answer</summary>

No. It means the condition was not satisfied. The application handles the conflict/state change and may read the current state to decide what to do next.
</details>

**Question 5.** Does an LWT timeout guarantee nothing was executed on the server?

<details>
<summary>Suggested answer</summary>

No. The outcome can be uncertain for the client. You need an idempotency key, read verification/reconciliation, and bounded retries rather than equating timeout with `false`.
</details>

**Question 6.** Why might an `INSERT ... IF NOT EXISTS` keyed by `booking_id` fail to stop two bookings for the same slot?

<details>
<summary>Suggested answer</summary>

Because two booking IDs are two separate partitions; the condition checks existence only per booking ID and does not guard the shared slot invariant. Model the partition/consensus key by `slot_id` or design another ownership mechanism.
</details>

**Question 7.** Why should you avoid using regular repository `save` to change `state` when other workers use LWT to guard a state machine?

<details>
<summary>Suggested answer</summary>

Because regular writes do not participate in CAS condition checks and can break the invariant LWT protects. All relevant write paths must obey the state-transition policy.
</details>

**Question 8.** The LWT reserves the slot, yet writing to `reservations_by_customer` fails. Did both tables roll back?

<details>
<summary>Suggested answer</summary>

No. LWT does not turn two operations on two tables/partitions into a relational transaction. Retries, reconciliation, or compensation are needed to maintain query tables.
</details>

**Question 9.** Why must benchmarks of `SERIAL` and `LOCAL_SERIAL` explicitly specify topology and writer model?

<details>
<summary>Suggested answer</summary>

Because the two levels have **different guarantee scopes** in multi-DC setups. Comparing latency while ignoring global uniqueness/invariant requirements can lead to the wrong choice despite lower p99.
</details>

**Question 10.** Does `PreparedStatement` guarantee `[applied] = true`?

<details>
<summary>Suggested answer</summary>

No. A prepared statement only prepares CQL and supports parameter binding. Whether an LWT condition succeeds depends on actual data state and contention; you must read `[applied]`.
</details>

## 26. Key takeaways

- **Regular consistency** (`ONE`, `LOCAL_QUORUM`, `QUORUM`, ...) sets replica response thresholds for reads/writes; **serial consistency** (`SERIAL`/`LOCAL_SERIAL`) is for the Paxos/conditional transaction phase.
- **LWT originates from CQL `IF` clauses**, not from choosing a high quorum or calling `PreparedStatement`.
- An LWT can require **both regular CL and serial CL**. The Java Driver distinguishes `setConsistencyLevel` from `setSerialConsistencyLevel`.
- **`SERIAL` and `LOCAL_SERIAL` are not interchangeable in multi-DC**: local consensus stays in the local DC; global invariants must be designed with the proper writer/Paxos scope.
- **`[applied] = true`** means the condition was applied; **`false`** means conflict/unmet condition; **timeout** can leave the client with an uncertain outcome.
- **Quorum does not protect atomic read-modify-write.** When you need to compare old state and update, use LWT and a properly designed state machine.
- **Do not arbitrarily mix regular writes and conditional writes on the same invariant**; admin, job, and failover paths must follow the same policy.
- **LWT does not provide multi-partition/multi-table ACID transactions**; denormalized tables require separate synchronization and reconciliation mechanisms.
- **Latency, contention, and availability** are real trade-offs. Measure p95/p99, applied/failed ratios, timeouts, hot partitions, and cross-DC latency before deciding.
- Repository, `CassandraTemplate`, and `CqlSession` are just API layers. **Your data model and Cassandra's semantics** determine whether consistency guarantees align with business needs.

### References

- [Apache Cassandra – CQL consistency levels](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/consistency.html)
- [Apache Cassandra – Lightweight transactions](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
- [Apache Cassandra – Distributed architecture and transactions](https://cassandra.apache.org/doc/stable/cassandra/architecture/overview.html)
- [Apache Cassandra Java Driver – Consistency levels](https://apache.github.io/cassandra-java-driver/4.18.0/core/consistency/)
- [Apache Cassandra Java Driver – Prepared statements](https://apache.github.io/cassandra-java-driver/4.18.0/core/statements/prepared/)
- [Spring Data for Apache Cassandra – CqlTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html)
- [Spring Data for Apache Cassandra – CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Data for Apache Cassandra – Repository query methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html)
