# Evaluating Late-Arriving Data and Out-of-Order Events

An order stream receives all four events and every record is properly formatted. However, one event from the **10:00–10:05** interval is only ingested at **10:07:15**, after the window result has already been marked final. Another event also arrives late, yet before the final cutoff, so it is still incorporated via a **versioned update**. If a system checks only formatting or simply counts received events, it can **drop transactions, overwrite newer state with older state, or publish incomplete numbers**.

The lesson **"Evaluating Late-Arriving Data and Out-of-Order Events"** belongs to the **Stream Controls** chapter of the **DATA_QUALITY** module. The module's scope is evaluating data **completeness, validity, accuracy, consistency, uniqueness, and timeliness**; practicing profiling, rules, anomaly detection, defective-data management, pipeline monitoring, and quality controls with **SQL/Java**, rather than mere syntax checking.

This lesson clarifies the differences between **event time, receipt time, processing time, and publication time**, along with two frequently confused concepts: **out-of-order** (events appearing out of business order) and **late** (arriving after an emitted processing-progress mark). The focus is designing watermarks, grace periods, event/version identities, result revision mechanisms, and auditable quality gates.

> **Principle:** **Arriving late does not automatically make data wrong, and being out of order does not automatically require deletion.** You must know **which window** the event belongs to, how far the watermark has advanced, what **source sequence** the state update carries, which **revision** was published, and whether consumers accept adjustments.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **event time, ingestion time, processing time, and publication time**, and explain each timestamp's role.
2. Distinguish **late arrival, out-of-order, duplicate delivery, missing event, CDC stale update**, and clock errors.
3. Use **watermarks** and **allowed lateness/grace periods** to decide whether to retain, update, quarantine, or restate a window's data.
4. Compute **window start/end** accurately using half-open intervals `[start,end)` and handle boundary cases.
5. Design per-partition watermarks and understand **idle partitions, clock skew, partition rebalances**, and stalled watermarks.
6. Distinguish **message/offset order** from **business version order**, preventing stale updates from overwriting newer state.
7. Define metrics with explicit denominators: arrival lag, late-to-window rate, too-late rate, reorder rate, missing source coverage, and revision count.
8. Write **PostgreSQL 15+** queries to classify events by the watermark captured at receipt time, verify ordering, and reconcile outputs.
9. Write a **Java 17+** example performing event-time classification and versioned projections with idempotency.
10. Apply checkpoints, readiness gates, incident runbooks, and solved exercises.

## 2. Four Clocks of an Event

Consider record `E103`:

```text
event_at          = 2026-12-10T10:02:40Z
ingested_at       = 2026-12-10T10:05:50Z
processed_at      = 2026-12-10T10:05:52Z
published_at      = 2026-12-10T10:05:55Z
```

| Timestamp | Meaning | Example Usage |
|---|---|---|
| **Event time** (`event_at`) | When the event occurred under the business contract | Assigns event to 10:00–10:05 window; selects reference as of effective date |
| **Ingestion/receipt time** (`ingested_at`) | When the system received and durably persisted the event | Measures transport delay and tracks late-sending sources |
| **Processing time** (`processed_at`) | When the operator executed checks/transformations | Measures load, backlog, processing duration |
| **Publication time** (`published_at`) | When consumers can read committed results | Verifies SLAs and output freshness |

Some systems use **ingestion time** for the timestamp assigned by a connector; always specify whether it is the broker, storage, or application boundary. Never assume all timestamps share the same reliability.

### 2.1. Metrics That Must Not Be Equated

\[
\text{arrival lag}=\text{ingested\_at}-\text{event\_at}
\]

\[
\text{processing latency}=\text{processed\_at}-\text{ingested\_at}
\]

\[
\text{end-to-end publication latency}
=\text{published\_at}-\text{event\_at}
\]

If `E103` arrives 3 minutes 10 seconds after occurring, **arrival lag = 190 seconds**. It may take only 2 seconds to process, yet **end-to-end latency** is 195 seconds. The three numbers answer three different questions.

**Freshness (*data age*)** at evaluation time `t` is typically defined against the time the last meaningful data reached consumers or the latest verified event timestamp; the formula must be published. Never use `NOW()−MAX(event_at)` when max event time comes from an erroneous future clock timestamp.

### 2.2. Anomalous Timestamps Do Not Automatically Equal "Late"

If `ingested_at < event_at`, arrival lag is negative. This may happen because:

- the producer's clock runs ahead of the receiver's clock;
- a timezone conversion was applied wrongly;
- `event_at` is defined as a scheduled future timestamp;
- test data or legitimate event scheduling is present.

Classify **CLOCK_SKEW / INVALID_EVENT_TIME / FUTURE_EVENT** per contract; never silently clamp negative lag to 0 and declare data on time. All timestamps must be **timezone-explicit instants**, with `UTC` as the standard storage format for comparable timestamps.

## 3. Distinguishing Out-of-Order, Late, Missing, and Duplicate

| Situation | Operational Definition | Example | Default Handling |
|---|---|---|---|
| **In order** | Arrival order matches the chosen key/sequence | Version 11 then 12 | Normal |
| **Out of order** | An event arrives after an event with a **higher** business timestamp/version in the comparison scope | Version 12 arrives before version 11 | Record and order/update state safely |
| **Late relative to watermark** | Event time lies behind the current watermark per engine convention | Event `10:02` arrives when watermark is `10:05` | Check window/grace policy |
| **Too late for window** | Watermark has passed the window's **final correction deadline** | WM ≥ window end + grace | Side output/quarantine/restatement |
| **Missing source event** | Per manifest/sequence, an expected event is absent | Missing unrecovered source offset or manifest business key | Investigate source/ingestion |
| **Duplicate delivery** | Same event identity/payload delivered multiple times | Broker retries E10 with identical hash | Idempotent no-op and audit |
| **Identity conflict** | Same event ID with conflicting payload violating contract | E10/hash A and E10/hash B | BLOCK, verify source version |
| **Stale CDC update** | Update carries an older source version than current state | v11 arrives after v12 | Do not overwrite current state; retain history |

**Out-of-order is not synonymous with late.** Event `10:02` can arrive after event `10:04`, yet when the watermark is only `10:03`, window `10:00–10:05` **has not closed**. Conversely, the newest event time for a given key can still be too late for a window already finalized at the operator.

**Late is not synonymous with missing.** A late event **has data and can be audited**; a missing event may never have been sent or was lost in transit. Detecting missing events requires an **independent expected source** such as a manifest, sequence, source offsets with completeness semantics, or heartbeat/partition checklists.

### 3.1. Which Order Is Being Compared?

There are at least four distinct orderings:

1. **Broker append/offset order** within a partition.
2. **Arrival order** at the connector/operator.
3. **Event-time order** from business timestamps.
4. **Source sequence/entity version order** for state changes.

A broker may guarantee **increasing offsets within a partition**, yet **guarantee neither event-time order** nor global order across partitions. If multiple events for one entity travel across different partitions, **proper key routing or source versions/sequences** are required.

Do not use `event_at` as the source sequence when producer clocks are unsynchronized or multiple updates share a timestamp. For CDC, an **authoritative LSN/transaction sequence/version** is far more reliable for reconstructing current state.

## 4. Event-Time Windows Are Half-Open Intervals

Use a **5-minute** tumbling window in UTC:

\[
W_0=[10{:}00{:}00,\ 10{:}05{:}00)
\]

\[
W_1=[10{:}05{:}00,\ 10{:}10{:}00)
\]

- An event occurring at `10:04:59.999` belongs to `W_0`.
- An event occurring at `10:05:00.000` belongs to `W_1`.
- No event belongs simultaneously to two tumbling windows under the same definition.
- For sliding/session windows, one event may belong to multiple windows; a dedicated contract is needed for counting and deduplication.

**Do not bucket by arrival time** when the objective is sales at occurrence time. An order placed at 10:02 arriving at 10:05:50 belongs to `W_0` by event time, **not `W_1`**.

### 4.1. The Watermark Concept

A **watermark** is a statement about **event-time progress** that the system believes it has reached: events timestamped before this mark, if they still appear, are considered **late relative to progress**. It is an **estimate/contract**, **not a guarantee that the source will never emit older events**.

A bounded out-of-orderness heuristic may use:

\[
WM_p(t)=\max_{\text{observed on partition }p}
(event\_at)-L_p
\]

where `L_p` is the expected disorder bound. In practice, **monotonically non-decreasing watermarks** are required as progress advances; many engines effectively implement `WM_p^{new}=\max(WM_p^{old},candidate)`.

**Note:** `L_p` is the disorder allowance used to *generate the watermark*, not necessarily the **grace** duration for *accepting updates to a closed window*. Never **subtract allowed lateness twice** without explicit design intent.

### 4.2. Watermark Is Not Wall-Clock Time

A backlogged stream can have:

```text
wall clock / processing time = 10:10
stream watermark             = 10:04
```

If window `W_0` ends at 10:05, by the watermark it **cannot be finalized yet**, even though the wall clock reads 10:10. Conversely, an advanced watermark can render an older event too late for its window even after only seconds of transport time.

To explain lateness later, you must persist the **actual watermark observed by the operator when the event arrived**, rather than recomputing against the database's current watermark the next day.

