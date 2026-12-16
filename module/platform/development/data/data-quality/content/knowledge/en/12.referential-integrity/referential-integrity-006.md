# Checking Effective Intervals and Version-Accurate References

**Chapter:** Referential Integrity  
**Module:** `DATA_QUALITY`

An order placed on **Nov 14, 2026** belongs to customer `C-007`. The current customer table lists `C-007` at version **V103**; yet on the order's date, the effective version was **V101**. If checked via `JOIN orders.customer_id = customers_current.customer_id`, we find the customer and might easily conclude the link is valid. That conclusion can be **historically wrong**: the order is being joined to the customer's state and attributes **from a different point in time**.

Conversely, two customer versions can coexist **completely validly** in a history table as long as their effective intervals do not overlap. If every repeated `customer_id` is flagged as a "duplicate," the system could delete history needed to reproduce an order.

In the **Referential Integrity** chapter, this lesson focuses on **referencing the right object, right version, right effective interval, and right evaluation snapshot** (*temporal referential integrity*). Learners practice with **Slowly Changing Dimension Type 2 (SCD2)** data, SQL/Java rules, metrics, and quarantine/backfill workflows. Outcomes must be evaluated alongside the six dimensions—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**—of the `DATA_QUALITY` module.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why an **existing foreign key** is insufficient to prove a **version-accurate reference at business time**.
2. Distinguish **business key, version ID/surrogate key, valid time, recorded/system time, event time, and as-of**.
3. Apply the interval convention **[valid_from, valid_to)**, accurately handling boundaries, open-ended intervals, and timezone-aware timestamps.
4. Detect **overlapping, gapped, and malformed effective intervals**, missing parents, and multiple concurrently effective versions.
5. Build PostgreSQL queries to classify **NO_PARENT, NO_EFFECTIVE_VERSION, AMBIGUOUS_VERSION, WRONG_VERSION_POINTER**, and matching results.
6. Use Java 17+ to evaluate references by **Instant** and system snapshot without arbitrarily picking the latest version.
7. Design metrics, thresholds, remediation actions, and monitoring for late-arriving data/corrections without inflating rates by dropping hard-to-reconcile groups.

## 1. What Is Temporal Referential Integrity?

**Standard referential integrity** checks that a child table key has a **target record** in the parent table. **Temporal referential integrity** additionally checks that the target record **was effective at the time the business relationship is meant to be interpreted**.

Let \(f\) be an order fact and \(p\) be a parent record version:

\[
\begin{aligned}
\operatorname{TemporalMatch}(f,p)
\iff {}&
\operatorname{SameBusinessIdentity}(f,p)\\
&\land p.valid\_from \le f.event\_at\\
&\land (p.valid\_to=\mathrm{NULL}\ \lor\ f.event\_at < p.valid\_to).
\end{aligned}
\]

Here, *SameBusinessIdentity* typically must compare the **entire namespace**, such as `tenant_id`, `source_system` (if key-scoped), and `customer_id`; never compare `customer_id` in isolation.

For a fact required to reference strictly one version, the set of versions effective at business time must contain **exactly one** element:

\[
M_f=\{p:\operatorname{TemporalMatch}(f,p)\},
\qquad |M_f|=1.
\]

If the fact already stores `customer_version_id`, add the condition:

\[
f.customer\_version\_id
=\operatorname{version\_id}(\text{unique element of }M_f).
\]

This last condition catches cases where **the customer key is right yet the version pointer is wrong**.

### 1.1. Distinguishing Closely Related Checks

| Check | Question | What Is Not Yet Guaranteed |
| --- | --- | --- |
| **Physical foreign key** | Does `customer_version_id` exist in a versions table? | Whether the version matches **business time**. |
| **Business key** | Does `(tenant_id, customer_id)` have a parent record? | Whether the parent record was effective at `event_at`. |
| **Temporal match** | Is there a parent version effective at `event_at`? | There might be **two** concurrently effective versions, causing ambiguity. |
| **Unique temporal match** | Is there **exactly one** effective version? | The fact might still store a **different version ID**. |
| **Version-pointer match** | Does the fact's version ID equal the effective version ID? | Whether parent attributes reflect real-world truth; that is also accuracy. |
| **Snapshot reproducibility** | Was the exact parent history known at `as_of` used? | If the source missed records that never arrived, completeness/manifest reconciliation is still needed. |

A `PASS` result in this lesson only asserts that the **defined linking constraint** is satisfied; it does not guarantee the order or customer satisfies every quality dimension.

## 2. Time Axes and Versions Must Be Locked Down

### 2.1. Valid Time Differs from System/Recorded Time

Historical data involves at least two commonly confused time axes:

| Axis | Meaning | Example |
| --- | --- | --- |
| **Valid time** (`valid_from`, `valid_to`) | Interval during which the record is considered **true/effective in the business**. | Customer C-007 is GOLD tier during `[Nov 15, Dec 01)`. |
| **Recorded/system time** (`recorded_from`, `recorded_to`) | Interval during which the system **recorded that version of the fact** in the history store. | Warehouse knew about GOLD from Nov 16 until a correction was recorded Nov 25. |
| **Fact event time** (`event_at`) | Business timestamp of the fact being referenced. | Order O-1001 created Nov 14. |
| **Ingest time** (`ingested_at`) | When the fact entered the platform. | Nov 14 order backfilled on Nov 20. |
| **Evaluation as-of** (`as_of`) | Cutoff up to which the check is allowed to use **known information**. | Evaluate against data recorded through Nov 25. |

**Valid time answers:** "What state did the entity have when the event occurred?"  
**Recorded time answers:** "At report execution time, which historical versions did the system already know?"

If source data supports **retroactive corrections**, reconciliation results can change as `as_of` changes. To reproduce results, store **snapshots or recorded-time history**, not merely a `customers_current` table.

### 2.2. Two Distinct Conditions in One Comparison

At a fixed `as_of`, first select version rows **currently recorded by the system at that cutoff**:

\[
p.recorded\_from\le asOf<
p.recorded\_to
\]

(with `recorded_to = NULL` meaning open into the future per contract).

Next, within that snapshot, evaluate business effectiveness:

\[
p.valid\_from\le eventAt<p.valid\_to.
\]

**Never substitute** `ingested_at` for `eventAt`. An order occurring Nov 14 yet ingested Nov 20 must still reference **the version effective on Nov 14**, unless the evaluated contract explicitly defines the field as **entry date** rather than transaction date.

### 2.3. When Is Valid Time Alone Sufficient?

A standard SCD2 table has `valid_from/valid_to` and an `is_current` flag, yet **does not preserve a history of every edit**. It determines effective versions under **currently held** knowledge, yet cannot necessarily reproduce "what the system knew on an earlier date" after a correction occurs.

If the goal is solely linking under **current valid time**, one valid-time axis may suffice per contract. If you need **audit reporting, as-of reruns, and retroactive corrections**, store a system-time axis or separate immutable snapshots. Never claim a standard SCD2 query is a full bitemporal reconciliation if the table lacks recorded-time history.

## 3. Interval Convention: [start, end)

Use **half-open** intervals:

\[
[valid\_from,valid\_to).
\]

That means:

- `valid_from` **is included**.
- `valid_to` **is excluded**.
- Two intervals `[Nov 01, Nov 15)` and `[Nov 15, Dec 01)` are **contiguous without overlapping**.
- `valid_to = NULL` is conventionally defined as **no known end date**, which must be confirmed in the data contract. Never assume every NULL means that automatically.

### 3.1. Example: Three Customer Versions

Assume all times in the table are **UTC+07** and all three rows are currently recorded in the same snapshot:

| Tenant | Customer | Version | `valid_from` | `valid_to` | Customer Tier |
| --- | --- | --- | --- | --- | --- |
| A | C-007 | **V101** | 2026-11-01 00:00 | 2026-11-15 00:00 | SILVER |
| A | C-007 | **V102** | 2026-11-15 00:00 | 2026-12-01 00:00 | GOLD |
| A | C-007 | **V103** | 2026-12-01 00:00 | NULL (open) | PLATINUM |

Facts at the **one logical order** grain:

| Order | `event_at` | Stored `customer_version_id` | Effective Version | Conclusion |
| --- | --- | --- | --- | --- |
| O1 | Nov 14 23:59 | V101 | V101 | **MATCH** |
| O2 | Nov 15 00:00 | V102 | V102 | **MATCH** at boundary |
| O3 | Dec 02 09:00 | V102 | V103 | **WRONG_VERSION_POINTER** |
| O4 | Oct 31 23:59 | V101 | None | **NO_EFFECTIVE_VERSION** |
| O5 | Dec 02 09:00 | NULL | V103 | **MISSING_VERSION_POINTER** if target requires version |
| O6 | Nov 20 08:00, C-404 | Any | No customer C-404 | **NO_PARENT_BUSINESS_KEY** |
| O7 | Missing `event_at` | V102 | Indeterminate | **INVALID_FACT_CONTEXT** |

**Why does O3 not PASS?** `V102` exists in the history table and C-007 is a real business key. Yet on Dec 02, V102 had already **expired**; using V102 instead of PLATINUM's attributes produces an incorrect historical snapshot.

### 3.2. Overlapping Intervals and Gaps

| Parent Data | What Happens | Classification |
| --- | --- | --- |
| V201 `[Nov 01, Nov 20)`, V202 `[Nov 18, Dec 01)` same customer | **Nov 19** matches **two versions**. | **AMBIGUOUS_EFFECTIVE_VERSION**; do not pick one row. |
| V301 `[Nov 01, Nov 15)`, V302 `[Nov 17, Dec 01)` | **Nov 15–16** has no version. | **GAP** on timeline; facts inside that range get **NO_EFFECTIVE_VERSION**. |
| V401 `[Nov 01, Nov 01)` | Empty interval; `valid_from = valid_to`. | **INVALID_VALID_WINDOW**. |
| V402 `[Dec 01, Nov 01)` | End precedes start. | **INVALID_VALID_WINDOW**. |
| V403 `valid_from = NULL` | Unknown start time. | **INVALID_VALID_WINDOW/UNKNOWN_CONTEXT** per contract. |
| Two `is_current=true` versions for same customer | Multiple current rows at once, may misalign with timeline. | **CURRENT_VERSION_CONFLICT** plus separate overlap check. |

**Never handle overlaps with `ORDER BY valid_from DESC LIMIT 1`** and call the chosen row valid. When two records are concurrently effective, source data has lost determinism; picking the "latest" hides defects and can alter customer tier, price, tax, or applicable terms.

### 3.3. Timezones and Time Units

An interval `[2026-11-15 00:00+07, 2026-12-01 00:00+07)` is not equivalent in representation to a zoneless local-time string. You must:

1. Store and compare **instants** (`TIMESTAMPTZ` in PostgreSQL, `Instant` in Java) when effectiveness rules are instant-based.
2. Store zone IDs if the business defines **effective dates in local time**; specify the rule converting local dates into instants.
3. Never apply the server's default timezone to fields lacking offsets.
4. Distinguish second-precision timestamps from **effective calendar dates**; when using `DATE`, `[valid_from_date, valid_to_date)` must be defined separately.
5. Never subtract **1 millisecond** from `valid_to` to "get the last day," because it breaks under different precisions or DST transitions.

## 4. Business Key, Version ID, and Context-Aware Foreign Keys

### 4.1. Business Key and Version ID Serve Different Purposes

| Field | Purpose | Common Pitfall |
| --- | --- | --- |
| `tenant_id` | Namespace distinguishing customers across tenants. | Joining on customer ID alone mixes tenants. |
| `customer_id` | Customer identity **across versions** per source contract. | Assuming one ID has only one historical row. |
| `version_id` | Identifies a **version/effective slice** of a customer in a given snapshot. | Version ID exists yet event time is not checked against its effective interval. |
| `customer_version_id` in fact | Pointer to the version attached to the transaction. | Using the "latest" pointer to record history. |
| Immutable `dimension_version_sk` | Can act as a physical FK to an immutable version row. | Confused with bitemporal records that may have multiple revisions of the same version ID. |

In many warehouses, `version_id` is unique only within a tenant or business key; confirm the version ID's namespace. If version IDs can repeat across tenants, the FK must protect the **tenant/version pair**, not a bare version ID.

### 4.2. Standard FKs Do Not Automatically Check Time Intervals

An FK `order_facts.customer_version_id → customer_versions.version_id` can be **satisfied** when version V102 exists even though a Dec 02 fact should use V103. Key-equality FK constraints check **existence**, not the condition:

~~~text
customer_versions.valid_from <= order_facts.event_at
AND (
    customer_versions.valid_to IS NULL
    OR order_facts.event_at < customer_versions.valid_to
)
~~~

That is why **temporal validation** is needed alongside FKs, or a temporal constraint design explicitly supported by the DBMS. Never assume every DB engine or SQL dialect provides **temporal foreign keys** out of the box with standard syntax.

### 4.3. Do Not Confuse SCD2 with Event Sourcing or CDC

A `customer_id=C-007` record can appear multiple times due to:

- **SCD2:** interval segments describing attributes changing over time.
- **CDC:** each update logged as a change event, potentially including retries.
- **Event sourcing:** each event represents a distinct business action.
- **System-versioned history:** every edit to a record stored as a system version.

To verify references to **the right business version**, first determine whether the parent table represents **effective intervals** or merely a **change log**. A monotonically increasing CDC source revision does not automatically replace `valid_from/valid_to` if the source permits retroactive corrections.

## 5. Data Contract and Measurement States

Assume the teaching model has:

~~~text
customer_versions (
    tenant_id TEXT,
    customer_id TEXT,            -- business key
    version_id BIGINT,           -- version ID in snapshot
    valid_from TIMESTAMPTZ,
    valid_to TIMESTAMPTZ,        -- NULL = open into the future
    recorded_from TIMESTAMPTZ,
    recorded_to TIMESTAMPTZ,     -- NULL = still recorded
    customer_tier TEXT
)

order_facts (
    fact_id BIGINT PRIMARY KEY,
    tenant_id TEXT,
    order_id TEXT,
    customer_id TEXT,
    customer_version_id BIGINT,
    event_at TIMESTAMPTZ,
    event_time_trust TEXT,       -- VERIFIED / UNVERIFIED / ...
    ingested_at TIMESTAMPTZ NOT NULL
)
~~~

**Assumed contract:** each `fact_id` is one normalized fact receipt; no physical retries remain in the measured set. Each logical order has a unique `order_id` within a tenant—otherwise uniqueness must be checked first. `customer_id` is mandatory; `customer_version_id` is **mandatory after the enrichment step**. `event_at` denotes when the order was created **and verified for timezone/clock** when `event_time_trust='VERIFIED'`.

`customer_versions` maintains **both valid and recorded axes**, where `recorded_from/recorded_to` rows describe the system's knowledge history. One version ID can have correction records across multiple system-time intervals; **evaluate only versions recorded at `as_of`**. Within the same snapshot, quality requires **unique `(tenant_id, customer_id, version_id)`** and no two valid-time intervals concurrently effective.

### 5.1. Outcomes to Distinguish

| Outcome | Meaning | Treated as PASS? |
| --- | --- | --- |
| `MATCH` | Exactly one effective version at event time, and version pointer equals that version. | **Yes**. |
| `INVALID_FACT_CONTEXT` | Missing tenant/customer/order key, missing `event_at`, or untrusted timestamp. | **No**; ineligible for measurement. |
| `NO_PARENT_BUSINESS_KEY` | Customer business key not found in parent snapshot at `as_of`. | No; check completeness/late arrival/source. |
| `NO_EFFECTIVE_VERSION` | Customer exists yet **no version** covers event time. | No; suspect timeline gap or wrong event time. |
| `AMBIGUOUS_EFFECTIVE_VERSION` | **At least two** versions concurrently effective at that timestamp. | No; parent overlap/conflict. |
| `INVALID_PARENT_WINDOW` | Customer's parent rows have malformed valid-time windows or missing mandatory version ID (parent structural error group in illustrative rule). | No; fix parent before trusting matches. |
| `MISSING_VERSION_POINTER` | Exactly one effective version exists, yet fact lacks mandatory version ID. | No; may re-enrich after verification. |
| `WRONG_VERSION_POINTER` | One effective version exists, yet fact points to a **different ID**. | No; broken historical link. |
| `CHECK_ERROR` | Snapshot/lookup unavailable or check failed. | **Not yet checked**, do not assign PASS. |

