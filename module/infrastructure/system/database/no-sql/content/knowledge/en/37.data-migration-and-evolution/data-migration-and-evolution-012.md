# Rollback Plans and Post-Cutover Data

Migrating a NoSQL database from an old cluster to a new cluster typically pivots around a moment called **cutover**: the application begins reading from or writing to the new target. Before cutover, the old system is usually the authoritative source; after cutover, data **continues mutating** on the new system. Those ongoing mutations are precisely what make "rolling back" far more complex than changing a connection string back.

For example, an e-commerce system cuts over from cluster A to cluster B at 10:00:

```text
09:59:58  B is reconciled against checkpoint W0 of A.
10:00:00  API starts writing to B.
10:00:02  Order O-1001 is created on B.
10:00:03  Payment P-1001 is confirmed on B.
10:00:05  B starts timing out.
10:00:06  On-call team wants to route traffic back to A.
```

If A still only holds data up to W0, **O-1001 and P-1001 do not exist in A yet**. Switching the router immediately back to A can cause users to lose sight of confirmed orders, workers to double-charge payments, caches to serve corrupted state, or stale CDC events to overwrite newer outcomes. Meanwhile, if both A and B accept writes without clear ownership, the two stores will create conflicting states.

This lesson in **Database No SQL → Data Migration and Evolution** focuses on designing **rollback/backout plans**, handling **post-cutover data mutations**, and choosing between rollback, roll-forward, or freezing writes. The goal is to restore service **without trading data safety for a quick green health check**.

> **Key takeaway:** a rollback is safe only when you can prove that writes accepted after cutover are **preserved, replayed idempotently with exact business effects, or handled under an explicitly approved business decision**. "Pointing DNS back to the old servers" does not satisfy that requirement.

---

## 1. Learning Objectives

After this lesson, you should be able to:

- Distinguish **application rollback**, **traffic rollback**, **data rollback**, **backup restore**, and **roll-forward**.
- Pinpoint the exact cutover boundary and the **authoritative source** in every phase.
- Account for everything generated post-cutover: inserts, updates, deletes, TTLs, transactions, outboxes, CDC, caches, and external side effects.
- Design **write fencing / ownership epochs** to prevent two stores from accepting unauthorized concurrent writes.
- Build **reverse replication/CDC**, change journals, or reconciliation pipelines to carry deltas back from the new store to the old store when needed.
- Handle **UNKNOWN commit outcomes**, retries, duplicate deliveries, idempotency, out-of-order events, and conflicts.
- Identify schema/format changes that are **non-downgradable** or cannot be cleanly reversed.
- Establish checkpoints/watermarks and evidence-backed cutover and rollback gates.
- Reconcile counts, stable-key digests, revisions, tombstones, and business invariants before reopening writes.
- Build runbooks covering role separation, access permissions, stop conditions, acceptance gates, and fault-injection tests.
- Evaluate trade-offs across MongoDB, DynamoDB, Cassandra/ScyllaDB, Redis, and derived read models.

## 2. Terms You Must Keep Separate

| Term | Meaning | Never Equate With |
| --- | --- | --- |
| **Cutover** | Planned transfer of read/write serving authority | Data copy completion |
| **Application rollback** | Reverting application binaries/code | Reverting database data |
| **Traffic rollback** | Routing requests back to the old endpoint/cluster | Old cluster having all new writes |
| **Data rollback** | Restoring/reverting data to a defined state | Rolling back binaries or DNS |
| **Backout** | Controlled retreat from the new target | Flipping a feature flag |
| **Roll-forward** | Fixing the new target in place and continuing | Ignoring errors with no stop gate |
| **Reverse sync** | Propagating mutations from new target back to old source | Safe automatic bidirectional sync |
| **Recovery point** | Data point proven to be recovered | Timestamp when restore began |
| **Fence/epoch** | Mechanism blocking stale/wrong-generation writers | An in-memory boolean flag |
| **RPO** | Permissible data-loss bound | License to discard acknowledged writes |
| **RTO** | Target recovery-time bound | Merely bringing a process `UP` |

A document stating "5-minute rollback" without specifying rollback **of what** is rarely sufficient for production.

## 3. Timeline of a Migration

```text
                       CUTOVER
                          |
---------- A authoritative|B authoritative ------------------->
       snapshot W0        |    E1    E2    E3 ...
       catch-up           |    new writes on B

A: source of truth        |B: source of truth
B: copy / candidate      |A: old copy, unless reverse sync active
```

Every transition requires clear milestones:

- **T_prepare**: verify source and target.
- **T_snapshot**: take baseline copy.
- **W_base**: baseline copy watermark.
- **W_catchup**: how far target has applied source changes.
- **T_cutover**: switch authority and routing.
- **E_cutover**: write-authority generation/epoch.
- **T_decide**: decision point to stay on B or revert to A.
- **W_reverse**: how far A has received deltas from B.
- **T_resume**: reopen writes/read traffic on the chosen authority.

Never rely solely on wall-clock time. A milestone can be a commit sequence, oplog/resume token, per-partition offsets, or a **vector watermark**, because shards lack a single global order.

## 4. What Does Post-Cutover New Data Include?

It is not just `INSERT`.

An e-commerce system produces:

```text
Create order O1
Update order status PENDING -> PAID
Reserve inventory SKU-A
Insert payment-capture receipt
Delete a canceled draft order
Expire a session or idempotency key
Append outbox event
Acknowledge a consumer offset
Generate a refund
Send external webhook
```

When reverting to A, you must account for:

- Newly inserted records.
- Updates to pre-existing records.
- Hard deletes, soft deletes, and tombstones.
- Increments/decrements on counters.
- Conditional writes and CAS/LWT operations.
- Multi-object transactions.
- Idempotency receipts.
- Outbox and CDC event state.
- Projection, cache, and index mutations.
- TTLs and expiration timestamps.
- Effects **outside the database** such as payment captures, emails, webhooks, and shipments.

**You cannot roll back external side effects merely by copying database rows back.**

## 5. Classifying Rollback Paths

### 5.1. Application Rollback Only

While B remains authority and schema/data stay compatible, you can redeploy the prior Java build:

```text
App v2 -> App v1
Data still in B
```

Condition: app v1 must read/write the new data cleanly with compatible APIs, codecs, retry logic, and schema. Routing does not revert to A.

### 5.2. Traffic Rollback to A

```text
App -> B
     rollback routing
App -> A
```

Safe only when A already holds all required business state **up to the decision point**, or an explicit policy governs non-preservable changes. This is the core focus of this lesson.

### 5.3. Restoring B From an Old Backup

```text
B now -> B snapshot at T0
```

This loses writes between T0 and now unless backed by a journal, PITR, or replay. Backup restore is not application rollback.

### 5.4. Roll-Forward Fixing B

When A is too far behind, schemas cannot downgrade, or reverse deltas are impractical, fixing or scaling B in place can carry less risk than routing traffic back to A.

### 5.5. Temporary Write Freeze With Controlled Reads

When neither store's truth is established, entering **read-only / degraded mode** with explicit freshness notices is safer than letting both stores accept mutations during investigation.

## 6. Is a Change Actually Reversible?

Nothing is universally "rollbackable." Evaluate across layers:

| Layer | Easily Reversible Example | Hard to Reverse Example |
| --- | --- | --- |
| Application binary | Old image schema-compatible | Old code rejects new required fields |
| Connection routing | Repoint to A with complete state | A misses all post-cutover writes |
| Database schema | Adding an optional field | Dropping legacy fields unrecoverably |
| Data format | Dual-writing old and new formats | One-way rewrites, encryption, or codecs |
| Indexes | Dropping newly added indexes | Custom index/plugin-owned state |
| Partitioning | Same key semantics | Resharding under new key encoding |
| CDC | Replay from durable checkpoints | Log retention already expired |
| External APIs | Compensating notifications | Payment captures settled externally |
| Tenant isolation | Policy rollback | Cross-tenant data mixed or exposed |

A change only qualifies as "reversible" after a **reverse rehearsal**, not merely a paragraph on a wiki page.

## 7. Decision Question: What Are We Trying to Protect?

Every rollback decision must declare explicit invariants:

```text
No acknowledged order disappears.
No payment is captured twice.
No inventory reservation is applied twice.
No deleted user data resurrects.
No cross-tenant read is introduced.
All post-cutover operations are either preserved or explicitly reconciled.
```

Alongside:

- Approved RPO and RTO targets.
- Read-after-write and consistency contracts.
- Scope of affected tenants and collections.
- Auditability.
- Privacy and retention obligations.
- Downgrade and recovery compatibility.

Whenever trade-offs arise, the **data/business owner** must participate in the decision rather than letting operational commands silently break user guarantees.

## 8. Three Post-Cutover Operating Models

### Model A — Old Cluster Closed to Writes, No Reverse Sync

```text
A: immutable at W0
B: receives writes E1,E2,E3...
```

Pros: simple and avoids split-brain. Cons: as time passes, A quickly ceases to be an instant fallback. Returning to A requires rebuilding/replaying deltas or accepting a policy-approved recovery point.

### Model B — B Authoritative, Continuous Reverse Stream to A

```text
Clients -> B (only writer)
            |
            +--> B->A change stream
```

A stays close to B, yet still experiences **lag**. Rolling back requires fencing B, catching A up to the final boundary, and reconciling—never assume lag `0s` on a dashboard means every transaction committed on A.

### Model C — Dual-Write to A and B

```text
Clients -> logical write coordinator
              +-> A
              +-> B
```

High risk: partial writes, unknown timeouts, diverging order, missed deletes, and lack of atomic cross-store transactions. Never treat dual-write as an easy rollback silver bullet. If forced to use it, enforce outboxes, idempotency, receipts, and reconciliation.

## 9. Authoritative Source Must Be Unique per Business Key

Ideally:

\[
\forall k,t:\quad |\mathrm{AuthorizedWriters}(k,t)| \le 1
\]

At any point in time, each key/partition/tenant has at most one authoritative write path.

Authority can be split per tenant:

```text
Tenant T1 -> A
Tenant T2 -> B
```

but only when routing uses deterministic rules and clear versions/epochs without overlap. Check cross-tenant invariants and global unique IDs.

**Two clusters concurrently accepting writes for the same key without a conflict protocol creates data-layer split-brain**, even when each cluster individually reports healthy.

## 10. Cutover Barrier: The Concept

A **cutover barrier** is a coordination point establishing:

1. Writes before the barrier belong to the old authority.
2. Writes after the barrier belong to the new authority.
3. No group of writes falls into an "unowned" gap.
4. In-flight requests are resolved or backed by a durable journal.

Conceptual sequence:

```text
PREPARED
   -> DRAIN/REJECT OLD WRITES
   -> CONFIRM OLD COMMIT WATERMARK W0
   -> CATCH TARGET UP THROUGH W0
   -> VERIFY
   -> ADVANCE OWNERSHIP EPOCH
   -> OPEN NEW WRITES
```

Reads do not necessarily have to stop; fencing targets writes that could violate invariants. How a barrier is implemented depends on the service, router, and database—it is not a universal built-in primitive across NoSQL engines.

## 11. In-Flight Writes Are a Source of "Dangling" State

At 10:00:

```text
Request R1 sent to A at 09:59:59.900
Cutover router switched at 10:00:00.000
A commits R1 at 10:00:00.100
```

If W0 is taken at 10:00:00.000 while R1 commits slightly later, B can miss R1 unless A is properly drained and fenced.

You must:

- Stop admitting **new** writes to A.
- Track in-flight requests sent before the fence.
- Wait a bounded duration or classify outcomes.
- Inspect the authoritative commit journal/position.
- Catch B up through the final old-source watermark.
- Resolve `UNKNOWN` outcomes via `operationId`/receipts.
- Only then transfer write authority.

Never mistake an HTTP router switch timestamp for a database commit barrier if older writes can still finish committing afterward.

## 12. Write Fencing and Ownership Epochs

A generation-based authority design:

```text
Epoch 17: A owns tenant T1.
Epoch 18: B owns tenant T1.
```

Every mutation carries its expected epoch. The authority validates the epoch prior to commit wherever supported at that boundary.

Concept:

```text
write(orderId, expectedEpoch=18):
    if currentEpoch != 18:
        REJECT_STALE_WRITER
    else:
        apply conditional business update
```

Critical warning: if the epoch is just an in-memory variable in a Java process or stale cache, an old writer will bypass it. **Fencing must be enforced at the commit boundary or via an appropriately guaranteed coordination mechanism**, and every write path—APIs, workers, admin jobs, and CDC sinks—must honor it.

## 13. Leases Do Not Replace Fencing Tokens

A service holds a 30-second lease:

```text
A writer lease expires.
B starts writing.
A process paused by GC resumes, still believes it owns lease.
```

If A retains DB credentials and no fencing token is verified, A can commit stale writes long after B took over.

Better design:

- Monotonic epochs / fencing tokens.
- Target-side conditional rejection of stale epochs.
- Durable ownership state.
- Never share broad, unguarded credentials across competing writers.
- Account for clock skew and lease expiration.
- Test failovers and paused processes.
- Maintain audited manual override/administrative procedures.

**Lease-based leader election and write fencing are related requirements, not identical guarantees.**

## 14. Fence Every Old Write Path, Not Just HTTP Endpoints

In real production systems, writes arrive from:

```text
HTTP order API
Scheduled jobs
Payment callbacks
CDC consumers
Queue workers
Admin reconciliation scripts
Backfill jobs
TTL/lifecycle processors
Mobile offline sync
```

If you repoint only the order HTTP API while a payment webhook worker continues writing to A, A and B will diverge right after cutover.

Maintain a **writer inventory** per business key and verify each one:

| Writer | Before | After | Fence / Ownership Check |
| --- | --- | --- | --- |
| Order command API | A | B | Old epoch rejected |
| Payment webhook | A | B | Idempotent receipt |
| Inventory worker | A | B | CAS + fence |
| CDC read-model sink | A source | B source | Checkpoint migration |
| Backfill/admin script | Paused/restricted | Re-authorized | Zero stale writes |
| Mobile offline sync | A via API | B via API | Version/epoch check |

Without a writer inventory, you cannot prove the old cluster stopped receiving commits.

## 15. Routers and DNS Do Not Equal Data Ownership

Changing DNS, service discovery, connection URIs, or load balancers incurs propagation delays:

- Clients cache DNS records.
- Connection pools keep long-lived sockets open.
- Long-lived sessions stay pinned to A.
- Sidecars hold stale config.
- Retries hit cached old endpoints.
- Background jobs bypass the HTTP router.
- Multi-region propagation is non-simultaneous.

When the router "flipped" is not when **the old writer was actually fenced**.

Measure:

```text
requests to A after barrier
commits accepted by A after barrier
connections still open to A
applications using previous routing epoch
```

You need proof of **0 unauthorized old-epoch commits** in scope—not merely 99.9% of traffic hitting B.

## 16. The Rollback Window

Model:

```text
T_cutover ------------------ T_end_of_backout_window
             window W
```

During W, keep A recoverable (even if trailing deltas) and keep reverse sync/journals alive.

Window requirements:

- Old binaries and schemas remain compatible.
- Reverse change log / CDC retention remains adequate.
- Old cluster is not decommissioned.
- Backups and recovery KMS keys stay active.
- Data mappings remain reversible.
- Data correctness checkers remain running.
- Dual-cluster cost fits budget.

**Keeping A powered on for seven days does not give you a seven-day rollback window** if reverse CDC only retains one hour and new records can no longer transform backward.

## 17. Defining the "Last Safe Rollback Point"

A safe milestone description:

```text
Source A last verified baseline: W0
B accepted commits through: W_B
A reverse-applied through: W_A
Outstanding UNKNOWN operations: N
Outstanding unverified deletes: M
External reconciliation complete? Y/N
```

Traffic returns to A only when:

```text
W_A covers all required committed operations through W_B
AND ownership B is fenced
AND business reconciliation passes
AND A schema/security/read-write readiness passes
```

In multi-partition stores, do not compare `W_A >= W_B` as a meaningless scalar; verify per-partition/transaction-aware coverage or an equivalent consistent cut.

## 18. "Instant Backout" Usually Holds Only Before New Writes

Before B accepts mutations:

```text
A authoritative, B candidate.
```

A read-only routing trial can revert to A quite simply by switching reads back.

Once B has accepted authoritative writes:

```text
B authoritative, A stale.
```

Rolling back requires **a reverse migration** or an explicit RPO recovery decision—not an instant router toggle.

That is why canaries should progress through:

1. Shadow reads.
2. Read-only canary.
3. Bounded writes with authority and fencing.
4. Full cutover.

Each stage requires different backout preconditions.

## 19. Shadow Reads and Pre-Cutover Comparison

An application can do:

```text
Production request -> A returns user response.
Shadow query -> B (not returned to user).
```

Benefits:

- Compares business results across real query shapes.
- Exposes missing indexes and routing bugs.
- Measures p95/p99 and read amplification.
- Checks authorization and tenant scoping.
- Grants zero write authority to B.

Caveats:

- Can add load and cost.
- May observe different snapshots/lag.
- Must cause zero side effects.
- May touch sensitive payloads.
- Does not validate post-cutover write semantics.
- Needs matching read consistency/cuts to avoid false diffs.

Shadow reads are safer than dual-writes, yet they never replace validating writes.

## 20. Post-Cutover Write Canary: Bounding Blast Radius

A cohort split:

```text
Tenant cohort C1 -> B writable
Remaining tenants -> A writable
```

Use this only when data and operations exhibit **clean partition ownership**.

Preconditions:

- Zero unprotected cross-cohort unique constraints or invariants.
- Clear routing epoch per tenant.
- Retries and background writers respect owner routing.
- Read models never write back to the wrong authority.
- Reverse sync works for C1's deltas.
- No ambiguous cross-tenant joins or aggregates.
- Cohort-level metrics and audits.

If two tenants transact with each other, a partitioned canary may require unsupported cross-cluster transactions. Never equate "1% of tenants" with "1% risk."

## 21. Post-Cutover Mutations Need a **Durable Change Journal**

Replaying post-cutover deltas back to A requires knowing precisely which mutations B **committed**.

Possible sources:

- Database change streams / CDC under supported semantics.
- Application transactional outbox.
- Immutable event/business ledger.
- Append-only audit log with commit receipts.
- Appropriate backup / PITR logs.

A useful journal captures:

```text
operationId
sourceEpoch
entityBusinessKey
mutationType
sourceRevision / sequence
commitPosition
payload or reconstructable reference
deleted / tombstone information
transaction grouping if relevant
schemaVersion
```

Never mistake an HTTP request log for a commit journal: logged requests may have failed to commit, while timed-out requests may have committed cleanly.

## 22. Transactional Outbox Enables Reliable Replay

When B processes a business mutation:

```text
Transaction on B:
    update authoritative order
    insert outbox event E with same operationId
    commit atomically
```

A connector then forwards event E to A and downstream projections.

Benefits:

- Avoids "DB committed without event" when sharing a genuine atomic boundary.
- Provides stable `operationId` and revisions.
- Supports safe delivery retries.
- Audits committed business effects.

Limitations:

- The NoSQL engine must support atomicity across the involved records/partition.
- If the outbox and business write span separate partitions/transactions, extra coordination is required.
- CDC events can still deliver duplicates.
- Connectors can lag or exceed retention.
- External side effects still occur outside DB transactions.

An outbox makes replay **feasible**, not automatically exactly-once across A and B.

## 23. At-Least-Once Delivery vs. Exactly-Once Business Effect

Example:

```text
B commits E1.
B->A consumer applies E1.
Consumer crashes before acknowledging E1.
E1 is delivered again.
```

Desired guarantee:

```text
deliveries(E1) >= 1
appliedBusinessEffect(E1) = 1
```

Possible pattern:

```text
On A:
    IF operationId not in applied_operations:
        apply mutation
        mark operationId applied
    ELSE:
        return ALREADY_APPLIED
```

The applied marker and business mutation must share an appropriate atomicity boundary. Committing the marker before the mutation risks losing the effect; committing the mutation before the marker risks double application.

On stores lacking cross-record atomicity, design per-key conditional writes, reconcilers, or explicit semantic bounds.

## 24. Keep Identities and `operationId` Stable Across Both Clusters

If B generates fresh cluster-specific IDs that drift during reverse replay:

```text
B: orderId=O-500
A: orderId=O-901 (same logical operation)
```

After rolling back to A:

- Users see duplicate orders.
- Payment receipts pointing to O-500 become orphaned.
- Deduplication fails to match.
- API retries spawn a third order.

Prefer:

- Pre-assigned or cluster-independent business IDs where appropriate.
- Stable idempotency keys.
- Deterministic mappings whenever IDs must translate.
- Controlled referential mappings.
- Never changing identities simply due to differing sequence/ID generators.
- Preserving multi-tenant uniqueness scope.

If old and new schemas use different IDs, persist the mapping in a **durable migration ledger**, never an ephemeral in-memory map.

## 25. UNKNOWN Commits: Never Infer From a Client Timeout

Timeline:

```text
Client -> B: reserve inventory for op-123
B commits.
Network response lost.
Client sees timeout.
```

During rollback, `op-123` may exist in B despite being absent from client HTTP success logs.

You need:

- Stable `operationId`.
- Authoritative readback / commit receipt from B.
- CDC/outbox/cutoff coverage.
- Distinction among `APPLIED`, `NOT_APPLIED_CONFIRMED`, and `UNKNOWN`.
- Never retrying a side effect under a brand-new `operationId`.
- If B becomes unreachable, recovering journals/backups and reconciling external providers.

**Never skip `UNKNOWN` operations merely because clients logged timeouts or errors.**

## 26. Write-Acceptance Ledger for Cutover

A ledger can record:

```text
operationId
tenantId
entityKey
authorityEpoch
receivedAt
commitPosition
resultState
externalEffectReference
```

Example:

```text
op-A: epoch=18, B commit seq=541, APPLIED
op-B: epoch=18, B commit seq=542, APPLIED
op-C: epoch=18, B response LOST, source receipt UNKNOWN to caller
op-D: epoch=17, old writer rejected
```

Checks:

- `op-A`/`op-B` are reverse-applied.
- `op-C` is looked up and reconciled before deciding.
- `op-D` never committed on A after fencing.
- Zero gaps or duplicate applied effects.

The ledger can live inside the authoritative store, but if that store goes down, you need an **evidence/recovery plan** that does not assume it stays online.

## 27. Replay Ordering Matters

Operations on the same key:

```text
rev 5: order CREATED
rev 6: order PAID
rev 7: order CANCELED according to policy
```

If the reverse consumer applies:

```text
rev 7 first
rev 5 later
```

a blind upsert reverts the order back to `CREATED`.

Fixes:

- Per-entity monotonic revision/version.
- Conditional apply: only if `sourceRev > targetRev`.
- Per-key ordering preserved by the stream where supported.
- Cross-key barriers for causally linked operations.
- Idempotency markers.
- Reconciliation and exception handling on gaps.

Never treat wall-clock `updatedAt` as a revision when clocks can skew and writers race.

## 28. Revision-Guarded Conditional Replay

Pseudocode:

```text
apply(event e):
    current = read(target, e.key)

    if current.appliedEventId == e.id:
        return DUPLICATE

    if current.revision > e.revision:
        return STALE_REPLAY

    if current.revision == e.revision:
        return CHECK_EQUALITY_OR_CONFLICT

    if e.revision == expectedNextRevision(current):
        updateWithCASAndDedup(e)
        return APPLIED

    return GAP_REQUIRES_RECONCILIATION
```

Never treat `current.revision < e.revision` as license to skip intermediate steps when business logic depends on transitions. A state snapshot might accept jumping to the final version, whereas a financial ledger needs every contribution and receipt.

## 29. Why "Last Write Wins" Can Corrupt State

Suppose:

```text
A restored state: amountMinor=1000, updateAt=10:00:10
B authoritative:  amountMinor=2000, updateAt=10:00:08
```

If A's clock ran fast or restore stamped `updatedAt`, timestamp-based LWW keeps `1000` despite B holding the newer authoritative commit.

Hazards:

- Clock skew.
- Two physical clocks do not capture causality.
- `updatedAt` overwritten by backfill tools.
- Multi-field partial transactions.
- Concurrent writes across both clusters.
- Overwritten deletes.

LWW is viable only when the business **accepts lost updates under an explicit tie-breaker rule**. For money, inventory, or order states, use conditional versions, ledgers, or manual reconciliation.

## 30. Post-Cutover Conflict Taxonomy

| Category | Example | Handling |
| --- | --- | --- |
| `NEW_ONLY_ON_B` | New order | Reverse-create with stable ID |
| `UPDATED_ON_B` | New `PAID` state | Apply guarded by revision/invariants |
| `DELETED_ON_B` | User deleted record | Propagate generation-stamped tombstone |
| `UPDATED_BOTH` | A and B edited fields | Escalate conflict policy |
| `DELETE_UPDATE_CONFLICT` | B deleted, A updated | Authority/epoch resolves |
| `SCHEMA_INCOMPATIBLE` | B field unknown to A | Transform or abort rollback |
| `DUPLICATE_EFFECT` | Payment captured twice | Ledger/provider reconciliation |
| `MISSING_EVENT` | CDC gap | Rebuild from source/backup |
| `CONFLICTING_IDS` | Same entity, two IDs | Identity mapping reconciliation |
| `UNKNOWN_COMMIT` | Timeout before ACK | Receipt lookup and recovery |
| `TTL_MISMATCH` | Divergent expiration marker | Apply retention policy |
| `EXTERNAL_EFFECT` | Shipment dispatched | Compensation / manual workflow |

Every category needs an owner, severity, and gate—never lump them all under "sync conflicts resolved" without proof.

## 31. Deletes Are First-Class Events to Preserve

A customer deletes data at 10:05 on B:

```text
B: record deleted, tombstone rev 14.
A: record still exists at rev 10.
```

Rolling back to A without replaying the delete causes:

```text
deleted record reappears
```

That violates user privacy and business semantics.

Required safeguards:

- Tombstones or deletion ledgers with revisions/generations.
- Stable record identities.
- Retention spanning the entire rollback/replay window.
- Conditional rejection of older upserts.
- Propagating deletions to caches, search indexes, and projections.
- Respecting TTLs and legal retention rules.
- Never purging tombstones early just to save disk while older replay sources remain active.

**A dropped delete is just as severe as a dropped insert**; rollback plans must verify both.

## 32. TTLs and Deduplication Markers After Cutover

Suppose an idempotency marker:

```text
operationId=pay-123
expires after 1 hour
```

Rollback takes 2 hours while external retries continue. Once the marker expires, an old event can be re-applied.

Enforce:

```text
dedup retention >= maximum retry + replay + rollback exposure window
```

per business scope, balanced against data-deletion policies.

TTLs behave differently across engines:

- Snapshot restores may reset relative durations from restore time.
- Some stores store absolute expiration timestamps.
- Background cleanup lag makes physical counts differ from logical visibility.
- Idempotency receipts carry distinct lifecycles.

Never assume uniform TTL behavior across engines, and never rely on cache TTL as the sole guard for monetary operations.

## 33. Schema Evolution That Complicates Rollback

Suppose B writes the new schema:

```json
{
  "orderId": "O1",
  "totalMinor": 10500,
  "currency": "USD",
  "captureMode": "PARTIAL"
}
```

While A only understands:

```json
{
  "orderId": "O1",
  "total": "105.00"
}
```

Any reverse mapping must define:

- `totalMinor` → `total` using exact currency scale.
- Does `captureMode` have a valid legacy equivalent?
- Which new fields can be dropped safely without losing business semantics?
- Do A's validators, indexes, and constraints accept the downgraded payload?
- Do new references map back to legacy keys?
- Can legacy consumers decode the downgraded event schema?

If `PARTIAL` cannot be represented accurately on A, **A is incompatible with post-cutover data for rollback**, even if currency totals convert cleanly.

## 34. Expand–Migrate–Contract for Reversibility

A conservative sequence:

```text
EXPAND:
    Old and new apps accept compatible schema.

MIGRATE:
    Backfill old -> new; dual-read or source-driven replication;
    observe while old fields remain.

CUTOVER:
    New becomes authoritative, post-cutover mutations journaled.

CONTRACT:
    Remove old fields/protocol only after rollback window ends
    and operational sign-off.
```

During the rollback window, avoid premature **destructive contraction**: dropping legacy fields, rewriting IDs one-way, dropping source tables, or deleting old decoders.

Never treat expand–contract as a rollback guarantee if new business semantics cannot be expressed on the old schema.

## 35. Non-Downgradable Data Formats

Some server/engine upgrades change:

- On-disk storage engine formats.
- Index encodings.
- Encryption formats and key derivations.
- Wire protocols and feature compatibility levels.
- Plugin-owned internal structures.
- Transaction and WAL formats.

In those cases:

```text
Run old server binary on new data directory
```

may fail to boot or corrupt storage.

Required mitigations:

- Vendor-supported downgrade paths.
- Feature compatibility gating.
- Backups preserved in the old format.
- Restoring into a compatible old-version cluster.
- Forward/reverse logical data migration.
- Holding off irreversible feature flags until the rollback window closes.

**Data rollback may require provisioning a compatible cluster rather than restarting old binaries.**

## 36. Write Freeze: A Risk-Reduction Tool With a Cost

When B hits trouble:

```text
Set critical writes temporarily unavailable.
Drain or reject new writes.
Preserve B commit journal.
Catch A up.
```

Pros:

- Creates a quiescent verification boundary.
- Stops growing post-cutover deltas during reverse sync.
- Prevents split-brain.
- Pinpoints the exact recovery point.

Cons:

- Reduces write availability.
- In-flight retries may persist.
- Upstream queues can back up.
- External callbacks continue arriving.
- Must weigh against RTO and business impact.

A write freeze is safe only when **enforced on every write path** with bounded queues/retries and explicit caller statuses like `RETRY_LATER`—never fake successes.

## 37. Transition Processing State Machine

Conceptual state machine:

```mermaid
flowchart TD
    A[BASELINE_A] --> B[BACKFILLING]
    B --> C[SHADOW_READS]
    C --> D[QUIESCE_OLD_WRITES]
    D --> E[CATCHUP_VERIFY_W0]
    E --> F[AUTHORITY_B]
    F --> G{Keep B healthy?}
    G -->|Yes| H[COMMIT_MIGRATION]
    G -->|No| I[FREEZE_B_WRITES]
    I --> J{Can reverse-sync and verify?}
    J -->|Yes| K[REVERSE_CATCHUP_A]
    J -->|No| L[ROLL_FORWARD_OR_RECOVERY]
    K --> M[VERIFY_A]
    M --> N[ADVANCE_EPOCH_TO_A]
    N --> O[RESUME_A]
```

A state machine diagram never replaces durable authority enforcement. After a process crash or restart, the system must know its current state and active write owner durably.

## 38. Rolling Back to A Requires a Reverse Cutover

Mirroring the forward cutover protocol:

```text
B authoritative epoch 18
    |
    +-- Stop new writes to B.
    +-- Drain/resolve in-flight B writes.
    +-- Capture final committed watermark W_B.
    +-- Apply B->A delta until A covers W_B.
    +-- Verify data and business invariants.
    +-- Advance authority epoch to 19 with A owner.
    +-- Ensure B epoch 18 writes are denied.
    +-- Open writes on A.
```

Never reuse epoch 17 when reverting to A; **epochs must increase monotonically** so stale writers from A's earlier era cannot wake up and commit.

If B cannot serve its journal or readbacks, invoke backup/recovery workflows—never assume A already holds every delta.

## 39. Same-Region vs. Cross-Region Rollback

Within the same region you still face:

- DNS and connection-pool caching.
- Differing topologies or index settings.
- Quorum/failover transitions.
- Replication lag.

Cross-region adds:

- Network RTT and packet loss.
- Cross-region replication semantics.
- Different IAM roles, trust policies, and ACLs.
- Regional KMS key availability.
- Data residency rules.
- Asymmetric backup/PITR coverage.
- Region-pinned external endpoints.
- CDC retention exhaustion during link outages.

"Replication lag under 1 second" does not prove **all committed events** reached the other region. Anchor recovery points and verification separately per region.

## 40. Warning Against Repeated Rollback Ping-Pong

A system can oscillate:

```text
A -> B -> A -> B
```

within minutes due to flapping health checks.

Hazards:

- Overlapping writers.
- Rapidly churning authority epochs.
- Reverse/forward CDC feedback loops.
- Untraceable cursors and checkpoints.
- Duplicate external side effects.
- Unconverged DNS and caches.
- Client-side split-brain.

Safeguards:

- Disable automated ping-pong via cooldowns and manual gates.
- Monotonic epochs.
- Strictly unidirectional sync aligned with active authority.
- Complete evidence and stop gates per switch.
- Origin metadata / `operationId` loop prevention.
- Never allow an unguarded `B→A→B` replication cycle without idempotency.

## 41. Cross-System Transaction Boundaries

A single business workflow:

```text
B: update order to PAID
B: append outbox event
External PSP: capture payment
Search projection: reflect PAID
```

No single atomic transaction spans all four systems.

Track explicitly:

- **Authoritative local transaction** and commit receipt.
- External transaction/reference/idempotency keys.
- Outbox event ID.
- Consumer applied markers.
- Compensation procedures for steps committed outside the DB.
- Provider reconciliation points.
- Truly irreversible external effects.

Database rollback does not cancel a PSP payment capture. Issuing a `refund` is **a new audited compensating transaction**, never deleting committed payment records to tidy things up.

## 42. Key Numbers Needed Right at the Rollback Decision

A rollback decision dashboard should surface:

```text
business writes accepted since cutover
committed operations by type
UNKNOWN outcomes still unresolved
number of B-only keys
number of B updates/deletes since cutover
B->A reverse CDC lag and oldest outstanding event
A applied watermark coverage by partition
conflicts/gaps/duplicates
source and target count/hash mismatch
business invariant mismatches
external side-effect reconciliation backlog
old/new writer traffic and forbidden commits
schema compatibility readiness
RPO/RTO exposure
```

No single metric suffices. A `0s` lag gauge can easily mask dropped events, missed deletes, or rogue writes hitting A.

## 43. Measuring the True Post-Cutover Delta Size

Never compute merely:

```text
B documentCount - A documentCount
```

because updates and deletes disappear in net counts.

Maintain a delta inventory:

```text
new business keys
modified existing business keys
deleted keys/tombstones
new external receipts
unique committed operations
new schema values/types
new CDC/outbox events
new idempotency markers
```

Reconcile by `(tenant, stable key, revision)` and compare canonical payloads at the same watermark, or verify against a complete commit-aware mutation log.

An update from `PENDING` to `PAID` leaves row counts unchanged yet **can matter more than thousands of inserts**.

## 44. Combining Counts, Digests, and Business Invariants

| Check | Detects | Does Not Prove |
| --- | --- | --- |
| Exact live count | Overall missing/extra records | Same count still hides wrong values |
| Count by tenant/state | Skew, missing cohorts | Matching subgroup counts still hide swapped keys |
| Unique business key count | Duplicate identities | Field values match |
| Canonical per-key digest | Value/revision divergence | Cross-record business rules hold |
| Tombstone/revision diff | Missed deletes / stale replays | External effects reconciled |
| Idempotency ledger | Duplicate operation IDs/effects | External provider state matches |
| Financial/inventory invariants | Business relationships | Full population scanned |
| CDC watermark / gap proof | Replay coverage | Schema mapping is correct |
| API canary | End-user path functions | No hidden data drift elsewhere |

Rollback gates must layer these checks; never call PASS just because a tiny sample matched counts and hashes.

## 45. Establishing a Consistent Cut to Compare A and B

While B keeps serving writes during verification:

```text
A count at 10:10:00 = 100000
B count at 10:10:05 = 100020
```

That delta of 20 could be entirely legitimate live writes. Valid comparison requires:

- Freezing/quiescing writes in scope.
- Or snapshot-consistent reads at an aligned cut.
- Or versioned data/event logs to reconstruct state at `W`.
- Or comparing B at `W_B` with A after A applies strictly through `W_B`.