## 5. Allowed Lateness and Grace Period: Example Policy

In this lesson, use **one explicit model**:

- Tumbling window `W_0=[10:00,10:05)`.
- **Grace period** `G=2 minutes` after window end.
- When `WM <10:05`: the window is still open under event-time progress.
- When `10:05≤WM<10:07`: the window is past end, **updates remain allowed**.
- When `WM≥10:07`: the window is **final under policy**; subsequent arrivals for this window route to the **too-late side output** and may require approved restatement.

Notation:

\[
end(W_0)=10{:}05,\quad
final(W_0)=end(W_0)+G=10{:}07
\]

The classification function using the **watermark captured before processing the event**:

\[
D(e,WM)=
\begin{cases}
\text{WINDOW\_OPEN}, & WM<end(W)\\
\text{LATE\_WITHIN\_GRACE}, & end(W)\le WM<end(W)+G\\
\text{TOO\_LATE}, & WM\ge end(W)+G
\end{cases}
\]

This classification assesses **eligibility to update the window at the watermark point**; it does not claim that every `WINDOW_OPEN` event had zero transport delay. The auxiliary flag `event_at<WM` indicates an event **behind event-time progress**, which can still be true while the window remains open.

**Frameworks vary** in when initial results emit, whether late firings happen, state cleanup timing, and side-output semantics. This lesson fixes the above policy for reproducible metrics; in deployment, map accurately to your engine configuration and consumer contracts.

## 6. Running Example: Four Events in the Same Window

The table below examines **only four events in W0**. The watermarks are the actual marks observed by the operator **before processing each event**; they may have been pushed forward by **other stream events outside W0** and partition progress tracking. Never derive these watermarks solely from the four rows shown.

| Event | Entity | Event time (UTC) | Received at (UTC) | Watermark at receipt | Assessment |
|---|---|---|---|---|---|
| **E101** | O101 | 10:01:00 | 10:01:05 | 10:00:40 | Window open |
| **E102** | O102 | 10:04:20 | 10:04:22 | 10:03:55 | Window open |
| **E103** | O103 | 10:02:40 | 10:05:50 | 10:05:15 | Late, within grace |
| **E104** | O104 | 10:03:30 | 10:07:15 | 10:07:05 | Past final window deadline |

### 6.1. Classification by Watermark

```text
Window W0: [10:00:00, 10:05:00)
Grace:      2 minutes
Final:      WM >= 10:07:00

E101: WM 10:00:40 < 10:05        → WINDOW_OPEN
E102: WM 10:03:55 < 10:05        → WINDOW_OPEN
E103: 10:05 <= WM 10:05:15 <10:07 → LATE_WITHIN_GRACE
E104: WM 10:07:05 >=10:07        → TOO_LATE
```

**E103** has an event time **before** E102 yet arrives **after**. It is both **out-of-order** by event time and **late-within-grace** for the window. **E104** has an event time **after E103** yet still before the highest event time seen so far (`E102=10:04:20`), so it is still marked out-of-order against the **running maximum**, while also being **too late** by watermark.

### 6.2. Physical Latency vs. Window State Are Two Measurements

| Event | `received_at−event_at` | Window disposition |
|---|---:|---|
| E101 | 5 seconds | WINDOW_OPEN |
| E102 | 2 seconds | WINDOW_OPEN |
| E103 | 3 minutes 10 seconds = 190 seconds | LATE_WITHIN_GRACE |
| E104 | 3 minutes 45 seconds = 225 seconds | TOO_LATE |

**A 2-minute grace period does not mean every event with arrival lag over 2 minutes is rejected.** Grace starts **after the watermark crosses window end**, not from an isolated `received_at−event_at` comparison.

### 6.3. Updating Results Across Revisions

Assume the metric is simply **unique event count in W0**, all schema/business checks pass, and E104 is not silently appended to the finalized output:

```text
revision 1 (initial window emit):
  included {E101,E102}
  event_count = 2
  status      = PROVISIONAL

revision 2 (E103 arrives in grace):
  included {E101,E102,E103}
  event_count = 3
  status      = PROVISIONAL / UPDATED

watermark >= 10:07:00:
  included {E101,E102,E103}
  event_count = 3
  status      = FINAL_UNDER_WINDOW_POLICY

E104 arrives after final:
  side_output = TOO_LATE, reason + raw + watermark
  do not silently mutate final revision; adding requires restatement
```

Never emit each revision as an **additive transaction adding 2, then adding 3**. If a sink receives two output messages, it must understand that **revision 2 supersedes revision 1** or receive **deltas/retractions** per contract. Merely `INSERT`ing a new aggregate row without versions or subtraction will multiply counts.

### 6.4. Scoped Reconciliation

If the source manifest confirms **exactly four events for W0**:

- **Raw unique W0 = 4**; source receipt coverage = 4/4 = **100%**.
- **Window accepted = 3** (E101, E102, E103).
- **Too-late side output = 1** (E104).
- **Accepted + too-late = 4**; no events lost.
- **Published final window count = 3**, if output is reconciled against accepted events.
- **Too-late share over raw W0 = 1/4 = 25%**.

This tiny dataset illustrates the formulas, **not a realistic SLA benchmark**. Small batches have volatile ratios; always report **numerator, denominator, partition count, source, and observation window**.

A consumer requiring **all four transactions** will be **NOT_READY** for the initial final output. Consumers may view **provisional or limited figures** if permitted by policy, with transparent disclosure of one too-late event and a remediation/restatement plan.

## 7. Mandatory Boundary Test Cases

Given window `[10:00,10:05)` and `G=2 minutes`:

| Watermark before processing | Event in W0 | Classification |
|---|---|---|
| 10:04:59.999 | Yes | WINDOW_OPEN |
| 10:05:00.000 | Yes | LATE_WITHIN_GRACE |
| 10:06:59.999 | Yes | LATE_WITHIN_GRACE |
| 10:07:00.000 | Yes | TOO_LATE |
| NULL / untrusted | Yes | UNKNOWN_WATERMARK |
| 10:05:15 | Event at exactly 10:05:00 | Belongs to **W1**, not W0 |

**Equality operators matter.** Under the illustrative policy, `WM≥end+G` is too late; using `>` instead of `≥` would unintentionally accept an event at exactly 10:07. Always test at the milli/microsecond resolution actually used by the system.

### 7.1. Grace Period Does Not Replace Retention

A window finalizing after 2 minutes does not mean state/raw data can be deleted after 2 minutes. The system may need to retain:

- immutable raw data for investigation and replay;
- late side outputs and reason codes;
- state/ledger for approved **restatement**;
- old and new publication versions;
- metadata showing which revision consumers read.

Retention must be governed by **audit, privacy, and recovery requirements**, not conflated with grace periods.

### 7.2. Measuring Lateness Against Consumer Deadlines

A Finance consumer has a `10:06` deadline for the W0 report. E103 arrives at `10:05:50`; although **within grace**, **processing and publication duration** still count—if revision 2 publishes after 10:06:00, the SLA may still be breached. Never assume `LATE_WITHIN_GRACE` is automatically **usable** for every consumer.

## 8. Per-Partition Watermarks and Multi-Source Systems

A multi-partition stream must aggregate progress before closing a window. A conservative choice:

\[
WM_{\mathrm{effective}}=\min_{p\in ActivePartitions}WM_p
\]

| Partition | Watermark | Status |
|---|---|---|
| P0 | 10:07:10 | Active |
| P1 | 10:06:40 | Active |
| P2 | 10:03:00 | Idle unverified |

If P2 remains active per contract, the effective watermark is **10:03:00**; W0 **cannot finalize yet**. Never take `MAX(WM_p)` to move faster, as that risks classifying events from slower partitions as too late.

### 8.1. Idle Partitions Are Conditional Exceptions

If a partition genuinely **expects no events**, marking it `IDLE` lets other partitions advance progress. However:

1. Authoritative heartbeats/idle timeouts or verifiable evidence must exist.
2. **Never automatically exclude a partition** due to connection loss or backpressure.
3. When the partition resumes, process older events via watermark/compensation policies; never drop them silently.
4. Persist `idle_since, idle_reason, approval/evidence, resumed_at`, and affected event counts.
5. When no active partitions exist or eligibility to exclude is unknown, return `UNKNOWN_PROGRESS` rather than inferring an infinite watermark.

A stalled watermark can itself be a **quality/timeliness incident** even with zero recorded late events, because the pipeline cannot finalize results.

### 8.2. Watermarks and Clock Skew

If a producer suddenly sends a timestamp **hours in the future**, a naive `MAX(event_at)` strategy can **jump the watermark far ahead**, turning normal subsequent events into too-late records. Enforce:

- reasonable clock-skew bounds;
- schema/timezone validation and event-time validity checks;
- quarantining or flagging future events;
- preventing unvalidated timestamps from driving progress;
- monitoring `watermark_leap` and `watermark_lag` per partition.

**Watermarks should advance only on inputs validated against the time contract**, never driven by unchecked data.

## 9. Out-of-Order Events in CDC and Stateful Processing

Order `O9` status update stream:

| Event | Source version | Status | Event time | Arrival |
|---|---:|---|---|---|
| `U12` | 12 | `PAID` | 10:06:00 | 10:06:05 |
| `U11` | 11 | `PENDING` | 10:05:00 | 10:06:10 |