A system can add `PENDING_REFERENCE` when a reference **is being awaited within contractual ingestion grace**. Still, that is a **waiting state**, not PASS, and must transition to overdue error or resolution once the deadline passes.

**Publish explicit outcome precedence.** In this example: missing fact context first, missing parent next, invalid parent window next, effective version count 0 or >1 next, and finally pointer comparison. Never report `WRONG_VERSION_POINTER` when **exactly one** ground-truth version cannot be determined.

## 6. PostgreSQL SQL: Controlling Quality of the Versions Table Itself

Before trusting parents as ground truth, measure **timeline completeness, validity, and uniqueness**. Sample queries use a parent snapshot **recorded as of**:

~~~text
as_of = 2026-12-05 12:00:00+07
~~~

All timestamps and IDs in this lesson are **illustrative data**, not production configurations.

### 6.1. Detecting Invalid Effective Windows and Duplicate Version IDs

~~~sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-12-05 12:00:00+07' AS as_of
),
parent_asof AS (
    SELECT v.*
    FROM customer_versions AS v
    CROSS JOIN params AS p
    WHERE v.recorded_from <= p.as_of
      AND (v.recorded_to IS NULL OR p.as_of < v.recorded_to)
)
SELECT
    tenant_id, customer_id, version_id,
    COUNT(*) AS rows_in_snapshot,
    COUNT(*) FILTER (
        WHERE version_id IS NULL
           OR valid_from IS NULL
           OR (valid_to IS NOT NULL AND valid_to <= valid_from)
    ) AS invalid_valid_windows,
    COUNT(*) FILTER (
        WHERE recorded_from IS NULL
           OR (recorded_to IS NOT NULL
               AND recorded_to <= recorded_from)
    ) AS invalid_recorded_windows
FROM parent_asof
GROUP BY tenant_id, customer_id, version_id
HAVING COUNT(*) > 1
    OR COUNT(*) FILTER (
        WHERE version_id IS NULL
           OR valid_from IS NULL
           OR (valid_to IS NOT NULL AND valid_to <= valid_from)
    ) > 0
    OR COUNT(*) FILTER (
        WHERE recorded_from IS NULL
           OR (recorded_to IS NOT NULL
               AND recorded_to <= recorded_from)
    ) > 0
ORDER BY tenant_id, customer_id, version_id;
~~~

**Critical limitation:** because `parent_asof` keeps only rows with `recorded_from <= as_of`, a row with `recorded_from=NULL` **never enters this set**. Therefore, run a **separate profiling rule across the full raw/history table** to detect missing or malformed recorded timestamps—never treat this as-of query as an exhaustive check of all broken records. Snapshots missing due to load failures must also be monitored via source manifests/metadata.

To detect missing/invalid parent keys in raw history, check `tenant_id`, `customer_id`, `version_id`, and timestamps individually without letting `GROUP BY` collapse `NULL`s into one business identity.

### 6.2. Detecting Overlapping Effective Intervals

This query checks **every distinct pair of versions** for the same customer in the finalized snapshot, rather than only adjacent versions:

~~~sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-12-05 12:00:00+07' AS as_of
),
valid_parent_asof AS (
    SELECT v.*
    FROM customer_versions AS v
    CROSS JOIN params AS p
    WHERE v.recorded_from <= p.as_of
      AND (v.recorded_to IS NULL OR p.as_of < v.recorded_to)
      AND v.valid_from IS NOT NULL
      AND (v.valid_to IS NULL OR v.valid_from < v.valid_to)
)
SELECT
    a.tenant_id, a.customer_id,
    a.version_id AS version_a,
    b.version_id AS version_b,
    a.valid_from AS a_from, a.valid_to AS a_to,
    b.valid_from AS b_from, b.valid_to AS b_to
FROM valid_parent_asof AS a
JOIN valid_parent_asof AS b
  ON b.tenant_id = a.tenant_id
 AND b.customer_id = a.customer_id
 AND b.version_id > a.version_id
WHERE tstzrange(a.valid_from, a.valid_to, '[)')
      && tstzrange(b.valid_from, b.valid_to, '[)')
ORDER BY a.tenant_id, a.customer_id, a.valid_from;
~~~

`tstzrange(...,'[)')` preserves the **inclusive start, exclusive end** convention; `valid_to=NULL` creates an open upper bound. The `&&` operator tests whether two ranges intersect.

**Assumption:** `version_id` differs across versions of the same customer within a snapshot. If **two active rows share the same version ID** (a uniqueness defect), `b.version_id > a.version_id` misses that pair; resolve `rows_in_snapshot > 1` errors from step 6.1 **before** relying on overlap output.

### 6.3. Finding Gaps After Confirming Zero Overlaps

For a customer with valid, non-overlapping versions, `LEAD` can check for **gaps between consecutive versions**:

~~~sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-12-05 12:00:00+07' AS as_of
),
valid_parent_asof AS (
    SELECT v.*
    FROM customer_versions AS v
    CROSS JOIN params AS p
    WHERE v.recorded_from <= p.as_of
      AND (v.recorded_to IS NULL OR p.as_of < v.recorded_to)
      AND v.valid_from IS NOT NULL
      AND (v.valid_to IS NULL OR v.valid_from < v.valid_to)
),
ordered AS (
    SELECT
        tenant_id, customer_id, version_id, valid_to,
        LEAD(valid_from) OVER (
            PARTITION BY tenant_id, customer_id
            ORDER BY valid_from, version_id
        ) AS next_from
    FROM valid_parent_asof
)
SELECT
    tenant_id, customer_id, version_id,
    valid_to AS gap_start,
    next_from AS gap_end
FROM ordered
WHERE valid_to IS NOT NULL
  AND next_from IS NOT NULL
  AND valid_to < next_from
ORDER BY tenant_id, customer_id, gap_start;
~~~

If two segments meet at the exact same timestamp, `valid_to < next_from` is **false**, so no gap is reported. If a segment is open (`valid_to=NULL`), there is no trailing gap in this model.

**Contract caveat:** not every gap is an **error**. A customer may not have existed before signup or may have ceased to be active after a date. Lock down the **timeline horizon required to be covered**; `LEAD` alone only surfaces **candidate gaps**, rather than deciding every gap is a violation. If parents contain overlaps, `LEAD` conclusions can be wrong; run step 6.2 first.

## 7. SQL: Checking Whether Facts Reference the Right As-Of Version

### 7.1. Measurement Window and Information Source

Consider **facts ingested on Dec 01, 2026 (UTC+07)**, evaluated at `as_of = Dec 05, 2026 12:00+07`. A fact's `event_at` may be earlier due to backfilled records.

A parent record is eligible when its **recorded time covers as-of**; among those parents, the right version for a fact is the one whose **valid time covers event_at**. Never pick `customer_versions` in its "now" state if you want to reproduce results at an earlier as-of.

### 7.2. Classifying Without Arbitrarily Picking Among Multiple Versions

