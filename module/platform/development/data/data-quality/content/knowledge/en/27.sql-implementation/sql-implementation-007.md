# Checking Validity Intervals and Event Ordering with Window Functions

> **Chapter:** SQL Implementation  
> **Module:** DATA_QUALITY  
> **Objective:** Use PostgreSQL window functions `LAG`, `LEAD`, `ROW_NUMBER`, `MAX ... OVER`, and interval-based reconciliation to detect empty/reversed validity intervals, overlaps, gaps, multiple concurrently effective records, out-of-order events, or late arrivals; distinguish valid-time, event-time, arrival-time, and system-time; design metrics with the right denominator, provenance, and statuses PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE/MISSING_RESULT; verify performance, remediate data with proper authorization, and practice with SQL/Java 17.

## 1. Why Can Properly Formatted Timestamps Still Be Bad Data Quality?

A customer plan history table has `valid_from` and `valid_to` columns that are both valid timestamps. A payment table has `event_at` and `ingested_at` that also parse cleanly. However:

- Two customer plan versions may be **simultaneously effective** at transaction time, causing a JOIN to produce two values and multiply revenue.
- There may be a day when **no version is effective**, even though the contract requires continuous reference values.
- A validity interval may have `valid_to = valid_from` (empty) or `valid_to < valid_from` (reversed).
- Events may be recorded in an arrival order that differs from `source_sequence`; this **may be a valid retry or asynchronous transport**, not automatically a business error.
- `event_at` may decrease between two consecutive source sequences; it is only a FAIL when the contract mandates event-time to be **non-decreasing by sequence**.
- Two events with the same `event_at` but different IDs/sequences may be valid; using `ORDER BY event_at` without a tie-breaker allows SQL to sort non-deterministically.
- A source partition that has not arrived yet or a rule worker timeout may leave queries over observed rows with no data to detect issues.

In DATA_QUALITY, we must evaluate **completeness, validity, accuracy, consistency, uniqueness, and timeliness** according to data semantics. Window functions are a useful tool for comparing a record **against neighboring records at the right business grain**, but they do not replace an expected manifest, an independent reference source, or a business contract.

### 1.1. Guiding Practice Questions

Suppose a system records customer tier history and order events. We need to answer:

1. Which history intervals have valid start/end bounds?
2. Within the same `tenant_id,customer_id`, do versions overlap or create gaps?
3. Are adjacent versions meeting at the same boundary counted as an overlap?
4. For a given `event_at`, is there **exactly one** applicable reference version?
5. Do each customer's `source_sequence` values have increasing or non-decreasing event-time per the contract?
6. Does a late-arriving event immediately prove a sequence gap or a timestamp FAIL?
7. If the reference source is not yet sealed or the events table is missing a partition, where must we mark U/MISSING?
8. How do we optimize SQL without causing JOINs to multiply business events or silently dropping bad records?

### 1.2. Three Outcome Layers to Separate

| Layer | Examples | Must Not Be Conflated With |
| --- | --- | --- |
| **Data** | `OVERLAP`, `GAP`, `INVALID_BOUNDS`, `EVENT_TIME_REGRESSION` when the contract is clear. | Worker timeout or collection failure. |
| **Evaluability** | Reference snapshot not finalized, insufficient source sequence coverage → `INSUFFICIENT_DATA`. | PASS or unconditional N/A. |
| **Check Execution** | Expected check lacks a trusted result → `MISSING_RESULT` or `STALE_RESULT`. | Data proven to be FAIL. |

For non-applicable rules, there must be a **verified applicability proof**; for example, business logic stating an event type does not use customer tier is required before returning N/A. "No JOIN result found" is insufficient to conclude N/A.

## 2. Time Concepts: valid-time, event-time, processing-time, system-time

### 2.1. Valid-time and Half-Open Intervals

**Valid-time** indicates the interval during which a piece of information is considered true by the business. The suitable convention for most reference histories is:

\[
[valid\_from,\ valid\_to)
\]

meaning inclusive of the start time, **exclusive of the end time**. If `valid_to IS NULL`, the contract may interpret it as effective indefinitely; this is only valid after verifying the business meaning of NULL.

Example:

```text
SILVER [2026-12-05 00:00, 2026-12-08 00:00)
GOLD   [2026-12-08 00:00, 2026-12-10 00:00)

At 2026-12-08 00:00:
    SILVER no longer applies
    GOLD applies
    => no overlap at touching boundary
```

If both endpoints are **inclusive**, an event occurring at exactly 00:00 can join both records, skewing uniqueness and amount metrics. The interval contract must be explicitly documented before writing predicates.

### 2.2. Event-time and Arrival-time

- `event_at`: the time the business event actually occurred according to the source.
- `first_ingested_at`: the first time the pipeline received the logical event; used for source timeliness.
- `processed_at`: the time the worker processed it; may lag behind arrival due to queue/backpressure.
- `source_sequence`: a monotonic sequence assigned by the producer/CDC within a committed scope.
- `received_delivery_id`: identifier of each delivery attempt (may duplicate a logical event).
- `system_from/system_to`: the time the system **knew/stored** a version; distinct from the valid-time during which the version claims to be effective.

An event occurs at 09:00 but is first ingested at 09:30: `event_at` is 09:00; do not overwrite it to 09:30 just to make timeliness PASS. A reference correction recorded at 15:00 may assert a valid-time starting at 08:00; both time dimensions must be stored to reproduce as-of reports.

### 2.3. Data Order vs. Processing Order

```mermaid
flowchart TD
    A["Producer: event ID + source sequence + event time"] --> B["At-least-once delivery / retries"]
    B --> C["Ingest ledger: first arrival + attempts"]
    C --> D["Canonical logical events per source version"]
    D --> E["Window tests: source order / event time"]
    R["Pinned valid-time reference versions"] --> F["As-of temporal join"]
    E --> F
    F --> G["P/F/U/N/A outcomes + evidence"]
    M["Expected manifest / rule catalog"] --> H["Coverage: expected vs actual"]
    G --> H
    H --> I["Versioned DQ metric / publish or hold"]
```

Do not sort with `ORDER BY ingested_at` and call it business order when the contract specifies `source_sequence`. Nor should you sort with `ORDER BY event_at` and claim all sequences are contiguous: sorting by event-time can **hide out-of-order source sequences**.

### 2.4. Business Grain, Evaluation Conditions, and Units

| Check | Grain | Baseline and Contract |
| --- | --- | --- |
| Valid interval sanity | One version of one entity. | `valid_from < valid_to`, NULL end per contract. |
| Interval overlap/gap | `tenant,entity_id,reference_snapshot`. | Half-open intervals, source expected coverage horizon. |
| As-of reference cardinality | One logical event × pinned reference snapshot. | `event_at` falls in exactly one interval or status U if not ready. |
| Event-time monotonicity | `tenant,source,aggregate_id` ordered by `source_sequence`. | Does the contract require non-decreasing or strict? |
| Source sequence gap | Producer sequence range/manifest per scope. | First/last expected, are resets/compaction possible? |
| Delivery reorder | One logical event/stream partition by first arrival. | This is a transport property, not a data FAIL by default. |
| Timeliness | One expected logical event or window. | First arrival vs event/due time, clock integrity. |

Choosing the wrong window partition key can compare `customer_id=C01` of tenant T1 with C01 of tenant T2, producing false "regressions"/overlaps.

## 3. Sample Dataset, Expected Answers, and Evidence Scope

For practice, this guide uses the PostgreSQL schema `dq_temporal` with `+07` offset timestamps. All data is **synthetic**; there is no real customer information.

### 3.1. Customer Tier History: 12 Versions

| Customer | Version | Valid from | Valid to | Tier | Notes |
| --- | --- | --- | --- | --- | --- |
| T1/C01 | V01 | 01/12 00:00 | 05/12 00:00 | BRONZE | Valid. |
| T1/C01 | V02 | 05/12 00:00 | 08/12 00:00 | SILVER | Adjacent to V01. |
| T1/C01 | V03 | 07/12 12:00 | 10/12 00:00 | GOLD | Overlaps V02 for 12 hours. |
| T1/C01 | V04 | 11/12 00:00 | 15/12 00:00 | PLATINUM | 24-hour gap after V03. |
| T1/C01 | V05 | 15/12 00:00 | NULL | VIP | Open into the future. |
| T1/C02 | V06 | 01/12 00:00 | 04/12 00:00 | NEW | Valid. |
| T1/C02 | V07 | 04/12 00:00 | 04/12 00:00 | BAD | Empty interval. |
| T1/C02 | V08 | 04/12 00:00 | 09/12 00:00 | ACTIVE | Adjacent to V06. |
| T1/C02 | V09 | 09/12 00:00 | NULL | LOYAL | Adjacent to V08. |
| T1/C03 | V10 | 03/12 00:00 | NULL | BASIC | Valid. |
| T1/C04 | V11 | 12/12 00:00 | 11/12 00:00 | BAD | Reversed interval. |
| T1/C05 | V12 | NULL | 12/12 00:00 | BAD | Missing interval start. |

All timestamps in this table are in **December 2026, Asia/Ho_Chi_Minh (+07:00) timezone**. Three versions—V07, V11, and V12—have invalid/insufficient bounds to define an interval under the contract. There are **9 valid versions**: C01=5, C02=3, C03=1.

By checking adjacent pairs across the **9 valid versions**, we detect **one 12-hour overlap (V03 with V02)** and **one 24-hour internal gap (before V04)**, while all remaining pairs are contiguously adjacent. C03 starts on 03/12; that does **not** prove missing coverage before 03/12 without a business expected horizon.

### 3.2. Event Stream: 13 Logical Events

| Event | Customer | Source seq | Event time | First ingest | Expected |
| --- | --- | ---: | --- | --- | --- |
| E01 | C01 | 1 | 04/12 10:00 | 04/12 10:03 | Single tier BRONZE. |
| E02 | C01 | 2 | 05/12 00:00 | 05/12 00:02 | Single tier SILVER (boundary). |
| E03 | C01 | 3 | 07/12 18:00 | 07/12 18:10 | **Two tiers** SILVER/GOLD. |
| E04 | C01 | 4 | 08/12 00:00 | 08/12 00:04 | GOLD, V02 has ended. |
| E05 | C01 | 5 | 10/12 06:00 | 10/12 06:25 | **No tier**, 25 minutes late. |
| E06 | C01 | 6 | 11/12 00:00 | 11/12 00:01 | PLATINUM. |
| E07 | C01 | 7 | 15/12 00:00 | 15/12 00:01 | VIP, V04 has ended. |
| E11 | C01 | 8 | 12/12 12:00 | 16/12 10:00 | **Event-time regression**, very late. |
| E12 | C01 | 9 | 15/12 00:00 | 15/12 00:04 | VIP, arrived before seq8. |
| E08 | C02 | 1 | 04/12 00:00 | 04/12 00:05 | ACTIVE, V06 has ended. |
| E13 | C02 | 2 | 04/12 00:00 | 04/12 00:06 | Ties event-time with E08; valid if non-decreasing. |
| E09 | C02 | 3 | 09/12 00:00 | 09/12 00:02 | LOYAL. |
| E10 | C03 | 1 | 06/12 06:00 | 06/12 06:08 | BASIC. |

As-of lookup outcomes across these timestamps:

- **11 events** match exactly one version.
- **1 event E03** has two concurrently effective versions (AMBIGUOUS).
- **1 event E05** finds no valid version (NO_MATCH).
- **2 late events** under the 15-minute threshold: E05 and E11.
- **1 event-time regression** when ordered by source sequence: C01's E11 (seq8 goes back to 12/12 after seq7 at 15/12).
- **1 arrival-order inversion** when ordered by first ingest time: E11 seq8 arrived after E12 seq9.
- **1 adjacent equality in event-time** along C02's sequence: E13 seq2 equals E08 seq1, **not** a FAIL if the contract only requires non-decreasing.

Even though E11 is late and has a regression, **its as-of mapping still resolves to a single PLATINUM**. These are different check dimensions and should not be collapsed into "the entire event is invalid".

### 3.3. Explicitly Stated Assumptions

1. The fixture's reference snapshot is treated as **sealed and verified** at the report cutoff 16/12/2026 12:00 +07. The known overlap/gap/bounds defects are bad reference data under the contract.
2. Every event in the table belongs to source namespace `T1/ORDERS_A` and has an authoritative source revision of 1.
3. Each customer's `source_sequence` **increments by 1 and event-time must be non-decreasing** per the illustrative contract. Equal event-times between two events are **valid**.
4. Timeliness here evaluates `first_ingested_at - event_at ≤ 15 minutes`; negative clock-skew is checked separately.
5. There is no expected event-key manifest in the fixture, so **13/13 observed events do not prove source completeness**. Coverage is only asserted over the 13 arrived events.
6. If the reference is not yet sealed, NO_MATCH/AMBIGUOUS statuses are not necessarily confirmed referential defects; they must be classified as `INSUFFICIENT_DATA`/readiness.
7. Event IDs and proof refs are synthetic; do not use the fixture to make decisions about real customers.

### 3.4. Cross-Check Figures

```text
reference_version_rows        = 12
reference_invalid_bounds      = 3
reference_eligible_intervals  = 9
adjacent_overlap_cases        = 1
adjacent_internal_gap_cases   = 1
adjacent_touching_cases       = 4

observed_logical_events       = 13
asof_exactly_one             = 11
asof_ambiguous               = 1
asof_no_match                = 1
late_events_over_15min       = 2
event_time_regression        = 1
arrival_source_seq_inversion = 1
event_time_adjacent_ties     = 1
```

The **four** adjacent touching pairs are C01 V01→V02, V04→V05 and C02 V06→V08, V08→V09. For C01, V02→V03 is an overlap, and V03→V04 is a gap. These are oracle outcomes to compare against SQL queries and the Java test suite, not production measurements.

## 4. PostgreSQL: Runnable Schema, Constraints, and Sample Data

### 4.1. Versioned Reference Schema with Source Trust

```sql
CREATE SCHEMA IF NOT EXISTS dq_temporal;

CREATE TABLE dq_temporal.reference_snapshots (
    reference_snapshot_id text PRIMARY KEY,
    sealed boolean NOT NULL,
    verified boolean NOT NULL,
    expected_version_count bigint NOT NULL
        CHECK (expected_version_count >= 0),
    sealed_at timestamptz,
    verified_at timestamptz
);

CREATE TABLE dq_temporal.customer_tier_history (
    tenant_id text NOT NULL,
    customer_id text NOT NULL,
    reference_snapshot_id text NOT NULL
        REFERENCES dq_temporal.reference_snapshots,
    version_id text NOT NULL,
    tier text NOT NULL,
    valid_from timestamptz,
    valid_to timestamptz,
    source_revision bigint NOT NULL
        CHECK (source_revision >= 1),
    PRIMARY KEY (
        tenant_id,customer_id,
        reference_snapshot_id,version_id
    )
);

CREATE INDEX customer_tier_temporal_idx
ON dq_temporal.customer_tier_history (
    reference_snapshot_id,tenant_id,
    customer_id,valid_from,valid_to
);
```

Do not put `CHECK(valid_from < valid_to)` on the **landing/profile fixture** table, because this exercise specifically needs to retain the bad records V07/V11/V12 for diagnosis. In **curated production** tables, invalid bounds should be blocked after routing to quarantine; completeness requirements and source schemas may need separate constraints. Use `timestamptz` for instant comparison and format in the business timezone when needed.

### 4.2. Loading the Verified Snapshot and 12 Versions

```sql
INSERT INTO dq_temporal.reference_snapshots (
    reference_snapshot_id,sealed,verified,
    expected_version_count,sealed_at,verified_at
)
VALUES (
    'REF-TIERS-S1',true,true,12,
    '2026-12-16 11:00+07',
    '2026-12-16 11:10+07'
);

INSERT INTO dq_temporal.customer_tier_history (
    tenant_id,customer_id,reference_snapshot_id,
    version_id,tier,valid_from,valid_to,source_revision
)
VALUES
('T1','C01','REF-TIERS-S1','V01','BRONZE',
 '2026-12-01 00:00+07','2026-12-05 00:00+07',1),
('T1','C01','REF-TIERS-S1','V02','SILVER',
 '2026-12-05 00:00+07','2026-12-08 00:00+07',1),
('T1','C01','REF-TIERS-S1','V03','GOLD',
 '2026-12-07 12:00+07','2026-12-10 00:00+07',1),
('T1','C01','REF-TIERS-S1','V04','PLATINUM',
 '2026-12-11 00:00+07','2026-12-15 00:00+07',1),
('T1','C01','REF-TIERS-S1','V05','VIP',
 '2026-12-15 00:00+07',NULL,1),
('T1','C02','REF-TIERS-S1','V06','NEW',
 '2026-12-01 00:00+07','2026-12-04 00:00+07',1),
('T1','C02','REF-TIERS-S1','V07','BAD',
 '2026-12-04 00:00+07','2026-12-04 00:00+07',1),
('T1','C02','REF-TIERS-S1','V08','ACTIVE',
 '2026-12-04 00:00+07','2026-12-09 00:00+07',1),
('T1','C02','REF-TIERS-S1','V09','LOYAL',
 '2026-12-09 00:00+07',NULL,1),
('T1','C03','REF-TIERS-S1','V10','BASIC',
 '2026-12-03 00:00+07',NULL,1),
('T1','C04','REF-TIERS-S1','V11','BAD',
 '2026-12-12 00:00+07','2026-12-11 00:00+07',1),
('T1','C05','REF-TIERS-S1','V12','BAD',
 NULL,'2026-12-12 00:00+07',1);
```

PostgreSQL accepts string literals for `timestamptz` columns matching the target column type. This practice script should only be run **once on an empty schema**: if INSERT is run again, the primary key will block it instead of silently overwriting; reset the test environment only within authorized permissions, without deleting non-fixture data.

