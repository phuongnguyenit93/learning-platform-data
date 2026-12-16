# Distinguishing Event Time, Ingestion Time, and Processing Time

## Learning Objectives

In the **Timeliness** chapter of the **DATA_QUALITY** module, a record does not merely raise the question “has the data arrived yet?” but also three temporal questions: **when did the event actually occur, when did the system receive it, and when did the pipeline finish processing it?** If these timestamps are mixed up, a late-arriving order may be attributed to the wrong day; a slow-processing pipeline may be mistaken for a slow network; or an event with an inaccurate clock may still be reported as “on time.”

This lesson helps learners evaluate data quality across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, with a focus on timestamp design, latency measurement, and pipeline monitoring. The examples combine **data profiling**, DQ rules and metrics, error record handling, **PostgreSQL**, and **Java 17**.

After this lesson, learners will be able to:

1. Distinguish **event time**, **receive/ingestion time**, and **processing time**, while recognizing secondary timestamps such as source emission time, publication time, and evaluation time.
2. Compute **source → receive latency**, **receive → process latency**, and **end-to-end latency**, accurately identifying which component is causing a slowdown.
3. Define the **SLA, grain, expected record set, numerator, denominator, PASS/FAIL/UNKNOWN**, and boundary operators for each measurement.
4. Detect **NULL timestamps, late-arriving events, clock skew, out-of-order events, retries**, and incomplete pipeline runs.
5. Write **PostgreSQL** queries and **Java 17** programs to classify timeliness metrics, including events that have never arrived at the ingestion system.
6. Apply **watermarks, grace periods, time partitioning, provisional/final states, and backfills** to protect report reliability.

> **Key takeaway:** Event time, ingestion time, and processing time represent **three distinct technical/business events**. Never substitute a missing timestamp with another timestamp while still calling the metric the same measurement.

## 1. Three Timestamps Answer Three Different Questions

Suppose a customer completes a payment at **10:00**, the data collection system receives the message at **10:04**, and the pipeline validates, normalizes, and writes it to the serving table at **10:07**. The three timestamps must have clearly documented meanings.

| Timestamp | Suggested Field Name | Question Answered | Where the Timestamp Is Created |
|---|---|---|---|
| **Event time** | **event_at**, **occurred_at** | When did the business event occur? | Business event recording system, device, or authoritative source |
| **Ingestion time** | **received_at**, **ingested_at** | At which boundary did the data platform receive and persist the event? | Gateway, broker, or landing zone per the contract |
| **Processing time** | **processed_at** | When did the processing step finish successfully? | Worker/transform or data processing service |

In this lesson, **received_at** is the time when the ingestion system has **durably written** the message to the chosen landing zone/broker; **processed_at** is the time when the validation/transformation and output write step of the illustrative pipeline has **succeeded**. These are intentional definitions. In another system, “received” might mean when an API receives a request, and “processed” might mean when a job starts rather than finishes. Without specifying exactly where the clock is placed, the same field may be interpreted differently by two teams.

~~~mermaid
flowchart LR
    A["10:00<br/>Event occurred<br/>event_at"] --> B["10:04<br/>Received at landing<br/>received_at"]
    B --> C["10:07<br/>Processed successfully<br/>processed_at"]
    A -. "4 minutes<br/>event → receive" .-> B
    B -. "3 minutes<br/>receive → process" .-> C
~~~

**Total end-to-end latency = 7 minutes**, consisting of **4 minutes to ingestion** and **3 minutes from ingestion to processing**. This clean addition relies on trustworthy timestamps, the same event, the same reference clock, and no overlapping intermediate timestamp definitions.

### 1.1. Other Timestamps Commonly Confused with the Core Three

| Additional Field | Meaning | How It Differs from the Three Core Timestamps |
|---|---|---|
| **source_emitted_at** | When the source emitted the message to a broker/API | May lag behind when the business event occurred |
| **queued_at** | When the message was placed into a queue | Helps separate network time from queue wait time |
| **processing_started_at** | When the worker started processing | Differs from when processing **completed** |
| **published_at** | When the result was published to consumers | May be later than `processed_at` |
| **business_effective_at** | When a decision or value takes business effect | May be a pre-scheduled future date, not when the event was recorded |
| **checked_at / evaluated_at** | When the DQ check was executed | Used to evaluate not-arrived/unprocessed status; does not replace business timestamps |
| **source_watermark_at** | Event-time mark up to which a system claims sufficient processing under a policy | Does not guarantee that every record with an earlier `event_at` definitely exists |

For example, a contract takes effect on 01/12 but was signed on 25/11, received by the system on 26/11, and processed on 27/11. The **effective date** is not the **signing date**, **receipt date**, or **processing date**. Analysis must choose the right type of time corresponding to the question.

### 1.2. Not Every Source Provides a Trustworthy Event Time

Timestamps from client devices may have adjusted clocks; event producers may send local timestamps without a time zone; a batch CSV may record a **business date** without a time of day. Until the time source has been verified, `event_at` should not automatically be treated as an exact absolute instant for minute-level SLA evaluation.

If **event_at** is missing, **receive-to-process duration** can still be evaluated when those two timestamps are trustworthy. However, you **cannot** accurately evaluate source-to-receive or end-to-end latency simply by substituting `received_at` for `event_at`.

## 2. Three Latency Quantities and How to Calculate Them

For the same event, let:

- **Tₑ:** `event_at` — when the event occurred;
- **Tᵣ:** `received_at` — when the platform recorded receipt;
- **Tₚ:** `processed_at` — when the pipeline completed successfully.

Three quantities:

~~~text
Receive latency    L_receive = Tᵣ - Tₑ
Process latency    L_process = Tₚ - Tᵣ
End-to-end latency L_e2e     = Tₚ - Tₑ

When all timestamps are valid:
L_e2e = L_receive + L_process
~~~

Depending on the contract, the SLAs might be **L_receive ≤ 5 minutes**, **L_process ≤ 3 minutes**, and **L_e2e ≤ 8 minutes**. These are **three distinct SLAs** and should not be used interchangeably.

### 2.1. A Record Can Pass One SLA While Failing Another

Example: event occurred at 10:00, received at 10:07, processed at 10:08.

- L_receive = **7 minutes** ⇒ **FAIL** the 5-minute receive SLA.
- L_process = **1 minute** ⇒ **PASS** the 3-minute process SLA.
- L_e2e = **8 minutes** ⇒ **PASS** the 8-minute end-to-end SLA, because the boundary is defined as **≤**, not **<**.

There is no contradiction among these three conclusions. They check different stages. If you only report “data timeliness = PASS” without naming the SLA, operators will miss that the ingestion stage is lagging.

