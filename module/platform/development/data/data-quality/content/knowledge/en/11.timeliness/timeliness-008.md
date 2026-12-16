# Distinguishing Late-Arriving Data from Late-Occurring Events

## 1. Two Kinds of “Late” Have Different Causes and Remedies

A **DATA_QUALITY** system receives data from a partner expected to emit a “sales close” event at 10:00 daily. The contract allows the event to occur as late as **10:05**, and requires the pipeline to receive the data before **10:20**.

Two situations can happen:

- The close event **occurred at 10:03**, within the business deadline, yet data **arrived at the pipeline at 10:26**. That is **late-arriving data**; the cause may lie in message emission, network, queues, or ingestion.
- The close event **only occurred at 10:12**, late relative to the business schedule, yet was **sent and received at 10:14**, ahead of the 10:20 receipt deadline. That is a **late-occurring event/data**, not proof that the pipeline transported data slowly.

Both types of delay **can occur together**, yet they are not identical. Failing to separate them causes dashboards to blame “slow pipeline” when business operations ran late, or blame “late source activity” when ingestion queues were backed up.

In the **Timeliness** chapter, this lesson focuses on **business occurrence time** versus **pipeline movement time**. Timeliness is one of six quality dimensions in DATA_QUALITY alongside **completeness**, **validity**, **accuracy**, **consistency**, and **uniqueness**. A record can have all fields present and valid yet arrive too late for decisions; a record delivered in seconds can still contain an event that occurred too late for business SLAs.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish when an **event actually occurred**, when **the source recorded it**, when **the source emitted it**, and when **the pipeline ingested, processed, and published it**.
2. Write two independent rules for **event occurrence deadline** and **data arrival deadline**.
3. Distinguish **arrival deadline**, **transport latency**, **late capture**, **event-time window lateness**, and **published table freshness**.
4. Detect all four on-time/late combinations independently, including unarrived records and untrusted timestamps.
5. Use **PostgreSQL** and **Java 17** to compute latencies, classify root causes, and build metrics over expected sets.
6. Design watermarks, allowed lateness, quality gates, quarantines, replays, and alerts routed to the right owning team.

## 2. Six Timestamps to Keep Separate

An event record should carry as many semantically clear timestamps as possible:

| Timestamp | Illustrative Column Name | Meaning | Typical Owner |
|---|---|---|---|
| **Expected business mark** | `expected_at` | When the event was scheduled to occur. | Data owner / business process. |
| **Event occurrence time** | `event_at` | When the action actually occurred, on the business clock. | Source system / measuring device. |
| **Source creation time** | `source_created_at` | When the source persisted the record or transaction. | Source application / database. |
| **Source emission time** | `source_emitted_at` | When the record was pushed to an API, message broker, or CDC stream. | Source producer / connector. |
| **Pipeline ingestion time** | `ingested_at` | When the ingestion layer persisted the record. | Ingestion service. |
| **Publication time** | `published_at` | When data became ready for consumers in target tables/APIs. | Pipeline / serving system. |

You may also include `processed_at` to isolate processing time between ingestion and publication. **Never use one generic `updated_at` column for everything** if it blurs business time, source capture time, and ETL time.

### Event Lifecycle Diagram

```mermaid
flowchart LR
    A["Business schedule: expected_at"] --> B["Event occurred: event_at"]
    B --> C["Source recorded: source_created_at"]
    C --> D["Source emitted: source_emitted_at"]
    D --> E["Pipeline ingested: ingested_at"]
    E --> F["Processed: processed_at"]
    F --> G["Published: published_at"]
```

This is a **conceptual sequence**. If clocks are skewed, data is backfilled, or a source detects an event after it occurred, recorded timestamps may depart from this order. When anomalies appear, inspect clocks, timestamp precision, and source definitions—**never alter timestamps merely to force positive latency**.

### 2.1. “Late-Occurring” Has Two Close Yet Distinct Meanings

Across data teams, “late-occurring data” can mean two things:

1. **Business event occurred late:** `event_at > expected_occurrence_deadline`, e.g., sales close should finish before 10:05 but actually occurred at 10:12.
2. **Record created late at source:** `source_created_at - event_at` exceeds capture SLA, e.g., a transaction occurred at 10:02 yet the app wrote it to the database at 10:30.

In this lesson, **late-occurring event** refers to **meaning (1)**; meaning (2) is explicitly called **late capture / source-record creation**. Both timestamps are required to separate them. Seeing only `source_created_at` without a trustworthy `event_at` prevents concluding when the business action truly happened.

**Not every event has a scheduled occurrence.** A customer placing an order at 10:12 is not “occurring late” just because they did not order at 10:00. Evaluating meaning (1) requires a **scheduled expected event** and a **contracted occurrence deadline**: end-of-day close, trading session close, periodic report emission, event logging after a trigger, etc.

## 3. Expressing SLAs as Independent Rules

Suppose a sales-close feed `DAILY_CLOSE` has schedule `expected_at = 2026-12-10 10:00:00 UTC`. **Illustrative training thresholds**:

| Rule | Condition | Illustrative Limit | Question Answered |
|---|---|---|---|
| **Occurrence deadline** | `event_at <= expected_at + 5 minutes` | 10:05 | Did the business event occur on time? |
| **Arrival deadline** | `ingested_at <= expected_at + 20 minutes` | 10:20 | Did data arrive at the system on schedule? |
| **Source capture latency** | `source_created_at - event_at <= 5 minutes` | 5 minutes | Did the source persist the event promptly after occurrence? |
| **Transport latency** | `ingested_at - source_emitted_at <= 10 minutes` | 10 minutes | Was data delayed in transit/ingestion? |
| **Publication deadline** | `published_at <= expected_at + 35 minutes` | 10:35 | Did consumers receive data on time? |

These checks **do not replace one another**. An event occurring late may travel very fast, while an event occurring on time can stall in a message broker.

### 3.1. Formulas

\[
\text{Occurrence Lateness} =
\text{event\_at}-\text{expected\_occurrence\_deadline}
\]

\[
\text{Scheduled Arrival Lateness} =
\text{ingested\_at}-\text{expected\_arrival\_deadline}
\]

\[
\text{Source Capture Delay} =
\text{source\_created\_at}-\text{event\_at}
\]

\[
\text{Transport Delay} =
\text{ingested\_at}-\text{source\_emitted\_at}
\]

\[
\text{End-to-End Delay} =
\text{published\_at}-\text{event\_at}
\]

When reporting **SLA overrun duration**, `max(0, actual - deadline)` may be used; when diagnosing **clock skew**, retain negative values instead of clamping to 0 beforehand.

**Three common confusions:**

- `Arrival deadline` is anchored to the **expected schedule**, not `event_at`. It measures whether data arrived in time for **consumption**.
- `Transport delay` runs from **source emission** to **pipeline ingestion**. It measures one transit segment, not whether the business event happened on time.
- `End-to-end delay` runs from **event occurrence** to **consumer service**. A small E2E delay does not prove the event occurred on schedule unless compared against the business schedule.