### 4.3. Events Table with Source Sequence and First Arrival

```sql
CREATE TABLE dq_temporal.source_events (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    customer_id text NOT NULL,
    source_sequence bigint NOT NULL
        CHECK (source_sequence > 0),
    source_revision bigint NOT NULL
        CHECK (source_revision >= 1),
    event_at timestamptz NOT NULL,
    first_ingested_at timestamptz NOT NULL,
    payload_hash text NOT NULL,
    PRIMARY KEY (tenant_id,source_system,event_id),
    UNIQUE (
        tenant_id,source_system,customer_id,
        source_sequence
    )
);

CREATE INDEX events_business_order_idx
ON dq_temporal.source_events (
    tenant_id,source_system,customer_id,
    source_sequence,event_id
);

CREATE INDEX events_first_ingest_idx
ON dq_temporal.source_events (
    tenant_id,source_system,customer_id,
    first_ingested_at,event_id
);
```

`source_sequence` here is a per-customer-aggregate sequence; in real systems, source sequences may be assigned **per Kafka partition/CDC table/log**, rather than per customer. You must use the actual namespace/order contract; do not invent a unique constraint at the wrong grain. Some sources allow multiple events with the same sequence (in the same transaction), in which case the contract needs an additional tie-breaker/sub-index before using LAG.

### 4.4. Loading 13 Events

```sql
INSERT INTO dq_temporal.source_events (
    tenant_id,source_system,event_id,customer_id,
    source_sequence,source_revision,
    event_at,first_ingested_at,payload_hash
)
VALUES
('T1','ORDERS_A','E01','C01',1,1,
 '2026-12-04 10:00+07','2026-12-04 10:03+07','hash-E01'),
('T1','ORDERS_A','E02','C01',2,1,
 '2026-12-05 00:00+07','2026-12-05 00:02+07','hash-E02'),
('T1','ORDERS_A','E03','C01',3,1,
 '2026-12-07 18:00+07','2026-12-07 18:10+07','hash-E03'),
('T1','ORDERS_A','E04','C01',4,1,
 '2026-12-08 00:00+07','2026-12-08 00:04+07','hash-E04'),
('T1','ORDERS_A','E05','C01',5,1,
 '2026-12-10 06:00+07','2026-12-10 06:25+07','hash-E05'),
('T1','ORDERS_A','E06','C01',6,1,
 '2026-12-11 00:00+07','2026-12-11 00:01+07','hash-E06'),
('T1','ORDERS_A','E07','C01',7,1,
 '2026-12-15 00:00+07','2026-12-15 00:01+07','hash-E07'),
('T1','ORDERS_A','E11','C01',8,1,
 '2026-12-12 12:00+07','2026-12-16 10:00+07','hash-E11'),
('T1','ORDERS_A','E12','C01',9,1,
 '2026-12-15 00:00+07','2026-12-15 00:04+07','hash-E12'),
('T1','ORDERS_A','E08','C02',1,1,
 '2026-12-04 00:00+07','2026-12-04 00:05+07','hash-E08'),
('T1','ORDERS_A','E13','C02',2,1,
 '2026-12-04 00:00+07','2026-12-04 00:06+07','hash-E13'),
('T1','ORDERS_A','E09','C02',3,1,
 '2026-12-09 00:00+07','2026-12-09 00:02+07','hash-E09'),
('T1','ORDERS_A','E10','C03',1,1,
 '2026-12-06 06:00+07','2026-12-06 06:08+07','hash-E10');
```

`hash-Exx` are merely synthetic placeholder labels, **not cryptographic evidence**. Production requires digests from canonical payloads, provenance/source revision, and ACL/retention. The fixture data contains no duplicate transport deliveries; in real deployments, `raw_deliveries` should be stored separately and the first-arrival of the authoritative logical event selected before measuring timeliness/sequence.

### 4.5. Checking Row Counts and Snapshot Scope

```sql
SELECT
    (SELECT COUNT(*)
     FROM dq_temporal.customer_tier_history
     WHERE reference_snapshot_id='REF-TIERS-S1')
        AS reference_rows,
    (SELECT expected_version_count
     FROM dq_temporal.reference_snapshots
     WHERE reference_snapshot_id='REF-TIERS-S1')
        AS expected_reference_rows,
    (SELECT COUNT(*)
     FROM dq_temporal.source_events
     WHERE tenant_id='T1' AND source_system='ORDERS_A')
        AS observed_events;
```

Expected: `reference_rows=12,expected_reference_rows=12,observed_events=13`. **COUNT=12** only checks quantity scope and does not itself prove the 12 versions are business truth; the verified source snapshot in the fixture assumes proof exists. Confirming expected event completeness requires an independent event/sequence manifest not yet provided in this section.

## 5. Checking Interval Bounds Before Applying Window Functions

### 5.1. Classifying Bounds with an Explicit Three-State CASE

```sql
SELECT
    tenant_id,customer_id,version_id,tier,
    valid_from,valid_to,
    CASE
      WHEN valid_from IS NULL
        THEN 'MISSING_START'
      WHEN valid_to IS NOT NULL
       AND valid_to < valid_from
        THEN 'REVERSED_INTERVAL'
      WHEN valid_to IS NOT NULL
       AND valid_to = valid_from
        THEN 'EMPTY_INTERVAL'
      ELSE 'VALID_INTERVAL'
    END AS bounds_result
FROM dq_temporal.customer_tier_history
WHERE reference_snapshot_id='REF-TIERS-S1'
ORDER BY customer_id,version_id;
```

Result:

```text
V07  EMPTY_INTERVAL
V11  REVERSED_INTERVAL
V12  MISSING_START
9 other versions  VALID_INTERVAL
```

Treating `valid_to IS NULL` as `VALID_INTERVAL` in the fixture relies on the open-into-future convention. In other systems, NULL may mean "end date unknown yet" → requiring U instead of assuming open-ended; do not hardcode semantics without a data contract.

### 5.2. Aggregating Multiple Conditions in a Single SELECT

```sql
SELECT
    COUNT(*) AS total_versions,
    COUNT(*) FILTER (
        WHERE valid_from IS NULL
    ) AS missing_start,
    COUNT(*) FILTER (
        WHERE valid_from IS NOT NULL
          AND valid_to IS NOT NULL
          AND valid_to < valid_from
    ) AS reversed_intervals,
    COUNT(*) FILTER (
        WHERE valid_from IS NOT NULL
          AND valid_to = valid_from
    ) AS empty_intervals,
    COUNT(*) FILTER (
        WHERE valid_from IS NOT NULL
          AND (valid_to IS NULL OR valid_to > valid_from)
    ) AS eligible_intervals
FROM dq_temporal.customer_tier_history
WHERE reference_snapshot_id='REF-TIERS-S1';
```

Expected `12/1/1/1/9` in column order. The bounds validity denominator is **12 versions**; if reported as a pass rate, `9/12=75%` within the fixture scope. Do not confuse it with the rate of events assigned a valid single tier (`11/13`); these are **two different grains**.

### 5.3. Why Invalid Bounds Must Be Excluded Before LAG/LEAD

An interval `[04/12,04/12)` has length 0. If fed into `LAG(valid_to)`, the next row could be judged adjacent based on a non-existent interval. A reversed interval can produce false gaps/overlaps, and a `NULL valid_from` can sort first or last depending on `NULLS FIRST/LAST`. Therefore:

1. Count and store **all invalid rows** separately; never delete or bury them in an unreported `WHERE`.
2. Feed only **eligible intervals** into overlap/gap detection across meaningful intervals.
3. Report both `invalid_bounds_count` and `eligible_sequence_tests` along with coverage.
4. If the reference source is not yet sealed, do not declare every gap a confirmed business missing-data defect.

### 5.4. PostgreSQL Range Types: Avoiding Boundary Sign Mistakes

`tstzrange(start,end,'[)')` accurately represents a half-open interval, but constructing a range from invalid bounds requires a guard:

```sql
SELECT
    version_id,
    tstzrange(valid_from,valid_to,'[)')
        AS effective_range
FROM dq_temporal.customer_tier_history
WHERE reference_snapshot_id='REF-TIERS-S1'
  AND valid_from IS NOT NULL
  AND (
      valid_to IS NULL
      OR valid_to > valid_from
  )
ORDER BY version_id;
```

With `valid_to NULL`, the range is upper-unbounded. Use `&&` to check overlap, `@>` to check containment, and GiST/exclusion constraints can be applied on curated data after resolving conflicts. However, the focus of this guide is **window functions**, because they return both the position and the context of an issue within the sequence.

## 6. LAG, LEAD, and ROW_NUMBER: Comparing Versions in Proper Order

### 6.1. Preparation Step: Eligible Only, Partitioned by Entity Namespace

```sql
WITH eligible AS (
    SELECT *
    FROM dq_temporal.customer_tier_history
    WHERE reference_snapshot_id='REF-TIERS-S1'
      AND valid_from IS NOT NULL
      AND (valid_to IS NULL OR valid_to > valid_from)
),
sequenced AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY
                tenant_id,customer_id,reference_snapshot_id
            ORDER BY valid_from,version_id
        ) AS version_position,
        LAG(version_id) OVER (
            PARTITION BY
                tenant_id,customer_id,reference_snapshot_id
            ORDER BY valid_from,version_id
        ) AS previous_version_id,
        LAG(valid_to) OVER (
            PARTITION BY
                tenant_id,customer_id,reference_snapshot_id
            ORDER BY valid_from,version_id
        ) AS previous_valid_to,
        LEAD(version_id) OVER (
            PARTITION BY
                tenant_id,customer_id,reference_snapshot_id
            ORDER BY valid_from,version_id
        ) AS next_version_id,
        LEAD(valid_from) OVER (
            PARTITION BY
                tenant_id,customer_id,reference_snapshot_id
            ORDER BY valid_from,version_id
        ) AS next_valid_from
    FROM eligible AS e
)
SELECT
    customer_id,version_position,
    version_id,valid_from,valid_to,
    previous_version_id,previous_valid_to,
    next_version_id,next_valid_from
FROM sequenced
ORDER BY customer_id,version_position;
```

**PARTITION BY** splits the groups to compare. **ORDER BY** determines what "previous/next" means. `version_id` is a stable tie-breaker if multiple rows share `valid_from`; however, a deterministic sort does **not** prove two rows with the same start are valid—overlap/cardinality must be checked separately.

### 6.2. Comparing Consecutive Pairs to Classify Overlap, Touching, and Gap

```sql
WITH eligible AS (
    SELECT *
    FROM dq_temporal.customer_tier_history
    WHERE reference_snapshot_id='REF-TIERS-S1'
      AND valid_from IS NOT NULL
      AND (valid_to IS NULL OR valid_to > valid_from)
),
with_previous AS (
    SELECT
        e.*,
        LAG(version_id) OVER w AS previous_version_id,
        LAG(valid_to) OVER w AS previous_valid_to
    FROM eligible AS e
    WINDOW w AS (
        PARTITION BY tenant_id,customer_id,
                     reference_snapshot_id
        ORDER BY valid_from,version_id
    )
)
SELECT
    customer_id,version_id,previous_version_id,
    previous_valid_to,valid_from,
    CASE
      WHEN previous_version_id IS NULL
        THEN 'FIRST_INTERVAL'
      WHEN previous_valid_to IS NULL
        THEN 'OVERLAP_WITH_OPEN_END'
      WHEN valid_from < previous_valid_to
        THEN 'OVERLAP'
      WHEN valid_from = previous_valid_to
        THEN 'TOUCHING'
      ELSE 'GAP'
    END AS adjacency_result,
    CASE
      WHEN previous_valid_to IS NOT NULL
       AND valid_from > previous_valid_to
        THEN valid_from - previous_valid_to
    END AS gap_duration,
    CASE
      WHEN previous_valid_to IS NOT NULL
       AND valid_from < previous_valid_to
        THEN previous_valid_to - valid_from
    END AS overlapping_span_to_previous_end
FROM with_previous
ORDER BY customer_id,valid_from,version_id;
```

Expected:

| Customer | Current | Previous | Adjacency |
| --- | --- | --- | --- |
| C01 | V01 | — | FIRST_INTERVAL |
| C01 | V02 | V01 | TOUCHING |
| C01 | V03 | V02 | OVERLAP, 12 hours |
| C01 | V04 | V03 | GAP, 24 hours |
| C01 | V05 | V04 | TOUCHING |
| C02 | V06 | — | FIRST_INTERVAL |
| C02 | V08 | V06 | TOUCHING |
| C02 | V09 | V08 | TOUCHING |
| C03 | V10 | — | FIRST_INTERVAL |

Counts: **3 FIRST**, **4 TOUCHING**, **1 OVERLAP**, **1 GAP** across 9 eligible intervals. Invalid rows V07/V11/V12 are tallied separately and must not be omitted from the quality report.

### 6.3. Difference Between LAG and LEAD

`LAG(valid_to)` asks "when did the immediately preceding version end?", while `LEAD(valid_from)` asks "when does the immediately following version start?". Both are **offset functions** and do not inherently understand the full timeline of the history.

```sql
WITH eligible AS (
    SELECT *
    FROM dq_temporal.customer_tier_history
    WHERE reference_snapshot_id='REF-TIERS-S1'
      AND valid_from IS NOT NULL
      AND (valid_to IS NULL OR valid_to > valid_from)
)
SELECT
    customer_id,version_id,valid_to,
    LEAD(valid_from) OVER (
        PARTITION BY tenant_id,customer_id,
                     reference_snapshot_id
        ORDER BY valid_from,version_id
    ) AS next_start
FROM eligible
ORDER BY customer_id,valid_from,version_id;
```

For example, V03 has `valid_to=10/12 00:00`, and V04's `next_start` is `11/12 00:00` → gap. However, **LEAD** only looks at the immediately following row; with nested intervals, comparing `next_start` with a short row's `valid_to` can produce a false gap. `running MAX` (Section 7) is required whenever non-nested histories are not guaranteed.

### 6.4. Do Not Change ORDER BY Mindlessly

For interval checks, `ORDER BY valid_from,version_id` makes sense. `ORDER BY valid_to` can place open-ended NULLs or nested intervals in unexpected positions, so previous/next no longer reflects progression by start time. For event sequences, `ORDER BY source_sequence` differs from `ORDER BY event_at`; you must be explicit about **which order** the check is verifying.

## 7. Robust Overlap/Gap Detection Using Running MAX of the Right Bound

### 7.1. Why Simple LAG Can Miss Overlaps

Suppose the same customer has three valid intervals:

```text
A [Dec 01, Dec 10)
B [Dec 02, Dec 03)
C [Dec 05, Dec 06)
```

When ordered by `valid_from`, at C, `LAG(valid_to)` returns B's end (Dec03). Comparing C's start Dec05 with Dec03 would conclude a **gap**. Yet A is still effective until Dec10, so **C actually overlaps with A**. This is an example of nested intervals, which easily causes a naive "adjacent neighbor" check to report false results.

Solution: instead of comparing only with the immediately preceding row, compare the current `valid_from` against the **maximum `valid_to` across all preceding intervals**.

### 7.2. Running MAX SQL with a Frame Excluding the Current Row

```sql
WITH eligible AS (
    SELECT *
    FROM dq_temporal.customer_tier_history
    WHERE reference_snapshot_id='REF-TIERS-S1'
      AND valid_from IS NOT NULL
      AND (valid_to IS NULL OR valid_to > valid_from)
),
coverage AS (
    SELECT
        e.*,
        MAX(
            COALESCE(
                valid_to,'infinity'::timestamptz
            )
        ) OVER (
            PARTITION BY
                tenant_id,customer_id,reference_snapshot_id
            ORDER BY valid_from,version_id
            ROWS BETWEEN UNBOUNDED PRECEDING
                 AND 1 PRECEDING
        ) AS prior_max_end
    FROM eligible AS e
)
SELECT
    customer_id,version_id,
    valid_from,valid_to,prior_max_end,
    CASE
      WHEN prior_max_end IS NULL
        THEN 'FIRST_INTERVAL'
      WHEN valid_from < prior_max_end
        THEN 'OVERLAP'
      WHEN valid_from = prior_max_end
        THEN 'TOUCHING'
      ELSE 'GAP'
    END AS coverage_relation,
    CASE
      WHEN prior_max_end IS NOT NULL
       AND prior_max_end <> 'infinity'::timestamptz
       AND valid_from > prior_max_end
        THEN valid_from - prior_max_end
    END AS uncovered_duration
FROM coverage
ORDER BY customer_id,valid_from,version_id;
```

Note `ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING`: excluding the current interval from `MAX` is critical, otherwise the current row's `valid_to > valid_from` would make every row appear to overlap with itself. `COALESCE(valid_to,'infinity')` encodes open-ended intervals; once an unbounded interval appears earlier, every subsequent interval overlaps it under the contract, unless a source revision/closure modifies the authoritative history.

### 7.3. Reconciling Results from Running MAX

On the fixture, running MAX still returns:

```text
FIRST_INTERVAL=3
TOUCHING=4
OVERLAP=1
GAP=1
eligible_intervals=9
```

Run an aggregate query to avoid counting by eye:

```sql
WITH eligible AS (
    SELECT *
    FROM dq_temporal.customer_tier_history
    WHERE reference_snapshot_id='REF-TIERS-S1'
      AND valid_from IS NOT NULL
      AND (valid_to IS NULL OR valid_to > valid_from)
),
ordered AS (
    SELECT
        e.*,
        MAX(
            COALESCE(
                valid_to,'infinity'::timestamptz
            )
        ) OVER (
            PARTITION BY tenant_id,customer_id,
                         reference_snapshot_id
            ORDER BY valid_from,version_id
            ROWS BETWEEN UNBOUNDED PRECEDING
                 AND 1 PRECEDING
        ) AS prior_max_end
    FROM eligible AS e
),
classified AS (
    SELECT
        CASE
          WHEN prior_max_end IS NULL THEN 'FIRST_INTERVAL'
          WHEN valid_from < prior_max_end THEN 'OVERLAP'
          WHEN valid_from = prior_max_end THEN 'TOUCHING'
          ELSE 'GAP'
        END AS relation
    FROM ordered
)
SELECT
    relation,COUNT(*) AS interval_rows
FROM classified
GROUP BY relation
ORDER BY relation;
```

