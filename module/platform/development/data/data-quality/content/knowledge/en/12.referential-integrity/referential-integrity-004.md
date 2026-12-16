# Checking Functional Dependencies and Inconsistent Value Combinations

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **functional dependencies (FD)** of the form `X → Y` and the conditions under which a dataset violates an FD; distinguish FDs from **unique keys**, **foreign keys**, and single-column validity checks.
2. Identify the **determinant**, dependent attributes, **grain, tenant, snapshot, version, and effective time** of a business constraint before checking it.
3. Detect groups sharing `X` yet having multiple distinct `Y` values, while separating **missing keys**, **undetermined dependent values**, **valid historical data**, and **actual conflicts**.
4. Design catalogs of **allowed value combinations** by condition and time; check pairs/statuses that are individually valid yet **invalid when appearing together**.
5. Implement **PostgreSQL** and **Java 17+** checks to group, count conflicting values, verify relationships, store evidence, and calculate quality metrics with transparent denominators.
6. Operate referential integrity rules in **DATA_QUALITY**: data profiling, rule versioning, alerting, selective quarantine, authoritative-source verification, and post-fix re-evaluation.

**Context:** This lesson belongs to the **Referential Integrity** chapter of the **DATA_QUALITY** module. The module evaluates data quality across six dimensions—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**—rather than merely checking types or formats. Learners practice profiling, rule/metric setup, anomaly detection, defective record handling, and pipeline monitoring with SQL/Java. Functional dependencies and value combinations involve **cross-attribute logic**, which often cannot be caught by `NOT NULL`, regexes, or single foreign keys alone.

## 1. Scenario: Every Code Is Valid, Yet the Data Still Contradicts Itself

A fulfillment warehouse stores one row per **order fulfillment request** in a finalized snapshot. Illustrative fields:

- `tenant_id`: enterprise customer identifier namespace.
- `fulfillment_id`: fulfillment record ID.
- `warehouse_id`: handling warehouse for shipping requests.
- `warehouse_home_region`: the **administrative management region of the warehouse**, specified as **one region per warehouse** in this snapshot; not the delivery destination region.
- `fulfillment_method`: `SHIP`, `PICKUP`, or `DIGITAL`.
- `fulfillment_status`: status of the fulfillment branch.

| `row_id` | Tenant | Fulfillment | Warehouse | Home region | Method | Status |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | A | F-001 | W-01 | NORTH | SHIP | IN_TRANSIT |
| 2 | A | F-002 | W-01 | NORTH | SHIP | DELIVERED |
| 3 | A | F-003 | W-02 | SOUTH | SHIP | IN_TRANSIT |
| 4 | A | F-004 | W-02 | CENTRAL | SHIP | DELIVERED |
| 5 | B | F-005 | W-02 | CENTRAL | SHIP | DELIVERED |
| 6 | A | F-006 | W-03 | `NULL` | SHIP | PENDING |
| 7 | A | F-007 | `NULL` | `NULL` | PICKUP | COLLECTED |
| 8 | A | F-008 | `NULL` | `NULL` | PICKUP | IN_TRANSIT |
| 9 | A | F-009 | `NULL` | `NULL` | DIGITAL | PROVISIONED |

Suppose the business has approved:

1. Within the **same tenant and same snapshot**, a `warehouse_id` used for the `SHIP` flow belongs to only **one `warehouse_home_region`**. Notation: `(tenant_id, warehouse_id) → warehouse_home_region`.
2. `PICKUP` only uses statuses `PENDING`, `READY_FOR_PICKUP`, `COLLECTED`, or `CANCELLED`; `IN_TRANSIT` belongs to the `SHIP` flow.

We observe:

- **Rows 3 and 4**: share `(A,W-02)` yet have `SOUTH` and `CENTRAL`. This is **FD conflict evidence** under the current contract.
- **Row 5** does not increase conflict for warehouse `W-02` in tenant A because the determinant **includes tenant**.
- **Row 6**: warehouse `W-03` has region `NULL`. This is **insufficient evidence / missing dependent value**, not proof that W-03 must belong to a specific region.
- **Row 7**: missing warehouse is not necessarily an error because `PICKUP` may not use a shipping warehouse in this model.
- **Row 8**: `PICKUP` and `IN_TRANSIT` are both **domain-valid values individually**, yet the **combination is disallowed** under the business state table.
- **Row 9**: `DIGITAL + PROVISIONED` is a valid combination if permitted by current policy.

**Do not automatically conclude** whether row 3 or row 4 holds the wrong region value. Perhaps the warehouse historically changed regions and the model lacks effective timestamps; perhaps source data is wrong; or perhaps the attribute actually means *destination region* and the initial FD rule was mistaken. Before editing data, verify definitions and the authoritative source.

## 2. What Is a Functional Dependency X → Y?

In the relational model, **`X → Y`** means: **any two tuples sharing the same values across all attributes in `X` must share the same values across all attributes in `Y`**, within the defined **scope and semantics**.

For relation `R` and two tuples `t₁`, `t₂`:

\[
\forall t_1,t_2\in R:
\quad t_1[X]=t_2[X]\;\Longrightarrow\;t_1[Y]=t_2[Y].
\]

In the example:

```text
(tenant_id, warehouse_id) -> warehouse_home_region

Two SHIP fulfillments in tenant A and W-01:
    NORTH and NORTH  => no conflict observed.

Two SHIP fulfillments in tenant A and W-02:
    SOUTH and CENTRAL => conflict observed.
```

An FD is a **rule of the business domain and data model**, not an empirical "law" proven true simply because many rows happen to agree. If every warehouse in a sample has one region, the measurement only shows **no violations observed yet**, not that the FD holds across all data for all time.

### 2.1. Determinant and Dependent Attributes

| Component | Role | Example |
| --- | --- | --- |
| `X` — determinant | Set of attributes determining another value | `(tenant_id, warehouse_id)` |
| `Y` — dependent | Attribute that must remain consistent when `X` is unchanged | `warehouse_home_region` |
| Scope | Spatial/version boundaries of the check | Same snapshot, `SHIP` only |
| Temporal policy | Rules on validity over time | Warehouses may switch regions between versions |
| Null policy | Decision when one side lacks data | Separate `INCOMPLETE_KEY` and `MISSING_DEPENDENT` |
| Evidence | Rows confirming the contradiction | `row_id` 3 and 4, `SOUTH` vs. `CENTRAL` |

**A determinant can be composite.** If `warehouse_id=W-02` is permitted to be reused across tenants A and B, the rule `warehouse_id → warehouse_home_region` **does not hold** across a multi-tenant warehouse table. Keep `tenant_id` in the determinant.

### 2.2. FD Differs from a Unique Key

Suppose `fulfillment_snapshot` has 100 rows from the same warehouse W-01 and same region NORTH. That **does not violate the FD** because for the same `X`, `Y` remains consistent. They are **100 distinct fulfillments**.

- **Uniqueness**: a key tuple `K` may appear in at most **one row** at the grain.
- **FD**: a determinant value tuple `X` can appear in **many rows**, as long as all agree on `Y`.
- If `K` is truly a **candidate key** of the relation, logically `K` determines the other attributes in that relation. The converse **is false**: `X → Y` does not require `X` to be a unique key.

Therefore, never use `COUNT(*) > 1` to conclude an FD violation. What matters is **how many distinct `Y` values appear within the same `X`**.

### 2.3. FD Differs from Foreign Keys and Membership Checks

A **foreign key** checks that a child value references **an existing parent key** in a defined reference source—for example, whether a fulfillment's `warehouse_id` exists in the `warehouses` table.