Another example: event at 10:00, received at 10:02, processed at 10:10. Ingestion **passes at 2 minutes**, while processing takes **8 minutes**, pushing end-to-end latency to **10 minutes**. You need to inspect backlog, CPU/I/O, transformations, retries, or dependency latency—not just the network.

### 2.2. Negative Latency Is a Signal Requiring Investigation

If **received_at is earlier than event_at**, do not hastily claim the data is “super fast” or mark it PASS. Possible causes include:

- Clocks on the source and the ingestion host are skewed.
- One side records UTC while the other mistakenly attaches UTC to Vietnam local time.
- `event_at` represents a **future effective time**, not when the event occurred.
- The timestamp value was parsed incorrectly, overwritten, or mapped from the wrong field.
- Data was joined to another event using an inaccurate key.

The illustrative rule in this lesson classifies **received_at < event_at** as **UNKNOWN_TIME_ORDER** for verification. Another policy might treat this as a **FAIL** on a timestamp-order rule; either way, negative latency must never be counted as “meeting SLA” without explanation.

If **processed_at < received_at**, inspect clocks, commit order, and how timestamps are stamped. Both timestamps must describe the same processing attempt; do not pair `processed_at` from an old replay with `received_at` from a new replay.

### 2.3. SLAs Based on Completion Time vs. Pending Status

For an **already processed** event, latency is determined from the completion timestamp. For an event that has **not yet arrived** or **not yet finished processing**, do not let it vanish from the denominator if the source knows the event should exist.

Using a **fixed `checked_at`**:

~~~text
Event not yet received:
  If checked_at > event_at + receive_SLA
      => FAIL_OVERDUE_RECEIPT (receipt is overdue)
  If still within limit
      => UNKNOWN_PENDING_RECEIPT (cannot yet conclude success)

Event received but not yet processed:
  If checked_at > received_at + process_SLA
      => FAIL_OVERDUE_PROCESSING
  If still within limit
      => UNKNOWN_PENDING_PROCESSING

Event not yet finished processing:
  If checked_at > event_at + e2e_SLA
      => FAIL_OVERDUE_E2E
  If still within limit
      => UNKNOWN_PENDING_E2E
~~~

The **>** operator is used for overdue checks. At the exact deadline instant, an event can still finish right on the boundary, so a pending event at that exact timestamp is not yet marked FAIL.

This is an **as-of SLA evaluation at inspection time**, not a claim that the event is permanently lost. When the record arrives later, its current status may become “completed late,” while history records that it **missed the SLA**.

## 3. Lock the Measurement Scope and Denominator Before Measuring Latency

Timeliness metrics are easily inflated if computed only over records that arrived and were processed. For instance, a pipeline losing 20% of events can easily report “100% processed within 3 minutes” over the remaining 80%.

### 3.1. Three Datasets to Distinguish

- **U_expected:** events *expected to occur* according to source logs, manifests, outbox, or an authoritative event list.
- **U_received:** events that appeared at the chosen ingestion boundary.
- **U_processed:** events with proof of having completed the processing step per the contract.

In a healthy, finalized system, **U_processed** is typically a subset of **U_received**, and **U_received** is a subset of **U_expected**, once anomalous records are resolved. However, retries, replays, out-of-band receipts, or key mismatches can make this relationship non-obvious; reconciliation by **event_id/business key** is required.

When the source has **emitted** a record that the warehouse never received, you cannot find the missing record simply by querying the landing table. You need a **source outbox, delivery manifest, or independent expected-count source** to bring it back into the denominator.

### 3.2. Measurement Contract

| Component | Must Specify | Example in This Lesson |
|---|---|---|
| **Entity/grain** | One event is one counting unit | One `event_id`, not one `order_id` |
| **Expected source** | Where is the authoritative list of events that must arrive? | Reconciled source event ledger |
| **Scope** | Channel, product, event type, business period | Source events belonging to the test batch |
| **Time semantics** | At which boundaries are event, received, and processed measured? | Durable receipt and completed processing |
| **Cutoff point** | Event-time window, timezone, watermark, and grace period | Snapshot inspected at 10:12 UTC+07 |
| **SLA** | Thresholds, operators, exemption conditions | Receive ≤5 min; process ≤3; end-to-end ≤8 |
| **Numerator P** | Events proven to meet the SLA | PASS count |
| **Denominator D** | Number of events in the set required to be evaluated | 10 events from source, including unreceived ones |
| **FAIL / UNKNOWN** | Overdue, invalid order, missing timestamp cases | Separated by reason code |
| **Owner / action** | Who handles each stage? | Ingestion, transform, source data owner |

For each measurement, if every event is assigned exactly one label:

~~~text
D = P + F + Q

Strict pass rate = 100 × P / D
Failure rate     = 100 × F / D
Unknown rate     = 100 × Q / D

Observed pass rate = 100 × P / (P + F)
  (only across cases already concluded PASS/FAIL)
~~~

**Strict pass rate** does not count UNKNOWN as proven compliant. **Observed pass rate** should only be used when the sampling method is explicitly stated and `Q` is disclosed, because dropping unverifiable events usually makes rates look better.

When **D = 0**, return **N/A** instead of defaulting to 100%. In parallel, measure **source count, received count, processed count, and quarantined count** to detect unexpectedly empty sources or pipelines.

## 4. End-to-End Dataset: 10 Events and Three SLAs

Assume a system receives order events. The source ledger confirms **10 `event_id`s** must be tracked. The inspection time is **10:12:00 on 05/11/2026 in UTC+07**.

For simplicity, all timestamps in the table belong to the **same day**; “—” means NULL/no evidence. E109 is missing `event_at`, yet its **event_id** still exists in the source ledger. E110 is a confirmed source event that **does not yet exist** at landing/target; E110’s row appears in the reconciliation table because we join **from the source ledger**.

Illustrative SLAs:

- **Receive SLA:** ingestion time no later than **5 minutes** after `event_at`.
- **Process SLA:** processing completion time no later than **3 minutes** after `received_at`.
- **End-to-end SLA:** processing completion no later than **8 minutes** after `event_at`.
- If a timestamp is missing or chronological order is invalid, apply the **PASS/FAIL/UNKNOWN** policy in Sections 2.3 and 5 rather than fabricating timestamps.

### 4.1. Sample Dataset

| Event | event_at | received_at | processed_at | Notable Details |
|---|---|---|---|---|
| E101 | 10:00 | 10:01 | 10:02 | Passes all three |
| E102 | 10:00 | 10:07 | 10:08 | Received 7 minutes late; processed quickly |
| E103 | 10:00 | 10:02 | 10:10 | Received quickly, processed slowly in 8 minutes |
| E104 | 10:00 | 10:00 | 10:01 | Received immediately at the time source recorded the event |
| E105 | 10:00 | 10:03 | — | Received, not yet processed at 10:12 check |
| E106 | 10:05 | 10:04 | 10:06 | **Received before recorded occurrence time**: clock/semantics anomaly |
| E107 | 10:00 | 10:05 | 10:07 | Received exactly on the 5-minute boundary |
| E108 | 10:00 | 10:02 | 10:05 | Processed exactly on the 3-minute boundary |
| E109 | — | 10:01 | 10:02 | Missing event time |
| E110 | 10:00 | — | — | Present in expected source but has not arrived at pipeline |