This result counts **interval rows classified relative to prior coverage**, not **all overlapping pairs**. If 10 intervals overlap a single long interval, there may be more overlapping pairs than flagged interval rows; use a self-join or range overlap enumeration when the goal is to list every pair.

### 7.4. Counting All Overlapping Pairs, Not Just One Alert per Row

```sql
WITH eligible AS (
    SELECT *
    FROM dq_temporal.customer_tier_history
    WHERE reference_snapshot_id='REF-TIERS-S1'
      AND valid_from IS NOT NULL
      AND (valid_to IS NULL OR valid_to > valid_from)
)
SELECT
    a.customer_id,
    a.version_id AS left_version,
    b.version_id AS right_version,
    GREATEST(a.valid_from,b.valid_from)
        AS overlap_from,
    LEAST(
        COALESCE(a.valid_to,'infinity'::timestamptz),
        COALESCE(b.valid_to,'infinity'::timestamptz)
    ) AS overlap_to
FROM eligible AS a
JOIN eligible AS b
  ON b.tenant_id=a.tenant_id
 AND b.customer_id=a.customer_id
 AND b.reference_snapshot_id=a.reference_snapshot_id
 AND b.version_id > a.version_id
 AND a.valid_from < COALESCE(
     b.valid_to,'infinity'::timestamptz
 )
 AND b.valid_from < COALESCE(
     a.valid_to,'infinity'::timestamptz
 )
ORDER BY a.customer_id,a.version_id,b.version_id;
```

The fixture has exactly **one pair**: V02/V03. `version_id >` is only used so each pair appears once when version IDs are uniquely defined. Even when IDs are strings without chronological meaning, they can still serve as a deterministic pair comparator, though lexical comparison must not be mistaken for chronological order. A self-join can cost `O(n²)` for entities with many versions; run it within a bounded scope/quarantine or use GiST range indexes/optimized interval algorithms in production.

### 7.5. Same Start, Different End

If an entity has:

```text
A [10:00,12:00)
B [10:00,11:00)
```

`ROW_NUMBER OVER (ORDER BY valid_from,version_id)` still assigns deterministic positions to A/B, yet both are effective from 10:00 to 11:00. Running MAX flags an overlap on the second row. A rule `COUNT(DISTINCT valid_from)=COUNT(*)` also detects duplicate starts, but **duplicate starts do not cover all overlaps**; intervals with different starts can still overlap.

### 7.6. NULL/∞/Open-Ended at the Final Interval

In PostgreSQL, a `NULL` `valid_to` in the example contract means unbounded, not automatically missing data. Do not compute `valid_to-valid_from` for unbounded intervals and store it as a finite duration. If overlap duration must be measured, clip to a business horizon and check overflow/infinite semantics:

```sql
SELECT
    version_id,
    LEAST(
        COALESCE(valid_to,'infinity'::timestamptz),
        '2026-12-16 00:00+07'::timestamptz
    ) AS clipped_end
FROM dq_temporal.customer_tier_history
WHERE reference_snapshot_id='REF-TIERS-S1'
  AND customer_id='C01'
  AND valid_from IS NOT NULL
  AND (valid_to IS NULL OR valid_to > valid_from);
```

Do not arbitrarily use `'9999-12-31'` as "infinity" and report gigantic durations; business data generally requires an explicit business horizon and source retention policy.

## 8. Merging Coverage into Islands and Checking Gaps Within a Business Horizon

### 8.1. Internal Gaps vs. Missing Leading/Trailing Coverage

If C03's history starts on 03/12, are 01/12 and 02/12 "missing"? You cannot conclude that without knowing when the customer was created or from when the contract requires history. To evaluate full scope:

```text
required_coverage_horizon(customer,from,to)
  + valid reference intervals
  + source readiness / snapshots
  -> internal gaps
  -> leading gaps
  -> trailing gaps
```

For example, the business owner requires C01's history to cover the entire `[2026-12-01 00:00+07, 2026-12-16 00:00+07)`. C01 has one gap from 10/12 00:00→11/12 00:00, and no leading/trailing gaps within the horizon.

### 8.2. Building Islands from Running Coverage

```sql
WITH eligible AS (
    SELECT *
    FROM dq_temporal.customer_tier_history
    WHERE reference_snapshot_id='REF-TIERS-S1'
      AND tenant_id='T1'
      AND customer_id='C01'
      AND valid_from IS NOT NULL
      AND (valid_to IS NULL OR valid_to > valid_from)
),
prior AS (
    SELECT
        e.*,
        MAX(
            COALESCE(
                valid_to,'infinity'::timestamptz
            )
        ) OVER (
            PARTITION BY tenant_id,customer_id,
                         reference_snapshot_id
            ORDER BY valid_from,version_id
            ROWS BETWEEN UNBOUNDED PRECEDING
                 AND 1 PRECEDING
        ) AS prior_max_end
    FROM eligible AS e
),
marked AS (
    SELECT
        *,
        CASE
          WHEN prior_max_end IS NULL
            OR valid_from > prior_max_end
            THEN 1
          ELSE 0
        END AS new_island
    FROM prior
),
numbered AS (
    SELECT
        *,
        SUM(new_island) OVER (
            PARTITION BY tenant_id,customer_id,
                         reference_snapshot_id
            ORDER BY valid_from,version_id
            ROWS BETWEEN UNBOUNDED PRECEDING
                     AND CURRENT ROW
        ) AS island_number
    FROM marked
)
SELECT
    island_number,
    MIN(valid_from) AS covered_from,
    MAX(
        COALESCE(valid_to,'infinity'::timestamptz)
    ) AS covered_to,
    COUNT(*) AS interval_rows
FROM numbered
GROUP BY island_number
ORDER BY island_number;
```

Result:

```text
island 1: [2026-12-01 00:00, 2026-12-10 00:00), 3 rows
island 2: [2026-12-11 00:00, infinity), 2 rows
```

The V02/V03 overlap still belongs to the **same coverage island**, because their covered spans connect/overlap. This is a way to check **covered time segments**, not unique tier assignment; the existence of a coverage island does not mean there are no overlaps.

### 8.3. Listing Gaps Between Islands with LEAD

```sql
WITH eligible AS (
    SELECT *
    FROM dq_temporal.customer_tier_history
    WHERE reference_snapshot_id='REF-TIERS-S1'
      AND tenant_id='T1'
      AND customer_id='C01'
      AND valid_from IS NOT NULL
      AND (valid_to IS NULL OR valid_to > valid_from)
),
prior AS (
    SELECT
        e.*,
        MAX(COALESCE(
            valid_to,'infinity'::timestamptz
        )) OVER (
            ORDER BY valid_from,version_id
            ROWS BETWEEN UNBOUNDED PRECEDING
                 AND 1 PRECEDING
        ) AS prior_max_end
    FROM eligible AS e
),
marked AS (
    SELECT
        *,
        CASE
          WHEN prior_max_end IS NULL
            OR valid_from>prior_max_end THEN 1
          ELSE 0
        END AS is_new
    FROM prior
),
numbered AS (
    SELECT
        *,
        SUM(is_new) OVER (
            ORDER BY valid_from,version_id
            ROWS UNBOUNDED PRECEDING
        ) AS group_no
    FROM marked
),
islands AS (
    SELECT
        group_no,
        MIN(valid_from) AS island_from,
        MAX(COALESCE(
            valid_to,'infinity'::timestamptz
        )) AS island_to
    FROM numbered
    GROUP BY group_no
),
following AS (
    SELECT
        group_no,island_to,
        LEAD(island_from) OVER (
            ORDER BY group_no
        ) AS next_island_from
    FROM islands
)
SELECT
    island_to AS gap_from,
    next_island_from AS gap_to,
    next_island_from-island_to AS gap_duration
FROM following
WHERE next_island_from IS NOT NULL
  AND island_to < next_island_from
ORDER BY gap_from;
```

Expected **one gap** `[10/12 00:00,11/12 00:00)`, duration **24 hours**. This query only computes **gaps between islands**, excluding missing coverage **before the first island** or **after the last island**; use the business horizon and source creation/end-of-life contracts to check both ends.

### 8.4. Verifying Leading/Trailing Coverage Against a Horizon

```sql
WITH horizon AS (
    SELECT
      '2026-12-01 00:00+07'::timestamptz
        AS required_from,
      '2026-12-16 00:00+07'::timestamptz
        AS required_to
),
eligible AS (
    SELECT valid_from,valid_to
    FROM dq_temporal.customer_tier_history
    WHERE tenant_id='T1' AND customer_id='C01'
      AND reference_snapshot_id='REF-TIERS-S1'
      AND valid_from IS NOT NULL
      AND (valid_to IS NULL OR valid_to>valid_from)
),
extremes AS (
    SELECT
        MIN(valid_from) AS first_from,
        MAX(COALESCE(
            valid_to,'infinity'::timestamptz
        )) AS last_to
    FROM eligible
)
SELECT
    CASE
      WHEN first_from IS NULL
        THEN 'NO_VALID_HISTORY'
      WHEN first_from > required_from
        THEN 'LEADING_GAP'
      ELSE 'NO_LEADING_GAP'
    END AS leading_result,
    CASE
      WHEN last_to IS NULL
        THEN 'NO_VALID_HISTORY'
      WHEN last_to < required_to
        THEN 'TRAILING_GAP'
      ELSE 'NO_TRAILING_GAP'
    END AS trailing_result
FROM horizon CROSS JOIN extremes;
```

Result: `NO_LEADING_GAP`, `NO_TRAILING_GAP`; **still has the 24-hour internal gap**. `MIN/MAX` alone is insufficient to prove continuity; it must be combined with an island/gap detector.

### 8.5. Do Not Expand `generate_series` by Milliseconds to Check Gaps

A naive approach is to generate one row per second/minute across multiple years and LEFT JOIN the reference table to find uncovered timestamps. This easily explodes row counts and can still miss gaps smaller than the step size. **Window/range algebra** detects gaps accurately from boundaries without enumerating every instant. `generate_series` should only be used for monitoring buckets/BI when granularity is specified and cost is bounded.

## 9. As-of Temporal JOIN: An Event Must Match Exactly One Validity Interval

### 9.1. JOIN Predicate for Half-Open Intervals

When evaluating an event's tier, we use **event-time**, not the time the job ran or the time the source resent it:

```sql
-- Schematic predicate:
event.event_at >= history.valid_from
AND (
    history.valid_to IS NULL
    OR event.event_at < history.valid_to
)
```

The `event_at < valid_to` condition (not `<=`) is critical. For E02 at exactly 05/12 00:00, V01 has ended and V02 begins; E02 only matches **V02**. Similarly, E04 at exactly 08/12 00:00 no longer matches V02, yet still belongs to V03 (GOLD).

### 9.2. Complete Query: Retaining Both Unmatched and Multi-Match Events

```sql
WITH pinned_snapshot AS (
    SELECT
        reference_snapshot_id,sealed,verified
    FROM dq_temporal.reference_snapshots
    WHERE reference_snapshot_id='REF-TIERS-S1'
),
eligible_history AS (
    SELECT h.*
    FROM dq_temporal.customer_tier_history AS h
    JOIN pinned_snapshot AS s
      USING (reference_snapshot_id)
    WHERE h.valid_from IS NOT NULL
      AND (
          h.valid_to IS NULL
          OR h.valid_to > h.valid_from
      )
),
matches AS (
    SELECT
        e.tenant_id,e.source_system,
        e.event_id,e.customer_id,e.source_sequence,
        e.event_at,
        h.version_id,h.tier
    FROM dq_temporal.source_events AS e
    LEFT JOIN eligible_history AS h
      ON h.tenant_id=e.tenant_id
     AND h.customer_id=e.customer_id
     AND e.event_at >= h.valid_from
     AND (
         h.valid_to IS NULL
         OR e.event_at < h.valid_to
     )
    WHERE e.tenant_id='T1'
      AND e.source_system='ORDERS_A'
),
grouped AS (
    SELECT
        tenant_id,source_system,event_id,customer_id,
        source_sequence,event_at,
        COUNT(version_id) AS matched_versions,
        COALESCE(
            ARRAY_AGG(version_id ORDER BY version_id)
                FILTER (WHERE version_id IS NOT NULL),
            ARRAY[]::text[]
        ) AS matching_version_ids,
        MAX(tier) FILTER (
            WHERE version_id IS NOT NULL
        ) AS example_tier_only_if_unique
    FROM matches
    GROUP BY
        tenant_id,source_system,event_id,customer_id,
        source_sequence,event_at
)
SELECT
    g.event_id,g.customer_id,g.source_sequence,
    g.event_at,g.matched_versions,
    g.matching_version_ids,
    CASE
      WHEN NOT s.sealed OR NOT s.verified
        THEN 'INSUFFICIENT_DATA'
      WHEN g.matched_versions=0
        THEN 'NO_MATCH'
      WHEN g.matched_versions=1
        THEN 'MATCHED'
      ELSE 'AMBIGUOUS'
    END AS asof_result,
    CASE WHEN s.sealed AND s.verified
           AND g.matched_versions=1
        THEN g.example_tier_only_if_unique
    END AS trusted_tier
FROM grouped AS g
CROSS JOIN pinned_snapshot AS s
ORDER BY g.customer_id,g.source_sequence;
```

If the pinned snapshot does not exist, `CROSS JOIN` with an empty snapshot returns **0 output rows**—not a conclusion that all events are N/A. Production must have an **expected snapshot manifest** from the scheduler/reference owner to detect missing snapshots and return U/MISSING dependency; never treat an empty query result as PASS. In the fixture, the snapshot exists and is verified.

**Why use `MAX(tier)`?** Only to extract the single value when `matched_versions=1`. If there are 2 matches, `MAX` would arbitrarily pick one by lexical order, **not** the authoritative reference. The query intentionally suppresses `trusted_tier` whenever the match count differs from 1.

### 9.3. Expected As-of Results

```text
E01 C01 -> 1 / V01 / BRONZE
E02 C01 -> 1 / V02 / SILVER
E03 C01 -> 2 / V02,V03 / AMBIGUOUS
E04 C01 -> 1 / V03 / GOLD
E05 C01 -> 0 / [] / NO_MATCH
E06 C01 -> 1 / V04 / PLATINUM
E07 C01 -> 1 / V05 / VIP
E11 C01 -> 1 / V04 / PLATINUM
E12 C01 -> 1 / V05 / VIP
E08 C02 -> 1 / V08 / ACTIVE
E13 C02 -> 1 / V08 / ACTIVE
E09 C02 -> 1 / V09 / LOYAL
E10 C03 -> 1 / V10 / BASIC
```

Total `MATCHED=11`, `AMBIGUOUS=1`, `NO_MATCH=1`. With the reference assumed sealed and verified, E03 is an **ambiguous versioning** defect, and E05 is an **uncovered valid-time** defect under the business requirement. Without proof of reference readiness, emit `INSUFFICIENT_DATA` and escalate/recheck; do not conclude an orphan record merely because the JOIN found no match.

### 9.4. Scorecard Query Without JOIN Fanout

```sql
WITH matched AS (
    SELECT
        e.tenant_id,e.source_system,e.event_id,
        COUNT(h.version_id) AS candidate_count
    FROM dq_temporal.source_events AS e
    LEFT JOIN dq_temporal.customer_tier_history AS h
      ON h.reference_snapshot_id='REF-TIERS-S1'
     AND h.tenant_id=e.tenant_id
     AND h.customer_id=e.customer_id
     AND h.valid_from IS NOT NULL
     AND (h.valid_to IS NULL OR h.valid_to>h.valid_from)
     AND e.event_at>=h.valid_from
     AND (h.valid_to IS NULL OR e.event_at<h.valid_to)
    WHERE e.tenant_id='T1'
      AND e.source_system='ORDERS_A'
    GROUP BY e.tenant_id,e.source_system,e.event_id
)
SELECT
    COUNT(*) AS logical_events,
    COUNT(*) FILTER (
        WHERE candidate_count=1
    ) AS matched_exactly_once,
    COUNT(*) FILTER (
        WHERE candidate_count=0
    ) AS unmatched,
    COUNT(*) FILTER (
        WHERE candidate_count>1
    ) AS ambiguous,
    SUM(candidate_count) AS reference_match_instances
FROM matched;
```

Expected:

```text
logical_events             = 13
matched_exactly_once       = 11
unmatched                  = 1
ambiguous                  = 1
reference_match_instances  = 13
```

**Deceptive coincidence:** total candidate matches also equals 13 because E03 has **2** matches and E05 has **0**, canceling each other out. Therefore, `COUNT(joined rows)` or `SUM(candidate_count)=13` **does not prove** every event matched exactly once. To check uniqueness, you must evaluate cardinality **at the event grain**.

### 9.5. As-of Join Using PostgreSQL Range Types

Once invalid bounds are excluded:

```sql
WITH eligible AS (
    SELECT
        tenant_id,customer_id,version_id,tier,
        tstzrange(valid_from,valid_to,'[)')
            AS valid_range
    FROM dq_temporal.customer_tier_history
    WHERE reference_snapshot_id='REF-TIERS-S1'
      AND valid_from IS NOT NULL
      AND (valid_to IS NULL OR valid_to>valid_from)
)
SELECT
    e.event_id,
    h.version_id,h.tier
FROM dq_temporal.source_events AS e
LEFT JOIN eligible AS h
  ON h.tenant_id=e.tenant_id
 AND h.customer_id=e.customer_id
 AND h.valid_range @> e.event_at
WHERE e.tenant_id='T1'
  AND e.source_system='ORDERS_A'
ORDER BY e.event_id,h.version_id;
```