Across multiple partitions, `W_B` is a per-partition vector. Without a consistent cut, **do not cite ad-hoc count diffs as proof of data loss**.

## 46. Which Datasets Must Be Reconciled?

Inventory:

```text
Authoritative business collections/tables
Uniqueness and idempotency ledgers
Payment provider references
Inventory reservations
Transactional outbox
CDC checkpoints / applied markers
Soft deletes and tombstones
Schema/index/role configuration
Read models/projections
Caches
Audit/retention data
```

Classify:

- **Authority**: data defining true business state.
- **Derived**: rebuildable, yet must catch up before serving dependent APIs.
- **Operational state**: offsets, cursors, roles, and indexes governing replay and access.
- **External effects**: must reconcile by reference ID; cannot be rolled back via DB restore.

## 47. Multi-Collection Transactions and Ordering

Suppose a transaction updates:

```text
orders.status=PAID
payments.captureReceipt=R1
outbox.orderPaid=E1
```

Reversing each collection independently can temporarily place A into an invalid state:

```text
Order PAID but no capture receipt.
```

Opening traffic to A mid-apply exposes inconsistent state to applications.

Requirements:

- Transaction-aware CDC when supported by the engine.
- Grouping/barriers by transaction ID.
- Atomic multi-record application on the target where supported.
- Or holding user traffic closed until the entire consistent target cut satisfies invariants.
- Durable replay journals.
- Clear error handling when one event in a group fails.

Never equate "ordered within each partition" with global cross-partition transaction ordering.

## 48. Query and Load Behavior After Rollback Can Differ

A might hold complete data yet fail under live traffic because:

- Newly required indexes were never created on A.
- Provisioned capacity no longer meets current load.
- A has fewer shards than B.
- Newer drivers use an incompatible wire protocol.
- Caches are cold.
- Connection pools point to the wrong region.
- Old application code mishandles migrated fields.
- Default read consistency differs.
- RBAC or KMS key policies fail.

Rollback readiness therefore encompasses **data safety + functional compatibility + performance/capacity + security**. Never push 100% of traffic onto A the second hashes match if A lacks capacity headroom.

## 49. Running a "Rollback Rehearsal" Before Cutover

A proper rehearsal includes:

1. Snapshotting A at a verifiable checkpoint.
2. Catching up B.
3. Executing trial cutover with writers in an isolated environment.
4. Generating post-cutover inserts, updates, and deletes.
5. Injecting ACK losses and duplicate CDC deliveries.
6. Fencing B.
7. Reversing/reconciling deltas back to A.
8. Verifying counts, digests, and business invariants.
9. Advancing the authority epoch to A.
10. Restarting/reconnecting old clients and confirming stale writers are blocked.
11. Validating API readiness and load headroom.
12. Recording timings, exact steps, and residual risks.

Testing only **forward cutover** never proves the rollback window actually works.

## 50. Sample Rollback Plan for an Ordering System

Scenario:

```text
A = MongoDB old cluster
B = MongoDB new cluster
Cutover at 10:00
B accepted 5000 orders and 800 updates after cutover
Reverse stream B->A runs asynchronously
```

An incident at 10:10 triggers rollback to A.

**Step 1 — Halt Authority B**

- Reject new mutations by epoch.
- Drain/resolve in-flight operations.
- Record the final committed watermark—not just wall-clock time.

**Step 2 — Catch A Up**

- Wait for the reverse stream to apply all events through `W_B`.
- Verify retries, duplicates, tombstones, and transactions.
- If a gap appears, stop and switch to restore/rebuild.

**Step 3 — Verify**

- Compare stable keys, revisions, and digests at `W_B`.
- Reconcile the 5,000 orders, 800 updates, and any deletes.
- Reconcile payments, outboxes, and receipts.
- Verify schemas, indexes, ACLs, caches, and read models.

**Step 4 — Switch**

- Increment the epoch and assign A as authority.
- Confirm B rejects any further writes.
- Route canary traffic and monitor p99 and correctness.
- Ramp traffic as gates pass.

## 51. When Reverse CDC Does Not Exist

If **no live stream** exists from B back to A:

- Pause writes on B.
- Take a consistent snapshot/export from B.
- Compare A's baseline against B.
- Identify B-only, modified, and deleted keys.
- Run a controlled logical delta migration or rebuild A from B.
- Apply reverse schema transforms and reconcile.
- Open A only after full coverage verification.

However, if B suffers total unrecoverable loss without post-cutover journals or backups, **preserving every acknowledged write may be impossible**. Report `DATA_RECOVERY_GAP` transparently and trigger RPO/external reconciliation procedures—never claim a "100% successful rollback."

## 52. When Roll-Forward Beats Rollback

Consider staying on B when:

- B holds substantial post-cutover writes missing from A.
- No reliable reverse sync exists.
- New schema semantics cannot be expressed on A.
- B's fault is isolated to routing, missing indexes, or capacity fixable in place.
- Backward migration exceeds allowable RTO.
- A was already decommissioned or under-provisioned.
- External side effects tie tightly to B's new IDs.
- Rolling back risks violating tenant isolation or financial ledgers.

Roll-forward still demands stop conditions, data protection, and backups. Never accept writing corrupted data just because "rolling back is hard."

## 53. Choosing Rollback, Roll-Forward, or Read-Only

| Condition | Preferred Direction |
| --- | --- |
| B has zero new writes; A remains authority | Revert read-only canary to A |
| B has deltas; reverse sync complete and verified | Controlled rollback to A |
| B has deltas; A lags but journal intact | Freeze writes, catch up, then decide |
| B wrote one-way incompatible data format | Roll-forward or logical restore/migration |
| B failed, yet authoritative backups + replay exist | Verified recovery |
| Write outcomes are `UNKNOWN` | Freeze/constrain business flows and reconcile |
| Both A and B hold conflicting writes | Isolate writers; resolve conflicts/ownership |
| B data is intact but overloaded | Mitigate/scale B or controlled rollback if eligible |
| Severe security breach or corruption | Safety-first containment; preserve forensic evidence |

Never pick a strategy based solely on "whichever cluster returns HTTP 200 fastest."

## 54. Making RPO Decisions When Data Gaps Are Unavoidable

Suppose:

```text
A recovered through 10:03.
B had committed writes through 10:05.
B log for 10:03–10:05 unavailable.
```

An unproven interval does not automatically become "two disposable minutes of data."

Required actions:

- Identify all potentially affected business operations.
- Cross-check provider receipts, outboxes, user confirmations, and audit logs.
- Catalog acknowledged writes that may have been lost.
- Evaluate against RPO bounds and data criticality tiers.
- Decide compensation and manual recovery steps.
- Obtain data, business, and security owner approvals.
- Issue notifications per policy where required.
- Document everything that remains indeterminate.

**An RPO is a recovery constraint, not a license to silently discard financial transactions.**

## 55. Backups/PITR and the Rollback Window

Keep available:

```text
Last pre-cutover backup of A
Post-cutover backups of B
CDC journal both directions as needed
Schema/credential/config snapshots
Rollback artifact for old app/driver
```

Verify:

- Can backups restore onto the required target engine version?
- Does PITR log retention cover the rollback window?
- Are KMS keys and roles still active?
- Does the backup provide a cut consistent with the outbox?
- Has restoring A from snapshot plus replaying B deltas been tested end-to-end?
- Will schema evolution prevent old apps from reading restored data?
- Have backups been test-restored in an isolated environment?

**Backups restore raw bytes—they do not automatically restore authority, routing, CDC offsets, or external side effects.**

## 56. MongoDB: Replica Set / Cluster Migrations and Write Authority

In MongoDB, sources of evidence include:

- Replica set health and primary/secondary election state.
- Sharded topology/routing and shard-key coverage.
- Session and retryable write behavior.
- Transaction commit receipts where transactions are used.
- Change streams and resume tokens within version capabilities.
- Oplog retention window.
- `clusterTime` / causal consistency tokens where supported.
- Unique indexes, TTL indexes, and collations.
- Driver read/write concerns, read preferences, and retry policies.

Model:

```text
Old MongoDB A
    -> initial backup/restore
    -> change stream/catch-up
New MongoDB B
    -> authority after cutover
    -> reverse journal to A if supported/designed
```

Specifically, **do not assume holding a resume token automatically replays all business semantics in reverse**. Change streams, transaction grouping, supported resume boundaries, and sharded topologies carry real limits—validate against your exact server version, oplog length, and data mapping.

## 57. MongoDB: Retryable Writes and Transactions

Drivers may support retries for certain operations under specific conditions. During rollback, distinguish:

```text
logical business operation: create order O1
driver attempts: 1,2
database commits: 0 or 1 under supported retry contract
external effects: payment callback may be independent
```

Requirements:

- Track `operationId` at the business layer.
- Reconcile writes that timed out around commit.
- Verify equivalent `writeConcern`/durability across A and B.
- If using transactions, preserve grouping and `commitTransaction` outcome semantics.
- Never toggle `retryWrites` or read preferences casually to "fix" lost ACKs.
- Re-verify unique indexes on `(tenantId, externalId)` after restores.
- Never assume unique `_id` alone protects a business identity generated elsewhere.

If B committed multi-collection transactions, reverse replay must converge A to a coherent state before exposing traffic between partial steps.

## 58. MongoDB: `changeStream` Does Not Always Replace a Transactional Outbox

Example:

```javascript
// Illustrates change tracking only; not a rollback tool.
const stream = db.orders.watch(
  [{ $match: { operationType: { $in: ["insert", "update", "replace", "delete"] } } }]
);
```

Using a change stream for reverse sync requires specifying:

- Source namespace and source cluster generation.
- Resume tokens/stream positions and transaction semantics.
- Whether `fullDocument` lookup can observe a newer mutation than when the event fired.
- How `updateDescription` diffs map to source revisions.
- How `delete` events carry sufficient identity and tombstones for A.
- Rebuild procedures if a cursor expires or oplog history rolls off.
- No missed or double-applied events right after snapshot boundaries.
- Loop prevention so reverse writes into A never echo back through A→B streams.

Never copy raw change-stream payloads blindly into A: schema, indexes, `updateDescription`, and lookup fields often require translation.

## 59. DynamoDB: Switching Tables and Write Authority via IAM/APIs

A DynamoDB table/region migration plan may involve:

- Export/backup/restore to the new resource.
- Application dual-read and cutover.
- DynamoDB Streams and matching CDC consumers.
- Global Tables replication if genuinely architected for it.
- IAM roles, trust policies, and per-table/index ARNs.
- PITR, TTL, and GSI configurations.
- Conditional writes and transaction APIs within service limits.

An IAM policy scoped to table A blocks writes to table B—but updating IAM alone does not guarantee **every cached credential, region, and sidecar worker** stopped using A.

Maintain an exact mapping:

```text
A table ARN / index ARNs
B table ARN / index ARNs
IAM source and target roles
per-tenant partition key routing
Streams consumers and checkpoints
PITR/backup configuration
```

Never mistake `DescribeTable ACTIVE` for proof that the new table holds all post-cutover writes.

## 60. DynamoDB: Conditional Checks and Versions During Reverse Sync

Illustrative item:

```json
{
  "PK": "TENANT#T1",
  "SK": "ORDER#O1",
  "revision": 12,
  "status": "PAID",
  "lastAppliedOperationId": "op-771"
}
```

A consumer can apply conditional updates:

```text
Apply mutation only if:
    target revision matches expected predecessor
    or same operationId is already applied
```

DynamoDB offers conditional expressions and transactions within API bounds. However:

- A `ConditionExpression` never creates cross-account/table/region distributed transactions.
- `TransactWriteItems` carries service limits on item count, size, and region scope.
- `Streams` delivers change records; it is not an automatic exactly-once ledger across arbitrary targets.
- GSIs propagate asynchronously; never query a GSI to conclude an authoritative write failed to commit.
- TTL expirations emit stream deletes requiring explicit lifecycle handling.

For money and inventory, keep independent operation receipts/ledgers rather than relying solely on last-write timestamps.

## 61. DynamoDB Global Tables Are Not Automatic Safe Bidirectional Rollback

When A and B are replicas in a Global Tables setup, multi-region write behavior and conflict resolution depend on the version/mode in use. Some configurations resolve conflicts using last-writer-wins or engine-defined rules.

