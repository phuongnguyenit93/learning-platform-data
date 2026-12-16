# Setting Timeliness Thresholds by Business Calendar and Source Cycle

A transaction stream updating every 15 minutes may need an immediate alert after a 10-minute delay. Yet an accounting source that delivers files only on the **next business day** should not be flagged late throughout Saturday and Sunday. Conversely, “outside business hours” cannot excuse an outage on a service committed to operate **24/7**. Therefore, timeliness thresholds must be paired with **business calendars, emission rhythms, time zones, consumption deadlines, and approved exceptions**, rather than a single fixed number of minutes.

This lesson belongs to the **Timeliness** chapter of the **DATA_QUALITY** module. In this module, data quality is assessed across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**; learners practice data profiling, defining rules and metrics, anomaly detection, error-record handling, pipeline monitoring, and SQL/Java controls. The focus here is turning business commitments like *“hourly during operating shifts”* or *“before 09:00 next business day”* into **computable, measurable, auditable timestamps**.

> **Principle:** Never apply one latency threshold to all sources. Define **when the source must publish**, **when consumers must receive complete data**, **which calendar governs**, and **what evidence proves completion**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **latency**, **freshness**, **update cadence**, and **per-slot deadline adherence** when establishing SLAs/SLOs.
2. Design per-source time contracts including **IANA time zone, working hours, holidays, cycles, cutoffs, grace periods, and effective dates**.
3. Translate business calendars into **expected slots** and exact `deadline_at` timestamps so missed periods are caught even when no job ran.
4. Distinguish **wall-clock elapsed time** from **business-window elapsed time**; handle weekends, holidays, overnight shifts, and DST.
5. Use PostgreSQL to measure `ON_TIME/LATE/PENDING/MISSED`, compute compliance rates, and verify watermarks/records per slot.
6. Use Java 17+ with `Instant`, `Duration`, and approved calendar windows to compute business elapsed time and classify outcomes.
7. Manage calendar versioning, exceptions, backfills, reloads, alerting, quarantines, and post-incident reconciliation.

## 2. Four Things to Distinguish Before Setting Thresholds

| Concept | Unit of Measurement | Example |
|---|---|---|
| **Latency** | One record or batch, from start mark until usable by consumers | Source emits at 09:00, data ready at 09:07 → **7 minutes**. |
| **Freshness** | Data age at `as_of` | Inspected at 09:30, data reflects events up to 09:05 → **25 minutes old**. |
| **Update cadence** | Interval and expected publication windows | Stream A publishes every 15 minutes during business hours; file B every business day. |
| **Deadline adherence** | Outcome of each slot against its specific deadline | Slot 09:00 must be ready at or before 09:10; published at 09:12 is **LATE 2 minutes**. |

An event with low latency can still belong to a **late slot**: if the source emits at 09:11 and the pipeline processes in 1 minute, data appears at 09:12 while the 09:00 slot’s deadline was 09:10. Conversely, a dashboard with an old `MAX(event_at)` can still be valid if the source **generated no new transactions** and sent a heartbeat or manifest confirming the empty interval.

**Never replace deadlines with `NOW() - last_run_at`.** A recently completed job timestamp does not prove data is fresh, complete, and ready where consumers query it.

## 3. Three Common Timeliness Schedule Types

### 3.1. 24/7 Operations

A payment system may commit to ingesting and publishing events continuously, including nights, weekends, and holidays. For such sources:

- Schedules do not close at end of day.
- Latency thresholds are typically measured in **wall-clock elapsed minutes**.
- Missing a Sunday slot is still a breach.
- Planned maintenance requires a **pre-approved exception**, never deleting the missed period.

### 3.2. Business Hours Only

**Illustrative policy example**, not a specific company’s schedule:

- Business timezone: `Asia/Ho_Chi_Minh`.
- Working days: Monday–Friday, **excluding holidays explicitly listed in the corporate calendar**.
- Operating shift: **08:00–18:00** local time.
- Source `WEB_BIZ` must complete one slot **every hour**, at 08:00, 09:00, …, 17:00.
- Each slot has a deadline **10 minutes after `scheduled_for`**, measured in wall-clock time because every slot sits inside the shift.
- Saturdays, Sundays, and holidays generate no `WEB_BIZ` slots; a separate 24/7 source still keeps its own schedule.

### 3.3. Daily Files and Next-Business-Day Deadlines

Source `ERP_DAILY` closes books at **18:00 on working day D** and must deliver a dataset **at or before 09:00 on the next business day**. “Next business day” must be resolved from a holiday-aware calendar rather than simply adding 24 hours.

Illustrative calendar example assuming no special holidays in this range:

| Data Date | Weekday | Effective Deadline | Notes |
|---|---|---|---|
| 10/12/2026 | Thursday | 09:00, Friday 11/12/2026 | Closes day then publishes next business day |
| 11/12/2026 | Friday | 09:00, Monday 14/12/2026 | Skips Saturday 12/12 and Sunday 13/12 |
| 14/12/2026 | Monday | 09:00, Tuesday 15/12/2026 | If 15/12 is a configured holiday, deadline shifts per approved calendar |

