# Testing Late, Duplicate, and Replayed Data

A stream processing job passed `schema_valid=true` with zero JSON syntax errors, yet the order count for the 10:00–10:05 window was still wrong after a restart. The culprit could be an event arriving late past the watermark, a retry counted twice, a finalized output mutated without a revision, or a replay under a new policy accidentally overwriting the old publication. None of these discrepancies are caught by data-type checks alone.

The lesson **“Testing Late, Duplicate, and Replayed Data”** belongs to the **Quality Testing** chapter of the **DATA_QUALITY** module. The module evaluates quality across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, alongside hands-on profiling, quality rules and metrics, anomaly detection, record quarantine, pipeline monitoring, and SQL/Java workflows. This lesson focuses on **tests and verification evidence** for three related—but non-synonymous—phenomena: **late events**, **duplicate deliveries**, and **replay/reprocessing**.

> **Principle:** Do not equate **redelivery of an event** with a **new business event**; do not equate a **late event** with an **invalid event**; and do not equate a **successful replay** with **permission to overwrite an already published result**. Tests must declare **expected keys, decisions, amounts, and revisions** up front and verify durable state after retries and crashes.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish event time, receipt time, processing time, watermark, and publication time.
2. Design test scenarios for **WINDOW_OPEN**, **LATE_WITHIN_GRACE**, **TOO_LATE**, **UNKNOWN_WATERMARK**, and **INVALID_CLOCK**.
3. Test window boundaries `[start,end)`, exact equality at `end` and `end+grace`, out-of-order arrivals, and non-monotonic watermarks.
4. Distinguish **duplicate delivery**, **same-ID payload conflict**, **business duplicate**, **CDC stale update**, and **out-of-order event**.
5. Design idempotency guarantees ensuring **one business effect** across multiple delivery attempts, retries, and crashes.
6. Distinguish **exact replay** under identical data/policy from **re-evaluation** under new rules and **restatement** of published results.
7. Build an independent oracle and verify the invariant **source manifest → raw unique → accepted/late/quarantine → fact/publication**.
8. Use PostgreSQL 15+ to seed fixtures, measure retries/conflicts, classify using captured watermarks, reconcile keys/amounts, and test rollback.
9. Write Java 17+ simulations for classification and idempotency independent of transport order.
10. Construct a test matrix, metrics, quality gates, incident runbook, and quantitative exercises with worked answers.

## 2. Three Distinct Problems That Must Be Tested Independently

| Phenomenon | Core question | Example | Do not infer |
|---|---|---|---|
| **Late arrival** | Can the event still enter the window or is it past deadline? | `event_at=10:02:40`, WM on arrival `10:05:15` | Late ≠ corrupt data |
| **Out-of-order** | Did an event arrive after one with a larger timestamp/sequence within scope? | `10:04:20` arrives before `10:02:40` | Out-of-order ≠ duplicate |
| **Duplicate delivery** | How many times was the same event identity delivered? | `E01` at offsets 101 and 107 | Two deliveries ≠ two transactions |
| **Payload conflict** | Same identity, different bytes or meaning? | Same ID `E01`, different hash | Do not blindly pick the latest arrival |
| **Business duplicate** | Two different event IDs representing the same action? | Two charge IDs for one payment reference | Do not infer solely from equal amounts |
| **CDC stale update** | Did an older version arrive after a newer version? | `v11` arrives after `v12` | Arrival order ≠ source version order |
| **Replay** | Reprocessing from checkpoints/raw source for recovery or re-evaluation? | Replay from an older offset | Replay ≠ authority to overwrite publication |
| **Restatement** | Publishing a revision superseding a finalized result? | `window-r2` supersedes `r1` | Parity PASS ≠ automatic publish |

**Tests must include separate assertions for each.** A single event can be both **late** and **out-of-order** without being a duplicate. A retry of an already accepted event can arrive **after the window finality deadline**; the right outcome is still **duplicate no-op**, not creating a new late side output merely because the retry arrived late.

### 2.1. Clocks to Distinguish

For event `e`:

\[
\text{arrival lag}(e)=received\_at-event\_at
\]

\[
\text{processing latency}(e)=processed\_at-received\_at
\]

\[
\text{publication latency}(e)=published\_at-event\_at.
\]

**Event time** assigns the event to its business interval. **Receipt time** measures when the system received it. **Processing time** measures when the operator executed. **Watermark** tracks the operator's event-time progress, not wall clock. **Publication time** marks when outputs are committed/visible to consumers.

If `received_at<event_at` beyond acceptable skew, inspect clock skew or timestamp semantics. Never clamp negative arrival lag to zero and report “arrived on time.”

## 3. Time Contract for Fixture W0

Use a **5-minute tumbling window** in UTC:

\[
W_0=[10{:}00{:}00,\ 10{:}05{:}00)
\]

\[
W_1=[10{:}05{:}00,\ 10{:}10{:}00).
\]

An event occurring at **exactly 10:05:00** belongs to **W1**, not W0. Here `G = 2 minutes` is the **allowed lateness/grace measured against watermark progress past window end**. The finality boundary under policy is:

\[
T_{\mathrm{final}}=end(W_0)+G=10{:}07{:}00.
\]

Evaluate using the **watermark captured immediately before deciding the first delivery of each unique event**:

| Condition | Decision for W0 |
|---|---|
| `watermark<10:05:00` | `WINDOW_OPEN` |
| `10:05:00≤watermark<10:07:00` | `LATE_WITHIN_GRACE` |
| `watermark≥10:07:00` | `TOO_LATE` |
| Watermark NULL / untrusted | `UNKNOWN_WATERMARK`, cannot auto-pass |
| Event time too far in the future vs receipt | `INVALID_CLOCK`, quarantine/investigate |

**Important:** This is a **lesson convention**, not the universal default across all streaming engines. Frameworks differ on whether event time preceding the watermark counts as late and on how triggers, late firings, state cleanup, or side outputs behave. Always map policy to your actual engine and version.

### 3.1. Grace Is Not “Max 120-Second Arrival Lag”

`E03` in the fixture has an arrival lag of 190 seconds, yet is still accepted within grace because the **watermark at 10:05:15 is still before 10:07**. Never write a rule like:

```text
if received_at - event_at > 120 seconds:
    DROP
```

and label it “allowed lateness = 2 minutes”; that rule checks **arrival lag**, not **watermark against the window deadline**.

### 3.2. The Watermark Is Stored Evidence, Not Recomputed Later

If the watermark reaches 11:00 the next day and you re-evaluate a 10:02 event against the current watermark, you will falsely flip historical verdicts to `TOO_LATE`. Always persist `watermark_at_first_decision, watermark_policy_version, source offsets, evaluation_run, partition progress snapshot`.

With multiple partitions, the effective watermark is normally bounded by the **slowest active, trusted partition**; idle partitions may be excluded only under an explicit idle-evidence policy. Never take `MAX(watermark_by_partition)` to finalize early, and never let a bogus timestamp hours in the future advance the watermark without passing a clock-validation gate.

## 4. Running Fixture: Eight Delivery Attempts, Six Event IDs

Source `ORDER_API` emits **six unique business events** in W0 for tenant `T1`. All events use **VND minor units**, and each event ID represents exactly **one contribution**. Source manifest `B1` is closed and verified with `expected_unique_events=6`. Hash values like `h01`... are **fixture labels**, not cryptographic SHA-256 digests of raw bytes.

| Event | Event time UTC | First received UTC | Watermark at first decision | Amount minor VND | Classification |
|---|---|---|---|---:|---|
| **E01** | 10:01:00 | 10:01:05 | 10:00:40 | 100,000 | WINDOW_OPEN |
| **E05** | 10:01:40 | 10:02:00 | 10:01:00 | 50,000 | WINDOW_OPEN |
| **E02** | 10:04:20 | 10:04:22 | 10:03:55 | 200,000 | WINDOW_OPEN |
| **E03** | 10:02:40 | 10:05:50 | 10:05:15 | 150,000 | LATE_WITHIN_GRACE |
| **E06** | 10:04:59 | 10:06:30 | 10:06:20 | 120,000 | LATE_WITHIN_GRACE |
| **E04** | 10:03:30 | 10:07:15 | 10:07:05 | 80,000 | TOO_LATE |

Watermarks in the table were captured **prior to processing each event** and may advance due to other stream events **not listed here**. Do not assume watermarks are derived purely from the running max of these six events.

### 4.1. Two Post-Finality Redeliveries

The source sends **two more valid delivery attempts**:

| Attempt | Event ID | Received | Watermark at retry | Payload hash |
|---|---|---|---|---|
| D07 | E01 | 10:07:30 | 10:07:25 | h01, identical to D01 |
| D08 | E03 | 10:08:00 | 10:07:55 | h03, identical to D04 |

Key checkpoints:

- E01 was already accepted at `WINDOW_OPEN`; E03 was already accepted at `LATE_WITHIN_GRACE`.
- D07/D08 arrive when the watermark is past finality, **but they are retries with identical business event identity and hash**.
- Correct **dedup-before-reclassification** logic returns `DUPLICATE_NOOP` and **does not emit two new TOO_LATE events**.
- If D07 or D08 shared the event ID with a **different payload**, that is `BLOCK_PAYLOAD_CONFLICT`, not a no-op retry.
- Source offsets may differ across retries; **a new offset alone never proves a new event ID**.

### 4.2. Independent Oracle for Fixture B1

```text
source manifest expected unique = 6

receipt:
  delivery_attempts = 8
  unique_event_ids  = 6
  identical_retries = 2
  payload_conflicts = 0

window decisions, first unique events:
  WINDOW_OPEN        = {E01,E05,E02}      count 3
  LATE_WITHIN_GRACE  = {E03,E06}          count 2
  TOO_LATE           = {E04}              count 1

fact:
  accepted unique IDs = {E01,E02,E03,E05,E06}
  published rows      = 5
  accepted total VND  = 620000

durable late side output:
  {E04} amount_minor=80000

raw unique W0 amount = 700000
raw = accepted + too_late = 620000 + 80000
```

