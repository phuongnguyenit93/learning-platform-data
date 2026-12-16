# Distinguishing Provisional Metrics from Window-Finalized Results

## Lesson Objectives

In the **DATA_QUALITY** module, metrics for **completeness, validity, accuracy, consistency, uniqueness, and timeliness** are often computed continuously over arriving events. A dashboard might display **100% valid records** at 10:05 and then drop to **83.33%** at 10:10 with zero configuration faults. The cause may simply be an **unstable denominator**, late-arriving records, or a window lacking finalized source evidence.

This lesson belongs to the **Stream Controls** chapter on **"Distinguishing Provisional Metrics from Window-Finalized Results."** Learners will separate **provisional/early results** from **watermark-closed windows**, **source-reconciled windows**, and **cleared publication outputs**. These four states are related yet **not interchangeable**.

Core principle:

> The fact that an engine stopped updating a window does not mean all data arrived; and having all data arrive does not mean all records are valid or authorized for consumer use.

After this lesson, learners can:

1. Explain **event time**, **ingestion/processing time**, **window**, **watermark**, **allowed lateness**, **as-of**, and provisional result semantics.
2. Distinguish lifecycle states **`PROVISIONAL → CLOSED_BY_WATERMARK → FINAL_RECONCILED`**, along with **`CLOSED_AWAITING_MANIFEST`** and **`CLOSED_SOURCE_GAP`**.
3. Separate the three control axes: **processing progress**, **completeness/reconciliation**, and **quality/publication**.
4. Design metrics carrying **denominators, observation checkpoints, statuses, and versions** so dashboards never present provisional numbers as final.
5. Practice PostgreSQL across **two 5-minute windows × four checkpoints**, **13 event IDs**, **2 retries**, **2 content errors**, and **1 too-late event**.
6. Reconcile **10 ACCEPT + 2 INVALID + 1 TOO_LATE**, conserving **2,660,000 VND** in the simulated stream.
7. Write **Java 17+** verifying invariants, finality, and publication gates independently.
8. Establish processes for **late corrections, upsert/retraction, monitoring, backfills, audits**, and trustworthy result communication.

---

## 1. What Do "Provisional" and "Final" Actually Describe?

A stream measurement requires at least three distinct forms of evidence:

| Control Axis | Question | Example States |
| --- | --- | --- |
| **Event-time progress** | Will the engine still admit more events into the window? | `PROVISIONAL`, `CLOSED_BY_WATERMARK` |
| **Source completeness** | Did we receive the exact events confirmed by the source for the period? | `MANIFEST_NOT_FINAL`, `SOURCE_GAP`, `SOURCE_RECONCILED` |
| **Quality and publication** | Are events valid, reconciled, and approved under consumer tolerance for gaps/lateness? | `HOLD_QUALITY`, `PASS_PARTIAL`, `PASS_FULL` |

**The word "final" must always be scoped.** It may mean:

- **Final for window aggregation:** the engine finished emitting updates under its current watermark policy.
- **Final for confirmed source population:** source manifests/offsets and event sets reconciled.
- **Final for published output:** passed all quality gates, versioning, deadlines, and consumer contracts.

A window can simultaneously be **`FINAL_RECONCILED + HOLD_QUALITY`**: it awaits no more events under policy and matches the manifest, yet still holds invalid records.

### 1.1. Clear Status Names to Use

| State | Exact Meaning | Safe to Call "Trusted Final Report"? |
| --- | --- | --- |
| **`PROVISIONAL`** | Window remains open; metrics may still change | No |
| **`CLOSED_AWAITING_MANIFEST`** | Watermark closed, yet source has not confirmed completion | No |
| **`CLOSED_SOURCE_GAP`** | Closed and manifest arrived, yet event counts/amounts diverge | No |
| **`FINAL_RECONCILED`** | Policy-closed, manifest sealed, source totals reconciled | Not enough; quality gate still pending |
| **`HOLD_QUALITY`** | Contains quality violations or late exclusions unacceptable to consumer | No |
| **`PASS_PARTIAL`** | Only a valid subset passed; consumer formally approved scoped exclusions | Only within the explicitly disclosed scope |
| **`PASS_FULL`** | Source complete, policy met, zero mandatory violations, approved | Yes, tied to specific version/as-of |
| **`CORRECTED_REVISION`** | Updated result after late replay/fix without overwriting history | Must re-pass gates |

**Never design a single boolean `is_final`** to simultaneously authorize reports, settlements, alerts, and feature stores. Track at minimum **`window_state`**, **`source_state`**, and **`publish_gate`**.

### 1.2. Why Confusing the Two Metrics Causes Damage

Suppose a dashboard publishes a 0% missing-data rate at 10:05, and late records containing NULLs arrive later. Treating that initial 0% as final leads users to:

- Close incidents prematurely.
- Trigger payouts or dispatches on incomplete order sets.
- Misallocate resources before slower cohorts appear.
- Falsely conclude quality improved or degraded when only the denominator changed.
- Overwrite earlier snapshots and break auditability.
- Judge full-day SLAs using provisional numbers.

Labeling data "provisional" does not make it useless: early numbers aid alerts, load forecasting, and operations. Simply disclose **mutability**, **current coverage**, and **usage limits** explicitly.

## 2. Windows Are Formed From Event Time

### 2.1. Three Distinct Time Concepts

| Concept | Field | Example |
| --- | --- | --- |
| **Event time** | `event_at` | Order occurred 10:04:30 |
| **Ingestion time** | `received_at` | System received order 10:09:00 |
| **Processing time** | `processed_at` | Worker scored record 10:09:02 |
| **As-of checkpoint** | `as_of` | Quality snapshot at 10:10:30 |
| **Manifest finalized** | `manifest_finalized_at` | Source attested completeness at 10:18 |
| **Consumer deadline** | `publish_due_at` | Report due before 10:20 |

An order occurring at 10:04:30 belongs to the **event-time window** `[10:00,10:05)` even if received at 10:09. Placing it into 10:05–10:10 by ingestion time corrupts the **occurrence-time distribution**.

Timestamps require consistent timezones; examples use **`Asia/Ho_Chi_Minh` (UTC+07)**. Production should store canonical instants alongside timezone/business-calendar versions rather than letting host OS timezones pick reporting boundaries.

### 2.2. Sample Windows

Use two non-overlapping **tumbling windows**:

\[
W_1=[10{:}00,10{:}05),\qquad
W_2=[10{:}05,10{:}10).
\]

An event at exactly **10:05:00** belongs to **W2**. Half-open notation `[start,end)` includes `start` and excludes `end`.

In **sliding windows**, one event spans multiple windows, so **the sum of per-window `COUNT`s exceeds distinct events across the period**. In **session windows**, late events can merge two sessions. Therefore, never transfer tumbling-window invariants blindly to other window types.

### 2.3. Watermark Is Progress, Not Source Attestation

**Watermarks** signal engine event-time progress, commonly driving window execution/closing.

Under the illustrative policy **allowed lateness = 0**:

\[
\operatorname{windowClosed}(W,t)
\iff \mathrm{watermark}(t)\ge W_{\mathrm{end}}.
\]

Events arriving after window close route to **late side output/quarantine** instead of silently mutating closed aggregates.

However, **watermarks do not guarantee full source coverage**: a silent partition, upstream backlog, or dropped message can let a window close early. Therefore:

\[
\boxed{\text{Watermark closed}\not\Rightarrow\text{Source complete}}.
\]

**Source completeness** requires independent evidence such as manifests, source event IDs/offsets, checksums, and per-partition finalization.

### 2.4. An Older Event Can Still Arrive Before Window Close

Never check simply `event_at < watermark` to mark `TOO_LATE`. This lesson's rule is:

\[
\operatorname{TooLate}(e)
\iff \mathrm{watermark\_at\_arrival}(e)
\ge \operatorname{windowEnd}(e).
\]

For instance, E06 occurred at **10:04:30** and arrived at **10:09:00** when the arrival watermark was only **10:04:40** (**below 10:05**), so W1 still admits it. That event is **delayed/out-of-order yet still eligible**, not too late.

Conversely, E07 occurred at **10:03:20** yet arrived at **10:17**, well after the watermark passed **10:05**, making it **`TOO_LATE`** under the illustrative policy.

### 2.5. Allowed Lateness and Update Firings

Engines may admit updates across a **grace period**, closing completely at:

\[
\mathrm{watermark}\ge
\mathrm{windowEnd}+\mathrm{allowedLateness}.
\]

Depending on framework triggers, emissions include:

- **Early firing:** provisional numbers before close.
- **On-time firing:** emission when watermark crosses window end.
- **Late firing:** revisions when events arrive during grace.
- **Discarding mode:** each firing carries only deltas since the prior emission.
- **Accumulating mode:** each firing carries cumulative window state so far.
- **Accumulating and retracting:** pairs new values with retractions of prior values to prevent downstream double counting.

**"Final" semantics vary across frameworks.** Consumers need **trigger + accumulation mode + allowed lateness + policy version**, rather than guessing from a single `is_final=true` flag.

## 3. Result Lifecycle: From Early Estimates to Approved Numbers

### 3.1. Three Independent Axes