`@>` checks whether an instant falls inside the range; `[)` preserves boundary semantics. This query returns **14 joined rows** (11 single-match events + 2 rows for E03 + 1 outer-join row for E05) and **13 actual matched pairs**. You must group by event before computing quality metrics; do not mistake 14 joined rows for 14 business events.

### 9.6. What Happens If `<= valid_to` Is Used?

For E02 at exactly 05/12, V01 has `valid_to=05/12` and V02 has `valid_from=05/12`; `<=` makes E02 match **2 tiers**. E04 and E07/E08/E09 can also be multiplied at boundaries. If a business system uses a different inclusive interval convention, there must be a consistent boundary conversion rule rather than picking operators arbitrarily. With PostgreSQL `timestamptz` at microsecond precision, avoid the "subtract 1 microsecond" trick from the end bound if the contract is half-open.

## 10. Event-Time Monotonicity by Source Sequence Using LAG

### 10.1. Check Condition Determined by Business Contract

In the fixture, each customer has `source_sequence=1,2,...` and **event_at must be non-decreasing** by sequence. Thus:

- `event_at > previous_event_at`: increasing, PASS.
- `event_at = previous_event_at`: **TIE_ALLOWED**, also PASS under a non-decreasing contract.
- `event_at < previous_event_at`: **REGRESSION**, FAIL if source metadata/truth is verified.
- No previous row: **FIRST**, no pair to check; do not mark N/A arbitrarily when the start of the expected sequence might be missing.

Another source might permit out-of-order event-time due to late business updates/CDC commit order; in that case, regression is not a FAIL and may be a **valid characteristic**. Do not reuse a rule without checking the source contract.

### 10.2. SQL Ordered by Source Sequence with Tie-Breaker

```sql
WITH sorted AS (
    SELECT
        e.*,
        LAG(event_id) OVER w AS previous_event_id,
        LAG(source_sequence) OVER w
            AS previous_sequence,
        LAG(event_at) OVER w
            AS previous_event_at
    FROM dq_temporal.source_events AS e
    WHERE tenant_id='T1'
      AND source_system='ORDERS_A'
    WINDOW w AS (
        PARTITION BY
            tenant_id,source_system,customer_id
        ORDER BY source_sequence,event_id
    )
)
SELECT
    customer_id,event_id,source_sequence,
    event_at,previous_event_id,previous_event_at,
    CASE
      WHEN previous_event_id IS NULL
        THEN 'FIRST_OBSERVED'
      WHEN event_at < previous_event_at
        THEN 'EVENT_TIME_REGRESSION'
      WHEN event_at = previous_event_at
        THEN 'TIE_ALLOWED'
      ELSE 'NONDECREASING'
    END AS sequence_time_result,
    CASE
      WHEN previous_sequence IS NULL THEN NULL
      ELSE source_sequence-previous_sequence
    END AS sequence_step
FROM sorted
ORDER BY customer_id,source_sequence,event_id;
```

Expected:

```text
FIRST_OBSERVED: C01/E01, C02/E08, C03/E10 = 3
EVENT_TIME_REGRESSION: C01/E11 seq8 = 1
TIE_ALLOWED: C02/E13 seq2 = 1
NONDECREASING: remaining events = 8
Total = 13
```

E11 seq8 has `event_at=12/12 12:00` after E07 seq7 at `15/12 00:00` → one regression. E12 seq9 after E11 returns to `15/12` → increasing, not "two regressions".

### 10.3. Computing Regression Magnitude

```sql
WITH ordered AS (
    SELECT
        tenant_id,source_system,customer_id,
        event_id,source_sequence,event_at,
        LAG(event_at) OVER (
            PARTITION BY
                tenant_id,source_system,customer_id
            ORDER BY source_sequence,event_id
        ) AS previous_event_at
    FROM dq_temporal.source_events
    WHERE tenant_id='T1'
      AND source_system='ORDERS_A'
)
SELECT
    customer_id,event_id,source_sequence,
    previous_event_at,event_at,
    previous_event_at-event_at AS regression_duration
FROM ordered
WHERE previous_event_at IS NOT NULL
  AND event_at < previous_event_at
ORDER BY customer_id,source_sequence;
```

The fixture has E11 with regression `15/12 00:00−12/12 12:00 = 2 days 12 hours`. Do not apply `ABS(event_at-previous_event_at)` to every pair and call it "regression"; you must select only the decreasing pairs.

### 10.4. Sequence Gaps Between Two Observed Rows

```sql
WITH sequenced AS (
    SELECT
        e.*,
        LAG(source_sequence) OVER (
            PARTITION BY
                tenant_id,source_system,customer_id
            ORDER BY source_sequence,event_id
        ) AS previous_sequence
    FROM dq_temporal.source_events AS e
    WHERE e.tenant_id='T1'
      AND e.source_system='ORDERS_A'
)
SELECT
    customer_id,event_id,
    previous_sequence,source_sequence,
    source_sequence-previous_sequence-1
        AS missing_interior_sequence_numbers
FROM sequenced
WHERE previous_sequence IS NOT NULL
  AND source_sequence>previous_sequence+1
ORDER BY customer_id,source_sequence;
```

The fixture returns **0 rows**: each customer's observed sequences are contiguous from 1 up to the current count. **This is insufficient to prove the stream is complete**: the producer may have C01's seq10 that has not arrived yet, or another customer may have no rows at all. To check leading/trailing completeness, you need an expected producer sequence range/window manifest and a verified cutoff; LAG only sees **internal gaps between received records**.

### 10.5. Why `ROW_NUMBER()=source_sequence` Is Insufficient for Every System

In the fixture, `source_sequence` starts at 1 with no resets, so `ROW_NUMBER` by sequence can help verify contiguity. However, with:

- CDC offsets starting at 5,000;
- Sequences assigned per partition/log rather than per customer;
- Valid tombstones/compaction;
- Producer restarts/resets recorded in an epoch;
- Multi-event transactions sharing a sequence with a sub-order;

comparing `ROW_NUMBER` to `source_sequence` will produce false positives. You need the source namespace, `producer_epoch`, and expected start/end/contiguity policy; do not infer dropped messages solely from a numeric offset difference.

### 10.6. Sorting by Event-Time Can Hide Regressions

```sql
-- Wrong as a proof of monotonicity BY SOURCE SEQUENCE:
SELECT
    event_id,event_at,
    LAG(event_at) OVER (
        PARTITION BY tenant_id,source_system,customer_id
        ORDER BY event_at,event_id
    ) AS previous_event_time
FROM dq_temporal.source_events
WHERE tenant_id='T1'
  AND customer_id='C01';
```

Because the rows are already **sorted by event-time itself**, you will almost always see `event_at >= LAG(event_at)` across rows with non-null event-time. That query cannot detect E11's event-time inversion **along source sequence**. This is an especially dangerous logic bug because the SQL is valid and the dashboard may stay green.

## 11. Arrival Order and Timeliness: Two Different Checks from Event-Time Sequence

### 11.1. Detecting Out-of-Order Transport via First Arrival

We want to know **in what order logical events arrived**, without concluding whether business event-time is valid or invalid:

```sql
WITH arriving AS (
    SELECT
        e.*,
        LAG(event_id) OVER w
            AS previous_arrived_event_id,
        LAG(source_sequence) OVER w
            AS previous_arrived_source_sequence
    FROM dq_temporal.source_events AS e
    WHERE e.tenant_id='T1'
      AND e.source_system='ORDERS_A'
    WINDOW w AS (
        PARTITION BY
            tenant_id,source_system,customer_id
        ORDER BY first_ingested_at,event_id
    )
)
SELECT
    customer_id,event_id,source_sequence,
    first_ingested_at,
    previous_arrived_event_id,
    previous_arrived_source_sequence,
    CASE
      WHEN previous_arrived_event_id IS NULL
        THEN 'FIRST_ARRIVAL'
      WHEN source_sequence <
           previous_arrived_source_sequence
        THEN 'ARRIVAL_ORDER_INVERSION'
      ELSE 'ARRIVAL_ORDER_NONDECREASING'
    END AS delivery_order_result
FROM arriving
ORDER BY customer_id,first_ingested_at,event_id;
```

Expected **one arrival-order inversion**: E12 seq9 was received at `15/12 00:04`, while E11 seq8 did not arrive until `16/12 10:00`. This is **latency/out-of-order transport telemetry**, not automatically a business event defect. If the source enforces event-time or sequence ordering guarantees per partition, policy may flag a risk; if the broker provides at-least-once/reordered delivery, this is expected behavior requiring stateful processing design.

### 11.2. Computing Event-to-First-Arrival Lag and Handling Clock Skew

```sql
SELECT
    customer_id,event_id,event_at,first_ingested_at,
    first_ingested_at-event_at AS arrival_lag,
    CASE
      WHEN first_ingested_at<event_at
        THEN 'CLOCK_INTEGRITY_UNKNOWN'
      WHEN first_ingested_at>
           event_at+INTERVAL '15 minutes'
        THEN 'LATE'
      ELSE 'ON_TIME'
    END AS timeliness_result
FROM dq_temporal.source_events
WHERE tenant_id='T1'
  AND source_system='ORDERS_A'
ORDER BY customer_id,source_sequence;
```

Result **2 LATE**: E05 is 25 minutes late and E11 is **3 days 22 hours** late. For the remaining records, first-arrival lag is ≤15 minutes. `first_ingested_at<event_at` is a condition requiring investigation of source clocks/timezones/malformed timestamps; do not apply `ABS` or bucket negative lag into ON_TIME to artificially improve an SLO.

### 11.3. Counting Outcomes Simultaneously

```sql
WITH classified AS (
    SELECT
        event_id,
        CASE
          WHEN first_ingested_at<event_at THEN 'U_CLOCK'
          WHEN first_ingested_at>
               event_at+INTERVAL '15 minutes'
            THEN 'F_LATE'
          ELSE 'P_ON_TIME'
        END AS result
    FROM dq_temporal.source_events
    WHERE tenant_id='T1'
      AND source_system='ORDERS_A'
)
SELECT
    COUNT(*) AS arrived_events,
    COUNT(*) FILTER (
        WHERE result='P_ON_TIME'
    ) AS on_time,
    COUNT(*) FILTER (
        WHERE result='F_LATE'
    ) AS late,
    COUNT(*) FILTER (
        WHERE result='U_CLOCK'
    ) AS unknown_clock
FROM classified;
```

Expected `13 arrived,11 on_time,2 late,0 unknown_clock`. The on-time rate **among the 13 arrived events** is `11/13≈84.62%`; it is **not** the rate across the entire expected source without an event/sequence manifest. A source emitting zero events has no rows in an aggregate over arrived events; independent expected windows are needed.

### 11.4. Event-Time Ties Are Not Automatically Duplicate Events

C02's E08 and E13 share `event_at=04/12 00:00` but have different event IDs and sequences. Under a non-decreasing contract, that is **TIE_ALLOWED**. Additionally, C01's E07 and E12 share `event_at=15/12 00:00` even though E11 seq8 sits in between—this is a duplicate timestamp in a **non-adjacent group by source sequence**, not a duplicate business event.

```sql
SELECT
    tenant_id,source_system,customer_id,event_at,
    COUNT(*) AS same_time_events,
    ARRAY_AGG(event_id ORDER BY source_sequence,event_id)
        AS event_ids
FROM dq_temporal.source_events
WHERE tenant_id='T1'
  AND source_system='ORDERS_A'
GROUP BY
    tenant_id,source_system,customer_id,event_at
HAVING COUNT(*)>1
ORDER BY customer_id,event_at;
```

Expected **two event-time tie groups**: `C01/E07,E12` and `C02/E08,E13`. Only one group forms an **adjacent tie** along source sequence; this illustrates that "total same-timestamp groups" differs from "adjacent equality".

### 11.5. ROW_NUMBER and DENSE_RANK Do Not Mean the Same Thing

```sql
SELECT
    customer_id,event_id,source_sequence,event_at,
    ROW_NUMBER() OVER (
        PARTITION BY tenant_id,source_system,customer_id
        ORDER BY event_at,event_id
    ) AS chronological_row_number,
    DENSE_RANK() OVER (
        PARTITION BY tenant_id,source_system,customer_id
        ORDER BY event_at
    ) AS distinct_event_time_rank
FROM dq_temporal.source_events
WHERE tenant_id='T1'
  AND source_system='ORDERS_A'
ORDER BY customer_id,event_at,event_id;
```

`ROW_NUMBER` assigns a **unique** position after tie-breaking; `DENSE_RANK` assigns the **same rank** to rows with equal `event_at`. Using `RANK` leaves gaps in rank numbers after ties (1,1,3), whereas `DENSE_RANK` does not skip. These functions are useful for profiling, but **do not prove tied events are business duplicates** without stable event identity/source contract.

### 11.6. There Is No First Arrival If Only the Last Retry Time Is Kept

A delivery of event E05 is received at 10:25 and retried at 11:00. If the final table keeps only `MAX(ingested_at)=11:00`, timeliness inflates to 60 minutes even though the first arrival was 25 minutes late. You need a raw attempt ledger or authoritative `first_ingested_at=MIN(trusted arrivals)` per logical key/revision, with uniqueness/conflict checks. For source corrections, the first arrival of revision n+1 is a different concept from **the first arrival of the original event**, and metrics must be named explicitly.

## 12. Window Frames: ROWS, RANGE, LAST_VALUE, and Tie-Breakers

### 12.1. The Default Frame Does Not Always Match Learner Expectations

In PostgreSQL, a window with `ORDER BY` and no explicit frame typically uses a frame from the start of the partition to the current row and its peers sharing the same ORDER BY value under default (RANGE) semantics. Therefore:

```sql
SELECT
    customer_id,event_id,event_at,
    COUNT(*) OVER (
        PARTITION BY tenant_id,source_system,customer_id
        ORDER BY event_at
    ) AS cumulative_count_with_peers,
    COUNT(*) OVER (
        PARTITION BY tenant_id,source_system,customer_id
        ORDER BY event_at,event_id
        ROWS BETWEEN UNBOUNDED PRECEDING
             AND CURRENT ROW
    ) AS cumulative_count_rows
FROM dq_temporal.source_events
WHERE tenant_id='T1'
  AND source_system='ORDERS_A'
ORDER BY customer_id,event_at,event_id;
```

On two rows with the same `event_at`, the first expression may produce the **same cumulative count** due to the peer group, whereas the second increments by 1 in deterministic order. Neither is wrong; they answer **two different questions**: accumulating by **timestamp** or **row by row**.

### 12.2. LAG/LEAD Cannot Be Fixed by Changing the Frame

`LAG` and `LEAD` select an offset row based on partition/order; specifying a frame matters for aggregates like `SUM/MAX/LAST_VALUE`. For regression detection, the decisive factors are `ORDER BY source_sequence,event_id` and the right partition; no magic frame can fix sorting mistakenly by `event_at`.

### 12.3. LAST_VALUE Often Surprises People

```sql
SELECT
    customer_id,event_id,source_sequence,event_at,
    LAST_VALUE(event_at) OVER (
        PARTITION BY tenant_id,source_system,customer_id
        ORDER BY source_sequence,event_id
    ) AS last_value_default_frame,
    LAST_VALUE(event_at) OVER (
        PARTITION BY tenant_id,source_system,customer_id
        ORDER BY source_sequence,event_id
        ROWS BETWEEN UNBOUNDED PRECEDING
             AND UNBOUNDED FOLLOWING
    ) AS last_event_time_by_source_sequence
FROM dq_temporal.source_events
WHERE tenant_id='T1'
  AND source_system='ORDERS_A'
ORDER BY customer_id,source_sequence;
```

The first expression typically returns **the current row's event_at** because the frame ends at the current row; it is not the end of the entire partition. The second expression retrieves the value of the **last row by source sequence**. For C01, the last by seq9 is 15/12 00:00, even though the event with the latest first arrival is E11 seq8; which ordering defines "last" must be explicitly defined.

### 12.4. Frames and NULL/NaN/Unbounded

With `timestamptz`, do not mix NULL starts, NULL ends, `'infinity'`, and unparseable event timestamps into the same calculation without guards. `NULLS FIRST/LAST` in ORDER BY affects row placement, but **does not** turn invalid bounds into valid ones. A sound check separates **invalid/missing bounds** first, then runs window functions on eligible rows.

### 12.5. Determinism After Timestamp Ties

`ORDER BY event_at` without a tie-breaker does not guarantee stable row numbering across query plans or parallel workers. Use verified stable IDs/sequences:

```sql
ROW_NUMBER() OVER (
    PARTITION BY tenant_id,source_system,customer_id
    ORDER BY event_at,source_sequence,event_id
)
```

If two source deliveries have identical `event_time`, `source_sequence`, and `event_id` but different payloads, the issue is a **source identity/version conflict**; adding `ctid` as a tie-breaker makes the output look temporarily deterministic without business provenance. Conflicts must be quarantined per policy.

### 12.6. Cumulative SUM or Error Count Along the Sequence

```sql
WITH measured AS (
    SELECT
        e.*,
        (
            first_ingested_at >
                event_at+INTERVAL '15 minutes'
        ) AS is_late
    FROM dq_temporal.source_events AS e
    WHERE tenant_id='T1'
      AND source_system='ORDERS_A'
)
SELECT
    customer_id,event_id,source_sequence,is_late,
    SUM(is_late::integer) OVER (
        PARTITION BY tenant_id,source_system,customer_id
        ORDER BY source_sequence,event_id
        ROWS BETWEEN UNBOUNDED PRECEDING
             AND CURRENT ROW
    ) AS cumulative_late_count
FROM measured
ORDER BY customer_id,source_sequence,event_id;
```