### 4.2. Manual Calculation by Stage

| Event | Receive SLA (≤5 min) | Process SLA (≤3 min) | End-to-end SLA (≤8 min) |
|---|---|---|---|
| E101 | PASS: 1 min | PASS: 1 min | PASS: 2 min |
| E102 | **FAIL: 7 min** | PASS: 1 min | PASS: **8 min** |
| E103 | PASS: 2 min | **FAIL: 8 min** | **FAIL: 10 min** |
| E104 | PASS: 0 min | PASS: 1 min | PASS: 1 min |
| E105 | PASS: 3 min | **FAIL: pending 9 min >3** | **FAIL: pending 12 min >8** |
| E106 | **UNKNOWN: reversed time** | PASS: 2 min | **UNKNOWN: reversed time** |
| E107 | PASS: **5 min** | PASS: 2 min | PASS: 7 min |
| E108 | PASS: 2 min | PASS: **3 min** | PASS: 5 min |
| E109 | **UNKNOWN: missing event_at** | PASS: 1 min | **UNKNOWN: missing event_at** |
| E110 | **FAIL: not received after 12 min >5** | **UNKNOWN: no receive time to measure** | **FAIL: unfinished after 12 min >8** |

**Important note on E106:** Received at 10:04 and finished processing at 10:06, so the **receive → process** stage alone has a valid duration of **2 minutes**. However, the **event → receive** relationship is reversed; therefore, neither receive nor end-to-end should be marked PASS, even though subtracting `processed_at − event_at` yields a positive number.

Counts across all **10 expected events**:

| Measurement | PASS | FAIL | UNKNOWN | Strict Pass Rate |
|---|---:|---:|---:|---:|
| Receive | **6** | **2** | **2** | **60.00%** |
| Process since receipt | **7** | **2** | **1** | **70.00%** |
| End-to-end | **5** | **3** | **2** | **50.00%** |

If counting only cases classified as PASS or FAIL, the rates are **6/8 = 75%**, **7/9 ≈ 77.78%**, and **5/8 = 62.5%**, respectively. However, those ratios do not show whether sufficient evidence exists for all 10 events; **UNKNOWN** and **source → target coverage** must always be displayed.

### 4.3. Operational Conclusions by Incident Type

- **E102:** the ingestion stage needs investigation (producer, connector, network, input queue); post-receipt processing still meets SLA.
- **E103:** ingestion did not cause the delay; inspect backlog, workers, dependencies, and retries in the processing pipeline.
- **E105:** the pipeline received the event but has **no completion record**. At 10:12, both the process SLA and E2E SLA are overdue; check pending, failed, or stuck jobs.
- **E106:** verify the source clock, timezone, and how `event_at` is generated; do not auto-fix by swapping timestamps.
- **E109:** post-receipt processing can be measured, but neither event → receive nor event → process SLA can be confirmed.
- **E110:** even though it is absent from landing, it must still appear in the report thanks to the **source manifest/outbox**.

## 5. PostgreSQL Practice: Building Reproducible Checks

The dataset is created using a **PostgreSQL temporary table**. In practice, every row in the reconciliation table must originate from the expected source event list and be **LEFT JOIN**ed to the landing/process ledger; you cannot simply SELECT from the target table, which does not contain E110.

### 5.1. Initializing the Data

~~~sql
CREATE TEMP TABLE expected_event_progress (
    event_id      text PRIMARY KEY,
    event_at      timestamptz,
    received_at   timestamptz,
    processed_at  timestamptz
);

INSERT INTO expected_event_progress VALUES
('E101',
 TIMESTAMPTZ '2026-11-05 10:00:00+07',
 TIMESTAMPTZ '2026-11-05 10:01:00+07',
 TIMESTAMPTZ '2026-11-05 10:02:00+07'),
('E102',
 TIMESTAMPTZ '2026-11-05 10:00:00+07',
 TIMESTAMPTZ '2026-11-05 10:07:00+07',
 TIMESTAMPTZ '2026-11-05 10:08:00+07'),
('E103',
 TIMESTAMPTZ '2026-11-05 10:00:00+07',
 TIMESTAMPTZ '2026-11-05 10:02:00+07',
 TIMESTAMPTZ '2026-11-05 10:10:00+07'),
('E104',
 TIMESTAMPTZ '2026-11-05 10:00:00+07',
 TIMESTAMPTZ '2026-11-05 10:00:00+07',
 TIMESTAMPTZ '2026-11-05 10:01:00+07'),
('E105',
 TIMESTAMPTZ '2026-11-05 10:00:00+07',
 TIMESTAMPTZ '2026-11-05 10:03:00+07',
 NULL),
('E106',
 TIMESTAMPTZ '2026-11-05 10:05:00+07',
 TIMESTAMPTZ '2026-11-05 10:04:00+07',
 TIMESTAMPTZ '2026-11-05 10:06:00+07'),
('E107',
 TIMESTAMPTZ '2026-11-05 10:00:00+07',
 TIMESTAMPTZ '2026-11-05 10:05:00+07',
 TIMESTAMPTZ '2026-11-05 10:07:00+07'),
('E108',
 TIMESTAMPTZ '2026-11-05 10:00:00+07',
 TIMESTAMPTZ '2026-11-05 10:02:00+07',
 TIMESTAMPTZ '2026-11-05 10:05:00+07'),
('E109',
 NULL,
 TIMESTAMPTZ '2026-11-05 10:01:00+07',
 TIMESTAMPTZ '2026-11-05 10:02:00+07'),
('E110',
 TIMESTAMPTZ '2026-11-05 10:00:00+07',
 NULL, NULL);
~~~

The **processed_at** column represents successful processing completion. If a record is rejected or fails, a real system needs additional columns such as **processing_status**, **failure_at**, **retry_count**, and attempt history so that a “processing attempt” timestamp is not treated as proof of completion.

### 5.2. Profiling the Three Latency Intervals

~~~sql
SELECT
    event_id,
    event_at,
    received_at,
    processed_at,
    round(
        extract(epoch FROM (received_at - event_at))::numeric / 60,
        2
    ) AS receive_lag_minutes,
    round(
        extract(epoch FROM (processed_at - received_at))::numeric / 60,
        2
    ) AS process_lag_minutes,
    round(
        extract(epoch FROM (processed_at - event_at))::numeric / 60,
        2
    ) AS end_to_end_lag_minutes
