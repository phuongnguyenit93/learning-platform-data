# Lightweight Transactions for Compare-and-Set Conditional Writes

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — examining how Java applications access document, key-value, wide-column, and graph NoSQL models via MongoDB, Redis, Cassandra, and Neo4j; practicing driver selection, read/write design, index evaluation, consistency, transactions, scaling, and error handling.  
> **Chapter:** Cassandra Foundations. This lesson explains Cassandra **Lightweight Transactions (LWT)**: using `IF` to check conditions and write in a coordinated fashion, handling request contention, and understanding the practical boundaries of compare-and-set guarantees.

Suppose inventory for product `sku-42` has `available = 1`. Two Java instances concurrently read `available = 1`, and each writes `available = 0` and creates its own order. If both report success, the system has sold **two units when only one existed**. A plain read followed by `UPDATE` is unsafe: between reading and writing, state may already have changed.

Cassandra provides **conditional writes** such as `INSERT ... IF NOT EXISTS`, `UPDATE ... IF version = ?`, `UPDATE ... IF EXISTS`, and `DELETE ... IF condition`. When an `IF` clause is present, Cassandra runs a **Paxos/LWT** protocol across the supported data scope so racing requests cannot both pass a check against stale state. In return, you pay more replica coordination rounds, higher latency, and strict design requirements around **partitions, serial consistency, retries, and ambiguous timeout outcomes**.

**What you must not infer:** Adding `IF` to a CQL statement does **not** turn Cassandra into a general SQL transaction across multiple partitions or systems. LWT protects **the specific condition within its coordination scope**—it does not protect an entire workflow creating orders, sending emails, moving money, and updating Redis/MongoDB/Neo4j.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why `SELECT → Java check → UPDATE` suffers race conditions and when compare-and-set (CAS) is required.
2. Distinguish **regular writes with a consistency level** from **LWT with a conditional consensus phase**.
3. Correctly use `IF NOT EXISTS`, `IF EXISTS`, `IF version = ?`, and interpret the `[applied]` result returned by Cassandra.
4. Distinguish `LOCAL_QUORUM`/`QUORUM` from `LOCAL_SERIAL`/`SERIAL`, recognizing them as **two separate consistency purposes**.
5. Write Java using Apache Cassandra Java Driver 4: prepared statements, bindings, serial consistency, handling `[applied]=false`, timeouts, and bounded retries.
6. Design version/CAS, business operation IDs, and idempotency when responses drop **after the condition already applied**.
7. Identify limits around partitions, counters, TTLs, batches, multi-datacenter setups, contention, and operations unsuitable for LWT.
8. Design tests for two concurrent writers, stale versions, post-commit retries, conditional inserts, missing quorums, and LWT p95/p99 measurement.

## 2. Why Can Plain Read–Modify–Write Go Wrong?

Consider the Cassandra table:

```sql
CREATE TABLE inventory_by_sku (
    sku text PRIMARY KEY,
    available bigint,
    version bigint,
    updated_at timestamp
);
```

Initial state:

```text
sku = sku-42
available = 1
version = 7
```

If Java executes:

```text
A: SELECT available, version WHERE sku='sku-42' -> (1,7)
B: SELECT available, version WHERE sku='sku-42' -> (1,7)
A: available > 0 -> UPDATE available=0, version=8
B: available > 0 -> UPDATE available=0, version=8
A: Returns "reserved 1 unit"
B: Returns "reserved 1 unit"
```

At the end, the row shows `available=0`, yet **two requests were confirmed successful**. This is not merely about the final column value; the invariant "at most one buyer reserves the last unit" was violated.

Raising `ConsistencyLevel` on separate read/write statements does not turn **two separate commands** into a compare-and-set operation. The concurrency check must move **inside the Cassandra-coordinated operation itself**.

### 2.1. What Does Compare-and-Set (CAS) Express?

A versioned CAS operation means:

```text
IF current.version == expectedVersion
THEN
    set available = newAvailable
    set version = expectedVersion + 1
    report applied=true
ELSE
    keep state unchanged
    report applied=false
```

This decision must execute via the protocol across server/replicas—**never** via a local `if` inside the JVM followed by an unconditional update.

### 2.2. Comparison with Other NoSQL Stores in This Module

| Storage engine | Typical concurrency guard on one entity | Scope to remember |
| --- | --- | --- |
| MongoDB | `updateOne` with `version` predicate and `$inc` | Atomic within one document; multi-document transactions are separate |
| Redis | Lua/WATCH/CAS on a key or compatible same-slot keys | Does not cover external stores; durability/failover limits apply |
| **Cassandra** | `UPDATE ... IF version = ?`, `INSERT ... IF NOT EXISTS` | LWT/Paxos scoped to partition/conditional statement |
| Neo4j | Transactions with predicates, uniqueness constraints, concurrency control | Graph transactions within that database |

Choose LWT only when an invariant genuinely depends on a **condition over current state**. Not every Cassandra write needs Paxos.

## 3. How Do Regular Cassandra Writes Differ from LWT?

### 3.1. Writes Without IF

Example:

```sql
UPDATE inventory_by_sku
SET available = 0, version = 8
WHERE sku = 'sku-42';
```

Cassandra applies the mutation via its normal write path and chosen write consistency level; the statement **does not inspect** `version` before writing. If two clients write concurrently, final state follows Cassandra timestamp/reconciliation semantics without granting either client exclusive transition rights from version 7.

### 3.2. Writes with IF

```sql
UPDATE inventory_by_sku
SET available = 0, version = 8
WHERE sku = 'sku-42'
IF version = 7;
```