For C01, the late count increments at E05 and E11. Using `ROWS` and a tie-breaker ensures each row updates once. This is a cumulative metric over **observed canonical events**, and does not itself measure source expected completeness.

## 13. Validity Intervals, As-of, and Revision History: When Is Bitemporal Needed?

### 13.1. Valid-Time Is When Business Says It Is True; System-Time Is When the Platform Knew

A business owner corrects V03 on 17/12, stating GOLD was actually only effective starting 08/12 (instead of 07/12 12:00). If the system mutates V03's `valid_from` in place and loses the old version, re-running a report for **16/12** may produce different numbers without explaining why.

A bitemporal model stores:

```text
valid_from / valid_to:
  business-effective interval

system_from / system_to:
  interval during which this version of knowledge
  was authoritative in the data platform

source revision + correction/approval evidence:
  provenance and authority
```

A query asking "E03's tier according to knowledge at 16/12" differs from "E03's tier according to the truth corrected on 17/12". Both **business event-time** and **knowledge as-of** must be chosen independently.

### 13.2. Illustrative Bitemporal Schema (Does Not Replace Fixture)

```sql
-- Example design; this table is separate from
-- the fixture and is not populated by this lesson.
CREATE TABLE dq_temporal.tier_bitemporal_example (
    tenant_id text NOT NULL,
    customer_id text NOT NULL,
    version_id text NOT NULL,
    tier text NOT NULL,
    valid_from timestamptz NOT NULL,
    valid_to timestamptz,
    system_from timestamptz NOT NULL,
    system_to timestamptz,
    approved_source_revision bigint NOT NULL,
    evidence_ref text NOT NULL,
    PRIMARY KEY (
        tenant_id,customer_id,version_id,system_from
    ),
    CHECK (valid_to IS NULL OR valid_to>valid_from),
    CHECK (system_to IS NULL OR system_to>system_from)
);
```

This illustrative schema **does not yet** include exclusion constraints/indexes to prevent overlapping valid-times among active authoritative states. Production systems require transactional updates, valid/system range consistency, source revision CAS, and audit events; do not treat the DDL above as a complete bitemporal implementation.

### 13.3. Two As-of Conditions When Reproducing Knowledge State

```sql
-- Schematic bitemporal WHERE condition:
event_at >= ref.valid_from
AND (ref.valid_to IS NULL OR event_at < ref.valid_to)
AND :knowledge_as_of >= ref.system_from
AND (
    ref.system_to IS NULL
    OR :knowledge_as_of < ref.system_to
)
```

`:knowledge_as_of` is a **SQL parameter placeholder**, not a column in the fixture; bind a `timestamptz` in application code. Meanwhile, `event_at` must come from a source event payload with a verified source version/trust. Using the processing job timestamp instead of `event_at` can erroneously join historical events with current tiers.

### 13.4. How Corrections Change Quality Outcomes

E03 at 07/12 18:00 currently matches V02+V03 → AMBIGUOUS. If the owner proves V03 actually started on 08/12 and updates the authoritative valid interval:

```text
historical report (as-of 16/12):
  E03 -> V02 + V03 -> AMBIGUOUS

corrected report (as-of after approval 17/12):
  E03 -> V02 -> MATCHED

same business event, same event-time
different approved knowledge/source revision
```

Do not delete the old outcome; record a **DQ metric revision**, the correction reason/evidence, and downstream revalidation. E05's gap on 10/12 is still unfixed by this V03 adjustment; do not close an incident as "all intervals are good" without full reconciliation.

### 13.5. A Source Correcting `event_at` Instead of the Reference

If E11 had a wrong `event_at` and is corrected from 12/12 to 15/12 with documentation, **all of** source-sequence monotonicity, as-of reference mapping, and historical timeliness can change. You must distinguish:

- Current corrected event-time of revision n+1.
- Original event-time and first-arrival audit.
- Business occurrence truth.
- Event-time order policy and published consumer effects.
- Recomputations/retractions from the old event version to the new one.

Do not treat revision n+1 as a brand-new logical event and double-count it; source identity/effect semantics dictate how updates are applied.

### 13.6. When the Reference Snapshot Is Not Finalized Yet

A lookup returning 0 matches **while registry CDC is lagging** is insufficient to conclude an orphan record; a lookup returning 2 matches when the source is unverified may be conflicting partial snapshots. The right order is:

1. Confirm the expected reference partition/keyspace and as-of epoch.
2. Confirm the sealed/verified snapshot and source correction policy.
3. Run bounds/overlap/gap checks on that snapshot.
4. Evaluate as-of cardinality by event-time.
5. Only transition U to FAIL with sufficient independent proof.

`INSUFFICIENT_DATA` is a meaningful evaluation outcome, not "partially PASSED" or "N/A because lookup failed".

## 14. Completely Missing Data and Unexecuted Rules: Window Functions Cannot Self-Detect Them

### 14.1. Limitations of LAG When Input Is Missing

`LAG(source_sequence)` sees gaps **between two present rows**. It cannot see:

- A source partition for which the producer **has not sent any rows yet**.
- Sequences at the **leading/trailing end** of a window that have not arrived yet.
- A reference snapshot not yet sealed by CDC.
- An expected check for which the DQ evaluator has not produced a result.
- A consumer that has not received a corrected version even after source and metric PASS.

Therefore, an external **expected inventory** is needed outside the observed events table. A complete pipeline should have:

```text
producer/source manifest:
  expected partition/window/keyspace/sequence range

reference manifest:
  expected entity/version coverage, readiness and as-of

rule catalog:
  expected rule instances and applicability

actual execution ledger:
  trusted results, versions, run IDs, evidence refs

consumer receipts:
  required consumer IDs, applied generations/checkpoints
```

### 14.2. Illustrating an Independent Sequence Range Source

The fixture has C01 seq1..9, C02 seq1..3, and C03 seq1. Suppose the producer manifest declares C01 expected seq1..10, while observed data only reaches seq9. `LAG` reports **no internal gap**, yet the manifest-driven check finds **seq10 has not arrived**.

```sql
WITH expected_ranges (
    tenant_id,source_system,customer_id,
    first_seq,last_seq
) AS (
    VALUES
      ('T1'::text,'ORDERS_A'::text,'C01'::text,1::bigint,10::bigint),
      ('T1','ORDERS_A','C02',1,3),
      ('T1','ORDERS_A','C03',1,1)
),
observed AS (
    SELECT
        tenant_id,source_system,customer_id,
        COUNT(*) AS observed_sequences,
        MIN(source_sequence) AS first_seen,
        MAX(source_sequence) AS last_seen
    FROM dq_temporal.source_events
    WHERE tenant_id='T1'
      AND source_system='ORDERS_A'
    GROUP BY tenant_id,source_system,customer_id
)
SELECT
    e.customer_id,e.first_seq,e.last_seq,
    COALESCE(o.observed_sequences,0) AS observed_count,
    e.last_seq-e.first_seq+1 AS expected_count,
    e.last_seq-e.first_seq+1
      -COALESCE(o.observed_sequences,0)
        AS count_difference
FROM expected_ranges AS e
LEFT JOIN observed AS o
  ON o.tenant_id=e.tenant_id
 AND o.source_system=e.source_system
 AND o.customer_id=e.customer_id
ORDER BY e.customer_id;
```

Illustrative result:

```text
C01: expected 10, observed 9, count difference 1
C02: expected  3, observed 3, count difference 0
C03: expected  1, observed 1, count difference 0
```

**Important:** The range here is an **additional exercise assumption**, not a producer manifest loaded into the fixture. To conclude a confirmed missing seq10, production requires a sealed/verified manifest, an understanding of sequence resets/epochs, a valid namespace, and a due cutoff; before that, report `POTENTIALLY_MISSING/INSUFFICIENT_DATA`. A count difference also does not prove keyspace equality if unexpected sequences or duplicates exist.

### 14.3. Querying Exact Expected Sequence Keys When the Range Is Verified

When the contract guarantees contiguous integer sequences over a bounded scope:

```sql
WITH expected_sequences AS (
    SELECT
        'T1'::text AS tenant_id,
        'ORDERS_A'::text AS source_system,
        'C01'::text AS customer_id,
        g.seq AS source_sequence
    FROM generate_series(1::bigint,10::bigint)
         AS g(seq)
)
SELECT
    e.customer_id,e.source_sequence
FROM expected_sequences AS e
LEFT JOIN dq_temporal.source_events AS o
  ON o.tenant_id=e.tenant_id
 AND o.source_system=e.source_system
 AND o.customer_id=e.customer_id
 AND o.source_sequence=e.source_sequence
WHERE o.event_id IS NULL
ORDER BY e.source_sequence;
```

Expected **seq10**. Do not materialize a `generate_series` of billions of keys in a production query just to check completeness; use sequence sets/manifest partitions, range arithmetic, and streaming checkpoints that verify counts/details as needed within resource limits.

### 14.4. Expected Rule Instances and Actual Results Must Have Separate Sources

**Intentional supplementary example**: all 13 events are required to run two rules `ASOF_CARDINALITY` and `SEQ_MONOTONIC`, total expected=26. A worker recorded 13 ASOF receipts, but missed the `SEQ_MONOTONIC` receipt for E11:

```sql
WITH rules (rule_id) AS (
    VALUES
      ('ASOF_CARDINALITY'::text),
      ('SEQ_MONOTONIC'::text)
),
expected AS (
    SELECT
        e.tenant_id,e.source_system,e.event_id,
        r.rule_id
    FROM dq_temporal.source_events AS e
    CROSS JOIN rules AS r
    WHERE e.tenant_id='T1'
      AND e.source_system='ORDERS_A'
),
simulated_receipts AS (
    SELECT
        e.tenant_id,e.source_system,e.event_id,
        'ASOF_CARDINALITY'::text AS rule_id
    FROM dq_temporal.source_events AS e
    WHERE e.tenant_id='T1'
      AND e.source_system='ORDERS_A'
    UNION ALL
    SELECT
        e.tenant_id,e.source_system,e.event_id,
        'SEQ_MONOTONIC'::text AS rule_id
    FROM dq_temporal.source_events AS e
    WHERE e.tenant_id='T1'
      AND e.source_system='ORDERS_A'
      AND e.event_id<>'E11'
),
reconciled AS (
    SELECT
        x.event_id,x.rule_id,
        CASE WHEN a.event_id IS NULL
          THEN 'MISSING_RESULT'
          ELSE 'RECEIPT_PRESENT'
        END AS execution_state
    FROM expected AS x
    LEFT JOIN simulated_receipts AS a
      ON a.tenant_id=x.tenant_id
     AND a.source_system=x.source_system
     AND a.event_id=x.event_id
     AND a.rule_id=x.rule_id
)
SELECT
    execution_state,COUNT(*) AS rule_instances
FROM reconciled
GROUP BY execution_state
ORDER BY execution_state;
```

Result: **25 RECEIPT_PRESENT**, **1 MISSING_RESULT**. However, `simulated_receipts` is a **synthetic fixture** lacking outcome/evidence/signature/version; in production, "receipt present" **is not yet equivalent to a trusted PASS/FAIL/U/N/A**. You need an actual decision ledger and verification of payload/source/rule/reference revisions, approved applicability, `evaluated_at`, and commit state. According to the direct SQL checker, E11 has an event-time regression; if the worker failed to persist a trusted result, **the execution state of E11's rule is MISSING_RESULT**—do not infer and assign a production FAIL result on its behalf.

### 14.5. Distinguishing U and MISSING_RESULT

| Status | Why It Occurs | Action |
| --- | --- | --- |
| PASS | Trusted decision exists for the right snapshot; rule succeeds. | Monitor coverage and drift. |
| FAIL | Trusted decision exists and data violates the contract. | Remediate source/reference, revalidate. |
| INSUFFICIENT_DATA | Checker ran but lacks reference source/manifest/time truth. | Finalize source readiness and recheck the same scope. |
| NOT_APPLICABLE | Verified applicability exclusion exists. | Retain exclusion evidence; do not treat as PASS. |
| MISSING_RESULT | Expected check has no trusted result. | Recover evaluator/collector, perform idempotent retry. |
| STALE_RESULT | Result row exists, but source/rule/reference version mismatches. | Re-evaluate against authoritative versions. |

Computing P/(P+F) must report **P/F/U/N/A/M expected counts** alongside it; a high rate over a small handful of successful checks does not prove the pipeline checked enough. When policy is mandatory, source/measurement gaps must hold the publish gate under proper authority.

## 15. Checking Multiple DQ Dimensions Together Without Mixing Denominators

### 15.1. One Scorecard with Three Grains

| Subject | Measured Set | Fixture Result |
| --- | --- | --- |
| Reference versions | 12 pinned snapshot rows. | 9 valid bounds; 3 invalid. |
| Reference adjacency | 9 eligible intervals; 6 non-first comparisons. | 4 touching, 1 overlap, 1 gap. |
| Business events as-of | 13 observed logical events. | 11 matched, 1 ambiguous, 1 uncovered. |
| Event monotonicity | 10 non-first observed sequence comparisons. | 1 regression, 1 adjacent tie, 8 increasing. |
| First-arrival timeliness | 13 arrived events. | 11 on time, 2 late. |
| Arrival order | 10 non-first arrived-order comparisons. | 1 inversion, 9 otherwise non-decreasing. |
| Expected sequence coverage | Separate producer manifest required. | Not yet verified; example range in `14.2` is hypothetical. |
| Expected DQ result coverage | Rule inventory/actual ledger. | Example 26/25 receipts only, not trusted results. |

In this table there are **10 non-first sequence comparisons** because C01=9, C02=3, C03=1 → `(9−1)+(3−1)+(1−1)=10`. Out of those 10, `regression=1, tie=1, increasing=8`. Do not use 13 as the denominator for the regression rate across **adjacent pairs**, unless the metric explicitly defines "fraction of all observed events with a regression flag".

### 15.2. Conditions Affecting the Six Quality Dimensions

| DATA_QUALITY Dimension | Supported by Temporal/Sequence Checks | Missing Evidence with Window SQL Alone |
| --- | --- | --- |
| Completeness | Expected source sequence/partition and business horizon gaps. | Producer manifest + sealed coverage. |
| Validity | Sane bounds, required timestamps, legal event types, status domains. | Rule/applicability version and business exceptions. |
| Accuracy | Correct business event-time / tier against independent truth. | Authoritative source records and approval. |
| Consistency | Source↔reference version agreement, no contradictory valid intervals. | Pinned CDC/reference snapshot and consumer applied version. |
| Uniqueness | As-of **exactly one** applicable version, duplicate effects/revisions. | Stable logical key, source sequence, effect ledger. |
| Timeliness | First arrival lag, expected due window, metric/consumer freshness. | Clock evidence, source SLAs, expected inventory. |

Non-overlapping intervals **do not by themselves prove accuracy** of tier values. Events with monotonic sequences **do not by themselves prove completeness** if the producer has trailing sequences yet to be emitted. SQL helps surface signals, but DQ conclusions require complete evidence.

### 15.3. Check Statuses for Intervals and As-of Are Not Identical

Example:

```text
V07: INVALID_BOUNDS / FAIL
V11: REVERSED_INTERVAL / FAIL
V12: MISSING_START / FAIL under required-start policy
C01/V03: OVERLAP / FAIL against verified history contract
C01/V04: INTERNAL_GAP / FAIL if continuous history required
E03: AMBIGUOUS_ASOF / FAIL when reference snapshot verified
E05: NO_ASOF_MATCH / FAIL only with coverage requirement
E11: EVENT_TIME_REGRESSION / FAIL under nondecreasing contract
E11: LATE_ARRIVAL / FAIL under 15-minute source rule
E13: EQUAL_TIMESTAMP / PASS under nondecreasing rule
```

These flags are not causally independent: E03 is ambiguous because of the V02/V03 overlap; E05 is uncovered because of the gap. Do not open 4 separate incidents when there is a single reference root cause, yet keep observations/rule IDs to track downstream effects and impacted events.

### 15.4. Multiple FAILs on One Event Are Not Multiple Business Events

E11 has:

- `EVENT_TIME_REGRESSION` by source sequence.
- `LATE_ARRIVAL` by first ingest threshold.
- `ASOF_MATCHED` to PLATINUM (not an as-of FAIL).

If you sum `COUNT(*) FILTER (WHERE regression)` and `COUNT(*) FILTER (WHERE late)`, E11 gets double-counted when reporting "distinct bad logical events". Use `COUNT(*) FILTER (WHERE regression OR late OR ambiguous_asof OR uncovered)` **on one row per event** or `COUNT(DISTINCT composite_key)` under the proper aggregation rule.

### 15.5. Managing Trust: Never Unconditionally Coalesce NULL to 0

If an event is missing `event_at`, timeliness cannot be computed; mark `INSUFFICIENT_DATA/TIMESTAMP_MISSING` or FAIL required-timestamp per policy—**do not** turn lag into 0 and PASS. If the reference snapshot is unavailable, `COUNT(matches)=0` does not prove NO_MATCH; transition to U and recheck. If an expected rule result has not arrived, that is **MISSING_RESULT**, not a U with a trusted checker outcome.

### 15.6. Explicitly Recording Metric Numerator/Denominator/As-of

```yaml
metric_snapshot:
  metric_id: "dq.temporal.asof_unique_match_share"
  metric_definition_version: "temporal-v1"
  source: "ORDERS_A"
  tenant: "T1"
  reference_snapshot_id: "REF-TIERS-S1"
  source_event_scope: "13 observed canonical events"
  as_of_cutoff: "2026-12-16T12:00:00+07:00"
  numerator: 11
  denominator: 13
  value: 0.8461538462
  unit: "ratio"
  unmatched_events: 1
  ambiguous_events: 1
  measurement_state: "COMPLETE_FOR_OBSERVED_SCOPE"
  source_completeness_state: "NOT_ESTABLISHED"
  evidence_ref: "restricted-temporal-run-1"
  metric_revision: 1
```