The FD `(tenant_id,warehouse_id) → warehouse_home_region` checks **consistency of the region attribute across rows**. The two checks do not replace each other:

- All fulfillments have warehouse IDs present in the parent table **yet** the target table holds two different regions for the same warehouse: FK can PASS, FD FAIL.
- Fulfillment rows all record region NORTH so FD sees no conflict **yet** `warehouse_id` does not exist in the warehouse catalog: FD sees no contradiction, FK FAIL.
- The warehouse catalog records region EAST while all fulfillments record NORTH: FD inside the fulfillment table **may not FAIL**, yet **accuracy/consistency reconciliation against the authoritative source** detects the drift.

**Lesson:** FD primarily measures **inter-attribute relational consistency**, FK measures **referential existence**, uniqueness measures **cardinality**, while accuracy requires independent evidence of real-world values.

## 3. FDs Frequently Mis-Specified

| Proposed FD | May Fit When… | May Be Wrong When… |
| --- | --- | --- |
| `(tenant_id, warehouse_id) → home_region` | Each warehouse has one administrative region in snapshot, same warehouse type | Cross-region virtual warehouses, or delivery destination region rather than home region |
| `(country_code, locale, reference_version) → country_display_name` | One label per locale and version | Locale omitted, same code has multiple names by language |
| `(tenant_id, order_id) → customer_id` | Current orders table has one order owner | Data stores order-transfer history or IDs are reused |
| `(product_id, price_list_version, currency, sales_channel) → list_price` | Single-tier price list per version/channel | Volume tiers, regional pricing, or time-based pricing omitted from key |
| `(employee_id, as_of) → department_id` | Each employee belongs to one administrative department at a time | Dual appointments or multi-role models |
| `customer_id → shipping_address` | Rarely valid across full history | One customer has multiple addresses, multiple orders, and changes addresses |

**Counterexample testing** is a fast way to validate rule definitions. Ask the owner: "Can two rows have the same `X` with different `Y` **yet both still be business-valid**?" If the answer is yes, expand the determinant, narrow the scope, convert to a **conditional FD**, or drop the rule.

### 3.1. Conditional FDs

An FD may hold only when a predicate is satisfied:

```text
If fulfillment_method = SHIP
and warehouse_id is not NULL
and snapshot is finalized:
    (tenant_id, warehouse_id) -> warehouse_home_region
```

This differs from "every record of every method must have a `warehouse_home_region`." For `PICKUP` or `DIGITAL`, warehouses may not apply. When measuring, record:

1. `target_rows` set.
2. `applicable_rows` set (here `SHIP`).
3. `eligible_rows` set with complete determinant.
4. Rows missing dependent values, inconclusive.
5. Determinant groups with sufficient evidence for comparison.

### 3.2. Temporal and Versioned FDs

Warehouse W-02 may belong to NORTH before Dec 01 and CENTRAL starting Dec 01. If a table stores **history**, seeing both NORTH and CENTRAL for W-02 **does not automatically prove an error**.

There are at least three design patterns:

- **Current snapshot:** check `(tenant_id,warehouse_id) → home_region` within **one current snapshot**.
- **Versioned dictionary:** check `(tenant_id,warehouse_id,reference_version) → home_region`.
- **Temporal reference:** resolve `home_region` at `event_at` over `[valid_from,valid_to)` and the version known at `as_of`.

If data undergoes retroactive corrections, also manage **recorded time**:

```text
business/effective time:
    valid_from <= event_at < valid_to

recorded/as-of time:
    recorded_from <= as_of < recorded_to
```

Where `valid_to`/`recorded_to` may be `NULL` representing an open bound per contract. Never compare last year's historical values against **only today's warehouse region** and flag a mismatch. If two reference versions are simultaneously valid at a single `event_at` and `as_of`, return **`AMBIGUOUS_REFERENCE`** rather than picking `MIN` or `MAX`.

## 4. Logic of an Inconsistent Value Combination

An inconsistent combination occurs when **individual values may each be valid**, yet their **co-occurrence** violates an approved workflow or reference relationship.

Suppose fulfillment policy v3 is:

| `fulfillment_method` | Allowed `fulfillment_status` Values |
| --- | --- |
| `SHIP` | `PENDING`, `IN_TRANSIT`, `DELIVERED`, `CANCELLED` |
| `PICKUP` | `PENDING`, `READY_FOR_PICKUP`, `COLLECTED`, `CANCELLED` |
| `DIGITAL` | `PENDING`, `PROVISIONED`, `CANCELLED` |

Checking each column individually only verifies `method∈{SHIP,PICKUP,DIGITAL}` and `status∈{PENDING,IN_TRANSIT,...}`. It **fails to catch** `PICKUP + IN_TRANSIT`. You must check the **pair** against the allowed relationship set.

Notation:

\[
(\text{method},\text{status})\in A_v,
\]

where `A_v` is the set of approved pairs in **policy version `v`**, potentially bounded by an effective time interval.

### 4.1. Combination Rules Are Not FDs

`SHIP` can take statuses `PENDING`, `IN_TRANSIT`, and `DELIVERED` across different fulfillments. Hence **`fulfillment_method → fulfillment_status` does not hold**. Yet the combination `SHIP + COLLECTED` can still be forbidden.

This is the core distinction:

- **FD:** `X` determines **a single `Y` value** within rule scope.
- **Allowed combination:** one `X` can pair with **multiple `Y` values**, yet **only pairs in the allowed set**.
- **Cross-field invariant:** relationships like `delivered_at >= shipped_at`, neither an FD nor a pair table; requires conditional comparison checks.
- **Composite FK:** a `(method,status)` pair can be validated by a composite-key reference relationship or a rule engine if policy depends on time/tenant/version.

### 4.2. Combinations Also Depend on Scope

A simple method–status policy table only fits when all tenants and periods share one workflow. In practice you may need:

```text
(tenant_id, business_process, method, status, policy_version,
 valid_from, valid_to, jurisdiction)
```

For example:

- A special tenant allows `PICKUP + RESERVED`.
- Return flows have status `RETURNING` not used by standard deliveries.
- A workflow includes `PARTIALLY_DELIVERED` when a fulfillment spans multiple parcels.
- Code `IN_TRANSIT` means shipping in one service, yet internal inter-warehouse transfer in another.

**Never build an allowed-pairs table directly from the dataset being tested and treat every observed pair as valid.** Doing so circularly legitimizes existing bad combinations. Catalogs need an owner, effective dates, approval, and change control.

## 5. From Data Profiling to Evidence-Based Rules

Before enforcing rules, profile the data:

1. Count `NULL` or missing-key rates for `tenant_id`, `warehouse_id`, and `home_region` by method.
2. Determine **distinct region counts per `(tenant,warehouse)`** and the conflicting value sets.
3. Count actual `fulfillment_method × fulfillment_status` combinations, along with source, producer version, and partition.
4. Inspect changes across `snapshot_id`/`event_at` to separate valid updates from same-time contradictions.
5. Reconcile against **approved policy**, rather than turning frequent values into rules.
6. Assess groups with multiple rows caused by one-to-many `JOIN`s: duplicated joined rows do not by themselves prove an FD violation in the base table.

An SQL combination profiling query:

```sql
SELECT
    fulfillment_method,
    fulfillment_status,
    COUNT(*) AS row_count,
    COUNT(DISTINCT tenant_id) AS distinct_tenants
FROM fulfillment_snapshot
WHERE snapshot_id = 'fulfillment-20261210-1200'
GROUP BY fulfillment_method, fulfillment_status
ORDER BY row_count DESC, fulfillment_method, fulfillment_status;
```