**Never sum money across different currencies.** In this fixture everything is in VND so totals add directly; with mixed currencies, reconcile per currency before computing any converted total under an FX contract.

### 4.3. Expected Metrics

\[
\text{receipt coverage}=\frac{6}{6}=100\%
\]

\[
\text{duplicate delivery share}
=\frac{8-6}{8}=25\%
\]

\[
\text{late-within-grace share}
=\frac{2}{6}=33.33\%
\]

\[
\text{too-late share}
=\frac{1}{6}=16.67\%.
\]

**Always state the denominator:** the two redeliveries are **2/8 delivery attempts**, whereas window status is measured over **6 unique events**. Using 8 as the denominator for too-late rate misrepresents the proportion of unique business events affected. These small-fixture percentages are illustrative only, **not production SLA thresholds**.

## 5. Detecting Out-of-Order Is Not the Same as Detecting Lateness

Consider **only unique events**, ordered by first arrival:

```text
E01  event_at=10:01:00  running max before = none
E05  event_at=10:01:40  running max before = 10:01:00
E02  event_at=10:04:20  running max before = 10:01:40
E03  event_at=10:02:40  running max before = 10:04:20
E06  event_at=10:04:59  running max before = 10:04:20
E04  event_at=10:03:30  running max before = 10:04:59
```

Under `event_at < previous_max_event_at` on the same partition, **E03 and E04** are out-of-order: `2/6 ≈ 33.33%`. E06 arrives late within grace yet **is not out-of-order relative to the prior running max**. Never add the two rates together as one error category.

### 5.1. Choosing the Ordering Comparison Scope

- **Per partition + event time:** measures disorder observed by the operator.
- **Per entity + source sequence:** detects stale updates threatening to overwrite newer state.
- **Global across partitions:** generally **has no total order**; never fabricate faults by comparing offsets from different partitions.

Using `LAG(event_at)` compares only against the **single immediately preceding record** and misses events that still trail the **running max** while exceeding their immediate neighbor. When verifying **business-version staleness**, rely on an authoritative source version/LSN, never timestamp alone.

## 6. Identity and Idempotency: Prerequisites for Safe Retries

A delivery record needs at minimum:

```text
tenant_id, source_system, event_id
source_partition, source_offset
producer_event_version / transaction_id (if available)
payload_hash_of_original_bytes
event_at, received_at, watermark_at_decision
schema_version, semantic_version
business_key, source_entity_version (if using CDC)
```

### 6.1. Separating Different Kinds of “Sameness”

| Case | Assessment | Handling |
|---|---|---|
| Same ID, same authoritative payload hash | Valid duplicate delivery | `DUPLICATE_NOOP` |
| Same ID, **different** payload hash | Identity conflict | **BLOCK/QUARANTINE**, never pick last-write-wins |
| Different IDs, same amount/time | Insufficient duplicate evidence | Do not auto-merge |
| Different IDs, same business operation ID | Possible business duplicate | Check business contract and authoritative source |
| Same entity, smaller source version | Stale update | Audit; do not overwrite current state |
| Same ID, different schema version | Possible producer correction or conflict | Requires versioned correction contract and audit |

Never use `SELECT DISTINCT amount,event_at` to deduplicate transactions. Two legitimate orders can share both amount and timestamp; doing so causes **valid data loss**.

### 6.2. Idempotency Keys Must Match the Grain

In this fixture, `(tenant_id,source_system,event_id)` identifies a **business event**. If an event may be adjusted across revisions, design an explicit **event revision identity** and current-projection semantics; never mutate the idempotency key arbitrarily just so retries bypass a unique constraint.

For aggregate sinks, the idempotency key might be `(window,group,event_id,contribution_version)` or a **versioned replacement key**, depending on whether the sink expects **upsert/retraction** or **delta** semantics.

### 6.3. Check Order Matters

```text
RAW DELIVERY ATTEMPT
      │
      ├── authenticate & validate source identity
      ├── check event ID + payload hash against durable registry
      │      ├── same ID/hash → DUPLICATE_NOOP
      │      └── same ID/different hash → PAYLOAD_CONFLICT
      ▼
FIRST UNIQUE EVENT
      │
      ├── validate event time & captured watermark
      ├── classify window disposition
      ├── persist one immutable decision
      ▼
ACCEPTED FACT / TOO-LATE SIDE OUTPUT / QUARANTINE
```

If lateness classification runs **before** durable event ID/hash deduplication, D07/D08 can falsely turn into two `TOO_LATE` records once the watermark passes finality.

## 7. Replay Covers Multiple Distinct Purposes

| Mode | Inputs / policy | Expectation |
|---|---|---|
| **Exact replay** | Same raw snapshot, schema, rules, captured WM, reference versions | Identical decisions, keys, values, and logical output hash |
| **Recovery replay** | Replaying deliveries from an earlier offset after crash | Zero lost or duplicated business effects |
| **Backfill** | Processing previously unprocessed periods | New publication for the new scope without corrupting older scopes |
| **Re-evaluation** | Old raw data under new rule/reference versions | May yield different decisions; record new run & diff |
| **Restatement** | Previously finalized history amended by approval | Issue a **new publication revision** with `supersedes` |
| **CDC rebuild** | Folding source events by source version/LSN | Current state matches oracle regardless of arrival order |
| **Forensic replay** | Reproducing past decisions for investigation | Use historical policy/evidence without mutating source data |

### 7.1. A Correct Replay Does Not Necessarily Emit Additional Rows

An **exact replay** may run to completion and report `REPLAY_PARITY_PASS` while emitting **zero additional fact rows** because those 5 rows already exist. For the active sink, the expectation is:

```text
before retry/replay:
  fact keys = 5
  late output keys = 1
  accepted VND sum = 620000

after retry/replay under identical snapshot/policy:
  fact keys = 5
  late output keys = 1
  accepted VND sum = 620000
  publication revision remains unchanged
  audit attempts/run logs may increase
```

### 7.2. Replaying with Today's Watermark Changes Outcomes

If you use **today's current watermark** to reclassify E01–E06, every event time in W0 will become `TOO_LATE`. That breaks **reproducibility** of published decisions.

- **Exact replay:** preserve/restore the **original first-decision watermark**, policy version, and input sequence.
- **Re-evaluation:** intentionally apply a different policy, recording a new evaluation ID and reasons.
- **Restatement:** emit an approved new revision when consumers must see updated data.

Never use a re-evaluation under a new policy to silently overwrite an earlier run's decisions.

### 7.3. Do Not Confuse “Same Data” with “Same Source Cutoff”

If a raw snapshot gains late events a day later, that snapshot is **no longer identical** to what the stream saw prior to finality. Deterministic replay comparisons require **pinning the source event set / high-water mark, captured watermark progress, rule/reference versions, and time semantics**. Intentionally recomputing over a fuller end-of-period raw snapshot is a **restatement candidate** or completeness audit, not an exact replay test.

## 8. Invariants to Verify After Every Run

For a **unique** raw set `R`, with decision sets `A` (accepted), `L` (too-late), `Q` (quarantined-invalid), and `U` (unknown/not assessed):

\[
|R|=|A|+|L|+|Q|+|U|
\]

when categories are **mutually exclusive** and every unique event holds exactly one **current decision in that run**. Fixture: `6=5+1+0+0`.

For the target publication's fact keys `F`:

\[
\operatorname{keys}(F)=\operatorname{keys}(A),
\]

and `amount/currency/source` must match per key—not merely in aggregate sum. For late side-output keys `S_L`:

\[
\operatorname{keys}(S_L)=\operatorname{keys}(L).
\]

When a replay makes no contract changes:

\[
\operatorname{canonical\_projection}_{run2}
=
\operatorname{canonical\_projection}_{run1}.
\]

Compare only **business columns and idempotent effects**; metadata such as `assessed_at,attempt_id,log_offset` may differ across runs and must not falsely fail parity checks.

### 8.1. Explicit Numerators and Denominators

- Source receipt: observed unique / manifest expected.
- Duplicate delivery: extra attempts / total delivery attempts.
- Accepted window coverage: accepted unique / raw unique in window.
- Too late: too-late **unique** / eligible raw unique.
- Decision coverage: unique events with a terminal decision / raw unique.
- Fact key parity: missing, extra, and value mismatches keyed by **event key**.
- Replay parity: key/value differences across **two pinned runs**.
- Recovery: extra business effects created after retries — expected **0**.

**Never assign PASS when the denominator is unknown.** If the manifest is unverified, return `UNKNOWN_SOURCE_COMPLETENESS`; never fabricate `COUNT(raw)/COUNT(raw)=100%`.

## 9. Independent Oracle and Test Suite Structure

A realistic test suite includes these layers:

```text
TEST FIXTURE / ORACLE (independently reviewed)
  manifest, raw attempts, expected terminal decisions,
  expected accepted event IDs and amount,
  expected late side output, expected publication revision
            │
            ▼
TEST RUNNER
  real adapter / broker or contract mock
  real PostgreSQL/transaction/outbox in isolated environment
  controllable watermark & crash/failure injection
            │
            ▼
POST-RUN ASSERTIONS
  source unique+conflict counts
  first-arrival decisions & captured watermark
  accepted/late/invalid/unknown keys
  fact values and side-output completeness
  exact replay parity, idempotency, version monotonicity
  consumer readiness separate from test execution
```

**Golden outputs must never be generated by the implementation under test**; if the pipeline has a bug and the oracle invokes the same function, tests turn falsely green. For fixture B1, define the expected decision mapping **before** executing integration tests.

### 9.1. Metadata That Must Be Pinned

```text
test_run_id, test_case_id, code_commit
tenant_id, source_system, source_snapshot_id
source manifest and expected partition inventory
event identity namespace and payload fingerprint
schema_version, rule_version, semantic_version
watermark_strategy_version, grace_duration
captured_watermark_per_first_unique_event
reference_snapshot_id, currency and unit contract
window_start/window_end, evaluation_generation
publication_id, revision, supersedes
expected/actual key sets, reasons and currency totals
test database ID and migration version
```