FROM expected_event_progress
ORDER BY event_id;
~~~

In PostgreSQL, subtracting two **timestamptz** values yields an **interval** between two absolute instants. For NULL, the difference is also NULL. **Do not COALESCE a missing timestamp to the current time and store it as an actual latency.** The inspection time may only be used to decide whether a **pending event has missed its deadline**, not to replace a timestamp that has not occurred.

This query produces **receive_lag_minutes = −1** for E106, but **−1 is not a PASS result**. Time anomalies must be classified rather than directly comparing the numeric value against a threshold.

### 5.3. Creating a PASS/FAIL/UNKNOWN Classification View

Use a **fixed `checked_at`** so results can be recomputed and reconciled manually rather than shifting with the SQL execution time. Separate CASE expressions are written for the three stages.

~~~sql
CREATE TEMP VIEW timeliness_assessment AS
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-11-05 10:12:00+07' AS checked_at,
        interval '5 minutes' AS receive_sla,
        interval '3 minutes' AS process_sla,
        interval '8 minutes' AS end_to_end_sla
)
SELECT
    e.*,
    p.checked_at,
    CASE
        WHEN e.event_at IS NULL
            THEN 'UNKNOWN_EVENT_TIME'
        WHEN e.event_at > p.checked_at
            THEN 'UNKNOWN_FUTURE_EVENT_TIME'
        WHEN e.received_at IS NOT NULL
         AND e.received_at < e.event_at
            THEN 'UNKNOWN_TIME_ORDER'
        WHEN e.received_at IS NOT NULL
         AND e.received_at > p.checked_at
            THEN 'UNKNOWN_FUTURE_RECEIPT'
        WHEN e.received_at IS NULL
         AND p.checked_at > e.event_at + p.receive_sla
            THEN 'FAIL_OVERDUE_RECEIPT'
        WHEN e.received_at IS NULL
            THEN 'UNKNOWN_PENDING_RECEIPT'
        WHEN e.received_at <= e.event_at + p.receive_sla
            THEN 'PASS'
        ELSE 'FAIL_LATE_RECEIPT'
    END AS receive_result,

    CASE
        WHEN e.received_at IS NULL
            THEN 'UNKNOWN_NO_RECEIPT'
        WHEN e.received_at > p.checked_at
            THEN 'UNKNOWN_FUTURE_RECEIPT'
        WHEN e.processed_at IS NOT NULL
         AND e.processed_at < e.received_at
            THEN 'UNKNOWN_TIME_ORDER'
        WHEN e.processed_at IS NOT NULL
         AND e.processed_at > p.checked_at
            THEN 'UNKNOWN_FUTURE_PROCESSING'
        WHEN e.processed_at IS NULL
         AND p.checked_at > e.received_at + p.process_sla
            THEN 'FAIL_OVERDUE_PROCESSING'
        WHEN e.processed_at IS NULL
            THEN 'UNKNOWN_PENDING_PROCESSING'
        WHEN e.processed_at <= e.received_at + p.process_sla
            THEN 'PASS'
        ELSE 'FAIL_SLOW_PROCESSING'
    END AS process_result,

    CASE
        WHEN e.event_at IS NULL
            THEN 'UNKNOWN_EVENT_TIME'
        WHEN e.event_at > p.checked_at
            THEN 'UNKNOWN_FUTURE_EVENT_TIME'
        WHEN e.received_at IS NOT NULL
         AND e.received_at < e.event_at
            THEN 'UNKNOWN_TIME_ORDER'
        WHEN e.processed_at IS NOT NULL
         AND e.received_at IS NULL
            THEN 'UNKNOWN_NO_RECEIPT'
        WHEN e.processed_at IS NOT NULL
         AND e.processed_at < e.received_at
            THEN 'UNKNOWN_TIME_ORDER'
        WHEN e.processed_at IS NOT NULL
         AND e.processed_at > p.checked_at
            THEN 'UNKNOWN_FUTURE_PROCESSING'
        WHEN e.processed_at IS NULL
         AND p.checked_at > e.event_at + p.end_to_end_sla
            THEN 'FAIL_OVERDUE_E2E'
        WHEN e.processed_at IS NULL
            THEN 'UNKNOWN_PENDING_E2E'
        WHEN e.processed_at <= e.event_at + p.end_to_end_sla
            THEN 'PASS'
        ELSE 'FAIL_LATE_E2E'
    END AS end_to_end_result
FROM expected_event_progress AS e
CROSS JOIN params AS p;
~~~

Here **UNKNOWN_TIME_ORDER** is an unverified label due to anomalous timestamp order. At the same time, a separate **timestamp_order_validity** rule can be defined to treat “`received_at` must not be earlier than `event_at`” as **FAIL**. Validity rule outcomes and latency outcomes must not be merged into the same PASS label.

### 5.4. Inspecting Root Causes by Event

~~~sql
SELECT
    event_id,
    receive_result,
    process_result,
    end_to_end_result
FROM timeliness_assessment
ORDER BY event_id;
~~~

Key cases:

| Event | receive_result | process_result | end_to_end_result |
|---|---|---|---|
| E102 | FAIL_LATE_RECEIPT | PASS | PASS |
| E103 | PASS | FAIL_SLOW_PROCESSING | FAIL_LATE_E2E |
| E105 | PASS | FAIL_OVERDUE_PROCESSING | FAIL_OVERDUE_E2E |
| E106 | UNKNOWN_TIME_ORDER | PASS | UNKNOWN_TIME_ORDER |
| E109 | UNKNOWN_EVENT_TIME | PASS | UNKNOWN_EVENT_TIME |
| E110 | FAIL_OVERDUE_RECEIPT | UNKNOWN_NO_RECEIPT | FAIL_OVERDUE_E2E |

All labels containing **FAIL** have clear grounds under the defined SLAs and observation timestamp. For E110, concluding non-arrival past deadline relies on the **independent source event list**; reading only landing would omit E110 and make it impossible to evaluate.

### 5.5. Computing Aggregate Metrics for the Three Stages

~~~sql
WITH counts AS (
    SELECT
        count(*) AS expected_events,
        count(*) FILTER (
            WHERE receive_result = 'PASS'
        ) AS receive_pass,
        count(*) FILTER (
            WHERE receive_result LIKE 'FAIL_%'
        ) AS receive_fail,
        count(*) FILTER (
            WHERE receive_result LIKE 'UNKNOWN_%'
        ) AS receive_unknown,
        count(*) FILTER (
            WHERE process_result = 'PASS'
        ) AS process_pass,
        count(*) FILTER (
            WHERE process_result LIKE 'FAIL_%'
        ) AS process_fail,
        count(*) FILTER (
            WHERE process_result LIKE 'UNKNOWN_%'
        ) AS process_unknown,
        count(*) FILTER (
            WHERE end_to_end_result = 'PASS'
        ) AS e2e_pass,
        count(*) FILTER (
            WHERE end_to_end_result LIKE 'FAIL_%'
        ) AS e2e_fail,
        count(*) FILTER (
            WHERE end_to_end_result LIKE 'UNKNOWN_%'
        ) AS e2e_unknown
    FROM timeliness_assessment
)
SELECT
    *,
    round(
        100.0 * receive_pass / nullif(expected_events, 0), 2
    ) AS receive_strict_pct,
    round(
        100.0 * process_pass / nullif(expected_events, 0), 2
    ) AS process_strict_pct,
    round(
        100.0 * e2e_pass / nullif(expected_events, 0), 2
    ) AS e2e_strict_pct
