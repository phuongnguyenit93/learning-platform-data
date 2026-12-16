# Controlling Incremental Loads and Boundaries Between Runs

## Learning Objectives

After completing this lesson, learners will be able to:

1. Explain the differences between **full load**, **incremental load**, **change data capture (CDC)**, **snapshot**, **event time**, **ingestion time**, and **commit-order cursor**.
2. Design exact **boundaries between consecutive runs** using non-overlapping intervals; distinguish half-open time windows `[start,end)` from cursor ranges `(lower,upper]`.
3. Recognize boundary hazards: missing rows whose timestamp equals the watermark, duplicating boundary rows, equal timestamps, late-committing transactions, clock skew, backdated updates, and source mutations during scans.
4. Select a **reliable watermark**: commit-ordered CDC offset/LSN, per-partition offset vectors, or an appropriate **composite keyset**; explain why `MAX(updated_at)` is not always sufficient.
5. Design a batch lifecycle **PLANNED → RUNNING → VALIDATED → COMMITTED/HOLD/FAILED**, ensuring the checkpoint advances only after outputs, check metrics, and the exception ledger are durably persisted.
6. Reconcile **source manifest, rows read, rows applied, rows quarantined, updates, deletes, and final target**, and distinguish **ingestion checkpoint** from **publication approval**.
7. Handle **retries, overlapping windows, late events, tombstones, backfills, replays, corrections, and source outages** with full provenance and idempotency.
8. Practice on 12 source changes across **two batches (100,106] and (106,112]**; use PostgreSQL to record checkpoints, audit, quarantine, and produce the final target state.
9. Write an equivalent simulation in **Java 17**, verifying revisions, avoiding floating point for VND amounts, preserving logs, and retrying a batch without new side effects.
10. Design golden tests, SLIs/SLOs, dashboards, and runbooks covering all six dimensions of **DATA_QUALITY**: completeness, validity, accuracy, consistency, uniqueness, and timeliness.

## 1. The Problem: Successful Execution Does Not Prove Complete or Accurate Ingestion

An incremental load pipeline often does something deceptively simple:

~~~sql
SELECT *
FROM source_orders
WHERE updated_at > :last_loaded_time;
~~~

It then writes rows to the target and updates `last_loaded_time`. However, this pattern can:

- **Miss** a transaction whose `updated_at` equals the watermark but was not read in the previous batch.
- **Duplicate** records sitting right on the boundary if `>` is changed to `>=` without idempotency.
- Drop **deletions** if the source exposes only surviving rows.
- Miss updates backdated to an earlier `updated_at`.
- Lose changes when a source transaction starts early but commits after the watermark has already moved past it.
- Corrupt KPIs if rerunning the same batch generates duplicate revenue records or duplicate history rows.
- Advance the checkpoint even when part of the batch failed, ensuring the next run **never revisits the missing portion**.
- Declare "100% success" because SQL did not throw, while **quarantined records** sit unresolved in staging.

**Batch controls** mean designing **range contracts, reconciliation counters, checkpoint integrity, quality rules, and publication decisions**—not just writing a `WHERE` clause.

### 1.1. Connection to the Six Quality Dimensions

| DATA_QUALITY Dimension | Risk at Incremental Boundaries | Key Controls |
|---|---|---|
| **Completeness** | Dropping records between watermarks; missing deletes/late arrivals | Source manifest/offset range, row accounting, backfill |
| **Validity** | New payloads break schema, format, or enum | Pre-cast checks, durable quarantine with reason codes |
| **Accuracy** | Picking the wrong version, overwriting valid amounts with stale versions | Revisions, authoritative reference, reconciliation |
| **Consistency** | Out-of-order CDC updates/deletes leave target state wrong | Order-aware apply, source/target state checks |
| **Uniqueness** | Retries/overlaps write the same event multiple times | Event ID, idempotency ledger, unique constraints |
| **Timeliness** | Commit lag, processing lag, expired HOLDs | Source-to-publish latency, watermark lag, SLAs |

A batch showing only `INSERT count=100` cannot prove any of these six dimensions passed.

### 1.2. Two Distinct Kinds of Boundaries

**Source extraction boundary**: which changes must be read in the current batch?

**Publication boundary**: up to which point is data considered completely processed, backed by evidence, and safe for consumers?

These two milestones need not match. For instance, once a malformed change is **read and durably quarantined**, the ingestion cursor may advance under the contract; however, settlement tables may stay **BLOCKED** until the exception is resolved.

## 2. Glossary: Cursor, Watermark, Window, and Offset

| Term | Working Definition in This Lesson | Notes |
|---|---|---|
| **Full load** | Re-reads the entire required state/dataset | Simple conceptually but costly; maintaining a consistent snapshot can be hard |
| **Incremental load** | Reads only changes within a new slice | Requires proof of no loss and no duplication |
| **CDC** | Emits INSERT/UPDATE/DELETE changes from log/stream | Requires understanding consistency and commit order |
| **Event time** | When the event occurred in the business domain | Can arrive late or be backdated |
| **Ingestion time** | When the pipeline received the record | Does not guarantee original source order |
| **Source commit position** | Offset/LSN or sequence tied to source commit visibility | Safe only if strictly monotonic with commit visibility |
| **Low watermark** | Lower bound already processed | Advances only upon successful commit |
| **High watermark** | Upper bound fixed before scanning | Must not shift mid-batch |
| **Event-time watermark** | Estimated event-time threshold beyond which late data is within budget | **Not identical** to the CDC cursor |
| **Half-open window** | One closed bound, one open bound | Composes non-overlapping runs cleanly |
| **Backfill** | Re-scanning data over a historical range | Requires idempotent replay + audit |
| **Tombstone/DELETE** | Logical entity deletion event | Must not be ignored in incremental loads |
| **Checkpoint** | Durable state confirming how far source events have been dispositioned | Not merely an in-memory `MAX(seq)` |

### 2.1. Why Lock the Upper Boundary Before Scanning?

If a job continuously reads "up to latest right now," the source keeps mutating during execution; the batch scope drifts, making it hard to determine:

- The exact expected source record count.
- Which dataset snapshot was reconciled.
- Which batch owns a given record.
- Whether a retry reads the exact same input set.
- Which cohort a quality score or SLI measures.

A batch should receive explicit metadata:

~~~text
stream = ORDERS_CDC
source_snapshot_or_manifest_id = orders-2026-12-09-v1
lower_exclusive_cursor = 100
upper_inclusive_cursor = 106
planned_source_count = 6
rule_set_version = v1
reference_snapshot_id = orders-ref-2026-12-09-v1
state = PLANNED
~~~

Once the snapshot and upper bound are locked, consumers know the exact **change interval declared processed**.

## 3. Choosing Exact Boundary Predicates

### 3.1. For Time Windows, Typically Use Half-Open Intervals

For example, UTC event-day partitions:

\[
W_1=[2026\text{-}12\text{-}09\ 00{:}00,\ 2026\text{-}12\text{-}10\ 00{:}00)
\]

\[
W_2=[2026\text{-}12\text{-}10\ 00{:}00,\ 2026\text{-}12\text{-}11\ 00{:}00).
\]

SQL:

~~~sql
WHERE event_at >= :start_utc
  AND event_at <  :end_utc
~~~

An event at exactly **00:00 on Dec 10** belongs to W2, **not** W1. Never use `BETWEEN start AND end`, because `BETWEEN` includes both endpoints, double-counting boundary events across adjacent periods.

### 3.2. For a "Processed Up To x" Checkpoint, Use `(lower,upper]`

If the previous watermark is 100 and the new upper bound is 106:

\[
B_1=(100,106]\Rightarrow \{101,102,103,104,105,106\}.
\]

Next batch:

\[
B_2=(106,112]\Rightarrow \{107,108,109,110,111,112\}.
\]

SQL:

~~~sql
WHERE source_commit_seq >  :lower_exclusive
  AND source_commit_seq <= :upper_inclusive
ORDER BY source_commit_seq
~~~

Because both use the exact same convention:

\[
B_1\cap B_2=\varnothing,\quad
B_1\cup B_2=(100,112].
\]

**Seq 106 belongs solely to B1; seq 107 belongs solely to B2.** Since the checkpoint saved after B1 is 106, B2 must start **strictly greater than 106**; do not use `>= 106` unless overlapping reads with idempotent deduplication are intentional.

### 3.3. Never Mix Conventions

`[start,end)` is natural for time buckets; `(last_processed, new_high]` is natural for processed checkpoints. Both work if **declared and applied consistently**. A classic bug occurs when Batch A uses an inclusive end and Batch B uses an inclusive start without deduplication.

### 3.4. Timestamp Ties: Use a Composite Cursor or Commit Offset

Suppose the source contains:

~~~text
source_updated_at = 2026-12-09T10:00:00Z
order_id = O001
order_id = O002
order_id = O003
~~~

Batch A stops after O001 due to pagination. If the checkpoint stores only `updated_at=10:00:00`, Batch B using `updated_at > 10:00:00` **drops O002 and O003**.

You can use a **composite keyset** when the source satisfies ordering assumptions:

~~~sql
WHERE (source_updated_at, stable_row_id)
    > (:last_updated_at, :last_row_id)
ORDER BY source_updated_at, stable_row_id
LIMIT :page_size;
~~~

The checkpoint must persist **both components** and never advance past an unprocessed row. However, a composite keyset **does not solve** updates committed later with an older `source_updated_at` or newly inserted rows with keys smaller than the cursor. For CDC, prefer a **commit-ordered durable offset/LSN**.

### 3.5. Offsets Are Ordered Only Within Their Guaranteed Scope

Kafka offsets, for instance, are ordered **per partition**, not globally. If a stream has partitions 0 and 1, a single scalar checkpoint `offset=300` is inadequate; you need a vector:

~~~text
partition_0_offset=300
partition_1_offset=517
~~~

Similarly, database log sequences require understanding **transaction commit semantics, snapshot handoff, and retention**. Never treat an auto-increment ID assigned at **transaction start** as "commit-ordered"; a lower-numbered transaction can commit later.

## 4. Incremental Source Types and Change Patterns

### 4.1. Append-Only Event Log

The source only appends new events with a reliable commit cursor. You read `(lower,upper]` and process each source event once. This is the cleanest case.

Even here, **event time can lag behind**: a record committed at a new sequence still must be read even if the business event occurred hours earlier.

### 4.2. Mutable Current-State Table

The source updates rows in place; `updated_at` is assigned by the source system. Timestamp-based incremental queries can miss updates when:

- Producer clocks drift or skew.
- Triggers fail to update the timestamp.
- Backfills stamp historical `updated_at` values.
- Transaction snapshot visibility and cursor updates are inconsistent.
- Physical `DELETE` removes rows from the table completely.

Without CDC, teams use **overlap/lookback + idempotent merge + periodic full reconciliation**, which mitigates risk within the supported window; it **does not prove zero loss** for updates backdated beyond the lookback horizon. You still need a timestamp contract or periodic full scans.

### 4.3. CDC With UPDATE and DELETE

A CDC stream may carry:

~~~text
UPSERT O003 revision=2 amount=330000
DELETE O002 revision=2
~~~

If an incremental load pulls only surviving rows and ignores tombstones, the target retains O002 even though the source deleted it. Therefore, the source change log, operation type, and revision are mandatory parts of the contract.

### 4.4. Snapshot + CDC Handoff

A typical bootstrap performs:

1. Capture a consistent source snapshot.
2. Record the exact CDC position corresponding to that snapshot.
3. Load the snapshot by source identity.
4. Replay CDC events **after the captured position** using idempotency and revisions.
5. Publish only once both snapshot and CDC catch-up/reconciliation pass.

