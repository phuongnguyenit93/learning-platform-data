# Selecting Representative Records with Window Functions

## Learning Objectives

After completing this lesson, learners can:

1. Explain how a **representative record** differs from the **first record in a query result** and from a **business-authoritative record**.
2. Correctly identify **grain, namespace/tenant, source version, cutoff time (as-of), validity conditions, authoritative source, and priority order** before using window functions.
3. Write PostgreSQL queries with `ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)` to generate **ranked candidates**, preserving all raw emissions and evidence of unselected rows.
4. Distinguish `ROW_NUMBER`, `RANK`, `DENSE_RANK`, `FIRST_VALUE`, `LAST_VALUE`, `LAG`, and `LEAD`; understand when these functions **do not** replace deduplication or conflict checks.
5. Design a **deterministic tie-breaker** without confusing a stable technical order with business proof that a version is correct.
6. Handle **retries, same-version conflicts, cross-source precedence, late/future events, CDC DELETE/tombstones, and NULLs**, without mistakenly dropping valid historical records.
7. Use **CTEs, audit tables, bidirectional manifests, and release gates** to separate candidate representatives, approved current rows, withheld conflicts, and logical deletions.
8. Optimize window functions on large datasets using **composite indexes, pre-ranking filters, incremental/current-state architecture, and EXPLAIN**, without trading source integrity or quality for latency.
9. Use Java 17 to simulate the representative selection ordering policy and independently verify SQL results within the fixture scope.
10. Design **regression tests, SQL exercises, and DQ metrics** to detect gaps caused by wrong grouping, non-deterministic ordering, insufficient data, or masking errors with `DISTINCT`.

**Learning context:** This is a standalone lesson in the **SQL Implementation** chapter of the **DATA_QUALITY** module. The module focuses on evaluating data across six dimensions—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**—and practicing profiling, rules/metrics, anomaly detection, error-record handling, and pipeline monitoring with **SQL and Java**. Selecting a representative record is a common operation before building a current-state table, report, or join, but if chosen arbitrarily, a syntactically valid query can **hide bad data**.

> **Core principle:** `ROW_NUMBER()=1` only returns one row per partition **according to the order you define**. It does not assert that the row matches source truth, does not prove the input set is complete, and does not resolve conflicts when multiple rows share the same business position. Always **define the selection policy – check errors within the group – record evidence – then evaluate for publication**.

**Scope:** SQL code uses **PostgreSQL**; Java code uses **JDK 17**. Data, source names, timestamps, priority levels, and thresholds in this lesson are **synthetic fixtures**, not rules permitted to be applied directly to source contracts or company policies. The classification and approval statements only **simulate decisions** and do not update production systems.

## 1. What set does a “representative” actually represent?

Consider a staging table with multiple emissions for the same order:

```text
TENANT-A / O-101 / ERP / V1 / amount 12,000 cents
TENANT-A / O-101 / ERP / V2 / amount 12,500 cents
```

If the product **stores version history**, both are valid records. If the product represents **current state** (*current-state*), a single V2 record may be needed when the source allows V2 to replace V1. If the Dec 08 report is built **as-of before V2 took effect**, V1 remains the right representative for that point-in-time report.

You cannot answer “select the latest row” before knowing:

- Is the **grouping key** `(tenant,order_id)` or `(tenant,order_id,source_version)`?
- Are the inputs **source events**, delivery retries, or pipeline recomputations?
- Which source holds **authority** when both ERP and a partner send data?
- Is the “latest” order based on **source revision, event time, effective time, ingestion time**, or **ingestion ID**?
- Are there **DELETE/tombstone** records and records arriving after the cutoff?
- Do all rows in the group share the same business values, or is there a conflict?
- Is a representative used for **inspection**, or is it already qualified for the final published dataset?

### 1.1. Four types of “representative records”

| Type | Example | Auto-publishable? |
| --- | --- | --- |
| **Diagnostic exemplar** | An arbitrary row to display a duplicate group | No; for investigation |
| **Technical deterministic representative** | First row by a total `ORDER BY` | Not yet; stability does not prove correctness |
| **Business-selected candidate** | Record from authoritative source, latest valid version | Requires rule/coverage/conflict gates |
| **Approved published representative** | Candidate passing DQ and approval, with lineage recorded | Possible per policy, if all gates pass |

The system must explicitly record the status of each type. A SQL query returning one row **does not automatically make it an approved record**.

### 1.2. Do not delete raw evidence when you need a current view

```mermaid
flowchart LR
    A["Immutable raw emissions + expected manifest"] --> B["Key / schema / time validation"]
    B --> C["Source precedence + ranking policy"]
    C --> D["ROW_NUMBER candidates"]
    C --> E["Top-tier conflict & retry audit"]
    D --> F{"Completeness / conflict / delete gates"}
    E --> F
    F -->|"Approved current UPSERT"| G["Versioned current-state publish"]
    F -->|"Latest approved DELETE"| H["Tombstone, no active row"]
    F -->|"Conflict / incomplete"| I["Withhold + restricted evidence"]
    G --> J["DQ metrics, lineage & monitoring"]
    H --> J
    I --> J
```

Do not use `DELETE FROM raw WHERE row_number>1` as a “cleanup” method, because it can erase **retry traces, source corrections, and conflict evidence**. A derived current table is **a versioned projection** of the raw ledger.

## 2. What do window functions do in PostgreSQL?

Window functions compute results across related rows **without collapsing them into a single row like `GROUP BY`**:

```sql
SELECT
    tenant_id,
    raw_order_id,
    source_revision,
    source_event_at,
    ROW_NUMBER() OVER (
        PARTITION BY tenant_id,raw_order_id
        ORDER BY source_revision DESC,source_event_at DESC
    ) AS rn
FROM example_events;
```

This snippet is a **syntax example** on a hypothetical table `example_events`; the actual fixture is created in later sections. `PARTITION BY` defines the group, and `ORDER BY` defines the order **within each group**.

### 2.1. Comparing ranking functions

Suppose a group has three rows with priority scores `(90,90,80)`:

| Score | `ROW_NUMBER()` | `RANK()` | `DENSE_RANK()` |
| ---: | ---: | ---: | ---: |
| 90 | 1 | 1 | 1 |
| 90 | 2 | 1 | 1 |
| 80 | 3 | 3 | 2 |

- `ROW_NUMBER` always assigns **a distinct number** to each row, but if `ORDER BY` does not disambiguate the two rows with score 90, **which row gets 1 is not guaranteed to be stable**.
- `RANK` keeps equal ranks for ties and skips ranks after a tie (`1,1,3`).
- `DENSE_RANK` keeps ties and does not skip ranks (`1,1,2`).

**Do not use `RANK=1` if you need exactly one row**, because ties can return multiple rows. **Do not use `ROW_NUMBER=1` to mask a tie** when the contents of two rows conflict.

### 2.2. Ordering inside `OVER` is not the query output order

```sql
SELECT
    tenant_id,raw_order_id,
    ROW_NUMBER() OVER (
        PARTITION BY tenant_id
        ORDER BY raw_order_id
    ) AS rn
FROM example_events
ORDER BY tenant_id DESC,rn ASC;
```

`ORDER BY` inside `OVER` serves the window calculation; the outermost `ORDER BY` determines the **display order** of the result. Never infer from physical row placement, `INSERT` order, or index scans that rows will be stable without an outer `ORDER BY`.

### 2.3. Do not place a window function directly in the same-level `WHERE`

Incorrect in PostgreSQL:

```sql
-- Incorrect: window functions cannot be used directly in WHERE.
SELECT *
FROM example_events
WHERE ROW_NUMBER() OVER (
    PARTITION BY tenant_id,raw_order_id
    ORDER BY source_revision DESC
)=1;
```

Correct using a CTE:

```sql
WITH ranked AS (
    SELECT e.*,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id,raw_order_id
            ORDER BY source_revision DESC,source_event_at DESC
        ) AS rn
    FROM example_events AS e
)
SELECT *
FROM ranked
WHERE rn=1;
```

PostgreSQL does not support the `QUALIFY` syntax found in some other DBMSs; when reading documentation from other engines, use a **CTE/subquery** or the confirmed dialect.

## 3. Partition key (PARTITION BY) is a data contract

For example, the same code `O-100` exists in both TENANT-A and TENANT-B. If you partition only by `raw_order_id`:

```sql
ROW_NUMBER() OVER (
    PARTITION BY raw_order_id
    ORDER BY source_revision DESC
)
```

you may select **one tenant and drop the other**. This is a severe completeness and data-boundary defect, not merely a performance bug.

### 3.1. Three commonly confused grains

| Product | Grouping key | Purpose |
| --- | --- | --- |
| Event delivery dedup | `tenant,source_system,source_event_id` | Merge only identical replayed events |
| Immutable version ledger | `tenant,canonical_order_id,source_system,source_revision` | One source version, detect same-version conflicts |
| Current-state logical order | `tenant,canonical_order_id` | Select current record/tombstone per policy |

**You cannot choose a single `PARTITION BY` for all three.** Selecting the current grain and deleting every `rn>1` in raw can erase versions needed for audits and create retention/incident liabilities.

### 3.2. When keys are insufficient, do not guess a representative

`NULL`, whitespace strings, placeholder `N/A`, or unverified keys:

```text
raw_order_id = NULL
canonical_order_id = NULL
evaluation_state = INVALID_KEY / UNKNOWN
```

Do not group all `NULL` values into one partition and call the first row the “representative order”. **Validate key validity before running ranking**, record unselectable groups separately, and track coverage.

### 3.3. Versioned canonicalization

In the fixture, simple normalization `NULLIF(BTRIM(raw_order_id),'')` under rule `trim-v1` is assumed to be approved by the business owner. **Do not automatically strip Unicode diacritics, remove leading zeros, lowercase, or alter hyphens** without checking impact. Normalization can collapse two distinct raw keys into one canonical key; you must store **raw values + rule version + collision evidence**.

## 4. Ranking policy: which source, version, and time take precedence?

### 4.1. Do not use “latest arrival / ID order” as a substitute for business authority

An illustrative example:

```text
TENANT-A / O-103
PARTNER revision 5, amount 30,000 cents
ERP     revision 4, amount 31,000 cents
```

If the contract specifies **ERP is authoritative** for amount, comparing `revision` across two sources **that do not share a sequence namespace** and picking PARTNER V5 is wrong. Sample selection policy:

1. Only records **with valid keys, source event time, and validity**, effective at or before the cutoff.
2. **More authoritative source** first (`ERP` rank 1, `PARTNER` rank 2) per policy version.
3. Within the **same source**, select the higher `source_revision`.
4. If still in the same tier, consider `effective_at` and `source_event_at` per agreed semantics.
5. Only after **top-tier content has no conflict**, use `ingested_at` and `row_id` to pick a deterministic exemplar.

This specific ordering is a **simulated contract**, not a universally right choice for every pipeline. A source authority rank can vary across fields, datasets, and effective periods; authoritative metadata is required.

### 4.2. Why `ORDER BY ingested_at DESC` is error-prone

`ingested_at` is when the pipeline **received** the record, not when the source modified it. A retry of an old event arriving on the 10th may be later than a newer correction, yet it **is not a newer source**. Similarly, `MAX(source_revision)` across ERP/PARTNER can be meaningless. Use **source authority + version within source + effective/as-of policy**, while ingest time is usually only a technical tie-breaker or freshness signal.

### 4.3. A total order is needed for reproducibility, not to accept conflicts

Example:

```sql
ORDER BY
    source_priority ASC,
    source_revision DESC,
    effective_at DESC,
    source_event_at DESC NULLS LAST,
    ingested_at ASC,
    row_id ASC
```

When `row_id` is unique in the evaluation snapshot, this is a **total technical order**. If two top-tier rows have different amounts, `rn=1` is still just **an arbitrary row picked at an unresolved business point**, even if the choice is stable across two runs. You must **withhold** it or apply an evidenced correction/authority policy.

### 4.4. DELETE status must not be deprioritized just because amount is missing

A CDC V2 tombstone has `operation='DELETE'` and `amount_cents=NULL`. If a query prioritizes `amount IS NOT NULL` or `operation='UPSERT'` ahead of source revision, it can mistakenly pick V1 and **resurrect a deleted order**. Valid tombstones must participate in ranking by version/effective policy like any other event, and then apply the “no active row” projection if they win.

## 5. Running fixture: 19 emissions, 10 logical orders

Assume the data product stores **current order state** for two tenants. Fixed evaluation milestone:

```text
evaluation_as_of = 2026-12-10T12:00:00Z
canonicalization_policy = trim-v1
source_priority_policy = source-authority-demo-v1
ERP priority = 1 (authoritative)
PARTNER priority = 2 (secondary)
source_revision = positive integer within each source system
business current key = (tenant_id, canonical_order_id)
```

### 5.1. All 19 synthetic rows

| Row | Tenant / raw order | Source | Rev | Operation | Amount cents | Notes |
| --- | --- | --- | ---: | --- | ---: | --- |
| 1 | A / O-100 | ERP | 1 | UPSERT | 10.000 | Original event |
| 2 | A / O-100 | ERP | 1 | UPSERT | 10.000 | Retry of **same source event** and content |
| 3 | A / O-101 | ERP | 1 | UPSERT | 12.000 | Historical |
| 4 | A / O-101 | ERP | 2 | UPSERT | 12.500 | Correction with higher revision |
| 5 | A / O-102 | ERP | 1 | UPSERT | 20.000 | Same-revision content A |
| 6 | A / O-102 | ERP | 1 | UPSERT | **22.000** | Same-revision content B, **conflict** |
| 7 | A / O-103 | PARTNER | **5** | UPSERT | 30.000 | Source priority 2 |
| 8 | A / O-103 | **ERP** | 4 | UPSERT | **31.000** | Source priority 1, takes precedence |
| 9 | A / O-104 | ERP | 1 | UPSERT | 40.000 | Before deletion |
| 10 | A / O-104 | ERP | 2 | **DELETE** | NULL | Valid tombstone |
| 11 | A / O-105 | ERP | 3 | UPSERT | 50.000 | Same-tier version |
| 12 | A / O-105 | ERP | 3 | UPSERT | **55.000** | Same-tier conflict; technical tie |
| 13 | A / O-106 | ERP | 1 | UPSERT | 60.000 | Effective before as-of |
| 14 | A / O-106 | ERP | 2 | UPSERT | 62.000 | **Effective after as-of** |
| 15 | **B** / O-100 | ERP | 1 | UPSERT | 7.000 | Different tenant, kept separate |
| 16 | A / O-107 | ERP | 1 | UPSERT | 8.000 | **Missing `source_event_at`** |
| 17 | A / O-107 | ERP | 1 | UPSERT | 8.000 | Version with valid event timestamp |
| 18 | A / O-108 | ERP | 1 | UPSERT | 9.000 | Raw key `O-108` |
| 19 | A / ` O-108 ` | ERP | 1 | UPSERT | 9.000 | Duplicate only after **TRIM** |

**Expected state in the snapshot (not yet SQL execution output):**

```text
Raw captured emissions:                         19
Rows invalid because source_event_at NULL:       1 (row 16)
Rows future-effective beyond as-of:               1 (row 14)
Candidate rows eligible for ranking:            17
Distinct logical (tenant,canonical_order) keys: 10
Canonical groups with >1 eligible row:           7
Canonical extra eligible emissions:              7
Top-tier conflicting logical keys:               2 (O-102,O-105)
Latest accepted DELETE tombstones:               1 (O-104)
Proposed active representative keys:             7
```

Rows 16 and 14 are **kept in raw capture**; row 16 has a validity error, and row 14 is future-effective and may become a candidate at a different cutoff. Groups O-102/O-105 **must not automatically receive a current value** until conflicts are resolved, even though ranking may still assign one row `rn=1`. **7 proposed active** are not yet 7 published rows because release gates/approval are still required.

### 5.2. Expected representative details

| Current logical key | Candidate row | Reason | Policy output |
| --- | ---: | --- | --- |
| A/O-100 | 1 | Two retries with same event/payload; earliest capture as tie-break | `PROPOSED_ACTIVE` |
| A/O-101 | 4 | ERP revision 2 is newer than revision 1 | `PROPOSED_ACTIVE` |
| A/O-102 | 5 or 6 by ranking | ERP rev 1 has content conflict | **WITHHELD_CONFLICT** |
| A/O-103 | 8 | ERP is more authoritative than PARTNER | `PROPOSED_ACTIVE` |
| A/O-104 | 10 | ERP rev 2 DELETE is newer than UPSERT | **DELETE_TOMBSTONE** |
| A/O-105 | 11 or 12 by ranking | Same-tier differing amount | **WITHHELD_CONFLICT** |
| A/O-106 | 13 | Rev 2 not yet effective at as-of | `PROPOSED_ACTIVE` |
| B/O-100 | 15 | Different tenant from A/O-100 | `PROPOSED_ACTIVE` |
| A/O-107 | 17 | Row 16 missing event time | `PROPOSED_ACTIVE`, with invalid-source finding |
| A/O-108 | 18 | Raw `O-108` and ` O-108 ` equivalent under `trim-v1` | `PROPOSED_ACTIVE`, save collision evidence |

Do not treat **7 proposed active rows** as a published data conclusion. If a critical rule requires **zero invalid raw events** in a batch, row 16 can **block the entire batch** even though O-107 still has another valid candidate.

## 6. PostgreSQL: raw schema, priority policy, and snapshot

The following SQL snippets are written for **PostgreSQL**, using a dedicated sandbox database. The `CREATE TABLE/INSERT/CREATE VIEW` statements in subsequent sections are **order-dependent**; do not run them in production, and do not copy real customer data into fixtures.

### 6.1. Preserve raw emissions without enforcing uniqueness by business key

```sql
CREATE TABLE dq_win_raw_emissions (
    row_id           BIGINT PRIMARY KEY,
    batch_id         TEXT NOT NULL,
    tenant_id        TEXT NOT NULL,
    raw_order_id     TEXT,
    source_system    TEXT NOT NULL,
    source_revision  INTEGER NOT NULL
        CHECK (source_revision>0),
    source_event_id  TEXT NOT NULL,
    source_event_at  TIMESTAMPTZ,
    effective_at     TIMESTAMPTZ NOT NULL,
    ingested_at      TIMESTAMPTZ NOT NULL,
    operation        TEXT NOT NULL
        CHECK (operation IN ('UPSERT','DELETE')),
    amount_cents     BIGINT,
    payload_marker   TEXT NOT NULL,
    CHECK (
        (operation='DELETE' AND amount_cents IS NULL)
        OR (operation='UPSERT' AND amount_cents>=0)
    )
);
```

**Why not put `UNIQUE(tenant_id,raw_order_id)`?** Raw needs to record retries, multiple V1/V2 versions, partner sources, and same-key conflicts. Blocking the INSERT of raw row 2 or row 6 loses the evidence that **two emissions actually occurred**. The **final-state table** can enforce the representative key after selection and validation, while raw capture must remain separate under retention/security policies.

### 6.2. Versioned source authority table

```sql
CREATE TABLE dq_win_source_priorities (
    policy_version  TEXT NOT NULL,
    source_system   TEXT NOT NULL,
    source_priority INTEGER NOT NULL
        CHECK (source_priority>0),
    authority_ref   TEXT NOT NULL,
    PRIMARY KEY (policy_version,source_system),
    UNIQUE (policy_version,source_priority)
);

INSERT INTO dq_win_source_priorities (
    policy_version,source_system,
    source_priority,authority_ref
) VALUES
(
    'source-authority-demo-v1','ERP',1,
    'synthetic:authority/ERP-orders'
),
(
    'source-authority-demo-v1','PARTNER',2,
    'synthetic:authority/PARTNER-orders'
);
```

`UNIQUE(policy_version,source_priority)` makes the source priority order **tie-free** in the fixture, avoiding revision comparisons across two sources with equal priority. This is a **testing assumption**; real-world authority is not always a linear relationship. Authoritative sources can vary by **field/dataset/validity period**, requiring a more granular policy model and owner approval.

### 6.3. Pin the evaluation milestone instead of querying system time on every run

