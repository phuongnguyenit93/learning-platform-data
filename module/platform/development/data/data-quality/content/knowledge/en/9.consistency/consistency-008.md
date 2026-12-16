# Distinguishing Data Conflicts from Acceptable Replication Lag

## Learning Objectives

In the **Consistency** chapter of the **DATA_QUALITY** module, two systems can return **different values at the same observation time**, yet not every discrepancy is a data defect. If the source system just updated inventory and the analytics replica has not yet received the new event within **the contractually permitted lag window**, the gap may be normal asynchronous behavior (*eventual consistency*). Conversely, if the replica claims to have applied **the same version** yet holds a value differing from the source, that signals a genuine conflict requiring investigation.

Therefore, consistency checks cannot rely solely on `source.value = target.value`. You must examine **entity, version, effective time, authoritative source, update order, sync SLA, and event-application evidence**.

This lesson targets **DATA_QUALITY** competencies: evaluating quality across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**; using data profiling, rules/metrics, anomaly detection, defective-data handling, pipeline monitoring, and practicing **PostgreSQL/Java 17**.

After this lesson, learners will be able to:

1. Distinguish **same-version conflict**, **version-lagging replica within SLA**, **overdue replica**, **missing data**, and **insufficient-evidence cases**.
2. Describe immediate consistency versus eventual consistency, understanding why temporary divergence is acceptable for some decisions but not all.
3. Select the proper **business key, grain, monotonic version, timestamps, reference source, eligible set, and SLA**.
4. Write SQL classifying discrepancies by version, catching replicas holding wrong values even while lagging, and computing PASS/FAIL/UNKNOWN metrics.
5. Write Java implementing the same classification rules without deciding by arrival timestamp chains or guessing fixes.
6. Design lag alerts, reconciliation, quarantine, replay, and publishing outputs with provisional/final statuses.

> **Core Principle:** **Differing values at two distinct logical points in time are insufficient to conclude a conflict. Yet valid formats, matching keys, and being within SLA do not by themselves prove replica data is right.** Reconcile both **the version** and **the value corresponding to that exact version**.

## 1. One Difference Can Mean Many Things

Suppose the warehouse management system is the **authoritative source** for available quantity of SKU P101. It just updated from 15 down to 12 units. The data warehouse still displays 15 units.

| Known Facts | Initial Assessment |
|---|---|
| Source emitted **version 3 = 12** at 09:57, replica is at **version 2 = 15**, observed at 10:00 with a 5-minute sync SLA | Replica **lags by 1 version**, latest update is only 3 minutes old. Can be treated as **acceptable lag** if version 2 matches history and business allows it. |
| Source emitted version 3 = 12 at 09:50; replica is still version 2 = 15 at 10:00 | **Overdue sync** by 10 minutes vs 5-minute SLA. Do not assume 15 was fabricated; investigate why replica fell behind. |
| Source version 3 = 12, replica also reports **version 3** yet value is 15 | **Value conflict at the same version**; verify source, mapping, race conditions, or write bugs. |
| Replica version 2 = 999 while source history records version 2 = 15; source just emitted version 3 3 minutes ago | **Value conflict on the old version**, not exempted merely for being inside the SLA window. |
| Replica version 4, source snapshot only knows up to version 3 | **Insufficient evidence**: source snapshot may be stale, version misaligned, or replica reading wrong environment. Never guess replica is right or wrong. |

All cases above can exhibit **source.latest_value != replica.value**. Yet the right response spans from "no error yet, continue monitoring" to "block decisions" or "investigate same-version corruption."

### 1.1. Distinguishing Terms

| Concept | Meaning | Example |
|---|---|---|
| **Consistency** | Data representations obey defined relationships among them | Replica version 2 has quantity matching what source recorded at version 2 |
| **Freshness** | How recent observed data is relative to source or current time | Replica does not yet have version 3 |
| **Propagation lag** | Duration from when source commits an update to when replica applies it | Source commits 09:57, replica applies 10:01 ⇒ 4 minutes |
| **Replication SLA** | Maximum agreed lag for a given dataset and use case | Must apply updates within 5 minutes |
| **Eventual consistency** | Replicas may temporarily differ from source, yet under proper assumptions and no indefinite new updates, state converges | Dashboard inventory catches up once queue drains |
| **Conflict** | Two representations for **the same entity and same logical state** violate rules or compete | Same SKU/version, source says 40 while replica says 44 |
| **Unknown** | Insufficient history, version, authoritative source, or timestamps to classify | Cannot locate history for the version replica claims to have applied |

**Consistency** and **timeliness** are connected yet not synonymous. A slow replica holding accurate historical values can be **version-consistent** yet **miss the freshness SLA**. Conversely, a fast-updating replica can hold **wrong values at the same version**.

### 1.2. Immediate Consistency vs. Eventual Consistency

- Under **immediate/strong consistency** where applicable, contract reads may be required to reflect newly committed updates. If an app commits inventory sales immediately, a 4-minute-lagging replica may be **unsafe**, even if the analytics SLA is 5 minutes.
- Under **eventual consistency**, replicas may temporarily diverge while waiting for events and application. You must bound acceptable lag, detect event gaps, and verify convergence.
- **Operational SLAs do not make stale data right.** They merely state tolerable lag for **a specific use case**. Setting an SLA for dashboards does not permit payment or inventory allocation decisions to rely on stale replicas.

When designing controls, always start from **the consumer and the decision to protect**; only then choose read models and alert thresholds.

## 2. What Evidence Is Needed to Classify Differences?

### 2.1. Entity Identity, Version, and Timing

For each record to reconcile, you should know:

| Attribute | Meaning | Common Pitfall |
|---|---|---|
| **entity_id / business key** | A specific SKU, order, customer, or event | Mis-joining SKU codes across warehouses or environments |
| **grain** | One row per SKU in warehouse, per order snapshot, or per event | One-to-many JOIN multiplies rows and creates fake "conflicts" |
| **source_version** | Monotonically increasing version number per entity | Versions reset on migration or increment per file rather than per entity |
| **source_value** | Source value at the matching version | Comparing replica v2 against source v3 and calling it a data conflict |
| **source_committed_at** | When source committed update, per trustworthy clock | Using ingestion time as commit time skews lag metrics |
| **replica_version** | Version replica claims to have applied | Source omits version, replica increments receipt counter on its own |
| **replica_applied_at** | When replica applied change; meaningful with reliable timestamps | Using report run time as update time |
| **checked_at** | Time the check observed both sides | Two reads captured at different times without recording |
| **rule_version / SLA** | Active configuration for product and consumer | Changing threshold from 5 to 15 minutes while comparing metric series as unchanged |