| Watermark | Manifest | Quality | Conclusion |
| --- | --- | --- | --- |
| Open | Unsealed | Unknown / measuring | **`PROVISIONAL`** |
| Closed | Unsealed | With/without errors | **`CLOSED_AWAITING_MANIFEST`** |
| Closed | Sealed yet events missing | Observed events may all be valid | **`CLOSED_SOURCE_GAP`** |
| Closed | Matches count/amount/keys | Has critical errors | **`FINAL_RECONCILED + HOLD_QUALITY`** |
| Closed | Matched | Zero mandatory errors | **`FINAL_RECONCILED + PASS_FULL`** (check SLA/publish) |
| Closed | Matched | Has errors yet consumer accepts valid subset | **`PASS_PARTIAL`** (disclosed scope mandatory) |

"Manifest matches" depends on **contract fidelity**. Matching counts and totals alone cannot confirm matching **event ID sets** if one missing ID offsets an unexpected ID of equal value. Production adds **set equality, checksums, and source sequence/offset ranges**.

### 3.2. Finality Does Not Erase Historical Timeliness Breaches

If completeness is reached at 10:16 past a 10:15 deadline:

- **Final completeness** can pass.
- **Timeliness/SLA** still failed.

A subsequent successful backfill **must not erase that breach**. Emit **`RECOVERED_LATE`** with timestamps and the corrected snapshot version. Catching up later never gave early-deciding consumers timely data.

### 3.3. Final Does Not Mean Forever Immutable

Legitimate reasons to revise "final" numbers:

1. Source emits an authoritative correction/CDC update.
2. Measurement bugs or rule-version fixes emerge.
3. Producer delivers late events admitted under retroactive restatement policy.
4. Reference data receives effective-time corrections.
5. Checkpoint/state recovery gaps dropped or duplicated outputs.
6. Approved post-facto business rule adjustments.

Emit **revisions/retractions** per contract rather than mutating yesterday's "final" row in place and destroying audit trails.

## 4. Provisional Ratios Require Denominators and Stop Conditions

A stream quality ratio has the form:

\[
r(t,W)=\frac{\text{events meeting condition at }(t,W)}
{\text{events in evaluated sample at }(t,W)}.
\]

Because both numerator and denominator move, ratios rise or fall without any old records changing.

### 4.1. Denominators Frequently Confused

| Metric | Numerator | Denominator | Interpretation |
| --- | --- | --- | --- |
| `retry_rate` | Extra exact retry deliveries | **Raw deliveries** | Transport effect, not invalid-order rate |
| `content_invalid_rate` | Events failing content rules | **Evaluated distinct source events** | Verified field defects |
| `too_late_rate` | Distinct too-late events | **Observed distinct source events** | Policy-excluded arrivals |
| `accepted_rate` | Events admitted to valid branch | **Observed distinct source events** | Observed usability |
| `admitted_content_pass_rate` | Content-valid events inside window | **Non-TOO_LATE events** | Content quality within window admission |
| `source_coverage` | Contract-valid received event IDs | **Manifest expected** (once finalized) | Source completeness |
| `publish_coverage` | Actually published event IDs | **Manifest expected** | Consumer-delivered scope |

For example, at 10:10:30 W1 shows **5/6 ≈ 83.33%** accepted out of six observed events. At 10:21, late E07 arrives, making the ratio **5/7 ≈ 71.43%** over all observed source events. That drop **does not mean** the earlier five events worsened—the observed source count grew and policy excluded the late arrival.

Measured strictly over **window-admitted events**, W1 remains **5/6 ≈ 83.33%** content-passing. Both 71.43% and 83.33% measure **different populations** and require distinct names and denominators.

### 4.2. Never Certify 100% Quality From One Event

At 10:05:30, W2 has received **one valid event**: its observed accepted rate is **1/1 = 100%**. That number is **`PROVISIONAL`**, proving nothing about full-window quality. Later W2 receives five more events, including one wrong amount.

Every provisional metric must expose at least:

- `numerator` and `denominator`, never bare percentages.
- `as_of`, `window_start/end`, `watermark_at_as_of`.
- `expected_count` only after manifest finalization.
- `window_state` and `manifest_state`.
- `rule_set_version`, `source_snapshot_id`, `tenant/source`.
- `revision` and mutability warning.
- Dedicated **readiness/consumer deadline** milestones.

## 5. Source and Sink Contracts for Finality

### 5.1. Independent Manifests

A source may supply:

- Mandatory list of windows/partitions.
- Unique event count by namespace and grain.
- Source event IDs, offset/sequence ranges, checksums, currency sums.
- Source finalization timestamp.
- Source snapshot and rule/contract version.
- Counts of tombstones/voids or versioned offsets.

**Never take `COUNT(*)` of received stream rows as `expected_count`.** Losing an entire partition while generating expected counts from arrivals yields a fake "100% complete."

Manifests may arrive **after watermark close**: not necessarily a bug, yet it requires **`CLOSED_AWAITING_MANIFEST`** with escalation SLAs and owners.

### 5.2. Enforcing Exact Grain and Lineage

Separate keys clearly:

- `raw_delivery_id`: each physical broker/connector attempt.
- `(tenant_id,source_event_id)`: deduplicated logical event.
- `(tenant_id,business_key,source_version)`: business/CDC entity version.
- `(window_start,metric_version)`: aggregate state.
- `(window_start,policy_version,revision)`: auditable published release.

**Never collapse CDC UPDATE/DELETEs by source event ID** when they carry distinct transition semantics, and never let retries inflate volume or revenue.

### 5.3. Post-Checkpoint Arrivals Must Not Rewrite Past Snapshots

A snapshot at `as_of=10:05:30` reflects strictly events received **by 10:05:30**, manifests finalized by then, and watermarks observed then. Event E07 arriving at 10:17 must not leak backward into the 10:05:30 view.

Recomputing historical views later must preserve `as_of` and input policies to avoid **hindsight leakage**. To surface updated figures, emit a **corrected revision** rather than mutating past published snapshots.

## 6. Practice Dataset and Expected Outcomes

Examples run in **one PostgreSQL 14+ session** without requiring live Kafka/Flink. Temporary tables simulate deliveries, watermarks, and manifests so every calculation can be audited by hand.

**Business date:** 2026-12-09 Vietnam time. **Two event-time windows:**

- **W1:** `[10:00,10:05)`.
- **W2:** `[10:05,10:10)`.

**Four checkpoints:**

- **10:05:30:** both provisional.
- **10:10:30:** W1 closed by watermark yet **missing manifest**; W2 still open.
- **10:16:00:** W2 closed and reconciled to manifest yet holds an amount error; W1 still awaits manifest.
- **10:21:00:** W1 manifest sealed, E07 arrived yet **too late** for window v1 output; both windows reach **`FINAL_RECONCILED`**, while publication stays **`HOLD_QUALITY`** under the strict contract.

**Final source evidence:**

| Window | Manifest Unique Events | Source Reported Amount |
| --- | ---: | ---: |
| W1 | **7** | **1,160,000 VND** |
| W2 | **6** | **1,500,000 VND** |
| **Total** | **13** | **2,660,000 VND** |

There are **2 technical retries** (E02, E09) giving 15 raw deliveries; **E03** lacks `customer_id`, **E10** fails amount math, and **E07** arrives past close. Totals reconcile:

\[
13=10_{\mathrm{ACCEPT}}+2_{\mathrm{INVALID}}+
1_{\mathrm{TOO\_LATE}}.
\]

\[
2,660,000=2,050,000+450,000+160,000\ \mathrm{VND}.
\]

This sum reflects **source-reported values**, not claiming E10's faulty reported amount is accurate.

## 7. PostgreSQL: Simulating Windows and Source Data

### 7.1. Independent Scheduled Windows List

~~~sql
CREATE TEMP TABLE scheduled_windows (
    window_start timestamptz PRIMARY KEY,
    window_end timestamptz NOT NULL,
    CHECK (window_end > window_start)
);

INSERT INTO scheduled_windows VALUES
    (TIMESTAMPTZ '2026-12-09 10:00:00+07',
     TIMESTAMPTZ '2026-12-09 10:05:00+07'),
    (TIMESTAMPTZ '2026-12-09 10:05:00+07',
     TIMESTAMPTZ '2026-12-09 10:10:00+07');

SELECT *
FROM scheduled_windows
ORDER BY window_start;
~~~

This table is independent of arrived events. Empty windows must still appear to distinguish **0 observed** from **0 verified expected events**.

### 7.2. Asynchronous Manifests

~~~sql
CREATE TEMP TABLE source_window_manifest (
    window_start timestamptz PRIMARY KEY
        REFERENCES scheduled_windows(window_start),
    expected_unique bigint NOT NULL CHECK (expected_unique >= 0),
    expected_amount_vnd numeric(18,0) NOT NULL
        CHECK (expected_amount_vnd >= 0),
    finalized_at timestamptz NOT NULL,
    source_snapshot_version text NOT NULL
);

INSERT INTO source_window_manifest VALUES
    (TIMESTAMPTZ '2026-12-09 10:00:00+07',
     7,1160000,
     TIMESTAMPTZ '2026-12-09 10:18:00+07',
     'manifest-source-v1'),
    (TIMESTAMPTZ '2026-12-09 10:05:00+07',
     6,1500000,
     TIMESTAMPTZ '2026-12-09 10:15:00+07',
     'manifest-source-v1');
