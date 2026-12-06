# Designing Concurrent Update Operations Without Lost Updates

## Practice Objectives

A Java application can receive multiple concurrent requests editing the same record: two browser tabs, two service instances, a background job, and an active user. If each reads an old snapshot and writes back the whole record, an earlier write can be silently overwritten by a later one with no error reported.

This integrated lab designs study-plan updates on an entity with multiple related fields. We use MongoDB as the primary Java example, then compare how update conditions are protected using Redis, Cassandra, and Neo4j. The goal is a clear contract: which operations apply, which are rejected, and what to do if responses are lost.

After this lesson, you will be able to:

- Identify lost updates and separate them from duplicate writes or crash-induced data loss.
- Choose among atomic arithmetic updates, optimistic concurrency, and appropriately locked transactions.
- Design versions, conflict outcomes, idempotency keys, and retry policies.
- Protect invariants within an aggregate and recognize boundaries when invariants span multiple entities.
- Verify behavior with genuinely concurrent requests rather than sequential tests alone.

## 1. Scenario: Two Users Editing One Plan

A weekly plan contains:

```json
{
  "planId": "plan-42",
  "tenantId": "tenant-a",
  "title": "Ôn tập Java",
  "targetMinutes": 300,
  "completedMinutes": 120,
  "version": 7
}
```

Business invariant:

```text
0 <= completedMinutes <= targetMinutes <= 10080
```

10,080 is the number of minutes in a week in this plan model. Titles must stay within valid lengths, and versions must be non-negative integers within the chosen numeric type's bounds.

Suppose two users both read version 7:

| Time | User A | User B |
|---|---|---|
| t1 | Reads completed = 120, old title | Reads completed = 120, old title |
| t2 | Logs progress, wants completed = 150 | Renames title |
| t3 | Writes full record with completed = 150 | |
| t4 | | Writes stale full record with new title and completed = 120 |

The progress A just recorded disappears. Even if the database executed each write atomically, the bug lies in the gap between the stale read and the subsequent write.

This is a lost update. It differs from:

- **Duplicate writes:** the same progress-increment request applies twice after retries.
- **Crash data loss:** an acknowledged write vanishes after a hardware failure or failover.
- **Write skew:** operations modify different entities yet jointly violate a shared invariant.

A sound design must state clearly which problem it solves. Version/CAS alone does not solve every item on that list.

## 2. Lock Down the Update Contract

We define an operation updating all related state:

```text
UpdatePlan(
    tenantId,
    planId,
    expectedVersion,
    newTitle,
    newTargetMinutes,
    newCompletedMinutes,
    operationId
)
```

Contract:

1. Apply only if the matching tenant/plan currently has `version = expectedVersion`.
2. New values must satisfy invariants; validate before sending writes.
3. If applied, all updated fields commit together and `version` increments by exactly one.
4. If the condition no longer holds, leave the entity unchanged and return a non-applied outcome.
5. `operationId` identifies one logical request within a documented window; `version` and `operationId` serve distinct roles.
6. Every writer, including ops scripts and background jobs, must follow the same version rule.

Rule six often decides correctness. If a background job updates progress without bumping `version`, users holding the old version can still overwrite that change.

### How Should Versions Be Managed?

Versions can be monotonic integers or fresh tokens per change. In the primary example, we use 64-bit integers:

- Initialize as `0L` in BSON for consistent typing.
- Increment `version` on every accepted change.
- Never let clients pick arbitrary versions; clients send only the version they read.
- Check for overflow before incrementing.
- Never delete and recreate the same ID resetting `version` back to 0 while stale clients might still submit updates. Use a fresh generation ID or avoid reusing `planId`.

Versions only work when tied to the protected state. A coarse `updatedAt` timestamp or clocks across servers cannot reliably substitute for versions.

## 3. Choosing Mechanisms by Operation Semantics

| Request type | Usually appropriate mechanism | Additional checks needed |
|---|---|---|
| Increment a value by delta | Database atomic increment | Bounds invariants, retry idempotency |
| Save an edit based on read data | Version-based CAS | Conflict handling and user merge flow |
| Check then edit multiple dependent fields | Aggregate-wide CAS or transactional locking | All writers share the same protection boundary |
| Edit multiple entities sharing an invariant | Suitable transactions/coordinators or aggregate redesign | Actual isolation, lock ordering, cross-system errors |

