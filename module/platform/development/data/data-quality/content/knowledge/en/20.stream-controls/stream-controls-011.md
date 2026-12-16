# State Recovery and Post-Restart Verification

## 1. Why a Running Pipeline Does Not Mean Recovery Succeeded

A **DATA_QUALITY** pipeline continuously reads sales events, scores quality rules, aggregates results into time windows, and sends eligible data downstream. At 10:08, a worker fails and restarts. The UI reports `RUNNING` and the broker resumes delivering messages. Yet within minutes, valid revenue totals on the dashboard **jump abnormally**, even though the source emitted no extra transactions.

Possible causes include:

- The worker **restored the read cursor** yet **did not restore window state**, dropping already-processed events.
- The worker restored state yet **forgot which event IDs had been scored**; redelivered messages became new transactions.
- An older checkpoint replayed events while a **non-idempotent sink** appended them again.
- Window aggregates and watermarks/timers came from **different checkpoint versions**, closing windows too early or never closing them.
- A newer code version deserialized state under an **incompatible old schema**, skipping or misinterpreting values.
- The consumer ACKed offsets before persisting full results: crashing made part of the data **vanish permanently** from the pipeline.
- The restarted pipeline keeps running, yet **post-restart quality gates were skipped**: missing source partitions, missing expected events, stale references, or pending unpublished outbox rows remain unresolved.

**Successful recovery** cannot be defined as the process coming back up or reconnecting to the broker. You must prove **logical state, inputs, outputs, and quality evidence** are consistent at a reproducible boundary.

Within the **Stream Controls** chapter, this lesson explains how to build the **checkpoint → crash → restore → replay → reconcile → release** lifecycle, integrating the data quality dimensions **completeness, validity, accuracy, consistency, uniqueness, and timeliness** rather than checking format alone.

### Learning Outcomes

After this lesson, you can:

1. Distinguish **restart**, **recovery**, **reprocessing**, **replay**, **backfill**, and **correction**.
2. Identify the components that must be persisted atomically in a checkpoint: **source positions, keyed state, deduplication, event-time timers, watermarks, rule versions, and sink/output transaction state**.
3. Understand the difference between **at-least-once delivery**, **exactly-once state updates**, and **exactly-once logical effects downstream**.
4. Design startup preflight, fencing, checkpoint checksum/compatibility checks, fallbacks, replay idempotency, and **BLOCK/ALLOW** gates.
5. Work through a recovery scenario covering **12 physical receipts, 10 logical events, one checkpoint, and two windows** in **PostgreSQL and Java 17**.
6. Build metrics, evidence, runbooks, crash tests, and explain the risks of partial recovery.

## 2. Terminology and Guarantee Boundaries

### 2.1. Six Terms Commonly Confused

| Term | Meaning | What must NOT be assumed |
|---|---|---|
| **Restart** | Process starts running again. | Does not prove state was restored cleanly. |
| **Restore** | Loads a selected snapshot/checkpoint/savepoint into operator state. | Does not yet prove external sinks match the snapshot. |
| **Recovery** | Restores, resumes source, replays/reprocesses, syncs outputs, and verifies invariants. | Not merely loading a checkpoint file. |
| **Replay** | Re-reads a slice of source/historical messages by offset, version, or cutoff. | Can cause duplicate side effects without idempotency. |
| **Backfill** | Reprocesses missing or corrected historical ranges. | Never defaults to restarting at the latest cursor. |
| **Correction/retraction** | Emits a valid adjusted version under consumer semantics. | Never erases prior decisions or historical records. |

**Checkpoints** are usually fault-tolerance snapshots taken periodically by the engine protocol; **savepoints** are typically triggered intentionally for upgrades/migrations. This distinction is conceptual—implementation specifics depend on the engine. A **database snapshot** or **broker offset commit** alone does not constitute a complete checkpoint.

### 2.2. What Must a Valid Checkpoint Contain?

| Component | State to preserve | Impact if lost |
|---|---|---|
| **Source cursor** | Offset/sequence of **each input partition**, source epoch/transaction boundary. | Drops or replays the wrong range. |
| **Keyed operator state** | Counts, sums, aggregates, pending evaluations, event IDs/versions. | Window counts/sums reinitialize incorrectly. |
| **Deduplication state** | Idempotency keys or durably persisted ledger entries. | Transport retries spawn duplicate events/records. |
| **Event-time state** | Watermarks, timers, window start/end, allowed lateness. | Windows close wrongly or emit duplicate outputs. |
| **Rule/config versions** | Schema/rule/policy/amount semantics at the checkpoint. | Same bytes produce different outcomes unrecorded. |
| **Reference cutoffs** | Catalog/ledger snapshots, source manifest ID, and knowledge cutoff. | Replay peeks "into the future," breaking reproducibility. |
| **Sink/output transaction state** | Pending transactions, outbox IDs, last committed revisions. | Source advances while output is lost or double-emitted. |
| **Integrity metadata** | Checkpoint ID, parent/epoch, schema version, storage generation, digest, creation time. | Selects a wrong or corrupted checkpoint undetected. |

Everything need not sit in **one file**. The essential invariant is that these components share **consistent snapshot semantics**, backed by appropriate manifests and transactional boundaries. Some systems store dedupe in a durable database while others keep it in keyed state; either design must prove consistent recovery across source and sink.

### 2.3. Why Committing Offsets Alone Is Never Enough

Suppose:

```text
Read:     offsets 100..108
Persisted: state only up to offset 104
Committed source cursor: next_offset=109  (WRONG)
Crash
Restart:  reads from offset 109
```

Offsets 105–108 were "skipped" because checkpoint state lacked their results. The consumer keeps running yet **loses results for those four offsets**; if a few events happen to reappear at later offsets, partial recovery may occur by accident, which is no completeness guarantee. A **lower actual denominator** paired with `COUNT(FAIL)=0` makes dashboards look healthier than reality.

A proper checkpoint binds **protected state** to the **corresponding read cursor**. Across multiple input partitions, this is **a vector of offsets/positions**, not a single scalar offset. Partition layout changes or rescaling require designed mappings and ownership epochs.

### 2.4. Three Guarantee Levels That Must Be Named Accurately

| Guarantee level | Scope | Example limitation |
|---|---|---|
| **At-least-once delivery** | Messages may be redelivered after crashes. | Broker redelivery produces 2 receipts for one event. |
| **Exactly-once state semantics** | Where supported by engine/protocol, internal state reflects each source event once, even under replay. | Does not automatically make an external API execute only once. |
| **Exactly-once logical effect** | Dedupe/transactions or idempotent downstream ensure each business effect applies once. | Requires contracts across source, state, output, and sink; never promise it from a checkpoint flag alone. |

An operator may have **exactly-once state**, yet an HTTP sink charged **twice** after a timeout if each attempt generated a fresh idempotency key. Conversely, downstream can be idempotent and avoid duplicate business effects even when the broker redelivers messages. Always state the **scope** of fault-tolerance guarantees.

### 2.5. Crash Consistency vs. Application Consistency

A checkpoint can be **valid in bytes/checksum** yet **semantically invalid** because rule versions changed, the source manifest shifted, sink revisions regressed, or event-identity policies differed. Post-restore verification therefore needs both:

- **Technical integrity checks:** checksum/digest, schema, file generation, checkpoint status, source positions.
- **Business correctness checks:** expected population, dedupe/identity, PASS/FAIL rule outcomes, cutoff totals/checksums, windows, and downstream effects.

A `CHECKPOINT_READ_OK` status must never be renamed to `DATA_QUALITY_CERTIFIED`.

## 3. Fault-Tolerant Architecture of a Stream-Control Pipeline

### 3.1. Data Plane and Control Plane Diagram

```mermaid
flowchart TD
    A["Broker/CDC source + partition offsets"] --> B["Durable ingress/inbox"]
    B --> C["Event identity + version + dedupe"]
    C --> D["Event-level DATA_QUALITY rules"]
    D --> E["Keyed window state + timers + watermark"]
    E --> F["Quality gate + window revision"]
    F --> G["Transactional outbox / checkpoint-aware sink"]
    G --> H["Idempotent downstream consumers"]
    B --> I["Checkpoint coordinator"]
    C --> I
    E --> I
    G --> I
    I --> J["Checkpoint manifest + source positions + state digest"]
    J --> K["Restore controller"]
    K --> L["Verify integrity, ownership, versions & epochs"]
    L --> M{"Startup gate"}
    M -->|"PASS"| N["Restore + replay from checkpoint offsets"]
    M -->|"BLOCK"| O["HOLD/incident + approved fallback"]
    N --> C
    N --> P["Post-restart reconciliation + source/manifest coverage"]
    P --> Q{"Recovery verified?"}
    Q -->|"YES"| R["Release consumer/publication"]
    Q -->|"NO"| O
```

**Two planes:** the data plane moves payloads and updates state; the control plane commits checkpoints, ownership epochs, policy versions, gates/evidence, and recovery verdicts. When the control plane fails, never allow the data plane to keep certifying data via an unverified checkpoint.

### 3.2. Atomic Checkpoints Must Prevent "Half-New, Half-Old" State

Consider three versions:

```text
C0: source next_offset=100, empty operator state
C1: source next_offset=105, state holds e01..e05
C2: source next_offset=110, state holds e01..e10
```

This is an **illustrative scenario of an in-flight checkpoint**, not a claim that C2 existed in the Section 4 crash timeline. If C2 is being written and the process crashes **before the coordinator commits C2**, the system must pick **C1** as the last completed checkpoint and replay from offset 105. Never mix C2's cursor (`110`) with C1's state (`5 events`).

"Committing" C2 requires a manifest recording all completed state handles and source positions under the system's barrier/transaction protocol; temporary files for C2 must never be promoted to a valid checkpoint merely because they exist in object storage.

### 3.3. Where a Crash Happens Determines What Duplicates or Drops

| Crash point | Under naive processing | Required protection |
|---|---|---|
| Before receiving source message | Worker continues reading from cursor. | Controlled recovery owner/lease. |
| After receive, before saving receipt | Broker redelivery can occur. | At-least-once + durable inbox. |
| After updating event state, before checkpoint completes | Replay re-applies event if state wasn't committed. | Restore state and cursor **from the same checkpoint**, idempotency. |
| While uploading checkpoint | Partial checkpoint mistaken as completed. | Atomic manifest/commit marker and checksum. |
| After external sink side effect succeeds, before state/output commit | Retry re-invokes sink and duplicates effect. | Stable operation key, sink idempotency, reconciliation. |
| After DB outbox commit, before broker ACK | Broker redelivers while old outbox remains. | Inbox dedupe, outbox idempotent publisher/consumer. |
| After checkpoint commits, before output publish | State advanced yet sink missed output. | Transactional/outbox pending output and recovery poller. |
| After owner failover, old worker still alive | Two workers concurrently emit the same window revision. | Lease epoch/fencing; sink rejects stale writers. |

**No single "restart" command covers every row of this table automatically.** Protocols, locks, state/version tracking, and post-recovery verification are all essential.

### 3.4. Fencing: Old Workers Must Never Write After a New Owner Takes Over

Suppose worker A held epoch `41`, and on failover worker B receives epoch `42`. Protect writes via:

```text
Writer A: (job=POS, epoch=41) -> rejected from writing new state/output
Writer B: (job=POS, epoch=42) -> allowed to write while lease valid
```

Fencing tokens must be checked **right at the target store/sink**: DB compare-and-swap, epoch-aware sink APIs, or transactional ownership. Worker A noticing an expired lease in RAM does not prevent an already-dispatched HTTP request from completing. For external APIs lacking fencing, maintain **stable business idempotency** and effect reconciliation.

### 3.5. State TTL: How Long Must Deduplication State Survive?

An event `e02` can reappear due to:

- Broker redelivery after a crash.
- Consumer partition rebalancing.
- Delayed producer retries.
- Manual DLQ redrives.
- Historical backfills days later.

If dedupe state TTL is only 30 seconds while replay happens 5 minutes later, `e02` can be miscounted as new. Set TTLs from **source retention, replay horizon, allowed lateness, redrive capability, and business identity semantics**. You do not have to keep everything in RAM forever: offload to durable idempotency ledgers, compacted state, state-backend TTL, tombstones, or approved batch archives. **Dedupe TTL expiration** must be a documented, controlled risk—not a silent "optimization."

## 4. Golden Dataset: One Checkpoint and Two 5-Minute Windows

We use a **simplified single-Kafka-partition** problem with contiguous offsets **100–111**. Real systems span multiple partitions with offset gaps/transactions/compaction; **never generalize contiguous-offset assumptions blindly to production**.

### 4.1. Data Contract

| Attribute | Illustrative value |
|---|---|
| `source_system` / `tenant_id` | `POS` / `training` |
| `business_date` / time zone | 2026-12-09, UTC |
| Source event ID/version | `e01–e10`, `v1` |
| Processing grain | One logical `SALE` event per verified ID/version |
| Rule | `SALE_AMOUNT_VALIDITY v1`: amount non-null and `>=0` |
| Windows | W0 `[10:00,10:05)`, W1 `[10:05,10:10)` by event time |
| Expected manifest | W0: e01–e05, W1: e06–e10, confirmed by source |
| Source cursor | `next_offset` = offset of the **next record** to read |
| Checkpoint C1 | After offset 104, `next_offset=105` |
| Crash | After worker processes offset 108 yet **before next checkpoint** |
| Restart | Restore C1 then replay from offset 105 |

Never confuse **next offset 105** with "already processed offset 105." C1 covers offsets `100,101,102,103,104`; the first record to read on restore is **105**.

### 4.2. Table of 12 Physical Receipts

| Offset | Event ID | Event time UTC | Amount VND | Notes |
|---:|---|---|---:|---|
| 100 | e01 | 10:00:15 | 100 | W0, PASS |
| 101 | e02 | 10:01:05 | 200 | W0, PASS |
| 102 | e03 | 10:02:00 | 50 | W0, PASS |
| 103 | e04 | 10:03:30 | **−20** | W0, FAIL `NEGATIVE_SALE_AMOUNT` |
| 104 | e05 | 10:04:40 | 150 | W0, PASS |
| 105 | e06 | 10:05:10 | 80 | W1, PASS |
| 106 | e07 | 10:06:10 | 120 | W1, PASS |
| 107 | e08 | 10:07:00 | **NULL** | W1, FAIL `MISSING_AMOUNT` |
| 108 | e09 | 10:08:00 | 90 | W1, PASS |
| 109 | e10 | 10:09:40 | 110 | W1, PASS |
| 110 | e02 | 10:01:05 | 200 | **Verified redelivery** of e02 (v1, identical payload) |
| 111 | e09 | 10:08:00 | 90 | **Verified redelivery** of e09 (v1, identical payload) |

Here, redeliveries are **verified** with matching event ID/version, event time, amount, and payload signature—not mere string matches on event ID. `e02` was saved in checkpoint C1, while `e09` occurred **after C1**, replays from offset 108, and reappears at 111. Both cases test post-restart deduplication.

### 4.3. State of Checkpoint C1

At committed checkpoint **C1**:

