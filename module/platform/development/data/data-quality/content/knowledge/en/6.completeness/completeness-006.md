# Detecting Missing Partitions and Time-Series Gaps

In **DATA_QUALITY**, a table can have every field populated, every value valid, and zero duplicate keys, yet still **miss an entire day of data**. If you only compute the NULL rate across received rows, the system may report "100% complete" even though several partitions never arrived. The same happens in time series: arrived records are valid, yet **expected time windows never appear**.

This lesson in the **Completeness** chapter shows how to determine **expected partitions or time slots**, compare them against observed data, distinguish true missingness from unreached deadlines or validly empty periods, and measure and monitor them using **SQL/Java**. These techniques complement data profiling, rule checks, anomaly detection, and pipeline error handling.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **missing values in a record**, **missing records**, **missing partitions**, and **gaps in a time series**.
2. Build an **expected** set from schedules, manifests, source keys, or SLA commitments rather than inspecting only received data.
3. Classify partitions as **not due yet**, **missing delivery evidence**, **received with mismatched row count**, or **completely reconciled**.
4. Use PostgreSQL to find missing partitions via expected/observed joins and detect contiguous missing time intervals using `generate_series` and window functions.
5. Write Java 17 to verify daily completeness and produce structured monitoring outputs.
6. Set consistent denominators, grace periods, and cutoff times; avoid false alerts from non-operating periods, late arrivals, timezone drift, or data reloads.

## 2. Completeness Has Multiple Levels

| Level | Question | Example | Required Evidence |
|---|---|---|---|
| **Field completeness** | Was a required value provided? | PAID order missing `customer_id` | Field list and mandatory conditions |
| **Record completeness** | Did all expected entities/events arrive? | 3 of 100 confirmed source transactions missing | ID list or counters from an independent source |
| **Partition completeness** | Were all required dates/hours/regions received and sealed? | Warehouse missing Dec 03 partition | Schedule and receipt/manifest/physical evidence |
| **Temporal completeness** | Are all time instants or intervals that should have data covered? | No heartbeat in two consecutive hour slots | Expected frequency, operating schedule, watermark |

These levels do not substitute for one another. A partition **existing** does not prove all rows arrived. Conversely, a day with **0 real events** is not necessarily a missing partition; if the contract requires sending **a receipt even when row count is 0**, a missing receipt is still a delivery failure.

**Core principle:** to detect what **did not appear**, you must first define what **was supposed to appear**.

## 3. Physical Partitions and Logical Partitions Differ

A system may partition by:

- **Event date:** `event_date` or `event_at`, serving business reporting.
- **Ingestion date:** `ingestion_date`, serving batch management and pipeline lineage.
- **Hour or region:** `hour`, `region`, `tenant_id`; possibly a composite partition key.
- **Storage layout:** object storage directories, Hive/Delta/Iceberg partitions, or PostgreSQL declarative partitions.

For example, the path `orders/business_date=2026-12-03/` may **not exist** in object storage while Dec 03 event rows sit in staging or were misloaded under another date. That is **missing physical partition evidence**, not necessarily total event loss. Conversely, an existing directory containing **0 rows** does not confirm that day's data is complete.

To diagnose accurately, verify three separate forms of evidence:

1. **Metadata / existence:** has the partition been created or registered?
2. **Completion:** did the producer or pipeline emit a period-close signal, success marker, or manifest?
3. **Content:** do row counts, ID lists, checksums, or control totals match a trusted source?

Never treat having a directory or at least one record as the sole definition of "complete data".

## 4. Building the Expected Partition Set

Suppose orders are delivered every **business date**. Before comparing, define:

| Component | Example | Reason |
|---|---|---|
| **Dataset** | orders | Target dataset to monitor |
| **Partition key** | `business_date` | Avoid confusing with ingestion date |
| **Timezone** | `Asia/Ho_Chi_Minh` | Convert timestamps to business date |
| **Window** | `[2026-12-01, 2026-12-08)` | Covers 7 days Dec 01–07 |
| **Expected schedule** | Every day, including holidays | Every day requires a receipt |
| **Due time** | 08:00 next day (+07) | Conclude missing only after deadline |
| **As-of / `evaluated_at`** | 09:00 on 2026-12-08 (+07) | Snapshot used for scoring |
| **Reference source** | Source-published manifest | Authoritative source of expected row counts |
| **Late-data policy** | On post-cutoff arrival, emit new version or mark late | Avoid silently altering published reports |