### 3.1. Never Turn Increments into Read-Then-Write

For "add 10 minutes", the natural semantics are a delta:

```text
completedMinutes := completedMinutes + 10
```

When the database supports atomic increments, let the database compute the sum. Never read `120`, add in Java, and issue an unconditional write for `130`.

Still, atomic increments can breach `completed <= target` unless bounds are checked in the same command. They can also double-apply if the same request retries after a timeout.

### 3.2. Never Blindly Re-Apply Stale Edits After Conflicts

For "save the edit I saw", CAS fits better. If the version shifted, the application should re-read and let the user or domain logic resolve the merge.

A common anti-pattern reads the new version and slaps it onto the old payload to retry. That merely turns a silent lost update into a lost update one round-trip later.

## 4. Primary Example: MongoDB with Version and findOneAndUpdate

### 4.1. Document Model

Related fields live in one document. The API's `planId` serves as globally unique `_id` in the collection; `tenantId` is a mandatory authorization predicate on writes.

```javascript
{
  _id: "plan-42",
  tenantId: "tenant-a",
  title: "Ôn tập Java",
  targetMinutes: 300,
  completedMinutes: 120,
  version: NumberLong(7)
}
```

If plan IDs are unique only per tenant, use a deterministic composite `_id` or a matching unique index on `(tenantId, planId)`. Never assume `_id` is scoped per tenant automatically.

Because all fields reside in one document, filter evaluation and field updates execute atomically at the document boundary in MongoDB.

### 4.2. Conditional Update in Java

```java
import com.mongodb.ReadConcern;
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.FindOneAndUpdateOptions;
import com.mongodb.client.model.ReturnDocument;
import org.bson.Document;
import org.bson.conversions.Bson;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public final class PlanRepository {
    public record Change(
        String tenantId,
        String planId,
        long expectedVersion,
        String title,
        int targetMinutes,
        int completedMinutes
    ) {}

    public record Result(boolean applied, Document current) {}

    private final MongoCollection<Document> plans;

    public PlanRepository(MongoCollection<Document> plans) {
        this.plans = plans
            .withReadConcern(ReadConcern.MAJORITY)
            .withWriteConcern(WriteConcern.MAJORITY.withJournal(true));
    }

    public Result update(Change change) {
        validate(change);

        Bson filter = and(
            eq("_id", change.planId()),
            eq("tenantId", change.tenantId()),
            eq("version", change.expectedVersion())
        );

        Bson update = combine(
            set("title", change.title()),
            set("targetMinutes", change.targetMinutes()),
            set("completedMinutes", change.completedMinutes()),
            inc("version", 1L)
        );

        Document after = plans.findOneAndUpdate(
            filter,
            update,
            new FindOneAndUpdateOptions()
                .upsert(false)
                .returnDocument(ReturnDocument.AFTER)
        );

        return new Result(after != null, after);
    }

    private static void validate(Change change) {
        if (change.tenantId() == null || change.tenantId().isBlank()
                || change.planId() == null || change.planId().isBlank()) {
            throw new IllegalArgumentException("Missing identity");
        }
        if (change.expectedVersion() < 0
                || change.expectedVersion() == Long.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid version");
        }
        if (change.title() == null || change.title().isBlank()
                || change.title().length() > 160) {
            throw new IllegalArgumentException("Invalid title");
        }
        if (change.completedMinutes() < 0
                || change.completedMinutes() > change.targetMinutes()
                || change.targetMinutes() > 10_080) {
            throw new IllegalArgumentException("Invalid minute bounds");
        }
    }
}
```

This class illustrates CAS without `operationId` or idempotency receipts yet. The API layer must authorize callers against tenant/plan before calling the repository. Title length checks here use Java's `String.length()`; if products count visible grapheme clusters, use appropriate counting rules.

`after == null` means no document matched the full filter at execution time. The cause may be a shifted version, missing plan, or mismatched tenant. If performing a follow-up read to return detailed diagnostics, that read observes later state rather than an atomic snapshot of the prior update.

Never enable `upsert` on versioned edits: a stale update request must never conjure a new plan into existence.

### 4.3. What Happens When Two Users Edit Simultaneously?

```text
A: filter version = 7 -> matches -> writes fields and sets version = 8
B: filter version = 7 -> no longer matches -> document unchanged
```