### 9.2. Unit Tests Differ from Integration Tests

- **Unit test:** classifies a single event given `WM/end/grace` under fixed clocks.
- **Contract test:** validates source event ID, hash, schema, and correction/CDC version.
- **Integration test:** exercises ingestion + real PostgreSQL to verify transactions, uniqueness, and side outputs.
- **Recovery test:** injects faults before/after DB commit and broker retries to verify durable state.
- **End-to-end test:** verifies publication revisions, consumer ACKs, and downstream visibility.
- **Production monitoring:** watches missing sources, stalled watermarks, lateness rates, retry storms, and restatement backlogs.

Never claim transaction safety after running only an in-memory `HashMap`. Still, **in-memory simulations** remain valuable for defining a pure oracle and testing edge boundaries.

## 10. PostgreSQL 15+: Minimal Test Schema

These examples target an **isolated test database**, never production scripts. Use a disposable schema/container, fixed timestamps, and pinned fixtures; **never delete or reset real data**. The DDL stores observed inputs and pipeline outputs, while **actual decisions/facts must be written by the pipeline under test**—never pre-seed golden answers into output tables and claim integration PASS.

### 10.1. Source Manifest and Raw Delivery Log

```sql
CREATE TABLE dq_ltr_manifest (
    batch_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    expected_unique_events BIGINT NOT NULL,
    is_closed BOOLEAN NOT NULL,
    is_verified BOOLEAN NOT NULL,
    CHECK (window_end > window_start),
    CHECK (expected_unique_events >= 0)
);

CREATE TABLE dq_ltr_delivery (
    batch_id TEXT NOT NULL
        REFERENCES dq_ltr_manifest(batch_id),
    attempt_id TEXT NOT NULL,
    partition_id INT NOT NULL,
    source_offset BIGINT NOT NULL,
    event_id TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    watermark_at_arrival TIMESTAMPTZ,
    amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    PRIMARY KEY (batch_id, attempt_id),
    UNIQUE (batch_id, partition_id, source_offset),
    CHECK (partition_id >= 0),
    CHECK (source_offset >= 0),
    CHECK (amount_minor >= 0),
    CHECK (BTRIM(event_id) <> ''),
    CHECK (BTRIM(payload_hash) <> '')
);
```

**Real sources:** `payload_hash` must be computed/verified from immutable raw bytes under a documented hashing and canonicalization policy. Fixture labels like `h01` **are not cryptographic hashes**. Making `(batch_id,event_id)` the PK of the delivery table would fail because retries must be stored; the decision table below holds one active row per unique event in a batch.

### 10.2. Decision, Late Side Output, and Fact Tables

```sql
CREATE TABLE dq_ltr_decision (
    batch_id TEXT NOT NULL REFERENCES dq_ltr_manifest(batch_id),
    event_id TEXT NOT NULL,
    first_attempt_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    watermark_at_decision TIMESTAMPTZ,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    disposition TEXT NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    generation BIGINT NOT NULL,
    PRIMARY KEY (batch_id,event_id),
    CHECK (disposition IN (
        'WINDOW_OPEN',
        'LATE_WITHIN_GRACE',
        'TOO_LATE',
        'UNKNOWN_WATERMARK',
        'INVALID_CLOCK'
    )),
    CHECK (generation > 0),
    CHECK (window_end > window_start)
);

CREATE TABLE dq_ltr_late_output (
    batch_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    watermark_at_decision TIMESTAMPTZ NOT NULL,
    raw_ref TEXT NOT NULL,
    PRIMARY KEY (batch_id,event_id),
    FOREIGN KEY (batch_id,event_id)
        REFERENCES dq_ltr_decision(batch_id,event_id)
);

CREATE TABLE dq_ltr_fact (
    batch_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    publication_revision BIGINT NOT NULL,
    PRIMARY KEY (batch_id,event_id),
    FOREIGN KEY (batch_id,event_id)
        REFERENCES dq_ltr_decision(batch_id,event_id),
    CHECK (publication_revision > 0)
);
```

**Note:** A foreign key from fact to decision **does not automatically ensure** the decision was accepted. Transaction/quality gates must block facts when disposition is `TOO_LATE` or `UNKNOWN`. Likewise, late side outputs must correspond strictly to `TOO_LATE` decisions. Triggers, transaction contracts, or typed state machines can enforce this early, yet post-run assertions remain mandatory.

### 10.3. Publication Revisions and Replay Audit

```sql
CREATE TABLE dq_ltr_publication (
    batch_id TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    revision BIGINT NOT NULL,
    publication_id TEXT NOT NULL UNIQUE,
    supersedes_revision BIGINT,
    event_count BIGINT NOT NULL,
    total_amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    status TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    published_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (batch_id,window_start,revision),
    CHECK (revision > 0),
    CHECK (event_count >= 0),
    CHECK (status IN ('PROVISIONAL','FINAL','RESTATED'))
);

CREATE TABLE dq_ltr_replay_audit (
    run_id TEXT PRIMARY KEY,
    batch_id TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    watermark_policy_version TEXT NOT NULL,
    replay_mode TEXT NOT NULL,
    generation BIGINT NOT NULL,
    approved_by TEXT,
    created_at TIMESTAMPTZ NOT NULL,
    CHECK (replay_mode IN (
        'EXACT','RECOVERY','RE_EVALUATION','RESTATEMENT'
    )),
    CHECK (generation > 0)
);
```

`dq_ltr_publication` is an immutable revision log: never overwrite old revisions in place. A separate **current publication projection** table can expose only the active consumer-selected revision. Delivering a record to a sink twice **must never double-count** aggregates; enforce transactional outboxes and revision-aware consumers.

## 11. SQL: Seeding Six Events and Two Retries

### 11.1. Manifest W0

```sql
INSERT INTO dq_ltr_manifest
VALUES (
    'B1','T1','ORDER_API','source-B1-v1',
    '2026-12-10T10:00:00Z',
    '2026-12-10T10:05:00Z',
    6,TRUE,TRUE
);
```

### 11.2. Eight Delivery Attempts

```sql
INSERT INTO dq_ltr_delivery (
    batch_id,attempt_id,partition_id,source_offset,
    event_id,entity_id,event_at,received_at,
    watermark_at_arrival,amount_minor,currency_code,
    payload_hash
) VALUES
('B1','D01',0,101,'E01','O01',
 '2026-12-10T10:01:00Z','2026-12-10T10:01:05Z',
 '2026-12-10T10:00:40Z',100000,'VND','h01'),
('B1','D02',0,102,'E05','O05',
 '2026-12-10T10:01:40Z','2026-12-10T10:02:00Z',
 '2026-12-10T10:01:00Z', 50000,'VND','h05'),
('B1','D03',0,103,'E02','O02',
 '2026-12-10T10:04:20Z','2026-12-10T10:04:22Z',
 '2026-12-10T10:03:55Z',200000,'VND','h02'),
('B1','D04',0,104,'E03','O03',
 '2026-12-10T10:02:40Z','2026-12-10T10:05:50Z',
 '2026-12-10T10:05:15Z',150000,'VND','h03'),
('B1','D05',0,105,'E06','O06',
 '2026-12-10T10:04:59Z','2026-12-10T10:06:30Z',
 '2026-12-10T10:06:20Z',120000,'VND','h06'),
('B1','D06',0,106,'E04','O04',
 '2026-12-10T10:03:30Z','2026-12-10T10:07:15Z',
 '2026-12-10T10:07:05Z', 80000,'VND','h04'),
-- Same ID/hash retry after window final:
('B1','D07',0,107,'E01','O01',
 '2026-12-10T10:01:00Z','2026-12-10T10:07:30Z',
 '2026-12-10T10:07:25Z',100000,'VND','h01'),
('B1','D08',0,108,'E03','O03',
 '2026-12-10T10:02:40Z','2026-12-10T10:08:00Z',
 '2026-12-10T10:07:55Z',150000,'VND','h03');
```

D07/D08 **do not create new events** because identity and hash match. Their arrival watermarks may be past finality, yet must never overwrite `first-decision watermark`.

## 12. SQL: Testing Receipt Coverage, Conflicts, and Deduplication

### 12.1. Counting Attempts, Unique Events, and Hash Conflicts

```sql
WITH per_id AS (
    SELECT
        batch_id,event_id,
        COUNT(*) AS attempts,
        COUNT(DISTINCT payload_hash) AS hash_variants
    FROM dq_ltr_delivery
    WHERE batch_id='B1'
    GROUP BY batch_id,event_id
),
metrics AS (
    SELECT
        COUNT(*)::BIGINT AS unique_events,
        COALESCE(SUM(attempts),0)::BIGINT AS delivery_attempts,
        COALESCE(SUM(attempts-1),0)::BIGINT AS retry_attempts,
        COUNT(*) FILTER (
            WHERE hash_variants>1
        )::BIGINT AS conflicting_event_ids
    FROM per_id
)
SELECT
    m.expected_unique_events,
    m.is_closed,m.is_verified,
    x.unique_events,
    x.delivery_attempts,
    x.retry_attempts,
    x.conflicting_event_ids,
    CASE
      WHEN NOT m.is_closed OR NOT m.is_verified
        THEN 'UNKNOWN_SOURCE_MANIFEST'
      WHEN x.conflicting_event_ids>0
        THEN 'BLOCK_PAYLOAD_CONFLICT'
      WHEN x.unique_events<>m.expected_unique_events
        THEN 'BLOCK_RECEIPT_COVERAGE'
      ELSE 'PASS_RECEIPT'
    END AS receipt_gate
FROM dq_ltr_manifest AS m
CROSS JOIN metrics AS x
WHERE m.batch_id='B1';
```

Result: `expected=6`, `unique=6`, `attempts=8`, `retry=2`, `conflict=0`, `PASS_RECEIPT`.

**Never deduplicate before checking hash conflicts and then assume all retries are safe.** Two different payloads sharing one event ID must be quarantined and investigated. Even if a source supports official correction versions, the identity/version contract must explicitly govern resolution—never pick `LAST_VALUE` arbitrarily.