### 3.2. Four Independent Combinations

When both `event_at` and `ingested_at` exist and deadlines are approved:

| Occurred On Time? | Arrived On Time? | Verdict | Investigation Direction |
|---|---|---|---|
| Yes | Yes | **ON_TIME_BOTH** | Normal monitoring; verify publication separately. |
| Yes | No | **ARRIVAL_LATE_ONLY** | Inspect emitter, queues, network, ingestion. |
| No | Yes | **OCCURRENCE_LATE_ONLY** | Investigate late business process; do not rush to blame ETL. |
| No | No | **BOTH_LATE** | Decompose business lag, source capture, transport, and publication. |

An event **without a scheduled occurrence time** can still measure transport latency, yet **cannot be placed into these four buckets** without a valid occurrence deadline. In that case, return `NOT_APPLICABLE` for the occurrence rule per contract rather than inferring from receipt time.

## 4. Sample Dataset: 6 Scheduled Feeds, 5 Arrived Records

Suppose six sources `F1`–`F6` must each emit a daily close event for 10/12/2026 scheduled at 10:00 UTC. Evaluation runs at **11:30 UTC**. Occurrence deadline is 10:05, arrival 10:20, publication 10:35. **Five records are observed**:

| Feed | `event_at` | `source_created_at` | `source_emitted_at` | `ingested_at` | `published_at` |
|---|---|---|---|---|---|
| `F1` | 10:02 | 10:02:30 | 10:03 | 10:04 | 10:05 |
| `F2` | 10:03 | 10:04 | 10:04 | 10:26 | 10:28 |
| `F3` | 10:12 | 10:12:30 | 10:13 | 10:14 | 10:16 |
| `F4` | 10:12 | 10:20 | 10:21 | 10:30 | 10:40 |
| `F5` | 10:04 | 10:04:30 | 10:05 | 10:10 | 11:05 |
| `F6` | **Missing** | — | — | — | — |

All times are on the same day in **UTC**, not offset-less local times. In production, store `timestamptz`/`Instant` and explicitly document the business schedule timezone.

### 4.1. Analyzing Each Feed

| Feed | Occurrence | Pipeline Arrival | Source Capture | Transport | Publication | Interpretation |
|---|---|---|---|---|---|---|
| `F1` | PASS | PASS | PASS | PASS | PASS | All deadlines met. |
| `F2` | PASS | **FAIL** | PASS | **FAIL** | PASS | Event occurred on time; stuck **22 minutes** in transit. |
| `F3` | **FAIL** | PASS | PASS | PASS | PASS | Business event ran late, yet transported quickly. |
| `F4` | **FAIL** | **FAIL** | **FAIL** | PASS | **FAIL** | Late occurrence, slow source capture, and late arrival; transport took only 9 minutes. |
| `F5` | PASS | PASS | PASS | PASS | **FAIL** | Arrived on time, yet processed/published late. |
| `F6` | NOT_EVALUATED | NOT_EVALUATED | NOT_EVALUATED | NOT_EVALUATED | NOT_EVALUATED | No record to check timestamps; **feed presence** rule must FAIL past deadline. |

Key takeaways:

- For `F2`: `ingested_at - emitted_at = 22 minutes`, exceeding the 10-minute SLA. A clear case of **late-arriving data**.
- For `F3`: `event_at = 10:12 > 10:05`; transport = 1 minute, arrival = 10:14 before 10:20. **Late at the business process, not late at ingestion** under the defined SLA.
- For `F4`: event occurred late, source took 8 minutes to capture, transport took 9 minutes; arrival 10:30 and publication 10:40 both missed deadlines. **Do not blame all 10 minutes of arrival lateness on the network**.
- For `F5`: arrival was on time, yet `published_at = 11:05` was 30 minutes past the 10:35 publication deadline. Checking only at the ingestion gateway is insufficient to guarantee report timeliness.
- For `F6`: **zero rows** to evaluate `event_at` or `ingested_at`. Absence must be caught via **expected manifest/schedule**, never reported as “0 late records.”

### 4.2. Computing Metrics Over the Expected Set

Six feeds expected, five observed; assume metadata and chronological order of the five feeds are valid:

- **Occurrence deadline miss rate among evaluated feeds:** `2/5 = 40%` (`F3`, `F4`).
- **Arrival deadline miss rate among evaluated feeds:** `2/5 = 40%` (`F2`, `F4`).
- **Both-late rate among evaluated feeds:** `1/5 = 20%` (`F4`).
- **Transport latency breach rate:** `1/5 = 20%` (`F2`).
- **Source capture SLA breach rate:** `1/5 = 20%` (`F4`).
- **Publication deadline miss rate:** `2/5 = 40%` (`F4`, `F5`).
- **Timeliness evaluation coverage:** `5/6 ≈ 83.33%` for rules requiring event timestamps.
- **Feed presence failure rate:** `1/6 ≈ 16.67%` (`F6`), already past deadline at evaluation time.

Never report `2/5` as “the whole system’s late-occurrence rate” while omitting `F6`; report **coverage and missing feeds** alongside. An empty batch might record **0 failed checks**, yet provides zero grounds to claim 100% quality.

## 5. Event Time and Processing Time in Streams

Beyond scheduled occurrence and receipt deadlines, streaming systems use two frames of reference:

- **Event time:** when the event actually occurred, e.g., `10:08`.
- **Processing/arrival time:** when the engine saw or processed the record, e.g., `10:25`.

Suppose an event-time window **`[10:00, 10:10)`** closes at **10:20** under allowed-lateness policy. An event with `event_at = 10:08` arriving at **10:25** belongs to the 10:00–10:10 window by business time, yet **arrives after the window closed**.

This is a **late-arriving event for an event-time window**. It differs from a **late-occurring event relative to a 10:05 schedule**: an event at 10:08 is also late under a sales-close schedule, whereas many unscheduled event types have no occurrence deadline yet can still arrive past their window close.

### 5.1. Watermarks and Allowed Lateness

A **watermark** is typically an event-time progress mark indicating the engine assumes older events **are no longer regularly expected**. Once the watermark crosses the window boundary and finalization criteria pass, the engine emits final results. **Allowed lateness** governs whether subsequent arrivals update the window or route elsewhere.

Distinguish carefully:

1. **Out-of-order events:** an older event arrives after a newer one, yet **the window is still open**; not necessarily “late” per policy.
2. **Post-cutoff late events:** a record whose event time belongs to an already-closed window; requires backfill/side output/retraction depending on engine.
3. **Late-occurring events:** an event that genuinely occurred past a business deadline; it may enter a **later** window normally.

**Never equate watermarks with “proven 100% source delivery.”** Watermarks rely on assumptions/heuristics, and streaming engines differ in close/reopen/retraction behavior. Where strict completeness is needed, combine manifests, expected keys, sequence numbers, and count reconciliations.