FROM counts;
~~~

**Expected results:**

| expected_events | receive (P/F/Q) | process (P/F/Q) | E2E (P/F/Q) | Strict rates |
|---:|---|---|---|---|
| **10** | **6/2/2** | **7/2/1** | **5/3/2** | **60% / 70% / 50%** |

Invariants that must hold:

~~~text
10 = 6 + 2 + 2    (receive)
10 = 7 + 2 + 1    (process)
10 = 5 + 3 + 2    (end-to-end)
~~~

Store **numerator, denominator, FAIL, UNKNOWN, and reason codes** separately rather than keeping only percentages. If the partition identities do not balance, the measurement double-counted, dropped, or failed to classify all expected entities.

### 5.6. Checking Timestamp Completeness and Arrived Event Counts

~~~sql
SELECT
    count(*) AS expected_events,
    count(event_at) AS with_event_time,
    count(received_at) AS received_events,
    count(processed_at) AS processed_events,
    count(*) FILTER (
        WHERE received_at IS NOT NULL
          AND processed_at IS NULL
    ) AS received_but_unfinished
FROM expected_event_progress;
~~~

Result: **10 expected, 9 with `event_at`, 9 received, 8 processed, 1 received but unfinished**. Source → ingestion coverage is **9/10 = 90%**, and source → processing coverage is **8/10 = 80%**. These are **completeness/coverage metrics**, not SLA pass rates. They explain why timeliness results include UNKNOWNs or overdue failures.

If the receiver stamped **processed_at** on quarantined records rather than only on successfully completed records, the definition and query must be adjusted by **processing_status** before measuring.

### 5.7. Analyzing by Business Date Without Swapping Timestamps

To count events occurring on **05/11/2026 in Vietnam**, select an event-time window with an explicit timezone:

~~~sql
SELECT count(*) AS known_event_time_rows
FROM expected_event_progress
WHERE event_at >= TIMESTAMPTZ '2026-11-05 00:00:00+07'
  AND event_at <  TIMESTAMPTZ '2026-11-06 00:00:00+07';
~~~

The query finds **9** events with `event_at` on that date; E109 is missing `event_at` and therefore cannot be bucketed into a day by event time. To assess completeness across *all expected `event_id`s*, manage E109 in the **UNKNOWN_EVENT_TIME** group or use a period-keyed manifest rather than silently dropping it from the report.

An event occurring at **23:59** on 05/11 and arriving at **00:03** on 06/11:

- For the **occurrence-date** report, the event belongs to **05/11**.
- For the **ingestion-volume** report, the event belongs to **06/11**.
- For the **processing-volume** report, use processing completion time, which could even be a subsequent day.

Three reports having different daily totals is completely valid **if the report names and time semantics are clearly published**. Do not automatically label that difference a data inconsistency.

## 6. Equivalent Checks in Java 17

Java can classify events as the pipeline updates state, or when a monitoring job evaluates a reconciliation snapshot from the source. The example uses **Instant** and **Duration**, ensuring timestamps are compared as absolute points in time; time zones are used solely for presentation.

The illustrative code reproduces **the exact same ten events**, the same inspection time, and the same SLAs as PostgreSQL.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.function.Function;

public final class TimelinessInspector {
    enum Verdict { PASS, FAIL, UNKNOWN }

    record EventProgress(
        String eventId,
        Instant eventAt,
        Instant receivedAt,
        Instant processedAt
    ) {}

    record StageResult(Verdict verdict, String reason) {}

    record Assessment(
        StageResult receive,
        StageResult process,
        StageResult endToEnd
    ) {}

    record Counts(long pass, long fail, long unknown) {
        long denominator() { return pass + fail + unknown; }
    }

    private static final Duration RECEIVE_SLA = Duration.ofMinutes(5);
    private static final Duration PROCESS_SLA = Duration.ofMinutes(3);
    private static final Duration E2E_SLA = Duration.ofMinutes(8);

    private static StageResult pass() {
        return new StageResult(Verdict.PASS, "PASS");
    }

    private static StageResult fail(String reason) {
        return new StageResult(Verdict.FAIL, reason);
    }

    private static StageResult unknown(String reason) {
        return new StageResult(Verdict.UNKNOWN, reason);
    }

    static StageResult checkReceive(EventProgress e, Instant checkedAt) {
        if (e.eventAt() == null)
            return unknown("UNKNOWN_EVENT_TIME");
        if (e.eventAt().isAfter(checkedAt))
            return unknown("UNKNOWN_FUTURE_EVENT_TIME");
        if (e.receivedAt() != null
                && e.receivedAt().isBefore(e.eventAt()))
            return unknown("UNKNOWN_TIME_ORDER");
        if (e.receivedAt() != null
                && e.receivedAt().isAfter(checkedAt))
            return unknown("UNKNOWN_FUTURE_RECEIPT");
        if (e.receivedAt() == null) {
            return checkedAt.isAfter(e.eventAt().plus(RECEIVE_SLA))
                ? fail("FAIL_OVERDUE_RECEIPT")
                : unknown("UNKNOWN_PENDING_RECEIPT");
        }
        return e.receivedAt().isAfter(e.eventAt().plus(RECEIVE_SLA))
            ? fail("FAIL_LATE_RECEIPT") : pass();
    }

    static StageResult checkProcess(EventProgress e, Instant checkedAt) {
        if (e.receivedAt() == null)
            return unknown("UNKNOWN_NO_RECEIPT");
        if (e.receivedAt().isAfter(checkedAt))
            return unknown("UNKNOWN_FUTURE_RECEIPT");
        if (e.processedAt() != null
                && e.processedAt().isBefore(e.receivedAt()))
            return unknown("UNKNOWN_TIME_ORDER");
        if (e.processedAt() != null
                && e.processedAt().isAfter(checkedAt))
            return unknown("UNKNOWN_FUTURE_PROCESSING");
        if (e.processedAt() == null) {
            return checkedAt.isAfter(e.receivedAt().plus(PROCESS_SLA))
                ? fail("FAIL_OVERDUE_PROCESSING")
                : unknown("UNKNOWN_PENDING_PROCESSING");
        }
        return e.processedAt().isAfter(e.receivedAt().plus(PROCESS_SLA))
            ? fail("FAIL_SLOW_PROCESSING") : pass();
    }