If two writers compete with `IF version = 7` and no unconditional writer breaks the protocol, **only one transition from version 7 to version 8 applies**. The losing writer receives an unmet-condition result or an error the application must classify.

Sample CQL output on success:

```text
 [applied]
-----------
      True
```

Sample output when condition fails:

```text
 [applied] | version
-----------+---------
     False |       8
```

Extra columns returned alongside `[applied]=false` **depend on statement, version, and existing data**; never hardcode parsing around a fixed response schema for every LWT. The `[applied]` column is the fundamental signal: it tells whether **the condition applied** when a deterministic result came back.

### 3.3. LWT Uses Paxos Conceptually

```mermaid
sequenceDiagram
    participant J as Java service
    participant C as Cassandra coordinator
    participant R as Replicas / Paxos
    J->>C: UPDATE ... IF version=7
    C->>R: Coordinate state / proposal
    R-->>C: Serial quorum responses
    C->>R: Accept valid decision
    R-->>C: Condition decided
    C->>R: Apply mutation at write CL
    C-->>J: [applied]=true/false or error
    Note over J,R: Conceptual model; exact phases and optimizations vary by version
```

Paxos/LWT implementations generally require extra replica phases/round trips compared to unconditional mutations. Newer releases introduce optimizations; **never hardcode "LWT always takes exactly 4 round trips" into SLO assumptions**. What matters is the conditional coordination protocol and its latency/availability trade-off.

### 3.4. What Does "Lightweight" Mean?

The term *lightweight transaction* does not mean "cheap" or "free to sprinkle everywhere." It contrasts with complex multi-operation relational transactions; inside Cassandra, conditional writes are **more expensive than unconditional writes** because replicas must run consensus.

## 4. Choosing Data and Partitions Properly Before Using IF

In Cassandra, the **partition key** determines which data sits in the same logical partition. Classic CQL CAS/LWT binds to eligible rows/partitions, not a general-purpose check comparing state simultaneously across dozens of independent partitions.

Simple example for one SKU:

```sql
CREATE KEYSPACE commerce
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
}
AND durable_writes = true;

CREATE TABLE commerce.inventory_by_sku (
    sku text PRIMARY KEY,
    available bigint,
    version bigint,
    last_operation_id uuid,
    updated_at timestamp
);
```

This is an **illustrative** configuration with logical datacenter `dc1`; real deployments must verify topology, per-DC RF, durable writes, failure domains, backups, and consistency.

A row with `PRIMARY KEY (sku)` has partition key `sku`. LWT on this row serializes contention on that SKU. If an order contains **two different SKUs**, they reside in **two partitions**; separate LWTs per SKU do not atomically reserve both together or roll both back together.

### 4.1. Data Modeling Must Follow the Invariant

- If the invariant is "a username can be claimed only once," build a claim table keyed by **normalized username**, not user ID.
- If the invariant is "an SKU never oversells stock," store the authoritative record/counter and condition on that SKU key.
- If the invariant is "a business request emits at most one event," key a deduplication table on a stable `request_id`/`event_id`.
- If the invariant requires modifying multiple accounts/partitions atomically, **never assume classic LWT handles it**. You may need an event/ledger + reconciliation design or a store with multi-entity transactions.

## 5. Conditional INSERT: IF NOT EXISTS to Claim an ID

Regular CQL `INSERT` in Cassandra carries upsert semantics: if the row already exists, listed columns are updated. A plain statement:

```sql
INSERT INTO commerce.inventory_by_sku (sku, available, version)
VALUES ('sku-42', 10, 0);
```

does not enforce "create only once." To claim only if absent:

```sql
INSERT INTO commerce.inventory_by_sku (sku, available, version)
VALUES ('sku-42', 10, 0)
IF NOT EXISTS;
```

- `[applied]=true`: absence condition satisfied per LWT; insert applied.
- `[applied]=false`: record already existed per condition; **not a successful new creation**.
- If the request times out, **you do not know** whether it applied. Reconcile by key rather than inventing a new SKU or operation ID.

### 5.1. Java Driver 4: Create If Absent

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement insert = session.prepare(
    "INSERT INTO commerce.inventory_by_sku " +
    "(sku, available, version) VALUES (?, ?, ?) IF NOT EXISTS"
);

BoundStatement statement = insert.bind("sku-42", 10L, 0L)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

Row row = session.execute(statement).one();
if (row == null) {
    throw new IllegalStateException("Missing LWT result");
}

