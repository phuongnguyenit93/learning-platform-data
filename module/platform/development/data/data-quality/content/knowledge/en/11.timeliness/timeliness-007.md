# Handling Time Zones, Clock Skew, and Untrusted Timestamps

**Chapter:** Timeliness  
**Module:** `DATA_QUALITY`

A device emits an event `event_at = 2026-11-01T09:15:00+07:00`, while the ingestion gateway stamps `received_at = 2026-11-01T09:10:00+07:00`. Subtracting `received_at - event_at` yields **−5 minutes**: data appears to have arrived **before it occurred**. You cannot conclude the pipeline runs faster than real time or set latency to 0. Perhaps the device clock runs fast, the device attached the wrong timezone, the timestamp was altered, or the two fields describe **two different events**.

Another example: the string `2026-11-01 01:30:00` in `America/New_York` can refer to **two different points in time** on the Daylight Saving Time fallback day. Without offset information, a unique instant on the global timeline cannot be determined. Meanwhile, `Asia/Ho_Chi_Minh` uses `+07:00` in the lesson’s examples with no DST shifts, yet that **does not automatically make timestamps from other sources trustworthy**.

Measuring **timeliness** must begin by identifying which clocks and milestones are being measured. A syntactically valid event timestamp is not necessarily an accurate occurrence time. Within the `DATA_QUALITY` module, SQL/Java rules must separate **true latency**, **data freshness**, **SLA compliance**, and **timestamp trustworthiness**, while continuing to govern **completeness, validity, accuracy, consistency, and uniqueness**.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **event time, commit time, receipt time, processing time, usability readiness time, and evaluation cutoff (`as_of`)**.
2. Convert offset/zone-aware timestamps into a common **instant**, while recognizing local-time strings missing zones, **non-existent** DST times, and **ambiguous** DST times.
3. Identify **clock skew, clock drift, manually adjusted device clocks, low precision, epoch unit mismatches**, and timestamps from untrusted sources.
4. Design measurements and denominators for **ingestion/availability latency, freshness, event-to-ready latency, SLA breaches, and timestamp trust coverage**.
5. Write PostgreSQL SQL and Java 17+ to classify missing times, future times, invalid chronological ordering, late data, and events lacking sufficient basis for measurement.
6. Propose mechanisms for **watermarks, grace periods, backfills, late/out-of-order event handling, and monitoring** without mutating timestamps to make metrics look good.

## 1. Before Subtracting Two Timestamps, Know What They Measure

An event can pass through multiple systems and acquire many timestamps:

| Timestamp | Who Usually Creates It? | What Does It Reflect? | What Trust Depends On |
| --- | --- | --- | --- |
| `event_at` | Device, app, or business source. | Time **declared** as when the event occurred. | Source clock, timezone, field semantics, mutability. |
| `source_committed_at` | Source database/system. | When the change committed in the source mechanism. | DB clock, commit log, stamping logic. |
| `published_at` | Producer/broker or middleware. | Message emission/publication time. | Component clocks and semantics. |
| `gateway_received_at` | Platform-controlled ingestion gateway. | When the system physically **received** the receipt. | Gateway clock, write point, whether altered later. |
| `persisted_at` | Ingest/storage layer. | When data was durably persisted. | DB clock, transaction and commit semantics. |
| `ready_at` | Pipeline/data output. | When the record became **ready** at the point of use. | Readiness definition, view refresh, index/serving layer. |
| `as_of` | Quality evaluation engine. | Point at which state is evaluated. | Consistent snapshot, trusted clock, cutoff definition. |
| `decision_deadline` | Business or SLA. | Deadline by which data must be ready to be useful. | Purpose-of-use contract; varies by data type. |

**Do not substitute arbitrarily across timestamps.** For instance, `event_at → gateway_received_at` measures time from **declared event** to gateway arrival; `gateway_received_at → ready_at` measures **post-receipt processing**; and `event_at → ready_at` measures end-to-end time **only when `event_at` is sufficiently trusted**.

### 1.1. The Same Record Can Pass One Metric While Failing Another

Example already normalized onto the same timeline:

~~~text
event_at            09:00:00+07
gateway_received_at 09:14:00+07
ready_at            09:16:00+07
~~~

- **Event-to-gateway lag:** 14 minutes.
- **Gateway-to-ready lag:** 2 minutes.
- **Event-to-ready lag:** 16 minutes.

If the post-receipt processing SLA is **5 minutes**, the processing pipeline **passes**; if the SLA for readiness since the **event** is **15 minutes**, data is **late end-to-end**. Never report “timeliness PASS” without naming the SLA, start mark, and end mark.

### 1.2. Basic Measurement Formulas

When two timestamps are **valid, comparable instants**, denote:

\[
\begin{aligned}
L_{\mathrm{source\to gateway}} &= t_{\mathrm{gateway}}-t_{\mathrm{event}},\\
L_{\mathrm{gateway\to ready}} &= t_{\mathrm{ready}}-t_{\mathrm{gateway}},\\
L_{\mathrm{event\to ready}} &= t_{\mathrm{ready}}-t_{\mathrm{event}},\\
\operatorname{Age}(x,\mathrm{asOf})&=\mathrm{asOf}-t_{\mathrm{latest\ relevant\ event}}.
\end{aligned}
\]

Units must be **explicitly stated**: seconds, minutes, hours, or milliseconds. Negative values on measurements expected to be non-negative are **signals requiring investigation**; never apply `GREATEST(0, lag)` and call it true latency. **Unready** data also lacks `ready_at`; classify separately as **PENDING** or **SLA_BREACH** rather than calling `COALESCE(ready_at, gateway_received_at)` to manufacture a false PASS.

## 2. Distinguishing Time Zones, Offsets, Local Time, and Instants

### 2.1. Four Distinct Concepts

| Concept | Example | Meaning |
| --- | --- | --- |
| **Instant** | `2026-11-01T02:00:00Z` | A single point on the UTC timeline. |
| **Offset** | `+07:00` or `-04:00` | Local clock difference from UTC at a **specific moment**. |
| **Time zone ID** | `Asia/Ho_Chi_Minh`, `America/New_York` | A region with **historical and future offset rules** (tzdb). |
| **Local date-time** | `2026-11-01 09:00:00` | Year-month-day-time **without saying where**; does not uniquely identify an instant. |

For example, these two strings:

~~~text
2026-11-01T09:00:00+07:00
2026-11-01T02:00:00Z
~~~

denote **the exact same instant**. Conversely, `2026-11-01 09:00:00` lacking zone info **cannot be assumed to be Vietnam time** merely because the server's timezone is `Asia/Ho_Chi_Minh`.

### 2.2. Offsets Do Not Replace Zone IDs

An offset `-04:00` specifies the difference at **one moment**, without telling you whether that location shifts to `-05:00` next month. When sources emit **local times** on an operational schedule, store all of:

- Raw string `event_at_raw`.
- `source_zone_id`, e.g., `America/New_York` if actually supplied and verified by source.
- Explicit offset if supplied, e.g., `-04:00`.
- Parsed UTC instant `event_at_utc`.
- Parser/rule version, `timestamp_parse_state`, and source clock quality metadata.

Storing **only an offset** may suffice to determine the instant for one record, yet not to explain long-term local schedules or regional DST rules.

### 2.3. DST: Ambiguous Times and Non-Existent Times

In `America/New_York` during **2026**:

| New York Local Time | Interpretation |
| --- | --- |
| `2026-11-01 01:30:00` without offset | **Ambiguous**: 01:30 occurs twice when DST ends. |
| `2026-11-01T01:30:00-04:00` | Identifies instant `2026-11-01T05:30:00Z`. |
| `2026-11-01T01:30:00-05:00` | Identifies instant `2026-11-01T06:30:00Z` — 1 hour after the previous case. |
| `2026-03-08 02:30:00` without offset | **Non-existent** in local time when springing forward into DST. |

