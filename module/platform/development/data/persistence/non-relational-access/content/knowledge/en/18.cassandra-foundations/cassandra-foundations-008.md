# Write Timestamps, Per-Column Updates, and Conflict Resolution Policies

## Learning Objectives

After this lesson, you will be able to:

- Distinguish Cassandra's **write timestamp** used for replica reconciliation from `timestamp`-typed columns, business event times, and when the Java app receives an ACK.
- Explain **cell-level last-write-wins (LWW)**, where a single row can merge values from multiple separate writes.
- Use CQL `INSERT`, `UPDATE`, `DELETE`, `USING TIMESTAMP`, `USING TTL`, and `WRITETIME()` to observe how per-column updates apply.
- Recognize **upserts**, tombstones, TTL-expired data, clock skew, future timestamps, equal-timestamp tie-breaking, and stale-data resurrection risks.
- Understand why LWW does not enforce business invariants, and use **lightweight transactions (LWT)** with `IF` for compare-and-set under contention.
- Write Java using **Apache Cassandra Java Driver 4** with prepared statements, consistency levels, conditional updates, and result classification (applied / not applied / unknown).
- Design timestamp policies for device data, out-of-order events, per-field edits, and tests covering concurrency and distributed failures.

## 1. Why Is "Last Write Wins" So Easy to Misunderstand?

The **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module explores how Java applications access MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). This lesson belongs to the **Cassandra Foundations** chapter and focuses on how Cassandra reconciles data when multiple clients or replicas write concurrently to the same partition/row.

Suppose two APIs run:

~~~text
10:00:00.100  Java A sends status = MAINTENANCE
10:00:00.110  Java B sends status = ACTIVE
10:00:00.120  Java B receives ACK
10:00:00.130  Java A receives ACK
~~~

Does `MAINTENANCE` win because Java A received its ACK later? **You cannot conclude that.**

Cassandra compares values and tombstones by the **storage-level mutation timestamp**. That timestamp may be generated at the coordinator/client per configuration or supplied via `USING TIMESTAMP`. It **does not necessarily match** when Java called the method, when a replica applied the mutation, or the ACK arrival order.

A second misconception:

~~~text
Java A UPDATE status = MAINTENANCE
Java B UPDATE firmware = 2.4.1
~~~

Cassandra does not blindly pick **all of A's row** or **all of B's row**. For regular scalar columns, each column carries its own write timestamp. The resulting row can keep **status from A** and **firmware from B**.

> **Main idea:** Cassandra aims to converge replicas using timestamp-based mutation reconciliation, but it does not automatically know "which operation is valid business-wise" or "which state fields must move together."

### 1.1. Data Context: IoT Devices

Consider a device state table:

~~~sql
CREATE TABLE device_state_by_id (
    tenant_id text,
    device_id text,
    status text,
    firmware text,
    last_seen_at timestamp,
    reading_count bigint,
    version bigint,
    PRIMARY KEY ((tenant_id, device_id))
);
~~~

Each row belongs to one `(tenant_id, device_id)` partition in this illustrative design. This is an ID-based read/write table, not a design for arbitrary queries like "all ACTIVE devices"; reverse lookups need query-specific tables or suitable indexes.

Sample state:

~~~text
tenant_id      = factory-a
device_id      = pump-07
status         = ACTIVE
firmware       = 2.4.0
last_seen_at   = 2026-11-29T08:00:00Z
reading_count  = 123
version        = 7
~~~

`version` is an **application-managed business column**, not Cassandra's internal write timestamp. It protects against contention only when paired with conditional CAS checks—incrementing the number alone does not make the database validate it.

### 1.2. Three Questions to Separate

| Question | Mechanism involved | What NOT to infer from |
| --- | --- | --- |
| What is a cell's final value across replicas? | Write timestamps, tombstones, replica reconciliation | Java ACK arrival order |
| Can one attribute be updated while keeping others intact? | CQL partial-column `UPDATE` | Assuming the whole row is replaced |
| Who is allowed to transition state under concurrent edits? | `IF`/LWT, version, state machine, authorization | LWW alone |

A sound distributed system answers all three rather than picking one tool and expecting it to solve everything.

## 2. What Is a Write Timestamp in Cassandra?

### 2.1. Mutation Timestamp, Not a Business Time Column

For scalar cells, Cassandra stores each value alongside a **write timestamp** for reconciliation. A single row might hold:

~~~text
Cell                Value           Write timestamp (microseconds)
status              ACTIVE          1795939200000000
firmware            2.4.0           1795939199000000
reading_count       123             1795939198000000
~~~

All belong to the same row yet carry different write timestamps. When reading, Cassandra may merge data across memtables, SSTables, and/or replicas; there is no single "row-wide write timestamp."

These numbers are illustrative. `WRITETIME(column)` returns the write timestamp **in microseconds** for supported columns. It is neither Unix milliseconds nor a business version.

### 2.2. CQL `timestamp` Columns Differ from `USING TIMESTAMP`

~~~sql
UPDATE device_state_by_id
SET last_seen_at = '2026-11-29T08:01:00Z'
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

`last_seen_at` is a **business data value** of CQL type `timestamp`, typically millisecond precision. It records when the system logged a heartbeat; it **does not dictate which mutation wins**.

By contrast:

~~~sql
UPDATE device_state_by_id
USING TIMESTAMP 1795939260000000
SET status = 'ACTIVE'
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

`USING TIMESTAMP` sets the **mutation's write timestamp** in **microseconds since the Unix epoch**. It governs how competing values reconcile. Using the wrong unit (milliseconds instead of microseconds) puts the record wildly far from the intended timeline.

### 2.3. Who Generates the Write Timestamp?

In practice, Cassandra and the Java Driver support different timestamp assignment paths depending on version and configuration:

- A **client/driver timestamp generator** creates the statement timestamp.
- The **coordinator** assigns one when none is provided via the client path.
- CQL `USING TIMESTAMP` sets it explicitly on supported statements.

Therefore, **never assume all timestamps originate from the coordinator's clock**. Inspect your driver's timestamp generator configuration, Cassandra settings, and how statements execute.

In Java Driver 4, timestamp generators generally try to stay monotonic per generator instance; that **does not turn multiple JVMs into a global clock** or establish business ordering across producers.

### 2.4. "Last-Write-Wins" Means Higher Timestamp, Not "Last Request"

~~~text
T1 = 300 microseconds: status = MAINTENANCE
T2 = 250 microseconds: status = ACTIVE

Mutation T2 arrives at the replica AFTER T1.
The final state remains MAINTENANCE,
because timestamp 300 > 250.
~~~

A mutation arriving later in wall-clock network time can be ignored if its timestamp is **lower than the existing timestamp** on that cell.

This policy lets replicas converge without requiring requests to arrive in identical physical order. Its downside is that bad timestamps—from skewed clocks or untrusted producers—can decide the winner in **business-incorrect ways**.

## 3. Cell-Level Reconciliation Model

### 3.1. Two Columns Can Update Independently

Suppose:

~~~text
Initially:
  status   = ACTIVE        (timestamp 100)
  firmware = 2.4.0         (timestamp 100)
~~~