### 5.2. Two-Window Example

| Event | Event Time | Arrival Time | Event-Time Window | Assessment |
|---|---|---|---|---|
| `X` | 10:08 | 10:25 | `[10:00, 10:10)` | Arrived past 10:20 close: late arrival for first window. |
| `Y` | 10:12 | 10:14 | `[10:10, 10:20)` | Not late-arriving for second window; still late vs. 10:05 business close schedule. |
| `Z` | 10:06 | 10:09 | `[10:00, 10:10)` | Event occurred past 10:05 yet arrived before first window closed. |

Consequently, **stream late-arrival rate**, **occurrence-SLA breach rate**, and **scheduled-arrival miss rate** can diverge sharply. All three are useful once their formulas, populations, and watermark policies are explicitly documented.

## 6. PostgreSQL: Runnable Illustrative Data

The first query creates the six expectations and five observed records from Section 4. Because each feed has at most one record here, deduplication is not yet required. It illustrates computing the two flags **independently** rather than replacing business deadlines with `ingested_at - event_at`.

```sql
WITH expected(feed_id, expected_at) AS (
    VALUES
        ('F1', '2026-12-10 10:00+00'::timestamptz),
        ('F2', '2026-12-10 10:00+00'::timestamptz),
        ('F3', '2026-12-10 10:00+00'::timestamptz),
        ('F4', '2026-12-10 10:00+00'::timestamptz),
        ('F5', '2026-12-10 10:00+00'::timestamptz),
        ('F6', '2026-12-10 10:00+00'::timestamptz)
),
events(
    feed_id, event_at, source_created_at, source_emitted_at,
    ingested_at, published_at
) AS (
    VALUES
        ('F1', '2026-12-10 10:02+00'::timestamptz,
               '2026-12-10 10:02:30+00'::timestamptz,
               '2026-12-10 10:03+00'::timestamptz,
               '2026-12-10 10:04+00'::timestamptz,
               '2026-12-10 10:05+00'::timestamptz),
        ('F2', '2026-12-10 10:03+00'::timestamptz,
               '2026-12-10 10:04+00'::timestamptz,
               '2026-12-10 10:04+00'::timestamptz,
               '2026-12-10 10:26+00'::timestamptz,
               '2026-12-10 10:28+00'::timestamptz),
        ('F3', '2026-12-10 10:12+00'::timestamptz,
               '2026-12-10 10:12:30+00'::timestamptz,
               '2026-12-10 10:13+00'::timestamptz,
               '2026-12-10 10:14+00'::timestamptz,
               '2026-12-10 10:16+00'::timestamptz),
        ('F4', '2026-12-10 10:12+00'::timestamptz,
               '2026-12-10 10:20+00'::timestamptz,
               '2026-12-10 10:21+00'::timestamptz,
               '2026-12-10 10:30+00'::timestamptz,
               '2026-12-10 10:40+00'::timestamptz),
        ('F5', '2026-12-10 10:04+00'::timestamptz,
               '2026-12-10 10:04:30+00'::timestamptz,
               '2026-12-10 10:05+00'::timestamptz,
               '2026-12-10 10:10+00'::timestamptz,
               '2026-12-10 11:05+00'::timestamptz)
),
scored AS (
    SELECT
        e.feed_id,
        o.event_at,
        o.ingested_at,
        CASE
            WHEN o.feed_id IS NULL THEN 'NOT_EVALUATED'
            WHEN o.event_at <= e.expected_at + INTERVAL '5 minutes'
                THEN 'PASS'
            ELSE 'FAIL'
        END AS occurrence_status,
        CASE
            WHEN o.feed_id IS NULL THEN 'NOT_EVALUATED'
            WHEN o.ingested_at <= e.expected_at + INTERVAL '20 minutes'
                THEN 'PASS'
            ELSE 'FAIL'
        END AS arrival_status,
        CASE
            WHEN o.feed_id IS NULL THEN 'NOT_EVALUATED'
            WHEN o.published_at <= e.expected_at + INTERVAL '35 minutes'
                THEN 'PASS'
            ELSE 'FAIL'
        END AS publication_status,
        EXTRACT(EPOCH FROM (
            o.ingested_at - o.source_emitted_at
        )) / 60 AS transport_minutes
    FROM expected AS e
    LEFT JOIN events AS o USING (feed_id)
)
SELECT
    feed_id, occurrence_status, arrival_status,
    publication_status, transport_minutes,
    CASE
        WHEN occurrence_status = 'PASS'
         AND arrival_status = 'PASS'
            THEN 'ON_TIME_BOTH'
        WHEN occurrence_status = 'PASS'
         AND arrival_status = 'FAIL'
            THEN 'ARRIVAL_LATE_ONLY'
        WHEN occurrence_status = 'FAIL'
         AND arrival_status = 'PASS'
            THEN 'OCCURRENCE_LATE_ONLY'
        WHEN occurrence_status = 'FAIL'
         AND arrival_status = 'FAIL'
            THEN 'BOTH_LATE'
        ELSE 'NOT_EVALUATED'
    END AS lateness_class
FROM scored
ORDER BY feed_id;
```

**Expected results:** `F1 = ON_TIME_BOTH`, `F2 = ARRIVAL_LATE_ONLY`, `F3 = OCCURRENCE_LATE_ONLY`, `F4 = BOTH_LATE`, `F5 = ON_TIME_BOTH`, `F6 = NOT_EVALUATED`.

This `VALUES` query assumes **complete, valid, deduplicated, timezone-aligned timestamps** across the five observed feeds. On real raw data, **never copy this `CASE` verbatim without preflight checks**: if `event_at` is `NULL` on an existing row, `ELSE 'FAIL'` fails to separate missing input from genuine lateness. Use the production query with explicit state handling and time guards in the next section.

## 7. PostgreSQL: Safe Evaluation Against Manifests and Real Events

Suppose `dq_expected_feed_runs` specifies that each feed must emit **exactly one close event** per run. Each row has `run_id`, `feed_id`, `expected_at`. `dq_feed_events` holds `run_id`, `feed_id`, `event_id`, `event_at`, `source_created_at`, `source_emitted_at`, `ingested_at`, `published_at`, and `ingest_row_id` for lineage. All timestamps are `timestamptz`.

Keys:

- `dq_expected_feed_runs`: `UNIQUE(run_id, feed_id)`.
- `dq_feed_events`: multiple physical receipts may validly exist in raw, yet before reconciling run-level feeds you must resolve **one expected logical event**, handling retries and conflicts first.
- `dq_timeliness_results`: one final outcome per `(run_id, feed_id, rule_id, rule_version)`; retry attempts are persisted separately.

### 7.1. Detecting Feeds with Multiplied Events