If you receive only `2026-11-01 01:30:00`, do not silently pick the first offset to let it slide. Require the source to send an offset/instant, or enforce an **approved disambiguation policy** while storing a flag/decision version. For **non-existent** gaps, do not auto-shift to 03:30 unless the source contract permits it.

DST rules rely on the **timezone database (tzdb)**, which can change by government decree. For historical data or future schedules, store the runtime/tzdb version when exact re-interpretation must be reproducible. **Never use today's current offset** of a zone to infer offsets for all past dates.

### 2.4. Vietnam Having No DST Does Not Solve Every Source

Local time in `Asia/Ho_Chi_Minh` in the 2026 examples is UTC+07:00 with no DST transitions. Yet sources may emit logs in UTC, devices may be misconfigured to another zone, enterprises operate across countries, or an offset-less timestamp may have been inferred using the **host server’s** timezone during ETL.

Normalize **instants** to UTC for calculations, while keeping **zone IDs** whenever business reports require local-time display or regional date boundaries.

## 3. Common Timestamp Errors in Pipelines

| Error | Example | Risk | Control |
| --- | --- | --- | --- |
| **Missing offset/zone** | `2026-11-01 09:00:00` | Cannot determine instant. | Require zone contract or `UNKNOWN_ZONE`; do not compute E2E. |
| **Confusing UTC with local time** | Attaching `Z` to a Vietnam local string. | Systematic **7-hour** shift. | Check source metadata; send cross-zone test cases. |
| **Wrong offset across DST transition** | Using `-04:00` after zone shifted to `-05:00`. | Instant off by 1 hour. | Validate offset against zone rules for that date. |
| **Ambiguous/non-existent DST local time** | New York `01:30` in autumn or `02:30` in spring. | Two matching instants or zero. | Parser/zone rules emit explicit state; never pick silently. |
| **Epoch seconds read as milliseconds** | `1760000000` fed into an epoch-ms API. | Date lands in an absurd year. | Declare `seconds/millis/micros` units in schema; test. |
| **Low precision** | Timestamp truncated to seconds, dropping ms. | Cannot measure sub-second latencies reliably. | Store resolution/precision; pick compatible SLAs. |
| **Fast/slow clock** | Sensor runs 4 minutes ahead of gateway. | Generates false negative or positive lag. | Track offset/clock sync, flag `CLOCK_SKEW_SUSPECT`. |
| **Manually changed clock** | Device set back to yesterday. | Data looks very old despite just happening. | Gateway-stamped receipt time, clock-health telemetry. |
| **Clock drift over time** | After days unsynchronized, offset grows steadily. | Lag skews progressively larger. | Monitor per-device offsets and trend alerts. |
| **Timestamp mutated after ingest** | ETL overwrites `event_at` with processing time. | Destroys source time, masks true latency. | Preserve raw, separate parsed/canonical fields, audit transforms. |
| **Mismatched milestone definition** | `completed_at` means job end, not business occurrence. | Subtracts non-corresponding marks. | Data contract for every column’s meaning. |
| **Future time is business-valid** | `scheduled_for` is planned delivery time. | “Event time > now” rule fires false errors. | Separate `scheduled_at` from `occurred_at` before checking. |

Do not block an entire dataset because of one suspected skewed timestamp. Actions should reflect **consumption-point risk**: financial transactions, operational reports, safety sensors, and aggregate analytics warrant different policies.

## 4. Clock Skew and Source Timestamp Trustworthiness

### 4.1. Clock Skew Differs from Network Latency

Suppose an event truly occurs at time \(t\), the source clock has offset \(\delta_s\), and the gateway clock has offset \(\delta_g\). If transmission to the gateway takes \(d\ge0\), the two recorded timestamps may be:

\[
t_{\mathrm{source\ stamp}}=t+\delta_s,
\qquad
t_{\mathrm{gateway\ stamp}}=t+d+\delta_g.
\]

Observed difference:

\[
t_{\mathrm{gateway\ stamp}}-t_{\mathrm{source\ stamp}}
=d+\delta_g-\delta_s.
\]

Thus **measured lag does not equal network/processing delay alone**; it includes clock offset differences. If the source runs **faster than the gateway** by more than the transmission delay, measured lag becomes **negative**. If the source runs **slow**, lag appears larger than reality.

NTP/PTP, managed server clocks, and offset telemetry improve reliability, yet **they do not guarantee business timestamps are right** if the application stamps the wrong milestone, a device is manually altered, or cached data is replayed.

### 4.2. Clock Offset, Clock Drift, and Event Ordering

- **Clock offset:** difference between a source clock and reference time at a given moment.
- **Clock drift:** rate at which offset changes over time; one calibration does not prove a clock stays accurate forever.
- **Clock step:** sudden forward/backward jump after manual adjustment or resync.
- **Monotonic clock:** a clock measuring elapsed time within **an appropriate process/domain**, not calendar timestamps.

To measure processing duration **inside one Java process**, `System.nanoTime()` (or an equivalent monotonic clock) is safer than `LocalDateTime.now()`, since calendar clocks can jump. **Never** subtract two `nanoTime()` readings from different machines or independent processes to measure network lag; they share no guaranteed origin.

### 4.3. Tiering Timestamp Trustworthiness

A control model might use:

| `event_time_trust` | Illustrative Criteria | Measure SLA from Event Time? |
| --- | --- | --- |
| `VERIFIED` | Syntax/zone uniquely determines instant, source and stamping point validated, clock within allowed skew, field semantics match contract. | **Yes**, within published precision/uncertainty. |
| `PARSED_UNVERIFIED` | Parses into an instant, but no proof device clock is accurate. | **Cannot reliably conclude** event-to-ready SLA; still measure gateway-to-ready. |
| `AMBIGUOUS_LOCAL_TIME` | Local time falls in DST overlap without offset. | No; require offset or approved disambiguation rule. |
| `NONEXISTENT_LOCAL_TIME` | Local time falls in a DST gap. | No; investigate source. |
| `UNKNOWN_ZONE` | Local-time string without zone. | No; do not assume server zone. |
| `INVALID_FORMAT` | Malformed string or wrong unit. | No; route to validity/parse rule. |
| `CLOCK_SKEW_SUSPECT` | Source instant implausibly in future or conflicts with clock telemetry. | Temporarily **distrust** E2E lag; verify source and applicability. |

**Successful parsing does not equal VERIFIED.** A user can type `2026-11-01T09:00:00+07:00` syntactically valid yet factually false. Persist `parse_state`, `clock_trust_state`, and `rule_version` separately rather than a single Boolean `timestamp_valid`.

### 4.4. Flagging Negative Lag and Skew Thresholds

**Illustrative** training policy for occurred events:

- Source declares `event_at` in the future **by at most 2 minutes** relative to gateway: `NEAR_FUTURE_SKEW`, **not trusted enough** to confirm standard event-to-ready lag.
- `event_at > gateway_received_at + 2 minutes`: `FUTURE_CLOCK_SUSPECT`, investigate clock or semantics.
- `event_at ≤ gateway_received_at` and `event_time_trust=VERIFIED`: eligible for event-to-ready evaluation.

**2 minutes is a training threshold**, not a universal standard. For sub-second sensors, 2 minutes is far too loose; for offline IoT devices, data may arrive hours later with completely accurate source timestamps. Never rewrite `event_at = gateway_received_at` to force lag to 0.

### 4.5. Timestamp Corrections Must Carry Evidence

If clock offset is measured from a trusted sync source, the system may derive `event_at_corrected` under a **versioned rule**, provided it preserves:

- Raw `event_at_raw` and originally parsed instant.
- Offset estimate, uncertainty bound, measurement source, and check timestamp.
- Correction algorithm, version, device scope, and effective window.
- Results **before** and **after** correction; share requiring correction.