That **does not guarantee**:

- Cross-region business invariants remain intact.
- Zero lost updates under competing regional writes.
- Downstream events execute exactly once.
- Financial transactions or external side effects reverse cleanly.
- Deletes, TTLs, and replication lag never resurrect stale records.

If the goal during the rollback window is **a single writer**, enforce explicit write ownership, routing, and IAM policies. Never cite "global replication" as proof that reverting traffic is safe.

## 62. Cassandra/ScyllaDB: Partitions and Consistency

For Cassandra/ScyllaDB, inspect:

- Partition keys and token ranges.
- Replica placement per DC and rack.
- Read and write consistency levels.
- LWT/CAS semantics where applicable.
- Tombstone/TTL retention and repair windows.
- Snapshots/SSTable backups and CDC logs if enabled.
- Large partitions and counters.
- Schema agreement and driver protocol versions.
- Paging state and cross-DC latency.

A reverse stream may need to translate **the same logical mutation** into a different CQL write shape if the target schema changed. Guard with business keys, revisions, and readbacks rather than replaying raw mutation statements blindly.

## 63. Cassandra/ScyllaDB: TTLs, Tombstones, and Timestamp Conflicts

Wide-column stores rely on engine-specific timestamp and tombstone merge rules. In some schemas, replaying an older update with a fresh timestamp or dropping a tombstone can **resurrect deleted rows** or overwrite newer values.

Therefore:

- Never substitute "replay apply time" for "original mutation timestamp/generation."
- Persist source revisions/generations and tombstone events.
- Understand your exact engine/version LWW timestamp conflict semantics.
- Account for clock skew across clusters.
- Never assume anti-entropy repair resolves business-logic conflicts.
- Test expiration and `gc_grace_seconds`/tombstone retention across the rollback window.
- Separate counter updates from idempotent state replacements.
- Use LWTs carefully where conditional ownership is needed, handling `UNKNOWN` write timeouts properly.

Never replay raw `UPDATE table SET counter = counter + 1` statements without an idempotency deduplication ledger.

## 64. Redis: Swapping a Cache vs. Migrating Authoritative State

Redis can serve as:

```text
Cache
Session store
Stream/queue
Rate limiter
Inventory counter
Primary key-value store
```

Rollback strategy depends entirely on role.

**Redis strictly as a cache**:

- Spin up a fresh cache generation tied to the active authority.
- Verify TTLs and invalidation rules.
- Rate-limit fallback reads to avoid overloading the primary DB.
- Rebuilding often eliminates the need to reverse-sync every key.

**Redis holding authoritative state**:

- Requires RDB/AOF persistence and clear replay boundaries.
- Verify key types, raw bytes, list ordering, and sorted-set scores.
- Verify Redis Streams consumer groups and pending/ACK entries.
- Account for Lua scripts, Redis Functions, modules, and custom structures.
- Verify replication, failover semantics, and lost-ACK handling.

Never apply a "flush cache and rewarm" playbook to Redis Streams holding unprocessed business jobs.

## 65. Redis Cluster and Slot/Key Ownership

When changing clusters or hash slots:

- Clients may cache stale slot maps.
- Multi-key commands/scripts require shared hash slots.
- `MOVED`/`ASK` redirects may spike during migrations.
- Key TTLs and module encodings can differ.
- Stream consumers maintain offsets and Pending Entries Lists (PEL).
- Improper `CLUSTER RESET` or resharding operations can lose keys.

Routing back to Redis A requires ensuring A holds complete **post-cutover durable state** whenever Redis is authoritative; `PING` and `INFO replication` never prove all business keys and side effects survived.

## 66. Search, Graph, and Read Models: Derived Data Needs Its Own Plan

When the new system writes to B and search indexes follow:

```text
B -> CDC -> search_B
```

Reverting authority to A may require:

```text
A -> CDC -> search_A
```

If `search_A` stopped receiving updates at `T_cutover`, search endpoints will return stale results even after A itself finishes reverse sync.

Plan:

- Recover source authority first, derived projections second.
- Restore/rebuild projections with the exact schema transforms.
- Catch up to the aligned watermark.
- Validate deletions, tenant access filters, and sorting.
- Never elevate a search index into source of truth merely because it holds lots of documents.
- Version caches by authority generation/epoch.
- Define a degraded search mode if projections lag behind freshness SLOs.

## 67. Coupling Router Epochs and Cache Generations

Pattern:

```text
authorityEpoch = 19
cache key = "orders:e19:T1:O1"
```

After rolling back to A at epoch 19, stale cache entries under epoch 18 are never treated as authoritative.

Watch out for:

- Cache cold-start storms right after changing key prefixes.
- Unbounded fallback traffic hammering the authority.
- Confusing cache generations with database writer fencing.
- Background workers sharing the exact epoch with APIs.
- Memory exhaustion if old generations linger indefinitely.
- Distinct lifecycles for session and authorization caches.

**Cache namespace versioning prevents stale reads; it does not enforce write safety.**

## 68. External Requests Outside the Database Cannot Simply Roll Back

Example:

```text
10:02 B accepted order.
10:03 B called shipping provider.
10:04 Provider created shipment.
10:05 Migration rollback proposed.
```

Reverting the order row to A does not make the physical shipment vanish.

Maintain an **external effect inventory**:

| Effect | Reference | Reversible? | Reconciliation |
| --- | --- | --- | --- |
| Payment capture | `providerCaptureId` | Refund is a new effect | Provider ledger |
| Shipment | `shipmentId` | Cancelable only pre-dispatch | Shipping API |
| Email | `messageId` | Cannot "unsend" | Delivery audit |
| Loyalty points | `operationId` | Compensating ledger entry | Points ledger |
| Webhook | `eventId` | Consumer may have acted | Receipt / ACK |
| Inventory reservation | `reservationId` | Conditional release | Reservation ledger |

Never delete evidence of an external execution just to maintain the illusion that a rollback erased history.

## 69. Risks When Target Databases Have Different Indexes or Policies

Target B might differ structurally from A:

```text
A unique order key: (tenantId, orderId)
B missing unique constraint
```

B could commit two records sharing the same business key. On reverse replay to A, one fails uniqueness or cannot coexist.

Verify before cutover:

- Schema and data validation rules.
- Unique constraints, index collations, and null handling.
- Conditional write and transaction primitives.
- TTL and deletion policies.
- AuthZ and tenant isolation.
- Driver error mappings.
- Field codecs for decimals and dates.
- Encryption at rest and key permissions.

If B accumulated state invalid under A's schema, **classify conflicts explicitly** and get data-owner decisions before reverting.

## 70. Never Measure Deltas by Filtering `updatedAt` on Current State

Anti-pattern:

```text
SELECT all records WHERE updatedAt >= cutoverTime
```

to collect "all post-cutover changes."

This misses:

- Hard-deleted records.
- TTL-expired records.
- Records modified multiple times.
- Transactions committed later with earlier event timestamps.
- Client clock skew.
- Mutations where code forgot to touch `updatedAt`.
- External side effects.
- Intermediate state transitions required for replay.

Reliable delta extraction demands a **commit-aware journal/change feed** or diffing two consistent snapshots with tombstone/deletion logs—never an `updatedAt` scan alone.

## 71. Decision Table for `APPLIED`, `NOT_APPLIED`, and `UNKNOWN`

| Evidence | Classification | Action |
| --- | --- | --- |
| Durable receipt/ledger at authority; state matches | `APPLIED` | Reverse/reconcile effect if needed |
| Authoritative proof of abort or failed condition | `NOT_APPLIED` | Do not synthesize phantom effects |
| Client timeout without trustworthy receipt | `UNKNOWN` | Investigate; never retry blindly |
| Stale replica returned `NOT_FOUND` | Insufficient | Read from authority / consistent path |
| Event in CDC yet unapplied at target | `APPLIED_SOURCE_PENDING_TARGET` | Catch up / deduplicate |
| Consumer marker present while target effect missing | `INCONSISTENT` | Data repair / invariant incident |
| External provider confirmed charge; DB lacks receipt | `EXTERNAL_APPLIED_DB_MISSING` | Financial reconciliation |

Never downgrade `UNKNOWN` to `NOT_APPLIED` just because a timeout elapsed. Resolution may require querying external providers and obtaining business approval.

## 72. Post-Rollback Verification Checklist

Gate set:

```text
1. Ownership:
   exactly one authoritative writer per key/tenant.
   stale epochs rejected.

2. Completeness:
   A covers all required B commits through W_B.
   no unresolved gaps or UNKNOWN effects beyond approved handling.

3. Contents:
   exact business keys/revisions and tombstones match.
   canonical digests match at same cut.

4. Business invariants:
   payment/inventory/order relationships pass.
   external effects reconciled.

5. Access:
   IAM/DB roles, TLS, tenant isolation correct.

6. Readiness:
   indexes, capacity, driver/protocol, cache, CDC healthy.

7. Observability:
   alerting, audit and recovery evidence preserved.
```

Never sign off go-live just because `COUNT(*)` matches between A and B. Missing and extra records cancel out in aggregate counts.

## 73. Real RTO: Accounting for Catch-Up and Verification Time

Estimate:

```text
Post-cutover delta backlog: 2,000,000 mutations
Safe reverse apply rate:   20,000 mutations/min
```

Theoretical **apply-only** duration:

\[
T_{\mathrm{apply}}\approx 100 \text{ minutes}
\]

Before even adding:

- Quiescing/draining writers.
- Verifying commit boundaries.
- Rebuilding indexes.
- Backpressure and throttling.
- Conflict resolution.
- Business reconciliation.
- Cache/read-model catch-up.
- Canary validation.
- Investigating `UNKNOWN` operations.

With a 30-minute RTO target, this reverse path **violates RTO**. You must improve continuous reverse sync, speed up safe apply rates, favor roll-forward, or prepare a business-approved degraded recovery mode.

## 74. Real RPO: Never Equate "Zero Lag" With Complete Data

A CDC lag dashboard showing:

```text
lag = 0 seconds
```

may simply reflect:

- The consumer stopped seeing new records.
- The source change feed stalled and stopped emitting.
- Metrics stopped updating.
- Only one partition caught up.
- A checkpoint skipped across a gap.
- A read the events while target writes silently failed.

Verify instead:

- Committed source high watermark.
- Consumer durable applied watermark.
- Coverage across every partition and transaction.
- Digest and count reconciliation.
- Alerts for stalled connectors and stale metrics.
- External event and ledger reconciliation.

Never make a rollback decision off a single lag gauge.

## 75. Using a Write Freeze for a Deterministic Reconciliation Cut

Sequence:

```text
B writers fenced at epoch 18.
Last B committed vector = W_B.
A reverse consumers continue until applied(W_B).
Reverse consumers paused at W_B.
A and B snapshots at W_B compared.
```

Benefit: minimizes concurrent mutations during comparison.

Verify nonetheless:

- No in-flight writer bypassed the fence.
- TTLs, cleanups, or maintenance did not alter snapshots outside scope.
- Consumers did not apply events beyond `W_B` out of order.
- Replicas are read at the required consistency level.
- Transaction boundaries stayed intact.
- The verifier covered the full scope or explicitly reported coverage gaps.

If a consistent cut cannot be established, emit `INCONCLUSIVE`—never force matching checksums by stripping fields.

## 76. Evidence Manifest for a Rollback Decision

Example:

```yaml
migrationId: "MIG-ORDERS-EXAMPLE"
decisionId: "BACKOUT-2026-11-14-001"
cutover:
  from: "cluster-A"
  to: "cluster-B"
  authorityEpochBefore: 17
  authorityEpochAfter: 18
  cutoverCommitBoundary: "<verified-W0>"
rollback:
  proposedTarget: "cluster-A"
  freezeBAt: "<verified-WB>"
  aAppliedThrough: "<verified-vector-WB>"
  newAuthorityEpoch: 19
  noStaleWriters: "<evidence-link>"
dataVerification:
  scope: "orders,payments,inventory,outbox"
  counts: "<evidence-link>"
  canonicalDigests: "<evidence-link>"
  deletesAndTombstones: "<evidence-link>"
  businessInvariants: "<evidence-link>"
  unresolvedUnknownOperations: 0
operationalReadiness:
  schemaCompatible: true
  indexesReady: true
  securityChecksPassed: true
  capacityAndSloGatePassed: true
approvals:
  incidentCommander: "<recorded-approver>"
  databaseOwner: "<recorded-approver>"
  dataOwner: "<recorded-approver>"
overallDecision: "PENDING_UNTIL_EVIDENCE_COMPLETE"
```

