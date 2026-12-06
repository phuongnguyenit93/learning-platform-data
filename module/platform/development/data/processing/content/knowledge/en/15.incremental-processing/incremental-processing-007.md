# Handling Late-Arriving or Out-of-Order Change Data

In *incremental processing*, instead of re-reading and recomputing all data after every mutation, pipelines ingest only new records or changes since the previous run. This saves I/O, CPU, and latency, but introduces a major problem: **the order records arrive at the processor is not necessarily the business modification order or source commit order**.

For example, an order's price is edited three times, yet due to networks, partitioning, retries, or checkpoint recovery, the newest edit arrives **before** an older edit. Overwriting current state upon every arrival sends the order "back in time." If a late event lands in an already-reported window, ignoring it corrupts revenue and counts. Conversely, re-adding a redelivered event inflates metrics twice.

Within the **Incremental Processing** chapter of **DATA_PROCESSING**, this lesson teaches you to distinguish types of lateness and misordering, select reliable **keys/versions**, design **UPSERT/DELETE** updates, process events by **event time**, and manage state, watermarks, checkpoints, and backpressure. Examples use Java 17, Java Collections, and the Stream API; guarantees specific to batch, streaming, or distributed execution are called out separately so record-level logic is never confused with operational system guarantees.

## 1. A Change Has Multiple Time and Ordering Axes

A change record typically involves **distinct** markers:

| Concept | Meaning | Usable to determine latest version? |
|---|---|---|
| **Event time** | When the business event occurred per source | Used for windows/reports; **not automatically** DB update order |
| **Commit/log position** | Confirmed order in source log, e.g., CDC position | Usable for change order when guaranteed and scoped by source |
| **Entity revision / sequence** | Monotonic version per entity, e.g., `orderId` | Ideal for picking final state if monotonic and non-reused |
| **Ingestion time** | When ingestion or broker recorded the record | Useful for lag tracking; does not always mirror source order |
| **Processing time** | When a worker executes logic | Used for operational timers/TTLs; not business evidence |
| **Effective time** | When a change takes effect in business terms | Needed for historical reports/temporal joins; may be backdated |

Suppose order `O-17` has these full post-change versions (*after-images*):

| Revision | Current order amount | Event time | Worker arrival time |
|---:|---:|---|---|
| 1 | 1,000 cents | 10:00 | 10:01 |
| 2 | 1,800 cents | 10:02 | **10:08** |
| 3 | 2,500 cents | 10:04 | **10:06** |

Blindly running `state.put(orderId, incomingAmount)` in **arrival** order writes 1,000 → 2,500 → **1,800**, even though revision 3 is newer. The final result is wrong.

When records carry **full post-change state**, selecting the highest revision (with explicit conflict handling) yields the right final state **2,500 cents**. When records carry only **additive/subtractive deltas**, you cannot skip intermediate revisions using that rule and still preserve all effects.

**First principle:** distinguish *transport order*, *data mutation order*, and *business event time* before selecting a processing strategy.

## 2. Lateness, Out-of-Order, Redelivery, and Retroactive Edits Are Distinct Phenomena

| Phenomenon | Example | Risk | Typical action |
|---|---|---|---|
| **Out-of-order change** | Revision 3 arrives before revision 2 | Overwriting newer version with older one | Compare revision/log position; buffer if every transition is needed |
| **Late event** | 10:03 event arrives after 10:00–10:05 report published | Missing contribution or needing report update | Watermark, allowed lateness, upsert/retraction |
| **Redelivery/replay** | Same `changeId` received after timeout | Double-applying impact | Dedup by identity / idempotent sink |
| **Retroactive correction** | Today edits amount of last week's transaction | Historical report becomes inaccurate | Compensate old contribution, recompute window/group |
| **Producer duplicate** | Retry emits new ID with identical intent | Two events look distinct and valid | Needs stable business idempotency key |
| **Late DELETE** | Revision 4 delete arrives after revision 5 recreation | Accidentally deleting newer state | Keep revision/tombstone and reject stale deletes |
| **Missing change** | Receive v1 then v3, v2 absent | Lost effect if records are deltas | Detect gap, replay/backfill, or reconcile snapshot |
| **Same-version conflict** | Two differing payloads share revision 7 | Unclear which is valid | Quarantine, contract error, or source-backed tie-breaker |

Never lump "late" and "duplicate" into one bucket. A delayed valid business event carrying a fresh ID is **not a duplicate**. A redelivery can arrive milliseconds after the first message and is still a duplicate in **change identity**. Sharing an `entityId` does not make events duplicates either: an order undergoes creation, edits, payment, and cancellation across valid changes.

## 3. Change Data Contract: What Must Be Known Before Applying?