Two mutations:

~~~sql
UPDATE device_state_by_id
USING TIMESTAMP 110
SET status = 'MAINTENANCE'
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';

UPDATE device_state_by_id
USING TIMESTAMP 120
SET firmware = '2.4.1'
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

Merged state:

~~~text
status   = MAINTENANCE    (timestamp 110)
firmware = 2.4.1          (timestamp 120)
~~~

**Two distinct cells do not conflict** merely because they share a row. This is a major advantage when systems write independent fields.

However, Cassandra **does not enforce** that `status` and `firmware` belong to one coherent overall version. If a use case requires `(status, firmware, approvedBy)` to change strictly together, independent column updates cannot protect that invariant.

### 3.2. Two Mutations to the Same Column

~~~text
Replica A receives: status = ACTIVE       @ timestamp 250
Replica B receives: status = MAINTENANCE  @ timestamp 300
Replica C holds:    status = ACTIVE       @ timestamp 200
~~~

When Cassandra reads and reconciles data, the mutation at timestamp 300 prevails over older values of the same cell (assuming no newer tombstone or higher-timestamp mutation exists).

~~~text
Logical flow:

Client X -- status=ACTIVE @250 ------> Replica A
Client Y -- status=MAINTENANCE @300 -> Replica B
                                       |
Read/reconciliation ---- compare write timestamps
                                       |
                              status=MAINTENANCE @300
~~~

This does not mean every replica **instantly** holds the newest version upon client ACK. Consistency level, load, network faults, read reconciliation, and repairs still govern what each read observes.

### 3.3. Equal Timestamps Do Not Mean "No Conflict"

Two writers can write **the exact same timestamp** to the same cell with different values:

~~~text
status = ACTIVE       @ timestamp 500
status = MAINTENANCE  @ timestamp 500
~~~

Cassandra applies **deterministic** tie-breaking rules on equal timestamps, considering mutation kind (e.g., tombstones) and value per internal rules. Still, **never rely on tie-breaking to pick a business winner**. Equal-timestamp tie-breaking never expresses "authorized later" or "approved first."

How to reduce risk:

1. Avoid intentionally assigning identical write timestamps to competing records.
2. Do not multiply `System.currentTimeMillis()` by 1,000 across dozens of JVMs without accounting for collisions and clock skew.
3. For critical invariants, use versions/conditional updates or an authoritative coordinator.
4. When auditing who won matters, store explicit operation IDs and business states.

### 3.4. A Row Is Not a Transactional Snapshot of Concurrent Writers

Example:

~~~text
Writer A:
  status=PAID     @ T=200
  invoice=INV-1   @ T=200

Writer B:
  status=CANCELLED @ T=300
  invoice=INV-2    @ T=100
~~~

Cell-level reconciliation can yield:

~~~text
status=CANCELLED (T=300)
invoice=INV-1   (T=200)
~~~

The result **matches neither A's nor B's complete payload**. This is not storage corruption; it is the direct consequence of cell-level timestamps. If two fields must move together under an invariant, design CAS/transactions or bundle them into one immutable composite value written together while weighing costs.

## 4. CQL Practice: Observing `WRITETIME()`

### 4.1. Preparing the Test Environment

Examples here assume `device_state_by_id` from Section 1 exists in a **test keyspace**. Never run `TRUNCATE`, alter replica settings, or delete data in production.

To make illustrations deterministic, use **explicit, increasing timestamps** on statements targeting the same row:

~~~sql
INSERT INTO device_state_by_id (
    tenant_id, device_id, status, firmware, version
)
VALUES (
    'factory-a', 'lab-pump-07', 'ACTIVE', '2.4.0', 1
)
USING TIMESTAMP 1000000;
~~~

In isolated tests, ensure no other writer touches the same row with a higher timestamp. If the row already exists from a prior run with a higher timestamp, smaller demo timestamps **will not win**. Use a fresh ID per run or clean up an isolated namespace consistently.

### 4.2. Writing One Column with a Newer Timestamp

~~~sql
UPDATE device_state_by_id
USING TIMESTAMP 2000000
SET status = 'MAINTENANCE'
WHERE tenant_id = 'factory-a'
  AND device_id = 'lab-pump-07';
~~~

Inspect:

~~~sql
SELECT
    status,
    firmware,
    WRITETIME(status) AS status_write_us,
    WRITETIME(firmware) AS firmware_write_us
FROM device_state_by_id
WHERE tenant_id = 'factory-a'
  AND device_id = 'lab-pump-07';
~~~

Expected:

| Column | Value | `WRITETIME` |
| --- | --- | --- |
| `status` | `MAINTENANCE` | `2000000` |
| `firmware` | `2.4.0` | `1000000` |

`WRITETIME` helps **inspect actual storage timestamps** on supported scalar cells. It is not a mutation history table: older values shadowed by newer mutations do not appear as an audit log.

### 4.3. Arriving Later with an Older Timestamp

~~~sql
UPDATE device_state_by_id
USING TIMESTAMP 1500000
SET status = 'ACTIVE'
WHERE tenant_id = 'factory-a'
  AND device_id = 'lab-pump-07';
~~~

Expected on re-read:

~~~text
status          = MAINTENANCE
status_write_us = 2000000
~~~

The `UPDATE` statement may acknowledge success, yet **that does not mean `ACTIVE` becomes the visible final value**. An older-timestamp mutation never beats a cell holding a higher timestamp.

### 4.4. Updating Another Column with Its Own Timestamp

~~~sql
UPDATE device_state_by_id
USING TIMESTAMP 2500000
SET firmware = '2.4.1'
WHERE tenant_id = 'factory-a'
  AND device_id = 'lab-pump-07';
~~~

Now:

~~~text
status             = MAINTENANCE @ 2000000
firmware           = 2.4.1        @ 2500000
~~~

The sequence here is purely pedagogical; in distributed deployments, reading at weak consistency from a lagging replica can temporarily expose stale state. Verify convergence via appropriate read consistency and repairs for your real topology rather than trusting one read.

## 5. `UPDATE` in Cassandra Is Column-Scoped and Upsert-Based

### 5.1. Only Columns in SET Are Mutated

~~~sql
UPDATE device_state_by_id
SET firmware = '2.4.2'
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

This statement updates `firmware`; it **does not null out `status`**, rewrite `last_seen_at`, or touch other columns omitted from the mutation.

Contrast this with a read–modify–write pattern common in some ORMs:

~~~text
Mongo/ORM-style anti-pattern:
  read entire object
  modify one field in Java
  replace entire object from stale snapshot

Cassandra partial update:
  UPDATE ... SET firmware = ? WHERE partition_key = ?
  updates only the target cell
~~~

Still, **two writers editing the same column still race**, and LWW may not satisfy business requirements.

### 5.2. `UPDATE` Does Not Require the Row to Exist Already

In Cassandra, regular `UPDATE` usually behaves as an **upsert**: if the matching row/partition does not yet exist, the mutation can create a new row containing only the written columns.

~~~sql
UPDATE device_state_by_id
SET status = 'ACTIVE'
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-new';
~~~

Querying by key afterward shows:

~~~text
device_id = pump-new
status    = ACTIVE
firmware  = null / absent
version   = null / absent
~~~

Thus, a successful `UPDATE` **does not prove the device existed beforehand**. If business rules forbid modifying non-existent entities, use conditional checks (`IF EXISTS`, `IF version = ?`) or another controlled validation path.

### 5.3. `INSERT` Is Also Key-Based Upsert

~~~sql
INSERT INTO device_state_by_id (
    tenant_id, device_id, status
)
VALUES ('factory-a', 'pump-07', 'MAINTENANCE');
~~~

A regular `INSERT` **does not require the key to be absent**: it writes/updates the specified cells. To enforce "create only if absent," consider:

~~~sql
INSERT INTO device_state_by_id (
    tenant_id, device_id, status, version
)
VALUES ('factory-a', 'pump-08', 'ACTIVE', 1)
IF NOT EXISTS;
~~~

`IF NOT EXISTS` uses conditional/LWT execution with higher cost than regular writes. It cannot be replaced by `SELECT` followed by `INSERT` under concurrent writers.

### 5.4. Primary Keys Cannot Be Updated Like Regular Fields

With:

~~~sql
PRIMARY KEY ((tenant_id, device_id))
~~~

`tenant_id` and `device_id` define partition identity. You cannot run `UPDATE ... SET device_id = 'new-id'` like a regular attribute. Changing a key requires creating a row under the new key, copying data, and deleting the old key—**with no automatic multi-partition transaction guarantee**.

Every mutation must specify the table's partition/clustering keys; Cassandra is not optimized for arbitrary search-predicate updates like many RDBMSs.

### 5.5. Two Updates to One Column Can Overwrite Intent

Inventory example:

~~~text
quantity = 10

Client A reads 10, computes 9.
Client B reads 10, computes 9.
A UPDATEs quantity=9.
B UPDATEs quantity=9.

Result is 9, though two orders were processed.
~~~

This is a **business-level lost update**. Timestamp LWW picks one mutation without turning read–modify–write into atomic subtraction.

Mitigations:

- Use LWT/CAS on a value and version when contention rates allow.
- Use an **idempotent event/ledger model** to aggregate changes when auditing is needed.
- Use a separate **counter** table when semantics only need increment/decrement and counter caveats are acceptable.
- Move critical invariants to a store suited for serializable/transactional updates if Cassandra cannot meet load/functional needs.

Never mix regular `UPDATE quantity = newValue` with counter mutations expecting identical semantics.

## 6. Nulls, Tombstones, and Timestamped Deletes

### 6.1. `SET column = null` Is a Deletion, Not "Skip Field"

~~~sql
UPDATE device_state_by_id
SET firmware = null
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

In Cassandra's model, assigning `null` to a non-key column normally means **deleting the value / creating a tombstone** for that column—not "leave firmware alone."

This is a dangerous trap when Java receives a partial DTO:

~~~json
{
  "status": "MAINTENANCE",
  "firmware": null
}
~~~

`firmware: null` at the HTTP layer can mean several things:

1. The user **wants to clear firmware**.
2. The user **omitted firmware** in PATCH, and the deserializer set it to `null`.
3. A mapper failed to load firmware from the database.

The application must distinguish **absent** from **explicit null** before binding CQL. Binding `null` thinking it means "no change" silently deletes data.

### 6.2. Driver: `unset` vs. `setToNull`

With Apache Cassandra Java Driver 4 and a prepared statement:

~~~java
// Illustrative example for a statement binding both status and firmware.
var update = session.prepare("""
    UPDATE device_state_by_id
    SET status = ?, firmware = ?
    WHERE tenant_id = ? AND device_id = ?
    """);

var statement = update.bind()
        .setString(0, "MAINTENANCE")
        .unset(1)                    // Do NOT mutate firmware.
        .setString(2, "factory-a")
        .setString(3, "pump-07");

session.execute(statement);
~~~

Swapping `.unset(1)` for `.setToNull(1)` **deletes** the `firmware` column per CQL. `UNSET` support depends on native protocol/driver version; verify on your real setup.

For PATCH APIs, design input types separating **absent field**, **explicit null**, and **present value**. Never infer delete vs. keep from `String firmware == null`.

### 6.3. `DELETE` Creates a Tombstone

~~~sql
DELETE firmware
FROM device_state_by_id
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

A tombstone records that the previous value was deleted, preventing a lagging replica from resurrecting old data on recovery.

A row delete:

~~~sql
DELETE FROM device_state_by_id
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

has a broader scope than deleting `firmware` alone; it marks cells of the row deleted under tombstone semantics while ensuring future mutations with proper timestamps reconcile cleanly. Hard deletion in CQL **does not immediately scrub old bytes across every SSTable, replica, and backup**.

### 6.4. Tombstones Competing Against Stale Writes

~~~text
status=ACTIVE @ T=100
DELETE status @ T=200
status=ACTIVE @ T=150 reaches replica after delete
~~~

Under proper timestamps, the tombstone @200 **shadows the older value @150**. Late network arrival of @150 does not undo the deletion.

However, if a writer with a **future-skewed clock** writes `status=ACTIVE @ T=300`, it can beat the tombstone @200 even though business-wise it was older. That is why clock/timestamp policies tie directly to deletion safety and security.

### 6.5. Equal Timestamps and Tombstones

When a tombstone and a live value share the exact same timestamp, Cassandra follows internal precedence rules for deterministic reconciliation; never intentionally send deletes and recreates at identical timestamps to "see which wins." If business rules permit delete-and-recreate on the same ID, use **generations/epochs** or monotonically increasing versions alongside proper tombstone retention.

Never treat `DELETE` as proof no copies remain in backups. Snapshots and external stores (Redis, Neo4j, search) follow separate lifecycles.

### 6.6. Tombstone Retention, Compaction, and Repair

Tombstones normally become eligible for physical cleanup only after retention/compaction conditions are met. `gc_grace_seconds` is a key parameter in traditional Cassandra designs:

- Reaching grace **does not mean tombstones vanish on schedule**.
- Clusters need repair cadences ensuring lagging replicas receive deletions before markers are dropped.
- A long-offline replica may still hold stale live data.
- Dropping tombstones prematurely relative to repair/restore cycles risks **zombie data** under certain conditions.
- Different Cassandra versions and compaction strategies have optimizations and nuances; never zero out grace just to cut tombstones without evaluating topology and workload.

Holding tombstones too long also has costs: high tombstone scans, compaction load, disk usage, and warnings. Balance **deletion safety** against **performance** rather than blindly minimizing one value.

## 7. TTL: Each Column Can Have a Different Lifecycle

### 7.1. `USING TTL` on Update

~~~sql
UPDATE device_state_by_id
USING TTL 3600
SET last_seen_at = '2026-11-29T08:30:00Z'
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

TTL `3600` sets **3,600 seconds** per Cassandra write-time semantics. Once expired, the value stops appearing live and turns into a tombstone for later cleanup.

An `UPDATE` writing only `last_seen_at` with TTL **does not automatically attach TTL to pre-existing `status`, `firmware`, and `version` columns**.

### 7.2. Reading `TTL` and `WRITETIME`