```text
checkpoint_id: C1
checkpoint_epoch: 41
source: POS / training / partition-0
next_offset: 105
included_offsets: 100..104
state_schema_version: v1
rule_version: SALE_AMOUNT_VALIDITY/v1
selected_events: e01,e02,e03,e04,e05
W0:
  logical_events=5
  PASS=4
  FAIL=1 (e04)
  PASS_amount_sum=500
W1:
  logical_events=0
dedupe_keys: e01/v1..e05/v1
watermark_at_checkpoint: illustrative 10:04:30 UTC
checkpoint_status: COMMITTED
```

**Principle:** checkpoints must capture window state/timers/watermark alongside the source cursor in the same snapshot. The listing above is a **human-readable summary**, not an actual binary/serializer manifest; production also needs integrity digests, state handles, source generations, and sink transaction references.

### 4.4. What Happened After C1 Before the Crash

The worker processed offsets **105–108**, i.e., e06–e09. In-RAM state at that moment:

```text
W1 (not yet checkpointed):
  logical_events=4  (e06,e07,e08,e09)
  PASS=3            (e06,e07,e09)
  FAIL=1            (e08 missing amount)
  PASS_amount_sum=80+120+90=290
next_offset_in_memory=109
```

Suppose an external dashboard already saw a **provisional output W1/pass_sum=290** emitted in a way **not atomically coupled** to checkpointing. The worker crashes before C2 finishes. Upon restart, **`next_offset_in_memory=109` must never be accepted** as the recovery cursor because it was not in a committed checkpoint.

### 4.5. Replay From C1 Through Offset 111

Starting at `next_offset=105`, recovery reads:

```text
105 e06  -> NEW
106 e07  -> NEW
107 e08  -> NEW, validity FAIL
108 e09  -> NEW
109 e10  -> NEW
110 e02  -> DUPLICATE already saved in C1
111 e09  -> DUPLICATE already replayed at offset 108
```

Results after proper replay and deduplication:

| Metric | W0 | W1 | Total |
|---|---:|---:|---:|
| Expected logical events | 5 | 5 | **10** |
| Recovered logical events | 5 | 5 | **10** |
| PASS rule amount | 4 | 4 | **8** |
| FAIL rule amount | 1 | 1 | **2** |
| Missing expected events | 0 | 0 | **0** |
| PASS amount sum | **500** | **400** | **900** |
| Verified duplicate receipts across log | 1 | 1 | **2** |

Both data defects remain: **negative e04** and **NULL e08**. Crash/restart does not repair bad source data. Before the crash, in-RAM W1 only had PASS amount 290; after full recovery W1 is accurately **400**, thanks to e10 (110) and avoiding double-counting e09 or e02.

### 4.6. Three Different Sums and Their Meanings

```text
Physical log receipts: 12
Logical event IDs:     10
Verified redeliveries:  2
PASS amount sum:       900
All unique numeric SUM (including negative e04): 880
Raw receipt numeric SUM (including redeliveries): 1170
```

Valid pass amounts:

\[
W0=100+200+50+150=500,\qquad
W1=80+120+90+110=400.
\]

With `e04=-20` and e08 NULL:

\[
\text{Unique numeric sum}=900-20=880.
\]

Two redeliveries add `200+90=290` extra if summing raw receipts:

\[
\text{Raw numeric sum}=880+290=1170.
\]

SQL `SUM(amount)` ignores NULL under SQL semantics. **Never conclude that e08 had amount 0**; e08 must stay in the event count and receive `FAIL_MISSING_AMOUNT`. `PASS_amount_sum=900` is a metric over **amount-valid events only**, not yet ledger-audited total revenue.

### 4.7. "Phantom" Output After Crash

If the dashboard appended provisional W1 `290` before the crash and appended recovered W1 `400` without versioning/upsert/retraction:

\[
290+400=\boxed{690}
\]

This is the **sum of two versions of the same window**, not W1 revenue. If the sink received **event-level writes** e06–e09 before the crash and re-received e06–e10 after recovery, it can also double-count **290**, producing the exact same wrong **690**. Different mechanisms, same lesson: you need **stable idempotency keys, committed window revisions, and sink contracts**.

True values are **W1=400**, W0=500, and total PASS amount across both windows **900**. Consumers applying **latest window revision** or proper retract/delta semantics will never add both outputs.

## 5. Auditable Recovery Workflow: From Checkpoint to Release

### 5.1. Safe Post-Restart Sequence

```mermaid
flowchart TD
    A["Restart process"] --> B["Acquire ownership lease + fencing epoch"]
    B --> C["Discover last committed checkpoint manifest"]
    C --> D{"Integrity, source positions, state schema valid?"}
    D -->|"No"| E["HOLD: incident / approved fallback"]
    D -->|"Yes"| F["Restore cursor, keyed/dedupe/window/timer/watermark state"]
    F --> G["Recover pending sink/outbox transactions"]
    G --> H["Resume source from checkpoint offset vector"]
    H --> I["Replay; suppress verified duplicates; quarantine conflicts"]
    I --> J["Recompute/verify rule outputs + expected coverage"]
    J --> K{"Post-restore invariants & gates?"}
    K -->|"FAIL/UNKNOWN"| E
    K -->|"PASS"| L["Commit new checkpoint + output revision"]
    L --> M["Release consumers / clear degraded status"]
    E --> N["Owner triage, repair, versioned backfill"]
    N --> C
```

This workflow is a **logical model**, not an assertion that every engine executes each box strictly sequentially. Some engines coordinate sinks via two-phase commit/checkpoint barriers; others use transactional outbox/inbox and separate recovery workers. **Never blindly replay external effects** by re-firing old requests without verifying idempotency.

### 5.2. Detailed Startup Preflight

| Check | PASS condition | If failed |
|---|---|---|
| **Checkpoint committed** | Manifest status `COMPLETED/COMMITTED`, not an uploading file. | Discard partial checkpoint, locate prior committed checkpoint. |
| **Checksum/digest** | All state handles, manifest, and generation ID match. | BLOCK, quarantine corrupted artifact; never patch bytes manually. |
| **State schema compatibility** | Serializers/state names/key-group mapping have verified migrations. | BLOCK or approved savepoint migration. |
| **Rule version compatibility** | Rule/schema/tolerance match snapshot; changes carry version/re-evaluation plan. | Never silently deserialize v1 state under v2 semantics. |
| **Source positions** | Offsets/sequences still readable within retention; source epoch/partition match. | BLOCK; request valid archive/backfill, never jump to latest. |
| **Ownership/fencing** | Worker holds new epoch; old writers blocked from committing state/sink. | Block dual writers and investigate lease. |
| **Dedupe coverage** | Dedupe state or durable ledger covers replay/late/redrive horizon. | Do not release if unguarded logical duplication risk exists. |
| **Watermark/timers** | Event-time progress, timer triggers, and window lifecycle restored. | Never auto-finalize every window at `now()`. |
| **Outbox/pending sink transactions** | Status/transaction IDs exist to resume or safely abort. | HOLD publication; reconcile sink. |
| **Manifest/reference snapshots** | Expected IDs/counts and ledger/catalog references match `as_of`. | `NOT_EVALUATED`/HOLD dependent rules; never swap in uncontrolled latest references. |

**Checksums do not replace authentication.** For critical data and side effects, checkpoints require provenance policies, signatures/HMAC or storage/KMS trust controls, and proper access control; digests computed over untrusted inputs detect accidental corruption, not tampering.

### 5.3. Choosing Which Checkpoint When the Latest Is Corrupted

Example:

```text
C0  committed, next_offset=100
C1  committed, next_offset=105
C2  incomplete, next_offset candidate=110
```

Select **C1** from the committed checkpoint registry; **never** choose C2 just for a newer timestamp. If C1 is corrupt yet C0 is valid:

- Fallback to C0 **only when** offsets 100.. remain readable, dedupe/output contracts stay safe, and policy/owner approves.
- Reconcile external effects already emitted at or after C1; rolling back operator state does not roll back sinks.
- If source retention already purged offsets 100..104, there is **no basis** for full broker replay from C0; audited archive/backfill/reconstruction is required.
- If no checkpoint is readable and no authoritative source snapshot/manifest exists, never start at newest offset and call recovery successful. Return `BLOCK_NO_RECOVERABLE_STATE`.

**Never blindly restore newer state against an older source cursor** (causes duplicate effects) **or a newer cursor against older state** (drops data). State–cursor pairs must align and sinks need dedicated recovery protocols.

### 5.4. Restoring Watermarks and Event-Time Timers

A stream operator may hold:

- **Event-time watermark:** known progress across source partitions/operators.
- **Window state:** counts/sums/outcomes and dedupe references.
- **Timers:** firing times for window finalization/cleanup (both event-time and processing-time timers).
- **Allowed lateness:** grace horizon and late side-output routing.

Restoring counts/sums **without timers/watermark semantics** causes windows to double-publish or stay open forever. Initializing the watermark to wall-clock `now()` causes replayed older events to look overdue and lose their contribution.

**Distinction:** watermarks coordinate window closing—they do not prove the source delivered every expected event. An event-time-finalizable window can still **FAIL completeness** if the manifest reports missing IDs.

### 5.5. Restoring Onto a New Application Version

A deployment may change:

- Keyed-state serializers, field types, or key-group partitioning.
- Rule logic from `amount>=0` to `amount>0`.
- Window size from 5 minutes to 10 minutes.
- Source identity from `event_id` to composite `(tenant,event_id,version)`.
- Dedupe TTL and source retention.

These are **not simple same-semantics restarts**. They demand versioned state migrations, savepoints/backfills, compatibility checks, and quantitative verification (in dedicated QA validation) before release. Never force old bytes into new serializers hoping for the best.

Changing window sizes prevents 1:1 mapping of old W0/W1 state into new windows: **reaggregate from event-level data** or run an evidenced contract migration rather than arbitrarily multiplying/dividing totals.

### 5.6. Recovering External Sinks and Outboxes

A common technique is the **transactional outbox**:

1. After computing results, persist current logical state and an outbox event in the same DB transaction where supported.
2. Commit the transaction, then ACK the source per source protocol.
3. A publisher reads unpublished outbox records and sends them to the broker/API with a stable `operation_id`.
4. Consumers/sinks inspect `operation_id` / window revision to apply effects logically once.
5. On crash after publish yet before setting `published_at`, the publisher resends; consumer idempotency protects correctness.

When engine checkpoint state sits outside the sink's DB transaction, use a **checkpoint-aware sink protocol**, two-phase commit, or explicit idempotency/reconciliation. **Never assume two independent storage systems commit atomically.**

### 5.7. Two Distinct Kinds of Idempotency Keys

An **event effect key** may be:

```text
(source_system, tenant_id, event_id,
 source_event_version, business_operation)
```

A **window publication key** may be:

```text
(source_system, tenant_id, window_start,
 window_end, rule_set_version, publication_revision)
```

Replaying an event must not increment event count. Replaying a window revision must not double total amount. Yet **revision 2** of a window legitimately supersedes revision 1, so never block new publications purely because `window_start` matches; track **stable window identity + monotonic revision** alongside upsert/retract policies.

### 5.8. Preventing "Double Recovery" When Two Workers Run Simultaneously

With lease epoch `41→42`:

- New owner acquires lease and increments epoch transactionally.
- Old worker is barred from committing source positions, publishing outbox rows, or mutating keyed state under the lower epoch.
- Sinks verify epoch/fencing or enforce business idempotency.
- Checkpoint manifests record writer epoch / partition assignments to detect ghost writers.
- Monitoring alerts if two active writers target the same partition or if revisions regress.

In some Kafka/stream engines, partition ownership and transaction fencing are built in; custom APIs must enforce them explicitly. **Never write an epoch only to logs without enforcing it at write time.**

## 6. Post-Restore Data Quality Verification

Technical recovery is only the **input to quality verification**. Post-replay, compare expected population, logical state, and sink outputs at the exact cutoff.

### 6.1. Recovery Invariants

| Invariant | Golden dataset expectation | Condition |
|---|---|---|
| **CHECKPOINT_CURSOR** | C1 `next_offset=105`. | Committed checkpoint, never RAM cursor 109. |
| **CHECKPOINT_LOGICAL_STATE** | 5 events e01–e05; W0 PASS 4 FAIL 1 sum 500. | Valid state digest, serializer, and rule v1. |
| **REPLAY_PHYSICAL_COUNT** | 7 receipts offsets 105–111. | Read full source log per retention and cutoff. |
| **REPLAY_NEW_LOGICAL_COUNT** | 5 events e06–e10. | Verified dedupe on e02/e09. |
| **REPLAY_DEDUPED_COUNT** | 2 receipts, e02 and e09. | Identical identity/version/payload, zero conflict. |
| **RECOVERED_LOGICAL_COUNT** | 10 events. | C1 state + replay without drops or duplicates. |
| **EXPECTED_SET_MATCH** | 10/10 expected IDs; 0 missing, 0 unexpected. | Independent manifest ID list closed at cutoff. |
| **RULE_RESULTS** | PASS 8, FAIL 2. | Negative e04, NULL e08; never auto-repaired. |
| **PASS_CONTROL_TOTAL** | W0 500, W1 400, total 900. | VND, valid PASS amount metric and rule v1. |
| **SOURCE_CURSOR_POST_REPLAY** | `next_offset=112` **after new committed checkpoint**. | Never skips unprotected offsets. |
| **SINK_LOGICAL_OUTPUT** | W1 current sum 400, never 690. | Revision-aware idempotent/upsert sink. |

**Key takeaway:** 10/10 source presence and complete replay **do not mean 10/10 events pass quality rules**. Both FAILs must stay in error/quarantine workflows rather than being "fixed" by dropping them from the expected manifest.

### 6.2. Formula to Detect Double Counting

With `S_C` as logical events in checkpoint state and `R` as replay receipts:

\[
S_{\mathrm{recovered}}
=S_C\ \cup\ \mathrm{Canonicalize}(R).
\]

In the example:

\[
|S_C|=5,\quad |R|=7,\quad
|S_{\mathrm{recovered}}|=10.
\]

Do not compute `5+7=12` as 12 events because replay includes **two already-known business identities**. For *set of IDs*:

\[
|\mathrm{Unique}(S_C\cup R)|
=|S_C|+|R|-2=10
\]

**holds only because** two receipts were verified duplicates. Same ID/version with a differing payload must raise a **conflict**; subtracting 2 without verification is invalid.

### 6.3. Unchecked Records and Dependency Failures

Suppose after restore the ledger/reference service is unavailable even though replay recovered all 10 events:

```text
received_logical_events = 10
SALE_AMOUNT_VALIDITY: 8 PASS, 2 FAIL
LEDGER_CONSISTENCY: 6 PASS, 0 FAIL, 4 NOT_EVALUATED
```

Never cite ledger pass rate `6/6=100%` as certifying all 10 events. Report **ledger coverage=6/10=60%**, the 4 pending items, and a separate gate. If the source manifest hasn't arrived, `received=10` does not prove 100% expected completeness either by dividing 10 by 10.

### 6.4. "Zero Errors" Can Be the Biggest Error