A typical change record may carry:

```text
sourceId       = "order-service"
entityId       = "O-17"
changeId       = "chg-03"             # stable across redeliveries
revision       = 3                    # increments per entity
operation      = UPSERT              # UPSERT | DELETE
after          = {amountCents: 2500, orderTime: "..."}  # full image
eventTime      = "2026-11-29T10:04:00Z"
receivedAt     = "2026-11-29T10:06:00Z"
schemaVersion  = 1
```

A minimum contract must specify:

1. **Entity identity:** key `(sourceId, entityId)` or also `tenantId`/namespace? Can IDs be reused after deletion?
2. **Change identity:** does `changeId` remain stable on producer retries? Can one change appear across multiple topics?
3. **Trustworthy order:** per-entity `revision`, `sourceSequence`, or log commit position? Is it unique, monotonic, and what is its scope?
4. **Payload shape:** is each UPSERT a **full state**, **patch**, or **delta**? Are before-images included?
5. **DELETE:** do tombstones carry versions? How long must version markers survive after deletion?
6. **Time:** are `eventTime`, `effectiveTime`, and `receivedAt` explicitly defined for timezone, precision, and mutability?
7. **Missing/replay/conflict:** how are gaps detected? On same-revision payload mismatches, fail or pick by which source order?
8. **Output scope:** do you need latest state, **every individual change**, or historical event-time reports?
9. **Operational guarantees:** offsets/checkpoints, sink transactions, replayability, and state retention limits.

**Never substitute `receivedAt` or `System.currentTimeMillis()` for revisions** when the source provides ordering. Node clocks skew; two commits share timestamps; retries alter arrival time without creating new business changes.

### Global Order vs. Per-Key Order

A `revision` may increment solely per `entityId`: revision 7 of order A **cannot compare** against revision 9 of order B for "which committed first." Multiple Kafka partitions hold independent offsets without global order. A CDC system's log position/transaction metadata may provide commit order within a defined boundary, yet check your exact contract and multi-table/multi-shard handling.

## 4. Two Processing Strategies Depending on Change Shape

### 4.1. Full-State UPSERT: Keep the Latest Revision

If every change for an entity carries **complete post-commit state**, maintain:

```text
state[entityKey] = (maxAppliedRevision, latestAfterImageOrTombstone)
```

Rules:

- `incoming.revision > stored.revision`: apply new state.
- `incoming.revision < stored.revision`: **STALE**, do not overwrite; optionally record metrics.
- `incoming.revision == stored.revision` with identical payload/change identity: **REPLAY**.
- `incoming.revision == stored.revision` with differing payload: **CONFLICT**, never pick arbitrarily.
- UPSERT after DELETE allowed only with a higher revision and **contract permission to recreate** entities.

This yields **accurate final state for the highest observed revision** without requiring every prior revision, *provided* payloads are full after-images and intermediate changes have no mandatory side effects. If revision 3 arrives before revision 2, apply revision 3 right away and discard revision 2 later as stale.

**Limitation:** keeping only the latest snapshot does not prove all intermediate transitions were processed. If business logic must emit invoices per edit, record full audits, adjust inventory per delta, or trigger transition side effects, silently dropping delayed revisions is invalid.

### 4.2. Delta/Patch: Must Preserve Operation Sequence

Suppose a source emits balance operations:

```text
v1: initialize balance = 100
v2: subtract 20
v3: multiply by 2

Correct order: (100 - 20) × 2 = 160
Swapped v2 & v3: (100 × 2) - 20 = 180   # wrong
```

With non-commutative deltas/patches, you must **apply changes in strict source order** or reload a valid snapshot. Options:

- Buffer by `entityKey` and revision, applying the next revision only when predecessors are complete.
- Detect gaps, request missing segments, recover from logs/checkpoints, or reload full after-images.
- Bound pending buffer counts, wait times, and overflow/quarantine handling.
- If the design uses commutative/CRDT operators, ordering dependency lessens **only under mathematically and business-proven conditions**; never assume blind addition tolerates infinite replays.

Even with commutative addition, **redelivering the same delta adds twice** without `changeId` deduplication. Commutativity is **not idempotency**. CDC with before/after images computes compensating deltas without replaying old operations, yet still requires versioning and duplicate guards.

## 5. Java 17: Applying After-Images with Version Protection

The example below models a materialized **current orders** table where each UPSERT holds **full** post-edit values: `amountCents` is positive USD cents and `orderTime` is the business timestamp. `DELETE` removes active status while keeping a **versioned tombstone** to prevent stale updates from resurrecting the record.

The goal is distinguishing **APPLIED**, **STALE**, **REPLAY**, and **CONFLICT**; `receivedAt` is purely observational and **excluded** from change equality checks.

