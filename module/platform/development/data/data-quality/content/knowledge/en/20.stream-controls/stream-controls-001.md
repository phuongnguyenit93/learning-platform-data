# Characteristics of Data Quality Checks on Streaming Data

## Lesson Objectives

In the **DATA_QUALITY** module, data quality does not stop at checking the format of a single field. Data must be evaluated across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. These requirements are especially challenging for **streaming data** because the system processes records while the source **is still emitting events**, records may arrive **out of order, duplicated due to retries, late, modified/retracted**, and metrics at the current moment may be **provisional results**.

This lesson belongs to the **Stream Controls** chapter, covering the topic **“Characteristics of Data Quality Checks on Streaming Data”**. Learners will practice designing online checks instead of directly transplanting batch reconciliation into streams; distinguishing **event time**, **processing/ingestion time**, **watermark**, **window**, **state**, **late data**, and source–target controls with **lineage**.

Specific objectives:

1. Distinguish quality checks at the **per-event**, **per-window**, **stream-wide**, and **publication-state** levels.
2. Clearly define **event time, ingestion time, processing time**, watermark, allowed lateness, and result update rules.
3. Handle **duplicate delivery**, out-of-order events, too-late events, CDC correction/tombstone, and idempotency checks.
4. Compute metrics with the **correct denominator**; do not confuse raw delivery count with business event count or eligible event count.
5. Use PostgreSQL 14+ to simulate **12 source events, 2 retries, 2 five-minute windows, and 3 checkpoints**, classifying **9 ACCEPT + 3 QUARANTINE**.
6. Write Java 17 code to check **source completeness, row/value conservation, and quality gates** on window snapshots.
7. Design alerting, replay, observability, quality gates, and fault testing in a streaming system.

**Lesson Scope:** All timestamps, event counts, manifests, and revenue figures are **synthetic data for practice**, not data from a live production system.

---

## 1. How Do Streaming Checks Differ from Batch Checks?

**Batch controls** typically run on a dataset with clear boundaries: daily partitions, manifests, a source snapshot, and a cutoff time. **Streaming controls** must accept that **the event set continues to change** while checks are running.

| Aspect | Finalized Batch | Streaming Data |
| --- | --- | --- |
| Scope | A defined dataset/partition. | By event, window, source partition, checkpoint, and watermark. |
| Timing | Can reconcile after the source has completed. | Often observed in a **PROVISIONAL** state before window close. |
| Arrival order | Can sort the entire set before computing. | Must handle out-of-order arrival as events arrive. |
| Duplicates | Often visible after an ingestion batch. | Retries may arrive at any time; state/idempotency must be continuous. |
| Late data | Append partition / backfill. | May update already emitted results, go to side output, or quarantine. |
| Keys / identity | Full snapshot available for comparison. | State has an expiration time; keys may reappear after TTL. |
| Reference / lookup | Can use a finalized versioned reference snapshot. | Dimension/reference data may also update asynchronously. |
| Metrics | Usually computed after the dataset is finalized. | Must include **as_of, window state, and coverage evidence**. |
| Publish | Finalized after reconciliation. | May have **early results**, **final results**, and **corrections/retractions**. |
| Recovery | Rerun batch / backfill. | Restore checkpoint, replay offsets, prevent duplicate side effects. |

A service returning a successful SQL request or a consumer **committing an offset** does not prove that an event is valid or correctly written to every sink. A quality gate must have **data-level evidence**, not just job/infrastructure status.

### 1.1. Four Independent Checking Layers

**Layer A – Per-event:** schema, parsing, required fields, value domains, source identity, event time, monetary amounts, references.

**Layer B – Per-key/stateful:** duplicate event ID, newer/older versions, uniqueness, CDC sequence, referential relationships, payload conflicts.

**Layer C – Per-window:** counts, NULL rates, amount reconciliation, coverage, drift, late-event counts, window status.

**Layer D – Delivery/consumer:** whether a manifest or source-finalization exists, deadlines, source–sink reconciliation, versioned snapshots, whether consumers are permitted to use the data.

A Layer A conclusion such as “the event has `amount_vnd > 0`” **does not prove** that Layer C has received the full source dataset or that Layer D has published on time.

## 2. Three Types of Time That Must Not Be Equated

| Time | Question | Example |
| --- | --- | --- |
| **Event time** `event_at` | When did the event occur in business terms? | Transaction at 10:01:30. |
| **Ingestion time** `received_at` | When did the pipeline/sink receive this delivery? | The 10:01:30 event arrived at 10:09. |
| **Processing time** `processed_at` | When did the worker execute logic on the record? | Record evaluated at 10:09:02. |
| **Business date** | Which period/table should record the event? | Dec 09 in Vietnam timezone. |
| **Source committed time** | When did the producer/CDC commit the change? | Offset/LSN of the source transaction. |
| **As-of** | What did the system know at this point in time? | Quality snapshot at 10:10:30. |
| **Readiness deadline** | By when does the consumer need the result? | Report needed before 10:20. |

**Do not substitute `received_at` for `event_at` when computing business distributions over time.** An order placed at 10:01 might only reach the system at 10:09. If grouped by ingestion time, the order falls into the 10:05–10:10 window and distorts the purchase-time distribution.

Conversely, event time alone cannot be used to claim data was published on time; you must measure **ingestion/processing/publication times** and deadlines.

### 2.1. Latency Must Be Measured per Stage

\[
L_{\mathrm{ingest}}=\mathrm{received\_at}-\mathrm{event\_at},
\]

\[
L_{\mathrm{process}}=\mathrm{processed\_at}-\mathrm{received\_at},
\]

\[
L_{\mathrm{publish}}=\mathrm{published\_at}-\mathrm{processed\_at}.
\]

Latencies can be negative if source clocks are skewed or event time is a scheduled future date. When `event_at > received_at`, record **CLOCK_SKEW_OR_FUTURE_EVENT** rather than silently clamping latency to 0.

Reports typically track **p50/p95/p99**, the number of events exceeding deadlines, and the age of unprocessed events. Average latency metrics can mask a severely delayed subgroup.

## 3. Windows and Watermarks: Knowing When Results Are Considered Complete

### 3.1. Event-Time Windows

A **5-minute tumbling window** partitions time into non-overlapping intervals:

- `W1=[10:00,10:05)`.
- `W2=[10:05,10:10)`.

The `[start,end)` notation means **start inclusive, end exclusive**. An event at exactly 10:05:00 belongs to **W2**, not W1; comparison operators must be consistent across Java/SQL and all consumers.

Besides tumbling windows, there are also:

- **Sliding window:** one event may belong to multiple windows; `sum(count per window)` does not equal the number of unique events across the entire period if windows overlap.
- **Session window:** boundaries are determined by inactivity gaps per key; late events can **merge two earlier sessions**.
- **Global/keyed state:** used for uniqueness, sequence, ratio, and event-sequence rules that do not close on a fixed time boundary.

### 3.2. Watermark Is an Event-Time Progress Signal, Not a Manifest

A **watermark** is an event-time marker used by the system to assess stream progress. Under a window policy, a window `[start,end)` can be considered **eligible to close** when:

\[
\mathrm{watermark}\ge\mathrm{window\_end}
\]

if **additional allowed lateness equals 0** under the lesson’s policy.

A watermark **is not** a guarantee that every emitted event has arrived. Producers can emit inaccurate watermarks, partitions can go silent, or delivery failures can lose data. **Closing by watermark** and **completeness against a trusted manifest** are **two different conditions**.

Example:

- At 10:09, watermark is **10:04:30**. W1 ends at 10:05, so it is **not closed yet**.
- At 10:10:30, watermark is **10:08**. W1 is closed; W2 is not.
- At 10:16, watermark is **10:12**. Both W1 and W2 are closed.

### 3.3. When Is an Event Considered Too Late?

Under a **do-not-reopen-closed-window** rule, an event arriving when the watermark **has reached or passed window_end** is classified as **TOO_LATE**:

\[
\text{TOO\_LATE}
\iff
\mathrm{arrival\_watermark}\ge\mathrm{window\_end}.
\]

This is the **window-admission** rule for this fixture, **not** a universal rule across all frameworks. Many engines support **allowed lateness**, late firings, result updates, or retractions. In those cases, the final cutoff may be `window_end + allowed_lateness`, and the semantics must be documented.

**Do not confuse `event_at < watermark` with mandatory window closure.** An event with an event time earlier than the watermark can still be accepted if **its window has not closed yet**. For example, for W1 at 10:09 when the watermark is 10:04:30, an event at 10:01:30 can still be added to W1 because 10:05 has not yet been passed by the watermark.

### 3.4. Watermarks Must Be Evaluated per Partition