Never apply one fixed offset subtraction across **all** device data when clock drift exists. If correction uncertainty exceeds the business SLA, you cannot claim the timestamp is trustworthy simply because a “corrected” value exists.

## 5. Designing Multi-State Timeliness Rules

Suppose an order stream has **illustrative** SLAs:

- **Gateway-to-ready SLA:** data must be ready within **5 minutes** of `gateway_received_at`.
- **Event-to-ready SLA:** data must be ready within **15 minutes** of `event_at`, **measured only when event time is VERIFIED without chronological contradictions**.
- **Skew review threshold:** event time ahead of gateway by **(0, 2 minutes]** is marked `NEAR_FUTURE_SKEW`; over 2 minutes is `FUTURE_CLOCK_SUSPECT`.
- **Evaluation at fixed `as_of`:** if `ready_at` is unknown as of `as_of`, do not borrow future values from the snapshot.

### 5.1. States for the Post-Receipt Pipeline

| `availability_state` Outcome | Meaning |
| --- | --- |
| `READY_ON_TIME` | Ready at `as_of`, `0 ≤ ready_at − gateway_received_at ≤ 5 minutes`. |
| `READY_LATE` | Ready, but exceeded 5 minutes. |
| `PENDING_READY` | Not yet ready at `as_of`, **before** the 5-minute deadline. |
| `READY_SLA_BREACH` | Not yet ready at `as_of` and **past** deadline. |
| `CLOCK_ORDER_SUSPECT` | `ready_at < gateway_received_at` despite shared process definitions; verify clock/semantics. |
| `CHECK_ERROR` | Failed to retrieve state/snapshot; cannot prove ready or late. |

### 5.2. Separate States for Event Time

| `event_state` Outcome | Meaning |
| --- | --- |
| `EVENT_TO_READY_ON_TIME` | Event timestamp VERIFIED, not future-skewed, ready exists, and E2E lag ≤ 15 minutes. |
| `EVENT_TO_READY_LATE` | Comparable, but E2E lag > 15 minutes. |
| `EVENT_TIME_UNTRUSTED` | Missing/unverified instant, zone, or source clock. |
| `NEAR_FUTURE_SKEW` | Event time **slightly in the future** relative to gateway; check skew, exclude from E2E PASS. |
| `FUTURE_CLOCK_SUSPECT` | Event time exceeds published future-skew threshold. |
| `NOT_READY_FOR_E2E` | No ready data at `as_of`; never default E2E lag to 0. |
| `INVALID_READY_ORDER` | Ready time ordered impossibly relative to gateway; investigate. |

An event can be **READY_ON_TIME** for the post-receipt pipeline yet **EVENT_TIME_UNTRUSTED** for the source mark. That is not a contradiction: they are **two distinct measurements**.

### 5.3. Boundary Comparison Operators

If the contract specifies `≤`:

- Ready at exactly **5 minutes** after gateway → `READY_ON_TIME`.
- Not ready at `as_of = gateway_received_at + 5 minutes` → `READY_SLA_BREACH`.
- E2E lag exactly **15 minutes** → `EVENT_TO_READY_ON_TIME`.
- Event time at exactly **gateway + 2 minutes** → `NEAR_FUTURE_SKEW`; strictly greater than 2 minutes becomes `FUTURE_CLOCK_SUSPECT`.

Never swap `≤` for `<` or vice versa out of SQL habit; that is a **boundary policy change** requiring explicit tests.

## 6. Example Table: Different Causes, Different Actions

Assume all times are on 01/11/2026 in `+07:00`; event times E1–E5 parsed cleanly; only E1–E3 have verified source clocks and semantics. Contract uses 5 minutes post-gateway, 15 minutes end-to-end, and a 2-minute skew review limit.

| ID | `event_at` | Gateway | Ready | Post-Gateway Pipeline | Event-to-Ready Conclusion |
| --- | --- | --- | --- | --- | --- |
| E1 | 09:00 | 09:03 | 09:04 | **READY_ON_TIME**, 1 min | **ON_TIME**, 4 min. |
| E2 | 09:00 | 09:14 | 09:16 | **READY_ON_TIME**, 2 min | **LATE**, 16 min. |
| E3 | 09:00 | 09:01 | 09:08 | **READY_LATE**, 7 min | **ON_TIME**, 8 min. |
| E4 | 09:11 | 09:10 | 09:12 | **READY_ON_TIME**, 2 min | **NEAR_FUTURE_SKEW**; do not claim E2E. |
| E5 | 09:20 | 09:10 | 09:12 | **READY_ON_TIME**, 2 min | **FUTURE_CLOCK_SUSPECT**; do not claim E2E. |
| E6 | Unparseable string | 09:10 | 09:11 | **READY_ON_TIME**, 1 min | **EVENT_TIME_UNTRUSTED**. |
| E7 | 09:00 | 09:01 | Missing | At `as_of=09:04` → **PENDING_READY**; at `as_of=09:10` → **READY_SLA_BREACH** | **NOT_READY_FOR_E2E**. |
| E8 | 09:00 | 09:10 | 09:09 | **CLOCK_ORDER_SUSPECT** | **INVALID_READY_ORDER**; omit lag. |

Across E1–E6, the **pipeline ready within 5 minutes** rate over the six ready, validly ordered records is **5/6 ≈ 83.33%** (only E3 exceeded 5 minutes). For **trusted event-time E2E**, only E1, E2, and E3 qualify; **2/3 ≈ 66.67%** met 15 minutes. Never merge the two ratios or omit their denominators.

**E4 and E5 must trigger clock-skew monitoring**, even though gateway-to-ready was fast. Applying `GREATEST(0, ready_at-event_at)` and calling it E2E would disguise clock bugs as ultra-low latency.

### Why Must E7 Not Be Marked Overdue Too Early?

At `as_of=09:04`, E7 arrived at the gateway only 3 minutes ago, still inside the 5-minute window. Treating every `ready_at IS NULL` as FAIL at that moment wrongly penalizes in-flight records within tolerance.

Yet past 09:06 with no ready timestamp, do not **exclude E7 from the denominator** forever just because `ready_at` is missing. Route it into **READY_SLA_BREACH**, then measure recovery duration separately.

## 7. PostgreSQL: Absolute Instants and Time Zone Syntax

PostgreSQL distinguishes:

- `TIMESTAMP WITHOUT TIME ZONE` (written `TIMESTAMP`): calendar date-time **without zone or offset**.
- `TIMESTAMP WITH TIME ZONE` (written `TIMESTAMPTZ`): represents an **instant**; displayed converted to the session timezone. PostgreSQL **does not preserve the original zone ID or offset** from a `TIMESTAMPTZ` column alone.

To preserve full source evidence, store **raw string, zone ID/offset, and normalized instant** in separate columns.

### 7.1. Converting an Instant to Vietnam Time

~~~sql
SELECT
    TIMESTAMPTZ '2026-11-01 02:00:00+00'
        AS instant_utc,
    TIMESTAMPTZ '2026-11-01 02:00:00+00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
        AS local_time_vietnam;
~~~

The local output is **`2026-11-01 09:00:00`** in Vietnam. Applying `timestamptz AT TIME ZONE zone` returns a **zone-less timestamp** formatted in that region; do not treat this local value as an instant on its own.

### 7.2. The Reverse Direction of `AT TIME ZONE`

~~~sql
SELECT
    TIMESTAMP '2026-11-01 09:00:00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
        AS assumed_instant;
~~~

Here `timestamp without time zone AT TIME ZONE zone` **interprets** a local date-time under that zone’s rules to yield a `timestamptz`. Use this only when the **source contract guarantees** the local string genuinely represents `Asia/Ho_Chi_Minh`.

**Never apply this blindly to ambiguous DST hours**: PostgreSQL picks a single interpretation per engine rules, yet that default choice does not prove what the source actually meant. For zones with DST, detect ambiguity or gaps via code/zone rules or source metadata **before storing an instant**.