~~~

**W1's manifest becomes visible only at 10:18**, after W1 closed. W2's manifest finalizes at 10:15. At 10:10:30, **neither W1 nor W2 expected figures may enter conclusions**, even though the fixture table already stores them.

Production manifests track tenant/partition/source scope, checksums/ID coverage, signatures/versions, and attestation rights. This fixture models **counts and reported sums**, not full source ID set verification.

### 7.3. Watermark Progression

~~~sql
CREATE TEMP TABLE watermark_progress (
    observed_at timestamptz PRIMARY KEY,
    watermark_at timestamptz NOT NULL
);

INSERT INTO watermark_progress VALUES
    ('2026-12-09 10:00:00+07','2026-12-09 09:59:00+07'),
    ('2026-12-09 10:05:00+07','2026-12-09 10:03:30+07'),
    ('2026-12-09 10:08:30+07','2026-12-09 10:04:40+07'),
    ('2026-12-09 10:10:00+07','2026-12-09 10:07:00+07'),
    ('2026-12-09 10:13:30+07','2026-12-09 10:11:00+07'),
    ('2026-12-09 10:18:00+07','2026-12-09 10:14:00+07');

SELECT observed_at, watermark_at
FROM watermark_progress
ORDER BY observed_at;
~~~

Fixture watermarks are **monotonic and validly aggregated**. Multi-partition systems must never close on **`MAX`** across partitions while a slow partition remains active without idle evidence.

### 7.4. Loading Raw Deliveries (13 Event IDs + 2 Retries)

~~~sql
CREATE TEMP TABLE raw_deliveries (
    raw_delivery_id bigint
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_event_id text NOT NULL,
    tenant_id text NOT NULL,
    event_at timestamptz NOT NULL,
    received_at timestamptz NOT NULL,
    customer_id text,
    quantity integer,
    unit_price_vnd numeric(18,0),
    reported_amount_vnd numeric(18,0)
);

INSERT INTO raw_deliveries (
    source_event_id, tenant_id, event_at, received_at,
    customer_id, quantity, unit_price_vnd, reported_amount_vnd
)
VALUES
    ('E01','A','2026-12-09 10:00:20+07','2026-12-09 10:00:35+07',
     'C01',1,100000,100000),
    ('E02','A','2026-12-09 10:01:00+07','2026-12-09 10:01:15+07',
     'C02',1,150000,150000),
    ('E03','B','2026-12-09 10:01:40+07','2026-12-09 10:01:50+07',
     NULL,1,180000,180000),
    ('E04','A','2026-12-09 10:02:10+07','2026-12-09 10:02:20+07',
     'C04',2,60000,120000),
    ('E05','B','2026-12-09 10:04:00+07','2026-12-09 10:04:10+07',
     'C05',1,200000,200000),
    ('E06','B','2026-12-09 10:04:30+07','2026-12-09 10:09:00+07',
     'C06',1,250000,250000),
    ('E07','A','2026-12-09 10:03:20+07','2026-12-09 10:17:00+07',
     'C07',1,160000,160000),
    ('E08','A','2026-12-09 10:05:10+07','2026-12-09 10:05:20+07',
     'C08',1,300000,300000),
    ('E09','B','2026-12-09 10:05:40+07','2026-12-09 10:06:00+07',
     'C09',2,110000,220000),
    ('E10','B','2026-12-09 10:06:10+07','2026-12-09 10:07:00+07',
     'C10',2,125000,270000),
    ('E11','A','2026-12-09 10:07:50+07','2026-12-09 10:09:20+07',
     'C11',1,140000,140000),
    ('E12','B','2026-12-09 10:08:40+07','2026-12-09 10:11:00+07',
     'C12',1,310000,310000),
    ('E13','A','2026-12-09 10:09:10+07','2026-12-09 10:12:30+07',
     'C13',2,130000,260000);

-- Two exact retries preserving event time and payload.
INSERT INTO raw_deliveries (
    source_event_id, tenant_id, event_at, received_at,
    customer_id, quantity, unit_price_vnd, reported_amount_vnd
)
SELECT
    source_event_id, tenant_id, event_at,
    CASE
        WHEN source_event_id = 'E02'
            THEN TIMESTAMPTZ '2026-12-09 10:04:20+07'
        ELSE TIMESTAMPTZ '2026-12-09 10:06:30+07'
    END,
    customer_id, quantity, unit_price_vnd, reported_amount_vnd
FROM raw_deliveries
WHERE source_event_id IN ('E02','E09');

SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT (tenant_id,source_event_id))
        AS unique_source_events,
    SUM(reported_amount_vnd) AS raw_reported_amount
FROM raw_deliveries;
~~~

Totals: **15 raw deliveries**, **13 distinct source events**, **3,030,000 VND** raw total. Retries added **150,000 + 220,000 VND** artificially—not unique source revenue.

### 7.5. Detecting Conflicting Retries Before Selecting Canonical Rows

~~~sql
CREATE TEMP VIEW delivery_integrity AS
SELECT
    tenant_id, source_event_id,
    COUNT(*) AS raw_copies,
    COUNT(DISTINCT ROW(
        event_at, customer_id, quantity,
        unit_price_vnd, reported_amount_vnd
    )) AS distinct_payloads
FROM raw_deliveries
GROUP BY tenant_id, source_event_id;

SELECT *
FROM delivery_integrity
WHERE raw_copies > 1
ORDER BY tenant_id, source_event_id;
~~~

E02 and E09 both yield **`raw_copies=2, distinct_payloads=1`**. Any same-ID retries with **differing payloads** must **`BLOCK/HOLD`** rather than picking first or last arbitrarily.

This fixture treats `source_event_id` as an immutable event key. CDC streams with `UPDATE`/`DELETE` require namespaces, source transactions/versions, operation types, and current-state rules instead of collapsing entity mutations as duplicates.

### 7.6. Keeping First Delivery and Capturing Arrival Watermark

~~~sql
CREATE TEMP VIEW canonical_source_events AS
WITH ranked AS (
    SELECT
        r.*,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id, source_event_id
            ORDER BY received_at, raw_delivery_id
        ) AS rn
    FROM raw_deliveries r
)
SELECT
    tenant_id, source_event_id, event_at,
    received_at AS first_received_at,
    customer_id, quantity, unit_price_vnd,
    reported_amount_vnd
FROM ranked
WHERE rn = 1;

-- Ensure no events fall outside the two scheduled windows.
SELECT COUNT(*) AS out_of_scope_unique_events
FROM canonical_source_events e
LEFT JOIN scheduled_windows w
  ON e.event_at >= w.window_start
 AND e.event_at < w.window_end
WHERE w.window_start IS NULL;

CREATE TEMP VIEW classified_source_events AS
SELECT
    e.*,
    w.window_start,
    w.window_end,
    wm.watermark_at AS watermark_at_arrival,
    CASE
        WHEN wm.watermark_at IS NULL
            THEN 'UNKNOWN_WATERMARK'
        WHEN wm.watermark_at >= w.window_end
            THEN 'TOO_LATE'
        WHEN NULLIF(BTRIM(e.customer_id),'') IS NULL
            THEN 'MISSING_CUSTOMER'
        WHEN e.quantity IS NULL OR e.quantity <= 0
          OR e.unit_price_vnd IS NULL
          OR e.unit_price_vnd <= 0
          OR e.reported_amount_vnd IS NULL
          OR e.reported_amount_vnd < 0
            THEN 'INVALID_DOMAIN'
        WHEN e.reported_amount_vnd
             IS DISTINCT FROM
             (e.quantity * e.unit_price_vnd)
            THEN 'AMOUNT_MISMATCH'
        ELSE 'ACCEPT'
    END AS outcome
FROM canonical_source_events e
JOIN scheduled_windows w
  ON e.event_at >= w.window_start
 AND e.event_at < w.window_end
LEFT JOIN LATERAL (
    SELECT p.watermark_at
    FROM watermark_progress p
    WHERE p.observed_at <= e.first_received_at
    ORDER BY p.observed_at DESC
    LIMIT 1
) wm ON TRUE;
~~~

**Production preflight rule:** **BLOCK** whenever `out_of_scope_unique_events>0`, `distinct_payloads>1`, or identity is unverified. `JOIN scheduled_windows` would silently drop out-of-range events; the anti-join check guarantees none vanish unseen.

In live streaming, **`watermark_at_arrival` must come straight from the engine at processing time**, not from looking up a current watermark later. `watermark_progress` here reconstructs the historical timeline cleanly.

### 7.7. Inspecting Outcomes Prior to Aggregation

~~~sql
SELECT
    window_start, source_event_id,
    event_at, first_received_at,
    watermark_at_arrival, outcome,
    reported_amount_vnd
FROM classified_source_events
ORDER BY window_start, source_event_id;

SELECT
    window_start, outcome,
    COUNT(*) AS event_count,
    SUM(reported_amount_vnd) AS reported_amount_vnd
FROM classified_source_events
GROUP BY window_start, outcome
ORDER BY window_start, outcome;
~~~

Final results:

| Window | Outcome | IDs | Event Count | Reported Amount |
| --- | --- | --- | ---: | ---: |
| W1 | `ACCEPT` | E01, E02, E04, E05, E06 | **5** | **820,000 VND** |
| W1 | `MISSING_CUSTOMER` | E03 | **1** | **180,000 VND** |
| W1 | `TOO_LATE` | E07 | **1** | **160,000 VND** |
| W2 | `ACCEPT` | E08, E09, E11, E12, E13 | **5** | **1,230,000 VND** |
| W2 | `AMOUNT_MISMATCH` | E10 | **1** | **270,000 VND** |
| **Total** | **`ACCEPT`** | | **10** | **2,050,000 VND** |
| **Total** | **`INVALID`** | | **2** | **450,000 VND** |
| **Total** | **`TOO_LATE`** | | **1** | **160,000 VND** |

E10 has `quantity=2` and `unit_price=125,000`, computing **250,000 VND** rather than reported **270,000 VND**. Keep reported **270,000** intact in quarantine for reconciliation, **never auto-correcting** without authoritative approval.

E07 belongs to **W1 by event time**, yet arrived after W1 closed so it lands in the **late side output**, excluded from W1's accepted output under current policy.

## 8. PostgreSQL: Computing Four Checkpoints Without Peeking Into the Future

### 8.1. True As-Of Snapshot View

Driven by the checkpoint schedule and **independent window list**, counting only deliveries received by `as_of` and exposing expected figures only once finalized:

~~~sql
CREATE TEMP VIEW stream_window_snapshots AS
WITH checkpoints(as_of) AS (
    VALUES
        (TIMESTAMPTZ '2026-12-09 10:05:30+07'),
        (TIMESTAMPTZ '2026-12-09 10:10:30+07'),
        (TIMESTAMPTZ '2026-12-09 10:16:00+07'),
        (TIMESTAMPTZ '2026-12-09 10:21:00+07')
),
scope AS (
    SELECT
        c.as_of,
        w.window_start,
        w.window_end,
        p.watermark_at AS watermark_at_as_of,
        m.expected_unique,
        m.expected_amount_vnd,
        m.source_snapshot_version
    FROM checkpoints c
    CROSS JOIN scheduled_windows w
    LEFT JOIN LATERAL (
        SELECT p.watermark_at
        FROM watermark_progress p
        WHERE p.observed_at <= c.as_of
        ORDER BY p.observed_at DESC
        LIMIT 1
    ) p ON TRUE
    LEFT JOIN source_window_manifest m
      ON m.window_start = w.window_start
     AND m.finalized_at <= c.as_of
),
event_stats AS (
    SELECT
        s.as_of,
        s.window_start,
        COUNT(*) AS source_unique,
        COUNT(*) FILTER (
            WHERE e.outcome = 'ACCEPT'
        ) AS accepted,
        COUNT(*) FILTER (
            WHERE e.outcome NOT IN ('ACCEPT','TOO_LATE')
        ) AS invalid,
        COUNT(*) FILTER (
            WHERE e.outcome = 'TOO_LATE'
        ) AS too_late,
        COALESCE(SUM(e.reported_amount_vnd),0)
            AS source_amount,
        COALESCE(SUM(e.reported_amount_vnd)
            FILTER (WHERE e.outcome = 'ACCEPT'),0)
            AS accepted_amount,
        COALESCE(SUM(e.reported_amount_vnd)
            FILTER (
                WHERE e.outcome NOT IN ('ACCEPT','TOO_LATE')
            ),0) AS invalid_amount,
        COALESCE(SUM(e.reported_amount_vnd)
            FILTER (WHERE e.outcome = 'TOO_LATE'),0)
            AS too_late_amount
    FROM scope s
    JOIN classified_source_events e
      ON e.window_start = s.window_start
     AND e.first_received_at <= s.as_of
    GROUP BY s.as_of, s.window_start
),
raw_stats AS (
    SELECT
        s.as_of, s.window_start,
        COUNT(*) AS raw_deliveries
    FROM scope s
    JOIN raw_deliveries r
      ON r.event_at >= s.window_start
     AND r.event_at < s.window_end
     AND r.received_at <= s.as_of
    GROUP BY s.as_of, s.window_start
),
numbers AS (
    SELECT
        s.*,
        COALESCE(r.raw_deliveries,0) AS raw_deliveries,
        COALESCE(e.source_unique,0) AS source_unique,
        COALESCE(e.accepted,0) AS accepted,
        COALESCE(e.invalid,0) AS invalid,
        COALESCE(e.too_late,0) AS too_late,
        COALESCE(e.source_amount,0) AS source_amount,
        COALESCE(e.accepted_amount,0) AS accepted_amount,
        COALESCE(e.invalid_amount,0) AS invalid_amount,
        COALESCE(e.too_late_amount,0) AS too_late_amount
    FROM scope s
    LEFT JOIN event_stats e
      ON e.as_of = s.as_of
     AND e.window_start = s.window_start
    LEFT JOIN raw_stats r
      ON r.as_of = s.as_of
     AND r.window_start = s.window_start
),
states AS (
    SELECT
        n.*,
        raw_deliveries - source_unique AS exact_retry_copies,
        source_unique - too_late AS ontime_admitted,
        CASE
            WHEN watermark_at_as_of IS NULL
                THEN 'UNKNOWN_WATERMARK'
            WHEN watermark_at_as_of < window_end
                THEN 'PROVISIONAL'
            ELSE 'CLOSED_BY_WATERMARK'
        END AS window_state,
        CASE
            WHEN expected_unique IS NULL
                THEN 'MANIFEST_NOT_FINAL'
            WHEN source_unique < expected_unique
                THEN 'SOURCE_GAP'
            WHEN source_unique > expected_unique
                THEN 'SOURCE_OVER_EXPECTED'
            WHEN source_amount <> expected_amount_vnd
                THEN 'SOURCE_AMOUNT_MISMATCH'
            ELSE 'SOURCE_RECONCILED'
        END AS source_state
    FROM numbers n
)
SELECT
    t.*,
    CASE
        WHEN window_state = 'UNKNOWN_WATERMARK'
            THEN 'HOLD_WATERMARK'
        WHEN window_state = 'PROVISIONAL'
            THEN 'PROVISIONAL'
        WHEN source_state = 'MANIFEST_NOT_FINAL'
            THEN 'CLOSED_AWAITING_MANIFEST'
        WHEN source_state <> 'SOURCE_RECONCILED'
            THEN 'CLOSED_SOURCE_GAP'
        ELSE 'FINAL_RECONCILED'
    END AS finality_state,
    CASE
        WHEN raw_deliveries < source_unique
          OR source_unique <> accepted + invalid + too_late
          OR source_amount <>
              accepted_amount + invalid_amount + too_late_amount
            THEN 'BLOCK_INVARIANT'
        WHEN window_state <> 'CLOSED_BY_WATERMARK'
            THEN 'HOLD_WINDOW_OPEN'
        WHEN source_state = 'MANIFEST_NOT_FINAL'
            THEN 'HOLD_MANIFEST'
        WHEN source_state <> 'SOURCE_RECONCILED'
            THEN 'HOLD_SOURCE_GAP'
        WHEN invalid > 0 OR too_late > 0
            THEN 'HOLD_QUALITY'
        ELSE 'PASS_FULL'
    END AS publish_gate
FROM states t;
~~~

**Two vital details:**

1. An event's `outcome` binds to **watermark at first receipt**, never retroactively re-evaluating E06 with the latest checkpoint watermark.
2. `expected_unique`/`expected_amount_vnd` stay **NULL until manifest finalization**, never turning into 0 or observed counts.

This view is a **historical SQL simulation**. Live engines emit early/late triggers differently; keep SQL audits and engine configs aligned on **policy**, especially when `allowed_lateness > 0`.

### 8.2. Per-Window, Per-Checkpoint Results

~~~sql
SELECT
    as_of,
    window_start,
    raw_deliveries, source_unique,
    accepted, invalid, too_late,
    source_amount,
    expected_unique,
    window_state, source_state,
    finality_state, publish_gate
FROM stream_window_snapshots
ORDER BY as_of, window_start;
~~~

| As-of | Window | Raw | Unique | ACCEPT | INVALID | TOO_LATE | Finality |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| **10:05:30** | W1 | 6 | 5 | 4 | 1 | 0 | `PROVISIONAL` |
| **10:05:30** | W2 | 1 | 1 | 1 | 0 | 0 | `PROVISIONAL` |
| **10:10:30** | W1 | 7 | 6 | 5 | 1 | 0 | `CLOSED_AWAITING_MANIFEST` |
| **10:10:30** | W2 | 5 | 4 | 3 | 1 | 0 | `PROVISIONAL` |
| **10:16:00** | W1 | 7 | 6 | 5 | 1 | 0 | `CLOSED_AWAITING_MANIFEST` |
| **10:16:00** | W2 | 7 | 6 | 5 | 1 | 0 | `FINAL_RECONCILED` |
| **10:21:00** | W1 | 8 | 7 | 5 | 1 | 1 | `FINAL_RECONCILED` |
| **10:21:00** | W2 | 7 | 6 | 5 | 1 | 0 | `FINAL_RECONCILED` |

**Every `FINAL_RECONCILED` row holds `publish_gate=HOLD_QUALITY`** under strict policy due to content faults or late exclusions.