boolean applied = row.getBoolean("[applied]");
if (applied) {
    // Row created conditionally.
} else {
    // Already existed: inspect existing data, permissions, and payload.
}
```

`session` is a shared, reused `CqlSession`; contact points/credentials/TLS/local datacenter are configured separately. In Driver 4, `setSerialConsistencyLevel` governs the **LWT serial phase** and does not replace `setConsistencyLevel` for the commit/write phase. Never treat `[applied]=false` alone as proof that existing data matches the incoming payload.

### 5.2. Unique Business Keys Require Dedicated Schemas

If the main table uses `PRIMARY KEY(user_id)` and you must enforce system-wide unique emails, `INSERT ... IF NOT EXISTS` keyed on `user_id` **cannot** check whether another user already took that email. Design a claim table keyed on normalized email and manage synchronization between the claim row and user row; two partitions never commit together simply because both use LWT.

Avoid creating a single global table with a constant partition key `"all-users"` forcing every claim through one hotspot. Unique claims and partition distribution must be evaluated together for throughput, latency, and recovery.

## 6. Conditional UPDATE: IF version = ? Against Lost Updates

This is the classic **optimistic concurrency control** pattern. Java reads a row with `version=7`, computes the next state, and instructs Cassandra to write only if `version` is still 7.

```sql
UPDATE commerce.inventory_by_sku
SET available = 4, version = 8
WHERE sku = 'sku-42'
IF version = 7;
```

When two instances concurrently execute equivalent statements from version 7, one receives `applied=true` and the other `applied=false`. The losing client must **re-read**, re-evaluate business rules, and decide whether to retry as a fresh attempt or return a conflict.

### 6.1. Java: Read, Compute, and Server-Side CAS

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement select = session.prepare(
    "SELECT available, version " +
    "FROM commerce.inventory_by_sku WHERE sku = ?"
);

PreparedStatement conditional = session.prepare(
    "UPDATE commerce.inventory_by_sku " +
    "SET available = ?, version = ? " +
    "WHERE sku = ? IF version = ?"
);

String sku = "sku-42";
long quantity = 2L; // Validated > 0 per business rules.

Row current = session.execute(
    select.bind(sku)
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
).one();

if (current == null) {
    throw new IllegalStateException("SKU not found");
}

long available = current.getLong("available");
long expectedVersion = current.getLong("version");

if (quantity <= 0 || available < quantity) {
    throw new IllegalArgumentException("Insufficient stock");
}

long nextAvailable = Math.subtractExact(available, quantity);
long nextVersion = Math.addExact(expectedVersion, 1L);

BoundStatement cas = conditional.bind(
        nextAvailable, nextVersion, sku, expectedVersion
    )
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

Row result = session.execute(cas).one();
if (result == null) {
    throw new IllegalStateException("Missing conditional result");
}
if (!result.getBoolean("[applied]")) {
    throw new StockVersionConflictException(sku);
}
```

`StockVersionConflictException` is an illustrative domain exception; the snippet assumes `available` and `version` are initialized to valid non-null values. In production, place this inside a repository/service with exception mapping and deadline budgets.

**Why is reading outside the LWT still acceptable?** The `SELECT` might observe stale state, yet **the `IF version = ?` check inside Cassandra** blocks writing against an outdated version. If the `SELECT` missed the latest version, CAS fails cleanly and the application re-reads/reconciles—never drop the condition to reduce conflicts.

**Limitation:** CAS on the inventory row only serializes two writers competing on that version. It **does not** commit orders or events in other partitions/stores, nor does it solve retries after lost ACKs without an operation identity.

### 6.2. Every Writer Must Obey the Protocol

If one service enforces LWT versions while another issues unconditional writes:

```sql
UPDATE commerce.inventory_by_sku
SET available = 999
WHERE sku = 'sku-42';
```

invariants break even if every other writer uses `IF version = ?`. **Never casually mix LWT and non-LWT writes on CAS-protected records.** Establish strict write ownership, permissions, and tests covering all mutation paths; LWT cannot "lock out" a rogue writer that bypasses conditions.

## 7. IF EXISTS and Business Conditions

### 7.1. UPDATE IF EXISTS

```sql
UPDATE commerce.inventory_by_sku
SET updated_at = toTimestamp(now())
WHERE sku = 'sku-42'
IF EXISTS;
```

This updates only if the row exists, preventing the default upsert of unconditional `UPDATE`. However, `IF EXISTS` **does not check version**, so it does not guard against concurrent modifications on the same row when state-based CAS is needed.

`toTimestamp(now())` uses standard CQL syntax, yet the timestamp generated by the coordinator remains a technical clock value rather than a business event time or global commit timestamp. When metadata meaning matters, pass explicit `timestamp` values or use a verified server-time policy.

### 7.2. UPDATE IF state = ?

Suppose an order may transition `PENDING → CONFIRMED` at most once:

```sql
CREATE TABLE commerce.order_state_by_id (
    order_id text PRIMARY KEY,
    state text,
    version bigint
);

UPDATE commerce.order_state_by_id
SET state = 'CONFIRMED', version = 8
WHERE order_id = 'ord-104'
IF state = 'PENDING';
```

Conditions should reflect the business **state machine**. To also detect other writers touching non-state fields while staying `PENDING`, combine with version checks where CQL allows:

```sql
UPDATE commerce.order_state_by_id
SET state = 'CONFIRMED', version = 8
WHERE order_id = 'ord-104'
IF state = 'PENDING' AND version = 7;
```

Ensure the client sets `version=8` only after observing `version=7` and all writers consistently increment versions. Hardcoded versions here are illustrative; production binds parameters and computes next versions deterministically.

### 7.3. Conditional DELETE

```sql
DELETE FROM commerce.order_state_by_id
WHERE order_id = 'ord-104'
IF state = 'CANCELLED';
```

If the condition fails, the row is not deleted under LWT. Hard deletes still involve tombstones, retention, audit history, backups, and stale copies in projections (Redis/Cassandra/Neo4j). A conditional delete **does not** scrub all replicas/backups instantly or span multiple stores.

### 7.4. IF EXISTS Differs from IF version = ?

| Condition | What it protects | What it does NOT protect |
| --- | --- | --- |
| `IF NOT EXISTS` | Prevents insert if row/key already exists | Two distinct logical keys representing the same business entity |
| `IF EXISTS` | Prevents upserting a missing row | Lost updates across versions |
| `IF state = 'PENDING'` | Transitions only while in expected state | Concurrent edits leaving state `PENDING` |
| `IF version = 7` | Writes only when version matches | Writers bypassing version or multi-partition workflows |
| `IF state = 'PENDING' AND version = 7` | Combines state machine and version guard | Making external side effects idempotent |