### 12.2. Selecting First Delivery Only After the Gate Passes

```sql
WITH first_unique AS (
    SELECT DISTINCT ON (batch_id,event_id)
        batch_id,event_id,attempt_id,
        partition_id,source_offset,
        entity_id,event_at,received_at,
        watermark_at_arrival,
        amount_minor,currency_code,payload_hash
    FROM dq_ltr_delivery
    WHERE batch_id='B1'
    ORDER BY batch_id,event_id,
             received_at,source_offset,attempt_id
)
SELECT *
FROM first_unique
ORDER BY received_at,source_offset;
```

Use `first_unique` **only after confirming zero conflicting hashes, valid tenant/namespace isolation, and a verified manifest**; blindly applying `DISTINCT ON` to “mask” conflicts hides source defects. With concurrent workers, **read, check, and write must execute in a single transaction/snapshot** so a conflicting delivery arriving mid-flight cannot cause a race condition.

### 12.3. Testing Malicious Retries

Try mutating D07 alone to `payload_hash='h01-corrupt'` inside an **isolated fixture**. Expected:

```text
attempts=8
unique_events=6
retry_attempts=2
conflicting_event_ids=1
receipt_gate=BLOCK_PAYLOAD_CONFLICT
no overwrite of E01 accepted fact/decision
raw conflicting attempt preserved
```

Once tested, **roll back or use a fresh fixture**; never alter production raw rows. Also test cases where parsed fields change even if a stub hash stayed equal, since fixture hashes here are only placeholder labels.

## 13. SQL: Classifying Unique Events Using Captured Watermarks

Use `DATE_BIN` for 5-minute tumbling windows. In example `W0`, grace is 2 minutes. `maxFutureSkew = 30 seconds` is a test policy threshold requiring formal versioning and approval in production.

```sql
WITH first_unique AS (
    SELECT DISTINCT ON (batch_id,event_id)
        batch_id,event_id,attempt_id,
        event_at,received_at,
        watermark_at_arrival,
        amount_minor,currency_code
    FROM dq_ltr_delivery
    WHERE batch_id='B1'
    ORDER BY batch_id,event_id,
             received_at,source_offset,attempt_id
),
windowed AS (
    SELECT
        *,
        DATE_BIN(
            INTERVAL '5 minutes',
            event_at,
            TIMESTAMPTZ '2026-01-01T00:00:00Z'
        ) AS window_start
    FROM first_unique
),
classified AS (
    SELECT
        *,
        window_start + INTERVAL '5 minutes'
            AS window_end,
        window_start + INTERVAL '7 minutes'
            AS final_boundary,
        CASE
          WHEN watermark_at_arrival IS NULL
            THEN 'UNKNOWN_WATERMARK'
          WHEN event_at >
               received_at + INTERVAL '30 seconds'
            THEN 'INVALID_CLOCK'
          WHEN watermark_at_arrival >=
               window_start + INTERVAL '7 minutes'
            THEN 'TOO_LATE'
          WHEN watermark_at_arrival >=
               window_start + INTERVAL '5 minutes'
            THEN 'LATE_WITHIN_GRACE'
          ELSE 'WINDOW_OPEN'
        END AS disposition,
        EXTRACT(EPOCH FROM (received_at-event_at))
            AS arrival_lag_seconds
    FROM windowed
)
SELECT
    event_id,attempt_id,window_start,window_end,
    watermark_at_arrival,arrival_lag_seconds,
    disposition
FROM classified
ORDER BY received_at,event_id;
```

Expected per-event decisions:

| Event | First attempt | Lag (s) | Decision |
|---|---|---:|---|
| E01 | D01 | 5 | WINDOW_OPEN |
| E05 | D02 | 20 | WINDOW_OPEN |
| E02 | D03 | 2 | WINDOW_OPEN |
| E03 | D04 | 190 | LATE_WITHIN_GRACE |
| E06 | D05 | 91 | LATE_WITHIN_GRACE |
| E04 | D06 | 225 | TOO_LATE |

**The correct result does not list D07/D08 as two additional decisions.** They are duplicate delivery attempts handled at the receipt/idempotency gate.

### 13.1. Boundary Equality Checks

Test the same `event_at = 10:03` belonging to W0:

| Watermark before processing | Expected |
|---|---|
| 10:04:59.999 | WINDOW_OPEN |
| **10:05:00.000** | LATE_WITHIN_GRACE |
| 10:06:59.999 | LATE_WITHIN_GRACE |
| **10:07:00.000** | TOO_LATE |
| NULL | UNKNOWN_WATERMARK |

Using `>` instead of `>=` at the finality boundary misclassifies an event arriving at exactly `10:07`. For an event with `event_at = 10:05:00`, assign **W1** before comparing against watermarks.

### 13.2. Non-Monotonic Watermark Check

A watermark tied to a single partition and run should be **non-decreasing**:

```sql
WITH wm AS (
    SELECT
        batch_id,partition_id,source_offset,
        watermark_at_arrival,
        LAG(watermark_at_arrival) OVER (
            PARTITION BY batch_id,partition_id
            ORDER BY source_offset
        ) AS prior_watermark
    FROM dq_ltr_delivery
    WHERE batch_id='B1'
)
SELECT *
FROM wm
WHERE watermark_at_arrival IS NOT NULL
  AND prior_watermark IS NOT NULL
  AND watermark_at_arrival<prior_watermark;
```

Clean fixture → **0 rows**. Limitation: offset ordering applies only **within one partition**, and this query **does not verify full progress history or idle epochs**. If the engine resets progress generations after a rebalance, include `progress_epoch`; never diagnose a regression across two distinct epochs.

## 14. SQL: Detecting Out-of-Order Events via Running Maximum

```sql
WITH first_unique AS (
    SELECT DISTINCT ON (batch_id,event_id)
        batch_id,event_id,partition_id,
        source_offset,received_at,event_at
    FROM dq_ltr_delivery
    WHERE batch_id='B1'
    ORDER BY batch_id,event_id,
             received_at,source_offset,attempt_id
),
observations AS (
    SELECT
        *,
        MAX(event_at) OVER (
            PARTITION BY batch_id,partition_id
            ORDER BY received_at,source_offset,event_id
            ROWS BETWEEN UNBOUNDED PRECEDING
                 AND 1 PRECEDING
        ) AS previous_max_event_at
    FROM first_unique
)
SELECT
    event_id,event_at,previous_max_event_at,
    (
      previous_max_event_at IS NOT NULL
      AND event_at<previous_max_event_at
    ) AS out_of_order
FROM observations
ORDER BY received_at,source_offset;
```

Fixture: **E03 and E04** are out-of-order. **E06 is late-within-grace yet not out-of-order** relative to the prior max. This statement holds within the fixture's **single partition**; across multi-partition streams, define an explicit ordering scope and avoid treating broker offsets as a global source version.

## 15. SQL: Verifying Actual Decisions, Late Output, and Facts

Once the runner executes the **real pipeline** on the fixture, `dq_ltr_decision`, `dq_ltr_late_output`, and `dq_ltr_fact` must be **written by the pipeline itself**, never copied from expected tables and reported as an integration PASS.

### 15.1. Per-Key Oracle for Decisions

```sql
WITH expected(event_id,disposition,amount_minor) AS (
    VALUES
      ('E01','WINDOW_OPEN',100000::NUMERIC),
      ('E05','WINDOW_OPEN', 50000::NUMERIC),
      ('E02','WINDOW_OPEN',200000::NUMERIC),
      ('E03','LATE_WITHIN_GRACE',150000::NUMERIC),
      ('E06','LATE_WITHIN_GRACE',120000::NUMERIC),
      ('E04','TOO_LATE', 80000::NUMERIC)
),
actual AS (
    SELECT event_id,disposition,amount_minor
    FROM dq_ltr_decision
    WHERE batch_id='B1'
),
diff AS (
    SELECT
        COALESCE(e.event_id,a.event_id) AS event_id,
        CASE
          WHEN e.event_id IS NULL
            THEN 'EXTRA_DECISION'
          WHEN a.event_id IS NULL
            THEN 'MISSING_DECISION'
          WHEN e.disposition IS DISTINCT FROM a.disposition
            OR e.amount_minor IS DISTINCT FROM a.amount_minor
            THEN 'DECISION_MISMATCH'
          ELSE 'MATCH'
        END AS diff_reason
    FROM expected e
    FULL OUTER JOIN actual a
      ON a.event_id=e.event_id
)
SELECT
    diff_reason,COUNT(*) AS event_count
FROM diff
GROUP BY diff_reason
ORDER BY diff_reason;
```

Expected: a single row `MATCH=6`. If the output reads `MATCH=5, MISSING=1`, the test **FAILS** even though the accepted count might equal 5, because E04 or another decision is missing.

**Additional assertions** can verify `first_attempt_id, captured_watermark, window_start/end, payload_hash, rule_version, generation`; a decision with the right disposition but wrong watermark or revision is **not reproducible**.

### 15.2. Verifying Accepted → Fact by Key, Currency, and Amount

```sql
WITH accepted AS (
    SELECT event_id,amount_minor,currency_code
    FROM dq_ltr_decision
    WHERE batch_id='B1'
      AND disposition IN (
        'WINDOW_OPEN','LATE_WITHIN_GRACE'
      )
),
fact AS (
    SELECT event_id,amount_minor,currency_code
    FROM dq_ltr_fact
    WHERE batch_id='B1'
),
paired AS (
    SELECT
        COALESCE(a.event_id,f.event_id) AS event_id,
        CASE
          WHEN a.event_id IS NULL
            THEN 'FACT_WITHOUT_ACCEPTED'
          WHEN f.event_id IS NULL
            THEN 'ACCEPTED_NOT_PUBLISHED'
          WHEN a.amount_minor IS DISTINCT FROM f.amount_minor
            OR a.currency_code IS DISTINCT FROM f.currency_code
            THEN 'FACT_VALUE_MISMATCH'
          ELSE 'MATCH'
        END AS result
    FROM accepted a
    FULL OUTER JOIN fact f ON f.event_id=a.event_id
)
SELECT result,COUNT(*) AS count
FROM paired
GROUP BY result
ORDER BY result;
```