This is a governance template, not a production orchestrator schema. Replace `<verified-...>` placeholders with real evidence—never fabricate values to close a report.

## 77. Operational Permissions During Rollback

A rollback touches sensitive actions:

- Freezing application writes.
- Reconfiguring routes and feature flags.
- Pausing/restarting CDC consumers.
- Inspecting source commit logs.
- Applying reverse deltas to A.
- Restoring backups.
- Altering schemas and indexes.
- Modifying security policies.
- Advancing authority epochs.

Do not hand all privileges to a single runtime service account. Suggested separation:

| Action | Operator | Control |
| --- | --- | --- |
| View metrics and state | Incident observer | Read-only, redacted |
| Pause noncritical jobs | App / DB operator | Bounded stop/undo |
| Fence writes and bump epoch | Migration controller / DB lead | Approved change, audited |
| Reverse-apply data | Scoped migration worker | Key/resource bounded |
| Restore backups | Recovery operator | Data-owner approval |
| Modify IAM/DB roles | Security admin | Independent review |
| Reconcile payments/external effects | Business / data owner | Ledger evidence |
| Reopen production traffic | IC + technical/data owners | Go-live gates |

Sharing one root secret in a runbook breaks least privilege and ruins audit trails.

## 78. Stop Conditions During Rollback

Example:

```text
STOP if:
    B still accepts writes after fencing.
    reverse CDC detects a gap beyond retention.
    any payment capture id appears duplicate.
    unexplainable record/delete mismatch appears.
    A lacks compatibility with new schema values.
    A replication/quorum health becomes unsafe.
    old apps fail tenant authorization tests.
    known RPO/RTO assumptions are no longer valid.
    restore tool reports corrupted artifact.
    cutover controller cannot establish unique authority.
```

Upon STOP:

1. Keep B fenced at the required safety level.
2. Preserve all logs, backups, and evidence.
3. Never blindly escalate admin privileges or drop consistency guarantees.
4. Escalate to data and security owners.
5. Pivot to roll-forward or an approved recovery path.
6. Communicate degraded or read-only status clearly.
7. Resume only with explicit decisions and fresh evidence.

## 79. Java 17: Modeling a Replayable Mutation

Example types:

```java
enum MutationType {
    UPSERT,
    DELETE
}

record Mutation(
    String operationId,
    String tenantId,
    String entityId,
    long authorityEpoch,
    long revision,
    MutationType type,
    String payload
) {}
```

Properties to preserve:

- Stable `(tenantId, entityId)`.
- Unique `operationId` per business effect.
- Monotonic `revision` within scope.
- Authority `epoch`.
- Explicit representation of deletes.
- `payload` carrying schema version where needed.
- Zero raw PII in logs.

This is conceptual; production typically requires transaction IDs, commit positions, field-level schema versions, checksums, and external reference IDs.

## 80. Java 17: Runnable Example of Fencing, Dedup, and Replay

The standalone Java 17 program below models an in-memory **target apply**:

- Rejects mutations carrying unauthorized epochs.
- Deduplicates by `operationId`.
- Applies a mutation only when its revision is the valid immediate successor.
- Prevents stale revisions from overwriting newer state.
- Preserves tombstones on delete revisions.
- Detects sequence gaps and same-revision conflicts.

This model is illustrative only and **does not replace real database transactions or CAS**.

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

public final class CutoverReverseReplayDemo {

    enum Kind {
        UPSERT,
        DELETE
    }

    record Key(String tenant, String id) {}

    record Mutation(
            String operationId,
            Key key,
            long epoch,
            long revision,
            Kind kind,
            String value) {}

    record Stored(long revision, boolean deleted, String value) {}

    static final class Target {
        private final long authorizedSourceEpoch;
        private final Map<Key, Stored> state = new HashMap<>();
        private final Set<String> appliedOperationIds = new HashSet<>();

        Target(long authorizedSourceEpoch) {
            this.authorizedSourceEpoch = authorizedSourceEpoch;
        }

        String apply(Mutation m) {
            if (m.epoch() != authorizedSourceEpoch) {
                return "REJECT_EPOCH";
            }

            if (appliedOperationIds.contains(m.operationId())) {
                return "DUPLICATE";
            }

            Stored current = state.get(m.key());
            long currentRevision =
                    current == null ? 0 : current.revision();

            if (m.revision() <= currentRevision) {
                return "STALE_OR_CONFLICT";
            }

            if (m.revision() != currentRevision + 1) {
                return "GAP";
            }

            boolean deleted = m.kind() == Kind.DELETE;
            state.put(m.key(), new Stored(
                    m.revision(), deleted, deleted ? null : m.value()));

            // In a real database, marker and effect must share
            // an appropriate atomicity boundary.
            appliedOperationIds.add(m.operationId());
            return "APPLIED";
        }

        Stored get(Key key) {
            return state.get(key);
        }
    }

    public static void main(String[] args) {
        Target oldCluster = new Target(18);
        Key order = new Key("T1", "O100");

        Mutation created = new Mutation(
                "op-1", order, 18, 1, Kind.UPSERT, "CREATED");
        Mutation paid = new Mutation(
                "op-2", order, 18, 2, Kind.UPSERT, "PAID");
        Mutation deleted = new Mutation(
                "op-3", order, 18, 3, Kind.DELETE, null);

        System.out.println(oldCluster.apply(created));
        System.out.println(oldCluster.apply(created));
        System.out.println(oldCluster.apply(paid));
        System.out.println(oldCluster.apply(deleted));

        Mutation late = new Mutation(
                "old-op", order, 17, 4, Kind.UPSERT, "CREATED");
        System.out.println(oldCluster.apply(late));
        System.out.println(oldCluster.get(order));
    }
}
```

Expected output:

```text
APPLIED
DUPLICATE
APPLIED
APPLIED
REJECT_EPOCH
Stored[revision=3, deleted=true, value=null]
```

**Limitations to keep in mind:**

- `HashMap`/`HashSet` are non-durable, non-concurrent, and vanish on process restart.
- `apply()` has no transaction; concurrent threads would race in real use.
- The epoch check here is demo logic, not storage-enforced fencing across clusters A and B.
- Strict `revision + 1` suits contiguous event streams; a snapshot-initialized target may start above revision 0 and must establish baselines first.
- `STALE_OR_CONFLICT` needs deeper classification using persisted receipts and canonical payloads.
- Operation IDs must be scoped properly to tenant/business context; global string comparison is just a demo simplification.
- Tombstone retention, TTLs, external payments, and cross-key transactions are omitted.
- In production, use database conditional writes/transactions with atomic applied markers rather than copying this demo as a CDC consumer.

## 81. Idempotent Replay Specification

A protocol should specify:

```text
Input:
    source operation id, logical entity key,
    source epoch, revision, mutation type,
    commit position, schema version, payload.

Target precondition:
    operation id not already applied,
    expected predecessor revision present,
    target schema supports mutation,
    target is in MIGRATION_REPLAY mode,
    no ordinary business writers active on A.

Atomic effect:
    mutate target entity,
    persist applied-operation receipt,
    persist source replay checkpoint when safe.

Return:
    APPLIED / ALREADY_APPLIED / GAP /
    CONFLICT / INVALID_SCHEMA / UNKNOWN.
```

Advance checkpoints only after effects are durable with proper retry/dedup guards—never mark an event applied before the business mutation persists durably.

Not every engine lets you mutate the entity, record the receipt, and save the checkpoint in one atomic transaction. Where it cannot, model failure boundaries and crash recovery between steps explicitly.

## 82. Replay Is Not Blindly Copying Original Relative Commands

A log entry:

```text
INCREMENT inventory.available BY -1
```

replayed twice decrements `available` by two.

Better, where applicable:

```text
SET inventory projection to source revision 42
    with expected previous revision 41
```

or:

```text
Apply unique ledger contribution reservationId=R1 once
```

However, turning relative increments into set-value writes must preserve **concurrency semantics**: never overwrite newer state and never skip transitions required for downstream calculations.

For complex state workflows, replaying events guarded by invariants and receipts beats unconditional "copy last field value."

## 83. Multi-Key and Transaction Replay

Operation example:

```text
reserve inventory at warehouse A
create reservation R1
decrement available counter
append event E1
```

Replaying only reservation `R1` without updating the counter leaves target A inconsistent.

Pick among:

- Single-scope atomic transactions within the NoSQL engine's supported transaction boundary.
- Co-located single-partition data modeling for local invariants.
- Transactional outboxes paired with projection replay.
- Compensating Sagas.
- Holding user traffic closed until full reconciliation passes.

Never assume every NoSQL database offers multi-partition ACID transactions like a relational engine.

## 84. Payment and Order State After Rollback

State:

```text
B:
    Order O1 PAID
    Capture C1 APPLIED at provider
A:
    Order O1 PENDING at snapshot
```

If A opens before capture receipt `C1` is reversed back:

- UI allows the customer to pay again.
- Background workers issue a duplicate capture.
- Users see stale order status.

Gate:

```text
provider reference C1 reconciled
payment_ledger contains unique C1
order state derives consistently from C1
deduplication key preserved
no duplicate capture at provider
```

If the provider API cannot be queried immediately, place the order/payment into an explicit `RECONCILIATION_REQUIRED` state rather than marking it `FAILED`.

## 85. Inventory Reservations After Rollback

Example:

```text
A at cutover:
    available=100

B after cutover:
    reservation R1 -5
    fulfillment F1 -3
    restock X1 +10