~~~sql
SELECT
    last_seen_at,
    TTL(last_seen_at) AS seconds_remaining,
    WRITETIME(last_seen_at) AS last_seen_write_us,
    status,
    WRITETIME(status) AS status_write_us
FROM device_state_by_id
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

Sample output:

~~~text
last_seen_at        = 2026-11-29T08:30:00Z
seconds_remaining   = 3100
last_seen_write_us  = 1795941000000000
status              = ACTIVE
status_write_us     = 1795939200000000
~~~

`TTL(column)` returns remaining seconds for eligible columns—not an absolute expiration timestamp. It returns `null` when no TTL is set or the cell is absent per query semantics.

`WRITETIME(column)` does not return expiration time. On schemas with collections, frozen values, counters, or primary-key components, `TTL`/`WRITETIME` usage has **column-type and version restrictions**; examples here use regular scalar columns.

### 7.3. Updating One Column Can Change Its TTL

~~~text
status: written at A, no TTL
last_seen_at: written at B, 1-hour TTL

Next update to last_seen_at with 2-hour TTL
=> new last_seen_at value carries the new TTL.
~~~

Never run a single `UPDATE` with `USING TTL` touching both `status` and `last_seen_at` if only the heartbeat should expire while operational status must persist.

### 7.4. Explicit Timestamps and TTL Serve Different Purposes

`USING TIMESTAMP` controls **conflict winner precedence**. `USING TTL` controls **written value lifetime**. Both can appear together per CQL syntax:

~~~sql
UPDATE device_state_by_id
USING TTL 600 AND TIMESTAMP 1795941000000000
SET last_seen_at = '2026-11-29T08:30:00Z'
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

Never assign far-past or far-future event timestamps expecting TTL to "expire accurately relative to event time" without understanding how Cassandra computes expiration, `localDeletionTime`, and replication. For event replays/backfills, design **dedicated timestamp and retention policies**.

### 7.5. TTL Expiration Does Not Mean Instant Erasure Everywhere

- Replicas may be at different states of progress.
- SSTables may still contain physical cells/tombstones.
- Backups may retain bytes per backup retention.
- Another live column keeps the row readable.

**Data lifecycle** and **read visibility** must be evaluated alongside consistency levels and retention, not just a single column's TTL.

## 8. Clock Skew, Future Timestamps, and Timestamp Assignment Policies

### 8.1. Clock Skew Can Break Business Ordering

~~~text
Node/Client A accurate clock:    T=1,000,000
Node/Client B 1 hour fast:       T=4,600,000

B writes status=ACTIVE @ 4,600,000
A later writes status=DISABLED @ 1,000,100
~~~

On the same cell without special guards, future-timestamped `ACTIVE` can **shadow `DISABLED` for a full hour**, even though `DISABLED` occurred later in business order.

Risk increases when:

- Multiple JVMs generate timestamps from unsynchronized local clocks.
- The system uses raw timestamps from untrusted edge devices.
- Historical backfills inject `USING TIMESTAMP` without clear rules.
- App and driver use mismatched timestamp generators.
- Failover hits a node with skewed clock.

### 8.2. Do Not Blindly Use Device Timestamps as Write Timestamps

Suppose a device sends a heartbeat:

~~~json
{
  "deviceId": "pump-07",
  "observedAt": "2026-11-29T08:30:00Z",
  "temperature": 41.2
}
~~~

`observedAt` is device **event time**. It may be untrusted, delayed, replayed, or from a drifting clock. If the app passes it as Cassandra's write timestamp for `status`:

- Delayed events with small timestamps cannot update current state—which may or may not be intended.
- Bad **future timestamps** can lock out valid later updates.
- Two events matching to millisecond precision create cell collisions.

Explicitly define the ordering source: server ingest sequence, domain version, event ID, `observedAt`, or a controlled write timestamp. Each answers a different question.

### 8.3. What Constraints Should a Timestamp Policy Enforce?

| Constraint | Reason |
| --- | --- |
| Never blindly trust user-supplied timestamps | Prevents future mutations from dominating |
| Synchronize NTP / monitor clock drift | Cuts producer timestamp skew |
| Single clear rule for client-generated timestamps | Avoids mixing incompatible sources |
| Enforce max future/past timestamp skew bounds | Detects anomalous inputs |
| Carry operation IDs and business versions for causal order | Timestamps alone cannot establish business winners |
| Separate event time from write time | Avoids mixing device time with reconciliation |
| Test reordering and replay | Ensures backfills do not overwrite current state |
| Track metrics for high stale-write or skew rates | Catches stuck data early |

When an application must preserve **every event's history**, never use one `latest_temperature` cell as the sole record. Use an appropriately keyed event table with idempotency and retention; an LWW cell is **aggregated state**, not an audit log.

### 8.4. Timestamp Generators Solve Only Part of the Problem

Drivers can reduce intra-process collisions via monotonic generators. Still:

~~~text
JVM A: t1, t2, t3
JVM B: t1, t2, t3
~~~

There is no global guarantee that A's `t3` exceeds B's `t1` in business order. If a command sequence like "order version 7 -> 8 -> 9" must hold, guard it with business versions/CAS rather than wall-clock timestamps.

## 9. Consistency Levels, Reconciliation, and Stale Reads

### 9.1. Not Every ACK Means Every Replica Received the Mutation

Suppose replication factor is 3:

~~~text
Replica A: status=MAINTENANCE @ T=200
Replica B: status=MAINTENANCE @ T=200
Replica C: status=ACTIVE      @ T=100
~~~

A quorum-acked write can return while one replica still holds stale data. A weak-consistency read routed to that lagging replica can return `ACTIVE`. Once replicas catch up or repair runs, copies converge per reconciliation rules.

| Mechanism | Solves | Does NOT solve on its own |
| --- | --- | --- |
| Write consistency `ONE`/`LOCAL_QUORUM` | Replica ACK scope on writes | Immediate visibility on all replicas |
| Read consistency `ONE`/`LOCAL_QUORUM` | Replica response scope on reads | Domain invariants / serializable counters |
| Timestamp LWW | Resolves conflicting cell mutations | Proper business ordering |
| Read reconciliation / repair | Helps replicas converge | Cross-datastore transactions |
| LWT / conditional updates | Coordinates conditions within a suitable partition | Arbitrary multi-store / multi-partition ACID transactions |
| Java idempotency / outbox | Prevents duplicate application & syncs read models | Automatically fixing clock skew without design |

### 9.2. `R + W > RF` Has Practical Limits

With quorum replication, the intuition:

\[
R + W > RF
\]

shows that read and write replica sets overlap **when computed over the same scope**. Yet overlap **does not guarantee linearizability** across arbitrary concurrent reads and writes.

Check:

- Same partition and same datacenter/topology?
- Clock skew or explicit timestamps?
- Multiple concurrent writers?
- Deletions/tombstones fully propagated?
- Exact consistency mode and Cassandra version?

Never cite this formula as proof that regular quantity `UPDATE`s cannot suffer lost updates. It addresses replica overlap; **conditional logic remains separate**.

### 9.3. External Stores Do Not Share Cassandra's Consistency Level