If Friday’s file arrives at **09:12 Monday**, it is **LATE 12 minutes**, not “63 hours late” because the weekend fell outside the file delivery schedule. However, if consumers actually require fresh data Saturday morning, a “business-days-only” contract is **unfit for purpose** and the contract must change rather than tweaking measurements.

## 4. Per-Source Time Contract: An Executable Metric Contract

| Field | `WEB_BIZ` | `ERP_DAILY` |
|---|---|---|
| `source_id` | `WEB_BIZ` | `ERP_DAILY` |
| `calendar_id` / version | `VN_WORKWEEK` / `v1` | `VN_WORKWEEK` / `v1` |
| Time zone | `Asia/Ho_Chi_Minh` | `Asia/Ho_Chi_Minh` |
| Expected cadence | Hourly in shift, 08:00 to 17:00 | One file per business close day |
| `scheduled_for` | Slot start 08:00, 09:00, … | Book close at 18:00 day D |
| `deadline_at` | `scheduled_for + 10 minutes` | 09:00 next business day |
| Expected data scope | Closed event window for slot | Full finalized day D |
| Completion proof | Data ready and watermark covers window | Period manifest closed, file published |
| 0 events | Allowed with confirming manifest/heartbeat | Allowed if source proves zero records on day D |
| When proof missing | `UNKNOWN`/`BLOCK` per policy | `UNKNOWN`/`BLOCK` per policy |
| Run mode | `NORMAL/RETRY/RECOVERY` | `NORMAL/RETRY/RECOVERY` |
| Exceptions | Pre-approved maintenance window | Effective holiday/cutoff exception |

Also persist: `policy_version`, `effective_from`/`effective_to`, source owner, approver, threshold units, calendar type, snapshot definition, watermark, late-record rules, `WARN/BLOCK` thresholds, and affected consumers.

**Distinguish a deadline from grace time:** if consumers need a report before **09:00**, a “10-minute grace before paging technical on-call” does not make a 09:10 report compliant with business needs. Model **consumer deadline** and **alert grace** separately when their goals differ.

## 5. Two SLA Clocks: Wall-Clock vs. Business-Time

There are at least two interpretations of “complete within 20 minutes.”

### 5.1. Wall-Clock Elapsed Time

```text
elapsed_wall = completed_at - start_at
```

This is real elapsed time between two `Instant`s, never pausing outside shifts. Suitable for 24/7 services, near-real-time streams, or fixed clock deadlines.

### 5.2. Business Elapsed Time

When a contract pauses the clock outside working hours, sum only **the overlap of the measured interval with approved working windows**:

```text
business_elapsed(start, end)
    = SUM(length of intersection between [start, end)
          and each working window [open_at, close_at))
```

Example with working hours **08:00–18:00**, Monday–Friday, no additional holidays:

```text
Start:         Friday 11/12/2026 17:50 (UTC+07)
End:           Monday 14/12/2026 08:10 (UTC+07)

Wall-clock:    62 hours 20 minutes
Business time: 10 minutes Friday + 10 minutes Monday
             = 20 minutes
```

If the SLA is **20 business minutes** from valid request to data readiness, this case **just passes**; if the SLA is **20 wall-clock minutes**, it **misses badly**. Calculation rules must be published upfront; never swap clock types after a breach occurs.

**Not every SLA may pause:** fraud events, payments, or operational alerts may require 24/7 response even when the team managing them works standard office hours.

### 5.3. Working Windows Must Be Explicit

A calendar should express each window in **instants**, generated from local-time rules and an IANA zone:

```text
calendar_id: VN_WORKWEEK
calendar_version: v1
business_date: 2026-12-11
opens_at: 2026-12-11T08:00:00+07:00
closes_at: 2026-12-11T18:00:00+07:00

business_date: 2026-12-14
opens_at: 2026-12-14T08:00:00+07:00
closes_at: 2026-12-14T18:00:00+07:00
```

Holidays, lunch breaks, half-days, night shifts, makeup workdays, and exceptions must be materialized as **effective windows**, not just an `is_weekend` flag. Overnight shifts must specify which calendar date owns the shift and how midnight splits work; missing calendar windows can falsely yield “0 business minutes” if coverage does not span the evaluation range.

In regions with Daylight Saving Time, local times can **not exist** or **repeat**. Generating slots at `02:30` local requires a gap/fold policy; store outputs as `TIMESTAMPTZ/Instant` alongside the IANA tzdb version. Never add `INTERVAL '24 hours'` assuming it yields “the next business day.”

## 6. Expected Schedules Must Be Independent of Actual Job Runs

To know a period **did not run**, you need a list of periods that **should have existed**, even if the scheduler emitted zero runs.

```text
Business calendar + source cadence + policy version
                         │
                         ▼
              expected_source_slots
        [source, slot_id, scheduled_for,
         deadline_at, expected_through_at]
                         │
                         ├───────────────► source publications
                         │                  success, available_at,
                         │                  watermark, manifest
                         ▼
                 quality evaluation
            ON_TIME / LATE / PENDING / MISSED
                         │
                   SLA + incident
```