~~~sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-12-05 12:00:00+07' AS as_of
),
facts AS (
    SELECT f.*
    FROM order_facts AS f
    WHERE f.ingested_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
      AND f.ingested_at <  TIMESTAMPTZ '2026-12-02 00:00:00+07'
),
parent_asof AS (
    SELECT v.*
    FROM customer_versions AS v
    CROSS JOIN params AS p
    WHERE v.recorded_from <= p.as_of
      AND (v.recorded_to IS NULL OR p.as_of < v.recorded_to)
),
measured AS (
    SELECT
        f.fact_id, f.tenant_id, f.order_id,
        f.customer_id, f.customer_version_id,
        f.event_at, f.event_time_trust,
        p.parent_rows, p.invalid_parent_rows,
        p.effective_rows, p.effective_version_id
    FROM facts AS f
    LEFT JOIN LATERAL (
        SELECT
            COUNT(*) AS parent_rows,
            COUNT(*) FILTER (
                WHERE v.version_id IS NULL
                   OR v.valid_from IS NULL
                   OR (v.valid_to IS NOT NULL
                       AND v.valid_to <= v.valid_from)
            ) AS invalid_parent_rows,
            COUNT(*) FILTER (
                WHERE v.valid_from IS NOT NULL
                  AND (v.valid_to IS NULL
                       OR v.valid_from < v.valid_to)
                  AND f.event_at >= v.valid_from
                  AND (v.valid_to IS NULL
                       OR f.event_at < v.valid_to)
            ) AS effective_rows,
            MIN(v.version_id) FILTER (
                WHERE v.valid_from IS NOT NULL
                  AND (v.valid_to IS NULL
                       OR v.valid_from < v.valid_to)
                  AND f.event_at >= v.valid_from
                  AND (v.valid_to IS NULL
                       OR f.event_at < v.valid_to)
            ) AS effective_version_id
        FROM parent_asof AS v
        WHERE v.tenant_id = f.tenant_id
          AND v.customer_id = f.customer_id
    ) AS p ON TRUE
),
classified AS (
    SELECT *,
        CASE
            WHEN tenant_id IS NULL OR BTRIM(tenant_id) = ''
              OR order_id IS NULL OR BTRIM(order_id) = ''
              OR customer_id IS NULL OR BTRIM(customer_id) = ''
              OR event_at IS NULL
              OR event_time_trust IS DISTINCT FROM 'VERIFIED'
                THEN 'INVALID_FACT_CONTEXT'
            WHEN parent_rows = 0
                THEN 'NO_PARENT_BUSINESS_KEY'
            WHEN invalid_parent_rows > 0
                THEN 'INVALID_PARENT_WINDOW'
            WHEN effective_rows = 0
                THEN 'NO_EFFECTIVE_VERSION'
            WHEN effective_rows > 1
                THEN 'AMBIGUOUS_EFFECTIVE_VERSION'
            WHEN customer_version_id IS NULL
                THEN 'MISSING_VERSION_POINTER'
            WHEN customer_version_id <> effective_version_id
                THEN 'WRONG_VERSION_POINTER'
            ELSE 'MATCH'
        END AS reference_state
    FROM measured
)
SELECT
    fact_id, tenant_id, order_id, customer_id,
    customer_version_id AS stored_version_id,
    effective_version_id AS expected_version_id,
    parent_rows, effective_rows,
    reference_state
FROM classified
ORDER BY reference_state, tenant_id, order_id, fact_id;
~~~

**Why use `LEFT JOIN LATERAL` with counts instead of `ORDER BY valid_from DESC LIMIT 1`?**

- `COUNT(*)` tells us whether **0, 1, or many versions** are effective at `event_at`. If more than 1, it must yield `AMBIGUOUS_EFFECTIVE_VERSION` rather than picking one arbitrarily.
- `MIN(version_id)` serves as the **expected** version only when `effective_rows=1`; in the ambiguous group, that number is **not a valid ground-truth version for auto-fixing**.
- Counting `parent_rows` separates **missing customer business key** from **customer exists yet has no effective version**.
- `invalid_parent_rows > 0` blocks PASS on customers whose snapshot contains **malformed effective windows or missing version IDs**. This is a **conservative** policy; another implementation might isolate parent errors strictly to affected segments, provided scope is explicitly stated.
- `customer_version_id` is checked **only after** confirming there is exactly one effective version. Do not call a pointer "wrong" while the ground-truth version is ambiguous.
- `event_time_trust` must be set by an authoritative timestamp control; **successfully parsing** a timestamp from a skewed source clock is not enough to determine valid time.
- Comparisons use `TIMESTAMPTZ` on the same instant axis; never compare date/time strings with mixed offsets.

**Execution limitations:**

1. The query assumes `fact_id` is unique and each fact row is the evaluation unit. If an order has multiple physical receipts, resolve **uniqueness/idempotency** at the right grain before treating row count as order count.
2. `parent_asof` sees only parents recorded at `as_of`. If recorded-time history was overwritten, past results **cannot be reproduced** accurately regardless of SQL logic.
3. Parent rows with missing or malformed `recorded_from` may be absent from the snapshot; check raw parents separately (Section 6.1).
4. If the same customer has **two snapshot rows sharing the same version ID**, `effective_rows>1` still catches them if both cover event time; non-covering duplicates must be caught by a separate **parent uniqueness rule**.
5. Future or untrusted event timestamps must be assessed by separate timeliness/validity rules; never replace them with `ingested_at` to force a match.
6. Counting many parent rows via `LATERAL` works well for examples, yet large datasets require proper indexes, partitioning, point-in-time lookups, or batch checks.

### 7.3. Status-Based Metrics with Explicit Denominators

**Keep the `params`, `facts`, `parent_asof`, `measured`, and `classified` CTEs above**, then replace the final `SELECT` with:

~~~sql
SELECT
    COALESCE(NULLIF(BTRIM(tenant_id), ''),
             '__MISSING_TENANT__') AS tenant_group,
    COUNT(*) AS observed_facts,
    COUNT(*) FILTER (
        WHERE reference_state = 'MATCH'
    ) AS matched_facts,
    COUNT(*) FILTER (
        WHERE reference_state = 'NO_PARENT_BUSINESS_KEY'
    ) AS no_parent,
    COUNT(*) FILTER (
        WHERE reference_state = 'NO_EFFECTIVE_VERSION'
    ) AS no_effective_version,
    COUNT(*) FILTER (
        WHERE reference_state = 'AMBIGUOUS_EFFECTIVE_VERSION'
    ) AS ambiguous_version,
    COUNT(*) FILTER (
        WHERE reference_state = 'WRONG_VERSION_POINTER'
    ) AS wrong_version_pointer,
    COUNT(*) FILTER (
        WHERE reference_state = 'MISSING_VERSION_POINTER'
    ) AS missing_version_pointer,
    COUNT(*) FILTER (
        WHERE reference_state = 'INVALID_PARENT_WINDOW'
    ) AS invalid_parent_window,
    COUNT(*) FILTER (
        WHERE reference_state = 'INVALID_FACT_CONTEXT'
    ) AS invalid_fact_context,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE reference_state = 'MATCH'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE reference_state <> 'INVALID_FACT_CONTEXT'
            ), 0
        ), 2
    ) AS temporal_reference_pass_pct_on_evaluable,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE reference_state IN (
                'MATCH', 'WRONG_VERSION_POINTER',
                'MISSING_VERSION_POINTER'
            )
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE reference_state <> 'INVALID_FACT_CONTEXT'
            ), 0
        ), 2
    ) AS uniquely_resolvable_version_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE reference_state <> 'INVALID_FACT_CONTEXT'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS fact_context_coverage_pct
FROM classified
GROUP BY COALESCE(NULLIF(BTRIM(tenant_id), ''),
                  '__MISSING_TENANT__')
ORDER BY observed_facts DESC;
~~~

**Interpretation:**

- `temporal_reference_pass_pct_on_evaluable` counts only **MATCH** within facts having enough context to evaluate per rule. Bad-parent, missing-pointer, and wrong-pointer groups do **not PASS**.
- `uniquely_resolvable_version_pct` also includes records where the right version was uniquely identified yet **the fact's pointer was wrong or missing**. This metric gauges **fixability/re-enrichment potential**, **not verified reference integrity**.
- `fact_context_coverage_pct` shows how many facts had adequate time/identity context for checking; rows lacking context **do not vanish** from reporting.
- Zero denominator returns **NULL**, never assuming 0 observations means 100% healthy.
- Across multiple tenants/sources, add key dimensions like **source_system, schema_version, fact type, event date, and ingest date**, along with absolute counts to catch defects confined to small groups.

### 7.4. Example Numbers Showing How Rates Can Look Artificially Good

Out of 1,000 observed facts, suppose:

| `reference_state` | Facts |
| --- | ---: |
| `MATCH` | 920 |
| `NO_PARENT_BUSINESS_KEY` | 15 |
| `NO_EFFECTIVE_VERSION` | 20 |
| `AMBIGUOUS_EFFECTIVE_VERSION` | 10 |
| `WRONG_VERSION_POINTER` | 12 |
| `MISSING_VERSION_POINTER` | 13 |
| `INVALID_FACT_CONTEXT` | 10 |
| **Total** | **1,000** |

With **990** facts having sufficient context to evaluate:

\[
\operatorname{TemporalPassRate}=\frac{920}{990}\times100\%
\approx92.93\%.
\]

