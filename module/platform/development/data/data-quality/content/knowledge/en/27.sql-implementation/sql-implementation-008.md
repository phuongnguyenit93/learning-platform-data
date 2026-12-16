# Measuring Freshness and Detecting Time Gaps

## 1. Why Is Checking for “Recent” Data Not Enough?

A **DATA_QUALITY** pipeline may receive data that is valid in format, has no NULL fields, has no duplicates, and reconciles accurately, yet still produce wrong dashboards if **data arrives late**, **a time window is missing records that should exist**, or **a source stops updating**. In transactional systems, CDC, batch ingestion, streaming, and partner synchronization, these failures directly impact accuracy, completeness, consistency, and especially **timeliness**.

For example, a revenue dashboard expects one signal every 15 minutes. At 12:10 UTC, a message was just ingested at 12:06, but that message represents an event from 11:20. At the same time, data for the 09:45 and 10:00 intervals was lost. If you only take `MAX(ingested_at)` and see “just ingested 4 minutes ago”, the dashboard may report green even though **30 minutes of data are missing**.

**Freshness** and **gap detection** must be measured separately:

- Freshness measures the **age of the latest meaningful timestamp**, such as `as_of − MAX(event_time)` of valid events or `as_of − last_heartbeat` of the source.
- Gap detection compares **expected time intervals that must exist** against **observed and verified intervals**, accounting for source schedules, cutoffs, and allowed late-arrival grace periods.
- **Delivery latency** measures `ingested_at − event_time` or `ingested_at − slot_end`; a source with a recent event can still have older events arriving past the SLA.
- **Coverage** indicates how many expected slots/events have been evaluated; the absence of failing rows is not reliable proof that there are no errors.

### 1.1. Opening Scenario

```text
Source: ORDERS_API
Schedule: one required checkpoint per 15-minute slot
Business window: 2026-12-09 09:00..12:00 UTC
As-of: 2026-12-09T12:10:00Z
Maximum arrival grace: 10 minutes after slot end
Latest event timestamp: 11:50 UTC → event freshness age = 20m
Latest original/canonical ingestion: 12:06 UTC → ingestion age = 4m

Expected due slots: 12
Observed canonical due slots: 10
Missing due slots: 09:45 and 10:00 → one 30-minute gap
```

With a 30-minute event freshness threshold, this source is **fresh by latest-event age**, yet **incomplete along the timeline**. One green metric must not mask a red metric. You must publish **two separate results** and only decide on release according to a policy that covers both.

### 1.2. What Will Learners Practice?

After this lesson, learners will be able to:

1. Distinguish `event_time`, `slot_start/slot_end`, `received_at/ingested_at`, `processed_at`, `observed_at`, `watermark`, and `as_of`.
2. Build an **expected time grid** from an independent source schedule, attaching **grace**, **SLA**, and **canonicalized data sources**.
3. Use PostgreSQL `generate_series`, `LEFT JOIN`/anti-join, `FILTER`, `DISTINCT ON`, `LAG`, and **window islands** to find contiguous missing intervals.
4. Compute event-time freshness versus ingestion heartbeat; detect **stale source**, **late arrivals**, **missing due slots**, **pending slots**, duplicate retries, and **coverage** with explicit denominators.
5. Write a self-contained SQL query and a Java 17 simulation to verify a fixed dataset accurately: **24 expected slots, 23 due, 20 observed, 3 missing, 1 pending, 2 late canonical events, 22 physical receipts**.
6. Establish quality gates that distinguish **FAIL**, **PASS**, **PENDING**, **NOT_EVALUATED**, **SOURCE_INCOMPLETE**, and **HOLD**.
7. Understand why `MAX(timestamp)`, `COUNT(*)`, and filtering only existing rows fail to prove timeline completeness.
8. Design monitoring, backfill/replay, watermarks, and runbooks for recovering missing data by day/tenant/partition.

### 1.3. A Quality Metric Must Publish More Than One Number

| Monitoring Axis | Example Metric | Correct Interpretation |
|---|---|---|
| **Event freshness** | `as_of - MAX(event_ts)` | How far behind the evaluation time is the latest event timestamp? |
| **Ingestion freshness** | `as_of - MAX(canonical_ingested_at)` | Has the source/warehouse recently received a newly accepted message? |
| **Delivery latency** | `ingested_at - event_ts` | How long did a message take from occurrence to ingestion into the warehouse? |
| **Timeliness SLA** | `ingested_at <= slot_end + grace` | Did any message arrive after the slot deadline? |
| **Due-slot coverage** | `observed_due_n / expected_due_n` | Are all slots that have already come due present? |
| **Consecutive gaps** | Duration from the start of the first missing slot to the end of the last missing slot | How long is the outage interval? |
| **Source manifest coverage** | Expected source partitions/IDs vs. observed | Is any part of the source yet to arrive/be generated? |
| **Evaluation health** | Due slots checked by the evaluator / due expected slots | Is the rule still running, or is only the data source active? |

**Do not** mark a source as PASS solely because `MAX(ingested_at)` is recent, if `missing_due_n>0` or the reference/evaluator has not run. DATA_QUALITY dimensions must share the same **population and evidence** while preserving **per-rule semantics**.

## 2. Defining Time: Which Clock Should We Measure With?

### 2.1. Six Timestamps Often Conflated

| Name | Meaning | Risk If Confused |
|---|---|---|
| `event_ts` | The time the event occurred according to the business source. | Clock skew/timezone/precision makes event age inaccurate. |
| `slot_start` / `slot_end` | The business interval that a signal/checkpoint represents. | Generating the grid in UTC when the contract uses local timezone. |
| `received_at` | The time the gateway/collector received the event. | Does not mean it has been durably stored or validated. |
| `ingested_at` | The time the message was successfully written to the ingest zone. | Retries or backfills can create a falsely recent `MAX(ingested_at)`. |
| `processed_at` | The time the job transformed/validated the record. | Data reprocessed today does not automatically represent today's events. |
| `as_of` | The grounded evaluation snapshot timestamp. | Calling `NOW()` multiple times in a query makes windows and deadlines inconsistent. |

A pipeline may also have `published_at` (when data becomes visible to consumers), `source_commit_at`, and `last_heartbeat_at`. These timestamps answer different questions; **do not use them interchangeably** just because they are all timestamps.

### 2.2. Distinguishing Latency, Freshness, and Deadline

For a message belonging to slot \(s\):

\[
\begin{aligned}
\text{SlotEnd}(s)&=\text{SlotStart}(s)+\Delta,\\
\text{DueAt}(s)&=\text{SlotEnd}(s)+g_{\text{source}},\\
\text{DeliveryLag}&=\text{IngestedAt}-\text{EventTime},\\
\text{LateBeyondDeadline}&=\max(0,\ \text{IngestedAt}-\text{DueAt}),\\
\text{EventFreshnessAge}&=\text{AsOf}-\max(\text{EventTime}),\\
\text{IngestionAge}&=\text{AsOf}-\max(\text{CanonicalIngestedAt}).
\end{aligned}
\]

Here \(\Delta\) is the slot interval (15 minutes in this lesson), and \(g_{\text{source}}\) is the **per-source** grace period. `DeliveryLag` and `LateBeyondDeadline` are two distinct numbers: an event generated near the start of a slot can have a 13-minute delivery lag and still **arrive on time** within 10 minutes after the slot ends.

**Rule:** a slot is only considered **due** when `due_at <= as_of`. If a source has not yet submitted the 11:45 slot, whose deadline is 12:20, at an as-of snapshot of 12:10, that slot is **PENDING**, not MISSING.

### 2.3. Half-Open Time Windows

Define each slot as a **half-open** interval:

\[
[\text{slot_start},\text{slot_end}).
\]

An event occurring at exactly `10:15:00Z` belongs to slot `[10:15,10:30)`, **not** slot `[10:00,10:15)`. SQL condition:

```sql
WHERE event_ts >= TIMESTAMPTZ '2026-12-09 10:00:00+00'
  AND event_ts <  TIMESTAMPTZ '2026-12-09 10:15:00+00'
```

Avoid `BETWEEN start AND end` for timestamps when slots are adjacent, because `BETWEEN` is inclusive at both ends and can double-count boundary points.

### 2.4. Time Zones and Daylight Saving Time

An “every 15 minutes” schedule can be specified in **UTC instants** or in **business local time**. If the schedule follows a region with daylight saving time, a local day may have 23 or 25 hours, with repeated or skipped hours. Never rely on `DATE(event_ts)` under the session timezone as the source of truth.

In Vietnam, local schedules are typically UTC+07:00, but **do not hardcode adding 7 hours** for all regions or schedule periods. Store `zone_id` (for example `Asia/Ho_Chi_Minh`) alongside the schedule rule/version, convert boundaries into exact `timestamptz` instants, and test DST if the system spans multiple countries. The golden fixture intentionally uses **UTC** so calculations remain reproducible.

### 2.5. Source-Time, Consumer-Time, and Processing-Time

A source may send heartbeats steadily while business data stops; conversely, a low-volume order source might legitimately have zero orders in an hour while the pipeline remains healthy. Therefore, **the source schedule defines “which signals ought to exist”**:

- If the source is a **mandatory heartbeat/checkpoint every 15 minutes**, a missing slot indicates a source or ingestion failure.
- If the source is an **on-demand business event**, having no orders in a slot is not necessarily a failure; you need a manifest, producer watermark, business expectation, or control total.
- If the job is a daily batch, the time grid may be “one batch per day” rather than every 15 minutes.

**This lesson simulates a mandatory schedule of one checkpoint/event per slot**. Do not blindly apply `generate_series` to force every real-world stream to produce an event every 15 minutes if the producer has no such contract.

### 2.6. Clock Skew, Future Timestamps, and NULL Timestamps

Messages with `event_ts > as_of` can result from clock skew, timezone misconfiguration, or producers writing future timestamps. If we compute a negative event age and treat it as “ultra-fresh”, the freshness rule is bypassed. A clear policy is required:

```text
event_ts NULL                          → INVALID_EVENT_TIMESTAMP / NOT_EVALUATED
event_ts > as_of + allowed_clock_skew  → FUTURE_TIMESTAMP_QUARANTINE
ingested_at < event_ts beyond tolerance → CLOCK_SKEW_OR_BAD_TIMESTAMP
ingested_at > as_of for this snapshot  → NOT_VISIBLE_AS_OF / reject
malformed timezone / string timestamp  → PARSE_ERROR
```

Never silently use `GREATEST(0,as_of-event_ts)` to hide future timestamps. For SLAs requiring timeliness, an untrustworthy timestamp must emit a **reason code/evidence** and be excluded from the “latest valid event” calculation according to policy.

## 3. Gap Detection Contract: Expected, Due, Observed, and Missing

### 3.1. The Most Important Denominator Is Expected Due Slots

Given a source with expected slot set \(E\) and snapshot as-of \(t\):

\[
\begin{aligned}
D_t&=\{s\in E:\text{due_at}(s)\le t\},\\
O_t&=\{s\in D_t:\text{has a valid canonical event/checkpoint}\},\\
M_t&=D_t\setminus O_t,\\
P_t&=E\setminus D_t.
\end{aligned}
\]

When there are no auxiliary states, this forms a **partition**:

\[
|E|=|O_t|+|M_t|+|P_t|.
\]

For the fixture in Section 4: \(24=20+3+1\). Proper coverage over due slots is:

\[
\mathrm{DueCoverage}
=\frac{|O_t|}{|D_t|}
=\frac{20}{23}
\approx86.96\%.
\]

**Do not** report `20/24` as “due-slot coverage” when one slot is not yet due. If you want to report coverage of the **entire window** mid-flight, give it a distinct name and explicitly show **pending**.

### 3.2. Distinguishing MISSING and PENDING

| Condition | Status to Record | Counted as Missing Due? |
|---|---|---|
| `due_at>as_of`, no event. | **PENDING_NOT_DUE** | No. |
| `due_at<=as_of`, canonical event exists and ingestion<=as_of. | **OBSERVED_DUE** (on-time or late). | No. |
| `due_at<=as_of`, no canonical event. | **MISSING_DUE** | Yes. |
| Event exists but identity/schema is unverified. | **NOT_EVALUATED_INVALID_EVENT** per contract. | Not automatically OBSERVED; requires investigation. |
| Expected schedule/manifest is unavailable. | **UNKNOWN_EXPECTED** | Must not be counted as 0 missing. |
| Authorized planned maintenance. | **EXCLUDED_APPROVED_WINDOW** or modified expectation. | Must record reason, scope, approval, and adjusted denominator. |

If a slot misses its deadline but the message arrives late afterward, the earlier snapshot result may be **MISSING_DUE**, and the later snapshot transitions to **OBSERVED_LATE**. **Retain the history of both snapshots** for SLA auditing rather than overwriting the past to look “always on time”.

### 3.3. Do Not Conflate Coverage with Timeliness

An event is still **observed** if it arrives after the deadline, provided it is within the snapshot and validated; at the same time, it must be marked **late**:

```text
expected slot: 11:15..11:30
due_at: 11:40
ingested_at: 12:06
as_of: 12:10

observed=true
late=true
late_by=26 minutes
```

If a query filters `ingested_at<=due_at` **before** calculating coverage, it turns late events into **missing** ones and destroys the evidence separating the two failure modes. Better:

- `observed_due_n` includes both on-time and late arrivals that have been received.
- `on_time_n` counts only `ingested_at<=due_at`.
- `late_n` counts `ingested_at>due_at`.
- `missing_due_n` counts expected due slots without a canonical observation.

### 3.4. The Expected Source Must Be Independent

An anti-pattern:

```sql
-- WRONG if expectations are derived from observed data itself
SELECT COUNT(*) AS expected_n FROM events WHERE event_day=:day;
```

If the source loses an entire partition, the query returns 0 and the system may announce “0 expected, 0 missing”. The safe approach is to derive the expected grid from an **approved source schedule/manifest**, materialize all slots even when the event table has no rows, and then **LEFT JOIN** observed data.

Valid expected sources include:

- Versioned schedule by tenant/source/period, calendar, and holiday/maintenance policy.
- Producer heartbeat/partition manifest/commit sequence confirming finality.
- Expected business keys/counts from batch control totals.
- CDC logs/offsets and watermarks with clear provenance.

A rule that computes expectations from data after missing rows have been dropped **cannot detect what never arrived**.

### 3.5. Contiguous Gaps

A gap run consists of adjacent **MISSING_DUE** slots under the same source/tenant/schedule, with no expected slot in between:

```text
orders missing: [09:45,10:00) [10:00,10:15)
→ one continuous gap [09:45,10:15) = 30 minutes

ledger missing: [10:30,10:45)
→ one continuous gap = 15 minutes
```

If an **approved excluded** slot lies between two missing slots, whether to merge or separate the two gaps must be defined in policy; do not silently bridge across non-expected intervals. For irregular schedules, never use `row_number×15min` if certain schedule times are skipped or the cadence changes.

### 3.6. Multiple Records per Slot and One Record Covering Multiple Slots

In this lesson, each slot expects **one canonical checkpoint**. Production may:

- Expect **at least one** heartbeat per slot: group by slot and check `COUNT(*)>=1`.
- Expect **N** records per slot: coverage requires `expected_count vs observed_count` and event identity.
- Allow a **batch manifest** to attest multiple slots: slot↔batch coverage mapping must be explicit.
- Expect **no events** during a planned quiet period: the expected slot grid may omit it or carry an expected-zero marker.

Do not turn sporadic transactional events into “missing” merely because a slot is empty if there is no emission contract.

## 4. Golden Dataset: 24 Expected Slots, 23 Due, and Three Missing Intervals

All data below is a **synthetic fixture** and does not represent a real production system. We fix a **single snapshot** so SQL, Java, and exercises yield identical results:

```text
evaluation_as_of        = 2026-12-09T12:10:00Z
window_start            = 2026-12-09T09:00:00Z
window_end_exclusive    = 2026-12-09T12:00:00Z
slot_interval           = 15 minutes
expected_schedule       = 1 canonical checkpoint per slot/source
sources                 = ORDERS_API, LEDGER_SYNC
source_manifest         = SYN-20261209-FINAL
event_version           = v1
event_time_per_slot     = slot_start + 5 minutes
freshness_SLA_event_age = 30 minutes (both sources)
ORDERS_API.grace        = 10 minutes after slot_end
LEDGER_SYNC.grace       = 20 minutes after slot_end
default_receipt_delay   = slot_end + 3 min (orders)
                          slot_end + 7 min (ledger)
```

The fixture's manifest `SYN-20261209-FINAL` confirms **12 expected slots per source**, even when no observation exists. In production, the manifest/schedule must be versioned and verified for source authority before being used to publish coverage. Never infer expectations from the slots generated by arrived events.

### 4.1. 12-Slot Status Table by Source

| Slot UTC | ORDERS_API | LEDGER_SYNC | Explanation |
|---|---|---|---|
| 09:00 | ON_TIME | ON_TIME | Both sources have a checkpoint. |
| 09:15 | ON_TIME | ON_TIME | Both sources have a checkpoint. |
| 09:30 | ON_TIME + 1 retry | ON_TIME | Retry with the same event/version does not increase the logical count. |
| 09:45 | **MISSING_DUE** | ON_TIME | Orders lost its first slot. |
| 10:00 | **MISSING_DUE** | ON_TIME | Orders lost a second, consecutive slot. |
| 10:15 | ON_TIME | ON_TIME | Orders resumed operating. |
| 10:30 | ON_TIME | **MISSING_DUE** | Ledger lost one slot. |
| 10:45 | ON_TIME | **LATE** + 1 retry | Ledger received original at 12:00, retry at 12:04. |
| 11:00 | ON_TIME | ON_TIME | Both have a checkpoint. |
| 11:15 | **LATE** | ON_TIME | Orders received at 12:06, after 11:40 deadline. |
| 11:30 | ON_TIME | ON_TIME | Ledger received at 11:52, before 12:05 deadline. |
| 11:45 | ON_TIME | **PENDING_NOT_DUE** | Ledger deadline is 12:20; at as-of 12:10 it is not yet due. |

Each slot spans 15 minutes; `slot_end` is its half-open end. For example:

```text
ORDERS 11:15:
  slot_end=11:30, grace=10m, due_at=11:40
  event_ts=11:20, original_ingested_at=12:06
  event_to_ingest=46m, late_beyond_due=26m

LEDGER 10:45:
  slot_end=11:00, grace=20m, due_at=11:20
  event_ts=10:50, original_ingested_at=12:00
  event_to_ingest=70m, late_beyond_due=40m

LEDGER 11:45:
  slot_end=12:00, grace=20m, due_at=12:20
  as_of=12:10 < due_at → PENDING, not MISSING
```