### 7.3. Store `event_at_raw` and Parse State

~~~text
raw_pipeline_events(
    ingest_id BIGINT PRIMARY KEY,
    tenant_id TEXT,
    producer_id TEXT,
    event_id TEXT,
    event_at_raw TEXT,               -- preserve raw source string
    source_zone_id TEXT,             -- if supplied/verified by source
    event_at_utc TIMESTAMPTZ,        -- populated only when parsed to instant
    event_time_trust TEXT,           -- VERIFIED / PARSED_UNVERIFIED / ...
    gateway_received_at TIMESTAMPTZ NOT NULL,
    ready_at TIMESTAMPTZ
)
~~~

Assume **gateway_received_at** is stamped by a platform-controlled gateway, and **ready_at** is stamped by the serving layer within the same sufficiently synchronized clock domain to evaluate a 5-minute SLA. If they originate from two significantly skewed hosts, verify clock health or use an appropriately grounded latency metric rather than treating raw difference as exact processing time.

## 8. SQL: Classifying Latency When Event Timestamps May Be Untrusted

Measurement operates per **physical receipt**, without implicitly assuming one row equals one logical event. If an SLA covers **business events**, handle retries by `(tenant_id, producer_id, event_id)` or contract-approved key with first-seen/ready rules. Example rows already have `event_at_utc` parsed by a controlled component, with `event_time_trust='VERIFIED'` set only when trust evidence exists.

**Measurement scope:** receipts in `[2026-11-01 00:00, 2026-11-02 00:00)` UTC+07. **As-of:** `2026-11-02 06:00+07`. Ready timestamps **after as-of** must not retroactively alter as-of state.

### 8.1. Two Independent States: Pipeline Availability and Event-to-Ready

~~~sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-11-02 06:00:00+07' AS as_of,
        INTERVAL '5 minutes' AS ready_sla,
        INTERVAL '15 minutes' AS event_sla,
        INTERVAL '2 minutes' AS max_future_skew
),
scoped AS (
    SELECT
        e.ingest_id,
        e.tenant_id,
        e.producer_id,
        e.event_id,
        e.event_at_raw,
        e.event_at_utc,
        e.event_time_trust,
        e.gateway_received_at,
        CASE
            WHEN e.ready_at <= p.as_of THEN e.ready_at
            ELSE NULL
        END AS ready_asof,
        p.as_of, p.ready_sla, p.event_sla, p.max_future_skew
    FROM raw_pipeline_events AS e
    CROSS JOIN params AS p
    WHERE e.gateway_received_at >=
          TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND e.gateway_received_at <
          TIMESTAMPTZ '2026-11-02 00:00:00+07'
),
evaluated AS (
    SELECT
        s.*,
        CASE
            WHEN ready_asof IS NOT NULL
             AND ready_asof < gateway_received_at
                THEN 'CLOCK_ORDER_SUSPECT'
            WHEN ready_asof IS NOT NULL
             AND ready_asof <= gateway_received_at + ready_sla
                THEN 'READY_ON_TIME'
            WHEN ready_asof IS NOT NULL
                THEN 'READY_LATE'
            WHEN as_of >= gateway_received_at + ready_sla
                THEN 'READY_SLA_BREACH'
            ELSE 'PENDING_READY'
        END AS availability_state,
        CASE
            WHEN event_time_trust IS DISTINCT FROM 'VERIFIED'
              OR event_at_utc IS NULL
                THEN 'EVENT_TIME_UNTRUSTED'
            WHEN event_at_utc > gateway_received_at + max_future_skew
                THEN 'FUTURE_CLOCK_SUSPECT'
            WHEN event_at_utc > gateway_received_at
                THEN 'NEAR_FUTURE_SKEW'
            WHEN ready_asof IS NULL
                THEN 'NOT_READY_FOR_E2E'
            WHEN ready_asof < gateway_received_at
                THEN 'INVALID_READY_ORDER'
            WHEN ready_asof <= event_at_utc + event_sla
                THEN 'EVENT_TO_READY_ON_TIME'
            ELSE 'EVENT_TO_READY_LATE'
        END AS event_state
    FROM scoped AS s
)
SELECT
    ingest_id,
    COALESCE(NULLIF(BTRIM(producer_id), ''),
             '__MISSING_PRODUCER__') AS producer_group,
    availability_state,
    event_state,
    CASE WHEN availability_state IN (
             'READY_ON_TIME', 'READY_LATE'
         )
         THEN EXTRACT(
             EPOCH FROM (ready_asof - gateway_received_at)
         )
         ELSE NULL
    END AS gateway_to_ready_seconds,
    CASE WHEN event_state IN (
             'EVENT_TO_READY_ON_TIME', 'EVENT_TO_READY_LATE'
         )
         THEN EXTRACT(
             EPOCH FROM (ready_asof - event_at_utc)
         )
         ELSE NULL
    END AS verified_event_to_ready_seconds
FROM evaluated
ORDER BY producer_group, ingest_id;
~~~

**How to read this query:**

1. `ready_asof` excludes ready times **after** `as_of`; those records remain unready **at inspection time**.
2. `availability_state` depends on gateway and ready, **never on `event_at`**. It returns `READY_SLA_BREACH` for overdue unready rows, avoiding falsely clean denominators.
3. `event_state` evaluates E2E only when the source is **VERIFIED**, not in the future relative to gateway, and ready is validly ordered.
4. Successfully parsed `event_at_utc` with `event_time_trust='PARSED_UNVERIFIED'` **does not** enter the E2E denominator. When the source is untrusted, do not publish lag as fact.
5. `NEAR_FUTURE_SKEW` or `FUTURE_CLOCK_SUSPECT` rows can still be `READY_ON_TIME` from gateway; preserve both verdicts.
6. `gateway_to_ready_seconds` and `verified_event_to_ready_seconds` remain `NULL` when **unmeasurable**, never 0 seconds.
7. `received_at` and `ready_at` are assumed trustworthy enough for the SLA. Otherwise, time governance must emit `CHECK_ERROR` or `UNTRUSTED_PIPELINE_CLOCK` before evaluating.

### 8.2. Computing Rates Without Dropping Unmatured Events

Keep the `params`, `scoped`, and `evaluated` CTEs above and replace the final `SELECT` with:

~~~sql
SELECT
    COALESCE(NULLIF(BTRIM(producer_id), ''),
             '__MISSING_PRODUCER__') AS producer_group,
    COUNT(*) AS observed_receipts,
    COUNT(*) FILTER (
        WHERE availability_state = 'READY_ON_TIME'
    ) AS ready_on_time,
    COUNT(*) FILTER (
        WHERE availability_state = 'READY_LATE'
    ) AS ready_late,
    COUNT(*) FILTER (
        WHERE availability_state = 'READY_SLA_BREACH'
    ) AS ready_breach_not_yet_available,
    COUNT(*) FILTER (
        WHERE availability_state = 'PENDING_READY'
    ) AS pending_not_yet_due,
    COUNT(*) FILTER (
        WHERE availability_state = 'CLOCK_ORDER_SUSPECT'
    ) AS invalid_ready_order,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE availability_state = 'READY_ON_TIME'
        )
        / NULLIF(
            COUNT(*) FILTER (
                WHERE availability_state IN (
                    'READY_ON_TIME',
                    'READY_LATE',
                    'READY_SLA_BREACH'
                )
            ), 0
        ), 2
    ) AS ready_sla_pass_pct_on_decided,
    COUNT(*) FILTER (
        WHERE event_state IN (
            'EVENT_TO_READY_ON_TIME', 'EVENT_TO_READY_LATE'
        )
    ) AS verified_e2e_comparable,
    COUNT(*) FILTER (
        WHERE event_state = 'EVENT_TO_READY_ON_TIME'
    ) AS verified_e2e_on_time,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE event_state = 'EVENT_TO_READY_ON_TIME'
        )
        / NULLIF(
            COUNT(*) FILTER (
                WHERE event_state IN (
                    'EVENT_TO_READY_ON_TIME',
                    'EVENT_TO_READY_LATE'
                )
            ), 0
        ), 2
    ) AS verified_e2e_on_time_pct,
    COUNT(*) FILTER (
        WHERE event_state IN (
            'NEAR_FUTURE_SKEW', 'FUTURE_CLOCK_SUSPECT'
        )
    ) AS clock_skew_suspect_count,
    COUNT(*) FILTER (
        WHERE event_state = 'EVENT_TIME_UNTRUSTED'
    ) AS untrusted_event_time_count