Without a precise handoff between snapshot and CDC cursor, there will be a **gap** or an **overlap**. It is far safer to accept a bounded overlap with reliable deduplication than to drop events; even then, you must verify replay causes no side effects.

## 5. Design Checkpoints as Transactions, Not Global Variables

### 5.1. Lifecycle States

~~~mermaid
flowchart TD
  A["PLANNED: (lower,upper] + manifest"] --> B["LOCK / READ CONSISTENT SNAPSHOT"]
  B --> C["STAGE + VALIDATE + APPLY / QUARANTINE"]
  C --> D{"Row accounting & invariant PASS?"}
  D -->|No| E["FAILED / HOLD, checkpoint unchanged"]
  D -->|Yes| F["COMMIT target, audit, quarantine, checkpoint"]
  F --> G{"Publication hard gates PASS?"}
  G -->|Yes| H["PUBLISH permitted snapshot"]
  G -->|No| I["HOLD publication + retain exceptions"]
  E --> J["RETRY same immutable batch ID"]
  J --> B
~~~

### 5.2. Conditions for Advancing the Checkpoint

Advance `checkpoint = upper` only when:

1. The source range is **locked and read consistently**.
2. Read event count matches the manifest or equivalent source evidence.
3. Every event receives a disposition: **applied, quarantined/hard-held, replayed**, or another defined outcome.
4. Source event IDs and `(stream, commit_position)` are not unintentionally duplicated.
5. Valid records are applied with proper revision/operation; invalid records go to **durable quarantine**.
6. Target mutations, event ledger, batch result, and checkpoint commit inside the **same transaction** (or an equivalent atomicity protocol).
7. Any source visibility error, state continuity violation, unrecordable gate/schema failure, or storage failure **rolls back / holds the checkpoint**.
8. The publication gate is evaluated separately: ingestion completion does not imply full dataset approval.

**Advancing the checkpoint with quarantined events** is valid only if policy explicitly establishes a durable exception ledger with remediation/backfill ownership. Never advance if an error leaves a record missing from both target and quarantine.

### 5.3. What If a Batch Fails Mid-Way?

Wrong:

~~~text
Read 6 events
Apply first 3 rows
Crash at row 4
Set checkpoint=112 because MAX(seq)=112
Next run starts seq>112
=> 3 rows can be lost forever.
~~~

Right:

~~~text
BEGIN
  Verify stream checkpoint exactly equals planned lower boundary
  Stage all six source events for (106,112]
  Validate count, keys, revisions and source reference
  Apply valid events, persist invalid events to quarantine
  Persist event ledger and batch counts
  Atomically update checkpoint to 112
COMMIT
~~~

If any required step fails, the transaction rolls back and retries the **exact same `(106,112]` range**, never jumping to a new high-water mark.

### 5.4. Multiple Sinks and External Systems

A single database transaction **does not guarantee end-to-end exactly-once** if post-commit steps call external APIs, queues, emails, or payment systems. You need a transactional outbox, downstream idempotency keys, or dedicated distributed protocols. Realistic delivery guarantees are **at-least-once delivery + idempotent effect**, never promising "each message executes once" solely because a watermark exists.

## 6. Contract for an Incremental Batch

Metadata template:

~~~yaml
stream_id: ORDERS_CDC
batch_id: B2
boundary_contract: lower_exclusive_upper_inclusive
lower_cursor: 106
upper_cursor: 112
source_manifest_id: demo-orders-cdc-manifest-v1
expected_event_count: 6
source_snapshot_id: demo-2026-12-09-cdc-v1
source_cursor_semantics: commit_ordered_immutable_integer
metric_rule_version: v1
source_contract_version: v1
reference_snapshot_id: demo-expected-v1
evaluation_cutoff_utc: "2026-12-09T10:05:00Z"
allowed_dispositions:
  - APPLIED
  - QUARANTINED_WITH_DURABLE_RECORD
publication_policy: block_finance_if_any_unresolved_critical_issue
status: PLANNED
~~~

**Boundaries live in the contract**, not inferred from filenames. Rerunning with the same `batch_id` and a different `upper_cursor` is permitted only as an audited **new version/replanned batch**; never alter the range of an already COMMITTED batch.

### 6.1. Invariants to Monitor

\[
N_{\mathrm{source}} =
N_{\mathrm{applied}}+
N_{\mathrm{quarantined}}+
N_{\mathrm{skipped\ replay}},
\]

at the **same physical source event/delivery grain** with mutually exclusive dispositions. If one operation writes multiple target rows, never use target row count as `applied` source event count.

\[
\mathrm{next.lower}=\mathrm{previous.upper},
\]

for consecutive batches on the **same stream/partition and contract**. This establishes **cursor continuity**, though it does not rule out gaps inside the source. You still need source manifests, log consistency, or count/position evidence.

After batch commit:

\[
\mathrm{persistedCheckpoint}
=\mathrm{batch.upper}.
\]

Before batch execution:

\[
\mathrm{persistedCheckpoint}
=\mathrm{batch.lower}
\]

(if the batch has not yet committed). If the checkpoint is higher or lower than planned, HOLD and investigate rather than silently "adjusting it to fit."

### 6.2. Comparing Target Count to Event Count Is Insufficient

Updating O003 **changes the amount without increasing row count**, while deleting O002 **decreases row count**. For instance, B2 has 6 source events yet the target grows by only 2 net orders. This does not mean 4 events were lost; you must track **state transitions** rather than forcing target row delta to equal source count.

## 7. Practice Dataset: 12 Events Across Two Batches

### 7.1. Deliberate Assumptions

The demo source is an **append-only committed log**; `source_commit_seq` represents durable committed visibility order, monotonically increasing and never backdated. Sequences 101–112 represent a finalized snapshot; consecutive numbering is **merely a property of this sample dataset**—real CDC/logs need not have contiguous offsets.

Each event contains:

- `source_event_id` unique in the source.
- `source_commit_seq` monotonic with committed visibility.
- `order_id` as **text**.
- `revision` incrementing by one per change on an order.
- `operation` as `UPSERT` or `DELETE`.
- `amount_raw` as a positive integer VND string for UPSERT; NULL for DELETE.
- `event_at` as business time, which may be **late**.
- `source_committed_at` as commit-log timestamp, not the primary cursor.
- Reference versions are assumed verified in this example; specifically, amount `oops` has a reference of 900000, yet raw data is never auto-corrected from it.

### 7.2. 12-Row Source Log

| Commit seq | Event ID | Order | Revision | Operation | Amount raw | Event time UTC | Batch |
|---:|---|---|---:|---|---|---|---|
| 101 | E101 | O001 | 1 | UPSERT | 100000 | 09:01 | B1 |
| 102 | E102 | O002 | 1 | UPSERT | 200000 | 09:02 | B1 |
| 103 | E103 | O003 | 1 | UPSERT | 300000 | 09:03 | B1 |
| 104 | E104 | O004 | 1 | UPSERT | 400000 | 09:04 | B1 |
| 105 | E105 | O005 | 1 | UPSERT | 500000 | 09:05 | B1 |
| 106 | E106 | O006 | 1 | UPSERT | 600000 | 09:06 | B1 |
| 107 | E107 | O003 | 2 | UPSERT | 330000 | 09:10 | B2 |
| 108 | E108 | O007 | 1 | UPSERT | 700000 | 09:07 | B2 |
| 109 | E109 | O002 | 2 | DELETE | NULL | 09:14 | B2 |
| 110 | E110 | O008 | 1 | UPSERT | 800000 | **08:45** | B2 — late event time |
| 111 | E111 | O009 | 1 | UPSERT | `oops` | 09:18 | B2 — invalid format |
| 112 | E112 | O010 | 1 | UPSERT | 1000000 | 09:19 | B2 |

`E110` occurred at business time **08:45**, earlier than every event in B1, yet its commit seq is 110, placing it in **B2**. Filtering by `event_at > MAX(event_at)` from B1 would lose E110.

`E111` was delivered by the source at seq 111 with an invalid format: **it must appear in the exception ledger** rather than silently vanishing from row accounting.

### 7.3. Two-Batch Plan

| Batch | Interval | Manifest Event Count | Post-Commit Checkpoint |
|---|---|---:|---:|
| B1 | **(100,106]** | 6 | 106 |
| B2 | **(106,112]** | 6 | 112 |
| **Total** | **(100,112]** | **12** | **112** |

### 7.4. Target State Transitions Across Batches

B1 has 6 valid rev1 UPSERTs:

~~~text
B1: 6 events processed
    6 APPLIED, 0 QUARANTINED
    target distinct orders = 6
    target amount sum = 2,100,000 VND
    checkpoint = 106
~~~

B2 has 6 events:

- E107: O003 rev1→rev2, amount 300000→330000, sum increases by **30,000**.
- E108: inserts O007 amount 700000, sum increases by **700,000**.
- E109: deletes O002 (amount 200000), sum decreases by **200,000**.
- E110: inserts O008 amount 800000 despite event time 08:45; sum increases by **800,000**.
- E111: `oops`, quarantined; O009 is **not** inserted into target.
- E112: inserts O010 amount 1000000; sum increases by **1,000,000**.

Final target:

| Order | Revision | Amount VND | Reason Still Present |
|---|---:|---:|---|
| O001 | 1 | 100000 | B1 |
| O003 | 2 | 330000 | E107 updated |
| O004 | 1 | 400000 | B1 |
| O005 | 1 | 500000 | B1 |
| O006 | 1 | 600000 | B1 |
| O007 | 1 | 700000 | E108 inserted |
| O008 | 1 | 800000 | E110 late event time |
| O010 | 1 | 1000000 | E112 inserted |

\[
2100000+30000+700000-200000+800000+1000000
=\mathbf{4430000\ VND}.
\]

Net active orders grow **from 6 to 8** despite B2 having **6 events**, because one update left count unchanged, one delete reduced count, one invalid event went to quarantine, and three inserts raised count.

### 7.5. Golden Totals Across Both Batches

| Check | B1 | B2 | Cumulative |
|---|---:|---:|---:|
| Source events read | 6 | 6 | 12 |
| APPLIED | 6 | 5 | 11 |
| QUARANTINED | 0 | 1 | 1 |
| Applied UPSERTs | 6 | 4 | 10 |
| Applied DELETEs | 0 | 1 | 1 |
| Active target orders at end | 6 | 8 | 8 |
| Active target VND at end | 2,100,000 | 4,430,000 | 4,430,000 |
| Checkpoint at end | 106 | 112 | 112 |

Eligible payload processing rate at source-event grain:

\[
\mathrm{appliedRate}=11/12\approx91{,}67\%.
\]

This is **not overall business accuracy**. One format-invalid record is quarantined; the target table still has to clear publication hard gates and remaining quality metrics.

## 8. "Load Once" Has at Least Three Definitions

1. **Read once**: the connector physically reads each event once. In systems with retries, this is usually **impossible to guarantee** and unnecessary.
2. **Apply once logically**: the same `source_event_id`, revision, and payload cause only one valid state transition. Achievable via an idempotency ledger and transactions.
3. **External side effect once**: settlement, Kafka publishing, or email executes once per logical operation. Requires idempotent consumers and outbox/transaction design.

This exercise targets **effectively-once logical application** on the target using ledger + revision. Do not claim system-wide "exactly once" merely because retrying B2 leaves the target table unchanged.

### 8.1. Replaying an Already COMMITTED Batch

When rerunning B2 after checkpoint already equals 112 and batch result is COMMITTED, the system must:

- Confirm `batch_id`, bounds, snapshot/manifest, and policy version **have not changed**.
- Return `ALREADY_COMMITTED / NO_OP`.
- Never re-apply UPSERT/DELETE, insert duplicate quarantine records, or inflate counters.
- Never re-emit non-idempotent external side effects.
- Still allow querying stored reports and audit trails.

Finding checkpoint ≥ 112 with no corresponding batch commit record indicates potential **state corruption**; never silently treat it as success.

## 9. Controls Before, During, and After a Batch

### 9.1. Before Batch

- Are the source snapshot/commit-log and upper watermark **stable**?
- Does the current checkpoint exactly equal the planned lower bound?
- Is there a **single writer** per stream/partition, or is it guarded by a transaction/advisory lock?
- Was the manifest/expected source count issued independently with checksums/ranges or log evidence?
- Are schema/contract and reference versions available?
- Do staging and quarantine have sufficient storage capacity?
- Is another batch with an overlapping range currently RUNNING?
- Do consumers have permissions for data and evidence sources?
- Are policies defined for deleted events and late corrections?

### 9.2. During Batch

- Scan strictly `lower < seq <= upper`, ordered by `commit_seq`.
- Validate uniqueness of `event_id` and `source_seq`.
- Parse monetary fields safely without failing on invalid strings.
- Check UPSERT/DELETE op, business key, and revision.
- Reconcile amounts against the snapshot-aligned source of truth.
- Record every event in the **applied ledger or durable quarantine**.
- Never auto-patch amount `oops` to 900000 from reference.
- Reject revision gaps or out-of-order revisions; avoid blindly applying last-write-wins.
- Prevent any event from updating the target twice.

### 9.3. After Batch

- `source_count = applied + quarantined (+ replay if permitted by contract)`.
- Checkpoint equals upper after transaction commit.
- Batch result matches manifest with full lineage.
- No source event ID lacks a disposition.
- Target record count and amount reconciliation align with **state transitions**.
- Lag and late arrivals are analyzed using both commit time and event time.
- Publication gate is evaluated separately: **ingestion committed ≠ finance approved**.
- Dashboards refresh dimension metrics, exceptions, and owners.
- Reprocessing/compensation paths exist for late corrections.

## 10. Handling Boundaries With Late Arrivals and Mutable Sources

### 10.1. Event Time Is Not the Source Cursor

E110 has `event_at=08:45` but commit seq 110, so it must be processed in B2. An event-time watermark used to decide "Dec 09 is sufficiently complete" is a **finality management tool**, not a substitute for a commit-order cursor.

### 10.2. Late Events Entering Historical Cohorts

When E110 arrives, an 08:00–09:00 event-time report may require **restatement**. Systems should retain:

- Numbers as originally published (*as-was-known*).
- Source position at publication time.
- Late event/correction ID and `event_at`.
- Updated figures (*restated*).
- Affected downstream consumers/artifacts.
- Time-to-restatement and late arrival rate.

Never silently overwrite a report already used for decisions without versioning.

### 10.3. Lookback Only Reduces Risk Within Limits

Without a reliable commit log, a common pattern is:

~~~sql
WHERE updated_at >= :last_success_at - INTERVAL '2 days'
  AND updated_at <  :current_cutoff
~~~

This requires a stable business key, source version, **idempotent merge**, auditing, and periodic full comparisons. It **does not guarantee zero loss** for updates backdated further than 2 days, nor does it capture hard deletes. Lookback duration must come from observed late-update distributions and business SLAs, never guesswork.

### 10.4. Partitioned Streams

Across multiple partitions, each partition must track its own offset/epoch checkpoint. During rebalances or partition reassignment, ensure checkpoints commit coherently with consumer transaction semantics. A single global "upper=112" means nothing if partition 0 and partition 1 maintain independent cursors.

### 10.5. Source Retention Gaps Cannot Self-Heal

If log retention is 7 days and the pipeline stops for 10 days, unread offsets may be purged. **Never jump the checkpoint** to the current offset and declare success. Flag `DATA_LOSS_RISK`, perform snapshot/reconciliation/backfill with full audit evidence, and block publication as required.

## 11. Distinguishing Bad Data from Execution System Errors

| Scenario | Cursor Decision | Publication Decision |
|---|---|---|
| E111 `amount_raw="oops"` | Can advance if quarantine and audit are **durable** per contract | Finance may HOLD |
| Reference service timeout | **Do not** advance without valid evidence/disposition | HOLD/ERROR_EVALUATING |
| Mid-scan source timeout | Roll back and retry **same range** | Do not publish batch |
| Source count mismatches manifest | Roll back / HOLD | Do not publish |
| Checkpoint ≠ planned lower | Block and investigate | Do not publish |
| Wrong revision | Block or durable HOLD per policy; no blind overwrite | HOLD |
| Identical batch retry | No-op after verifying batch COMMITTED | Emit no new side effects |
| New source correction at new offset | Process under new cursor and correction contract | Restate once evidence is sufficient |
| Log retention gap | Never silently skip gap | HOLD and run snapshot/backfill |
| Very old event time, new commit | Still read by commit offset | May restate event-time cohort |

**Critical distinction:** An **ingestion checkpoint** may advance past a format-invalid record placed in durable quarantine while the **publication gate** still blocks settlement data. Never convert `QUARANTINED` into `APPLIED` to balance counts or hide errors.

## 12. Batch Storage Model

At minimum, a system needs:

| Dataset / Table | Grain and Key | Role |
|---|---|---|
| Source CDC log | `(stream, commit position)`, event ID | Immutable origin |
| Expected batch manifest | `batch_id` + `source_snapshot_id` | Scope, expected count, checksums |
| Batch plan | `batch_id`, lower/upper, rule version | Locked contract |
| Checkpoint | `stream/partition` | Durably persisted boundary |
| Processed-event ledger | `source_event_id` / commit position | Idempotency and evidence |
| Quarantine | `source_event_id` + rule version | Holds errors and owners |
| Current-state target | business `order_id` | Latest applied state |
| Batch result | `batch_id` | Source/applied/held counts, status, commit time |
| Publication registry | data product + snapshot/version | Gates and consumer contract |
| Correction ledger | source correction event/version | Recompute and restatement |

Never rely solely on `orders_target` and a `last_watermark.txt` file. Without a ledger and batch result table, you cannot trace what was read, rejected, or missed.

## 13. PostgreSQL: Building the Source Log and Reference Evidence

The following statements use **PostgreSQL** and `TEMP TABLE` within one session. They provide **simulated data** with commit cursors ordered as confirmed; never synthesize a source cursor via `ROW_NUMBER()` over mutable production tables.

### 13.1. Immutable Event Log Table

~~~sql
CREATE TEMP TABLE dq_inc_source (
    source_commit_seq BIGINT PRIMARY KEY,
    source_event_id TEXT NOT NULL UNIQUE,
    order_id TEXT NOT NULL,
    revision INTEGER NOT NULL CHECK (revision > 0),
    operation TEXT NOT NULL CHECK (
        operation IN ('UPSERT','DELETE')
    ),
    amount_raw TEXT,
    event_at TIMESTAMPTZ NOT NULL,
    source_committed_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_inc_source VALUES
 (101,'E101','O001',1,'UPSERT','100000',
  '2026-12-09 09:01+00','2026-12-09 10:00:01+00'),
 (102,'E102','O002',1,'UPSERT','200000',
  '2026-12-09 09:02+00','2026-12-09 10:00:02+00'),
 (103,'E103','O003',1,'UPSERT','300000',
  '2026-12-09 09:03+00','2026-12-09 10:00:03+00'),
 (104,'E104','O004',1,'UPSERT','400000',
  '2026-12-09 09:04+00','2026-12-09 10:00:04+00'),
 (105,'E105','O005',1,'UPSERT','500000',
  '2026-12-09 09:05+00','2026-12-09 10:00:05+00'),
 (106,'E106','O006',1,'UPSERT','600000',
  '2026-12-09 09:06+00','2026-12-09 10:00:06+00'),
 (107,'E107','O003',2,'UPSERT','330000',
  '2026-12-09 09:10+00','2026-12-09 10:00:07+00'),
 (108,'E108','O007',1,'UPSERT','700000',
  '2026-12-09 09:07+00','2026-12-09 10:00:08+00'),
 (109,'E109','O002',2,'DELETE',NULL,
  '2026-12-09 09:14+00','2026-12-09 10:00:09+00'),
 (110,'E110','O008',1,'UPSERT','800000',
  '2026-12-09 08:45+00','2026-12-09 10:00:10+00'),
 (111,'E111','O009',1,'UPSERT','oops',
  '2026-12-09 09:18+00','2026-12-09 10:00:11+00'),
 (112,'E112','O010',1,'UPSERT','1000000',
  '2026-12-09 09:19+00','2026-12-09 10:00:12+00');
~~~

Timestamps are in UTC. `event_at` reflects business time; `source_committed_at` provides diagnostic timing, while the **ingestion cursor** is `source_commit_seq`. With real sources, verify the **commit-order/visibility** guarantee provided by the source rather than assuming it from a `BIGINT` column type.

### 13.2. Independent Reference Snapshot

To demonstrate accuracy, this lesson assumes a trusted, versioned reference snapshot independent of the raw source. Never generate expected values from the raw source under inspection and then claim 100% accuracy.

~~~sql
CREATE TEMP TABLE dq_inc_reference (
    order_id TEXT NOT NULL,
    revision INTEGER NOT NULL,
    operation TEXT NOT NULL,
    expected_amount_vnd NUMERIC(18,0),
    PRIMARY KEY (order_id,revision),
    CHECK (operation IN ('UPSERT','DELETE')),
    CHECK (
      (operation='DELETE' AND expected_amount_vnd IS NULL)
      OR
      (operation='UPSERT'
        AND expected_amount_vnd IS NOT NULL
        AND expected_amount_vnd > 0)
    )
);

INSERT INTO dq_inc_reference VALUES
 ('O001',1,'UPSERT',100000),
 ('O002',1,'UPSERT',200000),
 ('O003',1,'UPSERT',300000),
 ('O004',1,'UPSERT',400000),
 ('O005',1,'UPSERT',500000),
 ('O006',1,'UPSERT',600000),
 ('O003',2,'UPSERT',330000),
 ('O007',1,'UPSERT',700000),
 ('O002',2,'DELETE',NULL),
 ('O008',1,'UPSERT',800000),
 ('O009',1,'UPSERT',900000),
 ('O010',1,'UPSERT',1000000);
~~~

E111 carries raw amount `"oops"`, even though the reference says O009 rev1 expects 900000 VND. Processing **never overwrites raw data with the reference value**; it quarantines the event for source verification.

### 13.3. Plan Two Batches Before Processing

~~~sql
CREATE TEMP TABLE dq_inc_batch_plan (
    batch_id TEXT PRIMARY KEY,
    lower_exclusive BIGINT NOT NULL,
    upper_inclusive BIGINT NOT NULL,
    expected_count INTEGER NOT NULL CHECK (
        expected_count >= 0
    ),
    source_snapshot_id TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    CHECK (upper_inclusive > lower_exclusive)
);

INSERT INTO dq_inc_batch_plan VALUES
 ('B1',100,106,6,'orders-demo-v1','v1'),
 ('B2',106,112,6,'orders-demo-v1','v1');
~~~

In production, these rows come from a **verified manifest** rather than counting raw staging and "reconciling" it against itself. Checking `COUNT(*) = expected_count` is necessary but **insufficient** if both sides miss an event; a manifest should include log position, identity/transaction boundaries, checksums, and snapshot evidence.

### 13.4. Test Both Boundary Predicates

~~~sql
SELECT
    p.batch_id,
    p.lower_exclusive,
    p.upper_inclusive,
    p.expected_count,
    COUNT(s.source_event_id) AS actual_source_count,
    MIN(s.source_commit_seq) AS min_commit_seq,
    MAX(s.source_commit_seq) AS max_commit_seq
FROM dq_inc_batch_plan AS p
LEFT JOIN dq_inc_source AS s
  ON s.source_commit_seq > p.lower_exclusive
 AND s.source_commit_seq <= p.upper_inclusive
GROUP BY
    p.batch_id,p.lower_exclusive,
    p.upper_inclusive,p.expected_count
ORDER BY p.lower_exclusive;
~~~

Result:

~~~text
B1  100 106  6  6  101 106
B2  106 112  6  6  107 112
~~~

Using `BETWEEN 106 AND 112` for B2 would return **7** rows (double-counting boundary event E106) instead of 6. Timestamp cursors must account for ties; never assume at most one change per second.

## 14. PostgreSQL: Checkpoint, Audit, Quarantine, and Target Tables

### 14.1. Durable State for the Example

~~~sql
CREATE TEMP TABLE dq_inc_checkpoint (
    stream_id TEXT PRIMARY KEY,
    committed_seq BIGINT NOT NULL
);
INSERT INTO dq_inc_checkpoint VALUES ('ORDERS',100);

CREATE TEMP TABLE dq_inc_processed_event (
    source_event_id TEXT PRIMARY KEY,
    source_commit_seq BIGINT NOT NULL UNIQUE,
    batch_id TEXT NOT NULL,
    disposition TEXT NOT NULL CHECK (
        disposition IN ('APPLIED','QUARANTINED')
    ),
    reason_code TEXT
);

CREATE TEMP TABLE dq_inc_quarantine (
    source_event_id TEXT PRIMARY KEY,
    source_commit_seq BIGINT NOT NULL,
    batch_id TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    FOREIGN KEY (source_event_id)
      REFERENCES dq_inc_processed_event(source_event_id)
);

CREATE TEMP TABLE dq_inc_state (
    order_id TEXT PRIMARY KEY,
    revision INTEGER NOT NULL,
    is_deleted BOOLEAN NOT NULL,
    amount_vnd NUMERIC(18,0),
    last_source_event_id TEXT NOT NULL,
    last_source_commit_seq BIGINT NOT NULL,
    CHECK (
      (is_deleted AND amount_vnd IS NULL)
      OR
      (NOT is_deleted
        AND amount_vnd IS NOT NULL
        AND amount_vnd > 0)
    )
);

CREATE TEMP TABLE dq_inc_batch_result (
    batch_id TEXT PRIMARY KEY,
    lower_exclusive BIGINT NOT NULL,
    upper_inclusive BIGINT NOT NULL,
    source_count INTEGER NOT NULL,
    applied_count INTEGER NOT NULL,
    quarantined_count INTEGER NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('COMMITTED')
    ),
    CHECK (
        source_count = applied_count + quarantined_count
    )
);
~~~