```sql
SELECT
    run_id, feed_id,
    COUNT(*) AS raw_receipts,
    COUNT(DISTINCT event_id) AS distinct_event_ids
FROM dq_feed_events
WHERE run_id = :run_id
GROUP BY run_id, feed_id
HAVING COUNT(DISTINCT event_id) <> 1
    OR COUNT(*) FILTER (
        WHERE event_id IS NULL OR BTRIM(event_id) = ''
    ) > 0;
```

This query catches multiple event IDs or invalid IDs within the same feed/run. It is **not sufficient** to conclude multiple receipts of the same event ID are identical retries: compare **logical payloads**, check `ingest_row_id` uniqueness, and verify versions and sources before deduplicating. If an event ID was reused with different content, open a **DUPLICATE_EVENT_ID_CONFLICT** incident rather than picking `MAX(ingested_at)`.

### 7.2. Per-Feed Rule Results Without Dropping Absent Feeds

The query below assumes `dq_feed_events` is scoped to the run without guaranteeing uniqueness. It uses `COUNT` to ensure evaluation happens only when **one verified receipt** exists for the feed. If the pipeline already deduplicates upstream, substitute the clean logical-event table with a unique key.

```sql
WITH expected AS (
    SELECT run_id, feed_id, expected_at
    FROM dq_expected_feed_runs
    WHERE run_id = :run_id
),
observed AS (
    SELECT
        run_id, feed_id,
        COUNT(*) AS receipt_count,
        MAX(event_at) AS event_at,
        MAX(source_created_at) AS source_created_at,
        MAX(source_emitted_at) AS source_emitted_at,
        MAX(ingested_at) AS ingested_at,
        MAX(published_at) AS published_at
    FROM dq_feed_events
    WHERE run_id = :run_id
    GROUP BY run_id, feed_id
),
classified AS (
    SELECT
        e.run_id, e.feed_id, e.expected_at,
        o.receipt_count,
        o.event_at, o.source_created_at,
        o.source_emitted_at, o.ingested_at, o.published_at,
        CASE
            WHEN o.receipt_count IS NULL
                 AND CAST(:evaluated_at AS timestamptz)
                     > e.expected_at + INTERVAL '20 minutes'
                THEN 'FAIL'
            WHEN o.receipt_count IS NULL THEN 'NOT_EVALUATED'
            WHEN o.receipt_count <> 1 THEN 'NOT_EVALUATED'
            ELSE 'PASS'
        END AS feed_presence,
        CASE
            WHEN o.receipt_count IS DISTINCT FROM 1
                 OR o.event_at IS NULL THEN 'NOT_EVALUATED'
            WHEN o.event_at <= e.expected_at + INTERVAL '5 minutes'
                THEN 'PASS'
            ELSE 'FAIL'
        END AS occurrence_status,
        CASE
            WHEN o.receipt_count IS DISTINCT FROM 1
                 OR o.ingested_at IS NULL THEN 'NOT_EVALUATED'
            WHEN o.ingested_at <= e.expected_at + INTERVAL '20 minutes'
                THEN 'PASS'
            ELSE 'FAIL'
        END AS arrival_status,
        CASE
            WHEN o.receipt_count IS DISTINCT FROM 1
                 OR o.event_at IS NULL
                 OR o.source_created_at IS NULL
                 OR o.source_created_at < o.event_at
                THEN 'NOT_EVALUATED'
            WHEN o.source_created_at - o.event_at
                 <= INTERVAL '5 minutes' THEN 'PASS'
            ELSE 'FAIL'
        END AS capture_status,
        CASE
            WHEN o.receipt_count IS DISTINCT FROM 1
                 OR o.source_emitted_at IS NULL
                 OR o.ingested_at IS NULL
                 OR o.ingested_at < o.source_emitted_at
                THEN 'NOT_EVALUATED'
            WHEN o.ingested_at - o.source_emitted_at
                 <= INTERVAL '10 minutes' THEN 'PASS'
            ELSE 'FAIL'
        END AS transport_status,
        CASE
            WHEN o.receipt_count IS DISTINCT FROM 1 THEN 'NOT_EVALUATED'
            WHEN o.published_at IS NULL
                 AND CAST(:evaluated_at AS timestamptz)
                     > e.expected_at + INTERVAL '35 minutes'
                THEN 'FAIL'
            WHEN o.published_at IS NULL THEN 'NOT_EVALUATED'
            WHEN o.ingested_at IS NULL
                 OR o.published_at < o.ingested_at
                THEN 'NOT_EVALUATED'
            WHEN o.published_at <= e.expected_at + INTERVAL '35 minutes'
                THEN 'PASS'
            ELSE 'FAIL'
        END AS publication_status
    FROM expected AS e
    LEFT JOIN observed AS o
      ON o.run_id = e.run_id AND o.feed_id = e.feed_id
)
SELECT
    c.run_id, c.feed_id, c.expected_at,
    x.rule_id, x.outcome
FROM classified AS c
CROSS JOIN LATERAL (
    VALUES
        ('DQ-TIME-PRESENCE', c.feed_presence),
        ('DQ-TIME-OCCURRENCE', c.occurrence_status),
        ('DQ-TIME-ARRIVAL', c.arrival_status),
        ('DQ-TIME-CAPTURE', c.capture_status),
        ('DQ-TIME-TRANSPORT', c.transport_status),
        ('DQ-TIME-PUBLISH', c.publication_status)
) AS x(rule_id, outcome)
ORDER BY c.feed_id, x.rule_id;
```

### 7.3. Limitations That Must Be Disclosed

1. **`MAX(timestamp)` in `observed` is merely a technical single-row extractor.** When `receipt_count <> 1`, dependent rules must not return `PASS/FAIL`; resolve retries/conflicts first. Never treat `MAX` as representative across multiple records.
2. **`DQ-TIME-PRESENCE`** returns `FAIL` when a feed is missing past the **10:20 receipt deadline** in the example; prior to deadline it is `NOT_EVALUATED` because loss cannot yet be concluded. If the contract requires presence right at 10:00, adjust policy explicitly.
3. **`DQ-TIME-OCCURRENCE`** returns `NOT_EVALUATED` when `event_at` is missing; meanwhile, completeness rules must flag the missing source timestamp. Never infer occurrence time from `ingested_at`.
4. For **capture/transport**, reversed timestamps receive `NOT_EVALUATED` so untrusted latency is not computed. An independent **timestamp-order validity rule** should return `FAIL` and trigger clock/mapping investigation.
5. **Publication deadline:** if the feed arrived yet `published_at` is missing, return `NOT_EVALUATED` before deadline and `FAIL` (overdue publish) past deadline. If the feed never arrived at all, publication timeliness stays `NOT_EVALUATED` while presence carries the failure.
6. The query assumes each feed has **one** event of its type per run. Where feeds legitimately emit multiple events, key by `event_type/sequence` and expected-event grain instead of enforcing `COUNT(*) = 1`.
7. `:evaluated_at` must be **locked once per run**, never calling `now()` across reruns and expecting identical results. Example rules use **hard cutoffs**; arriving right on the deadline passes due to `<=`.