Expected: `MATCH=5`, with zero mismatches of any kind. Never compare only `COUNT(accepted) = COUNT(fact)`: missing E03 while accidentally publishing E04 still produces **5 rows**, masking broken business logic.

### 15.3. Verifying Late Output Completeness

```sql
WITH too_late AS (
    SELECT event_id,watermark_at_decision
    FROM dq_ltr_decision
    WHERE batch_id='B1' AND disposition='TOO_LATE'
),
side AS (
    SELECT event_id,watermark_at_decision
    FROM dq_ltr_late_output
    WHERE batch_id='B1'
),
diff AS (
    SELECT
        COALESCE(t.event_id,s.event_id) AS event_id,
        CASE
          WHEN t.event_id IS NULL
            THEN 'SIDE_WITHOUT_TOO_LATE'
          WHEN s.event_id IS NULL
            THEN 'TOO_LATE_WITHOUT_SIDE'
          WHEN t.watermark_at_decision
               IS DISTINCT FROM s.watermark_at_decision
            THEN 'WATERMARK_MISMATCH'
          ELSE 'MATCH'
        END AS result
    FROM too_late t FULL OUTER JOIN side s
      ON s.event_id=t.event_id
)
SELECT result,COUNT(*) AS count
FROM diff
GROUP BY result;
```

Expected: `MATCH=1` (E04), zero mismatches. Side outputs must retain **raw reference, reason, owner, and retry/restate status**—not merely a counter of dropped events.

### 15.4. Reconciling 700,000 Across Layers

```sql
WITH unique_raw AS (
    SELECT DISTINCT ON (batch_id,event_id)
        batch_id,event_id,amount_minor,currency_code
    FROM dq_ltr_delivery
    WHERE batch_id='B1'
    ORDER BY batch_id,event_id,received_at,
             source_offset,attempt_id
),
accepted AS (
    SELECT event_id,amount_minor,currency_code
    FROM dq_ltr_decision
    WHERE batch_id='B1'
      AND disposition IN (
        'WINDOW_OPEN','LATE_WITHIN_GRACE'
      )
),
late AS (
    SELECT event_id,amount_minor,currency_code
    FROM dq_ltr_decision
    WHERE batch_id='B1' AND disposition='TOO_LATE'
)
SELECT 'RAW' AS layer,currency_code,
       COUNT(*) AS n,SUM(amount_minor) AS amount
FROM unique_raw GROUP BY currency_code
UNION ALL
SELECT 'ACCEPTED',currency_code,COUNT(*),
       SUM(amount_minor)
FROM accepted GROUP BY currency_code
UNION ALL
SELECT 'TOO_LATE',currency_code,COUNT(*),
       SUM(amount_minor)
FROM late GROUP BY currency_code;
```

Output:

```text
RAW       VND 6 700000
ACCEPTED  VND 5 620000
TOO_LATE  VND 1 80000
```

**This reconciliation assumes prior verification of** the source manifest, unique hash consistency, **zero invalid/unknown decisions**, and uniform currency. When quarantine/invalid/unknown rows exist, include those buckets explicitly; never force `raw = accepted + late` while events remain unclassified.

## 16. Testing Crash Retries and Transaction Rollbacks

Effective failure injection checks **durable post-fault state**, not just whether an exception was thrown.

### 16.1. Crash Before DB Commit

```text
1. receive E03
2. validate identity and grace policy
3. write decision(E03,LATE_WITHIN_GRACE)
4. attempt to insert fact(E03)
5. INJECT database error before COMMIT
6. transaction ROLLBACK
7. do not ACK source offset
8. retry E03
9. commit one decision + one fact + one outbox record
```

Expected after step 6: **no half-committed accepted decision, fact, or outbox row** persists from the failed transaction; after retry: **exactly one business effect**. Use real PostgreSQL or an equivalent transactional DB to test transaction contracts—never rely purely on an in-memory fake store.

### 16.2. Crash After DB Commit Before Source ACK

```text
1. receive E01
2. commit durable decision/fact/outbox
3. CRASH before source ACK
4. broker redelivers same event ID/hash
5. dedup recognizes existing durable event
6. no extra fact/no new too-late side record
7. ACK after confirming committed effect
```

This is the classic scenario explaining why **at-least-once delivery** requires **idempotent storage effects**. Even if the retry arrives after the watermark passes 10:07:25, E01 must never be reclassified as too late on redelivery.

### 16.3. Atomicity of Side Outputs

When `E04` is marked `TOO_LATE`, decision and side output must persist as a **complete, auditable outcome**. If the decision commits while the side-output insert fails, the system reports `TOO_LATE=1` without retaining the payload for follow-up. Tests must catch this via `too_late ↔ side-output key parity`.

### 16.4. Concurrent Writers

Two workers reading `E01` concurrently may both see “not yet processed” before inserting. `SELECT NOT EXISTS` is insufficient against races. Enforce:

- A unique constraint on the durable business event ID;
- Transactional conditional inserts or compare-and-swap;
- Hash/version comparison on conflict, never blind `DO NOTHING`;
- Monotonic generations/versions preventing older replays from overwriting newer state;
- Bounded retries for serialization/deadlock errors;
- Outbox idempotency keyed by publication ID.

A concurrency test should synchronize two workers on a **barrier** so they genuinely race on the same key, then assert **exactly one fact/side effect**, regardless of completion order.

## 17. Replay: Never Double-Count Figures or Erase History

### 17.1. Four Distinct Snapshots to Recognize

```text
source raw snapshot  = fixed set of deliveries/events
decision snapshot    = one classification run/generation
projection snapshot  = currently accepted event contributions
publication snapshot = revision visible to consumers
```

A replay may create a **new decision run** **without** altering the active publication. Modifying published figures requires a **restatement decision and publication revision** with an owner, evidence, consumer notification, and rollback/fallback path.

### 17.2. Replay Equality Must Exclude Audit Timestamps

A deterministic replay check compares:

```text
sorted(canonical_event_keys)
event_id → decision, amount, currency, window, source_version
accepted key set and totals per currency
late side-output key set and reason
business projection hash under stable canonical encoding
publication revision (should not increase on exact retry)
```

Exclude `run_id, processed_at, worker_id, debug trace` because they naturally vary across executions without changing business outcomes.

### 17.3. Replaying Under New Policy Requires a New Generation

Suppose the owner approves accepting E04 via post-finality restatement. The new run yields:

```text
initial final r1:
  keys {E01,E02,E03,E05,E06}
  count 5, sum 620000 VND
  side output {E04}

approved restatement r2:
  keys {E01,E02,E03,E04,E05,E06}
  count 6, sum 700000 VND
  supersedes r1
  reason = APPROVED_TOO_LATE_RESTATEMENT
```

**Do not conflate individual restatement with increasing global grace.** An individually approved overdue event can be restated while preserving historical policy metadata and audit revisions. Changing global policy requires bumping `policy_version`, dry-running against historical raw snapshots, and evaluating SLA, storage, and consumer impact.

### 17.4. Revision and Idempotency Protocol

If `r1` reports count 5 and `r2` reports count 6:

- **Replacement/upsert:** consumers replace `r1` with `r2` → 6.
- **Delta:** consumers apply an idempotent `+1` adjustment anchored to prior state.
- **Retraction:** consumers retract the prior contribution and apply the updated one if supported by the sink.

**Incorrect:** adding `5+6=11` as though two snapshots were two separate periods. Retrying the same revision/hash must be a no-op; **same revision with different payload hash** triggers `REVISION_CONFLICT`. A **publication state** must prevent lower-generation replays from overwriting higher generations.

## 18. Testing Out-of-Order CDC Events and Stale Replays

Although fixture B1 models independent event contributions, many pipelines also maintain **current entity state**. Consider order `O9`:

| Event | Source version | Status | Arrival |
|---|---:|---|---|
| U12 | 12 | PAID | 10:06:05 |
| U11 | 11 | PENDING | 10:06:10 |

The right current projection is `O9.version=12, status=PAID`. `U11` is a **stale update** that must not overwrite newer state despite arriving later.

### 18.1. Minimum Test Cases

1. `v12` arrives before `v11` → current stays 12.
2. Retry `U12` with identical ID/hash → no-op.
3. Two event IDs claim the same entity and source version 12 with different payloads → **BLOCK_VERSION_CONFLICT**.
4. Old replay containing `v11` runs after current reaches `v12` → version/generation guard prevents rollback.
5. Late `v13` arrives for an older historical window → evaluate **current state** and **window restatement** independently.
6. Cross-partition offsets are never used as total-order source versions.
7. After DB rollback, retry applies `v12` **exactly once**.

A larger `event_at` does not guarantee a higher source version: client clock skew, same-timestamp transactions, or unsynchronized producer clocks are common. For CDC, use an **authoritative source LSN/sequence** alongside effective business rules.

## 19. Java 17+: Decision Classification and Idempotency Test Harness

This Java example uses an **in-memory oracle** to simulate first-event classification and retry semantics. It is a **unit/component reference model**, not a broker/PostgreSQL integration test. Use its outputs to establish golden assertions before executing the same scenarios against real durable storage.

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;

public final class LateDuplicateReplayOracle {
    enum Disposition {
        WINDOW_OPEN, LATE_WITHIN_GRACE, TOO_LATE,
        UNKNOWN_WATERMARK, INVALID_CLOCK
    }

    record Delivery(
        String attemptId, String eventId, String hash,
        Instant eventAt, Instant receivedAt,
        Instant watermark, BigDecimal amountMinor,
        String currency
    ) {}

    record Decision(
        String eventId, Disposition disposition,
        Instant firstWatermark, BigDecimal amountMinor,
        String currency, String payloadHash
    ) {}

    record Outcome(String action, Decision decision) {}

    static final Duration WINDOW = Duration.ofMinutes(5);
    static final Duration GRACE = Duration.ofMinutes(2);
    static final Duration MAX_FUTURE_SKEW = Duration.ofSeconds(30);