    static StageResult checkEndToEnd(EventProgress e, Instant checkedAt) {
        if (e.eventAt() == null)
            return unknown("UNKNOWN_EVENT_TIME");
        if (e.eventAt().isAfter(checkedAt))
            return unknown("UNKNOWN_FUTURE_EVENT_TIME");
        if (e.receivedAt() != null
                && e.receivedAt().isBefore(e.eventAt()))
            return unknown("UNKNOWN_TIME_ORDER");
        if (e.processedAt() != null && e.receivedAt() == null)
            return unknown("UNKNOWN_NO_RECEIPT");
        if (e.processedAt() != null
                && e.processedAt().isBefore(e.receivedAt()))
            return unknown("UNKNOWN_TIME_ORDER");
        if (e.processedAt() != null
                && e.processedAt().isAfter(checkedAt))
            return unknown("UNKNOWN_FUTURE_PROCESSING");
        if (e.processedAt() == null) {
            return checkedAt.isAfter(e.eventAt().plus(E2E_SLA))
                ? fail("FAIL_OVERDUE_E2E")
                : unknown("UNKNOWN_PENDING_E2E");
        }
        return e.processedAt().isAfter(e.eventAt().plus(E2E_SLA))
            ? fail("FAIL_LATE_E2E") : pass();
    }

    static Assessment assess(EventProgress e, Instant checkedAt) {
        return new Assessment(
            checkReceive(e, checkedAt),
            checkProcess(e, checkedAt),
            checkEndToEnd(e, checkedAt)
        );
    }

    static Counts count(
            List<Assessment> rows,
            Function<Assessment, StageResult> pick) {
        long pass = 0, fail = 0, unknown = 0;
        for (Assessment a : rows) {
            switch (pick.apply(a).verdict()) {
                case PASS -> pass++;
                case FAIL -> fail++;
                case UNKNOWN -> unknown++;
            }
        }
        return new Counts(pass, fail, unknown);
    }

    private static Instant minute(Instant base, long offset) {
        return base.plus(Duration.ofMinutes(offset));
    }

    public static void main(String[] args) {
        // 03:00 UTC = 10:00 UTC+07, on 2026-11-05.
        Instant base = Instant.parse("2026-11-05T03:00:00Z");
        Instant checked = minute(base, 12);

        List<EventProgress> events = List.of(
            new EventProgress("E101", minute(base, 0),
                              minute(base, 1), minute(base, 2)),
            new EventProgress("E102", minute(base, 0),
                              minute(base, 7), minute(base, 8)),
            new EventProgress("E103", minute(base, 0),
                              minute(base, 2), minute(base, 10)),
            new EventProgress("E104", minute(base, 0),
                              minute(base, 0), minute(base, 1)),
            new EventProgress("E105", minute(base, 0),
                              minute(base, 3), null),
            new EventProgress("E106", minute(base, 5),
                              minute(base, 4), minute(base, 6)),
            new EventProgress("E107", minute(base, 0),
                              minute(base, 5), minute(base, 7)),
            new EventProgress("E108", minute(base, 0),
                              minute(base, 2), minute(base, 5)),
            new EventProgress("E109", null,
                              minute(base, 1), minute(base, 2)),
            new EventProgress("E110", minute(base, 0), null, null)
        );

        List<Assessment> results = events.stream()
            .map(e -> assess(e, checked))
            .toList();

        Counts r = count(results, Assessment::receive);
        Counts p = count(results, Assessment::process);
        Counts e2e = count(results, Assessment::endToEnd);

        if (!r.equals(new Counts(6, 2, 2))
                || !p.equals(new Counts(7, 2, 1))
                || !e2e.equals(new Counts(5, 3, 2))) {
            throw new AssertionError("Mismatched PASS/FAIL/UNKNOWN counts");
        }

        System.out.println("Receive " + r);
        System.out.println("Process " + p);
        System.out.println("E2E " + e2e);
    }
}
~~~

Expected output:

~~~text
Receive Counts[pass=6, fail=2, unknown=2]
Process Counts[pass=7, fail=2, unknown=1]
E2E Counts[pass=5, fail=3, unknown=2]
~~~

**Limitations of this example:** The function receives a list **already reconciled against the expected source**; it does not prove that the `event_id` was actually emitted. In production, you must reconcile against the **source outbox / manifest**, handle multiple attempts, unique keys, event versions, processing success status, and edit/replay history. If `checked_at` is earlier than the event creation date or the timestamp source is untrusted, results must be reviewed under contract rules; the code intentionally keeps timestamp anomalies in the UNKNOWN state rather than auto-correcting clocks.

To calculate percentages in Java, use **BigDecimal** when displaying decimals and handle **D=0** as N/A. Classification results using **Instant** are unaffected by the host machine's default timezone; time zones should only be used for business-date conversion or display.

## 7. Event-Time Windows, Processing-Time Windows, and Watermarks

In streaming systems, the question “yesterday’s orders” generally refers to **event time**. Yet a record that occurred yesterday might arrive or be processed today. If a report is grouped by **received_at** or **processed_at** without stating so, daily revenue/user counts will differ.

### 7.1. Three Ways to Organize Windows

| Window Type | Based on Timestamp | Suitable For | Risks |
|---|---|---|---|
| **Event-time window** | `event_at` | Reporting by when the business event occurred | Late-arriving data may update an already published period |
| **Ingestion-time window** | `received_at` | Ingest throughput, connector health, shift-based receipt | Old events arriving today are counted in today’s ingestion volume |
| **Processing-time window** | Worker processing/completion mark per contract | Worker capacity, processing output per operational period | Does not accurately represent the day events occurred |

A record with **event_at = 23:58 on 05/11**, **received_at = 00:04 on 06/11**, **processed_at = 00:08 on 06/11** belongs to:

- **05/11** by event time.
- **06/11** by ingestion time.
- **06/11** by processing time.

All three timestamps should be retained to explain why “occurred,” “received,” and “processed” event counts for a given day differ. Do not pick one timestamp and rename it “transaction date” for every report.

### 7.2. A Watermark Is Not the Maximum Observed Timestamp

A **watermark** is typically a progress signal in **event time**: the system indicates it has processed or expects to have seen most events up to an event-time mark under a chosen policy. It helps close windows and identify late events, but **it does not prove by itself that no records are missing**.

- **Observed `max(event_at)`** is merely the highest timestamp among seen events; it is not a reliable watermark.
- **Allowed lateness/grace period** is the interval during which late events may still update a window's results.
- **Watermarks can differ across partitions/sources**. If one connector stops sending, a global watermark may stall, or idle-source exclusion rules may alter what can be concluded.
- An event arriving late after finalization must be **recorded and routed to correction/backfill per policy**, not silently dropped to make rates look good.