If there are multiple Kafka partitions or multiple upstream streams, each partition can progress at a different rate. For operations requiring complete data across partitions, **the aggregate watermark is typically governed by the slowest active source/partition**; an **idle partition detection** strategy must have clear timeouts/contracts and never silently drop a slow source as if it were complete.

A faulty or overly aggressive watermark can push large numbers of valid events into late side output. The quality of the **watermark policy** itself must be monitored and tested, not just the number of events passing through.

## 4. At-Least-Once, Exactly-Once, and the Duplicate Problem

A message broker or stream engine can provide different delivery guarantees:

| Mechanism | What It Guarantees Within Its Scope | What It Does **Not** Automatically Guarantee |
| --- | --- | --- |
| **At-most-once** | Processes at most once, accepting risk of loss. | Does not guarantee events will not be lost. |
| **At-least-once** | May redeliver when ACK is not received. | Does not guarantee downstream deduplication. |
| **Exactly-once processing** in engine | Controls state/transactions within supported mechanisms and boundaries. | Does not prove the source did not emit two business events, external non-transactional sinks are idempotent, or field values are valid. |
| **Idempotent sink** | Retries with the same key/version do not create additional business effects. | Does not detect missing source events without external evidence. |

**Exactly-once does not mean “correct data”**. A producer might emit two different event IDs for the same transaction; both are processed “exactly once” yet still create a business duplicate if the grain is not checked.

### 4.1. Identity Key and Dedupe Scope

In this lesson, an event is identified by **`(tenant_id, source_event_id)`**. Two deliveries with the same key and **the same payload** are treated as an **exact retry**; only one copy is counted toward canonical events.

Conversely:

- **Same event ID, different payload** → `CONFLICTING_RETRY`, requires HOLD/BLOCK.
- **Same business order ID, different CDC version** → may be a valid update.
- **Different event ID, same business order ID** → requires a separate business identity rule.
- **Same event ID but different tenant** → do not merge if the source namespace is scoped by tenant.
- **NULL event ID** → cannot collapse all NULLs into a single event.

Dedupe state has a **TTL**: if a duplicate arrives after the key has been evicted from state, the system may count it a second time. TTL selection must be based on **retry horizon, retention, lateness policy, and state cost**, not arbitrarily set to 5 minutes just because the window is 5 minutes.

### 4.2. Checkpoints and External Side Effects

After an engine checkpoint/transaction succeeds, an email, HTTP call, or write to another database sink may already have executed while the ACK was lost. Replay will execute again. Therefore:

- Sinks need an **idempotency key** or transactional/outbox pattern.
- Offset commits and state snapshots must be coordinated by design.
- Published data needs **versions** and upsert/retraction semantics.
- Metrics for **raw deliveries received** and **business effects applied** must be kept separate.
- Never claim end-to-end exactly-once if any sink is outside that guarantee protocol.

## 5. Immediate Quality Rules and Stateful Rules

### 5.1. Per-Event Validation

Checks commonly executed upon ingestion:

- Schema version, deserialization, data types, and field presence.
- `tenant_id`, `source_event_id`, event time, and timezone.
- Null/blank checks per contract; do not treat `0` or `false` as missing.
- `quantity > 0`, `unit_price >= 0` per business domain.
- Total `quantity × unit_price` versus `reported_amount` once taxes/discounts are understood.
- Valid currency/unit-of-measure/country codes.
- Reference keys scoped by **source, tenant, and effective time**.
- Valid PII handling, masking, and authorization.
- Clock skew, future event times, and age at ingestion.

Failed events should carry **reason codes** and go to an appropriate **quarantine/dead-letter path**, never silently disappearing from the stream or metrics.

### 5.2. Stateful Validation

Checks requiring retained state:

- Duplicate source event ID, event version, and payload hash.
- Valid domain sequence `ORDER_CREATED → PAID → REFUNDED`.
- Total payments not exceeding the original order in the same currency.
- Referential integrity against asynchronously arriving dimension sources.
- Missing/invalid rate over a window or rolling window.
- Volume drift, sudden drops, spikes, missing sequence numbers.
- Join cardinality and reference version.
- Counts of events dropped due to watermark or state expiration.

A stream–stream or stream–dimension `JOIN` may need to wait for data from another source. Do not immediately mark a foreign key as “non-existent” when the reference stream has not yet arrived if the contract permits a **grace period**; use `UNKNOWN_REFERENCE_WAITING` and transition to FAIL upon expiration.

### 5.3. Separating Unknown States from Confirmed Failures

| Status | Meaning | Example |
| --- | --- | --- |
| **PASS** | Evidence exists and rule is satisfied. | `quantity=2`, amount matches. |
| **FAIL** | Evidence proves a violation. | `customer_id=NULL` when required. |
| **UNKNOWN** | Insufficient evidence. | Catalog service has not responded yet. |
| **NOT_APPLICABLE** | Rule does not apply by domain. | Refund field on a non-refund event. |
| **TOO_LATE** | Event violates window admission rules. | Arrives after watermark closed the window. |
| **CONFLICT** | Same key/version with different payload. | Two retry copies cannot determine which is authoritative. |

These states **cannot be arbitrarily collapsed into a single boolean `valid`**. A `TOO_LATE` event may be valid in terms of amount and customer but cannot enter a **closed window result** if the sink does not support corrections.

## 6. Streaming Metrics and Unstable Denominators

### 6.1. Do Not Use Raw Deliveries as the Business Quality Denominator

\[
\text{retry\_rate}
=\frac{\text{extra exact raw deliveries}}
       {\text{all raw deliveries}},
\]

\[
\text{invalid\_event\_rate}
=\frac{\text{canonical events with field errors}}
       {\text{evaluated canonical events}},
\]

\[
\text{accepted\_rate}
=\frac{\text{accepted canonical events}}
       {\text{canonical observed events}}.
\]

These ratios **answer different questions**. In the final fixture:

- `raw_deliveries=14`, `distinct_source_events=12`, `exact_retries=2`.
- `accepted=9`, `quarantine=3` (2 field errors + 1 TOO_LATE).
- `retry_rate=2/14≈14.29%`.
- `accepted_rate=9/12=75.00%`.
- `quarantine_rate=3/12=25.00%`.

If measuring the **field-validation error rate** across all 12 source events, there are **two events** with missing customer/amount mismatch: `2/12≈16.67%`. The TOO_LATE event is not necessarily invalid in content; **lateness/rejection** must be tracked separately.

### 6.2. Provisional Denominator vs. Closed-Window Denominator

Before a window closes, `COUNT` and missing rates can change as late events arrive. A system should store:

- `window_start/end` and `event_time_timezone`.
- `as_of` and `watermark_at_as_of`.
- `observed_distinct_count`, and `expected_count` **only when a valid manifest exists**.
- `valid_count`, `quarantine_count`, `too_late_count`.
- `window_state = PROVISIONAL/CLOSED_BY_WATERMARK`.
- `manifest_state = NOT_FINAL/FINALIZED`.
- `publish_gate` and `policy_version`.

**A window closed by watermark does not prove completeness against a manifest.** Conversely, a manifest reporting complete source counts does not prove every record passes rules for publication.

### 6.3. Streaming Drift

Useful drift signals include:

- Events/minute by tenant/partition, compared against an equivalent hour/day baseline.
- Missing-field rate per window and across rolling windows.
- SLA-breach rate, event-time lag, and watermark lag.
- Too-late rate, duplicate rate, conflicting event ID rate.
- Distributions of amounts, status codes, countries, sources, and schema versions.
- Accepted/quarantine/held rates and backlog age.
- Minimum effective sample size before concluding drift.

A spike in 30 events does not necessarily carry the same significance as a spike in 300,000 events. Thresholds should account for **sample size, seasonality, composition shifts, and consumer risk**, rather than setting one fixed threshold for all windows.

## 7. PostgreSQL 14+ Practice: 12 Events, 2 Retries, 2 Windows

The following SQL **simulates a stream from an input log and checkpoints**; PostgreSQL does not automatically become a streaming engine by using views. The goal is to understand exact **control semantics** and verify every row without needing Kafka/Flink/Spark running.

**Timeframe:** Dec 09, 2026, Vietnam timezone (UTC+07), two windows:

- `W1=[2026-12-09 10:00:00+07, 10:05:00+07)`.
- `W2=[2026-12-09 10:05:00+07, 10:10:00+07)`.

**`as_of` Checkpoints:**

- **10:05:30:** neither window is closed.
- **10:10:30:** W1 is closed; W2 is not closed.
- **10:16:00:** both are closed; source manifests are finalized.

**Pre-configured Data:**

- E02 and E08 each have one retry with an identical payload.
- E05 has `event_at=10:01:30` but **arrives at 10:09**, before W1 closes.
- E12 belongs to W2, `event_at=10:08:30`, but arrives at **10:14**, after the watermark has closed W2.
- E04 is missing `customer_id`, and E10 has an amount calculation error.
- Besides the three problematic events, the other nine events are ACCEPT under the illustrative rules.