If status is written to Cassandra and a worker syncs it to a Redis cache or Neo4j graph, `LOCAL_QUORUM` in Cassandra **does not guarantee** those read models have observed the update yet.

When reading across stores:

~~~text
Cassandra state version=8
Redis cache          version=7
Neo4j projection     version=7
~~~

rely on **versions/watermarks, invalidation, outbox/CDC, and business reconciliation**. Never mistake a cache miss or stale projection for "record does not exist in Cassandra."

## 10. When LWW Is Not Enough: Lightweight Transactions and CAS

### 10.1. Version Conflict Example

Source state:

~~~text
status  = ACTIVE
version = 7
~~~

Two Java clients both want to update from version 7. With a regular `UPDATE`:

~~~sql
UPDATE device_state_by_id
SET status = 'MAINTENANCE', version = 8
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

both clients can write; timestamps pick a winner, yet **there is no atomic check that version was still 7 at write time**.

### 10.2. `IF version = ?` Provides CAS Conditions

~~~sql
UPDATE device_state_by_id
SET status = 'MAINTENANCE', version = 8
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07'
IF version = 7;
~~~

This is a **lightweight transaction (LWT)**; Cassandra uses consensus for conditional statements within supported scopes. Given two competing updates based on version 7:

~~~text
A: IF version=7 -> applied=true  -> version=8
B: IF version=7 -> applied=false -> version remains=8
~~~

Which request wins depends on execution; the application must never assume the first-sent HTTP call always wins. `IF` **attaches the business condition directly to the mutation** rather than doing `SELECT` then `UPDATE`.

### 10.3. Do Not Arbitrarily Combine Explicit `USING TIMESTAMP` with LWT

In standard CQL conditional writes, Cassandra **does not allow arbitrary custom write timestamps the way regular UPDATE does**. Never design `UPDATE ... USING TIMESTAMP ? ... IF ...` expecting it to work across Cassandra versions. LWT uses its own ordering/consensus protocol to evaluate conditions.

When a use case demands **strict business ordering**, use LWT and version contracts rather than trying to "stamp huge timestamps" to force LWW wins.

### 10.4. `[applied] = false` Is Not a Timeout

~~~sql
INSERT INTO device_state_by_id (
    tenant_id, device_id, status, version
)
VALUES ('factory-a', 'pump-08', 'ACTIVE', 1)
IF NOT EXISTS;
~~~

LWT normally returns a row with an `[applied]` indicator:

| Outcome | Meaning |
| --- | --- |
| `[applied]=true` | Condition met, mutation applied per LWT semantics |
| `[applied]=false` | Condition unmet; may need to inspect current version |
| Driver timeout / unavailable | **No proof** whether condition won or not; classify and reconcile |

If a timeout occurs after sending the request, the mutation may have committed while the response dropped. Blindly retrying a non-idempotent command or minting a new ID can double effects. LWT conditions/versions help, yet do not replace **operation IDs/idempotency** to identify which request succeeded.

### 10.5. LWT Cost and Scope

LWT requires more round trips and coordination than regular writes, raising latency and cutting throughput under high contention. It fits:

- Business keys created once.
- Versioned state transitions within a partition.
- Single-key `IF EXISTS` / `IF NOT EXISTS` guards.
- Invariants expressible and enforceable inside a single partition.

Never use LWT for high-rate heartbeats/telemetry when controlled LWW cell updates suffice. Nor is LWT an ACID transaction spanning multiple partitions, Redis, and Neo4j.

## 11. Collections, Counters, and Non-Scalar Cases

### 11.1. `list`, `set`, and `map` Collections

In Cassandra, **non-frozen collection** updates carry element/entry-level mutation semantics; appending, removing, or replacing an entire collection does not always behave like a single scalar cell. **Frozen collections** behave as single values in many contexts.

Map example:

~~~sql
CREATE TABLE device_attributes_by_id (
    tenant_id text,
    device_id text,
    attributes map<text, text>,
    PRIMARY KEY ((tenant_id, device_id))
);
~~~

Updating one entry:

~~~sql
UPDATE device_attributes_by_id
SET attributes['firmware'] = '2.4.1'
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

Never assume `WRITETIME(attributes)` shares identical semantics with scalar `WRITETIME(status)` across all Cassandra versions. With non-frozen collections, timestamp metadata operates per element, and some functions do not apply as on scalars.

### 11.2. Avoid List Append When Strong Idempotency Is Needed

~~~sql
UPDATE device_attributes_by_id
SET attributes['status'] = 'ACTIVE'
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

Keyed map entries differ from positional list appends. With Cassandra lists, append/prepend operations carry special costs and semantics and should not be used as an exactly-once event log where retries produce duplicates. For event histories, an event table keyed by event ID/partition with proper idempotency is much clearer.

### 11.3. Counters Are Not Ordinary `bigint` Increments

A regular `bigint` column:

~~~sql
UPDATE device_state_by_id
SET reading_count = 124
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

does not protect two writers incrementing from 123 to 124. Cassandra has a dedicated **counter column**:

~~~sql
CREATE TABLE device_reading_counters (
    tenant_id text,
    device_id text,
    count counter,
    PRIMARY KEY ((tenant_id, device_id))
);

UPDATE device_reading_counters
SET count = count + 1
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

Counters have strict constraints (schema, mutations, idempotency, transactions, TTL/timestamps) and cannot be treated like ordinary LWW scalars. **Never pass custom `USING TIMESTAMP` on counter updates** like on `status`. Retrying a counter increment after a client timeout can add **twice** if the prior attempt's outcome is unknown.

To count "each heartbeat exactly once," use event IDs, deduplication, or another aggregation model; bare counter increments do not deliver exactly-once business effects.

### 11.4. BATCH Neither Replaces `IF` Nor Creates System-Wide Transactions

~~~sql
BEGIN BATCH
  UPDATE device_state_by_id
  SET status = 'ACTIVE'
  WHERE tenant_id = 'factory-a' AND device_id = 'pump-07';

  UPDATE device_state_by_id
  SET firmware = '2.4.2'
  WHERE tenant_id = 'factory-a' AND device_id = 'pump-08';
APPLY BATCH;
~~~

Cassandra batches **group mutations and provide batch-specific atomicity semantics**, yet **do not provide arbitrary cross-partition isolation/serializable business transactions** or choose winners across concurrent writers. Logged batches also incur batchlog overhead; never use them simply to "speed up" thousands of cross-partition mutations.

For many independent updates, prepared statements and bounded async execution beat giant batches. When an invariant truly spans multiple records atomically, evaluate whether the data model or store supports it.

## 12. Java Driver 4: Updating Columns Properly

### 12.1. Business-Oriented Port

A Java adapter should expose intent clearly:

~~~java
import java.time.Instant;

record DeviceId(String tenantId, String deviceId) {}

record DeviceState(
        String status,
        String firmware,
        Instant lastSeenAt,
        long version) {}

interface DeviceStatePort {
    void updateFirmware(DeviceId id, String firmware);

    ConditionalResult changeStatus(
            DeviceId id,
            long expectedVersion,
            String nextStatus);
}

sealed interface ConditionalResult
        permits Changed, VersionConflict, Missing, UnknownOutcome {}