If state updates follow **arrival order**, `U11` overwrites `PAID` with `PENDING` even though it is an older version. The correct outcome under a monotonic version contract:

```text
receive U12:
  current.version = 12
  current.status  = PAID

receive U11 later:
  source.version = 11 < current.version = 12
  keep audit, mark STALE_VERSION
  DO NOT overwrite current PAID
```

### 9.1. Source Version Is Not Event ID

- **Event ID**: identifies a specific event for dedup/replay.
- **Source version / CDC sequence / LSN**: orders state updates for the same entity.
- **Partition offset**: log position within a single partition.
- **Event time**: associates the event with a business time/window.

Never use offsets from **two different partitions** to globally order an entity's updates; if routing changes, an authoritative source sequence or reliable reordering mechanism is required.

### 9.2. Two Events With the Same Version Require Investigation

If two distinct `event_id`s both claim `entity=O9,source_version=12` with differing payloads, do not default to `LAST_VALUE` by `received_at` without a contract. This may indicate producer bugs or CDC duplication. Issue **BLOCK_VERSION_CONFLICT**, inspect the source transaction, and retain both raw events.

### 9.3. Handling Stale Updates Alone Does Not Solve Everything

A source update at version **13** may arrive too late for **event-time window W** yet still be the entity's latest version. Deciding **whether to update the current entity projection** and **whether to update an already finalized window aggregate** are **two separate contracts**. You may need to update the current entity state while **restating** a historical window; do not conflate the two sinks.

## 10. Metrics and Denominators for Stream Quality

| Metric | Formula or Definition | Meaning |
|---|---|---|
| **Arrival lag** | `ingested_at−event_at` | Delay from source occurrence to receipt |
| **Processing lag** | `processed_at−ingested_at` | Backlog/compute latency |
| **Publication latency** | `published_at−event_at` | End-to-end SLA |
| **Out-of-order rate** | Events with timestamp/version below **prior running max** / eligible unique events | Disorder observed within defined scope |
| **Behind-watermark rate** | Events with event time `< arrival watermark` / events with valid WM | Arrivals behind event-time progress |
| **Late-within-grace rate** | Accepted events after window end / eligible window events | Correction churn |
| **Too-late rate** | Too-late unique events / all valid raw unique events for window | Data excluded from final under policy |
| **Source receipt coverage** | Observed unique / manifest expected unique | Whether source data arrived completely |
| **Window decision coverage** | `(accepted + side-output + quarantined)/raw unique` | No events lost during classification |
| **Revision count** | Number of valid revisions replacing a window result | Consumer result churn |
| **Finalization lag** | `final_publish_at−window_end` | When figures truly become final |
| **Watermark lag** | `observation_time−watermark_time` under matching time semantics | Whether event-time progress is stalled |
| **Correction backlog age** | Age of unresolved side-outputs/restatements | Backlog risk |

**The denominator is part of the contract.** `too_late=1/4` in W0 differs from `1/100,000` stream-wide. Never use total **delivery attempts** as the denominator for unique events when brokers retry repeatedly; and never use accepted events as the denominator for too-late rates, because excluded items disappear from the denominator.

### 10.1. Out-of-Order Rate by Which Key?

- By **source partition + event time**: reflects arrival disorder at an operator, not necessarily a business violation.
- By **entity + source sequence**: reflects inverted updates per entity.
- By **cross-partition global event time**: treat with extreme caution; concurrent producers have no valid total order.

Always report `comparison_scope`, `order_field`, `source_version`, `sampling_window`, and valid timestamp/sequence counts. Without an authoritative sequence, per-key reorder rate measured by event time is only a **proxy** and does not by itself prove corrupted state updates.

### 10.2. Do Not Confuse Low Late Share With Completeness

A pipeline can report **0 too-late events** simply because its connector stopped ingesting data. Thus `too_late_rate=0` does not mean a healthy pipeline. Simultaneously measure **expected source coverage, heartbeats, partition health, watermark progress, and sink reconciliation**.

### 10.3. Uncertainty and Small Batches

With only 4 events in W0, one too-late event gives 25%. Over tiny counts, rates swing dramatically with single observations, so always report raw counts and context; for long-term decisions, evaluate over sufficient periods, source/cohort breakdowns, and approved risk thresholds.

## 11. Control Data Design: Raw, Progress, Decision, Output

A minimal model:

```text
RAW DELIVERY LOG (append-only)
  event_id, payload_hash, source partition/offset,
  event_at, ingested_at, source_seq
          │
          ▼
DE-DUPLICATED EVENT SNAPSHOT
  one unique event ID; payload conflict explicitly blocked
          │
          ├── operator watermark captured before decision
          ▼
WINDOW DECISION HISTORY
  event_id, window, policy version, watermark_at,
  WINDOW_OPEN | LATE_WITHIN_GRACE | TOO_LATE | UNKNOWN,
  reason, evaluation_run
          │
          ├── ACCEPTED EVENT ───► versioned window aggregate
          │                        revision+publication hash
          └── SIDE OUTPUT ─────► owner, fix/restate queue
                                   raw evidence preserved
```

For CDC state:

```text
accepted source update
      │
      ├── immutable attempt/event history
      └── compare source version
             ├── newer → upsert current
             ├── older → STALE_NOOP, retain audit
             └── same version conflicting payload → BLOCK
```

**Raw log**, **window aggregate**, and **entity current state** are three separate data products. An event too late for aggregation is not automatically purged from raw storage or from every state remediation process.

### 11.1. Required Metadata

```text
stream_id, source_system, tenant_id
source_partition, source_offset, producer_event_id
business_key, source_entity_version
event_at, ingested_at, processed_at, published_at
payload_hash, schema_version, semantic_version
watermark_at_arrival, watermark_policy_version
window_start, window_end, grace
classification, reason_codes, evidence_refs
evaluation_run, partition_progress_snapshot_id
accepted_version, window_revision, publication_version
late_side_output_id, recovery_owner, incident_id
source_manifest_ref, expected_keys, lineage
```

Without `watermark_at_arrival`, re-evaluating classifications hours later can easily yield different results. Without source versions, you cannot safely judge which update is newer solely from broker receipt times.

## 12. PostgreSQL: Persisting Provenance and Watermarks

Examples use **PostgreSQL 15+**. The SQL models a **safely deduplicated event set**, storing the watermark captured at operator receipt. Production requires retaining an **immutable raw delivery log**, hashes, checkpoint offsets, access controls, and dedicated transactions/outboxes.

### 12.1. Unique Event Table and Watermark at Evaluation Time

```sql
CREATE TABLE dq_stream_event (
    stream_id TEXT NOT NULL,
    source_partition INT NOT NULL,
    source_offset BIGINT NOT NULL,
    event_id TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    arrival_watermark TIMESTAMPTZ,
    amount_minor NUMERIC(20,0),
    payload_hash TEXT NOT NULL,
    PRIMARY KEY (stream_id, event_id),
    UNIQUE (stream_id, source_partition, source_offset),
    CHECK (source_partition >= 0),
    CHECK (source_offset >= 0),
    CHECK (source_version >= 0),
    CHECK (BTRIM(event_id) <> ''),
    CHECK (BTRIM(entity_id) <> ''),
    CHECK (BTRIM(payload_hash) <> '')
);
```

**Note:** PK `(stream_id,event_id)` requires producer event IDs to be unique within `stream_id`. When multiple producers/tenants could reuse event IDs, extend the key with **source namespace**; never weaken unique constraints and compromise deduplication.

**Never use `ON CONFLICT DO NOTHING` as proof of a safe retry.** If the same event ID arrives with a different hash, issue **BLOCK_PAYLOAD_CONFLICT** after comparing against the raw delivery log. This table should hold events only after identity disputes are resolved.

### 12.2. Four Sample Events in W0

```sql
INSERT INTO dq_stream_event (
    stream_id, source_partition, source_offset,
    event_id, entity_id, source_version,
    event_at, received_at, arrival_watermark,
    amount_minor, payload_hash
) VALUES
('orders',0,101,'E101','O101',1,
 '2026-12-10T10:01:00Z','2026-12-10T10:01:05Z',
 '2026-12-10T10:00:40Z',120000,'h101'),
('orders',0,102,'E102','O102',1,
 '2026-12-10T10:04:20Z','2026-12-10T10:04:22Z',
 '2026-12-10T10:03:55Z',200000,'h102'),
('orders',0,103,'E103','O103',1,
 '2026-12-10T10:02:40Z','2026-12-10T10:05:50Z',
 '2026-12-10T10:05:15Z',150000,'h103'),
('orders',0,104,'E104','O104',1,
 '2026-12-10T10:03:30Z','2026-12-10T10:07:15Z',
 '2026-12-10T10:07:05Z',80000,'h104');
```

Amounts only illustrate value reconciliation **under a contract-fixed event ID and currency**; real financial systems require `currency_code`, event types, and refund logic. Hashes like `h101...` are **illustrative placeholders**, not verified SHA-256 digests.

Watermark values in test rows are **persisted observed inputs** from stream-wide progress tracking; the classification query **must not fabricate** them solely from the four events in W0.

### 12.3. Source Window Manifest