### 5.1. Change and State Model

```java
import java.time.Instant;

record OrderKey(String sourceId, String orderId) {}

enum ChangeKind { UPSERT, DELETE }

record OrderChange(
    OrderKey key,
    long revision,
    String changeId,
    ChangeKind kind,
    Long amountCents,
    Instant orderTime,
    Instant receivedAt
) {}

// Business content of a revision; excludes transport arrival metadata.
record AfterImage(
    ChangeKind kind, Long amountCents, Instant orderTime
) {}

record VersionedState(
    long revision, String changeId, AfterImage after
) {}

enum ApplyDecision { APPLIED, STALE, REPLAY, CONFLICT }

record ActiveOrder(OrderKey key, long amountCents, Instant orderTime) {}
```

Here, `AfterImage(DELETE, null, null)` represents a tombstone. `VersionedState` preserves revisions for deleted records too, while `ActiveOrder` represents active UPSERTs only.

### 5.2. In-Memory Applier with Revision Guard

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

final class LatestOrderStore {
    private final Map<OrderKey, VersionedState> state = new HashMap<>();

    private static AfterImage validate(OrderChange c) {
        if (c == null || c.key() == null
                || c.key().sourceId() == null
                || c.key().sourceId().isBlank()
                || c.key().orderId() == null
                || c.key().orderId().isBlank()
                || c.revision() <= 0
                || c.changeId() == null
                || c.changeId().isBlank()
                || c.kind() == null
                || c.receivedAt() == null) {
            throw new IllegalArgumentException("Invalid change metadata");
        }

        if (c.kind() == ChangeKind.UPSERT) {
            if (c.amountCents() == null || c.amountCents() <= 0
                    || c.orderTime() == null) {
                throw new IllegalArgumentException("Invalid UPSERT after-image");
            }
        } else {
            if (c.amountCents() != null || c.orderTime() != null) {
                throw new IllegalArgumentException(
                    "DELETE must have no after-image values"
                );
            }
        }
        return new AfterImage(
            c.kind(), c.amountCents(), c.orderTime()
        );
    }

    // Simple synchronization for a single-JVM demo.
    synchronized ApplyDecision apply(OrderChange change) {
        AfterImage incoming = validate(change);
        VersionedState previous = state.get(change.key());

        if (previous != null) {
            if (change.revision() < previous.revision()) {
                return ApplyDecision.STALE;
            }
            if (change.revision() == previous.revision()) {
                boolean sameChange =
                    Objects.equals(previous.changeId(), change.changeId())
                    && Objects.equals(previous.after(), incoming);
                return sameChange
                    ? ApplyDecision.REPLAY
                    : ApplyDecision.CONFLICT;
            }
        }

        state.put(change.key(), new VersionedState(
            change.revision(), change.changeId(), incoming
        ));
        return ApplyDecision.APPLIED;
    }

    synchronized List<ActiveOrder> activeOrders() {
        return state.entrySet().stream()
            .filter(e -> e.getValue().after().kind()
                == ChangeKind.UPSERT)
            .map(e -> new ActiveOrder(
                e.getKey(),
                e.getValue().after().amountCents(),
                e.getValue().after().orderTime()
            ))
            .toList();
    }

    synchronized long currentTotalCents() {
        return activeOrders().stream()
            .mapToLong(ActiveOrder::amountCents)
            .reduce(0L, Math::addExact);
    }
}
```

**How it works:**

1. `validate` verifies keys, revisions, operation types, and after-images; bad inputs fail **before** touching state.
2. Only strictly greater revisions can mutate state. Lower revisions never regress state.
3. Equal revisions check both `changeId` and `AfterImage`; differing transport timestamps `receivedAt` do **not** signal a new business edit.
4. DELETE **does not** remove the `Map` entry immediately; the tombstone preserves `revision` so older UPSERTs cannot resurrect the order.
5. Total cents are **recomputed from current materialized state**, preventing inflation from replays/stale events. This is easy to verify, costing `O(numberOfActiveOrders)` per total read.

**Example limitations:** `synchronized` guards operations within **one JVM** only; it replaces neither state/sink transactions nor distributed keyed state. `HashMap` is not crash-durable. Restarting with empty state allows an old revision to be accepted as new. Persisting checkpoints/restores and state schema versioning belong to the runtime or durable store. Here revisions may **skip numbers** because every UPSERT carries a full after-image; if your source emits patches/deltas or mandates side effects per revision, **do not** skip gaps with this rule.

### 5.3. Demonstrating Out-of-Order Revisions, Replays, and Late DELETE

```java
import java.time.Instant;

LatestOrderStore store = new LatestOrderStore();
OrderKey key = new OrderKey("order-service", "O-17");
Instant base = Instant.parse("2026-11-29T10:00:00Z");