**Late messages are still counted as OBSERVED** if they are present in the as-of snapshot and have valid identity; they simultaneously carry a **LATE** finding. If they arrive after `as_of`, they are not present in the snapshot and must not be used to retroactively “fix” old results.

### 4.2. Raw Receipts and Canonical Events

For every present slot, the fixture has **one original receipt**, with two exceptions that have **identical redeliveries**:

```text
ORDERS_API 09:30:
  original ingested 09:48, retry ingested 09:51
LEDGER_SYNC 10:45:
  original ingested 12:00, retry ingested 12:04
```

Retries share the same source/event ID/version/payload/event timestamp but differ in delivery/ingestion timestamp. Canonicalization keeps the first valid record **by `ingested_at`**, while recording retry evidence. Do not delete original raw receipts and do not use retries to multiply checkpoint counts.

| Source | Expected slots | Due | Observed canonical due | Missing due | Pending | On-time | Late | Physical receipts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **ORDERS_API** | 12 | 12 | 10 | 2 | 0 | 9 | 1 | 11 |
| **LEDGER_SYNC** | 12 | 11 | 10 | 1 | 1 | 9 | 1 | 11 |
| **Total** | **24** | **23** | **20** | **3** | **1** | **18** | **2** | **22** |

Conservation checks:

\[
\begin{aligned}
24&=20+3+1
&&(\text{observed due + missing due + pending}),\\
23&=20+3
&&(\text{due slots}),\\
20&=18+2
&&(\text{on time + late}),\\
22&=20+2
&&(\text{canonical + verified retries}).
\end{aligned}
\]

### 4.3. Coverage and Lateness Shares

\[
\begin{aligned}
\mathrm{OrdersCoverage}&=\frac{10}{12}=83.33\ldots\%,\\
\mathrm{LedgerCoverage}&=\frac{10}{11}=90.90\ldots\%,\\
\mathrm{OverallDueCoverage}&=\frac{20}{23}=86.9565\ldots\%,\\
\mathrm{ObservedOnTimeShare}&=\frac{18}{20}=90\%,\\
\mathrm{DueSlotsOnTimeShare}&=\frac{18}{23}=78.2608\ldots\%.
\end{aligned}
\]

Do not simply average `83.33%` and `90.91%` to report system-wide coverage: the two sources have **different due denominators**. Sum the numerators and denominators first, then compute `20/23`.

### 4.4. Freshness by Event-Time vs. Ingestion-Time