```sql
CREATE TABLE dq_win_evaluation_runs (
    evaluation_run_id       TEXT PRIMARY KEY,
    batch_id                TEXT NOT NULL UNIQUE,
    manifest_version        TEXT NOT NULL,
    source_priority_policy  TEXT NOT NULL,
    canonicalization_policy TEXT NOT NULL,
    evaluation_as_of        TIMESTAMPTZ NOT NULL,
    input_snapshot_ref      TEXT NOT NULL,
    scope_finalized         BOOLEAN NOT NULL
);

INSERT INTO dq_win_evaluation_runs (
    evaluation_run_id,batch_id,manifest_version,
    source_priority_policy,canonicalization_policy,
    evaluation_as_of,input_snapshot_ref,scope_finalized
) VALUES (
    'EVAL-20261210-1200','B-1','M-1',
    'source-authority-demo-v1','trim-v1',
    TIMESTAMPTZ '2026-12-10 12:00:00+00',
    'synthetic:source-snapshot/B-1',TRUE
);
```

In production, `scope_finalized` must be backed by **manifest/producer authority** and capture completeness, not a self-assigned consumer flag. `input_snapshot_ref` should point to a reproducible immutable object/version/checkpoint. The `synthetic:...` values in this lesson are not real evidence.

### 6.4. Expected manifest by logical identity

```sql
CREATE TABLE dq_win_expected_orders (
    manifest_version   TEXT NOT NULL,
    tenant_id          TEXT NOT NULL,
    canonical_order_id TEXT NOT NULL,
    expected_ref       TEXT NOT NULL,
    PRIMARY KEY (
        manifest_version,tenant_id,canonical_order_id
    )
);

INSERT INTO dq_win_expected_orders (
    manifest_version,tenant_id,canonical_order_id,expected_ref
) VALUES
('M-1','TENANT-A','O-100','synthetic:expected/A-100'),
('M-1','TENANT-A','O-101','synthetic:expected/A-101'),
('M-1','TENANT-A','O-102','synthetic:expected/A-102'),
('M-1','TENANT-A','O-103','synthetic:expected/A-103'),
('M-1','TENANT-A','O-104','synthetic:expected/A-104'),
('M-1','TENANT-A','O-105','synthetic:expected/A-105'),
('M-1','TENANT-A','O-106','synthetic:expected/A-106'),
('M-1','TENANT-A','O-107','synthetic:expected/A-107'),
('M-1','TENANT-A','O-108','synthetic:expected/A-108'),
('M-1','TENANT-B','O-100','synthetic:expected/B-100');
```

**Why does the manifest include deleted O-104?** This manifest defines **10 logical identities with observed history**, not “10 currently active orders”. Current-state after a tombstone can validly have **no active row** for O-104; that absence is not missing data by default.


## 7. PostgreSQL: loading the 19 illustrative emissions

### 7.1. Synthetic source data

```sql
INSERT INTO dq_win_raw_emissions (
    row_id,batch_id,tenant_id,raw_order_id,
    source_system,source_revision,source_event_id,
    source_event_at,effective_at,ingested_at,
    operation,amount_cents,payload_marker
) VALUES
-- O-100, two deliveries of the exact same event.
(1,'B-1','TENANT-A','O-100',
 'ERP',1,'E100',
 TIMESTAMPTZ '2026-12-08 08:00:00+00',
 TIMESTAMPTZ '2026-12-08 08:00:00+00',
 TIMESTAMPTZ '2026-12-08 08:01:00+00',
 'UPSERT',10000,'P-100-10K'),
(2,'B-1','TENANT-A','O-100',
 'ERP',1,'E100',
 TIMESTAMPTZ '2026-12-08 08:00:00+00',
 TIMESTAMPTZ '2026-12-08 08:00:00+00',
 TIMESTAMPTZ '2026-12-08 08:11:00+00',
 'UPSERT',10000,'P-100-10K'),

-- O-101, an approved newer source revision.
(3,'B-1','TENANT-A','O-101',
 'ERP',1,'E101V1',
 TIMESTAMPTZ '2026-12-08 09:00:00+00',
 TIMESTAMPTZ '2026-12-08 09:00:00+00',
 TIMESTAMPTZ '2026-12-08 09:01:00+00',
 'UPSERT',12000,'P-101-V1'),
(4,'B-1','TENANT-A','O-101',
 'ERP',2,'E101V2',
 TIMESTAMPTZ '2026-12-09 09:00:00+00',
 TIMESTAMPTZ '2026-12-09 09:00:00+00',
 TIMESTAMPTZ '2026-12-09 09:01:00+00',
 'UPSERT',12500,'P-101-V2'),

-- O-102, conflicting payloads at same ERP revision.
(5,'B-1','TENANT-A','O-102',
 'ERP',1,'E102A',
 TIMESTAMPTZ '2026-12-09 09:00:00+00',
 TIMESTAMPTZ '2026-12-09 09:00:00+00',
 TIMESTAMPTZ '2026-12-09 09:01:00+00',
 'UPSERT',20000,'P-102-A'),
(6,'B-1','TENANT-A','O-102',
 'ERP',1,'E102B',
 TIMESTAMPTZ '2026-12-09 10:00:00+00',
 TIMESTAMPTZ '2026-12-09 10:00:00+00',
 TIMESTAMPTZ '2026-12-09 10:01:00+00',
 'UPSERT',22000,'P-102-B'),

-- O-103, ERP authority outranks PARTNER revision.
(7,'B-1','TENANT-A','O-103',
 'PARTNER',5,'E103PARTNER',
 TIMESTAMPTZ '2026-12-09 08:00:00+00',
 TIMESTAMPTZ '2026-12-09 08:00:00+00',
 TIMESTAMPTZ '2026-12-09 08:01:00+00',
 'UPSERT',30000,'P-103-PARTNER'),
(8,'B-1','TENANT-A','O-103',
 'ERP',4,'E103ERP',
 TIMESTAMPTZ '2026-12-09 07:00:00+00',
 TIMESTAMPTZ '2026-12-09 07:00:00+00',
 TIMESTAMPTZ '2026-12-09 07:01:00+00',
 'UPSERT',31000,'P-103-ERP'),

-- O-104, deletion tombstone with higher revision.
(9,'B-1','TENANT-A','O-104',
 'ERP',1,'E104V1',
 TIMESTAMPTZ '2026-12-08 07:00:00+00',
 TIMESTAMPTZ '2026-12-08 07:00:00+00',
 TIMESTAMPTZ '2026-12-08 07:01:00+00',
 'UPSERT',40000,'P-104-V1'),
(10,'B-1','TENANT-A','O-104',
 'ERP',2,'E104V2DELETE',
 TIMESTAMPTZ '2026-12-09 10:00:00+00',
 TIMESTAMPTZ '2026-12-09 10:00:00+00',
 TIMESTAMPTZ '2026-12-09 10:01:00+00',
 'DELETE',NULL,'P-104-TOMBSTONE'),

-- O-105, identical business precedence/time, different money.
(11,'B-1','TENANT-A','O-105',
 'ERP',3,'E105A',
 TIMESTAMPTZ '2026-12-09 11:00:00+00',
 TIMESTAMPTZ '2026-12-09 11:00:00+00',
 TIMESTAMPTZ '2026-12-09 11:01:00+00',
 'UPSERT',50000,'P-105-A'),
(12,'B-1','TENANT-A','O-105',
 'ERP',3,'E105B',
 TIMESTAMPTZ '2026-12-09 11:00:00+00',
 TIMESTAMPTZ '2026-12-09 11:00:00+00',
 TIMESTAMPTZ '2026-12-09 11:02:00+00',
 'UPSERT',55000,'P-105-B'),

-- O-106, V2 observed but not yet effective as of 10 Dec noon.
(13,'B-1','TENANT-A','O-106',
 'ERP',1,'E106V1',
 TIMESTAMPTZ '2026-12-09 12:00:00+00',
 TIMESTAMPTZ '2026-12-09 12:00:00+00',
 TIMESTAMPTZ '2026-12-09 12:01:00+00',
 'UPSERT',60000,'P-106-V1'),
(14,'B-1','TENANT-A','O-106',
 'ERP',2,'E106V2',
 TIMESTAMPTZ '2026-12-10 10:00:00+00',
 TIMESTAMPTZ '2026-12-11 00:00:00+00',
 TIMESTAMPTZ '2026-12-10 10:01:00+00',
 'UPSERT',62000,'P-106-V2'),

-- B/O-100 is not A/O-100.
(15,'B-1','TENANT-B','O-100',
 'ERP',1,'E-B100',
 TIMESTAMPTZ '2026-12-09 08:00:00+00',
 TIMESTAMPTZ '2026-12-09 08:00:00+00',
 TIMESTAMPTZ '2026-12-09 08:01:00+00',
 'UPSERT',7000,'P-B100'),

-- O-107, malformed event time plus a valid source event.
(16,'B-1','TENANT-A','O-107',
 'ERP',1,'E107BAD',
 NULL,
 TIMESTAMPTZ '2026-12-09 15:00:00+00',
 TIMESTAMPTZ '2026-12-09 15:01:00+00',
 'UPSERT',8000,'P-107-V1'),
(17,'B-1','TENANT-A','O-107',
 'ERP',1,'E107GOOD',
 TIMESTAMPTZ '2026-12-09 15:00:00+00',
 TIMESTAMPTZ '2026-12-09 15:00:00+00',
 TIMESTAMPTZ '2026-12-09 15:02:00+00',
 'UPSERT',8000,'P-107-V1'),

-- O-108, approved trim-v1 equivalence, raw spellings differ.
(18,'B-1','TENANT-A','O-108',
 'ERP',1,'E108A',
 TIMESTAMPTZ '2026-12-09 16:00:00+00',
 TIMESTAMPTZ '2026-12-09 16:00:00+00',
 TIMESTAMPTZ '2026-12-09 16:01:00+00',
 'UPSERT',9000,'P-108-V1'),
(19,'B-1','TENANT-A',' O-108 ',
 'ERP',1,'E108B',
 TIMESTAMPTZ '2026-12-09 16:00:00+00',
 TIMESTAMPTZ '2026-12-09 16:00:00+00',
 TIMESTAMPTZ '2026-12-09 16:02:00+00',
 'UPSERT',9000,'P-108-V1');
```

**Sensitive data:** Do not copy raw payloads/PII into `payload_marker`; the markers here are synthetic symbols to help compare content. Production requires authoritative source event versions, byte-accurate checksums/content identities, source lineage, and separated evidence access permissions.

### 7.2. Record, version, and tenant counts

```sql
SELECT
    COUNT(*) AS captured_emissions,
    COUNT(DISTINCT tenant_id) AS tenant_n,
    COUNT(*) FILTER (
        WHERE source_event_at IS NULL
    ) AS missing_event_time_n,
    COUNT(*) FILTER (
        WHERE operation='DELETE'
    ) AS tombstone_emissions_n
FROM dq_win_raw_emissions
WHERE batch_id='B-1';
```

**Expected:** `19 captured`, `2 tenants`, `1 missing event time`, `1 DELETE emission`.

### 7.3. Why not use `now()` instead of evaluation_as_of?

If you run the query today when V2/O-106 **has already taken effect**, you will select row 14, differing from the Dec 10 report. Both can be right **at two different as-of timestamps**; for reproducibility, you must record the cutoff, source snapshot, policy versions, and expected manifest. `NOW()` depends on execution time and makes **historical results non-reproducible**.

## 8. PostgreSQL: precheck and eligibility classification

### 8.1. Canonicalization and source policy audit

```sql
CREATE VIEW dq_win_input_audit AS
SELECT
    v.evaluation_run_id,
    v.evaluation_as_of,
    v.manifest_version,
    v.canonicalization_policy,
    r.*,
    NULLIF(BTRIM(r.raw_order_id),'')
        AS canonical_order_id,
    p.source_priority,
    CASE
        WHEN NULLIF(BTRIM(r.raw_order_id),'') IS NULL
            THEN 'INVALID_KEY'
        WHEN r.source_event_at IS NULL
            THEN 'INVALID_EVENT_TIME'
        WHEN p.source_priority IS NULL
            THEN 'UNKNOWN_SOURCE_AUTHORITY'
        WHEN r.source_event_at>v.evaluation_as_of
            OR r.ingested_at>v.evaluation_as_of
            THEN 'AFTER_EVALUATION_SNAPSHOT'
        WHEN r.effective_at>v.evaluation_as_of
            THEN 'FUTURE_EFFECTIVE'
        ELSE 'ELIGIBLE'
    END AS input_state
FROM dq_win_raw_emissions AS r
JOIN dq_win_evaluation_runs AS v
  ON v.batch_id=r.batch_id
LEFT JOIN dq_win_source_priorities AS p
  ON p.policy_version=v.source_priority_policy
 AND p.source_system=r.source_system;
```

**Why `LEFT JOIN` source priority?** An unauthorized source must surface as `UNKNOWN_SOURCE_AUTHORITY`, not be silently dropped by an `INNER JOIN` from the population and create a fake “100% valid” dashboard.

### 8.2. Precheck results by state

```sql
SELECT
    input_state,
    COUNT(*) AS emission_n,
    ARRAY_AGG(row_id ORDER BY row_id) AS row_ids
FROM dq_win_input_audit
WHERE evaluation_run_id='EVAL-20261210-1200'
GROUP BY input_state
ORDER BY input_state;
```

**Expected:**

| `input_state` | Rows | `row_ids` |
| --- | ---: | --- |
| `ELIGIBLE` | **17** | All rows except 14 and 16 |
| `FUTURE_EFFECTIVE` | **1** | 14 |
| `INVALID_EVENT_TIME` | **1** | 16 |

Do not treat row 14 as “bad data”: it was received but **not yet effective at the cutoff**. Row 16 is a **record lacking temporal evidence** and must not be silently omitted from DQ reporting.

### 8.3. NULL and timestamp rules

`NULLS LAST` in `ORDER BY` only specifies where NULL appears; it **does not prove NULL is a valid value**. In the example, `source_event_at IS NULL` is classified as **INVALID_EVENT_TIME** before ranking. Placing NULLs last and still taking `rn=1` when the entire group is NULL can produce an ungrounded representative.

Similarly, do not take `MAX(ingested_at)` to pick the “latest” row when true source truth is `effective_at/revision`; latency, backfills, and retries can invert that order.

### 8.4. Rank only the set that passed precheck

```sql
CREATE VIEW dq_win_eligible AS
SELECT *
FROM dq_win_input_audit
WHERE input_state='ELIGIBLE';
```

**Completeness note:** `dq_win_eligible` is the **input for ranking**, not a table that has PASSED DQ. The original dataset still has 19 emissions, including two rows requiring different decisions. If a pipeline computes error rates solely over `eligible=17` without mentioning the 19 raw rows, the denominator has been truncated.

## 9. PostgreSQL: ranking with ROW_NUMBER and DENSE_RANK

### 9.1. Ranking view by business policy

```sql
CREATE VIEW dq_win_ranked AS
SELECT
    e.*,
    ROW_NUMBER() OVER (
        PARTITION BY
            evaluation_run_id,
            tenant_id,
            canonical_order_id
        ORDER BY
            source_priority ASC,
            source_revision DESC,
            effective_at DESC,
            source_event_at DESC,
            ingested_at ASC,
            row_id ASC
    ) AS rn,
    DENSE_RANK() OVER (
        PARTITION BY
            evaluation_run_id,
            tenant_id,
            canonical_order_id
        ORDER BY
            source_priority ASC,
            source_revision DESC
    ) AS precedence_tier,
    COUNT(*) OVER (
        PARTITION BY
            evaluation_run_id,
            tenant_id,
            canonical_order_id
    ) AS eligible_group_size
FROM dq_win_eligible AS e;
```

**Two windows serve different purposes:**

- `rn` produces **one technical candidate** per current logical key, under a total order including `row_id`.
- `precedence_tier` groups rows that **tie at the source authority + revision layer**. Two rows in the same tier can still differ in event time, ingestion time, or content; you must **check for conflicts before accepting**.
- `eligible_group_size` counts eligible emissions per key, not the number of source identities or customer orders.

**Do not put `row_id` into the business tier's `DENSE_RANK`**: doing so gives every row a distinct rank, hiding the fact that O-102/O-105 have **two rows with the same source authority+revision but conflicting values**.

### 9.2. Inspecting rn=1 candidates

```sql
SELECT
    tenant_id,canonical_order_id,
    row_id,source_system,source_revision,
    operation,amount_cents,
    precedence_tier,eligible_group_size
FROM dq_win_ranked
WHERE evaluation_run_id='EVAL-20261210-1200'
  AND rn=1
ORDER BY tenant_id,canonical_order_id;
```

**Expected:** **10 rows**, one per logical key. The `row_id`s selected by the total order:

| Key | `rn=1` row | Remarks |
| --- | ---: | --- |
| A/O-100 | 1 | Earliest receive of two exact retries |
| A/O-101 | 4 | ERP revision 2 |
| A/O-102 | 6 | Later event time but **same-revision conflict** |
| A/O-103 | 8 | ERP authority higher than PARTNER |
| A/O-104 | 10 | Tombstone V2 |
| A/O-105 | 11 | Earlier ingestion when all business sort keys match, **conflict** |
| A/O-106 | 13 | V2 row 14 future-effective excluded |
| A/O-107 | 17 | Row 16 missing source event time |
| A/O-108 | 18 | Canonical equivalent, earliest ingestion |
| B/O-100 | 15 | Tenant B isolated |

This is **not yet the active orders table**. Writing `INSERT INTO final SELECT ... WHERE rn=1` right here would give O-102/O-105 **an unproven business value**, while O-104 has a DELETE tombstone that must be handled as **inactive**.

### 9.3. Inspecting the entire top tier to detect ties

```sql
SELECT
    tenant_id,canonical_order_id,
    row_id,source_system,source_revision,
    source_event_at,ingested_at,
    operation,amount_cents,payload_marker,
    rn,precedence_tier
FROM dq_win_ranked
WHERE evaluation_run_id='EVAL-20261210-1200'
  AND precedence_tier=1
ORDER BY tenant_id,canonical_order_id,row_id;
```

**The top tier has 14 rows**, not 10: O-100/O-102/O-105/O-108 each have 2 rows in the top tier, while six groups have one top row. O-101/O-103/O-104 have historical/lower-priority rows but only one row in the top tier; O-106 row 14 (future) was excluded before ranking.

### 9.4. Do not confuse business priority ties with technical ties

O-105 has identical ERP/revision/effective/event times; `ROW_NUMBER` picks row 11 because `ingested_at` is earlier, yet **amount 50.000 vs 55.000** is a conflict. Adding `row_id ASC` does not resolve a data dispute. **DENSE_RANK** preserves the top tier so these cases are checked properly.

## 10. PostgreSQL: preventing wrong picks when top-tier payloads conflict

### 10.1. Grouping content at the highest business priority layer

```sql
CREATE VIEW dq_win_group_decisions AS
WITH group_stats AS (
    SELECT
        evaluation_run_id,tenant_id,canonical_order_id,
        COUNT(*) AS eligible_emissions,
        COUNT(*) FILTER (
            WHERE precedence_tier=1
        ) AS top_tier_emissions,
        COUNT(DISTINCT ROW(
            operation,amount_cents,payload_marker
        )) FILTER (
            WHERE precedence_tier=1
        ) AS top_business_content_variants,
        COUNT(DISTINCT raw_order_id) FILTER (
            WHERE precedence_tier=1
        ) AS top_raw_key_spellings
    FROM dq_win_ranked
    GROUP BY
        evaluation_run_id,tenant_id,canonical_order_id
),
chosen AS (
    SELECT
        evaluation_run_id,tenant_id,
        canonical_order_id,
        row_id,source_system,source_revision,
        operation,amount_cents,payload_marker
    FROM dq_win_ranked
    WHERE rn=1
)
SELECT
    g.evaluation_run_id,
    g.tenant_id,g.canonical_order_id,
    c.row_id AS proposed_row_id,
    c.source_system AS proposed_source,
    c.source_revision AS proposed_revision,
    c.operation AS proposed_operation,
    c.amount_cents AS proposed_amount_cents,
    g.eligible_emissions,
    g.top_tier_emissions,
    g.top_business_content_variants,
    g.top_raw_key_spellings,
    CASE
        WHEN g.top_business_content_variants<>1
            THEN 'WITHHELD_CONFLICT'
        WHEN c.operation='DELETE'
            THEN 'DELETE_TOMBSTONE'
        ELSE 'PROPOSED_ACTIVE'
    END AS decision_state
FROM group_stats AS g
JOIN chosen AS c
  ON c.evaluation_run_id=g.evaluation_run_id
 AND c.tenant_id=g.tenant_id
 AND c.canonical_order_id=g.canonical_order_id;
```