If the post-restart checkpoint held e01–e05 and the worker skipped replaying offsets 105–111:

```text
processed_errors_in_new_run = 0
expected_manifest_count = 10
recovered_logical_events = 5
source_presence = 5/10 = 50%
W1 expected=5, observed=0
```

Dashboards displaying only `COUNT(FAIL)=0` post-restart are hazardous. You need time grids/source manifests, offset lag, source heartbeats, replay backlog, and completeness reconciliation. An empty window where data was expected signals **source loss**, not clean data.

### 6.5. Three Essential Coverage Dimensions

| Dimension | Formula / measurement | Question |
|---|---|---|
| **Data coverage** | `matched_expected_ids / expected_ids`. | Were all expected events received and processed? |
| **Evaluation coverage** | `evaluated_rule_events / applicable_events`. | Were received events scored by required rules? |
| **Output coverage** | `committed_logical_effects / approved_effects_expected`. | Did sinks commit all approved outputs per policy? |

Post-recovery, all three can **diverge**. Raw presence may hit 10 and rule evaluations 10 while the sink only committed W0 and missed W1: data/evaluation coverage is 100%, yet **output coverage is incomplete**.

### 6.6. Two-Tier Recovery Gate

**Gate A — Technical recovery** requires:

- Checkpoint committed / integrity / version / cursor PASS.
- Ownership / fencing PASS.
- Replay progress and post-replay checkpoint PASS.
- No unexplained identity conflict or offset loss.
- Pending sink effects have an explicit state and owner.

**Gate B — Data quality release** requires:

- Expected/source presence and rule applicability substantiated.
- PASS/FAIL/NOT_EVALUATED explicit; critical FAILs handled per consumer policy.
- Window state/counts/sums on exact revision without double publication.
- Timeliness, source watermark/late-event policies, and manifest cutoffs valid.
- Evidence/audits and corrections/backfills complete.

In the golden dataset, **Gate A can PASS** once all 10 events recover; **Gate B still HOLDs** because e04/e08 FAIL the amount rule. Never collapse both gates into a single `healthy=true` flag.

## 7. PostgreSQL 14+: Reproducing Checkpoint C1 and Replaying Offsets 105–111

To practice **without a live broker/cluster**, use PostgreSQL 14+ with a self-contained CTE query. The SQL simulates:

- A source log of 12 physical records across offsets 100–111.
- Checkpoint C1 committed after offset 104, storing event-level rows e01–e05.
- Source log replay **starting at offset 105**.
- Merging both sets and detecting verified duplicates vs. same-key conflicts.
- Selecting one canonical event only when variants share **identical payload/version**.
- Reconciling manifest e01–e10 across two event-time windows.
- Computing recovered counts, rule outcomes, PASS sums, duplicate surplus, and recovery gates.

**Key assumption:** the demo checkpoint stores canonical event-level rows for verification convenience. Real engines often store **aggregated window state** plus dedupe keys; in that case reconstruct via state handles and engine protocols rather than assuming raw events sit inside checkpoints.

### 7.1. Standalone Query

```sql
WITH
source_log(
    log_offset, event_id, event_time, amount,
    source_version, payload_sig
) AS (
    VALUES
        (100::bigint, 'e01'::text,
         TIMESTAMPTZ '2026-12-09 10:00:15+00',
         100::numeric, 'v1'::text, 'sig01'::text),
        (101,'e02','2026-12-09 10:01:05+00',200,'v1','sig02'),
        (102,'e03','2026-12-09 10:02:00+00',50,'v1','sig03'),
        (103,'e04','2026-12-09 10:03:30+00',-20,'v1','sig04'),
        (104,'e05','2026-12-09 10:04:40+00',150,'v1','sig05'),
        (105,'e06','2026-12-09 10:05:10+00',80,'v1','sig06'),
        (106,'e07','2026-12-09 10:06:10+00',120,'v1','sig07'),
        (107,'e08','2026-12-09 10:07:00+00',
         NULL::numeric,'v1','sig08'),
        (108,'e09','2026-12-09 10:08:00+00',90,'v1','sig09'),
        (109,'e10','2026-12-09 10:09:40+00',110,'v1','sig10'),
        (110,'e02','2026-12-09 10:01:05+00',200,'v1','sig02'),
        (111,'e09','2026-12-09 10:08:00+00',90,'v1','sig09')
),
checkpoint_header(
    checkpoint_id, next_offset, checkpoint_epoch
) AS (
    VALUES ('C1'::text,105::bigint,41::bigint)
),
checkpoint_events(
    event_id, event_time, amount, source_version, payload_sig
) AS (
    VALUES
        ('e01'::text,
         TIMESTAMPTZ '2026-12-09 10:00:15+00',
         100::numeric,'v1'::text,'sig01'::text),
        ('e02','2026-12-09 10:01:05+00',200,'v1','sig02'),
        ('e03','2026-12-09 10:02:00+00',50,'v1','sig03'),
        ('e04','2026-12-09 10:03:30+00',-20,'v1','sig04'),
        ('e05','2026-12-09 10:04:40+00',150,'v1','sig05')
),
expected(event_id, window_start) AS (
    VALUES
        ('e01'::text,TIMESTAMPTZ '2026-12-09 10:00:00+00'),
        ('e02','2026-12-09 10:00:00+00'),
        ('e03','2026-12-09 10:00:00+00'),
        ('e04','2026-12-09 10:00:00+00'),
        ('e05','2026-12-09 10:00:00+00'),
        ('e06','2026-12-09 10:05:00+00'),
        ('e07','2026-12-09 10:05:00+00'),
        ('e08','2026-12-09 10:05:00+00'),
        ('e09','2026-12-09 10:05:00+00'),
        ('e10','2026-12-09 10:05:00+00')
),
replay_receipts AS (
    SELECT s.*
    FROM source_log AS s
    CROSS JOIN checkpoint_header AS h
    WHERE s.log_offset >= h.next_offset
),
candidate_state AS (
    SELECT
        c.event_id,c.event_time,c.amount,
        c.source_version,c.payload_sig,
        'CHECKPOINT'::text AS source_kind,
        NULL::bigint AS log_offset
    FROM checkpoint_events AS c
    UNION ALL
    SELECT
        r.event_id,r.event_time,r.amount,
        r.source_version,r.payload_sig,
        'REPLAY'::text,r.log_offset
    FROM replay_receipts AS r
),
event_profile AS (
    SELECT
        event_id,
        COUNT(*) AS candidate_receipts,
        COUNT(DISTINCT (
            event_time,amount,source_version,payload_sig
        )) AS payload_variants
    FROM candidate_state
    GROUP BY event_id
),
ranked AS (
    SELECT
        c.*,
        ROW_NUMBER() OVER (
            PARTITION BY c.event_id
            ORDER BY
                CASE WHEN c.source_kind='CHECKPOINT'
                     THEN 0 ELSE 1 END,
                c.log_offset NULLS FIRST
        ) AS chosen_rank
    FROM candidate_state AS c
),
canonical AS (
    -- MIN/ROW_NUMBER only picks technical representative after preflight.
    SELECT
        r.event_id,r.event_time,r.amount,
        date_bin(
            INTERVAL '5 minutes',r.event_time,
            TIMESTAMPTZ '2026-12-09 10:00:00+00'
        ) AS window_start,
        CASE
            WHEN r.amount IS NULL THEN 'FAIL_MISSING_AMOUNT'
            WHEN r.amount < 0 THEN 'FAIL_NEGATIVE_SALE_AMOUNT'
            ELSE 'PASS'
        END AS outcome
    FROM ranked AS r
    JOIN event_profile AS p
      ON p.event_id = r.event_id
    WHERE r.chosen_rank=1
      AND p.payload_variants=1
),
reconciliation AS (
    SELECT
        e.window_start,
        COUNT(*) AS expected_n,
        COUNT(c.event_id) AS matched_n,
        COUNT(*) FILTER (
            WHERE c.event_id IS NULL
        ) AS missing_n,
        COUNT(*) FILTER (
            WHERE c.outcome = 'PASS'
        ) AS pass_n,
        COUNT(*) FILTER (
            WHERE c.outcome IN (
                'FAIL_MISSING_AMOUNT',
                'FAIL_NEGATIVE_SALE_AMOUNT'
            )
        ) AS fail_n,
        COALESCE(SUM(c.amount) FILTER (
            WHERE c.outcome='PASS'
        ),0::numeric) AS valid_pass_amount_sum
    FROM expected AS e
    LEFT JOIN canonical AS c
      ON c.event_id=e.event_id
     AND c.window_start=e.window_start
    GROUP BY e.window_start
),
unexpected AS (
    SELECT
        c.window_start,
        COUNT(*) AS unexpected_n
    FROM canonical AS c
    LEFT JOIN expected AS e
      ON e.event_id=c.event_id
     AND e.window_start=c.window_start
    WHERE e.event_id IS NULL
    GROUP BY c.window_start
),
recovery_stats AS (
    SELECT
        (SELECT COUNT(*) FROM source_log) AS raw_receipts_n,
        (SELECT COUNT(*) FROM checkpoint_events)
            AS checkpoint_saved_event_n,
        (SELECT COUNT(*) FROM replay_receipts) AS replay_receipts_n,
        (SELECT COUNT(*) FROM canonical) AS recovered_logical_n,
        COUNT(*) FILTER (
            WHERE p.payload_variants>1
        ) AS conflicting_event_ids,
        COALESCE(SUM(p.candidate_receipts-1) FILTER (
            WHERE p.payload_variants=1
        ),0) AS verified_redelivery_surplus
    FROM event_profile AS p
)
SELECT
    CASE
        WHEN r.window_start =
             TIMESTAMPTZ '2026-12-09 10:00:00+00'
        THEN 'W0' ELSE 'W1'
    END AS window_id,
    r.expected_n,r.matched_n,r.missing_n,
    COALESCE(u.unexpected_n,0) AS unexpected_n,
    r.pass_n,r.fail_n,r.valid_pass_amount_sum,
    s.raw_receipts_n,s.checkpoint_saved_event_n,
    s.replay_receipts_n,s.recovered_logical_n,
    s.verified_redelivery_surplus,s.conflicting_event_ids,
    ROUND(
        100.0*r.matched_n/NULLIF(r.expected_n,0),2
    ) AS presence_pct,
    ROUND(
        100.0*r.pass_n/NULLIF(r.pass_n+r.fail_n,0),2
    ) AS pass_among_evaluated_pct,
    CASE
        WHEN s.conflicting_event_ids>0
            THEN 'BLOCK_IDENTITY_CONFLICT'
        WHEN r.missing_n>0 OR COALESCE(u.unexpected_n,0)>0
            THEN 'HOLD_PRESENCE'
        WHEN r.fail_n>0
            THEN 'RECOVERED_DQ_HOLD'
        ELSE 'RECOVERY_CANDIDATE'
    END AS diagnostic_gate
FROM reconciliation AS r
LEFT JOIN unexpected AS u
  ON u.window_start=r.window_start
CROSS JOIN recovery_stats AS s
ORDER BY r.window_start;
```

### 7.2. Expected Results

| Window | Expected | Matched | Missing | Unexpected | PASS | FAIL | PASS amount | Presence | PASS among evaluated |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| W0 | **5** | **5** | 0 | 0 | **4** | **1** | **500** | 100% | 80% |
| W1 | **5** | **5** | 0 | 0 | **4** | **1** | **400** | 100% | 80% |

`recovery_stats` **repeats on both window rows**, representing run-wide recovery metadata: `raw_receipts_n=12`, `checkpoint_saved_event_n=5`, `replay_receipts_n=7`, `recovered_logical_n=10`, `verified_redelivery_surplus=2`, `conflicting_event_ids=0`. **Do not SUM those stats columns across rows**, which would double-count them.

`diagnostic_gate='RECOVERED_DQ_HOLD'` on both windows because the amount rules still FAIL on e04/e08. That is a **data quality** outcome, not an error in the technical checkpoint. Proving technical recovery PASS still requires **checkpoint integrity, source positions, fencing, sink revision, and a new durable checkpoint** outside this query.

### 7.3. Why Input Scope Must Be Sliced Properly

`candidate_state` reads only:

```text
checkpoint e01..e05 (5 rows)
replay offsets 105..111 (7 receipts)
```

It **does not** re-read offsets 100–104 from the source log alongside checkpoint state, except where the broker redelivered e02 at offset 110. Selecting all 12 raw receipts plus `UNION ALL` of five checkpoint events would yield 17 candidates and blur **query-induced double inputs** with genuine transport retries. Real systems use the committed source cursor vector and selected checkpoint snapshot.

**Both manifests and source checks are needed:** the `expected` CTE assumes an independent ID list. Deriving expected IDs from `canonical` itself makes set matching pass even when an entire W1 vanishes.

### 7.4. The Query Alone Does Not Certify Checkpoint Integrity

The CTE reproduces sample dataset results, yet never inspects:

- Digest and authentication of checkpoint C1.
- Serializer/key-group/timer/watermark compatibility.
- Source partition ownership/epoch during failover.
- Whether the sink emitted **W1=290** before the crash and under what operation key.
- Source retention and pre-checkpoint message history if needed for audit.

It is therefore a **reconciliation test**, not a Flink/Kafka state-backend restore protocol. Production checkpoint coordinators and sink transaction protocols must enforce those checks before gating downstream consumption.

### 7.5. Checking the C1 Prefix When Source Archive Remains

If a trusted archive retains offsets 100–104, you can compare C1 metadata against the raw prefix. This is **supplementary evidence**, not a replacement for checkpoint digests. Assuming production tables are materialized:

```sql
-- An event-level checkpoint archive + source event history
-- persisted with identical units, versions, and cutoffs.
WITH prefix AS (
    SELECT
        event_id,event_time,amount,source_version,payload_sig
    FROM dq_source_log_archive
    WHERE source_system=:source_system
      AND tenant_id=:tenant_id
      AND source_partition=:source_partition
      AND log_offset>=100 AND log_offset<105
),
saved AS (
    SELECT
        event_id,event_time,amount,source_version,payload_sig
    FROM dq_checkpoint_event_archive
    WHERE checkpoint_id=:checkpoint_id
)
SELECT
    COALESCE(p.event_id,s.event_id) AS event_id,
    CASE
        WHEN p.event_id IS NULL THEN 'SAVED_ONLY'
        WHEN s.event_id IS NULL THEN 'SOURCE_ONLY'
        WHEN p.event_time IS DISTINCT FROM s.event_time
          OR p.amount IS DISTINCT FROM s.amount
          OR p.source_version IS DISTINCT FROM s.source_version
          OR p.payload_sig IS DISTINCT FROM s.payload_sig
            THEN 'CONTENT_MISMATCH'
        ELSE 'MATCH'
    END AS comparison
FROM prefix AS p
FULL OUTER JOIN saved AS s
  ON p.event_id=s.event_id;
```

A **mandatory preflight** requires unique event ID/version per snapshot and matching source/tenant/time. If the prefix contains multiple CDC versions or duplicate receipts, select the **canonical source state** per contract before joining to avoid fanout mismatches. This query is **purely illustrative over assumed tables** rather than referencing external workspace tables.