    static Instant windowStart(Instant eventAt) {
        long seconds = eventAt.getEpochSecond();
        // floorDiv also handles timestamps before the Unix epoch.
        return Instant.ofEpochSecond(
            Math.floorDiv(seconds, 300L) * 300L
        );
    }

    static Disposition classify(Delivery d) {
        Objects.requireNonNull(d.eventAt());
        Objects.requireNonNull(d.receivedAt());

        if (d.watermark() == null)
            return Disposition.UNKNOWN_WATERMARK;

        if (d.eventAt().isAfter(
                d.receivedAt().plus(MAX_FUTURE_SKEW)))
            return Disposition.INVALID_CLOCK;

        Instant end = windowStart(d.eventAt()).plus(WINDOW);
        if (!d.watermark().isBefore(end.plus(GRACE)))
            return Disposition.TOO_LATE;
        if (!d.watermark().isBefore(end))
            return Disposition.LATE_WITHIN_GRACE;
        return Disposition.WINDOW_OPEN;
    }

    static final class Gate {
        private final Map<String,Decision> byEvent =
            new LinkedHashMap<>();
        private final Map<String,String> hashByEvent =
            new HashMap<>();
        int duplicateAttempts = 0;
        int hashConflicts = 0;

        Outcome receive(Delivery d) {
            if (d.eventId() == null
                || d.eventId().isBlank()
                || d.hash() == null || d.hash().isBlank()
                || d.currency() == null || d.currency().isBlank()
                || d.amountMinor() == null
                || d.amountMinor().signum() < 0)
                return new Outcome("INVALID_DELIVERY",null);

            // Dedup BEFORE classifying watermark on this retry.
            String existing = hashByEvent.get(d.eventId());
            if (existing != null) {
                if (!existing.equals(d.hash())) {
                    hashConflicts++;
                    return new Outcome(
                        "BLOCK_PAYLOAD_CONFLICT",
                        byEvent.get(d.eventId())
                    );
                }
                duplicateAttempts++;
                return new Outcome(
                    "DUPLICATE_NOOP",byEvent.get(d.eventId())
                );
            }

            Disposition state = classify(d);
            Decision decision = new Decision(
                d.eventId(),state,d.watermark(),
                d.amountMinor(),d.currency(),d.hash()
            );
            // Demo only: production needs atomic DB insert/commit.
            hashByEvent.put(d.eventId(),d.hash());
            byEvent.put(d.eventId(),decision);
            return new Outcome("FIRST_DECISION",decision);
        }

        Map<String,Decision> decisions() {
            return Map.copyOf(byEvent);
        }

        BigDecimal acceptedAmount(String currency) {
            BigDecimal total = BigDecimal.ZERO;
            for (Decision d : byEvent.values()) {
                if ((d.disposition()==Disposition.WINDOW_OPEN
                    || d.disposition()==Disposition.LATE_WITHIN_GRACE)
                    && d.currency().equals(currency))
                    total = total.add(d.amountMinor());
            }
            return total;
        }

        long count(Disposition disposition) {
            return byEvent.values().stream()
                .filter(d -> d.disposition()==disposition)
                .count();
        }
    }

    static Delivery d(
            String attempt, String event, String hash,
            String eventTime, String received,
            String wm, String amount) {
        return new Delivery(
            attempt,event,hash,
            Instant.parse(eventTime),
            Instant.parse(received),
            wm == null ? null : Instant.parse(wm),
            new BigDecimal(amount),"VND"
        );
    }