**Critically important:**

- `COUNT(DISTINCT ROW(...))` here compares **the three business content fields declared by the fixture**. `payload_marker` is just a sample data marker; production must use **the confirmed field set and authority rules**, which may include status, currency, customer, address, account permissions, source metadata, etc.
- Compare content only within **precedence_tier=1**. ERP V2 differing from ERP V1 is history/correction, **not a same-revision conflict**. PARTNER V5 differing from ERP V4 is resolved by the agreed authority policy, though it can still be a **cross-source discrepancy needing audit**.
- `top_raw_key_spellings>1` requires saving normalization evidence; it **does not automatically create a conflict** if canonicalization is approved and the business payloads have the same meaning.
- `top_tier_emissions>1` is not automatically a critical error; distinguish **identical retries, canonical equivalence, and conflicting values**.

### 10.2. Classifying all logical keys

```sql
SELECT
    tenant_id,canonical_order_id,
    proposed_row_id,
    eligible_emissions,
    top_tier_emissions,
    top_business_content_variants,
    decision_state
FROM dq_win_group_decisions
WHERE evaluation_run_id='EVAL-20261210-1200'
ORDER BY tenant_id,canonical_order_id;
```

**Expected:** 7 `PROPOSED_ACTIVE` (A/O-100, A/O-101, A/O-103, A/O-106, A/O-107, A/O-108, B/O-100), 1 `DELETE_TOMBSTONE` (A/O-104), 2 `WITHHELD_CONFLICT` (A/O-102 and A/O-105).

### 10.3. Summary of decisions by state

```sql
SELECT
    decision_state,
    COUNT(*) AS logical_key_n,
    ARRAY_AGG(
        tenant_id || '/' || canonical_order_id
        ORDER BY tenant_id,canonical_order_id
    ) AS business_keys
FROM dq_win_group_decisions
WHERE evaluation_run_id='EVAL-20261210-1200'
GROUP BY decision_state
ORDER BY decision_state;
```

| Decision | Distinct logical keys | Meaning |
| --- | ---: | --- |
| `PROPOSED_ACTIVE` | **7** | Candidate eligible at the group level, not yet fully approved |
| `DELETE_TOMBSTONE` | **1** | Latest authorized deletion mutation |
| `WITHHELD_CONFLICT` | **2** | Cannot publish amount under the selected policy |

Do not report “10 published orders” just because `ROW_NUMBER=1` yields 10 rows. **Decision state comes after ranking**.

### 10.4. When all top-tier rows have identical content

O-100 has 2 emissions of the **same source event ID E100** and identical content. O-108 has 2 different source event IDs, but per the fixture, their canonical ID and business payload are equivalent after `trim-v1`. **Do not label both as the same kind of retry**:

- O-100: **at-least-once delivery retry** provable via source event identity + content equality.
- O-108: **two emissions with different source event IDs**, different raw spellings but canonically equivalent under an approved transform; normalization provenance must be saved.

A `first row wins` logic erases this distinction. A selected representative record **must not delete the rationale and evidence of the remaining rows**.

## 11. PostgreSQL: monitoring duplicate groups and evidence

### 11.1. Counting groups with multiple emissions and extra rows

```sql
WITH grouped AS (
    SELECT
        evaluation_run_id,
        tenant_id,canonical_order_id,
        COUNT(*) AS n
    FROM dq_win_eligible
    GROUP BY
        evaluation_run_id,tenant_id,canonical_order_id
)
SELECT
    SUM(n) AS eligible_rows,
    COUNT(*) AS logical_key_n,
    COUNT(*) FILTER (
        WHERE n>1
    ) AS multi_emission_key_n,
    COALESCE(
        SUM(n-1) FILTER (WHERE n>1),0
    ) AS extra_emission_n,
    ROUND(
        100.0 * COALESCE(
            SUM(n-1) FILTER (WHERE n>1),0
        ) / NULLIF(SUM(n),0),2
    ) AS extra_emission_share_pct
FROM grouped
WHERE evaluation_run_id='EVAL-20261210-1200';
```

**Expected:** `eligible_rows=17`, `logical_key_n=10`, `multi_emission_key_n=7`, `extra_emission_n=7`, **extra emission share≈41,18%**. This is the share of extra emissions **after as-of/validity filtering**; it differs from the raw captured share (19) and must not be interpreted as **7 erroneous customers**.

### 11.2. Preserving full ordering and row references per group

```sql
SELECT
    tenant_id,canonical_order_id,
    COUNT(*) AS eligible_emissions,
    ARRAY_AGG(
        row_id ORDER BY rn
    ) AS ranked_row_ids,
    ARRAY_AGG(
        payload_marker ORDER BY rn
    ) AS ranked_content_refs,
    ARRAY_AGG(
        source_system || '/V' || source_revision
        ORDER BY rn
    ) AS source_versions
FROM dq_win_ranked
WHERE evaluation_run_id='EVAL-20261210-1200'
GROUP BY tenant_id,canonical_order_id
ORDER BY tenant_id,canonical_order_id;
```

**Do not use unbounded `ARRAY_AGG` on a production hot key with millions of emissions**: it can consume excessive memory. At large scale, record **exact group count + bounded sample + restricted full-evidence reference**, using paging/streaming to inspect details.

### 11.3. Separating event retries from same-revision conflicts

```sql
SELECT
    tenant_id,source_system,source_event_id,
    COUNT(*) AS delivery_emissions,
    COUNT(DISTINCT ROW(
        raw_order_id,source_revision,
        source_event_at,effective_at,
        operation,amount_cents,payload_marker
    )) AS distinct_event_payloads,
    ARRAY_AGG(row_id ORDER BY row_id) AS row_ids
FROM dq_win_raw_emissions
WHERE batch_id='B-1'
GROUP BY
    tenant_id,source_system,source_event_id
HAVING COUNT(*)>1
ORDER BY tenant_id,source_system,source_event_id;
```

**Expected:** one source event `TENANT-A/ERP/E100` with **2 delivery emissions**, **1 distinct event payload**, and rows [1,2]. If the same event ID has **two differing payloads**, flag `EVENT_ID_CONTENT_CONFLICT`, and do not let `DO NOTHING` mask a source integrity failure.

### 11.4. Checking raw spelling variants after canonicalization

```sql
SELECT
    tenant_id,canonical_order_id,
    COUNT(DISTINCT raw_order_id)
        AS distinct_raw_spellings,
    ARRAY_AGG(DISTINCT raw_order_id)
        AS raw_examples
FROM dq_win_eligible
WHERE evaluation_run_id='EVAL-20261210-1200'
GROUP BY tenant_id,canonical_order_id
HAVING COUNT(DISTINCT raw_order_id)>1;
```

**Expected:** A/O-108 with `O-108` and ` O-108 `. These raw examples are **synthetic test data**; production requires field-level redaction and classification-based access control—do not expose raw customer/business identifiers on public metrics.

### 11.5. Reporting row-level errors separately from selected groups

```sql
SELECT
    row_id,tenant_id,raw_order_id,
    source_event_id,input_state
FROM dq_win_input_audit
WHERE evaluation_run_id='EVAL-20261210-1200'
  AND input_state<>'ELIGIBLE'
ORDER BY row_id;
```

Expected **row 14 FUTURE_EFFECTIVE**, **row 16 INVALID_EVENT_TIME**. **Do not** mark row 14 as source-invalid if the business schedule allows it to take effect on the 11th; also do not silently drop row 16 from error reports just because O-107 has valid row 17.

## 12. PostgreSQL: bidirectional verification of manifest and candidate set

### 12.1. Expected→actual logical keys (no lost source identities)

```sql
WITH actual AS (
    SELECT DISTINCT
        evaluation_run_id,tenant_id,canonical_order_id
    FROM dq_win_eligible
    WHERE evaluation_run_id='EVAL-20261210-1200'
)
SELECT
    e.tenant_id,e.canonical_order_id,e.expected_ref
FROM dq_win_expected_orders AS e
LEFT JOIN actual AS a
  ON a.tenant_id=e.tenant_id
 AND a.canonical_order_id=e.canonical_order_id
WHERE e.manifest_version='M-1'
  AND a.canonical_order_id IS NULL
ORDER BY e.tenant_id,e.canonical_order_id;
```

**Expected:** 0 missing logical keys in the fixture. This is a conclusion about **observed source keys**, not 10 published active outputs.

### 12.2. Actual→expected logical keys

```sql
WITH actual AS (
    SELECT DISTINCT
        tenant_id,canonical_order_id
    FROM dq_win_eligible
    WHERE evaluation_run_id='EVAL-20261210-1200'
)
SELECT
    a.tenant_id,a.canonical_order_id
FROM actual AS a
LEFT JOIN dq_win_expected_orders AS e
  ON e.manifest_version='M-1'
 AND e.tenant_id=a.tenant_id
 AND e.canonical_order_id=a.canonical_order_id
WHERE e.canonical_order_id IS NULL
ORDER BY a.tenant_id,a.canonical_order_id;
```

**Expected:** 0 unexpected logical keys. However, `WITHHELD_CONFLICT` still exists, and precheck still has one `INVALID_EVENT_TIME`; **matching expected/actual boundaries does not replace quality gates**.

### 12.3. What if the manifest contains active-only keys?

If a manifest contract defines **only currently active orders**, O-104 has a DELETE so the denominator **must not be copied verbatim as 10 logical historical keys**. A different contract must be declared:

```text
historical logical identities (incl. tombstones): 10
eligible top-tier current state decisions:       10
approved current active rows after corrections:  policy-dependent
proposed active in fixture, before approval:      7
confirmed deleted identity:                        1
withheld conflicting identities:                   2
```

A report saying **7 active rows vs 10 historical IDs ⇒ 30% missing** is wrong if O-104's absence is a **valid deletion** and O-102/O-105 are **intentionally withheld pending resolution**. Reconciliation must use expected active-state semantics (when an authoritative source exists), not infer from raw row counts.

## 13. SQL release gate: do not publish based on ranking alone

### 13.1. Aggregating precheck, conflict, and snapshot evidence

```sql
WITH input_quality AS (
    SELECT
        evaluation_run_id,
        COUNT(*) AS captured_rows,
        COUNT(*) FILTER (
            WHERE input_state='INVALID_EVENT_TIME'
        ) AS invalid_event_time_rows,
        COUNT(*) FILTER (
            WHERE input_state='INVALID_KEY'
        ) AS invalid_key_rows,
        COUNT(*) FILTER (
            WHERE input_state='UNKNOWN_SOURCE_AUTHORITY'
        ) AS unknown_authority_rows,
        COUNT(*) FILTER (
            WHERE input_state='FUTURE_EFFECTIVE'
        ) AS future_effective_rows
    FROM dq_win_input_audit
    GROUP BY evaluation_run_id
),
group_quality AS (
    SELECT
        evaluation_run_id,
        COUNT(*) AS logical_keys,
        COUNT(*) FILTER (
            WHERE decision_state='WITHHELD_CONFLICT'
        ) AS conflicted_keys,
        COUNT(*) FILTER (
            WHERE decision_state='DELETE_TOMBSTONE'
        ) AS tombstone_keys,
        COUNT(*) FILTER (
            WHERE decision_state='PROPOSED_ACTIVE'
        ) AS proposed_active_keys
    FROM dq_win_group_decisions
    GROUP BY evaluation_run_id
)
SELECT
    v.evaluation_run_id,v.scope_finalized,
    i.captured_rows,i.invalid_event_time_rows,
    i.invalid_key_rows,i.unknown_authority_rows,
    i.future_effective_rows,
    g.logical_keys,g.conflicted_keys,
    g.tombstone_keys,g.proposed_active_keys,
    CASE
        WHEN NOT v.scope_finalized
            THEN 'UNASSESSED_SCOPE_NOT_FINAL'
        WHEN i.invalid_event_time_rows>0
          OR i.invalid_key_rows>0
          OR i.unknown_authority_rows>0
          OR g.conflicted_keys>0
            THEN 'BLOCK_CRITICAL_DQ'
        ELSE 'ELIGIBLE_FOR_SEPARATE_RELEASE_APPROVAL'
    END AS batch_gate
FROM dq_win_evaluation_runs AS v
JOIN input_quality AS i
  ON i.evaluation_run_id=v.evaluation_run_id
JOIN group_quality AS g
  ON g.evaluation_run_id=v.evaluation_run_id
WHERE v.evaluation_run_id='EVAL-20261210-1200';
```

**Expected:** batch gate **`BLOCK_CRITICAL_DQ`** because row 16 lacks event time and O-102/O-105 have conflicts; meanwhile **1 future-effective** is a schedule state, not automatically invalid. **This lesson chooses a batch-wide critical policy for illustration**; if a system supports partial publishing, it must have partition/key-level approval contracts, downstream semantics, and explicit exceptions.

### 13.2. A current-state table for approved records only

```sql
CREATE TABLE dq_win_current_approved (
    publication_version    TEXT NOT NULL,
    tenant_id              TEXT NOT NULL,
    canonical_order_id     TEXT NOT NULL,
    representative_row_id  BIGINT NOT NULL
        REFERENCES dq_win_raw_emissions(row_id),
    effective_operation    TEXT NOT NULL
        CHECK (effective_operation IN ('UPSERT','DELETE')),
    amount_cents           BIGINT,
    evaluation_run_id      TEXT NOT NULL
        REFERENCES dq_win_evaluation_runs(evaluation_run_id),
    business_approval_ref  TEXT NOT NULL,
    approved_at            TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        publication_version,tenant_id,canonical_order_id
    ),
    CHECK (
        (effective_operation='DELETE' AND amount_cents IS NULL)
        OR (effective_operation='UPSERT' AND amount_cents>=0)
    )
);
```

**There is no `INSERT` into this table in the fixture.** Because the batch gate is BLOCK, only **candidate preview/triage** is permitted. `PRIMARY KEY` guarantees no two approved rows share the same current key within a publication version, but **does not by itself prove the candidate or approval is correct**.

### 13.3. Previewing without confusing it with publishing

```sql
SELECT
    tenant_id,canonical_order_id,
    proposed_row_id,proposed_operation,
    proposed_amount_cents,decision_state
FROM dq_win_group_decisions
WHERE evaluation_run_id='EVAL-20261210-1200'
  AND decision_state='PROPOSED_ACTIVE'
ORDER BY tenant_id,canonical_order_id;
```

The result has **7 rows** labeled **PROPOSED**, not `APPROVED`. Do not build a “7 records corrected” dashboard from this preview query; learners must distinguish **provisionally selected**, **conflict-resolved**, **approved**, and **published to consumers**.

### 13.4. A more complete gate must start from the evaluation run and expected manifest

The query in Section 13.1 focuses on illustrating **input validity and top-tier conflicts**. If the pipeline receives **zero emissions**, aggregation CTEs on actual data may have no rows to join; “query returns no rows” must never be interpreted as PASS. A production gate must **always output status anchored on evaluation_run and the expected frame**, even when received data equals 0:

```sql
WITH run_scope AS (
    SELECT *
    FROM dq_win_evaluation_runs
    WHERE evaluation_run_id='EVAL-20261210-1200'
),
expected AS (
    SELECT e.tenant_id,e.canonical_order_id
    FROM run_scope AS v
    JOIN dq_win_expected_orders AS e
      ON e.manifest_version=v.manifest_version
),
actual AS (
    SELECT DISTINCT tenant_id,canonical_order_id
    FROM dq_win_eligible
    WHERE evaluation_run_id='EVAL-20261210-1200'
),
frame AS (
    SELECT
        (SELECT COUNT(*) FROM expected)
            AS expected_key_n,
        (SELECT COUNT(*) FROM actual)
            AS actual_key_n,
        (
            SELECT COUNT(*)
            FROM expected AS e
            LEFT JOIN actual AS a
              ON a.tenant_id=e.tenant_id
             AND a.canonical_order_id=e.canonical_order_id
            WHERE a.canonical_order_id IS NULL
        ) AS missing_key_n,
        (
            SELECT COUNT(*)
            FROM actual AS a
            LEFT JOIN expected AS e
              ON e.tenant_id=a.tenant_id
             AND e.canonical_order_id=a.canonical_order_id
            WHERE e.canonical_order_id IS NULL
        ) AS unexpected_key_n
),
input_stats AS (
    SELECT
        evaluation_run_id,
        COUNT(*) AS captured_n,
        COUNT(*) FILTER (
            WHERE input_state IN (
                'INVALID_KEY',
                'INVALID_EVENT_TIME',
                'UNKNOWN_SOURCE_AUTHORITY'
            )
        ) AS invalid_or_unknown_n
    FROM dq_win_input_audit
    GROUP BY evaluation_run_id
),
decision_stats AS (
    SELECT
        evaluation_run_id,
        COUNT(*) FILTER (
            WHERE decision_state='WITHHELD_CONFLICT'
        ) AS conflicting_key_n
    FROM dq_win_group_decisions
    GROUP BY evaluation_run_id
)
SELECT
    v.evaluation_run_id,
    f.expected_key_n,f.actual_key_n,
    f.missing_key_n,f.unexpected_key_n,
    COALESCE(i.captured_n,0) AS captured_n,
    COALESCE(i.invalid_or_unknown_n,0)
        AS invalid_or_unknown_n,
    COALESCE(d.conflicting_key_n,0)
        AS conflicting_key_n,
    CASE
        WHEN NOT v.scope_finalized
          OR f.expected_key_n=0
          OR i.evaluation_run_id IS NULL
          OR d.evaluation_run_id IS NULL
            THEN 'UNASSESSED_MISSING_FRAME_OR_EVALUATION'
        WHEN f.missing_key_n>0
          OR f.unexpected_key_n>0
          OR i.invalid_or_unknown_n>0
          OR d.conflicting_key_n>0
            THEN 'BLOCK_CRITICAL_DQ'
        ELSE 'ELIGIBLE_FOR_SEPARATE_RELEASE_APPROVAL'
    END AS full_scope_gate
FROM run_scope AS v
CROSS JOIN frame AS f
LEFT JOIN input_stats AS i
  ON i.evaluation_run_id=v.evaluation_run_id
LEFT JOIN decision_stats AS d
  ON d.evaluation_run_id=v.evaluation_run_id;
```

**Fixture expectation:** expected keys=10, actual keys=10, missing=0, unexpected=0, invalid/unknown=1, conflicting keys=2, hence `full_scope_gate=BLOCK_CRITICAL_DQ`. **Non-empty fixture scope:** this query intentionally requires expected keys and input rows; if a real system allows valid empty batches, it must have an **approved manifest-declared zero-count** and a dedicated `PASS_EMPTY_FINALIZED` branch rather than defaulting `expected_key_n=0` to PASS or FAIL.

**Limitation note:** Even though the query outputs one row for the evaluation run in the table, that alone does not prove all **expected source files/partitions/rule evaluations** were checked. Independent coverage checks against the manifest, snapshot authority/integrity, and other critical gates must be added. Never treat the `scope_finalized=TRUE` flag in the fixture as production evidence.

## 14. Comparing ROW_NUMBER, RANK, and DENSE_RANK in a group with ties

### 14.1. Counting top-tier rows with RANK instead of picking a representative immediately

```sql
SELECT
    tenant_id,canonical_order_id,
    row_id,source_system,source_revision,
    RANK() OVER (
        PARTITION BY
            evaluation_run_id,
            tenant_id,canonical_order_id
        ORDER BY source_priority,source_revision DESC
    ) AS business_rank,
    DENSE_RANK() OVER (
        PARTITION BY
            evaluation_run_id,
            tenant_id,canonical_order_id
        ORDER BY source_priority,source_revision DESC
    ) AS business_dense_rank
FROM dq_win_eligible
WHERE evaluation_run_id='EVAL-20261210-1200'
ORDER BY tenant_id,canonical_order_id,row_id;
```

O-102 has two rows with the same ERP/revision 1 → both get `business_rank=1`. Same for O-105, even though the amounts differ. O-101 has ERP revision 2 at rank 1 and ERP revision 1 at rank 2; O-103 has ERP priority 1 at rank 1 and PARTNER priority 2 at rank 2 even though revision 5>4.