The expected set can come from a schedule and a **delivery manifest** holding `partition_date`, `expected_rows`, source version, and batch ID. If the source cannot commit row counts, you can still measure **receipt presence/absence**, though not content completeness.

### 4.1. Not Every Day Must Have Data

If a source operates only **Monday through Friday**, Saturday and Sunday are absent from the expected set unless the contract mandates heartbeats or empty receipts. If a store operates only when orders occur, zero-transaction periods may be completely valid.

You need authoritative evidence for active periods, such as:

- Production calendar / trading days / shift schedules.
- Expected partition list from orchestration.
- Producer manifests.
- Total emitted events from source logs or an independent transactional system.
- Mandatory heartbeat signals at an agreed cadence.

Without a reliable expected set, findings are only **missing candidates**, not proof of confirmed data loss.

## 5. Classify States Rather Than Labeling Missing Immediately

Suppose each daily partition is due by **08:00 the next day**, accepts late data up to a defined mark, and requires a finalized receipt. Useful states include:

| State | Illustrative Condition | Operational Meaning |
|---|---|---|
| **NOT_DUE** | Due time for that date has not passed | Cannot conclude missing yet; monitor progress only |
| **MISSING_RECEIPT** | Past due, yet no completed receipt visible by `evaluated_at` | No delivery evidence; check producer, scheduler, storage |
| **COUNT_MISMATCH** | Receipt exists, yet loaded rows differ from manifest rows | May be missing, extra, or duplicate; reconcile ID list |
| **COMPLETE** | Completed receipt exists, row counts match, required controls pass | Complete to the **defined level of evidence** |
| **UNKNOWN** | Schedule, reference source, or closing state cannot be determined | Insufficient basis to conclude |

**`COUNT_MISMATCH`** does not automatically mean "missing"; receiving more than expected may be duplicates or out-of-scope data. Even **`COUNT_MATCH`** can have two datasets with equal row counts yet different IDs, so "COMPLETE" must state the reconciliation method used. For financial data, require **transaction ID matching** or **checksums/control totals** rather than row counts alone.

### 5.1. Timing Rules

Deadline and observation time are two distinct timestamps. Example:

- Event date Dec 07 ends at **Dec 08 00:00 +07**.
- Receipt deadline is **Dec 08 08:00 +07**.
- Evaluation job runs at **Dec 08 09:00 +07**.

Evaluating at 07:30 without a receipt **cannot be called overdue missing**. If a receipt closes at 08:20, it **has arrived**, yet violated the timeliness SLA by 20 minutes. A partition can be **complete in content** while **untimely**. Both DATA_QUALITY dimensions must be scored separately.

## 6. Practical Scenario: Seven Order Partitions

Suppose the source confirms daily row counts, and the contract requires **a receipt even on days with 0 orders**. Observed at **09:00 on 2026-12-08**:

| Business Date | Expected Source Rows | Receipt Present? | Loaded Rows | Receipt Sealed Time | Conclusion |
|---|---:|---|---:|---|---|
| Dec 01 | 12 | Yes | 12 | Dec 02 07:15 | COMPLETE |
| Dec 02 | 10 | Yes | 10 | Dec 03 07:30 | COMPLETE |
| Dec 03 | 8 | No | — | — | MISSING_RECEIPT |
| Dec 04 | 11 | Yes | 11 | Dec 05 07:25 | COMPLETE |
| Dec 05 | 0 | Yes | 0 | Dec 06 07:20 | COMPLETE: valid empty day |
| Dec 06 | 9 | No | — | — | MISSING_RECEIPT |
| Dec 07 | 10 | Yes | 7 | Dec 08 08:20 | COUNT_MISMATCH; late receipt |

Conclusions from the sample data:

- There are **7** daily partitions in the expected schedule.
- **5/7 = 71.43%** of partitions have an observed receipt.
- **4/7 = 57.14%** of partitions pass the contracted count control.
- Source expects **60** rows total; receipts report **40** rows. The count reconciliation ratio is **40/60 = 66.67%**.
- **Dec 03 and Dec 06** lack receipts; **Dec 07** has a receipt yet is short by **3 rows**.
- **Dec 05** is a valid partition with 0 rows. Never flag it as missing just because a data table query sees zero rows.