For example, for a revenue window covering events on 05/11: a report at 00:30 on 06/11 may be **PROVISIONAL** while late events are still accepted. Once the watermark and source evidence are accepted, the report can become **FINAL**. A subsequent backfill creates a **revision** that preserves previously published results.

### 7.3. Do Not Confuse “Timely” with “Complete”

Suppose a stream has 100 source events, only 60 are received, and all 60 are processed within 1 minute. The **processing-time rate on the 60 received events** may be 100%, while **source → processing coverage** is only 60%.

Report alongside each other:

- Expected source event count.
- Received count / unarrived count.
- Processed count / pending count / failed or quarantined count.
- P/F/UNKNOWN for each of the receive, process, and end-to-end SLAs.
- Late arrivals and window result updates.

Without an independent expected source, you can only state the limitation: “measured over observed events,” not call it an end-to-end rate across all occurred events.

## 8. Common Causes of Distorted Time Metrics

### 8.1. Timezones, Offsets, and DST

A single absolute instant can be represented by multiple strings:

~~~text
2026-11-05T10:00:00+07:00
2026-11-05T03:00:00Z
~~~

Both strings represent **the exact same instant**. If a system strips the offset and compares them as two local datetimes, it may think the data is off by **7 hours**.

Notes:

- **PostgreSQL `timestamptz`** stores an absolute instant; display format depends on the session timezone.
- **Java `Instant`** represents an absolute instant; **`LocalDateTime`** carries no timezone or offset.
- **Business dates** must have an explicit zone, e.g., **Asia/Ho_Chi_Minh**. Markets with DST must handle 23-hour and 25-hour days during clock transitions rather than hardcoding +24 hours for calendar-day semantics.
- When a source sends **2026-11-05 10:00:00** with no offset, you must know the source’s timezone before interpreting it as an `Instant`.

### 8.2. Clock Skew and Server Synchronization

If the client generates `event_at` and the ingestion server generates `received_at`, clock drift between the two machines can produce negative latency or amplify true latency. Monitor **NTP/clock synchronization**, allowable skew bounds, and clock trustworthiness.

Do not “fix” all negative latencies with **`ABS(received_at − event_at)`** or **`GREATEST(0, lag)`**; both operations turn timestamp errors into false PASS rates. If a policy allows a clock-skew tolerance, document the threshold, its SLA impact, and the uncertainty classification.

### 8.3. Retries, Replays, and Out-of-Order Events

An event may be emitted multiple times, and copies may have:

- The same **event_id** with **different `received_at`** values.
- The same `event_id` with conflicting payloads or timestamps.
- Version 3 arriving before version 2 of the same entity.
- One successful receipt followed by multiple failed processing attempts before succeeding.

Define explicit policies:

- For **receive SLA**, which first receipt at the boundary counts? Retain **`first_durable_received_at`** for the `event_id` so late replays do not overwrite it.
- For **process SLA**, is it measured from **first receipt** to **first successful completion**, or per attempt? The two metrics have different meanings.
- For replays/backfills, do not count an `event_id` again if the grain is **unique source event**.
- If the same `event_id` has differing payloads, flag **CONFLICTING_EVENT** rather than silently picking the most convenient timestamp.

### 8.4. Chronologically Ordered Data from the Wrong Source

Three timestamps can increase in valid order yet still be untrustworthy if:

- Values from **two different `event_id`s** were erroneously JOINed.
- `processed_at` is actually when the worker started, not when it finished.
- `received_at` is the replay time, not the initial receipt time.
- `event_at` was self-reported by a client without reconciliation against an authoritative source.
- An entire batch was dropped before landing, leaving no record to measure.

**Timestamp-order validity**, **timestamp accuracy**, **event_id uniqueness**, **event-set completeness**, and **pipeline timeliness** must all be controlled together.

## 9. Anomaly Detection and Operational Remediation

| Finding | Likely Cause | Action |
|---|---|---|
| **FAIL_LATE_RECEIPT** | Slow source emission, broker backlog, connector/network issue | Separate `source_emitted_at`, `queued_at`; inspect queue/consumer |
| **FAIL_SLOW_PROCESSING** | Under-provisioned workers, heavy transforms, slow dependencies | Measure queue wait and execution time; scale capacity |
| **FAIL_OVERDUE_PROCESSING** | Hung job, dead-letter queue, failing retries, lost dependency | Inspect attempt status, DLQ, idempotent replay |
| **FAIL_OVERDUE_RECEIPT** | Event exists at source but not in landing | Reconcile outbox/manifest, connector, offsets, partitions |
| **UNKNOWN_TIME_ORDER** | Clock skew, wrong timezone/mapping, bad join | Cross-check time source, raw timestamps, UTC configuration |
| **UNKNOWN_EVENT_TIME** | Source omitted field or parser dropped it | Quarantine/request source fix; keep completeness error code |
| **UNKNOWN_NO_RECEIPT** | No ingestion boundary record; cannot measure processing | Track receipt; do not mark processing PASS |
| **Volume drops while arrived-data SLA looks good** | Records lost before measurement, channel disabled | Reconcile expected source counts and partition registry |
| **Late arrivals after FINAL** | Misconfigured watermark/allowed lateness, backfill | Assess impact and publish audited revision |

Not every error requires halting the entire pipeline. For an analytical dashboard, **PROVISIONAL** data may be displayed alongside coverage and watermark metadata. For a payment, inventory, or security decision, unverified events may require **holding the transaction** rather than inferring from a late record.

### 9.1. Recommended Control Flow

~~~mermaid
flowchart TD
    A["Expected event_id list from source"] --> B["Reconcile receipt at landing"]
    B --> C["Reconcile processing completion"]
    C --> D["Normalize and validate timestamps"]
    D --> E["Evaluate 3 SLAs at fixed checked_at"]
    E --> F{"PASS / FAIL / UNKNOWN"}
    F -->|PASS| G["Publish when conditions are met"]
    F -->|FAIL| H["Alert + identify failing stage"]
    F -->|UNKNOWN| I["Supplement source, clock, or history"]
    H --> J["Quarantine / replay / backfill"]
    I --> J
    J --> K["Re-evaluate same window"]
    K --> E
~~~

### 9.2. Metric Records to Persist for Run Comparisons

Each result should retain:

| Field | Purpose |
|---|---|
| **metric_id + metric_version** | Identify exact SLA, conditions, boundaries, and UNKNOWN handling |
| **event source / data product / grain** | Avoid mixing events with snapshots |
| **window_start, window_end, timezone** | Identify the measured business period |
| **checked_at, watermark, source_snapshot_id** | Reproduce point-in-time decisions |
| **expected_count, received_count, processed_count** | Measure coverage and data loss |
| **pass_count, fail_count, unknown_count** | Recompute rates and verify partition identity |
| **reason code, source/partition, stage** | Investigate and alert on the right segment |
| **PROVISIONAL/FINAL, revision, pipeline version** | Compare history across late events/backfills |