**Key detail:** `dq_inc_state` retains a **tombstone** for O002 after DELETE (`is_deleted = TRUE`, `revision = 2`, `amount_vnd = NULL`). Active published views filter `NOT is_deleted`. Why not physically delete the row? A later valid change could arrive as revision 3; erasing revision history could cause the system to treat revision 3 as an initial version or fail continuity checks.

Both `dq_inc_processed_event` and `dq_inc_quarantine` retain the source event ID. A quarantined event stays accounted for in **completeness reconciliation**, even though it is excluded from target mutations.

### 14.2. Production Transactions Involve More Than These Tables

Temporary tables illustrate **single-session** logic. Production requires proper transaction isolation, source visibility proofs, stream/partition row or advisory locks, source commit protocols, write permissions, crash recovery, retention policies, and outboxes. Never treat `TEMP TABLE` as durable storage.

## 15. PostgreSQL: Atomically Processing and Committing Two Batches

The `DO` block below executes **both batches** inside one illustrative statement/transaction so it can be copy-pasted in a single session. It produces two batch result rows and two logical checkpoint advancements. **In production, run each batch in its own transaction** with checkpoint locking and retry policies so a failure in a later batch never rolls back an already committed one.

### 15.1. Execution Flow

~~~sql
DO $process_batches$
DECLARE
    b RECORD;
    e RECORD;
    r RECORD;
    v_checkpoint BIGINT;
    v_source_count INTEGER;
    v_applied INTEGER;
    v_quarantined INTEGER;
    v_amount NUMERIC(18,0);
    v_reason TEXT;
    v_previous_revision INTEGER;
BEGIN
    FOR b IN
        SELECT * FROM dq_inc_batch_plan
        ORDER BY lower_exclusive
    LOOP
        -- Already COMMITTED batch: retry is an audited NO-OP.
        IF EXISTS (
            SELECT 1
            FROM dq_inc_batch_result AS done
            WHERE done.batch_id=b.batch_id
              AND done.status='COMMITTED'
              AND done.lower_exclusive=b.lower_exclusive
              AND done.upper_inclusive=b.upper_inclusive
              AND done.source_count=b.expected_count
              AND done.source_snapshot_id=b.source_snapshot_id
              AND done.rule_version=b.rule_version
        ) THEN
            SELECT committed_seq INTO v_checkpoint
            FROM dq_inc_checkpoint
            WHERE stream_id='ORDERS';

            IF v_checkpoint < b.upper_inclusive THEN
                RAISE EXCEPTION
                    'Committed batch % ahead of checkpoint %',
                    b.batch_id,v_checkpoint;
            END IF;
            CONTINUE;
        END IF;

        SELECT committed_seq INTO v_checkpoint
        FROM dq_inc_checkpoint
        WHERE stream_id='ORDERS';

        IF NOT FOUND OR
           v_checkpoint <> b.lower_exclusive THEN
            RAISE EXCEPTION
                'Checkpoint mismatch for batch %: actual %, planned %',
                b.batch_id,v_checkpoint,b.lower_exclusive;
        END IF;

        SELECT COUNT(*) INTO v_source_count
        FROM dq_inc_source AS s
        WHERE s.source_commit_seq > b.lower_exclusive
          AND s.source_commit_seq <= b.upper_inclusive;

        IF v_source_count <> b.expected_count THEN
            RAISE EXCEPTION
                'Source count mismatch for batch %: got %, expected %',
                b.batch_id,v_source_count,b.expected_count;
        END IF;

        v_applied := 0;
        v_quarantined := 0;

        FOR e IN
            SELECT *
            FROM dq_inc_source AS s
            WHERE s.source_commit_seq > b.lower_exclusive
              AND s.source_commit_seq <= b.upper_inclusive
            ORDER BY s.source_commit_seq
        LOOP
            -- Duplicate of an event processed in another range is anomalous.
            IF EXISTS (
                SELECT 1
                FROM dq_inc_processed_event AS p
                WHERE p.source_event_id=e.source_event_id
                   OR p.source_commit_seq=e.source_commit_seq
            ) THEN
                RAISE EXCEPTION
                    'Duplicate committed source event %',
                    e.source_event_id;
            END IF;

            v_amount := NULL;
            v_reason := NULL;

            IF e.order_id !~ '^O[0-9]{3}$' THEN
                v_reason := 'INVALID_ORDER_ID';
            ELSIF e.operation='UPSERT' THEN
                IF e.amount_raw IS NULL
                   OR e.amount_raw !~ '^[0-9]{1,12}$' THEN
                    v_reason := 'INVALID_AMOUNT_FORMAT';
                ELSE
                    v_amount := e.amount_raw::numeric(18,0);
                    IF v_amount <= 0 THEN
                        v_reason := 'NON_POSITIVE_AMOUNT';
                    END IF;
                END IF;
            ELSIF e.operation='DELETE' THEN
                IF e.amount_raw IS NOT NULL THEN
                    v_reason := 'DELETE_HAS_AMOUNT';
                END IF;
            ELSE
                v_reason := 'UNKNOWN_OPERATION';
            END IF;

            -- Reference snapshot is assumed FINAL/readable.
            IF v_reason IS NULL THEN
                SELECT * INTO r
                FROM dq_inc_reference AS ref
                WHERE ref.order_id=e.order_id
                  AND ref.revision=e.revision;

                IF NOT FOUND THEN
                    v_reason := 'REFERENCE_NOT_FOUND';
                ELSIF r.operation <> e.operation THEN
                    v_reason := 'OPERATION_MISMATCH';
                ELSIF e.operation='UPSERT'
                  AND v_amount IS DISTINCT FROM
                      r.expected_amount_vnd THEN
                    v_reason := 'AMOUNT_REFERENCE_MISMATCH';
                ELSIF e.operation='DELETE'
                  AND r.expected_amount_vnd IS NOT NULL THEN
                    v_reason := 'INVALID_DELETE_REFERENCE';
                END IF;
            END IF;

            -- Version gap or out-of-order revision is structural and must block.
            IF v_reason IS NULL THEN
                SELECT revision INTO v_previous_revision
                FROM dq_inc_state AS st
                WHERE st.order_id=e.order_id;

                IF NOT FOUND THEN
                    v_previous_revision := 0;
                END IF;

                IF e.revision <> v_previous_revision+1 THEN
                    RAISE EXCEPTION
                        'Revision discontinuity for order %: incoming %, previous %',
                        e.order_id,e.revision,v_previous_revision;
                END IF;
            END IF;

            IF v_reason IS NULL THEN
                -- DELETE writes a tombstone to preserve revision,
                -- excluded from active target aggregations.
                INSERT INTO dq_inc_state (
                    order_id,revision,is_deleted,amount_vnd,
                    last_source_event_id,last_source_commit_seq
                ) VALUES (
                    e.order_id,
                    e.revision,
                    e.operation='DELETE',
                    v_amount,
                    e.source_event_id,
                    e.source_commit_seq
                )
                ON CONFLICT (order_id) DO UPDATE SET
                    revision=EXCLUDED.revision,
                    is_deleted=EXCLUDED.is_deleted,
                    amount_vnd=EXCLUDED.amount_vnd,
                    last_source_event_id=
                        EXCLUDED.last_source_event_id,
                    last_source_commit_seq=
                        EXCLUDED.last_source_commit_seq;

                INSERT INTO dq_inc_processed_event VALUES (
                    e.source_event_id,e.source_commit_seq,
                    b.batch_id,'APPLIED',NULL
                );
                v_applied := v_applied+1;
            ELSE
                INSERT INTO dq_inc_processed_event VALUES (
                    e.source_event_id,e.source_commit_seq,
                    b.batch_id,'QUARANTINED',v_reason
                );
                INSERT INTO dq_inc_quarantine VALUES (
                    e.source_event_id,e.source_commit_seq,
                    b.batch_id,v_reason
                );
                v_quarantined := v_quarantined+1;
            END IF;
        END LOOP;

        IF v_applied+v_quarantined <> v_source_count THEN
            RAISE EXCEPTION
                'Row conservation failure for %',b.batch_id;
        END IF;

        INSERT INTO dq_inc_batch_result VALUES (
            b.batch_id,
            b.lower_exclusive,
            b.upper_inclusive,
            v_source_count,
            v_applied,
            v_quarantined,
            b.source_snapshot_id,
            b.rule_version,
            'COMMITTED'
        );

        UPDATE dq_inc_checkpoint
        SET committed_seq=b.upper_inclusive
        WHERE stream_id='ORDERS'
          AND committed_seq=b.lower_exclusive;

        IF NOT FOUND THEN
            RAISE EXCEPTION
                'Checkpoint compare-and-set failed for %',
                b.batch_id;
        END IF;
    END LOOP;