**Version is a stronger logical signal than message arrival order.** A version 5 event may arrive over the network before version 4. If the replica simply applies "latest by `ingested_at`," it can revert to an older state. You must know ordering, deduplication, and replay policies.

### 2.2. Comparing Two Points in Time Differs from Comparing Two Versions

Suppose the replica only applied version 2 while source is at version 3. Directly comparing **12 ≠ 15** merely says "different at observation time." To verify whether the replica preserves historical truth, fetch **the source value at version 2**:

~~~text
Source history:
  SKU P101, v2: quantity = 15
  SKU P101, v3: quantity = 12

Replica at 10:00:
  SKU P101, v2: quantity = 15

Conclusion:
  Replica value is accurate at v2.
  Replica lags v3; evaluate SLA and v3 commit time to classify.
~~~

If the replica records version 2 = **999** while source history version 2 = **15**, the replica is already wrong **at the exact version it declares**. Causes include mapping bugs, wrong keys, out-of-band edits, or corrupted source history; verify instead of "waiting 5 more minutes."

### 2.3. Insufficient History Must Return UNKNOWN

Cases that must be classified **unable to evaluate**:

- Source change log retained only version 3, lacking version 2 held by replica.
- No version mapping exists across systems; one stores event sequence while the other stores batch number.
- Replica has a newer version than the source snapshot extracted at reconciliation time.
- Clocks or timezone offsets are skewed so badly SLA breaches cannot be determined.
- Missing authoritative source info, or multiple concurrent writers lacking conflict resolution rules.
- Reference source is at a provisional snapshot not yet guaranteeing full key coverage.

**UNKNOWN differs from FAIL**: lack of evidence does not prove data is wrong. However, in high-risk transactions, policy may **block both UNKNOWN and FAIL** due to insufficient confidence to decide.

## 3. Deciding Whether Replication Lag Is Acceptable

Assume the source system's latest update for an entity occurred at `last_source_commit_at`, observed at `checked_at`, with SLA `max_lag`.

If **the replica already has a record yet has not applied the latest update** and source timestamps are trustworthy, current wait age is:

~~~text
pending_age = checked_at - last_source_commit_at

pending_age >= 0 and pending_age <= max_lag
  => latest update is still within allowed wait window

pending_age > max_lag
  => breached sync SLA for the pending update
~~~

**Specifically when the replica has never received any record**, measure initial wait duration from **the entity's first appearance in the source** or confirmed bootstrap milestone, not its latest update. A SKU present in the source 30 minutes ago that just changed price 1 minute ago can still be **MISSING_OVERDUE** if the initial SLA is 5 minutes. This rule assumes source history contains the first event; lacking sufficient history, return **UNKNOWN_INITIAL_HISTORY** rather than assuming within SLA.

**Crucial distinction:** `pending_age` **is not the actual completed propagation latency**. It is merely *the age of the latest unreflected update* at check time. To measure propagation lag of an already applied update, you need the commit time of **that specific update** and when the replica **applied that same version**:

~~~text
completed_propagation_lag =
    replica_applied_at(version_n) - source_committed_at(version_n)
~~~

Once the replica catches up, looking only at `applied_at` of the current version evaluates completed lag. Do not infer "zero errors" merely because the replica's current value matches: it may have breached SLA before converging.

### 3.1. Precedence Order of Classification Outcomes

A practical rule can use the buckets below (codes and thresholds are illustrative):

| Label | Core Condition | Interpretation / Action |
|---|---|---|
| **CONSISTENT** | Replica at latest version, matching value | Proves consistency at check time on observed set |
| **ACCEPTABLE_LAG** | Replica at older v with value **matching source at v**, latest update within SLA | Policy-permitted transient divergence; monitor convergence |
| **WAITING_INITIAL_WITHIN_SLA** | No replica record yet; **first source creation time** within initial SLA and contract permits lag | Pending sync, **do not treat data as present** |
| **OVERDUE_LAG** | Replica holds accurate older copy yet latest update past SLA | Freshness/replication SLA breach; prioritize pipeline investigation |
| **MISSING_OVERDUE** | No replica record and wait window expired | Coverage/scope or pipeline defect; reconcile |
| **CONFLICT_VALUE_AT_VERSION** | Replica declares an existing source version yet value disagrees at that version | Observed data contradiction; investigate source/transform/write |
| **UNKNOWN_VERSION_AHEAD** | Replica version exceeds compared source snapshot | Source snapshot may be stale or versions misaligned; do not auto-fix |
| **UNKNOWN_VERSION_NOT_FOUND** | Historical data missing for replica's version | Insufficient evidence to verify replica value |
| **UNKNOWN_INITIAL_HISTORY** | No replica yet lacking trustworthy first-seen timestamp or bootstrap baseline | Do not infer within-SLA from latest update |
| **UNKNOWN_TIME_ANOMALY** | Commit/applied timestamp in the future vs `checked_at` or untrusted clocks | Inspect clock skew, timezone, snapshot timing |
| **UNKNOWN_AUTHORITY** | Authoritative source undefined or competing writers | Hold verdict until ownership rules exist |

**Evaluation order matters.** Check **version and historical value at that version** first. Never label ACCEPTABLE_LAG merely because the source recently updated if the replica holds a wrong value even for its older version.

### 3.2. SLA Thresholds Depend on Purpose

An inventory dashboard studying trends can tolerate a few minutes of lag. An API confirming a sale when stock equals 1 may need the authoritative source or stronger consistency. Therefore:

- The **5-minute SLA** in examples is an exercise parameter, **not a universal standard**.
- **ACCEPTABLE_LAG** states lag lies within an approved window; it does not mean "safe for every operation."
- If multiple consumers have different needs, publish separate metrics/gates per consumer or decision tier.
- When changing SLAs or scopes, record **`metric_version`/`rule_version`** so metrics with different definitions are never plotted as one continuous trend.

## 4. Data Scenario: Inventory System and Analytics Replica

Assume **10 SKUs** in a warehouse, each with a monotonically increasing source version sequence. `inventory_source_versions` is the **authoritative update log**; `inventory_replica` is the potentially lagging replica.

**Example Context:**

- **Evaluation time:** 2026-11-05 **10:00:00 UTC** (17:00 in Vietnam).
- **Sync SLA:** up to **5 minutes** from source commit time.
- **Unit:** inventory quantity, integer; each SKU reconciled individually.
- **Scope:** 10 active source SKUs mandatory in the replica.
- **Validity conditions:** trustworthy source version chain, no regressions, timestamps normalized to UTC.
- **Value relation:** a replica claiming version v must hold quantity equal to **source quantity at version v**.
- **Missing cases:** replica lacking a row remains in the mandatory SKU denominator; never treated as PASS.