### 7.6. The Trap With NULL and `SUM`

`e08` has `amount=NULL`:

```sql
SELECT
    COUNT(*) AS events,
    COUNT(amount) AS non_null_amounts,
    SUM(amount) AS numeric_sum
FROM (VALUES
    (80::numeric), (120::numeric), (NULL::numeric),
    (90::numeric), (110::numeric)
) AS w1(amount);
```

Output is `events=5`, `non_null_amounts=4`, `numeric_sum=400`. In W1, numeric sum happens to equal PASS amount sum because the other amounts are valid. Never infer **e08 PASSED or had amount 0**. With negative amounts present, raw numeric sum diverges from PASS amount sum; separate metrics from rule outcomes.

## 8. Java 17: State Recovery, Deduplication, and Invariant Checking

This Java example uses zero streaming frameworks or dependencies outside the JDK. It simulates **restoring from a checkpoint holding event-level state**, replaying from `next_offset`, catching same-ID conflicts, aggregating two windows, and checking an expected manifest.

**Model limitations:** all events share one source, tenant, source version `v1`, and single partition; keying by `event_id` suffices only in this scope. The code **does not** launch Kafka/Flink, call broker APIs, write to sinks, or verify real cryptographic digests; it demonstrates domain rules required in production systems.

### 8.1. Standalone Recovery Engine

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;

public final class StreamStateRecovery {
    private static final Instant ORIGIN =
        Instant.parse("2026-12-09T10:00:00Z");
    private static final long WINDOW_SECONDS = 300L;

    public record Event(
        String eventId, Instant eventTime, BigDecimal amount,
        String sourceVersion, String payloadSignature
    ) {}

    public record Receipt(long offset, Event event) {}

    public record Checkpoint(
        String checkpointId, long nextOffset,
        String stateSchemaVersion, String ruleVersion,
        Instant watermarkAtCheckpoint,
        List<Event> savedEvents,
        int expectedSavedEventCount,
        BigDecimal expectedSavedPassAmount
    ) {}

    public record ManifestItem(String eventId, Instant windowStart) {}

    public record WindowResult(
        Instant windowStart,
        long expectedN, long observedN, long matchedN,
        long missingN, long unexpectedN,
        long passedN, long failedN,
        BigDecimal validPassAmount,
        String dqGate
    ) {}

    public record RecoveryReport(
        String checkpointId,
        long restoredNextOffset,
        long proposedNextOffset,
        int restoredLogicalEvents,
        int replayedPhysicalReceipts,
        int verifiedDuplicateReceipts,
        int recoveredLogicalEvents,
        List<WindowResult> windows
    ) {}

    private static final class WindowAccumulator {
        long expectedN;
        long observedN;
        long matchedN;
        long unexpectedN;
        long passN;
        long failN;
        BigDecimal passAmount = BigDecimal.ZERO;
    }

    private static boolean present(String value) {
        return value != null && !value.isBlank();
    }

    public static Instant windowStart(Instant eventTime) {
        Objects.requireNonNull(eventTime);
        long secondsFromOrigin =
            eventTime.getEpochSecond() - ORIGIN.getEpochSecond();
        long bucket =
            Math.floorDiv(secondsFromOrigin, WINDOW_SECONDS);
        return ORIGIN.plusSeconds(bucket * WINDOW_SECONDS);
    }

    private static void validateEvent(Event e) {
        Objects.requireNonNull(e);
        if (!present(e.eventId()) || e.eventTime() == null
                || !present(e.sourceVersion())
                || !present(e.payloadSignature())) {
            throw new IllegalArgumentException(
                "INVALID_EVENT_ENVELOPE");
        }
        // amount=NULL is an event requiring rule outcome FAIL,
        // never a reason to drop the event from counts.
    }

    private static boolean sameLogicalPayload(
        Event first, Event second
    ) {
        boolean sameAmount =
            first.amount() == null
                ? second.amount() == null
                : second.amount() != null
                    && first.amount().compareTo(second.amount()) == 0;
        return first.eventId().equals(second.eventId())
            && first.eventTime().equals(second.eventTime())
            && first.sourceVersion().equals(second.sourceVersion())
            && first.payloadSignature().equals(
                second.payloadSignature())
            && sameAmount;
    }

    private static boolean amountPasses(Event e) {
        return e.amount() != null
            && e.amount().signum() >= 0;
    }

    private static BigDecimal passAmount(
        Iterable<Event> events
    ) {
        BigDecimal total = BigDecimal.ZERO;
        for (Event e : events) {
            if (amountPasses(e)) {
                total = total.add(e.amount());
            }
        }
        return total;
    }

    private static Map<String, Event> restore(
        Checkpoint checkpoint
    ) {
        Objects.requireNonNull(checkpoint);
        if (!present(checkpoint.checkpointId())
                || checkpoint.nextOffset() < 0
                || !"state-v1".equals(
                    checkpoint.stateSchemaVersion())
                || !"amount-v1".equals(checkpoint.ruleVersion())
                || checkpoint.watermarkAtCheckpoint() == null
                || checkpoint.savedEvents() == null
                || checkpoint.expectedSavedEventCount() < 0
                || checkpoint.expectedSavedPassAmount() == null) {
            throw new IllegalArgumentException(
                "CHECKPOINT_VERSION_OR_HEADER_INVALID");
        }

        Map<String, Event> restored = new HashMap<>();
        for (Event event : checkpoint.savedEvents()) {
            validateEvent(event);
            if (restored.putIfAbsent(
                    event.eventId(), event) != null) {
                throw new IllegalStateException(
                    "DUPLICATE_CHECKPOINT_EVENT_ID");
            }
        }
        if (restored.size() !=
                checkpoint.expectedSavedEventCount()
                || passAmount(restored.values()).compareTo(
                    checkpoint.expectedSavedPassAmount()) != 0) {
            throw new IllegalStateException(
                "CHECKPOINT_STATE_CONTROL_MISMATCH");
        }
        // Count + SUM is a learning check, not a substitute for
        // authenticated checkpoint manifests/checksums.
        return restored;
    }

    public static RecoveryReport recover(
        Checkpoint checkpoint,
        List<Receipt> sourceLog,
        List<ManifestItem> expected
    ) {
        Objects.requireNonNull(sourceLog);
        Objects.requireNonNull(expected);
        Map<String, Event> state = restore(checkpoint);
        int restoredN = state.size();

        if (expected.isEmpty()) {
            throw new IllegalArgumentException(
                "EXPECTED_MANIFEST_EMPTY");
        }
        Map<String, Instant> expectedById = new HashMap<>();
        for (ManifestItem item : expected) {
            Objects.requireNonNull(item);
            if (!present(item.eventId())
                    || item.windowStart() == null
                    || !item.windowStart().equals(
                        windowStart(item.windowStart()))
                    || expectedById.putIfAbsent(
                        item.eventId(), item.windowStart()) != null) {
                throw new IllegalArgumentException(
                    "INVALID_EXPECTED_MANIFEST");
            }
        }

        List<Receipt> replay = new ArrayList<>();
        Set<Long> seenOffsets = new HashSet<>();
        for (Receipt receipt : sourceLog) {
            Objects.requireNonNull(receipt);
            validateEvent(receipt.event());
            if (receipt.offset() < 0
                    || !seenOffsets.add(receipt.offset())) {
                throw new IllegalArgumentException(
                    "INVALID_DUPLICATE_SOURCE_OFFSET");
            }
            if (receipt.offset() >= checkpoint.nextOffset()) {
                replay.add(receipt);
            }
        }
        replay.sort(Comparator.comparingLong(Receipt::offset));

        // Lesson uses single-partition append-only contiguous offsets.
        // Real Kafka may have gaps from transactions/compaction, so
        // do not treat this contiguous check as a universal rule.
        long nextOffsetCandidate = checkpoint.nextOffset();
        int verifiedDuplicates = 0;
        for (Receipt receipt : replay) {
            if (receipt.offset() < nextOffsetCandidate) {
                throw new IllegalStateException(
                    "REPLAY_OFFSET_ORDER_CONFLICT");
            }
            Event event = receipt.event();
            Event existing = state.get(event.eventId());
            if (existing != null) {
                if (!sameLogicalPayload(existing, event)) {
                    throw new IllegalStateException(
                        "NOT_EVALUATED_IDENTITY_CONFLICT: "
                        + event.eventId());
                }
                verifiedDuplicates++;
            } else {
                state.put(event.eventId(), event);
            }
            nextOffsetCandidate = receipt.offset() + 1;
        }

        TreeMap<Instant, WindowAccumulator> buckets =
            new TreeMap<>();
        for (Instant start : expectedById.values()) {
            buckets.computeIfAbsent(
                start, ignored -> new WindowAccumulator())
                .expectedN++;
        }

        for (Event event : state.values()) {
            Instant start = windowStart(event.eventTime());
            WindowAccumulator bucket = buckets.computeIfAbsent(
                start, ignored -> new WindowAccumulator());
            bucket.observedN++;
            if (start.equals(
                    expectedById.get(event.eventId()))) {
                bucket.matchedN++;
            } else {
                bucket.unexpectedN++;
            }
            if (amountPasses(event)) {
                bucket.passN++;
                bucket.passAmount = bucket.passAmount.add(
                    event.amount());
            } else {
                bucket.failN++;
            }
        }

        List<WindowResult> results = new ArrayList<>();
        for (var row : buckets.entrySet()) {
            WindowAccumulator b = row.getValue();
            long missing = b.expectedN - b.matchedN;
            String gate = (missing > 0 || b.unexpectedN > 0
                    || b.failN > 0)
                ? "RECOVERED_DQ_HOLD"
                : "RECOVERY_CANDIDATE";
            results.add(new WindowResult(
                row.getKey(),b.expectedN,b.observedN,
                b.matchedN,missing,b.unexpectedN,
                b.passN,b.failN,b.passAmount,gate));
        }
        return new RecoveryReport(
            checkpoint.checkpointId(),
            checkpoint.nextOffset(),
            nextOffsetCandidate,
            restoredN,replay.size(),verifiedDuplicates,
            state.size(),List.copyOf(results));
    }
}
```

### 8.2. Driver Program Running C1 Scenario

Save `StreamStateRecovery` in a file of the same name under Java 17, and the demo class below in `StreamStateRecoveryDemo.java` (no packages or external dependencies needed).

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

class StreamStateRecoveryDemo {
    private static StreamStateRecovery.Event event(
        String id,String clock,String amountOrNull
    ) {
        return new StreamStateRecovery.Event(
            id,
            Instant.parse("2026-12-09T" + clock + "Z"),
            amountOrNull == null
                ? null : new BigDecimal(amountOrNull),
            "v1",
            "sig" + id.substring(1)
        );
    }

    private static StreamStateRecovery.Receipt receipt(
        long offset,String id,String clock,String amountOrNull
    ) {
        return new StreamStateRecovery.Receipt(
            offset,event(id,clock,amountOrNull));
    }

    public static void main(String[] args) {
        var log = List.of(
            receipt(100,"e01","10:00:15","100"),
            receipt(101,"e02","10:01:05","200"),
            receipt(102,"e03","10:02:00","50"),
            receipt(103,"e04","10:03:30","-20"),
            receipt(104,"e05","10:04:40","150"),
            receipt(105,"e06","10:05:10","80"),
            receipt(106,"e07","10:06:10","120"),
            receipt(107,"e08","10:07:00",null),
            receipt(108,"e09","10:08:00","90"),
            receipt(109,"e10","10:09:40","110"),
            receipt(110,"e02","10:01:05","200"),
            receipt(111,"e09","10:08:00","90")
        );

        var checkpoint = new StreamStateRecovery.Checkpoint(
            "C1",
            105L,
            "state-v1",
            "amount-v1",
            Instant.parse("2026-12-09T10:04:30Z"),
            log.subList(0,5).stream()
                .map(StreamStateRecovery.Receipt::event)
                .toList(),
            5,
            new BigDecimal("500")
        );

        List<StreamStateRecovery.ManifestItem> manifest =
            new ArrayList<>();
        Instant w0 = Instant.parse(
            "2026-12-09T10:00:00Z");
        Instant w1 = Instant.parse(
            "2026-12-09T10:05:00Z");
        for (int n=1;n<=10;n++) {
            manifest.add(new StreamStateRecovery.ManifestItem(
                String.format("e%02d",n),
                n<=5 ? w0 : w1
            ));
        }

        var result = StreamStateRecovery.recover(
            checkpoint,log,manifest);
        System.out.println(result);
        // restoredNextOffset=105
        // proposedNextOffset=112
        // restoredLogicalEvents=5
        // replayedPhysicalReceipts=7
        // verifiedDuplicateReceipts=2
        // recoveredLogicalEvents=10

        result.windows().forEach(System.out::println);
        // W0 expected5 observed5 matched5 missing0 unexpected0
        //    PASS4 FAIL1 validPassAmount=500 RECOVERED_DQ_HOLD
        // W1 expected5 observed5 matched5 missing0 unexpected0
        //    PASS4 FAIL1 validPassAmount=400 RECOVERED_DQ_HOLD
    }
}
```

### 8.3. Correctness Points and Important Limits of the Java Demo

1. `restore` checks rule/state version headers, key uniqueness, and count/pass-sum **yet does not validate cryptographic signatures/checksums**. Production must enforce committed storage manifests and integrity verification prior to deserialization.
2. `recover` **does not acquire worker ownership/leases** or coordinate broker transactions; it demonstrates recovery math, not the distributed protocol of a live cluster.
3. `nextOffsetCandidate=112` is a **proposed** cursor, **never committed** until corresponding state/outputs are durable. The code performs no commit.
4. `sourceLog` receives offsets 100–104 as well, yet recovery **only replays offsets>=105**. The prefix builds the demo checkpoint. Production does not require retaining every prefix in the live broker once checkpoints are trusted.
5. The code rejects same-ID/version payload conflicts rather than picking the latest offset arbitrarily.
6. Amount NULL is preserved as a logical event and FAILS the required amount rule. Never coerce e08 into a missing source row just because `SUM` skips NULL.
7. `windowStart` uses UTC/epoch math; event-time window/rule versions must match the checkpoint. Session/hopping/zone-based calendar windows require different membership math.
8. Empty manifests are rejected rather than reporting 100% quality. In production, a valid 0-expected-count run requires a **confirmed expected-empty marker** and dedicated policy.
9. With an approved `source_event_version=v2`, never overwrite v1 in an `event_id`-only map; handle revision/correction semantics explicitly.
10. `record Event` and `BigDecimal` model a single tenant/currency scope. Multi-source systems must incorporate composite keys and currency/event types into contracts and validation.

### 8.4. Key Test Cases for Learners to Run