END
$process_batches$;
~~~

### 15.2. Why This SQL Avoids Common Pitfalls

- **Exact bounds:** `s.source_commit_seq > lower AND <= upper`.
- **Locked upper bound:** reads only events belonging to the plan.
- **Count/manifest:** mismatches abort before applying, leaving the checkpoint untouched via rollback.
- **Parser:** regex validates amount before `::numeric`; E111 cannot crash the entire statement.
- **Reference:** well-formed amounts are still reconciled; E111 is never auto-filled with 900000.
- **Revisions:** O003 revision 2 applies only after revision 1; O002 DELETE rev2 also requires rev1.
- **Tombstones:** retains O002's revision while excluding it from active orders.
- **Event ledger:** prevents re-applying a source event or position upon resuming from checkpoint.
- **Quarantine:** E111 is logged as QUARANTINED rather than disappearing from row accounting.
- **Compare-and-set checkpoint:** advances strictly from exact `lower` to `upper`.
- **Batch result:** records source/applied/quarantined counts and `COMMITTED` status.
- **Transaction:** target, ledger, quarantine, result, and checkpoint all succeed or roll back together.

**Intentional limitations:** The demo runs sequentially in one session without showing `SELECT ... FOR UPDATE` on the checkpoint; production needs transaction locking per stream/partition. Since the `DO` block runs as a single statement, both B1 and B2 execute inside one database transaction; if B2 fails, B1 also rolls back in this script. For physically independent commits, invoke one transaction/worker execution **per batch** rather than issuing `COMMIT` inside a loop and assuming crash safety.

### 15.3. Never Treat a Source Outage as Invalid Data

A source scan timeout, untrusted manifest, or unavailable reference service must **never** be recorded as business reason `REFERENCE_NOT_FOUND` followed by advancing the checkpoint. Distinguish:

~~~text
SOURCE_READ_ERROR             -> abort/retry same batch
REFERENCE_SERVICE_UNAVAILABLE -> abort/hold same batch
REFERENCE_SNAPSHOT_FINAL_NO_KEY -> quarantine by policy
INVALID_AMOUNT_FORMAT         -> durable quarantine allowed
REVISION_DISCONTINUITY        -> abort/hold structural integrity
~~~

This example assumes the reference table is a **verified complete snapshot within scope**; production requires metadata proving that assumption.

## 16. PostgreSQL: Verifying Outcomes, Boundaries, and Replay

### 16.1. Inspect Checkpoints and Per-Batch Results

~~~sql
SELECT * FROM dq_inc_checkpoint;

SELECT
    batch_id,
    lower_exclusive,
    upper_inclusive,
    source_count,
    applied_count,
    quarantined_count,
    source_snapshot_id,
    rule_version,
    status
FROM dq_inc_batch_result
ORDER BY lower_exclusive;
~~~

Expected:

~~~text
ORDERS checkpoint=112

B1  100 106 source=6 applied=6 quarantined=0 COMMITTED
B2  106 112 source=6 applied=5 quarantined=1 COMMITTED
~~~

### 16.2. Event Ledger Totals

~~~sql
SELECT
    COUNT(*) AS total_processed,
    COUNT(*) FILTER (
        WHERE disposition='APPLIED'
    ) AS applied,
    COUNT(*) FILTER (
        WHERE disposition='QUARANTINED'
    ) AS quarantined,
    COUNT(DISTINCT source_event_id) AS distinct_events,
    COUNT(DISTINCT source_commit_seq) AS distinct_positions
FROM dq_inc_processed_event;
~~~

Result:

~~~text
total_processed    = 12
applied            = 11
quarantined        = 1
distinct_events    = 12
distinct_positions = 12
~~~

Never compare `COUNT(target) = COUNT(source)` for CDC because of UPDATEs, DELETEs, and quarantine.

### 16.3. Verify Durable Quarantine

~~~sql
SELECT
    q.batch_id,
    q.source_event_id,
    q.source_commit_seq,
    q.reason_code,
    s.order_id,
    s.amount_raw
FROM dq_inc_quarantine AS q
JOIN dq_inc_source AS s
  ON s.source_event_id=q.source_event_id
ORDER BY q.source_commit_seq;
~~~

Returns only:

~~~text
B2 E111 111 INVALID_AMOUNT_FORMAT O009 oops
~~~

This record **was read and persisted**, yet O009 does not exist in the active target. That illustrates the difference between **ingestion completeness** and **business data readiness**.

### 16.4. Inspect Active State and Tombstones

~~~sql
SELECT
    order_id,
    revision,
    amount_vnd,
    last_source_event_id
FROM dq_inc_state
WHERE NOT is_deleted
ORDER BY order_id;

SELECT
    COUNT(*) FILTER (
      WHERE NOT is_deleted
    ) AS active_orders,
    COUNT(*) FILTER (
      WHERE is_deleted
    ) AS tombstone_orders,
    SUM(amount_vnd) FILTER (
      WHERE NOT is_deleted
    ) AS active_amount_vnd
FROM dq_inc_state;
~~~

Result: **8 active orders**, **1 tombstone (O002)**, **4,430,000 VND**. Since the state table stores tombstones, its physical row count is 9; **never** report that the target holds 9 active orders.

### 16.5. Boundary Proof for seq 106 and seq 107

~~~sql
SELECT
    source_commit_seq,
    source_event_id,
    CASE
      WHEN source_commit_seq > 100
       AND source_commit_seq <= 106 THEN 'B1'
      WHEN source_commit_seq > 106
       AND source_commit_seq <= 112 THEN 'B2'
      ELSE 'OUTSIDE'
    END AS batch_membership
FROM dq_inc_source
WHERE source_commit_seq IN (106,107)
ORDER BY source_commit_seq;
~~~

Expected: E106 in **B1**, E107 in **B2**. Using `BETWEEN 106 AND 112` in B2 would repeat E106.

### 16.6. Count Events With Old Event Time Committed in B2

~~~sql
SELECT
    source_event_id,
    event_at,
    source_commit_seq
FROM dq_inc_source
WHERE source_commit_seq > 106
  AND source_commit_seq <= 112
  AND event_at < '2026-12-09 09:00+00'
ORDER BY source_commit_seq;
~~~

Returns **E110** (08:45), belonging to B2. Filtering a committed change log by `event_at > last_event_time` would drop it.

### 16.7. Verify Before and After Replaying Batches

Re-run the **exact same `DO $process_batches$...$process_batches$;` block** from Section 15.1 in the same session after B1+B2 are COMMITTED. Both batches must hit the `CONTINUE` branch.

After the second run:

~~~sql
SELECT COUNT(*) AS ledger_rows
FROM dq_inc_processed_event;

SELECT COUNT(*) AS quarantine_rows
FROM dq_inc_quarantine;

SELECT COUNT(*) AS result_rows
FROM dq_inc_batch_result;

SELECT committed_seq
FROM dq_inc_checkpoint
WHERE stream_id='ORDERS';
~~~

Unchanged:

~~~text
ledger_rows=12
quarantine_rows=1
result_rows=2
committed_seq=112
~~~

Active target remains 8 orders totaling 4,430,000 VND. **Do not** cite this as proof of external exactly-once side effects outside the database, as this script triggers no external systems.

### 16.8. Cross-Layer Coverage Check

~~~sql
SELECT
    (
      SELECT COUNT(*) FROM dq_inc_source
      WHERE source_commit_seq>100
        AND source_commit_seq<=112
    ) AS bounded_source_count,
    (
      SELECT COUNT(*) FROM dq_inc_processed_event
    ) AS disposition_count,
    (
      SELECT COUNT(*) FROM dq_inc_quarantine
    ) AS durable_quarantine_count,
    (
      SELECT SUM(source_count)
      FROM dq_inc_batch_result
    ) AS declared_processed_count;
~~~

Expected: **12 / 12 / 1 / 12**. These four figures agree meaningfully only because the grain and source range were explicitly declared. To prove the source itself is complete, production still needs an independent source/manifest check, transaction visibility proof, and retention verification.

## 17. Impact When Invalid Data Appears at a Boundary

### 17.1. E111 Was Read but Not Applied

E111 sits at commit seq 111 with amount `oops`. Batch B2 **must not omit E111 from the ledger** just because its amount cannot be parsed; doing so leaves `source_count = 6` with only 5 dispositioned events.

Policy options:

- **Ingestion advance with durable quarantine:** write E111 to the exception store, record QUARANTINED, advance checkpoint; an owner resolves it via a documented revalidation path.
- **Batch-level hold:** if a CDE error must halt the whole batch, roll back or record HOLD **without** advancing the consumption checkpoint, depending on architecture. Prevent duplicate side effects on retry.
- **Separate publication gate:** advance the checkpoint while withholding Finance snapshot approval until critical exceptions are resolved.

The SQL example uses the first option paired with use-case-level publication blocking, **without claiming it fits every system**.

### 17.2. Never Auto-Fix E111 Using the Reference

The reference lists O009 rev1 amount as 900000. Still, raw `oops` is **`INVALID_AMOUNT_FORMAT`**; substituting 900000 alters the source event without producer confirmation. Instead, request a source correction carrying a new source ID/version—or explicit approval with lineage—without fabricating the original record.

### 17.3. When a Correction Arrives at Commit seq 113

Suppose the source emits a proper correction after B2 closes:

~~~text
source_commit_seq = 113
source_event_id = E113
order_id = O009
revision = 1
operation = UPSERT
amount_raw = 900000
references = approved corrected source event
~~~

If the rule version and source contract permit correcting an unapplied event, it belongs to the **next batch `(112,113]`**. Link E113 to E111 via `corrects_event_id` or an evidence ID, update E111's exception lifecycle, and apply it to state. Never "splice E111 retroactively into B2" without restatement and audit.

### 17.4. Distinguish Updating State From Restating Published Reports

If B2's target fed an internal report before E113 arrived, identify which consumers require a restated snapshot. For financial reports, keep the gate on HOLD until evidence is approved; an ingestion checkpoint at 112 does not unlock publication.

## 18. Do Not Interpret Target Row Count as Completeness

Across B1 and B2:

- 6 source events → 6 active target rows.
- B2 also has 6 source events → **8** active target rows, not 12.
- One B2 UPDATE does not raise target count.
- One B2 DELETE lowers target count.
- One B2 invalid event goes to quarantine.
- Three B2 new orders increase target count.
- Revisions and tombstones remain in state but are excluded from active counts.

Verification formula for active rows in the example:

\[
6\ (\text{active after B1})
+3\ (\text{new active O007,O008,O010})
-1\ (\text{deleted O002})
=8.
\]

In production, target count reconciliation requires:

1. A state transition table for every applied event.
2. Business keys and revisions after each event.
3. Explicit definitions of tombstones and corrections.
4. Authoritative vs materialized snapshot filters.
5. A source-wide expected universe or independent reconciliation.

`source_changes` and `current_active_orders` are **at different grains**; never force them to match.

## 19. Java 17: Simulating Checkpoints, Revisions, and Safe Retries

The Java 17 program uses the **exact same 12 source events** and two batches as the PostgreSQL section. It tracks event IDs, revisions, tombstones, quarantine, and checkpoints while asserting the golden totals. Copying `Map` snapshots prior to batch application simulates rollback upon validation failure.

**Limitation:** in-memory operations are **not** durable across JVM crashes and do not constitute ACID transactions in a real system. Production requires durable state stores, locking, transactions, outboxes, and source manifests.