### 4.1. Observed Snapshot

| SKU | Latest source (version, qty) | Latest source commit UTC | Replica (version, qty) | Expected Classification |
|---|---|---|---|---|
| P101 | v3, 12 | 09:57 | v2, 15 | **ACCEPTABLE_LAG**: 3 min, v2 matches history |
| P102 | v2, 20 | 09:50 | v1, 25 | **OVERDUE_LAG**: 10 min |
| P103 | v4, 40 | 09:54 | v4, 44 | **CONFLICT_VALUE_AT_VERSION** |
| P104 | v1, 7 | 09:40 | v1, 7 | **CONSISTENT** |
| P105 | v1, 8 | 09:59 | No row yet | **WAITING_INITIAL_WITHIN_SLA**: created 1 min ago |
| P106 | v1, 11 | 09:45 | No row yet | **MISSING_OVERDUE**: 15 min |
| P107 | v3, 5 | 09:58 | v2, 999 | **CONFLICT_VALUE_AT_VERSION**: source v2 = 6 |
| P108 | v2, 9 | 09:55 | v1, 13 | **ACCEPTABLE_LAG**: right on 5-min boundary |
| P109 | v2, 14 | 09:49 | v3, 14 | **UNKNOWN_VERSION_AHEAD** |
| P110 | v2, 30 | 09:55 | v2, 30 | **CONSISTENT** |

A naive comparison of **latest source value against replica** flags P101, P102, P103, P107, and P108; meanwhile P109 **matches in value yet differs in version**, so it cannot be considered caught up. Only **P103 and P107** have evidence of **value conflict at a known version**. P102 is an **overdue stale** replica, while P109 **lacks sufficient evidence**.

### 4.2. Manual Metric Calculations

The 10 SKUs partition as follows:

| Bucket | SKUs | Count |
|---|---|---:|
| CONSISTENT | P104, P110 | **2** |
| ACCEPTABLE_LAG | P101, P108 | **2** |
| WAITING_INITIAL_WITHIN_SLA | P105 | **1** |
| OVERDUE_LAG | P102 | **1** |
| MISSING_OVERDUE | P106 | **1** |
| CONFLICT_VALUE_AT_VERSION | P103, P107 | **2** |
| UNKNOWN_VERSION_AHEAD | P109 | **1** |
| **Total** | | **10** |

There are **2 SKUs confirmed synced to the latest version**; **3 SKUs waiting within allowed window** (two lagging copies holding accurate historical values plus one initial row not yet arrived); **4 SKUs requiring action** (two value conflicts, two overdue lag/missing violations); **1 SKU unable to classify conclusively**.

If building a dashboard showing "rate of matching source and replica," clearly state: **2/10 = 20%** is the proven caught-up rate, **not** the accuracy rate of the whole replica, nor a claim that 80% is conflicting data. Another metric can report **3/10 = 30%** pending within SLA; never fold "pending" into "CONSISTENT" and call all of them synced.

## 5. PostgreSQL Practice: Classifying Differences by Version and SLA

The exercise uses **PostgreSQL** and temporary tables. The dataset is simulated and runs in any test environment without production tables.

### 5.1. Creating Source History and Current Replica

~~~sql
CREATE TEMP TABLE inventory_source_versions (
    sku          text NOT NULL,
    version_no   integer NOT NULL CHECK (version_no >= 1),
    quantity     integer NOT NULL,
    committed_at timestamptz NOT NULL,
    PRIMARY KEY (sku, version_no)
);

CREATE TEMP TABLE inventory_replica (
    sku          text PRIMARY KEY,
    version_no   integer NOT NULL,
    quantity     integer NOT NULL,
    applied_at   timestamptz NOT NULL
);

INSERT INTO inventory_source_versions
    (sku, version_no, quantity, committed_at)
VALUES
    ('P101', 1, 18, TIMESTAMPTZ '2026-11-05 09:30:00+00'),
    ('P101', 2, 15, TIMESTAMPTZ '2026-11-05 09:52:00+00'),
    ('P101', 3, 12, TIMESTAMPTZ '2026-11-05 09:57:00+00'),

    ('P102', 1, 25, TIMESTAMPTZ '2026-11-05 09:38:00+00'),
    ('P102', 2, 20, TIMESTAMPTZ '2026-11-05 09:50:00+00'),

    ('P103', 1, 60, TIMESTAMPTZ '2026-11-05 09:20:00+00'),
    ('P103', 2, 50, TIMESTAMPTZ '2026-11-05 09:30:00+00'),
    ('P103', 3, 45, TIMESTAMPTZ '2026-11-05 09:45:00+00'),
    ('P103', 4, 40, TIMESTAMPTZ '2026-11-05 09:54:00+00'),

    ('P104', 1,  7, TIMESTAMPTZ '2026-11-05 09:40:00+00'),

    ('P105', 1,  8, TIMESTAMPTZ '2026-11-05 09:59:00+00'),

    ('P106', 1, 11, TIMESTAMPTZ '2026-11-05 09:45:00+00'),

    ('P107', 1, 10, TIMESTAMPTZ '2026-11-05 09:20:00+00'),
    ('P107', 2,  6, TIMESTAMPTZ '2026-11-05 09:50:00+00'),
    ('P107', 3,  5, TIMESTAMPTZ '2026-11-05 09:58:00+00'),

    ('P108', 1, 13, TIMESTAMPTZ '2026-11-05 09:45:00+00'),
    ('P108', 2,  9, TIMESTAMPTZ '2026-11-05 09:55:00+00'),

    ('P109', 1, 15, TIMESTAMPTZ '2026-11-05 09:42:00+00'),
    ('P109', 2, 14, TIMESTAMPTZ '2026-11-05 09:49:00+00'),

    ('P110', 1, 33, TIMESTAMPTZ '2026-11-05 09:40:00+00'),
    ('P110', 2, 30, TIMESTAMPTZ '2026-11-05 09:55:00+00');

INSERT INTO inventory_replica
    (sku, version_no, quantity, applied_at)
VALUES
    ('P101', 2,  15, TIMESTAMPTZ '2026-11-05 09:52:30+00'),
    ('P102', 1,  25, TIMESTAMPTZ '2026-11-05 09:40:00+00'),
    ('P103', 4,  44, TIMESTAMPTZ '2026-11-05 09:54:30+00'),
    ('P104', 1,   7, TIMESTAMPTZ '2026-11-05 09:40:30+00'),
    ('P107', 2, 999, TIMESTAMPTZ '2026-11-05 09:50:30+00'),
    ('P108', 1,  13, TIMESTAMPTZ '2026-11-05 09:46:00+00'),
    ('P109', 3,  14, TIMESTAMPTZ '2026-11-05 09:49:30+00'),
    ('P110', 2,  30, TIMESTAMPTZ '2026-11-05 09:55:30+00');