```sql
CREATE TABLE dq_stream_window_manifest (
    stream_id TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    expected_unique_events BIGINT NOT NULL,
    source_window_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    manifest_ref TEXT NOT NULL,
    PRIMARY KEY (stream_id, window_start),
    CHECK (window_end > window_start),
    CHECK (expected_unique_events >= 0)
);

INSERT INTO dq_stream_window_manifest
VALUES (
    'orders',
    '2026-12-10T10:00:00Z',
    '2026-12-10T10:05:00Z',
    4, TRUE, TRUE,
    'source-manifest-w0-demo'
);
```

A manifest stating `expected=4` is a learning example; in reality it must come from an **authoritative, closed source**. If the manifest is missing, **never assume expected=COUNT(raw)**.

## 13. SQL: Classifying Events by Arrival Watermark

PostgreSQL `DATE_BIN` supports fixed-width time windows. The query below uses a UTC origin, 5-minute windows, and 2-minute grace.

```sql
WITH windowed AS (
    SELECT
        e.*,
        DATE_BIN(
            INTERVAL '5 minutes',
            e.event_at,
            TIMESTAMPTZ '2026-01-01T00:00:00Z'
        ) AS window_start
    FROM dq_stream_event AS e
    WHERE e.stream_id = 'orders'
),
boundaries AS (
    SELECT
        *,
        window_start + INTERVAL '5 minutes'
            AS window_end,
        window_start + INTERVAL '7 minutes'
            AS final_boundary,
        EXTRACT(EPOCH FROM (received_at - event_at))
            AS arrival_lag_seconds
    FROM windowed
),
classified AS (
    SELECT
        *,
        CASE
            WHEN arrival_watermark IS NULL
                THEN 'UNKNOWN_WATERMARK'
            WHEN event_at > received_at
                 + INTERVAL '30 seconds'
                THEN 'INVALID_CLOCK'
            WHEN arrival_watermark >= final_boundary
                THEN 'TOO_LATE'
            WHEN arrival_watermark >= window_end
                THEN 'LATE_WITHIN_GRACE'
            ELSE 'WINDOW_OPEN'
        END AS disposition,
        CASE
            WHEN arrival_watermark IS NULL THEN NULL
            ELSE event_at < arrival_watermark
        END AS behind_watermark
    FROM boundaries
)
SELECT
    event_id,
    event_at,
    received_at,
    arrival_watermark,
    window_start,
    window_end,
    final_boundary,
    arrival_lag_seconds,
    behind_watermark,
    disposition
FROM classified
WHERE window_start =
    TIMESTAMPTZ '2026-12-10T10:00:00Z'
ORDER BY received_at, source_offset;
```

Expected output:

| `event_id` | `arrival_lag_seconds` | `behind_watermark` | `disposition` |
|---|---:|---|---|
| E101 | 5 | FALSE | WINDOW_OPEN |
| E102 | 2 | FALSE | WINDOW_OPEN |
| E103 | 190 | TRUE | LATE_WITHIN_GRACE |
| E104 | 225 | TRUE | TOO_LATE |

### 13.1. Why Check CLOCK Before TOO_LATE?

An anomalous future source timestamp can corrupt window or watermark calculations. This lesson uses a **30-second** tolerance as an illustrative convention; real thresholds must be approved based on clock synchronization and domain needs. If an invalid clock is detected, **do not** pass it through grace logic and pretend it has valid time semantics.

### 13.2. Why Not Use `received_at` Instead of `arrival_watermark`?

Using:

```sql
CASE
  WHEN received_at >= window_end + INTERVAL '2 minutes'
  THEN 'TOO_LATE'
END
```

enforces a **wall-clock deadline by receipt time**, rather than the example's event-time progress policy. A backlogged source whose watermark has stalled would be classified differently by that query compared to the stream engine. If the business wants an absolute wall-clock deadline, that is **a separate gate**, which must be named and evaluated independently.

### 13.3. Why Persist Arrival Watermark?

When re-running a query the next day, the current watermark may be `day D+1`. Using the current watermark retroactively would classify **all four W0 events as TOO_LATE**, even though E101/E102/E103 were properly accepted at runtime. Therefore, classification audits must persist **arrival watermark, policy version, checkpoint, and input snapshot**.

## 14. SQL: Detecting Out-of-Order Events With Running Maximum

Using `LAG(event_at)` compares only against the **immediately preceding event**, missing an event that is newer than its immediate predecessor yet still **lower than the largest event time seen so far**.

Example event times in receipt order:

```text
10:01:00 → 10:04:20 → 10:02:40 → 10:03:30
```

The fourth event `10:03:30` exceeds `10:02:40`, yet remains below the **running max 10:04:20**, so it is still out-of-order if the policy measures against the max seen.

```sql
WITH prior_max AS (
    SELECT
        stream_id,
        source_partition,
        source_offset,
        event_id,
        entity_id,
        source_version,
        event_at,
        received_at,
        MAX(event_at) OVER (
            PARTITION BY stream_id, source_partition
            ORDER BY received_at, source_offset, event_id
            ROWS BETWEEN UNBOUNDED PRECEDING
                 AND 1 PRECEDING
        ) AS previous_max_event_time,
        MAX(source_version) OVER (
            PARTITION BY stream_id, entity_id
            ORDER BY received_at, source_partition,
                     source_offset, event_id
            ROWS BETWEEN UNBOUNDED PRECEDING
                 AND 1 PRECEDING
        ) AS previous_max_entity_version
    FROM dq_stream_event
    WHERE stream_id = 'orders'
)
SELECT
    event_id,
    event_at,
    previous_max_event_time,
    (
        previous_max_event_time IS NOT NULL
        AND event_at < previous_max_event_time
    ) AS event_time_out_of_order_by_partition,
    previous_max_entity_version,
    (
        previous_max_entity_version IS NOT NULL
        AND source_version < previous_max_entity_version
    ) AS stale_entity_version_by_arrival
FROM prior_max
ORDER BY received_at, source_offset;
```

For the four W0 events, `event_time_out_of_order_by_partition` in receipt order is **FALSE, FALSE, TRUE, TRUE**. There are no stale entity updates because each entity appears once.

**Do not treat partition disorder flags as critical errors by default.** Different entities naturally produce unsynchronized event times. The risk of **corrupting current state** must be evaluated by **same entity and source version**. If the data model does not guarantee monotonic source versions, use a more reliable sequence/transaction order or classify ordering as `ORDER_UNKNOWN`.

### 14.1. Do Not Confuse Offset Order With Business Update Order

In the example, offsets 101–104 increase monotonically while event times drop `10:04:20→10:02:40`. **Broker order remains intact** because offsets increase. This does not indicate a broker bug; it shows **event-time disorder** in source traffic.

### 14.2. Tie-Breakers and Idempotency

To make ordering deterministic when `received_at` ties, the query adds `source_offset/event_id`. In multi-partition systems, cross-partition comparison order is an **evaluation convention**; per-entity source sequence is more authoritative for resolving current-state conflicts.

## 15. PostgreSQL: Partition-Level Watermark Control

Persist **watermark history** rather than overwriting only the latest value.

```sql
CREATE TABLE dq_stream_partition_progress (
    stream_id TEXT NOT NULL,
    partition_id INT NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL,
    watermark_at TIMESTAMPTZ,
    is_idle BOOLEAN NOT NULL,
    idle_verified BOOLEAN NOT NULL,
    evidence_ref TEXT,
    PRIMARY KEY (stream_id, partition_id, observed_at),
    CHECK (partition_id >= 0)
);
```

### 15.1. Detecting Watermark Regression

```sql
WITH history AS (
    SELECT
        *,
        LAG(watermark_at) OVER (
            PARTITION BY stream_id, partition_id
            ORDER BY observed_at
        ) AS prior_watermark
    FROM dq_stream_partition_progress
    WHERE stream_id = 'orders'
)
SELECT
    stream_id, partition_id, observed_at,
    prior_watermark, watermark_at
FROM history
WHERE prior_watermark IS NOT NULL
  AND watermark_at IS NOT NULL
  AND watermark_at < prior_watermark;
```

If any row is returned, **WATERMARK_REGRESSION** requires investigation. In a monotonic watermark engine, progress must not move backward after retry/rebalance without an explicit **new epoch/partition generation** and clear state-handling rules.

### 15.2. Computing the Effective Watermark at a Progress Snapshot

```sql
WITH latest AS (
    SELECT DISTINCT ON (stream_id, partition_id)
        stream_id, partition_id, observed_at,
        watermark_at, is_idle,
        idle_verified, evidence_ref
    FROM dq_stream_partition_progress
    WHERE stream_id = 'orders'
      AND observed_at <= $1::TIMESTAMPTZ
    ORDER BY stream_id, partition_id,
             observed_at DESC
),
assessment AS (
    SELECT
        COUNT(*) AS known_partitions,
        COUNT(*) FILTER (
            WHERE is_idle AND NOT idle_verified
        ) AS unverified_idle_partitions,
        COUNT(*) FILTER (
            WHERE NOT is_idle AND watermark_at IS NULL
        ) AS active_without_watermark,
        COUNT(*) FILTER (WHERE NOT is_idle)
            AS active_partitions,
        MIN(watermark_at) FILTER (
            WHERE NOT is_idle
        ) AS effective_watermark
    FROM latest
)
SELECT
    *,
    CASE
        WHEN known_partitions = 0
          OR unverified_idle_partitions > 0
          OR active_without_watermark > 0
          OR active_partitions = 0
        THEN 'UNKNOWN_PROGRESS'
        ELSE 'WATERMARK_AVAILABLE'
    END AS progress_status
FROM assessment;
```