There are **945** facts for which a unique effective version could be identified (`920+12+13`), so:

\[
\operatorname{UniquelyResolvableRate}
=\frac{945}{990}\times100\%
\approx95.45\%.
\]

**The two rates are not the same**: 25 facts in the "uniquely resolvable" set **still failed** due to wrong or missing pointers. Using an `INNER JOIN` to effective parents and dropping the 15 + 20 + 10 facts makes PASS rates look higher than reality. Every measurement must retain **numerator, denominator, and excluded groups**.

## 8. Point-in-Time Joins, Retroactive Corrections, and Version Pointers

### 8.1. Why Picking the Latest Record Easily Goes Wrong

The following query is **unsuitable** for reproducing customer tier at the time an order occurred:

~~~sql
-- Counterexample: applies current status to all historical facts.
SELECT f.order_id, c.customer_tier
FROM order_facts AS f
JOIN customers_current AS c
  ON c.tenant_id = f.tenant_id
 AND c.customer_id = f.customer_id;
~~~

For Nov 14 order O1, `customers_current` can return V103's PLATINUM instead of V101's SILVER. That corrupts **historical customer segmentation**, promotional pricing, or applicable business rules.

### 8.2. Controlled Point-in-Time Joins

An accurate join requires:

1. Locking down **as-of** for system-known data.
2. Selecting the parent snapshot at as-of using **recorded time**.
3. Joining by **tenant + business key** and **event time within valid-time**.
4. **Counting parent matches** before consuming attributes; require strictly one.
5. If the fact carries a pointer, comparing that pointer against the resolved **`version_id`**.
6. Recording `rule_version`, `as_of`, snapshot reference, source, resolved version, and defects/reconciliation.

A temporal `JOIN` that skips checking **COUNT=1** can duplicate facts if parents overlap. In revenue reporting, that **inflates monetary totals**—not just quality rates.

### 8.3. Retroactive Corrections: Changing Valid Time Without Erasing Known History

Suppose the system initially recorded:

~~~text
As-of Nov 20:
V101 valid [Nov 01, Nov 15)
V102 valid [Nov 15, Dec 01)

On Nov 25, a valid correction arrives:
V101 valid [Nov 01, Nov 14)
V102 valid [Nov 14, Dec 01)
~~~

An order occurring **Nov 14 12:00** would have linked to V101 when evaluated at `as_of=Nov 20`, yet requires V102 when evaluated at `as_of=Nov 26`.

The two outcomes must be interpreted as:

- **Under system knowledge on Nov 20**, linking to V101 was valid at that time.
- **Under the approved Nov 25 correction**, facts in the affected window must be **re-evaluated**, especially Nov 14 orders.

Never silently overwrite historical records and wipe out past outcomes. Store both recorded-time versions or immutable snapshots, emit a **reconciliation/restate** event, flag affected reports, and verify fact pointers after correction.

### 8.4. Late-Arriving Dimensions and Late-Arriving Facts

| Situation | Example | Interpretation |
| --- | --- | --- |
| **Late-arriving dimension** | Order arrived yet the right customer version has not been loaded. | Temporarily `PENDING_REFERENCE` within approved timeout/manifest; past deadline record `NO_PARENT/NO_EFFECTIVE`. |
| **Late-arriving fact** | Nov 14 order ingested Nov 20. | Join parent by **`event_at` Nov 14**, not ingest Nov 20. |
| **Retroactive correction** | On Nov 25 source alters effective window previously recorded for Nov 14. | Re-evaluate affected history with new as-of/version; retain audit. |
| **Delete / soft delete** | Customer deactivated Nov 30, still has November orders. | Historical links must remain reproducible if contract/retention permits. |
| **Arriving past final cutoff** | Parent arrives after financial reporting closed. | Do not rewrite old period's "on-time completeness" conclusion; issue a controlled restatement. |

**`PENDING_REFERENCE` is not PASS.** It simply means the system lacks complete data within a **time-bounded sync window**. If the reference source never arrives, this is a **completeness and timeliness** issue that temporal integrity checks must surface.

## 9. Preventive Constraints and Database Limitations

### 9.1. Blocking Invalid Valid-Time Windows at Write Time

For a parent table with properly typed columns:

~~~sql
-- Design example; deploy only after data profiling.
ALTER TABLE customer_versions
ADD CONSTRAINT chk_customer_valid_window
CHECK (
    valid_from IS NOT NULL
    AND (valid_to IS NULL OR valid_from < valid_to)
);
~~~

`valid_from IS NOT NULL` prevents records lacking a start bound. Ensuring complete historical integrity also requires recorded-time and namespace checks; a single CHECK constraint does not eliminate all risks.

### 9.2. Preventing Overlaps in Currently Recorded Snapshots

In PostgreSQL, consider an **exclusion constraint** over time intervals when architecture permits:

~~~sql
-- Illustrative design only, do not run blindly on production DB.
CREATE EXTENSION IF NOT EXISTS btree_gist;

ALTER TABLE customer_versions
ADD CONSTRAINT ex_customer_current_valid_overlap
EXCLUDE USING gist (
    tenant_id WITH =,
    customer_id WITH =,
    tstzrange(valid_from, valid_to, '[)') WITH &&
)
WHERE (recorded_to IS NULL);
~~~

Meaning: two **currently recorded** rows (`recorded_to IS NULL`) sharing `tenant_id/customer_id` cannot have intersecting valid-time intervals. This constraint uses **GiST** combining key equality with range intersection.

**Prerequisites and limitations:**

- `tenant_id`, `customer_id`, and `valid_from` need **`NOT NULL`** constraints; with NULLs, constraint semantics may not protect identity as contracted.
- Recorded-time checks are also needed: e.g., `recorded_to > recorded_from` when present, allowing only one active record per contract.
- The constraint above **only blocks overlaps among `recorded_to=NULL` rows**. It **does not automatically ensure past recorded-time snapshots** are valid, nor prevent two corrections from overlapping in recorded-time if versioning design is flawed.
- Existing overlapping data will cause adding the constraint to fail; investigate and fix with evidence before migration.
- If multiple parent versions are loaded and closed within the same transaction, operation order or deferrable constraints must be designed appropriately.
- For **partitioned** tables, verify global constraint support and specific PostgreSQL/architecture limits; local indexes do not enforce uniqueness across partitions.

### 9.3. Bitemporal Records and Physical Foreign Keys

If a `version_id` is stored **multiple times** across different recorded-time intervals due to corrections, `(tenant_id, customer_id, version_id)` **is no longer unique across the full history table**. It then cannot simply serve as a **physical FK target** if the DB requires referenced keys to be unique.

Viable designs:

- An **immutable versions** table with a unique `dimension_version_sk` per published record; facts hold an FK to that surrogate, while a recorded-time history table tracks revisions.
- An **immutable parent snapshot** table with `snapshot_id`; facts/evaluations store snapshot ID and reconciled version.
- A separate **lineage/enrichment** table holding fact ID, event time, resolved parent version, `as_of`, and rule version, enabling re-evaluation without mutating raw facts.

Which option to pick depends on audit needs, correction frequency, write authority, and data volume. Even with a physical FK, you still must verify **event time lies inside the version's effective interval**; key-based FKs cannot do that for you.

### 9.4. Avoid Version Selection via Race-Prone Lookups

If two processes concurrently update a parent timeline and enrich a fact:

1. Consumer A reads parent V102.
2. Consumer B writes a correction closing V102 and opening V103 retroactively.
3. Consumer A writes pointer V102 onto the fact based on an invalidated snapshot.

To mitigate this risk, use proper **transaction/snapshot isolation**, versioned reference snapshots, or **optimistic concurrency checks** on revision numbers; when a parent changes, emit re-reconciliation events for affected facts. Never rely on an isolated `SELECT ... LIMIT 1` as a consistency guarantee.

## 10. Java 17+: Evaluating by Valid Time and Recorded Time

The Java example uses `Instant` to compare on a single timeline. It is a **pure data evaluator**, assuming data has already been parsed/normalized for timezone and loaded from a trusted snapshot. DB querying, authorization, and enrichment commits belong to the integration layer.

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Objects;