## 8. Two Consistency Settings to Configure: Regular and Serial

This is one of the easiest points to confuse in Java Driver 4.

### 8.1. Regular Consistency Level

`ONE`, `LOCAL_ONE`, `QUORUM`, `LOCAL_QUORUM`, or `ALL` specify replica response requirements for normal read/write phases in the topology, especially commits/writes, trading off latency and availability.

### 8.2. Serial Consistency Level

`SERIAL` and `LOCAL_SERIAL` govern the **Paxos/conditional agreement** phase. For LWT, they define the scope/quorum participating in condition consensus:

- `SERIAL`: scopes serial coordination across partition replicas per configuration, relevant in multi-datacenter deployments.
- `LOCAL_SERIAL`: scopes serial coordination to the local datacenter; cuts cross-region cost, **but does not provide the same cross-DC guarantee if competing LWTs execute via another DC**.
- Serial consistency **does not replace regular write consistency**; in Java understand both `setConsistencyLevel` and `setSerialConsistencyLevel`.

### 8.3. Quick Reference Table

| Java Driver setting | When it applies | Caution |
| --- | --- | --- |
| `setConsistencyLevel(LOCAL_QUORUM)` | Confirmation threshold for regular operation/phase | Does not execute compare-and-set itself |
| `setSerialConsistencyLevel(LOCAL_SERIAL)` | Serial phase of conditional writes | Does nothing useful on mutations without `IF` |
| `setSerialConsistencyLevel(SERIAL)` | LWT needing wider serial scope per topology | Cross-DC latency can be much higher |
| `setConsistencyLevel(ONE)` | Regular read/write availability/latency trade-off | Does not mean all replicas durable or linearizable reads |
| `setConsistencyLevel(LOCAL_QUORUM)` on plain SELECT | Reads local DC quorum | Does not substitute for serial reads when observing in-flight Paxos semantics |

**Insufficient assumption:** "Setting `LOCAL_QUORUM` makes LWT automatically safe for global contention." Check **serial consistency, replication strategy, datacenter placement, read paths, and all writers**.

### 8.4. LWT and Reading After Writing

When `[applied]=true` returns deterministically, Cassandra has completed the conditional write per policy. Still, to **observe the outcome after failovers or alongside concurrent LWTs**, reads need contract-matching consistency. Cassandra supports serial consistency on specific reads at higher cost; do not force it on every SELECT unnecessarily. Never cite a stale `LOCAL_ONE` read from a lagging replica as proof an LWT "did not apply."

## 9. Java Driver 4: Standardizing LWT Repository Outcomes

A well-designed API does not return a bare, ambiguous `boolean`. Represent three distinct outcomes clearly:

```text
APPLIED     : Cassandra returned [applied]=true per statement/policy.
NOT_APPLIED : Cassandra returned [applied]=false.
UNKNOWN     : Client timed out / lost connection; unknown whether commit occurred.
```

Never equate `UNKNOWN` with `NOT_APPLIED`. Network timeouts occurring after commit are a classic root cause of duplicate business effects during retries.

### 9.1. Repository Claiming Requests via IF NOT EXISTS

Create a request-idempotency/claim table:

```sql
CREATE TABLE commerce.request_claim_by_id (
    request_id uuid PRIMARY KEY,
    tenant_id text,
    payload_hash text,
    resource_id text,
    created_at timestamp
);
```

Java:

```java
import java.time.Instant;
import java.util.UUID;

import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement claim = session.prepare(
    "INSERT INTO commerce.request_claim_by_id " +
    "(request_id, tenant_id, payload_hash, resource_id, created_at) " +
    "VALUES (?, ?, ?, ?, ?) IF NOT EXISTS"
);

UUID requestId = incoming.requestId();
String hash = incoming.canonicalPayloadHash();
String tenantId = authenticatedTenantId;
String resourceId = incoming.resourceId();

Row decision = session.execute(
    claim.bind(
        requestId, tenantId, hash, resourceId,
        java.util.Date.from(Instant.now())
    )
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL)
).one();

if (decision == null) {
    throw new IllegalStateException("Missing LWT decision");
}

if (decision.getBoolean("[applied]")) {
    // New claim; does NOT yet mean the whole business workflow finished.
} else {
    // Read existing claim; compare tenantId/payload_hash/resourceId.
    // Same request and already finished -> return saved result.
    // Different payload -> conflict, do not create a new resource.
}
```

`incoming` and `authenticatedTenantId` represent illustrative API-layer inputs. In multi-tenant systems, scope `request_id` for uniqueness and authorization; if clients supply UUIDs, validate and rate-limit them. Fingerprints must hash a **canonical payload**; two equivalent JSON objects with reordered keys should not be treated as conflicting requests if the contract defines them equal.

### 9.2. Claim Marker and Business Effect Must Share an Atomicity Boundary

The claim table above only guarantees **the same request ID cannot insert two claim rows**. If the business effect updates a **separate partition**:

```text
LWT claim request_id=R42 -> applied=true
Java crashes
UPDATE balance in partition account_42 -> never ran
Retry R42 -> claim applied=false
```

If the app interprets `applied=false` as "transfer already finished," the effect is lost. **Claiming an ID is not committing the business effect.** You need a state machine (`CLAIMED / APPLIED / FAILED / UNKNOWN`), outbox and reconciliation, co-location in a supported single-partition/transactional structure, or a store offering suitable transactions.