OrderChange v3 = new OrderChange(
    key, 3L, "change-3", ChangeKind.UPSERT,
    2500L, base.plusSeconds(240), base.plusSeconds(360)
);
OrderChange v2 = new OrderChange(
    key, 2L, "change-2", ChangeKind.UPSERT,
    1800L, base.plusSeconds(120), base.plusSeconds(480)
);
OrderChange v3Retry = new OrderChange(
    key, 3L, "change-3", ChangeKind.UPSERT,
    2500L, base.plusSeconds(240), base.plusSeconds(600)
);
OrderChange v4Delete = new OrderChange(
    key, 4L, "change-4", ChangeKind.DELETE,
    null, null, base.plusSeconds(720)
);

ApplyDecision d1 = store.apply(v3);        // APPLIED
ApplyDecision d2 = store.apply(v2);        // STALE
ApplyDecision d3 = store.apply(v3Retry);   // REPLAY
long beforeDelete = store.currentTotalCents(); // 2500
ApplyDecision d4 = store.apply(v4Delete);  // APPLIED
long afterDelete = store.currentTotalCents();  // 0
ApplyDecision d5 = store.apply(v3);        // STALE

// Revision 3 was already seen; arriving later, revision 2 does not overwrite.
// DELETE revision 4 takes effect; UPSERT revision 3 does not resurrect order.
```

If two revision-3 records carry different amounts, `apply` returns `CONFLICT` so callers route to investigation rather than picking last-arrived. Variables `d1`–`d5` and the two totals form the basis for the tests later on.

## 6. Incremental Aggregation: Must Compensate Old Contributions

`LatestOrderStore` recomputes totals by scanning current state. Under continuous high volume, systems maintain **incremental aggregates** by customer or day. There, updates cannot just "add new amount"; they must **retract the old contribution** and add the new one.

Let `contribution(old)` be the value the stored version contributed to its group, and `contribution(new)` be that of the valid new version:

\[
 A_{\text{new}} =
 A_{\text{old}}
 - \operatorname{contribution}(\text{old})
 + \operatorname{contribution}(\text{new}).
\]

For a single order:

| Valid change | Old state | New state | Delta on current total |
|---|---:|---:|---:|
| `INSERT v1` | Absent | 1,000 | +1,000 |
| `UPDATE v2` | 1,000 | 1,800 | **+800**, not +1,800 |
| `UPDATE v3` | 1,800 | 2,500 | **+700**, not +2,500 |
| `DELETE v4` | 2,500 | Removed | **-2,500** |
| Replay `v3` after `v4` | Absent, tombstone v4 | Unchanged | **0** |

If v3 arrives **before** v2 carrying a **full after-image**, moving from v1 to v3 applies `+1500`; when v2 arrives later, it is stale and ignored, still yielding 2,500. Yet if v3 carried only `+700` **without** full new state, you cannot skip v2's `+800` delta unless a fresh snapshot or verified aggregation strategy covers it.

### When Group Keys or Business Time Change

Suppose order `O-17` at revision 2 posted to **Nov 29** with 1,800 cents. Revision 3 shifts its business time to **Nov 30** with 2,500 cents:

```text
Before:  (day=2026-11-29, amount=1800)
After:   (day=2026-11-30, amount=2500)

date[2026-11-29] -= 1800   // retract from old group
date[2026-11-30] += 2500   // add to new group
```

Updating only the new day leaves stale contributions stranded in the old day. For `customerId`, currency, partitions, or event-time windows, follow the same rule: **remove old contribution, add new contribution**.

**Precondition for accurate updates:** state must retain the **old value** and **old group key** or have a way to reconstruct them. Updating revision state, group totals, and sink writes must coordinate atomically or via idempotent/changelog protocols, otherwise mid-step crashes drift figures. `Math.subtractExact` and `Math.addExact` catch JVM integer overflow/underflow; they do not provide distributed transactions.

### Avoid the Broken `SUM(DISTINCT amount)` Workaround

Two distinct orders sharing 1,800 cents are both valid orders. `SUM(DISTINCT amount)` drops real revenue, while `COUNT(*)` over a changelog counts multiple revisions of one order. Pick the proper **grain** (one current row per entity vs. one change event) and keys per contract.

## 7. When Must You Wait for Missing Revisions?

**Increasing revisions** indicate order, not that every revision arrived. Two scenarios exist:

**Case A — full after-images, only current state needed:** holding v1, receive v3 before v2. Apply v3 immediately and discard v2 when it arrives. The system must disclose that intermediate states do not trigger standalone business side effects; full audit trails belong in a separate changelog.

**Case B — patches/deltas or every transition must run:** holding v1, receive v3 while v2 is missing. You must wait for or fetch v2 first, because:

```text
Initial state = 100
v2: SUBTRACT 20
v3: MULTIPLY 2