### 14.2. Why not use `WHERE business_rank=1` to pick one row?

`RANK=1` keeps **all tied rows**. In the fixture, 10 logical groups have **14 top-tier rows**. For a final table whose contract requires one current value/key, those 14 rows are **not yet a valid output**.

Conversely, `ROW_NUMBER=1` always returns one row/key, but can **hide conflicts**. A sound design uses:

```text
RANK/DENSE_RANK business tier
   -> check content consistency in the top tier
ROW_NUMBER full deterministic order
   -> pick a technical exemplar
CASE + approval/retention/source coverage
   -> decide publish/withhold/delete
```

### 14.3. When ordering is pinned down to row_id

```sql
SELECT
    row_id,source_revision,
    ROW_NUMBER() OVER (
        PARTITION BY tenant_id,canonical_order_id
        ORDER BY
            source_priority ASC,
            source_revision DESC,
            source_event_at DESC,
            ingested_at ASC,
            row_id ASC
    ) AS row_n
FROM dq_win_eligible
WHERE evaluation_run_id='EVAL-20261210-1200'
  AND tenant_id='TENANT-A'
  AND canonical_order_id='O-105';
```

Row 11 gets `row_n=1` due to earlier ingestion, and row 12 gets 2. **That only guarantees deterministic ordering**, and does nothing to resolve amount 50.000/55.000. On the exact same data, `dq_win_group_decisions` must still yield `WITHHELD_CONFLICT`.

### 14.4. Top N per group and the risk of distorted “top 3”

```sql
WITH ranked AS (
    SELECT
        tenant_id,canonical_order_id,row_id,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id,canonical_order_id
            ORDER BY source_revision DESC,row_id ASC
        ) AS rn
    FROM dq_win_eligible
)
SELECT *
FROM ranked
WHERE rn<=3;
```

This is a valid technique to fetch **at most three technical rows per group** for UI/testing, but `rn<=3` cannot serve as **complete evidence** if a group has a million emissions. When completeness is needed, store **counts, content summary, and full evidence ref**; top N is a bounded sample.

## 15. FIRST_VALUE and LAST_VALUE: reading a value differs from selecting a row

### 15.1. FIRST_VALUE returns the same “leading value” across multiple rows

```sql
SELECT
    tenant_id,canonical_order_id,row_id,
    FIRST_VALUE(row_id) OVER (
        PARTITION BY
            evaluation_run_id,
            tenant_id,canonical_order_id
        ORDER BY
            source_priority ASC,
            source_revision DESC,
            effective_at DESC,
            source_event_at DESC,
            ingested_at ASC,
            row_id ASC
    ) AS first_candidate_row_id
FROM dq_win_eligible
WHERE evaluation_run_id='EVAL-20261210-1200'
  AND tenant_id='TENANT-A'
  AND canonical_order_id='O-101';
```

**Expected:** both rows 3 and 4 receive `first_candidate_row_id=4`. **Both rows still remain in the result**. `FIRST_VALUE` is not like `ROW_NUMBER=1` in terms of returned row count. If you join from a `FIRST_VALUE` result to another table and forget to deduplicate groups, you can **multiply downstream data**.

### 15.2. LAST_VALUE has a window frame pitfall

In PostgreSQL, when `ORDER BY` is present, the default frame relates to the current row and its peers; `LAST_VALUE` often returns the **last value in the current frame**, not necessarily the “last of the entire partition”. To genuinely read the end of the partition by total order:

```sql
SELECT
    row_id,
    LAST_VALUE(row_id) OVER (
        PARTITION BY
            evaluation_run_id,
            tenant_id,canonical_order_id
        ORDER BY
            source_priority ASC,
            source_revision DESC,
            effective_at DESC,
            source_event_at DESC,
            ingested_at ASC,
            row_id ASC
        ROWS BETWEEN
            UNBOUNDED PRECEDING
            AND UNBOUNDED FOLLOWING
    ) AS partition_last_row_id
FROM dq_win_eligible
WHERE evaluation_run_id='EVAL-20261210-1200'
  AND tenant_id='TENANT-A'
  AND canonical_order_id='O-100';
```

Per the fixture order, O-100 has row 1 before row 2 ⇒ `partition_last_row_id=2` on both rows. Without specifying the right frame, learners may see row 1 returning `LAST_VALUE=1` and mistakenly think they found “the last record of the group”.

### 15.3. Fixing the frame does not fix a wrong policy

Even when `LAST_VALUE` returns the technically right last row, it **does not prove** that row is the accurate record. If business rules specify highest source revision, the “last row” by ingestion time might be an old retry. Choosing the right function with the wrong order is still a data quality bug.

### 15.4. Avoid stitching columns from different sort orders

An anti-pattern:

```sql
SELECT
    tenant_id,canonical_order_id,
    MAX(source_revision) AS version,
    MAX(amount_cents) AS amount
FROM dq_win_eligible
GROUP BY tenant_id,canonical_order_id;
```

`MAX(source_revision)` and `MAX(amount_cents)` can come from **two different rows**; the aggregated result is an “imaginary composite record” that never existed. For O-103, PARTNER revision 5 and ERP amount 31.000 would be stitched into a fake **PARTNER V5/31.000** object. Select the **entire row** using approved ranking, then check content/lineage, instead of stitching each column from an arbitrary aggregate function.

## 16. LAG and LEAD: understanding history instead of only picking current

### 16.1. Inspecting changes within the same source

```sql
SELECT
    tenant_id,canonical_order_id,
    source_system,source_revision,
    row_id,operation,amount_cents,
    LAG(source_revision) OVER (
        PARTITION BY
            evaluation_run_id,
            tenant_id,canonical_order_id,source_system
        ORDER BY source_revision ASC,row_id ASC
    ) AS previous_revision,
    LAG(amount_cents) OVER (
        PARTITION BY
            evaluation_run_id,
            tenant_id,canonical_order_id,source_system
        ORDER BY source_revision ASC,row_id ASC
    ) AS previous_amount_cents,
    LEAD(source_revision) OVER (
        PARTITION BY
            evaluation_run_id,
            tenant_id,canonical_order_id,source_system
        ORDER BY source_revision ASC,row_id ASC
    ) AS following_revision
FROM dq_win_eligible
WHERE evaluation_run_id='EVAL-20261210-1200'
  AND tenant_id='TENANT-A'
  AND canonical_order_id IN ('O-101','O-104')
ORDER BY canonical_order_id,source_revision;
```

For O-101, V2 sees previous V1 amount 12.000; for O-104, V2 DELETE sees V1 UPSERT. **LAG/LEAD only provide the preceding/following record in the declared order**, and do not prove source revision authority or that all intermediate revisions are present.

### 16.2. Do not LAG across two systems with different revision namespaces

O-103's ERP revision 4 and PARTNER revision 5 **are not a V4→V5 sequence from the same source**. If `LAG` partitions only by tenant/order, you may misinterpret PARTNER V5 as updating ERP V4. In temporal/version audits, **partition by source_system** unless there is a business-confirmed global ordering source.

### 16.3. Finding gaps in revision sequences

```sql
WITH version_steps AS (
    SELECT DISTINCT
        tenant_id,canonical_order_id,source_system,
        source_revision
    FROM dq_win_eligible
    WHERE evaluation_run_id='EVAL-20261210-1200'
),
with_previous AS (
    SELECT
        *,
        LAG(source_revision) OVER (
            PARTITION BY
                tenant_id,canonical_order_id,source_system
            ORDER BY source_revision
        ) AS previous_revision
    FROM version_steps
)
SELECT *
FROM with_previous
WHERE previous_revision IS NOT NULL
  AND source_revision<>previous_revision+1;
```

Expectations may show **no gaps** among multi-revision keys in the fixture, yet `O-103/ERP V4` standing alone **does not prove V1–V3 never existed**. The SQL only detects gaps **between observed revisions**; if the contract requires completeness starting from V1, you need an **independent expected sequence/source manifest**, rather than auto-PASSing when no preceding row is seen.

### 16.4. Building validity intervals: check conflicts first

A historical model might build:

```sql
WITH clean_versions AS (
    -- Placeholder for already reconciled, one row
    -- per (tenant,order,source,revision).
    SELECT
        tenant_id,canonical_order_id,
        source_system,source_revision,
        effective_at,operation
    FROM dq_win_ranked
    WHERE evaluation_run_id='EVAL-20261210-1200'
      AND precedence_tier>=1
      AND tenant_id='TENANT-A'
      AND canonical_order_id='O-104'
),
intervals AS (
    SELECT
        *,
        LEAD(effective_at) OVER (
            PARTITION BY
                tenant_id,canonical_order_id,source_system
            ORDER BY source_revision
        ) AS valid_to_exclusive
    FROM clean_versions
)
SELECT *
FROM intervals
ORDER BY source_revision;
```

For O-104 in the fixture, there are two revisions so the example shows V1 `valid_to=V2 effective_at` and V2 `valid_to=NULL` (currently a tombstone). **Do not apply this raw formula to O-102/O-105** while same-version conflicts remain, or to a source whose effective_at does not advance monotonically with revision: you must check monotonic intervals, overlaps, ties, and business rules before materializing SCD history. The name `clean_versions` here describes a **precondition of the algorithm**, not proof that every key in `dq_win_ranked` is clean.

## 17. As-of/time travel: the representative changes by evaluation milestone

### 17.1. The highest source revision is not always effective

At `2026-12-10T12:00:00Z`:

```text
A/O-106 V1 effective 09 Dec noon -> eligible
A/O-106 V2 effective 11 Dec midnight -> future-effective
Representative as-of 10 Dec noon: row 13 (V1)
```

If evaluating a new snapshot at `2026-12-11T12:00:00Z`, with the same source records and verified revisions, row 14 can become the V2 representative. **Do not retroactively alter a finalized report from the 10th to always use the newest version** unless the contract mandates a versioned restatement.

### 17.2. Event time, effective time, ingestion time, and processing time

| Field | Meaning | Should it be the default sort order? |
| --- | --- | --- |
| `source_event_at` | When the source event occurred | Useful within the same source if semantics are clear |
| `effective_at` | When the business state takes effect | Core for as-of current-state |
| `ingested_at` | When the pipeline recorded the event | Does not replace source order |
| `evaluation_as_of` | Observation cutoff milestone | Must be pinned for replay/historical results |
| `published_at` | When the representative was published | Does not make the source event itself newer |

A source event can arrive late, having an old `event_at` but a recent `ingested_at`. In finance, insurance, or snapshot reporting systems, there may be **bitemporal semantics** (event/effective vs ingestion/known-at) and restatement policies. Never use a single `MAX(timestamp)` for every question.

### 17.3. Late arrival differs from future-effective

`FUTURE_EFFECTIVE` is an event already observed whose business validity is in the future. `LATE_ARRIVAL` is an event with an old business event time whose ingestion is later than expected. An event can be both “late” relative to SLA and valid for a restatement. Record:

```text
event time
received/committed time
effective time
watermark/finalization cutoff
evaluation as-of
restatement policy and version
```

If a report is already **FINAL** and an event arrives late, the corrected version may differ from the old one, but you must evaluate the timeliness breach, consumers, and separate versions; never silently overwrite a sent report.

### 17.4. Missing historical snapshot ⇒ non-reproducible

If raw sources are updated in-place or a source event's payload is overwritten without versioning, re-running the same SQL on the 11th can return a different result from the 10th. **Do not claim a historical query is reproducible** solely because it has `WHERE effective_at<=:as_of`. You need an immutable raw snapshot, policy/normalizer version, source event lineage, and expected manifest.

## 18. DISTINCT ON and ROW_NUMBER: choosing syntax based on evidence

PostgreSQL supports:

```sql
SELECT DISTINCT ON (
    tenant_id,canonical_order_id
)
    tenant_id,canonical_order_id,
    row_id,operation,amount_cents
FROM dq_win_eligible
WHERE evaluation_run_id='EVAL-20261210-1200'
ORDER BY
    tenant_id,canonical_order_id,
    source_priority ASC,
    source_revision DESC,
    effective_at DESC,
    source_event_at DESC,
    ingested_at ASC,
    row_id ASC;
```

### 18.1. When is DISTINCT ON appropriate?

`DISTINCT ON` returns **the first row in each group according to `ORDER BY`** and can be concise/efficient when query/index alignment is favorable. However:

- Grouping columns in `DISTINCT ON` must match the leading prefix of `ORDER BY` per PostgreSQL rules.
- Without a sufficiently disambiguating order, the “first row” **is not reliably deterministic**.
- It also does not detect same-revision conflicts if only the first row is taken.
- The syntax is **PostgreSQL-specific**, not portable like `ROW_NUMBER` across standard-window DBs.

### 18.2. Do not use two SQL queries returning the same row count to prove correctness

If both `DISTINCT ON` and `ROW_NUMBER=1` return 10 rows, that only confirms **group count**. You must compare **row IDs under the policy**, **same-tier variants**, **invalid/future statuses**, **manifest coverage**, and the release gate. Two algorithms that share the same wrong `ORDER BY` can still return the exact same 10-row set.

### 18.3. When is ROW_NUMBER better?

`ROW_NUMBER` is more flexible when:

- You need `rn=1` while preserving `rn=2,3,...` for audit.
- You need `DENSE_RANK`/`COUNT OVER`/`LAG` in the same window pipeline.
- You need portable SQL or multi-stage scoring/group verdicts.
- You need to evaluate **ties before final selection**.

To optimize, inspect an authoritative `EXPLAIN (ANALYZE,BUFFERS)`; never claim one function is always faster without benchmarking on the real workload.

## 19. Selecting a representative to inspect, fix, and publish: three workflows

### 19.1. Error investigation: the exemplar can be arbitrary but must be clearly labeled

A triage dashboard may pick one `row_id` as an example, such as the lowest one:

```sql
SELECT
    tenant_id,canonical_order_id,
    MIN(row_id) AS example_row_id,
    COUNT(*) AS emission_n
FROM dq_win_eligible
WHERE evaluation_run_id='EVAL-20261210-1200'
GROUP BY tenant_id,canonical_order_id
HAVING COUNT(*)>1;
```

`MIN(row_id)` here is only a **display exemplar**; it must not be aliased `correct_row_id` or `business_truth`. It could be an old/erroneous version or a record from a less authoritative source. Full evidence/refs for the other rows must be provided during triage.

### 19.2. Fixing errors: detecting same-key conflicts and requiring an oracle

For O-102/O-105, remediation may require:

- Confirming how many events the ERP source emitted at one revision and whether the event contract was violated.
- Reconciling against the ledger/authoritative reference or a new versioned source correction.
- Preserving both amounts as evidence with status `WITHHELD_CONFLICT`.
- Applying a winner only when an **approved correction rule/version + source evidence** exists; never use `MAX(amount)` automatically.
- Regenerating downstream current-state/reports against the pinned input snapshot and QA.

### 19.3. Publishing: separate candidates from approved sources

A workflow should have these states:

```text
RAW_CAPTURED
INPUT_EVALUATED
RANKED_CANDIDATE
TOP_TIER_CONSISTENCY_CHECKED
WITHHELD_CONFLICT / INVALID / FUTURE_EFFECTIVE
BUSINESS_APPROVED
PUBLISHED_VERSIONED
CONSUMER_ACKNOWLEDGED (if required)
```

**Do not use a single `is_latest=true` flag to represent all these states.** It hides the fact that a record was only ranked, lacks oracle/approval, and might even have been DELETED.

## 20. “Most complete record” is a different policy

In a customer profile dataset, you might want to keep the record with the most valid fields. Example:

```sql
SELECT
    record_id,tenant_id,customer_key,
    ROW_NUMBER() OVER (
        PARTITION BY tenant_id,customer_key
        ORDER BY
            (
                CASE WHEN email_valid THEN 1 ELSE 0 END
              + CASE WHEN phone_valid THEN 1 ELSE 0 END
              + CASE WHEN address_valid THEN 1 ELSE 0 END
            ) DESC,
            source_priority ASC,
            source_event_at DESC,
            record_id ASC
    ) AS rn
FROM validated_customer_records;
```

**This is a syntax sample on a hypothetical table**, not advice to pick “more fields = more accurate”. The three `*_valid` flags must come from authoritative DQ rules; a non-empty email does not prove the email is accurate, and `address_valid` may matter less than verified identity. For high-accuracy data, **source trust and verified identity** are usually mandatory gates, not just score components.

### 20.1. Completeness ties must not be broken by an arbitrary ID

Two profiles both have 3/3 non-null fields, but one has someone else's email. Picking the smaller ID for stability does not make the data right. You need **field-level authority**, conflict checks, and review. Returning `NEEDS_REVIEW` may be required instead of forcing a winner.

### 20.2. Do not synthesize a “Frankenstein” row

```sql
-- ANTI-PATTERN: columns may come from different rows,
-- creating a record that never existed.
SELECT
    tenant_id,customer_key,
    MAX(email) AS email,
    MAX(phone) AS phone,
    MAX(address) AS address
FROM validated_customer_records
GROUP BY tenant_id,customer_key;
```

If **per-field survivorship** is desired, there must be an explicit policy per attribute, source lineage, and correlation constraints. The output is then **a composite resolved record** with field provenance—**do not call it “selecting an original representative record”**.

### 20.3. Cases where multiple records must be kept

An order with multiple shipment lines is a **valid one-to-many relationship**; collapsing them with `ROW_NUMBER PARTITION BY order_id` will lose shipments. If you need one row/order to compute revenue, **aggregate shipment facts at the right grain and then join order**; do not arbitrarily pick one representative shipment and multiply/subtract money.

## 21. Representative output is a versioned projection

### 21.1. Store enough lineage to replay the selection

An approved current row should have:

```text
publication_version
evaluation_run_id
source snapshot/manifest version
tenant + canonical business key
representative raw row ID
source system + source revision + source event ID
source_event_at / effective_at / evaluation_as_of
canonicalization policy version
source priority policy version
top-tier content conflict finding state
quality rule set/build/reference version
business approval ref + time
source file/object/version/offset evidence
```

If you only keep `amount_cents` and drop `source_revision`/`row_id`, explaining later why two report versions differ becomes nearly impossible to reproduce.

### 21.2. Do not confuse source event ID with emission row ID

O-100 has two emissions, 1 and 2, yet the **same `source_event_id=E100`**. Two row IDs do not imply **two business events**. Conversely, O-108 has two source_event_ids E108A/E108B with the same canonical value and content marker; do not label it a same-event retry unless the source proves it.

### 21.3. Publication version and as-of do not replace each other

Two publishes with the same as-of can differ because:

- Source snapshot was corrected/amended after verification.
- Normalization policy from `trim-v1` to `trim-v2` was approved.
- Authority mapping or a critical rule was revised.
- A conflicting pair was business-adjudicated.

There should be an immutable `publication_version`, `supersedes`, diff audit, and consumer notification when needed. Never overwrite a delivered PDF/dashboard/report and claim it was “never wrong”.

## 22. Performance: WindowAgg and sorting on large datasets

### 22.1. Fundamental cost of WINDOW

For `ROW_NUMBER() PARTITION BY tenant,key ORDER BY priority,version,time`, the engine usually needs the input sorted by the partition/order columns (via a sort or suitable index path). For \(N\) rows, comparison sorting is typically modeled near \(O(N\log N)\); if the input is already suitably ordered or partition pruning works well, work can be reduced further. Actual cost depends on:

- Row count, distinct keys, and **max group size**.
- Key width, collation, NULL fractions, and canonicalization function.
- Memory/sort spill/temp I/O.
- Parallelism and network redistribution in distributed systems.
- Index/selectivity, cache, concurrent writes, and VACUUM.
- Number of window clauses with **different `ORDER BY`s**, which can force additional sorts.

**Do not measure speed solely by returned rows:** A query returning 10 rows may have scanned/sorted 100 million rows; small output does not mean small cost.

### 22.2. Inspect an approved execution plan

```sql
EXPLAIN (ANALYZE,BUFFERS,VERBOSE)
SELECT
    tenant_id,canonical_order_id,
    row_id,rn,precedence_tier
FROM dq_win_ranked
WHERE evaluation_run_id='EVAL-20261210-1200'
  AND rn=1;
```