The 40/60 ratio is a **count reconciliation ratio**, and does not automatically prove 66.67% of exact rows arrived. Duplicates could mask missing rows. For stronger assurance, reconcile **transaction keys, ID sets, checksums, or business control totals**.

## 7. PostgreSQL Practice: Finding Missing Dates with `LEFT JOIN`

The example simulates both tables inside CTEs:

- `expected`: source schedule requiring delivery and expected row counts.
- `observed`: receipts with date, actual loaded rows, and completion timestamp.
- `params`: evaluation timestamp.

The output contains **one row per expected partition**, including dates absent from `observed`. PostgreSQL uses `timestamptz` with explicit offsets to prevent cutoff ambiguity.

~~~sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-12-08 09:00:00+07' AS evaluated_at
),
expected (partition_date, expected_rows, due_at) AS (
    VALUES
        (DATE '2026-12-01', 12, TIMESTAMPTZ '2026-12-02 08:00:00+07'),
        (DATE '2026-12-02', 10, TIMESTAMPTZ '2026-12-03 08:00:00+07'),
        (DATE '2026-12-03',  8, TIMESTAMPTZ '2026-12-04 08:00:00+07'),
        (DATE '2026-12-04', 11, TIMESTAMPTZ '2026-12-05 08:00:00+07'),
        (DATE '2026-12-05',  0, TIMESTAMPTZ '2026-12-06 08:00:00+07'),
        (DATE '2026-12-06',  9, TIMESTAMPTZ '2026-12-07 08:00:00+07'),
        (DATE '2026-12-07', 10, TIMESTAMPTZ '2026-12-08 08:00:00+07')
),
observed (partition_date, loaded_rows, sealed_at) AS (
    VALUES
        (DATE '2026-12-01', 12, TIMESTAMPTZ '2026-12-02 07:15:00+07'),
        (DATE '2026-12-02', 10, TIMESTAMPTZ '2026-12-03 07:30:00+07'),
        (DATE '2026-12-04', 11, TIMESTAMPTZ '2026-12-05 07:25:00+07'),
        (DATE '2026-12-05',  0, TIMESTAMPTZ '2026-12-06 07:20:00+07'),
        (DATE '2026-12-07',  7, TIMESTAMPTZ '2026-12-08 08:20:00+07')
),
classified AS (
    SELECT
        e.partition_date, e.expected_rows, e.due_at,
        o.loaded_rows, o.sealed_at,
        CASE
            WHEN p.evaluated_at < e.due_at THEN 'NOT_DUE'
            WHEN o.partition_date IS NULL
                OR o.sealed_at IS NULL
                OR o.sealed_at > p.evaluated_at THEN 'MISSING_RECEIPT'
            WHEN o.loaded_rows IS NULL THEN 'UNKNOWN'
            WHEN o.loaded_rows <> e.expected_rows THEN 'COUNT_MISMATCH'
            ELSE 'COMPLETE'
        END AS dq_state
    FROM expected AS e
    LEFT JOIN observed AS o USING (partition_date)
    CROSS JOIN params AS p
)
SELECT
    partition_date,
    expected_rows,
    loaded_rows,
    dq_state,
    CASE
        WHEN sealed_at IS NOT NULL AND sealed_at > due_at
            THEN TRUE
        WHEN sealed_at IS NOT NULL
            THEN FALSE
        ELSE NULL
    END AS receipt_late
FROM classified
ORDER BY partition_date;
~~~

Key output: **Dec 03 and Dec 06 → `MISSING_RECEIPT`**; **Dec 07 → `COUNT_MISMATCH`, `receipt_late = true`**; the remaining four dates are **`COMPLETE`**, including **Dec 05 with 0 rows**.

**Limitations of this SQL check:** it detects **missing receipts in the control table**, not whether physical storage objects or partitions are completely absent. To confirm physical partition loss, compare the metastore, storage listing, or PostgreSQL catalog partition list against **expected partition names and ranges**. When a receipt has not closed yet, distinguish **partially loaded records** from zero data.