| Modification | Expected behavior |
|---|---|
| Reverse input log row order. | Same recovered counts/sums because replay sorts by offset. |
| Remove receipt at offset 110 (e02). | Replays 6 receipts, 1 duplicate, 10 recovered, totals unchanged. |
| Remove offset 111 (e09). | Replays 6 receipts, 1 duplicate, 10 recovered, totals unchanged. |
| Remove offset 109 (e10). | Recovers 9, W1 matched 4/5, missing 1, pass sum 290. |
| Edit receipt 110 (e02) amount from 200→201 under same ID/version. | **BLOCK identity conflict**, never picks either payload arbitrarily. |
| Change C1 cursor to 109 while keeping state e01–e05. | W1 misses e06/e07/e08; e09 reappears accidentally at offset 111 without recovering the lost events. |
| Set `stateSchemaVersion=state-v2` without migration. | `CHECKPOINT_VERSION_OR_HEADER_INVALID`. |
| Drop e03 from C1 state while keeping `expectedSavedEventCount=5`. | `CHECKPOINT_STATE_CONTROL_MISMATCH`. |
| Append sink W1 290 then append 400. | Wrong dashboard total 690; idempotent upsert/retract restores 400. |
| Change source partition ID/epoch without mapping. | Startup preflight BLOCKs; never trust a bare cursor. |

**Warning on the cursor=109 test:** e06–e09 might survive elsewhere via a durable inbox/reference store in another architecture, yet **this example contains only checkpoint state C1 and source replay**, so losing them accurately demonstrates an inconsistent cursor. That is why state C1 must never be paired with RAM cursor 109.

## 9. PostgreSQL: Protecting the Sink From Duplicate Publication After Crash

Here PostgreSQL serves as **an illustrative architectural option**. Many stream engines provide transactional sinks or built-in changelog/retraction support; you do not have to force every system into an RDBMS. What must hold is:

1. **Stable identity** for logical windows and each publication revision.
2. **Never append the same revision again** as fresh revenue.
3. **New revisions supersede/correct prior ones** or follow explicit retraction/delta semantics.
4. **Fencing** blocks old writers from committing outputs after a new worker takes over.
5. Output/offset/worker state share transactions or sufficient reconciliation so crashes never lose or multiply effects.

### 9.1. Two Tables: Version History and Current Projection

```sql
CREATE TABLE dq_window_publication_history (
    source_system      text NOT NULL,
    tenant_id          text NOT NULL,
    window_start       timestamptz NOT NULL,
    rule_set_version   text NOT NULL,
    revision           bigint NOT NULL,
    writer_epoch       bigint NOT NULL,
    input_snapshot_ref text NOT NULL,
    payload_digest     text NOT NULL,
    observed_n         bigint NOT NULL,
    pass_n             bigint NOT NULL,
    fail_n             bigint NOT NULL,
    valid_pass_amount  numeric NOT NULL,
    dq_status          text NOT NULL,
    created_at         timestamptz NOT NULL,
    PRIMARY KEY (
        source_system, tenant_id,
        window_start, rule_set_version, revision
    )
);

CREATE TABLE dq_window_publication_current (
    source_system      text NOT NULL,
    tenant_id          text NOT NULL,
    window_start       timestamptz NOT NULL,
    rule_set_version   text NOT NULL,
    revision           bigint NOT NULL,
    writer_epoch       bigint NOT NULL,
    payload_digest     text NOT NULL,
    observed_n         bigint NOT NULL,
    pass_n             bigint NOT NULL,
    fail_n             bigint NOT NULL,
    valid_pass_amount  numeric NOT NULL,
    dq_status          text NOT NULL,
    PRIMARY KEY (
        source_system, tenant_id,
        window_start, rule_set_version
    )
);

CREATE TABLE dq_stream_writer_ownership (
    source_system    text NOT NULL,
    tenant_id        text NOT NULL,
    source_partition text NOT NULL,
    active_epoch     bigint NOT NULL,
    lease_expires_at timestamptz NOT NULL,
    PRIMARY KEY (
        source_system,tenant_id,source_partition
    )
);
```

A history version's unique key **includes revision**; `current` **excludes revision** because it stores the latest projection. `valid_pass_amount` represents the **full window version total**, not a "delta to add to previous totals." History preserves audit evidence while current serves consumers. Raw failure/quarantine records belong in separately access-controlled storage.

### 9.2. Writing a New Revision With Ownership Verification

Transaction template (`:...` parameters bound by the application/driver):

```sql
BEGIN;

-- Lock ownership row while verifying writer epoch.
SELECT active_epoch,lease_expires_at
FROM dq_stream_writer_ownership
WHERE source_system=:source_system
  AND tenant_id=:tenant_id
  AND source_partition=:source_partition
FOR UPDATE;

-- Application MUST verify exactly one matching row:
-- active_epoch=:writer_epoch AND lease_expires_at>now().
-- Otherwise ROLLBACK and skip all writes below.

INSERT INTO dq_window_publication_history (
    source_system,tenant_id,window_start,rule_set_version,
    revision,writer_epoch,input_snapshot_ref,payload_digest,
    observed_n,pass_n,fail_n,valid_pass_amount,
    dq_status,created_at
) VALUES (
    :source_system,:tenant_id,:window_start,:rule_set_version,
    :revision,:writer_epoch,:input_snapshot_ref,:payload_digest,
    :observed_n,:pass_n,:fail_n,:valid_pass_amount,
    :dq_status,now()
);

INSERT INTO dq_window_publication_current (
    source_system,tenant_id,window_start,rule_set_version,
    revision,writer_epoch,payload_digest,
    observed_n,pass_n,fail_n,valid_pass_amount,dq_status
) VALUES (
    :source_system,:tenant_id,:window_start,:rule_set_version,
    :revision,:writer_epoch,:payload_digest,
    :observed_n,:pass_n,:fail_n,:valid_pass_amount,:dq_status
)
ON CONFLICT (
    source_system,tenant_id,window_start,rule_set_version
)
DO UPDATE SET
    revision=EXCLUDED.revision,
    writer_epoch=EXCLUDED.writer_epoch,
    payload_digest=EXCLUDED.payload_digest,
    observed_n=EXCLUDED.observed_n,
    pass_n=EXCLUDED.pass_n,
    fail_n=EXCLUDED.fail_n,
    valid_pass_amount=EXCLUDED.valid_pass_amount,
    dq_status=EXCLUDED.dq_status
WHERE dq_window_publication_current.revision
      < EXCLUDED.revision
  AND dq_window_publication_current.writer_epoch
      <= EXCLUDED.writer_epoch;

COMMIT;
```

**Mandatory limits and rules:**

- This is a **transaction pattern**, not a standalone script that automatically aborts if the ownership check returns nothing; **the application must verify the row/epoch and ROLLBACK before INSERT**. Production systems should wrap this inside stored procedures or server-side services so fencing cannot be bypassed.
- Replaying the same `(window,revision)` hits a unique violation in history; the app must compare **`payload_digest` and prior publication metadata**. Exact matches return idempotent **already applied**; mismatches trigger **BLOCK_SAME_REVISION_CONFLICT**. Never mask conflicts with blind `ON CONFLICT DO NOTHING`.
- If the `current` update modifies zero rows due to stale revision/epoch, treat it as a **stale write or duplicate** and investigate; never assume publication succeeded.
- In a checkpoint-aware engine, DB writes must coordinate with **source offsets / engine state** through a supported protocol. A single DB transaction **cannot atomically commit offsets in a separate broker**.
- `window_start` and `rule_set_version` alone cannot distinguish hopping/session windows or altered window sizes; production adds `window_end,window_spec_version,source_partition_scope` per contract.

### 9.3. ACK, Outbox, and Publication Transactions

When source and destination sit in two systems that cannot share a transaction, a common pattern is:

```text
Durable source inbox / checkpoint
        |
        v
DB transaction: accepted state + outbox publication
        |
        v
Commit
        |
        v
ACK source per supported protocol
        |
        v
Outbox publisher: at-least-once delivery
        |
        v
Sink inbox: stable operation ID + payload digest
        |
        v
Apply if new; reject mismatched replay
```

**Never overlook external side-effect hazards:** a sink may execute successfully while its response is lost. When the outbox resends, the sink must recognize the **same business operation** so it doesn't apply a second effect. Persist `outbox_id,operation_id,window_revision,payload_digest,published_at,delivery_attempts`; where transactional, record inbox markers and sink effects **in the same sink transaction**.

### 9.4. What Republishing W1 Really Means

Suppose:

```text
Before crash:
  (W1, revision=1, amount=290, status=PROVISIONAL)

After restart:
  (W1, revision=2, amount=400, status=RECOVERED_DQ_HOLD)
```

A `current` projection selects revision 2 ⇒ **W1=400**. In an **append-only** store, consumers must select the latest revision per key or apply **`retract(revision 1) + insert(revision 2)`**, never summing `290+400`.

**Caution:** If e06–e09 were already written to the sink as **event-level effects** with operation keys, replaying e06–e09 must be idempotent while e10 is a new effect. If window reports derive from a deduplicated event-level store, do not append the window aggregate again separately.

### 9.5. Query Checking `current` vs. `history`

Post-recovery, verify the current projection matches the right history revision and payload:

```sql
SELECT
    c.source_system,c.tenant_id,c.window_start,
    c.rule_set_version,c.revision,
    c.valid_pass_amount AS current_amount,
    h.valid_pass_amount AS history_amount,
    CASE
        WHEN h.revision IS NULL THEN 'MISSING_HISTORY_REVISION'
        WHEN c.payload_digest IS DISTINCT FROM h.payload_digest
          OR c.observed_n IS DISTINCT FROM h.observed_n
          OR c.pass_n IS DISTINCT FROM h.pass_n
          OR c.fail_n IS DISTINCT FROM h.fail_n
          OR c.valid_pass_amount IS DISTINCT FROM h.valid_pass_amount
            THEN 'CURRENT_HISTORY_MISMATCH'
        ELSE 'MATCH'
    END AS projection_check
FROM dq_window_publication_current AS c
LEFT JOIN dq_window_publication_history AS h
  ON h.source_system=c.source_system
 AND h.tenant_id=c.tenant_id
 AND h.window_start=c.window_start
 AND h.rule_set_version=c.rule_set_version
 AND h.revision=c.revision;
```

This checks **internal consistency** across both tables yet does not establish independent source/control totals. Also cross-check expected manifests, event-level outcomes, and consumer delivery/ack ledgers; if a whole source partition vanished, current and history can still match while mutually missing data.

## 10. Three-Tier Post-Restart Verification Suite

### 10.1. Tier A — Checkpoints and Sources

Verify:

```text
checkpoint_id/epoch/schema_version/commit_marker
checksum_valid / manifest_signature_valid
source_partition_assignment / ownership_epoch
restored_source_offset_vector
source_first_available_offsets / retention_age
restored_watermarks / timers / window state sizes
state_schema_compatibility / reference_snapshot_ids
replay_start_offset / replay_end_offset
checkpoint_after_replay_id / committed_next_offsets
```

**Start–end bounds are essential** to confirm enough data was replayed rather than simply "read task exited cleanly." Across multiple partitions, verify the per-partition vector; skipping one partition goes unnoticed if checking only combined row counts on the remaining partitions.

### 10.2. Tier B — Logical Event Quality and Population

Verify:

```text
expected_manifest_id/version, source as_of
expected logical events, restored logical events
matched expected keys, missing keys, unexpected keys
physical receipts, replay receipts, verified redeliveries
same-ID/version conflicts, null/invalid event keys
rule PASS, FAIL, NOT_EVALUATED, NOT_APPLICABLE
rule evaluation coverage, source presence
window counts, valid amount sums, currency
late-after-final events, watermark/arrival SLA
```

In our example, W0 and W1 each expect 5 events and match 5, yet **each window still has one FAIL**. Equivalently:

\[
\mathrm{ExpectedPresence}=10/10=100\%.
\]

\[
\mathrm{PassAmongEvaluated}=8/(8+2)=80\%.
\]

**Never report "100% data quality" from 100% source presence.** Completeness and validity answer two different questions.

### 10.3. Tier C — Sink, Consumer, and End-to-End

Verify:

```text
output_key + publication_revision
last_committed_window_revisions
outbox_pending/committed/published counts
sink_inbox_duplicate_suppression counts
writer_epoch / stale_write_rejections
accepted_effect_count / rejected/quarantined count
current vs history projection checks
downstream consumer ack + watermarks
total amounts by window/currency/source
backfill/retraction/correction tickets
```

**Do not mark end-to-end recovery PASS** when source/state look clean yet `outbox_pending>0` breaches SLA or a consumer still holds W1 amount 690. Conversely, a sink showing the right amount due to **two offsetting errors** still requires event-ID, outcome, and key reconciliation rather than inspecting `SUM` alone.

### 10.4. Before/After Comparison Table

| Check | Committed C1 | Pre-crash (RAM/provisional) | Post-restore/replay, if valid |
|---|---:|---:|---:|
| Durable source next offset | 105 | **105** (RAM cursor 109 uncommitted) | 112 **only after new checkpoint** |
| W0 logical events | 5 | 5 | **5** |
| W0 PASS/FAIL | 4/1 | 4/1 | **4/1** |
| W0 PASS amount | 500 | 500 | **500** |
| W1 logical events | 0 | 4 (not yet checkpointed) | **5** |
| W1 PASS/FAIL | 0/0 | 3/1 | **4/1** |
| W1 PASS amount | 0 | 290 | **400** |
| Source duplicate suppression | checkpoint state e01–e05 | redeliveries 110/111 unseen | **2** |
| Expected manifest coverage | 5/10 at C1 | 9/10 in RAM | **10/10** |
| Sink current W1 | W1 absent | possibly provisional 290 | **400**, revision-aware |

These are **three distinct snapshot kinds**: durable C1, volatile pre-crash RAM, and newly restored state requiring a new checkpoint. Never promote `RAM cursor 109` into durable historical truth. If provisional outputs are logged anywhere, stamp them **PROVISIONAL/UNCOMMITTED** with a post-crash invalidation/retraction path.

## 11. Difficult Recovery Scenarios and How to Decide

### 11.1. Valid Checkpoint Yet Source Retention Expired

Suppose C1 asks to read from offset 105, while the broker purged everything prior to 110:

```text
C1 next_offset = 105
broker earliest readable offset = 110
recovery gap = 105..109
```

You **cannot start at offset 110** and call recovery complete. Five logical events (e06–e10) may be lost, or partially present in another store requiring **proof**. Valid paths are:

1. Locate a durable raw inbox/archive/source snapshot covering offsets 105–109.
2. Restore from another committed snapshot **containing compatible state and positions**.
3. Run a **source-approved backfill** or resnapshot, verify duplicates/CDC versions, and reconcile the manifest.
4. If full reconstruction fails, raise `RECOVERY_BLOCKED_SOURCE_GAP`, detailing affected events/windows and consumer impact.

Monitor broker retention, source high watermarks, and checkpoint age **before** a crash happens. A week-old checkpoint on a broker with 3-day retention signals guaranteed recovery loss risk even while the pipeline looks `RUNNING`.

### 11.2. Uncommitted New Checkpoint With Objects Present in Storage

Snapshot C2 has partially uploaded state files yet **lacks a commit marker/manifest**. Never select C2 merely because file timestamps are newer. Revert to valid C1 and confirm the source still allows replay from C1's cursor. Unreferenced state handles can be garbage-collected per retention policy, never treated as a certified fallback.