~~~

**P105 and P106 intentionally lack rows in `inventory_replica`.** Pulling data only via INNER JOIN from the replica would make them vanish from measurement. Therefore, the query must start from **the expected source SKU list**.

The sample assumes each SKU has exactly one row per version; constraint checks help illustrate, yet in real systems **landing/raw must retain erroneous, duplicate/conflicting rows** to assess uniqueness and completeness before building canonical sets. You cannot profile solely tables already scrubbed clean by the database.

### 5.2. Selecting Latest by Version, Not by Ingestion Time

~~~sql
SELECT DISTINCT ON (sku)
    sku, version_no, quantity, committed_at
FROM inventory_source_versions
ORDER BY sku, version_no DESC;
~~~

The query selects the latest version by **verified logical sequence**. If versions are not monotonic, get reset on migrations, or multiple writers emit incomparable versions, separate resolution rules are required. `MAX(ingested_at)` **cannot substitute for** a trustworthy version.

### 5.3. Classifying Each SKU's State

Use a fixed evaluation timestamp instead of calling `now()` repeatedly inside long queries. Assume `committed_at` and `applied_at` are trustworthy, normalized to UTC, and the replica accurately represents its declared version.

~~~sql
CREATE TEMP VIEW consistency_assessment AS
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-11-05 10:00:00+00' AS checked_at,
        interval '5 minutes' AS max_lag
),
latest_source AS (
    SELECT DISTINCT ON (sku)
        sku, version_no, quantity, committed_at
    FROM inventory_source_versions
    ORDER BY sku, version_no DESC
),
first_source AS (
    SELECT DISTINCT ON (sku)
        sku, version_no, committed_at
    FROM inventory_source_versions
    ORDER BY sku, version_no ASC
),
joined AS (
    SELECT
        s.sku,
        s.version_no AS latest_version,
        s.quantity AS latest_quantity,
        s.committed_at AS latest_committed_at,
        init.version_no AS first_version,
        init.committed_at AS first_committed_at,
        r.version_no AS replica_version,
        r.quantity AS replica_quantity,
        r.applied_at AS replica_applied_at,
        hist.quantity AS historical_quantity_at_replica_version,
        hist.committed_at AS historical_committed_at_replica_version,
        hist.version_no AS historical_version_found,
        p.checked_at,
        p.max_lag
    FROM latest_source AS s
    JOIN first_source AS init ON init.sku = s.sku
    CROSS JOIN params AS p
    LEFT JOIN inventory_replica AS r
      ON r.sku = s.sku
    LEFT JOIN inventory_source_versions AS hist
      ON hist.sku = r.sku
     AND hist.version_no = r.version_no
)
SELECT
    *,
    checked_at - latest_committed_at AS latest_update_age,
    CASE
        WHEN latest_committed_at > checked_at
          OR first_committed_at > checked_at
          OR replica_applied_at > checked_at
            THEN 'UNKNOWN_TIME_ANOMALY'
        WHEN replica_version IS NULL AND first_version <> 1
            THEN 'UNKNOWN_INITIAL_HISTORY'
        WHEN replica_version IS NULL
          AND checked_at - first_committed_at <= max_lag
            THEN 'WAITING_INITIAL_WITHIN_SLA'
        WHEN replica_version IS NULL
            THEN 'MISSING_OVERDUE'
        WHEN replica_version > latest_version
            THEN 'UNKNOWN_VERSION_AHEAD'
        WHEN historical_version_found IS NULL
            THEN 'UNKNOWN_VERSION_NOT_FOUND'
        WHEN replica_applied_at < historical_committed_at_replica_version
            THEN 'UNKNOWN_TIME_ANOMALY'
        WHEN replica_quantity IS DISTINCT FROM
             historical_quantity_at_replica_version
            THEN 'CONFLICT_VALUE_AT_VERSION'
        WHEN replica_version = latest_version
            THEN 'CONSISTENT'
        WHEN replica_version < latest_version
          AND checked_at - latest_committed_at <= max_lag
            THEN 'ACCEPTABLE_LAG'
        ELSE 'OVERDUE_LAG'
    END AS assessment
FROM joined;
~~~

**Intentional branch ordering:**

1. Time anomalies are classified UNKNOWN before SLA calculation.
2. Absent replica records are evaluated by **initial creation timestamp**; if history lacks version 1 (or verified baseline), return UNKNOWN_INITIAL_HISTORY rather than letting latest updates hide long-missing records.
3. Replicas ahead of the source snapshot require checking source context.
4. **The historical value matching the replica's version** must be found.
5. If values mismatch at that version, record **CONFLICT** even if the source update is still within SLA.
6. If version and value match latest, conclude **CONSISTENT**; if holding accurate older history, use SLA to separate **ACCEPTABLE_LAG/OVERDUE_LAG**.

This query does not measure **completed propagation lag of previously applied updates** nor check version conflicts in source logs beyond the sample table's constraints. Production requires adding those checks per contract.

View classification results:

~~~sql
SELECT
    sku,
    latest_version, latest_quantity,
    replica_version, replica_quantity,
    historical_quantity_at_replica_version,
    latest_update_age,
    assessment
FROM consistency_assessment
ORDER BY sku;
~~~

Expected: P101, P108 = ACCEPTABLE_LAG; P102 = OVERDUE_LAG; P103, P107 = CONFLICT_VALUE_AT_VERSION; P104, P110 = CONSISTENT; P105 = WAITING_INITIAL_WITHIN_SLA; P106 = MISSING_OVERDUE; P109 = UNKNOWN_VERSION_AHEAD.

### 5.4. Aggregating Metrics Without Blurring Meaning

~~~sql
WITH counts AS (
    SELECT
        count(*) AS eligible_skus,
        count(*) FILTER (
            WHERE assessment = 'CONSISTENT'
        ) AS confirmed_current,
        count(*) FILTER (
            WHERE assessment = 'ACCEPTABLE_LAG'
        ) AS accepted_lag,
        count(*) FILTER (
            WHERE assessment = 'WAITING_INITIAL_WITHIN_SLA'
        ) AS initial_waiting,
        count(*) FILTER (
            WHERE assessment = 'OVERDUE_LAG'
        ) AS overdue_lag,
        count(*) FILTER (
            WHERE assessment = 'MISSING_OVERDUE'
        ) AS missing_overdue,
        count(*) FILTER (
            WHERE assessment = 'CONFLICT_VALUE_AT_VERSION'
        ) AS value_conflicts,
        count(*) FILTER (
            WHERE assessment LIKE 'UNKNOWN_%'
        ) AS unknown_cases
    FROM consistency_assessment
)
SELECT *,
    round(
        100.0 * confirmed_current
        / nullif(eligible_skus, 0), 2
    ) AS confirmed_current_pct,
    round(
        100.0 * (accepted_lag + initial_waiting)
        / nullif(eligible_skus, 0), 2
    ) AS pending_within_sla_pct,
    round(
        100.0 * (overdue_lag + missing_overdue)
        / nullif(eligible_skus, 0), 2
    ) AS overdue_pct,
    round(
        100.0 * value_conflicts
        / nullif(eligible_skus, 0), 2
    ) AS conflict_pct