A **slot** is a source’s **period obligation**, not necessarily a one-to-one match with a technical job. One slot may have multiple retries; conversely, one catch-up job may load multiple slots. Therefore:

- `scheduled_for`: contractual scheduled time, not when the scheduler actually started.
- `deadline_at`: latest time consumers must have the slot’s data; should be stored **immutably** once locked.
- `expected_through_at`: source watermark/cutoff a complete publication must cover.
- `available_at`: when outputs are committed and catalogs/caches/query permissions are ready per contract; never default to `job_finished_at`.
- `manifest_closed` and `manifest_verified`: proof the scope closed with exact counts; never substitute a job `SUCCESS` status.
- `calendar_version` and `policy_version`: explain why deadlines change when working calendars or rules update.

If a slot has **0 business events**, a closed, verified empty manifest can still fulfill the obligation. **A stale `MAX(event_at)` alone does not prove a slot was missed.** Conversely, `SUCCESS` without a trustworthy checkpoint or manifest is insufficient to mark the slot complete.

## 7. PostgreSQL: Modeling Calendars and Expected Publication Slots

Examples use **PostgreSQL 15+**. Tables below are illustrative designs, not mandatory schemas for every pipeline.

### 7.1. Business Days and Operating Windows Tables

```sql
CREATE TABLE dq_business_calendar_day (
    calendar_id TEXT NOT NULL,
    calendar_version TEXT NOT NULL,
    business_date DATE NOT NULL,
    is_open BOOLEAN NOT NULL,
    opens_at TIMESTAMPTZ,
    closes_at TIMESTAMPTZ,
    daily_file_due_at TIMESTAMPTZ,
    PRIMARY KEY (calendar_id, calendar_version, business_date),
    CHECK (
        NOT is_open
        OR (opens_at IS NOT NULL AND closes_at > opens_at)
    )
);

-- A single day may have multiple windows, e.g., lunch breaks/night shifts.
CREATE TABLE dq_business_window (
    calendar_id TEXT NOT NULL,
    calendar_version TEXT NOT NULL,
    window_id TEXT NOT NULL,
    opens_at TIMESTAMPTZ NOT NULL,
    closes_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (calendar_id, calendar_version, window_id),
    CHECK (closes_at > opens_at)
);
```

Beyond row-level `CHECK`s, enforce **non-overlapping windows within each version**, full date coverage, proper calendar assignment per source, and owner approval of holiday lists. Systems with multiple shifts per day should treat `dq_business_window` as the source of truth for business elapsed time, using the day table for simple schedules and deadline resolution.

### 7.2. Computing Daily-Close Deadlines on the Next Business Day

Suppose `source_daily_close` records one complete close per business day:

```text
source_daily_close(
    source_system TEXT,
    source_business_date DATE,
    snapshot_id TEXT,
    source_cutoff_at TIMESTAMPTZ
)
```

If every open day in `VN_WORKWEEK/v1` sets `daily_file_due_at` to **09:00 Vietnam time**, find the next open day:

```sql
SELECT
    d.source_system,
    d.source_business_date,
    d.snapshot_id,
    next_open.business_date AS due_business_date,
    next_open.daily_file_due_at AS deadline_at
FROM source_daily_close AS d
JOIN LATERAL (
    SELECT
        c.business_date,
        c.daily_file_due_at
    FROM dq_business_calendar_day AS c
    WHERE c.calendar_id = 'VN_WORKWEEK'
      AND c.calendar_version = 'v1'
      AND c.business_date > d.source_business_date
      AND c.is_open IS TRUE
    ORDER BY c.business_date
    LIMIT 1
) AS next_open ON TRUE
WHERE d.source_system = 'ERP_DAILY'
  AND d.source_business_date >= $1::DATE
  AND d.source_business_date < $2::DATE;
```

Verify that `source_business_date` itself is a valid close date, the calendar covers **the next open day**, `daily_file_due_at` is non-`NULL`, the cutoff actually finished, and no two unresolved snapshots share the obligation. If the calendar **lacks the next day** because it wasn’t populated far enough ahead, `JOIN LATERAL` drops the row: add a check flagging close dates **unable to resolve a deadline** as `CALENDAR_INCOMPLETE`, never silently `PASS`.

**Example:** Friday 11/12/2026 close has deadline **Monday 14/12/2026 09:00** under the illustrative calendar. If Monday is an approved holiday, the calculation shifts the deadline to the next open business day per that calendar version.

### 7.3. Expected Slots and Publication Evidence Tables