### 11.3. Checkpoint Bytes Valid Yet Schema or Semantics Shifted

Suppose rule amount v1 allowed amount 0 whereas v2 requires strictly positive amounts. A v1 checkpoint recorded PASS for an amount-0 event. If a newly deployed operator loads v1 state without re-evaluating, historical results get **stamped v2 despite actually running v1 logic**.

Choose one explicit path:

- **Reproduce:** run exact v1, reconcile published results, then perform a controlled upgrade.
- **Re-evaluate:** approve rule v2, reprocess from immutable raw/reference snapshots under the new version, and emit a **new run/revision**.

Never simply "relabel versions" on historical outputs. State serializer migrations must likewise verify types, key serializers, timer state, and rescaling/partition-assignment compatibility.

### 11.4. CDC Resnapshots and Deletes/Tombstones

A CDC stream may recover via:

- **Resuming the log from recorded source positions** while offsets, snapshots, and transaction boundaries remain valid.
- **Resnapshotting the current table** with a high-watermark handshake and CDC catch-up protocol to prevent missed or double-applied changes.
- **Backfilling historical change events** when log auditing—not merely current entity state—is required.

**Never compare CDC change-event counts directly to current business row counts.** One order receiving INSERT, UPDATE, DELETE yields three change events and zero surviving rows. Pick `change-event grain` vs. `current-state grain` explicitly. Losing tombstones during replay leaves deleted orders alive, inflating `COUNT` and sums.

### 11.5. Rescaling From 2 Workers to 4 Workers

Keyed state is redistributed from old workers to new workers. Ensure:

1. Restoration uses a checkpoint with sufficient **key-group/state-serializer metadata**.
2. Exactly one active owner holds each key in the new epoch.
3. Stopped tasks with lingering threads/network calls are fenced.
4. Timer/watermark state restores cleanly; never divide totals evenly across worker counts.
5. Reconcile **global** and per-partition control totals / key counts before vs. after rescaling.
6. Verify outbox/sink revisions cannot commit concurrently from two owners.

**Dividing an aggregate SUM by four** cannot reconstruct keyed state when key distribution is skewed or stateful rules apply. Rescaling must follow engine state-backend protocols or verified key-level migrations.

### 11.6. Source Partition Falsely Marked Idle

An operator may advance the global watermark by flagging partition B idle. When B later resumes with older event times, prior windows may have already finalized. This is a **timeliness / source liveness** problem, not proof of invalid amounts.

Retain:

- `watermark_per_source_partition` and `idle_since`.
- Source sequence/offset liveness and producer expected manifests/watermarks.
- `late_after_final`, owner, and correction/retraction policies.
- Before/after window revisions and consumer acknowledgments.

If expected events were lost while B sat idle, **source completeness FAIL** must surface even though technical watermarks progressed smoothly.

### 11.7. Same Event ID With Differing Source Version

`e02/v1` (amount 200) may receive `e02/v2` (amount 210) as a **source-approved correction**. That is not a verified redelivery of v1. Per policy:

- Under current-state semantics: revision v2 can **replace** v1, changing W0 PASS amount by **+10** (if still in W0 and all rules PASS).
- Under change-event semantics: v2 is a **distinct change event**, handled by operation/version and downstream correction rules.
- If v2 lacks source approval/sequence: raise **identity conflict/review** rather than picking the latest `ingested_at`.

A state table keyed purely by `event_id` with unconditional `put(event)` erases lineage. Deduplication and CDC revision resolution are distinct concerns needing versions, provenance, event times, and rule semantics.

### 11.8. Dual Failover and Network Partitions

Worker A loses contact with the coordinator, which issues a new epoch to B. A may still finish an in-flight HTTP call. A **coordinator lease alone** cannot cancel a packet already on the wire; safety requires:

- Downstream checking fencing epochs or enforcing operation idempotency.
- State/source-position transactions rejecting stale epochs.
- Alerts for dual active writers, revision regressions, or inconsistent outputs.
- If an un-undoable double external effect already happened, **owner-approved business compensation/reconciliation**.

Never claim "exactly once" if an external sink lacks any duplicate protection.

## 12. Observability and SLOs for Recovery

### 12.1. Six Signal Groups That Must Never Collapse Into One Green Light

| Group | Recommended metrics | Meaning |
|---|---|---|
| **Checkpoint health** | Last committed checkpoint age, duration, success/failure counts, state size, digest errors. | Is there a recent recoverable snapshot? |
| **Restore health** | Last restored checkpoint ID, restore duration, schema compatibility errors, worker epochs. | Did tasks load cleanly under valid ownership? |
| **Replay progress** | Per-partition next offset vs. source high watermark, replay backlog, duplicate suppression. | Any remaining backlog or gap? |
| **Window/time semantics** | Restored watermark/timer counts, watermark lag, late-after-final, revision counts. | Do windows behave accurately after restart? |
| **Rule/source DQ** | Expected presence, evaluation coverage, FAIL/NOT_EVALUATED, critical reason codes. | Is data complete, valid, and conclusive? |
| **Sink/consumer** | Outbox pending, last committed revision, delivery retries, stale epoch rejects, current-history mismatches. | Were outputs lost, duplicated, or unread by consumers? |

Expose an explicit `RECOVERY_STAGE`, e.g., `RESTORING`, `REPLAYING`, `RECONCILING`, `CHECKPOINTING`, `RELEASED`, or `BLOCKED`. A live process sitting in `RECONCILING` is not yet business-ready per consumer policy.

### 12.2. Defining Metrics With Exact Grain and Denominators

| Metric | Formula | Notes |
|---|---|---|
| `replay_physical_receipts` | Transport/log records read during replay range. | Includes redeliveries; do not call logical events. |
| `replay_new_logical_events` | New events/versions after dedupe and conflict resolution. | Count only after identity verification. |
| `verified_replay_duplicates` | Verified repeat receipts matching key/version/payload. | Do not merge payload conflicts here. |
| `source_presence_pct` | Matched expected logical IDs / expected IDs. | Requires independent manifest; N/A if absent. |
| `rule_coverage_pct` | PASS+FAIL / applicable population requiring checks. | Include NOT_EVALUATED/missing finals in applicability denominator. |
| `pass_among_evaluated_pct` | PASS / (PASS+FAIL). | Unrepresentative of whole source if coverage is low. |
| `sink_effect_coverage_pct` | Committed unique logical effects / approved effects expected. | Never count physical publish attempts. |
| `checkpoint_recovery_lag` | Source high watermark offset/time − committed state position. | Measure per partition; avoid summing offsets across partitions. |
| `restore_time` | Elapsed time from restore start until state loads. | Distinct from `time_to_business_ready`. |
| `time_to_business_ready` | Elapsed time from crash/failover detection until checkpoint + reconcile + publish gate passes. | Can be multiples of restore time due to backfill/sink sync. |
| `checkpoint_age` | Current time − checkpoint creation/commit time. | Does not prove current source completeness. |
| `late_after_restore` | Logical events overdue because of restart/replay per policy. | Separate from broker redeliveries and processing delay. |

When the denominator is 0 or no expected manifest exists, report **N/A/NOT_EVALUATED** with a reason code. Never default to `100%` because **0 failed events** were seen in an empty or unchecked window.

### 12.3. Illustrative Recovery SLO Targets

The following thresholds are **illustrative only**; actual targets require approval per risk, throughput, and consumer:

| SLO / alert | Sample threshold | Response |
|---|---|---|
| `CHECKPOINT_TOO_OLD` | Last committed checkpoint >15 minutes old. | Inspect coordinator/storage/source retention. |
| `RESTORE_FAILED` | Unable to restore from committed checkpoint. | BLOCK and page owner. |
| `SOURCE_POSITION_UNAVAILABLE` | Earliest readable offset exceeds checkpoint next offset. | BLOCK, locate raw archive/backfill. |
| `REPLAY_STALLED` | Backlog fails to shrink over monitoring window. | Inspect consumer lag, workers, source leases. |
| `DUPLICATE_SUPPRESSION_SPIKE` | Abnormally high verified redelivery ratio. | Investigate ACK failures, retries, rebalances. |
| `IDENTITY_CONFLICT` | Same ID/version carrying different payloads. | Quarantine/block affected scope; never dedupe blindly. |
| `SINK_REVISION_REGRESSION` | Current revision drops or duplicate operation clashes. | Block publication; check fencing/idempotency. |
| `WINDOW_PRESENCE_GAP` | Matched expected IDs below contract past SLA. | Raise source completeness incident. |
| `CRITICAL_RULE_FAILURE` | At least one unresolved critical FAIL. | HOLD affected dataset/partition per policy. |
| `WATERMARK_REGRESSION` | Implausible timestamp/window progression post-restore. | Check timer/state migration / idle partitions. |
| `RECOVERY_EVIDENCE_MISSING` | Missing checkpoint manifest / source snapshot / refs. | Never mark technical recovery certified. |

**Balancing alerts:** high physical receipt counts during replay with zero missing/duplicate business effects can be normal. Conversely, `RUNNING` consumers with fast checkpoints yet a dropped source partition constitute a completeness failure. Combine signals across **source/tenant/window/rule/revision** to minimize both false positives and blind spots.

### 12.4. Example Dashboard for the Golden Dataset

| Attribute | Post-recovery value | Status |
|---|---|---|
| Restored checkpoint | C1, cursor 105, epoch 41 | Per committed checkpoint. |
| New writer epoch | 42 | Requires fencing verification. |
| Replay source receipts | 7 | Offsets 105–111. |
| Verified duplicate receipts | 2 | e02, e09; excluded from logical total. |
| Recovered unique events | 10 | Matches manifest of 10. |
| Rule evaluated | 10 | PASS 8, FAIL 2. |
| W0/W1 PASS amounts | 500 / 400 | Correct sums. |
| Current sink W1 amount | 400 | Post-upsert/correction. |
| Window DQ status | HOLD | e04/e08 still FAIL. |
| Post-replay durable checkpoint | **Not yet proven** in demo Java/SQL | Requires live engine commit and readback. |

**Never display Gate A=PASS solely because demo code prints expected numbers.** You still need committed new checkpoint evidence, source positions, sink state, ownership epochs, and contract versions. This table shows a **target reconciliation state**, not proof an active cluster passed tests.

## 13. Incident Runbook and Post-Restart Data Governance

### 13.1. When a Checkpoint Fails to Restore

1. **Block publication** of new outputs until consistent state is proven; never delete failed checkpoints.
2. Inspect the committed checkpoint registry, epochs, manifest versions, storage generations, checksums, and state handles.
3. Classify the failure: missing/corrupt objects, incompatible serializer, ACL/permissions error, expired storage, unavailable source offsets, or watermark/timer mismatch.
4. Check whether **C1 or an older checkpoint** still has replayable source history and safe sink idempotency.
5. If fallback/backfill is needed, obtain owner sign-off on scope, versions, cutoffs, and downstream compensation.
6. Execute recovery in a degraded state capturing before/after evidence; never flip gates green just because tasks started running again.

**Never** hand-edit checkpoint bytes or drop a mandatory serializer field merely to force deserialization. Valid upgrades require versioned migrations and equivalent state/control-total evidence.

### 13.2. When Recovered Count Is Below the Manifest

Suppose the golden dataset recovers **9/10**, missing e10:

```text
technical_operator_status: RUNNING
checkpoint_restored: C1
expected_events: 10
recovered_events: 9
missing_expected: e10
source_presence: 90%
W1 PASS_amount: 290 (instead of 400)
DQ: HOLD / RECOVERY_NOT_COMPLETE
```

Procedure:

1. Verify source partition assignments, checkpoint next offset, and source high-watermark offsets.
2. Inspect broker retention, gaps, filter/parse/quarantine queues, worker logs, and source sequences.
3. Distinguish **message never arrived** from **arrived yet evaluator never persisted final outcome**.
4. Locate e10 in durable inbox / raw archive / source snapshot.
5. Reprocess the exact event/version; never invent a synthetic e10 worth 110 without source evidence.
6. Recompute state/window, verify expected set, commit a new checkpoint, and emit a controlled sink revision.

If the expected manifest gives **only an expected count without an ID list**, never assert the missing event is definitely e10; report `COUNT_MISMATCH/INSUFFICIENT_ID_EVIDENCE`.

### 13.3. When Recovered Count Matches Yet Sink Sum Is Still Wrong

Suppose the operator reports W1=400 while the sink shows 690. Investigate:

- Was provisional **W1=290** emitted prior to the crash?
- Does the sink use **append** or **upsert/retraction**?
- Are `window_identity + revision` keys stable?
- Are unique sink operation IDs, payload digests, and inbox ledgers enforced?
- Did the outbox publisher resend post-crash while the consumer skipped replay checks?
- Did stale writer epoch 41 keep publishing after epoch 42 started?
- Did event e09 write twice downstream despite accurate operator state dedupe?

**Never subtract 290 manually** in production without tracing what wrote the excess: identify the exact duplicated record IDs/revisions, issue a proper correction/retraction, and preserve audit trails. Financial adjustments require formal documentation and authorization.

### 13.4. When Retries/Redeliveries Spike Post-Restart

Count on two separate grains:

```text
physical receipts processed after restore: 7
new logical events after C1:             5
verified redeliveries suppressed:        2
```

If the broker sends 100 more receipts for e02, **that is a retry storm**, not 100 new events. Trace ACK failures, circuit breakers, networking, or rebalances; throttle retries, apply backpressure, and keep deduplication active. Conflicting source IDs/versions/payloads must never enter verified redelivery counts; open an **identity conflict case**.

### 13.5. When Watermarks or Timers Behave Anomalously

1. Inspect watermark-at-checkpoint and the first watermark emitted post-restore.
2. Compare event-time progression against per-partition source watermarks, idle markers, and source heartbeats.
3. Verify timers restored/migrated cleanly without firing twice.
4. Check grace / allowed lateness, window size, timezone, and rule versions.
5. Review windows marked **FINALIZED/RETRACTED/CORRECTED** across revisions.
6. If old events arrive post-final because one input partition lagged startup, capture them in late side-outputs/corrections; never drop them silently.

When state TTL evicts older windows, an event arriving past retention lacks aggregate state to update. Provide an archive/recompute path or explicit rejection policy—**never build fresh partial history state and publish it as a complete corrected window**.

### 13.6. Sensitive Data Risks Inside Checkpoints

Checkpoints can contain **raw event fields, idempotency keys, customer IDs, or record-level evidence**. Treat them as a data store, not merely runtime artifacts. Enforce:

- Encryption at rest/in transit and policy-compliant KMS/key rotation.
- Access controls scoped by environment, source/tenant, and service role; never expose raw checkpoint links on public dashboards.
- Access auditing and replay authorization; reading old checkpoints must still obey current privacy controls.
- Retention/backups/legal holds and deletion workflows where required.
- Scrub raw PII from serializer exception stack traces, logs, and quarantine messages.
- Protect object paths and manifests from tampering, symlink/traversal attacks, and cross-workspace mix-ups.