FROM counts;
~~~

Expected output:

| SKUs | Caught Up | Acceptable Lag | Initial Wait Within SLA | Overdue Lag | Overdue Missing | Conflict | Unknown |
|---:|---:|---:|---:|---:|---:|---:|---:|
| **10** | **2** | **2** | **1** | **1** | **1** | **2** | **1** |

Rates: **confirmed_current = 20%**, **pending_within_sla = 30%**, **overdue = 20%**, **conflict = 20%**, **unknown = 10%**. They sum to 100% because each SKU in the example falls into **exactly one bucket**.

Invariant check:

~~~text
Eligible = Confirmed current
         + Accepted lag + Initial waiting
         + Overdue lag + Missing overdue
         + Value conflicts + Unknown

10 = 2 + 2 + 1 + 1 + 1 + 2 + 1
~~~

If a bucket goes uncounted, or one SKU appears in multiple buckets, the sum will break. That is a **measurement-system bug** requiring correction before decision-making.

**Do not treat the 20% CONSISTENT rate as replica "accuracy."** It merely means 2/10 SKUs are proven at **the right latest version and value** at evaluation time. Absolute inventory accuracy still requires physical/business verification if the authoritative source itself can err.

### 5.5. Alert Query by Root Cause

~~~sql
SELECT
    sku,
    assessment,
    latest_version,
    replica_version,
    latest_committed_at,
    replica_applied_at,
    latest_update_age
FROM consistency_assessment
WHERE assessment IN (
        'OVERDUE_LAG',
        'MISSING_OVERDUE',
        'CONFLICT_VALUE_AT_VERSION'
    )
ORDER BY assessment, sku;
~~~

Alert output includes **P102, P103, P106, P107**. Route by type:

- **P102:** inspect connector, queue, offsets, version 2 event, consumer status, and DLQ.
- **P106:** investigate why **no replica record exists at all** for the SKU; check initial load, filters, and source manifests.
- **P103:** same version 4 yet wrong value; compare raw event, mapping, out-of-band direct edits, or cache bugs.
- **P107:** replica at version 2 yet value disagrees with **source version 2**; this error is not excused by version 3 still being inside SLA.

`ACCEPTABLE_LAG` and `WAITING_INITIAL_WITHIN_SLA` still require monitoring. If subsequent evaluations still fail to converge, they transition to `OVERDUE` or `MISSING_OVERDUE`; never treat "waiting within SLA" as a terminal state.

### 5.6. Checking Segment Drift and Expected Populations

The query above starts from `latest_source`, counting **10 source SKUs present in the log**. If a required SKU **does not appear in the source log itself**, it vanishes from the denominator.

When a data product requires full SKU/warehouse/date coverage, add an **independent registry or manifest** such as:

~~~sql
-- Suppose a mandatory SKU registry table exists from master catalog:
-- SELECT c.sku, s.version_no
-- FROM required_inventory_skus AS c
-- LEFT JOIN latest_source AS s USING (sku);
~~~

Do not fabricate mock tables in the example. In production, the registry must be defined by data owners with effective dates, activation status, and scope rules. Cases lacking an authoritative source or comparable versions must return **UNKNOWN**, never self-claiming 100% consistency.

## 6. Java 17 Practice: Matching SQL Classification Logic

A Java service may receive **source latest**, historical version list, and replica state from connectors. Ensure identical snapshots, SLAs, and classification rules as SQL.

The code below uses `Instant` and `Duration`, avoiding guessing timezones from local strings. Compare only records **whose keys and versions are verified**. Quantity is an integer for the example; monetary amounts or prices require `BigDecimal` and approved rounding rules.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.Comparator;
import java.util.Map;
import java.util.Objects;

public final class InventoryConsistencyInspector {
    public record SourceVersion(
        String sku, int version, long quantity, Instant committedAt
    ) {}

    public record ReplicaState(
        String sku, int version, long quantity, Instant appliedAt
    ) {}

    public enum Verdict {
        CONSISTENT,
        ACCEPTABLE_LAG,
        WAITING_INITIAL_WITHIN_SLA,
        OVERDUE_LAG,
        MISSING_OVERDUE,
        CONFLICT_VALUE_AT_VERSION,
        UNKNOWN_VERSION_AHEAD,
        UNKNOWN_VERSION_NOT_FOUND,
        UNKNOWN_INITIAL_HISTORY,
        UNKNOWN_TIME_ANOMALY
    }

    public static Verdict assess(
            SourceVersion latest,
            Map<Integer, SourceVersion> sourceHistory,
            ReplicaState replica,
            Instant checkedAt,
            Duration maxLag) {

        Objects.requireNonNull(latest, "latest");
        Objects.requireNonNull(sourceHistory, "sourceHistory");
        Objects.requireNonNull(checkedAt, "checkedAt");
        Objects.requireNonNull(maxLag, "maxLag");

        if (maxLag.isNegative()) {
            throw new IllegalArgumentException("SLA cannot be negative");
        }
        if (latest.sku() == null || latest.committedAt() == null) {
            throw new IllegalArgumentException("Missing SKU/commit time");
        }

        if (latest.committedAt().isAfter(checkedAt)
                || (replica != null
                    && (replica.appliedAt() == null
                        || replica.appliedAt().isAfter(checkedAt)))) {
            return Verdict.UNKNOWN_TIME_ANOMALY;
        }

        Duration pendingAge =
            Duration.between(latest.committedAt(), checkedAt);

        if (replica == null) {
            SourceVersion first = sourceHistory.values().stream()
                .filter(v -> v != null && latest.sku().equals(v.sku()))
                .min(Comparator.comparingInt(SourceVersion::version))
                .orElse(null);
            // Lesson assumes version 1 is the initial creation event.
            // Production may use a verified bootstrap milestone.
            if (first == null || first.version() != 1
                    || first.committedAt() == null) {
                return Verdict.UNKNOWN_INITIAL_HISTORY;
            }
            if (first.committedAt().isAfter(checkedAt)) {
                return Verdict.UNKNOWN_TIME_ANOMALY;
            }
            Duration initialAge =
                Duration.between(first.committedAt(), checkedAt);
            return initialAge.compareTo(maxLag) <= 0
                ? Verdict.WAITING_INITIAL_WITHIN_SLA
                : Verdict.MISSING_OVERDUE;
        }

        if (!latest.sku().equals(replica.sku())) {
            throw new IllegalArgumentException(
                "Joined mismatched source/replica SKUs");
        }

        if (replica.version() > latest.version()) {
            return Verdict.UNKNOWN_VERSION_AHEAD;
        }

        SourceVersion corresponding = sourceHistory.get(replica.version());
        if (corresponding == null) {
            return Verdict.UNKNOWN_VERSION_NOT_FOUND;
        }
        if (!latest.sku().equals(corresponding.sku())
                || corresponding.version() != replica.version()) {
            throw new IllegalArgumentException(
                "Source history SKU/version mismatch");
        }
        if (corresponding.committedAt() == null
                || replica.appliedAt().isBefore(corresponding.committedAt())) {
            return Verdict.UNKNOWN_TIME_ANOMALY;
        }

        if (replica.quantity() != corresponding.quantity()) {
            return Verdict.CONFLICT_VALUE_AT_VERSION;
        }

        if (replica.version() == latest.version()) {
            return Verdict.CONSISTENT;
        }

        return pendingAge.compareTo(maxLag) <= 0
            ? Verdict.ACCEPTABLE_LAG
            : Verdict.OVERDUE_LAG;
    }