`11/13≈84.62%` is the **unique as-of match share over observed events**. It does not say "84.62% of customers are correct" or "the source is 84.62% complete", does not prove independent accuracy, and is not a production rate. `evidence_ref` is a synthetic locator; no real artifact is created by this lesson.

## 16. Performance and Index Design for Temporal Checks

### 16.1. Window Functions Must Sort Partitions Properly

With N history versions, `LAG/LEAD/MAX OVER` typically sorts by `(tenant_id,customer_id,valid_from,version_id)` within the snapshot scope. When N is large or source keys are heavily skewed, sorting and window state can spill to disk, driving up p95/p99 query latency. Inspect the **actual plan** rather than assuming from syntax that only one physical scan occurs.

### 16.2. Sample Query EXPLAIN

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE, SETTINGS)
WITH eligible AS (
    SELECT *
    FROM dq_temporal.customer_tier_history
    WHERE reference_snapshot_id='REF-TIERS-S1'
      AND valid_from IS NOT NULL
      AND (valid_to IS NULL OR valid_to>valid_from)
)
SELECT
    tenant_id,customer_id,version_id,valid_from,
    MAX(
        COALESCE(valid_to,'infinity'::timestamptz)
    ) OVER (
        PARTITION BY tenant_id,customer_id,
                     reference_snapshot_id
        ORDER BY valid_from,version_id
        ROWS BETWEEN UNBOUNDED PRECEDING
             AND 1 PRECEDING
    ) AS prior_max_end
FROM eligible;
```

Inspect `WindowAgg`, `Sort`/`Incremental Sort`, `Index Scan`, actual rows, shared hit/read, temp read/written, sort memory, and execution time. With the fixture's **12 rows**, overhead dominates; do not extrapolate millisecond benchmarks to billion-row production workloads. If querying raw snapshots requires canonicalizing revisions, the grouping/dedup cost before the window must also be accounted for.

### 16.3. B-Tree Indexes for Ordering

`customer_tier_temporal_idx` already exists on `(reference_snapshot_id,tenant_id,customer_id,valid_from,valid_to)`. Because ORDER BY includes `version_id`, the planner may need an extra sort; in real environments consider indexing on:

```sql
CREATE INDEX customer_tier_window_order_idx
ON dq_temporal.customer_tier_history (
    reference_snapshot_id,
    tenant_id,customer_id,valid_from,version_id
)
INCLUDE (valid_to,tier);
```

`INCLUDE` can enable index-only scans when the visibility map and query shape align, at the expense of index size and write amplification. You do not necessarily create **both** indexes in production; weigh cost/benefit against workload and optimizer stats before choosing. For window queries scanning a large full snapshot, sequential scan + sort may be cheaper than an index scan.

### 16.4. Range GiST/Exclusion Constraints to Protect Curated History

PostgreSQL provides `tstzrange` and `&&` for overlap, `@>` for containment. On a curated dataset **whose bounds are already validated**, and when business rules prohibit two active intersecting intervals for the same entity, an exclusion constraint can be designed:

```sql
-- Design pattern, not executed on the intentionally
-- invalid/overlapping fixture.
-- In an authorized schema, extension btree_gist may
-- be required for scalar equality in GiST:
-- CREATE EXTENSION IF NOT EXISTS btree_gist;
--
-- ALTER TABLE curated_tier_history
-- ADD CONSTRAINT no_entity_valid_overlap
-- EXCLUDE USING gist (
--   tenant_id WITH =,
--   customer_id WITH =,
--   valid_range WITH &&
-- );
```

If the table stores multiple **system-time revisions** for the same valid-time, the constraint must scope to the active authoritative slice or include bitemporal conditions; do not block all historical corrections just because valid-time overlaps across two knowledge revisions. Gap continuity still generally requires rules/manifests; exclusion only prevents overlaps and does not guarantee zero gaps.

### 16.5. Temporal JOINs Must Not Multiply Source Rows

If E03 has 2 matches, the query:

```sql
SELECT SUM(payment_amount)
FROM events e
JOIN customer_tier_history h
  ON temporal_predicate;
```

can add E03's amount twice. This is a **conceptual anti-pattern** whose table/column names are not part of the fixture and whose predicate is undefined; do not run it directly. Correct execution requires:

1. Identifying the source logical key/source revision.
2. Computing candidate matches at the event grain.
3. Blocking/tracing events with count 0 or >1.
4. Using the tier only for events with exactly one verified match, or applying an authorized business resolution policy.
5. Reconciling total source/consumer amounts rather than using `DISTINCT` on amounts to mask fanout.

### 16.6. Partition Pruning and Skewed Data

A tenant holding 90% of versions or a customer with millions of history rows creates a hot partition/window. Physical partitioning by date/tenant can speed up scanning certain business windows, yet a temporal interval **may start in an old partition and remain effective into a new day**. Pruning solely with `valid_from BETWEEN query_date_start AND query_date_end` risks dropping an open-ended interval that began years earlier. You need range overlap predicates/indexes or an appropriate current snapshot state.

### 16.7. CTEs, Window Sort Reuse, and Query Plans

The PostgreSQL optimizer can inline CTEs in many cases; `MATERIALIZED` can reuse expensive computations or inhibit pushdown and cause temp I/O. Use `WINDOW w AS (...)` to keep partition/order semantics consistent, though it does not guarantee the planner sorts only once across all expressions. Benchmark repeated queries vs. combined flags, verify output correctness and coverage first, then inspect plan/BUFFERS.

### 16.8. Representative Benchmarks Must Include Adversarial Cases

| Scenario | Why It Is Needed |
| --- | --- |
| Millions of entities, few versions/entity | Tests overall partition/sort throughput. |
| Single entity with millions of versions | Tests hot keys, sort/window memory. |
| Nested overlapping intervals | Proves running MAX outperforms simple LAG. |
| Unbounded current versions | Tests infinity/NULL semantics and index ranges. |
| Boundary-heavy event timestamps | Catches accidental use of `<=` on half-open intervals. |
| Out-of-order and same-time events | Tests tie-breakers, event-time vs. ingest order. |
| Missing entire source partitions | Proves need for independent expected inventory. |
| CDC reference correction mid-run | Tests pinned snapshots vs. mixed versions. |
| Source replay/correction | Tests idempotent current state and auditing. |
| Rule evaluator timeout | Tests expected-vs-actual results, preventing fake PASS. |
| Concurrent readers/writers | Tests MVCC snapshots, P99, locks/temp/cache. |

A query hitting 100,000 rows/s on uniform data does not prove it can survive a hot entity, reference JOIN fanout, or correction/backfill. Record CPU, read bytes, temp spill, peak memory, p50/p95/p99 latency, and accurate numerator/denominator/as-of.

## 17. Java 17: Independently Verifying Intervals and Event Ordering

A pure Java test suite helps reproduce the logic on small datasets and cross-check against PostgreSQL. The code below uses **standard Java 17**, accesses no files or databases, and runs no production benchmarks; it models the exact **12 reference versions and 13 events** of the fixture. For real systems, data must be loaded from versioned sources, pinned snapshots, and deduplicated event identities; a small example does not replace thorough QA.

### 17.1. Self-Contained Java 17 Code with Assertions

```java
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class TemporalDqChecks {

    record Reference(
        String customer,
        String version,
        String tier,
        Instant from,
        Instant to
    ) {}

    record Event(
        String id,
        String customer,
        int sourceSequence,
        Instant eventAt,
        Instant firstArrival
    ) {}

    static final class Counts {
        int referenceRows;
        int validIntervals;
        int invalidBounds;
        int firstIntervals;
        int touching;
        int overlap;
        int gap;
        int overlappingPairs;
        int observedEvents;
        int asofExactlyOne;
        int asofAmbiguous;
        int asofNoMatch;
        int eventTimeRegression;
        int adjacentTimeTies;
        int eventTimeIncreasing;
        int firstObserved;
        int arrivalOrderInversions;
        int lateEvents;
        int onTimeEvents;
        int clockUnknown;
    }

    private static Instant t(String iso) {
        return iso == null
            ? null
            : OffsetDateTime.parse(iso).toInstant();
    }

    private static Reference r(
        String customer,String version,String tier,
        String from,String to
    ) {
        return new Reference(
            customer,version,tier,t(from),t(to)
        );
    }

    private static Event e(
        String id,String customer,int sequence,
        String eventAt,String firstArrival
    ) {
        return new Event(
            id,customer,sequence,
            t(eventAt),t(firstArrival)
        );
    }

    private static boolean valid(Reference r) {
        return r.from() != null
            && (
                r.to() == null
                || r.to().isAfter(r.from())
            );
    }

    private static Instant end(Reference r) {
        return r.to() == null
            ? Instant.MAX : r.to();
    }

    private static Instant max(
        Instant a,Instant b
    ) {
        return a == null || b.isAfter(a)
            ? b : a;
    }

    private static void check(
        boolean condition,String name
    ) {
        if (!condition) {
            throw new AssertionError(name);
        }
    }

    private static List<Reference> references() {
        return List.of(
            r("C01","V01","BRONZE",
              "2026-12-01T00:00:00+07:00",
              "2026-12-05T00:00:00+07:00"),
            r("C01","V02","SILVER",
              "2026-12-05T00:00:00+07:00",
              "2026-12-08T00:00:00+07:00"),
            r("C01","V03","GOLD",
              "2026-12-07T12:00:00+07:00",
              "2026-12-10T00:00:00+07:00"),
            r("C01","V04","PLATINUM",
              "2026-12-11T00:00:00+07:00",
              "2026-12-15T00:00:00+07:00"),
            r("C01","V05","VIP",
              "2026-12-15T00:00:00+07:00",
              null),
            r("C02","V06","NEW",
              "2026-12-01T00:00:00+07:00",
              "2026-12-04T00:00:00+07:00"),
            r("C02","V07","BAD",
              "2026-12-04T00:00:00+07:00",
              "2026-12-04T00:00:00+07:00"),
            r("C02","V08","ACTIVE",
              "2026-12-04T00:00:00+07:00",
              "2026-12-09T00:00:00+07:00"),
            r("C02","V09","LOYAL",
              "2026-12-09T00:00:00+07:00",
              null),
            r("C03","V10","BASIC",
              "2026-12-03T00:00:00+07:00",
              null),
            r("C04","V11","BAD",
              "2026-12-12T00:00:00+07:00",
              "2026-12-11T00:00:00+07:00"),
            r("C05","V12","BAD",
              null,
              "2026-12-12T00:00:00+07:00")
        );
    }

    private static List<Event> events() {
        return List.of(
            e("E01","C01",1,
              "2026-12-04T10:00:00+07:00",
              "2026-12-04T10:03:00+07:00"),
            e("E02","C01",2,
              "2026-12-05T00:00:00+07:00",
              "2026-12-05T00:02:00+07:00"),
            e("E03","C01",3,
              "2026-12-07T18:00:00+07:00",
              "2026-12-07T18:10:00+07:00"),
            e("E04","C01",4,
              "2026-12-08T00:00:00+07:00",
              "2026-12-08T00:04:00+07:00"),
            e("E05","C01",5,
              "2026-12-10T06:00:00+07:00",
              "2026-12-10T06:25:00+07:00"),
            e("E06","C01",6,
              "2026-12-11T00:00:00+07:00",
              "2026-12-11T00:01:00+07:00"),
            e("E07","C01",7,
              "2026-12-15T00:00:00+07:00",
              "2026-12-15T00:01:00+07:00"),
            e("E11","C01",8,
              "2026-12-12T12:00:00+07:00",
              "2026-12-16T10:00:00+07:00"),
            e("E12","C01",9,
              "2026-12-15T00:00:00+07:00",
              "2026-12-15T00:04:00+07:00"),
            e("E08","C02",1,
              "2026-12-04T00:00:00+07:00",
              "2026-12-04T00:05:00+07:00"),
            e("E13","C02",2,
              "2026-12-04T00:00:00+07:00",
              "2026-12-04T00:06:00+07:00"),
            e("E09","C02",3,
              "2026-12-09T00:00:00+07:00",
              "2026-12-09T00:02:00+07:00"),
            e("E10","C03",1,
              "2026-12-06T06:00:00+07:00",
              "2026-12-06T06:08:00+07:00")
        );
    }

    public static Counts evaluate(
        List<Reference> references,
        List<Event> events
    ) {
        Counts s = new Counts();
        Map<String,List<Reference>> history =
            new HashMap<>();
        Map<String,List<Event>> eventGroups =
            new HashMap<>();

        for (Reference r : references) {
            s.referenceRows++;
            if (!valid(r)) {
                s.invalidBounds++;
                continue;
            }
            s.validIntervals++;
            history.computeIfAbsent(
                r.customer(),ignored -> new ArrayList<>()
            ).add(r);
        }

        for (List<Reference> group : history.values()) {
            group.sort(
                Comparator.comparing(Reference::from)
                    .thenComparing(Reference::version)
            );
            Instant priorMaxEnd = null;

            for (Reference r : group) {
                if (priorMaxEnd == null) {
                    s.firstIntervals++;
                } else if (r.from().isBefore(priorMaxEnd)) {
                    s.overlap++;
                } else if (r.from().equals(priorMaxEnd)) {
                    s.touching++;
                } else {
                    s.gap++;
                }
                priorMaxEnd = max(priorMaxEnd,end(r));
            }

            // Count ALL overlap pairs; distinct from
            // one flag per row with prior coverage.
            for (int i=0; i<group.size(); i++) {
                for (int j=i+1; j<group.size(); j++) {
                    Reference a=group.get(i);
                    Reference b=group.get(j);
                    if (a.from().isBefore(end(b))
                        && b.from().isBefore(end(a))) {
                        s.overlappingPairs++;
                    }
                }
            }
        }

        for (Event e : events) {
            s.observedEvents++;
            eventGroups.computeIfAbsent(
                e.customer(),ignored -> new ArrayList<>()
            ).add(e);

            int matches=0;
            for (Reference r : history.getOrDefault(
                    e.customer(),List.of())) {
                if (!e.eventAt().isBefore(r.from())
                    && e.eventAt().isBefore(end(r))) {
                    matches++;
                }
            }
            if (matches==0) s.asofNoMatch++;
            else if (matches==1) s.asofExactlyOne++;
            else s.asofAmbiguous++;

            Duration lag=Duration.between(
                e.eventAt(),e.firstArrival()
            );
            if (lag.isNegative()) s.clockUnknown++;
            else if (lag.compareTo(
                    Duration.ofMinutes(15))>0) {
                s.lateEvents++;
            } else {
                s.onTimeEvents++;
            }
        }

        for (List<Event> group : eventGroups.values()) {
            group.sort(
                Comparator.comparingInt(Event::sourceSequence)
                    .thenComparing(Event::id)
            );
            Event previous = null;
            for (Event current : group) {
                if (previous == null) {
                    s.firstObserved++;
                } else if (current.eventAt().isBefore(
                        previous.eventAt())) {
                    s.eventTimeRegression++;
                } else if (current.eventAt().equals(
                        previous.eventAt())) {
                    s.adjacentTimeTies++;
                } else {
                    s.eventTimeIncreasing++;
                }
                previous=current;
            }

            group.sort(
                Comparator.comparing(Event::firstArrival)
                    .thenComparing(Event::id)
            );
            previous=null;
            for (Event current : group) {
                if (previous!=null
                    && current.sourceSequence()
                       <previous.sourceSequence()) {
                    s.arrivalOrderInversions++;
                }
                previous=current;
            }
        }
        return s;
    }

    public static void main(String[] args) {
        Counts s=evaluate(references(),events());
        check(s.referenceRows==12,"reference rows");
        check(s.validIntervals==9,"valid intervals");
        check(s.invalidBounds==3,"invalid bounds");
        check(s.firstIntervals==3,"first interval groups");
        check(s.touching==4,"touching boundaries");
        check(s.overlap==1,"overlap rows");
        check(s.gap==1,"internal gaps");
        check(s.overlappingPairs==1,"overlap pairs");

        check(s.observedEvents==13,"observed events");
        check(s.asofExactlyOne==11,"exact as-of matches");
        check(s.asofAmbiguous==1,"ambiguous as-of");
        check(s.asofNoMatch==1,"unmatched as-of");
        check(s.firstObserved==3,"first per source aggregate");
        check(s.eventTimeRegression==1,"time regression");
        check(s.adjacentTimeTies==1,"adjacent time tie");
        check(s.eventTimeIncreasing==8,"time increases");
        check(s.arrivalOrderInversions==1,"arrival inversion");
        check(s.lateEvents==2,"late events");
        check(s.onTimeEvents==11,"on-time events");
        check(s.clockUnknown==0,"clock integrity");

        System.out.println(
            "reference=12, valid=9, invalid=3"
            + ", overlap=1, gap=1, touching=4"
        );
        System.out.println(
            "events=13, asofMatched=11, asofAmbiguous=1"
            + ", asofNoMatch=1, regression=1"
            + ", tie=1, arrivalInversion=1, late=2"
        );
    }
}
```

### 17.2. Expected Java Output and Limitations

```text
reference=12, valid=9, invalid=3, overlap=1, gap=1, touching=4
events=13, asofMatched=11, asofAmbiguous=1,
asofNoMatch=1, regression=1, tie=1,
arrivalInversion=1, late=2
```

**The program was not executed in this lesson**, so this is the **expected output from the fixture and assertions**, not an execution log. The code uses `Instant` for bounds and `Instant.MAX` as an open-ended sentinel in this **training check suite**; production requires an explicit interval type and retention/horizon policy rather than storing a sentinel as a real business timestamp.

### 17.3. What the Demo Checked vs. What Production Still Needs

| Covered in Code | Not Yet in Demo |
| --- | --- |
| 3 invalid bounds, 9 eligible. | Source reference snapshot signature/approval. |
| Running max for overlap/gap including nested. | Bitemporal corrections/current revision CAS. |
| Pair enumeration for small n. | Scalable interval index instead of `O(n²)` pair enumeration. |
| As-of match count 0/1/2+. | Expected reference/keyspace readiness/consumer exposure. |
| Event-time order by `sourceSequence`. | Real per-source epoch/sequence reset/CDC semantics. |
| Arrival inversion by firstArrival. | Raw delivery retry ledger and watermark/queue semantics. |
| Timeliness with negative duration flag. | Clock-skew source proof, business calendar/SLA. |
| Assertions on the fixture. | SQL result/evidence ledger comparability and QA coverage. |

### 17.4. Additional Counterexamples to Expand Testing

1. Add an interval completely contained within V01; **LAG end** may report a false gap on the following interval, while **running MAX** must still classify it correctly.
2. Add two intervals with the same `valid_from`; the tie-breaker is deterministic, yet the overlap is still detected.
3. Add an event at the exact `valid_to`: the previous interval does not match; the next interval matches if it starts at that boundary.
4. Add an event with the same timestamp as the previous event and a new sequence: non-decreasing PASSes, while a strict-increasing rule FAILs if the contract changes.
5. Add source revision n+1 with a corrected event-time: current metrics must recalculate; the old audit stays intact.
6. Add an arrival before event-time: must emit a clock integrity warning rather than treating negative lag as success.
7. Add a zero-record expected partition: must not drop the expected denominator.
8. Set the reference snapshot to unverified: must not preserve old trusted NO_MATCH/AMBIGUOUS verdicts without pinning knowledge state.
9. A source sequence gap at the leading/trailing end must surface when a verified expected manifest exists, even though LAG does not detect it.
10. Inject a worker timeout: the expected check keeps state MISSING_RESULT, rather than turning into PASS just because a SQL view can compute the predicate itself.

## 18. Runbook for Checking Validity Intervals and Handling Out-of-Order Events

### 18.1. Phase A — Define the Contract and Source of Truth

1. Identify the `tenant/source/entity key` for references and events; never compare rows across distinct namespaces.
2. Lock down the `[valid_from,valid_to)` contract or alternative convention; define NULL end and required start rules.
3. Determine the business expected coverage horizon and entity creation/end-of-life history.
4. Select the source reference snapshot/version, CDC watermark, source revision, and knowledge as-of.
5. Determine whether sequences are assigned per entity, producer partition, or log epoch; check if resets/gaps can be valid.
6. Verify whether event-time monotonicity is strict increasing or non-decreasing, and whether business exceptions exist.
7. Define the first-arrival/timeliness threshold and business calendar/timezone.
8. Lock down the expected source partition/key inventory, expected rule instances, and required consumer scope.

**Output:** a rule set defining PASS/FAIL/U/N/A/MISSING and exact denominators, not just a single LAG query.

### 18.2. Phase B — Normalize and Quarantine Input Data

1. Preserve raw deliveries and source correction history; determine authoritative logical revisions.
2. Detect payload variants for the same key+revision and quarantine conflicts before deduplication.
3. Validate ISO timestamp parsing, timezone offsets, clock skew, and required fields.
4. Classify `MISSING_START`, `REVERSED_INTERVAL`, and `EMPTY_INTERVAL` on the reference data.
5. Feed only eligible intervals into window adjacency/coverage checks.
6. Never delete raw invalid rows when building a materialized snapshot; store traces/evidence refs separately.
7. If source/reference readiness lacks sufficient evidence, hold at INSUFFICIENT_DATA instead of emitting false FAILs.

**Output:** auditable versioned canonical inputs and an owned list of invalid rows.

### 18.3. Phase C — Check Intervals

1. `PARTITION BY tenant,entity,snapshot` and `ORDER BY valid_from,version_id`.
2. Use `LAG/LEAD` to explain adjacent pairs; assign labels FIRST/TOUCHING/OVERLAP/GAP.
3. Use **running MAX end** with frame `ROWS ... 1 PRECEDING` to guard against nested intervals.
4. When all overlapping pairs are needed, run a bounded self-join/range overlap enumeration; do not equate pair count with flagged row count.
5. Build coverage islands via cumulative SUM of new-island markers.
6. Use LEAD over islands to find internal gaps, then compare against the business horizon for leading/trailing gaps.
7. Test start/end boundary events using test cases at the **exact** boundaries.
8. Record the source reference snapshot, rule definition, cutoff, and calculation evidence.

**Output:** a reference temporal consistency report capable of explaining every offending version and interval.

### 18.4. Phase D — Check Events and As-of Joins

1. Sort by **source sequence** to verify event-time monotonicity, ties, and internal sequence gaps.
2. Sort by **first arrival** to measure out-of-order transport; do not call it a business FAIL without a contract.
3. Compute first-arrival lateness and clock integrity; preserve original event-time/revision.
4. As-of JOIN events to pinned eligible references via `event_at >= valid_from AND event_at < valid_to`.
5. Group back to **one row per logical event**, counting match cardinalities 0, 1, >1.
6. Emit a trusted tier only when match count=1 and the reference is verified.
7. Verify expected event manifests/sequence ranges; do not rely solely on `COUNT(observed)=COUNT(expected)`.
8. Reconcile required downstream consumer generations, especially if metrics drive revenue or state.

**Output:** each event with separated source-time, timeliness, sequence, reference matches, and outcome evidence.

### 18.5. Phase E — Route Remediation

| Symptom | Appropriate Owner | Remediation Path |
| --- | --- | --- |
| Invalid bounds | Reference/producer owner. | Verify valid dates, issue corrected source revision, quarantine curated writes. |
| Verified overlap | Reference steward/business owner. | Determine true effective span; avoid auto-picking lexical MAX tier. |
| Verified internal gap | Reference/source owner. | Backfill/fix coverage per source of truth, re-evaluate affected events. |
| Reference U due to unsealed snapshot | Registry/CDC owner. | Seal keyspace/version/as-of, set recheck trigger. |
| Verified event-time regression | Producer owner/business analyst. | Inspect producer sequence, clock, event correction, and contract. |
| Arrival inversion | Ingest/stream team. | Ensure reorder buffer/idempotent state, measure backpressure. |
| Late arrival | Producer/ingest owner. | Check source SLA, expected window, retries; preserve historical breach. |
| Missing source sequence tail | Producer/scheduler owner. | Verify manifest/epoch/cutoff, request replay if confirmed. |
| Missing rule result | DQ platform owner. | Retry with exact version, reconcile expected-vs-actual checks. |
| Stale consumer generation | Data product/consumer owner. | Rebuild/reconcile/applied checkpoint. |

Do not assign source-truth fixes to dashboard owners merely because they surfaced a FAIL. Changes with business impact require approval, source revisions, and auditing. Remediation completed at the source does not automatically mean end-to-end resolved.

### 18.6. Phase F — Revalidation, Closure, and Prevention

1. Pin the corrected source/reference revision and business/knowledge as-of.
2. Rerun bounds/overlap/gap/island/as-of checks and verify expected populations.
3. Rerun event sequence/timeliness; note that fixing `event_at` can change both.
4. Inspect the rule execution ledger P/F/U/N/A/M and evidence signatures.
5. Verify consumer applied versions, set equality, and accurate derived outputs.
6. Retain old failure outcomes, original deadline/SLA breaches, and new metric revisions.
7. Close incidents only when source/measurement/consumer gates pass; waivers need scope, approver, expiry, and residual risk if required.
8. Feed RCA back into reference contract checks, producer CI tests, and monitoring.

**Output:** issues are closed because new evidence proves resolution, not because a query returns 0 rows after deleting bad source data.

### 18.7. Sample Operational Report

```yaml
temporal_dq_report:
  service: "DATA_QUALITY"
  source: "ORDERS_A"
  tenant: "T1"
  reference_snapshot: "REF-TIERS-S1"
  reference_sealed: true
  reference_verified: true
  report_cutoff: "2026-12-16T12:00:00+07:00"
  interval_policy: "[from,to), null end = unbounded"
  sequence_policy: "per customer, event_at nondecreasing"
  reference_versions:
    total: 12
    invalid_bounds: 3
    eligible: 9
    touching_relations: 4
    overlap_rows: 1
    internal_gap_rows: 1
  observed_events:
    count: 13
    unique_asof_matches: 11
    ambiguous_asof: 1
    no_asof_match: 1
    source_time_regressions: 1
    adjacent_time_ties: 1
    arrival_inversions: 1
    late_over_15_minutes: 2
  expected_event_source_coverage: "NOT_ESTABLISHED"
  runtime_result_coverage: "NOT_ESTABLISHED"
  evidence_ref: "restricted-temporal-demo-run1"
  audit_revision: 1