```sql
CREATE TABLE dq_expected_source_slot (
    source_system TEXT NOT NULL,
    slot_id TEXT NOT NULL,
    scheduled_for TIMESTAMPTZ NOT NULL,
    deadline_at TIMESTAMPTZ NOT NULL,
    expected_through_at TIMESTAMPTZ NOT NULL,
    calendar_id TEXT NOT NULL,
    calendar_version TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    PRIMARY KEY (source_system, slot_id),
    CHECK (deadline_at >= scheduled_for)
);

CREATE TABLE dq_slot_publication (
    publication_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    slot_id TEXT NOT NULL,
    run_mode TEXT NOT NULL,
    publication_status TEXT NOT NULL,
    available_at TIMESTAMPTZ,
    covered_through_at TIMESTAMPTZ,
    manifest_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    FOREIGN KEY (source_system, slot_id)
        REFERENCES dq_expected_source_slot(source_system, slot_id)
);
```

`expected_through_at` need not equal `scheduled_for`: a slot scheduled at 09:00 might cover data up to an 08:45 cutoff, or day D’s file might publish the morning of D+1. Expected event sets and watermark coverage must be explicitly defined per source.

In production, the publication table should also store `run_id`, manifest ID/hash, expected/received/rejected counts, and pipeline version. Multiple attempts may run for the same `slot_id`; `PRIMARY KEY(publication_id)` prevents duplicating a single publication without restricting a slot to one run. To find the **first completion satisfying the full contract**, filter by publication status, coverage, and manifest verification rather than taking `MIN(completed_at)` across all jobs.

## 8. PostgreSQL: Evaluating Each Slot at the Same Point in Time

`$1` is the fixed `as_of TIMESTAMPTZ` of the evaluation. A publication counts as **qualifying** when:

- Actually **`PUBLISHED`** for consumer access.
- `available_at` is non-`NULL` and not after `as_of`.
- Manifest is closed and verified.
- `covered_through_at >= expected_through_at` of the slot.
- `run_mode` belongs to approved modes; the example accepts `NORMAL`, `RETRY`, and `RECOVERY`, avoiding substituting `BACKFILL` for normal slots.

```sql
WITH qualifying_publication AS (
    SELECT
        s.source_system,
        s.slot_id,
        MIN(p.available_at) AS first_qualified_at
    FROM dq_expected_source_slot AS s
    JOIN dq_slot_publication AS p
      ON p.source_system = s.source_system
     AND p.slot_id = s.slot_id
    WHERE s.scheduled_for <= $1::TIMESTAMPTZ
      AND p.publication_status = 'PUBLISHED'
      AND p.run_mode IN ('NORMAL', 'RETRY', 'RECOVERY')
      AND p.available_at IS NOT NULL
      AND p.available_at <= $1::TIMESTAMPTZ
      AND p.manifest_closed IS TRUE
      AND p.manifest_verified IS TRUE
      AND p.covered_through_at >= s.expected_through_at
    GROUP BY s.source_system, s.slot_id
),
evaluated AS (
    SELECT
        s.source_system,
        s.slot_id,
        s.scheduled_for,
        s.deadline_at,
        s.expected_through_at,
        s.calendar_version,
        s.policy_version,
        q.first_qualified_at,
        CASE
            WHEN q.first_qualified_at IS NOT NULL
             AND q.first_qualified_at <= s.deadline_at
                THEN 'ON_TIME'
            WHEN q.first_qualified_at IS NOT NULL
                THEN 'LATE'
            WHEN $1::TIMESTAMPTZ < s.deadline_at
                THEN 'PENDING'
            ELSE 'MISSED'
        END AS slot_status
    FROM dq_expected_source_slot AS s
    LEFT JOIN qualifying_publication AS q
      ON q.source_system = s.source_system
     AND q.slot_id = s.slot_id
    WHERE s.scheduled_for <= $1::TIMESTAMPTZ
)
SELECT
    *,
    CASE
        WHEN first_qualified_at > deadline_at
        THEN EXTRACT(
            EPOCH FROM (first_qualified_at - deadline_at)
        ) / 60.0
        ELSE NULL
    END AS late_minutes
FROM evaluated
ORDER BY source_system, scheduled_for;
```

Statuses:

- **`ON_TIME`:** first qualifying publication is **at or before** deadline.
- **`LATE`:** qualifying publication exists, **after** deadline.
- **`PENDING`:** no qualifying publication yet, before deadline.
- **`MISSED`:** no qualifying publication yet, at or past deadline at `as_of`.

If the 10:00 slot has deadline 10:10, checking at 10:07 with no output gives **PENDING**, not a late error. Checking at 10:13 gives **MISSED**. Once data recovers and publishes at 10:16, reports at the new `as_of` show **LATE 6 minutes**; the `MISSED` incident observed at 10:13 remains in the audit log.

**Never overwrite `first_qualified_at` with a later retry** if an earlier qualifying release arrived on time. Conversely, a `SUCCESS` job missing 5% of records is not a qualifying release merely because it finished early.

### 8.1. Adherence Rate Over Due Slots

Separate **due slots** from `PENDING` slots, especially for intraday rates:

```sql
-- Run after materializing Section 8 evaluated results
-- into a table or CTE with the same structure.
SELECT
    source_system,
    COUNT(*) FILTER (
        WHERE deadline_at <= $1::TIMESTAMPTZ
    ) AS due_slots,
    COUNT(*) FILTER (
        WHERE deadline_at <= $1::TIMESTAMPTZ
          AND slot_status = 'ON_TIME'
    ) AS on_time_due_slots,
    COUNT(*) FILTER (
        WHERE deadline_at <= $1::TIMESTAMPTZ
          AND slot_status = 'LATE'
    ) AS late_due_slots,
    COUNT(*) FILTER (
        WHERE deadline_at <= $1::TIMESTAMPTZ
          AND slot_status = 'MISSED'
    ) AS missed_due_slots,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE deadline_at <= $1::TIMESTAMPTZ
              AND slot_status = 'ON_TIME'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE deadline_at <= $1::TIMESTAMPTZ
            ), 0
        ),
        2
    ) AS on_time_slot_pct
FROM dq_slot_evaluation
WHERE evaluated_as_of = $1::TIMESTAMPTZ
GROUP BY source_system;
```

`dq_slot_evaluation` in this query is the **materialized table of Section 8 results** (containing `evaluated_as_of`, `deadline_at`, and `slot_status`), not a table from the earlier DDL. In production, also store `run_id`, denominator, policy version, and calendar version to reproduce numbers.

If `due_slots=0`, the rate is **indeterminate**: it may be outside operating hours or the schedule was not generated. Check calendar coverage rather than defaulting to 100% on time. For monthly SLAs, compute **total on-time slots / total due slots**; never take a simple average of daily percentages when daily slot counts differ.

### 8.2. Distinguishing Source, Pipeline, and Calendar Failures

When a slot is `MISSED`, compare:

1. **Did the source emit data?** Check watermark, manifest, `source_published_at`, and heartbeats.
2. **Did the pipeline ingest and transform?** Check `ingested_at`, queue backlog, transforms, job retries, and quarantine.
3. **Can consumers access it?** Check true `available_at`, transaction commits, catalog, cache, and permissions.
4. **Is the schedule right?** Check calendar version, holidays, shifts, cutoffs, DST, and whether expected slots were generated completely.
5. **Are rows or keys missing?** An on-time publication containing only a subset of data does not count as complete if the contract requires full data.

**A source lacking expected slots due to a broken calendar is more dangerous than a `MISSED` slot:** the system fails silently. Monitor the count of slots **expected to be generated** per policy and unscheduled days, not solely results on existing slots.

## 9. PostgreSQL: Computing Business Elapsed Time from Windows

For commitments measured in **business minutes**, compute the intersection of the elapsed interval with approved working windows. Parameters: `$1` = start instant, `$2` = end instant, `$3` = calendar ID, `$4` = calendar version.

```sql
WITH params AS (
    SELECT
        $1::TIMESTAMPTZ AS start_at,
        $2::TIMESTAMPTZ AS end_at
),
overlaps AS (
    SELECT
        GREATEST(w.opens_at, p.start_at) AS overlap_start,
        LEAST(w.closes_at, p.end_at) AS overlap_end
    FROM dq_business_window AS w
    CROSS JOIN params AS p
    WHERE w.calendar_id = $3
      AND w.calendar_version = $4
      AND w.closes_at > p.start_at
      AND w.opens_at < p.end_at
)
SELECT
    COALESCE(
        SUM(
            EXTRACT(
                EPOCH FROM (overlap_end - overlap_start)
            )
        ) FILTER (WHERE overlap_end > overlap_start),
        0
    ) / 60.0 AS elapsed_business_minutes
FROM overlaps;
```

**Conditions for trusting the result:**

- `end_at >= start_at` and both marks are trusted; otherwise record `INVALID_TIME` instead of applying `ABS`.
- The calendar must contain non-overlapping windows covering the **entire evaluated span**. If windows are missing or the calendar version expired, `0 minutes` can be fabricated.
- Sum seconds across all intersections before dividing by 60; avoid truncating/rounding each window separately if second-level accuracy is required.
- With Monday–Friday `08:00–18:00` shifts, Friday 17:50 to Monday 08:10 gives **20 business minutes**, versus **62 hours 20 minutes** wall-clock.
- When needing an **absolute deadline** from “20 business minutes after receipt,” the scheduler must **walk forward across windows** to compute `deadline_at`; computing business elapsed time only when viewing dashboards is insufficient for proactive alerting.

To avoid hard-to-audit loops in SQL, large systems usually **pre-generate versioned windows and deadlines** and persist them as `TIMESTAMPTZ`. Never mutate `deadline_at` of an already-published period when a new calendar version is released the next day; create a new policy version or log an **approved exception with audit trail**.

## 10. Java 17+: Computing Business Minutes and Evaluating Deadlines

