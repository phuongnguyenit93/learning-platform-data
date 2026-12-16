# Reconciling Expected Counts with Received Counts

## Lesson Objectives

In the **DATA_QUALITY** module, **completeness** is not just the percentage of non-empty cells. A table with 100% `NOT NULL` values among arrived rows can still miss half its transactions, lose an entire partition, or duplicate one record to "offset" another lost record.

This lesson in the **Completeness** chapter covers reconciling **expected counts** against **received counts** across sources, partitions, business groups, and pipeline stages. It combines **data profiling**, quality rules, metrics, anomaly detection, and **SQL/Java** controls while clarifying the boundary between completeness and **validity, accuracy, consistency, uniqueness, and timeliness**.

After this lesson, learners can:

1. Identify authoritative expected sources, **data grain**, time ranges, and closing conditions.
2. Compute and interpret count deltas, coverage rates, and missing record counts.
3. Detect cases where **row counts match yet data is still missing** due to duplicate loads, wrong grouping, or unexpected out-of-source records.
4. Catch groups/partitions with zero data using an expected-key matrix.
5. Reconcile **event ID** lists via anti-joins and verify counts at each pipeline stage.
6. Issue **PASS / WARN / BLOCK / HOLD** gate decisions, investigate root causes, and recover data with full auditability.

## 1. "Completeness" Has Multiple Levels

For instance, an order system has three tables:

- **Transaction source** emits order events;
- **Raw/staging** ingests events;
- **Curated** stores current order state for reporting.

A check like `COUNT(*)` in raw only reveals how many **physical rows** exist. It does not answer how many events the source emitted, whether the exact right events arrived, or whether retries duplicated rows.

| Check Level | Measured Unit | Question to Answer |
| --- | --- | --- |
| **Field** | Cell on a single row | Is `order_id` or `amount_vnd` missing? |
| **Record** | Row meeting business conditions | Does a paid order have customer ID, timestamp, and amount? |
| **Dataset** | Events, business keys, partitions, groups | Have all expected orders/events arrived? |
| **Pipeline** | Record set flowing across a stage | Source sent 1,000 events—why does target have only 985? |

This lesson focuses on **dataset- and pipeline-level completeness**. A pipeline can score very high on field completeness yet fail count reconciliation. Conversely, matching counts can still contain wrong amounts, wrong statuses, or duplicate records.

### 1.1. Distinguish Three Counts

- **Received physical rows** (`raw_rows`): each row written by the system, including retries.
- **Unique event keys** (`distinct_event_ids`): distinct non-empty event IDs after applying published normalization rules.
- **Expected keys actually present** (`matched_expected_ids`): source-list IDs found at target, **in the right partition and group**.

These three numbers match only when data has no duplicates, no extras, no blank IDs, and matches the source list. If one event is written twice while another is dropped:

\[
\text{raw\_rows}=\text{expected\_events}
\]

yet

\[
\text{matched\_expected\_ids}<\text{expected\_events}.
\]

Therefore, comparing `COUNT(*)` against an expected total is only a **starting point**, never absolute proof of completeness.

### 1.2. Define Grain Before Reconciling

Suppose a source sends 100 **order status-change events** via CDC, while target stores 70 **current orders**. Concluding "30 orders are missing" is wrong if one order emits multiple events.

| Source / Target | Grain | Appropriate Comparison Key |
| --- | --- | --- |
| Outbox/event stream | One emitted event | `event_id` |
| CDC history | One change version | `(order_id, version)` or source event key |
| Curated current orders | One current order | `order_id` |
| Daily aggregate | One group/day | `(business_date, channel)` and transformed counts |

When grain shifts due to **filtering, aggregation, 1:N JOINs, or splitting**, do not use `output_rows / input_rows` as completeness without defining how many output rows **should exist** after transformation. You need a transformation contract or **key-set reconciliation**.

## 2. Obtaining Expected Counts from Reliable Sources

### 2.1. Prefer Manifests or Source Event Ledgers

A **manifest** describes a published source batch and typically contains:

| Field | Meaning |
| --- | --- |
| `source_system` | Which system emitted the data |
| `business_date` / `partition_key` | Event scope and date-closing basis |
| `channel` / `business_group` | Business segment if counts are partitioned |
| `expected_events` | Count of unique events the source asserts belong in scope |
| `snapshot_id` / `batch_id` | Source snapshot version for lineage and replay |
| `finalized_at` | Timestamp when the source confirmed scope closure |
| `schema_version` / `checksum` | Supporting metadata to catch schema or content drift |

The manifest publisher must be the **authoritative source** for the stated unit. If the manifest declares **unique orders** while raw counts **event logs**, you are comparing mismatched denominators.