With the 19-row fixture, PostgreSQL may choose **Seq Scan + Sort + WindowAgg** and run very quickly; do not build “benchmarks” from a tiny example. In production, `EXPLAIN ANALYZE` **actually executes the query** and can cause I/O; measure only in an approved environment/cost budget.

Useful plan fields:

| Field/node | Question |
| --- | --- |
| `Seq Scan` / `Index Scan` | How many rows/partitions were read? |
| `Sort` / `Incremental Sort` | Are many keys sorted or spilling to disk? |
| `WindowAgg` | How many rows did the window process? |
| `actual vs estimated rows` | Are statistics/cardinalities significantly off? |
| `Buffers read/hit` | Is cache or storage the bottleneck? |
| `temp read/written` | Sort spill, memory pressure |
| `Rows Removed by Filter` | Is filtering too late or early with correct semantics? |
| `Execution Time` | Latency under specific test conditions |

### 22.3. Indexes match the access pattern, not magic

```sql
CREATE INDEX dq_win_raw_batch_key_idx
ON dq_win_raw_emissions (
    batch_id,tenant_id,
    (BTRIM(raw_order_id)),
    source_system,
    source_revision DESC,
    effective_at DESC,
    source_event_at DESC,
    ingested_at ASC,
    row_id ASC
);

CREATE INDEX dq_win_raw_event_identity_idx
ON dq_win_raw_emissions (
    batch_id,tenant_id,
    source_system,source_event_id
);
```

Only create indexes if the real workload benefits; indexes increase **write amplification, storage, WAL/bloat, and vacuum cost**. `source_priority` lives in the joined policy table, so an index on raw `source_system` **cannot automatically sort by priority rank**; the planner may still sort after the join. If you materialize priority/canonical fields to optimize, you must pin the **policy version** and reprocess when the policy changes, rather than letting a stale cached value pick the wrong source.

### 22.4. Filter before ranking while preserving coverage audit

Filtering `batch_id`, tenant, cutoff, and validity **before** the window can reduce input. However:

- You must keep an **audit of excluded rows** and the expected source manifest.
- Do not filter `operation='UPSERT'` before ranking because it drops DELETE tombstones.
- Do not filter `source_system='ERP'` if some keys exist only in PARTNER and the contract allows fallback.
- Do not filter `amount_cents IS NOT NULL` before selecting current because valid DELETEs have NULL amount.
- Do not drop same-version conflicting records with `DISTINCT` before counting content variants.

Being faster by **dropping erroneous data outright** is not an acceptable improvement.

## 23. Windows on streaming, partitioning, and CDC

### 23.1. Not every microbatch contains the full history

If today's microbatch only has ERP V1 for O-101 while V2 was in a previous batch, running `ROW_NUMBER` over **the current microbatch** could pick V1 as current, **downgrading the version**. You need:

```text
incoming new source events
+ authoritative active/history state by full logical key
+ watermark/replay horizon/version contract
-> compare and update current candidate atomically
```

With CDC, a key can span multiple partitions or source versions. **Batch-local uniqueness does not prove global current-state correctness**.

### 23.2. Partitioning and the global winner

If physically partitioned by `ingested_day`, the same key O-101 has V1 on Dec 08 and V2 on Dec 09. Each partition independently picking `rn=1` still produces **two representatives**, not one current row. You need a **global merge by logical key** or an atomic current key registry.

On the other hand, partitioning by `tenant+hash(canonical_order)` can co-locate the same key for ranking, but tenant hot keys and rebalancing can cause skew. **The partition key must serve the correctness scope**, not just data distribution.

### 23.3. Tombstones, rollbacks, and out-of-order delivery

If O-104 V2 DELETE arrives before V1 UPSERT due to network ordering:

```text
arrival first:  V2 DELETE
arrival second: V1 UPSERT
```

Do not use `last-write-wins by ingested_at` because it resurrects the order after DELETE. Select by **source revision/effective policy**; V1 is a stale event. If source revisions are non-monotonic or a source snapshot is lost, reject/withhold rather than automatically applying arrival order.

### 23.4. Checkpoints and idempotency

```text
read source event
 -> validate envelope + canonicalize
 -> compare source revision/authority and tie/conflict policy
 -> update current state / append audit findings / outbox
 -> durable commit
 -> checkpoint/ack source progress
```

If you ack the source before a durable sink commit, a crash can **lose records**. If the sink commits before ack without idempotency, retries create **duplicate rows/notifications**. You need transactional coordination, compare-and-swap/unique keys, and a versioned idempotency ledger, not blind trust in a broker's exactly-once claim.

### 23.5. State TTL and retention

Do not let key state expire after 7 days when the source allows 90-day backfill/replay while still claiming **global uniqueness/currentness**. Yet retaining raw PII indefinitely also carries retention risk; separate **minimal non-sensitive key-state/evidence** from raw payloads and define it per governance policy. When history is insufficient, publish **HISTORY_SCOPE_UNVERIFIED**, not a fake PASS.

## 24. A source correction differs from a technical tie-break

When O-102 ERP V1 has amounts 20.000/22.000:

- If the producer confirms E102B was emitted in error, record a correction event/version with evidence or event invalidation per policy; then re-evaluate.
- If the accounting ledger shows E102B is the right value, you must still determine **why the revision did not change**; a source data contract may have been violated.
- Without an oracle, keep **WITHHELD_CONFLICT**. Do not use a later timestamp as proof of accuracy.
- If an incorrect value was already published, correction may require **report restatement, audit, and consumer notification**.

A stable `ROW_NUMBER=1` via lowest row_id **does not replace the source correction process**. Authority over representative selection rests in **business rules and authoritative sources**, not in a convenient SQL property.

## 25. Java 17: reconciling the representative selection policy independently of SQL

The example below uses **pure JDK 17**, requiring no JDBC or external libraries. It reconstructs the **19-emission** fixture to:

- Use a fixed `Instant` clock instead of `Instant.now()`.
- Check valid event timestamp, as-of, source authority, and canonicalization.
- Group by **`(tenant,canonical_order_id)`**.
- Sort with the same order: **source priority → revision → effective time → event time → ingestion time → row ID**.
- **Check all top-tier content signatures** before accepting a technical winner.
- Return `PROPOSED_ACTIVE`, `DELETE_TOMBSTONE`, and `WITHHELD_CONFLICT` separately.
- Reconcile the key set against an **independent manifest**, never deriving expected keys from observed data.
- Assert row counts, states, and row IDs matching the SQL fixture.

This is a **logic verification model**; it does not read/delete data or publish any current table; timestamps and authority levels are synthetically declared.

### 25.1. Complete Java code

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class RepresentativeWindowPolicyDemo {
    enum Op { UPSERT, DELETE }

    enum InputState {
        ELIGIBLE,
        INVALID_KEY,
        INVALID_EVENT_TIME,
        UNKNOWN_SOURCE_AUTHORITY,
        AFTER_EVALUATION_SNAPSHOT,
        FUTURE_EFFECTIVE
    }

    enum Decision {
        PROPOSED_ACTIVE,
        DELETE_TOMBSTONE,
        WITHHELD_CONFLICT
    }

    record Emission(
        int rowId,
        String tenant,
        String rawOrderId,
        String sourceSystem,
        int sourceRevision,
        String sourceEventId,
        Instant sourceEventAt,
        Instant effectiveAt,
        Instant ingestedAt,
        Op operation,
        Long amountCents,
        String payloadMarker
    ) {}

    record LogicalKey(
        String tenant,
        String canonicalOrderId
    ) {}

    record BusinessSignature(
        Op operation,
        Long amountCents,
        String payloadMarker
    ) {}

    record DecisionLine(
        LogicalKey key,
        int proposedRowId,
        int eligibleEmissions,
        int topTierEmissions,
        int topBusinessContentVariants,
        int topRawKeySpellings,
        Decision decision
    ) {}

    record Summary(
        int captured,
        int eligible,
        int invalidEventTime,
        int futureEffective,
        int logicalKeys,
        int duplicateGroups,
        int extraEmissions,
        int topTierTotal,
        int proposedActive,
        int tombstones,
        int withheldConflicts,
        boolean expectedKeysMatch
    ) {}

    static Instant ts(String raw) {
        return raw==null ? null : Instant.parse(raw);
    }

    static Emission e(
        int id,String tenant,String rawOrder,
        String source,int revision,String eventId,
        String eventAt,String effectiveAt,String ingestedAt,
        Op op,Long amount,String marker
    ) {
        return new Emission(
            id,tenant,rawOrder,source,revision,eventId,
            ts(eventAt),ts(effectiveAt),ts(ingestedAt),
            op,amount,marker
        );
    }

    static List<Emission> fixture() {
        return List.of(
            e(1,"TENANT-A","O-100","ERP",1,"E100",
                "2026-12-08T08:00:00Z",
                "2026-12-08T08:00:00Z",
                "2026-12-08T08:01:00Z",
                Op.UPSERT,10000L,"P-100-10K"),
            e(2,"TENANT-A","O-100","ERP",1,"E100",
                "2026-12-08T08:00:00Z",
                "2026-12-08T08:00:00Z",
                "2026-12-08T08:11:00Z",
                Op.UPSERT,10000L,"P-100-10K"),
            e(3,"TENANT-A","O-101","ERP",1,"E101V1",
                "2026-12-08T09:00:00Z",
                "2026-12-08T09:00:00Z",
                "2026-12-08T09:01:00Z",
                Op.UPSERT,12000L,"P-101-V1"),
            e(4,"TENANT-A","O-101","ERP",2,"E101V2",
                "2026-12-09T09:00:00Z",
                "2026-12-09T09:00:00Z",
                "2026-12-09T09:01:00Z",
                Op.UPSERT,12500L,"P-101-V2"),
            e(5,"TENANT-A","O-102","ERP",1,"E102A",
                "2026-12-09T09:00:00Z",
                "2026-12-09T09:00:00Z",
                "2026-12-09T09:01:00Z",
                Op.UPSERT,20000L,"P-102-A"),
            e(6,"TENANT-A","O-102","ERP",1,"E102B",
                "2026-12-09T10:00:00Z",
                "2026-12-09T10:00:00Z",
                "2026-12-09T10:01:00Z",
                Op.UPSERT,22000L,"P-102-B"),
            e(7,"TENANT-A","O-103","PARTNER",5,
                "E103PARTNER",
                "2026-12-09T08:00:00Z",
                "2026-12-09T08:00:00Z",
                "2026-12-09T08:01:00Z",
                Op.UPSERT,30000L,"P-103-PARTNER"),
            e(8,"TENANT-A","O-103","ERP",4,
                "E103ERP",
                "2026-12-09T07:00:00Z",
                "2026-12-09T07:00:00Z",
                "2026-12-09T07:01:00Z",
                Op.UPSERT,31000L,"P-103-ERP"),
            e(9,"TENANT-A","O-104","ERP",1,
                "E104V1",
                "2026-12-08T07:00:00Z",
                "2026-12-08T07:00:00Z",
                "2026-12-08T07:01:00Z",
                Op.UPSERT,40000L,"P-104-V1"),
            e(10,"TENANT-A","O-104","ERP",2,
                "E104V2DELETE",
                "2026-12-09T10:00:00Z",
                "2026-12-09T10:00:00Z",
                "2026-12-09T10:01:00Z",
                Op.DELETE,null,"P-104-TOMBSTONE"),
            e(11,"TENANT-A","O-105","ERP",3,
                "E105A",
                "2026-12-09T11:00:00Z",
                "2026-12-09T11:00:00Z",
                "2026-12-09T11:01:00Z",
                Op.UPSERT,50000L,"P-105-A"),
            e(12,"TENANT-A","O-105","ERP",3,
                "E105B",
                "2026-12-09T11:00:00Z",
                "2026-12-09T11:00:00Z",
                "2026-12-09T11:02:00Z",
                Op.UPSERT,55000L,"P-105-B"),
            e(13,"TENANT-A","O-106","ERP",1,
                "E106V1",
                "2026-12-09T12:00:00Z",
                "2026-12-09T12:00:00Z",
                "2026-12-09T12:01:00Z",
                Op.UPSERT,60000L,"P-106-V1"),
            e(14,"TENANT-A","O-106","ERP",2,
                "E106V2",
                "2026-12-10T10:00:00Z",
                "2026-12-11T00:00:00Z",
                "2026-12-10T10:01:00Z",
                Op.UPSERT,62000L,"P-106-V2"),
            e(15,"TENANT-B","O-100","ERP",1,
                "E-B100",
                "2026-12-09T08:00:00Z",
                "2026-12-09T08:00:00Z",
                "2026-12-09T08:01:00Z",
                Op.UPSERT,7000L,"P-B100"),
            e(16,"TENANT-A","O-107","ERP",1,
                "E107BAD",
                null,
                "2026-12-09T15:00:00Z",
                "2026-12-09T15:01:00Z",
                Op.UPSERT,8000L,"P-107-V1"),
            e(17,"TENANT-A","O-107","ERP",1,
                "E107GOOD",
                "2026-12-09T15:00:00Z",
                "2026-12-09T15:00:00Z",
                "2026-12-09T15:02:00Z",
                Op.UPSERT,8000L,"P-107-V1"),
            e(18,"TENANT-A","O-108","ERP",1,
                "E108A",
                "2026-12-09T16:00:00Z",
                "2026-12-09T16:00:00Z",
                "2026-12-09T16:01:00Z",
                Op.UPSERT,9000L,"P-108-V1"),
            e(19,"TENANT-A"," O-108 ","ERP",1,
                "E108B",
                "2026-12-09T16:00:00Z",
                "2026-12-09T16:00:00Z",
                "2026-12-09T16:02:00Z",
                Op.UPSERT,9000L,"P-108-V1")
        );
    }

    static final Map<String,Integer> SOURCE_PRIORITY =
        Map.of("ERP",1,"PARTNER",2);

    static String canonicalOrder(String raw) {
        if (raw==null) return null;
        // Same fixture semantics as PostgreSQL
        // BTRIM(raw): strip ASCII space at both ends.
        int left=0;
        int right=raw.length();
        while (left<right && raw.charAt(left)==' ') {
            left++;
        }
        while (right>left
                && raw.charAt(right-1)==' ') {
            right--;
        }
        if (left==right) return null;
        return raw.substring(left,right);
    }

    static InputState classify(
        Emission e,Instant asOf
    ) {
        if (canonicalOrder(e.rawOrderId())==null) {
            return InputState.INVALID_KEY;
        }
        if (e.sourceEventAt()==null) {
            return InputState.INVALID_EVENT_TIME;
        }
        if (!SOURCE_PRIORITY.containsKey(e.sourceSystem())) {
            return InputState.UNKNOWN_SOURCE_AUTHORITY;
        }
        if (e.sourceEventAt().isAfter(asOf)
                || e.ingestedAt().isAfter(asOf)) {
            return InputState.AFTER_EVALUATION_SNAPSHOT;
        }
        if (e.effectiveAt().isAfter(asOf)) {
            return InputState.FUTURE_EFFECTIVE;
        }
        return InputState.ELIGIBLE;
    }

    static final Comparator<Emission> REPRESENTATIVE_ORDER =
        Comparator
            .comparingInt(
                (Emission e) -> SOURCE_PRIORITY.get(
                    e.sourceSystem()
                )
            )
            .thenComparing(
                Comparator.comparingInt(
                    Emission::sourceRevision
                ).reversed()
            )
            .thenComparing(
                Emission::effectiveAt,
                Comparator.reverseOrder()
            )
            .thenComparing(
                Emission::sourceEventAt,
                Comparator.reverseOrder()
            )
            .thenComparing(Emission::ingestedAt)
            .thenComparingInt(Emission::rowId);

    static Set<LogicalKey> expectedManifest() {
        // Independent synthetic manifest: never
        // derive expected keys from observed rows.
        return Set.of(
            new LogicalKey("TENANT-A","O-100"),
            new LogicalKey("TENANT-A","O-101"),
            new LogicalKey("TENANT-A","O-102"),
            new LogicalKey("TENANT-A","O-103"),
            new LogicalKey("TENANT-A","O-104"),
            new LogicalKey("TENANT-A","O-105"),
            new LogicalKey("TENANT-A","O-106"),
            new LogicalKey("TENANT-A","O-107"),
            new LogicalKey("TENANT-A","O-108"),
            new LogicalKey("TENANT-B","O-100")
        );
    }

    static void check(
        String label,boolean condition
    ) {
        if (!condition) {
            throw new AssertionError(
                "Failed assertion: " + label
            );
        }
    }

    static void equal(
        String label,Object actual,Object expected
    ) {
        if (!Objects.equals(actual,expected)) {
            throw new AssertionError(
                label + ": expected=" + expected
                    + " actual=" + actual
            );
        }
    }

    static Summary evaluate(
        List<Emission> rows,
        Instant asOf,
        Set<LogicalKey> expected
    ) {
        Map<InputState,Integer> inputCounts =
            new EnumMap<>(InputState.class);
        Map<LogicalKey,List<Emission>> groups =
            new HashMap<>();

        for (Emission row : rows) {
            InputState state=classify(row,asOf);
            inputCounts.merge(state,1,Integer::sum);
            if (state!=InputState.ELIGIBLE) {
                System.out.printf(
                    "row=%d input=%s%n",row.rowId(),state
                );
                continue;
            }
            LogicalKey key=new LogicalKey(
                row.tenant(),
                canonicalOrder(row.rawOrderId())
            );
            groups.computeIfAbsent(
                key,k -> new ArrayList<>()
            ).add(row);
        }

        int duplicateGroups=0;
        int extraEmissions=0;
        int topTierTotal=0;
        Map<Decision,Integer> decisions =
            new EnumMap<>(Decision.class);
        List<DecisionLine> results=new ArrayList<>();

        for (var group : groups.entrySet()) {
            List<Emission> ordered =
                new ArrayList<>(group.getValue());
            ordered.sort(REPRESENTATIVE_ORDER);
            Emission chosen=ordered.get(0);

            if (ordered.size()>1) {
                duplicateGroups++;
                extraEmissions+=ordered.size()-1;
            }

            int winningAuthority=SOURCE_PRIORITY.get(
                chosen.sourceSystem()
            );
            int winningRevision=chosen.sourceRevision();
            List<Emission> topTier=new ArrayList<>();
            for (Emission row : ordered) {
                if (SOURCE_PRIORITY.get(
                        row.sourceSystem()
                    )==winningAuthority
                    && row.sourceRevision()==winningRevision) {
                    topTier.add(row);
                }
            }
            topTierTotal+=topTier.size();

            Set<BusinessSignature> signatures =
                new HashSet<>();
            Set<String> rawSpellings = new HashSet<>();
            for (Emission row : topTier) {
                signatures.add(new BusinessSignature(
                    row.operation(),row.amountCents(),
                    row.payloadMarker()
                ));
                rawSpellings.add(row.rawOrderId());
            }

            Decision decision =
                signatures.size()!=1
                ? Decision.WITHHELD_CONFLICT
                : chosen.operation()==Op.DELETE
                    ? Decision.DELETE_TOMBSTONE
                    : Decision.PROPOSED_ACTIVE;

            decisions.merge(decision,1,Integer::sum);
            results.add(new DecisionLine(
                group.getKey(),chosen.rowId(),
                ordered.size(),topTier.size(),
                signatures.size(),rawSpellings.size(),
                decision
            ));
        }

        results.sort(
            Comparator
                .comparing(
                    (DecisionLine r) -> r.key().tenant()
                )
                .thenComparing(
                    r -> r.key().canonicalOrderId()
                )
        );
        Map<LogicalKey,Integer> expectedRows =
            Map.ofEntries(
                Map.entry(
                    new LogicalKey("TENANT-A","O-100"),1
                ),
                Map.entry(
                    new LogicalKey("TENANT-A","O-101"),4
                ),
                Map.entry(
                    new LogicalKey("TENANT-A","O-102"),6
                ),
                Map.entry(
                    new LogicalKey("TENANT-A","O-103"),8
                ),
                Map.entry(
                    new LogicalKey("TENANT-A","O-104"),10
                ),
                Map.entry(
                    new LogicalKey("TENANT-A","O-105"),11
                ),
                Map.entry(
                    new LogicalKey("TENANT-A","O-106"),13
                ),
                Map.entry(
                    new LogicalKey("TENANT-A","O-107"),17
                ),
                Map.entry(
                    new LogicalKey("TENANT-A","O-108"),18
                ),
                Map.entry(
                    new LogicalKey("TENANT-B","O-100"),15
                )
            );

        for (DecisionLine line : results) {
            equal(
                "chosen representative " + line.key(),
                line.proposedRowId(),expectedRows.get(
                    line.key()
                )
            );
            System.out.printf(
                "%s/%s proposed_row=%d emissions=%d "
                    + "top_tier=%d signatures=%d "
                    + "raw_spellings=%d decision=%s%n",
                line.key().tenant(),
                line.key().canonicalOrderId(),
                line.proposedRowId(),
                line.eligibleEmissions(),
                line.topTierEmissions(),
                line.topBusinessContentVariants(),
                line.topRawKeySpellings(),
                line.decision()
            );
        }
        check(
            "tenants and manifest coverage",
            groups.keySet().equals(expected)
        );

        int eligible=inputCounts.getOrDefault(
            InputState.ELIGIBLE,0
        );
        return new Summary(
            rows.size(),
            eligible,
            inputCounts.getOrDefault(
                InputState.INVALID_EVENT_TIME,0
            ),
            inputCounts.getOrDefault(
                InputState.FUTURE_EFFECTIVE,0
            ),
            groups.size(),duplicateGroups,extraEmissions,
            topTierTotal,
            decisions.getOrDefault(
                Decision.PROPOSED_ACTIVE,0
            ),
            decisions.getOrDefault(
                Decision.DELETE_TOMBSTONE,0
            ),
            decisions.getOrDefault(
                Decision.WITHHELD_CONFLICT,0
            ),
            groups.keySet().equals(expected)
        );
    }

    public static void main(String[] args) {
        Instant asOf=Instant.parse(
            "2026-12-10T12:00:00Z"
        );
        Summary s=evaluate(
            fixture(),asOf,expectedManifest()
        );
        equal("captured",s.captured(),19);
        equal("eligible",s.eligible(),17);
        equal("invalid event time",s.invalidEventTime(),1);
        equal("future-effective",s.futureEffective(),1);
        equal("logical keys",s.logicalKeys(),10);
        equal("duplicate groups",s.duplicateGroups(),7);
        equal("extra emissions",s.extraEmissions(),7);
        equal("top-tier emissions",s.topTierTotal(),14);
        equal("proposed active",s.proposedActive(),7);
        equal("tombstones",s.tombstones(),1);
        equal("conflicts",s.withheldConflicts(),2);
        check("expected set",s.expectedKeysMatch());

        System.out.printf(
            "TOTAL captured=%d eligible=%d invalid_time=%d "
                + "future=%d keys=%d dup_groups=%d extras=%d "
                + "top_tier_rows=%d proposed=%d tombstone=%d "
                + "conflict=%d manifest_match=%s%n",
            s.captured(),s.eligible(),s.invalidEventTime(),
            s.futureEffective(),s.logicalKeys(),
            s.duplicateGroups(),s.extraEmissions(),
            s.topTierTotal(),s.proposedActive(),
            s.tombstones(),s.withheldConflicts(),
            s.expectedKeysMatch()
        );
    }
}
```

### 25.2. Expected results per policy

```text
row=14 input=FUTURE_EFFECTIVE
row=16 input=INVALID_EVENT_TIME