When sharing runbooks/evidence, reference **opaque evidence pointers**, counts, rule IDs, and authorized checksums; never paste raw financial/customer payloads into unsecure tickets.

### 13.7. Template Recovery Incident Record

```text
incident_id: recovery-POS-2026-12-09
source: POS / training / partition-0
old_owner_epoch: 41
new_owner_epoch: 42
crash_detected_at: RECORDED_BY_INCIDENT_SYSTEM
last_committed_checkpoint: C1
checkpoint_next_offset: 105
checkpoint_state_schema: state-v1
rule_version: amount-v1
source_readable_range: 100..111 (golden dataset)
replay_range: 105..111
replay_physical_receipts: 7
new_logical_events: 5
verified_duplicate_receipts: 2
recovered_logical_events: 10
manifest_expected_events: 10
source_presence: 100%
rule_PASS: 8
rule_FAIL: 2
W0_PASS_amount: 500
W1_PASS_amount: 400
sink_current_W1: 400 (REQUIRES_ACTUAL_VERIFICATION)
new_checkpoint_id: NOT_YET_COMMITTED_IN_EXAMPLE
technical_gate: PENDING_TECHNICAL_EVIDENCE
business_quality_gate: HOLD_AMOUNT_FAILURES
evidence_refs: SECURE_REFERENCES_NOT_INCLUDED
owner / reviewer / remediation_ticket / downstream_impact
```

**Never falsify** `technical_gate=PASS` or `new_checkpoint_id=C3` without a real new checkpoint. This template uses intentional placeholders describing **fields recorded by a real system**; it is not an executable configuration file and operations tooling fills actual values during live incidents.

### 13.8. Conditions to Close a Recovery Incident

Close an incident only when:

1. The checkpoint used is proven **committed, integrity-valid, schema/rule-compatible**.
2. Source offsets and owner epochs are durably persisted with no unexplained gaps.
3. Replay/dedupe matches expected populations and source/reference snapshots.
4. Critical issues sit in quarantine/HOLD or carry formal waivers, never silent PASS.
5. State/window revisions, outboxes, and sink/consumer effects are **logically aligned** without duplicates.
6. A **new committed checkpoint** exists post-replay with verified readback where required.
7. Downstream/backfill/correction impacts are resolved or assigned clear owners and SLAs.
8. Before/after audit records, rule/recovery policy versions, timelines, and evidence remain intact.

If any essential evidence is absent, keep `RECOVERY_PARTIALLY_VERIFIED` or `BLOCKED` per policy—never close simply because processes restarted.

## 14. Practice Exercises: Provably Correct Recovery

Exercises use Section 4's golden dataset: one source, one tenant, one input partition, source offsets `100–111`, committed C1 `next_offset=105`, 5 saved events, 7 replay receipts, 2 verified duplicate receipts, and 10 expected event IDs. Unless stated otherwise, each modification is an **independent scenario**, not cumulative.

### Exercise 1 — Distinguishing Concepts

1. Explain differences among process restart, checkpoint restore, and end-to-end recovery.
2. Why can a checkpoint storing offsets without keyed state drop data?
3. Why can a checkpoint storing state without a consistent source cursor inflate duplicates?
4. When is replay normal crash recovery vs. a new correction/backfill request?
5. Does "exactly-once state semantics" guarantee an HTTP payment API is never called twice?
6. Is a record sharing `event_id` with version v2 and a different amount than v1 always a transport duplicate?
7. Is reading a checkpoint file cleanly sufficient to stamp DATA_QUALITY PASS?
8. When should you run savepoint/migration instead of blindly restoring an old checkpoint?

### Exercise 2 — Recomputing the Golden Dataset

1. Which offsets does C1 cover, and what does `next_offset` mean?
2. Prior to the crash, which events after C1 did the operator process and what W1 aggregate did it compute?
3. Upon restarting from C1, list all **7 replayed receipts** and classify each as NEW or DUPLICATE.
4. Compute total physical receipts, recovered logical events, and verified redelivery surplus.
5. Compute PASS/FAIL counts and `validPassAmountSum` for W0 and W1.
6. Compute source presence against the 10-ID manifest and PASS among evaluated.
7. Compute unique numeric SUM including negative e04 and NULL e08; compare with PASS amount SUM.
8. Compute raw numeric SUM if both redeliveries are added.
9. Why is knowing raw receipts count=12 insufficient to assert 12 business events?
10. Before replay writes a new checkpoint, can `next_offset=112` be durably committed immediately?

### Exercise 3 — Testing Broken Recovery Cursors

1. If C1 holds e01–e05 yet restores RAM cursor `next_offset=109`, which events go missing in this model?
2. Reading from offset 109 onward still captures redelivered e02/e09; why does that **not prove** e06–e08 were recovered?
3. If source earliest readable offset is 110 while C1 asks for 105, what should the controller do?
4. Checkpoint C2 holds e01–e10 in partially uploaded files without a committed manifest. Can C2 be selected?
5. If C1 is corrupt yet C0 (committed cursor 100) is valid, what must be verified before falling back?
6. If no raw archive/source snapshot exists and the broker purged the needed replay range, can recovery be called successful?
7. Across multiple partitions, why can't a single summed offset replace the per-partition offset vector?

### Exercise 4 — Output Written Before Checkpoint Committed

1. Provisional W1 `290` was appended to the sink; after restart, recovered W1 `400` arrives. If both sum, by how much is the output off?
2. If an event-level sink received e06–e09 and re-received e06–e10, what is the PASS-amount double count?
3. Propose a stable **event effect key** and a stable **window publication key**.
4. When the same revision replays with the same digest, what should the sink do?
5. When the same revision replays with a different digest, what should the sink do?
6. When revision 2 follows revision 1 on an append-only sink table, what must consumers do?
7. Why doesn't a committed DB outbox prove downstream broker consumers applied the effect exactly once?
8. Old worker A (epoch 41) still tries to publish after B (epoch 42) owns the lease. What protections are needed?

### Exercise 5 — State, Watermarks, and Versions

1. What risk arises if checkpoints persist counts/sums without dedupe keys or timers?
2. If restart resets watermark=`now()`, how can older replayed event times get mishandled?
3. A Kafka partition sits idle during failover; what evidence proves no expected events existed?
4. Rescaling from 2 to 4 workers: can you halve every worker's SUM and call state migrated?
5. If approved correction `e02/v2 amount 210` supersedes v1 amount 200, how does W0 PASS total change under current-state semantics?
6. If rule changes from `amount>=0` to `amount>0`, can you simply relabel the old rule version on the old checkpoint?
7. If dedupe TTL expires prior to a redrive, what happens and what mitigations apply?
8. If a new source schema breaks the old serializer, what safe options exist?

### Exercise 6 — PostgreSQL CTEs and Data Verification

1. Execute Section 7.1's standalone SQL in PostgreSQL 14+ and inspect the W0/W1 rows.
2. Removing offset 110 (e02 redelivery): how do `replay_receipts_n` and `verified_redelivery_surplus` change?
3. Removing offset 111 (e09 redelivery): do expected presence or PASS SUM change?
4. Change offset 110's amount from 200 to 201 under e02/v1; what must preflight report? Can `ROW_NUMBER=1` pick a winner?
5. Delete offset 109 (e10) from `source_log` while keeping it in the manifest. Which window shows missing and by how much?
6. Remove e04 from `checkpoint_events` while the checkpoint header still says 5 saved events; why are separate checkpoint integrity checks needed even if SQL emits rows?
7. With `e08 amount=NULL`, why does `COUNT(amount)` differ from `COUNT(*)`?
8. Generating `expected` from `canonical` instead of an independent manifest loses which kind of alert?
9. When two tenants share identical event IDs, how must JOIN and GROUP BY keys expand?

### Exercise 7 — Java 17 Recovery and Reconciliation

1. Run `StreamStateRecoveryDemo` and inspect all `RecoveryReport` fields.
2. Reverse the order of `sourceLog`. Why does output stay identical?
3. Drop offset 109 (e10); compute W1 expected, observed, missing, and PASS amount.
4. Change offset 110 (e02) to amount 201. How does Java react?
5. Change `Checkpoint.stateSchemaVersion` from `state-v1` to `state-v2` without migration. How does Java react?
6. Drop e03 from `Checkpoint.savedEvents` while keeping control count 5 and PASS total 500. What catches it?
7. Should `proposedNextOffset=112` from Java count as a committed broker offset?
8. The Java demo omits checksums/leases/sinks. What must be added before production releases?

### Exercise 8 — Quality Gates and Monitoring

1. In the golden dataset post-recovery, must Gate A technical and Gate B business quality both PASS together?
2. Compute source presence and PASS among evaluated when all 10/10 events have final amount results.
3. If a new ledger rule evaluated only 6/10 events, can you certify a ledger PASS rate of `6/6=100%`?
4. If a restarted worker yields W1 observed=0 when manifest expects 5, why is `FAIL_COUNT=0` misleading?
5. List at least three metrics detecting source retention exhaustion or overly stale checkpoints.
6. List at least three metrics detecting duplicate sink writes or revision regressions.
7. Propose an HOLD/ALLOW policy when recovery restores 10/10 expected events yet e04/e08 still FAIL.
8. When `expected_n=0`, can `PASS/(PASS+FAIL)` report 100%?

### Exercise 9 — Incident Runbooks and Evidence

1. Outline the recovery workflow from crash detection to output re-release in at least eight steps.
2. When source offsets 105–109 fall out of retention, which alternative recovery sources may help?
3. A partition emits heartbeats yet sends zero expected events. Do heartbeats replace manifests?
4. A checkpoint matches count and SUM yet payload bytes were tampered with. What detects it?
5. A sink shows W1=690 while state says W1=400. What evidence must be preserved before fixing?
6. Name at least 12 fields for an auditable incident record.
7. Why do raw checkpoints/evidence require ACLs and retention matching business data?
8. When may an incident close after a pipeline restarts cleanly?

### Exercise 10 — Multi-Partition Recovery Design

Suppose a source has two partitions: `P0` from checkpoint `next_offset=105` and `P1` from checkpoint `next_offset=250`; workers A and B restart after deployment. A window requires events from both partitions, while P1 misses one expected source ID.

1. Design a checkpoint header/manifest recording **per-partition offsets**, owner epoch, and keyed state version.
2. When P0 finishes replay yet P1 hasn't passed watermark, can the combined window be finalized/certified?
3. If P1 was flagged idle merely due to a brief lull, what must source completeness inspect?
4. If stale worker A and new worker B both publish window revision 3, what constraints must the sink enforce?
5. If P1 expired before offset 250, what must be blocked?
6. Design a dashboard exposing per-partition liveness, expected events, replay lag, and output revisions.
7. If the code switched from 5-minute to 10-minute tumbling windows across the restore, can old window state be reused directly?
8. Specify the audit policy and how corrections/backfills publish after P1 recovers.

## 15. Answers and Guided Solutions

### 15.1. Exercise 1 — Recovery Is More Than Restart

**Restart** merely launches a process. **Restore** loads committed state. **End-to-end recovery** must replay exact source positions, enforce idempotency, verify expected population, retain rule outcomes, synchronize sinks, and persist a new verified checkpoint. Offsets without keyed state let the cursor race past unprotected data. Keyed state without aligned cursors replays already-applied effects; both require one snapshot protocol.

**Replay** re-reads source data from a cursor/checkpoint to recover or audit. Recomputing historical spans for a new rule or source correction is **versioned, authorized re-evaluation/backfill**, never mere restart. Internal exactly-once state never shields external HTTP APIs; you need sink idempotency/fencing or compensation workflows.

`e02/v2` may be an authorized correction rather than a duplicate of `e02/v1`. Successfully reading a checkpoint file proves partial deserialization only—never untampered bytes, valid manifests, replayable offsets, or sink consistency. Upgrading state schemas, rule logic, or window boundaries requires savepoints/migrations or versioned backfills instead of blind restores.

### 15.2. Exercise 2 — Golden Figures

C1 holds `next_offset=105`, meaning offsets 100–104 are preserved inside C1. After C1 before the crash, RAM processed e06/e07/e08/e09 across offsets 105–108:

```text
RAM W1: 4 logical events
        3 PASS, 1 FAIL
        PASS amount=80+120+90=290
        next_offset_in_RAM=109 (NOT committed)
```

Replay from C1:

| Offset | Event | Outcome |
|---:|---|---|
| 105 | e06 | NEW, W1 PASS 80 |
| 106 | e07 | NEW, W1 PASS 120 |
| 107 | e08 | NEW, W1 FAIL missing amount |
| 108 | e09 | NEW, W1 PASS 90 |
| 109 | e10 | NEW, W1 PASS 110 |
| 110 | e02 | DUPLICATE of C1 state |
| 111 | e09 | DUPLICATE already replayed at offset 108 |

`physical receipts=12`, `logical events=10`, `verified redelivery surplus=2`, `new logical from replay=5`. W0 PASS 4 FAIL 1 sum 500; W1 PASS 4 FAIL 1 sum 400.

\[
\mathrm{Presence}=\frac{10}{10}=100\%,
\qquad
\mathrm{PassAmongEvaluated}
=\frac{8}{8+2}=80\%.
\]

`Unique numeric SUM=900−20=880` (e04 negative 20, NULL e08 skipped by SUM); `raw numeric SUM=880+200+90=1170` (including r110/r111). Only 10 logical business events exist despite 12 receipts because two are verified repeats of identical logical identities. `next_offset=112` commits **only after state/outputs are durably checkpointed**; the Java demo performs no commit.

### 15.3. Exercise 3 — Wrong Cursors and Unreadable Sources

With C1 state holding e01–e05 yet erroneously restoring cursor 109, replaying from 109 sees:

```text
offset 109 e10 -> NEW
offset 110 e02 -> DUPLICATE of checkpoint
offset 111 e09 -> NEW (because e09 was absent from C1)
```

The model yields full W0 (5), yet W1 contains only **e09/e10** ⇒ W1 **2/5**, missing **e06, e07, e08**, W1 PASS amount **90+110=200**. `e09` got **accidentally** rescued via receipt 111, which is no proof offsets 105–108 replayed. Without receipt 111 even e09 disappears; correctness never depends on redelivery luck.

If earliest broker offset is 110 while checkpoint requires 105, **BLOCK** and inspect raw archives, alternate complete checkpoints, or source-approved backfills. Never skip cursor to 110 and mark success. Uploading C2 lacks a committed manifest and must never be chosen. Fallback to C0 works only when C0 is committed/integrity-valid, retention/archives can replay from 100, sink idempotency holds, and the owner signs off.

Unrecoverable source gaps under authoritative policy return `RECOVERY_BLOCKED_SOURCE_GAP`. Across multi-partition streams, every partition tracks its own offset/epoch; scalar sums hide gaps or skipped partitions, requiring **offset vectors and checkpoint barrier semantics**.

### 15.4. Exercise 4 — Sinks Must Never Sum Two Revisions

Appending provisional W1 290 and recovered 400 yields **690**, **+290** over true W1 400. An event-level sink ingesting e06/e07/e09 pre-crash and re-ingesting them on replay risks the exact same **80+120+90=290** inflation.