### 7.1. Aggregating Metrics with the Correct Denominator

Reusing the `classified` CTE above, replace the final `SELECT` with:

~~~sql
SELECT
    COUNT(*) AS expected_partitions,
    COUNT(*) FILTER (
        WHERE sealed_at IS NOT NULL
    ) AS observed_receipts,
    COUNT(*) FILTER (
        WHERE dq_state = 'COMPLETE'
    ) AS complete_partitions,
    COUNT(*) FILTER (
        WHERE dq_state = 'MISSING_RECEIPT'
    ) AS missing_receipts,
    COUNT(*) FILTER (
        WHERE dq_state = 'COUNT_MISMATCH'
    ) AS count_mismatches,
    SUM(expected_rows) AS expected_total_rows,
    SUM(COALESCE(loaded_rows, 0)) AS reported_loaded_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE dq_state = 'COMPLETE'
        ) / NULLIF(
            COUNT(*) FILTER (WHERE dq_state <> 'NOT_DUE'), 0
        ), 2
    ) AS partition_complete_pct
FROM classified;
~~~

On the post-due sample data, output is: **expected_partitions = 7**, **observed_receipts = 5**, **complete_partitions = 4**, **missing_receipts = 2**, **count_mismatches = 1**, **expected_total_rows = 60**, **reported_loaded_rows = 40**, **partition_complete_pct = 57.14**.

In production, the rate denominator includes only **partitions that are due and have evidence to conclude**. If the expected schedule is untrusted or the source has not published manifests, add an `UNKNOWN` state rather than marking every quiet day as lost. The rate formula and handling of `NOT_DUE`/`UNKNOWN` must be documented in the *metric contract*.

**Note on as-of:** the detail query would display `loaded_rows` from receipts sealed after `evaluated_at` if the current table reflects later arrivals. For accurate historical reporting, query **receipt snapshots/versions as of evaluation time** and exclude unseen receipts from numerators and loaded row totals. The sample query evaluates after the illustrative receipts arrived.

## 8. Detecting Gaps in Time Series

Not every system partitions by day. A device may emit a heartbeat every **hour**, a payment system may emit a file every **15 minutes**, or a log source may require a minimum **event cadence**. To detect gaps, define:

- **Time slot unit:** per minute, 5 minutes, hour, day, or business shift.
- **Expected slot set:** all slots or only operating hours.
- **Condition for a slot to be populated:** at least one event, a heartbeat, or expected event volume?
- **Evaluation time / grace period:** when is a slot confirmed truly unreceived?
- **Clock basis:** event time vs. ingestion time; timezone and boundary alignment.

For example, a device is contracted to send **at least one heartbeat per hour** across **[00:00, 08:00)** on 2026-12-07 Vietnam time.

| Expected Slot | Heartbeat Present in Slot? |
|---|---|
| [00:00, 01:00) | Yes, at 00:12 |
| [01:00, 02:00) | Yes, at 01:17 |
| [02:00, 03:00) | **No** |
| [03:00, 04:00) | **No** |
| [04:00, 05:00) | Yes, at 04:05 |
| [05:00, 06:00) | Yes, at 05:58 |
| [06:00, 07:00) | **No** |
| [07:00, 08:00) | Yes, at 07:03 |

There are **8** expected slots, **5** populated slots, and **3** missing slots, so **slot coverage = 5/8 = 62.5%**. The two contiguous gap runs are **[02:00, 04:00)** (two hours) and **[06:00, 07:00)** (one hour).

This measures only **hourly heartbeat coverage**. If a source emits events only when transactions happen, silent intervals **cannot automatically be called missing**; you need a heartbeat commitment or source schedule to conclude.

## 9. PostgreSQL Practice: Finding Contiguous Missing Intervals

This example uses **PostgreSQL 14+** with `generate_series` to build slots and `date_bin` to bucket events. Timestamps use `+07` and include only events ingested by `evaluated_at`.