TENANT-A/O-100 proposed_row=1  decision=PROPOSED_ACTIVE
TENANT-A/O-101 proposed_row=4  decision=PROPOSED_ACTIVE
TENANT-A/O-102 proposed_row=6  decision=WITHHELD_CONFLICT
TENANT-A/O-103 proposed_row=8  decision=PROPOSED_ACTIVE
TENANT-A/O-104 proposed_row=10 decision=DELETE_TOMBSTONE
TENANT-A/O-105 proposed_row=11 decision=WITHHELD_CONFLICT
TENANT-A/O-106 proposed_row=13 decision=PROPOSED_ACTIVE
TENANT-A/O-107 proposed_row=17 decision=PROPOSED_ACTIVE
TENANT-A/O-108 proposed_row=18 decision=PROPOSED_ACTIVE
TENANT-B/O-100 proposed_row=15 decision=PROPOSED_ACTIVE

TOTAL captured=19 eligible=17 invalid_time=1 future=1
      keys=10 dup_groups=7 extras=7 top_tier_rows=14
      proposed=7 tombstone=1 conflict=2 manifest_match=true
```

The program prints **emissions/top-tier/signatures/raw spellings** details on each line; the listing above omits those columns for readability. Input error order follows the fixture `List`; decision lines are sorted by tenant/key. Do not compare using a truncated output string when running tests.

### 25.3. Limitations of the Java code

- Hardcodes the source-policy map and 19 items; does not verify source/manifest signatures or real ERP sources.
- `payloadMarker` is only a synthetic symbol; it does not prove byte content or field-level identity.
- `Map<LogicalKey,List<Emission>>` holds all data in memory; **unsuitable** as-is for hundreds of millions of emissions.
- Uses `Instant` but does not model business calendars/timezones/holidays if the policy uses effective business days.
- Does not handle source policies with equal priorities, temporal authority intervals, or field-specific priorities.
- Lacks external persistence, transactions, checkpoints, restore, outbox, or an idempotent final sink.
- Does not decide global batch release; the demo only verifies **candidate logic**.
- Does not execute delete operations, auto-repairs, or report changes.

**Key takeaway:** You can write an independent test suite to reconcile the **10 representative row IDs and 7/1/2 verdict counts** against SQL. However, fixture numbers **are not production test results**; Content QA/execution checks and environment verification are performed separately per procedure.

## 26. From small tables to hundreds of millions of rows: how to select without losing control

### 26.1. Full window scan is a reference approach, not always meant to run every minute

A current-state service receives a few thousand new events per minute yet holds hundreds of millions of historical rows. Re-running `ROW_NUMBER` over the **entire history** every minute can be very expensive. There are two main directions:

| Approach | Benefit | Conditions and risks |
| --- | --- | --- |
| **Batch full snapshot window** | Reproducible, audits the entire source frame, simple semantics | Requires complete data, large sorts/shuffles, and snapshots |
| **Incremental key-state candidate** | Processes only recently changed keys | State must hold sufficient history/retractions, atomicity, as-of logic, and audit |
| **Indexed per-key lookup** | Good for a small set of specific keys | Does not replace full completeness/duplicate audits |
| **Materialized approved current** | Fast read queries | Must refresh with the right version and never mix preview with approved |

Solutions often combine **incremental serving** with **periodic independent full/stratified verification**, depending on policy and cost. If critical verification requires exact full scope, **sampling only helps evaluate performance** and does not replace a release-grade verdict.

### 26.2. When a single order has millions of retries

`ROW_NUMBER` must inspect the entire group even if only one representative is needed. You can pre-aggregate by the same source event ID **after** verifying content integrity:

```text
raw emissions per source event
    -> exact event-payload fingerprint comparison
    -> event duplicate count + evidence refs
    -> one event candidate only when all copies equivalent
    -> business-source version ranking
    -> conflict/version/cutoff gate
```

If the same event ID has two different payloads, never collapse them with `DISTINCT ON` before recording `EVENT_ID_CONTENT_CONFLICT`. If pre-aggregation drops the wrong group, the window runs faster but **the evidence has been destroyed**.

### 26.3. Local top-1 is insufficient when a logical key spans multiple workers

In distributed SQL/Spark-like engines:

```text
Partition P1: O-101 V1
Partition P2: O-101 V2

Local ROW_NUMBER=1 in each partition
  -> still two local winners

Global merge by (tenant,canonical_order)
  -> choose V2 under policy
  -> verify top-tier conflicts across all workers