### 9.3. Optimistic Version and Request Identity Are Two Separate Guards

- **Version CAS:** blocks stale updates on a row (only one writer transitions 7→8).
- **Request identity:** distinguishes a retry of the same request from a new business intent.
- **Payload fingerprint:** blocks reusing an ID for altered content.
- **Result ledger:** returns prior outcomes without re-executing effects.
- **Outbox/event log:** drives deduplicated downstream consumers after authoritative commit.

None of these fields fully replaces the others.

## 10. Timeouts After Sending LWT: Outcomes Can Be Ambiguous

Suppose Java sends:

```sql
UPDATE commerce.inventory_by_sku
SET available = 0, version = 8
WHERE sku = 'sku-42'
IF version = 7;
```

Cassandra completes the LWT, yet the response drops due to a proxy timeout:

```mermaid
sequenceDiagram
    participant J as Java service
    participant C as Cassandra coordinator
    participant R as Replicas
    J->>C: UPDATE ... IF version=7
    C->>R: Paxos/commit per policy
    R-->>C: Agreed to apply
    C--xJ: ACK/result lost
    Note over J: Timeout: outcome unknown
    J->>C: Reconcile state / operation ID
    C-->>J: version=8 or still uncertain
```

You lack evidence to declare failure merely because Java threw a timeout exception. `version=8` on re-read could belong to **this exact request** or a competing writer; checking that version incremented does not distinguish the two.

### 10.1. Retry Rules

1. **Never rotate request IDs** when retrying the same business intent.
2. When retrying the **exact conditional statement with unchanged expectedVersion**, CAS may return `[applied]=false` because the first attempt already succeeded. Never convert `false` to a hard failure without reconciling.
3. If the app re-reads the new version and re-runs "deduct stock" as a fresh request, it can **deduct twice**.
4. When a durable ledger/status by operation ID co-exists within the effect boundary, reconcile before retrying.
5. When certainty is impossible, return `PENDING/UNKNOWN` and let a reconciliation job resolve it—never fake "order placed" or "definitely failed."
6. Transient retries must use **bounded exponential backoff + jitter** within an overall deadline; avoid retry storms when Paxos quorums are degraded.

### 10.2. Trap: Confusing Conflicts with Retry Outcomes

| Observed state on retry | Possible meaning | Action |
| --- | --- | --- |
| `[applied]=true` | Current attempt's conditional update applied | Record success per policy and reconcile external effects |
| `[applied]=false`, version changed | Original request committed **or** another writer won | Inspect operation ID/ledger/fingerprint; never guess |
| Client timeout | Server may not have received, is deciding, committed, or dropped ACK | Keep UNKNOWN, reconcile, retry safely only with dedup |
| Insufficient serial quorum | Cannot satisfy active coordination contract | Never silently fall back to unconditional UPDATE |
| Replica read shows old version | Read/replication consistency insufficient or LWT in flight | Read per proper policy; never treat as proof of non-write |
| Claim exists but effect missing | Crash between two partitions/steps | Resume workflow/reconcile by state; never fake success |

## 11. Do Not Confuse Single-Partition Atomicity with Multi-Partition Transactions

### 11.1. LWT and Condition Boundaries

Classic LWT checks conditions on the targeted row/partition in CQL. It does not let Java read 15 partitions, compare totals, and atomically update all of them.

```text
account:A in partition A
account:B in partition B
business rule: debit A and credit B atomically
```

Two statements:

```sql
UPDATE commerce.accounts SET balance_minor = 900
WHERE account_id = 'A' IF version = 7;

UPDATE commerce.accounts SET balance_minor = 1100
WHERE account_id = 'B' IF version = 12;
```

are **two separate LWTs**. If A succeeds and B fails, the workflow is partially written. There is no automatic cross-partition rollback just because both use `IF`.

### 11.2. Logged Batches Do Not Become General SQL Transactions

CQL `BATCH` differs fundamentally from relational transactions. Multi-partition logged batches use a batchlog to aid eventual completion, yet **do not provide full multi-partition isolation and atomic visibility like a SQL transaction**; concurrent observers can see intermediate states depending on scenario and version. Never use `BEGIN BATCH` as a default replacement for money-transfer transactions or external-API workflows.

Conditional batches (where supported by version and syntax) restrict conditions and mutations to **one partition** evaluated together per Cassandra rules; never assume multi-partition conditional batches form a generic cross-partition LWT. Check documentation for your exact deployment version before designing.

### 11.3. Newer Cassandra Versions Introduce Other Transaction Models

Some newer Cassandra releases/features introduce transaction mechanisms beyond classic LWT/Paxos. **This lesson covers CQL conditional writes/LWT with `IF` only**; do not extrapolate syntax, scopes, or guarantees of newer transaction features onto every Cassandra cluster. Before designing a multi-partition architecture, verify **the exact server version and enabled features** rather than relying on the label "Cassandra transaction."

## 12. Condition Comparisons: Types, Nulls, TTL, and Tombstones

### 12.1. Typed IF Conditions

`IF version = 7` uses `bigint`; Java must bind `long`. Avoid mixing `text` and `bigint` versions or incrementing with types prone to silent overflow. Use `Math.addExact`/validation as shown earlier.

Cassandra has specific semantics for `null`, missing cells, and tombstones. Avoid building business contracts on null comparisons without testing exact CQL/schema semantics; prefer explicit mandatory status columns initialized at row creation.

### 12.2. TTL Can Erase Deduplication Markers