    public static void main(String[] args) {
        Instant checked = Instant.parse("2026-11-05T10:00:00Z");
        Duration sla = Duration.ofMinutes(5);

        // P101: 3 min late yet v2 quantity matches history.
        SourceVersion latest101 = new SourceVersion(
            "P101", 3, 12, Instant.parse("2026-11-05T09:57:00Z"));
        SourceVersion old101 = new SourceVersion(
            "P101", 2, 15, Instant.parse("2026-11-05T09:52:00Z"));
        ReplicaState rep101 = new ReplicaState(
            "P101", 2, 15, Instant.parse("2026-11-05T09:52:30Z"));

        Verdict p101 = assess(
            latest101, Map.of(2, old101, 3, latest101),
            rep101, checked, sla);
        if (p101 != Verdict.ACCEPTABLE_LAG) {
            throw new AssertionError("P101 must be ACCEPTABLE_LAG");
        }

        // P103: same v4 yet differing values; not lag.
        SourceVersion latest103 = new SourceVersion(
            "P103", 4, 40, Instant.parse("2026-11-05T09:54:00Z"));
        ReplicaState rep103 = new ReplicaState(
            "P103", 4, 44, Instant.parse("2026-11-05T09:54:30Z"));

        Verdict p103 = assess(
            latest103, Map.of(4, latest103),
            rep103, checked, sla);
        if (p103 != Verdict.CONFLICT_VALUE_AT_VERSION) {
            throw new AssertionError("P103 must be CONFLICT");
        }

        // P102: v1 value matches history yet source committed v2 10 min ago.
        SourceVersion latest102 = new SourceVersion(
            "P102", 2, 20, Instant.parse("2026-11-05T09:50:00Z"));
        SourceVersion old102 = new SourceVersion(
            "P102", 1, 25, Instant.parse("2026-11-05T09:38:00Z"));
        ReplicaState rep102 = new ReplicaState(
            "P102", 1, 25, Instant.parse("2026-11-05T09:40:00Z"));

        Verdict p102 = assess(
            latest102, Map.of(1, old102, 2, latest102),
            rep102, checked, sla);
        if (p102 != Verdict.OVERDUE_LAG) {
            throw new AssertionError("P102 must be OVERDUE_LAG");
        }

        // P105 first appeared in source 1 min ago, no replica yet.
        SourceVersion first105 = new SourceVersion(
            "P105", 1, 8, Instant.parse("2026-11-05T09:59:00Z"));
        Verdict p105 = assess(
            first105, Map.of(1, first105), null, checked, sla);
        if (p105 != Verdict.WAITING_INITIAL_WITHIN_SLA) {
            throw new AssertionError("P105 must be WAITING_INITIAL_WITHIN_SLA");
        }

        // P106 present in source 15 min ago without replica: past SLA.
        SourceVersion first106 = new SourceVersion(
            "P106", 1, 11, Instant.parse("2026-11-05T09:45:00Z"));
        Verdict p106 = assess(
            first106, Map.of(1, first106), null, checked, sla);
        if (p106 != Verdict.MISSING_OVERDUE) {
            throw new AssertionError("P106 must be MISSING_OVERDUE");
        }

        System.out.println("P101=" + p101);
        System.out.println("P103=" + p103);
        System.out.println("P102=" + p102);
        System.out.println("P105=" + p105);
        System.out.println("P106=" + p106);
    }
}
~~~

Expected output when executed:

~~~text
P101=ACCEPTABLE_LAG
P103=CONFLICT_VALUE_AT_VERSION
P102=OVERDUE_LAG
P105=WAITING_INITIAL_WITHIN_SLA
P106=MISSING_OVERDUE
~~~

**Limitations to keep in mind:**

- This method assumes `sourceHistory` is authoritative for the exact SKU and version; integrity and **non-resetting versions** must be verified.
- It does not detect all raw-log version conflicts, duplicate events, or stream gaps. Those must be caught during profiling/ingestion.
- A SKU may span multiple warehouses or tenants. If SKU is not globally unique, **the key must be `(warehouse_id, sku)`** or the appropriate composite key, not just the SKU string.
- The SLA measures from latest commit to check time for lagging copies, not propagation latency of every historical event.
- Clocks, `source_committed_at`, `replica_applied_at`, and snapshots must be reliable. Otherwise classify as UNKNOWN per policy rather than taking timestamp differences and returning PASS.
- For high-consequence decisions, **ACCEPTABLE_LAG does not equal latest data**. Services must query authoritative sources or enforce read-your-writes/stronger consistency when needed.

## 7. When Multiple Update Sources or Complex Sync Models Exist

The examples above assume **one authoritative source** and **monotonically increasing versions** per SKU. Many real systems have multiple writers and more complex temporal relationships.

### 7.1. Situations Where a Simple Version Number Is Insufficient

- Two systems both write prices/customer settings with no single owner.
- Data traverses multiple CDC and transform pipelines, each with distinct offsets or batch IDs.
- One system aggregates daily while another logs minute-level events.
- A table is partitioned by tenant, with tenants holding independent versions.
- Updates arrive out of order, retry after target wrote a newer version, or replay during backfills.
- Source updates values by **valid time** (when business change takes effect) differently from **transaction time** (when system recorded it).