### 19.1. Complete Java 17 Program

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public final class IncrementalBoundaryExample {
    enum Op { UPSERT, DELETE }

    record Event(
        long seq, String id, String orderId, int rev,
        Op op, String amountRaw,
        Instant eventTime, Instant commitTime
    ) {}

    record Ref(Op op, Long amount) {}

    record Batch(
        String id, long lower, long upper, int expectedCount
    ) {}

    record Row(
        int rev, boolean deleted, Long amount,
        String sourceEventId, long sourceSeq
    ) {}

    record BatchResult(
        String id, long lower, long upper,
        int sourceCount, int applied, int quarantine
    ) {}

    static Instant time(String hhmmss) {
        return Instant.parse(
            "2026-12-09T" + hhmmss + "Z"
        );
    }

    static Event e(
        long seq, String id, String order,
        int rev, Op op, String amount,
        String eventTime, String commitTime
    ) {
        return new Event(
            seq,id,order,rev,op,amount,
            time(eventTime),time(commitTime)
        );
    }

    static List<Event> source() {
        return List.of(
            e(101,"E101","O001",1,Op.UPSERT,"100000",
                "09:01:00","10:00:01"),
            e(102,"E102","O002",1,Op.UPSERT,"200000",
                "09:02:00","10:00:02"),
            e(103,"E103","O003",1,Op.UPSERT,"300000",
                "09:03:00","10:00:03"),
            e(104,"E104","O004",1,Op.UPSERT,"400000",
                "09:04:00","10:00:04"),
            e(105,"E105","O005",1,Op.UPSERT,"500000",
                "09:05:00","10:00:05"),
            e(106,"E106","O006",1,Op.UPSERT,"600000",
                "09:06:00","10:00:06"),
            e(107,"E107","O003",2,Op.UPSERT,"330000",
                "09:10:00","10:00:07"),
            e(108,"E108","O007",1,Op.UPSERT,"700000",
                "09:07:00","10:00:08"),
            e(109,"E109","O002",2,Op.DELETE,null,
                "09:14:00","10:00:09"),
            e(110,"E110","O008",1,Op.UPSERT,"800000",
                "08:45:00","10:00:10"),
            e(111,"E111","O009",1,Op.UPSERT,"oops",
                "09:18:00","10:00:11"),
            e(112,"E112","O010",1,Op.UPSERT,"1000000",
                "09:19:00","10:00:12")
        );
    }

    static Map<String,Ref> reference() {
        Map<String,Ref> r = new HashMap<>();
        r.put("O001#1",new Ref(Op.UPSERT,100000L));
        r.put("O002#1",new Ref(Op.UPSERT,200000L));
        r.put("O003#1",new Ref(Op.UPSERT,300000L));
        r.put("O004#1",new Ref(Op.UPSERT,400000L));
        r.put("O005#1",new Ref(Op.UPSERT,500000L));
        r.put("O006#1",new Ref(Op.UPSERT,600000L));
        r.put("O003#2",new Ref(Op.UPSERT,330000L));
        r.put("O007#1",new Ref(Op.UPSERT,700000L));
        r.put("O002#2",new Ref(Op.DELETE,null));
        r.put("O008#1",new Ref(Op.UPSERT,800000L));
        r.put("O009#1",new Ref(Op.UPSERT,900000L));
        r.put("O010#1",new Ref(Op.UPSERT,1000000L));
        return Map.copyOf(r);
    }

    static String reason(Event e, Map<String,Ref> refs) {
        if (e.id() == null || e.id().isBlank()) {
            return "INVALID_EVENT_ID";
        }
        if (e.orderId() == null
            || !e.orderId().matches("O[0-9]{3}")) {
            return "INVALID_ORDER_ID";
        }
        if (e.rev() < 1 || e.op() == null) {
            return "INVALID_REVISION_OR_OPERATION";
        }

        Long amount = null;
        if (e.op() == Op.UPSERT) {
            if (e.amountRaw() == null
                || !e.amountRaw().matches("[0-9]{1,12}")) {
                return "INVALID_AMOUNT_FORMAT";
            }
            amount = Long.valueOf(e.amountRaw());
            if (amount <= 0) return "NON_POSITIVE_AMOUNT";
        } else if (e.amountRaw() != null) {
            return "DELETE_HAS_AMOUNT";
        }

        Ref ref = refs.get(
            e.orderId() + "#" + e.rev());
        if (ref == null) {
            return "REFERENCE_NOT_FOUND";
        }
        if (ref.op() != e.op()) {
            return "OPERATION_MISMATCH";
        }
        if (e.op() == Op.UPSERT
            && !amount.equals(ref.amount())) {
            return "AMOUNT_REFERENCE_MISMATCH";
        }
        if (e.op() == Op.DELETE
            && ref.amount() != null) {
            return "INVALID_DELETE_REFERENCE";
        }
        return null;
    }

    static final class Engine {
        long checkpoint = 100;
        Map<String,Row> state = new LinkedHashMap<>();
        Map<String,String> processed = new LinkedHashMap<>();
        Map<String,String> quarantine = new LinkedHashMap<>();
        Map<String,BatchResult> completed =
            new LinkedHashMap<>();

        void apply(
            Batch b, List<Event> source, Map<String,Ref> refs
        ) {
            BatchResult prior = completed.get(b.id());
            if (prior != null) {
                if (prior.lower() != b.lower()
                    || prior.upper() != b.upper()
                    || prior.sourceCount() != b.expectedCount()
                    || checkpoint < b.upper()) {
                    throw new IllegalStateException(
                        "Committed batch contract conflict");
                }
                System.out.println(
                    b.id() + " ALREADY_COMMITTED NO_OP");
                return;
            }
            if (checkpoint != b.lower()) {
                throw new IllegalStateException(
                    "Checkpoint mismatch");
            }

            List<Event> range = source.stream()
                .filter(x -> x.seq() > b.lower()
                    && x.seq() <= b.upper())
                .sorted(Comparator.comparingLong(Event::seq))
                .toList();

            if (range.size() != b.expectedCount()) {
                throw new IllegalStateException(
                    "Source/manifest count mismatch");
            }

            Map<String,Row> nextState =
                new LinkedHashMap<>(state);
            Map<String,String> nextProcessed =
                new LinkedHashMap<>(processed);
            Map<String,String> nextQuarantine =
                new LinkedHashMap<>(quarantine);
            Map<String,BatchResult> nextCompleted =
                new LinkedHashMap<>(completed);
            Set<Long> seenSeq = new HashSet<>();
            Set<String> seenId = new HashSet<>();
            int applied = 0;
            int held = 0;

            for (Event ev : range) {
                if (!seenSeq.add(ev.seq())
                    || !seenId.add(ev.id())
                    || nextProcessed.containsKey(ev.id())) {
                    throw new IllegalStateException(
                        "Duplicate source event");
                }
                String problem = reason(ev,refs);
                if (problem != null) {
                    nextProcessed.put(ev.id(),"QUARANTINED");
                    nextQuarantine.put(ev.id(),problem);
                    held++;
                    continue;
                }

                Row old = nextState.get(ev.orderId());
                int priorRev = old == null ? 0 : old.rev();
                if (ev.rev() != priorRev+1) {
                    throw new IllegalStateException(
                        "Revision discontinuity: "
                        + ev.orderId());
                }
                boolean deleted = ev.op() == Op.DELETE;
                Long amount = deleted
                    ? null : Long.valueOf(ev.amountRaw());

                nextState.put(ev.orderId(),
                    new Row(
                        ev.rev(),deleted,amount,
                        ev.id(),ev.seq()));
                nextProcessed.put(ev.id(),"APPLIED");
                applied++;
            }

            if (applied+held != range.size()) {
                throw new IllegalStateException(
                    "Row conservation failure");
            }

            nextCompleted.put(b.id(),
                new BatchResult(
                    b.id(),b.lower(),b.upper(),
                    range.size(),applied,held));

            // Commit in memory only, not crash-safe ACID.
            state = nextState;
            processed = nextProcessed;
            quarantine = nextQuarantine;
            completed = nextCompleted;
            checkpoint = b.upper();

            System.out.printf(
                Locale.ROOT,
                "%s source=%d applied=%d held=%d"
                + " checkpoint=%d active=%d sum=%d%n",
                b.id(),range.size(),applied,held,
                checkpoint,activeCount(),activeAmount());
        }

        int activeCount() {
            return (int) state.values().stream()
                .filter(x -> !x.deleted()).count();
        }

        int tombstoneCount() {
            return (int) state.values().stream()
                .filter(Row::deleted).count();
        }

        long activeAmount() {
            return state.values().stream()
                .filter(x -> !x.deleted())
                .mapToLong(x -> x.amount())
                .reduce(0L,Math::addExact);
        }

        void verifyFinal() {
            if (checkpoint != 112
                || completed.size() != 2
                || processed.size() != 12
                || quarantine.size() != 1
                || !"INVALID_AMOUNT_FORMAT".equals(
                    quarantine.get("E111"))
                || activeCount() != 8
                || tombstoneCount() != 1
                || activeAmount() != 4430000L) {
                throw new IllegalStateException(
                    "Golden final state mismatch");
            }
            Row deleted = state.get("O002");
            Row revised = state.get("O003");
            if (deleted == null || !deleted.deleted()
                || deleted.rev() != 2
                || revised == null || revised.deleted()
                || revised.rev() != 2
                || revised.amount() != 330000L
                || state.containsKey("O009")) {
                throw new IllegalStateException(
                    "Invalid revision, tombstone or quarantine");
            }
        }

        String fingerprint() {
            return checkpoint + ":" + state.toString()
                + ":" + processed.toString()
                + ":" + quarantine.toString()
                + ":" + completed.toString();
        }
    }

    public static void main(String[] args) {
        List<Event> log = source();
        Map<String,Ref> refs = reference();

        Set<Long> positions = new HashSet<>();
        Set<String> ids = new HashSet<>();
        for (Event x : log) {
            if (!positions.add(x.seq())
                || !ids.add(x.id())) {
                throw new IllegalStateException(
                    "Source position/event collision");
            }
        }

        Batch b1 = new Batch("B1",100,106,6);
        Batch b2 = new Batch("B2",106,112,6);

        Engine engine = new Engine();
        engine.apply(b1,log,refs);
        engine.apply(b2,log,refs);
        engine.verifyFinal();

        String beforeRetry = engine.fingerprint();
        engine.apply(b1,log,refs);
        engine.apply(b2,log,refs);
        if (!beforeRetry.equals(engine.fingerprint())) {
            throw new IllegalStateException(
                "Retry changed committed state");
        }

        Event late = log.stream()
            .filter(x -> x.id().equals("E110"))
            .findFirst().orElseThrow();
        if (late.seq() != 110
            || !late.eventTime().isBefore(
                time("09:00:00"))) {
            throw new IllegalStateException(
                "Late event test changed");
        }

        System.out.println(
            "FINAL checkpoint=" + engine.checkpoint
            + " events=" + engine.processed.size()
            + " quarantine=" + engine.quarantine.size()
            + " active=" + engine.activeCount()
            + " tombstones=" + engine.tombstoneCount()
            + " sum=" + engine.activeAmount());
        System.out.println("Golden tests PASS");
    }
}
~~~

### 19.2. Expected Output

~~~text
B1 source=6 applied=6 held=0 checkpoint=106
   active=6 sum=2100000

B2 source=6 applied=5 held=1 checkpoint=112
   active=8 sum=4430000

B1 ALREADY_COMMITTED NO_OP
B2 ALREADY_COMMITTED NO_OP