The ORDERS source has its latest event at **11:50** and latest canonical ingestion at **12:06**. The LEDGER source has its latest event at **11:35** and latest canonical ingestion at **12:00** (the LEDGER retry at 12:04 **does not** advance the canonical event's ingestion timestamp).

| Source | Latest canonical `event_ts` | Event age at 12:10 | Latest canonical `ingested_at` | Canonical ingestion age | Freshness SLA 30m |
|---|---|---:|---|---:|---|
| ORDERS_API | 11:50 | **20 minutes** | 12:06 | **4 minutes** | **FRESH** by event age. |
| LEDGER_SYNC | 11:35 | **35 minutes** | 12:00 | **10 minutes** | **STALE** by event age. |

With `MAX(raw ingested_at)`, LEDGER has a retry at 12:04 making its age **6 minutes**, which makes it even easier to produce **false freshness** if the pipeline picks the latest raw delivery timestamp. Monitor both the ingestion heartbeat and **age by event time and canonical identity**, each for its intended purpose.

**Key takeaway:** ORDERS is **FRESH yet has a 30-minute gap**. LEDGER is **STALE by event time despite receiving a message 10 minutes ago**; it also has one missing due slot, one late event, and one pending slot. Both conclusions must coexist.

### 4.5. Contiguous Gaps and Severity Levels

```text
ORDERS_API:
  missing slot starts = 09:45, 10:00
  one contiguous gap = [09:45,10:15)
  gap duration = 30 minutes; gap_slots = 2

LEDGER_SYNC:
  missing slot starts = 10:30
  one contiguous gap = [10:30,10:45)
  gap duration = 15 minutes; gap_slots = 1

LEDGER_SYNC 11:45 is PENDING, NOT a missing gap.
```

A rule may specify **missing_any_due_slot ⇒ FAIL**, tolerate a small number of late slots under a threshold, or alert only when contiguous gaps are ≥2 slots. Never silently change thresholds just because a dashboard needs to turn green; store the **rule version, tolerance, and consumer effect**.

### 4.6. Independent Oracle Before Writing SQL

| Check ID | Expected |
|---|---|
| `EX-01` | 24 expected slots, 12 per source. |
| `EX-02` | 23 due slots, 1 pending (LEDGER 11:45). |
| `EX-03` | 20 canonical observations, 22 raw receipts, and 2 verified retries. |
| `EX-04` | 3 missing due slots: ORDERS 09:45, 10:00; LEDGER 10:30. |
| `EX-05` | 2 contiguous gap runs: ORDERS 30m, LEDGER 15m. |
| `EX-06` | 2 late observations: ORDERS 11:15 (26m late), LEDGER 10:45 (40m late). |
| `EX-07` | 18 on-time observations, 20 observed due, coverage 20/23. |
| `EX-08` | ORDERS event age 20m ⇒ FRESH, despite having a gap. |
| `EX-09` | LEDGER event age 35m ⇒ STALE, despite canonical ingest age 10m. |
| `EX-10` | Missing/pending/late are never conflated or auto-marked PASS when the source/evaluator fails. |

**This oracle is a testing contract**, not something generated by copying SQL/Java output after running it. If an implementation prints 20/23 yet mislabels ORDERS 09:45 as PENDING and LEDGER 11:45 as MISSING, **the totals might match** while the implementation is wrong. You must verify by **source + slot + state**, not totals alone.

## 5. PostgreSQL: Generating the Expected Timeline and Detecting Missing/Late Slots in One Self-Contained Query

### 5.1. Calculation Structure

To preserve exact semantics, structure the pipeline sequentially:

```mermaid
flowchart TD
    A["Source schedule + manifest + fixed as_of"]
    B["Expected slots and due_at"]
    C["Raw receipts with event identity/version"]
    D["Verify identity variants and canonicalize retries"]
    E["LEFT JOIN expected slots to canonical observations"]
    F["Classify PENDING / MISSING / LATE / ON_TIME"]
    G["Aggregate freshness, coverage, lateness and evidence"]
    A --> B
    A --> C
    C --> D
    B --> E
    D --> E
    E --> F --> G
```

Because `expected_slots` is constructed **independently** from the source schedule, a slot absent from raw events **still gets a row in the evaluation result**. `LEFT JOIN` achieves this; a plain `GROUP BY(received_events)` query cannot synthesize rows for absent slots.

### 5.2. Complete PostgreSQL Query

The following query uses `generate_series`, `VALUES`, and CTEs in **a single SQL statement**, creating no tables and touching no production data. It targets PostgreSQL with support for `TIMESTAMPTZ`/`FILTER`/`DISTINCT ON`.

```sql
WITH
parameters AS (
    SELECT
      TIMESTAMPTZ '2026-12-09 09:00:00+00'
        AS window_start,
      TIMESTAMPTZ '2026-12-09 12:00:00+00'
        AS window_end,
      TIMESTAMPTZ '2026-12-09 12:10:00+00'
        AS as_of,
      INTERVAL '15 minutes' AS slot_interval
),
sources(source_name,grace,freshness_max_age) AS (
    VALUES
      ('ORDERS_API'::text,
       INTERVAL '10 minutes',INTERVAL '30 minutes'),
      ('LEDGER_SYNC'::text,
       INTERVAL '20 minutes',INTERVAL '30 minutes')
),
expected_slots AS (
    SELECT
      s.source_name,
      s.grace,
      s.freshness_max_age,
      g.slot_start,
      g.slot_start+p.slot_interval AS slot_end,
      g.slot_start+p.slot_interval+s.grace AS due_at
    FROM sources AS s
    CROSS JOIN parameters AS p
    CROSS JOIN LATERAL generate_series(
      p.window_start,
      p.window_end-p.slot_interval,
      p.slot_interval
    ) AS g(slot_start)
),
absent_receipts(source_name,slot_start) AS (
    VALUES
      ('ORDERS_API'::text,
       TIMESTAMPTZ '2026-12-09 09:45:00+00'),
      ('ORDERS_API',
       TIMESTAMPTZ '2026-12-09 10:00:00+00'),
      ('LEDGER_SYNC',
       TIMESTAMPTZ '2026-12-09 10:30:00+00'),
      ('LEDGER_SYNC',
       TIMESTAMPTZ '2026-12-09 11:45:00+00')
),
original_events AS (
    SELECT
      e.source_name,
      e.slot_start,
      e.source_name||'|'||
        to_char(e.slot_start AT TIME ZONE 'UTC',
                'YYYYMMDDHH24MI') AS event_id,
      'v1'::text AS event_version,
      e.slot_start+INTERVAL '5 minutes' AS event_ts,
      'synthetic-payload-v1'::text AS payload_signature,
      CASE
        WHEN e.source_name='ORDERS_API'
         AND e.slot_start=
           TIMESTAMPTZ '2026-12-09 11:15:00+00'
          THEN TIMESTAMPTZ '2026-12-09 12:06:00+00'
        WHEN e.source_name='LEDGER_SYNC'
         AND e.slot_start=
           TIMESTAMPTZ '2026-12-09 10:45:00+00'
          THEN TIMESTAMPTZ '2026-12-09 12:00:00+00'
        WHEN e.source_name='ORDERS_API'
          THEN e.slot_end+INTERVAL '3 minutes'
        ELSE e.slot_end+INTERVAL '7 minutes'
      END AS ingested_at
    FROM expected_slots AS e
    WHERE NOT EXISTS (
      SELECT 1
      FROM absent_receipts AS a
      WHERE a.source_name=e.source_name
        AND a.slot_start=e.slot_start
    )
),
raw_receipts AS (
    SELECT
      'original|'||event_id AS receipt_id,
      o.*
    FROM original_events AS o

    UNION ALL

    SELECT
      'retry|'||event_id AS receipt_id,
      o.source_name,
      o.slot_start,
      o.event_id,
      o.event_version,
      o.event_ts,
      o.payload_signature,
      o.ingested_at+
        CASE WHEN o.source_name='ORDERS_API'
             THEN INTERVAL '3 minutes'
             ELSE INTERVAL '4 minutes'
        END AS ingested_at
    FROM original_events AS o
    WHERE (
      o.source_name='ORDERS_API'
      AND o.slot_start=
        TIMESTAMPTZ '2026-12-09 09:30:00+00'
    ) OR (
      o.source_name='LEDGER_SYNC'
      AND o.slot_start=
        TIMESTAMPTZ '2026-12-09 10:45:00+00'
    )
),
visible_receipts AS (
    SELECT r.*
    FROM raw_receipts AS r
    CROSS JOIN parameters AS p
    WHERE r.ingested_at<=p.as_of
),
identity_profile AS (
    SELECT
      source_name,event_id,event_version,
      COUNT(*)::bigint AS physical_receipts,
      COUNT(DISTINCT ROW(
        slot_start,event_ts,payload_signature
      ))::bigint AS payload_variants
    FROM visible_receipts
    GROUP BY source_name,event_id,event_version
),
canonical AS (
    SELECT DISTINCT ON (
      r.source_name,r.event_id,r.event_version
    )
      r.*
    FROM visible_receipts AS r
    JOIN identity_profile AS i
      ON i.source_name=r.source_name
     AND i.event_id=r.event_id
     AND i.event_version=r.event_version
    WHERE i.payload_variants=1
    ORDER BY
      r.source_name,r.event_id,r.event_version,
      r.ingested_at,r.receipt_id
),
slot_evaluations AS (
    SELECT
      e.source_name,e.slot_start,e.slot_end,
      e.due_at,e.grace,e.freshness_max_age,
      c.event_id,c.event_ts,c.ingested_at,
      CASE
        WHEN e.due_at>p.as_of
          THEN 'PENDING_NOT_DUE'
        WHEN c.event_id IS NULL
          THEN 'MISSING_DUE'
        WHEN c.ingested_at>e.due_at
          THEN 'OBSERVED_LATE'
        ELSE 'OBSERVED_ON_TIME'
      END AS slot_state
    FROM expected_slots AS e
    CROSS JOIN parameters AS p
    LEFT JOIN canonical AS c
      ON c.source_name=e.source_name
     AND c.slot_start=e.slot_start
),
source_metrics AS (
    SELECT
      source_name,
      COUNT(*)::bigint AS expected_slots_n,
      COUNT(*) FILTER (
        WHERE slot_state<>'PENDING_NOT_DUE'
      )::bigint AS due_slots_n,
      COUNT(*) FILTER (
        WHERE slot_state='PENDING_NOT_DUE'
      )::bigint AS pending_n,
      COUNT(*) FILTER (
        WHERE slot_state='MISSING_DUE'
      )::bigint AS missing_due_n,
      COUNT(*) FILTER (
        WHERE slot_state='OBSERVED_ON_TIME'
      )::bigint AS on_time_n,
      COUNT(*) FILTER (
        WHERE slot_state='OBSERVED_LATE'
      )::bigint AS late_n,
      MAX(event_ts) AS latest_event_ts,
      MAX(ingested_at) AS latest_canonical_ingested_at,
      MAX(ingested_at-due_at) FILTER (
        WHERE slot_state='OBSERVED_LATE'
      ) AS maximum_lateness
    FROM slot_evaluations
    GROUP BY source_name
),
raw_metrics AS (
    SELECT
      source_name,
      COUNT(*)::bigint AS raw_receipts_n,
      MAX(ingested_at) AS latest_raw_ingested_at
    FROM visible_receipts
    GROUP BY source_name
),
identity_metrics AS (
    SELECT
      source_name,
      COALESCE(SUM(physical_receipts-1)
        FILTER (WHERE payload_variants=1),
        0::numeric) AS verified_retry_surplus,
      COUNT(*) FILTER (
        WHERE payload_variants>1
      )::bigint AS identity_conflicts
    FROM identity_profile
    GROUP BY source_name
)
SELECT
    m.source_name,
    m.expected_slots_n,
    m.due_slots_n,
    m.pending_n,
    (m.on_time_n+m.late_n) AS observed_due_n,
    m.missing_due_n,
    m.on_time_n,m.late_n,
    r.raw_receipts_n,i.verified_retry_surplus,
    i.identity_conflicts,
    ROUND(
      100.0*(m.on_time_n+m.late_n)::numeric
      /NULLIF(m.due_slots_n,0),
      2
    ) AS due_coverage_pct,
    m.latest_event_ts,
    p.as_of-m.latest_event_ts AS event_age,
    m.latest_canonical_ingested_at,
    p.as_of-m.latest_canonical_ingested_at
      AS canonical_ingestion_age,
    r.latest_raw_ingested_at,
    p.as_of-r.latest_raw_ingested_at
      AS raw_ingestion_age,
    m.maximum_lateness,
    CASE
      WHEN i.identity_conflicts>0
        THEN 'NOT_EVALUATED_IDENTITY_CONFLICT'
      WHEN m.latest_event_ts IS NULL
        THEN 'NOT_EVALUATED_NO_VALID_EVENT'
      WHEN m.latest_event_ts>p.as_of
        THEN 'INVALID_FUTURE_EVENT'
      WHEN p.as_of-m.latest_event_ts
           >s.freshness_max_age
        THEN 'STALE_EVENT_TIME'
      ELSE 'FRESH_EVENT_TIME'
    END AS event_freshness_state
FROM source_metrics AS m
JOIN sources AS s USING(source_name)
JOIN raw_metrics AS r USING(source_name)
JOIN identity_metrics AS i USING(source_name)
CROSS JOIN parameters AS p
ORDER BY m.source_name;
```

### 5.3. Explaining Common Pitfalls

**`generate_series` builds the expected timeline:** because there are 12 slots per source, 24 total rows are generated even though four slots have no receipt yet. In the fixture, three of the four absent slots are **MISSING_DUE**, and one is **PENDING_NOT_DUE**.

**`absent_receipts` is simulated observation data, not the expected manifest:** it intentionally removes four source/slot combinations from receipts. Production must read receipts from real raw input and expectations from a separate manifest.

**`identity_profile` does not merge recklessly:** retries share the same `event_id/version` and payload, while differing in ingestion time, so `ingested_at` is **not** included in the payload-equivalence key. `DISTINCT ON` picks the earliest-arriving receipt; if an identity has a payload conflict, it must be reported separately with evidence retained. Production examples need access control, raw payload digests, and trustworthy schema versions, not just a `synthetic-payload-v1` string.

**`slot_evaluations` uses LEFT JOIN:** a missing source slot does not disappear from the output. The CASE ordering prioritizes PENDING when not yet due; in the fixture there is no early observation for the pending slot. In real systems, also support `OBSERVED_NOT_DUE` when an event arrives before the deadline so it is not confused with missing.

**`FILTER` distinguishes all categories properly:** counting only `COUNT(*) WHERE ingested_at<=due_at` would drop late events from coverage, which is wrong. Checking only `MAX(ingested_at)` would hide gaps and let retries mask staleness.

**The minute counts in `event_age` are exact intervals over UTC instants:** do not use the execution host's current wall-clock time in place of a fixed `as_of`. For live monitoring, compute one `as_of` at the start of the run and store it alongside the snapshot.

### 5.4. Expected Output per Source

| Column | LEDGER_SYNC | ORDERS_API |
|---|---:|---:|
| `expected_slots_n` | 12 | 12 |
| `due_slots_n` | 11 | 12 |
| `pending_n` | 1 | 0 |
| `observed_due_n` | 10 | 10 |
| `missing_due_n` | 1 | 2 |
| `on_time_n` | 9 | 9 |
| `late_n` | 1 | 1 |
| `raw_receipts_n` | 11 | 11 |
| `verified_retry_surplus` | 1 | 1 |
| `identity_conflicts` | 0 | 0 |
| `due_coverage_pct` | ~90.91% | ~83.33% |
| `latest_event_ts` | 11:35 UTC | 11:50 UTC |
| `event_age` | **35 minutes** | **20 minutes** |
| `canonical_ingestion_age` | **10 minutes** | **4 minutes** |
| `raw_ingestion_age` | **6 minutes** | **4 minutes** |
| `maximum_lateness` | **40 minutes** | **26 minutes** |
| `event_freshness_state` | **STALE_EVENT_TIME** | **FRESH_EVENT_TIME** |

The query returns two rows ordered by `source_name` (LEDGER precedes ORDERS alphabetically). Some database clients may display `interval` values as `00:35:00`/`00:20:00`.

**Regarding coverage:** round **after division**, never round components before aggregating. The formula in the query:

```sql
ROUND(
  100.0*(m.on_time_n+m.late_n)::numeric
  /NULLIF(m.due_slots_n,0),
  2
) AS due_coverage_pct
```

For the fixture, `100×10/11` rounds to **90.91%** and `100×10/12` to **83.33%**. If `due_slots_n=0`, `NULLIF` returns a NULL rate instead of dividing by zero; policy must specify `NOT_APPLICABLE` when the source has a proven expected-zero, or `UNKNOWN_EXPECTED` when no manifest is available.

### 5.5. Self-Checking Conservation Invariants

A DQ evaluator should assert per source:

```text
expected_slots_n
  = pending_n + observed_due_n + missing_due_n

due_slots_n
  = observed_due_n + missing_due_n

observed_due_n
  = on_time_n + late_n

raw_receipts_n
  = canonical_events_n + verified_retry_surplus
    (only when there are no invalid/conflicted/unexpected receipts)
```

If these sums fail to reconcile, **do not continue publishing a green freshness metric**; open an evaluator/identity-contract incident. With real data, **unexpected events, duplicate event versions, pending observations, and quarantined payloads** must also be separated from the fixture's simple invariants.

## 6. SQL for Finding Contiguous Gaps, Per-Slot Evidence, and Length-Based Alerting

### 6.1. Why Group MISSING_DUE into Runs?

A pipeline may miss 10 slots under two very different patterns:

- 10 missing slots scattered throughout the day.
- 10 consecutive missing slots, forming a 150-minute outage.

The total `missing_due_n=10` is identical, yet **root cause, impact, and severity** differ. DQ monitoring should retain **both the count and each contiguous interval**, along with the fields needed for RCA:

```text
source_name
tenant_scope
calendar/schedule_version
gap_start, gap_end_exclusive, gap_duration
missing_slot_count, first_due_at, last_due_at
as_of, source_snapshot, expected_manifest
affected partitions/consumer datasets
incident_id, ownership, investigation state
```

### 6.2. The Islands-and-Gaps Approach Using `ROW_NUMBER`

Take the fixture's **MISSING_DUE results** (excluding PENDING) as input. The following self-contained query is solely responsible for **grouping previously identified missing slots**; Section 5 showed how to identify missing slots from the expected grid and canonical receipts:

```sql
WITH
missing_due(source_name,slot_start) AS (
    VALUES
      ('ORDERS_API'::text,
       TIMESTAMPTZ '2026-12-09 09:45:00+00'),
      ('ORDERS_API',
       TIMESTAMPTZ '2026-12-09 10:00:00+00'),
      ('LEDGER_SYNC',
       TIMESTAMPTZ '2026-12-09 10:30:00+00')
),
numbered AS (
    SELECT
      source_name,slot_start,
      ROW_NUMBER() OVER (
        PARTITION BY source_name
        ORDER BY slot_start
      ) AS sequence_n
    FROM missing_due
),
island_keys AS (
    SELECT
      source_name,slot_start,
      slot_start
        -sequence_n*INTERVAL '15 minutes'
        AS island_key
    FROM numbered
)
SELECT
    source_name,
    MIN(slot_start) AS gap_start,
    MAX(slot_start)+INTERVAL '15 minutes'
        AS gap_end_exclusive,
    COUNT(*)::bigint AS gap_slots,
    COUNT(*)*INTERVAL '15 minutes'
        AS gap_duration
FROM island_keys
GROUP BY source_name,island_key
ORDER BY source_name,gap_start;
```

Expected output:

| Source | Gap start | Gap end exclusive | Gap slots | Duration |
|---|---|---|---:|---|
| LEDGER_SYNC | 10:30 | 10:45 | 1 | **15 minutes** |
| ORDERS_API | 09:45 | 10:15 | 2 | **30 minutes** |

Because the two missing orders slots `09:45` and `10:00` are exactly 15 minutes apart, `slot_start − sequence_n×15min` remains constant within a run. Whenever a gap larger than 15 minutes occurs, the island key changes, starting a new gap run.

**Precondition:** this technique assumes a **fixed 15-minute interval and one expected row per slot**. If a source has schedule changes, holidays, irregular cadences, or varying slot durations, you must compare by **the sequence of actual expected slots** rather than multiplying `ROW_NUMBER` by 15 minutes.

### 6.3. The `LAG` and Running `SUM` Approach

For a fixed schedule, adjacency can be checked directly with `LAG`:

```sql
WITH
missing_due(source_name,slot_start) AS (
    VALUES
      ('ORDERS_API'::text,
       TIMESTAMPTZ '2026-12-09 09:45:00+00'),
      ('ORDERS_API',
       TIMESTAMPTZ '2026-12-09 10:00:00+00'),
      ('LEDGER_SYNC',
       TIMESTAMPTZ '2026-12-09 10:30:00+00')
),
ordered AS (
    SELECT
      source_name,slot_start,
      LAG(slot_start) OVER (
        PARTITION BY source_name
        ORDER BY slot_start
      ) AS previous_missing_start
    FROM missing_due
),
marked AS (
    SELECT *,
      CASE
        WHEN previous_missing_start IS NULL
          OR slot_start<>previous_missing_start
                         +INTERVAL '15 minutes'
        THEN 1 ELSE 0
      END AS begins_new_gap
    FROM ordered
),
islands AS (
    SELECT
      source_name,slot_start,
      SUM(begins_new_gap) OVER (
        PARTITION BY source_name
        ORDER BY slot_start
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND CURRENT ROW
      ) AS gap_id
    FROM marked
)
SELECT
    source_name,
    MIN(slot_start) AS gap_start,
    MAX(slot_start)+INTERVAL '15 minutes'
      AS gap_end_exclusive,
    COUNT(*)::bigint AS missing_slots_n
FROM islands
GROUP BY source_name,gap_id
ORDER BY source_name,gap_start;
```

The resulting gap start/end/count matches Section 6.2. The advantage of the `LAG` approach is that custom adjacency logic is easy to plug in. However, when a timetable has planned breaks, you must still **check adjacency against the expected calendar**—two slots whose timestamps are 30 minutes apart may still be **adjacent in expected slots** if the schedule legitimately skips one slot.

### 6.4. Missing Slots at the Start and End of a Window

If a missing slot occurs at the start of the window, the run begins at `window_start`. If a trailing slot is not yet due, it is **PENDING**, and does not extend an active gap run. For example:

```text
expected slots: 11:00,11:15,11:30,11:45
as_of=12:10
grace=20 minutes
observed: 11:00,11:15,11:30
not observed: 11:45
due for 11:45: 12:20

missing_due_n=0
pending_n=1
gap_runs=0
```

For another source with a 10-minute grace period, the same 11:45 slot becomes due at exactly 12:10; without an observation, it transitions to **MISSING_DUE** at as-of 12:10. Therefore, results depend on the **source contract**, not merely `WHERE slot_start<=as_of`.

### 6.5. Per-Slot Evidence Instead of Just COUNT

For investigation, store one row per expected source/slot:

```text
evaluation_run_id
source_name,tenant_id,slot_start,slot_end,due_at
expected_manifest_ref,source_snapshot_id
observed_event_id,event_version,event_ts
original_ingested_at,canonical_ingested_at
slot_state: OBSERVED_ON_TIME | OBSERVED_LATE
          | MISSING_DUE | PENDING_NOT_DUE
late_by_seconds (when LATE)
identity_conflict_n,verified_retry_n
reason_code,evidence_ref
```

Do not store raw PII or unnecessary payloads in status rows. For failing records, link to an access-controlled evidence store. **A gap record is a temporal finding**, distinct from a violation on a specific order record.

### 6.6. Deciding Alerts by Length, Count, and Impact

An example policy:

```text
MISSING_DUE count > 0             → warning
any contiguous gap >= 30 minutes → high-severity incident
critical source event age > 30m   → stale-source alert
any late canonical event         → lateness metric / reason code
source expected manifest unknown → NOT_EVALUATED + independent alert
```

In the fixture, ORDERS triggers a high-severity alert due to its **30-minute gap**, even though its 20-minute event freshness is below the threshold. LEDGER triggers a **stale-source** alert due to its 35-minute event age, alongside a 15-minute gap. These are **pedagogical thresholds**, not universal defaults for every industry or system.

### 6.7. A Gap Appears and Is Later Backfilled

Suppose at 12:10, ORDERS 09:45 is `MISSING_DUE`. At 13:00, the producer sends a backfill of the original event for this slot; the audit trail must retain:

```text
run R1 as_of12:10:
  ORDERS 09:45 = MISSING_DUE

run R2 as_of13:05:
  ORDERS 09:45 = OBSERVED_LATE
  ingested_at=13:00, due_at=10:10
  late_by=2 hours 50 minutes
```

This is an **independent variant** that does not alter the golden snapshot R1. Assign a stable finding ID and lifecycle `OPEN→RECOVERED_WITH_LATE_BACKFILL`; never delete the old finding or rewrite `ingested_at` to precede the deadline just to make metrics look pretty.

## 7. From SQL Example to Production System: Schema, Indexes, Snapshots, and Contracts

### 7.1. Separating the Schedule Registry and Raw Receipts

A reference schema in PostgreSQL:

```sql
-- Illustrative DDL. NOT executed during lesson authoring.
CREATE TABLE dq_source_schedule (
    schedule_id text PRIMARY KEY,
    source_name text NOT NULL,
    tenant_scope text NOT NULL,
    effective_from timestamptz NOT NULL,
    effective_to timestamptz,
    slot_interval interval NOT NULL,
    arrival_grace interval NOT NULL,
    event_freshness_limit interval NOT NULL,
    schedule_timezone text NOT NULL,
    schedule_version text NOT NULL,
    expected_manifest_ref text NOT NULL,
    CHECK (
      effective_to IS NULL OR effective_to>effective_from
    )
);

CREATE TABLE dq_raw_receipts (
    receipt_id text PRIMARY KEY,
    source_name text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    event_version text NOT NULL,
    event_ts timestamptz,
    slot_start timestamptz,
    ingested_at timestamptz NOT NULL,
    payload_digest text NOT NULL,
    source_snapshot_id text NOT NULL
);

CREATE TABLE dq_slot_evaluations (
    evaluation_run_id text NOT NULL,
    source_name text NOT NULL,
    tenant_id text NOT NULL,
    slot_start timestamptz NOT NULL,
    slot_end timestamptz NOT NULL,
    due_at timestamptz NOT NULL,
    as_of timestamptz NOT NULL,
    slot_state text NOT NULL,
    observed_event_id text,
    first_ingested_at timestamptz,
    event_ts timestamptz,
    evidence_ref text,
    PRIMARY KEY (
      evaluation_run_id,source_name,tenant_id,slot_start
    )
);
```

This is a **conceptual skeleton**, not yet enforcing all invariants, foreign keys, row-level security, non-overlapping schedule versions, or immutable auditing. Production requires:

- Valid enums/checks for source state, grace, and slot interval.
- Authority/authentication of schedules and source manifests.
- Multi-tenant authorization, retention, and evidence ACLs.
- Uniqueness/identity policy keyed by `source+tenant+event_id+version`.
- CDC revisions, source transaction snapshots, and idempotent retries.
- Non-overlapping effective schedule versions for the same source/tenant.
- Alert/outbox idempotency and finding progression audit trails.

### 7.2. Query-Aligned Indexes and Partitioning

Common patterns:

```sql
-- Candidate index for queries by source/tenant/slot/cutoff.
CREATE INDEX dq_raw_receipts_scope_slot_idx
ON dq_raw_receipts(
    source_name,tenant_id,slot_start,ingested_at
);

-- Candidate index for event identity/version reconciliation.
CREATE INDEX dq_raw_receipts_identity_idx
ON dq_raw_receipts(
    source_name,tenant_id,event_id,event_version
);

-- Candidate index for querying evaluated timelines.
CREATE INDEX dq_slot_eval_scope_time_idx
ON dq_slot_evaluations(
    source_name,tenant_id,slot_start,as_of
);
```

Only create indexes based on query plans and benchmarks; indexes increase write and maintenance costs. For partitioned event tables, the partition key should match access patterns and late-arrival/revision semantics; if partitioned by **ingestion day**, an event from the previous business day that arrives the next day lands in a different partition. When querying by event time, do not prune ingestion-day partitions too aggressively and accidentally drop late events.

### 7.3. SARGable Time Predicates

If `event_ts` is stored as `timestamptz` and checked over a UTC range:

```sql
SELECT COUNT(*)
FROM dq_raw_receipts
WHERE event_ts >= TIMESTAMPTZ '2026-12-09 09:00:00+00'
  AND event_ts <  TIMESTAMPTZ '2026-12-09 12:00:00+00'
  AND source_name='ORDERS_API';
```

Many engines leverage index/range pruning better when you avoid wrapping the filtered column in `DATE(event_ts)` or arbitrary functions. Still, optimizers/connectors can rewrite certain expressions; verify with **`EXPLAIN (ANALYZE, BUFFERS)`** on real data and plans rather than assuming pushdown occurred.

More important than speed: **event-time ranges** must include late receipts present in the ingest snapshot. A query reading only `WHERE ingested_at BETWEEN window_start AND window_end` can drop events belonging to the window that arrived after `window_end`.

### 7.4. Snapshots and Reproducibility

Do not run expected-grid generation at 12:10 and query observations at 12:15 while still calling the result **a snapshot as-of 12:10**. Data may have changed in between; by the time you join them, `missing_due_n` no longer corresponds to any single point in time.

At a minimum:

1. Fix `as_of` at the start of the evaluation run.
2. Use an appropriate transaction snapshot (e.g., `REPEATABLE READ` when issuing multiple queries against the same PostgreSQL database) or a data lake snapshot ID.
3. Define visibility: receipts with `ingested_at<=as_of` **that are committed/confirmed by the snapshot**, not merely self-reported timestamps.
4. Lock the schedule version, reference manifest, and canonicalization rules for the run.
5. Record `evaluated_at` (when the engine ran) separately from `as_of` (the point at which the data is interpreted).

An `ingested_at` earlier than `as_of` **does not by itself prove** the transaction committed before `as_of`: a source might backfill timestamps or commit late. Accurate historical reconstruction requires **bitemporal/commit metadata**, MVCC snapshots, or an immutable ledger ordered by ingestion commit. In the synthetic fixture, all receipts are assumed visible as-of `12:10`.

### 7.5. Reference and Evaluator States

A quality pipeline may be unable to evaluate a slot because a reference dataset is unavailable or a rule job failed, even though the source event arrived. Separate:

```text
source_presence_state
slot_delivery_state
rule_evaluation_state
rule_quality_outcome
```

For example:

```text
slot_delivery_state = OBSERVED_ON_TIME
rule_evaluation_state = NOT_EVALUATED_REFERENCE_UNAVAILABLE
rule_quality_outcome = UNKNOWN
```

Do not default to `PASS` simply because the source delivered a row. Conversely, if a source has a schedule but no checkpoint, fields inside a non-existent record cannot be checked; emit **MISSING_SOURCE_CHECKPOINT** and mark dependent rules `NOT_EVALUATED` per policy.

### 7.6. Preventing Double-Counting When One Slot Has Multiple Events

In a model requiring at least one heartbeat, multiple valid heartbeats in a slot do not mean multiple expected slots. You might write:

```sql
SELECT
  source_name,tenant_id,slot_start,
  COUNT(DISTINCT event_id) AS canonical_events,
  MIN(ingested_at) AS first_ingested_at,
  MAX(event_ts) AS newest_event_ts
FROM dq_raw_receipts
WHERE source_snapshot_id=:snapshot_id
GROUP BY source_name,tenant_id,slot_start;
```

However, the example above **does not deduplicate event versions, detect payload conflicts, or enforce cutoffs**; do not copy it as final evidence. Canonicalize first, apply the source schedule/identity contract, and surface unexpected extra events explicitly.

### 7.7. Security and Governance of Timeline Data

Metadata such as `source_name,tenant_id,event_id,ingested_at` can expose traffic volumes, outages, or customer activity. Production requires:

- Row-level security/tenant scoping **before** sending raw receipts over the network.
- Audited access to error evidence, never sending raw payloads/PII to pagers.
- Restricting `EXPLAIN` output or logs containing sensitive constants, timestamps, or tokens.
- Preventing cross-tenant comparisons without authorization and a valid business purpose.
- Appropriate retention under incident/audit/privacy policies; signed, time-boxed exception/maintenance approvals.

**Quality monitoring data itself must have quality and access controls.** A slot status missing its schedule version or assigned to the wrong tenant can mislead operations into diagnosing the wrong outage.

## 8. Java 17: Same Timeline, Same Oracle, Zero Database Dependencies

### 8.1. Why Still Use Java When SQL Can Compute It?

SQL is usually efficient for generating expected grids, anti-joining, and aggregating close to the data. Java complements it with:

- Canonicalization, schema/identity classification, and domain-specific validations tied to rule versions.
- Unit test execution **without needing production data**.
- Independent verification of **per-slot classification** against SQL.
- Emitting structured DQ evidence, making release decisions, and orchestrating retries/replays.

**Never** let Java use the host machine's current clock when checking against an oracle: the fixture must freeze `as_of`, source schedules, timezone, cutoffs, and the data snapshot. The program below accesses no network, external files, or database; it **simulates** the 22 receipts.

### 8.2. Self-Contained Java: `TimelineQualityDemo.java`

The code uses **JDK 17** and `Instant`/`Duration` to avoid string-time and timezone bugs. `State` is distinct from the business data quality verdict; a source slot can be observed while an internal field rule still returns FAIL or NOT_EVALUATED.

```java
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class TimelineQualityDemo {
    private static final Instant START =
        Instant.parse("2026-12-09T09:00:00Z");
    private static final Instant AS_OF =
        Instant.parse("2026-12-09T12:10:00Z");
    private static final Duration STEP = Duration.ofMinutes(15);
    private static final Duration FRESHNESS_LIMIT =
        Duration.ofMinutes(30);
    private static final DateTimeFormatter EVENT_ID_TIME =
        DateTimeFormatter.ofPattern(
            "yyyyMMddHHmm",Locale.ROOT
        ).withZone(ZoneOffset.UTC);

    enum State {
        OBSERVED_ON_TIME,
        OBSERVED_LATE,
        MISSING_DUE,
        PENDING_NOT_DUE
    }

    record SourceSpec(
        String name,int graceMinutes,int normalDelayMinutes
    ) {}

    record SlotKey(String source,Instant slotStart) {}

    record SourceEvent(
        SlotKey slot,
        String eventId,
        String eventVersion,
        Instant eventTs,
        String payloadSignature
    ) {}

    record Receipt(
        String receiptId,
        SourceEvent event,
        Instant ingestedAt
    ) {}

    record Canonical(
        Map<SlotKey,Receipt> bySlot,
        int exactRedeliveries
    ) {}

    record Gap(
        String source,Instant start,Instant endExclusive,
        int missingSlots
    ) {}

    record Summary(
        String source,
        int expectedN,int dueN,int pendingN,
        int observedDueN,int missingDueN,
        int onTimeN,int lateN,
        int physicalN,int canonicalN,int retriesN,
        Duration eventAge,
        Duration canonicalIngestionAge,
        Duration rawIngestionAge,
        Duration maxLateBeyondDue,
        String freshnessState
    ) {}

    record Result(
        Map<SlotKey,State> states,
        Map<String,Summary> sourceSummaries,
        List<Gap> gaps,
        int physicalReceipts,
        int canonicalEvents,
        int exactRedeliveries
    ) {}

    private static final List<SourceSpec> SOURCES =
        List.of(
            new SourceSpec("ORDERS_API",10,3),
            new SourceSpec("LEDGER_SYNC",20,7)
        );

    // A helper that only parses the fixture's UTC timestamps.
    static Instant at(String hhmm) {
        return Instant.parse(
            "2026-12-09T"+hhmm+":00Z");
    }

    static SlotKey key(String source,String hhmm) {
        return new SlotKey(source,at(hhmm));
    }

    // This is simulated INPUT DATA, not the expected oracle.
    private static final Set<SlotKey> ABSENT_INPUT =
        Set.of(
            key("ORDERS_API","09:45"),
            key("ORDERS_API","10:00"),
            key("LEDGER_SYNC","10:30"),
            key("LEDGER_SYNC","11:45")
        );

    private TimelineQualityDemo() {}

    static List<Receipt> syntheticReceipts() {
        List<Receipt> raw = new ArrayList<>();
        for (SourceSpec spec : SOURCES) {
            for (int i=0;i<12;i++) {
                Instant start=START.plus(STEP.multipliedBy(i));
                SlotKey slot=new SlotKey(spec.name(),start);
                if (ABSENT_INPUT.contains(slot)) continue;

                String id=spec.name()+"|"+
                    EVENT_ID_TIME.format(start);
                SourceEvent event=new SourceEvent(
                    slot,id,"v1",
                    start.plus(Duration.ofMinutes(5)),
                    "synthetic-payload-v1");
                Instant ingestedAt=
                    start.plus(STEP).plus(
                        Duration.ofMinutes(
                            spec.normalDelayMinutes()));

                if (slot.equals(
                        key("ORDERS_API","11:15"))) {
                    ingestedAt=at("12:06");
                }
                if (slot.equals(
                        key("LEDGER_SYNC","10:45"))) {
                    ingestedAt=at("12:00");
                }

                raw.add(new Receipt(
                    "original|"+id,event,ingestedAt));

                if (slot.equals(
                        key("ORDERS_API","09:30"))) {
                    raw.add(new Receipt(
                        "retry|"+id,event,
                        ingestedAt.plus(
                            Duration.ofMinutes(3))));
                }
                if (slot.equals(
                        key("LEDGER_SYNC","10:45"))) {
                    raw.add(new Receipt(
                        "retry|"+id,event,
                        ingestedAt.plus(
                            Duration.ofMinutes(4))));
                }
            }
        }
        return List.copyOf(raw);
    }

    static Canonical canonicalize(
        List<Receipt> physicalReceipts
    ) {
        Map<String,Receipt> byIdentity=new HashMap<>();
        Set<String> seenReceiptIds=new HashSet<>();
        int retries=0;

        for (Receipt r : physicalReceipts) {
            Objects.requireNonNull(r);
            Objects.requireNonNull(r.event());
            Objects.requireNonNull(r.ingestedAt());
            if (r.ingestedAt().isAfter(AS_OF)) {
                continue; // Not visible in this snapshot.
            }
            if (!seenReceiptIds.add(r.receiptId())) {
                throw new IllegalStateException(
                    "DUPLICATE_RECEIPT_ID");
            }
            SourceEvent e=r.event();
            if (e.eventTs()==null ||
                e.eventTs().isAfter(AS_OF)) {
                throw new IllegalStateException(
                    "INVALID_FUTURE_OR_NULL_EVENT_TS");
            }
            Instant end=e.slot().slotStart().plus(STEP);
            if (e.eventTs().isBefore(
                    e.slot().slotStart()) ||
                !e.eventTs().isBefore(end)) {
                throw new IllegalStateException(
                    "EVENT_OUTSIDE_DECLARED_SLOT");
            }

            String identity=e.slot().source()+"|"+
                e.eventId()+"|"+e.eventVersion();
            Receipt first=byIdentity.putIfAbsent(
                identity,r);
            if (first!=null) {
                if (!first.event().equals(e)) {
                    throw new IllegalStateException(
                        "IDENTITY_PAYLOAD_CONFLICT: "+
                        identity);
                }
                retries++;
                if (r.ingestedAt().isBefore(
                        first.ingestedAt())) {
                    byIdentity.put(identity,r);
                }
            }
        }

        Map<SlotKey,Receipt> bySlot=new HashMap<>();
        for (Receipt r : byIdentity.values()) {
            if (bySlot.putIfAbsent(
                    r.event().slot(),r)!=null) {
                throw new IllegalStateException(
                    "TWO_EVENTS_FOR_ONE_EXPECTED_SLOT");
            }
        }
        return new Canonical(
            Map.copyOf(bySlot),retries);
    }

    static Duration ageOrNull(Instant latest) {
        return latest==null
            ? null : Duration.between(latest,AS_OF);
    }

    static Instant later(Instant left,Instant right) {
        if (right==null) return left;
        if (left==null || right.isAfter(left)) return right;
        return left;
    }

    static Result evaluate(List<Receipt> receipts) {
        Canonical canonical=canonicalize(receipts);
        Map<SlotKey,State> states=new HashMap<>();
        Map<String,Summary> summary=new HashMap<>();
        List<Gap> gaps=new ArrayList<>();

        for (SourceSpec spec : SOURCES) {
            int due=0,pending=0,missing=0,onTime=0,late=0;
            int physical=0,canonicalN=0;
            Instant latestEvent=null;
            Instant latestCanonicalIngest=null;
            Instant latestRawIngest=null;
            Duration maxLateness=Duration.ZERO;
            List<Instant> missingStarts=new ArrayList<>();

            for (Receipt r : receipts) {
                if (r.event().slot().source().equals(
                        spec.name()) &&
                    !r.ingestedAt().isAfter(AS_OF)) {
                    physical++;
                    latestRawIngest=later(
                        latestRawIngest,r.ingestedAt());
                }
            }

            for (int i=0;i<12;i++) {
                Instant start=START.plus(
                    STEP.multipliedBy(i));
                SlotKey slot=new SlotKey(spec.name(),start);
                Instant dueAt=start.plus(STEP).plus(
                    Duration.ofMinutes(spec.graceMinutes()));
                Receipt r=canonical.bySlot().get(slot);

                if (r!=null) {
                    canonicalN++;
                    latestEvent=later(latestEvent,
                        r.event().eventTs());
                    latestCanonicalIngest=later(
                        latestCanonicalIngest,r.ingestedAt());
                }

                State state;
                if (dueAt.isAfter(AS_OF)) {
                    state=State.PENDING_NOT_DUE;
                    pending++;
                } else {
                    due++;
                    if (r==null) {
                        state=State.MISSING_DUE;
                        missing++;
                        missingStarts.add(start);
                    } else if (r.ingestedAt().isAfter(dueAt)) {
                        state=State.OBSERVED_LATE;
                        late++;
                        Duration delay=Duration.between(
                            dueAt,r.ingestedAt());
                        if (delay.compareTo(maxLateness)>0) {
                            maxLateness=delay;
                        }
                    } else {
                        state=State.OBSERVED_ON_TIME;
                        onTime++;
                    }
                }
                states.put(slot,state);
            }

            // Group contiguous missing slots.
            missingStarts.sort(
                Comparator.naturalOrder());
            Instant gapStart=null,last=null;
            int slots=0;
            for (Instant start : missingStarts) {
                if (gapStart==null) {
                    gapStart=start;slots=1;
                } else if (start.equals(last.plus(STEP))) {
                    slots++;
                } else {
                    gaps.add(new Gap(
                        spec.name(),gapStart,
                        last.plus(STEP),slots));
                    gapStart=start;slots=1;
                }
                last=start;
            }
            if (gapStart!=null) {
                gaps.add(new Gap(
                    spec.name(),gapStart,
                    last.plus(STEP),slots));
            }

            Duration eventAge=ageOrNull(latestEvent);
            String freshness;
            if (eventAge==null) {
                freshness="NOT_EVALUATED_NO_VALID_EVENT";
            } else if (eventAge.isNegative()) {
                freshness="INVALID_FUTURE_EVENT";
            } else if (eventAge.compareTo(
                    FRESHNESS_LIMIT)>0) {
                freshness="STALE_EVENT_TIME";
            } else {
                freshness="FRESH_EVENT_TIME";
            }

            summary.put(spec.name(),new Summary(
                spec.name(),12,due,pending,
                onTime+late,missing,onTime,late,
                physical,canonicalN,physical-canonicalN,
                eventAge,ageOrNull(latestCanonicalIngest),
                ageOrNull(latestRawIngest),
                maxLateness,freshness));
        }

        return new Result(
            Map.copyOf(states),
            Map.copyOf(summary),
            List.copyOf(gaps),
            receipts.size(),
            canonical.bySlot().size(),
            canonical.exactRedeliveries());
    }

    static void require(boolean condition,String reason) {
        if (!condition) {
            throw new IllegalStateException(reason);
        }
    }

    // The oracle records each slot's state SEPARATELY, without taking
    // the actual status from evaluate() as expected.
    static void checkPerSlotOracle(Result result) {
        Map<String,List<State>> expected=Map.of(
            "ORDERS_API",List.of(
                State.OBSERVED_ON_TIME, // 09:00
                State.OBSERVED_ON_TIME, // 09:15
                State.OBSERVED_ON_TIME, // 09:30
                State.MISSING_DUE,      // 09:45
                State.MISSING_DUE,      // 10:00
                State.OBSERVED_ON_TIME, // 10:15
                State.OBSERVED_ON_TIME, // 10:30
                State.OBSERVED_ON_TIME, // 10:45
                State.OBSERVED_ON_TIME, // 11:00
                State.OBSERVED_LATE,    // 11:15
                State.OBSERVED_ON_TIME, // 11:30
                State.OBSERVED_ON_TIME  // 11:45
            ),
            "LEDGER_SYNC",List.of(
                State.OBSERVED_ON_TIME, // 09:00
                State.OBSERVED_ON_TIME, // 09:15
                State.OBSERVED_ON_TIME, // 09:30
                State.OBSERVED_ON_TIME, // 09:45
                State.OBSERVED_ON_TIME, // 10:00
                State.OBSERVED_ON_TIME, // 10:15
                State.MISSING_DUE,      // 10:30
                State.OBSERVED_LATE,    // 10:45
                State.OBSERVED_ON_TIME, // 11:00
                State.OBSERVED_ON_TIME, // 11:15
                State.OBSERVED_ON_TIME, // 11:30
                State.PENDING_NOT_DUE   // 11:45
            )
        );
        require(result.states().size()==24,
            "EXPECTED_24_SLOTS");
        for (SourceSpec spec : SOURCES) {
            List<State> oracle=expected.get(spec.name());
            for (int i=0;i<12;i++) {
                SlotKey key=new SlotKey(
                    spec.name(),
                    START.plus(STEP.multipliedBy(i)));
                require(
                    result.states().get(key)==oracle.get(i),
                    "SLOT_ORACLE_MISMATCH: "+key);
            }
        }
    }

    static void checkTotals(Result result) {
        require(result.physicalReceipts()==22,
            "PHYSICAL_22");
        require(result.canonicalEvents()==20,
            "CANONICAL_20");
        require(result.exactRedeliveries()==2,
            "RETRIES_2");

        Summary orders=result.sourceSummaries().get(
            "ORDERS_API");
        Summary ledger=result.sourceSummaries().get(
            "LEDGER_SYNC");
        require(
            orders.expectedN()==12 && orders.dueN()==12
            && orders.pendingN()==0
            && orders.observedDueN()==10
            && orders.missingDueN()==2
            && orders.onTimeN()==9 && orders.lateN()==1
            && orders.physicalN()==11
            && orders.canonicalN()==10
            && orders.retriesN()==1,
            "ORDERS_TOTAL_ORACLE");
        require(
            ledger.expectedN()==12 && ledger.dueN()==11
            && ledger.pendingN()==1
            && ledger.observedDueN()==10
            && ledger.missingDueN()==1
            && ledger.onTimeN()==9 && ledger.lateN()==1
            && ledger.physicalN()==11
            && ledger.canonicalN()==10
            && ledger.retriesN()==1,
            "LEDGER_TOTAL_ORACLE");

        require(orders.eventAge().equals(
            Duration.ofMinutes(20)), "ORDERS_EVENT_AGE");
        require(ledger.eventAge().equals(
            Duration.ofMinutes(35)), "LEDGER_EVENT_AGE");
        require(orders.canonicalIngestionAge().equals(
            Duration.ofMinutes(4)), "ORDERS_INGEST_AGE");
        require(ledger.canonicalIngestionAge().equals(
            Duration.ofMinutes(10)), "LEDGER_INGEST_AGE");
        require(ledger.rawIngestionAge().equals(
            Duration.ofMinutes(6)), "RAW_RETRY_MUST_DIFFER");
        require(orders.maxLateBeyondDue().equals(
            Duration.ofMinutes(26)), "ORDERS_LATE_BY");
        require(ledger.maxLateBeyondDue().equals(
            Duration.ofMinutes(40)), "LEDGER_LATE_BY");
        require(
            orders.freshnessState().equals(
                "FRESH_EVENT_TIME")
            && ledger.freshnessState().equals(
                "STALE_EVENT_TIME"),
            "FRESHNESS_ORACLE");
        require(result.gaps().equals(List.of(
            new Gap("ORDERS_API",at("09:45"),
                    at("10:15"),2),
            new Gap("LEDGER_SYNC",at("10:30"),
                    at("10:45"),1)
        )), "EXACT_GAP_RUN_ORACLE");
    }

    static void identityConflictNegativeTest(
        List<Receipt> originals
    ) {
        Receipt r=originals.stream()
            .filter(x -> x.receiptId().startsWith(
                "original|ORDERS_API")
                && x.event().slot().slotStart()
                    .equals(at("09:30")))
            .findFirst().orElseThrow();
        SourceEvent e=r.event();
        SourceEvent tampered=new SourceEvent(
            e.slot(),e.eventId(),e.eventVersion(),
            e.eventTs(),"DIFFERENT-PAYLOAD");
        List<Receipt> corrupted=new ArrayList<>(originals);
        corrupted.add(new Receipt(
            "conflicted|"+e.eventId(),tampered,
            at("12:09")));
        boolean caught=false;
        try {
            canonicalize(corrupted);
        } catch (IllegalStateException ex) {
            caught=ex.getMessage().startsWith(
                "IDENTITY_PAYLOAD_CONFLICT");
        }
        require(caught,"CONFLICT_MUST_NOT_BECOME_RETRY");
    }

    public static void main(String[] args) {
        List<Receipt> receipts=syntheticReceipts();
        Result result=evaluate(receipts);
        checkPerSlotOracle(result);
        checkTotals(result);
        identityConflictNegativeTest(receipts);

        Summary o=result.sourceSummaries().get(
            "ORDERS_API");
        Summary l=result.sourceSummaries().get(
            "LEDGER_SYNC");
        System.out.println(
            "ORDERS expected=12 due=12 observed=10"
            +" missing=2 pending=0 ontime=9 late=1"
            +" raw=11 canonical=10");
        System.out.println(
            "LEDGER expected=12 due=11 observed=10"
            +" missing=1 pending=1 ontime=9 late=1"
            +" raw=11 canonical=10");
        System.out.println(
            "ALL expected=24 due=23 observed=20"
            +" missing=3 pending=1 ontime=18 late=2"
            +" raw=22 canonical=20 retries=2");
        System.out.println(
            "ORDERS event_age="+o.eventAge().toMinutes()
            +"m ingest_age="+
            o.canonicalIngestionAge().toMinutes()
            +"m max_late="+
            o.maxLateBeyondDue().toMinutes()
            +"m "+o.freshnessState());
        System.out.println(
            "LEDGER event_age="+l.eventAge().toMinutes()
            +"m ingest_age="+
            l.canonicalIngestionAge().toMinutes()
            +"m raw_ingest_age="+
            l.rawIngestionAge().toMinutes()
            +"m max_late="+
            l.maxLateBeyondDue().toMinutes()
            +"m "+l.freshnessState());
        for (Gap gap : result.gaps()) {
            System.out.println(
                "GAP "+gap.source()+" "+
                gap.start()+".."+gap.endExclusive()
                +" slots="+gap.missingSlots());
        }
        System.out.println(
            "PASS: 24 exact slot states, 2 gap runs,"
            +" freshness/coverage/late/identity oracle");
    }
}
```

### 8.3. How to Run and Expected Output

Save as `TimelineQualityDemo.java` and run with JDK 17:

```text
javac TimelineQualityDemo.java
java TimelineQualityDemo
```

Expected output **inferred from the code and fixture**, not a claim that it was compiled/executed during authoring:

```text
ORDERS expected=12 due=12 observed=10 missing=2 pending=0 ontime=9 late=1 raw=11 canonical=10
LEDGER expected=12 due=11 observed=10 missing=1 pending=1 ontime=9 late=1 raw=11 canonical=10
ALL expected=24 due=23 observed=20 missing=3 pending=1 ontime=18 late=2 raw=22 canonical=20 retries=2
ORDERS event_age=20m ingest_age=4m max_late=26m FRESH_EVENT_TIME
LEDGER event_age=35m ingest_age=10m raw_ingest_age=6m max_late=40m STALE_EVENT_TIME
GAP ORDERS_API 2026-12-09T09:45:00Z..2026-12-09T10:15:00Z slots=2
GAP LEDGER_SYNC 2026-12-09T10:30:00Z..2026-12-09T10:45:00Z slots=1
PASS: 24 exact slot states, 2 gap runs, freshness/coverage/late/identity oracle
```

### 8.4. Why Does Java Check All 24 Slots?

`checkPerSlotOracle` declares **24 expected states from an independent schedule**, without reading `evaluate` output as its expectation. A bug that turns `PENDING_NOT_DUE` into `MISSING_DUE` might preserve the same total row count if another source is simultaneously miscounted; checking **per-slot** catches the regression.

`checkTotals` additionally verifies **conservation equations**, freshness/ingestion ages, maximum lateness, raw retries, and **two gap runs**. `identityConflictNegativeTest` injects a receipt with the same identity but a different payload; the canonicalizer **must reject it**, not treat it as a verified retry.

### 8.5. Limitations of the Demo Program

The code **hardcodes source schedules and expected slots** because it uses synthetic data. Production cannot replace a **signed schedule/manifest and source-time finality** with `List.of(12 slots)`. If source event IDs are only unique per tenant or support CDC revisions, `identity` must change per the source contract; a `Map` that arbitrarily collapses versions can lose valid logical events.

`Instant` avoids timezone bugs when comparing UTC timestamps, but does not by itself guarantee the source clock is accurate. You must still validate clock skew, future timestamps, source commit metadata, timezone rules, and schemas. The code uses `payloadSignature` as a **synthetic token**, not a cryptographic signature or raw hash proof. Any production release decision still requires separate authorization, auditing, and runtime evidence.

### 8.6. Negative Tests to Add

| Independent Mutation | Expected Behavior |
|---|---|
| Change ledger 11:45 from PENDING to MISSING at as-of 12:10. | Oracle fails; `due_at` 12:20 has not arrived yet. |
| Use `MAX(raw_ingested_at)` for ledger. | Ingestion age falsely drops from 10m to 6m due to the 12:04 retry. |
| Remove orders 11:45 observation. | ORDERS will have 3 missing; event age may increase because the latest event changes. |
| Change orders grace from 10 to 20, keeping as-of 12:10. | Orders 11:45 becomes PENDING (due 12:20), and due count decreases by 1. |
| Source sends late 11:15 at 12:06. | Remains OBSERVED_LATE, not MISSING. |
| Change as-of to 11:50 and run with the new cutoff data. | Only receipts arriving before 11:50 are visible; a new oracle must be created. |
| Same event ID/version but different payload. | IDENTITY_PAYLOAD_CONFLICT; do not pick the latest receipt. |
| Event timestamp significantly greater than as-of. | INVALID_FUTURE_EVENT/QUARANTINE; do not treat negative freshness as PASS. |
| Manifest contains ORDERS 09:45 but producer dropped the slot. | Anti-join must surface MISSING_DUE rather than shrinking the expected grid. |
| Schedule key is completely missing. | UNKNOWN_EXPECTED/NOT_EVALUATED; do not default expected=0. |

Never update an oracle just to “make the test green” when changing logic. If policy alters grace or cutoff, that constitutes a **new fixture revision and rule/schedule version**, requiring a grounded new expectation.

## 9. Designing Metrics, Dashboards, and Alerts: Never Collapse Everything Into One Green Flag

### 9.1. Minimum Metric Set per Source/Tenant/Window

| Group | Suggested Metric Name | Grain and Interpretation |
|---|---|---|
| Timeline | `expected_slots_n` | Count from the source's schedule/manifest. |
| Timeline | `due_slots_n` | Expected slots with `due_at<=as_of`. |
| Timeline | `pending_slots_n` | Expected slots not yet due, **not** treated as errors. |
| Coverage | `observed_due_slots_n` | Due slots with a valid canonical observation. |
| Coverage | `missing_due_slots_n` | Due slots without a canonical observation. |
| Coverage | `due_slot_coverage` | Observed due / expected due; denominator accounts for grace. |
| Timeliness | `on_time_slots_n` | Canonical ingestion no later than `due_at`. |
| Timeliness | `late_slots_n` | Canonical ingestion after `due_at`. |
| Timeliness | `max_lateness_seconds` | Largest lateness among observed due slots. |
| Freshness | `latest_valid_event_age_seconds` | From as-of to the latest canonical valid event time. |
| Freshness | `latest_canonical_ingestion_age_seconds` | From as-of to the ingestion of the latest canonical receipt. |
| Source health | `latest_raw_receipt_age_seconds` | Reflects gateway activity only; can be masked by retries. |
| Gap | `gap_run_count` | Number of contiguous MISSING_DUE runs in scope. |
| Gap | `max_gap_duration_seconds` | Longest outage gap based on the expected calendar. |
| Identity | `physical_receipts_n` | Includes retries. |
| Identity | `verified_retry_surplus_n` | Verified raw retries. |
| Identity | `identity_conflict_n` | Count of logical identities with conflicting payloads. |
| Evaluator | `evaluated_due_slots_n` | Slots where rules actually completed evaluation. |
| Evaluator | `not_evaluated_due_slots_n` | Slots unassessed due to runner/schema/reference failure. |

**Do not use the same denominator for every metric.** `DueSlotCoverage=20/23`, `OnTimeAmongObserved=18/20`, and `OnTimeAmongDue=18/23` are all valid, yet answer **different questions**; label them clearly and never silently swap one for another.

### 9.2. Dashboard Example for the Fixture

| Source | Latest event age | Due coverage | Longest gap | Late events | Overall Assessment |
|---|---:|---:|---:|---:|---|
| ORDERS_API | 20 minutes — **FRESH** | 10/12 = 83.33% | **30 minutes** | 1 | Fails coverage; green freshness does not hide the gap. |
| LEDGER_SYNC | 35 minutes — **STALE** | 10/11 = 90.91% | **15 minutes** | 1 | Fails freshness and coverage; 1 pending slot is not flagged as an error. |

Displaying only `last_ingestion_at` or “updated 4 minutes ago” hides ORDERS's problem; for LEDGER, a retry at 12:04 makes latest raw receipt age 6 minutes even though **the newest event is already 35 minutes old**.

### 9.3. Structured Result for an API

```json
{
  "evaluation_run_id": "SYN-TIME-008-R1",
  "source_name": "ORDERS_API",
  "tenant_scope": "training",
  "source_snapshot_id": "SYN-SNAPSHOT-1",
  "expected_manifest_ref": "SYN-20261209-FINAL",
  "schedule_version": "v1",
  "rule_version": "DQ-TIME-GAP-v1",
  "window": {
    "start": "2026-12-09T09:00:00Z",
    "end_exclusive": "2026-12-09T12:00:00Z",
    "as_of": "2026-12-09T12:10:00Z",
    "slot_minutes": 15,
    "grace_minutes": 10
  },
  "expected_slots": 12,
  "due_slots": 12,
  "observed_due_slots": 10,
  "missing_due_slots": 2,
  "pending_slots": 0,
  "on_time_slots": 9,
  "late_slots": 1,
  "due_coverage": 0.8333333333333334,
  "latest_valid_event_age_minutes": 20,
  "latest_canonical_ingest_age_minutes": 4,
  "event_freshness": "FRESH_EVENT_TIME",
  "longest_gap": {
    "start": "2026-12-09T09:45:00Z",
    "end_exclusive": "2026-12-09T10:15:00Z",
    "minutes": 30
  },
  "quality_gate": "FAIL_MISSING_DUE_SLOTS",
  "evidence_ref": "restricted://synthetic/timing/SYN-TIME-008-R1"
}
```

This is an **illustrative JSON payload, not a real API response**. `evidence_ref` is a synthetic string, not a generated file. Production requires ACLs and masking; never expose another tenant's raw event IDs.

### 9.4. Alerting Must Separate Triage and Data Release

A system may route alerts as:

```text
FRESHNESS_STALE               → source/pipeline on-call
MISSING_DUE_SLOT              → ingestion/producer + data owner
CONSECUTIVE_GAP >= 30m        → high-priority incident
LATE_CHECKPOINT               → lag-rate alert/metric
SOURCE_MANIFEST_UNAVAILABLE   → evaluation HOLD
IDENTITY_PAYLOAD_CONFLICT     → quarantine + security/quality review
EVALUATOR_HEARTBEAT_MISSING   → operational incident
```

**Alert ACK is not quality PASS.** When an on-call engineer acknowledges an alert, the finding remains FAIL until the source is repaired/backfilled and consumer impact is reconciled; do not mutate historical due-slot evidence.

### 9.5. Avoiding Alert Storms

If ORDERS misses two consecutive slots, emit a single **30-minute contiguous gap** incident rather than dozens of duplicate notifications as a query runs every minute. Sample idempotency key:

```text
incident_key = (source,tenant,schedule_version,
                gap_start,rule_id,scope)
```

When a gap lengthens, **update the open incident run** and preserve the history of `first_detected_at,last_detected_at,as_of,missing_slots_n`. Upon backfill, record a recovery event; do not create a brand-new incident on each run just because `as_of` advances.

If two gaps merge into one because an intervening slot is deleted after CDC, handle it via **revisioned reconciliation** and link incident IDs instead of blindly rewriting history. Uniqueness/idempotency design must account for source/tenant/timezone and rule version.

### 9.6. Window Closing Time and Publication Delay

A slot may have `due_at` before `as_of` while the evaluation job itself is backlogged. Separate:

- **Source expected deadline:** how late the producer is allowed to deliver.
- **Evaluation completion deadline:** when the DQ job must finish checking.
- **Consumer publication deadline:** when the dashboard/batch must publish data.

If the source delivers on time but the evaluator runs past SLA, **source timeliness PASS** does not mean **quality-control timeliness PASS**. Separate owners and reason codes: `SOURCE_LATE`, `EVALUATOR_LATE`, `PUBLISHER_LATE`.

## 10. Streaming, Watermarks, Late Events, and Corrections: What Happens After the Initial Evaluation?

### 10.1. Watermarks Are Not Simply `MAX(event_ts)`

In streaming engines, an **event-time watermark** typically indicates the progress the engine uses to decide when to finalize windows under a lateness policy. A qualitative example:

```text
max_event_time_seen=11:50
allowed_event_lateness=20 minutes
illustrative_watermark=11:30
```

**Do not** assume every engine uses `MAX(event_ts)-lateness`; watermark algorithms depend on the runtime and source/partition configuration. Watermarks can stall or lag when a partition is idle, or advance under an idleness policy. Moreover, `allowed_lateness_for_window` and **source-slot arrival grace** are distinct concepts: one governs event-time window finality, while the other classifies on-time vs. late delivery against an SLA.

### 10.2. A Source Can Be Late After a Window Has Closed

At `as_of=12:10`, ORDERS slot 11:15 has an observation at 12:06 (26 minutes late past its 11:40 deadline). A streaming window might have emitted `MISSING_DUE` in an earlier snapshot and then received the late event afterward.

Adopt one of these explicit contracts:

1. **Append-only preliminary + final:** publish preliminary status at due time, finalize when the producer watermark/manifest is complete, and update via a revisioned result.
2. **Upsert/retract:** when a late event arrives, retract the old missing outcome and emit an observed-late outcome in the **current view**, while preserving the historical audit trail.
3. **Immutable as-of snapshots:** keep every evaluation by run/as-of so consumers can inspect the view as it stood at each point in time.

Never erase historical evidence as if the slot had always been present; original SLA timeliness remains meaningful even after a backfill restores completeness.

### 10.3. Out-of-Order Arrivals and Retries

Two receipts can arrive out of event-time order. If a source produces:

```text
event A: event_ts 11:00, ingested_at 11:25
event B: event_ts 10:45, ingested_at 12:00
```

filtering only for events with `event_ts>=MAX(event_ts_seen)` will **drop B**, even though B belongs to a still-missing expected slot. A stream needs an appropriate watermark/state-retention window and keyed deduplication.

For retries, never let `last_raw_ingested_at` look continuously fresh if the producer is merely resending the same old event. Track:

```text
last_raw_receipt_at
last_new_canonical_event_at
last_valid_event_ts
last_verified_source_heartbeat_at
redelivery_rate
```

### 10.4. When a Late Event Becomes a Correction

A source may send an existing `event_id` with **event_version=v2` changing amount/slot/time. This is not an exact retry. The system requires:

- An event identity/source revision contract, source offset/LSN, and payload digest.
- A rule selecting the authoritative current revision by source commit order, not arbitrary ingestion time.
- If `slot_start` changes, reconciling both the **old slot** and the **new slot**; otherwise old gaps or counts will be wrong.
- Retaining v1/v2 historical evaluations and consumer impact.
- Updating materialized counts by **retracting the old contribution** and adding the new one, or recomputing affected windows.

An HLL/dedup state that only tracks distinct counts cannot automatically detect that an event correction removed an observation from a slot without an identity/revision ledger.

### 10.5. Daily Batches and Non-24/7 Schedules

Not all sources receive data 24/7:

- Daily schedules with a 03:00 AM cutoff (business day differs from ingestion day).
- Business-day-only sources, excluding holidays per a versioned calendar.
- Pre-approved planned maintenance with explicit scope and effective range.
- Sources that generate no business events during a window, yet emit an **empty batch manifest** confirming expected-zero.

The time grid must come from the schedule/holiday calendar **versioned as of the evaluation time**. If a source has no business events and has issued a signed empty manifest, **do not** mark it missing merely because `COUNT(*)=0`; if no manifest has arrived yet, keep it UNKNOWN/PENDING according to cutoff.

### 10.6. Distinguishing “Zero Expected”, “Zero Received”, and “Zero Evaluated”

| Scenario | Expected | Observed | Evaluated | Correct Conclusion |
|---|---:|---:|---:|---|
| Source schedule confirms empty. | 0 | 0 | N/A | `NOT_APPLICABLE/EXPECTED_EMPTY`, do not auto-mark 100% quality. |
| Manifest not yet available, query returns 0. | UNKNOWN | 0 | 0 | `UNKNOWN_EXPECTED/NOT_EVALUATED`. |
| Expected 10 due slots, source sent nothing. | 10 | 0 | 10 missing states if evaluator ran | `MISSING_DUE=10`; open incident. |
| Expected 10, observed 10, but DQ runner failed. | 10 | 10 | 0 rule evaluations | `SOURCE_PRESENT, RULE_NOT_EVALUATED`. |
| Expected 10, observed 10, checks pass. | 10 | 10 | 10 | May PASS if policy/other controls succeed. |

**A metric showing zero failure records because the evaluator did not run is not a quality PASS.** An independent watchdog must know expected evaluation outputs and runner heartbeats.

### 10.7. Multi-Source Reconciliation

If ORDERS and LEDGER share a reporting period with different grace periods, you cannot blindly use `MIN(MAX(event_ts))` to declare “the entire pipeline is complete”. A publish gate may require:

```text
ORDERS:
  due coverage complete?
  required partitions complete?
  event freshness within threshold?

LEDGER:
  due coverage complete?
  reference snapshot final?
  event freshness within threshold?

JOIN/RECONCILIATION:
  same business cutoff and currency/timezone?
  missing joins/keys count?
  amount/control totals matched?
```

Reconciliation must bind **compatible source snapshots and cutoffs**. One side arriving late can make a join look like missing reference data, but you should not automatically classify everything as invalid business data; use `NOT_EVALUATED_DEPENDENCY_PENDING` or HOLD per policy.

## 11. SQL Performance: Detecting Gaps at Scale Without Dropping Events

### 11.1. Pushing Down Time Predicates Before Evaluation

At high volume, scanning all raw receipts every minute to compute `MAX(event_ts)` or build timelines for every tenant is inefficient. A sound plan:

1. Read the approved **schedule/manifest by source and scope**.
2. Materialize **only expected slots within the target window**.
3. Filter receipts by the exact source/tenant/snapshot/cutoff, plus the **necessary history/late-arrival lookback**.
4. Canonicalize source identities/versions before grouping by slot.
5. Anti-join expected↔canonical; persist per-slot states and gap runs.
6. Use incremental state/snapshots for repeated monitoring, while **replaying on CDC/late updates**.

**Never push down a predicate like `ingested_at>=window_start` if doing so drops late receipts from earlier events that belong in the window.** A query plan that saves I/O by silently lowering observed coverage through bad filtering is invalid.

### 11.2. SARGability and Plan Evidence

A query can leverage index/range pruning when written as:

```sql
SELECT source_name,tenant_id,event_id,slot_start,ingested_at
FROM dq_raw_receipts
WHERE source_name='ORDERS_API'
  AND tenant_id=:tenant
  AND slot_start>=:window_start
  AND slot_start<:window_end
  AND ingested_at<=:as_of;
```

You must still account for events **reclassified to another slot** by corrections, receipts residing in other ingestion-day partitions, and expected-window metadata; a single time predicate is insufficient.

In PostgreSQL, inspect with:

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT COUNT(DISTINCT event_id)
FROM dq_raw_receipts
WHERE source_name='ORDERS_API'
  AND tenant_id=:tenant
  AND slot_start>=:window_start
  AND slot_start<:window_end
  AND ingested_at<=:as_of;
```

**`EXPLAIN ANALYZE` actually executes the SELECT**, generating read load; do not run it indiscriminately in production. Inspect `Index Cond` vs. `Filter`, partition pruning, actual rows, loops, buffer reads/hits, and memory/spills. The `COUNT(DISTINCT event_id)` query merely illustrates plan inspection and is **insufficient** for exact canonicalization when event versions or payload conflicts exist.

### 11.3. Scoping the Expected Time Grid Without Shrinking It Wrongly

With a 12-hour window and 15-minute slots, each source has 48 expected slots. Across 1,000 tenants × 100 sources, building a full-year grid generates billions of rows. Instead of:

```text
every tenant × every source × 1 year of 15-minute slots
```

use **active source/tenant schedule versions** over time and generate the grid only for:

```text
window(s) currently due
overdue gaps still under investigation
late-arrival correction lookback
approved historical replay windows
```

Never drop a source/tenant merely because **there are no observed events**; active expected schedules must still appear. For large environments, materialize `expected_slots` from a separate control plane, version it, and perform incremental anti-joins.

### 11.4. Saving Incremental Results Idempotently

A valid per-slot key for the current view:

```text
(environment,source,tenant,schedule_version,
 slot_start,logical_event_contract_version)
```

Historical result logs additionally include:

```text
(evaluation_run_id,as_of,source_snapshot_id,rule_version)
```

When a late event arrives, upsert the current slot state based on **revision/cutoff**, never creating two current rows for the same slot. When publishing findings/alerts, use a stable idempotency key and transactional outbox; job retries must never multiply alerts or quality counts.

### 11.5. Partial Aggregates and Per-Source Freshness

In distributed processing:

- `MAX(valid event_ts)` across canonical partitions can be combined via `MAX` **if all partitions are present and on the same snapshot**.
- `SUM(expected_n/observed_n/missing_n)` can be summed when partitions are **disjoint over expected slots** with no duplicates.
- `max_gap_duration` **cannot** be inferred solely from `MAX(local gap length)` if a gap crosses a partition boundary. Emit **prefix/suffix gap metadata** and merge them, or group gaps across the entire window.
- `COUNT(DISTINCT event_id)` cannot sum local distinct counts when an event ID may appear across multiple partitions.
- `MIN(ingested_at)` for earliest canonical receipt must consider all verified retries and snapshot visibility, never arbitrarily picking the latest raw receipt.

If partitions arrive incompletely, partial metrics are **preliminary** only and must not be published as final quality verdicts.

### 11.6. Benchmarking Three Plans

| Plan | Behavior | What to Verify |
|---|---|---|
| **P0 full replay** | Generates full expectations and scans all receipts in the source snapshot. | Exact oracle, bytes/CPU/latency. |
| **P1 pruned SQL** | Reads exact source/tenant/window + late lookback, anti-joins expected. | Identical per-slot states and gap runs, with real physical I/O reduction. |
| **P2 incremental** | Materialized expected state + upsert/retraction on late/CDC. | Accurate current state, historical as-of queryable, no double counting. |

Benchmark using the same `as_of,source snapshot,schedule version,rule version`; measure:

```text
partitions scanned,physical bytes/pages,network bytes
query p50/p95/p99,CPU,peak memory/spills
expected slots,canonical observations,missing,pending,late
per-slot outcome parity,consecutive gap parity
replay cost,late-correction cost,alert duplicate rate
```

If a query is faster yet drops ORDERS 09:45 from the expected set, it must **FAIL the correctness gate**, never be declared a success.

### 11.7. Never Rely Only on `MAX(event_ts)` From an Incomplete Source

A source can emit one event bearing a recent timestamp right before the deadline while missing every event in between:

```text
latest_event_ts=11:50
event_age=20m → freshness PASS
expected_due=12
observed_due=1
missing_due=11 → coverage FAIL
```

**Latest-event freshness and timeline continuity are not interchangeable.** Optimizing a `MAX` query from an index is useful for stale-source alerting, but it does not replace an anti-join against the expected timeline.

## 12. Quality Gates and Runbooks for Handling Time Gaps

### 12.1. Minimum Evaluation Gates

Recommended tiered gate structure:

```text
GATE 0 — CONTEXT
  verified schedule,scope,as_of,source manifest,rule version?
  NO → NOT_EVALUATED / HOLD

GATE 1 — INPUT/IDENTITY
  source snapshot visible and canonical event identity valid?
  NO → IDENTITY_CONFLICT / INPUT_NOT_VERIFIED / HOLD

GATE 2 — DUE COVERAGE
  missing_due_n=0 for required scope?
  NO → FAIL_SOURCE_GAP / HOLD or approved fallback

GATE 3 — FRESHNESS/TIMELINESS
  latest valid event age within SLA?
  late event count/duration within policy?
  NO → FAIL_STALE / FAIL_LATE

GATE 4 — RULE EXECUTION
  all applicable DQ rules actually evaluated and evidence retained?
  NO → NOT_EVALUATED_RULE / HOLD

GATE 5 — PUBLICATION
  required controls PASS or authorized scoped exception?
  YES → RELEASE with run/snapshot evidence
  NO  → HOLD/QUARANTINE and notify owners
```

**A single run can fail both FAIL_SOURCE_GAP and FAIL_STALE.** Never record only the first reason code and drop the rest; report the primary reason alongside the full list of failed gates.

### 12.2. Decisions for the Fixture

Suppose policy requires:

```text
any MISSING_DUE on either critical source → HOLD
event_freshness_age > 30m → STALE finding
late delivery → LATE finding and owner triage
expected slot PENDING → not a defect yet
identity_conflict → HOLD and quarantine
```

For the golden dataset:

- **ORDERS_API:** event freshness 20m is **FRESH**, yet 2 missing due slots → **FAIL_SOURCE_GAP**; 1 late event.
- **LEDGER_SYNC:** event freshness 35m → **FAIL_STALE_EVENT**, 1 missing due slot → **FAIL_SOURCE_GAP**; 1 late event; 1 pending slot is not counted as FAIL.
- **Overall:** HOLD assuming both sources are CRITICAL; data cannot be published as timeline-complete just because recent messages arrived.

If a business owner approves a release under risk acceptance for certain segments, there must be an **explicit exception** recording scope/slot/source/consumer/timebox/signature; never rewrite raw `MISSING_DUE` or `OBSERVED_LATE` into PASS.

### 12.3. Runbook When a Source Is “Fresh” Yet Has a Gap

ORDERS in the fixture:

1. Verify `as_of=12:10`, the 10-minute schedule grace, and the source snapshot.
2. Enumerate exact expected slots in scope: every 15 minutes from 09:00 to 11:45.
3. Reconcile raw receipts against verified canonical event IDs; keep the 09:30 retry separate.
4. Confirm **09:45 and 10:00** are missing, both past due; do not let `latest_event_ts=11:50` mask the issue.
5. Check producer logs/offsets/manifests for 09:45–10:15 and ingestion errors.
6. Check whether the source genuinely failed to generate checkpoints or whether checkpoints were dropped/quarantined during parsing.
7. Open a 30m-gap incident and notify the data owner and affected consumers.
8. If backfilling, execute idempotently while preserving `original event_ts,actual ingested_at,source version`.
9. Re-run impacted windows from the new snapshot; retain the historical R1 missing evidence.
10. Close the incident only after source coverage, consumer backfill, and data quality gates are reconciled.

Never substitute an end-of-hour message for absent slots if the contract requires **each slot to have its own checkpoint**.

### 12.4. Runbook When Ingestion Is Recent Yet Event-Time Is Stale

LEDGER:

1. `latest_canonical_ingested_at=12:00`, latest raw retry 12:04.
2. `latest_valid_event_ts=11:35`, age 35m exceeds the 30m freshness threshold.
3. Check source clocks, producer watermarks, source commit lags, and event-timestamp mapping.
4. Check whether a newer event was quarantined/missing or the producer genuinely stopped advancing.
5. Investigate `MISSING_DUE 10:30` and the 10:45 late event independently.
6. Escalate ingestion/service health; avoid retrying an old event just to “refresh” the heartbeat.
7. Once the source recovers, verify the new canonical event timestamp, gap backfill, and consumer reconciliation.

**The right question is not “was a row written recently?” but “is the source delivering timely events on schedule and within deadline?”**

### 12.5. Runbook When a Not-Yet-Due Slot Is Flagged Missing

LEDGER 11:45 has `due_at=12:20`. If the evaluator runs at 12:10 and reports MISSING:

- Check whether the code used `slot_start<=as_of` instead of `due_at<=as_of`.
- Verify the source's 20-minute grace, schedule version, and timezone.
- Verify that `as_of` remained fixed throughout the run.
- Distinguish `PENDING_NOT_DUE` from `MISSING_DUE`.
- Fix the rule/test oracle and replay rather than blindly disabling all alerting.

If by **12:20** the source still has no receipt, this slot transitions to **MISSING_DUE** under the `<=` policy; that belongs to a **new evaluation run** with a new snapshot/as-of, not a mutation of R1 at 12:10.

### 12.6. Runbook When a Late Event Arrives Yet the Dashboard Still Shows Missing

Check:

```text
late event appears in raw receipts visible at current as_of?
event_id/source/tenant/version canonicalization valid?
event_ts maps to correct business slot?
event ingested_at is actual committed timestamp?
new snapshot/watermark used for evaluation?
old finding retracted from current view?
historical missed-deadline evidence preserved?
downstream consumer backfill applied and acknowledged?
```

One event can have two findings:

```text
historical snapshot R1: MISSING_DUE
current snapshot R2: OBSERVED_LATE
```

This is not a contradiction when snapshots/as-of differ. If the dashboard mixes `R1.expected_n` with `R2.observed_n`, that combined view is broken.

### 12.7. Runbook When the Source Manifest Is Unavailable

If the schedule/expected count is unavailable:

1. **Do not** synthesize expected=0 from observed SQL.
2. Check the control-plane/producer manifest service, schedule version, and owner.
3. Record `UNKNOWN_EXPECTED` and `NOT_EVALUATED_SOURCE_MANIFEST`.
4. For critical releases, HOLD or apply an authorized, evidenced fallback.
5. Restore the manifest, resolve expected slots, replay the input snapshot, and tag new findings with the run version.

An explicitly published **UNKNOWN** status is far better than a **100%** dashboard built on a fabricated denominator.

### 12.8. Runbook When Events Are Absent Yet Heartbeats Continue

If a system monitors only **heartbeats**, the pipeline can look healthy while business transactions cease. Determine whether that matches the contract:

- If business rules permit zero orders, heartbeat OK + empty manifest can be valid.
- If every batch must contain ≥N orders per control totals, a heartbeat alone fails the volume check.
- If heartbeats are being retried repeatedly with no fresh event-time progress, monitor `last_new_canonical_event` and the source watermark.

Combine **timeliness, completeness, volume profiling, and reference/consistency checks** so liveness is never mistaken for data correctness.

### 12.9. Post-Incident Review of a Gap Outage

An RCA report should contain:

```text
incident_id,owner,source,tenant,affected_consumers
schedule_version,expected_manifest,source_snapshot
window_start/end,as_of,grace,time_zone
gap_start,end_exclusive,missing_due_n
late_events,event-to-ingest_lag,max_lateness
physical_receipts,canonical_events,retry/identity conflicts
root_cause: producer | transport | ingestion | parser | evaluator
backfill_plan/replay_id,impact_scope,quarantine/release_decision
current_recovery_status,historical_first_detected_at
signed_review,preventive_monitoring_actions
```

Never write merely “gap fixed” if consumers already published reports during the outage. Reconcile published figures and record correction/backfill provenance to avoid silent changes.

## 13. Common SQL and Logic Mistakes When Measuring Freshness and Detecting Gaps

### 13.1. Using Only `MAX(ingested_at)` to Prove Pipeline Health

Wrong:

```sql
SELECT MAX(ingested_at) AS latest_receipt
FROM dq_raw_receipts
WHERE source_name='LEDGER_SYNC';
```

In the fixture, LEDGER's latest **raw** receipt is a retry at 12:04, whereas latest **canonical** ingestion is 12:00 and latest **event** is only 11:35. These are three different numbers and must not be used interchangeably. Add **source timeline coverage**, valid event age, and genuine heartbeat freshness where applicable.

### 13.2. Using `MAX(event_ts)` Instead of Checking Continuity

A latest event at **11:50** does not prove slots **09:45 and 10:00** are present. `MAX` inspects only the largest value in the observed set and **is blind to internal gaps**. To detect gaps, generate the expected grid and anti-join.

### 13.3. Conflating MISSING and LATE by Filtering `ingested_at<=due_at`

Wrong:

```sql
SELECT COUNT(*)
FROM dq_raw_receipts
WHERE source_name='ORDERS_API'
  AND ingested_at<=:due_at;
```

If used as observed coverage, late events are excluded even though they arrived. Instead, store the **canonical observation** and tag `OBSERVED_LATE` separately. Conversely, checking only the 20/23 observed count without a lateness metric lets a pipeline hide SLA breaches.

### 13.4. Generating an Extra Slot at the End of the Window

`generate_series(window_start,window_end,interval)` includes the **endpoint** when it lands evenly on a step. For `09:00..12:00` every 15 minutes, treating 12:00 as a generated **slot start** produces **13 slots** instead of 12.

Correct for a half-open window and evenly divisible fixed interval:

```sql
SELECT slot_start
FROM generate_series(
  TIMESTAMPTZ '2026-12-09 09:00:00+00',
  TIMESTAMPTZ '2026-12-09 12:00:00+00'
    -INTERVAL '15 minutes',
  INTERVAL '15 minutes'
) AS g(slot_start);
-- 12 starts: 09:00 ... 11:45
```

When a window is not evenly divisible by the interval, explicitly define the **partial last slot** or truncation rule; do not blindly copy the minus-15-minutes formula and drop the tail.

### 13.5. Using `DATE(ingested_at)` as Business Time

An ORDERS event for slot 11:15 has `event_ts=11:20` yet `ingested_at=12:06`. Because both are on the same day in the example, the bug stays hidden, but for a late event crossing midnight, filtering by ingestion date drops the previous day's source slot. Use schedule/business time to define the expected population, and use ingested/commit timestamps **to determine whether it arrived and whether it was on time**.

### 13.6. Mishandling SQL NULLs in Anti-Joins

An anti-join written as:

```sql
WHERE expected_event_id NOT IN (
  SELECT observed_event_id FROM raw_events
)
```

can produce unexpected results if the subquery contains `NULL` (due to SQL three-valued logic). Use `NOT EXISTS` with an explicit join predicate or `LEFT JOIN ... WHERE observed.key IS NULL`, combined with key validation and duplicate semantics.

Standalone example:

```sql
WITH
expected(event_id) AS (
  VALUES ('E1'::text),('E2'),('E3')
),
observed(event_id) AS (
  VALUES ('E1'::text),(NULL::text)
)
SELECT e.event_id
FROM expected AS e
WHERE NOT EXISTS (
  SELECT 1
  FROM observed AS o
  WHERE o.event_id=e.event_id
)
ORDER BY e.event_id;
-- E2,E3
```

A `NULL` in observed data is **invalid identity evidence** that requires separate checking; it must never auto-match expected keys or cause an anti-join to report “zero missing”.

### 13.7. Using Raw `COUNT(*)` Without Canonicalizing Retries

In the fixture, there are 22 receipts but 20 logical events. Without retry deduplication, Ledger 10:45 has two receipts for the same event; SUM/COUNT metrics inflate falsely. If `MAX(raw ingested_at)` is used, the retry also makes LEDGER look fresher than it is. Source identity/version/payload equivalence must be verified, with **payload conflicts triggering HOLD** rather than picking an arbitrary winner.

### 13.8. Confusing a Late Event with a Missing Source Event

ORDERS 11:15 arrives at 12:06, after its 11:40 deadline, yet it is present as of 12:10. Counting it as MISSING_DUE causes source coverage to report 9/12 instead of 10/12, even though the on-time count of 9 is right. A slot state must capture all three facts:

```text
OBSERVED = true
ON_TIME  = false
LATE     = true
```

Never overload a single Boolean `is_valid` to carry all three facts.

### 13.9. Confusing PENDING with Missing

LEDGER 11:45 is due at 12:20; as-of is 12:10. With `WHERE slot_start<=as_of`, an evaluator falsely flags it missing. Only `slot_end+grace<=as_of` determines due status in the fixture. Different sources have different grace periods, so join the exact schedule row by source/tenant/version.

### 13.10. Applying a Fixed Schedule to a Source Without a Steady-Cadence Contract

A system with zero orders at 02:15 AM may be completely healthy. Detecting “missing” data there requires expected business volume, heartbeats/empty manifests, source schedules, or business-calendar completeness rules. Never impose `every 15 minutes` arbitrarily and raise gap alerts during low activity.

### 13.11. Mixing Time Zones and Boundary Operators

Common hazards:

- Using `timestamp without time zone` and assuming UTC when the source wrote local time.
- Casting `event_ts::date` depending on the session timezone.
- Using `BETWEEN` for adjacent windows and double-counting exact endpoints.
- Comparing `due_at<as_of` instead of `due_at<=as_of`, misclassifying a slot due **at exactly** as-of.
- Ignoring daylight saving time in regions with clock transitions.

In the fixture, ORDERS 11:45 has `due_at=12:10` and **is already due** under `<=`, so the source's expected due count is 12, not 11.

### 13.12. JOIN Errors That Multiply or Drop Rows

If a source checkpoint joins to a reference table with two matching rows, `COUNT(*)` aggregates can double-count observations. If an `INNER JOIN` hits a missing reference record, the event disappears and gets falsely flagged MISSING_DUE even though raw source data arrived. Verify **reference cardinality/as-of and evaluation state**, use `LEFT JOIN` for source presence, and emit `REFERENCE_NOT_EVALUATED` when needed.

### 13.13. Using Ingestion Timestamps Without Checking Commit Visibility

A backfill writes `ingested_at=11:30` at 13:00. When replaying a snapshot as-of 12:10 using only `WHERE ingested_at<=12:10`, a query executed at 13:00 would count that message as present before 12:10 even though it had not committed yet. You need **transaction/immutable commit time, snapshot IDs, and lineage** for accurate as-of reconstruction. A payload timestamp is not transaction commit proof.

### 13.14. Dressing Up Dashboards by Rewriting Reason Codes

Wrong practices:

```text
PENDING_NOT_DUE → PASS
MISSING_DUE → NULL and ignored
OBSERVED_LATE → OBSERVED_ON_TIME after backfill
NOT_EVALUATED_SOURCE_MISSING → PASS
STALE_EVENT_TIME → FRESH from retry ingestion
```

Those transformations hide the truth. The right approach is recording **current state and historical status** with rule/snapshot/as-of, plus an approved, justified exception if the business accepts the risk. An exception never turns a past late event into an on-time one.

### 13.15. Mistaking Missing Permissions or a Dead Evaluator for Zero Gaps

If a query is only authorized to view tenant A while the metric labels itself `scope=all-tenants`, expected/observed can look artificially complete. If the evaluator is down, `missing_count=0` because zero evaluation rows exist says nothing about data health. Ensure:

- Proper access boundaries and tenant-scoped manifests.
- Job heartbeats, expected outputs, and evaluation-run completion tracking.
- Explicit error states when queries/connectors are denied, never zero defaults.
- Reconciliation across the rule registry, source inventory, and actual runtime.

## 14. Practice Exercises

Unless stated otherwise, the questions below use snapshot **2026-12-09T12:10:00Z**, window **09:00–12:00 UTC**, the source schedules from Section 4, and the **24-expected-slot oracle**. Each mutation/scenario is **independent and non-cumulative**. Answers must state **scope, cutoff, denominator, source/event/ingest timestamps, and reason codes**, not merely “PASS/FAIL”.

### Exercise 1 — Reading Timestamps and Deadlines Correctly

1. Distinguish `event_ts,slot_start,slot_end,ingested_at,as_of`.
2. Compute `due_at` for ORDERS slot 11:45 and decide whether it is due at 12:10.
3. Compute `due_at` for LEDGER slot 11:45 and its status at 12:10.
4. Compute delivery lag and late-beyond-due for ORDERS 11:15.
5. Compute delivery lag and late-beyond-due for LEDGER 10:45.
6. Why does `event_age` differ from `ingestion_age`?
7. An event has `event_ts>as_of`, giving a negative freshness age: should it be marked ultra-fresh?
8. Why does querying with `BETWEEN slot_start AND slot_end` risk double-counting?
9. If a source schedule is in `Asia/Ho_Chi_Minh` while data is stored in UTC, how should boundaries be handled?

### Exercise 2 — Golden Fixture and Conservation Equations

1. How many expected slots does each source have, and in total?
2. Determine due and pending counts for each source.
3. List all `MISSING_DUE` source/slots.
4. List all `OBSERVED_LATE` source/slots.
5. Count `ON_TIME`, `LATE`, `OBSERVED`, `MISSING`, and `PENDING`.
6. Count physical receipts, canonical events, and verified retries.
7. Compute coverage per source and overall, stating the denominators.
8. Compute `OnTimeAmongObserved` and `OnTimeAmongDue`.
9. Verify the three conservation equations `24=20+3+1`, `23=20+3`, `20=18+2`.

### Exercise 3 — Freshness, Ingestion, and Gap Length

1. What is the latest valid event timestamp for each source?
2. Compute event age at 12:10 and classify against the 30-minute SLA.
3. When was the latest canonical ingestion for each source?
4. When was the latest raw ingestion for LEDGER? Why does it differ from canonical?
5. Compute LEDGER's canonical/raw ingestion ages and explain “false freshness”.
6. How many gap runs exist in the fixture?
7. Compute start/end/duration for the ORDERS and LEDGER gaps.
8. Why is ORDERS FRESH yet still not timeline-complete?
9. Why is LEDGER event-stale despite just receiving a receipt?

### Exercise 4 — SQL for Expected Grids and Anti-Joins

1. Which boundaries does `generate_series` take to generate exactly 12 slot starts for 09:00–12:00?
2. If you pass 12:00 directly as the endpoint, how many starts will be generated?
3. Why use `LEFT JOIN expected_slots→canonical` instead of `INNER JOIN`?
4. What bug does checking `due_at>as_of` before `event_id IS NULL` prevent?
5. Why must a late event be included in observed coverage?
6. What is the purpose of `identity_profile` and `DISTINCT ON`?
7. If `payload_variants>1`, may we automatically pick the first record and mark PASS?
8. Why is `COUNT(*) FILTER (WHERE slot_state='MISSING_DUE')` more accurate than counting raw exceptions alone?
9. In the `due_coverage_pct` query, why use `NULLIF(due_slots_n,0)`?
10. Why can SQL `NOT IN` over a subquery containing NULL lose missing IDs?

### Exercise 5 — SQL Islands, LAG, and Gap Grouping

1. Write out the table of the fixture's three `MISSING_DUE` slots.
2. Use `ROW_NUMBER()` and `slot_start−sequence_n×15min` to determine island keys.
3. Why do ORDERS 09:45 and 10:00 belong to the same gap?
4. Why is LEDGER 10:30 a separate gap?
5. Write the expected output of `GROUP BY source_name,island_key`.
6. If ORDERS 10:30 were also missing while 10:15 remained observed, how many gap runs would ORDERS have?
7. Why must `LAG` over missing slots compare against the expected interval?
8. If the schedule legitimately skips the 10:00 slot, should missing 09:45 and 10:15 be treated as a contiguous outage?
9. Why is LEDGER 11:45 not merged into any gap at 12:10?

### Exercise 6 — Java 17 and Oracle Independence

1. How many source summary lines and gap rows is `TimelineQualityDemo` expected to print?
2. Why does Java use `Instant`/`Duration` instead of adding string timestamps?
3. Which record keys distinguish source event identity from physical receipts?
4. Why must `checkPerSlotOracle` enumerate all 24 states?
5. If Java counted the ledger 10:45 retry as a logical event, which oracle checks would fail?
6. If the 12:04 ledger retry were used as newest canonical ingestion, which result would change wrongly?
7. If event payloads differ under the same event ID/version, should the program pick the latest receipt?
8. Why would running with `Instant.now()` break reproducibility?
9. Does the Java demo prove that a production source manifest is trustworthy?

### Exercise 7 — Watermarks, Late Arrivals, and Corrections

1. Distinguish arrival grace from an event-time watermark.
2. If the ORDERS 09:45 checkpoint arrives at 13:00, how do historical R1 and current R2 differ?
3. Compute `late_by` for the ORDERS 09:45 backfill ingested at 13:00 with a 10-minute grace period.
4. If a source revises event 11:15 to slot 11:00 in a new revision, which slots must be reconciled?
5. Why should you not use `MAX(event_ts_seen)` to drop older events arriving late?
6. For a source closed on Sundays, what information is needed to avoid false gaps?
7. When a producer sends a signed empty manifest, can expected-zero business events be valid?
8. If a watermark stalls due to an idle partition, should all windows automatically PASS?
9. Why retain both current state and historical as-of evaluations?

### Exercise 8 — Monitoring and Release Gates

1. Design a rule set requiring zero gaps, freshness ≤30m, and alerting on late events.
2. Which gates will ORDERS and LEDGER fail?
3. Why is “latest ingest 4 minutes ago” insufficient to accept ORDERS?
4. For a source confirmed to have 0 expected slots, how should `due coverage=0/0` be represented?
5. When a source manifest is unavailable, what decision is safe?
6. When all expected source slots are observed yet the rule evaluator failed to run, may data be published as PASS?
7. How do you deduplicate alerts for the same 30-minute gap?
8. When an incident is ACKed but not yet backfilled, may the `MISSING_DUE` outcome be changed to PASS?
9. If a consumer is granted a release exception, which facts must be recorded?

### Exercise 9 — SQL Optimizations and Production Traps

1. How can a query filtering by `DATE(ingested_at)` drop a late event from the previous day?
2. Why should you not generate an expected grid for all tenants × all years every minute?
3. What metrics should you inspect in `EXPLAIN (ANALYZE,BUFFERS)`?
4. Why is `COUNT(DISTINCT event_id)` insufficient to prove canonical identity when CDC is present?
5. If two partitions contain a gap spanning a boundary, how can local `MAX(gap_length)` be wrong?
6. If `source_manifest` and receipts are read at different snapshots, is the result trustworthy?
7. Why is `ingested_at<=as_of` insufficient to reconstruct MVCC commit-at-as-of?
8. If tenant A has no events and the query only has permission to read A, may you declare an org-wide gap?
9. Which keys should be used to upsert per-slot current state idempotently?

### Exercise 10 — Designing a Real-World DATA_QUALITY System

A pipeline includes `ORDER_API`, `CDC_LEDGER`, `REFERENCE_CUSTOMER`, and Java validators, combining daily batches and near-real-time events across multiple tenants with different business timezones. Design:

1. A versioned expected schedule/manifest schema with calendar/holiday support.
2. Source-time/ingestion-time/processing-time fields and clock-skew handling.
3. An SQL outline for the expected grid, canonical receipts, `LEFT JOIN`, and per-slot status.
4. A query design for finding contiguous gaps including scheduled maintenance.
5. Distinctions among source presence, due-slot coverage, delivery lateness, and rule evaluation coverage.
6. Where to emit `NOT_EVALUATED_REFERENCE_UNAVAILABLE` instead of FAIL/PASS.
7. Watermark/late/correction handling with replay/retraction and auditability.
8. At least three stop/rollback criteria for a newly optimized SQL version.
9. At least 20 metadata fields for an evaluation/gap evidence record.
10. A dashboard and runbook for a source that is FRESH yet missing multiple slots.

## 15. Answer Key and Solutions

### 15.1. Exercise 1 — Timestamps, Deadlines, and Time Zones

1. `event_ts` is when the business/source event occurred; `slot_start/slot_end` is the scheduled interval a checkpoint represents; `ingested_at` is when the receipt entered the store; `as_of` is the timestamp at which the evaluation snapshot is interpreted. They are not synonymous despite sharing type `timestamptz`.
2. ORDERS 11:45: `slot_end` 12:00, grace 10 minutes ⇒ **due_at 12:10 UTC**. At as-of 12:10, `due_at<=as_of` holds ⇒ **already due**; original arrived at 12:03 ⇒ **OBSERVED_ON_TIME**.
3. LEDGER 11:45: `slot_end` 12:00, grace 20 minutes ⇒ **due_at 12:20 UTC**. Not yet due at 12:10, no event ⇒ **PENDING_NOT_DUE**, **not** MISSING.
4. ORDERS 11:15: `event_ts` 11:20, ingested 12:06 ⇒ delivery lag **46 minutes**. Due 11:40 ⇒ late beyond deadline **26 minutes**.
5. LEDGER 10:45: `event_ts` 10:50, ingested 12:00 ⇒ delivery lag **70 minutes**. Due 11:20 ⇒ late beyond deadline **40 minutes**.
6. `event_age` measures the age of the newest event timestamp; `ingestion_age` measures time from the newest canonical receipt to as-of. An old event arriving late can make ingestion age tiny while event age stays large.
7. No. A future event timestamp beyond the clock-skew allowance is **INVALID_FUTURE_EVENT**; never clamp negative age to 0 or FRESH—investigate timezone/clock/source.
8. `BETWEEN` is inclusive of both start and end, so an event at exactly 10:15 can match both `[10:00,10:15]` and `[10:15,10:30]`. Use half-open `>=start AND <end`.
9. A business schedule in `Asia/Ho_Chi_Minh` must convert each boundary to a **UTC instant** using the zone ID/schedule version; storage/SQL uses `timestamptz` independent of session timezone. Multi-country sources must handle DST transitions in applicable zones.

### 15.2. Exercise 2 — Exact Golden Counts and Denominators

| Metric | ORDERS_API | LEDGER_SYNC | Total |
|---|---:|---:|---:|
| Expected slots | 12 | 12 | **24** |
| Due slots | 12 | 11 | **23** |
| Pending slots | 0 | 1 | **1** |
| Observed due canonical | 10 | 10 | **20** |
| Missing due | 2 | 1 | **3** |
| On-time | 9 | 9 | **18** |
| Late | 1 | 1 | **2** |
| Physical receipts | 11 | 11 | **22** |
| Canonical logical events | 10 | 10 | **20** |
| Verified retries | 1 | 1 | **2** |

Three `MISSING_DUE`: **ORDERS 09:45, ORDERS 10:00, LEDGER 10:30**. Two `OBSERVED_LATE`: **ORDERS 11:15, LEDGER 10:45**. One `PENDING_NOT_DUE`: **LEDGER 11:45**.

Coverage:

\[
\begin{aligned}
C_{\text{orders}}&=10/12=83.333\ldots\%,\\
C_{\text{ledger}}&=10/11=90.909\ldots\%,\\
C_{\text{overall}}&=20/23=86.9565\ldots\%.
\end{aligned}
\]

On-time among observed = **18/20=90%**; on-time among expected due = **18/23≈78.26%**. If the question is “on-time and present out of all expected due”, use denominator 23; if “how many arrived events were on time”, use 20.

Equations:

\[
\underbrace{24}_{\text{expected}}
=\underbrace{20}_{\text{observed due}}
+\underbrace3_{\text{missing due}}
+\underbrace1_{\text{pending}};
\]

\[
\underbrace{23}_{\text{due}}
=20+3;\qquad
\underbrace{20}_{\text{observed due}}
=18+2.
\]

These are **fixture invariants** because there are no unexpected/conflicted events; production may require extra categories and must never silently trim exceptions from totals without recording evidence.

### 15.3. Exercise 3 — Freshness and Gap Runs

| Value | ORDERS_API | LEDGER_SYNC |
|---|---|---|
| Latest canonical `event_ts` | **11:50** | **11:35** |
| Event age at 12:10 | **20m** | **35m** |
| 30m Threshold | FRESH | STALE |
| Latest canonical ingestion | **12:06** | **12:00** |
| Canonical ingestion age | **4m** | **10m** |
| Latest raw ingestion | **12:06** | **12:04** |
| Raw ingestion age | **4m** | **6m** |

LEDGER's raw retry for 10:45 arrived at 12:04, later than the 12:00 original, so **`MAX(raw ingested_at)`** yields an age of 6m. That reflects freshness of **delivery activity**, not new business event content.

Two gap runs:

```text
ORDERS_API: [09:45,10:15)  → 2 slots ×15m = 30m
LEDGER_SYNC: [10:30,10:45) → 1 slot  ×15m = 15m
```

ORDERS is FRESH because its latest event 11:50 is 20m before as-of, yet it still misses 09:45/10:00 because **`MAX` does not prove continuity**. LEDGER is STALE because its last event 11:35 is 35m before as-of despite original ingestion at 12:00 (from an older late event); a small ingestion age does not shrink event-time age.

### 15.4. Exercise 4 — Expected-Grid SQL and Anti-Joins

1. For one source, `generate_series('09:00Z','11:45Z',INTERVAL '15 minutes')` produces **12 slot starts**.
2. If the `generate_series` end is 12:00Z and divisible by 15 minutes, it includes slot start 12:00 ⇒ **13 starts**, violating the half-open window [09:00,12:00).
3. `LEFT JOIN` from expected preserves expected rows that lack observations; `INNER JOIN` causes **missing slots to vanish from the output**.
4. Checking `due_at>as_of` before flagging missing avoids a false positive on **LEDGER 11:45**, which is not due until 12:20.
5. A late event is still a canonical observation. Excluding it from `observed_due_n` falsely lowers coverage and eliminates the distinction between missing and late.
6. `identity_profile` counts receipts and payload variants per source/event/version; `DISTINCT ON` picks the earliest valid receipt by ingestion timestamp without duplicating a logical event; payload conflicts must be reported separately.
7. No. A payload conflict is an input integrity issue requiring **quarantine/HOLD**, not silently picking the “first-arriving” copy and calling it valid.
8. `COUNT(*) FILTER (WHERE slot_state='MISSING_DUE')` counts over **classified expected-grid rows**. Raw exceptions may only record received events and cannot represent an absent source slot.
9. `NULLIF(due_slots_n,0)` prevents division by zero. When expected due is 0 under a valid source manifest, the rate is **N/A/NOT_APPLICABLE**, not automatically 100%; if no expected manifest exists, it is **UNKNOWN_EXPECTED**, not automatically zero.
10. `NOT IN` with an observed subquery containing NULL can return UNKNOWN across many expected keys; `NOT EXISTS`/`LEFT JOIN` avoids that trap when joining on validated keys with explicit null rules.

### 15.5. Exercise 5 — Gap Islands and Expected Schedules

```text
missing input sorted by source:
LEDGER_SYNC 10:30
ORDERS_API 09:45
ORDERS_API 10:00
```

Using `ROW_NUMBER` per source:

| Source | Missing slot | `sequence_n` | Island key = `slot_start − n×15m` |
|---|---|---:|---|
| ORDERS_API | 09:45 | 1 | 09:30 |
| ORDERS_API | 10:00 | 2 | 09:30 |
| LEDGER_SYNC | 10:30 | 1 | 10:15 |

ORDERS shares the same island key and the two slots are 15 minutes apart, forming one gap **[09:45,10:15), 30m**. LEDGER is a different source, forming its own gap **[10:30,10:45), 15m**.

If ORDERS 10:30 were also missing while 10:15 stayed observed, ORDERS would have **two gap runs**: [09:45,10:15) and [10:30,10:45). Across both sources there would be **three runs** (including LEDGER 10:30).

`LAG` over missing starts checks `slot_start = previous_missing + interval` to determine contiguity on a fixed schedule. If the schedule **legitimately skips 10:00**, ORDERS 09:45 and 10:15 may be considered **adjacent by expected-row order** even though they are 30 wall-clock minutes apart; gaps must be defined by **schedule adjacency**, not raw timestamp subtraction alone.

LEDGER 11:45 has `due_at 12:20 > as_of 12:10`, so it is **PENDING**, absent from the `missing_due` input, and not appended to any run. If it later passes its deadline while still absent, a subsequent evaluation can include it in missing runs.

### 15.6. Exercise 6 — Java Oracle and Idempotency

1. The program is expected to print **two source summary lines**, one all-totals line, two source freshness lines, **two GAP lines**, and one PASS line; the Java source summary reports expected/due/observed/missing/pending/on-time/late/raw/canonical.
2. `Instant` is an absolute UTC instant and `Duration` represents an elapsed span/cadence; this avoids string parsing bugs and local timezone mistakes. Source clock/skew validation is still required.
3. The synthetic event identity is `source_name+event_id+event_version`, bound to `slot_start` in the object; physical receipts have distinct `receipt_id` values for original vs. retry. Production also needs tenant/source offset/payload digest and revision authority.
4. The oracle enumerates **12 ORDERS states and 12 LEDGER states** to catch misclassifications even when aggregate counts happen to match. Totals are only an additional assertion layer.
5. If the LEDGER 10:45 retry were counted as a new event, `canonicalEvents()==20` or per-source `canonicalN==10`/retry count would FAIL; downstream SUM/checks could be inflated.
6. Using raw receipt 12:04 instead of canonical 12:00 drops LEDGER ingestion age from 10 minutes to 6; `LEDGER_INGEST_AGE` must FAIL even though latest event age stays 35.
7. No. Same source/event/version with differing payloads requires **IDENTITY_PAYLOAD_CONFLICT**, checking revision/LSN rather than arbitrarily picking the latest receipt.
8. `Instant.now()` shifts `as_of` with wall-clock time, flipping PENDING to MISSING, increasing ages, and altering window visibility. Golden tests must freeze `as_of`.
9. No. The hardcoded 12 slots/source is a **fixture schedule**, not proof that a real producer shares that contract or committed a manifest. Production must verify the expected source independently.

### 15.7. Exercise 7 — Watermarks, Backfills, and Corrections

1. **Arrival grace** sets the per-slot checkpoint delivery deadline. A **watermark** represents the streaming engine's event-time progress for managing windows/late events; they can have different parameters and authorities.
2. Historical R1 as-of 12:10 has ORDERS 09:45=MISSING_DUE; if backfilled at 13:00, current R2 as-of 13:05 has ORDERS 09:45=OBSERVED_LATE. Retain both evaluations; never overwrite R1.
3. ORDERS 09:45: `slot_end` 10:00, grace 10 ⇒ due 10:10. Ingested 13:00 ⇒ late by **2 hours 50 minutes = 170 minutes**.
4. If a revision moves an event from 11:15→11:00, you must update coverage for **both slot 11:15 (which lost an event and may become missing)** and **slot 11:00 (which may gain multiple events/identity conflict)**, along with downstream time-window aggregates.
5. `MAX(event_ts_seen)` reflects only the highest timestamp seen; older events can arrive out-of-order and still belong to expected slots. Dropping them hides late recovery and creates false gaps.
6. A versioned calendar with timezone and `holiday/working-days`, planned maintenance approvals, and effective intervals; the expected grid generates only slots valid under that schedule.
7. Yes. A producer can emit a **signed empty manifest** attesting that a business window truly expects zero events; this requires source authority and must not be confused with an unmanifested source outage.
8. No. A stalled watermark/idle partition can leave windows unfinalized; report pending/unknown and check source+runner health instead of auto-passing.
9. Current state reflects backfilled/corrected data, while historical as-of preserves SLA breaches and what consumers saw at that time. Both forms of evidence support audit/RCA and are not mutually exclusive.

### 15.8. Exercise 8 — Metrics and Release Gates

Given the example policy:

```text
freshness_limit = 30 minutes
missing_due_slots_allowed = 0
late events trigger findings and alert (not silently removed)
source expected manifest and DQ evaluator must be ready
```

- **ORDERS:** `FRESH_EVENT_TIME` because event age is 20m, yet `FAIL_SOURCE_GAP` due to two missing due slots (one 30m gap); has `OBSERVED_LATE` for slot 11:15. **HOLD** if the gap rule is CRITICAL.
- **LEDGER:** `STALE_EVENT_TIME` due to age 35m>30m, `FAIL_SOURCE_GAP` due to missing slot 10:30, `OBSERVED_LATE` for slot 10:45, and **PENDING_NOT_DUE** for 11:45. **HOLD** if required controls are CRITICAL.

Because ORDERS's latest ingestion at 12:06 (4 minutes before as-of) is **a single observation** that does not prove slots 09:45/10:00 arrived, it is insufficient to open the gate.

If a valid manifest states **expected due=0**, coverage `0/0` is **NOT_APPLICABLE/EXPECTED_EMPTY**, neither dividing by zero nor defaulting to 100%. If the manifest is unavailable, emit **UNKNOWN_EXPECTED/NOT_EVALUATED**, and **HOLD** critical publications.

If the source has all 10/10 checkpoints yet the rule evaluator completed zero evaluations, **SOURCE_PRESENT** may hold while **RULE_NOT_EVALUATED** applies; never report PASS for dependent dimensions.

Alert deduplication can use `(source,tenant,gap_start,schedule_version,rule_id)`, updating the active incident as a gap grows and keeping `as_of` history. An ACK only means an operator saw the alert; it **never turns a missing finding into PASS**.

For a scoped exception, record **reason, affected source/tenant/slots, duration, decision/approver authority, fallback, consumer impact, evidence, and expiration**. Never alter historical data or bypass watchdogs.

### 15.9. Exercise 9 — SQL Performance and Snapshots

1. `DATE(ingested_at)` filters by warehouse arrival time. A previous business day's event arriving the next day disappears from the prior day's query even though its source event time belongs there, creating a false gap.
2. An expected grid across all tenants × years is huge, burning CPU/memory/I/O; restrict to **currently due windows/scopes, active schedules, and late lookback**, without dropping sources merely because observed events are absent.
3. Inspect `Index Cond`, `Filter`, partitions pruned, actual rows/loops, buffer reads/hits, execution/planning times, memory/spills, and connector network traffic; `EXPLAIN ANALYZE` executes the query, so budget its load appropriately.
4. `COUNT(DISTINCT event_id)` can collapse valid source revisions or miss payload conflicts and source/tenant scopes, so it is not a canonical source of truth. An identity/version/source-commit contract is required.
5. If a contiguous gap crosses two partition boundaries, each partition sees a smaller local gap length; taking `MAX(local_length)` misses the joined span and **underestimates total gap duration**. Emit prefix/suffix gap metadata and merge, or group global expected slots.
6. No. Expected and observed must come from **compatible snapshot/cutoff versions**. Reading mismatched snapshots creates false missing/late errors or hides failures under concurrent backfills.
7. `ingested_at` may be application-supplied or backfilled; a row committed after `as_of` can still have `ingested_at<=as_of`. Accurate historical as-of requires **MVCC/commit-time/event ledger/snapshot identity**.
8. No. Tenant-scoped evidence does not prove organization-wide quality; proper permissions and expected manifests for all tenants in scope are required. Never use an uncontrolled over-privileged service account.
9. A current-view upsert key may consist of `environment,source,tenant,schedule_version,slot_start,logical_event_contract_version`; history adds `run_id,as_of,source_snapshot,rule_version`. Record alert idempotency and event lineage.

### 15.10. Exercise 10 — Multi-Source Production Design

**(1) Schedule/manifest schema:**

```text
schedule_id,source_system,tenant_scope,dataset_id
effective_from,effective_to,schedule_version
slot_interval,window_start,window_end,time_zone_id
arrival_grace,event_freshness_sla,publication_sla
working_calendar_version,holiday_policy
approved_exclusions,maintenance_window_ref
expected_partition_manifest,expected_count_or_event_ids
source_snapshot_id,manifest_signed_at,owner
```

Daily batches and real-time streams need separate contracts; do not force a rigid 15-minute grid on every source. Approved maintenance has a scope/timebox and never retroactively edits past evaluated schedules.

**(2) Temporal/clock schema:** store `event_ts,source_commit_ts,received_at,ingested_at,processed_at,published_at,as_of,slot_start,slot_end,due_at`, origin timezone, and clock-skew policy. Normalize to UTC instants when comparing timestamps; never accept a future event as latest valid data.

**(3) SQL outline:**

```sql
WITH
expected AS (
  -- generate approved slots from schedule/manifest,
  -- including those with no received records
  SELECT source_name,tenant_id,slot_start,slot_end,due_at
  FROM approved_expected_slots
  WHERE snapshot_id=:manifest_snapshot
),
canonical AS (
  -- read raw receipts visible as-of and resolve
  -- event ID/version/payload conflicts BEFORE metrics
  SELECT source_name,tenant_id,slot_start,
         event_id,event_ts,first_ingested_at
  FROM verified_canonical_events
  WHERE snapshot_id=:source_snapshot
),
status AS (
  SELECT e.source_name,e.tenant_id,e.slot_start,
    CASE
      WHEN e.due_at>:as_of THEN 'PENDING_NOT_DUE'
      WHEN c.event_id IS NULL THEN 'MISSING_DUE'
      WHEN c.first_ingested_at>e.due_at
        THEN 'OBSERVED_LATE'
      ELSE 'OBSERVED_ON_TIME'
    END AS slot_state
  FROM expected AS e
  LEFT JOIN canonical AS c
    ON c.source_name=e.source_name
   AND c.tenant_id=e.tenant_id
   AND c.slot_start=e.slot_start
)
SELECT * FROM status;
```

This is an **outline over hypothetical contract tables**, not a standalone runnable query; Section 5 provides the self-contained `VALUES/generate_series` version. Production must handle sources with multiple logical events per slot via a grouping/bridge contract to prevent output multiplication.

**(4) Gap detection:** filter statuses for `MISSING_DUE`, group by source/tenant/schedule and expected-slot adjacency; use `LAG`/islands or a gap state machine. Across maintenance breaks, adjacency must follow **expected calendar order**, not merge across non-required periods by raw timestamp alone.

**(5) Four distinct metrics:** source presence = expected source IDs/partitions present; due-slot coverage = canonical due observed / expected due; delivery lateness = received after due; evaluation coverage = DQ evaluator execution/applicability outcomes across expected/observed. One healthy metric does not substitute for the other three.

**(6) Reference unavailability:** if `CUSTOMER_REFERENCE` is not yet final, referential/accuracy rules emit `NOT_EVALUATED_REFERENCE_UNAVAILABLE` and the pipeline performs HOLD/fallback per policy; do not turn unknown customers into confirmed invalid records or PASS arbitrarily. Independent source timeliness checks can still run if metadata is sufficient.

**(7) Late/CDC:** retain source event/version/offset/commit metadata and bitemporal results; the current timeline view can upsert/retract using a stable key. Preserve historical as-of findings; replay impacted slots/consumers whenever a revision alters business time or source payload.

**(8) Stop/rollback criteria:** **(a)** exact per-slot oracle mismatch or altered due/late/missing semantics; **(b)** dropped source/tenant/expected partitions/manifest coverage; **(c)** duplicate or future timestamps mistakenly counted as valid; **(d)** unexpected late backfill lost due to a filter; **(e)** critical data published while any required gate fails; **(f)** privacy/tenant leakage.

**(9) 20+ audit metadata fields:**

```text
evaluation_run_id,environment,source_name,tenant_id
dataset_id,rule_id,rule_version,schedule_version
expected_manifest_ref,source_snapshot_id,reference_snapshot_id
window_start,window_end_exclusive,slot_start,slot_end,due_at
as_of,evaluated_at,source_commit_cutoff,watermark
event_id,event_version,payload_digest
event_ts,received_at,first_ingested_at,processed_at
expected_slots_n,due_slots_n,pending_slots_n
observed_due_slots_n,missing_due_slots_n
on_time_n,late_n,verified_retry_n,identity_conflict_n
gap_start,gap_end_exclusive,gap_duration
event_age_seconds,ingestion_age_seconds,late_by_seconds
slot_state,evaluation_state,quality_decision
evidence_ref,incident_id,owner,policy_version
```

Never populate placeholder values for unavailable fields; use `NOT_AVAILABLE`/NULL with a reason and enforce access control.

**(10) Dashboard and runbook:** display ORDERS's `freshness_age=20m` alongside its **30m gap**, 10/12 coverage, two missing IDs/times, and latest canonical ingestion. Alert the source owner and ingestion team, inspect producer manifests/offsets/parsing/quarantine, backfill with auditing, reconcile published data, and monitor source recovery. Declare completion only when the expected timeline, DQ rule evaluations, and consumer impact are all verified.

## 16. Implementation Checklist and Summary

### 16.1. Pre-Run Checklist for Timeliness Queries

**A. Lock Source Context and Business Time**

1. **Correct source/tenant/dataset names:** never mix scopes that have different SLAs.
2. **Versioned schedule:** one checkpoint per slot, expected volume, or empty business manifest explicitly defined.
3. **Correct time zone:** use UTC instants for comparisons and the right zone ID/calendar for business schedules.
4. **Half-open windows:** `[window_start,window_end)` and explicit slot start/end.
5. **Per-source grace:** deadline `slot_end+grace`; never use a single global constant when sources have different contracts.
6. **Fixed as-of:** all SQL/Java uses a single cutoff and source snapshot.
7. **Independent manifest:** never derive expected source counts from the observed table.
8. **Holidays/maintenance verified:** approved excluded periods have scope, effective range, and evidence.
9. **Clock-skew/future-event policy:** never treat negative-age timestamps as falsely FRESH.
10. **Expected-empty vs. missing-manifest distinguished:** avoid “0 records so 100%”.

**B. Identity, Per-Slot Checks, and Freshness**

11. **Physical receipts vs. logical events:** retries verified via source/event/version/payload digest.
12. **Identity conflicts carry reason codes:** never pick one copy when payloads disagree.
13. **Correct canonical first arrival:** never let a later retry make the last-ingest metric look fresher.
14. **Valid event timestamp:** within the slot/source range or producer-verified mapping.
15. **Source visibility by commit snapshot:** `ingested_at<=as_of` alone is insufficient for historical replay.
16. **Expected grid includes missing slots:** use `generate_series`/manifest and `LEFT JOIN`.
17. **Exact due logic:** `due_at<=as_of`, distinguishing PENDING/OBSERVED/MISSING.
18. **Late still counts as observed:** record `OBSERVED_LATE` separately from `MISSING_DUE`.
19. **Freshness and ingestion age separated:** `MAX(event_ts)` does not replace `MAX(ingested_at)`.
20. **Missing evaluator yields NOT_EVALUATED:** never report PASS just because source data arrived.

**C. Accurate Counts and Gap Runs**

21. **Conservation 24=20+3+1** on the fixture; production has a broader taxonomy when quarantine/unknown apply.
22. **Due coverage uses the right denominator:** `20/23`, not `20/24` when a slot is pending.
23. **On-time shares separated:** `18/20` among observed vs. `18/23` among due.
24. **Gap grouping scoped by source/tenant:** never merge across source boundaries or non-expected schedules.
25. **Half-open gap start/end:** ORDERS `[09:45,10:15)`, LEDGER `[10:30,10:45)`.
26. **No dropped leading/trailing gaps:** the expected grid includes slots without observations.
27. **Never confuse planned exclusions with gaps:** calendar/schedule adjacency is versioned.
28. **Never merge missed deadlines with source absence:** a backfilled late event still leaves SLA breach history.
29. **Per-slot expected results:** verify source+slot+state, not just matching totals.
30. **Complete SLA set:** 30m freshness differs from 10m/20m delivery grace and publication deadlines.

**D. Performance, Monitoring, and Safety**

31. **SARGable time predicates:** filter source/snapshot/window at storage safely while keeping late lookback.
32. **Physical plan inspected:** check `EXPLAIN`, partition pruning, bytes/pages, and real performance.
33. **No false green from retries:** source heartbeats can look recent while event content is stale.
34. **Complete metric suite:** expected/due/pending/observed/missing/late/on-time/gap/freshness/evaluator.
35. **Risk-based quality gates:** critical missing/unknown source/unavailable reference enforce explicit HOLD.
36. **Idempotent alerts:** one 30m gap does not cause an alert storm every minute, while still logging revisions.
37. **Backfills never erase history:** current and as-of snapshots/evidence coexist.
38. **Accurate CDC revisions/retractions:** when an event changes slots, update both old and new expected slots and metrics.
39. **Tenant privacy protected:** logs/evidence/manifests/snapshots enforce ACLs and never leak raw PII.
40. **Thorough RCA/consumer reconciliation:** address data published during missing intervals with an owner and signed closure.

### 16.2. Golden Fixture Summary Table

| Question | Standard Answer |
|---|---|
| Evaluation timestamp? | **2026-12-09 12:10 UTC**. |
| Data window checked? | **09:00–12:00 UTC**, 15 minutes/slot. |
| Sources? | **ORDERS_API** grace 10m and **LEDGER_SYNC** grace 20m. |
| Expected slots? | **24** = 12 per source. |
| Due slots? | **23** = ORDERS 12 + LEDGER 11. |
| Pending slots? | **1** = LEDGER 11:45, due 12:20. |
| Observed canonical due slots? | **20** = 10 per source. |
| Missing due slots? | **3** = ORDERS 09:45, ORDERS 10:00, LEDGER 10:30. |
| On-time / late? | **18 on-time**, **2 late**. |
| Late beyond deadline? | ORDERS 11:15 **26m**, LEDGER 10:45 **40m**. |
| Physical receipts / logical events? | **22 / 20**, with 2 verified retries. |
| Overall due coverage? | **20/23 ≈ 86.96%**. |
| ORDERS latest event age? | **20m → FRESH** under 30m limit. |
| LEDGER latest event age? | **35m → STALE** under 30m limit. |
| ORDERS latest canonical ingestion age? | **4m**. |
| LEDGER canonical / raw ingestion age? | **10m / 6m** (raw retry 12:04). |
| ORDERS gap run? | **[09:45,10:15), 30m**. |
| LEDGER gap run? | **[10:30,10:45), 15m**. |
| Publishable under critical no-missing policy? | **No**, HOLD due to 3 missing due slots. |

### 16.3. Five Quick Self-Check Questions

**Question 1.** At 12:10, why is LEDGER 11:45 not MISSING even though no event has arrived?

**Answer:** LEDGER has a 20-minute grace period after `slot_end` 12:00, so `due_at=12:20>as_of 12:10`. Its state is **PENDING_NOT_DUE**. Only in a new evaluation from 12:20 onward, if still absent, can it become MISSING_DUE.

**Question 2.** Why does ORDERS have a latest event at 11:50 yet still trigger a 30-minute gap alert?

**Answer:** A 20-minute event age only proves a relatively recent event exists; it **does not** prove expected slots 09:45/10:00 were delivered. The gap is **[09:45,10:15)**, a separate control from freshness.

**Question 3.** LEDGER has original ingestion at 12:00 and a retry at 12:04; is it valid to use the raw max timestamp to measure event freshness?

**Answer:** **No.** Raw ingestion age of 6 minutes reflects delivery activity only. Canonical ingestion age is 10 minutes, and latest valid event age is 35 minutes ⇒ **STALE** under the 30-minute event freshness limit. Retries do not create a new event.

**Question 4.** If we count only events arriving before the deadline, the system reports 18 observed instead of 20. Is that valid coverage?

**Answer:** **No.** `observed_due_n` must include both late events, giving **20/23**. `on_time_n` is 18 and can be published as `18/20` or `18/23` depending on the question; never turn late arrivals into `missing_n`.

**Question 5.** After a backfill, a slot moves from MISSING in historical R1 to OBSERVED_LATE in current R2. May we delete R1?

**Answer:** **No.** R1 is the accurate evidence of state at the old `as_of`; R2 is the post-recovery state. Retain lineage, snapshots, actual `ingested_at`, and SLA breach history for auditing and consumer corrections.

### 16.4. Quick-Reference Formulas

\[
\begin{aligned}
\mathrm{due\_at}
  &=\mathrm{slot\_end}+\mathrm{source\_grace},\\
\mathrm{event\_age}
  &=\mathrm{as\_of}-\max(\mathrm{valid\ event\_ts}),\\
\mathrm{ingestion\_age}
  &=\mathrm{as\_of}-\max(\mathrm{canonical\ ingested\_at}),\\
\mathrm{due\_coverage}
  &=\frac{\mathrm{observed\_due}}
           {\mathrm{expected\_due}},\\
\mathrm{late\_by}
  &=\max(0,\mathrm{ingested\_at}-\mathrm{due\_at}),\\
\mathrm{gap\_duration}
  &=\mathrm{gap\_end\_exclusive}-\mathrm{gap\_start}.
\end{aligned}
\]

Zero denominators require **N/A/UNKNOWN per manifest**, never division by zero; `event_age` evaluators must reject invalid/future timestamps. These equations assume trustworthy snapshot canonical visibility and an accurate source schedule.

### 16.5. Summary

This lesson, **“Measuring Freshness and Detecting Time Gaps”**, demonstrates how to translate timeliness rules into **SQL with an expected time grid, source-specific deadlines, canonical identity, and a snapshot cutoff**. `MAX(event_ts)` measures data age, `MAX(ingested_at)` measures ingestion activity, and `LEFT JOIN expected→observed` surfaces **slots that should exist but never arrived**. `ROW_NUMBER/LAG` groups missing slots into **gap runs**, while `FILTER` keeps on-time, late, missing, and pending slots separate. Java 17 independently verifies **all 24 per-slot states** alongside freshness, lateness, and gap calculations against an independent oracle.

In the illustrative dataset at **12:10 UTC**, there are **24 expected slots**, **23 due**, **20 valid observations**, **3 missing**, **1 pending**, and **2 late messages**. **ORDERS_API is fresh by event time yet missing a 30-minute gap**; **LEDGER_SYNC is stale by event time even though raw receipts look recent**. This demonstrates that **freshness, coverage, delivery latency, and evaluation health are complementary contracts that cannot substitute for one another**.

**Key takeaway:** **A single recent record does not prove a continuous, complete data stream.** To enforce quality at scale, you must know **what the source expects, when it is due, which messages actually arrived, which were merely retried, which intervals are still PENDING, and which history must be preserved during backfills**. In **DATA_QUALITY**, combining **PostgreSQL, Java 17, source manifests, quality gates, monitoring, and audited replays** catches temporal data loss without turning `NOT_EVALUATED` into PASS or letting a fresh timestamp conceal critical gaps.