How to design a trustworthy expected source:

1. Source emits events with stable, unique `event_id` within the published scope.
2. Source seals the manifest deterministically, ensuring counts correspond to a concrete snapshot.
3. Pipeline ingests and persists `snapshot_id`, partition, `event_id`, and arrival timestamp.
4. Reconciler aligns **snapshot, grain, timezone, and closing window**.
5. When a source key log is available, reconcile ID lists to pinpoint lost or extra records.

**Never take received row counts as expected counts**, because lost data reduces both numerator and denominator equally, keeping the metric falsely at 100%.

### 2.2. When No Manifest Exists Yet

Substitute evidence may be used depending on reliability:

- **Gap-free sequence/offset guarantees:** scan for missing ID or offset gaps; valid only if the publisher defines range, contiguity, and tombstone rules.
- **Exported key lists or ledgers:** compare counts and individual keys against a snapshot.
- **Source control reports:** transaction counts by date, source, and business type.
- **Statistical baselines:** same day of week, holidays, operating hours, or historical distributions.

Statistical baselines help **spot anomalies**, yet cannot prove "exactly 27 transactions are missing" without source evidence. Distinguish **contract/manifest-backed expected** from **estimated expected** in metrics and severity.

### 2.3. Locking Time and Timezones

A partition `2026-12-09` may mean **Vietnam business date** or **UTC date**. Different definitions yield different counts across midnight boundaries. Contracts must align on:

- `event_at` (when event occurred), `ingested_at` (when pipeline received it), and `as_of` (when checked).
- Timezone and `business_date` derivation rules.
- **Watermark**, late-data grace period, and `finalized_at`.
- Retroactive source additions after closure: **issue a new manifest version** and recompute comparisons rather than silently rewriting history.

Conclude missing data only after the period is due and source evidence is complete. Before closure, return **HOLD/PENDING** or **PROVISIONAL**.

## 3. Measurement Model and Formulas

For each `(source_system, business_date, channel, snapshot_id)` combination, let:

- \(E\): unique events published by the source.
- \(R\): physical raw rows received.
- \(U\): distinct non-empty event IDs in scope.
- \(M\): expected IDs present in the right target scope.
- \(X\): target event IDs absent from the expected list or in the wrong scope.
- \(D\): excess duplicate loads in scope, **counted only on valid non-empty event IDs**.

Key metrics:

| Metric | Formula | Meaning |
| --- | --- | --- |
| `raw_delta` | \(R-E\) | **Physical row** variance; duplicates/extras can mask lost rows. |
| `distinct_delta` | \(U-E\) | Unique-ID variance; still unconfirmed whether IDs match source IDs. |
| `raw_to_expected_pct` | \(100R/E\) | Ratio of received rows to source events, **can exceed 100%**. |
| `distinct_to_expected_pct` | \(100U/E\) | Preliminary ratio by unique IDs; does not prove ID-by-ID match. |
| **`key_coverage_pct`** | \(100M/E\) | Coverage of source keys when full expected key list exists. |
| **`missing_expected_keys`** | \(E-M\) | Source keys not yet found in the right scope. |
| `duplicate_excess_rows` | Rows with non-empty ID − \(U\) | Excess rows loaded from duplicate IDs in scope. |

When \(E=0\), any ratio with \(E\) in the denominator must render as **`NULL`/undetermined**, never default to 100%. If the source **closed and confirmed 0 events**, target having 0 is a valid **`MATCH_EMPTY`** state; conversely, an unreceived manifest is **`UNKNOWN/HOLD`**, never assumed to mean source confirmed 0.

Aggregation principles:

- Sum **numerators and denominators across non-overlapping scopes** before computing global rates.
- `raw_delta = 0` does not prove zero lost records.
- `R > E` may stem from retries, duplicate emissions, or wrong scope; do not cap rates at 100%.
- `U = E` can still miss expected keys if an out-of-source key replaces a lost one.
- If sources use different key formats, define normalization and namespace rules explicitly.
- Empty `event_id` values need a **dedicated error metric**; exclude them from `U` so they do not skew counts.

## 4. PostgreSQL Practice: Matching Counts Yet Missing Events

The following dataset runs in **PostgreSQL** within **a single session** because it uses temporary tables. All illustrative timestamps are UTC. Each `event_id` represents **one unique source event**, and manifests closed before check time `2026-12-10 10:00:00+00`.

### 4.1. Create Expected Manifest

~~~sql
CREATE TEMP TABLE source_manifest (
    business_date  date NOT NULL,
    channel        text NOT NULL,
    snapshot_id    text NOT NULL,
    expected_events bigint NOT NULL CHECK (expected_events >= 0),
    finalized_at   timestamptz,
    PRIMARY KEY (business_date, channel)
);