The database never allows both updates to apply from the same stale version. B can fetch version 8 and inspect the diff, merging based on field semantics.

### 4.4. Write Concern Does Not Replace CAS

`majority` and `journal(true)` specify the acknowledgment durability requested in supported topologies. Verify replica set configuration, journaling, and target failure modes.

An unconditional write can still lose updates even after majority replica acknowledgment. Conversely, a correct CAS still requires appropriate durability policies if outcomes must survive crashes.

Never claim absolute zero-loss guarantees across arbitrary failures from a single driver setting. Document acceptable loss bounds and test recovery against real topologies.

## 5. MongoDB: Bounded Atomic Increments

If the API accepts a positive delta instead of a full replacement, check bounds and increment in one atomic command:

```javascript
// delta must be a validated positive integer.
db.plans.findOneAndUpdate(
  {
    _id: "plan-42",
    tenantId: "tenant-a",
    $expr: {
      $lte: [
        { $add: ["$completedMinutes", delta] },
        "$targetMinutes"
      ]
    }
  },
  {
    $inc: { completedMinutes: delta, version: NumberLong(1) }
  },
  { returnDocument: "after", upsert: false }
)
```

Every writer modifying `target` or `completed` must uphold the invariant and increment `version`. That way, full edits read before the increment are rejected by CAS.

This is not yet an "add exactly once" operation. Re-sending `delta = 10` in a separate call adds another 10. Driver retryable writes, when enabled and supported, operate at protocol scope; they do not deduplicate separate browser or service retries of the same business intent.

If business logic demands exactly-once increments within a retry window, add `operationId` and receipts as shown later.

## 6. Redis: Compare-and-Write Inside One Script

Redis can store a small aggregate as a JSON String. Retain the exact string read and replace only if the current string still equals the expected string.

```lua
-- KEYS[1]: plan key
-- ARGV[1]: exact raw JSON read earlier
-- ARGV[2]: Java-validated new JSON with incremented version

if #ARGV[1] == 0 or #ARGV[2] == 0
    or #ARGV[1] > 65536 or #ARGV[2] > 65536 then
    return 'INVALID_SIZE'
end

local current = redis.call('GET', KEYS[1])
if not current then
    return 'MISSING'
end

if current ~= ARGV[1] then
    return 'CONFLICT'
end

redis.call('SET', KEYS[1], ARGV[2], 'KEEPTTL')
return 'UPDATED'
```

The script prevents other clients from interleaving between check and write on the executing node. Only one write executes at the end after checks; this is deliberate because Lua does not auto-roll back earlier writes if a later command errors.

Key requirements to uphold:

- Readers retain exact raw JSON for preconditions rather than parsing and re-serializing with altered field order.
- New payloads must carry the bumped version and satisfy invariants; all writers must share the same rules.
- Wrong Redis key types raise data errors, never `MISSING`.
- `KEEPTTL` requires Redis support and preserves existing expiration rules. Long-lived plans need proper durability and lifecycle policies rather than arbitrary short TTLs.
- In Redis Cluster, keys inside one script must satisfy single-hash-slot rules. A single-key script does not provide multi-slot transactions.

If using `WATCH`/`MULTI`/`EXEC`, watch and execute on the exact same connection; treat aborted transactions from watched key edits as conflicts. Never replace conditional scripts/transactions with separate `GET` then `SET` calls from Java.

Receiving `UPDATED` proves execution on the handling node, not that data is fsynced or guaranteed to survive arbitrary failovers. Replication, AOF/RDB, and ack policies must be evaluated separately.

## 7. Cassandra: LWT Instead of Unconditional Overwrites

In Cassandra, standard updates sharing a primary key resolve via write timestamps. They do not automatically reject edits built on stale versions.

A table for the aggregate:

```cql
CREATE TABLE learning.plans_by_id (
    tenant_id uuid,
    plan_id uuid,
    title text,
    target_minutes int,
    completed_minutes int,
    version bigint,
    PRIMARY KEY ((tenant_id, plan_id))
);
```

CAS operation:

```cql
UPDATE learning.plans_by_id
SET title = ?,
    target_minutes = ?,
    completed_minutes = ?,
    version = ?
WHERE tenant_id = ? AND plan_id = ?
IF version = ?;
```