Right: 160
Wrong if applying v3 then v2: 180
```

Delta handling under **contiguous per-key** revisions:

```text
expectedRevision = lastAppliedRevision + 1
if incoming.revision == expectedRevision:
    apply delta atomically; increment lastAppliedRevision
    drain buffered changes while next revision is available
else if incoming.revision > expectedRevision:
    buffer by revision, request missing segment
else:
    recognize replay/stale; verify change identity if possible
```

This is pseudocode, **not** copy-paste logic for every source: some producers use global sequences with gaps per entity, where `lastRevision + 1` is **not** the next valid entity revision. Verify a **per-key contiguous sequence** contract, or use log offsets/queries to know whether changes are genuinely missing.

**Bounded buffering is mandatory.** If v2 never arrives, v3 must not hang forever. Set caps on pending keys, queue depth, and wait time; on timeout, fetch a fresh snapshot, request replay, quarantine the key, or fail per accuracy requirements. Never silently skip gaps and keep applying patches blindly.

### Does "Latest Update Wins" Truly Mean Last-Write-Wins?

"Last" must specify **last committed at source** vs. **last received by consumer**. "Last received wins" on out-of-order streams almost certainly regresses versions. When multiple producers write concurrently without source-guaranteed total order, timestamp-based resolution requires explicit ownership/conflict policies; never treat system clocks as an ideal global clock.

## 8. Event-Time, Watermarks, and Late Data

**Out-of-order revisions** differ from **events arriving late relative to event-time windows**. Even a highest-revision UPSERT can modify a transaction in a **past window**.

Suppose total-revenue window `[10:00, 10:05)` emitted when the watermark reached 10:05. Afterward, an event with `eventTime=10:03` arrives. Whether it is processed depends on the **allowed lateness** contract and whether window state is still retained.

```text
Event time:  10:00 -------- 10:03 -------- 10:05 -------- 10:07
                                E            window end    allowed lateness end
                                |
Processing time:        ... later arrival ...
                                |
Watermark:  event-time progress determined by runtime
```

A design may:

1. Emit **provisional** results when the watermark passes window end.
2. Accept and adjust late arrivals still within allowed lateness.
3. Emit **UPDATE/retraction/upsert** keyed by the same window rather than appending an unlinked total.
4. After passing finality per contract, stop routine updates; route overdue records to reconciliation/backfill or logged rejection policies.

**Watermarks are an event-time progress signal, not absolute proof that all old events have arrived.** Moreover, watermarks **do not order CDC revisions** and never replace `changeId` or version checks. A valid late event may carry the latest revision, while an old-revision edit arriving within the active window is still stale.

### Retroactive Corrections Beyond Windows

If a new revision today edits `orderTime` or amount for last week's order, correcting old daily revenue falls **outside normal allowed lateness**. That requires a **historical correction/backfill** path:

- Identify affected old and new windows/groups.
- Resolve properly versioned before/after states.
- Emit adjustments or recompute historical reports from reliable snapshots/changelogs.
- Attach `revision/runId` and ensure sinks replace prior values cleanly.

This is a business decision on **historical mutability**, not simply "waiting longer on watermarks." For permanently closed books, you can post adjusting entries to a subsequent period instead of rewriting past periods; the two semantics differ and must be documented.

## 9. CDC and Backfills: Transitioning from Snapshots to Incremental Changes

In database pipelines, *change data capture* (CDC) reads changes from logs/event streams. On initial startup, systems usually need an **initial snapshot** before streaming subsequent CDC. Misaligning the boundary either **drops** updates made between capture and stream start or **applies the same change twice**.

Conceptual model:

```text
T0: start consistent snapshot / record log cut
  |
  +---- read table state at snapshot boundary
  |
  +---- record or buffer changes by commit/log position
  |
T1: snapshot completes
  |
  +---- transition to CDC without gaps / handle overlap idempotently
  |
  +---- maintain log position checkpoint alongside state