record Changed(long newVersion) implements ConditionalResult {}
record VersionConflict() implements ConditionalResult {}
record Missing() implements ConditionalResult {}
record UnknownOutcome(String operationId) implements ConditionalResult {}
~~~

Distinguishing `Missing` from `VersionConflict` may require an additional tenant-scoped read at suitable consistency. LWT returning false on a `version` mismatch **alone** cannot tell whether the row never existed, was deleted, or was bumped by another operation.

### 12.2. Regular Column Update Using PreparedStatement

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.util.Objects;

final class CassandraDeviceWriter {
    private final CqlSession session;
    private final PreparedStatement updateFirmware;

    CassandraDeviceWriter(CqlSession session) {
        this.session = Objects.requireNonNull(session);
        updateFirmware = session.prepare("""
            UPDATE device_state_by_id
            SET firmware = ?
            WHERE tenant_id = ? AND device_id = ?
            """);
    }

    void updateFirmware(DeviceId id, String firmware) {
        if (id == null || firmware == null || firmware.isBlank()) {
            throw new IllegalArgumentException("Invalid device update");
        }

        BoundStatement statement = updateFirmware.bind(
                firmware, id.tenantId(), id.deviceId())
                .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM);

        session.execute(statement);
    }
}
~~~

Assumes the table resides in `CqlSession`'s default keyspace, or uses `keyspace.device_state_by_id`. RF/topology must support `LOCAL_QUORUM` in the active datacenter.

**Limitation:** this is a regular update that can upsert a row. If only existing devices may be updated, add appropriate conditions/invariants. `session.execute` succeeding proves the ACK threshold was met, **not that every replica applied it** or that this firmware beats a higher-timestamp mutation.

### 12.3. Setting Query Timestamp from Java

If the system enforces an **explicit, controlled timestamp policy**, query timestamps can be set on statements where supported:

~~~java
long writeTimestampMicros = 1_795_941_000_000_000L;

BoundStatement statement = updateFirmware.bind(
        "2.4.2", "factory-a", "pump-07")
        .setQueryTimestamp(writeTimestampMicros)
        .setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM);

session.execute(statement);
~~~

Driver 4's `setQueryTimestamp` takes **microseconds**, not epoch milliseconds. The constant here only illustrates the API; **never hardcode it in production**.

If you rely on the driver's timestamp generator, never mix it haphazardly with manual `USING TIMESTAMP`. Also check compatibility with prepared statements that already embed `USING TIMESTAMP`—do not send two conflicting timestamp sources on one operation.

### 12.4. Reading `WRITETIME` and `TTL` in Java

~~~java
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.OptionalLong;

final class DeviceWriteTimeReader {
    private final CqlSession session;
    private final PreparedStatement read;

    DeviceWriteTimeReader(CqlSession session) {
        this.session = session;
        this.read = session.prepare("""
            SELECT status,
                   WRITETIME(status) AS status_write_us,
                   TTL(last_seen_at) AS last_seen_ttl_seconds
            FROM device_state_by_id
            WHERE tenant_id = ? AND device_id = ?
            """);
    }

    OptionalLong statusWriteTimeMicros(DeviceId id) {
        Row row = session.execute(
                read.bind(id.tenantId(), id.deviceId())
                    .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM))
                .one();

        if (row == null || row.isNull("status_write_us")) {
            return OptionalLong.empty();
        }
        return OptionalLong.of(
                row.getLong("status_write_us"));
    }
}
~~~

`OptionalLong.empty()` here means **no write time was readable for that cell** at query time, not proof the device never existed. Production adapters map `Row` to domain types and distinguish driver errors from missing rows/cells.

### 12.5. Versioned LWT with `wasApplied()`

~~~java
import com.datastax.oss.driver.api.core.cql.ResultSet;

final class CassandraDeviceCas {
    private final CqlSession session;
    private final PreparedStatement statement;

    CassandraDeviceCas(CqlSession session) {
        this.session = session;
        this.statement = session.prepare("""
            UPDATE device_state_by_id
            SET status = ?, version = ?
            WHERE tenant_id = ? AND device_id = ?
            IF version = ?
            """);
    }

    boolean changeIfVersion(
            DeviceId id, long expectedVersion,
            String nextStatus) {

        BoundStatement bound = statement.bind(
                nextStatus, expectedVersion + 1,
                id.tenantId(), id.deviceId(), expectedVersion)
                .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM)
                .setSerialConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_SERIAL);

        ResultSet result = session.execute(bound);
        return result.wasApplied();
    }
}
~~~

In this example, `LOCAL_SERIAL` and `LOCAL_QUORUM` must be verified against **replication topology, datacenters, and business rules**. Never assume every keyspace has sufficient RF or identical deployment support.

The method returns `boolean` to highlight the driver API. Production implementations should return structured `Changed`, `VersionConflict`, or `UnknownOutcome`/failure results; **a timeout on an LWT that may have applied** must never become `false`.

### 12.6. Error Classification: Timeout Is Not CAS False

| Driver / query outcome | Meaning for the use case |
| --- | --- |
| `result.wasApplied() == true` | Condition applied under LWT semantics |
| `result.wasApplied() == false` | Condition unmet; inspect current version/tenant |
| `ReadTimeoutException` | Read failed to meet chosen consistency in time |
| `WriteTimeoutException` | Write may have applied partially or commit outcome is unknown |
| `UnavailableException` | Insufficient replicas available for operation consistency |
| Driver-level timeout | Client deadline expired; does not prove request missed Cassandra |
| Invalid query/schema error | Code or config bug; blind retry will not help |

Exact exception types and origins depend on Java Driver and Cassandra versions; check **failure phase, idempotency, operation IDs**, and driver retry policies before adding application retries.

### 12.7. Do Not Attach Overly Broad Retry Policies to Non-Idempotent Writes

For setting a deterministic value:

~~~sql
UPDATE device_state_by_id
SET firmware = '2.4.2'
WHERE tenant_id = 'factory-a' AND device_id = 'pump-07';
~~~

retrying may be acceptable **under certain conditions** if the value is unchanged and no other side effects occur, yet a newer timestamp can still alter winner order against concurrent writers. Thus, "re-setting the same value" is **not automatically system-wide idempotent**.

With counter increments or sending emails after DB writes, retries risk double execution even more. Use operation IDs and outbox/deduplication where needed.

## 13. Conflict Resolution Policies by Data Category

### 13.1. No Single Rule Fits Every Column

| Data / intent | Suggested policy | Why |
| --- | --- | --- |
| Latest heartbeat, LWW acceptable | Controlled timestamps updating `last_seen` | Eventual consistency acceptable |
| Admin-approved firmware | Version/CAS or single authority | Prevents telemetry from overwriting admin decisions |
| Order/inventory status | LWT or store with suitable transactions/invariants | LWW cannot protect business state transitions |
| Measurement counters | Dedicated counters or event ledger | Retries double-count without idempotency |
| Events needing full audit | Append-only event table keyed by event ID, never overwrite one cell | LWW discards history |
| Deleting sensitive data | Tombstones/retention/repair + projection sync | Prevents stale data resurrection across replicas/read models |
| Cache / materialized views | Event version/generation, reconciliation | May lag behind source |
| Expiring values | Controlled cell-level TTL | Avoids accidentally expiring long-lived columns |