Java computes `newVersion = expectedVersion + 1` after checking overflow and validating new state. `IF version = ?` triggers LWT instead of relying on a separate prior read.

Statement configuration snippet with matching driver API:

```java
BoundStatement bound = preparedCas.bind(
    newTitle, newTarget, newCompleted, newVersion,
    tenantId, planId, expectedVersion
).setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
 .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

ResultSet result = session.execute(bound);
boolean applied = result.wasApplied();
```

This example assumes conditional updates stay scoped to one datacenter. Multi-datacenter deployments with distributed writers must choose serial and write consistency levels matching required guarantees; never copy `LOCAL_SERIAL` claiming global consistency semantics.

Rules to follow:

- Every writer updating protected fields must participate in the LWT/version protocol. Never mix unconditional overwrites on the same state expecting CAS to stay intact.
- Check `[applied]` or `wasApplied()`; a call returning without transport errors does not prove the condition applied.
- LWT adds coordination latency and suffers under contention. Measure latency and conflict rates before using on hot keys.
- Never treat Cassandra counters as ordinary integer columns here and slap `IF version` onto them. Counters have dedicated rules and retry hazards.
- The condition guards one aggregate per primary key; it does not create consistent transactions across arbitrary other partitions.

After a timeout, retrying the same CAS can return `applied = false` because the first attempt succeeded and bumped the version. Never interpret every `false` result as proof the original attempt never ran. Use tokens/receipts or reconciliation if the API must return the exact original outcome.

## 8. Neo4j: Acquire a Lock Before Checking Version

In graphs, updating node properties can also lose updates if the app reads values and writes back stale derived state.

First, constrain node identity unambiguously. In Neo4j versions supporting this syntax:

```cypher
CREATE CONSTRAINT study_plan_key IF NOT EXISTS
FOR (p:StudyPlan)
REQUIRE (p.tenantId, p.planId) IS UNIQUE;
```

A conditional update pattern takes a write lock on the node before reading `version` to decide:

```cypher
MATCH (p:StudyPlan {tenantId: $tenantId, planId: $planId})
SET p._cas_lock_ = true
REMOVE p._cas_lock_
WITH p
WHERE p.version = $expectedVersion
SET p.title = $title,
    p.targetMinutes = $targetMinutes,
    p.completedMinutes = $completedMinutes,
    p.version = p.version + 1
RETURN p.planId AS planId,
       p.version AS version,
       p.targetMinutes AS targetMinutes,
       p.completedMinutes AS completedMinutes
```

`_cas_lock_` is a reserved technical property. Setting and removing a dummy property acquires a write lock on the node held for the transaction's duration. Version is checked after locking. Before sending the query, Java still validates new state and version bounds.

Run the entire query inside one write transaction and consume results before closing it. Never split locking, checking, and updating into separate committed requests. If zero rows return, the business update did not apply; handle missing nodes vs. conflicts per contract.

Never assume an arbitrary `WHERE version = ... SET ...` query equals CAS without understanding when properties are read and locks acquired. For direct self-referential expressions like `SET p.completedMinutes = p.completedMinutes + $delta`, Neo4j acquires property-update locks; however, that does not guard invariants read across multiple nodes or earlier checks.

Driver-managed transactions can retry callbacks on retryable errors. Callbacks must never send emails, charge external accounts, or push notifications directly if those side effects cannot tolerate re-execution.

## 9. Idempotency: Never Apply the Same Request Twice

Version answers: "Is the data snapshot I based this edit on still current?"

OperationId answers: "Has this logical request already been processed, and what was its outcome?"

These two questions complement each other. For example, a progress increment may commit while its response drops; retrying with the same `operationId` must return the stored outcome instead of adding again.

### 9.1. What Must a Receipt Contain?

```json
{
  "tenantId": "tenant-a",
  "operationId": "op-81",
  "planId": "plan-42",
  "requestHash": "hash-of-canonical-request",
  "outcome": "APPLIED",
  "resultVersion": 8,
  "result": {
    "targetMinutes": 300,
    "completedMinutes": 150
  },
  "expiresAt": "end-of-idempotency-window"
}
```

The hash binds to the canonicalized request: tenant, resource, operation type, `expectedVersion` if present, and mutation fields. Same `operationId` with a different hash must be rejected; never return an old request's outcome for a different request.