```

Mandatory questions:

- Is the snapshot consistent across tables/pages read? Which **log position/transaction boundary** does it match?
- Are changes occurring mid-snapshot buffered/replayed from the exact cut?
- If a change appears in both snapshot and CDC, how does overlap detection prevent double effects?
- Does transaction order/commit-marker metadata preserve multi-table update atomicity?
- Does the CDC log retain enough history to catch up after long snapshots/backfills?
- After failures/restarts, do source checkpoints and materialized state recover consistently?

You cannot treat `MAX(updated_at)` as a **universally safe** cursor for any DB: rows tie on timestamps, clocks do not guarantee commit order, updates can backdate timestamps, and DELETEs vanish from live-table queries. When stuck with `updated_at`, recognize limits, add tie-breakers, intentional overlaps, reconciliation, and dedicated tombstone capture per source capabilities.

### Historical Backfills While Live Pipelines Run

A backfill batch can deliver **older** revisions after newer CDC. For a latest-state materialized sink, version guards prevent backfills from regressing state. Yet when backfilling to **recompute a historical report**, you must not drop historical rows just because newer revisions exist in current state; run under **isolated snapshot/as-of scope and output versions**, or rebuild historical outputs from the changelog.

**Updating current state** and **recomputing history** are distinct tasks; applying a blanket "stale → drop" policy to both yields incomplete historical data.

## 10. DELETE, Tombstones, and Version Retention Limits

A DELETE can arrive late or replay. Erasing all entity traces on DELETE allows a late older UPSERT to "resurrect" the entity:

```text
v3 UPSERT: amount=2500
v4 DELETE: entity gone
    (if stored revision is also wiped)
v2 UPSERT arrives late: amount=1800
    -> bug: recreates deleted entity
```

Keeping `tombstone = (entityKey, deleted=true, revision=4)` rejects v2 as stale. If business rules allow recreating the same `entityId`, the recreation must carry a **higher revision/epoch**, or a distinct new identity key.

Choose **tombstone retention** based on:

- Replay windows and outage durations needing protection.
- CDC log retention and historical backfill capability.
- Non-reuse ID guarantees or namespace/epoch rules.
- Whether another durable version-high-watermark store exists.
- Data deletion/privacy mandates on replicas and logs.

If tombstones expire after a 24-hour TTL while sources can replay 30-day-old records, deletion correctness cannot be guaranteed. Persist **minimum version/fence** records or durable deletion markers scoped properly rather than relying on a short-TTL in-memory `HashMap`.

## 11. Deduplication, Checkpoints, Idempotency, and Commit Boundaries

Keeping the latest revision stops stale overwrites, yet **does not automatically protect** side effects in downstream steps. Consider this failure:

```text
Receive change v5
   -> update state
   -> write aggregate to sink
   -> commit source offset
        |
        +-- crash after sink write, before offset commit
        |