FINAL checkpoint=112 events=12 quarantine=1
      active=8 tombstones=1 sum=4430000
Golden tests PASS
~~~

Output per batch may print on a single line; line wraps above are only for readability. No record for O009 exists in active state, while E111 remains recorded in quarantine.

### 19.3. Limitations to Remember

- This is a **single-process in-memory** simulation without crash survival, process-restart durability, or concurrent writer protection.
- `processed`/`quarantine` persist only for the lifetime of the JVM. Production requires database transactions, a durable idempotency ledger, and a publisher outbox.
- The source cursor is assumed commit-ordered, reliable, and immutable; production must verify those properties from the source/log rather than inferring them from a `BIGINT` column.
- Demo revisions start at 1 and increment sequentially. Mid-history snapshot bootstraps require initial states/revisions and verified CDC handoff.
- The reference is assumed FINAL. If the reference service is unavailable, HOLD/`ERROR_EVALUATING` instead of falling back to `REFERENCE_NOT_FOUND`.
- Source amounts are integer VND under 12 digits; Java uses exact `long` and `Math.addExact`. Decimal currencies, multi-currency data, or values exceeding `long` require decimal types plus currency and rounding contracts.
- No external settlement system exists here; `NO_OP` on retry **does not prove external exactly-once delivery**.

## 20. Dashboards and SLIs/SLOs for Incremental Loads

### 20.1. Why One "SUCCESS" Label Is Not Enough

A batch may be **fully recorded in the event ledger** while still holding data not yet cleared for publication. A post-run summary after two loads should display both dimensions side by side:

~~~text
DATA PRODUCT: ORDERS_CDC
SOURCE SNAPSHOT: orders-demo-v1
BOUNDARY CONVENTION: (lower,upper]

B1 (100,106]  expected=6, read=6, applied=6, held=0
B2 (106,112]  expected=6, read=6, applied=5, held=1
SOURCE EVENTS ACCOUNTED = 12/12
PERSISTED CHECKPOINT = 112
ACTIVE BUSINESS ORDERS = 8
TOMBSTONES = 1
ACTIVE AMOUNT VND = 4430000
UNRESOLVED = E111 INVALID_AMOUNT_FORMAT

INGESTION = COMMITTED
FINANCE PUBLICATION = HOLD_PENDING_BUSINESS_REVIEW
~~~

The two bottom statuses **do not contradict each other**: the ingestion cursor confirms source events have been dispositioned, while Finance approval must still satisfy hard gates and business evidence.

### 20.2. Metrics With Explicit Grain and Denominator

| SLI | Definition | Meaning |
|---|---|---|
| `batch_success_rate` | COMMITTED / eligible planned batches | Batch execution stability |
| `source_window_coverage` | `(applied + quarantined + skipped)` / expected source events | Source completeness per manifest |
| `quarantine_rate` | Quarantined / physical source events | Input anomaly rate |
| `checkpoint_mismatch_count` | Batch attempts where checkpoint differs from lower | Gap/overlap signal |
| `revision_gap_count` | Events missing sequential revision | Target consistency |
| `tombstone_apply_rate` | Processed deletes / eligible deletes | Ensures deleted state is not retained |
| `idempotent_retry_rate` | Committed batch `NO_OP` retries / legitimate retries | No duplicate side effects |
| `commit_to_ingest_p95` | P95 latency from source commit to ingestion | Pipeline lag |
| `event_to_publish_p95` | P95 latency from business event to publication | Consumer timeliness |
| `late_restatement_count` | Number of cohorts restated due to late data | Historical audit tracking |
| `quarantine_age_p95` | P95 age of open exceptions | Remediation SLA |
| `state_reconciliation_delta` | Per-key amount/row mismatch against evidence | Accuracy and consistency |

**Never use `upper - lower` as pending record count** if source offsets/LSNs are non-contiguous or denote byte positions. For multi-partition streams, report SLIs per partition before aggregating.

### 20.3. Illustrative Service Level Objectives

A data product might target: 100% of committed batches carry valid manifests, ledgers, and checkpoints; 0 batches advance checkpoints when source counts are short or dispositions lack durable writes; 0 duplicate applications of the same event/revision; 100% of quarantined source events have an owner, reason, and replay path; ≥99.9% of source changes applied or durably quarantined within 15 minutes per contract. These figures are **not universal defaults** and must be approved according to business criticality.

### 20.4. Do Not Evaluate Quality Solely on the Accepted Subset

Retaining only the 8 active orders and reporting "8/8 valid" omits E111, E109 DELETE, and event-time differences from the denominator. Monitor **source manifests, physical events, dispositions, active/tombstone state, evidence coverage, and publication gates** together.

## 21. Boundary Incident Runbook

1. Identify stream/partition, `batch_id`, lower/upper bounds, source snapshot, manifest, and owner.
2. Never delete raw data, purge batch results, or edit checkpoints before capturing evidence.
3. Verify the cursor is a **commit-ordered source position**, not a counter issued at transaction start.
4. Check boundary predicates: does `> lower AND <= upper` match the prior run?
5. Confirm E106 landed in B1 and E107 landed in B2 without boundary misreads/drops.
6. Reconcile source against the independent manifest and verify source visibility/finality.
7. Confirm the checkpoint updates in the **same transaction** as target, ledger, and quarantine.
8. Verify every event is categorized as `APPLIED`/`QUARANTINED`/`SKIPPED` with reason and evidence.
9. Check business keys, revision continuity, tombstones, updates, and deletes.
10. Inspect event time, source commit position, ingest time, and publish time separately.
11. Distinguish source/reference outages from invalid payloads or reference-not-found.
12. Reconcile target state by business keys and amounts, not merely `COUNT(source) = COUNT(target)`.
13. Choose between retrying the same batch, idempotent replay, snapshot backfill, or authorized correction.
14. Preserve *as-was-known* and *restated* reports whenever consumers previously consumed erroneous figures.
15. Revalidate all six quality dimensions and permission/publication gates.
16. Close the incident with root cause, owner, blast radius, versions, and regression tests.

### 21.1. Error: Using Event Time as the Cursor

E110 has event time 08:45 yet source commit seq 110. Filtering after B1 with `event_at > MAX(event_at)` (09:06) **misses E110**. Fix by using a commit-ordered cursor and executing audited restatement on the historical event-time cohort.

### 21.2. Error: Making Both Boundaries Closed

If B2 uses `source_commit_seq >= 106 AND source_commit_seq <= 112`, E106 falls into both B1 and B2. Use `> 106` per contract and keep an idempotency ledger to verify retries; never use `SELECT DISTINCT order_id` to mask legitimate revisions.

### 21.3. Error: Treating DELETE as a Missing Amount

E109 `operation = DELETE` has `amount = NULL` **by tombstone contract**. Rejecting it for a NULL amount leaves O002 in the target at 200,000; active total would be off by **+200,000 VND**. UPSERT requires a positive amount; DELETE requires a NULL amount.

### 21.4. Error: Advancing Checkpoint Before Writing Quarantine

If B2 advances the checkpoint to 112 and crashes before writing E111 to durable quarantine, the next run starts at `> 112` and E111 is **permanently lost** from audit. Commit target, processed ledger, quarantine, batch result, and checkpoint atomically. External sinks need an outbox and idempotent consumers.

## 22. Common Mistakes to Avoid

| Mistake | Consequence | Correct Practice |
|---|---|---|
| `BETWEEN` across adjacent time windows | Duplicate records at boundary | Use `[start,end)` |
| B2 uses `>= last_seq` | Final event of B1 is re-read | Use `> last_seq AND <= upper` |
| Storing only timestamp when rows tie | Drops rows sharing the same timestamp | Contracted composite cursor or CDC offset |
| Treating BEGIN-time sequence as commit cursor | Later-committing transactions are dropped | Genuine commit-ordered LSN/offset |
| One scalar offset across multiple partitions | Misses events on other partitions | Per-partition vector |
| Shifting upper bound mid-execution | Batch becomes non-reproducible | Lock upper bound and snapshot |
| Computing expected count from staging | Circular check with no proof | Independent manifest/source evidence |
| Advancing checkpoint before ledger/quarantine | Data loss upon crash | Transactional commit |
| Casting amount before grammar validation | One invalid row crashes whole batch | Guarded parse and quarantine |
| Rejecting all NULL amounts | DELETE events get dropped | Operation-specific validity rules |
| Deleting tombstones/revisions | Loses prior state before corrections | Retain version and delete marker |
| Treating UPDATE as a new INSERT | Duplicates and inflated totals | Business key/revision-aware merge |
| Comparing `COUNT(target)` to `COUNT(source events)` | False missing-data alerts | State-transition reconciliation |
| Overusing `SELECT DISTINCT` | Hides legitimate revisions/conflicts | Event ID and immutable ledger |
| Last-write-wins without a sequence contract | Stale values overwrite newer state | Revision/version gates |
| Using lookback and claiming zero data loss | Updates older than lookback are dropped | CDC / periodic full reconciliation |
| Hiding quarantined rows from dashboards | Artificially inflated quality score | Track raw, held, and published |
| Logging reference outage as bad data | Misdiagnoses source health | `ERROR_EVALUATING` / retry |
| Skipping expired log retention gaps | Permanent silent data loss | Snapshot / backfill / rebaseline |
| Retrying with old batch ID but new manifest | Destroys reproducibility | Immutable batch contract |
| Treating COMMITTED as PUBLISHED | Critical DQ defects slip through | Separate publication gate |
| Ignoring external side effects | Retries call APIs twice | Transactional outbox and idempotent sinks |
| Failing to version restatements | Historical decision trail disappears | Store *as-was-known* / *restated* |

## 23. Practice Exercises With Solutions

### Exercise A — Pick the Right Cursor Interval

After B1 sets `checkpoint = 106` and B2's locked upper bound is `112`, choose the `WHERE` predicate so B2 reads only unprocessed changes.

**Solution:** `source_commit_seq > 106 AND source_commit_seq <= 112`. This covers 107, 108, 109, 110, 111, and 112—exactly **6 source events**. Using `>= 106` re-reads E106.

### Exercise B — Timestamp Exactly on Day Boundary

Two UTC windows cover Dec 09 and Dec 10. Under `[start,end)`, which window owns an event with `event_at = 2026-12-10T00:00:00Z`?

**Solution:** It belongs to **Dec 10**, not Dec 09. SQL uses `event_at >= start AND event_at < end`. Using `BETWEEN` on both periods double-counts midnight events.

### Exercise C — Timestamp Ties in Pagination

Three rows share `updated_at = 10:00:00`. The previous read processed only the first row and saved watermark `10:00:00`.

**Solution:** A next run using `updated_at > 10:00:00` drops the other two rows. You need an ordered composite cursor `(updated_at, stable_id)` persisting both parts, or a commit-order CDC offset. If timestamps can be backdated after commit, a plain composite cursor is still insufficient.

### Exercise D — Expected Source Event Count from Manifest

B1 covers 101–106 (six rows) and B2 covers 107–112 (six rows). They are adjacent non-overlapping ranges.

**Solution:** Total is **12 source events**. Never use current-state target row count as the denominator, because the source contains UPDATEs and DELETEs.

### Exercise E — Reading Old Event Times

E110 has `event_at = 08:45` and `source_commit_seq = 110`. Should E110 be loaded into B1 because its event time precedes B1's rows?

**Solution:** No. It belongs to **B2** by commit cursor 110. If the 08:00–09:00 event-time report was already finalized, manage a restatement once E110 lands.

### Exercise F — Counting Applied Records in B2