**Common results are not necessarily correct.** When a workflow releases a new version, a combination appearing only after release may be valid; conversely, if a producer has a bulk bug, an invalid combination can be very common. Profiling helps **raise questions** and bound scope, not replace rule approval.

## 6. Designing Check Outcomes with Clear Statuses

Instead of a boolean `is_valid`, use explicit outcomes:

| Outcome | Condition | Handling Direction |
| --- | --- | --- |
| `FD_CONFLICT` | A determinant has at least two **distinct observed** dependent values with valid basis for comparison | Investigate rows and authoritative source |
| `FD_NO_CONFLICT_OBSERVED` | Complete rows sharing determinant share the same dependent | No conflict seen in snapshot; **does not prove real-world accuracy** |
| `SINGLE_OBSERVATION` | Only one record exists for the determinant | No comparison pair to detect conflict |
| `INCOMPLETE_DETERMINANT` | Part of `X` is missing | Route to completeness/key rule, do not group nulls |
| `INCOMPLETE_DEPENDENT` | `Y` is missing, cannot confirm whole group is consistent | Count separately; if two distinct `Y`s already seen, still report observed conflict |
| `ALLOWED_COMBINATION` | Pair/status is in approved policy and currently effective | PASS under combination rule |
| `DISALLOWED_COMBINATION` | Complete pair, domain-valid codes, policy finalized yet pair forbidden | Store evidence and review |
| `UNKNOWN_CODE` | A method/status code outside the approved domain | Route to validity/schema mapping rule |
| `AMBIGUOUS_POLICY` | Multiple policy rows effective for the same pair when contract requires uniqueness | Fix rule-source data quality |
| `POLICY_NOT_READY` | No authoritative policy available at cutoff | Insufficient basis; retry/escalate |
| `NOT_APPLICABLE` | Rule does not apply to selected method/snapshot | Exclude from comparable denominator |
| `EVALUATION_ERROR` | Checker, query, parser, or access-permission failure | Alert operations, do not assign business defect |

When a group has `Y` = NORTH, SOUTH, `NULL`, we **already have `FD_CONFLICT` evidence** from NORTH/SOUTH while also having a **missing dependent**. The result can include `primary_outcome=FD_CONFLICT` and `reason_flags=["CONFLICTING_Y","MISSING_Y"]`. If there is only NORTH and `NULL`, there is no evidence of two conflicting values, yet the group **must not** be considered fully verified.

### 6.1. Comparable Sets and Denominators

For group `g` consisting of rows with valid determinants, define:

- `n_g`: total rows in the group.
- `m_g`: rows missing the dependent.
- `d_g`: count of **distinct non-null** dependent values in the group.

A group has an **observed FD violation** when `d_g > 1`. A group has **complete data for full-group assessment** when `m_g=0`; if `n_g=1`, there is only one observation, so a contradiction between two rows cannot be detected.

Suggested metrics:

\[
\text{FD conflict groups}=\sum_g \mathbb{1}(d_g>1).
\]

\[
\text{Complete comparable groups}=
\sum_g\mathbb{1}(n_g\ge2\land m_g=0).
\]