### 13.2. When Using LWW, Explicitly Verify Acceptance Criteria

LWW fits when:

1. Each cell is an independently updatable value.
2. Business accepts winning by write timestamp.
3. Clock/timestamp/producer policies are well defined.
4. Historical values need not be retained as an audit log in that table.
5. Late events and retries have defined behavior.
6. Read paths accept staleness within published consistency/lag contracts.

If any criterion fails, raising consistency level alone will not make LWW solve everything.

### 13.3. Per-Cell Updates vs. Grouped Updates

If `status` and `firmware` are truly independent, per-column updates avoid needless conflicts:

~~~text
Writer A -> status
Writer B -> firmware
~~~

If two fields must jointly represent one approval decision:

~~~text
approvedFirmware
approvedStatus
approvalVersion
~~~

you may need **one conditional operation on the partition** or a grouped/composite value guarded by a shared version. Remember that a regular multi-column UPDATE **never creates a serializable business invariant against concurrent writers** just by listing multiple columns in one statement.

### 13.4. Source of Truth for Conflict Resolution

A device has:

~~~text
Cassandra telemetry:  temperature=42.1
MongoDB profile:      allowedStatus=DISABLED
Redis cache:          status=ACTIVE (stale)
Neo4j graph:          relatedTo=site-2
~~~

Never pick the newest timestamp across all stores assuming it overrides all business logic. **Each invariant needs one authoritative source**; projections/caches are corrected via versioned events and reconciliation.

## 14. Testing Timestamps, Concurrency, and Distributed Failures

### 14.1. Minimum Test Matrix

| Scenario | Action | Expected verification |
| --- | --- | --- |
| Write `status@200`, then `status@150` | Regular UPDATE with explicit timestamps | `@200` value remains visible after convergence |
| Write `status@200`, `firmware@250` | Two independent columns | Row merges both values properly |
| Write same cell, equal timestamp, differing values | Controlled collision test | Deterministic engine tie-break, never assumed business order |
| UPDATE non-existent key | Regular UPDATE | Row gets upserted |
| INSERT duplicate key without `IF` | Regular INSERT | Does not enforce "create once" |
| `setToNull` on optional field | Prepared update | Tombstones/deletes field |
| `unset` on optional field | Prepared update | Leaves field unmutated |
| DELETE followed by lower-timestamp stale write | Tombstone reconciliation | Stale write does not restore field |
| Writer using future timestamp | Controlled test | Demonstrates shadowing of subsequent normal writes |
| One cell's TTL expires | TTL + query | Expiring column gone; non-TTL column remains |
| Two `IF version=7` requests | Concurrent LWT | At most one applied |
| LWT `[applied]=false` | Conditional update | Deterministic conflict, distinct from timeout |
| Post-send LWT timeout | Fault injection | Outcome unknown, reconciled |
| Read `ONE` during replica lag | Distributed test | Stale data observable |
| Counter update retried | Counter table | Demonstrates double-increment hazard |
| Delete/recreate then restore stale replica | Repair/tombstones | No zombie resurrection under safety policy |
| Cache update event v11 arrives after delete v12 | Projection consumer | Tombstone/version blocks resurrection |

### 14.2. Unit Tests and Integration Tests Cover Different Scopes

Java unit tests can verify:

- Query builders pass `tenantId`, `deviceId`, status, and expected version accurately.
- Mappers classify `[applied]=false` as conflict.
- `UnknownOutcome` is never converted into not-found.
- PATCH DTOs separate **absent fields**, **explicit nulls**, and **values**.
- Microsecond timestamp conversions use exact units.

Still, mocks **cannot prove** real Cassandra reconciles cells by timestamp, handles LWT races, or enforces TTLs/tombstones like production. Run integration tests against Cassandra matching your deployment version.

### 14.3. Testing Two Clients on the Same Version

Sketch of an **abstract contract test** requiring a real Cassandra fixture:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

interface DeviceCasFixture {
    void seed(DeviceId id, String status, long version);
    boolean compareAndSet(
            DeviceId id, long expectedVersion, String nextStatus);
    long readVersion(DeviceId id);
    void cleanupOwnRows();
}

abstract class CassandraCasContractTest {
    protected abstract DeviceCasFixture fixture();

    @Test
    void onlyOneWriterWinsExpectedVersion() throws Exception {
        DeviceCasFixture store = fixture();
        DeviceId id = new DeviceId("test-factory", "pump-117");
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);
        AtomicInteger appliedCount = new AtomicInteger();

        try {
            store.seed(id, "ACTIVE", 7);

            Callable<Void> first = () -> {
                ready.countDown();
                start.await();
                if (store.compareAndSet(id, 7, "MAINTENANCE")) {
                    appliedCount.incrementAndGet();
                }
                return null;
            };
            Callable<Void> second = () -> {
                ready.countDown();
                start.await();
                if (store.compareAndSet(id, 7, "DISABLED")) {
                    appliedCount.incrementAndGet();
                }
                return null;
            };

            Future<Void> a = pool.submit(first);
            Future<Void> b = pool.submit(second);
            assertTrue(ready.await(5, TimeUnit.SECONDS));
            start.countDown();
            a.get(15, TimeUnit.SECONDS);
            b.get(15, TimeUnit.SECONDS);

            assertEquals(1, appliedCount.get());
            assertEquals(8, store.readVersion(id));
        } finally {
            start.countDown();
            pool.shutdownNow();
            store.cleanupOwnRows();
        }
    }
}
~~~

This cannot run standalone as-is because it is an **abstract contract test**; supply a concrete subclass/fixture configuring session, keyspace, schema, RF, and CL/serial CL. When testing races, drive **two real logical requests** to the same row and verify final state—never simulate winners with mocks.

### 14.4. Timestamp Experiments Must Never Corrupt Real Data

Manual `USING TIMESTAMP` values are powerful and can **shadow subsequent mutations for a long time** if set far in the future. Run experiments strictly on isolated test rows/partitions. Never supply a future timestamp to "force-fix production data," as doing so can make later normal writes invisible.

### 14.5. Testing Failover and Repair

Proper replication/tombstone testing requires a multi-replica topology; single-node Cassandra **cannot demonstrate** cross-node synchronization across outages.

In an authorized environment:

1. Deliberately choose test RF and consistency levels.
2. Write mutations across replicas while simulating one slow or temporarily offline replica.
3. Read at varying CLs, recording cell values and `WRITETIME`.
4. Apply deletions/tombstones, then bring the offline replica back.
5. Run repair/reconciliation per the version's runbook.
6. Confirm no out-of-policy stale values remain post-convergence.
7. Test keeping a replica offline **past the repair/grace window** in isolation to observe risk—never inflict such failures on production.

Never change `gc_grace_seconds` or disable repairs in production clusters for demos.

## 15. Case-Study Exercise: Device Profiles and Telemetry

A Java industrial-equipment monitoring service uses:

- **Cassandra** for telemetry and near-real-time device status.
- **MongoDB** for profiles and configuration approvals.
- **Redis** for caching and alert-worthy device lists.
- **Neo4j** for device–factory–technician relationships.

Cassandra table:

~~~sql
CREATE TABLE device_state_by_id (
    tenant_id text,
    device_id text,
    status text,
    firmware text,
    last_seen_at timestamp,
    version bigint,
    PRIMARY KEY ((tenant_id, device_id))
);
~~~

Two producers:

~~~text
Telemetry gateway:
  writes last_seen_at on heartbeats every 3 seconds
  device clocks may drift

Admin service:
  writes status ACTIVE/DISABLED/MAINTENANCE
  every status change requires authorization and expectedVersion
~~~

### 15.1. Questions

1. Should the gateway pass device `observedAt` as `USING TIMESTAMP` for `status`?
2. Do two writers updating `last_seen_at` and `firmware` independently need LWT just to avoid clobbering each other's fields?
3. If the admin updates `status` and `version` with a regular UPDATE, are stale requests guaranteed to be rejected?
4. If a write for `status=DISABLED` reaches a replica later but carries a lower timestamp than `ACTIVE`, which can win?
5. Should a PATCH omitting `firmware` bind `setToNull("firmware")`?
6. If the device key does not exist, does a regular UPDATE raise an error or create a new row?
7. If an LWT times out, can the service immediately return `NOT_APPLIED`?
8. After deleting `status`, a long-offline replica still holds the old value; which policies must be checked?
9. Does setting TTL on `last_seen_at` cause `status` to disappear alongside it?
10. If `DeviceDeleted(version=12)` reaches Redis before `DeviceUpdated(version=11)`, how do you prevent recreating stale cache entries?
11. Is a Cassandra counter enough to guarantee each heartbeat is counted once across request retries?
12. Does `WRITETIME(status)` prove which admin operation succeeded?

### 15.2. Guided Answers

**Q1:** Not by default. `observedAt` is potentially skewed event time and should not control admin-authorized status; define per-field ownership and distinct timestamp policies.

**Q2:** If genuinely independent, partial-column UPDATEs normally preserve unwritten fields without needing LWT just to avoid whole-row overwrites. Still check whether both fields share any cross-field invariant.

**Q3:** No. LWW picks by timestamp; blocking stale writers requires `IF version = ?`/LWT or an equivalent coordinator.

**Q4:** The higher-timestamp mutation can win regardless of network arrival order. For permission/access revocation, use designs preventing stale-write resurrection rather than relying on last ACK.

**Q5:** No. An omitted field means **no update**; bind `unset` or build CQL modifying only specified fields. Explicit `null` can mean delete if defined by contract.

**Q6:** Regular UPDATE uses upsert semantics and can create a sparse row. Use `IF EXISTS`/versioned LWT if row existence must be enforced.

**Q7:** No. Post-send timeouts may have committed. Reconcile using operation IDs, versions, and a sufficiently consistent read path.

**Q8:** Tombstone retention, `gc_grace_seconds`, repair schedules, replica rebuilds, backups/restores, and zombie-data risks.

**Q9:** Not automatically. TTL attaches to cells written by the statement; unmutated columns follow separate lifecycles.

**Q10:** Consumers must check versions/generations and retain logical tombstones long enough to reject stale events.

**Q11:** No. Counter updates can double-apply on retries after timeouts; use event IDs/dedup or another counting model.

**Q12:** No. `WRITETIME` shows the observed cell's timestamp, not the operation ID or full history; a lower-timestamp write may have ACKed without becoming the visible value.

### 15.3. More Detailed Design Proposal

Separate write ownership by field:

| Field / data type | Owner | Policy |
| --- | --- | --- |
| `status`, `version` | Admin service / MongoDB source or explicit Cassandra LWT owner | Conditional CAS and audit |
| Approved `firmware` | Configuration service | Shared version if coupled with status |
| `last_seen_at` | Telemetry ingest | Controlled timestamps; TTL if needed |
| Heartbeat events | Event pipeline | Event ID / partition idempotency |
| Redis "active devices" | Projection consumer | Version-aware updates, rebuildable |
| Neo4j device relationships | Projection / graph service | Event ordering, reconciliation |

When a change must protect **multiple fields across multiple stores**, never assume LWW, Cassandra BATCH, or Redis Lua forms a cross-store transaction. Pick one authoritative source, versioned outbox events, and recovery workflows so data converges cleanly.

## 16. Cassandra Project Implementation Checklist

1. **Distinguish mutation write timestamps from CQL `timestamp` columns.**
2. **Remember microsecond units** for `USING TIMESTAMP` and `WRITETIME`—never milliseconds.
3. **Identify timestamp sources**: driver, coordinator, explicit CQL, and active configs.
4. **Synchronize clocks and monitor skew**, blocking bad future timestamps.
5. **Understand cell-level reconciliation**: one row can hold different timestamps per column.
6. **Never treat ACK order as LWW order.**
7. **Partial `UPDATE` does not replace the whole row**; only written columns mutate.
8. **Remember upsert**: regular UPDATE/INSERT never verifies prior existence/absence.
9. **Never modify primary keys with UPDATE**; redesign identity or migrate properly.
10. **Distinguish `UNSET` from `null`** in Java PATCH handlers and prepared statements.
11. **Evaluate tombstone/deletion precedence**; never assume hard deletes scrub all copies immediately.
12. **Align repair schedules and tombstone retention** to avoid zombie data.
13. **Apply TTL accurately per cell/lifecycle**, avoiding accidental expiration of long-lived columns.
14. **Never substitute LWW for CAS** when version checks or invariants are needed.
15. **Use LWT `IF` for conditional writes**, accounting for latency costs and partition bounds.
16. **Never inject arbitrary custom timestamps into LWTs or counters.**
17. **Never confuse `[applied]=false` with timeouts**, nor assume timeouts never applied.
18. **Never blindly retry counters or non-idempotent side effects.**
19. **Recognize collections, counters, and BATCH differ from scalar updates.**
20. **Monitor consistency, replica lag, and repairs**, not just reads from one node.
21. **Persist operation IDs/versions and separate audits** when business winners must be traced.
22. **Test timestamps, conflicts, TTLs, deletes, failovers, and multi-writers** on real Cassandra.
23. **When syncing Redis/MongoDB/Neo4j**, define authoritative sources, watermarks, and reconciliation.

## Conclusion

In Cassandra, **write timestamps** sit at the heart of mutation reconciliation; **last-write-wins** refers to storage-level value or tombstone timestamps, **not whichever request Java saw ACKed last**. Scalar columns within a row update independently, so reads can combine fields from separate writes. `UPDATE` mutates only specified columns yet carries **upsert semantics**, while `null`, `DELETE`, and TTLs introduce lifecycle and tombstone dynamics that require deliberate management. Under business contention, a larger timestamp **cannot replace** version and condition checks: use LWT/CAS where justified, weigh its cost, and keep `[applied]` outcomes separate from ambiguous timeouts. A solid Java application pairs clock/timestamp governance, per-column ownership, idempotency, replica testing, and cross-store reconciliation so stale data neither overwrites current state nor resurrects unexpectedly.