~~~sql
WITH limits AS (
    SELECT
        TIMESTAMPTZ '2026-12-07 00:00:00+07' AS start_at,
        TIMESTAMPTZ '2026-12-07 08:00:00+07' AS end_at,
        TIMESTAMPTZ '2026-12-07 10:00:00+07' AS evaluated_at
),
heartbeats (event_at, ingested_at) AS (
    VALUES
        (TIMESTAMPTZ '2026-12-07 00:12:00+07',
         TIMESTAMPTZ '2026-12-07 00:13:00+07'),
        (TIMESTAMPTZ '2026-12-07 01:17:00+07',
         TIMESTAMPTZ '2026-12-07 01:18:00+07'),
        (TIMESTAMPTZ '2026-12-07 04:05:00+07',
         TIMESTAMPTZ '2026-12-07 04:06:00+07'),
        (TIMESTAMPTZ '2026-12-07 05:58:00+07',
         TIMESTAMPTZ '2026-12-07 05:59:00+07'),
        (TIMESTAMPTZ '2026-12-07 07:03:00+07',
         TIMESTAMPTZ '2026-12-07 07:04:00+07')
),
expected AS (
    SELECT
        generate_series(
            p.start_at,
            p.end_at - INTERVAL '1 hour',
            INTERVAL '1 hour'
        ) AS slot_at
    FROM limits AS p
),
observed AS (
    SELECT DISTINCT
        date_bin(
            INTERVAL '1 hour', h.event_at, p.start_at
        ) AS slot_at
    FROM heartbeats AS h
    CROSS JOIN limits AS p
    WHERE h.event_at >= p.start_at
      AND h.event_at < p.end_at
      AND h.ingested_at <= p.evaluated_at
),
missing AS (
    SELECT e.slot_at
    FROM expected AS e
    LEFT JOIN observed AS o USING (slot_at)
    WHERE o.slot_at IS NULL
),
runs AS (
    SELECT
        slot_at,
        slot_at - (
            ROW_NUMBER() OVER (ORDER BY slot_at)::integer
            * INTERVAL '1 hour'
        ) AS run_key
    FROM missing
)
SELECT
    MIN(slot_at) AS gap_start,
    MAX(slot_at) + INTERVAL '1 hour' AS gap_end_exclusive,
    COUNT(*) AS missing_slots
FROM runs
GROUP BY run_key
ORDER BY gap_start;
~~~

Expected output displayed in Vietnam time:

| gap_start | gap_end_exclusive | missing_slots |
|---|---|---:|
| 2026-12-07 02:00 +07 | 2026-12-07 04:00 +07 | 2 |
| 2026-12-07 06:00 +07 | 2026-12-07 07:00 +07 | 1 |

**How gap-grouping works:** across contiguous missing slots, `slot_at - row_number * interval '1 hour'` stays constant. Whenever the sequence jumps over a populated slot, the grouping key shifts; thus `GROUP BY run_key` isolates each contiguous run.

For long windows spanning months, maintain an indexed **calendar / expected-slots table** instead of generating huge series on every dashboard query. For 15-minute slots, update **slot generation, run grouping, and bucketing** consistently to 15 minutes; never mismatch units across steps.

**Note:** `date_bin` aligns by **origin** and uniform absolute duration steps. If the business uses shift calendars or timezones with daylight saving transitions, generate expected slots from a **business calendar** or normalized absolute timestamps. Never assume every local day is exactly 24 hours.

### 9.1. Measuring Gaps Between Consecutive Events Alone Is Not Enough

You can use `LAG(event_at)` to measure spacing between consecutive heartbeats. However:

- Two events 90 minutes apart **do not prove a missed slot** if the contract only requires one event every two hours.
- Two events 59 minutes apart can straddle opposite ends of two slots while another slot elsewhere in the window goes unobserved.
- Missing data at the **start or end of a window** cannot be detected solely from gaps between present events.
- If one slot holds 100 events and the next holds zero, **high total event volume** cannot compensate for the missing slot coverage.

Thus `LAG` helps measure **inter-arrival outages**, yet confirming **missing slots** requires comparing against the expected schedule. A max-gap threshold between heartbeats can be added as a **separate rule**, never confused with per-slot coverage.

## 10. Java 17 Practice: Reconciling Daily Partitions

This Java example implements the **same schedule and row counts** as Section 6. To focus on reconciliation, it assumes completed receipts prior to `evaluated_at` have already been fetched and all seven days are past due. In production, filter by `sealed_at`, `due_at`, and late-data policies before feeding this structure.