### 7.4. Isolating Delay Sources Instead of Viewing Only Total Minutes

Where complete timestamps exist, inspect segments individually:

```sql
SELECT
    feed_id,
    EXTRACT(EPOCH FROM (
        source_created_at - event_at
    )) AS capture_seconds,
    EXTRACT(EPOCH FROM (
        source_emitted_at - source_created_at
    )) AS source_queue_seconds,
    EXTRACT(EPOCH FROM (
        ingested_at - source_emitted_at
    )) AS transport_seconds,
    EXTRACT(EPOCH FROM (
        published_at - ingested_at
    )) AS serving_seconds
FROM dq_feed_events
WHERE run_id = :run_id
  AND event_at IS NOT NULL
  AND source_created_at IS NOT NULL
  AND source_emitted_at IS NOT NULL
  AND ingested_at IS NOT NULL
  AND published_at IS NOT NULL
  AND event_at <= source_created_at
  AND source_created_at <= source_emitted_at
  AND source_emitted_at <= ingested_at
  AND ingested_at <= published_at;
```

This query only **decomposes records with valid timelines**. Always report **counts excluded due to missing/reversed timestamps** before aggregating, because profiling only complete traces can bias latency distributions.

## 8. Java 17: Two Independent Rules and Timeline Checks

Java is commonly used in gateways, consumers, or post-ingestion evaluators. Use `Instant`/`Duration` to remain independent of host default timezones; use `BigDecimal` for money in other rules, and never store epoch milliseconds or delay minutes in `double`.

The example below outputs **one result per rule**, separating late-occurring events from late-arriving data. For simplicity, input is **one logical event with a verified ID**; deduplication and conflicts are handled at ingestion.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public final class TimelinessClassifier {
    enum Status { PASS, FAIL, NOT_EVALUATED }

    record Policy(
        Duration occurrenceGrace,
        Duration arrivalGrace,
        Duration captureSla,
        Duration transportSla,
        Duration publicationGrace
    ) {
        Policy {
            if (occurrenceGrace == null || arrivalGrace == null
                    || captureSla == null || transportSla == null
                    || publicationGrace == null
                    || occurrenceGrace.isNegative()
                    || arrivalGrace.isNegative()
                    || captureSla.isNegative()
                    || transportSla.isNegative()
                    || publicationGrace.isNegative()) {
                throw new IllegalArgumentException(
                    "All durations must be present and non-negative");
            }
        }
    }

    record Expected(
        String feedId, Instant expectedAt
    ) {}

    record Observed(
        String feedId, Instant eventAt,
        Instant sourceCreatedAt, Instant sourceEmittedAt,
        Instant ingestedAt, Instant publishedAt
    ) {}

    record Result(
        String feedId, String ruleId,
        Status status, String reasonCode
    ) {}

    private static Result outcome(
        String feed, String rule, Status status, String reason
    ) {
        return new Result(feed, rule, status, reason);
    }

    public static List<Result> evaluate(
        Expected expected,
        Observed observed,
        Policy policy,
        Instant evaluatedAt
    ) {
        Objects.requireNonNull(expected);
        Objects.requireNonNull(policy);
        Objects.requireNonNull(evaluatedAt);
        if (expected.expectedAt() == null
                || expected.feedId() == null) {
            throw new IllegalArgumentException(
                "Missing expected-feed schedule");
        }
        if (observed != null
                && !expected.feedId().equals(observed.feedId())) {
            throw new IllegalArgumentException(
                "Observed event belongs to another expected feed");
        }

        String feed = expected.feedId();
        Instant eventDeadline = expected.expectedAt()
            .plus(policy.occurrenceGrace());
        Instant arrivalDeadline = expected.expectedAt()
            .plus(policy.arrivalGrace());
        Instant publicationDeadline = expected.expectedAt()
            .plus(policy.publicationGrace());

        if (observed == null) {
            Status presence = evaluatedAt.isAfter(arrivalDeadline)
                ? Status.FAIL : Status.NOT_EVALUATED;
            String reason = presence == Status.FAIL
                ? "EXPECTED_FEED_MISSING" : "AWAITING_FEED";
            return List.of(
                outcome(feed, "PRESENCE", presence, reason),
                outcome(feed, "OCCURRENCE", Status.NOT_EVALUATED,
                    "NO_EVENT"),
                outcome(feed, "ARRIVAL", Status.NOT_EVALUATED,
                    "NO_EVENT"),
                outcome(feed, "CAPTURE", Status.NOT_EVALUATED,
                    "NO_EVENT"),
                outcome(feed, "TRANSPORT", Status.NOT_EVALUATED,
                    "NO_EVENT"),
                outcome(feed, "PUBLISH", Status.NOT_EVALUATED,
                    "NO_EVENT"));
        }

        Status occurrence = observed.eventAt() == null
            ? Status.NOT_EVALUATED
            : observed.eventAt().isAfter(eventDeadline)
                ? Status.FAIL : Status.PASS;

        Status arrival = observed.ingestedAt() == null
            ? Status.NOT_EVALUATED
            : observed.ingestedAt().isAfter(arrivalDeadline)
                ? Status.FAIL : Status.PASS;

        Status capture;
        if (observed.eventAt() == null
                || observed.sourceCreatedAt() == null
                || observed.sourceCreatedAt().isBefore(observed.eventAt())) {
            capture = Status.NOT_EVALUATED;
        } else {
            capture = Duration.between(
                observed.eventAt(), observed.sourceCreatedAt())
                .compareTo(policy.captureSla()) > 0
                ? Status.FAIL : Status.PASS;
        }

        Status transport;
        if (observed.sourceEmittedAt() == null
                || observed.ingestedAt() == null
                || observed.ingestedAt().isBefore(
                    observed.sourceEmittedAt())) {
            transport = Status.NOT_EVALUATED;
        } else {
            transport = Duration.between(
                observed.sourceEmittedAt(), observed.ingestedAt())
                .compareTo(policy.transportSla()) > 0
                ? Status.FAIL : Status.PASS;
        }

        Status publication;
        if (observed.publishedAt() == null) {
            publication = evaluatedAt.isAfter(publicationDeadline)
                ? Status.FAIL : Status.NOT_EVALUATED;
        } else if (observed.ingestedAt() == null
                || observed.publishedAt().isBefore(
                    observed.ingestedAt())) {
            publication = Status.NOT_EVALUATED;
        } else {
            publication = observed.publishedAt()
                .isAfter(publicationDeadline)
                ? Status.FAIL : Status.PASS;
        }

        return List.of(
            outcome(feed, "PRESENCE", Status.PASS, "EVENT_OBSERVED"),
            outcome(feed, "OCCURRENCE", occurrence,
                occurrence == Status.FAIL ? "BUSINESS_EVENT_LATE"
                    : occurrence == Status.PASS ? "OK" : "NO_EVENT_TIME"),
            outcome(feed, "ARRIVAL", arrival,
                arrival == Status.FAIL ? "ARRIVAL_DEADLINE_MISSED"
                    : arrival == Status.PASS ? "OK" : "NO_INGEST_TIME"),
            outcome(feed, "CAPTURE", capture,
                capture == Status.FAIL ? "SOURCE_CAPTURE_SLOW"
                    : capture == Status.PASS ? "OK"
                    : "INVALID_CAPTURE_TIMELINE"),
            outcome(feed, "TRANSPORT", transport,
                transport == Status.FAIL ? "TRANSPORT_SLOW"
                    : transport == Status.PASS ? "OK"
                    : "INVALID_TRANSPORT_TIMELINE"),
            outcome(feed, "PUBLISH", publication,
                publication == Status.FAIL ? "PUBLISH_DEADLINE_MISSED"
                    : publication == Status.PASS ? "OK"
                    : "AWAITING_OR_INVALID_PUBLISH_TIME")
        );
    }
}
```

### Example Java Invocation

```java
import java.time.Duration;
import java.time.Instant;