FROM evaluated
GROUP BY COALESCE(NULLIF(BTRIM(producer_id), ''),
                  '__MISSING_PRODUCER__')
ORDER BY observed_receipts DESC;
~~~

**Explicit denominators explained:**

- `ready_sla_pass_pct_on_decided` includes only concluded pass/late/breach states; not-yet-due **PENDING_READY** counts as neither FAIL nor PASS. `CLOCK_ORDER_SUSPECT` is reported separately because the measurement cannot be validated.
- `verified_e2e_on_time_pct` covers only rows with **verified event time and comparable E2E**. It **does not** answer “what percentage of system-wide events have valid timestamps?”—for that, report `verified_e2e_comparable`/total checked and excluded statuses.
- `ready_breach_not_yet_available` must remain in the decided SLA denominator; dropping it artificially boosts the rate.
- When denominator = 0, `NULLIF` returns **NULL** for an undefined rate, **never** 100%.
- Results here operate per **physical receipt**. If a broker redelivers events multiple times, metrics can skew; logical-event metrics require proper keys and SLA rules for **first received** vs. **last received**.

### 8.3. SQL for Detecting Clock Skew and Negative Lag

A profiling report must retain **signed values** before deciding remediation:

~~~sql
SELECT
    tenant_id, producer_id, event_id, ingest_id,
    event_at_raw,
    event_at_utc,
    gateway_received_at,
    EXTRACT(
        EPOCH FROM (gateway_received_at - event_at_utc)
    ) AS signed_source_to_gateway_seconds
FROM raw_pipeline_events
WHERE gateway_received_at >=
      TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND gateway_received_at <
      TIMESTAMPTZ '2026-11-02 00:00:00+07'
  AND event_at_utc IS NOT NULL
  AND event_at_utc > gateway_received_at
ORDER BY signed_source_to_gateway_seconds ASC, ingest_id;
~~~

The query surfaces events whose timestamp **exceeds gateway time**. Results serve as clock and semantics diagnostics; **do not** automatically assume a broken device clock if the field actually denotes a **scheduled future time** rather than an occurred event.

**Never** use `ABS(gateway_received_at - event_at_utc)` to measure latency: taking absolute values turns anomalous negative lag into normal-looking positive lag.

## 9. Java 17+: Zone-Aware Parsing Without Hiding DST Errors

Java `java.time` distinguishes:

- `Instant`: an absolute point in time.
- `OffsetDateTime`: local date-time with an offset, convertible to an instant.
- `LocalDateTime`: no zone or offset; cannot determine an instant alone.
- `ZoneId` and `ZoneRules`: timezone rules capable of detecting ambiguous or non-existent DST hours.
- `Duration`: elapsed time between validated instants.

### 9.1. A Parser Preserving Error States

The Java parser below prefers timestamps with an **explicit offset**. When given only local time and a zone ID, it accepts only if **exactly one** valid offset exists at that local time. During repeated DST hours, it requires the source to supply the offset rather than choosing a default.

~~~java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.List;

enum ParseState {
    OK,
    MISSING_TIME,
    INVALID_FORMAT,
    UNKNOWN_ZONE,
    OFFSET_ZONE_CONFLICT,
    AMBIGUOUS_LOCAL_TIME,
    NONEXISTENT_LOCAL_TIME
}

record ParsedEventTime(
        ParseState state, Instant instant, String reasonCode) {}

final class EventTimestampParser {
    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }

    static ParsedEventTime parse(String raw, String zoneIdText) {
        if (blank(raw)) {
            return new ParsedEventTime(
                    ParseState.MISSING_TIME, null, "RAW_TIME_MISSING");
        }

        ZoneId zone = null;
        if (!blank(zoneIdText)) {
            try {
                zone = ZoneId.of(zoneIdText);
            } catch (java.time.DateTimeException ex) {
                return new ParsedEventTime(
                        ParseState.UNKNOWN_ZONE, null, "ZONE_ID_INVALID");
            }
        }

        // Offset format, e.g. 2026-11-01T01:30:00-04:00
        try {
            OffsetDateTime withOffset = OffsetDateTime.parse(
                    raw, DateTimeFormatter.ISO_OFFSET_DATE_TIME);
            if (zone != null) {
                List<ZoneOffset> allowed = zone.getRules()
                        .getValidOffsets(withOffset.toLocalDateTime());
                if (!allowed.contains(withOffset.getOffset())) {
                    return new ParsedEventTime(
                            ParseState.OFFSET_ZONE_CONFLICT,
                            null, "OFFSET_NOT_VALID_FOR_ZONE_AT_LOCAL_TIME");
                }
            }
            return new ParsedEventTime(
                    ParseState.OK, withOffset.toInstant(), "EXPLICIT_OFFSET");
        } catch (DateTimeParseException ignored) {
            // Try local-time format; if that also fails, return INVALID_FORMAT.
        }

        LocalDateTime local;
        try {
            local = LocalDateTime.parse(
                    raw, DateTimeFormatter.ISO_LOCAL_DATE_TIME);
        } catch (DateTimeParseException ex) {
            return new ParsedEventTime(
                    ParseState.INVALID_FORMAT, null, "NOT_ISO_DATE_TIME");
        }

        if (zone == null) {
            return new ParsedEventTime(
                    ParseState.UNKNOWN_ZONE, null, "LOCAL_TIME_WITHOUT_ZONE");
        }
        List<ZoneOffset> offsets = zone.getRules()
                .getValidOffsets(local);
        if (offsets.isEmpty()) {
            return new ParsedEventTime(
                    ParseState.NONEXISTENT_LOCAL_TIME, null, "DST_GAP");
        }
        if (offsets.size() > 1) {
            return new ParsedEventTime(
                    ParseState.AMBIGUOUS_LOCAL_TIME, null, "DST_OVERLAP");
        }
        return new ParsedEventTime(
                ParseState.OK, local.toInstant(offsets.get(0)),
                "UNIQUE_LOCAL_TIME_IN_ZONE");
    }
}
~~~

**Expected sample outputs:**

| Input | Zone ID (if any) | Outcome |
| --- | --- | --- |
| `2026-11-01T09:00:00+07:00` | `Asia/Ho_Chi_Minh` | `OK` → `2026-11-01T02:00:00Z`. |
| `2026-11-01T01:30:00-04:00` | `America/New_York` | `OK` → `2026-11-01T05:30:00Z`. |
| `2026-11-01T01:30:00-05:00` | `America/New_York` | `OK` → `2026-11-01T06:30:00Z`. |
| `2026-11-01T01:30:00` | `America/New_York` | `AMBIGUOUS_LOCAL_TIME`. |
| `2026-03-08T02:30:00` | `America/New_York` | `NONEXISTENT_LOCAL_TIME`. |
| `2026-11-01T09:00:00` | None | `UNKNOWN_ZONE`. |
| `2026-11-01T09:00:00+00:00` | `Asia/Ho_Chi_Minh` | `OFFSET_ZONE_CONFLICT`. |