Suppose `request_claim_by_id` sets a 24-hour TTL:

```text
T0: request R42 claimed
T1: effect completes
T2: marker R42 expires via TTL
T3: delayed message or HTTP client retries R42
T4: INSERT ... IF NOT EXISTS returns applied=true again
```

LWT behaved **accurately** for current state, yet **the idempotency contract broke** because the marker vanished. Marker retention must cover HTTP retries, queue redeliveries, offline clients, replay jobs, disaster recovery, and audit windows.

### 12.3. Tombstones and Repair

DELETEs/TTLs create deletion state that must propagate via Cassandra's mechanisms; repair and `gc_grace_seconds` must fit the failure model. A "deleted" row does not scrub replicas/backups instantly. If an idempotency marker is deleted, late retries can reclaim it; plan retention and reconciliation.

### 12.4. Never Use Cassandra Counters Like Row-Level Balance CAS

Cassandra provides counter columns with increment/decrement operators, yet they follow specialized semantics and **are not a valid foundation for `IF version = ?` row-style CAS across drivers/versions**. Counter increments are not idempotent when retried after timeouts. For non-negative stock or financial balance invariants, model regular rows with CAS/versioning and operation ledgers—never flag counter increments as idempotent just to enable driver retries.

## 13. Performance: Contention and the Price of Paxos

LWT is not something to "turn on just in case" for every statement. Because replicas must run consensus, costs include:

- Extra network round trips and CPU/IO work on coordinators and replicas.
- Higher `p95/p99` tail latency, especially across datacenters or under packet loss.
- Insufficient quorum causing rejections/timeouts per policy instead of silently lowering consistency.
- Contended requests on the same partition spinning/retrying, forming hotspots and dropping throughput.
- Varying serial consistency changing coordination scope, latency, and partition availability.
- Unbudgeted application retries amplifying contention and degrading the cluster.

### 13.1. Evenly Distributed Data Can Still Suffer a Hot Partition

Suppose 100,000 users race to buy one rare SKU, all hitting `sku-42`. Regardless of cluster node count, that single partition is a CAS bottleneck. Adding nodes does not linearly scale LWT throughput on one key.

Consider:

- Funneling reservations through a per-SKU owner/queue with CAS as a final guard.
- Using reservation tokens/buckets with invariant checks and reconciliation—carefully avoiding fragmentation that desynchronizes total stock.
- Per-SKU rate limits, timeout budgets, and waiting states when demand exceeds capacity.
- Choosing another datastore/architecture if extreme multi-entity transactional contention is central to the workload.

### 13.2. Never "Optimize" by Stripping Conditions

When LWT slows down, proposing to "switch `IF version = ?` to a regular UPDATE for higher throughput" destroys the exact guard protecting correctness. Only remove it if the **business invariant and consistency contract are redesigned**—for example, moving serialization into a proven single-writer log.

### 13.3. Pick Consistency from Real Requirements

Do not default every conditional write to `LOCAL_SERIAL`/`LOCAL_QUORUM` if the cluster accepts multi-DC writes, experiences cross-region failovers, and requires global exclusivity. Check per-DC RF, cross-region consistency policies, latency, and concurrent multi-DC write tests.

## 14. Observing LWT and Identifying Contention

Useful metrics and logs:

| Signal | Meaning | How to use |
| --- | --- | --- |
| `lwt_attempts_total` | Conditional statement calls | Spot workload/retry spikes |
| `lwt_applied_total` | `[applied]=true` counts | Track successful condition executions |
| `lwt_not_applied_total` | `[applied]=false` counts | Track conflicts, duplicates, unmet conditions |
| `lwt_unknown_total` | Timeouts/disconnects with unknown outcome | Monitor reconciliation and idempotency needs |
| `lwt_latency_p50/p95/p99` | Java-side CAS latency | Compare against SLOs and regular writes |
| `lwt_retry_attempts` | Actual retries and exhausted budgets | Prevent retry storms |
| `paxos_contention/serial_errors` | Contention / serial quorum failures | Diagnose hot partitions and cluster health |
| `coordinator_timeout/unavailable` | Missing replica responses per policy | Never assume writes rolled back |
| `request_dedupe_hits` | Retries sharing an operation ID | Evaluate marker retention windows |
| `repair/replica_lag` | Data and topology health | Separate consistency issues from app bugs |

Exact Cassandra/driver metric names vary by version and monitoring stack; the table gives **recommended application-level logical names**, not guaranteed built-in APIs. Never expose raw `sku`, `request_id`, or tenant/user IDs as high-cardinality metric labels; use controlled tracing/logging with sensitive fields redacted.

### 14.1. Logging an Attempt Meaningfully

```text
operation=reserve-stock
operationId=R42
partitionClass=inventory
expectedVersion=7
writeCL=LOCAL_QUORUM
serialCL=LOCAL_SERIAL
attempt=1
outcome=UNKNOWN
elapsedMs=...
reconciliationStatus=PENDING
```

Never log full tokens, credentials, or PII. On timeout, log `UNKNOWN` rather than `FAILED` when outcome is unverified. On `[applied]=false`, distinguish **normal version conflicts** from **payload conflicts** or retries of a prior operation.

## 15. Testing Conditions and Distributed Failures

Unit-testing a Java version-increment function does not solve the distributed problem. Run integration tests on an authorized staging/test Cassandra cluster matching your data model, RF/DC layout, and consistency contracts.