    static void require(boolean assertion, String message) {
        if (!assertion) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        Gate g = new Gate();

        Delivery[] fixture = {
            d("D01","E01","h01",
              "2026-12-10T10:01:00Z","2026-12-10T10:01:05Z",
              "2026-12-10T10:00:40Z","100000"),
            d("D02","E05","h05",
              "2026-12-10T10:01:40Z","2026-12-10T10:02:00Z",
              "2026-12-10T10:01:00Z","50000"),
            d("D03","E02","h02",
              "2026-12-10T10:04:20Z","2026-12-10T10:04:22Z",
              "2026-12-10T10:03:55Z","200000"),
            d("D04","E03","h03",
              "2026-12-10T10:02:40Z","2026-12-10T10:05:50Z",
              "2026-12-10T10:05:15Z","150000"),
            d("D05","E06","h06",
              "2026-12-10T10:04:59Z","2026-12-10T10:06:30Z",
              "2026-12-10T10:06:20Z","120000"),
            d("D06","E04","h04",
              "2026-12-10T10:03:30Z","2026-12-10T10:07:15Z",
              "2026-12-10T10:07:05Z","80000"),
            // E01/E03 retries after final; same event+hash.
            d("D07","E01","h01",
              "2026-12-10T10:01:00Z","2026-12-10T10:07:30Z",
              "2026-12-10T10:07:25Z","100000"),
            d("D08","E03","h03",
              "2026-12-10T10:02:40Z","2026-12-10T10:08:00Z",
              "2026-12-10T10:07:55Z","150000")
        };

        for (Delivery delivery : fixture) {
            Outcome result = g.receive(delivery);
            System.out.println(
                delivery.attemptId()+": "+result.action()
            );
        }

        require(g.decisions().size()==6,
                "Exactly 6 unique decisions");
        require(g.duplicateAttempts==2,
                "Exactly 2 retries");
        require(g.hashConflicts==0,"No payload conflicts");
        require(g.count(Disposition.WINDOW_OPEN)==3,
                "Window open count");
        require(g.count(Disposition.LATE_WITHIN_GRACE)==2,
                "Late-within-grace count");
        require(g.count(Disposition.TOO_LATE)==1,
                "Too-late count");
        require(g.acceptedAmount("VND").compareTo(
                new BigDecimal("620000"))==0,
                "Accepted amount");
        require(g.decisions().get("E01").disposition()
                ==Disposition.WINDOW_OPEN,
                "Retry must not overwrite E01 decision");
        require(g.decisions().get("E03").disposition()
                ==Disposition.LATE_WITHIN_GRACE,
                "Retry must not overwrite E03 decision");

        // Same ID, different hash must be BLOCK, not overwrite.
        Outcome conflict = g.receive(
            d("D09","E01","h01-different",
              "2026-12-10T10:01:00Z",
              "2026-12-10T10:09:00Z",
              "2026-12-10T10:08:00Z","999999")
        );
        require(conflict.action().equals(
                "BLOCK_PAYLOAD_CONFLICT"),
                "Conflicting retry must block");
        require(g.acceptedAmount("VND").compareTo(
                new BigDecimal("620000"))==0,
                "Conflict must not change projection");

        // Pure exact replay on a fresh gate:
        Gate replay = new Gate();
        for (Delivery delivery : fixture)
            replay.receive(delivery);
        require(
            replay.decisions().equals(g.decisions()),
            "Replay canonical decisions must match"
        );
        require(
            replay.acceptedAmount("VND").compareTo(
                g.acceptedAmount("VND"))==0,
            "Replay accepted amount must match"
        );
        System.out.println(
            "PASS: 6 unique, 2 retries, 3 open, 2 grace,"
            + " 1 too late, accepted 620000 VND"
        );
    }
}
```

### 19.1. Java Model Limitations

1. `HashMap` lives only in process memory and **cannot guarantee durable idempotency** across restarts or concurrent workers. Re-verify the exact same fixture with PostgreSQL transactions and unique keys.
2. `hash` is a fixture label, not a verified hash of raw payload bytes; production must store immutable raw bytes and verify authoritative source identity.
3. `Gate.receive` stores decisions immediately upon classification; production requires a transaction atomically binding **decision + fact/side output + outbox**.
4. `Map.equals` checks only stable record fields; production must also pin input snapshots, WM history, and version metadata.
5. `MAX_FUTURE_SKEW=30s` is an illustrative threshold; coordinate clock contracts across producers. If watermark is NULL while event timestamp is invalid, multiple faults apply; this model prioritizes `UNKNOWN_WATERMARK`.
6. Monetary amounts use `BigDecimal`, without verifying currency references, conversions, or rounding; dedicated quality gates are required.
7. The code does not manage current CDC state, run real timers, or emit publications.
8. After adding conflicting attempt D09 with a **different hash**, the total projection remains `620000`, yet a real system must also record an incident/blocked status—never treat merely skipping an update conflict as resolving the incident.

## 20. Required Pre-Release Test Matrix

| ID | Stimulus / fixture mutation | Expected assertion |
|---|---|---|
| T01 | Six unique, two retries | 8 attempts, 6 decisions, 5 facts, 1 side output |
| T02 | Retry E01 after WM ≥ final | `DUPLICATE_NOOP`, E01 stays WINDOW_OPEN |
| T03 | Retry E03 after WM ≥ final | `DUPLICATE_NOOP`, E03 stays LATE_WITHIN_GRACE |
| T04 | Retry E01 different hash | BLOCK_PAYLOAD_CONFLICT, fact untouched |
| T05 | Event time exactly 10:05:00 | Assigned to W1, not W0 |
| T06 | WM exactly 10:05:00 | LATE_WITHIN_GRACE |
| T07 | WM exactly 10:07:00 | TOO_LATE |
| T08 | WM NULL | UNKNOWN_WATERMARK, never auto-PASS |
| T09 | Event time > receipt + 30s | INVALID_CLOCK per test policy |
| T10 | E03/E04 out-of-order | No lost events; disorder flag accurate |
| T11 | Missing raw E06 in manifest of 6 | Receipt coverage 5/6, NOT_READY |
| T12 | Broker retry same ID with new offset | No new business event created |
| T13 | Crash before transaction commit | Rollback decision/fact/outbox |
| T14 | Crash after commit before source ACK | Idempotent no-op retry against durable state |
| T15 | Two-worker race on E01 | One business effect, no LOST UPDATE |
| T16 | Side output write failure for E04 | Test fails, no lost evidence |
| T17 | Extra fact E04 despite TOO_LATE | BLOCK accepted → fact parity |
| T18 | Fact missing E03, extra E04 | Counts match yet key diff FAILS |
| T19 | Fact amount for E02 inflated by 10,000 | Key-level VALUE_MISMATCH despite matching count |
| T20 | Reprocess same snapshot/policy | Canonical decisions/facts unchanged |
| T21 | Replay using current WM instead of captured WM | Must detect non-deterministic replay |
| T22 | New rule version | New generation, prior decisions/audit preserved |
| T23 | Approved restatement for E04 | r2 = 6 keys / 700,000, supersedes r1 |
| T24 | Consumer sums r1 + r2 | Test fails: 11 instead of 6 |
| T25 | Same revision with different payload | REVISION_CONFLICT |
| T26 | Old-generation replay after new generation | Never overwrites current projection |
| T27 | CDC v12 followed by v11 | Final entity version 12 |
| T28 | Two CDC updates same version different hash | BLOCK_VERSION_CONFLICT |
| T29 | Partition watermark regresses without new epoch | Alert / UNKNOWN_PROGRESS |
| T30 | False idle partition or missing partition | Do not finalize prematurely |
| T31 | Source manifest unclosed | UNKNOWN_SOURCE_COMPLETENESS |
| T32 | Change timezone or event-time boundary | Detects regression in expected window keys |
| T33 | Different currency/tenant/source IDs | Never deduplicated/merged across scopes |
| T34 | Replay outbox publisher retry | One consumer effect and revision-keyed ACK |
| T35 | Fact published past consumer deadline | Separate timeliness gate fails despite parity PASS |

**Every test need not run on every PR**, but your strategy must span fast deterministic checks on PRs, full transaction/broker/replay integration in CI, and canary monitoring in production. Never skip failure injection simply because the happy path is green.

## 21. Testing Event Ordering with Brokers and Partitions

### 21.1. Broker Offsets Are Not Event-Time Order

Within a single partition, offsets 101–108 rise monotonically while event times fluctuate. That can simply reflect natural out-of-order arrivals rather than a broker failure. Record **two distinct metrics**:

- `offset_order_integrity` per partition (never infer global source ordering).
- `event_time_out_of_order` within an explicitly chosen comparison scope.

Across multiple partitions, **never assume a smaller numeric offset means an older event**. Use event ID + authoritative source sequence or transaction version.

### 21.2. Special Source Replay Cases

- Broker redelivery following consumer group rebalance.
- Offset committed prior to DB commit (design bug risking event loss).
- Offset committed after DB commit, crash before ACK (valid retry).
- Source retention already purged offsets needed for replay (recovery cannot be guaranteed).
- Connector changing partition-key mapping across deployments.
- Multiple producers emitting identical event IDs without namespace isolation.
- Late event sent to side output while downstream subscription silently fails.
- Poison event retrying indefinitely causing lag/backlog; require bounded retries, dead-lettering, and ownership.

**A low duplicate metric is not automatically healthy**: if a consumer loses connectivity and receives nothing, `duplicate = 0` can conceal **source incompleteness**.

## 22. Operational Metrics for Quality Verification

| Metric | Definition / denominator | Meaning |
|---|---|---|
| `delivery_attempts` | Attempts received from source | Network/retry load |
| `raw_unique_events` | Unique event identities post-conflict check | True population |
| `identical_retry_attempts` | `attempts − unique` within valid scope | Idempotency pressure |
| `payload_conflict_event_ids` | Unique IDs with ≥2 distinct hashes | Source integrity risk |
| `source_receipt_coverage` | Observed unique / verified expected | Completeness |
| `window_open_count` | Unique events admitted before window end WM | Window status |
| `late_within_grace_rate` | Unique grace events / eligible unique | Correction pressure |
| `too_late_rate` | Unique too-late / eligible unique | Loss past finality |
| `behind_watermark_count` | Unique events with event time < captured WM | Disorder vs progress |
| `out_of_order_rate` | Event time < prior running max / unique in scope | Observed arrival disorder |
| `decision_coverage` | Classified unique / raw unique | Guards against silent drops |
| `fact_key_symmetric_diff` | Missing + extra accepted/fact keys | Output parity |
| `late_side_output_gap` | Symmetric diff TOO_LATE ↔ side keys | Evidence-loss gap |
| `replay_parity_failures` | Canonical key/value diffs under identical inputs | Determinism |
| `extra_business_effects_after_replay` | Unauthorized new fact/side effects | Idempotency |
| `revision_conflict_count` | Same revision, mismatching payload hashes | Consumer consistency |
| `stale_cdc_write_count` | Older updates overwriting newer versions | State integrity |
| `watermark_lag/regression` | Progress per partition/epoch | Pipeline timing |
| `source_partition_coverage` | Verified active/idle partitions / expected | Sufficient source coverage for finality |
| `restate_backlog_age` | Age of unresolved late events | Timeliness/remediation |
| `consumer_stale_revision_count` | Consumers still reading superseded revisions | Downstream impact |

**Always specify scope:** `source_snapshot, tenant, stream, window, rule_version, WM_policy, reference_version, run_id, revision, consumer`. When metadata is missing, record `UNKNOWN` rather than reporting flattering percentages.

### 22.1. Fixture B1 Figures

```text
receipt: 6/6 = 100%        (verified manifest)
retry attempts: 2/8 = 25%   (not 2 duplicate facts)
window open: 3/6 = 50%
late within grace: 2/6 = 33.33%
too late: 1/6 = 16.67%
out-of-order: 2/6 = 33.33% (per partition running max)
decision coverage: 6/6 = 100%
fact parity: 5/5 accepted keys, 620000 VND
side output: 1/1 too-late key E04, 80000 VND
```

**These metrics do not collapse into a single quality score.** One high-value too-late event can force Finance to `BLOCK` even when every other metric looks green.

## 23. Consumer-Specific Gates and Test Execution Status

| Condition | Finance settlement | Provisional Ops dashboard |
|---|---|---|
| Same event ID / different hash | **BLOCK** | **BLOCK** |
| Missing manifest / source partitions | **UNKNOWN/NOT_READY** | Policy-governed, never auto-PASS |
| Event too late past finality | Requires restatement or approved variance | Can show provisional figures with limitations |
| Unknown watermark / invalid clock | **BLOCK/UNKNOWN** | Only per evidence-backed policy |
| Accepted ↔ fact key/value mismatch | **BLOCK** | **BLOCK** for affected metrics |
| Retry creates extra business effect | **BLOCK** | **BLOCK** |
| Same revision / payload conflict | **BLOCK** | **BLOCK** |
| Replay under same inputs non-deterministic | **BLOCK** | **BLOCK** |
| 100% source coverage, verified finality | Necessary, not yet sufficient | Scope-dependent precondition |
| Publication deadline missed | Separate business gate | Per consumer SLA |

Separate the two axes:

```text
TEST_EXECUTION:
  PASS / FAIL / SKIPPED / INFRA_ERROR

DATA_READINESS:
  READY / READY_WITH_LIMITATIONS / BLOCK
  / NOT_READY / UNKNOWN / NOT_COMPARABLE