INSERT INTO source_manifest
    (business_date, channel, snapshot_id, expected_events, finalized_at)
VALUES
    ('2026-12-08', 'WEB',   'snap-008', 3, '2026-12-09 00:00+00'),
    ('2026-12-08', 'APP',   'snap-008', 2, '2026-12-09 00:00+00'),
    ('2026-12-08', 'STORE', 'snap-008', 1, '2026-12-09 00:00+00'),
    ('2026-12-09', 'WEB',   'snap-009', 4, '2026-12-10 09:45+00'),
    ('2026-12-09', 'APP',   'snap-009', 3, '2026-12-10 09:45+00'),
    ('2026-12-09', 'STORE', 'snap-009', 2, '2026-12-10 09:45+00');
~~~

Source declares **6 events on Dec 08** and **9 events on Dec 09**, **15 events** total. Here, all six date × channel combinations are expected to appear.

### 4.2. Create Received Raw Data

~~~sql
CREATE TEMP TABLE raw_events (
    ingest_row_id bigint PRIMARY KEY,
    event_id      text,
    business_date date,
    channel       text,
    order_id      text,
    event_at      timestamptz,
    ingested_at   timestamptz
);

INSERT INTO raw_events
    (ingest_row_id, event_id, business_date, channel, order_id,
     event_at, ingested_at)
VALUES
    ( 1, 'E001', '2026-12-08', 'WEB',   'O001',
      '2026-12-08 08:00+00', '2026-12-08 08:02+00'),
    ( 2, 'E002', '2026-12-08', 'WEB',   'O002',
      '2026-12-08 08:10+00', '2026-12-08 08:12+00'),
    ( 3, 'E003', '2026-12-08', 'WEB',   'O003',
      '2026-12-08 08:20+00', '2026-12-08 08:21+00'),
    ( 4, 'E004', '2026-12-08', 'APP',   'O004',
      '2026-12-08 08:30+00', '2026-12-08 08:33+00'),
    ( 5, 'E005', '2026-12-08', 'APP',   'O005',
      '2026-12-08 08:40+00', '2026-12-08 08:42+00'),
    ( 6, 'E006', '2026-12-08', 'STORE', 'O006',
      '2026-12-08 08:50+00', '2026-12-08 08:53+00'),
    ( 7, 'E007', '2026-12-09', 'WEB',   'O007',
      '2026-12-09 08:00+00', '2026-12-09 08:03+00'),
    ( 8, 'E008', '2026-12-09', 'WEB',   'O008',
      '2026-12-09 08:10+00', '2026-12-09 08:12+00'),
    ( 9, 'E008', '2026-12-09', 'WEB',   'O008',
      '2026-12-09 08:10+00', '2026-12-09 08:13+00'),
    (10, 'E009', '2026-12-09', 'WEB',   'O009',
      '2026-12-09 08:20+00', '2026-12-09 08:23+00'),
    (11, 'E010', '2026-12-09', 'APP',   'O010',
      '2026-12-09 08:30+00', '2026-12-09 08:32+00'),
    (12, 'E011', '2026-12-09', 'APP',   'O011',
      '2026-12-09 08:40+00', '2026-12-09 08:41+00');
~~~

On Dec 09, WEB received 4 rows yet only 3 unique event IDs because `E008` loaded twice. APP received 2 rows instead of 3; STORE received zero rows despite 2 declared source events.

### 4.3. Profile Received Counts

~~~sql
CREATE TEMP VIEW observed_profiles AS
SELECT
    business_date,
    channel,
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT NULLIF(BTRIM(event_id), '')) AS distinct_event_ids,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(event_id), '') IS NULL
    ) AS missing_event_id_rows,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(event_id), '') IS NOT NULL
    )
      - COUNT(DISTINCT NULLIF(BTRIM(event_id), ''))
        AS duplicate_excess_rows
FROM raw_events
GROUP BY business_date, channel;

SELECT *
FROM observed_profiles
ORDER BY business_date, channel;
~~~

The profile returns **5 populated groups**, omitting **Dec 09 – STORE**. You must join from the manifest so completely absent groups still appear.

### 4.4. `LEFT JOIN` From the Expected Group Set