W1 at 10:10:30 illustrates the core takeaway: **the watermark closed W1, yet the manifest has not finalized**. Never advertise it as "100% complete." Only at 10:21, after E07 and W1's manifest arrive, is **source completeness** proven—even though E07 stays outside accepted totals.

### 8.3. Checkpoint Totals

~~~sql
SELECT
    as_of,
    SUM(raw_deliveries) AS raw_deliveries,
    SUM(source_unique) AS source_unique,
    SUM(exact_retry_copies) AS retries,
    SUM(accepted) AS accepted,
    SUM(invalid) AS invalid,
    SUM(too_late) AS too_late,
    SUM(source_amount) AS source_amount,
    SUM(accepted_amount) AS accepted_amount,
    SUM(invalid_amount) AS invalid_amount,
    SUM(too_late_amount) AS too_late_amount,
    COUNT(*) FILTER (
        WHERE expected_unique IS NULL
    ) AS windows_without_final_manifest
FROM stream_window_snapshots
GROUP BY as_of
ORDER BY as_of;
~~~

| Checkpoint | Raw | Unique | Retry | ACCEPT | INVALID | TOO_LATE | Reported Amount |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **10:05:30** | **7** | **6** | 1 | 5 | 1 | 0 | **1,050,000 VND** |
| **10:10:30** | **12** | **10** | 2 | 8 | 2 | 0 | **1,930,000 VND** |
| **10:16:00** | **14** | **12** | 2 | 10 | 2 | 0 | **2,500,000 VND** |
| **10:21:00** | **15** | **13** | 2 | 10 | 2 | 1 | **2,660,000 VND** |

Notice: between 10:16 and 10:21, `unique` rises 12 → 13 and `source_amount` rises 2,500,000 → 2,660,000, while `accepted` **stays 10** because E07 routed solely to **`TOO_LATE`**.

### 8.4. SQL Invariant Verification

~~~sql
SELECT
    as_of,
    window_start,
    raw_deliveries,
    source_unique,
    accepted, invalid, too_late,
    raw_deliveries - source_unique AS retry_copies,
    source_unique - (accepted + invalid + too_late)
        AS event_count_delta,
    source_amount
        - (accepted_amount + invalid_amount + too_late_amount)
        AS reported_amount_delta_vnd,
    CASE
        WHEN raw_deliveries >= source_unique
         AND source_unique = accepted + invalid + too_late
         AND source_amount =
             accepted_amount + invalid_amount + too_late_amount
            THEN 'TRANSFORM_RECONCILED'
        ELSE 'TRANSFORM_NOT_RECONCILED'
    END AS transform_gate
FROM stream_window_snapshots
ORDER BY as_of, window_start;
~~~

All eight rows must show:

- `event_count_delta = 0`.
- `reported_amount_delta_vnd = 0`.
- `transform_gate = TRANSFORM_RECONCILED`.

This proves **internal routing conserves events and reported amounts**, yet does **not** replace source manifest reconciliation, E10 accuracy validation, or publication clearance.

### 8.5. Querying As-Of States Instead of Latest-Only

~~~sql
SELECT
    as_of, window_start, window_end,
    watermark_at_as_of,
    expected_unique,
    source_unique,
    ROUND(
        100.0 * accepted / NULLIF(source_unique,0), 2
    ) AS accepted_pct_of_observed,
    ROUND(
        100.0 * accepted / NULLIF(ontime_admitted,0), 2
    ) AS accepted_pct_of_admitted,
    finality_state, publish_gate
FROM stream_window_snapshots
ORDER BY as_of, window_start;
~~~

Two distinct ratios for W1 at 10:21:

- **Accepted / observed source:** \(5/7 \approx 71.43\%\).
- **Accepted / on-time admitted:** \(5/6 \approx 83.33\%\).

**Never label two different denominators with the same metric name**, especially on dashboards or alerting rules.

## 9. Publishing Results: Early, On-Time, Final, and Corrected

### 9.1. Versioned Result Output Schema

An output contract should include:

| Field | Meaning |
| --- | --- |
| `window_id`, `window_start/end` | Event-time window bounds |
| `as_of` | Data snapshot timestamp |
| `watermark_at_as_of` | Stream progress evidence |
| `manifest_version/finalized_at` | Source sealing evidence (nullable prior to close) |
| `policy_version` | Allowed lateness, DQ rules, NULL handling |
| `aggregation_mode` | Early/on-time/late; accumulating vs. discarding |
| `metric_name`, `numerator`, `denominator` | Preserves ratio semantics |
| `revision` | Release revision for the same window/policy |
| `change_type` | `INSERT`, `UPSERT`, `RETRACT`, `CORRECTION` |
| `window_state` | `PROVISIONAL` vs. `CLOSED_BY_WATERMARK` |
| `source_state` | `MANIFEST_NOT_FINAL`, `SOURCE_GAP`, `SOURCE_RECONCILED` |
| `publish_gate` | `PASS_FULL`, `PASS_PARTIAL`, `HOLD`, `BLOCK` |
| `producer/source_scope` | Source, partition, tenant, offset range |
| `lineage` | Run ID, source snapshot, rule hash, reference snapshot |

Example **provisional metric**:

~~~text
dataset=order_events
window=W1:[10:00,10:05)
as_of=2026-12-09T10:05:30+07:00
policy_version=stream-dq-v1
watermark=2026-12-09T10:03:30+07:00
source_manifest_status=MANIFEST_NOT_FINAL
raw_deliveries=6
observed_unique=5
accepted=4
invalid=1
too_late=0
accepted_rate_observed=4/5=80.00%
window_state=PROVISIONAL
publish_gate=HOLD_WINDOW_OPEN
revision=early-001
report_label=EARLY_ESTIMATE_SUBJECT_TO_CHANGE
~~~

Example **W1 source-reconciled yet held from full release**:

~~~text
dataset=order_events
window=W1:[10:00,10:05)
as_of=2026-12-09T10:21:00+07:00
policy_version=stream-dq-v1
watermark=2026-12-09T10:14:00+07:00
manifest_version=manifest-source-v1
manifest_expected_events=7
observed_unique=7
on_time_admitted=6
accepted=5
invalid=1
too_late=1
reported_source_amount_vnd=1160000
accepted_amount_vnd=820000
invalid_amount_vnd=180000
too_late_amount_vnd=160000
window_state=CLOSED_BY_WATERMARK
source_state=SOURCE_RECONCILED
finality_state=FINAL_RECONCILED
publish_gate=HOLD_QUALITY
revision=final-001
report_label=SOURCE_FINAL_NOT_FULLY_PUBLISHABLE
~~~

**The second record is still not a complete revenue report across all seven events.** If a consumer reads only the accepted subset, **820,000 VND** must be explicitly labeled as the reported amount of **five accepted events**, not total W1 revenue.

### 9.2. Updating vs. Summing Emissions

Suppose W1 emits:

1. Early emission: `accepted=4`.
2. On-time emission: `accepted=5`.
3. Final-confirmed emission: `accepted=5`.

If a consumer **sums** all three, it prints **14**—nonsense. Enforce a clear contract:

- **UPSERT/replace** on `(window_id,metric_name,policy_version)` for **cumulative snapshots**, or
- **RETRACT old + INSERT new**, or
- **DELTA ADD** strictly when the engine emits true deltas rather than cumulative counts.

You cannot infer semantics from the column name `count`. Always record **`emission_type`**, **`revision`**, and **`accumulation_mode`**.

### 9.3. When May a Window Be Marked Final?

A strict policy may require all of:

1. Watermark closed the window with no pending accepted late firings under that version.
2. Source manifest sealed matching tenant/partition scope.
3. Unique event IDs/offset ranges, counts, and reported sums reconciled.
4. Every event classified without key loss or multiplication.
5. Critical rules finished with evidence; zero unresolved `UNKNOWN`s.
6. No quarantined items outside consumer approval.
7. Reference and schema versions pinned/final.
8. Snapshots/sinks committed and downstream notified of revision.
9. Deadlines tracked independently even when final completeness passes.

If closed without a manifest: use **`CLOSED_AWAITING_MANIFEST`**, never `PASS_FULL`. If manifest arrives with fewer observed events than expected: **`CLOSED_SOURCE_GAP`** and investigate.

## 10. Late Corrections After Window Close

### 10.1. E07 Arriving After Watermark Close

E07 is **content-valid** (customer, quantity, amount) yet belongs to W1 and arrived at **10:17**, well after W1 closed on watermark 10:07 at 10:10.

Under policy v1:

- Write E07 to **`TOO_LATE` side output** with reason and provenance.
- Include E07 in **source observed/reconciled** counts upon manifest arrival.
- **Never auto-add** E07 to the closed accepted aggregate.
- Keep W1 accepted totals at **5 events / 820,000 VND**.
- Disclose **160,000 VND source-reported excluded under policy**.

At 10:21, W1 reaches **`source count = manifest count = 7`**, yet **full publication stays `HOLD_QUALITY`** due to E03's missing customer and E07's lateness.

### 10.2. What If the Business Approves Admitting the Correction?

An amended policy can permit:

- An owner-approved **correction run**.
- Full provenance recording source data, CDC versions, event IDs, watermark history, and consumer scope.
- Re-evaluating E07 as admitted inside a **corrected window revision**.
- Emitting a **retraction** for the prior aggregate plus a versioned **replacement**, or version-guarded `UPSERT`.
- Retaining historical lateness and SLA-breach records.

If valid E07 is admitted while E03 remains unfixed, corrected W1 reports:

- **6 accepted events** (E01, E02, E04, E05, E06, E07).
- **980,000 VND accepted** (820,000 + 160,000).
- **1 invalid event** (E03), **180,000 VND**.
- **0 events currently excluded from corrected aggregate for lateness**, yet **1 event historically arrived past deadline**.

Therefore, **`historical_late_event_count=1` must never reset to 0**. Even with E07 admitted, strict quality gates still **`HOLD_QUALITY`** because of E03.

### 10.3. Two Distinct Quality Facts

- **Admitted into corrected result:** status under *correction policy*.
- **Originally arrived late:** historical fact under *arrival time and runtime watermark*.

Never erase timeliness breaches via retroactive admission. Keep both metrics separate so backfills cannot paint historical SLAs artificially green.

### 10.4. Preserving Historical Results

Store releases in an append-only table keyed by:

`(window_start,metric_name,policy_version,revision)`

with columns `as_of,source_snapshot,watermark,evaluation_mode,emission_type,counts,sums,gate,published_at`. Advance a controlled **current pointer** without deleting older revisions. For backward compatibility, expose separate APIs for **latest provisional** vs. **latest approved final** rather than mutating numbers unexpectedly on one endpoint.

## 11. Java 17+: Two-Axis Window Quality Gate

Using standard libraries, `BigDecimal`, and `Instant`, this Java program needs **no Kafka**—it evaluates evidenced profiles from ingestion/stream processors, returning **`Finality`** and **`Gate`** separately under a strict policy requiring **zero invalid/too-late events for full publication**.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

public class WindowFinalityAndQualityGate {

    enum Finality {
        PROVISIONAL,
        CLOSED_AWAITING_MANIFEST,
        CLOSED_SOURCE_GAP,
        FINAL_RECONCILED
    }

    enum Gate {
        BLOCK_INVARIANT,
        HOLD_WINDOW_OPEN,
        HOLD_MANIFEST,
        HOLD_SOURCE_GAP,
        HOLD_QUALITY,
        PASS_FULL
    }

    record WindowProfile(
        String windowId,
        Instant windowEnd,
        Instant asOf,
        Instant watermarkAtAsOf,
        Instant manifestFinalizedAt,
        Long expectedUnique,
        BigDecimal expectedAmountVnd,
        long rawDeliveries,
        long sourceUnique,
        long accepted,
        long invalid,
        long tooLate,
        BigDecimal sourceAmount,
        BigDecimal acceptedAmount,
        BigDecimal invalidAmount,
        BigDecimal tooLateAmount,
        long conflictingRetryKeys
    ) {}

    record Result(
        String windowId,
        Finality finality,
        Gate gate,
        String reason,
        long sourceUnique,
        long accepted,
        long invalid,
        long tooLate
    ) {}

    private static boolean same(BigDecimal a, BigDecimal b) {
        return a != null && b != null && a.compareTo(b) == 0;
    }

    static Result evaluate(WindowProfile p) {
        if (p == null) {
            return new Result(
                "UNKNOWN", Finality.PROVISIONAL,
                Gate.BLOCK_INVARIANT, "MISSING_PROFILE", 0, 0, 0, 0
            );
        }

        String id = p.windowId() == null ? "UNKNOWN" : p.windowId();
        boolean validStructure =
            !id.isBlank()
            && p.windowEnd() != null
            && p.asOf() != null
            && p.watermarkAtAsOf() != null
            && p.rawDeliveries() >= 0
            && p.sourceUnique() >= 0
            && p.accepted() >= 0
            && p.invalid() >= 0
            && p.tooLate() >= 0
            && p.conflictingRetryKeys() == 0
            && p.rawDeliveries() >= p.sourceUnique()
            && p.sourceUnique() == p.accepted()
                + p.invalid() + p.tooLate()
            && p.sourceAmount() != null
            && p.acceptedAmount() != null
            && p.invalidAmount() != null
            && p.tooLateAmount() != null
            && same(
                p.sourceAmount(),
                p.acceptedAmount()
                    .add(p.invalidAmount())
                    .add(p.tooLateAmount())
            );

        if (!validStructure) {
            return new Result(
                id, Finality.PROVISIONAL,
                Gate.BLOCK_INVARIANT, "CONFLICT_OR_NON_CONSERVATION",
                p.sourceUnique(), p.accepted(),
                p.invalid(), p.tooLate()
            );
        }

        boolean closed =
            !p.watermarkAtAsOf().isBefore(p.windowEnd());

        if (!closed) {
            return new Result(
                id, Finality.PROVISIONAL,
                Gate.HOLD_WINDOW_OPEN, "WAIT_FOR_WATERMARK",
                p.sourceUnique(), p.accepted(),
                p.invalid(), p.tooLate()
            );
        }

        boolean manifestVisible =
            p.manifestFinalizedAt() != null
            && !p.manifestFinalizedAt().isAfter(p.asOf())
            && p.expectedUnique() != null
            && p.expectedAmountVnd() != null;

        if (!manifestVisible) {
            return new Result(
                id, Finality.CLOSED_AWAITING_MANIFEST,
                Gate.HOLD_MANIFEST, "SOURCE_NOT_FINAL",
                p.sourceUnique(), p.accepted(),
                p.invalid(), p.tooLate()
            );
        }

        if (p.expectedUnique() < 0
                || p.sourceUnique() > p.expectedUnique()) {
            return new Result(
                id, Finality.CLOSED_SOURCE_GAP,
                Gate.BLOCK_INVARIANT, "INVALID_OR_EXCESS_SOURCE_COUNT",
                p.sourceUnique(), p.accepted(),
                p.invalid(), p.tooLate()
            );
        }

        if (p.sourceUnique() < p.expectedUnique()
                || !same(
                    p.sourceAmount(), p.expectedAmountVnd()
                )) {
            return new Result(
                id, Finality.CLOSED_SOURCE_GAP,
                Gate.HOLD_SOURCE_GAP, "SOURCE_NOT_RECONCILED",
                p.sourceUnique(), p.accepted(),
                p.invalid(), p.tooLate()
            );
        }

        if (p.invalid() > 0 || p.tooLate() > 0) {
            return new Result(
                id, Finality.FINAL_RECONCILED,
                Gate.HOLD_QUALITY, "SOURCE_FINAL_BUT_QUALITY_NOT_FULL",
                p.sourceUnique(), p.accepted(),
                p.invalid(), p.tooLate()
            );
        }

        return new Result(
            id, Finality.FINAL_RECONCILED,
            Gate.PASS_FULL, "FULL_WINDOW_PASSED",
            p.sourceUnique(), p.accepted(),
            p.invalid(), p.tooLate()
        );
    }

    static BigDecimal vnd(long amount) {
        return BigDecimal.valueOf(amount);
    }

    public static void main(String[] args) {
        Instant w1End = Instant.parse("2026-12-09T03:05:00Z");
        Instant w2End = Instant.parse("2026-12-09T03:10:00Z");
        Instant at1030 = Instant.parse("2026-12-09T03:10:30Z");
        Instant at1600 = Instant.parse("2026-12-09T03:16:00Z");
        Instant at2100 = Instant.parse("2026-12-09T03:21:00Z");
        Instant wm1030 = Instant.parse("2026-12-09T03:07:00Z");
        Instant wm1600 = Instant.parse("2026-12-09T03:11:00Z");
        Instant wm2100 = Instant.parse("2026-12-09T03:14:00Z");
        Instant manifestW1 = Instant.parse("2026-12-09T03:18:00Z");
        Instant manifestW2 = Instant.parse("2026-12-09T03:15:00Z");

        List<WindowProfile> samples = List.of(
            new WindowProfile(
                "W1@10:10:30", w1End, at1030, wm1030,
                manifestW1, null, null,
                7, 6, 5, 1, 0,
                vnd(1000000), vnd(820000), vnd(180000), vnd(0), 0
            ),
            new WindowProfile(
                "W2@10:10:30", w2End, at1030, wm1030,
                manifestW2, null, null,
                5, 4, 3, 1, 0,
                vnd(930000), vnd(660000), vnd(270000), vnd(0), 0
            ),
            new WindowProfile(
                "W2@10:16:00", w2End, at1600, wm1600,
                manifestW2, 6L, vnd(1500000),
                7, 6, 5, 1, 0,
                vnd(1500000), vnd(1230000), vnd(270000), vnd(0), 0
            ),
            new WindowProfile(
                "W1@10:21:00", w1End, at2100, wm2100,
                manifestW1, 7L, vnd(1160000),
                8, 7, 5, 1, 1,
                vnd(1160000), vnd(820000), vnd(180000), vnd(160000), 0
            )
        );

        for (WindowProfile p : samples) {
            System.out.println(evaluate(p));
        }
        // W1@10:10:30: CLOSED_AWAITING_MANIFEST / HOLD_MANIFEST
        // W2@10:10:30: PROVISIONAL / HOLD_WINDOW_OPEN
        // W2@10:16:00: FINAL_RECONCILED / HOLD_QUALITY
        // W1@10:21:00: FINAL_RECONCILED / HOLD_QUALITY
    }
}
~~~