### 7.1. Independently Known Window Schedule

~~~sql
CREATE TEMP TABLE scheduled_windows (
    window_start timestamptz PRIMARY KEY
);

INSERT INTO scheduled_windows VALUES
    (TIMESTAMPTZ '2026-12-09 10:00:00+07'),
    (TIMESTAMPTZ '2026-12-09 10:05:00+07');

-- Source manifest is only allowed to be used after finalized_at.
CREATE TEMP TABLE source_window_manifests (
    window_start timestamptz PRIMARY KEY,
    expected_source_events bigint NOT NULL
        CHECK (expected_source_events >= 0),
    expected_reported_amount_vnd numeric(18,0) NOT NULL
        CHECK (expected_reported_amount_vnd >= 0),
    finalized_at timestamptz NOT NULL,
    manifest_version text NOT NULL,
    FOREIGN KEY (window_start)
        REFERENCES scheduled_windows(window_start)
);

INSERT INTO source_window_manifests VALUES
    (TIMESTAMPTZ '2026-12-09 10:00:00+07',
     6,1100000,TIMESTAMPTZ '2026-12-09 10:10:15+07',
     'source-v1'),
    (TIMESTAMPTZ '2026-12-09 10:05:00+07',
     6,1480000,TIMESTAMPTZ '2026-12-09 10:15:00+07',
     'source-v1');
~~~

**Important:** `scheduled_windows` is a **pre-known window schedule** containing no expected counts. `source_window_manifests` is **independent synthetic source evidence**; the `as_of` query below only reveals expected values **once the manifest is finalized**. Never derive expected event counts from the count of received events.

In production, manifests must include source snapshot/version, ownership, source offsets or checksums, and completeness confirmation per partition/tenant. A source without a manifest must still appear as `MISSING_MANIFEST`, never falling out of scope.

### 7.2. Watermark Advancing by Processing Time

~~~sql
CREATE TEMP TABLE watermark_progress (
    observed_at timestamptz PRIMARY KEY,
    watermark_at timestamptz NOT NULL
);

INSERT INTO watermark_progress VALUES
    (TIMESTAMPTZ '2026-12-09 09:59:00+07',
     TIMESTAMPTZ '2026-12-09 09:58:00+07'),
    (TIMESTAMPTZ '2026-12-09 10:08:30+07',
     TIMESTAMPTZ '2026-12-09 10:04:30+07'),
    (TIMESTAMPTZ '2026-12-09 10:10:00+07',
     TIMESTAMPTZ '2026-12-09 10:08:00+07'),
    (TIMESTAMPTZ '2026-12-09 10:13:00+07',
     TIMESTAMPTZ '2026-12-09 10:12:00+07');
~~~

This fixture uses a single **pre-aggregated logical watermark** for the whole stream. In real partitioned systems, you must monitor **per-partition watermarks, idle detection, monotonicity, and emitters**, rather than taking `MAX(watermark)` across partitions to conclude all have passed that mark.

E05 arrives at 10:09, when the arrival watermark is **10:04:30**, which is less than `W1.window_end=10:05`, so W1 still accepts E05. E12 arrives at 10:14, when the watermark is already **10:12:00**, greater than `W2.window_end=10:10`, so it is classified as **TOO_LATE** under the policy.

### 7.3. Generating Raw Deliveries