~~~sql
SELECT
    m.business_date,
    m.channel,
    m.expected_events,
    COALESCE(p.raw_rows, 0) AS raw_rows,
    COALESCE(p.distinct_event_ids, 0) AS distinct_event_ids,
    COALESCE(p.duplicate_excess_rows, 0) AS duplicate_excess_rows,
    COALESCE(p.missing_event_id_rows, 0) AS missing_event_id_rows,
    COALESCE(p.raw_rows, 0) - m.expected_events AS raw_delta,
    COALESCE(p.distinct_event_ids, 0) - m.expected_events
        AS distinct_delta,
    ROUND(
        100.0 * COALESCE(p.raw_rows, 0)
              / NULLIF(m.expected_events, 0), 2
    ) AS raw_to_expected_pct,
    ROUND(
        100.0 * COALESCE(p.distinct_event_ids, 0)
              / NULLIF(m.expected_events, 0), 2
    ) AS distinct_to_expected_pct,
    CASE
        WHEN m.finalized_at IS NULL
          OR m.finalized_at > TIMESTAMPTZ '2026-12-10 10:00:00+00'
            THEN 'HOLD_NOT_FINALIZED'
        WHEN m.expected_events = 0
          AND COALESCE(p.raw_rows, 0) = 0 THEN 'MATCH_EMPTY'
        WHEN m.expected_events = 0 THEN 'UNEXPECTED_ROWS'
        WHEN COALESCE(p.raw_rows, 0) = 0 THEN 'MISSING_GROUP'
        WHEN COALESCE(p.missing_event_id_rows, 0) > 0
            THEN 'MISSING_EVENT_ID'
        WHEN COALESCE(p.distinct_event_ids, 0) <> m.expected_events
            THEN 'DISTINCT_COUNT_MISMATCH'
        WHEN COALESCE(p.duplicate_excess_rows, 0) > 0
            THEN 'DUPLICATES'
        WHEN COALESCE(p.raw_rows, 0) <> m.expected_events
            THEN 'RAW_COUNT_MISMATCH'
        ELSE 'COUNT_MATCH'
    END AS count_check_status
FROM source_manifest m
LEFT JOIN observed_profiles p
  ON p.business_date = m.business_date
 AND p.channel = m.channel
ORDER BY m.business_date, m.channel;
~~~

Reconciliation results (rounded to two decimals):

| UTC Date | Group | Expected \(E\) | Raw \(R\) | Unique IDs \(U\) | Excess Duplicate Rows | Status |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Dec 08 | WEB | 3 | 3 | 3 | 0 | COUNT_MATCH |
| Dec 08 | APP | 2 | 2 | 2 | 0 | COUNT_MATCH |
| Dec 08 | STORE | 1 | 1 | 1 | 0 | COUNT_MATCH |
| Dec 09 | WEB | 4 | **4** | **3** | 1 | DISTINCT_COUNT_MISMATCH |
| Dec 09 | APP | 3 | **2** | **2** | 0 | DISTINCT_COUNT_MISMATCH |
| Dec 09 | STORE | 2 | **0** | **0** | 0 | MISSING_GROUP |
| **Total** | | **15** | **12** | **11** | **1** | Failed |

Overall `raw_to_expected_pct` is **12/15 = 80%**; overall `distinct_to_expected_pct` is **11/15 ≈ 73.33%**. However, the second rate still only **compares counts of distinct IDs**. To prove the exact event list matches, run the next section.

**Key observation:** For WEB on Dec 09, `raw_rows = expected_events = 4`. A naive `COUNT(*)` comparison would **falsely pass**. Checking unique IDs exposes a duplicate load and signals a missing event.

## 5. ID-Level Reconciliation: Knowing Exactly Which Events Are Missing

If the source provides a full `event_id` list at the same snapshot, you can separate:

- Source IDs **not yet received**;
- Target IDs **outside the source list** or sitting in the wrong partition/group;
- Target IDs **received multiple times**.

### 5.1. Create Source Key List

~~~sql
CREATE TEMP TABLE source_expected_keys (
    event_id      text PRIMARY KEY,
    business_date date NOT NULL,
    channel       text NOT NULL,
    FOREIGN KEY (business_date, channel)
        REFERENCES source_manifest (business_date, channel)
);

INSERT INTO source_expected_keys (event_id, business_date, channel)
VALUES
    ('E001', '2026-12-08', 'WEB'),
    ('E002', '2026-12-08', 'WEB'),
    ('E003', '2026-12-08', 'WEB'),
    ('E004', '2026-12-08', 'APP'),
    ('E005', '2026-12-08', 'APP'),
    ('E006', '2026-12-08', 'STORE'),
    ('E007', '2026-12-09', 'WEB'),
    ('E008', '2026-12-09', 'WEB'),
    ('E009', '2026-12-09', 'WEB'),
    ('E012', '2026-12-09', 'WEB'),
    ('E010', '2026-12-09', 'APP'),
    ('E011', '2026-12-09', 'APP'),
    ('E013', '2026-12-09', 'APP'),
    ('E014', '2026-12-09', 'STORE'),
    ('E015', '2026-12-09', 'STORE');