**Important limitation:** this query inspects only partitions that **already have progress rows**. Cross-check against an **expected partition registry/manifest** to catch partitions that have never reported. If 2 partitions are present when 3 are expected, the query cannot detect the missing partition on its own.

Never take the min watermark over an **incomplete partition set**, and never ignore a slow partition as unverified idle. Also check the freshness of `observed_at` so stale watermarks are not mistaken for stream health.

## 16. SQL: Reconciling Raw, Side Output, and Final Window Facts

### 16.1. Late Rate Must Be Computed Over Classified Unique Events

```sql
WITH w AS (
    SELECT
        event_id,
        amount_minor,
        DATE_BIN(
            INTERVAL '5 minutes',
            event_at,
            TIMESTAMPTZ '2026-01-01T00:00:00Z'
        ) AS window_start,
        arrival_watermark
    FROM dq_stream_event
    WHERE stream_id = 'orders'
),
classified AS (
    SELECT
        *,
        CASE
            WHEN arrival_watermark IS NULL
                THEN 'UNKNOWN'
            WHEN arrival_watermark >=
                window_start + INTERVAL '7 minutes'
                THEN 'TOO_LATE'
            WHEN arrival_watermark >=
                window_start + INTERVAL '5 minutes'
                THEN 'LATE_WITHIN_GRACE'
            ELSE 'WINDOW_OPEN'
        END AS status
    FROM w
)
SELECT
    window_start,
    COUNT(*) AS raw_unique_events,
    COUNT(*) FILTER (
        WHERE status = 'WINDOW_OPEN'
    ) AS window_open_events,
    COUNT(*) FILTER (
        WHERE status = 'LATE_WITHIN_GRACE'
    ) AS late_within_grace_events,
    COUNT(*) FILTER (
        WHERE status = 'TOO_LATE'
    ) AS too_late_events,
    COUNT(*) FILTER (
        WHERE status = 'UNKNOWN'
    ) AS unknown_events,
    ROUND(
        COUNT(*) FILTER (
            WHERE status = 'TOO_LATE'
        )::NUMERIC / NULLIF(COUNT(*),0),
        6
    ) AS too_late_share
FROM classified
GROUP BY window_start
ORDER BY window_start;
```

W0 result: `raw=4`, `window_open=2`, `within_grace=1`, `too_late=1`, `unknown=0`, `too_late_share=0.25`.

**Do not use this simplified query to legitimize invalid clock timestamps**; production must reuse the **same standard classification from Section 13**, including `INVALID_CLOCK`, contract versions, and idempotent raw identities. Never define diverging disposition logic in two places without versioning.

### 16.2. Table of Events Published by Revision

```sql
CREATE TABLE dq_stream_published_window_event (
    stream_id TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    event_id TEXT NOT NULL,
    amount_minor NUMERIC(20,0),
    revision BIGINT NOT NULL,
    published_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (stream_id, window_start, event_id),
    CHECK (revision > 0)
);
```

This is the **current per-event projection** for the window, not a revision audit log. A separate publication version audit table must be maintained; the `PRIMARY KEY` here prevents an event from being added **twice** to the same window during retries. New revisions must apply updates via transactions/conditional upserts.

### 16.3. Reconciling Accepted Event Keys Against Published Keys

This example uses the same policy as Section 13; accepted includes WINDOW_OPEN and LATE_WITHIN_GRACE.

```sql
WITH accepted AS (
    SELECT
        e.stream_id,
        DATE_BIN(
            INTERVAL '5 minutes',
            e.event_at,
            TIMESTAMPTZ '2026-01-01T00:00:00Z'
        ) AS window_start,
        e.event_id,
        e.amount_minor
    FROM dq_stream_event AS e
    WHERE e.stream_id = 'orders'
      AND e.arrival_watermark IS NOT NULL
      AND e.event_at <= e.received_at
          + INTERVAL '30 seconds'
      AND e.arrival_watermark <
        DATE_BIN(
            INTERVAL '5 minutes',
            e.event_at,
            TIMESTAMPTZ '2026-01-01T00:00:00Z'
        ) + INTERVAL '7 minutes'
),
fact AS (
    SELECT
        stream_id, window_start, event_id, amount_minor
    FROM dq_stream_published_window_event
    WHERE stream_id = 'orders'
),
diff AS (
    SELECT
        COALESCE(a.window_start, f.window_start)
            AS window_start,
        CASE
            WHEN a.event_id IS NULL
                THEN 'FACT_WITHOUT_ACCEPTED'
            WHEN f.event_id IS NULL
                THEN 'ACCEPTED_NOT_PUBLISHED'
            WHEN a.amount_minor IS DISTINCT FROM f.amount_minor
                THEN 'VALUE_MISMATCH'
            ELSE 'MATCH'
        END AS result
    FROM accepted a
    FULL OUTER JOIN fact f
      ON f.stream_id = a.stream_id
     AND f.window_start = a.window_start
     AND f.event_id = a.event_id
)
SELECT
    window_start,
    COUNT(*) FILTER (
        WHERE result = 'ACCEPTED_NOT_PUBLISHED'
    ) AS accepted_without_fact,
    COUNT(*) FILTER (
        WHERE result = 'FACT_WITHOUT_ACCEPTED'
    ) AS fact_without_accepted,
    COUNT(*) FILTER (
        WHERE result = 'VALUE_MISMATCH'
    ) AS value_mismatch_keys
FROM diff
GROUP BY window_start
ORDER BY window_start;
```

If published data contains exactly E101/E102/E103 with matching amounts, all three mismatch counts for W0 are 0. **Do not add E104 to the fact table** before an approved post-final **restatement**. If the consumer is an order state table with multiple CDC versions per order, do not apply a 1-event→1-fact model as shown here; reconcile by entity version/lineage instead.

### 16.4. Storing Revisions to Prevent "Double Counting"

```sql
-- Pseudopattern: update the current projection row using
-- a higher revision rather than INSERTing alongside the old row.
INSERT INTO dq_stream_published_window_event (
    stream_id, window_start, event_id,
    amount_minor, revision, published_at
)
VALUES (
    'orders',
    '2026-12-10T10:00:00Z',
    'E103', 150000, 2, NOW()
)
ON CONFLICT (stream_id, window_start, event_id)
DO UPDATE SET
    amount_minor = EXCLUDED.amount_minor,
    revision = EXCLUDED.revision,
    published_at = EXCLUDED.published_at
WHERE dq_stream_published_window_event.revision
      < EXCLUDED.revision;
```

**Do not treat this snippet as full exactly-once.** If the same revision is retried with a **different** payload, the `<` predicate ignores the change without alerting. Production must compare payload fingerprints and raise **REVISION_CONFLICT**, while recording an append-only publication audit, using outbox/transactions, and checking consumer publication versions.

## 17. Java 17+: Window Classification and Source-Versioned State Updates

The Java example below deliberately separates two behaviors:

1. **Event-time window classification** using the stored watermark, not the current clock.
2. **Current entity state updates** using monotonically increasing `sourceVersion`, with idempotency by `eventId/payloadHash`.