### 11.1. What the Sample Java Class Does Not Prove

- The manifest is **assumed verified by source**; production must verify **source signatures, event ID/sequence coverage, and per-partition/tenant completeness**.
- `conflictingRetryKeys` comes from independent **identity/payload profiling** rather than raw inspection inside Java.
- `watermarkAtAsOf` must reflect the real per-partition/stream watermark at that checkpoint.
- `UNKNOWN_REFERENCE` and `NOT_APPLICABLE` are omitted from the fixture and must be modeled explicitly in production.
- `PASS_FULL` is meaningful **only over supplied invariants and policy**, never proving fields match external reality.
- A single event can fail multiple rules; `invalid` counts **unique excluded events**, not total rule findings.
- Java enforces neither sink transactions nor consumer SLAs/authorization.
- CDC sources with updates/retractions must track **as-of state and operation versions**, rather than counting every message as a new event.

## 12. Common Misconceptions

### 12.1. "Window End Time Passed on the Clock, So It's Final"

**False.** Wall-clock passing 10:05 does not mean the watermark passed 10:05. Backlogs, slow partitions, or idle sources can hold it back. Here W1 stays open at 10:05:30 because watermark is only 10:03:30.

### 12.2. "Once the Watermark Closes, No More Events Can Arrive"

**False.** E07 belongs to W1 yet arrives at 10:17. `allowed_lateness=0` routes it to late side output, yet sources can still transmit delayed records after close.

### 12.3. "Watermark Closed Means 100% Source Completeness"

**False.** At 10:10:30 W1 closed yet lacked a sealed manifest. There is insufficient basis to claim full source delivery.

### 12.4. "Manifest Matched Means Quality Passed"

**False.** At 10:21 manifest counts and amounts match, yet E03 lacks customer ID, E10 failed amount math, and E07 was too late. Completeness and validity/timeliness are separate dimensions.

### 12.5. "Once Finalized, Aggregates Can Never Change"

**False.** Approved late corrections, CDC edits, or backfills can amend results via **versioned revisions or retractions**, retaining old publications and change audits.

### 12.6. "A Metric Dropping From 80% to 71% Means Data Got Worse"

Not necessarily. W1 had **5/6** accepted among on-time arrivals and **5/7** once an extra `TOO_LATE` event arrived. Check **denominators, policy, window state, and source completeness** before declaring a trend.

### 12.7. "`AVG(window_error_rate)` Equals the Stream Error Rate"

False whenever windows vary in size. Across windows with \(n_j\) events and \(b_j\) defective events:

\[
r_{\mathrm{global}}=\frac{\sum_j b_j}{\sum_j n_j}.
\]

Take an unweighted mean of \(b_j/n_j\) only when intentionally giving every window **equal weight**. Never mix two differently weighted rates under one metric name.

### 12.8. "Receiving Each Event Once Guarantees Exactly-Once"

False. End-to-end semantics depend on producer identity, broker replays, engine state, checkpoints, sink transactions, and idempotency. Two distinct event IDs representing the same business order still cause business duplication even under per-event exactly-once delivery.

## 13. Joint Control Over Timeliness, References, and Source Quality

### 13.1. A Late Event Can Have Completely Valid Content

E07 passed customer, quantity, and amount checks. It was excluded from **W1 published aggregates under policy v1** strictly for arriving past close.

Separate these counts:

- `field_invalid_count`: record-level evidence defects.
- `too_late_count`: events barred from window admission by policy.
- `historical_late_arrival_count`: events genuinely arriving past cutoff.
- `source_unique_count`: distinct source events observed.
- `accepted_window_count`: events admitted into window aggregates under policy.
- `recovery_count`: events later remediated or reinstated.

One event can carry both **`TOO_LATE + INVALID_FIELD`**; keep all rule findings while counting each distinct quarantined event once.

### 13.2. Asynchronous Reference Arrivals

If an order arrives before its product catalog update, `UNKNOWN_REFERENCE_WAITING` indicates **temporary insufficient evidence**, not automatically `INVALID_REFERENCE`. Enforce:

- Contracted wait grace.
- Source/reference effective time.
- Tenant/source-scoped temporal joins.
- Rule versions and pending-state TTLs.
- Counters of unresolved records.
- Transitions upon reference arrival or expiry.
- Post-update reconciliation.

Never coerce `UNKNOWN` to `PASS` to inflate provisional pass rates, nor to `FAIL` without complete evidence.

### 13.3. Streaming Drift and Small Sample Sizes

A provisional window with one non-NULL event showing 0% missingness reflects **n=1**, proving nothing about stability. Dashboards need raw counts, sample sizes, baselines, and seasonality, gating aggregate alerts on minimum sample sizes.

However, **one confirmed critical error** still quarantines that record immediately without waiting for statistical significance.

## 14. Monitoring: Dashboards Must Communicate Data Maturity

| Metric | Example Denominator / Scope | Meaning |
| --- | --- | --- |
| `window_state` | Watermark vs. `window_end` | Open vs. closed |
| `finality_state` | Window + manifest evidence | Provisional, awaiting, gap, reconciled |
| `source_state` | Sealed manifest / expected / observed | Source completeness |
| `raw_delivery_count` | Physical delivery attempts | Broker/retry diagnostics |
| `distinct_source_event_count` | Event IDs after dedup | Observed source volume |
| `exact_retry_copies` | Raw − distinct (conflict-free) | Technical retry load |
| `conflicting_retry_keys` | Same ID, differing payload | Critical integrity fault |
| `accepted_count` | Unique admitted events | Current valid subset |
| `invalid_count` | Unique source events failing content rules | Field defects |
| `too_late_count` | Unique events barred by window admission | Watermark/latency impact |
| `source_manifest_coverage` | Distinct / manifest expected (when sealed) | Source completeness |
| `accepted_rate_observed` | Accepted / observed unique | Acceptance over all observed |
| `accepted_rate_admitted` | Accepted / non-too-late unique | Content quality among admitted |
| `reported_amount_delta_vnd` | Source − (accepted+invalid+late) | Monetary conservation |
| `event_time_lag_p95` | `received_at − event_at` | Source delay detection |
| `watermark_lag` | Wall clock − watermark | Delayed window progression |
| `manifest_finalization_lag` | `manifest_finalized_at − window_end` | Late source sealing |
| `quality_hold_age` | Age of `HOLD_QUALITY` | Persistent quarantine backlog |
| `revision_count` | Revisions per snapshot/window | Correction churn |
| `historical_sla_breach_count` | Breaches preserved post-recovery | Period timeliness |
| `sink_upsert_conflict_count` | Sink key/version mismatches | Prevents state corruption |

Tag metrics by **window, source, tenant, and rule version**, while keeping **PII and sensitive payloads out of metric labels**. Restrict detailed quarantine tables behind ACLs and retention limits.

### 14.1. Example Status-Aware Alert

~~~text
DATA_QUALITY / WINDOW_FINALITY
source=orders_stream
window=W1:[10:00,10:05)
as_of=2026-12-09T10:10:30+07:00
watermark=2026-12-09T10:07:00+07:00
window_state=CLOSED_BY_WATERMARK
source_state=MANIFEST_NOT_FINAL
finality_state=CLOSED_AWAITING_MANIFEST
raw_deliveries=7
observed_unique=6
accepted=5
invalid=1
too_late=0
publish_gate=HOLD_MANIFEST
next_action=wait_or_escalate_source_finalization_by_SLA
~~~

This triggers **monitoring or escalation** if the manifest misses its SLA, without falsely blaming missing source data beforehand. When W1's manifest seals at 10:18, emit a **new revision** status while retaining alert history.

### 14.2. Cause-Specific Routing

| Trigger | Owner / Investigation Team | Action |
| --- | --- | --- |
| Watermark stalled | Streaming platform / source | Check partition lag, idleness, backpressure |
| Window closed, manifest unsealed | Producer / source owner | Enforce finalization SLA |
| Manifest final, observed count low | Producer + ingestion | Reconcile source offsets/IDs and missing partitions |
| Raw climbs while unique stays flat | Ingestion / retry | Check retry storms and idempotency |
| Too-late spikes | Producer latency / watermark policy | Diagnose delivery delays vs. tight policy |
| Field-invalid spikes | Data owner / schema team | Inspect mappings and source contracts |
| Sink total fails conservation | Pipeline owner | `BLOCK` publish; reconcile at key level |
| Excessive revision churn | Platform + consumer | Audit triggers, accumulation, retractions |
| Provisional metric treated as official | BI / API owner | Enforce output contracts and finality flags |

Good quality gates declare explicit **owners, severities, scopes, thresholds, deadlines, and runbooks**. Ambiguity must **never default to `PASS`**.

## 15. Incident Runbook When "Final" Figures Suddenly Shift