~~~

Since the manifest reports source counts, before relying on the key list to conclude, verify both evidence sources agree:

~~~sql
SELECT
    m.business_date,
    m.channel,
    m.expected_events,
    COUNT(k.event_id) AS source_keys_listed
FROM source_manifest m
LEFT JOIN source_expected_keys k
  ON k.business_date = m.business_date
 AND k.channel = m.channel
GROUP BY m.business_date, m.channel, m.expected_events
HAVING COUNT(k.event_id) <> m.expected_events;
~~~

On sample data, this returns **zero rows**: listed keys match the manifest in every group. Any mismatch means source evidence is inconsistent—**HOLD/BLOCK per policy** rather than picking whichever number looks convenient.

### 5.2. Find Missing IDs via Anti-Join

~~~sql
WITH received_keys AS (
    SELECT DISTINCT
        business_date,
        channel,
        NULLIF(BTRIM(event_id), '') AS event_id
    FROM raw_events
    WHERE NULLIF(BTRIM(event_id), '') IS NOT NULL
)
SELECT
    e.business_date,
    e.channel,
    e.event_id AS missing_event_id
FROM source_expected_keys e
LEFT JOIN received_keys r
  ON r.business_date = e.business_date
 AND r.channel = e.channel
 AND r.event_id = e.event_id
WHERE r.event_id IS NULL
ORDER BY e.business_date, e.channel, e.event_id;
~~~

Result: **4 missing events**:

| Date | Channel | Unreceived Source IDs |
| --- | --- | --- |
| Dec 09 | WEB | `E012` |
| Dec 09 | APP | `E013` |
| Dec 09 | STORE | `E014`, `E015` |

Thus **15 − 4 = 11 source IDs actually arrived**, giving key coverage **11/15 ≈ 73.33%**. Here key coverage matches unique-ID-to-expected ratio **only because no out-of-source target IDs exist**; in production data, the two numbers can diverge sharply.

### 5.3. Find Extra or Out-of-Scope IDs

~~~sql
WITH received_keys AS (
    SELECT DISTINCT
        business_date,
        channel,
        NULLIF(BTRIM(event_id), '') AS event_id
    FROM raw_events
    WHERE NULLIF(BTRIM(event_id), '') IS NOT NULL
)
SELECT
    r.business_date,
    r.channel,
    r.event_id AS unexpected_event_id
FROM received_keys r
LEFT JOIN source_expected_keys e
  ON e.business_date = r.business_date
 AND e.channel = r.channel
 AND e.event_id = r.event_id
WHERE e.event_id IS NULL;
~~~

Sample result is **0 rows**. Keep this check in production: an ID landing in the wrong channel/date or outside the source snapshot can make counts look balanced while a valid ID is missing.

### 5.4. Find Duplicate Loads

~~~sql
SELECT
    business_date,
    channel,
    event_id,
    COUNT(*) AS received_copies,
    COUNT(*) - 1 AS duplicate_excess_rows
FROM raw_events
WHERE NULLIF(BTRIM(event_id), '') IS NOT NULL
GROUP BY business_date, channel, event_id
HAVING COUNT(*) > 1
ORDER BY business_date, channel, event_id;
~~~

Result: `E008` arrived **2 times**, creating **1 excess duplicate row**. Because this lesson assumes globally unique `event_id`, also check for IDs duplicated **across groups/partitions** if grouping accuracy is not guaranteed. Grouping by `(business_date, channel, event_id)` above detects duplicates **within the same group** only.

Arithmetic identity of this sample:

\[
\underbrace{15}_{\text{source}}
-
\underbrace{4}_{\text{missing source IDs}}
+
\underbrace{1}_{\text{duplicate load row}}
=
\underbrace{12}_{\text{received raw rows}}.
\]

This identity holds here because there are no out-of-source IDs, no empty IDs, and one unique ID per source event. Never assume it as a universal invariant across all systems.

## 6. Designing End-to-End Pipeline Reconciliation

A pipeline typically moves through layers:

~~~mermaid
flowchart LR
    S["Source + manifest E"] --> I["Ingest: raw R"]
    I --> D["Deduplicate retries by event_id U"]
    D --> V["Validation: accepted + quarantined"]
    V --> C["Curated: target-grain dataset"]
    S -.-> K["Expected event_id list"]
    K -.-> A{"Reconcile key sets"}
    D -.-> A
    A --> G{"Quality gate"}
    G -->|PASS| P["Publish"]
    G -->|BLOCK / HOLD| Q["Investigate + replay"]
~~~

Not every transformation preserves row counts. Define appropriate **invariants** for each stage.

### 6.1. Examples of Testable Invariants