This is an **in-memory single-stream simulation** to study contract application. In multi-worker production systems, unique constraints, transactions, checkpoints, and coordinated state stores are required; a `HashMap` is not proof of distributed exactly-once.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public final class StreamLateAndReorderGate {
    enum WindowState {
        WINDOW_OPEN, LATE_WITHIN_GRACE,
        TOO_LATE, INVALID_CLOCK, UNKNOWN_WATERMARK
    }

    record StreamEvent(
        String eventId, String entityId,
        long sourceVersion,
        Instant eventAt, Instant receivedAt,
        String payloadHash
    ) {}

    record Classification(
        WindowState state,
        Instant windowStart,
        Instant windowEnd,
        Instant finalBoundary,
        boolean behindWatermark,
        long arrivalLagSeconds
    ) {}

    static Classification classify(
            StreamEvent event, Instant watermark,
            Duration grace, Duration maxFutureSkew) {
        Objects.requireNonNull(event);
        Objects.requireNonNull(event.eventAt());
        Objects.requireNonNull(event.receivedAt());
        Objects.requireNonNull(grace);
        Objects.requireNonNull(maxFutureSkew);
        if (grace.isNegative() || maxFutureSkew.isNegative())
            throw new IllegalArgumentException(
                "Negative policy duration"
            );

        // UTC 5-minute tumbling window, origin at Unix epoch.
        long startSeconds = Math.floorDiv(
            event.eventAt().getEpochSecond(), 300L
        ) * 300L;
        Instant start = Instant.ofEpochSecond(startSeconds);
        Instant end = start.plus(Duration.ofMinutes(5));
        Instant finalBoundary = end.plus(grace);

        long lag = Duration.between(
            event.eventAt(), event.receivedAt()
        ).getSeconds();

        if (watermark == null)
            return new Classification(
                WindowState.UNKNOWN_WATERMARK,
                start, end, finalBoundary, false, lag
            );

        boolean behind = event.eventAt().isBefore(watermark);
        if (event.eventAt().isAfter(
                event.receivedAt().plus(maxFutureSkew)))
            return new Classification(
                WindowState.INVALID_CLOCK,
                start, end, finalBoundary, behind, lag
            );

        WindowState state;
        if (!watermark.isBefore(finalBoundary))
            state = WindowState.TOO_LATE;
        else if (!watermark.isBefore(end))
            state = WindowState.LATE_WITHIN_GRACE;
        else
            state = WindowState.WINDOW_OPEN;

        return new Classification(
            state, start, end, finalBoundary, behind, lag
        );
    }

    static final class VersionedEntityProjection {
        // Demo in-memory; real implementation uses DB transactions.
        private final Map<String, String> hashByEvent = new HashMap<>();
        private final Map<String, String> ownerByEntityVersion =
            new HashMap<>();
        private final Map<String, Long> currentVersion =
            new HashMap<>();
        private final Map<String, Long> largestObservedVersion =
            new HashMap<>();

        record ApplyResult(
            String status,
            boolean outOfOrderBySourceVersion,
            Long currentVersion
        ) {}

        ApplyResult apply(
                StreamEvent event, Classification c) {
            if (event.eventId() == null || event.eventId().isBlank()
                    || event.entityId() == null
                    || event.entityId().isBlank()
                    || event.payloadHash() == null
                    || event.payloadHash().isBlank()
                    || event.sourceVersion() < 0)
                return new ApplyResult("INVALID_IDENTITY", false,
                    currentVersion.get(event.entityId()));

            String existingHash = hashByEvent.get(event.eventId());
            if (existingHash != null) {
                return new ApplyResult(
                    existingHash.equals(event.payloadHash())
                        ? "DUPLICATE_NOOP"
                        : "BLOCK_PAYLOAD_CONFLICT",
                    false, currentVersion.get(event.entityId())
                );
            }

            String versionKey = event.entityId()
                + "#" + event.sourceVersion();
            String priorOwner = ownerByEntityVersion.get(versionKey);
            if (priorOwner != null
                    && !priorOwner.equals(event.eventId()))
                return new ApplyResult(
                    "BLOCK_VERSION_CONFLICT", false,
                    currentVersion.get(event.entityId())
                );

            Long priorMax = largestObservedVersion.get(
                event.entityId()
            );
            boolean reordered = priorMax != null
                && event.sourceVersion() < priorMax;

            hashByEvent.put(event.eventId(), event.payloadHash());
            ownerByEntityVersion.put(versionKey, event.eventId());
            largestObservedVersion.merge(
                event.entityId(), event.sourceVersion(),
                Math::max
            );

            if (c.state() == WindowState.TOO_LATE)
                return new ApplyResult(
                    "SIDE_OUTPUT_TOO_LATE", reordered,
                    currentVersion.get(event.entityId())
                );
            if (c.state() != WindowState.WINDOW_OPEN
                    && c.state() != WindowState.LATE_WITHIN_GRACE)
                return new ApplyResult(
                    "QUARANTINE_OR_UNKNOWN", reordered,
                    currentVersion.get(event.entityId())
                );

            Long old = currentVersion.get(event.entityId());
            if (old != null && event.sourceVersion() <= old)
                return new ApplyResult(
                    "STALE_VERSION_NOOP", reordered, old
                );

            currentVersion.put(
                event.entityId(), event.sourceVersion()
            );
            return new ApplyResult(
                "APPLIED", reordered, event.sourceVersion()
            );
        }
    }

    static StreamEvent event(
            String id, String entity, long version,
            String eventTime, String receivedTime) {
        return new StreamEvent(
            id, entity, version,
            Instant.parse(eventTime),
            Instant.parse(receivedTime), "hash-" + id
        );
    }

    public static void main(String[] args) {
        Duration grace = Duration.ofMinutes(2);
        Duration skew = Duration.ofSeconds(30);

        StreamEvent e101 = event(
            "E101","O101",1,
            "2026-12-10T10:01:00Z",
            "2026-12-10T10:01:05Z"
        );
        StreamEvent e102 = event(
            "E102","O102",1,
            "2026-12-10T10:04:20Z",
            "2026-12-10T10:04:22Z"
        );
        StreamEvent e103 = event(
            "E103","O103",1,
            "2026-12-10T10:02:40Z",
            "2026-12-10T10:05:50Z"
        );
        StreamEvent e104 = event(
            "E104","O104",1,
            "2026-12-10T10:03:30Z",
            "2026-12-10T10:07:15Z"
        );

        StreamEvent[] data = {e101,e102,e103,e104};
        String[] watermarks = {
            "2026-12-10T10:00:40Z",
            "2026-12-10T10:03:55Z",
            "2026-12-10T10:05:15Z",
            "2026-12-10T10:07:05Z"
        };

        VersionedEntityProjection projection =
            new VersionedEntityProjection();
        for (int i = 0; i < data.length; i++) {
            Classification c = classify(
                data[i], Instant.parse(watermarks[i]),
                grace, skew
            );
            VersionedEntityProjection.ApplyResult result =
                projection.apply(data[i], c);
            System.out.println(
                data[i].eventId() + ": "
                + c.state() + ", lag=" + c.arrivalLagSeconds()
                + "s, " + result.status()
            );
        }
        // E101: WINDOW_OPEN, lag=5s, APPLIED
        // E102: WINDOW_OPEN, lag=2s, APPLIED
        // E103: LATE_WITHIN_GRACE, lag=190s, APPLIED
        // E104: TOO_LATE, lag=225s, SIDE_OUTPUT_TOO_LATE

        // CDC ordering demo: version 12 arrives before version 11.
        StreamEvent u12 = event(
            "U12","O9",12,
            "2026-12-10T10:06:00Z",
            "2026-12-10T10:06:05Z"
        );
        StreamEvent u11 = event(
            "U11","O9",11,
            "2026-12-10T10:05:00Z",
            "2026-12-10T10:06:10Z"
        );
        Classification c12 = classify(
            u12, Instant.parse("2026-12-10T10:05:00Z"),
            grace, skew
        );
        Classification c11 = classify(
            u11, Instant.parse("2026-12-10T10:05:30Z"),
            grace, skew
        );

        System.out.println(projection.apply(u12,c12).status());
        // APPLIED (current O9 version=12)
        System.out.println(projection.apply(u11,c11).status());
        // STALE_VERSION_NOOP (current remains version=12)
        System.out.println(projection.apply(u12,c12).status());
        // DUPLICATE_NOOP (retry with same event/hash)
    }
}
```

### 17.1. Limitations of the Java Example

1. `VersionedEntityProjection` tracks only the current version, not the entity's payload/status; production must update state **atomically** by source version with unique keys and outbox.
2. `hashByEvent` simulates deduplication, yet **does not store raw bytes**. Production must persist immutable events, cryptographic hashes, and check versions/tenant namespaces.
3. For too-late events, `SIDE_OUTPUT_TOO_LATE` is only a status; it must be **durably persisted to a quarantine/late queue** with owner, TTL, idempotent replay, and links to affected publications.
4. The source-version reorder flag **does not replace** per-partition event-time disorder metrics; they measure two different things.
5. `classify` does not validate partition watermark monotonicity, compatible progress snapshots, schemas, or event-time trust; those are **external preflight checks**.
6. `getSeconds` truncates to whole seconds when computing lag; milli/microsecond SLAs must store full `Duration` or high-precision timestamp differences.
7. If an event carries a newer source version yet belongs to an already finalized window, separate policies are needed for entity current state vs. window restatement; the code intentionally **does not mutate** current state from a too-late event.
8. This code does not run Spark/Flink/Kafka or create real timers; architectural correctness requires mapping these transitions to frameworks and sinks with revision semantics.

## 18. Quality Gates for Streams and Consumers

### 18.1. Hard and Soft Conditions

| Gate | Finance Settlement | Provisional Ops Dashboard |
|---|---|---|
| Payload identity/hash conflict | **0, BLOCK** | **0, BLOCK** |
| Missing source events per manifest | **Disallowed** | Allowed under approved limits |
| Too-late event in finalized period | Requires fix/restatement before settlement | Publishable with disclaimer, owner, expiry |
| Stale CDC version overwrites newer | **0, BLOCK** | **0, BLOCK** |
| Duplicate business event on sink retry | **0, BLOCK** | **0, BLOCK** |
| Accepted→published key/value mismatch | **0, BLOCK** | **0, BLOCK** |
| Missing watermark/partition evidence | **UNKNOWN**, hold publication | **UNKNOWN** if required to interpret window |
| Late-within-grace event | Accepted per policy, subject to deadline | Can update aggregate revision |
| Publication SLA breached | **BLOCK** if deadline is mandatory | WARN/BLOCK per consumer |
| Provisional revision/limitations | Disallowed for official settlement | Allowed with banner, owner, TTL |

**A low late rate does not grant publication clearance by itself.** One high-value event dropped after finalization can pose greater risk than thousands of small delayed events. Measure **business impact** when reliable source values exist; never default missing events' value to 0.

### 18.2. Reasoned Operational Statuses

| Status | Conditions |
|---|---|
| `PASS` | Sufficient evidence, valid watermark/finality, reconciliation and hard rules pass |
| `READY_WITH_LIMITATIONS` | Policy-permitted gaps exist; restricted by consumer/field/period with enforced disclosure/expiry |
| `BLOCK` | Confirmed violation: payload conflict, duplicate write, stale overwrite, wrong key/amount, hard SLA breach |
| `UNKNOWN` | Missing watermark/manifest/source truth, unknown partition health, window not yet final per policy |
| `QUARANTINED_LATE` | Too-late event durably persisted awaiting investigation/restatement |
| `RESTATED` | A new publication superseded an old version with audit and approval |

Never apply `NULL→0` to turn a missing watermark into "0 too-late events." A stream unable to measure its late rate must be evaluated as **UNKNOWN_METRIC**, not passing 100%.

### 18.3. Three Stream Checkpoints

```text
CP1 RECEIPT
  source offsets/manifest, unique identity,
  event_at type/timezone, arrival lag,
  raw hash, partition progress
             │
             ▼