B2 has E107 update, E108 insert, E109 DELETE, E110 insert, E111 invalid, and E112 insert.

**Solution:** **5 APPLIED**, **1 QUARANTINED** out of 6 source events. E109 DELETE is validly applied; E111 must be persisted with a reason in durable quarantine.

### Exercise G — State Count After UPDATE, INSERT, and DELETE

B1 leaves six active orders. B2 inserts three new orders, deletes O002, and updates O003.

**Solution:** Active count = \(6+3-1=\mathbf{8}\). UPDATE adds no logical order; invalid O009 is excluded from target.

### Exercise H — Reconciling Total Amount

B1 active amount is 2,100,000 VND. B2 increases O003 by 30,000, adds O007 (700,000), deletes O002 (200,000), adds O008 (800,000), and adds O010 (1,000,000).

**Solution:** \(2\,100\,000+30\,000+700\,000-200\,000+800\,000+1\,000\,000=\mathbf{4\,430\,000}\) VND.

### Exercise I — DELETE With NULL Amount

E109 has operation DELETE, revision 2, and `amount = NULL`. Should it be flagged as a missing-amount error?

**Solution:** **No** under this lesson's contract. It is a valid tombstone. Only UPSERT requires a positive integer amount. Retain revision 2 and exclude O002 from active target output.

### Exercise J — Quarantine and Checkpoint

E111 is invalid, yet durable quarantine succeeded, row conservation balances, and all metadata commits in the same database transaction. Can the checkpoint advance to 112?

**Solution:** **Conditionally yes**, provided the contract allows ingestion to advance once all source events have durable dispositions. However, that does **not** allow Finance to publish data containing unresolved critical exceptions. If E111 were missing from both target and quarantine, the checkpoint **must not** advance.

### Exercise K — Revision Gap

E107 carries revision 4 while target O003 is at revision 1. Can you apply it because the new amount matches the reference?

**Solution:** No. Revisions 2 and 3 are missing or source sequencing is broken. Verify evidence and block/hold the batch rather than overwriting via last-write-wins.

### Exercise L — Sequence Assigned at Transaction Start

T1 receives ID 101 but commits after T2 (ID 102). A consumer reads 102 and commits checkpoint 102 while T1 is not yet visible.

**Solution:** T1 (ID 101) can be lost forever. Auto-increment IDs assigned before commit are inadequate as a **commit-order cursor**. You need a commit-visible log/LSN or reliable snapshot/overlap/reconciliation controls.

### Exercise M — Multiple Partitions

Kafka partition A is at checkpoint 300 and partition B is at checkpoint 517. Can you persist a single scalar checkpoint 517 for the whole stream?

**Solution:** No. Store a per-partition/epoch vector and handle rebalances properly; offsets are ordered only within a partition. Never compare partition A's offset against B's as a shared timeline.

### Exercise N — Retrying a Committed Batch

B2 is COMMITTED, checkpoint is 112, processed ledger holds all 12 events, and quarantine contains E111. The job hits a timeout signal and reruns B2.

**Solution:** Verify the **same batch ID, source snapshot, range, count, and rule version**, then return `NO_OP`. Ledger/target/quarantine counts and external effects must not increment. If the batch ID matches while policy or manifest changed, do not treat it as an identical retry.

### Exercise O — Source Retention Gap

The CDC log retains only 7 days, the pipeline was paused for 10 days, and the earliest available offset is now beyond the old checkpoint.

**Solution:** Do not jump the cursor to current and report SUCCESS. Flag `DATA_LOSS_RISK`, HOLD decisions requiring completeness, and run an audited snapshot/bootstrap or backfill/reconciliation.

### Exercise P — Valid Reference Value With Invalid Raw Payload

E111 has `amount = "oops"` while reference O009 rev1 says `amount = 900000`.

**Solution:** Keep raw E111 immutable; classify it as `INVALID_AMOUNT_FORMAT` in durable quarantine. When the source emits a legitimate correction at a new commit seq, process it in a new batch linked back to E111. Never copy 900000 into raw and pretend the producer sent valid data.

### Exercise Q — Counting Active Target Rows Instead of Source Completeness

A dashboard displays eight active orders after B2 and reports 8/8 events validly formatted.

**Solution:** Wrong grain. The source had **12 events** (**11 applied + 1 quarantined**); the target holds eight active orders and one tombstone. Never use `8/8` to hide E111, DELETEs, or unverified manifest gaps.

### Exercise R — Choosing Timestamps for SLOs

E110 has `event_at = 08:45`, commit `10:00:10`, and was ingested right after commit. Can event-to-publish latency be high while commit-to-ingest latency is low?

**Solution:** Yes. Event time measures when the business action occurred; commit time measures when the change became readable on the source log. These measure different latencies and warrant separate SLOs when consumers care about both source timeliness and pipeline timeliness.

### Exercise S — Computing Expected Count From Staging Itself

An ETL computes expected source count via `SELECT COUNT(*) FROM stage` and compares it against `COUNT(stage)`.

**Solution:** This is a circular check; a 100% match proves nothing about source completeness. You need an independent manifest/source log proof aligned by snapshot/range, ideally backed by transaction/identity evidence.

### Exercise T — Pre-Batch Checkpoint Mismatch

B2 plans `lower = 106`, yet actual checkpoint is `105` because B1 did not finish. Should you edit B2's lower bound to `105` to let the job proceed?

**Solution:** No. HOLD B2 and inspect B1 and state continuity. Altering the plan without a source snapshot and approval risks overlaps or gaps. Complete or reprocess B1 first, then run B2 against its proper plan.

## 24. Golden Tests and Operational Checklists

### 24.1. Regression Test Suite

| Test | Input | Expected Result |
|---|---|---|
| Half-open time | Event at Dec 10 00:00 UTC | Assigned only to Dec 10 |
| B1 interval | `(100,106]` | 6 rows, seq 101..106 |
| B2 interval | `(106,112]` | 6 rows, seq 107..112 |
| Equality boundary | Seq 106 | Only B1 |
| First next event | Seq 107 | Only B2 |
| Inclusive bug | B2 `>= 106` | 7 rows, overlap detected |
| Same timestamp paging | Multiple IDs sharing `updated_at` | No loss with full tie-breaker cursor |
| Commit late vs assigned ID | Smaller seq commits after larger checkpoint | Must reject flawed cursor method |
| Backdated event time | E110 08:45, commit seq 110 | Included in B2 |
| Expected manifest | Count B1/B2 | 6 and 6 |
| Applied count | B1/B2 | 6 and 5 |
| Quarantine count | E111 invalid | B2 = 1, with reason |
| Source row conservation | 12 events | 11 APPLIED + 1 QUARANTINED |
| UPDATE revision | E107 O003 rev2 | Amount 330000, order count unchanged |
| DELETE tombstone | E109 O002 rev2 | Deleted flag and NULL amount |
| Late insert | E110 O008 | Active row present |
| Invalid insert | E111 O009 | Not active, preserved in quarantine |
| Final checkpoint | B1 then B2 | 112 |
| Active target count | After B2 | 8 |
| Tombstone count | After B2 | 1 |
| Active amount sum | After B2 | 4,430,000 VND |
| Retry both batches | Same IDs/ranges/versions | `NO_OP`, counts/state unchanged |
| Checkpoint mismatch | B2 lower 106 vs checkpoint 105 | Block |
| Manifest mismatch | Expected 7, actual 6 | Block |
| Revision gap | O003 incoming rev4 after rev1 | Block/HOLD, no overwrite |
| Reference unavailable | Query timeout | `ERROR_EVALUATING`, not mistaken for missing |
| Event ID duplicate | Two source events with same ID | Violation or classified replay, no double-apply |
| Out-of-order correction | New commit position | Versioned correction/restatement |
| Source retention gap | Expired cursor | Snapshot/backfill/reconcile |
| Multi-partition offsets | A=300, B=517 | Partition vector |
| Crash after partial stage | Incomplete target/ledger | Roll back, checkpoint unchanged |
| External outbox replay | Same logical event | No duplicate external side effects |
| Publication gate | Unresolved E111 | Finance HOLD despite ingest COMMITTED |
| Full rerun | Same source/manifest/rule/reference | Identical metrics and decisions |

### 24.2. Pre-Deployment Checklist

- [ ] Locked stream, partition, owner, consumers, and intended use.
- [ ] Confirmed source cursor follows commit/visibility order or has reliable compensation.
- [ ] Separated event time, commit time, ingestion time, and event-time watermark.
- [ ] Every query applies `[start,end)` or `(lower,upper]` consistently per contract.
- [ ] Handled timestamp ties, pagination tie-breakers, and backdated commits.
- [ ] Upper bound locked before scan; source snapshot/manifest is versioned.
- [ ] Source count, identity/position, and finality verified against an independent source.
- [ ] Checkpoint verified equal to `lower` before accepting an uncommitted batch.
- [ ] Locking prevents two writers from advancing the checkpoint concurrently.
- [ ] Event/revision ledger distinguishes replays from conflicts.
- [ ] Every source event gets a durable disposition and error reason when invalid.
- [ ] Amounts/schemas validated before casting; DELETE follows distinct rules from UPSERT.
- [ ] Target updates by business key and revision; UPDATE is never counted as INSERT.
- [ ] Tombstones retain revision/history while staying out of active views.
- [ ] Reference checks use independent data with effective time and availability status.
- [ ] Quarantine includes lineage, owner, severity, SLA, and correction/replay path.
- [ ] Target, audit, quarantine, batch result, and checkpoint commit atomically (or via equivalent protocol).
- [ ] Retrying a committed batch produces no new side effects and verifies contract invariance.
- [ ] External APIs/queues use idempotency/outbox rather than relying on checkpoints for exactly-once promises.
- [ ] Defined snapshot-to-CDC handoff and log-retention gap/backfill procedures.
- [ ] Late events load by commit cursor and restate event-time cohorts when needed.
- [ ] Ingestion status and publication gates are surfaced separately.
- [ ] Monitored metrics include source count, applied, quarantine, active, tombstone, amount, lag, age, and reasons.
- [ ] SLIs/SLOs define grain, population, cutoff, severity, and owner.
- [ ] Tested boundary ties, duplicates, revision gaps, source outages, and retries.
- [ ] Corrections are versioned, reconciled downstream, and preserve *as-was-known*/*restated* history.
- [ ] Simultaneously verified all six dimensions: **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.

## Key Takeaways

- **Avoiding loss or duplication at boundaries is necessary, not sufficient.** With `checkpoint = 106`, B2 reads `source_commit_seq > 106 AND <= 112`; you also need independent manifests, source commit visibility, revisions, and an event ledger.
- **Event time is not the CDC cursor.** E110 has event time 08:45 yet commit seq 110, placing it in B2; event-time cohorts may require restatement.
- **Advance the checkpoint only after persisting all dispositions.** B2 processes **6 events = 5 APPLIED + 1 durable QUARANTINED**, then sets `checkpoint = 112`; never advance if an event vanished from both target and quarantine.
- **Current-state target differs from the source event log.** B1 ends with 6 active orders; B2 ends with **8 active orders**, **1 tombstone**, and **4,430,000 VND** because updates, deletes, inserts, and invalid events affect target state differently.
- **Retries require idempotency; publication requires its own hard gates.** A COMMITTED ingestion batch does not authorize Finance publication while E111 remains invalid. Safeguarding data requires source contracts, exact boundaries, snapshots/manifests, atomic checkpoints, quarantine, CDC revisions/tombstones, SQL/Java tests, and monitoring across all six DATA_QUALITY dimensions.