~~~sql
CREATE TEMP TABLE raw_stream_events (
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

INSERT INTO raw_stream_events (
    source_event_id, tenant_id, event_at, received_at,
    customer_id, quantity, unit_price_vnd,
    reported_amount_vnd
)
VALUES
    ('E01','A','2026-12-09 10:00:30+07','2026-12-09 10:00:40+07',
     'C01',1,100000,100000),
    ('E02','A','2026-12-09 10:01:10+07','2026-12-09 10:01:20+07',
     'C02',2,100000,200000),
    ('E03','B','2026-12-09 10:02:00+07','2026-12-09 10:02:10+07',
     'C03',1,150000,150000),
    ('E04','A','2026-12-09 10:03:00+07','2026-12-09 10:03:12+07',
     NULL,2,150000,300000),
    ('E05','B','2026-12-09 10:01:30+07','2026-12-09 10:09:00+07',
     'C05',1,250000,250000),
    ('E06','B','2026-12-09 10:04:30+07','2026-12-09 10:04:45+07',
     'C06',1,100000,100000),
    ('E07','A','2026-12-09 10:05:10+07','2026-12-09 10:05:20+07',
     'C07',2,200000,400000),
    ('E08','B','2026-12-09 10:06:00+07','2026-12-09 10:06:10+07',
     'C08',1,120000,120000),
    ('E09','A','2026-12-09 10:07:30+07','2026-12-09 10:07:40+07',
     'C09',1,200000,200000),
    ('E10','B','2026-12-09 10:08:00+07','2026-12-09 10:08:10+07',
     'C10',2,130000,280000),
    ('E11','A','2026-12-09 10:09:10+07','2026-12-09 10:09:20+07',
     'C11',3,100000,300000),
    ('E12','B','2026-12-09 10:08:30+07','2026-12-09 10:14:00+07',
     'C12',1,180000,180000);

-- Two redeliveries with the same event ID and payload.
INSERT INTO raw_stream_events (
    source_event_id, tenant_id, event_at, received_at,
    customer_id, quantity, unit_price_vnd,
    reported_amount_vnd
)
SELECT
    source_event_id, tenant_id, event_at,
    CASE source_event_id
        WHEN 'E02' THEN
            TIMESTAMPTZ '2026-12-09 10:01:40+07'
        ELSE
            TIMESTAMPTZ '2026-12-09 10:06:30+07'
    END,
    customer_id, quantity, unit_price_vnd,
    reported_amount_vnd
FROM raw_stream_events
WHERE source_event_id IN ('E02','E08');

SELECT
    COUNT(*) AS raw_deliveries,
    COUNT(DISTINCT (tenant_id,source_event_id))
        AS distinct_source_events,
    SUM(reported_amount_vnd) AS raw_deliveries_amount
FROM raw_stream_events;
~~~

Result: **14 raw deliveries**, **12 unique source events**, `raw_deliveries_amount=2,900,000 VND`. The raw total is inflated by retries of E02 (**200,000**) and E08 (**120,000**); 2,900,000 must not be treated as the business total of the 12 events.

### 7.4. Checking Duplicate Payloads Before Deduplication

~~~sql
CREATE TEMP VIEW delivery_integrity AS
SELECT
    tenant_id,
    source_event_id,
    COUNT(*) AS raw_copies,
    COUNT(DISTINCT ROW(
        event_at, customer_id, quantity,
        unit_price_vnd, reported_amount_vnd
    )) AS distinct_payloads
FROM raw_stream_events
GROUP BY tenant_id, source_event_id;

SELECT *
FROM delivery_integrity
WHERE raw_copies > 1
ORDER BY tenant_id, source_event_id;
~~~

The result shows **E02 and E08**, each with `raw_copies=2, distinct_payloads=1`. If `distinct_payloads>1`, **HOLD/BLOCK the entire key** until identity, source version, and authoritative payload are verified; do not arbitrarily pick the first or last copy and make the conflict disappear.

This fixture has no CDC updates and source event IDs are immutable; production must dedupe by **namespace, source transaction/version, event ID, and operation type**, not solely on `order_id`.

### 7.5. Canonical Event and Watermark at First Arrival

~~~sql
CREATE TEMP VIEW first_stream_events AS
WITH ranked AS (
    SELECT
        r.*,
        ROW_NUMBER() OVER (
            PARTITION BY r.tenant_id, r.source_event_id
            ORDER BY r.received_at, r.raw_delivery_id
        ) AS arrival_rank
    FROM raw_stream_events r
)
SELECT
    r.tenant_id,
    r.source_event_id,
    r.event_at,
    r.received_at AS first_received_at,
    r.customer_id,
    r.quantity,
    r.unit_price_vnd,
    r.reported_amount_vnd,
    DATE_BIN(
        INTERVAL '5 minutes',
        r.event_at,
        TIMESTAMPTZ '2026-12-09 10:00:00+07'
    ) AS window_start,
    (
        SELECT MAX(p.watermark_at)
        FROM watermark_progress p
        WHERE p.observed_at <= r.received_at
    ) AS watermark_at_first_arrival
FROM ranked r
WHERE r.arrival_rank = 1;
~~~

`DATE_BIN` requires PostgreSQL 14+. In production, **origin, timezone, window type, and allowed lateness** should be captured in a policy version; never compute local windows using the server’s system timezone and merge results across regions.

In this fixture, E05 is assigned to W1 based on **`event_at`**, even though `first_received_at=10:09`; E12 belongs to W2 even though it arrives at 10:14.

### 7.6. Classifying by Both Content and Window Timeliness

~~~sql
CREATE TEMP VIEW classified_stream_events AS
SELECT
    e.*,
    e.window_start + INTERVAL '5 minutes'
        AS window_end,
    CASE
        WHEN e.watermark_at_first_arrival IS NULL
            THEN 'UNKNOWN_WATERMARK'
        WHEN e.watermark_at_first_arrival
             >= e.window_start + INTERVAL '5 minutes'
            THEN 'TOO_LATE'
        WHEN NULLIF(BTRIM(e.customer_id), '') IS NULL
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
FROM first_stream_events e;
~~~

**Fixture Precedence Order:** **TOO_LATE** cases are routed to quarantine even if other fields are valid; E04 and E10 each have a single defect. Production should record **all findings** by `(source_event_id,rule_id,policy_version)`, not just one primary outcome. If an event arrives too late and is also missing a customer, **both reasons** must be captured for investigation and source quality tracking.

~~~sql
SELECT
    window_start,
    source_event_id,
    first_received_at,
    watermark_at_first_arrival,
    outcome,
    reported_amount_vnd
FROM classified_stream_events
ORDER BY window_start, source_event_id;

SELECT
    window_start,
    outcome,
    COUNT(*) AS unique_events,
    SUM(reported_amount_vnd) AS reported_amount_vnd
FROM classified_stream_events
GROUP BY window_start, outcome
ORDER BY window_start, outcome;
~~~

Results:

| Window | Outcome | Events | Source Reported Amount |
| --- | --- | ---: | ---: |
| W1 | ACCEPT: E01, E02, E03, E05, E06 | **5** | **800,000 VND** |
| W1 | MISSING_CUSTOMER: E04 | **1** | **300,000 VND** |
| W2 | ACCEPT: E07, E08, E09, E11 | **4** | **1,020,000 VND** |
| W2 | AMOUNT_MISMATCH: E10 | **1** | **280,000 VND** |
| W2 | TOO_LATE: E12 | **1** | **180,000 VND** |
| **Total** | ACCEPT | **9** | **1,820,000 VND** |
| **Total** | QUARANTINE | **3** | **760,000 VND** |

**Conservation:** `1,820,000 + 760,000 = 2,580,000 VND` across 12 unique events. This total is the **original reported amount**, and does not prove E10 has the correct amount.

### 7.7. Capturing Three Observation Points (As-Of Snapshots)

The view query starts from the **window schedule**, not from data that might not have arrived yet. `expected_source_events` is only revealed when the manifest is finalized at the evaluation checkpoint.

~~~sql
CREATE TEMP VIEW streaming_window_snapshots AS
WITH checkpoints(as_of) AS (
    VALUES
        (TIMESTAMPTZ '2026-12-09 10:05:30+07'),
        (TIMESTAMPTZ '2026-12-09 10:10:30+07'),
        (TIMESTAMPTZ '2026-12-09 10:16:00+07')
),
scope AS (
    SELECT
        c.as_of,
        w.window_start,
        w.window_start + INTERVAL '5 minutes' AS window_end,
        (
            SELECT MAX(p.watermark_at)
            FROM watermark_progress p
            WHERE p.observed_at <= c.as_of
        ) AS current_watermark,
        m.expected_source_events,
        m.expected_reported_amount_vnd,
        m.manifest_version
    FROM checkpoints c
    CROSS JOIN scheduled_windows w
    LEFT JOIN source_window_manifests m
      ON m.window_start = w.window_start
     AND m.finalized_at <= c.as_of
),
canonical_counts AS (
    SELECT
        s.as_of,
        s.window_start,
        COUNT(*) AS unique_events,
        COUNT(*) FILTER (WHERE e.outcome = 'ACCEPT')
            AS accepted_events,
        COUNT(*) FILTER (WHERE e.outcome <> 'ACCEPT')
            AS quarantined_events,
        COUNT(*) FILTER (WHERE e.outcome = 'TOO_LATE')
            AS too_late_events,
        COALESCE(SUM(e.reported_amount_vnd),0)
            AS canonical_amount,
        COALESCE(SUM(e.reported_amount_vnd)
            FILTER (WHERE e.outcome = 'ACCEPT'),0)
            AS accepted_amount,
        COALESCE(SUM(e.reported_amount_vnd)
            FILTER (WHERE e.outcome <> 'ACCEPT'),0)
            AS quarantined_amount
    FROM scope s
    JOIN classified_stream_events e
      ON e.window_start = s.window_start
     AND e.first_received_at <= s.as_of
    GROUP BY s.as_of, s.window_start
),
raw_counts AS (
    SELECT
        s.as_of,
        s.window_start,
        COUNT(*) AS raw_deliveries
    FROM scope s
    JOIN first_stream_events e
      ON e.window_start = s.window_start
    JOIN raw_stream_events r
      ON r.tenant_id = e.tenant_id
     AND r.source_event_id = e.source_event_id
     AND r.received_at <= s.as_of
    GROUP BY s.as_of, s.window_start
)
SELECT
    s.as_of, s.window_start, s.window_end,
    s.current_watermark,
    s.expected_source_events,
    s.expected_reported_amount_vnd,
    COALESCE(r.raw_deliveries,0) AS raw_deliveries,
    COALESCE(c.unique_events,0) AS unique_events,
    COALESCE(r.raw_deliveries,0)
        - COALESCE(c.unique_events,0)
        AS exact_retry_copies,
    COALESCE(c.accepted_events,0) AS accepted_events,
    COALESCE(c.quarantined_events,0) AS quarantined_events,
    COALESCE(c.too_late_events,0) AS too_late_events,
    COALESCE(c.canonical_amount,0) AS canonical_amount,
    COALESCE(c.accepted_amount,0) AS accepted_amount,
    COALESCE(c.quarantined_amount,0) AS quarantined_amount,
    CASE
        WHEN s.current_watermark IS NULL
            THEN 'UNKNOWN_WATERMARK'
        WHEN s.current_watermark >= s.window_end
            THEN 'CLOSED_BY_WATERMARK'
        ELSE 'PROVISIONAL'
    END AS window_state,
    CASE
        WHEN s.expected_source_events IS NULL
            THEN 'MANIFEST_NOT_FINAL'
        WHEN COALESCE(c.unique_events,0)
             < s.expected_source_events
            THEN 'UNDER_SOURCE_EXPECTED'
        WHEN COALESCE(c.unique_events,0)
             > s.expected_source_events
            THEN 'OVER_SOURCE_EXPECTED'
        WHEN COALESCE(c.canonical_amount,0)
             <> s.expected_reported_amount_vnd
            THEN 'SOURCE_AMOUNT_MISMATCH'
        ELSE 'SOURCE_RECONCILED'
    END AS source_state
FROM scope s
LEFT JOIN canonical_counts c
  ON c.as_of = s.as_of
 AND c.window_start = s.window_start
LEFT JOIN raw_counts r
  ON r.as_of = s.as_of
 AND r.window_start = s.window_start;
~~~

**Key Point:** an event not yet received at a future checkpoint **must not appear** in past results. The query filters `received_at <= as_of` and `first_received_at <= as_of`, and only uses manifests after `finalized_at`. The watermark applies to records at **the time they entered the stream**, without retroactively turning E05 into TOO_LATE because the watermark later increased.

### 7.8. Results Table for Three Checkpoints

~~~sql
SELECT
    as_of, window_start,
    raw_deliveries, unique_events,
    accepted_events, quarantined_events,
    too_late_events, canonical_amount,
    expected_source_events,
    window_state, source_state
FROM streaming_window_snapshots
ORDER BY as_of, window_start;
~~~

| As-of | Window | Raw | Unique | ACCEPT | Quarantine | Too late | Manifest expected | Window state |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 10:05:30 | W1 | **6** | **5** | **4** | **1** | 0 | N/A | PROVISIONAL |
| 10:05:30 | W2 | **1** | **1** | **1** | **0** | 0 | N/A | PROVISIONAL |
| 10:10:30 | W1 | **7** | **6** | **5** | **1** | 0 | **6** | CLOSED_BY_WATERMARK |
| 10:10:30 | W2 | **6** | **5** | **4** | **1** | 0 | N/A | PROVISIONAL |
| 10:16:00 | W1 | **7** | **6** | **5** | **1** | 0 | **6** | CLOSED_BY_WATERMARK |
| 10:16:00 | W2 | **7** | **6** | **4** | **2** | **1** | **6** | CLOSED_BY_WATERMARK |

Once manifests and all source events are present at the final checkpoint, both windows have status **SOURCE_RECONCILED**, yet **three quarantined events** remain. If the consumer requires 100% completeness and validity, **the full window cannot be published** solely because the source count equals the manifest.

### 7.9. Summary Totals Across the Three Checkpoints

~~~sql
SELECT
    as_of,
    SUM(raw_deliveries) AS total_raw,
    SUM(unique_events) AS total_unique,
    SUM(exact_retry_copies) AS total_retry,
    SUM(accepted_events) AS total_accepted,
    SUM(quarantined_events) AS total_quarantine,
    SUM(too_late_events) AS total_too_late,
    SUM(canonical_amount) AS canonical_amount,
    SUM(accepted_amount) AS accepted_amount,
    SUM(quarantined_amount) AS quarantine_amount,
    COUNT(*) FILTER (
        WHERE expected_source_events IS NULL
    ) AS windows_without_final_manifest
FROM streaming_window_snapshots
GROUP BY as_of
ORDER BY as_of;
~~~

| Checkpoint | Raw | Unique | Retry | ACCEPT | Quarantine | Canonical Amount | Unfinalized Manifests |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **10:05:30** | **7** | **6** | **1** | **5** | **1** | **1,250,000 VND** | 2 |
| **10:10:30** | **13** | **11** | **2** | **9** | **2** | **2,400,000 VND** | 1 |
| **10:16:00** | **14** | **12** | **2** | **9** | **3** | **2,580,000 VND** | 0 |

**Important Explanation:** accepted count **does not increase from 10:10:30 to 10:16** even though total unique increases 11 → 12 because the last-arriving event (E12) **exceeded the window closing boundary** and had to go to quarantine/late side output under the policy. Tracking **observed**, **accepted**, **too-late**, and **source expected** separately accurately describes stream quality.

## 8. Window Reconciliation: Three Different Conclusions

### 8.1. Source Reconciliation (Source Completeness)

At checkpoint **10:16**:

- W1 manifest expected **6**, observed distinct **6**.
- W2 manifest expected **6**, observed distinct **6**.
- Canonical reported amount total **2,580,000 VND**, matching the manifest sum **1,100,000 + 1,480,000**.

The source **matches event counts and reported totals** in the fixture. However, E04 is missing customer, E10 has an amount mismatch, and E12 is too late; **source completeness PASS is not source validity/accuracy PASS**.

If there are 6 event IDs but one event is substituted by an unintended ID, count and sum can still match. Production needs **set equality / source sequence / checksum or per-event evidence** when strict reconciliation is required, not just count/sum.

### 8.2. Post-Classification Conservation

\[
N_{\mathrm{unique}}=N_{\mathrm{accepted}}+
N_{\mathrm{quarantine}}
\]

and

\[
A_{\mathrm{canonical}}
=A_{\mathrm{accepted}}+A_{\mathrm{quarantine}}
\]

provided branches do not overlap keys, drop events, convert currencies, or alter amounts.

In the final fixture: **12 = 9 + 3** and **2,580,000 = 1,820,000 + 760,000 VND**.

**One event may have multiple findings**, yet should only be counted **once** in the quarantined event count. Summing rule violations may yield a number larger than the number of quarantined events.

### 8.3. Publication Gate (Consumer Readiness)

| Situation | Correct Assessment |
| --- | --- |
| W1 at 10:05:30 | **PROVISIONAL**; no finalized manifest yet, watermark not closed. |
| W1 at 10:10:30 | Source reconciled/closed; **HOLD_QUALITY** because E04 lacks customer. |
| W2 at 10:10:30 | Manifest not finalized, window not closed; **HOLD_WAITING**. |
| W2 at 10:16 | Source reconciled/closed; **HOLD_QUALITY** due to E10 and E12. |
| Consumer allows accepted subset only | Only release an **approved partial snapshot** with coverage metadata. |
| Consumer requires 100% valid events | **BLOCK/HOLD full publication** until data is corrected or an exception is approved. |

A stream alert should preserve **watermark/manifest/window evidence** alongside **quality findings**, preventing a `ready=true` flag from masking unproven data completeness.

## 9. State, TTL, Recovery, and Version Ordering

### 9.1. What Is State Needed For?

A streaming processor typically stores:

- Seen source event IDs and payload fingerprints.
- Latest source versions per business key.
- Window aggregates and event counts by status.
- Pending foreign-key joins, retry queues, and event IDs waiting for reference data.
- Watermark/offset/checkpoint metadata.
- Quarantine/retraction/correction ledger.
- Expiration timestamps of dedupe state.

**State must be scoped**: `(tenant_id,source_system,event_id)` differs from `(business_order_id,cdc_version)`. Never use a generic “order ID” key for every type of check.

### 9.2. TTL Cannot Be Chosen Arbitrarily

If the dedupe TTL is shorter than **the interval during which a producer can retry**, a late exact retry can turn into a “new” record after state expires. If the TTL is too long, state grows large, consuming memory/checkpoints and increasing restore latency.

Choosing TTL should be based on:

- Contracted max retry horizon.
- Allowed lateness / window retention.
- Source log retention and replay capability.
- Whether event IDs are ever reused.
- State management and checkpoint costs.
- Privacy / data erasure regulations.
- Sink idempotency requirements after checkpoint restore.

**A closed window does not mean enterprise-wide dedupe state can be immediately purged**; replays or corrections may still occur under another policy.

### 9.3. CDC and Mutable Data

A CDC stream may emit:

~~~text
offset=100  order=O17  operation=INSERT  version=1
offset=101  order=O17  operation=UPDATE  version=2
offset=102  order=O17  operation=DELETE  version=3
~~~

Do not collapse all three into “three orders” or dedupe the two newer records as duplicates. Retain **order, source version, operation, and tombstone**; validate ordering and determine current-state/snapshot appropriately for the use case.

If an update event arrives after a window has emitted results, options include:

1. **Update/upsert** the emitted result if the sink supports it.
2. **Retraction + replacement** if the aggregation permits adjustments.
3. **Corrected snapshot** with versioning, preserving prior history.
4. **Quarantine/manual repair** if policy disallows retroactive changes.

Never silently mutate an aggregate table actively used by consumers without a **correction policy and audit trail**.

## 10. Stateful JOINs and Data Duplication Risks

A stream–dimension join must specify:

- Does the reference key include full namespace/tenant/source?
- Is reference lookup time based on event effective time or processing time?
- Can multiple reference versions be simultaneously effective?
- Is cardinality required to be one-to-one, one-to-many, or optional match?
- If one stream arrives before the other, is it allowed to wait up to a grace period?
- When a reference record arrives late, how are prior outputs corrected?

### 10.1. Do Not Treat Records Dropped by INNER JOIN as Valid Checks

If 12 events arrive, 2 events fail to find a product, and an `INNER JOIN` produces only 10 rows, do not report “10 events processed successfully” and omit the other two from all metrics. Store **NO_REFERENCE/UNKNOWN_REFERENCE** in HOLD or quarantine along with root cause.

### 10.2. Fanout in Streaming Is Riskier Because It Triggers Side Effects

If one order matches two product descriptions (`vi`/`en` locales), a join can emit **two output rows** and two downstream sink messages. When downstream sums amounts, results can be **doubled** and cannot simply be repaired by `COUNT(DISTINCT order_id)` once side effects have fired.

Required checks:

- `matches_per_event` and cardinality policy.
- `fanout_ratio = output_rows / input_unique_events`.
- Accepted key uniqueness at the sink.
- Source/sink value totals at the same grain.
- Post-correction / post-replay reconciliation.
- Retraction/update history and idempotency.

**A join that increases output rows may be completely valid** if it reflects a valid business one-to-many relationship; in that case, explicitly document the new grain `(order_id,item_id)` and use appropriate aggregation formulas. Do not assume all fanout is an error.

## 11. Java 17+: Window Quality Gate with As-Of Evidence

The standalone Java snippet below **does not implement Kafka/Flink**; it takes **pre-computed window profiles with provenance**. Its purpose is to demonstrate why we must separate:

- **Pipeline conservation**: unique = accepted + quarantine, reported amount is fully accounted for.
- **Watermark/window state**: whether the window is closed or provisional.
- **Manifest evidence**: whether source expectations have been confirmed at the checkpoint.
- **Publication gate**: whether quarantined data exists when the consumer requires completeness.

Monetary amounts use `BigDecimal`; each window has **one independently finalized source manifest** per policy. When a manifest is missing, do not set expected equal to observed.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

public class StreamingWindowQualityGate {
    enum Gate {
        PASS_FULL,
        HOLD_WINDOW_OPEN,
        HOLD_MANIFEST,
        HOLD_SOURCE_GAP,
        HOLD_QUALITY,
        BLOCK_INVARIANT
    }

    record WindowProfile(
        String windowId,
        Instant windowEnd,
        Instant asOf,
        Instant watermark,
        Instant manifestFinalizedAt,
        Long expectedUniqueEvents,
        BigDecimal expectedReportedAmount,
        long rawDeliveries,
        long uniqueEvents,
        long acceptedEvents,
        long quarantinedEvents,
        long tooLateEvents,
        BigDecimal canonicalAmount,
        BigDecimal acceptedAmount,
        BigDecimal quarantinedAmount,
        long conflictingRetryKeys
    ) {}

    record Result(
        String windowId,
        Gate gate,
        String reason,
        boolean windowClosed,
        boolean manifestVisible,
        long uniqueEvents,
        long acceptedEvents,
        long quarantinedEvents
    ) {}

    static boolean equalAmount(
        BigDecimal a, BigDecimal b
    ) {
        return a != null && b != null && a.compareTo(b) == 0;
    }

    static Result evaluate(WindowProfile p) {
        if (p == null) {
            return new Result(
                "UNKNOWN", Gate.BLOCK_INVARIANT,
                "MISSING_WINDOW_PROFILE", false, false, 0, 0, 0
            );
        }

        boolean closed = p.watermark() != null
            && p.windowEnd() != null
            && !p.watermark().isBefore(p.windowEnd());
        boolean manifestVisible = p.manifestFinalizedAt() != null
            && p.asOf() != null
            && !p.manifestFinalizedAt().isAfter(p.asOf());

        if (p.windowId() == null || p.windowId().isBlank()
                || p.windowEnd() == null || p.asOf() == null
                || p.watermark() == null
                || p.rawDeliveries() < 0
                || p.uniqueEvents() < 0
                || p.acceptedEvents() < 0
                || p.quarantinedEvents() < 0
                || p.tooLateEvents() < 0
                || p.conflictingRetryKeys() < 0
                || p.rawDeliveries() < p.uniqueEvents()
                || p.uniqueEvents() !=
                    p.acceptedEvents() + p.quarantinedEvents()
                || p.tooLateEvents() > p.quarantinedEvents()
                || p.conflictingRetryKeys() > 0
                || p.canonicalAmount() == null
                || p.acceptedAmount() == null
                || p.quarantinedAmount() == null
                || !equalAmount(
                    p.canonicalAmount(),
                    p.acceptedAmount().add(p.quarantinedAmount())
                )) {
            return new Result(
                p.windowId(), Gate.BLOCK_INVARIANT,
                "CONFLICT_OR_NON_CONSERVATION",
                closed, manifestVisible,
                p.uniqueEvents(), p.acceptedEvents(),
                p.quarantinedEvents()
            );
        }

        if (!closed) {
            return new Result(
                p.windowId(), Gate.HOLD_WINDOW_OPEN,
                "WINDOW_PROVISIONAL",
                false, manifestVisible,
                p.uniqueEvents(), p.acceptedEvents(),
                p.quarantinedEvents()
            );
        }

        if (!manifestVisible || p.expectedUniqueEvents() == null
                || p.expectedReportedAmount() == null) {
            return new Result(
                p.windowId(), Gate.HOLD_MANIFEST,
                "SOURCE_MANIFEST_NOT_FINAL",
                true, false,
                p.uniqueEvents(), p.acceptedEvents(),
                p.quarantinedEvents()
            );
        }

        if (p.expectedUniqueEvents() < 0
                || p.uniqueEvents() > p.expectedUniqueEvents()) {
            return new Result(
                p.windowId(), Gate.BLOCK_INVARIANT,
                "SOURCE_EVENT_COUNT_EXCEEDS_OR_INVALID_EXPECTATION",
                true, true,
                p.uniqueEvents(), p.acceptedEvents(),
                p.quarantinedEvents()
            );
        }

        if (p.uniqueEvents() < p.expectedUniqueEvents()
                || !equalAmount(
                    p.canonicalAmount(), p.expectedReportedAmount()
                )) {
            return new Result(
                p.windowId(), Gate.HOLD_SOURCE_GAP,
                "SOURCE_COUNT_OR_AMOUNT_NOT_RECONCILED",
                true, true,
                p.uniqueEvents(), p.acceptedEvents(),
                p.quarantinedEvents()
            );
        }

        // Strict consumer contract: do not emit full window when errors remain.
        if (p.quarantinedEvents() > 0) {
            return new Result(
                p.windowId(), Gate.HOLD_QUALITY,
                "SOURCE_RECONCILED_BUT_QUARANTINE_REMAINS",
                true, true,
                p.uniqueEvents(), p.acceptedEvents(),
                p.quarantinedEvents()
            );
        }
        return new Result(
            p.windowId(), Gate.PASS_FULL,
            "FULL_WINDOW_QUALITY_GATE_PASSED",
            true, true,
            p.uniqueEvents(), p.acceptedEvents(),
            p.quarantinedEvents()
        );
    }

    static BigDecimal vnd(long value) {
        return BigDecimal.valueOf(value);
    }

    public static void main(String[] args) {
        Instant w1End = Instant.parse("2026-12-09T03:05:00Z");
        Instant w2End = Instant.parse("2026-12-09T03:10:00Z");
        Instant at1030 = Instant.parse("2026-12-09T03:10:30Z");
        Instant at1600 = Instant.parse("2026-12-09T03:16:00Z");
        Instant watermark1030 =
            Instant.parse("2026-12-09T03:08:00Z");
        Instant watermark1600 =
            Instant.parse("2026-12-09T03:12:00Z");
        Instant manifestW1 =
            Instant.parse("2026-12-09T03:10:15Z");
        Instant manifestW2 =
            Instant.parse("2026-12-09T03:15:00Z");

        List<WindowProfile> profiles = List.of(
            new WindowProfile(
                "W1-10:10:30", w1End, at1030, watermark1030,
                manifestW1, 6L, vnd(1100000),
                7, 6, 5, 1, 0,
                vnd(1100000), vnd(800000), vnd(300000), 0
            ),
            new WindowProfile(
                "W2-10:10:30", w2End, at1030, watermark1030,
                manifestW2, null, null,
                6, 5, 4, 1, 0,
                vnd(1300000), vnd(1020000), vnd(280000), 0
            ),
            new WindowProfile(
                "W1-10:16:00", w1End, at1600, watermark1600,
                manifestW1, 6L, vnd(1100000),
                7, 6, 5, 1, 0,
                vnd(1100000), vnd(800000), vnd(300000), 0
            ),
            new WindowProfile(
                "W2-10:16:00", w2End, at1600, watermark1600,
                manifestW2, 6L, vnd(1480000),
                7, 6, 4, 2, 1,
                vnd(1480000), vnd(1020000), vnd(460000), 0
            )
        );

        for (WindowProfile p : profiles) {
            System.out.println(evaluate(p));
        }
        // W1 10:10:30: HOLD_QUALITY
        // W2 10:10:30: HOLD_WINDOW_OPEN
        // W1 10:16:00: HOLD_QUALITY
        // W2 10:16:00: HOLD_QUALITY
    }
}
~~~

### 11.1. Boundaries of the Java Example

- Java **does not** verify event IDs, payload conflicts, source offsets, source signatures, or raw data lineage; input numbers must come from trusted profiling.
- `manifestVisible` relies on the passed-in finalization timestamp and **does not** verify that the manifest covers all mandatory partitions. Production requires separate manifest lookup/source evidence.
- `HOLD_SOURCE_GAP` does not pinpoint the exact missing event IDs; drill-down by source IDs/offsets and grain-matched manifest checks are required.
- `HOLD_WINDOW_OPEN` may appear even when all current source events have arrived; conditions are not yet met to declare the result final.
- `HOLD_QUALITY` holds the state due to the **strict consumer contract**; partial-publish policies may differ and require approval, coverage metadata, and exceptions.
- `reportedAmount` is the **source-reported** total and does not prove E10’s formula is correct.
- Consumer deadline breach is a separate **timeliness axis**; Java does not turn late-recovered results into on-time results.
- Real frameworks may have **late firing, retraction, changelog/upsert sinks, and event-time timers**; the fixture’s TOO_LATE handling is just one valid policy.

## 12. Source → Stream → Sink Reconciliation

A streaming pipeline should have **three layers of evidence**:

### 12.1. Did the Source Emit Everything Expected?

The source may provide:

- Manifests or source-finalized partitions/windows.
- Lists of event IDs, producer sequences, or CDC LSNs.
- Event counts and checksums by scope.
- Source offsets per partition and retention bounds.
- Source transaction IDs/versions or tombstone states.

Steadily advancing watermarks/offsets are only **progress signals**, not proof that every valid business event has been emitted and received. If a manifest only arrives after the source finalizes, report **UNKNOWN/PROVISIONAL** until then, never using yesterday’s count as today’s expectation.

### 12.2. Did the Processor Conserve Data?

Under a non-duplicating classification policy:

\[
N_{\mathrm{raw}}
=N_{\mathrm{unique}}+N_{\mathrm{exact\ retries}},
\]

\[
N_{\mathrm{unique}}
=N_{\mathrm{accepted}}+
N_{\mathrm{quarantined}}+
N_{\mathrm{held}}.
\]

If the engine permits **state updates/retractions**, equations must use **point-in-time state snapshots**, rather than summing every emitted message as new business events.

### 12.3. Did the Sink Receive the Right Results?

A current-state sink may require:

- At most one canonical copy per `(tenant,event_id,policy_version)`.
- Events do not have their amount/source version altered on retry.
- Accepted output contains no events failing critical rules.
- Quarantine records full reasons, payload references, and timestamps.
- Per-window aggregates by event time match event-level accepted output.
- Downstream receives properly versioned corrections/retractions.
- Published snapshots do not overlap across replays.

**A committed offset is not proof that a record was published accurately.** Sink idempotency checks, transactions, and reconciliation by business keys remain necessary.

## 13. Online Quality Gates and Publication Policies

### 13.1. Operational States That Should Be Distinguished

| State | Evidence | Action |
| --- | --- | --- |
| **PROVISIONAL** | Window not closed or source input not final. | Provisional metrics viewable, not used as final numbers. |
| **HOLD_MANIFEST** | No independent expectation / source not finalized. | Wait for source or escalate per SLA. |
| **HOLD_REFERENCE** | Lookup result unknown, within grace. | Pending state, bounded join retries. |
| **HOLD_QUALITY** | Source complete but failed/late events exist. | Quarantine and investigate, or approved partial publish. |
| **BLOCK_INTEGRITY** | Payload conflict, out-of-contract fanout, lost keys, amount non-conservation. | Halt publish, open incident. |
| **PASS_PARTIAL** | Consumer approves accepted subset only with metadata. | Versioned publish noting omissions and exceptions. |
| **PASS_FULL** | Source proved complete, window final, all critical rules pass. | Publish trusted snapshot. |
| **RECOVERED_LATE** | Recovered after deadline. | Record breach and corrected snapshot; do not erase history. |

Streaming only changes **when evidence becomes available**, never waiving completeness and correctness checks.

### 13.2. Control Flow

~~~mermaid
flowchart TD
    A["Producer / CDC / source offsets"] --> B["Raw intake + event identity"]
    B --> C{"Exact retry / payload conflict?"}
    C -->|Conflict| X["BLOCK + evidence"]
    C -->|Exact retry| D["Dedupe with bounded state"]
    C -->|New event| D
    D --> E["Event time + watermark at arrival"]
    E --> F{"Window still accepts event?"}
    F -->|No| Q["TOO_LATE side output / quarantine"]
    F -->|Yes| G["Validate fields + reference"]
    G -->|FAIL / UNKNOWN| Q
    G -->|PASS| H["Stateful window aggregation"]
    H --> I["Manifest, counts, amounts, offsets"]
    Q --> I
    I --> J{"Watermark + evidence + quality gate"}
    J -->|PASS_FULL| K["Versioned trusted publish"]
    J -->|PROVISIONAL/HOLD| L["Keep pending / diagnose"]
    J -->|BLOCK| M["Incident / stop publish"]
    L --> N["Late correction / replay / review"]
    M --> N
    N --> E
~~~

The path from quarantine to reconciliation **does not** mean defective data is counted into accepted revenue. It simply ensures provenance and raw values remain auditable.

## 14. Observability: What Must Be Monitored Continuously?

| Metric | Grain and Formula/Meaning | When to Pay Attention |
| --- | --- | --- |
| `raw_delivery_rate` | Raw messages/sec by partition | Spikes / retry storms. |
| `unique_event_rate` | Distinct source IDs/sec, by TTL/scope | Sudden drops or rising duplicates. |
| `retry_rate` | Exact retries / raw | Assess delivery churn. |
| `conflicting_event_id_count` | Same key/version, different payload | Critical. |
| `event_time_lag_p95` | Receive − event time | Business data delay. |
| `processing_lag_p95` | Process − receive | Backpressure / slow workers. |
| `watermark_lag` | Current processing clock − watermark | Slow or idle source/partition. |
| `window_finalization_lag` | Final publish − window_end | How long until consumers see final results. |
| `late_after_close_count` | Events arriving after window close | Needs side output / correction. |
| `accepted_event_count` | Canonical pass per window | Usable output volume. |
| `quarantine_event_count` | Canonical blocked/held per window | Must not vanish from audit. |
| `missing_customer_rate` | Missing / canonical eligible | Must exclude late/out-of-scope. |
| `amount_mismatch_count` | Monetary formula violations | Reconcile per currency. |
| `source_manifest_coverage` | Canonical / expected when manifest is final | Never infer from raw deliveries. |
| `state_size / state_TTL_evictions` | Dedupe/join state | Guard against lost dedupe after eviction. |
| `checkpoint_age / restore_duration` | State recovery health | Recoverability during failures. |
| `dead_letter_backlog_age` | Age of events awaiting resolution | Overdue quarantine items. |
| `sink_idempotency_conflicts` | Conflicting key/version overwrites | Data integrity. |
| `correction_retractions_count` | Number of corrected/retracted results | Consumer impact. |
| `schema_version_share` | Distribution of producer versions | Detect structural deployments. |

### 14.1. Which Ratios Should Not Be Computed on Tiny Samples?

For example, if a window only has 2 events and one lacks a customer → missing-rate is 50%. That is a valid observation for **two events**, but insufficient to declare systemic quality drift. Display **numerator/denominator and provisional status**, combined with minimum volume, equivalent hour/day baselines, and critical rule thresholds.

For mandatory identity fields, even **a single critical FAIL event** may require HOLD/BLOCK for that event; you do not wait for a minimum sample size to verify a concrete defect.

### 14.2. Alerts Should Combine Evidence

~~~text
DATA_QUALITY / STREAM_CONTROLS
dataset=orders_event_stream
source=demo_single_logical_stream
business_date=2026-12-09
as_of=2026-12-09T10:16:00+07:00
window=W2:[10:05,10:10)
watermark_at_as_of=2026-12-09T10:12:00+07:00
window_state=CLOSED_BY_WATERMARK
manifest_version=source-v1
manifest_expected_events=6
observed_unique_events=6
raw_deliveries=7
exact_retry_copies=1
accepted_events=4
quarantined_events=2
too_late_events=1
canonical_reported_amount_vnd=1480000
accepted_amount_vnd=1020000
quarantine_reported_amount_vnd=460000
source_state=SOURCE_RECONCILED
publish_gate=HOLD_QUALITY
reason=AMOUNT_MISMATCH_AND_TOO_LATE
next_action=investigate_E10_and_late_policy_for_E12
~~~

These are **synthetic figures**. Production metrics/logs must not contain customer names, phone numbers, or sensitive payloads; store protected references with proper access controls.

## 15. Incidents, Quarantine, and Responsible Replay

When a window fails a gate:

1. **Identify scope:** stream/tenant/partition, `event_at` range, checkpoint, watermark, policy version.
2. **Check the source:** manifest/sequence/offset, producer emission completeness, backlog, retries, source retention, and source snapshot.
3. **Check timing:** event time, receive/process time, clock skew, per-partition watermarks, and allowed lateness.
4. **Check identity:** exact duplicates, same ID different payload, source version, CDC updates/tombstones.
5. **Check field rules:** null/blank, validity, monetary checks, as-of reference, schema drift.
6. **Check branching:** do accepted/quarantine/hold conserve event keys and reported values?
7. **Check the sink:** idempotency, upsert/retraction, fanout, missing output, side effects.
8. **Quarantine with evidence:** reason codes, source reference, policy, timestamp, and owner; never lose events.
9. **Fix at the right place:** repair producer/mapping/reference, or backfill/correct per contract.
10. **Controlled replay:** pin source version, offset range, policy, idempotency; avoid re-executing already succeeded business actions.
11. **Post-fix reconciliation:** key set, counts, amounts per currency/tenant/window, event-level findings, and downstream.
12. **Publish correction:** new snapshot/version, explain differences, preserve what was known at earlier checkpoints.
13. **Measure recovery:** DLQ age, lag, timeliness breaches, count of cleared windows.
14. **Prevention:** test watermark policies, state TTL, backpressure, alert thresholds, and runbooks.

**Do not erase late traces after adding E12.** If production decides to replay E12 into W2 via a **late correction**, record this as a **corrected result** under a new version, never altering history to say it “arrived on time”.

### 15.1. Backpressure and Operational Resilience

When a producer emits 10,000 events/second while the processor handles 8,000:

- Queue lag grows, memory pressure rises, checkpoints slow down.
- Watermarks may lag; windows stay open longer, keeping metrics PROVISIONAL.
- Retry storms increase raw deliveries without increasing unique events.
- State TTL may expire before older data is reprocessed.
- Consumers receive results late even when event times are accurate.

**Do not fix this by advancing the watermark artificially** just to close windows without checking slow partitions: doing so can spike `TOO_LATE` and drop valid data from business results.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using processing time to group transactions when contract requires event time | Wrong windows and hourly totals. | Event-time windows with timezone/policy. |
| Treating watermark as source completeness | Closes despite missing events. | Independent manifest/source sequence + quality gate. |
| Assuming `event_at < watermark` is always too late | Drops events while window is still open. | Check `window_end` and allowed-lateness policy. |
| Deduping all events by business order ID | Deletes valid CDC updates. | Separate source event ID from business key/version. |
| Collapsing NULL event IDs into “unique” | Multiple ID-less events merge into one. | Quarantine unknown identity. |
| Dedupe TTL too short | Old retries become new events. | Size TTL to retry horizon and state recovery. |
| Trusting engine “exactly-once” blindly | External non-transactional sinks duplicate side effects. | End-to-end idempotency/outbox and reconciliation. |
| Computing NULL rate from accepted records | Missing records excluded, artificially clean rate. | Canonical eligible denominator. |
| Using raw count to calculate revenue | Retries inflate amounts. | Canonical event keys. |
| INNER JOIN dropping missing references | Events vanish from monitoring. | Left/lookup outcomes, HOLD/QUARANTINE. |
| One-to-many locale JOIN on orders | Fanout and double counting. | Cardinality policy and explicit grain selection. |
| Not storing as-of/window state | Reports cannot be reproduced. | Versioned snapshots, watermark, and manifest state. |
| Scoring unarrived data as PASS | Misses source gaps. | UNKNOWN/PROVISIONAL before finalization. |
| Auto-fixing bad amounts by multiplication | Masks business root causes. | Keep source value, reason, and owner. |
| Quarantine without replay/deadline | Defective data piles up forever. | DLQ ledger, SLA, escalation, and reprocessing. |
| Ignoring clock skew | Wrong latency and shifted windows. | Source-specific time sanity rules. |
| Treating count recovery as erasing SLA breach | Dishonest timeliness history. | Preserve recovered-late incident records. |
| One threshold for all tenants | False alarms or missed high-risk groups. | Segmentation, baselines, and rule versions. |

## 17. Practical Exercises

Use the tables `scheduled_windows`, `source_window_manifests`, `watermark_progress`, `raw_stream_events` and views `delivery_integrity`, `first_stream_events`, `classified_stream_events`, `streaming_window_snapshots`:

1. **Concepts:** explain the difference between quality checks on a finalized batch vs. an ongoing stream.
2. **Three times:** for E05, distinguish `event_at` and `received_at`; why would using ingestion time assign the wrong window?
3. **Window boundary:** does an event at exactly `10:05:00+07` belong to W1 or W2? Why?
4. **Watermark:** at 10:09 watermark 10:04:30, is E05 admitted to W1? Why is comparing `event_at` to watermark insufficient?
5. **Too late:** E12 has `window_end` 10:10, arriving at 10:14 with watermark 10:12. What is its classification?
6. **Raw/unique:** compute raw=14, distinct=12, retries=2; why is raw amount total 2,900,000 not canonical revenue?
7. **Dedupe conflict:** change the reported amount of an E02 retry while keeping the same event ID and version; why can’t you automatically pick the first copy?
8. **Manifest:** why must W2 expected be N/A at 10:10:30 even though the fixture configures eventual source expected=6?
9. **Early checkpoint:** at 10:05:30 how many raw, unique, accepted, and quarantined events exist? Can they be declared final?
10. **Intermediate checkpoint:** at 10:10:30 why is W1 closed while W2 is provisional?
11. **Final checkpoint:** verify that W1 6 unique and W2 6 unique both match source manifests.
12. **Field validation:** E04 lacks customer; why does it not enter accepted even though the amount matches?
13. **Accuracy/consistency:** E10 reports 280,000, qty×unit is 260,000; can you auto-correct it to 260,000?
14. **Separating timeliness:** if E12 is TOO_LATE, are its amount/customer fields necessarily wrong?
15. **Per-window reconciliation:** verify W1 ACCEPT 800,000 + quarantine 300,000 and W2 1,020,000 + 460,000.
16. **Global reconciliation:** prove 12 = 9 + 3 and 2,580,000 = 1,820,000 + 760,000.
17. **Denominators:** calculate retry rate, accepted rate, and field-invalid rate per their respective definitions.
18. **Window vs. source:** why are closed watermark and manifest count=expected still insufficient for PASS_FULL?
19. **Multi-partition:** if two partitions have watermarks 10:12 and 10:03, can you use max 10:12 to close every window joining the two sources?
20. **State TTL:** a producer can retry after 7 days; what happens if dedupe TTL is only 10 minutes?
21. **CDC:** describe how to handle INSERT v1 → UPDATE v2 → DELETE v3 for the same order without treating each record as a new order.
22. **Exactly once:** give an example where the engine is exactly-once yet an HTTP sink still sends duplicate notifications.
23. **Reference join:** when a dimension arrives late, how do you choose between HOLD/timeout and retraction?
24. **Side output:** propose fields to store when quarantining E12, E04, and E10 to support backfill without leaking PII.
25. **Java:** run `StreamingWindowQualityGate`, verify W1/W2 states at 10:10:30 and 10:16.
26. **Java fault test:** change `unique=6,accepted=5,quarantine=2`; why must it BLOCK?
27. **Java fault test:** W2 source manifest expected=7 while observed=6; what must the gate return?
28. **Streaming drift:** design alerts for latency p95, missing-rate, and too-late rate per tenant with sample-size conditions.
29. **Incident:** a deployment causes watermarks to advance too quickly and E12 gets dropped. Propose investigation, remediation, and correction publication steps.
30. **Backpressure:** distinguish watermark lag due to a slow partition from processing lag due to an overloaded consumer.
31. **Publication:** design a partial publish policy for W2 when the consumer accepts only the four passing events, including metadata and approval.
32. **Six quality dimensions:** give an example of a stream passing schema validity yet failing uniqueness, completeness, or timeliness.

### Quick-Check Answers

- **Two windows:** W1 `[10:00,10:05)`, W2 `[10:05,10:10)` by **event time**, not ingestion time.
- **E05:** `event_at` 10:01:30, received 10:09, arrival watermark 10:04:30 ⇒ W1 **not closed yet**, accepted if other rules pass.
- **E12:** `event_at` 10:08:30, received 10:14, arrival watermark 10:12 ⇒ W2 already closed ⇒ **TOO_LATE**.
- **Raw=14**, **unique=12**, **exact retries=2** (E02, E08); `raw_amount=2,900,000 VND` includes retry amounts.
- **W1:** 6 unique, **5 ACCEPT / 800,000**, **1 quarantine / 300,000**, source manifest 6 / 1,100,000.
- **W2:** 6 unique, **4 ACCEPT / 1,020,000**, **2 quarantine / 460,000**, source manifest 6 / 1,480,000.
- **Final stream total:** 12 unique, **9 ACCEPT / 1,820,000**, **3 quarantine / 760,000**, total reported amount **2,580,000 VND**.
- **10:05:30:** 7 raw / 6 unique / 5 accepted / 1 quarantine; both windows PROVISIONAL, no final manifest yet.
- **10:10:30:** 13 raw / 11 unique / 9 accepted / 2 quarantine; W1 CLOSED, W2 PROVISIONAL; W2 manifest not finalized.
- **10:16:** 14 raw / 12 unique / 9 accepted / 3 quarantine; source counts match manifests, **publish still HOLD_QUALITY** if consumer requires all valid events.
- **Watermark ≠ completeness proof**; source manifest/offset evidence and data reconciliation are required. **Exactly-once scope ≠ business uniqueness or correctness**.
- Any replay/correction after publication must carry **versioning, audit, and downstream impact policy**; never rewrite history to claim a late event was “on time”.

## Key Takeaways

**Quality checks on streaming data must handle both event content and uncertainty from ordering and arrival timing.** Distinguish **event time, ingestion/processing time, watermark, and as-of**; choose proper grains/keys for dedupe and state; check **provisional/closed windows, manifest finalization, source completeness, accepted/quarantine conservation, latency, and sink idempotency**. A closed window does not prove complete data, and complete arrivals do not prove validity or timeliness. Publish results only according to **policy, snapshots, and evidence-backed quality gates**, while maintaining replay/correction mechanisms and audit trails so streaming systems remain reliable across recoveries.