CP2 STREAM PROCESSING
  window selection, captured watermark,
  grace policy, source version ordering,
  accepted vs too-late vs invalid/unknown,
  side outputs and revision audit
             │
             ▼
CP3 PUBLICATION
  key/value reconciliation, revision/upsert,
  finality evidence, consumer deadline,
  access/purpose, publication version,
  correction/restate acknowledgment
```

**CP1 PASS does not prove W is final. Complete CP2 classification does not prove CP3 emitted properly. CP3 matching accepted does not prove no too-late events were excluded from the result.** Preserve reasons/counters across all three checkpoints plus a consumer-specific readiness decision.

## 19. Strategies for Handling Late Events

### 19.1. Four Common Policies

1. **Drop with audit:** suitable only when consumers tolerate post-deadline loss. Still persist source/late side outputs and track dropped counts; never delete without a trace.
2. **Late updates within grace:** update aggregate/state via stably keyed revisions; consumers understand upserts/deltas/retractions.
3. **Side output + compensating replay:** route too-late events to a durable queue, diagnose root causes, and recompute historical windows in a new run.
4. **Wait longer before finalizing:** increases publication latency to reduce too-late rates, affecting SLAs and state footprint.

No option is universally superior: **latency, completeness, correctness, state storage, and tolerance for revised figures** form tradeoffs requiring owner sign-off.

### 19.2. Upsert, Retraction, and Exactly-Once Effect

If the initial aggregate is **2**, and a late event increases it to **3**:

- **Upsert/replacement:** write `(window=W0, revision=2, count=3)` replacing `revision=1,count=2`.
- **Delta:** emit an adjustment `+1` with an idempotency key.
- **Retraction:** cancel the old contribution before applying the new result, when supported by the framework/sink.

Never send **count=2** and then **count=3** into a system that blindly runs `SUM`, yielding 5. For retries, enforce **unique publication keys, monotonic revisions, and transactions/outbox**; identical revisions with differing contents must raise **REVISION_CONFLICT**.

### 19.3. When Events Arrive After Final

A too-late event should retain at least:

```text
event_id, entity_id, raw_payload_ref/hash
event_at, received_at, arrival_watermark
window_start/end, final_boundary, policy_version
reason = TOO_LATE_AFTER_FINAL
source_partition/offset/version
affected_publication_version
owner, severity, retry/restate_plan_id
assessed_at, evidence_ref
```

If a consumer requires strict completeness, **BLOCK or restate** before official use. If dashboards permit provisional numbers, disclose **excluded event counts, known impact, revision, expiry, owner, and update plan**.

### 19.4. Replaying With Different Watermarks Can Change Conclusions

Given the same raw event, replaying under a newer watermark may classify it as too late even if it was originally on time. Thus distinguish:

- **Recompute historical result:** use the **captured watermark/policy version** or deterministically reconstruct progress per run.
- **Reassessment under new policy:** create a new run/version and explain differences.
- **Restatement:** publish an approved correction; never delete past decisions.

Never compare two runs with differing watermarks/policies and claim the stream "improved" just because the too-late rate dropped.

## 20. Incident Observation and Root-Cause Handling

### 20.1. Warning Signs

| Symptom | Hypothesis | Check |
|---|---|---|
| Too-late spikes after deploy | Fast-forwarded watermark, clock skew, or changed partition routing | Compare code/config/WM history and raw event times |
| Watermark stalled | Unmarked idle partition, congested connector | Per-partition progress, heartbeats, backlog |
| Per-entity out-of-order spikes | CDC reordering, multiple partitions, inconsistent source versions | Source sequences, key routing, offsets |
| Revision count surges | Overly wide grace or unstable source | Window revision history and source lag |
| Aggregate counts doubled | Sink sums replacements as deltas | Unique window key/revision and outbox |
| Zero late events yet high lag | Ingestion stopped/missing manifest, no events to measure | Expected events, heartbeats, source coverage |
| Current status reverts from PAID to PENDING | Stale update overwrote newer state | Source version/order guards |
| Good p95 latency yet Finance misses cutoff | Equating p95 with hard deadlines | Consumer cutoffs and late publications |
| Side-output backlog ages up | Missing owner or failing replays | Quarantine queue age, retries/incidents |
| Many future events | Timezones, device clocks, producer timestamp contracts | Clock-skew policy and raw examples |

### 20.2. Incident Response Runbook

1. **Scope the incident:** stream, tenant, partitions, windows, source snapshots, consumers, failure start time.
2. **Freeze evidence:** raw deliveries, event IDs/hashes, offsets, event/receipt timestamps, watermark history, and publication revisions.
3. **Isolate root cause:** true lateness, clock anomalies, stalled partitions, CDC reordering, duplicates, missing source data, bad mapping, or sink bugs.
4. **Contain harmful impact:** pause settlement or retract bad publications without deleting raw data.
5. **Measure blast radius:** too-late unique events, accepted key gaps, source manifest gaps, affected amounts/currencies/tenants.
6. **Verify configuration:** watermark strategy, idle detection, grace, state TTL, retry/offset commits, and policy version.
7. **Dry-run correction:** use an immutable snapshot, compare old vs. new by keys and amounts; check revisions and current versions.
8. **Approve recovery:** owner/consumer signs off on replay/restatement, effective date, and limitations.
9. **Idempotent replay:** new version, block stale source version overwrites; audit side outputs.
10. **Reconcile:** source→raw, raw→accepted/side-output/quarantine, accepted→published, event/entity versions and values.
11. **Notify consumers:** who read stale data, which publication is superseded, and new deadlines/limitations.
12. **Regression tests + monitoring:** test window/grace boundaries, watermark regression, duplicate deliveries, stale CDC, and replay/idempotency; close the incident once evidence passes.

### 20.3. Do Not "Cure" Too-Late Events by Extending Grace Indefinitely

Extending grace can lower **recorded** too-late counts, yet it:

- Delays finalization and grows state storage.
- Increases revision counts, causing reports to mutate longer.
- Does not fix missing source data or clock skew.
- Can push publication past consumer deadlines.
- Leaves thresholds arbitrary when expected source populations are unknown.

Analyze **arrival lag and late-to-window distributions by cohort, partition, and peak hours**, evaluate consumer risk, and backtest new policies on identical raw history before changing production.

## 21. Practice Exercises With Solutions

### 21.1. Exercise A — Classifying Four Events

Given `W0=[10:00,10:05)`, grace `2 minutes`, and data:

```text
E101 event=10:01:00, received=10:01:05, WM=10:00:40
E102 event=10:04:20, received=10:04:22, WM=10:03:55
E103 event=10:02:40, received=10:05:50, WM=10:05:15
E104 event=10:03:30, received=10:07:15, WM=10:07:05
```

**Tasks:** (1) Compute arrival lag per event. (2) Classify window dispositions. (3) State which events belong to final W0 without restatement.

**Solution A:**

- Arrival lags are **5, 2, 190, 225 seconds** respectively.
- Window dispositions: **WINDOW_OPEN, WINDOW_OPEN, LATE_WITHIN_GRACE, TOO_LATE**.
- Final W0 contains **E101, E102, E103**, count **3**; **E104** routes to side output with raw/evidence and can be added only through an approved restatement.

### 21.2. Exercise B — Distinguishing Reordering and Lateness

Received event-time sequence on the same partition:

```text
10:01:00 → 10:04:20 → 10:02:40 → 10:03:30
```

**Questions:**

1. Compared against the **running max of previously seen events**, which events are out-of-order?
2. Which event would `LAG(event_at)` miss?
3. Can you conclude every entity's state was updated erroneously?

**Solution B:** Events **3 and 4** fall below the running max `10:04:20`; `LAG` catches only event 3 dropping below `10:04:20`, whereas event 4 rises above `10:02:40`, so **`LAG` misses event 4**. You cannot conclude state corruption if events belong to different entities; check **per-entity source sequence**.

### 21.3. Exercise C — Watermark and Grace Boundaries

`W=[10:00,10:05)`, `G=2 minutes`. Evaluate the watermark right before receiving an event with `event_at=10:03`:

1. `WM=10:04:59.999`.
2. `WM=10:05:00.000`.
3. `WM=10:06:59.999`.
4. `WM=10:07:00.000`.
5. `WM=NULL`.

**Solution C:** (1) **WINDOW_OPEN**; (2) and (3) **LATE_WITHIN_GRACE**; (4) **TOO_LATE**; (5) **UNKNOWN_WATERMARK**. An event at exactly `event_at=10:05:00` must belong to **W1**, not W0.

### 21.4. Exercise D — Which Denominator Measures What?

Source manifest for W0 confirms **4 unique events**. Raw received all 4; 3 were admitted into the window, 1 was too late and written to side output. The published final window contains exact keys for the 3 events.

**Tasks:** Compute receipt coverage, decision coverage, too-late share, and published/expected coverage. Why is output reconciliation PASS insufficient for Finance?

**Solution D:**

```text
Receipt coverage       = 4/4     = 100%
Decision coverage      = (3+1)/4 = 100%
Too-late share         = 1/4     = 25%
Published/expected     = 3/4     = 75%
Accepted↔published keys = 3↔3    = matched
```

Output matches **what the policy admitted after excluding too-late**, yet for Finance requiring all four events it remains **NOT_READY**. E104 must be corrected/restated per contract and the new publication verified.

### 21.5. Exercise E — Out-of-Order CDC Updates

`U12(entity=O9,version=12,status=PAID)` arrives before `U11(version=11,status=PENDING)`.

**Questions:**

1. What should the final current state be?
2. Should raw U11 be completely discarded?
3. When two events with different IDs both claim `version=12` with differing payloads, how should it be handled?
4. Can offsets across two different partitions serve as a global source sequence?

**Solution E:** Retain **version 12, status PAID** in current state; U11 is **STALE_VERSION_NOOP**, preserving raw/audit. Two distinct event IDs claiming the same version with conflicting payloads trigger **BLOCK_VERSION_CONFLICT**. Never use cross-partition offsets as a global ordering key; rely on source-defined version/LSN/sequence.

### 21.6. Exercise F — Three-Partition Watermark

Three partitions report watermarks `10:07:10`, `10:06:40`, and `10:03:00`. P2 has had no recent traffic yet lacks **idle evidence**.

**Tasks:**

1. What is the safe effective watermark under the min-active policy?
2. Can W0 finalize at `WM≥10:07`?
3. If P2 is marked idle with valid evidence, what is the effective WM?
4. When P2 resumes with older events, what must happen?

**Solution F:** (1) **10:03:00**, (2) **cannot finalize yet**. If P2 is excluded under a **valid idle policy**, effective WM becomes **min(10:07:10,10:06:40)=10:06:40**, still **below 10:07**. When P2 resumes, persist watermark/idle history and handle late events via grace/side-output/restatement; never drop events silently.

### 21.7. Exercise G — Double-Counting Aggregate Revisions

Window W0 emits `revision1,count=2` followed by `revision2,count=3`. A sink runs `SUM` over all incoming messages and reports `count=5`.

**Tasks:** Identify the bug and two fixes; if revision 2 is retried, how do you avoid inflating the count?

**Solution G:** The sink treated **two superseding revisions** as two additive transactions. Fix by using **upserts keyed by `(window,revision)` replacing prior revisions in the current projection**, or emit **deltas +1 / retractions -2 then +3** as understood by the consumer. Protect retries with **idempotency keys, monotonic revisions, payload fingerprints, and transactions/outbox**; same revision with differing content must BLOCK.

### 21.8. Exercise H — Late Arrivals or Data Not Arriving?

A connector receives zero events for 20 minutes; the dashboard reports **too-late-rate=0%**, while the source emits heartbeats and expected event counts continue rising.

**Tasks:** Can timeliness be declared PASS? What must be investigated?

**Solution H:** **No.** A 0% rate can simply mean **zero observed events were available to classify**. Check expected-vs-observed source coverage, heartbeats, connector/broker offsets, partition progress, watermark lag, source outages, and backlogs. Without expected denominators/manifests or sufficient stream evidence, classify as **UNKNOWN/NOT_READY** per policy rather than PASS.

### 21.9. Exercise I — Designing a Runbook for a Too-Late Spike

Post-deployment, the too-late rate jumps from 0.1% to 8%. Some producers sent timestamps 2 hours in the future; the watermark surged and most normal events went to the side output.

**Task:** Propose at least eight safe recovery steps.

**Reference Solution I:**

1. Freeze deployment/watermark configuration, partition offsets, source samples, and impacted publication versions.
2. Compare source event times vs. broker receipt vs. processing times and timezones.
3. Identify producers/tenants emitting future timestamps and check clock-skew bounds.
4. Inspect per-partition watermark timelines, separating leaps from idle/backpressure.
5. Prevent unverified timestamps from further advancing watermarks under an owner-approved policy.
6. Preserve raw data, side outputs, and source manifests; do not DROP late events.
7. Build a replay plan for affected windows, pin input/policy versions, and dry-run event counts/amounts.
8. Obtain consumer owner sign-off to restate; never overwrite old finals silently.
9. Run idempotent replays with new revisions, source version guards, and outbox.
10. Reconcile source→raw→side/accepted→published by event/entity keys and values.
11. Notify consumers that read incorrect publications and emit superseding releases.
12. Add tests for future clocks, watermark leaps, partition idleness, grace boundaries, source outages, and duplicate retries.

### 21.10. Exercise J — Choosing Grace Based on Real SLAs

Consumer A needs reports **within 1 minute after window end**. Consumer B accepts final reports after **10 minutes**. Historical stats show most late events arrive within 2 minutes, with a tail extending to 8 minutes.

**Task:** Should grace=10 minutes be set for both consumers and claim both meet their SLAs?

**Solution J:** **No.** Setting grace=10 minutes lowers too-late counts yet **delays finalization** past Consumer A's deadline. You can deliver a **provisional report** to A within 1 minute with explicit disclosures and update revisions if policy permits; otherwise A needs business fallbacks or reconciliation against another source. Consumer B can use a longer grace and finalize after 10 minutes once all gates pass. Jointly optimize **lateness distributions, state cost, revision churn, consumer deadlines, expected coverage, severity, and correction tolerance**, not `too_late_rate` in isolation.

## 22. Common Pitfalls

| Pitfall | Consequence | Correct Practice |
|---|---|---|
| Bucketing event-time windows by processing time | 10:02 orders arriving at 10:05 land in the wrong period | Window by event time per contract |
| Treating out-of-order as too-late | Drops events still valid within grace | Separate reorder flags from window dispositions |
| Comparing against wall clock instead of watermark | Wrong states during backlogs or reprocessing | Capture arrival watermark |
| Treating grace as an arrival-lag cutoff | Rejects events even before window finalizes | Measure grace from watermark crossing window end |
| Using `LAG` instead of running max for disorder | Misses events still below the highest timestamp seen | Running `MAX(...)` and authoritative order contracts |
| Using cross-partition offsets as total order | Corrupts entity state updates | Source version/LSN or key-consistent routing |
| Updating current state in arrival order | Stale versions overwrite newer state | Monotonic entity versions / CAS |
| Deduplicating by event ID without checking hashes/conflicts | Masks differing payloads | Identity + fingerprint verification |
| Dropping too-late events without audit | Loses data and prevents restatement | Durable side output + reason codes |
| Emitting count revisions and summing all rows | Inflates aggregate totals | Versioned upsert/delta/retraction |
| Ignoring side outputs when CP3 PASSES | Fact matches accepted yet misses source events | Raw→accepted/side-output reconciliation |
| Reporting 0% too-late rate when connector is dead | Misleading clean KPI | Manifest/heartbeat/watermark health checks |
| Taking max partition WM as effective WM | Finalizes before slow partitions arrive | Min active partition WM with idle evidence |
| Marking any quiet partition idle | Drops data during source failures | Idle policies backed by source evidence |
| Letting future timestamps push the watermark | Normal events turn too-late en masse | Clock-skew validation prior to WM update |
| Recomputing historical classifications with current WM | History changes inexplicably | Persisted arrival WM, policy, and run version |
| Treating good p95 latency as hard-deadline compliance | Misses critical settlement cutoffs | Dedicated deadline gates |
| Turning `NULL watermark→0 late` | Missing evidence treated as passing | Return UNKNOWN and check source health |
| Extending grace indefinitely to suppress too-late counts | Inflates state, delays finality, masks bad sources | Multi-objective optimization per consumer |
| Mutating final results without revisions | Breaks auditability, confuses downstream | Publication versions, restatement, notifications |

## 23. Takeaways

**Evaluating late-arriving data and out-of-order events** assesses **timing, ordering, completeness, and state-update correctness** across the same stream. Separate **event time** from **ingestion/processing/publication time**; separate **out-of-order** from **late relative to watermark**, **late within grace**, and **too late after final**; separate **event identity** from **entity source version**. Use verified per-partition watermarks, persist **arrival watermarks**, define versioned half-open windows and grace policies, and never silently drop too-late events or let stale updates overwrite newer state. Reconcile **source manifest → raw unique → accepted/side output/quarantine → published revision**, reporting accurate numerators/denominators, clock skew, watermark lag, duplicates/conflicts, and consumer deadlines. Results are fit for use only when **evidenced, free of hard-gate violations, publication-versioned, and auditable for restatement**.