Canonicalization needs deterministic rules rather than hashing raw client JSON whose field orders or numeric formats might vary. Hashes verify content equivalence; they do not replace authentication and authorization.

### 9.2. State Changes and Receipts Must Be Coordinated

A broken pattern:

```text
1. Increment progress succeeds.
2. Process crashes.
3. Receipt not written yet.
4. Retry sees no receipt and increments again.
```

With MongoDB in transaction-capable topologies, place both plan mutation and receipt insert inside one transaction. Create a unique index on the receipt key pair:

```javascript
db.operation_receipts.createIndex(
  { tenantId: 1, operationId: 1 },
  { unique: true }
)
```

Conceptual flow:

```text
Begin transaction
    If receipt exists:
        compare requestHash
        return stored outcome if hash matches
    If absent:
        execute conditional update
        store receipt with outcome per contract
Commit transaction
```

All MongoDB operations must pass the same transaction `ClientSession`. Placing calls next to each other in one Java method does not create a transaction.

When two requests with the same `operationId` race, handle unique index and transaction write conflicts cleanly: the losing branch aborts and reads the winner's receipt or retries per policy. Never catch duplicate-key errors and assume success without checking hash and stored outcome.

If commit yields an unknown outcome, use your driver's transaction/commit retry handling for your driver version and reconcile via `operationId`. Never mint a new `operationId` merely because a reply went missing.

Transaction callbacks can execute multiple times. Keep only retry-safe operations inside; express external side effects via an outbox written inside the transaction and processed separately with deduplication.

### 9.3. Storing Receipts in Other Models

| Store | Design direction to evaluate | Limits that must be proven |
|---|---|---|
| Redis | Bundle state and bounded recent receipts in one value via conditional replace; or design a matching script | Size bounds, single-slot rule if multi-key, no Lua rollback, persistence, and retention window |
| Cassandra | Co-locate condition and coordination state inside matching partition/LWT boundaries | Do not assume cross-partition batches give isolated idempotency transactions |
| Neo4j | Write receipt node/properties in the same transaction as changes; unique constraint on operationId | Locking, constraint conflicts, and callback retries |

These are design directions, not interchangeable guarantees usable without testing. In particular, writing business data and receipts in two non-atomic commands always leaves a crash gap.

### 9.4. Bounded Idempotency Windows

If receipts expire after 24 hours, the API cannot promise returning old outcomes a month later. Requests arriving outside the window need explicit policies: reject, reconcile, or consult a longer-lived history store.

Receipt TTLs and cleanup rules vary by store. Never rely solely on whether a receipt still sits in memory or just got purged as the business deadline definition; store and check explicit timestamps when required.

A `lastOperationId` field on the plan only tracks the latest edit. After a few subsequent updates, it cannot answer for older operation IDs. A dedicated receipt collection solves history within the chosen retention window.

## 10. Classifying Outcomes and Retries

An API can expose these statuses:

| Outcome | Meaning | Action |
|---|---|---|
| `APPLIED` | Evidence shows the mutation applied under required ack level | Return new version and result |
| `REPLAYED` | Valid matching receipt found for same request | Return stored result without re-applying |
| `NOT_APPLIED` | Current state precondition disallowed application | Re-read/merge or return conflict |
| `INVALID` | Invalid payload or violated invariant | Fix request, never retry as-is |
| `OUTCOME_UNKNOWN` | Insufficient evidence due to network/commit error | Reconcile by `operationId`, handle within deadline |

Never translate timeouts into `NOT_APPLIED`. Insufficient replication acks also do not mean writes rolled back.

### When Is Retrying Safe?

Retry transient errors up to max attempts, overall deadline, and jittered backoff. Keep `operationId` and logical request content unchanged.

On version conflicts, retry only after re-reading and recomputing per allowed semantics. If recomputation alters request content, follow appropriate `operationId` rules; never reuse an idempotency key with a different payload/hash.

- A delta increment may recompute over fresh state if business rules permit and deduplication holds.
- A title rename may merge if confirmed the user's target fields stayed untouched.
- A full edit modifying both `target` and `completed` should not auto-overwrite without resolving concurrent edits.

Set contention caps: if many callers contend on one version, continuous read-and-retry loops amplify load storms. After bounded attempts, return conflict clearly or switch to product-appropriate serialization.