```

**Partition pruning, salting, shuffle, and top-N pushdown** are valid only if they preserve **global logical key semantics**. Random salting can split O-105's conflicting amounts into two buckets, causing each worker to see only one row and both “PASS”. A final aggregation/merge by the original key is required.

### 26.4. Bounded evidence instead of giant ARRAY_AGG

For a group with 5 million emissions, `ARRAY_AGG(row_id)` can cause out-of-memory failures. Store:

```text
logical key + source authority/version
exact total emission count
exact content variant count (or explicit unverified)
earliest/latest source/ingest timestamps
bounded sample row IDs
reference to immutable full error evidence
rule/model/policy/evaluation run versions
group completeness and audit state
```

**Do not call the content variant count exact** if using approximate hash/count-distinct sketches; distinguish exact from approximate results. If the audit has not completed, the verdict is **UNASSESSED**.

### 26.5. Batch-level consistency across multiple consumer queries

A ranking query on snapshot A, a conflict query on snapshot B, and a publish query on snapshot C can **use three different sets of rows** if sources continuously write. You need a **consistent snapshot/evaluation run** or versioned transactional materialization. In PostgreSQL, transaction snapshot isolation, MVCC, and materialized datasets all matter; **do not infer consistency merely because three SQL queries ran close together**.

### 26.6. Materialize candidate audits with identity

A large-scale system can store:

```text
evaluation_run_id
tenant + canonical business key
proposed row ID
source authority rule version
top-tier content variants
input validity/manifest coverage state
decision state
evidence reference
evaluated_at and evaluator version
```

Using a business key such as `(evaluation_run_id,tenant,canonical_order_id)` on the decision table prevents duplicate findings on retries. Yet if the same key has a conflict, **never overwrite the decision with a later run lacking evidence**; use versioned evaluations and terminal/approval states.

## 27. DQ metrics and monitoring for representative selection

### 27.1. Statistics with clear grain and denominator

| Metric | Unit/denominator | Meaning |
| --- | --- | --- |
| `captured_emissions_n` | Raw delivery rows | Total captures, including retries |
| `invalid_key_rows_n` | Raw rows | Missing/invalid business key |
| `invalid_event_time_rows_n` | Raw rows | Lacking temporal evidence |
| `future_effective_rows_n` | Raw rows | Events effective after the cutoff |
| `eligible_rank_rows_n` | Rows after precheck | Set fed into the window |
| `logical_key_n` | Distinct tenant+canonical key | Denominator of current logical groups |
| `multi_emission_group_n` | Distinct keys | Groups with >1 eligible emission |
| `extra_emission_n` | Eligible rows | Sum of `group_size−1` |
| `top_tier_content_conflict_n` | Distinct keys | Same business tier, differing content |
| `normalization_variant_group_n` | Distinct keys | Multiple raw forms sharing a canonical key |
| `retry_event_group_n` | Source event identities | Duplicate deliveries with same event ID |
| `proposed_active_key_n` | Logical keys | Candidates not yet published |
| `delete_tombstone_key_n` | Logical keys | Latest approved candidate is DELETE |
| `withheld_key_n` | Logical keys | Cannot select accurately |
| `manifest_missing_key_n` | Expected key set | Missing authoritative key |
| `manifest_unexpected_key_n` | Actual key set | Unexpected key |
| `window_evaluation_coverage_pct` | Expected partitions/rules | Evaluation coverage |
| `ranking_policy_version` | Policy dimension | Track drift and reproducibility |
| `query_p95_seconds` | Evaluation runs | Tail latency |
| `sort_spill_bytes_n` | Temp I/O | Memory/sort bottleneck |
| `publication_approval_pending_n` | Candidate key set | Pending governance work |

**Metric keys must not contain PII, account numbers, or raw payloads.** If tenant groups are small, dashboards also need permissions and small-cell privacy checks. Record-level evidence is kept via restricted refs.

### 27.2. Example of calculating rates with the right denominator

The fixture has 17 eligible rows and 7 extra emissions:

\[
\text{Extra-emission share}
=\frac{7}{17}\times100\%\approx41{,}18\%.
\]

With 10 logical keys, there are 2 top-tier conflicts:

\[
\text{Conflict-key share}
=\frac{2}{10}\times100\%=20\%.
\]

These are **two metrics with different units**. Do not say “41,18% of orders have wrong amounts” or “20% of money is wrong”. A current logical key can have multiple emissions that are valid retries; conflict keys are a **subset of causes needing remediation**, not total financial loss.

### 27.3. A ranking pipeline needs more than PASS/FAIL labels

```text
PASS_EXACT_FULL_SCOPE
FAIL_CRITICAL_CONTENT_CONFLICT
FAIL_INVALID_EVENT_OR_KEY
UNASSESSED_EXPECTED_PARTITION_MISSING
UNASSESSED_POLICY_OR_REFERENCE_UNKNOWN
EVALUATION_ERROR
PROPOSED_NOT_YET_APPROVED
PUBLISHED_WITH_AUTHORIZED_EXCEPTION
```

If only 99 out of 100 expected partitions have data, a query over 99 partitions can still assign `rn=1` for every group without **proving full global current-state**. Missing partitions must be **UNASSESSED/FAIL per policy**, never defaulted to 0 duplicates.

### 27.4. Monitoring the decision algorithm itself

Track:

- Rate of missing/unauthorized `source_priority_policy`.
- Number of top-tier same-revision conflicts by source/tenant/time.
- Number of cases where `row_id` had to break a business tie; this can signal rising source ambiguity.
- Number of records excluded due to `NULL source_event_at` or future cutoffs.
- Diff in candidate row IDs when re-running the **same immutable snapshot + policy version**.
- Number of approved business correction decisions whose current projection has not been rebuilt.
- Number of DELETE tombstones “resurrected” downstream.
- Last successful evaluation time and metrics collector freshness.

A `0 conflicts` metric when the pipeline **has stopped running** is not a PASS. Monitor **collector liveness** and rule/pipeline coverage.

## 28. Runbook when the wrong representative is selected

### 28.1. Step 1 — identify artifacts and source versions

```text
incident_id
evaluation_run_id
source snapshot and manifest version
tenant + canonical logical key
policy/build/canonicalization versions
ranking SQL/query hash and parameter as-of
candidate representative row IDs
top-tier content audit and approval refs
published artifact versions and consumers
```

Do not keep only a screenshot saying “O-103 amount changed from yesterday”. Identify **the published version, as-of timestamp, source revision, and query version** for exact reproduction.

### 28.2. Step 2 — distinguish root causes

| Symptom | Investigation branch |
| --- | --- |
| Selected TENANT-B for TENANT-A | Wrong `PARTITION BY` namespace, isolation incident |
| Selected PARTNER V5 instead of ERP V4 | Wrong source authority comparator |
| Selected UPSERT V1 after DELETE V2 | Tombstone filtered/ranked incorrectly |
| Selected V2 O-106 at 10/12 cutoff | Missing future-effective filter |
| Selected O-105 row 11 and published 50k | Same-tier conflict gate bypassed |
| Selected row 16 with NULL event time | Wrong validity gate or NULL ordering |
| Selected one shipment instead of order | Wrong join grain, not merely a ranking bug |
| On rerun with same snapshot, row ID differs | Nondeterministic ORDER BY / snapshot/version drift |
| Reported revenue increases while row counts match | Fan-out or amount fidelity; needs per-key reconciliation |

### 28.3. Step 3 — isolate and remediate with evidence

1. Place the suspect published artifact into `INVALID/RETRACTED` per policy, blocking further releases if critical.
2. Preserve raw evidence/manifest, source event IDs, conflicting values, and approval versions per retention.
3. Re-run precheck/group conflict checks at the **same snapshot/as-of** to confirm root cause.
4. If the authority rule was wrong, obtain business approval and publish a new policy version.
5. If it is a source same-version conflict, request a source correction/ledger adjudication; never pick an arbitrary winner.
6. Rebuild the current projection **as a new version**, without silent overwriting.
7. Reconcile exact key identity/content/DELETE semantics and DQ gates.
8. Regenerate reports/caches/derived data that used the wrong winner; notify consumers according to impact severity.
9. Add a regression test for the exact case that occurred.

### 28.4. Step 4 — verify the fix reached downstream

Do not close the incident just because the SQL query changed:

```text
source policy/source correction approved
new candidate decision verified
new current-state publication version created
old version invalidated with audit
dependent reports/materializations rebuilt
recipient/cache invalidations checked
business effect evidence reviewed
remaining unknowns assigned owners
```

**A correct winner in staging does not automatically fix an already-delivered PDF/BI extract**; separate lineage/versioning and remediation tasks are required.

## 29. Common mistakes with window functions

| Anti-pattern | Why it is wrong | How to fix |
| --- | --- | --- |
| `PARTITION BY order_id` without tenant | Can drop another tenant's records | Full namespace/logical key |
| `ORDER BY ingested_at DESC` for every use case | A later retry can beat a correction | Version/effective/source authority |
| Only `ROW_NUMBER=1` and assume it is right | Hides conflicting values | Top-tier content audit + gate |
| `RANK=1` assuming one row per group | Ties return multiple rows | Select candidate after group audit |
| `DENSE_RANK` including `row_id` | Masks business ties | Separate business precedence rank |
| `MAX(version),MAX(amount)` | Two values may come from different rows | Select whole row + authoritative fields |
| `SUM(DISTINCT amount)` to fix fan-out | Drops distinct orders with the same amount | Correct join grain/reconciliation |
| `SELECT DISTINCT` on raw | Loses retry/content conflict evidence | Immutable emission ledger |
| Dropping `DELETE` before ranking | Resurrects deleted records | Tombstones must participate in ranking |
| `COALESCE(event_time,'infinity')` | NULL can beat every valid event | Explicit invalid/unknown |
| `NULLS LAST` instead of validation | An all-NULL group still gets rn=1 | Validity rules before ranking |
| `LAST_VALUE` default frame | Returns last in the current frame | Explicit frame to unbounded following |
| Treating `FIRST_VALUE` as single-row | Still multiple rows; joins can multiply data | `rn=1` or genuine distinct group |
| Copying `QUALIFY` from another dialect | Does not run in standard PostgreSQL | CTE/subquery |
| Filtering ERP before checking authority fallback | PARTNER-only keys are lost | Apply policy per group, audit alternatives |
| Comparing revision numbers across sources | Namespaces are not shared | Source authority precedence |
| Picking newest before cutoff filter | Future version beats historical | Precheck as-of before ranking |
| Deleting `rn>1` rows from raw | Loses history/forensics | Separate projection/tombstone |
| `INSERT final` from candidates despite conflict | Publishes wrong values | Critical release gate |
| Full window every second over entire history | Expensive I/O/sort | Incremental state + independent audit |
| Local top-1 by ingest partition | Two winners for one global key | Global merge/registry |
| Testing only output row count | Counts can match while keys are missing/duplicated | Two-way manifest anti-joins |
| Dropping NULL-key rows for a clean query | Fails to report validity errors | Raw precheck count/failed state |
| Changing policy without pinning version | Reruns are non-reproducible | Versioned policy/snapshot |
| Missing `source_priority` dropped by INNER JOIN | Creates false coverage | LEFT JOIN + UNKNOWN state |
| Benchmarking only P95, ignoring coverage | Faster because partitions were skipped | Exact findings/coverage diff |
| Keeping raw IDs/PII in metrics | Privacy/retention risk | Aggregates + restricted evidence |
| Treating top-3 sample as full conflict evidence | Hides rare variants | Exact count + bounded sample + full ref |
| Treating temporary candidate as approved | Governance/release bug | Separate decision and approval states |

## 30. Matrix of 90 test scenarios for SQL windows and representative policies

Every test must specify **input snapshot, manifest, tenant, logical key, as-of, source priority version, canonicalization version, expected decision, and source of evidence**. Performance tests must compare **the same scope and accurate results**, not merely wall-clock time.

| ID | Scenario/mutation | Expected result |
| --- | --- | --- |
| T01 | Fixture B-1 has 19 emissions | `captured=19`; do not treat as 19 current orders |
| T02 | Two tenants A/B present | `tenant_n=2`; namespaces are separated |
| T03 | Row 16 missing `source_event_at` | `INVALID_EVENT_TIME`, never silently drop finding |
| T04 | Row 14 V2 effective 11/12, as-of 10/12 | `FUTURE_EFFECTIVE` |
| T05 | Precheck as-of fixture | `eligible=17` |
| T06 | Expected manifest M-1 has 10 keys | Reconcile against 10 logical identities |
| T07 | Eligible set has 10 distinct logical keys | `logical_key_n=10` |
| T08 | 7 groups have more than one eligible emission | `multi_emission_group_n=7` |
| T09 | Total extra eligible emissions | `extra_emission_n=7` |
| T10 | Extra emission share | `7/17≈41,18%`; correct denominator |
| T11 | A/O-100 two rows with same event ID | One retry group, consistent payload |
| T12 | A/O-100 proposed row | Row 1 by earliest ingestion |
| T13 | A/O-101 V1/V2 both ERP | Row 4 V2 ranked first |
| T14 | A/O-102 ERP same revision, diff amount | `WITHHELD_CONFLICT` even with rn=1 |
| T15 | A/O-102 technical rn=1 row | Row 6 due to later event time, not auto-published |
| T16 | A/O-103 PARTNER V5 vs ERP V4 | Row 8 ERP wins by authority |
| T17 | A/O-104 UPSERT V1, DELETE V2 | Row 10 is tombstone |
| T18 | A/O-104 filtering UPSERT only before ranking | Test FAILS due to resurrecting V1 |
| T19 | A/O-105 same source/revision/event time, differing amounts | `WITHHELD_CONFLICT` |
| T20 | A/O-105 rank with ingestion tie-break | Row 11 technical winner, not business truth |
| T21 | A/O-106 row 14 not yet effective | Row 13 V1 representative at cutoff |
| T22 | B/O-100 shares raw ID with A/O-100 | Two separate logical keys |
| T23 | A/O-107 row 16 invalid, row 17 valid | Proposed row 17, invalid finding still exists |
| T24 | A/O-108 raw `O-108` vs ` O-108 ` | One canonical key under `trim-v1` |
| T25 | A/O-108 top business signature identical | Row 18 proposed, keep raw variant evidence |
| T26 | Source event E100 has two deliveries | `delivery_emissions=2`, content variants=1 |
| T27 | Same E100 but changed amount in retry | `EVENT_ID_CONTENT_CONFLICT` |
| T28 | Replace O-108 second marker with another value | Conflict in top tier |
| T29 | Normalizer `trim-v1` changed to another rule | Recompute/diff groups with rule version |
| T30 | Raw key NULL/blank in group | Invalid key, do not create a source identity |
| T31 | `PARTITION BY order_id` missing tenant | Negative test catches cross-tenant false grouping |
| T32 | `PARTITION BY tenant,order,source_revision` for current view | Versioned groups do not automatically yield one-current key |
| T33 | `ORDER BY ingested_at DESC` picking late retry | Test rejects as source truth |
| T34 | `ORDER BY revision DESC` before authority | O-103 wrong winner, test FAILS |
| T35 | Append `row_id ASC` at end of ORDER BY | Deterministic technical order |
| T36 | Only ORDER BY revision when two rows tie on rev | ROW_NUMBER top row is unstable |
| T37 | `RANK=1` used as one-row/group | Can return multiple top-tier rows |
| T38 | `DENSE_RANK=1` by authority+revision | Keeps all top-tier same-version rows |
| T39 | Add row_id to business DENSE_RANK | Test catches masked tie |
| T40 | Total top-tier fixture rows | 14 rows |
| T41 | Top-tier content variants O-102 | 2 ⇒ WITHHELD |
| T42 | Top-tier content variants O-105 | 2 ⇒ WITHHELD |
| T43 | Top-tier content variants O-100 | 1, retry equivalent |
| T44 | Top-tier raw spelling variants O-108 | 2, canonicalization evidence |
| T45 | Full group decision counts | 7 proposed active / 1 tombstone / 2 withheld |
| T46 | Use `FIRST_VALUE` on O-101 | Both rows show first candidate row 4 |
| T47 | `FIRST_VALUE` returns same ID then joined without dedup | Join may multiply records; test detects |
| T48 | `LAST_VALUE` default frame | Does not default to last of entire partition |
| T49 | `LAST_VALUE` full frame O-100 | Both rows have partition_last=2 |
| T50 | Use `MAX(version),MAX(amount)` on O-103 | Blocks composite record with no source row |
| T51 | `LAG` O-101 ERP V2 | Previous revision V1 |
| T52 | `LAG` O-104 DELETE V2 | Previous operation UPSERT V1 |
| T53 | `LAG` across ERP/PARTNER revisions | Do not interpret as a single shared sequence |
| T54 | Gaps query with only V4 observed | Does not prove V1–V3 ever existed |
| T55 | Use `LEAD` to build interval on O-104 | V1 valid_to = V2 effective timestamp |
| T56 | Use `LEAD` on unresolved same-version conflicts | Reject/withhold interval materialization |
| T57 | As-of exactly equal to effective_at V2 | V2 may become eligible under inclusive lower bound |
| T58 | At as-of 1 second before effective_at V2 | V2 not yet eligible |
| T59 | As-of moves to 11/12 with matching snapshot | O-106 V2 can become candidate |
| T60 | Late event ingestion time after cutoff | Excluded from historical known-at snapshot if policy forbids |
| T61 | Raw source snapshot mutated after publish | Do not claim rerun at same as-of is reproducible if version missing |
| T62 | Highest-ranked tombstone has amount NULL | Do not filter by amount NOT NULL |
| T63 | `ROW_NUMBER` directly in WHERE | Invalid PostgreSQL syntax; use CTE |
| T64 | Use `QUALIFY` from another dialect | Standard PostgreSQL uses CTE/subquery |
| T65 | `DISTINCT ON` without complete ORDER BY | Does not guarantee deterministic winner |
| T66 | DISTINCT ON vs ROW_NUMBER both 10 rows | Must compare IDs + conflict gates, not just counts |
| T67 | Expected→eligible identity anti-join | 0 missing keys in fixture |
| T68 | Eligible→expected anti-join | 0 unexpected keys in fixture |
| T69 | Raw row count equals expected in missing+retry mutation | Set anti-joins detect missing |
| T70 | Full-scope manifest missing partition | `UNASSESSED`, not exact PASS |
| T71 | Source priority rule missing mapping for new source | `UNKNOWN_SOURCE_AUTHORITY`, not join-drop |
| T72 | `scope_finalized=false` | Not eligible for release, report unassessed |
| T73 | Completely empty input but expected keys exist | Gate must not return PASS or silently omit output |
| T74 | Fixture has 1 invalid time + 2 conflicts | `BLOCK_CRITICAL_DQ` |
| T75 | Selecting only 7 `PROPOSED_ACTIVE` rows | Do not report as approved/published count |
| T76 | Approved final primary key same key/version | Cannot have two current rows in one publication version |
| T77 | Publish solely because preview has 7 rows | Test blocks missing independent approval/gate |
| T78 | Raw records deleted with `rn>1` | Audit/forensics regression FAILS |
| T79 | Preaggregate by event but lose conflict variants | Test blocks silent source discrepancy |
| T80 | Local top-1 on two physical partitions holding same key | Global merge required |
| T81 | Salt same key across workers without final aggregate | False PASS detected |
| T82 | Same evaluation snapshot and policy, change input order | Winner/verdict must remain stable |
| T83 | Change only ingest timestamps of same-tier conflict | `WITHHELD_CONFLICT` unchanged |
| T84 | Retry after failed checkpoint | Idempotent sink prevents duplicate publish |
| T85 | `EXPLAIN ANALYZE` on tiny fixture | Do not extrapolate speedup to 100M rows |
| T86 | Index differs from policy priority sort | Planner may still sort after join |
| T87 | Extra rows 7/17 reported as 41,18% customer errors | Metric grain/wording test FAILS |
| T88 | Query returns zero conflicts but collector stale | UNKNOWN/STALE, not green |
| T89 | Audit log contains raw customer PII/token | Privacy/data minimization test FAILS |
| T90 | Corrected representative published but downstream report uses old version | Remediation still pending, do not close entire incident |

### 30.1. Four important mutation tests

**Mutation 1 — deterministic but wrong:** O-105 row 11 and row 12 have differing amounts; change ingestion time so row 12 gets `rn=1`. The policy outcome must remain **WITHHELD_CONFLICT**, never switching to `PROPOSED_ACTIVE` just because the winner changed.

**Mutation 2 — authoritative source:** Flip ERP/PARTNER source priority in a **separately approved policy version** and re-run O-103. Output may change; tests must require **policy version/approval and downstream diff**, not treat row-order-driven changes as normal.

**Mutation 3 — resurrection after DELETE:** Include row 10 V2 DELETE in the fixture but add `WHERE operation='UPSERT'` before ranking. Tests must detect O-104 V1 being wrongly selected; never auto-publish “active” when the latest source mutation is a tombstone.

**Mutation 4 — completeness masked by count:** Remove expected A/O-101 and add actual A/O-999; total distinct keys may remain 10, yet **bidirectional manifest anti-joins** must catch both missing and unexpected keys, even though `ROW_NUMBER=1` still yields one row per key.

### 30.2. Positive tests are needed to avoid an engine that always BLOCKs

If all tests contain only conflicts, an implementation that **returns BLOCK for every case** could still appear to pass. There must be clean cases: O-101 V2 selected when authority/as-of is met, B/O-100 kept separate, O-108 canonically equivalent with evidence under `trim-v1`, and O-104 DELETE represented as **properly deleted** rather than missing.

## 31. Practice exercises

### 31.1. Part A — understanding representatives and windows

1. Explain the difference between a **diagnostic exemplar**, **technical representative**, **business-selected candidate**, and **approved published row**.
2. Why does `ROW_NUMBER()=1` not prove the chosen row is business-correct?
3. With two tenants both having `O-100`, why is `PARTITION BY raw_order_id` wrong? What is the right `PARTITION BY` key for current-state orders in the fixture?
4. Given three scores 90, 90, 80, compute `ROW_NUMBER`, `RANK`, and `DENSE_RANK` in descending score order; which result can be unstable without a tie-breaker?
5. Distinguish `source_event_at`, `effective_at`, `ingested_at`, and `evaluation_as_of` using a late-arriving event scenario.
6. Why do `MAX(source_revision)` and `MAX(amount_cents)` not guarantee producing a real representative?
7. Why should you avoid using `DISTINCT` or deleting `rn>1` on a raw table?
8. A group has all `source_event_at=NULL`. Is it valid to pick `rn=1` using `NULLS LAST,row_id ASC` and call it valid?

### 31.2. Part B — fixture, SQL precheck, and ranking

9. Count raw emissions, number of tenants, rows missing event time, and DELETE emissions in the fixture.
10. Why is row 14 excluded from the evaluation set at as-of Dec 10 even though it was ingested before the evaluation milestone?
11. Write SQL to get `input_state` and the list of row IDs per state from `dq_win_input_audit`.
12. Write a `ROW_NUMBER` query to select one candidate per `(evaluation_run_id,tenant,canonical_order)` with the proper source priority and revision order.
13. List the 10 candidate `row_id`s from `dq_win_ranked` in key order, including tombstones and conflicted keys.
14. Write SQL using `DENSE_RANK` by source priority+revision to preserve the entire top tier, without placing `row_id` in the business ordering.
15. How many top-tier rows are there? Which groups have more than one top-tier row?
16. Write SQL to classify the two groups with same-tier content conflicts; explain why O-101 and O-103 are not considered top-tier conflicts.

### 31.3. Part C — FIRST_VALUE, LAST_VALUE, LAG/LEAD, and as-of

17. Write SQL for `FIRST_VALUE(row_id)` on O-101 and predict its value on rows 3 and 4. Why does it not collapse to one row?
18. Write SQL for `LAST_VALUE(row_id)` on O-100 with a full-partition frame; predict the value and explain why the default frame is dangerous.
19. Can `RANK=1` return multiple rows for one business key? When should it be used instead of `ROW_NUMBER=1`?
20. Write SQL using `LAG` to fetch previous ERP revision and previous amount for O-101. Why should ERP and PARTNER not be mixed into one revision sequence?
21. If O-104 V2 is a DELETE, why should you not filter `amount_cents IS NOT NULL` before ranking?
22. For O-106, which row is the representative at `2026-12-10T12:00:00Z`? If `as_of` changes to Dec 11 12:00, what can change?
23. Explain why `LEAD(effective_at)` on O-102/O-105 with unresolved conflicts can produce untrustworthy history.
24. Compare `DISTINCT ON` and `ROW_NUMBER` on portability, determinism, and auditability.

### 31.4. Part D — coverage, release gate, and scale

25. Compute `eligible_rows`, `logical_key_n`, `multi_emission_key_n`, `extra_emission_n`, and the extra/eligible share.
26. How many logical keys are in Manifest M-1? Write the SQL expected→eligible anti-join and state the fixture result.
27. Write the SQL eligible→expected anti-join. Are zero rows in both directions enough to claim data PASSED all quality checks?
28. Why does `O-104` having no active row not mean an expected historical key is missing?
29. Compute the counts of `PROPOSED_ACTIVE`, `DELETE_TOMBSTONE`, and `WITHHELD_CONFLICT`; what must the batch gate be under the critical assumption?
30. An aggregate gate query starting only from actual rows returns zero rows on empty input. Why is an evaluation-run-driven/expected-driven gate needed?
31. If a table is partitioned by ingest day and two versions of O-101 reside in two partitions, does local `rn=1` yield a single system-wide current row? State the solution.
32. Name at least five things to measure in `EXPLAIN`/benchmarks before claiming a window optimization is faster.

### 31.5. Part E — corrections, testing, and operations

33. For O-102, technical ranking picks row 6 because it is newer, yet same-revision amounts differ. What is the right decision and remediation path?
34. O-105 has identical authority/revision/effective/event times but differing amounts. What does `row_id ASC` resolve and what does it leave unresolved?
35. O-103 has PARTNER revision 5 and ERP revision 4: why is row 8 still chosen? Under what condition must the policy be revisited?
36. A pipeline changes `TRIM` to stripping diacritics/leading zeros, causing multiple raw keys to collide. What must be verified and stored?
37. A system uses `ON CONFLICT DO NOTHING` in the final table. What risk arises if the same source event ID has differing payloads?
38. Write a mutation test that keeps output row count unchanged while breaking identity coverage; which queries detect it?
39. If reported revenue is found wrong after selecting O-104's representative, what places must be checked to conclude the fix reached downstream?
40. Draft a short **scope/quality/performance report** for the fixture covering captured, eligible, candidates, conflicts, tombstones, manifest, gate, source policy, as-of milestone, unmeasured performance metrics, and accountable owner.

## 32. Answers and explanations

### 32.1. Part A — questions 1–8

1. An **exemplar** only illustrates an error group. A **technical representative** is the first row under a total ordering, which may not yet be business-accurate. A **business-selected candidate** uses source authority/version/effective rules but still awaits DQ gates. An **approved published row** has passed oracle checks, completeness, conflict checks, approval, and version/lineage recording; the four concepts carry **different grounds and consequences**.
2. `ROW_NUMBER` only computes ordering. Two rows with the same source revision but different amounts can still receive 1 and 2 via `ingested_at`/`row_id`. SQL does not know **which source is right** unless business authority is declared; top-tier content audit and release gates are required.
3. Tenant A's and Tenant B's O-100 are **two distinct logical identities**; partitioning by raw ID alone wrongly merges tenants. The current key in the fixture is `(evaluation_run_id,tenant_id,canonical_order_id)`; the evaluation run pins the source snapshot/policy. When viewing product data across multiple runs, add the corresponding publication version/scope.
4. Descending by score: the two score-90 rows get `ROW_NUMBER=(1,2)` **in an arbitrary order if ordering only by score**, `RANK=(1,1)`, and `DENSE_RANK=(1,1)`; score 80 gets `ROW_NUMBER=3,RANK=3,DENSE_RANK=2`. Without a tie-breaker, **which row receives ROW_NUMBER 1 or 2 is unstable**.
5. `source_event_at` is when the source emitted the event; `effective_at` is when it takes effect; `ingested_at` is when the pipeline received it; `evaluation_as_of` is the snapshot to interpret. An event occurring on the 08th but arriving **late** on the 10th may be eligible to restate a report, rather than necessarily being a “newer” version than an event from the 09th.
6. Two `MAX` calls are **two independent per-column selections**, with no guarantee they come from the same row. Example O-103: max revision 5 (PARTNER) vs max amount 31.000 (ERP), creating a combination that never existed in the source. You must pick the **whole authoritative row**, then verify field fidelity.
7. `DISTINCT`/deleting `rn>1` loses **retry counts, same-event differing payloads, same-version conflicts, canonical raw variants, old versions, and tombstones**. Keep raw immutable, build only versioned current projections, and record evidence per retention policy.
8. **No.** `NULLS LAST` only positions NULLs; it does not turn an unknown value into an authoritative source event time. If the entire group is NULL, assign `INVALID_EVENT_TIME/UNASSESSED`, rather than calling it a verified current representative.

### 32.2. Part B — questions 9–16

9. Raw fixture: **19 captured emissions**, **2 tenants**, **1 missing source_event_at** (row 16), **1 DELETE** (row 10). These are counts from `dq_win_raw_emissions`, not current logical order counts.
10. Row 14 has event/ingestion timestamps before the cutoff, but `effective_at=2026-12-11T00:00:00Z` is **later than** `evaluation_as_of=2026-12-10T12:00:00Z`. State is `FUTURE_EFFECTIVE`, kept in raw and not ranked in this snapshot.
11. SQL:

```sql
SELECT
    input_state,
    COUNT(*) AS row_n,
    ARRAY_AGG(row_id ORDER BY row_id) AS row_ids
FROM dq_win_input_audit
WHERE evaluation_run_id='EVAL-20261210-1200'
GROUP BY input_state
ORDER BY input_state;
```

**Expected:** `ELIGIBLE=17`, `FUTURE_EFFECTIVE=1` (14), `INVALID_EVENT_TIME=1` (16). In production, invalid rows must have error codes/evidence refs; do not put full raw payloads into metrics.

12. Ranking SQL:

```sql
WITH ranked AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY
                evaluation_run_id,
                tenant_id,
                canonical_order_id
            ORDER BY
                source_priority ASC,
                source_revision DESC,
                effective_at DESC,
                source_event_at DESC,
                ingested_at ASC,
                row_id ASC
        ) AS rn
    FROM dq_win_eligible AS e
)
SELECT
    tenant_id,canonical_order_id,
    row_id,source_system,source_revision,
    operation,amount_cents
FROM ranked
WHERE evaluation_run_id='EVAL-20261210-1200'
  AND rn=1
ORDER BY tenant_id,canonical_order_id;
```

**Expected:** 10 technical candidates. **Never INSERT into final** from `rn=1` alone; conflict/DELETE/manifest gates are needed first.

13. Candidate IDs by key: A/O-100→1; A/O-101→4; A/O-102→6; A/O-103→8; A/O-104→10; A/O-105→11; A/O-106→13; A/O-107→17; A/O-108→18; B/O-100→15. **O-102/O-105 are technical rows that are WITHHELD**, and O-104 is a tombstone.
14. SQL preserving business tiers:

```sql
SELECT
    tenant_id,canonical_order_id,row_id,
    source_system,source_revision,
    DENSE_RANK() OVER (
        PARTITION BY
            evaluation_run_id,
            tenant_id,canonical_order_id
        ORDER BY
            source_priority ASC,
            source_revision DESC
    ) AS business_tier
FROM dq_win_eligible
WHERE evaluation_run_id='EVAL-20261210-1200';
```

Wrap the query in a CTE and filter `business_tier=1` to inspect the full top tier; **do not add ingested_at/row_id to `DENSE_RANK`** as that splits business ties into separate technical ranks.
15. There are **14 top-tier rows** across 10 groups. Four groups have more than one top-tier row: **A/O-100**, **A/O-102**, **A/O-105**, **A/O-108**, two rows each. The other groups have one top-tier row; O-103 ERP and PARTNER do not tie in priority.
16. Conflict SQL:

```sql
WITH grouped AS (
    SELECT
        tenant_id,canonical_order_id,
        COUNT(DISTINCT ROW(
            operation,amount_cents,payload_marker
        )) AS content_variants
    FROM dq_win_ranked
    WHERE evaluation_run_id='EVAL-20261210-1200'
      AND precedence_tier=1
    GROUP BY tenant_id,canonical_order_id
)
SELECT *
FROM grouped
WHERE content_variants>1
ORDER BY tenant_id,canonical_order_id;
```

**Expected:** **O-102 and O-105**. O-101 V1 ranks below V2, and O-103 PARTNER has lower authority than ERP; differing content **in lower tiers** is not automatically a same-tier conflict, though lineage/discrepancies should still be monitored. `payload_marker` in the fixture is only a simulated content identity.

### 32.3. Part C — questions 17–24

17. SQL:

```sql
SELECT
    row_id,
    FIRST_VALUE(row_id) OVER (
        PARTITION BY
            evaluation_run_id,
            tenant_id,canonical_order_id
        ORDER BY
            source_priority ASC,
            source_revision DESC,
            effective_at DESC,
            source_event_at DESC,
            ingested_at ASC,
            row_id ASC
    ) AS selected_first