Suppose raw received \(R=12\) rows, consisting of 11 valid distinct events and 1 retry row:

\[
R = U + D = 11 + 1 = 12.
\]

If post-deduplication validation routes **each distinct event ID** into one of two disjoint sets:

\[
U = \text{accepted\_unique} + \text{quarantined\_unique}.
\]

For instance, validation accepts 9 IDs and quarantines 2 IDs, so \(11 = 9 + 2\). Yet that is still a **count equality**; verify key sets to catch an ID appearing in both accepted and quarantine while another ID drops.

Reconcile sets by verifying:

- Each post-dedupe input ID appears **exactly once** in the union of accepted/quarantine.
- No output ID **is absent** from the input set.
- No ID appears in **both** branches unless explicitly explained by contract.
- Each event's status links to its classification and `rule_code` for replay.
- Curated may merge multiple events into one entity: reconcile via lineage/version rather than **setting curated row count = raw event count**.

### 6.2. Partitions and Business Groups

Reconcile across at least two dimensions:

- **Business date / hour:** detect missing or late partitions.
- **Source / channel / transaction type:** catch failures isolated to a specific system or segment.

The sample's overall 12/15 raw rows (80%) hides that **Dec 09 STORE is completely gone**, APP lost one event, and WEB had a duplicate masking another missing event. Table-wide dashboards fail to capture that impact.

When a source allows a group to have **0 valid events**, the manifest must confirm 0 and close the period. If both rows and manifest are absent for that group, **you cannot infer** the group "had no transactions".

### 6.3. Count Reconciliation Does Not Cover Other Quality Dimensions

- **Validity:** correct event ID yet `amount_vnd <= 0` can still fail.
- **Accuracy:** an event with the right ID may carry an amount differing from the payment ledger.
- **Consistency:** same ID yet customer IDs disagree across tables.
- **Uniqueness:** duplicate retries raise raw count above unique events.
- **Timeliness:** the final event arriving past deadline still breaches timeliness even once counts match.

Combine completeness gates with value, relationship, reconciliation, and timing gates; never declare "high data quality" solely because all expected events arrived.

## 7. Building a Quality Gate in Java 17+

SQL supplies counting and set-comparison evidence; Java turns that evidence into explainable decisions. This standard-library-only example assumes metrics belong to **the same snapshot and group** and that the source key list is fully verified.

~~~java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

public class CompletenessGate {
    enum State { PASS, WARN, BLOCK, HOLD }

    record Evidence(
        LocalDate day,
        String channel,
        Long expected,
        Long rawRows,
        Long distinctEventIds,
        Long matchedExpectedIds,
        Long unexpectedIds,
        Long lateEvents,
        boolean manifestFinalized,
        boolean keyListVerified
    ) {}

    record Result(State state, List<String> findings) {}

    static Result evaluate(Evidence e) {
        List<String> findings = new ArrayList<>();

        if (!e.manifestFinalized() || !e.keyListVerified()
                || e.expected() == null || e.rawRows() == null
                || e.distinctEventIds() == null
                || e.matchedExpectedIds() == null
                || e.unexpectedIds() == null || e.lateEvents() == null) {
            return new Result(State.HOLD,
                List.of("EVIDENCE_NOT_READY"));
        }

        long expected = e.expected();
        long raw = e.rawRows();
        long distinct = e.distinctEventIds();
        long matched = e.matchedExpectedIds();
        long unexpected = e.unexpectedIds();
        long late = e.lateEvents();

        if (expected < 0 || raw < 0 || distinct < 0
                || matched < 0 || unexpected < 0 || late < 0
                || distinct > raw || matched > distinct
                || matched > expected || unexpected > distinct
                || late > raw) {
            return new Result(State.HOLD,
                List.of("INVALID_EVIDENCE"));
        }

        if (raw != expected) {
            findings.add("RAW_COUNT_MISMATCH");
        }
        if (distinct != expected) {
            findings.add("DISTINCT_COUNT_MISMATCH");
        }
        if (matched != expected) {
            findings.add("MISSING_EXPECTED_KEYS");
        }
        if (raw > distinct) {
            findings.add("DUPLICATE_EVENT_ROWS");
        }
        if (unexpected > 0) {
            findings.add("UNEXPECTED_EVENT_KEYS");
        }

        boolean hasBlockingFindings = !findings.isEmpty();
        if (late > 0) findings.add("LATE_ARRIVAL");

        State state = hasBlockingFindings ? State.BLOCK
                    : late > 0 ? State.WARN
                    : State.PASS;

        return new Result(state, List.copyOf(findings));
    }