When aggregating across multiple channels or days, **sum the numerators and denominators** of non-overlapping groups before dividing. Never average percentages when segments have different event volumes. When changing an SLA from 5 minutes to 10 minutes or moving `received_at` from API receipt to durable landing, create a **new metric version** rather than stitching two series together as if identical.

## 10. Practice Exercises

### Exercise 1 — Distinguishing Three Timestamps

A transaction occurred at 09:00, the broker received it at 09:06, the worker started at 09:07, and processing finished at 09:12. Identify **event_at, received_at, and processed_at** per the lesson’s definitions and compute the three latency intervals. Explain why **processing_started_at** cannot stand in for `processed_at`.

### Exercise 2 — Evaluating Per-Stage SLAs

Receive SLA ≤5 minutes, process SLA ≤3 minutes, end-to-end SLA ≤8 minutes. An event has timestamps 10:00, 10:07, 10:08. Does the event pass each SLA? If a report only states “timeliness PASS,” what is hidden?

### Exercise 3 — Handling Pending Events

A source event occurs at 10:00, is received at 10:03, and has not finished processing. At `checked_at` = 10:05 and 10:12, classify the **3-minute process SLA** and **8-minute E2E SLA**. Use the exact boundary operators.

### Exercise 4 — Tracing Negative Latency

An event records `event_at` = 10:05, `received_at` = 10:04, `processed_at` = 10:06. What numbers do the three subtractions produce? Which metrics should be UNKNOWN instead of PASS? List the causes to verify.

### Exercise 5 — Missing Denominator

The source has 1,000 `event_id`s; landing receives 900, and 890 finish processing. Of the 890 processed events, 880 meet the processing SLA. Can we claim “98.88% of all source events were processed on time”? Compute the rate over the completed set and state what is needed to measure the SLA across **all 1,000**.

### Exercise 6 — Switching Reporting Windows

An event occurs at 23:59 on 05/11, enters landing at 00:03 on 06/11, and is processed at 00:06 on 06/11. Identify which day it belongs to when aggregating by event time, ingestion time, and processing time, along with the risk of using ingestion time instead of event time in a revenue report.

### Exercise 7 — Defining Monitoring Rules

Design three metrics—**RECEIVE_WITHIN_SLA**, **PROCESS_WITHIN_SLA**, and **END_TO_END_WITHIN_SLA**—for a pipeline whose source provides an outbox. Specify timestamp fields, eligible set, P/F/Q, pending handling, rule version, overdue actions, and how history is preserved after backfill.

### Answers and Hints

1. **event_at = 09:00**, **received_at = 09:06**, **processed_at = 09:12**. Receive latency **6 minutes**, post-receipt processing **6 minutes**, end-to-end **12 minutes**. Worker start at 09:07 is only a secondary mark to separate queue wait time from execution time.
2. Receive **FAIL** (7>5); process **PASS** (1≤3); end-to-end **PASS** (8≤8). Reporting only an overall PASS hides the slow ingestion issue.
3. **At 10:05:** receipt exists, processing pending for only 2 minutes → **UNKNOWN_PENDING_PROCESSING**; E2E pending 5 minutes → **UNKNOWN_PENDING_E2E**. **At 10:12:** processing pending 9 minutes → **FAIL_OVERDUE_PROCESSING**; E2E pending 12 minutes → **FAIL_OVERDUE_E2E**. At the exact deadline instant, pending is not automatically FAIL.
4. By arithmetic subtraction: receive lag **−1 minute**, processing lag **2 minutes**, E2E lag **1 minute**. However, receive and E2E should be **UNKNOWN_TIME_ORDER** due to anomalous event ordering. Check clocks, offsets, `event_at` semantics, keys, and timestamp sources.
5. Among the 890 completed events, the pass rate over that verified subset is **880/890 ≈ 98.88%**. To report over the **1,000 expected events**, reconcile the remaining 110 events by receive/process state, deadline, FAIL/UNKNOWN, and `checked_at`. Do not present the 890-based rate as the rate for the entire source, nor treat the 900−890 pending items as passing.
6. **Event time: 05/11**; ingestion time and processing time: **06/11**. Using receipt date instead of occurrence date understates revenue on 05/11 and inflates 06/11.
7. Example: grain **event_id**, expected population from **source outbox**, fixed `checked_at`, receive SLA ≤5 min, process SLA ≤3 min, E2E SLA ≤8 min. PASS when proven on time, FAIL when completed late or pending past deadline, UNKNOWN when timestamps are missing or still pending within limit. Store PASS/FAIL/UNKNOWN, expected source count, timestamps, watermark, source snapshot, rule version, reason codes, and post-backfill revisions.

## 11. Checklist Before Publishing Timeliness Metrics

- [ ] Identified the **consumer, decision, business event, and grain**.
- [ ] Documented **event_at, received_at, and processed_at** separately along with their start/end boundaries.
- [ ] Have a **source outbox/manifest** to count events that have not arrived at landing.
- [ ] Selected the **event-time / ingestion-time / processing-time window** appropriate to the question.
- [ ] Published the **SLA, boundary operator, timezone, and `checked_at`**.
- [ ] Separated **receive lag, process lag, and end-to-end lag** and classified each SLA individually.
- [ ] Handled **NULL, reversed, skewed, future, and offset-less timestamps** without turning them into PASS.
- [ ] Classified **PASS, FAIL, and UNKNOWN**, ensuring pending items before deadline are not marked as completed on time.
- [ ] Measured **volume/coverage/quarantine/replay** alongside timeliness rates.
- [ ] Established policies for **watermarks, grace periods, late events, provisional/final states, and backfills**.
- [ ] Handled **duplicate `event_id`s, out-of-order arrivals, processing attempts, and idempotency** per contract.
- [ ] Defined **owner, severity, alerts, investigation workflow**, and actions for each failure stage.
- [ ] Stored **metric version, source snapshot, numerator/denominator, result history, and revisions**.
- [ ] Confirmed that **timeliness does not replace completeness, validity, accuracy, consistency, or uniqueness**.

**Conclusion:** To evaluate whether data is timely, you must first know **when the event occurred, when the data was received, and when processing finished**. Three timestamps give rise to three latency metrics with distinct causes and SLAs. Combining expected-event reconciliation, trustworthy timestamps, PostgreSQL/Java, watermarks, and evaluation history enables DATA_QUALITY to pinpoint bottlenecks accurately, avoid hiding lost or late records, and deliver metrics safe for business decisions.