```

Expected available per model:

\[
100 - 5 - 3 + 10 = 102
\]

You must know whether `available` deducts fulfillments separately from reservations or already reflects reserved stock so you avoid **double subtraction**.

Reconcile:

- Unique reservations, fulfillments, and restocks.
- Idempotent operation IDs.
- Balances per SKU, warehouse, and tenant.
- Zero oversells per business contract.
- Expired and canceled reservations.
- External warehouse acknowledgments.
- Any conflicting A/B updates.

Never stop at checking `available=102`, as an accidental `-5` and `+5` error can cancel out.

## 86. Localizing Conflicts With Stable Logical Buckets

At large scale:

```text
bucket = SHA256(canonical(tenantId, entityId)) prefix
```

Record per bucket on B at `W_B` and on A after reverse sync at `W_B`:

```text
count
unique business key count
max revision
canonical-record digest
tombstone count
```

Whenever a bucket digest mismatches:

- Diff key-by-key.
- Classify missing, extra, changed, deleted, and duplicate keys.
- Inspect source authority and revisions.
- Verify schema and canonical versions.
- Retain audit evidence.

Never bucket by physical shard ID when clusters A and B partition differently; logical hash buckets remain stable across resharding.

## 87. Schema-Compatible Rollback Must Test Both Old Readers and Old Writers

An older Java app may:

```text
READ fields from new schema -> works.
WRITE old payload -> clears unknown new field.
```

Read compatibility **does not guarantee write compatibility**.

Test:

- Create, update, and delete using old code against new/reversed records.
- Field defaults and null/missing distinctions.
- Numeric and decimal precision.
- Required validators and constraints.
- Transaction and conditional-write behavior.
- Unique indexes and collations.
- TTLs and encrypted fields.
- Event schemas consumed by older workers.
- Failovers, retries, and lost ACKs.
- Authorization and tenant guards.

If old code strips new fields during updates, an application rollback can corrupt live data even while B remains healthy.

## 88. Driver Protocols and Credentials in the Rollback Plan

Suppose B runs a newer server/driver version than A. When rolling routing back:

- Does the current driver support A's wire protocol?
- Are A's TLS trust stores and hostnames still valid?
- Are old credentials/roles still active or rotated?
- Do KMS decryption keys work in A's region?
- Did SDK retry or consistency defaults change?
- Do connection pools hold stale sockets?
- Have DNS and service discovery fully converged?
- Does the CDC consumer carry separate credentials?
- Would redeploying old code reintroduce patched security CVEs?

A plan saying merely "change `DATABASE_URL` env var" skips almost every critical check.

## 89. Cutover and Rollback Test Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| T01 | Snapshot A/B pre-cutover | Stable-key counts/digests match |
| T02 | In-flight A write commits near barrier | Zero lost commits |
| T03 | Old API holds open connection to A | Fence rejects old-epoch writes |
| T04 | Legacy scheduler still running | Zero unauthorized writes to A |
| T05 | B creates new key post-cutover | A receives key before rollback |
| T06 | B updates existing key | A receives matching revision/content |
| T07 | B deletes record | A preserves delete/tombstone |
| T08 | B TTL expiration | Retention semantics preserved |
| T09 | B commits but client loses ACK | `UNKNOWN` outcome reconciled |
| T10 | CDC redelivery | Zero duplicate business effects |
| T11 | Out-of-order CDC events | Gaps/stale replays caught |
| T12 | Applied marker written, effect missing | Fails acceptance gate |
| T13 | Effect written, marker missing | Deduplication/reconciliation catches |
| T14 | CDC log retention expires | Halts rollback; pivots to recovery |
| T15 | Reverse consumer crashes mid-batch | Resumes without skipping events |
| T16 | `A→B→A` consumer loop risk | Origin/epoch blocks feedback loops |
| T17 | Both A and B mutate same key | Conflict isolated, not silently LWW |
| T18 | Stale epoch-17 writer after epoch 19 | Denied |
| T19 | Stale DNS caches | Old-route writes rejected |
| T20 | Schema B unrepresentable in A | Rollback blocked |
| T21 | Differing decimal/date codecs | Exact business values preserved |
| T22 | New unique constraint missing in B | Violation caught |
| T23 | MongoDB change-stream gap | Rebuild triggered; never false PASS |
| T24 | DynamoDB Stream replay | Conditional version + idempotency hold |
| T25 | Cassandra TTL/tombstone late write | Zero data resurrection |
| T26 | Redis cache generation bump | Zero stale cache reads |
| T27 | Redis Stream pending entries | Zero lost or duplicated jobs |
| T28 | External payment capture C1 | Provider/ledger reconciled |
| T29 | External shipment dispatched | Compensated via workflow, not fake undo |
| T30 | Reverse watermark lags B | Route switch blocked |
| T31 | Counts match, content diverges | Digest catches mismatch |
| T32 | Hashes match subset only | Coverage gate blocks PASS |
| T33 | A under-provisioned for current load | Capacity gate blocks cutover/rollback |
| T34 | Old auth role overly broad | Security gate blocks |
| T35 | Rollback after irreversible format change | Logical recovery only |
| T36 | Multi-region link flaps | Zero split-brain or dual authority |
| T37 | Canary cohort hits cross-tenant op | Ownership invariant holds |
| T38 | Automated rollback ping-pong | Blocked by cooldown/manual gate |
| T39 | Unavoidable RPO loss | Explicit business owner signoff |
| T40 | Missing post-cutover backup | Recovery risk flagged |
| T41 | Roll-forward fixes B in place | Zero data loss, safety verified |
| T42 | Read-only mode under uncertainty | Accurate caller responses |
| T43 | Related records replayed out of sync | Cross-record invariant gate catches |
| T44 | Old app codec drops new fields | Write compatibility check fails |
| T45 | Offline client syncs old write | Server rejects stale epoch |
| T46 | Verifier scan overloads A | Throttled/aborted cleanly |
| T47 | Restore resurrects deleted PII | Privacy lifecycle gate fails |
| T48 | API returns 200 while CDC is stale | Not declared fully restored |

Run destructive fault injections, quorum tests, and dual-writer simulations solely in isolated or formally approved rehearsal environments—never directly against production.

## 90. Pre-Cutover Acceptance Criteria

| ID | Criterion | Evidence |
| --- | --- | --- |
| AC-C01 | Complete writer and routing scope | Writer inventory |
| AC-C02 | Clear source/target authority and epoch | Controller state |
| AC-C03 | Cutover barrier uses supported commit cut | Checkpoint evidence |
| AC-C04 | Snapshot/catch-up free of gaps | CDC coverage |
| AC-C05 | Counts, digests, and keys match at W0 | Verification report |
| AC-C06 | Tenant, identity, and unique constraints valid | Security/data tests |
| AC-C07 | In-flight old writes drained/classified | Receipt journal |
| AC-C08 | Old writers fenced | Negative write tests |
| AC-C09 | B commits with required durability/consistency | Driver/DB tests |
| AC-C10 | Post-cutover backup/PITR and journals ready on B | Recovery drill |
| AC-C11 | Reverse strategy rehearsed with post-cutover writes | Rehearsal |
| AC-C12 | Schema, drivers, and rollback window viable | Compatibility matrix |
| AC-C13 | Alerts and stop conditions active | Canary drill |
| AC-C14 | Data/business owners approve RPO/RTO | Decision record |
| AC-C15 | External side effects carry idempotency IDs | Ledger/protocol tests |
| AC-C16 | Every principal holds least privilege | IAM/DB audit |

A pre-cutover `PASS` does not guarantee rollback will stay `PASS` hours later after heavy post-cutover writes; re-measure continuously across the window.

## 91. Acceptance Criteria Before Rolling Traffic Back to A

| ID | Criterion | Evidence |
| --- | --- | --- |
| AC-R01 | B accepts zero new writes post-fence | DB-side / route evidence |
| AC-R02 | In-flight and `UNKNOWN` ops classified | Operation ledger |
| AC-R03 | Final committed `W_B` trustworthy | Commit log / receipt |
| AC-R04 | A fully caught up through `W_B` | Per-partition watermark |
| AC-R05 | Replay free of gaps or duplicate effects | Stream/consumer audit |
| AC-R06 | Deletes, tombstones, and TTLs accurate | Lifecycle checks |
| AC-R07 | Stable-key counts and digests match | Full-coverage report |
| AC-R08 | Payments and external receipts match | Provider reconciliation |
| AC-R09 | Inventory and order state machines valid | Domain invariant tests |
| AC-R10 | A schema/codecs read and write new data cleanly | Compatibility tests |
| AC-R11 | A indexes, storage, and capacity adequate | Load preflight |
| AC-R12 | Auth, TLS, and tenant isolation intact | Positive/negative tests |
| AC-R13 | Authority epoch increased monotonically on return | Fence audit |
| AC-R14 | Stale B writers remain rejected | Negative write tests |
| AC-R15 | Caches and read models match generation/watermark | Freshness probes |
| AC-R16 | Rollback/stop plan exists for reverse cutover itself | Incident decision |
| AC-R17 | Any RPO gap or irreversible effect approved | Data owner approval |
| AC-R18 | Evidence and incident logs safely preserved | Audit manifest |
| AC-R19 | Canary app SLOs and business probes pass | Traffic metrics |
| AC-R20 | Full traffic opens only once all gates pass | Signed go-live decision |

If any critical gate fails or lacks evidence, record `FAIL` or `INCONCLUSIVE`—never force `PASS`.

## 92. Conclusion Statuses to Use

**PASS:** full scope verified, consistent cuts/watermarks valid, deltas and invariants pass, approvals recorded.

**FAIL:** a mandatory check failed—such as a missing committed payment, stale writer still committing, or unresolved conflict.

**INCONCLUSIVE:** missing logs/backups, incomplete scan coverage, unresolved write outcomes, or no consistent cut established.

**RECOVERING:** B halted and A is actively catching up in reverse, with backlog/lag remaining.

**ROLL_FORWARD_REQUIRED:** rollback is unsafe or unrepresentable on A; repair B in place or recover via an alternate route.

Some systems also require `DEGRADED_READ_ONLY` when reads can be served safely while writes stay halted. Never use these labels to obscure risk; pair every status with metrics and an accountable owner.

## 93. Drill 1: Post-Cutover Insert

```text
A at W0: O1, O2
B at W0: O1, O2
B post-cutover: O3 created
```

Tasks:

1. Identify B as authoritative when O3 committed.
2. List evidence for O3: `operationId`, commit position, outbox.
3. Because A lacks O3, can routing immediately revert to A?
4. Describe reverse creation using O3's stable ID.
5. Propose a negative test catching stale writers.
6. Verify record counts and digests at `W_B`.
7. Write the decision if B's log for O3 is unrecoverable.

## 94. Drill 2: Update With Lost ACK

```text
B commit:
    O1 status PENDING -> PAID, revision 5

Client:
    timeout, no response
```

Questions:

- Does a client timeout prove the write never committed?
- How do you look up the authoritative receipt?
- May you call `mark paid` again under a new `operationId`?
- Which revision must reverse sync carry to A?
- If A sits at revision 3 and misses revision 4, how do you handle the gap?
- Could the payment provider already have captured funds?
- Which status applies while verification remains pending?

## 95. Drill 3: Delete and Late Replay

```text
B rev 10: customer record exists
B rev 11: deletion request committed
A rev 9: customer still exists