Illustrative stable keys:

```text
event effect:
  (source,tenant,event_id,source_version,business_operation)

window publication:
  (source,tenant,window_start,window_end,
   rule_set_version,publication_revision)
```

Repeat revision **with matching digest** ⇒ idempotent ACK/no-op or `already applied`. Same revision **with differing digest** ⇒ `BLOCK_SAME_REVISION_CONFLICT` and investigate rather than blind `DO NOTHING`. Valid revision 2 ⇒ upsert `current` or retract revision 1 and emit revision 2; append-only consumers filter to latest revision when aggregating.

Committed DB outbox rows still face publisher crashes prior to downstream ACK, producing at-least-once delivery. Sinks need inbox/operation keys applied transactionally with effects. Stale epoch 41 on A must reject at write targets once B holds epoch 42; coordinator leases alone don't kill in-flight HTTP calls. Non-idempotent sinks require business reconciliation/compensation.

### 15.5. Exercise 5 — State, Watermarks, and Upgrades

Checkpoints lacking dedupe keys convert verified redeliveries into new events. Missing timers/watermarks refire windows, stall closing indefinitely, or misclose early. Resetting watermark=`now()` on restart makes replayed historical event times look late-after-final, risking routing to side output or silent drop and harming completeness.

An idle partition does not prove completion: enforce heartbeats, expected manifests/sequences, source watermarks, and SLAs. Rescaling keyed state follows key-group/serializer/partition ownership; never divide SUMs evenly across new workers.

When approved correction `e02/v2 amount 210` supersedes v1 amount 200 under current-state contracts, W0 PASS total shifts **500→510**. This is a **correction**, adding zero unique orders. Rule shifts (`amount>=0` to `amount>0`) flip amount-0 outcomes, demanding versioned rules/re-evaluation rather than relabeling old outputs.

Dedupe TTL expiring before redrive risks duplicate processing: align TTL with recovery horizons, durable dedupe ledgers/tombstones, or anti-joined scoped reprocessing; incompatible schemas require **approved migrations/savepoints/backfills**, never skipping fields on deserialize.

### 15.6. Exercise 6 — SQL

The `WITH source_log(...)` query outputs W0/W1:

| Window | Expected | Matched | PASS | FAIL | PASS amount |
|---|---:|---:|---:|---:|---:|
| W0 | 5 | 5 | 4 | 1 | 500 |
| W1 | 5 | 5 | 4 | 1 | 400 |

Run metadata: `checkpoint_saved_event_n=5`, `replay_receipts_n=7`, `recovered_logical_n=10`, `verified_redelivery_surplus=2`, `conflicting_event_ids=0`.

Removing offset 110 or 111 individually reduces replay physical receipts **7→6** and verified redeliveries **2→1** while leaving logical counts/sums intact (e02 sits in C1; e09 replays at 108). Editing offset 110 to 201 produces `payload_variants(e02)=2`, conflict count **1**, excludes e02 from `canonical`, leaves W0 short of expected e02 in the illustrative CTE, and **priority gate raises BLOCK_IDENTITY_CONFLICT**. Never use `ROW_NUMBER=1` to pick an arbitrary winner.

Removing offset 109 (e10) leaves W1 **4/5** expected, PASS 3 FAIL 1, PASS sum **290**, missing e10, and HOLD. Deleting e04 from checkpoint events while keeping header count 5 fails state integrity checks; the minimal SQL header omits digests, so **real checkpoint preflight checks much more**. `COUNT(*)` counts e08 while `COUNT(amount)` omits NULL amount; sums might align accidentally while the required amount rule still FAILS.

Deriving `expected` from `canonical` masks mutual drops with **fake 100% coverage**. Production relies on independent manifests/snapshots. Across multi-tenant overlapping IDs, JOIN/partition keys include `source_system,tenant_id,event_id,source_event_version` plus rule/window scope.

### 15.7. Exercise 7 — Java

`StreamStateRecoveryDemo` outputs:

```text
checkpointId=C1
restoredNextOffset=105
proposedNextOffset=112
restoredLogicalEvents=5
replayedPhysicalReceipts=7
verifiedDuplicateReceipts=2
recoveredLogicalEvents=10

W0: expected5 observed5 matched5 missing0 unexpected0
    PASS4 FAIL1 validPassAmount500 RECOVERED_DQ_HOLD
W1: expected5 observed5 matched5 missing0 unexpected0
    PASS4 FAIL1 validPassAmount400 RECOVERED_DQ_HOLD
```

Reversing `sourceLog` keeps results invariant because replay sorts by offset first. Dropping offset 109 (e10) yields W1 expected 5 observed 4 matched 4 missing 1, PASS amount 290. Editing offset 110 (e02) to 201 throws `NOT_EVALUATED_IDENTITY_CONFLICT`; never guesses a winner.

Passing `state-v2` to `state-v1`-only code throws `CHECKPOINT_VERSION_OR_HEADER_INVALID`. Dropping e03 from saved events while keeping `expectedSavedEventCount=5` throws `CHECKPOINT_STATE_CONTROL_MISMATCH`; note PASS SUM also drops by 50 (e03 PASSed with 50, leaving **450**), so both count and sum flag the tampering here.

`proposedNextOffset=112` is purely computed output, never a broker commit. Production adds checkpoint manifests, checksums/signatures, durable backends, fencing, source retention/offset vectors, watermarks/timers, sink idempotency, and post-restart quality evidence.

### 15.8. Exercise 8 — Two Gates

Post clean replay, **technical recovery** passes with valid checkpoint/state/source/sink evidence while **business quality** remains HOLD due to negative e04 and NULL e08:

\[
\mathrm{Presence}=10/10=100\%,\qquad
\mathrm{PassRate}=8/10=80\%.
\]

If a new ledger rule evaluated 6/10 applicable events with 4 NOT_EVALUATED, pass among evaluated is 100% yet **evaluation coverage=60%**, insufficient to certify window consistency. With W1 observed=0 vs. 5 expected, W1 presence is 0/5=0% even if worker FAIL count is 0.

Checkpoint age, last committed checkpoint ID/duration, and earliest readable source offsets flag retention/staleness risks. Current-history mismatches, sink duplicate op counts, outbox retries, and revision regressions/stale-epoch rejects detect broken outputs.

Strict financial policy may **HOLD entire windows** on critical amount FAILs; partial-release consumers might accept passing subsets labeled by provenance and scope without erasing e04/e08 or certifying the full window. When the denominator holds zero applicable events, `PASS/(PASS+FAIL)` is **N/A**, never 100%.

### 15.9. Exercise 9 — Incident and Evidence

Minimum sequence:

1. Detect crash and prevent old workers from issuing new side effects.
2. Acquire ownership epoch / fencing.
3. Locate last committed checkpoint; verify checksums/manifest/schema/rule versions.
4. Confirm source offsets remain readable alongside source manifests/cutoffs.
5. Restore keyed/dedupe/window/timer/watermark state.
6. Reconcile pending sink/outbox effects.
7. Replay source from checkpoint cursor vector; quarantine conflicts.
8. Verify expected IDs, rule outcomes, window counts/sums, and evidence.
9. Commit new checkpoint and verify output revision / current sink projection.
10. Release under Gates A/B, preserving runbook/owner/audit records.

Offset gap recovery sources include **durable raw inboxes, CDC archives, object-storage source snapshots, alternate complete checkpoints, or producer-approved backfills**. Heartbeats prove liveness, not full expected event arrival. Matching counts/SUMs cannot prove untampered payloads due to offsetting deltas; authenticated digests/signatures, byte/reference integrity, and rule checks catch tampering.

Before correcting sink 690 to 400, archive window keys/revisions, operation IDs, provisional and corrected payloads/digests, outbox attempts, consumer ACKs, worker epochs, source snapshots, ledger evidence, and downstream affected artifacts. Never delete erroneous records without audit trails.

Incident records capture `incident_id,source,tenant,partitions,crash_time,checkpoint_id,checkpoint_epoch,checkpoint_cursor,state_schema_version,source_retention,restore_time,replay_offsets,duplicate_count,expected_n,recovered_n,rule_PASS,rule_FAIL,sink_revision,evidence_refs,owner,reviewer,remediation_ticket,new_checkpoint_id,gate_decision`. Checkpoints/evidence carrying raw/PII demand encryption, ACLs, retention, and audits on par with business data. Close incidents only once checkpoints/source/state/sinks/gates are **verified**, backfill/consumer impacts hold owners, and before/after history survives.

### 15.10. Exercise 10 — Multi-Partition Recovery and Rescaling

Multi-partition checkpoints hold an offset vector, not a scalar:

```text
checkpoint_id: CX
source: POS
tenant: training
source_positions:
  P0: next_offset=105
  P1: next_offset=250
writer_epoch: 42
keyed_state_schema: state-v1
rule_version: amount-v1
watermark_per_partition: persisted
timers/key_group_assignment: persisted
outbox_transaction_refs: persisted
checksum_and_commit_manifest: verified
```

P0 finishing replay is **insufficient** while P1 lacks expected events or trails the watermark. If P1 goes idle, verify source heartbeats/manifests/sequences and allowed lateness; never treat idle flags as population proof. Racing writers A/B emitting revision 3 require sink **fencing epochs**, unique publication operation IDs, and same-revision payload conflict checks.

If P1 expired before offset 250, **block recovery/release** and pursue archive/backfill. Dashboards surface per-partition positions, lag, source watermarks, expected/observed ID counts, duplicates/conflicts, owner epochs, pending outbox items, latest sink revisions, and Gates A/B. Switching 5-minute to 10-minute windows needs source/rule-versioned migration/reaggregation rather than reusing legacy window aggregates directly.

Once P1 backfills, create a **new checkpoint/recovery run and window revision** linking provenance/approval, before/after counts/sums, consumer-contract retractions/upserts, and audit links back to original publications—never silently overwriting prior outputs to hide outages.

## 16. Checklist for State Recovery and Post-Restart Verification

### 16.1. Before Re-Enabling Processing

1. **Define scope:** source, tenant, topics/partitions, run, event-time windows, and consumers.
2. **Enforce owner epoch/fencing:** block stale writers from committing results post-failover.
3. **Select committed checkpoint:** never pick partial checkpoints by file modification time.
4. **Verify integrity:** manifest digests/signatures, storage generations, state handles, and ACLs.
5. **Verify versions:** serializers/state schemas, rules/policies, source identity, and checkpoint engine compatibility.
6. **Restore consistently:** source offset vector, keyed state, dedupe, watermarks, timers, and pending transactions.
7. **Check retention:** source replayable from checkpoint cursor or approved archive/backfill available.
8. **Never trust volatile RAM cursors:** rely solely on committed checkpoint positions.

### 16.2. During Data Replay

9. **Read exact offsets:** resume each input partition from the checkpoint vector without skipping unexplained gaps.
10. **Deduplicate before aggregation:** transport receipts are not automatically new logical events.
11. **Catch identity conflicts:** quarantine matching IDs/versions carrying differing payloads; never `MIN/MAX`.
12. **Honor correction semantics:** source-approved v2 differs from v1 transport retries.
13. **Preserve FAIL/NOT_EVALUATED:** replay never auto-flips amount/reference failures into PASS.
14. **Record replay evidence:** offsets, event counts, duplicate suppressions, conflict refs, latencies, and owner.
15. **Guard against incomplete sources:** expected populations come from authoritative manifests/sequences/heartbeats, not observed rows.
16. **Preserve event-time semantics:** use restored window memberships/timers/watermarks, never re-binning by processing time.

### 16.3. Before Committing a New Checkpoint

17. **Reconcile state:** recovered logical events, missing/extra IDs, PASS/FAIL outcomes, and totals per currency/window.
18. **Reconcile technical state:** compatible state checksums/versions and new snapshot cursor vector.
19. **Reconcile outputs:** outbox, sink inbox, current/history revisions, and downstream ACKs.
20. **Never append new revisions as additive revenue:** follow upsert/retraction/delta contracts.
21. **Fence stale writers:** enforce epochs right inside transactions/sinks.
22. **Advance source cursor only after durable state/outputs:** proposed cursors are not committed cursors.
23. **Pin source/reference cutoffs:** replay under defined `known-at-time` snapshots without peeking into future data outside policy.
24. **Require new committed checkpoint manifests:** never equate task exit codes with DONE.

### 16.4. Before Releasing Recovered Data

25. **Separate technical gate:** checkpoint, offsets, ownership, replay, and sink state verified.
26. **Separate DQ gate:** completeness, validity, accuracy/consistency, uniqueness, timeliness, and critical failures.
27. **Source presence vs. evaluation coverage:** receiving all events does not mean all rules scored.
28. **Zero observed errors ≠ healthy:** verify time grids and missing expected partitions.
29. **Expose provisional/HOLD states:** never flip to CERTIFIED merely because Kafka tasks report RUNNING.
30. **Access-control evidence/checkpoints:** encryption, retention, ACLs, tenant isolation, and audits.
31. **Assign owners for quarantine/review/backfill:** prevent errors or late data from disappearing off dashboards.
32. **Preserve revision history:** prior checkpoints, original outputs, corrections, consumer impacts, and reviewers.
33. **Monitor continuously:** checkpoint age, restore/replay duration, source retention headroom, sink revisions, watermark lag, and SLAs.
34. **Close incidents on evidence:** new committed checkpoint, reconciled results/sources/outputs, and resolved or explicitly dispositioned critical issues.

### 16.5. Four Quick Self-Check Questions

**Question 1.** C1 holds `next_offset=105`. A worker crashes after offset 108 before checkpointing. On C1 restart, where should reads resume?

**Answer:** From **offset 105**, never RAM cursor 109.

**Question 2.** Twelve receipts produce 10 logical events after dedupe. Did the pipeline lose two transactions?

**Answer:** No; two receipts are verified transport redeliveries of e02 and e09. Conclude this only after verifying ID/version/payload parity and the expected set.

**Question 3.** Sink shows provisional W1 290 alongside recovered 400. Can they sum to 690?

**Answer:** No; those are **two revisions / duplicate writes of the same window**. Current W1 is **400** under revision/idempotency contracts.

**Question 4.** Recovery reaches 10/10 expected events. Can data quality be reported as 100%?

**Answer:** No; the amount rule achieved **8 PASS / 10 evaluated = 80%**, with e04/e08 FAILING. **100% source completeness** does not replace **80% validity** or unverified quality dimensions.

**Key takeaway:** **A restart is merely a technical event; reliable recovery is a proof.** Restore **checkpoint state and source cursors as one consistent snapshot**, replay without inflating logical events, preserve watermarks/timers and source versions, protect sinks with idempotency and fencing, reconcile **expected populations against rule outcomes**, and commit new checkpoints/outputs before deciding release eligibility. In our worked example, valid recovery yields **10 logical events, 2 suppressed duplicate receipts, W0=500, and W1=400**, while retaining **2 amount FAILs** for resolution. Designing these controls with **SQL, Java 17, manifests, checkpoint evidence, and quality gates** enables **DATA_QUALITY** systems to survive failures without silently dropping records, double-counting transactions, or masking true data quality.