~~~java
import java.time.LocalDate;
import java.util.Map;
import java.util.Locale;

public final class PartitionCompletenessExample {
    enum State {
        COMPLETE, MISSING_RECEIPT, COUNT_MISMATCH
    }

    static State check(
            LocalDate day,
            Map<LocalDate, Integer> expectedRows,
            Map<LocalDate, Integer> receiptRows) {

        if (!expectedRows.containsKey(day)) {
            throw new IllegalArgumentException(
                "Day is outside expected schedule");
        }
        if (!receiptRows.containsKey(day)) {
            return State.MISSING_RECEIPT;
        }
        int actual = receiptRows.get(day);
        int expected = expectedRows.get(day);
        if (actual < 0 || expected < 0 || actual != expected) {
            return State.COUNT_MISMATCH;
        }
        return State.COMPLETE;
    }

    public static void main(String[] args) {
        Map<LocalDate, Integer> expected = Map.of(
            LocalDate.of(2026, 12, 1), 12,
            LocalDate.of(2026, 12, 2), 10,
            LocalDate.of(2026, 12, 3), 8,
            LocalDate.of(2026, 12, 4), 11,
            LocalDate.of(2026, 12, 5), 0,
            LocalDate.of(2026, 12, 6), 9,
            LocalDate.of(2026, 12, 7), 10
        );
        Map<LocalDate, Integer> observedReceipts = Map.of(
            LocalDate.of(2026, 12, 1), 12,
            LocalDate.of(2026, 12, 2), 10,
            LocalDate.of(2026, 12, 4), 11,
            LocalDate.of(2026, 12, 5), 0,
            LocalDate.of(2026, 12, 7), 7
        );

        int partitions = 0;
        int received = 0;
        int complete = 0;
        int expectedTotal = 0;
        int receivedTotal = 0;

        for (LocalDate day = LocalDate.of(2026, 12, 1);
             day.isBefore(LocalDate.of(2026, 12, 8));
             day = day.plusDays(1)) {

            State state = check(day, expected, observedReceipts);
            partitions++;
            expectedTotal += expected.get(day);

            // containsKey distinguishes a valid 0-row receipt
            // from a day with no receipt in the Map.
            if (observedReceipts.containsKey(day)) {
                received++;
                receivedTotal += observedReceipts.get(day);
            }
            if (state == State.COMPLETE) {
                complete++;
            }
            System.out.println(day + " " + state);
        }

        System.out.printf(Locale.ROOT,
            "expected_partitions=%d receipts=%d complete=%d%n",
            partitions, received, complete);
        System.out.printf(Locale.ROOT,
            "receipt_coverage=%.2f%% complete_pct=%.2f%% " +
            "expected_rows=%d received_rows=%d%n",
            100.0 * received / partitions,
            100.0 * complete / partitions,
            expectedTotal, receivedTotal);
    }
}
~~~

Expected summary output:

~~~text
expected_partitions=7 receipts=5 complete=4
receipt_coverage=71.43% complete_pct=57.14% expected_rows=60 received_rows=40
~~~

**Technical note:** `Map.containsKey(day)` separates **a date with a 0-row receipt** from **a date missing any receipt**. Checking `getOrDefault(day, 0) == 0` would conflate both cases and trigger false alerts.

When scaling to multiple sources, use objects carrying full `partition_date`, `expected_rows`, `observed_rows`, `sealed_at`, `source_version`, `snapshot_id`; model `NOT_DUE`, `UNKNOWN`, and unexpected-data errors separately. Avoid `int` sums when row counts can grow large; use `long` or safe numeric types.

## 11. From Detection to Pipeline Remediation

A structured monitoring workflow includes:

~~~mermaid
flowchart TD
    A["Schedule and source manifest: expected partitions/slots"] --> C["Align timezone, window, due_at, evaluated_at"]
    B["Receipts, catalog, file listing, loaded events"] --> C
    C --> D{"Past delivery deadline?"}
    D -- "Not yet" --> P["NOT_DUE / monitor progress"]
    D -- "Yes" --> E{"Arrival and period-close evidence?"}
    E -- "No" --> M["MISSING_RECEIPT / inspect source and storage"]
    E -- "Yes" --> F{"Row counts, IDs, required checksums match?"}
    F -- "No" --> I["COUNT_MISMATCH / reconcile and fix"]
    F -- "Yes" --> G["COMPLETE per contract"]
    M --> R["Persist outcome with reason code"]
    I --> R
    G --> R
    P --> R
    R --> H["Track trends, alert, versioned backfill"]