Restart -> replay v5
```

If state and offset restore to **pre-v5**, v5 looks fresh again. If the sink only `INSERT`s amounts or publishes unkeyed messages, impact doubles. Pick appropriate safeguards:

- Persist **state + source progress** into a runtime-consistent checkpoint.
- Write results via **upsert on stable output keys** with version guards (e.g., `(sourceId,orderId)` or `(customerId,windowId)`).
- Use **transactions/outbox** when coordinating processed markers with DB writes or broker publishes.
- For non-rollbackable side effects, use **receiver idempotency keys** or explicit compensating workflows.
- Support replay and reconciliation across crashes at every write boundary.

Never label a pipeline "end-to-end exactly-once" just because Java `state.put` runs synchronously or Kafka offsets commit. Guarantees depend on sinks, transactional boundaries, versioning, and redelivery handling.

### Separating Redelivery Checks from Out-of-Order Checks

Suppose we receive:

```text
v2 changeId=c2
v3 changeId=c3
v2 changeId=c2 (redelivered)
v3 changeId=c3 with different payload (conflict)
```

`LatestOrderStore` returns `STALE` for v2 once v3 is applied; storing only latest state **cannot distinguish** first-time late v2 from replayed v2. If operational stats need exact **replay tracking for older changes**, retain `changeId` sets/logs in a separate dedup store sized for retention. For v3 with matching revision and differing payload, `CONFLICT` triggers immediately because stored state is still v3.

**Check ordering** depends on requirements: schema validity, identity, revision, content conflict, and retention. Do not misclassify all old events as "duplicates" in ops metrics when they are genuinely unprocessed late arrivals.

## 12. Distributed Processing and Backpressure

In distributed systems, updates to the **same entity** must hit the same state/version owner or an atomic **compare-and-set/conditional write** store. If two workers concurrently process `v2` and `v3` using isolated `HashMap`s:

```text
Worker A: reads revision=1, prepares write v2
Worker B: reads revision=1, prepares write v3
Worker B: writes v3
Worker A: writes v2  -> state regresses
```

Non-atomic check-then-write fails. Safeguards include:

- Partition/route by entity key with keyed state ownership, checkpointing, and rescale support.
- Versioned conditional DB updates, e.g., `UPDATE ... WHERE current_revision < incoming_revision`, paired with INSERT/DELETE and conflict handling.
- Backend-appropriate compare-and-set or transactions checking write counts and using bounded retries.

**No default global order exists** across partitions. When a single change mutates multiple entities/tables as one transaction, use transaction metadata, commit boundaries, or reconciliation; sorting by `receivedAt` on one worker does not reconstruct cross-partition commit order.

### Backpressure and Out-of-Order Buffers

When buffering revisions awaiting gaps, each key accumulates state. If the source outpaces processing or an upstream gap lingers:

| Symptom | Possible cause | Required response |
|---|---|---|
| `pending_versions` grows steadily | Persistent gaps, dropped CDC, slow sink | Re-fetch/replay, timeouts, state caps |
| High `max_pending_age` | Ordering blocked | Alert on stalled progress; route key to reconciliation |
| High `hot_key_rate` | One entity receives heavy churn | Contract-compliant batching/routing, optimize state |
| Rising `late_event_rate` | Network lag or misaligned watermarks | Inspect source/partition lag, review late policy |
| Large `checkpoint_duration` | Bloated state/buffers | Apply backpressure, tune backend, never slash TTLs blindly |
| Rising `conflict_count` | Producer reuses revisions or schema drift | Quarantine source, reconcile payloads and contract |
| Rising `sink_retry_rate` | Sink cannot keep up | Idempotent retries, backpressure, concurrency limits |

Never grow unbounded `List` buffers in RAM. Enforce quotas on pending keys, change counts, bytes, wait durations, and spill/restore policies. Shrinking retention or dropping late records to save memory **changes semantics** and must be approved alongside correctness requirements.

## 13. Testing Across Arrival Orders, Not Just Static Inputs

A proper incremental test runs **the same change set under multiple arrival orders**, verifying materialized state and outputs against contract. With full after-images and monotonic revisions, each entity's final state must match its **highest valid observed revision**, regardless of arrival order.

### Test Matrix

| Scenario | Ordering/condition | Property to prove |
|---|---|---|
| In-order | v1 → v2 → v3 | Current state is v3 |
| Out-of-order | v3 → v1 → v2 | Still v3 under full after-image |
| Exact replay | v3 → v3 with newer `receivedAt` | `REPLAY`, state/totals unchanged |
| Same-revision conflict | v3 amount 2500 → v3 amount 2600 | `CONFLICT`, never silently overwrite |
| Newer DELETE | v3 UPSERT → v4 DELETE | No active order, revision 4 retained |
| Stale UPSERT after DELETE | v4 DELETE → v2 UPSERT | `STALE`, entity never resurrects |
| Newer UPSERT after DELETE | v4 DELETE → v5 UPSERT | Applied only if contract allows recreation |
| Missing revision in full image | v1 → v3 | Latest state can be v3; explicit audit/gap policy |
| Missing revision in delta | v1 → v3, missing v2 | Buffer/reconcile, never apply patch blindly |
| Group/date move | v2 day A → v3 day B | Subtract old from A, add new to B |
| Late event | Old event-time window, late arrival | Follows watermark/allowed lateness to update or reconcile |
| Post-close retroactive fix | New revision edits last month's report | Routes to historical correction or adjusting period |
| Snapshot/CDC overlap | Change present in both snapshot and log | Business impact applied only once |
| Snapshot/CDC gap | Change between snapshot and catch-up | No committed change dropped |
| Crash before/after sink | Replay on restore | Final result uninflated thanks to idempotency |
| Multi-worker race | v2 and v3 on same key concurrently | Atomic version guard prevents regression |
| Tombstone TTL | Replay after marker purged | Never guarantee beyond retention; add fence if needed |
| Cross-source ID collision | Two sources share `entityId`/`changeId` | Proper key namespacing avoids conflation |
| Arithmetic overflow | Cents total exceeds `long` | Throws cleanly, never half-updates |

### Direct Java 17 Verification

Continuing `LatestOrderStore` and the variables from Section 5.3:

```java
if (d1 != ApplyDecision.APPLIED
        || d2 != ApplyDecision.STALE
        || d3 != ApplyDecision.REPLAY
        || d4 != ApplyDecision.APPLIED
        || d5 != ApplyDecision.STALE
        || beforeDelete != 2500L
        || afterDelete != 0L) {
    throw new AssertionError("Incorrect revision/DELETE handling");
}

LatestOrderStore another = new LatestOrderStore();
// Different arrival order over the same full versions.
another.apply(v2); // APPLIED: 1800
another.apply(v3); // APPLIED: 2500
if (another.currentTotalCents() != 2500L) {
    throw new AssertionError("Latest state depends on arrival order");
}