```

The numbers are **synthetic fixture outputs**, not a production incident. Expected source event coverage and runtime result coverage remain `NOT_ESTABLISHED` because this lesson lacks verified actual producer manifests/worker receipts. Do not replace those fields with `100%` merely because all 13 observed events were queried directly.

## 19. Anti-Patterns and Counterexamples to Test in SQL

### 19.1. Incorrect Patterns and Consequences

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| `event_at BETWEEN valid_from AND valid_to` | `BETWEEN` is inclusive on both ends, causing double matches at touching boundaries. | Use `>= valid_from AND < valid_to`. |
| `event_at <= valid_to` | Extends a version into the instant where it has already expired. | Half-open policy and boundary tests. |
| Only `LAG(valid_to)` for nested intervals. | Compares only against the short preceding interval, missing an enclosing longer one. | Running MAX prior end. |
| Only `MIN(start),MAX(end)` to conclude continuity. | Misses internal gaps. | Coverage islands + LEAD/horizon. |
| Feeding zero-length intervals into LAG. | Creates false adjacency and wrong denominators. | Separate invalid bounds first. |
| Always treating `valid_to IS NULL` as missing data. | It may be a valid open-ended interval. | Follow the reference contract and null policy. |
| Defaulting NULL to infinity for every source. | Some sources use NULL to mean unknown end date. | Source-specific rule/applicability version. |
| `PARTITION BY customer_id` without tenant/source. | Mixes histories from different namespaces, creating false overlaps. | Composite business key. |
| `ORDER BY event_at` to check event-time by source sequence. | Sorting by the very variable under test hides regressions. | `ORDER BY source_sequence`, stable `event_id`. |
| `ORDER BY ingested_at` and treating it as business order. | At-least-once/reordering skews it. | Separate arrival order vs. source order. |
| `ROW_NUMBER ORDER BY timestamp` without tie-break. | Non-deterministic results for simultaneous timestamps. | Stable source sequence/event ID. |
| Treating equal timestamps as duplicate records. | Multiple valid events can share the same time. | Stable event/business identity. |
| Using `LAST_VALUE` default frame for partition end. | Usually returns the current/peer frame, not the true end. | Explicit `UNBOUNDED FOLLOWING`. |
| Using `ROWS`/`RANGE` interchangeably without thought. | Peer semantics change cumulative totals. | Define metric per row vs. per timestamp. |
| Summing amounts directly after an as-of JOIN. | Overlaps multiply source events and amounts. | Match cardinality 0/1/>1 per event. |
| `MAX(tier)` to pick when >1 match. | Picks a lexical value with no business authority. | Block/resolve via reference owner. |
| `COUNT(joined)==COUNT(source)` so every event is right. | 2 matches + 0 matches cancel out. | Per-event cardinality, anti-joins. |
| Calling missing reference `NOT_APPLICABLE`. | Missing data/CDC lag is not a valid exclusion. | U/readiness evidence or confirmed FAIL per contract. |
| Contiguous observed sequence COUNT means complete source. | Misses trailing/whole-partition missing data. | Verified expected manifest/epoch. |
| Rule worker times out yet dashboard shows `COUNT(FAIL)=0`. | Expected checks lost their results. | Expected→actual receipts/result coverage. |
| Taking `ABS(first_ingest-event_at)`. | Turns clock skew into positive lag, hiding bad source clocks. | Separate clock integrity U/failure. |
| Overwriting event-time after backfill. | Erases historical timeliness SLA breaches. | Original first arrival + revision ledger. |
| Using current tier for historical events. | Breaks accuracy/consistency when SCD changes. | Pinned valid-time as-of, knowledge as-of. |
| Overwriting source reference corrections. | Prevents reproducing prior reports. | System-time/history/evidence revisions. |
| Enumerating every millisecond to find gaps. | Unbounded volume and misses gaps finer than granularity. | Window/range boundary algebra. |
| Self-joining all pairs on millions of versions/entity. | `O(n²)` fanout and disk spill. | Running MAX, range indexes, bounded drill-down. |
| Claiming one SELECT always means one disk scan. | Sorts/windows/CTEs/joins can read and spill heavily. | Actual EXPLAIN/BUFFERS. |
| Disabling DQ gates to boost throughput. | Fast execution but loses source/measurement coverage. | Correctness oracle before performance. |
| Storing only PASS rate, dropping numerator/denominator. | Impossible to audit U/N/A/M and scope. | Versioned metric/evidence manifests. |

### 19.2. Counterexample A: Nested Intervals

```text
same entity:
A [01,10)
B [02,03)
C [05,06)

for C:
LAG(B.end) = 03 -> would report gap
prior_running_MAX_end = 10 -> correctly report overlap
```

If unit tests only use non-nested intervals, both LAG and running MAX can return identical results, hiding the design flaw. Add nested cases to the regression suite from the start.

### 19.3. Counterexample B: Touching Is Not Overlap

```text
V01 [Dec01,Dec05)
V02 [Dec05,Dec08)
Event at Dec05 00:00

correct:
  V01 not applicable
  V02 applicable