This code uses `Instant` to avoid inferring from local time strings when computing durations; windows have already been generated externally from a versioned business calendar. It separates two duties: computing **business elapsed time** and classifying **slot deadlines**.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public final class BusinessTimelinessGate {
    public enum SlotStatus { ON_TIME, LATE, PENDING, MISSED }

    public record Window(Instant start, Instant end) {}
    public record Slot(
        String source,
        String slotId,
        Instant scheduledFor,
        Instant deadlineAt
    ) {}

    // Windows belong to an approved set from a single calendar version.
    public static Duration businessElapsed(
            Instant start, Instant end, List<Window> windows) {
        if (start == null || end == null
                || end.isBefore(start) || windows == null)
            throw new IllegalArgumentException(
                "Invalid interval or calendar"
            );

        for (Window w : windows) {
            if (w == null || w.start() == null || w.end() == null
                    || !w.end().isAfter(w.start())) {
                throw new IllegalArgumentException(
                    "Invalid calendar window"
                );
            }
        }

        List<Window> ordered = new ArrayList<>(windows);
        ordered.sort(Comparator.comparing(Window::start));

        Instant previousEnd = null;
        Duration total = Duration.ZERO;

        for (Window w : ordered) {
            if (previousEnd != null
                    && w.start().isBefore(previousEnd)) {
                throw new IllegalArgumentException(
                    "Overlapping calendar windows"
                );
            }
            previousEnd = w.end();

            Instant a = w.start().isAfter(start) ? w.start() : start;
            Instant b = w.end().isBefore(end) ? w.end() : end;
            if (b.isAfter(a))
                total = total.plus(Duration.between(a, b));
        }
        return total;
    }

    // firstQualifiedAt is the first QUALIFYING publication (manifest,
    // watermark, access verified) at or before asOf.
    public static SlotStatus evaluateSlot(
            Slot slot, Instant firstQualifiedAt, Instant asOf) {
        if (slot == null || slot.scheduledFor() == null
                || slot.deadlineAt() == null || asOf == null
                || slot.deadlineAt().isBefore(slot.scheduledFor())
                || asOf.isBefore(slot.scheduledFor()))
            throw new IllegalArgumentException("Invalid slot");

        if (firstQualifiedAt != null) {
            if (firstQualifiedAt.isAfter(asOf))
                throw new IllegalArgumentException(
                    "Future completion is not visible yet"
                );
            return firstQualifiedAt.isAfter(slot.deadlineAt())
                ? SlotStatus.LATE : SlotStatus.ON_TIME;
        }
        return asOf.isBefore(slot.deadlineAt())
            ? SlotStatus.PENDING : SlotStatus.MISSED;
    }

    public static void main(String[] args) {
        // UTC timestamps matching Vietnam time UTC+07.
        Instant friday1750 =
            Instant.parse("2026-12-11T10:50:00Z");
        Instant friday1800 =
            Instant.parse("2026-12-11T11:00:00Z");
        Instant monday0800 =
            Instant.parse("2026-12-14T01:00:00Z");
        Instant monday0810 =
            Instant.parse("2026-12-14T01:10:00Z");
        List<Window> approvedWindows = List.of(
            new Window(
                Instant.parse("2026-12-11T01:00:00Z"),
                friday1800
            ),
            new Window(
                monday0800,
                Instant.parse("2026-12-14T11:00:00Z")
            )
        );

        System.out.println(businessElapsed(
            friday1750, monday0810, approvedWindows
        )); // PT20M

        Slot hourly = new Slot(
            "WEB_BIZ", "2026-12-14-08",
            monday0800, monday0810
        );
        System.out.println(evaluateSlot(
            hourly, null,
            Instant.parse("2026-12-14T01:13:00Z")
        )); // MISSED
    }
}
```

This code **does not itself compute holidays, night shifts, or DST**: another component must generate `Window` and `Slot` from an approved calendar version. Verify that the calendar covers the entire evaluated range; an empty window list does not automatically mean “zero business hours.” Nor does the method prove `firstQualifiedAt` by itself: that timestamp must come from complete publication, checkpoint, manifest, and watermark verification. At production scale, metric logs should persist `run_id`, calendar/policy version, `as_of`, slot ID, deadline, status, and evidence.

## 11. Setting Thresholds by Source Type and Consumer Risk

No single threshold suits every source. Build an **SLA matrix** approved by business owners:

| Source / Consumer | Obligation | Illustrative Threshold | Action on Breach |
|---|---|---|---|
| `PAYMENT_STREAM`, 24/7 payments | Every critical event must arrive and reconcile accurately | `p95 ≤ 2 minutes`, zero lost transactions; 24/7 | **BLOCK** impacted payment outputs and escalate incident |
| `WEB_BIZ`, office-hours dashboard | Slots 08:00, 09:00,…17:00 on open days | Complete before `HH:10`, valid `watermark` | `WARN/BLOCK` depending on user impact |
| `ERP_DAILY`, close reporting | Day D file ready before 09:00 next business day | Zero missed slots, matching manifest | **BLOCK** reports relying on incomplete dates |
| `INVENTORY_BATCH`, warehouse shift | Start-of-shift and end-of-shift snapshots | Deadline tied to shift and warehouse close | Halt ordering decisions if stock data is too stale |
| `HISTORICAL_BACKFILL` | Complete historical reload per project schedule | Dedicated backfill deadline | Track progress; never mix into new-stream p95 |

Numbers like **2 minutes, 10 minutes, and 09:00** are examples, not universal defaults.

### 11.1. Hard Rules vs. Statistical Alerts Are Different Tools

- **Hard rules**: slot deadlines, watermark coverage, zero loss of critical events, reference source correctness.
- **Baseline/anomaly**: abnormal jumps in p50/p95 latency, rising late slots vs. same weekday/shift, cadence drops before breaching SLA.

A source may not yet breach its deadline while p95 steadily climbs, warranting an early `WARN`. Another source may show great p95 while `MISSED` on a critical slot, requiring blocking per policy. **Never use an average quality score to offset a hard-rule breach.**

### 11.2. Inactive Sources vs. Silent Sources

Suppose a source sends 0 records on a holiday:

- If the schedule expects no slot: do not log a “missing run”; still check consumer needs to confirm stale prior data is acceptable.
- If the schedule requires a slot/heartbeat: require **evidence of period close with zero occurred events**; a 0-row succeeded job without a manifest is insufficient.
- If an always-active source suddenly sends 0 events: trigger a baseline anomaly alert for investigation, though it does not by itself prove the source is broken.

This matters especially for freshness: **newest-event age** naturally grows over weekends, while **checkpoint / confirmed-through watermark age** still satisfies the business cycle. Measure the quantity suited to the consumer.

## 12. Exceptions, Calendar Versioning, and Maintenance Windows

Real calendars go beyond Monday–Friday:

- **Public and observed holidays:** differ by organization, region, or source; maintain owner-approved calendar data rather than guessing from generic lists.
- **Night shifts and overnight shifts:** define which business date owns the shift and split `[open, close)` windows cleanly to avoid double-counting shift handoffs.
- **Lunch breaks:** if the business-time clock pauses, split into two windows.
- **Planned maintenance:** record source, interval, approver, and exemption policy; never erase audit trails of pre-existing slots.
- **Unplanned outages:** never retroactively label an outage a “holiday”; it is an SLA incident to retain.
- **DST and zone rule updates:** generate slots in the local zone and store instants alongside timezone/calendar version; handle non-existent or repeated hours.
- **Cutoff time changes:** require a new policy version, effective timestamp, and shadow comparison prior to switchover.

If a slot was scheduled with a 09:00 deadline, updating the calendar the next day must not **silently change the old run’s deadline to 10:00**. Amending historical outcomes requires `override_id`, reason, approver, effective timestamp, and a `RESTATED` label while keeping original records intact for audit.

For `REPLAY/BACKFILL`, keep **two measures**: whether the original slot met its SLA, and recovery duration under the reload plan. A successful replay job cannot erase the original period’s lateness.

## 13. Comprehensive Quality Monitoring and Incident Handling

### 13.1. Metrics to Persist

| Metric | Definition | Meaning |
|---|---|---|
| `expected_slots` | Periods generated by calendar/policy | Obligation denominator |
| `due_slots` | Periods with deadline ≤ `as_of` | Due SLA denominator |
| `on_time_slots` | Slots completed with full evidence at or before deadline | On-time completion rate |
| `late_slots` | Slots completed with full evidence after deadline | Recovered breaches |
| `missed_slots` | Overdue slots lacking qualifying publication | Unrecovered breaches |
| `pending_slots` | Incomplete slots not yet at deadline | Must not count as failures |
| `on_time_slot_pct` | `100 × on_time_due_slots / due_slots` | Period SLA metric |
| `publication_late_minutes` | `first_qualified_at - deadline_at` when positive | Overrun magnitude |
| `business_elapsed_minutes` | Total overlap length with open windows | Business-clock SLA metric |
| `coverage_gap` | Expected source range lacking sufficient watermark/manifest | Detects delayed/missing data |
| `missing_or_invalid_time_rows` | Rows missing/with invalid timestamps | Prevents inflating latency by dropping bad rows |
| `source_to_target_key_mismatches` | Mismatched source/target key sets | Ensures completeness, not just speed |

If `due_slots=0`, report the rate **`NOT_MEASURED`**; if the expected calendar is missing altogether, report **`CALENDAR_INCOMPLETE`**, never `PASS`. Thresholds belong to a policy version and must bind to explicit owners/consumers.

### 13.2. Investigation and Recovery Lifecycle

1. **Identify breach:** source, `slot_id`, `deadline_at`, `as_of`, overrun, calendar/policy version, and impacted consumers.
2. **Inspect source:** did batch close on time, are manifest/heartbeats valid, what was `source_published_at`?
3. **Inspect pipeline:** queues, ingestion, transforms, retries, timestamp errors, watermarks, quarantined rows, publish/catalog.
4. **Inspect calendar:** did the expected slot exist, were working days/shifts/exceptions on the right version, were there DST or cutoff shifts?
5. **Assess impact:** how stale is the data, which periods are incomplete, are records missing or monetary/key fields wrong?
6. **Act per policy:** alert consumers, block incomplete publications, fix source/slot generator, rerun idempotently, reconcile raw → accepted → published.
7. **Record recovery:** log `first_qualified_at` once complete data lands; update current state to `LATE` while keeping the earlier `MISSED` incident record.
8. **Prevent recurrence:** add tests for weekend/holiday schedule generation, monitor calendar coverage and source cadence, add early p95/baseline alerts.

**Never fabricate “fake latest records” to reduce freshness age**, nor alter publication dates when data is not truly ready. When emergency partial publication is unavoidable, enforce policy authorization, attach quality flags, and document missing scope.

## 14. Practice Exercises with Answers

Assume illustrative calendar `VN_WORKWEEK/v1`, timezone `Asia/Ho_Chi_Minh`, working hours 08:00–18:00 Monday–Friday, and no special holidays between 10 and 15/12/2026.

- `WEB_BIZ` requires hourly slots **08:00–17:00**, deadline **10 minutes after slot**, requiring a verified manifest and sufficient watermark upon completion.
- `ERP_DAILY` closes books at **18:00 every business day** with deadline **09:00 next business day**.
- Another service has a **20-business-minute** SLA where the clock pauses outside operating shifts.
- All times below are Vietnam time; observation timestamps `as_of` are stated individually.

Data:

| Case | Details |
|---|---|
| WEB – Friday 11/12, slot 16:00 | Complete data published at 16:09 |
| WEB – Friday 11/12, slot 17:00 | Complete data published at 17:13 |
| WEB – Monday 14/12, slot 08:00 | No complete publish at `as_of` 08:07 and 08:13 |
| ERP – Thursday 10/12 data | Complete file published Friday 11/12 at 08:56 |
| ERP – Friday 11/12 data | Complete file published Monday 14/12 at 09:12 |
| Business-time task | Started Friday 11/12 at 17:50, completed Monday 14/12 at 08:10 |
| Another WEB slot | Job exited on time, yet only 900/1,000 expected events arrived and manifest is unverified |

**Questions:**

1. Determine the status of both Friday afternoon WEB slots, and minutes overdue if any.
2. What is Monday 08:00 WEB slot’s status at 08:07 and 08:13? When complete data publishes at 08:16, what is the status at the new `as_of`?
3. Did both ERP files meet their SLA? Why is Friday’s file not considered “late all weekend”?
4. Does the `20 business minutes` task pass? How much wall-clock time elapsed?
5. Should the WEB job finishing on time yet missing 100 events with an unverified manifest count as `ON_TIME`?
6. On Saturday 12/12 at 09:00 no WEB job ran—is that a `MISSED` slot? Would a 24/7 payment source reach the same conclusion?
7. If the corporate calendar adds a holiday on Monday 14/12 **before locking the schedule**, when does Friday’s ERP file deadline shift to? What metadata must be saved to explain the shift?

### Answers and Explanations

1. WEB slot 16:00 has deadline **16:10**, published **16:09** → **ON_TIME** (1 minute early). Slot 17:00 has deadline **17:10**, published **17:13** → **LATE 3 minutes**.
2. Monday 08:00 slot deadline **08:10**: at 08:07 it is **PENDING**; at 08:13 it is **MISSED**. Once complete data publishes at 08:16, that slot becomes **LATE 6 minutes** at the new `as_of`, while retaining the `MISSED` incident log from 08:13.
3. Thursday’s data has deadline Friday **11/12 09:00**, published 08:56 → **ON_TIME**. Friday’s data has deadline Monday **14/12 09:00**, published 09:12 → **LATE 12 minutes**. The contract specifies **next business day**, so Saturday/Sunday are not missed release periods.
4. From Friday 17:50 to 18:00 is 10 working minutes, and Monday 08:00 to 08:10 is another 10 minutes: total **20 business minutes**, **passing** the limit. Wall-clock time is **62 hours 20 minutes**.
5. **No.** Job `SUCCESS` missing 100/1,000 events with an unverified manifest does not prove slot completion. Keep investigating rather than taking that run as `first_qualified_at`; slot status remains `PENDING/MISSED` depending on deadline and `as_of`.
6. For `WEB_BIZ`, Saturday is not on the calendar so **no expected slot exists** to mark `MISSED`; however, consumers might still need fresh weekend data and require a different contract. A **24/7** payment source still has scheduled obligations on Saturday.
7. If Monday 14/12 is an approved holiday in the active calendar, Friday’s file deadline shifts to **09:00 Tuesday 15/12/2026** (assuming Tuesday is open). Persist `calendar_version`, `policy_version`, effective date, `scheduled_for`, generated `deadline_at`, exception record, and approver. Never retroactively mutate old calendars already used for evaluations.

## 15. Takeaways

**Setting timeliness thresholds by business calendar and source cycle** follows a clear pipeline: **define consumer obligations → choose calendar, timezone, cadence, and grace → generate expected periods and absolute deadlines → verify complete publication via watermarks/manifests → evaluate ON_TIME/LATE/PENDING/MISSED at a shared `as_of` → measure SLAs and resolve incidents**. Separate **wall-clock** from **business time**, **business days** from **calendar days**, **job success** from **ready, complete data**, and **recovered** from **never breached**. Thresholds only carry meaning when bound to versioned calendars, data evidence, and explicit consumption purposes.