\[
\text{FD conflict rate on complete comparable groups}
=\frac{\#\{g:d_g>1,\ n_g\ge2,\ m_g=0\}}
{\#\{g:n_g\ge2,\ m_g=0\}}.
\]

**Important:** Groups with `d_g>1` that still contain rows missing `Y` must still report **observed conflict**; meanwhile, the "complete comparable groups" rate **excludes** groups missing dependents. Never use the rate over fully complete groups to hide other conflict cases.

Beyond group counts, report:

- **Affected rows:** rows belonging to groups with observed conflicts (measures blast radius, **does not** claim every row is wrong).
- **Missing determinant rows / missing dependent rows:** rows that could not be fully reconciled.
- **Comparison coverage:** groups with at least two observations and complete dependents / all valid-determinant groups.
- **Disallowed combination rate:** `disallowed / (allowed + disallowed)` over rows with applicable policy, valid codes, and complete inputs.
- **Reference/policy readiness:** share of rows/periods evaluated against a finalized policy version.

If the denominator is 0, the rate should be **`NULL` / insufficient evidence**, never defaulting to 0% error or 100% pass.

## 7. Violation Evidence at Group and Record Levels

For FDs, the natural unit of contradiction is **one group sharing a determinant**, not an isolated row:

```json
{
  "run_id": "dq-run-20261210-01",
  "rule_id": "DQ.FULFILLMENT.WAREHOUSE_HOME_REGION_FD",
  "rule_version": "1.0.0",
  "dimension": "CONSISTENCY",
  "dataset": "fulfillment_snapshot",
  "snapshot_id": "fulfillment-20261210-1200",
  "scope_type": "DETERMINANT_GROUP",
  "scope_key": {
    "tenant_id": "A",
    "warehouse_id": "W-02"
  },
  "applicability": "fulfillment_method = SHIP",
  "group_size": 2,
  "distinct_known_region_count": 2,
  "observed_values": ["SOUTH", "CENTRAL"],
  "evidence_row_refs": ["row-3", "row-4"],
  "outcome": "FD_CONFLICT",
  "reason_code": "MULTIPLE_HOME_REGIONS_FOR_WAREHOUSE",
  "as_of": "2026-12-10T05:00:00Z",
  "evaluated_at": "2026-12-10T05:01:00Z",
  "owner": "warehouse-master-data",
  "remediation_state": "NEEDS_REVIEW"
}
```

For invalid value pairs, the incident unit is typically **a single row**:

```json
{
  "run_id": "dq-run-20261210-01",
  "rule_id": "DQ.FULFILLMENT.METHOD_STATUS_ALLOWED",
  "rule_version": "3.0.0",
  "dimension": "CONSISTENCY",
  "scope_type": "ROW",
  "scope_key": {
    "tenant_id": "A",
    "fulfillment_id": "F-008"
  },
  "source_row_ref": "row-8",
  "observed": {
    "fulfillment_method": "PICKUP",
    "fulfillment_status": "IN_TRANSIT"
  },
  "policy_version": "fulfillment-v3",
  "outcome": "DISALLOWED_COMBINATION",
  "reason_code": "METHOD_STATUS_PAIR_NOT_APPROVED",
  "as_of": "2026-12-10T05:00:00Z",
  "owner": "fulfillment-domain",
  "remediation_state": "OPEN"
}
```

**Do not infer whether row 3 or row 4 is the "record to delete."** An FD conflict proves **at least one value disagreement exists**, not which side is right. Evidence must retain **all distinct values, determinant key, row counts, and source references**. For personal data, do not log raw names, addresses, or identification numbers; use secured `row_ref`/`evidence_ref`.

## 8. PostgreSQL: Practice Table Model

Assume the two data tables and policy catalog have the structure:

```text
fulfillment_snapshot(
    row_id BIGINT,
    snapshot_id TEXT,
    source_system TEXT,
    tenant_id TEXT,
    fulfillment_id TEXT,
    fulfillment_method TEXT,
    fulfillment_status TEXT,
    warehouse_id TEXT,
    warehouse_home_region TEXT,
    event_at TIMESTAMPTZ,
    available_at TIMESTAMPTZ
)

allowed_fulfillment_status(
    policy_version TEXT,
    fulfillment_method TEXT,
    fulfillment_status TEXT,
    valid_from TIMESTAMPTZ,
    valid_to TIMESTAMPTZ,
    approved_at TIMESTAMPTZ
)

fulfillment_policy_manifest(
    policy_version TEXT,
    status TEXT,             -- FINALIZED, DRAFT, REVOKED
    published_at TIMESTAMPTZ
)
```

**Mandatory assumptions:**

- `snapshot_id` is fixed and reproducible; `available_at <= as_of` means the row was available at cutoff.
- Each row is **one distinct fulfillment**. The same warehouse appearing in multiple rows is normal, not a duplicate fulfillment.
- The FD rule applies only to `fulfillment_method='SHIP'`. `warehouse_home_region` is the warehouse's administrative region, **not** the delivery destination region.
- `tenant_id` is part of the determinant; do not compare warehouses across different tenants even if they share the same ID string.
- The policy table has a trusted owner, version/effective range/approval. If a tenant has a custom policy, extend the policy table key with tenant or grounded scope.
- PostgreSQL uses `TIMESTAMPTZ` to compare instants; business-period boundaries require separate timezone rules.

### 8.1. SQL to Detect FD Conflicts and Missing Dependents

```sql
-- PostgreSQL: one group per (tenant_id, warehouse_id).
WITH scoped AS (
    SELECT *
    FROM fulfillment_snapshot
    WHERE snapshot_id = 'fulfillment-20261210-1200'
      AND available_at <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
      AND fulfillment_method = 'SHIP'
),
eligible AS (
    SELECT *
    FROM scoped
    WHERE tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
      AND warehouse_id IS NOT NULL AND BTRIM(warehouse_id) <> ''
),
fd_groups AS (
    SELECT
        tenant_id,
        warehouse_id,
        COUNT(*) AS group_size,
        COUNT(DISTINCT
            NULLIF(BTRIM(warehouse_home_region), '')
        ) AS distinct_known_region_count,
        COUNT(*) FILTER (
            WHERE warehouse_home_region IS NULL
               OR BTRIM(warehouse_home_region) = ''
        ) AS missing_dependent_rows,
        ARRAY_AGG(DISTINCT warehouse_home_region)
            FILTER (
                WHERE warehouse_home_region IS NOT NULL
                  AND BTRIM(warehouse_home_region) <> ''
            ) AS observed_regions
    FROM eligible
    GROUP BY tenant_id, warehouse_id
),
classified AS (
    SELECT g.*,
        CASE
            WHEN distinct_known_region_count > 1
                THEN 'FD_CONFLICT'
            WHEN missing_dependent_rows > 0
                THEN 'INCOMPLETE_DEPENDENT'
            WHEN group_size = 1
                THEN 'SINGLE_OBSERVATION'
            ELSE 'FD_NO_CONFLICT_OBSERVED'
        END AS fd_outcome
    FROM fd_groups AS g
)
SELECT
    tenant_id,
    warehouse_id,
    group_size,
    distinct_known_region_count,
    missing_dependent_rows,
    observed_regions,
    fd_outcome
FROM classified
ORDER BY
    CASE WHEN fd_outcome = 'FD_CONFLICT' THEN 0 ELSE 1 END,
    group_size DESC, tenant_id, warehouse_id;
```

**Explanation:**

1. `scoped` filters snapshot and applicable method **before grouping**. Grouping across all history or multiple snapshots turns valid warehouse region changes across time into false conflicts.
2. `eligible` includes only rows with complete `tenant_id` and `warehouse_id`; rows missing determinants are measured by a separate rule, **not** lumped into a single `NULL` group.
3. `COUNT(DISTINCT ...)` skips nulls. The query explicitly measures **`missing_dependent_rows`** to avoid returning PASS when one row has a region and another lacks it. `BTRIM` is used to detect empty values under this example's assumption; region canonicalization catalogs must be versioned and handle whitespace/case uniformly in deployment.
4. `distinct_known_region_count > 1` catches **observed contradictions**, even when the group still has rows missing regions. Because two differing values were seen, missing data does not erase the conflict evidence.
5. `SINGLE_OBSERVATION` is not FAIL, yet lacks a pair of rows to test stability of `Y`.
6. `ARRAY_AGG(DISTINCT...)` only provides a sample of **observed dependent values**; for high-cardinality regions or sensitive data, store bounded lists and `evidence_ref` links to avoid log bloat.

**Note on normalization:** `COUNT(DISTINCT NULLIF(BTRIM(region),''))` treats `' NORTH '` and `'NORTH'` as the same region **per the example's trim policy**. The `observed_regions` array retains **original strings**, which can display both variants; in production, add a canonical region column computed by the **same versioned normalization**, while keeping raw values for investigation. Never strip accents, fold case, or alter region codes without a contract.

### 8.2. Reporting Rows Missing Determinants

```sql
SELECT
    COUNT(*) AS applicable_rows,
    COUNT(*) FILTER (
        WHERE tenant_id IS NULL OR BTRIM(tenant_id) = ''
           OR warehouse_id IS NULL
           OR BTRIM(warehouse_id) = ''
    ) AS incomplete_determinant_rows,
    COUNT(*) FILTER (
        WHERE tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
          AND warehouse_id IS NOT NULL
          AND BTRIM(warehouse_id) <> ''
    ) AS eligible_rows
FROM fulfillment_snapshot
WHERE snapshot_id = 'fulfillment-20261210-1200'
  AND available_at <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
  AND fulfillment_method = 'SHIP';
```

If `warehouse_id` is empty in the `SHIP` flow, that may also violate conditional completeness. However, it is not an **FD conflict** since the determinant is undefined. The two rules may be related yet need **separate error codes and denominators**.

### 8.3. SQL for Group-Level FD Metrics

Using `fd_groups` and `classified` from query 8.1 (keep the CTEs, replace the final `SELECT`):

```sql
SELECT
    COUNT(*) AS eligible_determinant_groups,
    COUNT(*) FILTER (
        WHERE group_size >= 2
          AND missing_dependent_rows = 0
    ) AS complete_comparable_groups,
    COUNT(*) FILTER (
        WHERE fd_outcome = 'FD_CONFLICT'
    ) AS observed_conflict_groups,
    COUNT(*) FILTER (
        WHERE fd_outcome = 'FD_CONFLICT'
          AND missing_dependent_rows = 0
    ) AS conflict_groups_complete,
    COUNT(*) FILTER (
        WHERE missing_dependent_rows > 0
    ) AS groups_with_missing_dependent,
    COALESCE(SUM(group_size) FILTER (
        WHERE fd_outcome = 'FD_CONFLICT'
    ), 0) AS rows_in_conflicting_groups,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE fd_outcome = 'FD_CONFLICT'
              AND missing_dependent_rows = 0
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE group_size >= 2
                  AND missing_dependent_rows = 0
            ), 0
        ), 2
    ) AS fd_conflict_rate_complete_pct
FROM classified;
```

**`rows_in_conflicting_groups` is the number of rows in groups having a conflict**; it does not prove all those rows are wrong and is not the number of rows "to delete." A group of 10 fulfillments with 9 NORTH and 1 SOUTH proves at least one value/relationship violates the FD, yet gives insufficient evidence on its own to conclude whether SOUTH or the nine NORTH rows need fixing.

**Do not confuse denominators:** `fd_conflict_rate_complete_pct` uses **groups with at least two rows and no missing dependents**. `FD_CONFLICT` groups still missing dependents remain in `observed_conflict_groups` yet are excluded from the complete-groups rate. Dashboards must simultaneously display conflict counts, coverage, and missing-data counts.

## 9. PostgreSQL: Checking method–status Combinations via Effective Policy

Reconciliation runs at the **row level**. A pair may be called **disallowed** only if the policy table is **approved, covers the scope, and matches the right version**. Store `event_at` for effective-interval lookup and `as_of` to ensure no policy published after evaluation time is used.

```sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-12-10 12:00:00+07' AS as_of,
        'fulfillment-v3'::text AS policy_version
),
scoped AS (
    SELECT f.*
    FROM fulfillment_snapshot AS f
    CROSS JOIN params AS p
    WHERE f.snapshot_id = 'fulfillment-20261210-1200'
      AND f.available_at <= p.as_of
),
evaluated AS (
    SELECT
        f.*,
        policy.policy_ready,
        candidates.allowed_row_count,
        CASE
            WHEN NOT policy.policy_ready
                THEN 'POLICY_NOT_READY'
            WHEN f.fulfillment_method IS NULL
              OR BTRIM(f.fulfillment_method) = ''
              OR f.fulfillment_status IS NULL
              OR BTRIM(f.fulfillment_status) = ''
              OR f.event_at IS NULL
                THEN 'INCOMPLETE_INPUT'
            WHEN f.fulfillment_method NOT IN (
                'SHIP', 'PICKUP', 'DIGITAL'
            ) OR f.fulfillment_status NOT IN (
                'PENDING', 'IN_TRANSIT', 'DELIVERED',
                'CANCELLED', 'READY_FOR_PICKUP',
                'COLLECTED', 'PROVISIONED'
            )
                THEN 'UNKNOWN_CODE'
            WHEN candidates.allowed_row_count > 1
                THEN 'AMBIGUOUS_POLICY'
            WHEN candidates.allowed_row_count = 0
                THEN 'DISALLOWED_COMBINATION'
            ELSE 'ALLOWED_COMBINATION'
        END AS combination_outcome
    FROM scoped AS f
    CROSS JOIN params AS p
    CROSS JOIN LATERAL (
        SELECT EXISTS (
            SELECT 1
            FROM fulfillment_policy_manifest AS m
            WHERE m.policy_version = p.policy_version
              AND m.status = 'FINALIZED'
              AND m.published_at <= p.as_of
        ) AS policy_ready
    ) AS policy
    LEFT JOIN LATERAL (
        SELECT COUNT(*) AS allowed_row_count
        FROM allowed_fulfillment_status AS a
        WHERE a.policy_version = p.policy_version
          AND a.fulfillment_method = f.fulfillment_method
          AND a.fulfillment_status = f.fulfillment_status
          AND a.approved_at <= p.as_of
          AND a.valid_from <= f.event_at
          AND (
              a.valid_to IS NULL
              OR f.event_at < a.valid_to
          )
    ) AS candidates ON true
)
SELECT
    row_id, tenant_id, fulfillment_id,
    fulfillment_method, fulfillment_status,
    policy_ready, allowed_row_count, combination_outcome
FROM evaluated
ORDER BY combination_outcome, tenant_id, row_id;
```

**Key points:**

1. `CROSS JOIN LATERAL` checks **policy readiness**; only when the policy is `FINALIZED` may a pair be concluded disallowed. In real systems, the manifest must certify **coverage of all applicable methods/statuses**, not merely the existence of one metadata row.
2. `LEFT JOIN LATERAL` with `COUNT(*)` yields **one candidate-count row** per fulfillment, preventing row multiplication when policy records overlap.
3. If `allowed_row_count > 1`, the outcome is `AMBIGUOUS_POLICY` because the contract assumes one definition per pair at evaluation time. Never use `LIMIT 1` to silently pick the first record.
4. If `allowed_row_count=0`, method/status codes belong to valid domains yet **the pair is not in the allowed table**: `DISALLOWED_COMBINATION` under current policy.
5. New codes not yet in the v3 catalog should return `UNKNOWN_CODE`, rather than immediately flagging `DISALLOWED` before checking whether a new schema/policy was released.
6. `INCOMPLETE_INPUT` isolates missing status/method/event time. `NULL` must not be turned into a "disallowed" pair without a basis for comparison.

**Explicit limitation:** The query uses one fixed `policy_version` for all tenants in the snapshot and one `FINALIZED` manifest. If multiple policies are concurrently active by tenant/channel/region, or historical cutoffs must replay policies known at the time, extend the keys, add recorded-time history, and resolve version conflicts. Do not apply this query blindly as a universal template across all domains.

### 9.1. Checking Overlapping Policies

If the table permits the same pair to have multiple time intervals, those intervals must be **non-overlapping** when the contract allows only one active definition:

```sql
SELECT
    a.policy_version,
    a.fulfillment_method,
    a.fulfillment_status,
    a.valid_from AS a_from,
    b.valid_from AS b_from
FROM allowed_fulfillment_status AS a
JOIN allowed_fulfillment_status AS b
  ON b.policy_version = a.policy_version
 AND b.fulfillment_method = a.fulfillment_method
 AND b.fulfillment_status = a.fulfillment_status
 AND b.valid_from > a.valid_from
WHERE a.valid_from < COALESCE(
    b.valid_to, 'infinity'::timestamptz
)
  AND b.valid_from < COALESCE(
    a.valid_to, 'infinity'::timestamptz
);
```

This example catches **some forms** of overlap between two intervals with different `valid_from`. Two rows sharing the same `valid_from` or complex version/recorded-time keys can slip past; production should have a **policy row ID** to compare all pairs with distinct IDs and check `valid_from < valid_to` separately. In PostgreSQL, **range types** and appropriate exclusion constraints can prevent overlapping effective intervals at write time.

## 10. Higher-Order Functional Dependencies and Multi-Field Combinations

### 10.1. Multi-Column Functional Dependencies on Both Sides

Notation `(tenant_id, product_id, price_version) → (currency, tax_class)` means two rows sharing the determinant tuple must share **both currency and tax_class**. In implementation, do not create only two independent rules if the organization needs a consolidated conclusion on the attribute tuple, yet still record **which field diverged** for remediation.

SQL example counting distinct dependent tuples for the same `X`:

```sql
SELECT
    tenant_id, product_id, price_version,
    COUNT(DISTINCT (currency, tax_class))
        AS distinct_dependent_tuples
FROM product_reference_snapshot
WHERE snapshot_id = 'catalog-20261210-v1'
  AND tenant_id IS NOT NULL
  AND product_id IS NOT NULL
  AND price_version IS NOT NULL
  AND currency IS NOT NULL
  AND tax_class IS NOT NULL
GROUP BY tenant_id, product_id, price_version
HAVING COUNT(DISTINCT (currency, tax_class)) > 1;
```

This is an example for **a different table named to illustrate a business schema**, not an existing table in this exercise. If a dependent is `NULL`, the query filters it out so it **only detects conflicts among complete records**; add a separate missing-dependent rule and report coverage so issues are not hidden.

### 10.2. Do Not Confuse FDs with Permitted One-to-Many Relationships

An order has multiple product lines:

```text
order_id = O-01 -> sku = P-100
order_id = O-01 -> sku = P-200
```

There is no reason to enforce `order_id → sku` if each order may contain multiple products. Reasonable constraints could be:

- `(order_id, line_id) → sku` within a snapshot.
- `order_id → customer_id` **if** order ownership is stable in scope.
- `order_line.order_id` references `orders.order_id` (foreign key), not an FD between `order_id` and `sku`.

If data is multiplied after a `JOIN` with an order-lines table, `COUNT(*)` over the join can rise even with no FD conflict. Check at the base grain, or normalize the dataset per contract before measuring.

### 10.3. Multi-Dimensional Value Combinations

A rule may require:

```text
(country, service_type, fulfillment_method, status, policy_version)
```

where a method–status pair is permitted in Vietnam yet restricted in another region. This can be checked using an effective **composite reference key set**. If a policy source only lists pairs usable in one specific market, do not **assume by default** that any pair absent there is invalid across all markets.

For multi-dimensional rule tables, avoid naive string concatenation like `country || '-' || method`: components can contain the delimiter and cause collisions. Use **typed multi-column keys** or length-prefixed/escaped canonical encodings with versioning.

## 11. Java 17+: Grouping by Determinant and Checking Status Pairs

The Java example below simulates a finalized fulfillment snapshot. It does not auto-correct data, instead returning **group-level FD results** and **row-level combination results**. Blank values and missing dependent fields are classified separately. In production, policies must come from an approved source with version, effective times, and manifest.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class ReferentialQualityRules {
    record Row(
        long rowId,
        String tenantId,
        String fulfillmentId,
        String method,
        String status,
        String warehouseId,
        String homeRegion
    ) {}

    record WarehouseKey(String tenantId, String warehouseId) {}

    enum FdOutcome {
        FD_CONFLICT,
        INCOMPLETE_DEPENDENT,
        SINGLE_OBSERVATION,
        FD_NO_CONFLICT_OBSERVED
    }

    enum CombinationOutcome {
        POLICY_NOT_READY,
        INCOMPLETE_INPUT,
        UNKNOWN_CODE,
        DISALLOWED_COMBINATION,
        ALLOWED_COMBINATION
    }

    record FdResult(
        WarehouseKey determinant,
        FdOutcome outcome,
        int groupSize,
        int knownRegionCount,
        int missingDependentRows,
        List<String> observedRegions,
        List<Long> evidenceRowIds
    ) {}

    record ComboResult(
        long rowId,
        String method,
        String status,
        CombinationOutcome outcome,
        String policyVersion
    ) {}

    record Summary(
        List<FdResult> fdResults,
        List<Long> incompleteDeterminantRows,
        List<ComboResult> combinationResults
    ) {}

    static boolean missing(String value) {
        return value == null || value.isBlank();
    }

    static List<FdResult> checkWarehouseFd(
        List<Row> rows,
        List<Long> incompleteKeyRowIds
    ) {
        Map<WarehouseKey, List<Row>> byWarehouse = new HashMap<>();
        for (Row row : rows) {
            if (!"SHIP".equals(row.method())) {
                continue; // FD rule does not apply to PICKUP/DIGITAL.
            }
            if (missing(row.tenantId()) || missing(row.warehouseId())) {
                incompleteKeyRowIds.add(row.rowId());
                continue;
            }
            WarehouseKey key = new WarehouseKey(
                row.tenantId(), row.warehouseId()
            );
            byWarehouse.computeIfAbsent(
                key, ignored -> new ArrayList<>()
            ).add(row);
        }

        List<FdResult> results = new ArrayList<>();
        for (Map.Entry<WarehouseKey, List<Row>> entry
                : byWarehouse.entrySet()) {
            Set<String> regions = new HashSet<>();
            int missingRegions = 0;
            List<Long> rowIds = new ArrayList<>();
            for (Row row : entry.getValue()) {
                rowIds.add(row.rowId());
                if (missing(row.homeRegion())) {
                    missingRegions++;
                } else {
                    regions.add(row.homeRegion().trim());
                }
            }
            FdOutcome outcome;
            if (regions.size() > 1) {
                outcome = FdOutcome.FD_CONFLICT;
            } else if (missingRegions > 0) {
                outcome = FdOutcome.INCOMPLETE_DEPENDENT;
            } else if (entry.getValue().size() == 1) {
                outcome = FdOutcome.SINGLE_OBSERVATION;
            } else {
                outcome = FdOutcome.FD_NO_CONFLICT_OBSERVED;
            }

            List<String> knownRegions = new ArrayList<>(regions);
            knownRegions.sort(String::compareTo);
            rowIds.sort(Long::compare);
            results.add(new FdResult(
                entry.getKey(), outcome, entry.getValue().size(),
                regions.size(), missingRegions,
                List.copyOf(knownRegions), List.copyOf(rowIds)
            ));
        }
        results.sort(Comparator
            .comparing((FdResult r) -> r.determinant().tenantId())
            .thenComparing(r -> r.determinant().warehouseId()));
        return results;
    }

    static final Map<String, Set<String>> ALLOWED = Map.of(
        "SHIP", Set.of(
            "PENDING", "IN_TRANSIT", "DELIVERED", "CANCELLED"
        ),
        "PICKUP", Set.of(
            "PENDING", "READY_FOR_PICKUP", "COLLECTED", "CANCELLED"
        ),
        "DIGITAL", Set.of(
            "PENDING", "PROVISIONED", "CANCELLED"
        )
    );

    static final Set<String> KNOWN_STATUSES = Set.of(
        "PENDING", "IN_TRANSIT", "DELIVERED", "CANCELLED",
        "READY_FOR_PICKUP", "COLLECTED", "PROVISIONED"
    );

    static ComboResult checkCombination(
        Row row, String policyVersion, boolean policyFinalized
    ) {
        CombinationOutcome outcome;
        if (!policyFinalized) {
            outcome = CombinationOutcome.POLICY_NOT_READY;
        } else if (missing(row.method()) || missing(row.status())) {
            outcome = CombinationOutcome.INCOMPLETE_INPUT;
        } else if (!ALLOWED.containsKey(row.method())
                || !KNOWN_STATUSES.contains(row.status())) {
            outcome = CombinationOutcome.UNKNOWN_CODE;
        } else if (!ALLOWED.get(row.method()).contains(row.status())) {
            outcome = CombinationOutcome.DISALLOWED_COMBINATION;
        } else {
            outcome = CombinationOutcome.ALLOWED_COMBINATION;
        }
        return new ComboResult(
            row.rowId(), row.method(), row.status(),
            outcome, policyVersion
        );
    }

    static Summary evaluate(
        List<Row> rows, String policyVersion, boolean policyFinalized
    ) {
        Objects.requireNonNull(rows);
        List<Long> missingKeys = new ArrayList<>();
        List<FdResult> fd = checkWarehouseFd(rows, missingKeys);
        missingKeys.sort(Long::compare);

        List<ComboResult> combos = rows.stream()
            .map(row -> checkCombination(
                row, policyVersion, policyFinalized
            ))
            .sorted(Comparator.comparingLong(ComboResult::rowId))
            .toList();
        return new Summary(
            List.copyOf(fd),
            List.copyOf(missingKeys),
            combos
        );
    }

    public static void main(String[] args) {
        List<Row> rows = List.of(
            new Row(1, "A", "F-001", "SHIP",
                "IN_TRANSIT", "W-01", "NORTH"),
            new Row(2, "A", "F-002", "SHIP",
                "DELIVERED", "W-01", "NORTH"),
            new Row(3, "A", "F-003", "SHIP",
                "IN_TRANSIT", "W-02", "SOUTH"),
            new Row(4, "A", "F-004", "SHIP",
                "DELIVERED", "W-02", "CENTRAL"),
            new Row(5, "B", "F-005", "SHIP",
                "DELIVERED", "W-02", "CENTRAL"),
            new Row(6, "A", "F-006", "SHIP",
                "PENDING", "W-03", null),
            new Row(7, "A", "F-007", "PICKUP",
                "COLLECTED", null, null),
            new Row(8, "A", "F-008", "PICKUP",
                "IN_TRANSIT", null, null),
            new Row(9, "A", "F-009", "DIGITAL",
                "PROVISIONED", null, null)
        );

        Summary summary = evaluate(
            rows, "fulfillment-v3", true
        );
        summary.fdResults().stream()
            .filter(r -> r.outcome() == FdOutcome.FD_CONFLICT)
            .forEach(r -> System.out.println(
                "FD_CONFLICT " + r.determinant()
                    + " regions=" + r.observedRegions()
                    + " rows=" + r.evidenceRowIds()
            ));
        summary.combinationResults().stream()
            .filter(r -> r.outcome()
                == CombinationOutcome.DISALLOWED_COMBINATION)
            .forEach(r -> System.out.println(
                "DISALLOWED row=" + r.rowId()
                    + " method=" + r.method()
                    + " status=" + r.status()
            ));
        // FD_CONFLICT (A,W-02), SOUTH/CENTRAL, rows 3/4.
        // DISALLOWED row=8, PICKUP + IN_TRANSIT.
    }
}
```

### 11.1. Reading Java Output Correctly

- `WarehouseKey` consists of `tenantId` and `warehouseId`. `rowId` is only an evidence ID, not the determinant.
- For `SHIP` missing warehouse or tenant, those are returned in `incompleteDeterminantRows`; `PICKUP` and `DIGITAL` rows are **not** flagged for missing warehouse by this FD rule.
- If two distinct region values exist, it returns `FD_CONFLICT`. If one value and one missing-region row exist, it returns `INCOMPLETE_DEPENDENT`, never treating it as PASS.
- `String.trim()` in the example is a simplified normalization for the exercise; **it is not completely equivalent to PostgreSQL `BTRIM` or Java `isBlank()` across all Unicode whitespace**. Production needs a shared, versioned canonicalization layer.
- `HashMap` does not guarantee iteration order; the code sorts results so evidence has deterministic ordering. For large datasets, do not hold all row IDs in RAM: write grouped evidence to an access-controlled store and export safe counts/samples only.
- `ALLOWED` is a hardcoded policy **for illustration only**. Real systems must load approved policies at `as_of`, checking effective ranges, versions, and overlapping rows; the `policyFinalized` boolean must come from a trusted manifest.
- `evaluate` does not choose the correct value, modify sources, or delete conflicting rows. Determining which record needs fixing requires an authoritative source.

## 12. From FD Detection to Authoritative Source Verification

A group with the same `warehouse_id` yet two regions can come from:

| Hypothesis | Evidence to Check | Appropriate Action |
| --- | --- | --- |
| Fulfillment table holds stale cached copies | Authoritative warehouse table updated region, cache out of sync | Reconcile version/cutoff, backfill if approved |
| Warehouse genuinely moved regions over time | Effective history `valid_from/valid_to` | Check via temporal FD, do not compare across versions |
| Two tenants share colliding IDs | Tenant ID missing from key | Extend determinant and recheck |
| `home_region` actually means delivery destination region | Data contract and schema mapping | Update definition or drop wrong FD |
| Data multiplied by a JOIN | SQL lineage and input cardinality | Measure at base-grain table, fix join |
| Two sources both have write authority | Master data ownership workflow | Designate source of authority and conflict resolution |
| Producer sent different payload on retry | Event ID/sequence/offset, version | Investigate idempotency and upstream producer |

**Key practice:** An FD conflict is **evidence of disagreement within a relationship**, not an indicator of the true value. A remediation model should retain:

```text
run_id, rule_id, rule_version,
source_snapshot_id, as_of,
determinant_key, affected_row_refs,
observed_distinct_values,
reference_source, reference_version,
evidence_ref, root_cause,
remediation_state, corrected_run_id
```

When fixing, preserve the defective outcome on the old snapshot, create a new run, and link the evidence; if retroactive fixes affect already-finalized reports, publish an amended report version rather than silently rewriting history.

## 13. Pipeline Monitoring and Rule Governance

```mermaid
flowchart TD
    A["Snapshot + schema + version + as-of"] --> B["Check applicability conditions"]
    B --> C["Profile keys and value domains"]
    C --> D["FD groups: X -> Y"]
    C --> E["Approved combination policy"]
    D --> F["Conflict, incomplete, single observation"]
    E --> G["Allowed, disallowed, unknown, policy not ready"]
    F --> H["Evidence by determinant group and row"]
    G --> H
    H --> I["Metrics + coverage + owner + severity"]
    I --> J{"Type and impact"}
    J -->|Critical conflict| K["Quarantine risky step + investigate"]
    J -->|Policy not ready| L["Wait for rule source / retry with SLA"]
    J -->|Missing key/Y| M["Completeness rule and fix source"]
    J -->|No conflict observed| N["Pass downstream per policy"]
    K --> O["Reconcile authoritative source and root cause"]
    L --> O
    M --> O
    O --> P["Versioned backfill/reprocess"]
    P --> Q["Re-evaluate + preserve history"]
```

### 13.1. What Should Dashboards Report?

| Metric | Meaning | Denominator / Limitation |
| --- | --- | --- |
| `applicable_rows` | Rows falling within FD or combination scope | Specify method/source/snapshot |
| `determinant_key_coverage` | Share of rows having all `X` components | `eligible_rows/applicable_rows` |
| `observed_fd_conflict_groups` | Determinants having at least two distinct `Y`s | Group count, not wrong-row count |
| `rows_in_fd_conflict_groups` | Rows belonging to conflicting groups | May include valid rows; blast radius only |
| `groups_missing_dependent` | Groups missing `Y` | Not counted as PASS groups |
| `complete_comparable_groups` | Groups with ≥2 rows and all `Y`s present | Denominator for complete-data conflict rate |
| `fd_conflict_rate_complete` | Conflicts over completely comparable groups | Do not hide conflict counts from missing-`Y` groups |
| `disallowed_combination_count` | Rows with policy-forbidden pairs | Counted only when policy is finalized and effective |
| `unknown_code_count` | Statuses/methods absent from catalog | May reflect schema version changes |
| `policy_readiness_coverage` | Scope with valid policy at cutoff | Never call missing policy NO ISSUE |
| `unresolved_incident_age` | Age of open unresolved defect groups | Slice by owner/severity and SLO |

A sudden jump in mismatch metrics after a schema release may stem from **changed field semantics**, **un-updated mappings**, or **genuinely contradictory data**. Dashboards should track **producer_version**, `source_system`, tenant, partition, rule version, and release time to avoid one-sided conclusions.

### 13.2. Quarantine and Remediation Workflow

1. **FD_CONFLICT:** isolate the affected subset from downstream steps **dependent on the contested region** (e.g., warehouse allocation reports), rather than deleting all fulfillments of that warehouse.
2. **DISALLOWED_COMBINATION:** verify workflow and policy; if the status is genuinely wrong, fix at the authoritative status-emitting system or via a correction flow.
3. **INCOMPLETE_DETERMINANT/DEPENDENT:** route to the source owner; never turn `NULL` into a default value just to make a rule PASS.
4. **POLICY_NOT_READY:** keep in an unverifiable state, monitor policy-publication SLA, and retry; do not flag downstream defects.
5. **AMBIGUOUS_POLICY:** resolve overlapping policy records before using them to reject transactions.
6. **After fix:** reprocess idempotently, record new snapshot/run, link incident–evidence–correction, and re-evaluate.

An FD group having multiple values can impact multiple reports, yet **never automatically pick the most frequent value as the truth**. Majority vote can help **prioritize investigation**, never replace the authoritative master source.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `COUNT(*)>1` to report FD violations | Mistakes multiple fulfillments at one warehouse for an error | Count distinct `Y` per `X` |
| Treating FD as uniqueness | Forces a constraint of only one fulfillment per warehouse | Separate determinant from record key |
| Omitting tenant/version from determinant | Flags false conflicts | Choose key and scope per contract |
| Mixing data across multiple snapshots | Falsely flags valid warehouse region moves | Filter snapshot/cutoff before grouping |
| Treating `NULL`s as equal and returning PASS | Masks unverified dependent values | Count missing Y separately |
| Treating all `NULL` determinants as the same warehouse | Lumps un-identified rows into one entity | Separate `INCOMPLETE_DETERMINANT` |
| Using `MIN/MAX(Y)` to pick the true value | Risks keeping the wrong region | Reconcile with authoritative source |
| Assuming method → status | One method validly has multiple statuses | Use allowed pair/state table |
| Checking each column domain in isolation | Misses `PICKUP + IN_TRANSIT` | Check membership over column tuple |
| Building allowlists from the checked data itself | Legitimizes existing defects | Independent policy, owner-approved |
| Policy table has overlapping versions | JOIN multiplies rows, ambiguous outcome | Check effectiveness and cardinality |
| Failing to distinguish new codes from disallowed combinations | False alerts after schema rollouts | Separate `UNKNOWN_CODE`, verify policy version |
| Comparing old values to current catalog | False historical mismatches | Valid time/recorded time/as-of |
| Equating zero conflicts with accuracy | Consistently wrong rows still look "consistent" | Reconcile against authoritative source of truth |
| Counting every row in a conflict group as definitely wrong | Inflates actual error count | State blast radius, do not label rows wrong prematurely |
| Editing source to match majority | Risks corrupting valid data | Verify and correct with audit trail |
| Dropping quarantined rows from denominators | Artificially pretty rates | Measure full input and downstream separately |
| Omitting rule/snapshot/version | Unreproducible results | Evidence includes cutoff, version, source refs |

## 15. Hands-On Exercises

Given the nine-row fulfillment table from Section 1. Rule `(tenant_id,warehouse_id) → warehouse_home_region` applies only when `method=SHIP`; status checks follow policy fulfillment-v3 from Section 4, published and finalized before cutoff.

**Prompts:**

1. Identify determinant groups with complete keys in the `SHIP` flow. Which group violates the FD? Which lacks a dependent? Why does `(B,W-02)` not increase conflict for `(A,W-02)`?
2. If row 4 actually came from a **newer snapshot** after warehouse W-02 moved from SOUTH to CENTRAL, how should the FD conclusion change? Propose `valid_from/valid_to` bounds and snapshot filtering.
3. Classify the combinations `SHIP + IN_TRANSIT`, `PICKUP + COLLECTED`, `PICKUP + IN_TRANSIT`, `DIGITAL + PROVISIONED`, and `DIGITAL + DELIVERED`.
4. Suppose `warehouse_home_region` in row 4 were `NULL` instead of CENTRAL. Is there still enough evidence for `FD_CONFLICT`? What status should the rule return for group `(A,W-02)`?
5. Can you write `SELECT warehouse_id, COUNT(*) ... HAVING COUNT(*)>1` to detect the FD? If not, write the correct query.
6. When the policy table is in `DRAFT` status, may you assign `DISALLOWED_COMBINATION` to row 8? What evidence is required to conclude?
7. Warehouse W-01 has five fulfillments all with region NORTH. Is that duplicate data? By which key must fulfillment-grain uniqueness be checked?
8. Design `DETERMINANT_GROUP`-level JSON evidence for `(A,W-02)` with `rule_id`, `rule_version`, `snapshot_id`, `as_of`, `observed_values`, `evidence_row_refs`, and `owner`.
9. If a new producer emits status `READY_FOR_PICKUP` for the `SHIP` flow, how do you distinguish **out-of-domain code**, **disallowed combination**, and **outdated policy version**?
10. Write at least three test cases for Java and SQL: different tenants, one `NULL` dependent, and same `X` with two distinct `Y`s. Explain how to align canonicalization rules.
11. If after correction only one region remains for W-02, may the conflict result on the old run be deleted? Describe how to track `run_id`, snapshot, remediation, and re-evaluation.
12. When both NORTH and SOUTH appear while the authoritative warehouse table lists SOUTH, what additional step is needed before editing fulfillment data? Distinguish FD checking from accuracy checking.

### Guiding Answers

- **FD:** `(A,W-01)` has two NORTH rows → no conflict observed; `(A,W-02)` has SOUTH and CENTRAL → `FD_CONFLICT`; `(B,W-02)` is separate by tenant; `(A,W-03)` has one row with missing region → `INCOMPLETE_DEPENDENT`. PICKUP/DIGITAL rows fall outside FD scope.
- **Combinations:** `SHIP + IN_TRANSIT`, `PICKUP + COLLECTED`, `DIGITAL + PROVISIONED` → `ALLOWED_COMBINATION`; `PICKUP + IN_TRANSIT`, `DIGITAL + DELIVERED` → `DISALLOWED_COMBINATION` under v3, provided policy is authoritative and effective.
- If row 4 had a `NULL` region, group W-02 sees only one dependent SOUTH and one missing value; that is **`INCOMPLETE_DEPENDENT`**, not automatically PASS, and lacks two conflicting values.
- If a new policy is only `DRAFT`, pairs must not be concluded disallowed under it; an approved policy matching event/as-of time is required.
- If W-01 has multiple fulfillments with distinct IDs, this is a valid **one warehouse–many fulfillments** relationship; uniqueness should be checked by `(tenant_id,fulfillment_id)` within the snapshot if that is the official key.
- A conflict detected in an old snapshot is historical evidence. When fixed, store a **new run**, track versions, and link the correction rather than erasing audit trails.

## Checklist for Designing FD and Relationship-Combination Rules

- [ ] Clearly define **grain**, time scope, tenant, version, and target objects to check.
- [ ] Express FD `X → Y` in business language; ask whether valid counterexamples exist.
- [ ] Distinguish FDs from uniqueness, foreign keys, domain validity, accuracy, and intra-record invariants.
- [ ] Define **determinants** with all necessary components; never add row IDs to mask conflicts.
- [ ] Specify rule applicability conditions and legitimately exempt rows.
- [ ] Handle **NULL/missing keys** separately; never treat all null keys as the same entity.
- [ ] Compare only within the same snapshot or effective/recorded time under active rules.
- [ ] Count distinct dependent values, conflicting groups, and rows in groups; do not guess which row is wrong.
- [ ] For allowlists, enforce owner, version, effective dates, approval status, and tenant/channel scope.
- [ ] Distinguish **UNKNOWN_CODE**, **DISALLOWED_COMBINATION**, **POLICY_NOT_READY**, and **AMBIGUOUS_POLICY**.
- [ ] Check policy uniqueness/overlap to avoid JOINs multiplying results.
- [ ] Record evidence by `DETERMINANT_GROUP` or `ROW` with rule ID, version, cutoff, snapshot, and refs.
- [ ] Publish denominators, coverage, missing-evidence group counts, and conflict rates over comparable sets.
- [ ] Use SQL–Java test suites covering tenant, NULL, string normalization, time/version, and retroactive updates.
- [ ] Never use majority vote, `MIN/MAX`, or `DISTINCT` to silently overwrite conflicting data.
- [ ] Access-control sensitive evidence, preserve provenance, and keep remediation history.
- [ ] Re-evaluate after backfill/reprocess and publish a new version without deleting historical outcomes.

## Key Takeaways

**Functional dependencies** verify that **for the same determinant `X`, dependent `Y` does not contradict itself** within the **right scope and point in time**; they do **not** require determinants to be unique keys and do not identify which value is true. **Inconsistent value combinations** are a different problem: individual values may be valid, yet the **pair or tuple** is absent from approved policy. To verify **referential integrity** in **DATA_QUALITY**, lock down grain, tenant, version, null policy, reference source, and cutoff; retain evidence at group/row levels; measure coverage and contradictions with proper denominators; and use SQL/Java for detection without **auto-modifying or deleting data without business justification**.