class Example {
    public static void main(String[] args) {
        var policy = new TimelinessClassifier.Policy(
            Duration.ofMinutes(5),
            Duration.ofMinutes(20),
            Duration.ofMinutes(5),
            Duration.ofMinutes(10),
            Duration.ofMinutes(35));
        var expected = new TimelinessClassifier.Expected(
            "F3", Instant.parse("2026-12-10T10:00:00Z"));
        var observed = new TimelinessClassifier.Observed(
            "F3",
            Instant.parse("2026-12-10T10:12:00Z"),
            Instant.parse("2026-12-10T10:12:30Z"),
            Instant.parse("2026-12-10T10:13:00Z"),
            Instant.parse("2026-12-10T10:14:00Z"),
            Instant.parse("2026-12-10T10:16:00Z"));

        var results = TimelinessClassifier.evaluate(
            expected, observed, policy,
            Instant.parse("2026-12-10T11:30:00Z"));
        results.forEach(System.out::println);
        // OCCURRENCE = FAIL; ARRIVAL = PASS; TRANSPORT = PASS.
    }
}
```

In production:

- Pin `Policy` together with `rule_version` for an entire run; do not re-read config mid-batch so half a batch uses new thresholds.
- Before Java evaluation, verify **event uniqueness/deduplication**, proper feed assignment, and event type. The example assumes these are already verified.
- For **negative timelines** such as `ingested_at < source_emitted_at`, never count negative latency as `PASS`; enforce a separate `DQ-TIME-TIMESTAMP-ORDER` rule that fails and triggers clock/mapping investigation.
- `observed == null` does not mean the event occurred late; there is no `event_at` evidence. Only `PRESENCE` turns `FAIL` past deadline when source expectation is confirmed.
- When rerunning `F6` on another day, failing to fix `evaluatedAt` changes presence status; to **reproduce**, persist both evaluation timestamp and source data.

## 9. Choosing Metrics with Exact Numerators and Denominators

A dashboard may display several timeliness metrics. Publish the **population** and handling of `NOT_APPLICABLE` / `NOT_EVALUATED`:

| Metric | Numerator | Denominator | Value |
|---|---|---|---|
| **Occurrence deadline miss rate** | Feeds with `event_at` after occurrence deadline | Feeds with trusted event time, **scheduled to occur** | Measures business slowness. |
| **Scheduled arrival miss rate** | Feeds with `ingested_at` after receipt deadline | Feeds evaluated for arrival | Measures late arrival vs. consumption deadline. |
| **Capture SLA breach rate** | `source_created_at - event_at` exceeds SLA | Feeds with valid timestamp pair | Measures slow source persistence. |
| **Transport SLA breach rate** | `ingested_at - source_emitted_at` exceeds SLA | Feeds with valid timestamp pair | Measures transit/ingestion lag. |
| **Publication SLA breach rate** | Feeds published late or unpublished past deadline | Feeds required to publish in period | Measures timeliness at consumption point. |
| **Timeliness evaluation coverage** | Feeds with `PASS` or `FAIL` for mandatory rule | Expected feeds eligible for rule | Shows what share of feeds yielded a verdict. |
| **Feed/batch presence rate** | Feeds/partitions received completely per policy | Scheduled/manifested feeds/partitions | Surfaces total absences. |
| **Event-time late-window rate** | Events arriving after window close policy | Expected events in window | Measures impact on finalized stream outputs. |

For a mandatory rule over population `R`:

\[
\mathrm{BreachRate}(\%) =
100 \times \frac{\#\mathrm{FAIL}}
{\#\mathrm{PASS}+\#\mathrm{FAIL}}
\]

\[
\mathrm{EvaluationCoverage}(\%) =
100 \times \frac{\#\mathrm{PASS}+\#\mathrm{FAIL}}
{\#\mathrm{ExpectedEligible}}
\]

**Never take a simple average of per-source percentages** when feed counts differ; sum numerators divided by summed denominators. When the denominator is 0, report `N/A` and inspect schedules/manifests instead of defaulting arbitrarily to 100% or 0%.

### 9.1. SQL Computing Rates and Coverage from Expected Checks

Assume `dq_expected_timeliness_checks` has one row per mandatory `(run_id, feed_id, rule_id)`; `dq_timeliness_results` holds one final outcome for the same key and `rule_version`.

```sql
WITH expected AS (
    SELECT feed_id, rule_id
    FROM dq_expected_timeliness_checks
    WHERE run_id = :run_id
),
results AS (
    SELECT feed_id, rule_id, outcome
    FROM dq_timeliness_results
    WHERE run_id = :run_id
      AND rule_version = :rule_version
),
joined AS (
    SELECT e.rule_id, e.feed_id, r.outcome
    FROM expected AS e
    LEFT JOIN results AS r
      ON r.feed_id = e.feed_id AND r.rule_id = e.rule_id
)
SELECT
    rule_id,
    COUNT(*) AS expected_checks,
    COUNT(*) FILTER (WHERE outcome = 'PASS') AS passed,
    COUNT(*) FILTER (WHERE outcome = 'FAIL') AS failed,
    COUNT(*) FILTER (
        WHERE outcome IS NULL OR outcome = 'NOT_EVALUATED'
    ) AS not_evaluated_or_missing,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE outcome = 'FAIL')
        / NULLIF(
            COUNT(*) FILTER (WHERE outcome IN ('PASS','FAIL')), 0
        ), 2
    ) AS breach_rate_evaluated_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE outcome IN ('PASS','FAIL')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS evaluation_coverage_pct