**Limitation:** `ParseState.OK` proves only that **an instant can be resolved under the provided format/zone**. It does not verify the source clock ran accurately, the field means “occurred,” or the sender did not enter a bogus time. Accepting a zone ID/offset must rely on source contracts and authoritative data, **not** an untrusted self-declared string treated as verified.

### 9.2. Java: Measuring Two SLAs While Preserving Clock-Skew State

This function takes a **parsed `Instant`** and a `trustedEventClock` flag determined **externally** from clock/source telemetry. It never infers that flag from parse success.

~~~java
import java.time.Duration;
import java.time.Instant;

enum AvailabilityState {
    READY_ON_TIME,
    READY_LATE,
    PENDING_READY,
    READY_SLA_BREACH,
    CLOCK_ORDER_SUSPECT
}

enum EventLagState {
    EVENT_TO_READY_ON_TIME,
    EVENT_TO_READY_LATE,
    EVENT_TIME_UNTRUSTED,
    NEAR_FUTURE_SKEW,
    FUTURE_CLOCK_SUSPECT,
    NOT_READY_FOR_E2E,
    INVALID_READY_ORDER
}

record TimeAssessment(
        AvailabilityState availability,
        EventLagState eventLag,
        Duration gatewayToReady,
        Duration eventToReady) {}

final class TimelinessRule {
    private static final Duration READY_SLA =
            Duration.ofMinutes(5);
    private static final Duration EVENT_SLA =
            Duration.ofMinutes(15);
    private static final Duration MAX_FUTURE_SKEW =
            Duration.ofMinutes(2);

    static TimeAssessment evaluate(
            Instant eventInstant,
            boolean trustedEventClock,
            Instant gatewayReceived,
            Instant readyAt,
            Instant asOf) {

        if (gatewayReceived == null || asOf == null
                || gatewayReceived.isAfter(asOf)) {
            throw new IllegalArgumentException(
                    "Missing or inconsistent trusted clock context");
        }

        // Do not use a readyAt that only appeared after asOf.
        Instant readyAsOf = readyAt != null && !readyAt.isAfter(asOf)
                ? readyAt
                : null;

        AvailabilityState available;
        Duration gatewayLag = null;
        if (readyAsOf != null
                && readyAsOf.isBefore(gatewayReceived)) {
            available = AvailabilityState.CLOCK_ORDER_SUSPECT;
        } else if (readyAsOf != null) {
            gatewayLag = Duration.between(gatewayReceived, readyAsOf);
            available = gatewayLag.compareTo(READY_SLA) <= 0
                    ? AvailabilityState.READY_ON_TIME
                    : AvailabilityState.READY_LATE;
        } else {
            available = !asOf.isBefore(
                    gatewayReceived.plus(READY_SLA))
                    ? AvailabilityState.READY_SLA_BREACH
                    : AvailabilityState.PENDING_READY;
        }

        EventLagState eventState;
        Duration eventLag = null;
        if (eventInstant == null || !trustedEventClock) {
            eventState = EventLagState.EVENT_TIME_UNTRUSTED;
        } else if (eventInstant.isAfter(
                gatewayReceived.plus(MAX_FUTURE_SKEW))) {
            eventState = EventLagState.FUTURE_CLOCK_SUSPECT;
        } else if (eventInstant.isAfter(gatewayReceived)) {
            eventState = EventLagState.NEAR_FUTURE_SKEW;
        } else if (readyAsOf == null) {
            eventState = EventLagState.NOT_READY_FOR_E2E;
        } else if (readyAsOf.isBefore(gatewayReceived)) {
            eventState = EventLagState.INVALID_READY_ORDER;
        } else {
            eventLag = Duration.between(eventInstant, readyAsOf);
            eventState = eventLag.compareTo(EVENT_SLA) <= 0
                    ? EventLagState.EVENT_TO_READY_ON_TIME
                    : EventLagState.EVENT_TO_READY_LATE;
        }
        return new TimeAssessment(
                available, eventState, gatewayLag, eventLag);
    }
}
~~~

**Implementation reminders:**

- `gatewayReceived`, `readyAt`, and `asOf` must all be instants generated from **sufficiently trusted time sources**; if pipeline clocks fail, the integration layer should return `CHECK_ERROR` or `UNTRUSTED_PIPELINE_CLOCK` rather than invoking this function with unverified timestamps.
- `Duration.between` needs no conversion through `LocalDateTime`, avoiding offset loss. Measure only after confirming instants share compatible semantics.
- `trustedEventClock` must never be set to `true` merely because an ISO string parsed. Source clock-health and metadata govern trust.
- The code treats `readyAt > asOf` as **unready at as-of**, even if a later load timestamp is already visible now. To reproduce historical reports, maintain **snapshots/versioned event logs**; if `ready_at` is overwritten in place, this function alone cannot recover earlier states.
- For extreme inputs or boundary timestamps, guard against `Instant.plus`/parse exceptions; enforce schema bounds and handle exceptions explicitly rather than letting execution errors pass as PASS.
- The code hardcodes illustrative thresholds; in production, load rule ID, version, event type, tenant, and SLA from **approved configuration**.

## 10. Watermark, Out-of-Order, and Late Events Are Not the Same Failure

An **event-time** processing pipeline must distinguish when an event actually/reportedly occurred from **when it arrived at the system**. Data may arrive out of order due to networks, batching, retries, or offline devices.

### 10.1. Late Events vs. Late Results

- **Late arrival:** event occurred earlier yet reached the gateway later.
- **Out-of-order:** event carries an event time earlier than a previously processed event.
- **Late processing:** event entered the system yet the pipeline produced output slowly.
- **Late availability:** output/feature/report became ready past consumption deadline.

A late-arriving event processed in 1 second **does not** mean it met a 15-minute E2E SLA. Conversely, an event with an untrusted source timestamp cannot have late arrival assessed from that timestamp, though post-gateway latency can still be measured.

### 10.2. Watermarks Differ from Current Wall Clock

A **watermark** is a progress concept in event-time processing: it expresses **the engine/policy’s expected completeness mark**, not simply `CURRENT_TIMESTAMP - 5 minutes`. Watermarks depend on observed events, potential late arrivals, sources/partitions, and processing strategies.

For example, a system closes window `[09:00, 09:10)` once the watermark passes the close mark. If a genuine 09:07 event arrives at 09:20, policy must choose:

1. **Route to late-event side output/quarantine**, rather than silently mutating finalized results; or
2. **Update/retract published results** per engine capabilities and downstream contracts; or
3. **Versioned backfill**, publishing an amended result while preserving the audit trail.

Which choice applies depends on consumption purpose and latency contracts. Never overwrite a late event’s `event_at` to `09:20` to force it into a newer window; that corrupts source time semantics.

### 10.3. Grace and Allowed Lateness Have Multiple Meanings

Do not confuse:

- **Replica/pipeline grace:** buffer allowed for existing records to propagate to target.
- **Allowed lateness for event-time windows:** duration during which updates to a window are accepted after progress passes its end.
- **Clock skew tolerance:** bound before suspecting a source clock is fast/slow.
- **Business deadline:** point after which data loses decision value.

“5 minutes” across these four concepts can have **different values**, owners, and denominators. Increasing clock-skew tolerance does not improve network latency; increasing allowed lateness can delay finalizing reports.

### 10.4. Never Assume Events Always Arrive On Time and Complete

A source that stops emitting produces **0 late events** because zero events arrive. To verify completeness and freshness, rely on manifests, heartbeats, and expected sequences:

- How many IDs/sequences are expected in the period?
- How many arrived before deadline?
- Do heartbeats confirm the source is alive?
- Are watermarks/consumer checkpoints advancing?
- Are post-deadline arrivals processed and tagged late?

Monitor `NO_DATA` and `MISSING_EXPECTED_EVENTS` alongside latency to avoid dashboards showing “100% on time” over **an empty set**.

## 11. Managing Time Zones and Precision at the Data Layer

### 11.1. What Should a Time Contract Mandate?