Late event rev 10 arrives after delete.
```

Tasks:

1. Propagate the deletion tombstone at rev 11.
2. How do you prove stale update rev 10 gets rejected?
3. What risk arises if tombstone TTL expires before the replay window ends?
4. Distinguish legal retention from public deletion.
5. Verify caches and search projections do not resurrect the record.
6. If the legacy schema lacks deletion generations, is rollback safe?

## 96. Drill 4: Dual-Write Partial Failure

```text
Application writes O1 to A -> SUCCESS
Application writes O1 to B -> TIMEOUT
Application responds SUCCESS to user
```

Tasks:

- Classify B's commit state as `UNKNOWN` until readback proves otherwise.
- Explain why A succeeding does not guarantee B persisted O1.
- Design a durable operation journal.
- Propose idempotency, retries, and reconciliation.
- Audit source-of-truth boundaries during dual-write.
- Show how to replace dual-write with single authority + CDC.
- Identify conditions that must block promoting B to authority.

## 97. Drill 5: RTO Colliding With Data Preservation

```text
RTO target: 30 minutes
Reverse backlog: 1,200,000 events
Safe apply rate: 20,000/minute
```

Tasks:

1. Estimate pure replay apply time.
2. Can rollback finish inside 30 minutes?
3. If scaled across 10 parallel consumers, what per-partition ordering proof is required?
4. May you simply discard the newest 20 minutes of events?
5. Evaluate roll-forward, read-only mode, or alternate recovery.
6. What must the data owner sign off on?
7. How do you monitor backlog, gaps, and `UNKNOWN` outcomes?

## 98. Drill 6: One-Way Schema Change

B produces:

```text
payment capture mode = SPLIT_CAPTURE
```

A supports only:

```text
payment capture mode = only SINGLE_CAPTURE
```

Tasks:

- Identify data that cannot be round-tripped back losslessly.
- Explain why silently dropping the field is unsafe.
- Choose between keeping B or deploying backward-compatible support first.
- If captures already settled at the provider, reconcile by reference ID.
- Define a compatibility gate.
- Show when application rollback is safe even though data rollback is not.

## 99. Drill 7: Per-Tenant Canary Rollback

A system moves 2% of tenants to B. A `transferCredit` operation touches one tenant on A and one tenant on B.

Questions:

1. What is the cross-tenant invariant?
2. Why is a "tiny 2% canary" not inherently safe?
3. What routing, transaction, or ledger design is needed?
4. If A alone applied half the transfer, how do you recover?
5. Should cross-tenant operations be excluded from partitioned canaries or kept under one authority?
6. How do you verify security isolation and eventual projections?

## 100. Drill 8: CDC Checkpoint Skipping Over a Gap

```text
B source committed E101,E102,E103,E104
A reverse consumer shows applied through E104
But E103 failed and was skipped
```

Tasks:

- Explain why high-watermark `E104` alone fails to prove completeness.
- Design gap detection and processed-event receipts.
- When must the affected target range be rebuilt?
- How do you guarantee retrying `E103` will not apply it twice?
- What can root digests and business invariants reveal here?
- State criteria forcing `INCONCLUSIVE` instead of `PASS`.

## 101. Runbook: Rolling Back After B Has Accepted Writes

### Phase A — Assemble and Triage

1. Create a migration/incident ID listing affected users, tenants, and regions.
2. Assign data owner, DB lead, application owner, IC, and security lead as needed.
3. Record B's current authority epoch and A's last valid checkpoint.
4. Classify B's fault: data corruption, auth, capacity, routing, indexes, or infrastructure.
5. Evaluate whether rolling forward carries lower risk.
6. Quantify RPO/RTO and potential loss of business effects.
7. Enter read-only/degraded mode if write outcomes remain uncertain.

### Phase B — Preserve Post-Cutover Writes

8. Audit the writer inventory covering APIs, workers, CDC, webhooks, and admin jobs.
9. Fence new writes on B at a durable authority boundary.
10. Drain/resolve in-flight requests and log all `UNKNOWN` outcomes.
11. Capture B's final committed watermark per partition/transaction.
12. Preserve backups, logs, stream checkpoints, and evidence manifests.
13. Identify executed external side effects and receipts.
14. Never wipe B or B's logs before A is verified.

### Phase C — Verify the Reverse Path

15. Check A's schemas, drivers, roles, indexes, keys, and readiness.
16. Check `B→A` CDC/outbox availability and retention.
17. Verify reverse schema mappings and stable business keys.
18. Ensure reverse consumers cannot trigger an `A→B` feedback loop.
19. Protect against duplicate, stale, and out-of-order mutations.
20. Verify transaction grouping and consistency boundaries.
21. On any log gap, pivot to an approved rebuild/restore plan.
22. If no data-preserving path exists, record `ROLLBACK_UNSAFE`.

### Phase D — Apply Deltas to A

23. Run reverse consumers within bounded rate and concurrency limits.
24. Persist per-partition progress and applied receipts.
25. Never advance checkpoints before effects commit durably.
26. Throttle if A encounters read/write saturation.
27. Verify tombstones, TTLs, schemas, and unique constraints.
28. Classify conflicts/`UNKNOWN` states rather than silently overwriting.
29. Catch A up to final boundary `W_B`.
30. Record verification evidence per completed range.

### Phase E — Business and Operational Verification

31. Reconcile counts and unique keys by stable logical buckets.
32. Compare canonical digests and revisions at `W_B`.
33. Verify deleted records have not resurrected.
34. Reconcile payment provider receipts and refunds.
35. Verify inventory reservations and order state machines.
36. Verify the idempotency ledger and check for outbox/CDC gaps.
37. Verify tenant access, ACLs, and TLS.
38. Verify watermarks across caches, search, and read models.
39. Test old app reads **and writes** against reversed data.
40. Benchmark/canary A for expected traffic volume.

### Phase F — Switch Authority Back

41. Record explicit approval for the reverse cutover.
42. Increment the authority epoch monotonically and assign A as owner.
43. Verify stale writes targeting B's prior epoch are rejected.
44. Shift canary traffic to A.
45. Monitor business correctness plus p95/p99, error rates, and retries.
46. Expand traffic only as gates clear.
47. Retain B and forensic evidence for the safety window per policy.
48. Configure post-rollback CDC state so replication loops cannot form.

### Phase G — Post-Verification

49. Document any recoverable or unrecoverable gaps and their owners.
50. Reconcile source vs. projections after catch-up completes.
51. Confirm no unauthorized legacy writers remain active.
52. Update backup/PITR/retention jobs on A.
53. Audit external side effects and compensations.
54. Close the incident only once safety, SLOs, and audits clear.
55. Update documentation and rehearse newly discovered failure modes.

## 102. Runbook: When Safe Rollback Is Not Possible

Upon discovering:

```text
reverse CDC missing
new schema irreversible
B-only operations cannot be reconstructed
external effects still unknown
```

do not force an authority switch back.

1. Fence/constrain write paths risking further data loss.
2. Preserve B, backups, and operation evidence.
3. Evaluate roll-forward fixes on B.
4. If B cannot serve, plan recovery from backups plus available committed logs.
5. Fetch authoritative receipts from external providers.
6. Select an explicit RPO recovery point under approved policy.
7. Isolate the `UNKNOWN` set and execute manual compensation.
8. Reconcile business-critical operations.
9. Reopen traffic only once safety is confirmed and recovery status is communicated.
10. Never report "rollback PASS" without real evidence.

## 103. Sample Rollback Decision Report Template

```markdown
# Rollback Decision – <MIGRATION-ID>

## Scope
- Source A / target B:
- Engine/driver/schema versions:
- Tenant/partition scope:
- Cutover time, authority epoch:
- Incident trigger and affected SLIs:

## Data Cut
- Last A baseline W0:
- Last B committed W_B:
- B->A replay applied through:
- In-flight/UNKNOWN operation count:
- Missing log or coverage gaps:
- Snapshot/transaction consistency:

## Post-Cutover Mutations
- Inserts/updates/deletes since cutover:
- Tombstones/TTL:
- Unique operation IDs and dedup receipts:
- External payment/shipping effects:
- New schema/features impossible to reverse:

## Verification
- Stable-key counts and digests:
- Source/target revisions:
- Order/payment/inventory invariants:
- CDC/outbox/projections/cache:
- Security and tenant isolation:
- Operational capacity and SLO:

## Decision
- Rollback / Roll-forward / Read-only / Recover:
- Risk and RPO/RTO assessment:
- Stop conditions:
- Approvers, timestamps:
- Evidence links and digests:
- Outstanding mismatches:
- Communication and follow-up:
```

Every report must state precisely **what was proven and what remains uncertain**—never stamp `PASS` just to close a ticket.

## 104. Common Misconceptions

**"Rollback = point DNS back to the old cluster."** False once the new cluster accepted writes.

**"A stayed online so it must have all data."** False without verified reverse sync and catch-up.

**"Dual-write keeps both clusters identical."** Partial failures and reordering create divergence.

**"CDC lag=0 is enough."** Gaps, stale gauges, and data mismatches can still exist.

**"Every timed-out request failed to commit."** Commits often succeed right before ACKs drop.

**"Retrying under a fresh ID is safer."** That causes duplicate business effects.

**"Replica NOT_FOUND proves a record does not exist."** It can simply be replica lag or a stale read.

**"An old backup is a complete rollback plan."** Backups omit recent writes and external side effects.

**"Comparing `count` alone suffices."** Missing and extra records cancel out.

**"Document hashes alone verify business correctness."** Hashes ignore cross-document invariants.

**"Timestamp LWW always resolves conflicts cleanly."** Clock skew can overwrite valid commits.

**"The router switch timestamp is the commit watermark."** Old in-flight requests can finish committing afterward.

**"Lease expiration stops old writers automatically."** Enforce real fencing at commit boundaries.

**"Reverting to the old epoch restores the old state."** Epochs must keep rising monotonically to block stale writers.

**"TTLs are just storage cleanup."** TTLs protect idempotency, privacy, and replay windows.

**"Deletes don't need reverse replay since the row is gone."** If A still holds the row, the delete must propagate.

**"New schema only added fields, so old apps write safely."** Old code can strip unknown fields on update.

**"MongoDB change streams turn updates into cross-cluster transactions."** No such guarantee exists.

**"DynamoDB Global Tables automatically resolve all business conflicts."** Multi-region replication does not replace ledgers and invariants.

**"Cassandra repair reconciles every conflict between two clusters."** Anti-entropy does not resolve business divergence.

**"Redis is just a cache so we can flush everything."** Redis may hold durable streams, sessions, or counters.

**"A 1% canary rolls back instantaneously."** Writes committed inside that cohort still need preservation.

**"Roll-forward means ignoring data gaps."** Preservation and correctness gates still apply.

**"External payments roll back alongside the database."** Settled provider captures persist externally.

**"Lowering consistency for migration does not break contracts."** It alters durability and read-your-writes guarantees.

**"HTTP 200 recovery means rollback is finished."** Data, CDC, cache, and security checks remain required.

**"RPO lets us silently drop any writes inside the window."** Drops require business-owner signoff and reconciliation.

**"Having a runbook replaces rehearsing."** Only live fault testing validates assumptions.

## 105. Pre-Cutover Preparation Checklist

```text
[ ] Writer inventory complete, including webhooks, workers, CDC, and backfills.
[ ] Authority/epoch model designed with real commit-boundary enforcement.
[ ] Cutover barrier and in-flight drain / UNKNOWN protocol defined.
[ ] Snapshot + change log catch-up anchored to consistent cut.
[ ] Business IDs and operation IDs remain stable across clusters.
[ ] Idempotent effect and receipt model implemented.
[ ] Delete, tombstone, and TTL lifecycle plan defined.
[ ] Reverse delta journal and retention verified sufficient.
[ ] RPO/RTO, rollback window, and accountable owners finalized.
[ ] Schemas/data models confirmed reversible or risks explicitly documented.
[ ] Drivers, protocols, auth, and TLS verified across both clusters.
[ ] Old cluster retains required capacity, backups, and indexes.
[ ] External side effects covered by reconciliation/compensation plans.
[ ] Unprotected dual-writes without atomicity/reconcilers avoided.
[ ] Canary reads/writes phased strictly by ownership authority.
[ ] Stop, roll-forward, and read-only contingencies prepared.
[ ] Negative tests prove old writers cannot commit post-fence.
[ ] Tested ACK loss, duplicates, out-of-order events, and CDC gaps.
[ ] Tested restore/reverse sync with real post-cutover writes in staging.
[ ] Escalation, approvals, and evidence capture wired up.
```

## 106. Post-Cutover Rollback Decision Checklist

```text
[ ] Verified B holds current authority and documented current epoch.
[ ] Blocked all new write paths into B.
[ ] Captured B's final committed watermark W_B.
[ ] Zero untracked in-flight operations remaining.
[ ] All UNKNOWN operations backed by receipts or handled separately.
[ ] Reverse journal/snapshot covers all state through W_B.
[ ] Zero unresolved gaps, duplicate effects, or replay conflicts.
[ ] Inserts, updates, deletes, and tombstones applied accurately.
[ ] Schema codecs and business ID mappings verified.
[ ] A record counts, unique keys, and canonical digests match.
[ ] Payment, inventory, and order invariants verified.
[ ] External side effects reconciled.
[ ] TTLs and idempotency retention pose no replay risk.
[ ] Read models, caches, and CDC have synchronized watermarks.
[ ] A replication, quorum, indexes, and capacity healthy.
[ ] IAM, ACLs, TLS, and tenant isolation verified.
[ ] New epoch incremented monotonically; stale B writers rejected.
[ ] Canary read+write tests and SLOs pass on A.
[ ] Rollback stop conditions active during reverse cutover.
[ ] Data, DB, and incident owners signed off.
[ ] Report accurately stamps PASS, FAIL, or INCONCLUSIVE.
[ ] Forensic evidence archived with provenance, timestamps, and access control.
```

## Conclusion

**Rollback planning and post-cutover mutation handling** determine whether a NoSQL migration is truly safe. Before cutover, the old cluster can serve cleanly as a fallback. Once the new cluster begins accepting writes, the old cluster turns into a stale replica missing **inserts, updates, deletes, tombstones, transactions, idempotency receipts, and external side effects**. Traffic rollback ceases to be a simple router change and becomes **a reverse authority transfer preserving newly acknowledged data**.

Reliable designs enforce **single authority per key/tenant, cutover barriers, monotonically rising fencing epochs, committed watermarks, stable operation IDs, and replayable journals/outboxes/CDC**. When backing out, the system must **fence the new writer, resolve in-flight and `UNKNOWN` operations, catch the old store up to the final boundary, reconcile content/deletes/business invariants, and only then reopen writes on the returning cluster**. One-way schema changes, cross-system transactions, TTLs, and external side effects are constraints that must be documented explicitly before promising "rollback works."

Rolling back is not always the safest option. When reverse data is incomplete, the legacy schema cannot represent new state, or catch-up busts RTO, **roll-forward, read-only degradation, or verified recovery from backups and committed logs** may be required. Whichever path you choose, decisions must rest on **evidence of data completeness, business invariants, security, and SLOs**—never merely because a cluster answers `PING` or traffic switched endpoints.

The ultimate objective is never **reverting to the old state at any cost**, but **restoring service under a single authoritative data source without losing acknowledged user changes, without duplicating effects, and with a full accounting for any remaining exceptions**.