~~~

Concrete action steps:

1. **Verify expected source:** was delivery truly required for that date/hour? Were there holidays, maintenance, or closed shifts?
2. **Check pipeline progress:** did the producer emit a manifest, did the connector error out, is data stuck in staging or committed?
3. **Reconcile content:** verify row counts, business keys, checksums, sequence ranges, or batch-end markers.
4. **Classify root cause:** legitimately zero events, producer didn't send, network failure, parse failure, wrong partition key, late delivery, lost data, or duplicate load.
5. **Remediate:** request partition resend, run controlled backfill, fix date mapping, or confirm an empty day with evidence.
6. **Monitor post-fix:** recompute with identical scope and version; if a `FINAL` result already exists, issue a replacement result version with explanation.

**Never auto-create an "empty" partition to mask missingness**, unless the source provides authoritative proof of zero events and policy allows it. Creating an empty partition without reconciling counts can trick dashboards into showing recovery.

### 11.1. Late Data and Backfill

If a source allows 90 minutes past period end, configure `finalize_at` and a provisional status. Events arriving after finalization may:

- Be isolated and logged as **late arrival**.
- Be incorporated into a new **RESTATED** version after reconciliation.
- Trigger re-evaluation of affected windows while preserving publication history.

Store **event time** and **ingestion time** separately; ingestion date Dec 08 may hold Dec 07 events. Checking partitions solely by ingestion date may report "Dec 08 complete" while business date Dec 07 remains incomplete.

## 12. Designing Explainable Metrics and Alerts

| Metric | Definition | What to Disclose |
|---|---|---|
| **Receipt coverage** | Partitions with receipts / due partitions | Are receipts reliable? Are empty days sent? |
| **Partition complete rate** | Partitions passing all required checks / due eligible partitions | Does the check include counts, IDs, checksums, or only metadata? |
| **Missing partition count** | Due partitions missing receipts/storage evidence | Separate missing metadata from lost data |
| **Missing slot rate** | Expected slots missing required data / total due expected slots | Non-operating hours must be excluded cleanly |
| **Longest gap** | Length of longest contiguous run of missing slots | Hours/minutes unit and expected condition |
| **Count reconciliation difference** | `observed_rows - expected_rows` per period | Negative suggests missing; positive suggests extra or duplicate |
| **Late partition count** | Receipts arriving after `due_at` | Primarily a **timeliness** metric; report separately |

A practical alerting scheme distinguishes:

- **CRITICAL:** missing partition in a mandatory period feeding finance/reconciliation.
- **HIGH:** multiple consecutive missing partitions or large row-count discrepancies.
- **WARNING:** short-lived single missed heartbeat slot, or data still within waiting grace.
- **UNKNOWN:** expected schedule or source evidence not yet verified.

These severity tiers are **design examples** requiring data owner sign-off based on business impact, SLA, and investigation cost. For time series, monitor both **total missing slots** and **longest contiguous gap**: three scattered missed slots differ operationally from a three-slot contiguous outage, even at the same missing percentage.

When dashboards compare across days, compare only windows sharing **the same expected definition, timezone, grace period, closing status, and source version**. When zero partitions are due, rate is **N/A**—never assign 100%.

## 13. Common Pitfalls

| Misconception | Why It Fails | How to Handle |
|---|---|---|
| "Zero NULLs means 100% complete" | Blind to rows/partitions that never arrived | Use an expected set independent of received data |
| "No directory means all events were lost" | Data may sit in staging or under wrong partition key | Check receipts, catalog, source records |
| "Partition exists means data is complete" | Partition may be empty or partially loaded | Reconcile counts/IDs/checksums |
| "A 0-row day is an error" | Zero-transaction days can be valid | Confirm manifest and operating calendar |
| "Today has no data yet so it's missing" | Period may not be due yet | Use `due_at`, `evaluated_at`, and `NOT_DUE` status |
| "Silent periods are always lost events" | Source may not commit to continuous emission | Require confirmed heartbeat/expected schedule |
| "Observed row count equals expected is enough" | Duplicates can mask dropped rows | Match IDs, ranges, or checksums |
| "Rerunning old dates must yield identical results" | Backfills/late arrivals change source/target state | Snapshots, `result_version`, and `RESTATED` state |
| "Conflating event date with ingestion date" | Shifts late events onto wrong day | Explicitly state metric `time_basis` |
| "One alert for every failure mode" | Fails to separate not due, missing receipt, and content errors | Record explicit state and `reason_code` |