FROM dq_win_eligible
WHERE evaluation_run_id='EVAL-20261210-1200'
  AND tenant_id='TENANT-A'
  AND canonical_order_id='O-101';
```

Rows 3 and 4 both display **`selected_first=4`**; `FIRST_VALUE` **does not** collapse two rows into one. To get exactly one candidate/key, use `ROW_NUMBER=1` or a proper group selection.

18. SQL:

```sql
SELECT
    row_id,
    LAST_VALUE(row_id) OVER (
        PARTITION BY
            evaluation_run_id,
            tenant_id,canonical_order_id
        ORDER BY
            source_priority ASC,
            source_revision DESC,
            effective_at DESC,
            source_event_at DESC,
            ingested_at ASC,
            row_id ASC
        ROWS BETWEEN
            UNBOUNDED PRECEDING
            AND UNBOUNDED FOLLOWING
    ) AS last_row_in_partition
FROM dq_win_eligible
WHERE evaluation_run_id='EVAL-20261210-1200'
  AND tenant_id='TENANT-A'
  AND canonical_order_id='O-100';
```

**Expected:** rows 1/2 both get `last_row_in_partition=2`. The default frame of `LAST_VALUE` with `ORDER BY` normally ends at the current row/peers, so it **does not** automatically return the end of the entire partition.

19. **Yes.** `RANK=1` returns every row sharing the top precedence (e.g., both top-tier rows of O-105). Use `RANK`/`DENSE_RANK` when you need to **inspect/check ties and top-tier content**; use `ROW_NUMBER` after a total order to pick one technical candidate. An independent quality gate is still needed before publishing.
20. SQL:

```sql
SELECT
    row_id,source_revision,amount_cents,
    LAG(source_revision) OVER (
        PARTITION BY
            evaluation_run_id,tenant_id,
            canonical_order_id,source_system
        ORDER BY source_revision,row_id
    ) AS previous_revision,
    LAG(amount_cents) OVER (
        PARTITION BY
            evaluation_run_id,tenant_id,
            canonical_order_id,source_system
        ORDER BY source_revision,row_id
    ) AS previous_amount
FROM dq_win_eligible
WHERE evaluation_run_id='EVAL-20261210-1200'
  AND tenant_id='TENANT-A'
  AND canonical_order_id='O-101'
ORDER BY source_revision;
```

V2 row 4 has `previous_revision=1` and `previous_amount=12.000` cents. ERP/PARTNER have **different revision sequences**; do not treat PARTNER V5 as the version following ERP V4 without a recognized shared source ordering.
21. O-104's DELETE tombstone V2 has `amount_cents=NULL` per schema. Filtering `amount IS NOT NULL` before the window drops V2 and picks V1 UPSERT row 9, causing the system to **resurrect a deleted order**.
22. At as-of **10/12 12:00 UTC**, O-106 row 14 V2 is not yet effective, so the representative is **row 13 V1**. At **11/12 12:00 UTC**, if snapshot/version/ingestion policy permits and there are no other source corrections, V2 row 14 **can** win. For reproducibility, pin the exact source snapshot and new evaluation run, rather than arbitrarily swapping in `NOW()`.
23. `LEAD(effective_at)` assumes a valid version sequence with conflict-free ordering. O-102/O-105 have **two payloads at the same version with different amounts**, so “one row per version” is not met; building intervals directly from those rows can produce zero-length/overlapping periods or pick an arbitrary source value. Resolve/quarantine first.
24. `ROW_NUMBER` is standard SQL windowing supported across many DBs, well suited for ranking, top-N, and auditing. `DISTINCT ON` is a PostgreSQL utility returning one row/group, requiring a matching `ORDER BY` prefix and clear total order, and can align well with indexes. **Neither** guarantees business truth or conflict-free top tiers; check plans and semantic equivalence rather than inferring speedup/accuracy from row counts.

### 32.4. Part D — questions 25–32

25. `eligible_rows=17`; `logical_key_n=10`; `multi_emission_key_n=7`; `extra_emission_n=7`; extra/eligible `7/17≈41,18%`. Do not treat 7/17 as the rate of erroneous orders, because **emission rows and business keys have different grains**.
26. Manifest **M-1 has 10 logical keys**. SQL:

```sql
WITH actual AS (
    SELECT DISTINCT
        tenant_id,canonical_order_id
    FROM dq_win_eligible
    WHERE evaluation_run_id='EVAL-20261210-1200'
)
SELECT
    e.tenant_id,e.canonical_order_id
FROM dq_win_expected_orders AS e
LEFT JOIN actual AS a
  ON a.tenant_id=e.tenant_id
 AND a.canonical_order_id=e.canonical_order_id
WHERE e.manifest_version='M-1'
  AND a.canonical_order_id IS NULL;
```

**Expected:** 0 missing keys. However, O-102/O-105 remain withheld, so **they lack two approved current values**, which is distinct from source key coverage.
27. Actual→expected:

```sql
WITH actual AS (
    SELECT DISTINCT
        tenant_id,canonical_order_id
    FROM dq_win_eligible
    WHERE evaluation_run_id='EVAL-20261210-1200'
)
SELECT
    a.tenant_id,a.canonical_order_id
FROM actual AS a
LEFT JOIN dq_win_expected_orders AS e
  ON e.manifest_version='M-1'
 AND e.tenant_id=a.tenant_id
 AND e.canonical_order_id=a.canonical_order_id
WHERE e.canonical_order_id IS NULL;
```

**Expected:** 0 unexpected keys. Both anti-joins returning 0 only say **identity sets match** the manifest; they have not verified validity, amount fidelity, same-revision conflicts, DELETE semantics, cutoffs, or publish approvals.
28. O-104 has full source history V1 UPSERT and V2 DELETE. Under a historical identity contract, the expected key still **exists**; in current-state, having **no active row** is correct after a tombstone. Distinguish `DELETED` vs `MISSING_SOURCE_KEY`, rather than reporting completeness FAIL merely because active count is lower than historical IDs.
29. `PROPOSED_ACTIVE=7`, `DELETE_TOMBSTONE=1`, `WITHHELD_CONFLICT=2`. Under the lesson's critical all-batch policy, **`BLOCK_CRITICAL_DQ`** because of 2 conflicts and 1 invalid event time, even though manifest identity sets are complete.
30. If a query starts from actual and there are zero actual rows, `GROUP BY` can return zero rows; dashboards might skip it as “no violations” instead of reporting **missing data**. Start from the **authoritative evaluation run and expected manifest**, use `LEFT JOIN` to retain expected keys even when actual is absent, check `scope_finalized`, and provide an `UNASSESSED` branch when the frame is incomplete.
31. No. Two partitions can each return a local winner: V1 and V2 for the same O-101. You need a **global merge by `(tenant,canonical order)`** or a transactional current-state key registry updated under the proper authority/version/CDC policy, while preserving conflict audits and historical scope.
32. At least five: **actual vs estimated rows**, `Sort/WindowAgg` plan, **temp spill bytes/method**, `Buffers read/hit`, **execution time P50/P95/P99**, input/partition coverage, CPU, peak memory, index scan/selectivity, concurrent load, WAL/write amplification, and key distribution. Never extrapolate from 19 fixture rows to production workloads.

### 32.5. Part E — questions 33–40

33. For O-102, the technical comparator puts row 6 ahead of row 5 due to a later event time, yet **both are ERP revision 1** with amounts 20.000 and 22.000 cents. Decision is **WITHHELD_CONFLICT**. Inspect the event contract/producer ledger, source correction/version, and independent business authority; do not pick row 6 solely for its later timestamp.
34. `row_id ASC` (along with `ingested_at ASC`) makes the result **deterministic**: in the fixture, row 11 precedes row 12. It does **not** determine whether amount 50.000 or 55.000 is right. Because authority/revision/effective/event match while content differs, mark **WITHHELD_CONFLICT** and record full evidence.
35. Policy `source-authority-demo-v1` sets **ERP priority 1**, PARTNER priority 2; ERP revision 4 and PARTNER revision 5 **do not share a sequence**, so ERP row 8 is selected. Revisit if the business owner changes authority, ERP loses validity for the dataset/field, the reference/contract is amended, or time-effective authority must be distinguished; require a policy version and regression/diff, never flip numbers arbitrarily.
36. Required: **raw key samples/versions, distinct canonical key counts, newly collided groups, invalid keys, source conflicts, data-product owners, canonicalization rule version, effective date, migration plan, approval, and downstream indexes/consumers**. Never overwrite old `canonical_key` and delete raw; a new transform can collapse two distinct business IDs.
37. `ON CONFLICT DO NOTHING` merely hides the second insert; if the same source event ID has differing payloads, a **source integrity violation can vanish**. Use **compare-on-conflict** (event identity, immutable source version, payload content), log `EVENT_ID_CONTENT_CONFLICT`, and quarantine/withhold. For exact identical retries, you may idempotently suppress the **final side effect** while still auditing attempts.
38. Mutation: omit expected A/O-101 from actual and add A/O-999; total distinct keys remains **10**. Use the **expected→actual anti-join** to catch missing O-101 and **actual→expected** to catch unexpected O-999. Group/`ROW_NUMBER=1` counts do not protect identity coverage.
39. Check raw source V1/V2 and authority, conflict audit, tombstone precedence, candidate/proposed decision, **approved publication version**, active-state tables/APIs, materialized reports, dashboard extracts, caches/exports, and consumer notification/ack. If you only fix SQL while old reports still hold the V1 amount, **remediation is incomplete**.
40. Reference report:

```text
DATA_QUALITY / representative selection (synthetic)
Evaluation run: EVAL-20261210-1200
Snapshot: synthetic:source-snapshot/B-1
As-of: 2026-12-10T12:00:00Z
Source priority policy: source-authority-demo-v1
Canonicalization policy: trim-v1
Manifest M-1: 10 historical logical keys

Input:
  19 raw captured emissions
  17 eligible for ranking
   1 INVALID_EVENT_TIME (row16)
   1 FUTURE_EFFECTIVE (row14)
  10 distinct eligible logical keys (tenant-scoped)

Ranking and conflict:
  10 technical row_number winners
  14 top-tier emissions across ten keys
   7 eligible multi-emission groups, 7 extra emissions
   7 PROPOSED_ACTIVE, 1 DELETE_TOMBSTONE
   2 WITHHELD_CONFLICT (A/O-102, A/O-105)

Manifest:
  expected-minus-observed 0
  observed-minus-expected 0
  full source file/partition authority:
    only synthetic fixture assertion, NOT PRODUCTION VERIFIED

Release:
  batch gate BLOCK_CRITICAL_DQ
  approved/published final rows: 0 in this lesson
  source correction pending for 2 conflict groups
  row16 validity remediation pending

Performance:
  query P95, CPU, memory, temp I/O: NOT MEASURED
  selected index / plan changes: NEED BENCHMARK

Owners:
  source/ERP data steward
  data product business owner
  DQ rule/quality owner
  data platform/release owner
  security/privacy and report consumers as relevant

Next:
  verify source authority and versioned input coverage
  adjudicate conflicting same-revision payloads
  revalidate invalid event timestamp
  compare candidate and group-audit results
  approve and publish only a new version
  rebuild downstream reports if an older version was wrong
```

**This report only simulates the fixture**; it does not replace a signed/authoritative incident record. Never record `PASS_EXACT_FULL_SCOPE` or a fabricated P95 without executing/measuring on the real system.

## 33. Checklist for safely implementing representative record selection

### 33.1. Defining grain, source, and timing

- [ ] Have a **clear objective**: exemplar for debugging, technical representative, current business state, or composite resolved record.
- [ ] Define the right `PARTITION BY` from the business key and **tenant/namespace**; never use an unscoped global raw ID.
- [ ] Distinguish source event identity, delivery retries, source revisions, and current logical identity.
- [ ] Retain all raw emissions/lineage per retention; never delete `rn>1` to “clean up data”.
- [ ] Have an **expected manifest** independent of observed rows, paired with as-of and source snapshot.
- [ ] Verify expected source files/partitions, not just received logical keys.
- [ ] Record effective time, event time, ingestion time, and evaluation as-of separately.
- [ ] Have a **source authority policy version** and sequence/revision semantics **within each source**.
- [ ] Do not treat `MAX(revision)` across two source systems as a global order without a contract.
- [ ] Have a canonicalization rule version, raw spelling evidence, and collision cases.
- [ ] Classify NULL/blank/malformed keys and event timestamps before ranking.
- [ ] Distinguish late events, future-effective events, and source-invalid events.
- [ ] Never replace `evaluation_as_of` with current wall-clock time in historical evaluations when reproducibility is needed.

### 33.2. Window functions and technical ordering

- [ ] `ROW_NUMBER` has complete `PARTITION BY` and a **total deterministic `ORDER BY`**.
- [ ] Priority order reflects **business source authority → revision → temporal semantics**, not default ingestion arrival.
- [ ] Include `row_id`/unique stable tie-breaker last **only for reproducibility** when business conditions tie.
- [ ] `RANK`/`DENSE_RANK` are used to inspect business ties; never use `RANK=1` as a single-row guarantee.
- [ ] Never include a unique row ID in business-tier `DENSE_RANK`, which hides ties.
- [ ] Preserve all **top-tier content variants** before accepting a candidate.
- [ ] Use `COUNT(DISTINCT ROW(...))` or an authoritative semantic check to catch conflicting fields.
- [ ] When the top tier has conflicting amounts/status/currency, mark `WITHHELD_CONFLICT` instead of picking arbitrarily.
- [ ] When the top tier has two identical retries, prove it with source-event identity/integrity.
- [ ] When canonical raw variants differ but content has the same meaning, store normalization decision evidence.
- [ ] When the latest authorized event is `DELETE`, record a tombstone; never filter `amount IS NOT NULL` before ranking.
- [ ] `FIRST_VALUE` does not reduce row count; avoid row-multiplying joins.
- [ ] `LAST_VALUE` has an explicit frame when needing the last value of the entire partition.
- [ ] `LAG/LEAD` run only on source sequences/clean history with verified ordering.
- [ ] Use a CTE/subquery to filter window results in PostgreSQL, never `WHERE ROW_NUMBER()...`.
- [ ] `DISTINCT ON` has a compatible `ORDER BY` and does not replace conflict/release validation.

### 33.3. Evidence, quality checks, and release

- [ ] Raw table preserves source event IDs, retries, revisions, object/source versions, and policy/ingest provenance.
- [ ] Every selected representative has `proposed_row_id`, policy version, and source snapshot ref.
- [ ] DQ findings preserve exact group size and content/conflict evidence, not just one selected row.
- [ ] Measure `captured`, `eligible`, `future`, `invalid`, and `logical keys` against their proper denominators.
- [ ] Measure `top-tier conflicts`, multi-emission groups, extra rows, and raw normalization variants.
- [ ] Expected→actual and actual→expected anti-joins catch missing/unexpected keys.
- [ ] Expected empty batches are confirmed explicitly via a declared zero-count, never inferring “no errors” from 0 rows.
- [ ] Group verdicts separate **PROPOSED_ACTIVE/DELETE_TOMBSTONE/WITHHELD_CONFLICT**.
- [ ] Critical release gate catches invalid data, missing source authority, conflicts, and incomplete scope.
- [ ] `scope_finalized` has producer/manifest authority, not a self-assigned consumer flag.
- [ ] Current approved table has a unique logical key per **publication version**, approval, and lineage.
- [ ] Never INSERT from preview `rn=1` when the batch gate is BLOCK.
- [ ] If partial publication is allowed, the contract states key/partition scope, affected consumers, and exceptions.
- [ ] Corrections create a new version rather than overwriting historical reports/data without trace.
- [ ] Business owner resolves same-version conflicts; an independent reviewer verifies source truth when needed.
- [ ] Notify/rebuild downstream materialized reports if an old representative was used.

### 33.4. Performance, scaling, and verification

- [ ] Have a baseline exact group audit on a representative snapshot before optimizing.
- [ ] Run `EXPLAIN (ANALYZE,BUFFERS)` under approved permissions/environments; record query plan/version.
- [ ] Check Sort/WindowAgg, actual rows, temp spill, buffers, memory, CPU, and P95/P99.
- [ ] Composite/expression indexes serve the access pattern, balanced against write amplification.
- [ ] Do not assume a raw index on `source_system` automatically sorts by `source_priority` from a joined table.
- [ ] Filter partitions/batch/as-of **early** while still recording audits of ineligible rows.
- [ ] Partitioning does not break cross-partition current key/authority semantics.
- [ ] When locally pre-aggregating retries, preserve **content variants + exact counts + evidence**.
- [ ] Distributed local top-1 has a final global key merge and conflict check.
- [ ] Do not load full `ARRAY_AGG` of hot keys into memory; use bounded samples + full restricted evidence refs.
- [ ] Incremental key-state holds sufficient history for the replay horizon, CDC ordering, and atomic commit/ack.
- [ ] If indexes/state/manifest are insufficient, report `UNASSESSED/UNKNOWN` instead of exact PASS.
- [ ] Dual-run old/new algorithms compare **chosen row IDs, group verdict sets, missing keys, and coverage**, not just counts.
- [ ] Benchmarks record hardware, data distribution, concurrency, source snapshot/policy version, and resource budget.
- [ ] Never report unmeasured speedups/P95; small fixtures do not predict throughput at 100M rows.
- [ ] Tests detect unstable selection when input order changes or execution plans shift.

### 33.5. Governance, security, and operations

- [ ] Raw order/customer IDs, payloads, and PII do not enter public dashboards/log labels; evidence uses restricted refs.
- [ ] Tenant isolation and source authorization are enforced at DB/API/object storage, not only in the UI.
- [ ] Source policy/normalization changes have approvals, migration dry runs, and versioned impact diffs.
- [ ] Incident runbooks distinguish ranking bugs, source conflicts, CDC tombstones, and completeness gaps.
- [ ] Never use NULL source event time, unknown authority, or stale policy to force a fake representative.
- [ ] Have regression tests for source priority, ties, same-version conflicts, DELETE, future-effective, tenants, and raw variants.
- [ ] Have positive tests on clean sources so the policy does not BLOCK everything.
- [ ] Detect stale metrics collectors and missing source partitions; “0 errors” is not automatically a PASS.
- [ ] Distinguish **technical fix**, **publication correction**, and **consumer remediation** before closing an incident.
- [ ] Lesson exercise conclusions are **fixture-level evidence** only, not Content QA or production certification.

## 34. Key Takeaways

Window functions make representative record selection **explicit and reproducible**, but `ROW_NUMBER()=1` only returns **one technical row per partition**. Correctness comes from **clearly defined grouping keys, authoritative sources, versions and effective times, same-tier content checks, expected manifests, and approval decisions**. `RANK`/`DENSE_RANK` expose tied values; `FIRST_VALUE` and `LAST_VALUE` must be understood alongside window frames; `LAG`/`LEAD` support historical analysis but do not by themselves fix missing or conflicting data.

In the **DATA_QUALITY** fixture, **19 raw emissions** consist of **17 candidate-eligible rows**, **1 invalid event timestamp**, and **1 future-effective record**. Eligible rows span **10 logical tenant/order keys**, with **7 multi-emission groups**. `ROW_NUMBER` returns **10 technical candidate rows**, but the top-tier audit yields **7 active proposals**, **1 DELETE tombstone**, and **2 `WITHHELD_CONFLICT` keys**. Having all 10 historical keys in the manifest does not make the batch PASS: under the lesson's critical policy, **the invalid row and two conflicts force a release BLOCK**; no rows in the fixture are declared published.

The reliable workflow is **trusted snapshot/manifest → validate key/time/source authority → versioned canonicalization → ROW_NUMBER candidates + DENSE_RANK business ties → content conflict and tombstone audit → expected/actual reconciliation → release gate/approval → versioned current projection → downstream verification**. **The top-ranked row is not necessarily the right row; SQL implementation optimization is only valuable when it preserves accuracy, explainability, and evidence of unselected rows.**