## 11. Multi-Entity Invariants: Single-Record CAS Is Not Enough

Suppose each plan has its own CAS, yet a team rule states total `targetMinutes` across all plans cannot exceed 1,000 minutes.

Two requests can interleave:

```text
A reads total = 900, increases plan X by 80.
B reads total = 900, increases plan Y by 80.
A's CAS on X succeeds.
B's CAS on Y succeeds.
New total = 1060.
```

Neither X nor Y suffered a lost update, yet the shared invariant broke. You need a shared coordination point—such as a team budget aggregate conditionally updated by both operations—or transactions/locking with sufficient isolation.

Never assume every transaction prevents write skew. For instance, snapshot-based transactions reading disjoint sets and writing distinct documents may need a shared guard record to force a conflict. Analyze your store's actual isolation guarantees and access flow.

When locking multiple records/nodes, acquire locks in a consistent order to reduce deadlocks and retry aborted transactions cleanly. In Cassandra, evaluate co-locating coordinating aggregates into one partition; in Redis Cluster, never assume Lua bypasses slot boundaries; across heterogeneous stores, design compensation/outbox/reconciliation flows.

Leased distributed locks do not solve everything either: a paused process can wake up after its lease expired. If using leases, target resources need fencing tokens to reject stale writers where appropriate. Never add distributed locks for single-record CAS where the database already provides it.

## 12. Lab Scenarios and Verification Criteria

### 12.1. Staging Real Contention

Use two connections or two Java instances. Have both read the same version, then synchronize at a barrier/latch before writing simultaneously. Sequential runs never exercise the race window that causes lost updates.

| Scenario | Required observation |
|---|---|
| Two edits with same expectedVersion | Exactly one applies; the other is rejected |
| 100 edits with same expectedVersion | At most one transition from that version; every outcome classified |
| Progress incremented first, stale full edit arrives later | Stale edit rejected; progress does not revert |
| Target lowered below completed | Request rejected; stored state unchanged |
| Business values revert to earlier numbers | Version still advanced; client holding older version rejected |
| Background writer edits data | Background writer also checks and bumps version per contract |

### 12.2. Retries and Receipts

Simulate lost replies after writes commit. Re-send the same `operationId` and `requestHash`:

- Stored outcome is returned if a valid receipt exists.
- Progress increments never apply twice.
- Same `operationId` with altered payload is rejected.
- Requests outside the idempotency window follow documented policy.
- If receipts are missing or history is insufficient, the app never invents a success/failure claim without evidence.

With 100 valid delta operations—each carrying a distinct `operationId` and intentionally re-sent multiple times—the final total gain must equal the sum of uniquely applied deltas, provided `target` bounds are not hit. Seed sufficient headroom so expected totals are not obscured by bound rejections.

### 12.3. Testing Transaction Boundaries and Crashes

Simulate process crashes at key points: before write, after write before reply, during commit, and after commit before returning HTTP responses. For receipt-backed designs, verify business data and receipts either appear together or are absent together per transaction guarantees.

Where a model lacks direct atomic guarantees, reports must show how intermediate states are detected and healed. Never present one happy-path run claiming no failure gaps exist.

Test multi-entity invariants separately. Passing single-record CAS suites does not prove absence of write skew.

### 12.4. Monitoring Under Load

Measure at least applied rates, conflicts, retries, replays, unknown outcomes, and p95/p99 latency. Track hot-key contention, transaction durations, and deadlocks/timeouts per store.

Never use `planId` or `operationId` as unbounded metric labels. Place them inside controlled logs/traces per data and privacy policies.

## 13. Deliverables

The lab submission must include:

1. Definition of aggregate, invariants, and all participating writers.
2. Contracts for `expectedVersion` and `operationId`, including receipt retention window.
3. Working CAS implementation on the chosen store verifying non-applied outcomes.
4. Handling for timeouts, unknown commits, and multi-layer retries.
5. Multi-connection contention harness and evidence of zero lost updates.
6. Durability analysis kept distinct from update atomicity and consistency.
7. Boundaries the design does not protect automatically, especially multi-entity invariants and external side effects.

A design succeeds when readers can answer: which condition is checked atomically with the write, which writers could invalidate it, how repeated requests are recognized, and what evidence the application consults when the network goes silent. Those answers keep Java NoSQL access accurate under concurrent updates.