An event-occurrence contract may require:

| Attribute | Illustrative Rule |
| --- | --- |
| `event_at` | ISO 8601 with **explicit offset** (UTC `Z` or `±HH:MM`). |
| `event_time_semantics` | “When the event actually occurred,” never for scheduled future appointments. |
| `source_zone_id` | Required when expressing regional business calendars; validated against offset. |
| `event_at_raw` | Preserved verbatim for lineage and re-parsing. |
| `event_at_utc` | Normalized instant after successful parse. |
| `timestamp_precision` | Millisecond, microsecond, or second per source capability. |
| `clock_health` | Sync state / estimated offset, check time, and verification source. |
| `gateway_received_at` | Stamped by ingestion system itself, never copied blindly from client headers. |
| `rule_version` | Version of parser, SLA, DST handling, and skew thresholds. |
| `as_of / snapshot_id` | Evaluation mark and version for report reproducibility. |

If a system only accepts integer epochs, enforce `s`/`ms`/`µs` units per field/schema. Misreading seconds vs. milliseconds shifts time scales by **1,000x**.

### 11.2. Precision Affects SLA Thresholds

If a source records time only to **seconds**, timestamps cannot determine the order of two events 100 ms apart. If a source records only a date without time of day, there is no basis to measure a 5-minute SLA from event time.

Coarse timestamps can support **daily reports** while remaining unfit for **second-level on-time verdicts**. An appropriate status is `INSUFFICIENT_PRECISION` or a policy-defined `EVENT_TIME_UNTRUSTED` category—never default a bare date to 00:00 and measure lag down to seconds.

### 11.3. Never Replace Source Timestamps with Current Time

Shortcuts that manufacture falsely clean metrics:

- `COALESCE(event_at, gateway_received_at)` and pretending missing event times have 0 E2E lag.
- `GREATEST(0, lag)` on negative lags to report low average latency.
- `AT TIME ZONE current_setting('TimeZone')` when sources lack a zone.
- Overwriting `event_at = received_at` when events arrive late.
- Substituting `NOW()` when `ready_at` is NULL to mark unready records “processed.”
- Stripping offsets when mixing `Z` and `+07:00` local times and comparing strings.

Instead, **preserve raw**, record unmeasurable states, and use **explicitly named alternative marks** when measuring gateway-to-ready alone—never calling it event-to-ready.

## 12. Pipeline Monitoring and Error Record Handling

### 12.1. What Should Dashboards Include?

| Group | Metrics | Meaning |
| --- | --- | --- |
| **Time verifiability** | `verified_event_time_count` / scoped events; breakdown by parse/zone/clock. | Shows how many events **can** measure E2E. |
| **Source clocks** | `near_future_skew_count`, `future_clock_suspect_count`, signed source-to-gateway lag distribution. | Detects drifting source clocks or config errors. |
| **Post-gateway processing** | `gateway_to_ready_p50/p95/p99` over measurable records, plus unready count. | Measures processing performance within platform control. |
| **SLA** | `READY_ON_TIME`, `READY_LATE`, `READY_SLA_BREACH`, `PENDING_READY`; rates over decided sets. | Prevents dropping overdue unready rows. |
| **End-to-end SLA** | `EVENT_TO_READY_ON_TIME` rate over verified event times, plus coverage. | Evaluates event-based timeliness with evidence. |
| **Out-of-order/late events** | Post-watermark arrivals, windows requiring updates/backfills. | Surfaces event-time delays. |
| **Freshness/source** | Heartbeats, `NO_DATA`, expected vs. arrived counts, sequence gaps. | Prevents silent data loss from looking “zero-lag.” |
| **Time-system health** | Clock sync alarms, per-device offset/drift, `CLOCK_ORDER_SUSPECT`. | Separates timestamp bugs from pipeline bugs. |
| **Recovery** | Quarantined count, fixed count, backlog age, post-backfill results. | Tracks whether data recovers accurately and fast. |

When computing p95/p99 percentiles, use only **valid durations** and publish sample counts. Measuring lag solely over **already-ready** records must never hide overdue unready records; maintain a separate **breach backlog** metric.

### 12.2. Classify Causes Before Fixing

~~~mermaid
flowchart TD
    A[Receive data and preserve raw timestamp] --> B[Check semantics and parse]
    B --> C{Valid instant/zone?}
    C -->|No| D[INVALID / UNKNOWN_ZONE / DST: request source fix]
    C -->|Yes| E[Check source clock evidence]
    E --> F{Event time trusted?}
    F -->|No| G[EVENT_TIME_UNTRUSTED: measure pipeline separately]
    F -->|Yes| H{Event time in future vs. gateway?}
    H -->|Yes| I[Classify clock skew and investigate]
    H -->|No| J[Measure event-to-ready against SLA]
    G --> K[Measure gateway-to-ready against SLA]
    I --> K
    J --> K
    K --> L{Ready on time?}
    L -->|Yes| M[Record PASS under proper measurement type]
    L -->|Not yet due| N[PENDING_READY: keep monitoring]
    L -->|Late/overdue| O[READY_LATE / SLA_BREACH: remediate]
    D --> P[Quarantine or store unverified state]
    O --> Q[Inspect queue/CDC/source, idempotent backfill]
    Q --> R[Reconcile + save as-of/version]
    P --> R
    N --> R
~~~

Diagram note: `CHECK_ERROR` (snapshot retrieval or check execution failure) must be isolated separately and never routed into PASS. When event time is untrusted, measure **only** gateway-to-ready if gateway and ready clocks/semantics are validated.

### 12.3. Actions by Error Category

| Status | Remediation Path |
| --- | --- |
| `INVALID_FORMAT` / `UNKNOWN_ZONE` | Verify timestamp contract and timezone/offset with source; log raw and parse failure reason. |
| `AMBIGUOUS_LOCAL_TIME` / `NONEXISTENT_LOCAL_TIME` | Require offset/instant or approved DST resolution policy; never pick arbitrarily. |
| `CLOCK_SKEW_SUSPECT` | Check NTP/PTP telemetry, gateway clock, stamping point, manual clock adjustments, and drift. |
| `READY_LATE` | Locate bottlenecks in queues, transforms, storage, serving refreshes, and resource contention. |
| `READY_SLA_BREACH` | Keep backlog in SLA denominator, alert and prioritize by impact; never stamp fake readiness. |
| `PENDING_READY` | Monitor until deadline without prematurely marking PASS/FAIL. |
| `LATE_EVENT_AFTER_WATERMARK` | Apply versioned side-output/correction/backfill policy; never alter event time to fit window. |
| `CHECK_ERROR` | Retry with bounds, maintain unverified status; protect consumption points. |

### 12.4. Reruns and Recovery Must Be Reproducible

Each timeliness result should record:

~~~text
run_id
rule_id / rule_version
source / tenant / event_key / ingest_id
event_at_raw / event_at_utc / parse_state / clock_trust_state
gateway_received_at / ready_at / as_of
source_zone_id / zone_rules_version (if applicable)
SLA definition / lag values / result states
evidence_ref / owner / remediation_status
~~~

If data arrives after `as_of`, preserve the **old as-of conclusion** and publish a **re-evaluation result** at a new `as_of` rather than overwriting history. Backfills require **idempotency by logical event key**, duplicate checks, and expected-count reconciliation. Loading a record past deadline improves **completeness**, but does not retroactively turn it **on-time at the passed deadline**.

## 13. Boundary Test Suite