| Scenario | Setup | Acceptance criteria |
| --- | --- | --- |
| First `IF NOT EXISTS` | Row absent | `[applied]=true`, one row created |
| Second `IF NOT EXISTS` | Same key, matching payload | `[applied]=false`; app may return prior result |
| Duplicate ID, altered payload | Same request ID, different amount | Conflict raised; never pick a payload randomly |
| `IF EXISTS` on missing row | UPDATE absent row | `[applied]=false`; no unintended upsert |
| Matching `IF version` | Row version=7 | Updates to version=8, `[applied]=true` |
| Stale `IF version` | Row version=8, expected=7 | `[applied]=false`; row untouched by stale request |
| Two writers, same version | Parallel barrier at expected=7 | At most one CAS applies 7→8 |
| Many distinct requests | 100 workers contending on one SKU | Zero oversell; measure conflicts and p99 |
| Rogue writer without `IF` | Inject unconditional UPDATE | Test exposes invariant violation; block path |
| Post-commit timeout | Proxy drops ACK after LWT commits | API holds UNKNOWN, never double-deducts |
| Same-ID retry | Same operationId after timeout | Dedupe/ledger/state reconciles; no duplicate |
| Insufficient serial quorum | Replicas unavailable | LWT returns error/timeout per policy; no downgrade |
| `LOCAL_SERIAL` multi-DC | Callers across real DC topology | Never assume global exclusivity; verify policy |
| TTL / tombstones | Expired marker or DELETE | Exposes re-claim hazard; tune retention |
| Partial workflow | Claim succeeds, crash before cross-partition effect | Reconciles cleanly; no false completion |
| Batch / transaction boundary | Two partitions in money transfer | Never claim all-or-nothing from two LWTs |
| Driver retry policy | Inject network errors | Never retries unkeyed non-idempotent effects |
| Null / wrong-type version | Missing version or type mismatch | Never silently coerce null/missing to version=0 |

### 15.1. Two-Writer CAS Test

```text
Given:
    sku=sku-42
    available=1
    version=7

When:
    Writers A and B both read version 7
    both run:
      UPDATE inventory SET available=0, version=8
      WHERE sku=sku-42 IF version=7

Then:
    applied(A) + applied(B) == 1
    final.available == 0
    final.version == 8
    never two successful business confirmations
```

Use a barrier to create a real race; running A then B sequentially does not test contention. Also test write timeouts leaving one writer with unknown outcome, and test rogue unconditional updates to verify protocol boundaries.

### 15.2. Post-Commit Timeout Test

```text
Given:
    operationId=R42
    sku=sku-42
    available=3
    version=7

When:
    LWT commits available=2, version=8
    response is dropped before Java sees it
    client times out
    same operationId=R42 is retried

Then:
    must NOT deduct again from 2 down to 1
    app returns UNKNOWN/PENDING while unverified
    if ledger proves R42 applied:
      return saved result without re-executing effect
```

**Crucial point:** If Java only sees `version=8`, it cannot tell R42 apart from a competing writer. You need an operation identity/ledger with suitable consistency/read policies, or hold `UNKNOWN` until verified.

## 16. Hands-On Exercises

**Context:** A Java Order Service uses Cassandra for per-SKU stock. MongoDB holds orders, Redis caches stock, Neo4j tracks product–customer relationships, and Cassandra also maintains a request-claim table. Two API instances can concurrently try to reserve the final item.

### Exercise A — Comparing Conditional and Unconditional Writes

1. Create `inventory_by_sku` with `available` and `version`.
2. Write a regular `SELECT → UPDATE` flow and demonstrate the race when `available=1`.
3. Switch to `UPDATE ... IF version=?` and inspect `[applied]`.
4. Explain why merely raising read/write consistency levels on two separate statements does not create CAS.
5. Demonstrate what breaks if another service still runs unconditional UPDATEs.

### Exercise B — Java Driver 4

Implement a repository exposing:

```text
createSkuIfAbsent(sku, initialStock)
reserveIfVersion(sku, quantity, expectedVersion)
findInventory(sku)
```

Requirements: prepared statements, exact Java/CQL type bindings, `LOCAL_QUORUM` and topology-matched serial consistency, reading `[applied]`, separating `NOT_APPLIED` from `UNKNOWN`, and bounded retries.

### Exercise C — Post-Timeout Idempotency

Add `operationId` and `payloadFingerprint`. Simulate a successful CAS whose ACK drops. Explain:

- Why retrying by **re-reading the new version and subtracting again** is wrong.
- When retrying with the same expected version is side-effect-safe yet still insufficient to distinguish success from conflict.
- Why an `IF NOT EXISTS` claim in a **different partition** does not automatically sync with the inventory update.
- What ledger/outbox/reconciliation or alternative design guarantees at most one reservation for R42.

### Exercise D — Multiple Datacenters

Simulate RF=3 in `dc1` plus a second datacenter. Compare `LOCAL_SERIAL`/`SERIAL` and `LOCAL_QUORUM`/`QUORUM` in scope and availability. When two writers in two DCs claim a global resource, define a **topology-tested** consistency policy before promising global uniqueness.

### Exercise E — Measuring Contention and Trade-Offs

Run 100 Java workers contending on a single SKU:

```text
casAttempts
casApplied
casNotApplied
unknownOutcomes
retryCount
latencyP50/P95/P99
coordinatorTimeouts
businessEffectsApplied
stockRemaining
```

Scale up worker counts, measure p99 and conflict rates, and compare against a single per-SKU owner queue model. Never optimize throughput by deleting CAS.