OrderChange conflict = new OrderChange(
    key, 3L, "change-3-conflict", ChangeKind.UPSERT,
    2600L, base.plusSeconds(240), base.plusSeconds(960)
);
if (another.apply(conflict) != ApplyDecision.CONFLICT
        || another.currentTotalCents() != 2500L) {
    throw new AssertionError("Same revision conflict was hidden");
}
```

**Test limitation:** in-RAM state does not simulate crashes, checkpoints, database transactions, buffered deltas, stream windows, or CDC logs. Those require integration tests that **permute emission order, drop network links, replay from old offsets, repartition, and swap snapshots**, comparing against recomputation from a pinned source.

## 14. Reconciliation, Metrics, and Reproducibility

Do not monitor only "processed N changes." Track both changes **that mutated state** and those that did not:

| Metric/field | Meaning |
|---|---|
| `incoming_change_attempts` | Total deliveries including retries |
| `applied_revision_count` | Changes with newer revisions updating state |
| `stale_revision_count` | Revisions lower than entity's latest state |
| `replay_count` | Same change identity/payload replayed within tracking scope |
| `same_revision_conflict_count` | Same revision with inconsistent payload/ID |
| `missing_revision_gaps` | Meaningful gaps per sequence contract |
| `max_pending_age` / `pending_bytes` | Buffer pressure from out-of-order/gaps |
| `late_event_count` / `late_rejected_count` | Late events accepted or rejected by window policy |
| `historical_corrections` | Changes modifying previously emitted reports/windows |
| `tombstone_count` / `tombstone_evictions` | Tombstone footprint and eviction rate |
| `cdc_offset_lag` / `snapshot_catchup_lag` | Progress relative to source |
| `state_restore_failures` / `sink_retry_count` | Recovery/replay risk |
| `reconciliation_mismatch_count` | Drift between incremental state and recomputation |

Record run/output metadata such as `sourceSnapshotId`, `sourceLogPosition` (or per-partition offsets), `schemaVersion`, `transformVersion`, `watermark/allowedLatenessPolicy`, timezone, and state version. Avoid putting high-cardinality `entityId` or `changeId` values in metric labels; use access-controlled logs/traces for investigation.

### Reconciling Against Recomputation

A good incremental pipeline retains **an authoritative source or history sufficient for verification**:

1. Pick a pinned snapshot or log cut.
2. Reconstruct materialized state from the full snapshot plus all valid changes through that cut.
3. Recompute totals per grain and time contract.
4. Compare with incremental state/aggregates **at the identical cutoff, filters, schema, units, and versions**.
5. On mismatch, classify the cause: missed change, replay, stale overwrite, missing tombstone, late correction, join fan-out, timezone, or arithmetic bug.

Never compare a report computed at current processing time against a recomputation over an older snapshot and call it a bug. Both sides must share **data boundaries** and historical-update policies.

## 15. Pre-Deployment Checklist for Late-Arriving Changes

1. **Do changes carry after-images, patches, or deltas?** Can intermediate revisions be skipped without corrupting state?
2. **What are the entity key and change key?** Are namespaces, tenants, sources, and ID-reuse policies defined?
3. **Which field represents trustworthy edit order?** Per-key revision, log position, or transaction sequence? Is monotonicity/contiguity guaranteed?
4. **When revision < current state**, do you drop, record metrics, audit, or reconstruct historical outputs?
5. **When revision == current state but payloads differ**, is conflict handling defined rather than silently taking last-arrived?
6. **Do DELETEs carry tombstones/versions?** Could a stale UPSERT resurrect them after cleanup?
7. **If deltas miss a revision**, how are buffers and reconciliation bounded? Can a reliable fresh snapshot be fetched?
8. **Do aggregates retract old contributions?** When amount, `customerId`, `eventTime`, or window changes, do both old and new groups update?
9. **How do event-time windows handle late arrivals?** Do watermarks, allowed lateness, updates/retractions, and finalized reports align?
10. **Is the snapshot-to-CDC handoff** guaranteed gap-free with idempotent overlap handling?
11. **How do checkpoints, offsets, state, and sinks** coordinate across crashes at each step? Are output keys stable?
12. **In distributed mode**, do changes for the same entity share a state owner or atomic conditional writes?
13. **Are buffers/backpressure** bounded in change count, wait time, memory, and recovery time?
14. **Can reconciliation** recompute from a snapshot/changelog at the exact same cutoff and versions?

**Conclusion:** handling late-arriving or out-of-order change data is not merely "sorting a list." It requires defining **change identity, source ordering, payload shape, and output semantics**. With full after-images, revision guards and tombstones prevent latest state from regressing; with deltas/patches, you must preserve order and detect missing changes; for event-time reports, past windows must update or compensate per watermarks and late-data policies. Combining versioning, idempotency, checkpoints, bounded state, and snapshot reconciliation enables **DATA_PROCESSING** pipelines to run incrementally without trading away correctness.