In such cases, you must:

1. Establish **an authoritative source per attribute** or conflict resolution rules.
2. Define **entity keys** and cross-version mappings.
3. Use **event IDs/aggregate versions** or vector clocks/causal metadata when concurrent updates truly must be tracked; never assume a larger timestamp automatically means right.
4. Separate **business-effective state** from **system-ingested state**.
5. Persist **version, source, timestamp, lineage, and application-order** evidence so operators can reconstruct events.

**Timestamp-based last-write-wins (LWW)** can be an approved policy, yet with skewed clocks or non-causal sources it can drop valid updates. Never adopt LWW as a default conflict resolver for high-risk data.

### 7.2. Out-of-Order Events and Replays

A replica that already applied version 6 receives an event for version 5. Handling depends on update type:

- **Full-state update:** can ignore the older version if the newer version is verified and source rules guarantee ordering.
- **Delta event:** cannot always ignore version 5; if v6 is a delta depending on v5, missing v5 corrupts state. Sequence gap detection, buffering, replay, and checkpoints are needed.
- **Idempotency:** identical `event_id` with identical payload must not apply side effects repeatedly; identical `event_id` with differing payloads must raise a conflict.
- **Snapshot bootstrap:** a signed snapshot at version 100 can replace replaying 1–99 if the contract verifies snapshot completeness and consistency.

Never run unconditional **`INSERT ... ON CONFLICT UPDATE`** overwriting higher versions with lower versions. When upserting, version checks, event rules, and transaction semantics must be explicitly designed.

## 8. Meaningfully Measuring Consistency and Latency

A DQ dashboard should store **separate metrics**, avoiding calling every discrepancy "inconsistent."

| Metric | Suggested Numerator / Denominator | Interpretation |
|---|---|---|
| **Confirmed-current rate** | SKUs whose replica matches latest source in both version and value / all eligible SKUs | Caught up and matching in reconciliation snapshot |
| **Acceptable-lag rate** | SKUs holding accurate value at old version with latest within SLA / eligible SKUs | Lagging yet not overdue |
| **Initial-wait rate** | SKUs lacking replica yet newly created within SLA and permitted by contract / eligible SKUs | No data yet; do not treat as valid for use |
| **Overdue replication rate** | SKUs lagging or missing past SLA / eligible SKUs | Operational replication defect |
| **Same-version conflict rate** | SKUs with wrong value at a known source version / eligible SKUs | Contradiction requiring investigation |
| **Unknown rate** | SKUs lacking sufficient history/version/timestamp/authority / eligible SKUs | Level of missing evidence |
| **Applied propagation latency** | Quantiles of `applied_at − committed_at` for applied same-version events | Actual latency of completed updates |
| **Missing event/sequence gap rate** | Entities/streams with dropped versions or events / verification set | Reconstructibility and convergence |
| **Quarantine/backfill count** | Defective records, recovered records, successful replays | Incident resolution effectiveness |

To measure **consistency of existing replicas**, the denominator can be **SKUs with both replica and sufficient source history**; yet **concurrently report coverage** across all expected SKUs. Filtering solely to rows present on both sides makes P105/P106 defects disappear and artificially inflates rates.

All reports must include **scope, source, grain, rule_version, window, checked_at, watermark, P/F/UNKNOWN counts, and units**. When D=0, the rate is **N/A**, not 100%.

### 8.1. Do Not Confuse Measured Lag with Checkpoints

Suppose an event committed at 09:58 and is absent in the replica at 10:00. Pending event age is **2 minutes**; with a 5-minute SLA, not yet overdue. Still absent at 10:06, age is **8 minutes** and must alert.

If applied at 10:04, completed propagation lag is **6 minutes**, meaning **an SLA breach** even though a check at 10:05 finds version and value caught up. Persist **event application history**, not just current snapshots, to catch breaches that self-healed prior to polling.

### 8.2. Event Windows and Late Data

- Evaluate by **event time** to determine which updates belong to the business window.
- Use **ingestion/applied time** to detect delayed replication.
- Use **checked_at** as the check timestamp to compute current waiting age.
- Use **watermarks/grace periods** to separate records within allowed lateness from overdue records.
- For provisional outputs, save **PROVISIONAL**. After backfilling or confirming window close, emit **FINAL** or revisions; never silently overwrite history.

Without source heartbeats/manifests, an idle replica **can look like "no new updates."** Track **source activity, connector health, last successful batch, and expected entity coverage** so you never conclude "everything is consistent" merely from seeing zero events.

## 9. Anomaly Detection and Pipeline Response

~~~mermaid
flowchart TD
    A["Authoritative source<br/>event/version/commit time"] --> B["Raw + source manifest"]
    B --> C["CDC / queue / transform"]
    C --> D["Replica / data product"]
    B --> E["Reconcile latest and per-version history"]
    D --> E
    E --> F{"Classify by version, value, and SLA"}
    F -->|CONSISTENT| G["Serve appropriate consumers"]
    F -->|ACCEPTABLE_LAG| H["Monitor until caught up"]
    F -->|OVERDUE / MISSING| I["Alert + inspect pipeline"]
    F -->|CONFLICT| J["Quarantine + investigate values"]
    F -->|UNKNOWN| K["Supply evidence/authority"]
    I --> L["Idempotent replay/backfill"]
    J --> L
    K --> L
    L --> E
~~~

### 9.1. Classifying Error Codes by Actionability

| Code | Suggested Root Cause | Action |
|---|---|---|
| ACCEPTABLE_LAG | Queue within SLA | Do not label conflict; continue monitoring convergence |
| OVERDUE_LAG | Consumer stalled, backlog, offset error, DLQ | Inspect connector, checkpoint, replay, and freshness |
| MISSING_OVERDUE | Bootstrap missed SKU, wrong filter, lost event | Reconcile manifest, backfill missing keys |
| CONFLICT_VALUE_AT_VERSION | Bad mapping, buggy upsert, manual edit, wrong join key | Quarantine and compare raw/source version/target; do not force-overwrite |
| UNKNOWN_VERSION_AHEAD | Stale source snapshot, replica pointing to wrong environment | Align capture timestamps, verify lineage/version |
| UNKNOWN_VERSION_NOT_FOUND | Truncated history, missing reference source | Fetch authoritative snapshot at matching version |
| UNKNOWN_TIME_ANOMALY | Clock skew, wrong timezone, mis-mapped event time | Inspect clocks and timestamp semantics |
| DUPLICATE_OR_CONFLICTING_EVENT | Retries, duplicate keys, multiple writers | Deduplicate by `event_id` without losing conflict evidence |
| UNKNOWN_AUTHORITY | Two systems claim to be source of truth | Establish ownership and resolution rules before concluding |