**Grading criteria:** Solutions must enforce **conditions inside Cassandra**, set proper serial/write consistency, handle `[applied]` and timeouts, keep row/partition boundaries distinct from multi-store workflows, and include concurrency tests confirming invariants hold.

## 17. Common Mistakes

1. **Assuming UPDATE checks row existence by default.** Cassandra UPDATE uses upsert semantics; use `IF EXISTS` when existence is required.
2. **Using SELECT → Java `if` → regular UPDATE.** Races between read and write.
3. **Using `QUORUM` alone thinking you have CAS.** Regular consistency does not evaluate conditions.
4. **Confusing `LOCAL_SERIAL` with `LOCAL_QUORUM`.** One governs the serial/Paxos phase; the other governs regular reads/writes.
5. **Treating `[applied]=false` as a network error.** It is a deterministic unmet-condition outcome.
6. **Treating timeout as definite non-commit.** Responses can drop after applying.
7. **Retrying by recalculating balances/stock from the new version for the same request.** Can double-deduct or double-credit.
8. **Lacking operation identities.** Cannot distinguish an already-committed request from a competing writer.
9. **Assuming `IF NOT EXISTS` on `user_id` enforces unique emails.** Claim key does not match the invariant.
10. **Putting all claims into one global partition.** Creates hotspots and tanks throughput.
11. **Mixing LWT and non-LWT on the same row.** Unconditional writers break the protocol.
12. **Assuming multi-partition conditional batches are SQL transactions.** Wrong scope.
13. **Using counters for row-style CAS versions.** Counters have different mutation/retry semantics.
14. **Setting dedupe marker TTL too short.** Delayed retries reclaim expired IDs.
15. **Weakening serial consistency during outages without updating the contract.** Breaks exclusivity.
16. **Reading from an arbitrary replica after timeout as proof.** Must consider read policies and in-flight LWTs.
17. **Failing to measure latency and conflicts.** LWT adds overhead, especially on hot partitions and multi-DC.
18. **Assuming LWT atomically sends emails or updates Redis/MongoDB.** No cross-store transactions exist.
19. **Relying on docs for a different version than deployed.** CQL/driver/transaction features evolve.
20. **Skipping lost-ACK and concurrent-writer tests.** Happy paths do not prove invariants.

## 18. Pre-Production LWT Checklist

- [ ] Business invariant and protected partition/row clearly defined.
- [ ] Regular operations (`SELECT/UPDATE`) kept distinct from conditional CAS (`IF`), never stitching statements into fake transactions.
- [ ] Appropriate condition (`IF NOT EXISTS`, `IF EXISTS`, `IF state`, or `IF version`) selected.
- [ ] Schema carries explicit versions and data types, preventing null/missing skew.
- [ ] All writers to the row/aggregate obey the same protocol; no rogue unconditional UPDATEs.
- [ ] Java Driver uses prepared statements, proper type bindings, and inspects `[applied]`.
- [ ] Regular CL and serial CL configured and verified against RF/DC and failure models.
- [ ] `LOCAL_SERIAL` in one DC never assumed to guarantee global exclusivity across DCs.
- [ ] Retries carry stable operation IDs, payload fingerprints, ledger/reconciliation, and bounded backoff/deadlines.
- [ ] Post-send timeouts classified as `UNKNOWN`, never as `NOT_APPLIED`.
- [ ] Writing a claim in another partition never treated as committing the business effect.
- [ ] Transactions/outbox/sagas or another model chosen when workflows span partitions/stores.
- [ ] Non-idempotent counter updates never used for balance/inventory invariants.
- [ ] Dedupe marker TTL/tombstone/repair retention covers full replay windows.
- [ ] Tests cover concurrent version contention, conflicts, post-commit timeouts, failovers, and lost quorums.
- [ ] Monitoring tracks LWT p95/p99, conflicts, unknown outcomes, retries, serial errors, and hot partitions.
- [ ] Never silently strip `IF` or downgrade consistency under cluster load.
- [ ] Verified exact Cassandra version, Java Driver, and actual enabled transaction capabilities.
- [ ] Request IDs, tenants, and PII kept out of high-cardinality metric labels and secret logs.
- [ ] Clear reconciliation/recovery and source of truth when state diverges across Cassandra, MongoDB, Redis, and Neo4j.

## 19. References and Further Reading

- **Apache Cassandra CQL / Data Manipulation:** `https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html` — `IF` syntax for `INSERT`/`UPDATE`/`DELETE` and CQL limits.
- **Apache Cassandra Guarantees:** `https://cassandra.apache.org/doc/stable/cassandra/architecture/guarantees.html` — consistency, durability, and LWT models.
- **Apache Cassandra Java Driver 4 API (Statement):** `https://apache.github.io/cassandra-java-driver/4.19.0/api/com/datastax/oss/driver/api/core/cql/Statement.html` — driver-level regular and serial consistency configuration.

Check documentation matching **the exact Cassandra and driver versions you run**, especially for newer transaction features, conditional batches, multi-DC behavior, and Paxos optimizations.

**Conclusion:** Cassandra Lightweight Transactions provide **"check a condition against current state, and write only if it holds"** using CQL `IF` backed by Paxos/serial consistency. They shine for **unique key claims, state transitions, and optimistic version CAS**. To apply them safely in Java NoSQL systems, account for **partition scope, contention overhead, regular vs. serial consistency, `[applied]` semantics, and ambiguous post-timeout outcomes**. Whenever business logic spans multiple partitions or MongoDB/Redis/Neo4j, pair them with authoritative sources, idempotency, and reconciliation—never pretend a single LWT statement is a general distributed transaction.