```

Using `BETWEEN` or `<= valid_to` multiplies the event into two candidate matches. Testing at the exact boundary is far more valuable than testing only mid-day events.

### 19.4. Counterexample C: False Balanced Output Total

One event matches two versions, and one event matches none. The total matches across the two events still equals 2, yet **0 events have an exactly-one match** in that pair. Checking `SUM(match_count)=COUNT(events)` alone is insufficient; you need `COUNT(*) FILTER (WHERE match_count=1)` and counts of 0/>1.

### 19.5. Counterexample D: Valid Late Delivery, Invalid Source Ordering

A seq8 event arriving after seq9 is an arrival inversion. However, event-time regression only means FAIL if the producer contract mandates non-decreasing times. In the fixture both signals occur on E11, yet they are **not synonymous**; in streaming systems you can have valid reordering with no timestamp regression, or a timestamp regression from a source correction even when delivery is in order.

### 19.6. Counterexample E: Missing Source Data, Rule Passes on Received-Only

A producer expects 1,000 events and sends only 700. A SQL check on the 700 events returns `COUNT(FAIL)=0` for intervals/sorting. You cannot call source quality 100%: 300 events have no data to check; source completeness requires a verified manifest and mandatory-check coverage requires an actual decision ledger.

### 19.7. Counterexample F: Timezone and DST

Two local strings `2026-11-01 01:30` in a region with DST fallback can represent **two different instants**. Storing only local timestamps without offset/timezone can break sorting/gaps/durations. Store `timestamptz` or instant + source timezone/offset version, and parse ambiguous local times per policy. The fixture uses `+07:00` (Vietnam), which has no DST in the illustrative period, but rules must generalize safely across global sources.

### 19.8. Counterexample G: Unknown End vs. Open-Ended Have Different Meanings

Two sources both use `valid_to IS NULL`; source A defines it as "effective indefinitely", while source B defines it as "end date not yet known because CDC is incomplete". Do not apply a single `COALESCE(...,'infinity')` to both without a rule version/readiness check. For B, overlap/gap/as-of lack sufficient evidence and require U or a hold per contract.

### 19.9. Separating Authorized Remediation from Fixing to Make It PASS

When V02/V03 overlap occurs, the wrong approach is changing V03's `valid_from` arbitrarily to eliminate the overlap and flipping the dashboard to PASS. The right approach: the owner confirms the effective date from an authoritative source, records a correction revision, revalidates all affected events, and preserves outcome history and consumer outputs; if source truth is unclear, keep U/escalation. **Never alter data merely to reduce the FAIL count.**

## 20. Practice Exercises with Answers

### Exercise 1 — Boundary of a Half-Open Interval

V01 `[01/12 00:00,05/12 00:00)`, V02 `[05/12 00:00,08/12 00:00)`. An event occurs at exactly `05/12 00:00`.

**Answer:** the event **does not match V01**, **matches V02**, because the lower bound is inclusive and the upper bound is exclusive. Predicate:

```sql
event_at >= valid_from
AND (
    valid_to IS NULL
    OR event_at < valid_to
)
```

Do not use `BETWEEN` if you want half-open semantics. Testing at the exact boundary is mandatory for as-of logic.

### Exercise 2 — Classifying Invalid Interval Bounds

Across 12 reference versions, V07 has from=to; V11 has to<from; V12 is missing from; the remaining versions have from<to or valid open ends.

**Answer:** total=12, `EMPTY_INTERVAL=1`, `REVERSED_INTERVAL=1`, `MISSING_START=1`, eligible=9. Bounds validity share = `9/12=75%`. When the source contract treats NULL end as open-ended, V05/V09/V10 count as eligible; if NULL end means unknown, the policy must change rather than reusing the same denominator/outcome.

### Exercise 3 — Counting Adjacency Correctly

C01 has 5 eligible versions; C02 has 3 eligible; C03 has 1 eligible. There is one overlap and one internal gap.

**Answer:** total adjacent comparisons = `(5−1)+(3−1)+(1−1)=6`. Of those, `4 TOUCHING,1 OVERLAP,1 GAP`. There are 3 FIRST rows, totaling 9 labels. The 3 invalid bounds are **excluded** from window adjacency yet still appear in the bounds quality report.

### Exercise 4 — When LAG Reports a False Gap

Intervals: A `[01,10)`, B `[02,03)`, C `[05,06)` for the same entity, ordered by start.

**Answer:** C comparing `LAG(B.end)=03` thinks `05>03` → GAP. However, prior running MAX end is 10 from A → C is **OVERLAP**, not GAP. Use:

```sql
MAX(end_time) OVER (
    PARTITION BY entity_id
    ORDER BY start_time,version_id
    ROWS BETWEEN UNBOUNDED PRECEDING
         AND 1 PRECEDING
) AS prior_max_end
```

If intervals are open-ended, substitute end with sentinel `infinity` **per the source contract**.

### Exercise 5 — Why Must the Frame Exclude the Current Row?

A learner writes running MAX with `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` and compares `start < running_max_end` to find overlaps.

**Answer:** the current interval has `end>start`, so it **forces the overlap condition to true against itself**, even when there is no preceding interval. The frame must end at `1 PRECEDING`. When no prior row exists, MAX returns NULL and classifies FIRST_INTERVAL.

### Exercise 6 — How Many Hours Is C01's Gap?

V03 GOLD ends `10/12 00:00`, and V04 PLATINUM starts `11/12 00:00`.

**Answer:** the internal gap is `[10/12 00:00,11/12 00:00)`, duration **24 hours**. Event E05 at `10/12 06:00` falls inside the gap, yielding as-of no match in the verified snapshot. Do not arbitrarily pick V03 or V04 to make the report PASS.

### Exercise 7 — How Many Coverage Islands Are There?

C01 has V01/V02/V03 touching/overlapping into `[01/12,10/12)`; V04/V05 touch into `[11/12,∞)`.

**Answer:** **2 islands**, **1 internal gap**; the first island has 3 interval rows, the second has 2. Even though the first island is continuous coverage, there is still **an overlap between V02/V03**. "Continuous coverage" differs from "exactly one tier at every instant".

### Exercise 8 — Can a Leading Gap Be Concluded Immediately?

C03 only has V10 starting on 03/12, with no version before that date.

**Answer:** **cannot conclude** missing coverage on 01–02/12 without a business horizon/creation truth for C03. If the business owner requires coverage from 01/12 and the snapshot is verified, the leading gap is 48 hours. If C03 was created on 03/12, nothing is missing beforehand. Distinguish `INSUFFICIENT_DATA` from confirmed FAIL.

### Exercise 9 — As-of Match Count per Event

In the verified snapshot, E03 falls in the overlap and E05 falls in the gap; the remaining 11 events resolve to one tier.

**Answer:** 13 events: `matched_exactly_once=11,ambiguous=1,no_match=1`. Unique match share over observed scope = `11/13≈84.62%`. This is not completeness of expected source events because no expected event manifest exists yet.

### Exercise 10 — Why Is Total JOIN Rows Equal to Source Rows a Trap?

13 observed events: E03 has two matches, E05 has 0 matches.

**Answer:** actual candidate match pairs = `11×1+1×2+1×0=13`, equal to the event count **yet wrong** if used to conclude every event has one match. A LEFT JOIN returns **14 output rows** because of the extra NULL-side row for E05: `11+2+1=14`. Group by event ID and count `COUNT(ref.version_id)` before deciding.

### Exercise 11 — Exact Adjacency on 08/12

C01's E04 occurs at `08/12 00:00`. V02 SILVER ends at exactly 08/12; V03 GOLD starts at 07/12 12:00 and ends on 10/12.

**Answer:** E04 only gets **V03 GOLD**. V02 does not match its upper boundary; V03 is still effective. Only E03 at 07/12 18:00 gets two matches. This tests the `event_at < valid_to` predicate accurately.

### Exercise 12 — Sequence Monotonicity: Regression or Tie?

C01 source seq7 has event-time 15/12 00:00, seq8 event-time 12/12 12:00, seq9 event-time 15/12 00:00. C02 seq1 and seq2 share the same event-time.

**Answer:** C01 seq8 is **one regression** with a drop of **2 days 12 hours**; seq9 after seq8 increases normally. C02 seq2 is **one TIE_ALLOWED** under the non-decreasing contract. Total across 10 non-first pairs: 1 regression, 1 tie, 8 increasing.

### Exercise 13 — Arrival Inversion Differs from Event-Time Regression

C01 E12 source seq9 has first ingest `15/12 00:04`; E11 seq8 has first ingest `16/12 10:00`.

**Answer:** E11 arrived after an event with a higher sequence, so **arrival-order inversion=1**. This is a transport ordering observation; whether it is a FAIL depends on the broker/producer contract. E11's `EVENT_TIME_REGRESSION` is a **separate** check detected using `ORDER BY source_sequence`.

### Exercise 14 — Timeliness and Clock Integrity

E05 event `10/12 06:00`, first ingest `06:25`. E11 event `12/12 12:00`, first ingest `16/12 10:00`. All other events have lag≤10 minutes.

**Answer:** E05 is 25 minutes late and E11 is **94 hours** late; total **2 LATE/13 arrived**, remaining **11 ON_TIME**, 0 clock UNKNOWN. ON_TIME share among arrived `11/13≈84.62%`. If `first_ingest<event_at` occurs, investigate the source clock rather than assigning PASS just because lag is negative.

### Exercise 15 — Are Two Groups with the Same Timestamp Duplicates?

C01 E07/E12 share `event_at` and C02 E08/E13 share `event_at`, but have different IDs/source sequences.

**Answer:** there are **2 same-time groups**. Along source sequence, only E13 is an **adjacent time tie**; E07/E12 are non-adjacent because E11 sits in between. Timestamp equality is insufficient to confirm a duplicate business event; a business event key/payload/effect policy is needed.

### Exercise 16 — What Does a Producer Manifest Detect That LAG Misses?

C01 observed source seq1..9 have no gap; suppose a verified producer manifest after cutoff requires seq1..10.

**Answer:** `LAG` sees no internal gap, yet the manifest-driven check spots **seq10 missing**. If the manifest is unverified, record U/provisional and have the owner check the source; do not fabricate a confirmed missing defect. To check exact keys, LEFT JOIN expected sequence IDs with observed rows, as a count difference alone does not prove set equality.

### Exercise 17 — Does a Missing Worker Result Mean the Data FAILed?

In a supplementary test, 13 observed events ×2 rules =26 expected rule instances. 25 receipts were recorded, while SEQ_MONOTONIC/E11 is missing.

**Answer:** execution coverage is `25/26≈96.15%` receipts, `1 MISSING_RESULT`. Do not automatically classify the missing E11 worker check as a production FAIL even if an independent SQL checker can spot the regression. You must recover/retry the exact source/rule versions and verify an actual trusted outcome; a bare receipt does not prove PASS.

### Exercise 18 — Bitemporal Correction Changes the Verdict

On 17/12, the source owner confirms V03 actually started on 08/12 rather than 07/12 12:00. E03 at 07/12 18:00 previously matched V02+V03.

**Answer:** at knowledge as-of 16/12, E03 is **AMBIGUOUS**; after the approved correction moving V03 start to 08/12, E03 matches only V02 → **MATCHED**. You must record the reference/source revision, system-time knowledge interval, metric result revision, and consumer revalidation. Do not overwrite history to erase the old FAIL report. E05's gap still remains.

### Exercise 19 — SQL Performance and Correctness

Approach A using `LAG(valid_to)` runs fast in 120 ms, while Approach B using running MAX prior end takes 160 ms on a dataset with nested intervals; A reports 0 overlaps, while B reports 20 verified overlaps.

**Answer:** A is **incorrect**, so being faster cannot be called an improvement. You must choose B or another correct algorithm/index, then benchmark on the same scope/source snapshot. Inspect `EXPLAIN ANALYZE BUFFERS`, CPU/sort/temp spill, and test skew; never swap a correct algorithm for a broken LAG just to save 40 ms.

### Exercise 20 — Designing End-to-End Temporal Checks for DATA_QUALITY

A platform has multiple tenants, SCD2 reference history, Kafka/CDC source events, corrections, replays, batch/stream processing, and financial consumers. Design an auditable temporal check suite.

**Suggested answer in implementation order:**

1. **Grain/contract:** define tenant, entity, source key, producer sequence/epoch, source revision, event-time, and business valid-time.
2. **Range semantics:** `[from,to)` intervals, NULL/infinity policy, timezone, required start, and horizon per entity lifecycle.
3. **Expected inventories:** producer manifests, reference snapshot seal/readiness, and expected rule instances separated from observed rows.
4. **Landing:** preserve raw deliveries, source version conflicts, and invalid interval rows; never delete evidence.
5. **Canonical:** select authoritative revisions, deduplicate retries by stable key, and maintain idempotent business effects.
6. **Bounds:** detect missing/reversed/empty bounds with exact reference version denominators and reason codes.
7. **Window checks:** LAG/LEAD to explain adjacency; running MAX to handle nested overlaps; islands/horizon for gaps.
8. **As-of:** pinned reference snapshot and event-time half-open join, candidate cardinality 0/1/>1 per logical event.
9. **Sequence:** LAG `event_at` by producer order, reporting regressions/ties/gaps per business contract; measure arrival order independently.
10. **Timeliness:** first ingest vs. event/due time, clock integrity, historical late SLA.
11. **Measurement health:** expected vs. actual trusted DQ decisions, keeping P/F/U/verified N/A/MISSING/STALE separate.
12. **Metrics:** numerator/denominator/grain/as-of/source/rule/ref versions, evidence refs, source coverage, and confidence.
13. **Performance:** B-tree/temporal GiST indexes, interval-aware partition pruning, EXPLAIN/BUFFERS, hot keys, and spilled windows.
14. **Remediation:** source/reference owner approval, correction version, metric/reprocessing re-evaluation, and consumer applied evidence.
15. **Governance:** append-only history, bitemporal knowledge-as-of, time-bound waivers, RCA, and rollback on regression.
16. **Regression tests:** exact boundaries, nested intervals, open-ended, missing source, source sequence reset, arrival inversion, clock skew, worker timeout, and bitemporal correction.

**Practice takeaway:** Window functions detect **temporal relationships across records** very effectively, yet sound DATA_QUALITY checks also require **interval definitions, authoritative ordering, expected inventories, sources of truth, and versioned evidence**. Only then are PASS/FAIL/U/N/A/M outcomes meaningful and reconcilable.

## 21. Verification Checklist and Closing Principles

### 21.1. Scope and Contract

- [ ] Clearly defined business grain `tenant/source/entity/event/version`.
- [ ] Reference snapshot has exact name/id, sealed/verified status, source as-of, and evidence.
- [ ] Source event stream has clear namespace/producer epoch/sequence policy.
- [ ] `valid-time` used per business occurrence, not confused with `system-time`.
- [ ] Validity intervals follow `[from,to)` or another convention **documented as a contract**.
- [ ] Behavior of `valid_to NULL` verified by business owner, never defaulted unconditionally to infinity.
- [ ] Required coverage horizon backed by entity lifecycle/activation/deactivation proof.
- [ ] Event-time monotonicity defined as strict or non-decreasing per the source contract.
- [ ] Timestamp parsing, timezones/offsets, and clock integrity have explicit verification policies.
- [ ] Expected source windows/sequence ranges come from a source independent of observed events.
- [ ] Expected DQ rule instances/mandatory rules and actual result ledger are separated.
- [ ] Source completeness or data accuracy is never declared without expected/truth baselines.

### 21.2. SQL for Checking Validity Intervals

- [ ] Check `valid_from IS NULL` and empty/reversed end bounds before applying window functions.
- [ ] Report both invalid rows and eligible rows; never filter out invalid rows without counting them.
- [ ] `PARTITION BY` includes tenant/entity/reference snapshot without mixing namespaces.
- [ ] `ORDER BY valid_from,stable_version_id` has a consistent tie-breaker.
- [ ] `LAG`/`LEAD` used to explain adjacent pairs with proper semantics.
- [ ] Nested intervals checked via **running MAX prior end**.
- [ ] Running MAX frame ends at **1 PRECEDING**, excluding the current row.
- [ ] Open-ended intervals represented per contract with an appropriate sentinel/range.
- [ ] Distinguish `FIRST_INTERVAL`, `TOUCHING`, `OVERLAP`, and `GAP`.
- [ ] Boundary touching is not flagged as overlap under `[)`.
- [ ] Internal gaps enumerated via coverage islands/LEAD rather than expanding the full time axis.
- [ ] Leading/trailing gaps evaluated against an independent business horizon.
- [ ] Overlapping pair counts and flagged interval row counts have distinct metric names.
- [ ] When using range GiST/exclusion, apply only to the versioned curated authoritative slice.

### 21.3. SQL for Checking Events and Temporal JOINs

- [ ] As-of JOIN uses `event_at >= valid_from AND event_at < valid_to`.
- [ ] Do not use inclusive `BETWEEN` when the data contract is half-open.
- [ ] Join only against eligible reference intervals from a snapshot with provenance.
- [ ] Group back to **one row per logical event** after JOIN, counting matches 0/1/>1.
- [ ] Emit a trusted reference value only when there is exactly one match and sufficient evidence.
- [ ] Do not mask multiple matches using `MAX(tier)` or `DISTINCT(amount)`.
- [ ] Test at exact `valid_from`, `valid_to`, and open-ended boundaries.
- [ ] `LAG(event_at)` orders by **source_sequence**, not `event_at`, when measuring source regressions.
- [ ] Equal event-times along sequence are classified per the non-decreasing/strict contract.
- [ ] `ROW_NUMBER` has a stable tie-breaker; never substitute `ctid` for business identity.
- [ ] `ROWS`/`RANGE` and `LAST_VALUE` frames match their intended purpose.
- [ ] Arrival-order inversions are measured by first ingestion time and not automatically marked data FAIL.
- [ ] Timeliness uses first arrival and threshold, never replacing it with the last retry.
- [ ] Negative durations/clock skew are isolated or marked U rather than taking ABS to look clean.
- [ ] Internal sequence gaps are distinguished from missing first/trailing entries; manifests verify source completeness.

### 21.4. Statuses, Bad Data, and Measurement Monitoring

- [ ] P/F/U/verified N/A are quality outcomes; MISSING/STALE are collection/execution states.
- [ ] Not-ready references go to U/recheck rather than treating NO_MATCH=FAIL without proof.
- [ ] Missing source partitions do not disappear from the expected source denominator.
- [ ] Expected rule instances are LEFT JOINed with trusted actual decisions.
- [ ] Rule/source/reference versions, `evaluated_at`, and evidence hash/provenance are recorded.
- [ ] Dashboards display numerator/denominator/grain/cutoff, not just percentages.
- [ ] Distinct bad logical events are kept separate from rule FAIL instance counts and alert counts.
- [ ] False positive/negative reviews exist when validating reference/sequence business truth.
- [ ] Owners/reference stewards/producers/evaluators/consumers are routed clear responsibilities.
- [ ] Remediation includes source revision, reviewer, old/new metric snapshots, and revalidation.
- [ ] Bitemporal history preserves knowledge as-of for past reports.
- [ ] Historical late SLA breaches are not erased after backfills.
- [ ] Corrected source/reference versions are applied and reconciled by downstream consumers.
- [ ] Sensitive payloads/PII are kept out of metric labels and broadly accessible logs.

### 21.5. Performance, Scalability, and Testing

- [ ] Query benchmarks read the right source/reference snapshots and expected scope.
- [ ] Inspected `EXPLAIN (ANALYZE, BUFFERS)`, actual rows, Sort, WindowAgg, and temp spill.
- [ ] Never assert a single SELECT always performs a single physical disk scan.
- [ ] Tested memory/CPU/I/O/tail latency with hot entities, nested ranges, and open ends.
- [ ] Partition/order/window indexes have benchmarked read **and** write costs.
- [ ] Do not prune intervals solely by query-window start time if intervals can span from earlier periods.
- [ ] Self-join overlap pairs have quotas/bounded scope to avoid unconstrained `O(n²)`.
- [ ] SQL and Java 17 share identical event/source/rule contracts, precision, and timestamp offsets.
- [ ] Tests cover missing start, empty/reversed, touching, overlap, nested, gap, and horizon.
- [ ] Tests cover tie timestamps, source regressions, arrival inversions, and clock skew.
- [ ] Tests cover reference U, missing source, worker timeout, source correction, and replay.
- [ ] Faster execution must never alter match cardinality, denominators, or evidence coverage.
- [ ] Run IDs, metric revisions, source/consumer checkpoints, and rollback/reopen controls exist.

### 21.6. Seven Key Principles to Remember

1. **Validity intervals must have a boundary contract.** Under `[from,to)`, touching intervals do not overlap; using `BETWEEN` or `<=end` easily duplicates events at boundaries.
2. **Window functions answer questions according to PARTITION/ORDER BY.** `LAG` by `source_sequence` checks business monotonicity; `LAG` by `ingested_at` checks arrival relationships—they are not interchangeable.
3. **Adjacent LAG is insufficient for nested intervals.** Running MAX end of prior intervals, coverage islands, and business horizons detect overlaps and gaps far more accurately and completely.
4. **Temporal JOINs must verify per-event cardinality.** Total matches equaling total events can hide one 2-match event and one 0-match event; use a trusted reference only when exactly one version applies.
5. **Zero rows does not mean zero problems.** Independent expected inventories for sources, events, references, and rules are needed to catch missing partitions, truncated sequence tails, or workers that failed to emit decisions.
6. **Event-time, arrival-time, and system-time require provenance and revisions.** Source fixes or late replays must not erase historical DQ FAILs or SLA breaches; re-evaluate cleanly against current and knowledge-as-of snapshots.
7. In **DATA_QUALITY**, SQL window function implementations must serve all six dimensions—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**—with explicit denominators, sources of truth, evidence, and remediation controls; a syntactically valid or fast query **never replaces sound business conclusions**.