## 14. Practice Exercises

A payment pipeline sends one receipt per hour over **[08:00, 14:00)** on 2026-12-10 in Vietnam time. All six slots are mandatory, even with zero payments. Receipt deadline is **20 minutes after each slot ends**; evaluation runs at **14:30**. Status:

| Slot | Receipt Received? | Expected Rows | Received Rows | Receipt Sealed At |
|---|---|---:|---:|---|
| [08:00, 09:00) | Yes | 5 | 5 | 09:12 |
| [09:00, 10:00) | No | 7 | — | — |
| [10:00, 11:00) | No | 4 | — | — |
| [11:00, 12:00) | Yes | 0 | 0 | 12:05 |
| [12:00, 13:00) | Yes | 8 | 6 | 13:08 |
| [13:00, 14:00) | Yes | 5 | 5 | 14:25 |

**Tasks**

1. Identify the two slots missing receipts and the length of the longest contiguous gap.
2. Compute **receipt coverage** and **complete partition/slot rate** among slots due as of 14:30.
3. Should an error be raised on slot `[11:00, 12:00)` because row count is 0?
4. Slot `[13:00, 14:00)` has complete data, yet which SLA did it miss?
5. If `[09:00, 10:00)` has no receipt at **10:10**, can you immediately alert overdue `MISSING_RECEIPT`?
6. What are total expected rows and total received rows? Why can't you conclude from those two totals alone that every transaction loaded properly?
7. Propose six metadata fields to persist per run so evaluations stay reproducible even after backfill.

### Suggested Answers

1. Missing receipts at **[09:00, 10:00)** and **[10:00, 11:00)**. Longest contiguous gap is **[09:00, 11:00)**, **2 hours** long.
2. **4/6 = 66.67%** of slots have receipts. Content completeness by row count: slots 08–09, 11–12, and 13–14 give **3/6 = 50%**. Slot 12–13 has a count mismatch, and two other slots lack receipts.
3. **No**, if the manifest confirms 0 transactions and the receipt sealed cleanly; this is a valid empty slot.
4. Receipt sealed at **14:25**, **5 minutes** late past the **14:20** deadline; record a separate **timeliness** breach.
5. **No**; that slot's deadline is **10:20**, so at 10:10 its state is still **NOT_DUE**.
6. Expected **5 + 7 + 4 + 0 + 8 + 5 = 29 rows**; receipts show **5 + 0 + 6 + 5 = 16 rows**. You must compare **IDs or checksums** to know which exact rows are missing/duplicated; total counts do not prove each transaction arrived properly.
7. Examples: **`dataset`, `partition_key`, `timezone`, `window_start/end`, `expected_source`, `expected_count`, `observed_count`, `due_at`, `sealed_at`, `evaluated_at`, `source_snapshot`, `rule_version`, `metric_version`, `result_version`, `status`, and `reason_code`**.

## 15. Takeaways

- Detecting missing partitions or time-series gaps must start from a trustworthy **expected set**.
- **Missing receipt**, **content mismatch**, **valid empty day**, and **not yet due** are distinct states.
- Use **`LEFT JOIN` / anti-join** to find unobserved expected partitions; use **`generate_series` + time bucketing + window functions** to detect contiguous runs of missing slots.
- A single partition can be **complete yet late**. Measure **completeness** and **timeliness** separately.
- Every metric needs clear **denominator, window, timezone, evaluation timestamp, reconciliation method, and data version**.

In `DATA_QUALITY`, partition- and time-series-level completeness checks catch **data that never reached the system**—something NULL or format checks on existing rows cannot see. Combining expected schedules, receipts, source data, and SQL/Java reconciliation creates a verifiable foundation for alerting, backfilling, and pipeline recovery.