| Case | Input | Expected Outcome |
| --- | --- | --- |
| T01 | `2026-11-01T09:00:00+07:00` | Parses to `2026-11-01T02:00:00Z`. |
| T02 | `2026-11-01T02:00:00Z` | Identical instant to T01. |
| T03 | Local `2026-11-01T01:30:00`, New York | `AMBIGUOUS_LOCAL_TIME`. |
| T04 | Local `2026-03-08T02:30:00`, New York | `NONEXISTENT_LOCAL_TIME`. |
| T05 | New York `2026-11-01T01:30:00-04:00` | UTC `05:30`, distinct from `-05:00`. |
| T06 | Offset `+00:00` with zone `Asia/Ho_Chi_Minh` at 09:00 | `OFFSET_ZONE_CONFLICT`. |
| T07 | Local time without zone | `UNKNOWN_ZONE`. |
| T08 | Epoch integer misread between `s`/`ms` | `INVALID_FORMAT/UNIT_MISMATCH` or rejected by source rule; never treated as current. |
| T09 | Event 1 minute ahead of gateway | `NEAR_FUTURE_SKEW` under illustrative 2-minute threshold. |
| T10 | Event 10 minutes in future | `FUTURE_CLOCK_SUSPECT`. |
| T11 | Ready exactly 5 minutes after gateway | `READY_ON_TIME`, due to `≤`. |
| T12 | Not ready, as-of exactly 5 minutes after gateway | `READY_SLA_BREACH`. |
| T13 | Not ready, 3 minutes since gateway | `PENDING_READY`, neither PASS nor FAIL. |
| T14 | Ready 1 minute before gateway | `CLOCK_ORDER_SUSPECT`, never use negative lag as passing. |
| T15 | Validly parsed event time, unverified device clock | `EVENT_TIME_UNTRUSTED`; post-gateway SLA still measurable. |
| T16 | Event-to-ready exactly 15 minutes, verified clock | `EVENT_TO_READY_ON_TIME` on boundary. |
| T17 | Data became ready after as-of, now visible | At the old as-of, still **not ready**. |
| T18 | Two records with same event ID from retry on two days | Do not count as two logical events in event-level SLA; enforce idempotency. |
| T19 | Source emits zero events, on-time rate SLA | Rate is **indeterminate** with denominator 0; report `NO_DATA` against source expectations. |
| T20 | Clock stepped backward while task ran | Do not subtract local wall-clocks inside the same process; use appropriate monotonic clock. |

## 14. Practice Exercises

### Scenario A: Three Clocks and Two SLAs

An order stream enforces a **5-minute ready SLA from gateway**, a **15-minute E2E SLA from event time**, and a **2-minute clock-skew review threshold**. All times below are instants shown in `+07:00`:

| ID | Event | Gateway | Ready | Event Clock |
| --- | --- | --- | --- | --- |
| A | 09:00 | 09:03 | 09:04 | VERIFIED |
| B | 09:00 | 09:14 | 09:16 | VERIFIED |
| C | 09:00 | 09:01 | 09:08 | VERIFIED |
| D | 09:11 | 09:10 | 09:12 | VERIFIED yet in future |
| E | 09:20 | 09:10 | 09:12 | VERIFIED yet in future |
| F | No trusted instant | 09:10 | 09:11 | PARSED_UNVERIFIED |
| G | 09:00 | 09:01 | NULL | VERIFIED |

**Questions:**

1. Compute `gateway-to-ready lag` and `event-to-ready lag` for A, B, and C. Classify both SLAs.
2. Classify D and E for clock skew. Can you conclude E2E passes because `ready - event` is negative?
3. Can F pass the post-gateway ready SLA? Should F enter the event-to-ready denominator?
4. For G, at `as_of=09:04` and `as_of=09:10`, how does `availability` differ?
5. Across A–F, compute the `READY_ON_TIME` rate over ready records with valid time order, and the E2E on-time rate over records with sufficient basis.
6. If event A is redelivered by the broker the next day, how should the logical-event SLA be computed without inflating the denominator?

### Scenario B: Timezone/DST

An application stores historical data in `America/New_York`. A device sends:

~~~text
X: 2026-11-01T01:30:00-04:00
Y: 2026-11-01T01:30:00-05:00
Z: 2026-11-01T01:30:00        (no offset)
W: 2026-03-08T02:30:00        (no offset)
~~~

**Questions:**

1. Do X and Y represent the same instant? How far apart are they?
2. Can Z and W be converted to trustworthy instants by defaulting to the server’s offset?
3. Using only PostgreSQL `TIMESTAMPTZ`, can you still recover the **original zone ID** declared by the source?
4. When a local report buckets periods by New York dates, which time axis determines display dates, and why?
5. If a device’s clock is set 7 minutes fast, should the event-to-ready SLA be increased by 7 minutes so all records pass?

### Suggested Answers

**Scenario A**

1. A: gateway-to-ready **1 min** pass; E2E **4 min** pass. B: gateway-to-ready **2 min** pass; E2E **16 min** late. C: gateway-to-ready **7 min** late; E2E **8 min** pass.
2. D has `event_at` **1 minute ahead of gateway** → `NEAR_FUTURE_SKEW`. E is **10 minutes ahead** → `FUTURE_CLOCK_SUSPECT`. Never treat negative lag as passing E2E; inspect clocks/source semantics and keep both states separate.
3. F: `09:10 → 09:11` so **READY_ON_TIME** under gateway SLA. However, its event timestamp is unverified so F is **EVENT_TIME_UNTRUSTED**, excluded from the E2E denominator.
4. G at 09:04 has waited only **3 minutes** → `PENDING_READY`. At 09:10, **9 minutes** unready → `READY_SLA_BREACH`. If ready occurs later, report recovery time without erasing history.
5. Across A–F, only C missed the ready SLA; **5/6 ≈ 83.33%** passed. For E2E, only A/B/C have sufficient basis and **2/3 ≈ 66.67%** passed. Report coverage and excluded counts alongside.
6. Depending on SLA and event contract, use the **logical event key** and first valid ingress or verified source timestamp rather than counting a retry as a new event; track physical receipts and retries separately.

**Scenario B**

1. **No.** X is `2026-11-01T05:30:00Z`; Y is `2026-11-01T06:30:00Z`. The two instants are **1 hour** apart.
2. **No.** Z is ambiguous due to DST overlap; W falls in a non-existent DST gap. Require offset/instant metadata or an approved disambiguation policy rather than server defaults.
3. **Not from `TIMESTAMPTZ` alone.** It stores an instant and displays per session; persist `source_zone_id` and `event_at_raw` in separate columns for lineage.
4. Keep UTC instants for reconciliation/sorting, then convert to `America/New_York` using the zone rules **for that instant** when determining local business dates. Hardcoding `-04:00` year-round shifts dates wrongly.
5. **No.** Fix the clock at the source; if an accepted correction exists, store raw, offset/uncertainty, and version, then re-compare. Raising the SLA without justification hides errors rather than making timestamps accurate.

## Takeaways

- **Time zone, offset, local time, and instant are four different concepts.** Measuring latency requires converting two **trustworthy** timestamps to the same instant, never comparing local strings.
- **Parsing cleanly does not guarantee real-world accuracy.** Clock skew and mismatched semantics create false negative or positive lag; persist clock-trust states and reference clocks.
- **DST** produces **ambiguous or non-existent** local times. Never invent offsets or shifted hours without source metadata or an approved policy.
- Measure **gateway-to-ready SLA** separately from **event-to-ready SLA**; when event time is untrusted, post-gateway measurements remain useful while E2E stays indeterminate.
- Separate **`PENDING_READY`, `READY_SLA_BREACH`, `READY_LATE`, `CLOCK_SKEW_SUSPECT`, `EVENT_TIME_UNTRUSTED`, and `CHECK_ERROR`**; never use `COALESCE` or clamp negative lag to inflate pass rates.
- Design **as-of cutoffs, watermarks, late-event handling, and idempotent backfills** to report accurate point-in-time state without retroactively marking late arrivals on time.
- Within `DATA_QUALITY`, timeliness goes hand in hand with **completeness, validity, accuracy, consistency, and uniqueness**, backed by explicit-denominator SQL/Java metrics, per-source monitoring, and evidenced error handling.