1. **Identify versions:** window ID, policy version, revision, as-of timestamp, publication mode.
2. **Capture source proof:** source snapshots, manifests, offsets, producer health.
3. **Capture watermark proof:** per-partition watermarks at arrival and window close.
4. **Verify event identities:** raw deliveries, retry IDs, CDC versions, payload conflicts.
5. **Reconcile key sets:** which events were added, removed, edited, duplicated, or mis-windowed?
6. **Verify denominators:** did provisional and final share identical populations/eligibility?
7. **Verify references/schemas:** rule logic, versions, effective times, NULL/`UNKNOWN`s.
8. **Verify sink semantics:** `UPSERT`/retraction/delta behavior, idempotency, committed offsets.
9. **Classify root cause:** late event, source edit, trigger replay, config bug, or dropped partition.
10. **Protect consumers:** pause full releases while scope is unclear; post an incident banner.
11. **Remediate:** fix source/policy or ingest authoritative corrections.
12. **Controlled backfill/replay:** pin inputs, expected IDs, watermark history, output version.
13. **Post-fix reconciliation:** counts/amounts, keys, accepted/quarantined sets, downstream.
14. **Publish new revision:** retain old snapshot; disclose delta and timeliness breach.
15. **Monitor forward:** confirm subsequent windows stay clean.

**Never flip `"final=true"` manually** until source evidence is reconciled. Technical watermark progress and business fitness for use carry separate accountabilities.

## 16. Three-Gate Operating Flow

~~~mermaid
flowchart TD
    A["Producer + source evidence"] --> B["Raw stream delivery"]
    B --> C{"Event identity / retry conflict?"}
    C -->|Conflict| X["BLOCK integrity + quarantine"]
    C -->|Pass| D["Canonical event + arrival watermark"]
    D --> E{"Window admission policy"}
    E -->|Too late| F["Late side output + audit"]
    E -->|Admitted| G["Field/reference validation"]
    G -->|Invalid / unknown| H["Invalid or pending queue"]
    G -->|Pass| I["Accepted window aggregate"]
    F --> J["As-of window snapshot"]
    H --> J
    I --> J
    J --> K{"Watermark closed?"}
    K -->|No| L["PROVISIONAL result"]
    K -->|Yes| M{"Manifest sealed and reconciled?"}
    M -->|No| N["CLOSED_AWAITING / SOURCE_GAP"]
    M -->|Yes| O["FINAL_RECONCILED"]
    O --> P{"Quality + consumer gate"}
    P -->|No| Q["HOLD_QUALITY / approved partial"]
    P -->|Yes| R["PASS_FULL versioned publish"]
    Q --> S["Correction / replay / revision"]
    N --> S
    S --> J
~~~

**Incomplete or unsealed sources** remain separate from **received records failing field rules**. Publication clearance occurs only after evaluating window state, source state, and quality state together.

## 17. Practice Exercises

Using tables `scheduled_windows`, `source_window_manifest`, `watermark_progress`, `raw_deliveries` and views `delivery_integrity`, `canonical_source_events`, `classified_source_events`, `stream_window_snapshots`:

1. **Concepts:** distinguish `PROVISIONAL`, `CLOSED_BY_WATERMARK`, `FINAL_RECONCILED`, and `PASS_FULL`.
2. **Time semantics:** distinguish `event_at`, `received_at`, `as_of`, and `manifest_finalized_at`.
3. **Window boundary:** does an event at exactly 10:05:00 belong to W1 or W2? Why?
4. **Watermark vs. manifest:** at 10:10:30 W1 closed without a manifest. Can you declare "source complete"?
5. **Late acceptance:** why did E06 (10:04:30 arriving at 10:09) still enter accepted W1?
6. **Too late:** why was E07 arriving at 10:17 barred from accepted W1 under policy v1?
7. **Raw retries:** prove 15 raw deliveries, 13 unique events, and 2 exact retry copies.
8. **Payload conflict:** if one E02 retry changes its amount, what must happen before deduplication?
9. **Manifest timing:** why must the query exclude W1's expected row before 10:18 even though the table contains it?
10. **Checkpoint 10:05:30:** compute raw/unique/accepted/invalid for W1 and W2.
11. **Checkpoint 10:10:30:** compute W1 (7 raw/6 unique) and W2 (5 raw/4 unique); classify finality.
12. **Checkpoint 10:16:** why is W2 `FINAL_RECONCILED` yet still `HOLD_QUALITY`?
13. **Checkpoint 10:21:** verify W1 (7 unique, 5 accepted, 1 invalid, 1 late); can it emit `PASS_FULL`?
14. **Amount conservation:** verify `2,660,000 = 2,050,000 + 450,000 + 160,000` VND.
15. **Sample denominators:** calculate W1's accepted rate over observed source events vs. on-time admitted events at 10:21.
16. **Empty windows:** if W2 received 0 events while manifest expects 6, what is its state?
17. **`UNKNOWN` vs. `FAIL`:** if the product catalog has not loaded, should every lookup be marked invalid reference?
18. **Provisional 100% W2:** at 10:05:30 W2 shows 1/1 accepted. Why not proclaim 100% quality?
19. **SLA tracking:** W1 matches the source at 10:21 while the consumer deadline was 10:20. How must this be recorded?
20. **Policy shift:** setting `allowed_lateness=10 minutes` admits E07? Compute using arrival watermark vs. `window_end + grace`.
21. **Early firings:** if the engine emits `accepted=4` then `accepted=5`, may downstream sum them to 9?
22. **Update modes:** compare `UPSERT`, `RETRACT+INSERT`, and `DELTA` on aggregates.
23. **Revisions:** design a schema storing provisional, final, and corrected releases without overwriting history.
24. **Approved correction:** if E07 is accepted with approval, how do W1's accepted count and VND total change?
25. **Preserving timeliness:** why must an approved E07 backfill not erase `historical_late_event_count`?
26. **ID-level completeness:** counts and sums match, yet one expected event swapped with an unrelated event of equal amount. What extra check catches this?
27. **State TTL:** what bug occurs if a retry arrives after 7 days while dedup TTL is 1 hour?
28. **Multi-partition joins:** one partition's watermark is 10:14 while another's is 10:03; how do you close a cross-source window?
29. **Java verification:** run `WindowFinalityAndQualityGate` on the four profiles and verify outputs.
30. **Java failure test:** bump W1 `accepted` from 5 to 6 while keeping `sourceUnique=7, invalid=1, tooLate=1`; what must the gate return?
31. **Manifest gap:** after W2 closes, set `expected=7, observed=6`; what are finality and gate?
32. **Late references:** if product catalogs arrive after window close, how can results amend per policy?
33. **Quality dimensions:** can a window pass source completeness yet fail timeliness and validity?
34. **Monitoring alerts:** design alerts for overdue `CLOSED_AWAITING_MANIFEST`, `TOO_LATE` spikes, and provisional numbers consumed as official.
35. **Reporting prose:** draft two status statements for W1 at 10:10:30 and 10:21 detailing limitations and reconciliation.
36. **Consumer safety:** for a consumer tolerating only 100% clean data, at which checkpoint may it consume W1/W2, and why?

### Quick Verification Answers

- **W1:** `[10:00,10:05)`; **W2:** `[10:05,10:10)` event time, Vietnam timezone.
- **10:05:30:** W1 **6 raw / 5 unique / 4 accepted / 1 invalid**; W2 **1 raw / 1 unique / 1 accepted**; both **`PROVISIONAL`** with unsealed manifests.
- **10:10:30:** W1 **7 raw / 6 unique / 5 accepted / 1 invalid**, watermark closed yet **`CLOSED_AWAITING_MANIFEST`**; W2 **5 raw / 4 unique / 3 accepted / 1 invalid**, still **`PROVISIONAL`**.
- **10:16:** W1 still awaits manifest; W2 **7 raw / 6 unique / 5 accepted / 1 invalid**, manifest **6 / 1,500,000 VND** sealed → **`FINAL_RECONCILED + HOLD_QUALITY`**.
- **10:21:** W1 **8 raw / 7 unique / 5 accepted / 1 invalid / 1 TOO_LATE**, manifest **7 / 1,160,000 VND** sealed; W2 stays **6 unique / 5 accepted / 1 invalid**.
- Final totals: **15 raw = 13 unique + 2 exact retries**; **13 unique = 10 ACCEPT + 2 INVALID + 1 TOO_LATE**.
- Final reported amounts: **2,660,000 = 2,050,000 accepted + 450,000 invalid + 160,000 too late** (VND).
- **E06** arrived before W1's close watermark; **E07** arrived past W1 close. Same event-time window, different outcomes due to **arrival watermark**.
- **Final W1 accepted rates:** `5/7 ≈ 71.43%` over observed source; `5/6 ≈ 83.33%` over on-time admitted.
- **`FINAL_RECONCILED` vs. `PASS_FULL`:** both windows reconciled to source by 10:21, yet quality gates hold **`HOLD_QUALITY`** due to invalid records or late exclusions.

## Takeaways

**A streaming metric cannot be declared "finalized" merely because wall-clock window bounds passed or the watermark advanced.** Separate **provisional vs. watermark-closed event-time windows**, **sealed/reconciled source completeness**, and **consumer quality gates**. Bind every metric to **numerators, denominators, `as_of`, watermarks, manifests, policy versions, and revisions**; never sum cumulative early snapshots, drop post-checkpoint arrivals silently, or erase timeliness violations during retroactive corrections. Through disciplined SQL, Java, monitoring, and evidenced incident handling, **DATA_QUALITY** pipelines cleanly separate **early tracking signals** from **final results fit for release**.