Quarantine records must keep **raw event or reference**, entity key, version, `committed_at`, `applied_at`, `checked_at`, error code, `rule_version`, `source_service`, and remediation status. For sensitive data, avoid exposing raw values in unrestricted logs.

### 9.2. Risk-Based Action Policies

| Consumer | Should It Use an ACCEPTABLE_LAG Replica? | Reason |
|---|---|---|
| Multi-day trend summary dashboard | Possible, if freshness and scope are disclosed | A few minutes of lag rarely alters decisions |
| Low-stock alerts | Depends on SLA, safety buffer, and alert thresholds | Discrepancies of a few units can affect operations |
| Sale confirmation when SKU stock = 1 | Usually requires querying authoritative source or stronger reservation consistency | Prevents overselling |
| Payment reconciliation, refunds, security | Requires strict dedicated criteria; may need blocking on UNKNOWN | Lag and mismatch carry severe consequences |
| Unfinalized analytics table | Can publish PROVISIONAL with clear watermark | Readers know results are incomplete |

Never enforce one technical threshold for every data consumer. One team accepting 5-minute lag does not prove the data is accurate or fresh enough for another action.

## 10. Practice Exercises

### Exercise 1 — Distinguishing Conflicts from Lag

At 10:00 UTC, source version 8 = 120 committed at 09:58; replica is still version 7 = 130. Source history confirms version 7 = 130. SLA is 5 minutes. Classify and explain what has **not yet** been proven.

### Exercise 2 — Replica Wrong Even at an Old Version

Source version 5 = 40 committed at 09:59; replica version 4 = **999**. Source history version 4 = **42**. SLA is 10 minutes. Is this ACCEPTABLE_LAG or CONFLICT? Why does the recent update time not excuse the defect?

### Exercise 3 — Reading the 10-SKU Dataset

Using Section 4's example, compute counts and percentages for:

1. Proven caught up to latest version.
2. Pending within SLA (both accurate older copies and unarrived initial records).
3. Overdue past sync SLA (including missing records).
4. Conflicting at a version with reference history.
5. UNKNOWN.

### Exercise 4 — Actual Latency vs. Pending Update Age

Source commits v12 at 10:00. Replica applies v12 at 10:07. SLA is 5 minutes. A check at 10:04 does not see v12; a check at 10:08 sees v12 with the right value. State the verdict of each check and the conclusion for completed propagation lag.

### Exercise 5 — Stale Source Snapshot

Replica shows version 12 while source snapshot only shows version 11. Someone proposes flagging "replica is wrong because its version exceeds source." How do you refute this and what evidence is needed?

### Exercise 6 — Multi-Replica Sync Model

A customer's address is updated at source A, then source B edits the same address while disconnected. Both carry `updated_at` yet clocks are unsynced. Can you use "largest timestamp wins"? Propose steps to establish authority, versions, causal metadata, and conflict handling.

### Exercise 7 — Designing Metrics for a Real Pipeline

Design at least three separate metrics: **same-version consistency**, **replication SLA**, and **unknown history coverage**. Each metric must specify grain, scope, numerator/denominator, threshold, source, owner, action, and history retention.

### Suggested Answers

1. **ACCEPTABLE_LAG**: old copy accurately matches version 7; latest commit is only 2 minutes old, within SLA. Does not prove replica caught up or is fresh enough for every decision.
2. **CONFLICT_VALUE_AT_VERSION**: replica claims version 4 yet holds 999 vs ground truth version 4 = 42. The SLA window only permits *accurate older* copies, never wrong values at the same version.
3. CONSISTENT **2/10 = 20%**; pending within SLA **3/10 = 30%**; overdue **2/10 = 20%**; conflict **2/10 = 20%**; unknown **1/10 = 10%**. Pending within SLA must not be called "updated."
4. At 10:04, unarrived copy is still within SLA (**4 minutes**). At 10:08, it caught up with the right value (**CONSISTENT**), yet historical propagation lag was **7 minutes > 5 minutes**, so that update **breached SLA**. Current snapshots do not replace latency history.
5. This is **UNKNOWN_VERSION_AHEAD** until verifying whether the source snapshot is complete, versions share a namespace, environment/tenant/migration changed, log history, and capture timestamps on both sides.
6. Never default to LWW with skewed clocks. Establish attribute authority/merge rules, versions or causal metadata, change logs, and audited conflict resolution workflows.
7. Examples: `SAME_VERSION_VALUE_CONSISTENCY` = entities matching value at verified version / entities with both replica and matching source history; `REPLICATION_SLA_BREACH` = entities past SLA / entities expected to sync in period; `UNKNOWN_HISTORY_RATE` = entities lacking version/authority evidence / entities to reconcile. Concurrently report coverage over all expected entities to avoid shrinking denominators.

## 11. Project Application Checklist

- [ ] Identified **consumers, decisions, and tolerable lag**, without applying one SLA everywhere.
- [ ] Established **authoritative source**, right entity keys/grain, and registry of expected entities.
- [ ] Established **trustworthy versions/sequences** and ways to catch resets, gaps, duplicates, and out-of-order events.
- [ ] Separated **event time, commit time, applied time, checked_at**, and timezones.
- [ ] Verified **value at the replica's exact version** before labeling lag or conflict.
- [ ] Defined distinct labels **CONSISTENT, ACCEPTABLE_LAG, WAITING, OVERDUE, MISSING, CONFLICT, UNKNOWN**.
- [ ] Never treated **within-SLA** as proof the replica caught up or fits decisions needing latest data.
- [ ] Defined clear **SLA and boundary operators** (e.g., **≤ 5 minutes** is within limit).
- [ ] Tracked **completed propagation lag** alongside **pending update age** without mixing the two measurements.
- [ ] Included **P/F/UNKNOWN, denominators, missing counts, source coverage, and snapshot lineage**.
- [ ] Validated **quarantine, replay, idempotency, watermarks, late arrivals** without losing history.
- [ ] Defined **rule versions, metric history, owners, thresholds, and actions** on violations or missing evidence.
- [ ] Noted that **consistency does not replace accuracy, validity, completeness, or timeliness**.

**Conclusion:** Distinguishing data conflicts from acceptable replication lag demands **comparing the right entity, right version, right point in time, and right authoritative source**. A replica holding an accurate historical value while catching up can wait within SLA, whereas a replica holding a wrong value at the very version it declares is a conflict requiring remediation even if the latest update just happened. Combining source history, SQL/Java reconciliation, distinct metrics for lag/conflict/UNKNOWN, and pipeline monitoring lets DATA_QUALITY teams avoid false alarms without missing discrepancies that threaten business decisions.