    public static void main(String[] args) {
        LocalDate day = LocalDate.parse("2026-12-09");

        Evidence web = new Evidence(
            day, "WEB", 4L, 4L, 3L, 3L, 0L, 0L, true, true
        );
        Evidence app = new Evidence(
            day, "APP", 3L, 2L, 2L, 2L, 0L, 0L, true, true
        );
        Evidence store = new Evidence(
            day, "STORE", 2L, 0L, 0L, 0L, 0L, 0L, true, true
        );
        Evidence pending = new Evidence(
            day, "WEB", 4L, 4L, 3L, 3L, 0L, 0L, false, true
        );

        System.out.println("WEB: " + evaluate(web));
        System.out.println("APP: " + evaluate(app));
        System.out.println("STORE: " + evaluate(store));
        System.out.println("PENDING: " + evaluate(pending));
    }
}
~~~

Expected output: Dec 09 WEB, APP, and STORE all return **BLOCK** due to missing keys/groups; WEB also reports **duplicate rows**. When `manifestFinalized = false`, it returns **HOLD** even when preliminary counts exist.

The `late > 0` rule triggers **WARN** when all completeness evidence passes, reflecting an illustrative policy accepting late data. For real-time reporting with strict SLAs, change lateness to **BLOCK**. In production, enforce a deadline so `HOLD` escalates to a `BLOCK` incident when source evidence is overdue rather than waiting indefinitely.

**Limitations:** count-comparison gates should also validate `rule_version`, `source_snapshot_id`, `as_of`, evidence consistency, and `matched + unexpected = distinct` once all keys are classified. This Java code illustrates decision logic and does not replace SQL set and manifest checks.

## 8. Reconciliation States and Actions

| Scenario | Classification | Action |
| --- | --- | --- |
| Manifest unfinalized / before watermark | **HOLD** | Wait for closing cutoff; alert source if overdue. |
| Expected 0 and closed, received 0 | **MATCH_EMPTY** | Can `PASS` completeness if source evidence is valid. |
| Expected > 0, received 0 | **MISSING_GROUP / BLOCK** | Inspect source, subscription, partition, connectivity, and replay. |
| Raw count matches, distinct IDs below expected | **DUPLICATE + POSSIBLE_MISSING / BLOCK** | Reconcile key sets and retries; do not declare complete. |
| Raw/unique count equals expected yet ID lists differ | **KEY_SET_MISMATCH / BLOCK** | Find missing/extra via two-way anti-join; check wrong scope. |
| Received exceeds expected | **OVER_RECEIVED / INVESTIGATE** | Check retries, retroactive rows, out-of-snapshot records. |
| Key set complete yet arrived late | **WARN or BLOCK per SLA** | Recompute partition/window, log latency incident. |
| Volume dropped with no manifest | **ANOMALY / HOLD or WARN** | Compare baseline, verify source evidence before concluding loss. |

In gate reports, persist **all findings**, not just overall status. If events are both missing and late, the decision may be `BLOCK` while still recording the lateness finding.

### 8.1. A Proper Remediation Workflow

1. **Isolate:** identify `source_system`, snapshot, date, channel, run, and first diverging stage.
2. **Preserve evidence:** immutable raw data, finalized manifest, key lists, pre-fix metrics, and `run_id`.
3. **Locate missing/extra/duplicate IDs:** two-way anti-joins, retry counts, and queue event states.
4. **Investigate root cause:** dropped subscription, wrong partition, date/timezone mis-mapping, event dropped in transform, duplicate-creating retries, or inconsistent manifest.
5. **Fix at the source:** correct source/mapping/offset per policy; never invent dummy rows to satisfy `COUNT(*)`.
6. **Idempotent replay:** re-ingest missing `event_id` values without turning retries into new business records. Keep lineage to source snapshot and processing version.
7. **Re-reconcile:** counts, key sets, uniqueness, required fields, monetary totals, and downstream tables; update reports on new snapshot.
8. **Controlled re-publication:** gate emits PASS/WARN/BLOCK; if partial publish occurs, disclose missing-scope metadata and exception approver.

Never "fix" missing events by cloning another row or filling averages. That hides completeness bugs and introduces **accuracy and consistency** errors.

## 9. Pipeline Completeness Monitoring

Dashboards and alerting should record metrics per **source, partition, channel, batch, version, and check timestamp**:

| Metric | Grain | Usage |
| --- | --- | --- |
| `expected_events` | Source × period × group | Authoritative denominator for reconciliation. |
| `received_raw_rows` | Source × period × group × stage | Track physical rows, spot drops/surges. |
| `distinct_event_ids` | Source × period × group | Spot retries and missing IDs. |
| `missing_expected_keys` | Source snapshot × period × group | Isolate unreceived records. |
| `unexpected_event_keys` | Snapshot × period × group | Catch extras or partition misrouting. |
| `duplicate_excess_rows` | Source × period × group | Track duplicate loads. |
| `key_coverage_pct` | Source × period × group | Measure key coverage once full expected list is ready. |
| `manifest_lag_minutes` | Source × period | Catch late manifest closure/delivery. |
| `late_event_pct` | Source × period × group | Track lateness separately from missingness. |
| `gate_status` | Run × period × policy version | Explain publication decisions. |

For global tracking, compute:

\[
\text{Overall coverage} =
100\times\frac{\sum_{\text{closed groups}}M}
{\sum_{\text{closed groups}}E}.
\]

Aggregate only **non-overlapping, closed groups** sharing the same grain/snapshot. Never average group percentages: a 2-event group must not weigh equally with a 20,000-event group. Label **unclosed** and **missing-manifest** groups separately.

Put only bounded-cardinality labels such as source, channel, date, metric type, and `rule_code` on time-series metrics; never expose `event_id`, customer IDs, or sensitive payloads as metric labels. Keep missing key lists in an access-controlled evidence store.

### 9.1. Actionable Alerts

A useful alert states:

- Whether source and partition are past due;
- Which group is short/over, expected count, received count, rate, and delta;
- Whether duplicates, empty IDs, or out-of-source keys exist;
- First stage showing discrepancy plus links to run/manifest;
- Owner, severity, and suggested action.

For example, "STORE Dec 09: expected 2, received 0, manifest finalized → BLOCK" is immediately actionable; "completeness = 0%" without source and group context is hard to investigate.

## 10. Practice Exercises

Using `source_manifest`, `raw_events`, `source_expected_keys`, and `observed_profiles` from this lesson:

1. **Measure counts:** compute \(E\), \(R\), \(U\) per date/channel and overall. Explain why `raw_to_expected_pct` and `distinct_to_expected_pct` differ.
2. **Detect completely missing group:** `LEFT JOIN` from manifest to find date/channel with zero raw rows. What happens if you use `INNER JOIN`?
3. **Find missing records:** run source-keys → raw anti-join; list the four unreceived IDs.
4. **Find duplicates and imbalances:** run duplicate `event_id` query. Prove why Dec 09 WEB hit 4 raw rows yet still missed an event.
5. **Add an unexpected ID:** insert a raw row with `event_id='EXTRA01'` into APP on Dec 09. Re-compare counts and key sets; which metric could mislead if you skip extra-key checks?
6. **Valid 0-event day:** add a closed manifest group with `expected_events=0`. Distinguish `MATCH_EMPTY` from a missing manifest.
7. **Unclosed data:** set `finalized_at` on one group to `NULL`; state the `HOLD` decision and overdue escalation rule.
8. **Grain shift:** source sends CDC events while target stores one row/order; propose matching counts and keys instead of comparing event count against current-order count.
9. **Replay:** suppose `E012`, `E013`, `E014`, `E015` are replayed into raw while keeping duplicate `E008`. Compare `raw_rows`, `distinct_event_ids`, and `key_coverage_pct`; should the completeness gate `PASS` before resolving duplicates?
10. **Design an alert:** draft an alert event for Dec 09 STORE including source, manifest, snapshot, closing time, counts, owner, and replay instructions.

### Quick Check Answers

- Dec 08: expected **6**, raw **6**, unique IDs **6**.
- Dec 09: expected **9**, raw **6**, unique IDs **5**; WEB has 4 rows/3 IDs, APP has 2 rows/2 IDs, STORE has 0 rows.
- Full period: expected **15**, raw **12** (**80%**), unique/matched source IDs **11** (**73.33%**); **4 missing IDs** (`E012`, `E013`, `E014`, `E015`) and **1 excess retry row** (`E008`).
- Replaying all four IDs without removing the retry gives raw **16**, unique IDs **15**, key coverage **100%**. Strict zero-duplicate policies still **BLOCK** until the duplicate is resolved.
- Without a source key list, count variance signals **need for investigation** without proving the identities of lost events.
- Once groups are closed, the Java gate returns **BLOCK** for Dec 09 WEB, APP, and STORE; an unfinalized manifest returns **HOLD**.

## Takeaways

**Reconciling expected counts against received counts** is dataset- and pipeline-level completeness verification. Always lock **expected source, grain, partition, group, snapshot, closing time, and denominator** before calculating metrics. Combine **physical row counts**, **unique event keys**, and **source key sets** so retries or unexpected records cannot mislead; use an expected matrix to catch empty groups. A good check ends in action: **PASS/WARN/BLOCK/HOLD → investigate → idempotent recovery → re-reconcile → monitor**.