```

Fixture B1 may earn **TEST_PASS** because the pipeline followed policy on E04 `TOO_LATE`, preserved its side output, and avoided duplicating retries. Yet Finance, requiring **all six W0 orders**, can still rule **NOT_READY**, whereas an Ops dashboard may display the five accepted orders with explicit **owner, scope, disclosure, and expiry**.

**Never upgrade `TEST_PASS` to `DATA_READY`** while unresolved too-late events remain excluded from official settlement. And `INFRA_ERROR` never counts as `PASS` when a test database or broker container fails.

## 24. Runbook When Replay or Late Processing Diverges

1. **Bound the scope:** stream, tenant, partition, event IDs, time window, source snapshot, and consumer.
2. **Freeze evidence:** immutable raw attempts, hashes, offsets, manifest, watermark snapshots, rules/reference versions, and current publication revision.
3. **Check source completeness:** reconcile expected unique events/partitions against received unique events; never treat “zero late events” as healthy ingestion.
4. **Separate retries from conflicts:** identical ID/hash is a no-op; different hashes block; business duplicates follow contract rules.
5. **Reproduce classification:** use the captured first-decision watermark and original policy version, checking `end` and `end+grace`.
6. **Reconcile decisions:** raw unique → accepted / too-late / quarantine / unknown by key and reason.
7. **Reconcile sink effects:** accepted → fact, too-late → side output, publication revision / outbox / consumer ACKs.
8. **Audit crashes/partial commits:** inspect transaction boundaries, source offset ACKs, idempotency constraints, and concurrent writers.
9. **Select replay mode:** exact, recovery, re-evaluation, or restatement; record rationale, approval, impacted keys, and source cutoff.
10. **Dry-run on immutable snapshot:** inspect expected vs actual diffs by key, amount, currency, version, and business impact.
11. **Execute versioned reprocessing:** checkpoints/transactions, conditional upserts, stale-write guards, and revision-conflict checks.
12. **Publish with audit:** new publication ID/revision, `supersedes`, consumer notifications, and access controls.
13. **Verify post-fix:** parity, source coverage, side-output backlog, deadlines, owner approval, and zero duplicate effects.
14. **Prevent recurrence:** add regression tests, fix root causes, and monitor watermark/duplicate/replay anomalies.

### 24.1. Prohibited “Fixes” That Mask Defects

- Never extend grace indefinitely just to lower late rates without accounting for latency, SLA, and state costs.
- Never silently delete too-late events.
- Never alter event IDs on retry to bypass unique constraints.
- Never run `DROP DUPLICATES` keyed only on amount and timestamp.
- Never rewrite finalized publication `r1` in place and erase audit trails.
- Never inject batch oracle rows directly into facts to fake parity.
- Never substitute today's watermark for the original evaluation watermark.
- Never let a lower source version overwrite a newer current entity projection.

## 25. Hands-On Exercises with Worked Answers

### 25.1. Exercise A — Attempts vs. Unique Events

A fixture receives 8 attempts: 6 event IDs plus two retries with identical hashes (E01, E03). The manifest expects 6.

**Task:** Compute `unique`, retry attempts, receipt coverage, and duplicate attempt share.

**Answer A:** `unique = 6`, `retries = 8 − 6 = 2`, `receipt coverage = 6/6 = 100%`, `retry share = 2/8 = 25%`. Do not write 8 fact rows.

### 25.2. Exercise B — Grace and Watermark

W0 is `[10:00, 10:05)`, grace is 2 minutes. E03 has event time 10:02:40, received time 10:05:50, and captured watermark 10:05:15.

**Task:** What are the arrival lag and disposition?

**Answer B:** Lag is `3 minutes 10 seconds = 190 seconds`; since `10:05 ≤ WM 10:05:15 < 10:07`, the verdict is **LATE_WITHIN_GRACE**, not TOO_LATE merely because arrival lag > 120 seconds.

### 25.3. Exercise C — Overdue Event

E04 has event time 10:03:30, received time 10:07:15, and captured watermark 10:07:05.

**Task:** Which window does E04 belong to, and does it appear in final `r1`?

**Answer C:** E04 belongs to **W0** by event time, yet is past deadline because `WM ≥ 10:07`. It is excluded from accepted final `r1`; it must land in a **durable TOO_LATE side output** with raw evidence preserved for potential restatement.

### 25.4. Exercise D — Retry After Finality

E01 was initially accepted when watermark was 10:00:40; the same event ID and hash are redelivered at watermark 10:07:25.

**Task:** Should a new TOO_LATE event be created?

**Answer D:** **No.** Check identity/hash against durable storage before reclassifying. A valid retry returns **DUPLICATE_NOOP**, E01 retains its original `WINDOW_OPEN` verdict, and no second fact or late output is created.

### 25.5. Exercise E — Same ID, Different Hash

Attempt D09 arrives with `event_id=E01`, a different payload hash, and amount changed from 100,000 to 999,999.

**Task:** May you take the later arrival or rename the event ID to `E01b`?

**Answer E:** **No.** Return **BLOCK_PAYLOAD_CONFLICT**, preserve both raw attempts with provenance, and leave fact E01 untouched; if the original payload was wrong, obtain an authoritative versioned correction under dedicated rules.

### 25.6. Exercise F — Matching Counts, Wrong Keys

Accepted keys are `{E01,E02,E03,E05,E06}`. Fact rows contain `{E01,E02,E04,E05,E06}`.

**Task:** What does `COUNT` detect, and what does a full outer key diff reveal?

**Answer F:** Both counts equal 5, so `COUNT` detects nothing. The key diff finds **E03 ACCEPTED_NOT_PUBLISHED** and **E04 FACT_WITHOUT_ACCEPTED**; facts wrongly admitted a too-late event into the period. **BLOCK.**

### 25.7. Exercise G — Counts and Monetary Reconciliation

The source has six unique event amounts: `100000, 50000, 200000, 150000, 120000, 80000`. E04 (80,000) is too late; the other five are accepted.

**Task:** State raw total, accepted total, too-late total, and reconciliation status.

**Answer G:** `raw = 700000` VND, `accepted = 620000` VND, `too-late = 80000` VND; `700000 = 620000 + 80000`. Technically reconciled, yet Finance requiring 100% completeness may still declare **NOT_READY**.

### 25.8. Exercise H — Watermark Exactly on Boundaries

`W0 = [10:00, 10:05)`, `G = 2m`. A W0 event arrives with captured watermarks:

```text
10:04:59.999
10:05:00.000
10:06:59.999
10:07:00.000
NULL
```

**Answer H:** Respectively **WINDOW_OPEN, LATE_WITHIN_GRACE, LATE_WITHIN_GRACE, TOO_LATE, UNKNOWN_WATERMARK**. An event with `event_at = 10:05:00` belongs to W1 regardless of captured WM.

### 25.9. Exercise I — Replaying with Current Watermark

Next-day exact replay applies `watermark = 11:00` to all W0 events instead of the captured watermarks from D01–D06.

**Task:** Why does replay mismatch, and how do you fix it?

**Answer I:** Every event gets marked **TOO_LATE** under today's progress, falsifying history. Exact replay must pin the **source snapshot, original/captured WM (or deterministic progress), rule/reference versions, and order**; evaluating a new policy must instead start a new run/generation with explicit diff reasons.

### 25.10. Exercise J — Crash Before and After Commit

The pipeline processes E03. Case 1 crashes **after inserting the decision but before commit**. Case 2 crashes **after committing decision/fact/outbox but before source ACK**.

**Answer J:** Case 1 must **roll back** all transaction effects; retry produces one committed decision/fact/outbox. In Case 2, durable effects already exist, so the retry is an **idempotent no-op**, followed by the source ACK. Never confuse retries/ACKs with true exactly-once delivery.

### 25.11. Exercise K — Doubled Replay Revisions

Window final `r1` has **count=5, amount=620000**; restatement `r2` has **count=6, amount=700000**. A consumer sums both messages and reports `count=11, amount=1320000`.

**Answer K:** The consumer is adding two **replacement snapshots**. It must upsert revision `r2` **replacing** `r1`, or consume idempotent deltas/retractions per contract. Current truth `r2` is **6 / 700,000**; keep `r1` for audit only, never accumulate both.

### 25.12. Exercise L — Out-of-Order vs. Late Differ

First-arrival order by event time: `10:01:00, 10:01:40, 10:04:20, 10:02:40, 10:04:59, 10:03:30`.

**Task:** Which events are out-of-order relative to prior running max? Which are late-within-grace?

**Answer L:** Out-of-order: **E03 and E04**, because both fall below the prior running max; late-within-grace: **E03 and E06**, because captured WMs fall inside `[10:05, 10:07)`. The sets overlap but are distinct: E04 is too-late, while E06 is not out-of-order.

### 25.13. Exercise M — CDC Source Versions

U12 version 12 (`PAID`) arrives before U11 version 11 (`PENDING`); later, an older replay containing only U11 runs after current state already reached version 12.

**Answer M:** Current state must stay at **version 12 PAID**. U11 is **STALE_VERSION_NOOP**, even when replayed later; guard both **source version** and **publication generation**. Never compare broker offsets across two partitions as global version order.

### 25.14. Exercise N — Data Readiness vs. Suite PASS

Fixture B1 produces exactly **5 accepted, 1 TOO_LATE side output**, with every fact, decision, and retry assertion met. Finance requires all 6 transactions before settlement; Ops allows provisional dashboards with disclaimers.

**Answer N:** The **integration suite PASSES** because the pipeline enforced policy and preserved evidence. **Finance is NOT_READY** without a restatement/approval satisfying completeness. **Ops can be READY_WITH_LIMITATIONS** given an approved policy, owner, scope, as-of timestamp, disclosure of the 1 overdue event, expiry, and remediation plan.

## 26. Common Pitfalls

| Pitfall | Consequence | Remedy |
|---|---|---|
| Checking lateness before deduplication | Post-finality retries become fake too-late records | Identity/hash check first |
| Using arrival lag instead of watermark grace | Falsely rejects E03 | Compare captured WM against window deadline |
| Windowing by processing time | Wrong business interval assignment | Event-time windows `[start,end)` |
| Treating out-of-order as synonymous with late | Wrong flags and actions | Measure both concepts separately |
| Using `LAG` instead of running max | Misses disordered events | Scope-bounded running MAX |
| Treating offsets across partitions as total order | Corrupt CDC updates | Authoritative source version/LSN |
| Deduplicating by amount/timestamp | Drops valid business events | Authoritative event identity |
| Same ID, different hash → last-write-wins | Conceals source integrity conflicts | Block/quarantine |
| `ON CONFLICT DO NOTHING` without hash checks | Hides payload mutations | Compare immutable identity & hash |
| Recomputing with current WM | Replay flips historical decisions | Historical WM/policy pinning |
| Treating empty manifest as expected 0 | Fake completeness pass | Verified manifest & partition inventory |
| Discarding TOO_LATE without side output | Impossible to restate later | Durable side output + raw ref |
| Comparing accepted → fact by `COUNT` only | Missing and extra keys cancel out | FULL OUTER JOIN |
| Summing amounts across currencies | Meaningless totals | Group by currency |
| Crash after commit before ACK creates extra fact | Duplicate business effects | Durable idempotency |
| ACKing source before DB commit | Risk of silent data loss | ACK only after durable commit |
| Sink retry ignoring revision/hash | Double-counting or stale writes | Versioned upsert / outbox |
| Old-generation replay overwriting newer state | State regression | Monotonic source and publication versions |
| Conflating exact replay with restatement | Erases audit trail | Separate modes, approvals, and versions |
| Assuming Finance READY when suite PASSES | Misses unresolved late events | Separate consumer gates |
| Excluding quarantine/side outputs from denominator | Artificially inflated metrics | Raw → all decisions reconciliation |
| Reporting quality rates without scope | Wrong denominators and risk signals | Explicit cohort, denominator, and source |
| Extending grace endlessly to cut lateness | Delayed finality and state bloat | Balance against SLA |
| Skipping boundary equality tests at end+grace | Off-by-one bugs | Explicit boundary assertions |
| Testing only in-memory HashMaps | Misses races and rollbacks | Isolated PostgreSQL integration tests |
| Skipping post-crash durable checks | Half-committed state goes unnoticed | Post-failure durable assertions |

## 27. Key Takeaways

**Testing late, duplicate, and replayed data** must guarantee that: **each unique business event receives one deterministic decision keyed to its captured watermark and rule version; every valid retry creates zero additional business effects; every overdue event lands in a traceable side output; every exact replay under identical inputs/policy reproduces the exact canonical projection; and every post-finality change is an audited restatement with explicit revision and approval**. In fixture B1, **8 delivery attempts → 6 unique events → 3 window-open + 2 late-within-grace + 1 too-late → 5 accepted facts totaling 620,000 VND plus one 80,000 VND side output**. This provides **technical verification evidence**; consumers should act on the output only when **source manifest, key/value reconciliation, timeliness, access controls, and fit-for-purpose hard gates** all succeed.