FROM joined
GROUP BY rule_id
ORDER BY rule_id;
```

**Preconditions before running:** both expected and results must have **unique keys at the stated grain**; if retries wrote multiple final rows, the JOIN inflates the denominator. Also run an anti-join to catch results for feeds/rules **outside** expected scope, plus an explicit policy for `NOT_APPLICABLE`.

**Report both counts and rates separately**: 1/1 late (100%) differs greatly from 1,000/1,000 late (100%). For quality alerting, combine **breach count**, rate, trend, and source criticality.

## 10. Check Timestamp Anomalies Before Attributing Root Causes

Latency formulas are only as reliable as timestamp provenance and semantic stability. Common issues:

| Anomaly | Possible Cause | Proper Handling |
|---|---|---|
| `event_at > ingested_at` | Source clock fast; different event-time meaning; future data. | Inspect offsets/clock skew and contract; never pass negative latency as meeting SLA. |
| `source_emitted_at > ingested_at` | Two machine clocks skewed or wrong stamping point. | Mark transport latency `NOT_EVALUATED` and timestamp-order rule `FAIL`. |
| Missing `event_at` | Source omitted business timestamp. | Completeness rule `FAIL`, occurrence timeliness `NOT_EVALUATED`. |
| `event_at` replaced by `ingested_at` | ETL erased business time. | Fix mapping/schema, retain raw; avoid concluding “always on time.” |
| Timestamp missing offset/timezone | Local time misread as UTC or shifted by DST. | Enforce source timezone contract and strict parsers. |
| Source time truncated to date | Insufficient precision for 5–10 minute SLAs. | Record `NOT_EVALUATED` or use compatible daily rule; never invent time of day. |
| Spike in `00:00:00` times | May be sentinel or date-only value. | Profile distribution; verify schema and source owner. |
| Backfilled records have fresh `ingested_at` | Technically late arrival, yet may be **intentional replay**. | Separate `ingestion_mode` and SLA evaluation mode without erasing traces. |

For local-time schedules, e.g., 10:00 Asia/Ho_Chi_Minh, convert the deadline into an **absolute instant** under the approved timezone before comparing. Never use a bare string `"10:00"` without date and timezone to evaluate SLAs across systems.

## 11. Watermarks, Late Data, and Result-Amendment Strategies

When events arrive after a window has been published, several operational strategies exist:

1. **Keep the window open within allowance:** increase allowed lateness to fit needs, though this may delay initial publication.
2. **Provisional publish then update:** support upserts/retractions/changelogs to recompute aggregates when late events arrive. Consumers must understand metrics may revise.
3. **Route late events to side output or quarantine:** retain event, reason, and timestamp; run batch backfill after approval.
4. **Partition backfill:** idempotently recompute affected periods and release a new version/snapshot without duplicating revenue or counts.
5. **Drop excessively late data outright:** only when explicitly permitted by contract, approved by owner, and logged with evidence; never drop silently.

An event occurring **after** its intended business period may belong to **another period**, or represent a process failure to “close period X before deadline.” Never automatically **overwrite `event_at` with `ingested_at`** to force everything into the current processing period, as that corrupts event-time reporting.

### 11.1. Reproduce vs. Re-Evaluate

**Reproduce:** reuse the exact raw snapshot, expected schedule, `evaluated_at`, cutoff, timestamp policy, watermark, allowed lateness, and rule version to recreate earlier findings.

**Re-evaluate:** incorporate late arrivals, verified timestamp fixes, or new policy; record a new run/version with before–after outcomes. For instance, `F6` had not arrived at 11:30 so presence was `FAIL`; the next day a backfill arrives with `event_at = 10:04` and actual next-day `ingested_at`. Upon re-evaluation:

- **The event actually occurred on time** per `event_at`.
- **The data arrived late** per `ingested_at`.
- **The original run** still accurately reflects that at 11:30 data was unavailable to consumers.

Never overwrite the old run and claim 10/12 had no incident.

## 12. Quality Gates and Root-Cause Routing

Record-level timeliness must combine with **presence verdicts** and dataset-level SLAs:

| Incident | Primary Owning Team (Illustrative) | Action |
|---|---|---|
| `BUSINESS_EVENT_LATE` | Business process operations team. | Investigate occurrence/close process and upstream dependencies. |
| `SOURCE_CAPTURE_SLOW` | Source app / DB team. | Check transactions, batch schedulers, write backlogs. |
| `TRANSPORT_SLOW` | Producer / broker / ingestion team. | Check queue lag, retries, network, and consumer offsets. |
| `ARRIVAL_DEADLINE_MISSED` | Source–ingestion coordination. | Decompose capture vs. transport; avoid guessing without timestamps. |
| `PUBLISH_DEADLINE_MISSED` | Transform / serving team. | Check processing, compute capacity, publish transactions, downstream freshness. |
| `EXPECTED_FEED_MISSING` | Source / manifest coordination. | Check schedules, partitions, unsent feeds, and overdue alerts. |
| `INVALID_TIMESTAMP_TIMELINE` | Schema/source and data platform teams. | Verify timezones, clock drift, mappings, stamping points. |
| `LATE_EVENT_AFTER_WINDOW_CLOSE` | Streaming team and metric owner. | Side output/retract/backfill per policy; record impacted periods. |

Production SLAs depend on criticality: financial data, alerting streams, or real-time decision tables may require **quality gates blocking publication**; less critical observability datasets may publish labeled **provisional/stale** with appropriate alerts.

Never enforce one universal threshold across every source. A `PARTNER` batch arriving every 30 minutes cannot be held to the `WEB` channel’s 5-minute SLA if contracts approve different cadences. Maintain a **parameterized rule catalog** keyed by `source, event_type, timezone, business_calendar, effective_from/to, rule_version`.

### 12.1. Minimum Audit Trail

For a timeliness failure, persist:

```text
run_id / batch_id / source_system / feed_id / event_id
rule_id / rule_version / schedule_version
expected_at / occurrence_deadline / arrival_deadline
event_at / source_created_at / source_emitted_at
ingested_at / processed_at / published_at / evaluated_at
watermark / allowed_lateness / snapshot_cutoff
outcome / reason_code / measured_seconds / sla_seconds
owner / raw_payload_reference / checked_at
```

Metadata can live in result and lineage tables with proper access control. If payloads contain PII or trade secrets, never attach raw records to public alert channels.

### 12.2. Useful Diagnostic Alert Patterns

- **Arrival breaches rise while occurrence stays passing**: suspect broker, network, or ingestion bottlenecks.
- **Occurrence breaches rise while arrival stays passing**: business process occurred slowly; pipeline is not necessarily broken.
- **Capture delay rises for one source**: source service is persisting records slowly after events occur.
- **Published freshness degrades despite fast ingestion**: bottleneck in transform, validation, materialization, or serving.
- **Watermark stalls while receipt count climbs**: likely re-ingesting old events or source stopped emitting newer event times.
- **`NOT_EVALUATED` rises while `FAIL` drops**: evaluation coverage degraded; not a quality improvement.
- **Zero rows from a source required to emit**: check manifests/schedules rather than extrapolating error rates from received rows.

## 13. Practice Exercises: Classifying Both Delay Types Correctly

Use the six-feed dataset from Section 4. Assume UTC timezone, one expected event per feed, no retries, and verified timestamps.

### Exercise 1 — Identifying Root Causes

1. Assign `ON_TIME_BOTH`, `ARRIVAL_LATE_ONLY`, `OCCURRENCE_LATE_ONLY`, `BOTH_LATE`, or `NOT_EVALUATED` to `F1`–`F6`.
2. Why is `F3` not called late-arriving under the 10:20 arrival deadline?
3. `F2` has `event_at = 10:03`, `source_emitted_at = 10:04`, `ingested_at = 10:26`. Compute transport latency and identify which team should investigate first.
4. `F4` arrived 10 minutes past the 10:20 deadline. Can you assert **all 10 minutes were transport delay**? Use source and ingestion timestamps to explain.
5. `F5` arrived at 10:10 yet published at 11:05. Which quality dimension is affected and which rule must `FAIL`?

### Exercise 2 — Formulas and Denominators

1. Compute occurrence breach rate, arrival breach rate, both-late rate, source capture breach rate, transport breach rate, and publication breach rate across the **five evaluated feeds**.
2. Compute feed presence failure rate and evaluation coverage across all six expected feeds.
3. If raw contains only `F1`, `F2`, and `F3` while the manifest expects six feeds, is `COUNT(*) FILTER (WHERE arrival_late) / COUNT(*)` sufficient?
4. If feed `F7` is marked “on-demand” with no `expected_at` or occurrence deadline, should the occurrence rule mark `NOT_APPLICABLE` or `FAIL`? On what condition does this depend?

### Exercise 3 — Event-Time Windows and Watermarks

A streaming engine uses window `[10:00, 10:10)` closing at 10:20.

1. Event `X` occurred at 10:08, arrived at 10:25: which window does it belong to, and is it a late arrival for that window?
2. Event `Y` occurred at 10:12, arrived at 10:14: why is it **not** late-arriving for window `[10:10, 10:20)`?
3. If the first window’s output already published to a report, give two options for handling `X` and their impact on consumers.
4. Why can watermarks not replace manifests or expected-event contracts to guarantee the source emitted completely?

### Exercise 4 — SQL/Java and Operations

1. Extending Section 7 SQL, add a rule verifying `event_at <= source_created_at <= source_emitted_at <= ingested_at <= published_at` across present timestamps, assigning clock errors a distinct reason.
2. Test `source_emitted_at > ingested_at`; explain why transport must be `NOT_EVALUATED` and timestamp-order `FAIL`, rather than passing negative transport latency.
3. Run Java `TimelinessClassifier` on `F3`; verify occurrence is `FAIL` while arrival/transport are `PASS`.
4. Suppose `F6` arrives the next day as a backfill with `event_at = 10:04`. Describe the reproduce result at Day 1 11:30 and the re-evaluate result post-backfill.
5. Propose a dashboard with three separate charts for occurrence breaches, arrival breaches, and publication breaches; specify denominator, rule version, source, and business period.

### Reference Answers

| Feed | Delay Class | Reason |
|---|---|---|
| `F1` | `ON_TIME_BOTH` | Occurred 10:02 and arrived 10:04. |
| `F2` | `ARRIVAL_LATE_ONLY` | Occurred 10:03 on time, arrived 10:26 past 10:20; transport 22 minutes. |
| `F3` | `OCCURRENCE_LATE_ONLY` | Occurred 10:12 past 10:05, arrived 10:14 before 10:20. |
| `F4` | `BOTH_LATE` | Occurred 10:12, arrived 10:30; capture 8 min, transport 9 min. |
| `F5` | `ON_TIME_BOTH` | Occurred 10:04, arrived 10:10; published late at 11:05. |
| `F6` | `NOT_EVALUATED` | No event yet; presence past deadline is `FAIL`. |

Across the five feeds with data:

- Occurrence breach `= 2/5 = 40%`.
- Arrival breach `= 2/5 = 40%`.
- Both late `= 1/5 = 20%`.
- Capture breach `= 1/5 = 20%`.
- Transport breach `= 1/5 = 20%`.
- Publication breach `= 2/5 = 40%`.

Across all six expected feeds:

- Presence failure `= 1/6 ≈ 16.67%`.
- Timeliness evaluation coverage `= 5/6 ≈ 83.33%`.

For `X`, event time 10:08 belongs to `[10:00, 10:10)`; arrival at 10:25 past the 10:20 close requires amending results or routing to a late-event branch per policy. `Y` belongs to `[10:10, 10:20)` and arrived promptly; occurring after the **10:05 business deadline** does not make it late-arriving in the second window.

If `F6` is backfilled the next day, the 11:30 run retains accurate proof that the feed **was absent**; the new evaluation can confirm `event_at = 10:04` met the occurrence deadline while actual `ingested_at` missed the arrival deadline. Never overwrite old history without run/version separation.

## 14. Checklist for Adding Timeliness Rules to DATA_QUALITY

1. **Identify expected events:** is there a real schedule or trigger? Never label every on-demand event “late-occurring.”
2. **Store well-sourced timestamps:** `event_at`, `source_created_at`, `source_emitted_at`, `ingested_at`, `processed_at`, `published_at`, and `expected_at`.
3. **Separate SLAs:** occurrence, source capture, transport, scheduled arrival, publication, and late-window policy.
4. **Lock timezones and precision:** offset-aware ISO timestamps/`timestamptz`/`Instant`; never fill missing source time with receipt time.
5. **Validate timestamps before computing lag:** missing, out-of-order, future times, clock skew, and insufficient precision.
6. **Maintain independent populations:** manifests, expected feeds/partitions, event IDs, uniqueness, and batch presence.
7. **Separate outcomes:** `PASS`, `FAIL`, `NOT_APPLICABLE`, `NOT_EVALUATED`; store reasons and never count unevaluated items as passing.
8. **Use exact denominators:** SLA miss rates over checked sets, coverage over expected sets, breach counts, and per-hop latencies.
9. **Enforce watermark policies:** distinguish out-of-order from post-window late arrivals; pick approved retraction, backfill, quarantine, or drop.
10. **Ensure reproducibility:** lock `evaluated_at`, snapshots, rule/schedule versions, cutoffs, watermarks, thresholds, and replay histories.
11. **Assign proper ownership:** business handles occurrence-late, source handles capture-late, ingestion handles transport-late, serving handles publish-late.
12. **Monitor end-to-end:** alert by source, shift, and business period; integrate completeness, validity, consistency, uniqueness, and accuracy across relevant steps.

**Takeaway:** A **late-arriving** record is one that **does not arrive by its scheduled deadline**; a **late-occurring** event is a business activity that **did not happen by its scheduled deadline**, provided a schedule/trigger genuinely exists. Source capture, source emission, pipeline ingestion, and publication introduce additional independent delays. By defining every mark cleanly, measuring proper denominators, and handling late data via governed SQL/Java, DATA_QUALITY reveals **what is late, where it slowed down, who owns it, and which outputs are affected**.