enum TemporalReferenceState {
    MATCH,
    INVALID_FACT_CONTEXT,
    NO_PARENT_BUSINESS_KEY,
    INVALID_PARENT_WINDOW,
    NO_EFFECTIVE_VERSION,
    AMBIGUOUS_EFFECTIVE_VERSION,
    MISSING_VERSION_POINTER,
    WRONG_VERSION_POINTER
}

record OrderFact(
        String tenantId,
        String orderId,
        String customerId,
        Long customerVersionId,
        Instant eventAt,
        boolean trustedEventTime) {}

record CustomerVersion(
        String tenantId,
        String customerId,
        Long versionId,
        Instant validFrom,
        Instant validTo,
        Instant recordedFrom,
        Instant recordedTo) {}

record TemporalReferenceResult(
        TemporalReferenceState state,
        Long expectedVersionId,
        int effectiveVersionCount,
        String reasonCode) {}

final class TemporalReferenceRule {
    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }

    private static boolean recordedAt(
            CustomerVersion v, Instant asOf) {
        return v.recordedFrom() != null
                && !asOf.isBefore(v.recordedFrom())
                && (v.recordedTo() == null
                    || asOf.isBefore(v.recordedTo()));
    }

    private static boolean validWindow(CustomerVersion v) {
        return v.validFrom() != null
                && (v.validTo() == null
                    || v.validFrom().isBefore(v.validTo()));
    }

    private static boolean validAt(
            CustomerVersion v, Instant eventAt) {
        return validWindow(v)
                && !eventAt.isBefore(v.validFrom())
                && (v.validTo() == null
                    || eventAt.isBefore(v.validTo()));
    }

    static TemporalReferenceResult evaluate(
            OrderFact fact,
            List<CustomerVersion> allVersions,
            Instant asOf) {
        if (fact == null
                || blank(fact.tenantId())
                || blank(fact.orderId())
                || blank(fact.customerId())
                || fact.eventAt() == null
                || !fact.trustedEventTime()) {
            return new TemporalReferenceResult(
                    TemporalReferenceState.INVALID_FACT_CONTEXT,
                    null, 0, "FACT_ID_OR_TIME_NOT_TRUSTED");
        }
        if (allVersions == null || asOf == null) {
            throw new IllegalArgumentException(
                    "Missing parent snapshot or evaluation time");
        }

        List<CustomerVersion> candidates = allVersions.stream()
                .filter(Objects::nonNull)
                .filter(v -> fact.tenantId().equals(v.tenantId()))
                .filter(v -> fact.customerId().equals(v.customerId()))
                .filter(v -> recordedAt(v, asOf))
                .toList();

        if (candidates.isEmpty()) {
            return new TemporalReferenceResult(
                    TemporalReferenceState.NO_PARENT_BUSINESS_KEY,
                    null, 0, "NO_PARENT_IN_ASOF_SNAPSHOT");
        }
        if (candidates.stream().anyMatch(v ->
                !validWindow(v) || v.versionId() == null)) {
            return new TemporalReferenceResult(
                    TemporalReferenceState.INVALID_PARENT_WINDOW,
                    null, 0, "PARENT_INTERVAL_OR_VERSION_INVALID");
        }

        List<CustomerVersion> effective = candidates.stream()
                .filter(v -> validAt(v, fact.eventAt()))
                .toList();

        if (effective.isEmpty()) {
            return new TemporalReferenceResult(
                    TemporalReferenceState.NO_EFFECTIVE_VERSION,
                    null, 0, "PARENT_NOT_VALID_AT_EVENT");
        }
        if (effective.size() > 1) {
            return new TemporalReferenceResult(
                    TemporalReferenceState.AMBIGUOUS_EFFECTIVE_VERSION,
                    null, effective.size(),
                    "MULTIPLE_PARENT_INTERVALS_MATCH");
        }

        Long expected = effective.get(0).versionId();
        if (fact.customerVersionId() == null) {
            return new TemporalReferenceResult(
                    TemporalReferenceState.MISSING_VERSION_POINTER,
                    expected, 1, "FACT_POINTER_MISSING");
        }
        if (!expected.equals(fact.customerVersionId())) {
            return new TemporalReferenceResult(
                    TemporalReferenceState.WRONG_VERSION_POINTER,
                    expected, 1, "FACT_POINTS_TO_WRONG_VERSION");
        }
        return new TemporalReferenceResult(
                TemporalReferenceState.MATCH,
                expected, 1, "TEMPORAL_REFERENCE_MATCH");
    }
}
~~~

**Implementation notes:**

- `Instant` is already a UTC timeline point, so never use `LocalDateTime.now()` or server timezone to pick versions. For contracts effective by **local calendar date**, convert dates/zones to instants **before** comparison.
- `!eventAt.isBefore(validFrom)` and `eventAt.isBefore(validTo)` directly implement **[valid_from, valid_to)**.
- `recordedAt` selects only parents present at **system as-of**; that does not mean the fact's source timestamp is trustworthy, as `trustedEventTime` is verified **separately**.
- `effective.size() > 1` returns ambiguous rather than picking the first element.
- `expectedVersionId` is populated only when there is **exactly one** effective candidate so an arbitrary version is never written to the fact.
- If the parent snapshot **fails to load**, throw a configuration/runtime error so the integration layer maps it to `CHECK_ERROR`; never pass an empty list in place of an infrastructure failure and emit false `NO_PARENT_BUSINESS_KEY` results.
- Real bitemporal data also needs rules catching **overlapping recorded windows, duplicate parent version IDs, NULL parent keys**, and source metadata validity. This code explains temporal matching rather than replacing full history table controls.
- If the parent list was **mis-filtered by tenant/as-of** before entering Java, the function cannot detect the upstream bug; test SQL and Java together on the **finalized snapshot**.

### 10.1. Direct Test Cases for Java/SQL

| Case | Fact / Parent | Expected |
| --- | --- | --- |
| T01 | O1 Nov 14 points to V101, V101 effective until before Nov 15 | `MATCH`. |
| T02 | O2 strictly at Nov 15 00:00 points to V102 | `MATCH`; boundary belongs to V102. |
| T03 | O3 Dec 02 points to V102, V103 is effective | `WRONG_VERSION_POINTER`, expected V103. |
| T04 | Event Oct 31 before first version | `NO_EFFECTIVE_VERSION`. |
| T05 | Customer C-404 absent at as-of | `NO_PARENT_BUSINESS_KEY`. |
| T06 | Two parent intervals both cover Nov 19 | `AMBIGUOUS_EFFECTIVE_VERSION`. |
| T07 | Fact has valid event time yet lacks `customer_version_id` | `MISSING_VERSION_POINTER`. |
| T08 | Fact lacks `event_at` or source clock unverified | `INVALID_FACT_CONTEXT`. |
| T09 | Parent `valid_to = valid_from` | `INVALID_PARENT_WINDOW`. |
| T10 | Parent `valid_to=NULL`, event after `valid_from` | Matches if customer/version and snapshot align. |
| T11 | Parent record recorded only **after** as-of | Must not be used in the earlier snapshot. |
| T12 | Correction recorded after as-of shifts V102 start date | Result at old as-of remains reproducible; new as-of triggers re-evaluation. |
| T13 | Same `customer_id` in tenant B and A | No cross-tenant matching. |
| T14 | DB lookup fails, zero rows returned | Integration-layer `CHECK_ERROR`, not `NO_PARENT`. |
| T15 | Snapshot has two rows with same `version_id` at as-of | Parent uniqueness rule must fail; pointer match alone is insufficient. |

## 11. Quality Metrics and Pipeline Monitoring

### 11.1. Two Metrics Easily Conflated

**Business-key reference coverage** measures whether a parent entity exists. **Version-accurate link integrity rate** measures a stricter requirement. The two can diverge widely:

\[
\operatorname{ParentExistenceCoverage}
=\frac{\#\text{facts with parent business key in snapshot}}
{\#\text{facts required to link with valid keys}}.
\]

\[
\operatorname{TemporalVersionIntegrityRate}
=\frac{\#\text{MATCH facts}}
{\#\text{facts with valid context required to link}}.
\]

**Having a parent** without **having an effective parent** is not `MATCH`. **Having an effective version** while **pointing to the wrong one** is still not `MATCH`. When snapshots are missing or event times cannot be verified, report **measurement coverage** and unchecked status rather than dropping difficult rows.

### 11.2. What Dashboards Should Display

| Metric | Unit / Breakdown | Meaning |
| --- | --- | --- |
| `temporal_reference_pass_pct` | % and MATCH/denominator by tenant/source/period | Rate of version-accurate references. |
| `no_parent_count` | Facts and distinct parent keys | Missing parents, wrong namespace, or late-arriving reference. |
| `no_effective_version_count` | Facts, event dates, and customers | Timeline gap or wrong event/reference time. |
| `ambiguous_effective_version_count` | Facts/parents by customer and version pair | Overlapping parent intervals; risks JOIN duplication. |
| `wrong_version_pointer_count` | Facts by ETL/enrichment version | Fact points to stale/wrong version despite another effective parent. |
| `missing_version_pointer_count` | Resolvable facts with NULL pointer | Incomplete enrichment or missing field. |
| `invalid_parent_window_count` | Versions, tenants, sources | Structural errors in parent timeline. |
| `invalid_fact_context_count` | Facts missing keys or unverified times | Must not enter PASS numerator. |
| `pending_reference_count` and backlog age | By hour/day and SLA | Are records waiting on late-arriving dimensions overdue? |
| `reference_snapshot_coverage` | Parent/source snapshots with complete manifests | Avoid blind measurements on partially loaded reference tables. |
| `reconciliation_after_correction` | Re-evaluated facts / affected facts | Tracks outcomes after retroactive corrections. |

Alongside referential integrity, monitor **source watermarks, CDC lag, missing expected records, parent uniqueness, overwritten versions, and snapshot query failures**.

### 11.3. Never Track System-Wide Rates Alone

Suppose a POS source sends 200 facts, **30 facts point to the wrong version**, while 9,800 API facts all MATCH. The system-wide defect rate is `30/10,000 = 0.3%`, yet **15% of POS facts** carry wrong historical links.

Therefore slice by **tenant, source, producer/enrichment version, `event_at` range, business type, and ingest period**, and report absolute counts. A sudden ETL change applying `customers_current` to historical orders can spike `WRONG_VERSION_POINTER` inside one small source immediately.

### 11.4. Conditions Worth Immediate Alerting

- **Parent overlaps** in groups governing pricing, taxes, or terms, since a single fact could match **two records**.
- Bulk **wrong version pointers** right after SQL/enrichment changes.
- Sudden spikes in **no effective version** across a historical date range due to corrections or missed loads.
- **Missing parent snapshot data** driving simultaneous `NO_PARENT` spikes across tenants.
- **Overdue pending references** whose backlog stops shrinking.
- **`CHECK_ERROR`** causing missing reports or false 100% PASS from a zero denominator.

Alert thresholds must align with **intended-use impact**: wrong price/tax versions can be material even for a handful of rows; user-behavior analytics may use a different quarantine policy.

## 12. Investigation and Remediation Workflow

### 12.1. Decision Flow

~~~mermaid
flowchart TD
    A[Receive fact, preserve original event time and business key] --> B[Check ID/namespace and event time trust]
    B --> C{Complete context?}
    C -->|No| D[INVALID_FACT_CONTEXT: verify source]
    C -->|Yes| E[Read parent snapshot at exact as-of]
    E --> F{Snapshot/lookup ready?}
    F -->|No| G[CHECK_ERROR: retain unverified state]
    F -->|Yes| H{Parent business key exists?}
    H -->|No| I[NO_PARENT: check source, pending/backfill]
    H -->|Yes| J[Check valid intervals and parent uniqueness]
    J --> K{Exactly one effective version?}
    K -->|No| L[NO_EFFECTIVE / AMBIGUOUS / INVALID_PARENT]
    K -->|Yes| M{Fact points to right version ID?}
    M -->|No| N[MISSING / WRONG_VERSION_POINTER]
    M -->|Yes| O[MATCH: record snapshot evidence]
    I --> P[Investigate source, restore, and re-evaluate]
    L --> P
    N --> P
    D --> P
    P --> Q[Idempotent replay and reconcile as-of/version]
    Q --> R[Monitor coverage, conflicts, and lag]
    O --> R
~~~

### 12.2. Actions by Root Cause

| Finding | Right Action | What Not to Do |
| --- | --- | --- |
| `NO_PARENT_BUSINESS_KEY` | Check namespace, source manifest, and late-arriving parent; wait with deadline or report missing. | Attach dummy "UNKNOWN" customer and treat relationship as valid. |
| `NO_EFFECTIVE_VERSION` | Verify event time, timeline, and gaps; backfill version from authoritative source if valid. | Pick nearest version without checking interval bounds. |
| `AMBIGUOUS_EFFECTIVE_VERSION` | Quarantine/investigate overlapping intervals; confirm corrections and fix timeline with versions. | Run `ORDER BY valid_from DESC LIMIT 1` to hide the overlap. |
| `WRONG_VERSION_POINTER` | Resolve unique version at event time and snapshot; fix enrichment via evidenced protocol. | Overwrite fact version ID immediately without raw/audit trails. |
| `MISSING_VERSION_POINTER` | Re-measure and complete enrichment; check reference field completeness. | Mark PASS merely because the customer ID is real. |
| `INVALID_PARENT_WINDOW` | Fix source parent and interval constraints; re-evaluate affected facts. | Set `valid_to=NULL` on bad rows to bypass validation. |
| `INVALID_FACT_CONTEXT` | Check keys/tenant, timestamp trust, and source contract. | Substitute ingest time for event time silently. |
| `CHECK_ERROR` | Retry with limits, inspect snapshot/DB, and protect high-risk consumers. | Substitute an empty parent list and report fake missing parents. |

### 12.3. Seven Controlled Recovery Steps

1. **Scope:** rule ID/version, tenant/source, fact/event time, affected customer IDs, as-of, and snapshot lineage.
2. **Preserve evidence:** raw keys, fact's stored version ID, recorded parent intervals, recorded time, run ID, original timestamps, and measurement state.
3. **Verify authoritative source:** parent timeline, contract effective dates, revisions/corrections, and reason for change.
4. **Classify root cause:** late-loaded parent, gap/overlap, stale FK, wrong-grain join, clock/timezone error, race condition, or dropped snapshot.
5. **Fix at the defect layer:** parent timeline, mapping/enrichment, CDC, or fact keys. Never tweak event time just to "match" a convenient version.
6. **Idempotent replay and re-evaluation:** use business keys, snapshot/correction versions, transactions, and verify zero fact duplication on rerun.
7. **Close evidence:** before/after fact counts, remaining defects, downstream impacts, and Data Owner sign-off. Preserve state **at old as-of** for reproducibility and store post-fix results separately.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Checking `customer_id` existence alone is enough. | Fails to catch facts pointing to expired versions. | Check **business key + event time + version ID**. |
| Joining `customers_current` for all historical facts. | Applies today's tier/price to old transactions. | Point-in-time join with valid time. |
| Picking `MAX(valid_from)` or `LIMIT 1` on overlaps. | Masks multiple concurrently effective versions. | Count matches; resolve only when **strictly one**. |
| Using `ingested_at` instead of `event_at`. | Late-arriving facts match later versions. | Keep trusted event time and clear business definitions. |
| Writing `valid_to <= event_at` backwards. | Selects expired versions. | Enforce `valid_from <= event_at < valid_to`. |
| Treating `valid_to` as **inclusive** on consecutive versions. | Two versions match at the boundary. | Consistent **[from,to)** intervals. |
| Treating all `NULL valid_to` as "invalid." | Excludes active records if contract specifies open-ended. | Confirm NULL semantics; ensure valid `from`. |
| Applying server timezone to offset-less local timestamps. | Selects wrong version near midnight/DST. | Parse with grounded source zone; use instants. |
| Checking only current parents without recorded-time history. | Cannot reproduce pre-correction results. | Immutable snapshots or bitemporal history. |
| Merging two tenants sharing customer IDs. | Links wrong entities despite ID "existing." | Composite keys by namespace. |
| Failing to detect duplicate parent version IDs. | JOIN duplicates facts and metrics. | Parent uniqueness rule before joining. |
| Filling gaps automatically with "last known value." | Fabricates unconfirmed effectiveness. | Requires approved carry-forward contract and intervals. |
| Overwriting history on retroactive corrections. | Breaks auditability and past reproducibility. | Store recorded time, as-of, and restatements. |
| Dropping missing-parent facts via `INNER JOIN` for high PASS. | Shrinks denominator, hides broken links. | `LEFT JOIN`/anti-join and explicit status labels. |
| Treating `PENDING_REFERENCE` as PASS. | Masks late-arriving dimensions that never arrive. | Deadlines and overdue alerts. |
| Checking version ID existence via physical FK alone. | Does not guarantee effective-interval alignment. | Temporal integrity rules or temporal constraints. |
| Treating multi-version parent timelines as "bad customer uniqueness." | Deletes valid historical versions. | Grain is **per version**; overlap is what must be checked. |

## 14. Hands-On Exercises

A multi-tenant platform has `customer_versions` recorded as of **2026-12-05 12:00+07**. All timestamps below are UTC+07; `NULL valid_to` means open into the future.

**Parent versions:**

| Tenant | Customer | Version | `valid_from` | `valid_to` |
| --- | --- | --- | --- | --- |
| A | C-1 | V101 | Nov 01 00:00 | Nov 15 00:00 |
| A | C-1 | V102 | Nov 15 00:00 | Dec 01 00:00 |
| A | C-1 | V103 | Dec 01 00:00 | NULL |
| A | C-2 | V201 | Nov 01 00:00 | Nov 20 00:00 |
| A | C-2 | V202 | Nov 18 00:00 | Dec 01 00:00 |
| B | C-1 | V301 | Nov 01 00:00 | NULL |

**Ten order facts at the snapshot:**

| Fact | Tenant | Customer | `event_at` | Stored Fact Version |
| --- | --- | --- | --- | --- |
| O1 | A | C-1 | Nov 14 09:00 | V101 |
| O2 | A | C-1 | Nov 15 00:00 | V101 |
| O3 | A | C-1 | Nov 15 00:00 | V102 |
| O4 | A | C-1 | Dec 02 08:00 | V103 |
| O5 | A | C-1 | Oct 30 15:00 | V101 |
| O6 | A | C-9 | Nov 10 08:00 | V999 |
| O7 | A | C-2 | Nov 18 10:00 | V201 |
| O8 | A | C-1 | Nov 18 10:00 | NULL |
| O9 | A | C-1 | Nov 20 10:00 | V102 |
| O10 | A | C-1 | NULL | V102 |

Assume `event_at` for O1–O9 is **VERIFIED**, all other fact keys are complete, each fact is one logical row, no parent rows lack `valid_from` or have duplicate version IDs, and version pointers are mandatory in facts after enrichment.

**Prompts:**

1. Classify each fact into `MATCH`, `WRONG_VERSION_POINTER`, `NO_EFFECTIVE_VERSION`, `NO_PARENT_BUSINESS_KEY`, `AMBIGUOUS_EFFECTIVE_VERSION`, `MISSING_VERSION_POINTER`, or `INVALID_FACT_CONTEXT`.
2. Compute **MATCH rate over evaluable context**, and **rate of uniquely resolvable effective versions**.
3. Explain why O2 and O3 have the same `event_at` yet different outcomes.
4. If a fact belongs to tenant B, customer C-1, `event_at` Nov 20, and version V301, may it join to tenant A's V102? Why?
5. Identify which parent intervals overlap and the consequence of a direct `JOIN` over those two segments.
6. Suppose on Dec 10 the source sends an approved correction: V102 becomes effective **Nov 14 00:00** instead of Nov 15; V101 ends Nov 14. What are O1's results when evaluated **at as-of Dec 05** and **at as-of Dec 11** if the fact pointer has not been updated?
7. A new customer arrives late after facts arrived. May the previous `NO_PARENT` status be rewritten to "passed on time"?
8. Name at least **three boundary test cases** and **two dashboard metrics** to catch temporal reference bugs during pipeline upgrades.

### Guiding Answers

| Fact | Result | Why? |
| --- | --- | --- |
| O1 | **MATCH** | Nov 14 09:00 falls inside V101. |
| O2 | **WRONG_VERSION_POINTER** | Nov 15 00:00 is when V102 starts; V101 has expired. |
| O3 | **MATCH** | Nov 15 00:00 falls inside V102 and pointer matches. |
| O4 | **MATCH** | Dec 02 falls inside V103 open from Dec 01. |
| O5 | **NO_EFFECTIVE_VERSION** | Before the earliest `valid_from` of C-1 in tenant A. |
| O6 | **NO_PARENT_BUSINESS_KEY** | No C-9 in tenant A at snapshot. |
| O7 | **AMBIGUOUS_EFFECTIVE_VERSION** | Nov 18 10:00 falls inside both V201 and V202. |
| O8 | **MISSING_VERSION_POINTER** | V102 is the unique effective version yet pointer is NULL. |
| O9 | **MATCH** | Nov 20 falls inside V102, pointer matches. |
| O10 | **INVALID_FACT_CONTEXT** | Missing `event_at`, so valid time cannot be determined. |

1. There are **4 MATCH** (O1, O3, O4, O9). Evaluable facts = **9** (excluding O10); rate = \(4/9\approx\mathbf{44.44\%}\).
2. There are **6 facts with a unique effective version**: 4 MATCH + O2 (wrong pointer) + O8 (missing pointer); rate = \(6/9\approx\mathbf{66.67\%}\). Fixable pointers do not mean facts currently pass.
3. O2 and O3 share **Nov 15 00:00**, yet V101's interval **[Nov 01, Nov 15)** excludes the end instant while V102 **includes** it. O2 holds wrong V101; O3 holds right V102.
4. **No.** The link key includes tenant; tenant B/C-1 uses V301 over its defined interval. Same `customer_id` across tenants does not mean the same customer.
5. Tenant A/C-2's V201 `[Nov 01, Nov 20)` and V202 `[Nov 18, Dec 01)` overlap during **[Nov 18, Nov 20)**. Direct joining without match counting turns O7 into **two rows**, inflating monetary sums or counts.
6. At `as-of Dec 05`, O1 (Nov 14 09:00) belongs to **V101**, so **MATCH**. If the correction is recorded starting Dec 10, at `as-of Dec 11` O1 belongs to **V102** while the fact still points to V101 → **WRONG_VERSION_POINTER**. Store and verify both results by as-of without erasing old evidence.
7. **No.** When a parent arrives late, coverage and links improve at the new checkpoint; however, **timeliness** at the old as-of does not retroactively become on-time. Track recovery and SLA separately.
8. Test examples: event equal to `valid_to`/`valid_from`; overlapping intervals; gaps; open `valid_to=NULL`; wrong-zone timestamps; duplicate customer ID across tenants; post-as-of corrections; defective parent snapshot. Metrics: `wrong_version_pointer_count`, `no_effective_version_count`, `ambiguous_effective_version_count`, `temporal_reference_pass_pct`, and `pending_reference_overdue_count` by source/tenant.

## Key Takeaways

- **Reference key existence is not enough**: you need the right **business key, namespace, event time, and effective version** in the finalized snapshot.
- Use **[valid_from, valid_to)** intervals and verified instants; at a version's end boundary, transition to the next version if present.
- **Valid time** describes business effectiveness while **recorded/system time** describes system knowledge at as-of; retroactive corrections require reproducible and re-evaluatable results.
- **Never arbitrarily pick the latest version** on overlaps; require **exactly one** version at event time before comparing version pointers.
- **NO_PARENT, NO_EFFECTIVE, AMBIGUOUS, WRONG_VERSION_POINTER, MISSING_POINTER, INVALID_CONTEXT, and CHECK_ERROR** need distinct statuses and handling; never inflate rates via `INNER JOIN` or by dropping pending groups.
- PostgreSQL offers `tstzrange`, `&&`, `LATERAL`, `COUNT FILTER`, and exclusion constraints; Java uses `Instant` and boundary checks. Even so, **temporal FK is a policy that goes beyond standard key-based FKs**.
- In `DATA_QUALITY`, temporal referential integrity must operate alongside **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, source reconciliation, late-arriving monitoring, and evidenced idempotent recovery.
